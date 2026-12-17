# Chia module theo feature, layer hoặc năng lực dùng chung

Trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, người học thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Các mối quan tâm này có xu hướng tăng theo thời gian: thêm màn hình, chức năng, thành viên nhóm và phiên bản hệ điều hành khiến mã nguồn dễ phụ thuộc chằng chịt. **Chia module** là cách đặt ranh giới để người phát triển hiểu phần nào chịu trách nhiệm cho hành vi nào, giới hạn ảnh hưởng của thay đổi và có thể kiểm thử độc lập.

Đề bài không phải tìm một cấu trúc thư mục đúng cho mọi ứng dụng. Ta cần trả lời **nên chia theo chức năng (feature), theo tầng kiến trúc (layer), theo năng lực dùng chung (shared capability) hay kết hợp chúng**, và khi nào một ranh giới thực sự có ích.

## 1. Mục tiêu và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt **module logic**, **module build/package** và **tầng kiến trúc**; hiểu việc tạo nhiều thư mục chưa chắc đã tạo được ranh giới phụ thuộc.
2. So sánh ba chiến lược phân chia: theo feature, theo layer và theo năng lực dùng chung.
3. Vẽ đồ thị phụ thuộc một chiều, xác định API công khai, chủ sở hữu dữ liệu và vị trí ghép nối (composition root).
4. Đặt các khả năng nhạy với nền tảng, như lưu trữ ngoại tuyến, quyền truy cập và tác vụ nền, ở ranh giới phù hợp.
5. Thiết kế kế hoạch tách dần ứng dụng đang có, kiểm thử hợp đồng giữa module và tránh chia quá nhỏ.

### Bài toán mẫu: ứng dụng Công việc hiện trường

Một nhóm phát triển ứng dụng di động với ba chức năng nghiệp vụ:

- **Công việc (Tasks):** xem, tạo, cập nhật trạng thái công việc; vẫn dùng được khi mất mạng.
- **Biên bản (Inspections):** ghi kết quả kiểm tra, đính kèm ảnh do người dùng chọn và liên kết một công việc.
- **Cài đặt (Settings):** quản lý tùy chọn hiển thị, thông báo nhắc việc.

Ứng dụng có các khả năng kỹ thuật: cơ sở dữ liệu cục bộ, giao tiếp API khi có mạng, bộ thành phần giao diện, ghi log, kiểm soát quyền và lập lịch nhắc việc. Ban đầu nhóm chỉ làm Android; về sau có thể làm iOS bằng SDK gốc hoặc dùng Flutter/React Native. Câu hỏi thiết kế: **mã nào nên đi cùng nhau, mã nào chỉ giao tiếp qua hợp đồng, và mã nào nên dùng chung?**

Kết quả mong muốn là một sơ đồ cấu trúc đủ đơn giản để nhóm có thể triển khai, nhưng đủ rõ để khi sửa chức năng Công việc không phải sửa vô cớ tất cả màn hình, kho dữ liệu và tích hợp hệ thống.

## 2. Một “module” có thể mang ba nghĩa

| Khái niệm | Ý nghĩa | Ví dụ | Giới hạn cần nhớ |
|---|---|---|---|
| **Module logic** | Nhóm mã có trách nhiệm và hợp đồng rõ ràng | Phần quản lý công việc chứa use case và quy tắc nghiệp vụ | Chưa chắc được công cụ build kiểm soát phụ thuộc |
| **Module build/package** | Đơn vị được công cụ biên dịch, đóng gói hoặc phân phối mã riêng | Gradle module `:feature:tasks`, Swift Package target `TasksDomain`, Dart package `tasks_domain` | Có thể sinh chi phí cấu hình, build, API và phiên bản |
| **Layer** | Quy tắc chia trách nhiệm theo loại công việc | UI/presentation, domain, data, platform adapter | Một layer có thể nằm trong một module hoặc trải nhiều module |

**Điểm then chốt:** folder `feature/tasks/` không tự cấm `feature/inspections/` import lớp nội bộ của Tasks. Khi cần thực thi ranh giới, dùng hệ thống module, mức hiển thị `internal`/`private` hoặc công cụ kiểm tra phụ thuộc tương ứng với nền tảng. Ngược lại, một ứng dụng nhỏ có thể giữ một module build và tổ chức gói mã tốt trước khi tách vật lý.

Trong Android, **Gradle module** là đơn vị build; một `package` Kotlin chỉ là không gian tên và quy tắc truy cập ở cấp ngôn ngữ. Trên iOS, **target** của Swift Package/Xcode quyết định mã nào được đóng và liên kết; thư mục trên đĩa tự nó không tạo thành target. Với đa nền tảng, Dart package hoặc workspace package có thể là ranh giới thư viện, nhưng ứng dụng vẫn cần cấu hình native cho từng hệ điều hành.

## 3. Ba cách chia cơ bản

### 3.1. Chia theo feature: gom mã cùng phục vụ một hành vi người dùng

Mỗi feature chịu trách nhiệm cho một nhóm tác vụ nghiệp vụ có thể diễn đạt bằng ngôn ngữ người dùng.

```text
app/
features/
  tasks/
    presentation/       # màn hình, trạng thái UI, tương tác
    domain/             # use case, quy tắc của công việc
    data/               # triển khai lưu/lấy công việc (nếu còn nội bộ feature)
  inspections/
    presentation/
    domain/
    data/
  settings/
    presentation/
    domain/
    data/
```

**Ưu điểm:** dễ tìm mã của một luồng; nhóm phụ trách một feature có thể phát triển tương đối độc lập; thay đổi màn hình và nghiệp vụ liên quan thường nằm gần nhau. Có thể tách một feature thành các module con khi quy mô hoặc nhu cầu kiểm thử đòi hỏi.

**Giới hạn:** nếu không xác định API rõ, feature này có thể truy cập thẳng lớp `data` của feature khác; mỗi feature cũng dễ tự tạo bộ xử lý mạng, thông báo, component giao diện trùng nhau. Feature lớn có thể trở thành “mini monolith”.

**Phù hợp khi:** sản phẩm có các luồng nghiệp vụ tách biệt, thay đổi theo từng nhóm tính năng, hoặc có nhiều nhóm làm việc trên các feature khác nhau.

### 3.2. Chia theo layer: gom mã cùng loại trách nhiệm

Ví dụ tổ chức ba tầng chính:

```text
presentation/       # màn hình, ViewModel/presenter, trạng thái hiển thị
domain/             # model nghiệp vụ, use case, interface repository
data/               # API, database, cache, adapter triển khai repository
```

- **Presentation** chuyển ý định người dùng thành tác vụ và biến trạng thái nghiệp vụ thành trạng thái hiển thị; không tự viết SQL hoặc HTTP.
- **Domain** định nghĩa quy tắc và hợp đồng mà các tầng bên ngoài phải tuân thủ; không phụ thuộc trực tiếp Android `Context`, `Activity`, SwiftUI `View` hoặc SDK lưu trữ cụ thể nếu muốn giữ khả năng kiểm thử độc lập.
- **Data** triển khai hợp đồng của domain: đọc/ghi kho cục bộ, gọi API, ánh xạ dữ liệu, xử lý chiến lược cache và đồng bộ.

Một hướng phụ thuộc phổ biến là **presentation → domain ← data**. Mũi tên biểu thị *phụ thuộc mã nguồn/biên dịch*: domain định nghĩa `TaskRepository`; data phụ thuộc domain để triển khai giao diện; presentation phụ thuộc domain để sử dụng. Ở thời điểm chạy, presentation gọi repository đã được khởi tạo bằng implementation của data.

**Ưu điểm:** trách nhiệm kỹ thuật rõ; dễ thay thế kho dữ liệu hoặc viết unit test cho domain; hợp lý khi ứng dụng còn nhỏ nhưng nghiệp vụ phức tạp.

**Giới hạn:** một thay đổi của feature có thể chạm cả ba layer, trải qua nhiều module; module `presentation` chung chứa mọi màn hình dễ trở nên cồng kềnh; có thể dẫn đến tổ chức đội ngũ theo kỹ thuật thay vì tác vụ người dùng.

**Phù hợp khi:** cần tách nguồn dữ liệu khỏi nghiệp vụ, giảm ràng buộc nền tảng và kiểm thử quy tắc độc lập. Chia layer **bên trong từng feature** thường dễ mở rộng hơn ba “siêu module” UI/domain/data cho toàn ứng dụng.

### 3.3. Chia theo năng lực dùng chung: tái sử dụng có chủ đích

Một số khả năng có nhiều bên cùng sử dụng nhưng không thuộc riêng chức năng nào:

| Năng lực | Có thể cung cấp | Đừng đưa vào chỉ vì “dùng chung” |
|---|---|---|
| **Design system/UI** | Button, typography, màu, khoảng cách, thành phần giao diện thống nhất | Quy tắc phê duyệt biên bản hoặc trạng thái Công việc |
| **Networking** | Cấu hình HTTP client, xử lý timeout, kết nối có kiểm soát | Endpoint và DTO nghiệp vụ của mọi feature trong một “APIService” khổng lồ |
| **Logging/diagnostics** | Interface ghi sự kiện, chiến lược loại dữ liệu nhạy cảm | Đối tượng màn hình hoặc model nghiệp vụ riêng của Tasks |
| **Authentication/session** | Hợp đồng trạng thái phiên đăng nhập, cơ chế token phù hợp | Mọi màn hình chỉ vì chúng cần biết người dùng đã đăng nhập |
| **Persistence infrastructure** | Mở database, transaction, migration hỗ trợ nhiều kho | Một repository dùng chung biết mọi loại bản ghi nghiệp vụ |
| **Platform services** | Adapter quyền, thông báo, chia sẻ hoặc camera theo SDK | Lập luận quyền và thời điểm xin quyền của từng luồng nghiệp vụ |

**Quy tắc:** một năng lực chỉ nên trở thành module dùng chung khi có *hợp đồng ổn định, nhiều nơi dùng thực sự và trách nhiệm sở hữu rõ*. “Shared” không có nghĩa mọi mã đều được phép phụ thuộc vào nó. Nếu `:core:common` chứa `Utils`, `Constants`, `AppManager`, model của mọi feature và các singleton, đó thường là dấu hiệu ranh giới quá rộng.

Nếu chỉ có một bên sử dụng, trước hết giữ mã trong feature đó; tách ra khi có nhu cầu chia sẻ rõ ràng. Tách quá sớm tạo thêm phụ thuộc và API phải bảo trì.

### So sánh nhanh

| Tiêu chí quyết định | Theo feature | Theo layer | Theo năng lực dùng chung |
|---|---|---|---|
| Trục chia chính | Hành vi/nghiệp vụ người dùng | Loại trách nhiệm kỹ thuật | Dịch vụ/hạ tầng tái sử dụng |
| Thay đổi một luồng | Thường tập trung trong một cụm | Có thể trải nhiều tầng | Không giải quyết trực tiếp luồng nghiệp vụ |
| Ranh giới nghiệp vụ | Tự nhiên nếu đặt đúng feature | Cần thêm cấu trúc con để tránh trộn nghiệp vụ | Không nên chứa quy tắc riêng feature |
| Tái sử dụng | Cần API rõ khi trao đổi | Dùng hợp đồng giữa layer | Là mục tiêu chính |
| Rủi ro | Phụ thuộc chéo feature, mã lặp | “Siêu module” presentation/data | “God module” và vòng phụ thuộc |
| Cách áp dụng phổ biến | Ranh giới cấp cao | Tổ chức nội bộ và hợp đồng | Các khả năng ổn định thực sự cần chung |

## 4. Kiến trúc kết hợp: feature là điểm đến, layer là quy tắc, shared là dịch vụ

Với bài toán Công việc hiện trường, cấu trúc sau tạo ranh giới dễ hiểu hơn việc ép tất cả mã vào duy nhất một chiến lược:

```text
:app
:feature:tasks               # màn hình + trạng thái của Tasks
:feature:inspections         # màn hình + trạng thái của Inspections
:feature:settings            # màn hình + trạng thái của Settings

:domain:tasks                # Task, TaskRepository, các use case Tasks
:domain:inspections          # model, quy tắc, hợp đồng Inspections
:domain:reminders            # ReminderScheduler contract

:data:tasks                  # triển khai TaskRepository bằng DB/API
:data:inspections            # triển khai lưu/đồng bộ biên bản

:core:designsystem           # UI component không biết nghiệp vụ
:core:diagnostics            # interface/adapter ghi log dùng chung
:platform:notifications      # Android/iOS adapter cho nhắc việc
```

Các tên module là **một ví dụ có thể triển khai**, không phải số module bắt buộc. Với dự án nhỏ, có thể gom `domain` và `data` của từng feature chung trong feature package, miễn giữ hợp đồng và hướng phụ thuộc rõ. Chỉ chia vật lý khi lợi ích vượt chi phí cấu hình build, ánh xạ dữ liệu, public API và kiểm thử tích hợp.

### Đồ thị phụ thuộc đề xuất

```mermaid
flowchart TB
  app["app — khởi tạo và ghép nối"] --> ft["feature:tasks"]
  app --> fi["feature:inspections"]
  app --> fs["feature:settings"]
  app --> dt["data:tasks"]
  app --> di["data:inspections"]
  app --> pn["platform:notifications"]
  ft --> tdomain["domain:tasks"]
  fi --> idomain["domain:inspections"]
  fi --> tdomain
  dt --> tdomain
  di --> idomain
  ft --> reminders["domain:reminders"]
  pn --> reminders
  ft --> ui["core:designsystem"]
  fi --> ui
  fs --> ui
  dt --> diag["core:diagnostics"]
  di --> diag
```

Ở đây `feature:inspections` đọc định danh/thông tin công việc qua **hợp đồng `domain:tasks`** vì một biên bản có thể gắn với công việc. Nó **không import màn hình hoặc DAO của `feature:tasks`**. `:app` là **composition root**: tập hợp các implementation cụ thể rồi truyền vào feature bằng dependency injection (DI) hoặc phương thức tạo đối tượng. Nhờ vậy `feature:tasks` không cần phụ thuộc trực tiếp `:data:tasks`.

### Quy tắc để giữ đồ thị dễ kiểm soát

1. **Module ở tầng trong không biết module ở tầng ngoài.** Domain không import UI, database implementation, `Context` hoặc đối tượng lifecycle của màn hình.
2. **Không tạo vòng phụ thuộc:** nếu `feature:tasks → feature:inspections → feature:tasks`, tìm lại hợp đồng mà hai feature thật sự cần và đặt nó ở cấp phù hợp hoặc đưa phối hợp lên app.
3. **Phần triển khai nằm phía adapter:** `data:tasks` hiện thực interface do domain sở hữu; đổi Room sang cơ chế lưu khác chỉ cần tác động data và composition root trong phạm vi hợp đồng.
4. **Bảo vệ API:** chỉ công khai kiểu, interface và lệnh khởi tạo mà module khác thực sự cần; giữ mapper, DAO, DTO, helper đặc thù ở phạm vi nội bộ.
5. **Mọi chia sẻ có một chủ sở hữu:** một model, một quy tắc hoặc một sự kiện nghiệp vụ phải có nguồn chân lý rõ; tránh mỗi feature tự định nghĩa lại trạng thái `Task`.
6. **Feature không tự cấu hình dịch vụ toàn cục:** tránh mỗi feature tạo HTTP client, database connection hoặc bộ lập lịch riêng gây trùng lặp và khó quản lý vòng đời.

## 5. Thiết kế hợp đồng giữa module bằng một ví dụ

Mục tiêu: màn hình Công việc hiển thị danh sách và lưu thay đổi ngay cả khi ngoại tuyến. UI không cần biết dữ liệu đang nằm trong Room, SQLite hay API.

### 5.1. Domain sở hữu model và interface

Ví dụ Kotlin (cần `kotlinx.coroutines.flow.Flow`; mã rút gọn để nêu hợp đồng):

```kotlin
// :domain:tasks
data class Task(
    val id: String,
    val title: String,
    val completed: Boolean
)

interface TaskRepository {
    fun observeTasks(): Flow<List<Task>>
    suspend fun save(task: Task)
}

class ObserveTasks(
    private val repository: TaskRepository
) {
    operator fun invoke(): Flow<List<Task>> = repository.observeTasks()
}
```

Hợp đồng mô tả **điều feature cần**: có luồng danh sách và lệnh lưu. Nó không đề cập SQL, retrofit response, bảng Room hay Android `Activity`. Một hợp đồng tốt còn xác định rõ ngữ nghĩa: `save` báo hoàn tất khi lưu cục bộ đã thành công hay khi đồng bộ lên máy chủ? Với ứng dụng offline-first mẫu này, chọn **lưu cục bộ thành công**; trạng thái đồng bộ từ xa là một trạng thái khác nếu sản phẩm có tính năng đó.

### 5.2. Data thực hiện hợp đồng

```kotlin
// :data:tasks — minh họa, cần TaskDao/TaskEntity/mapper trong module data
internal class RoomTaskRepository(
    private val dao: TaskDao
) : TaskRepository {
    override fun observeTasks(): Flow<List<Task>> =
        dao.observeAll().map { rows -> rows.map { it.toDomain() } }

    override suspend fun save(task: Task) {
        dao.upsert(TaskEntity.fromDomain(task))
    }
}
```

Đây là **đoạn minh họa**, không phải file chạy độc lập: `TaskDao`, `TaskEntity`, các mapper và import được triển khai riêng trong `:data:tasks`. Nếu dữ liệu đến từ mạng và cache, logic chọn nguồn dữ liệu cũng thuộc data; UI chỉ hiển thị trạng thái được hợp đồng mô tả.

### 5.3. App ghép nối, feature nhận hợp đồng

```text
App khởi tạo RoomDatabase
   └─ tạo RoomTaskRepository(dao) : TaskRepository
      └─ tạo ObserveTasks(repository)
         └─ cung cấp cho TasksViewModel/TasksScreen
```

Có thể dùng DI framework hoặc ghép nối thủ công; không nên ép một thư viện DI vào domain khi domain chỉ cần interface. Trong unit test, truyền `FakeTaskRepository` để kiểm tra trạng thái và quy tắc nghiệp vụ, không cần mở database thực.

### 5.4. Khi hai feature cần trao đổi

Ví dụ màn hình Biên bản cần mở chi tiết Công việc sau khi người dùng chọn `taskId`. Thay vì gọi trực tiếp `TasksScreen()` của feature khác, có thể giao tiếp qua **route đã định nghĩa, định danh dữ liệu và hợp đồng điều hướng** do app quản lý:

```text
InspectionsFeature
  -> phát sinh ý định OpenTask(taskId = "T-103")
AppNavigation
  -> ánh xạ ý định sang đích TasksDetail
TasksFeature
  -> nhận taskId, tải dữ liệu qua TaskRepository
```

Không truyền `Activity`, view controller hoặc DAO qua ranh giới. Nếu sự kiện được xử lý bất đồng bộ, cần quy định ai sở hữu vòng đời sự kiện, khi nào có thể phát lại và cách tránh xử lý lặp; không dùng event bus toàn cục như lối tắt để mọi module gửi mọi thứ.

## 6. Áp dụng trên Android, iOS và đa nền tảng

### Android: Gradle modules và Kotlin

Một cấu trúc vật lý tương ứng có thể được khai báo trong `settings.gradle.kts`:

```kotlin
include(
    ":app",
    ":feature:tasks",
    ":feature:inspections",
    ":feature:settings",
    ":domain:tasks",
    ":domain:inspections",
    ":domain:reminders",
    ":data:tasks",
    ":data:inspections",
    ":core:designsystem",
    ":core:diagnostics",
    ":platform:notifications"
)
```

Trong build script của `:feature:tasks`, phụ thuộc vào hợp đồng và thư viện giao diện cần thiết:

```kotlin
dependencies {
    implementation(project(":domain:tasks"))
    implementation(project(":domain:reminders"))
    implementation(project(":core:designsystem"))
}
```

`:data:tasks` khai báo `implementation(project(":domain:tasks"))` và phụ thuộc thư viện Room mà nó sử dụng. `:app` liên kết các feature và adapter cần thiết, quyết định implementation nào được cung cấp. Đây là **các đoạn build minh họa**, cần plugin, phiên bản SDK, cấu hình namespace và các dependency công cụ phù hợp dự án thực.

Khi module khác không cần nhìn thấy kiểu từ dependency trung gian, ưu tiên `implementation`; chỉ dùng `api` nếu cố ý đưa kiểu đó vào API của module hiện tại. Giữ lớp/extension helper không phục vụ consumer ở phạm vi `internal` hoặc `private`. Quy tắc lifecycle (chẳng hạn `ViewModel` sống theo màn hình, `WorkManager` sống theo hệ thống) vẫn phải được tôn trọng sau khi tách module.

### iOS: Swift Package targets và dependency injection

Trên iOS, có thể tạo Swift Package với các target `TasksDomain`, `TasksFeature`, `TasksPersistence`, `DesignSystem` và `NotificationsAdapter`. Trong `Package.swift`, cấu trúc dependency rút gọn có dạng:

```swift
.target(name: "TasksDomain"),
.target(
    name: "TasksFeature",
    dependencies: ["TasksDomain", "DesignSystem"]
),
.target(
    name: "TasksPersistence",
    dependencies: ["TasksDomain"]
),
.target(name: "DesignSystem")
```

Đoạn này nằm **bên trong mảng `targets`** của manifest Swift Package, không phải manifest hoàn chỉnh. App target của Xcode liên kết các module, tạo implementation cụ thể rồi truyền qua initializer của view model/service. Có thể diễn đạt hợp đồng nghiệp vụ bằng `protocol` và dùng `internal`/`public` để giới hạn bề mặt API.

Các công nghệ như SwiftData/Core Data, `UNUserNotificationCenter`, quyền truy cập Photos, API vòng đời SwiftUI và BackgroundTasks nên được dùng trong những adapter phù hợp. Tuy nhiên, **tách module không đổi chính sách chạy nền hoặc quy trình ký/phát hành iOS**: ứng dụng cuối cùng vẫn chịu những giới hạn của hệ điều hành.

### Flutter/React Native: dùng chung được bao nhiêu?

Với Flutter, ranh giới có thể là các Dart package như `tasks_domain`, `tasks_feature`, `tasks_persistence`, `design_system`; app chọn adapter Android/iOS tương ứng khi cần native plugin. Với React Native, có thể tổ chức packages trong monorepo/workspace và giữ interface TypeScript giữa UI, nghiệp vụ và platform bridge.

Khả năng dùng chung mã **không loại bỏ kiểm thử riêng từng nền tảng**. Cùng một interface lịch nhắc việc vẫn có thể có adapter Android WorkManager/AlarmManager và adapter iOS UserNotifications/BackgroundTasks với ngữ nghĩa khác nhau. Không làm một API “lập lịch chính xác trong mọi điều kiện” nếu một nền tảng không thể bảo đảm điều đó. Đưa khác biệt trở thành **kết quả/giới hạn có thể quan sát** trong hợp đồng và UI.

## 7. Đặt vòng đời, quyền, ngoại tuyến và tác vụ nền ở đâu?

Đây là chỗ ranh giới module tác động trực tiếp đến độ tin cậy ứng dụng di động.

| Mối quan tâm | Hợp đồng hoặc quy tắc | Adapter/triển khai phù hợp | Điều cần tránh |
|---|---|---|---|
| **Vòng đời màn hình** | Feature quyết định trạng thái cần lưu/khôi phục | ViewModel, SavedStateHandle, SwiftUI state, lifecycle APIs | Giữ tham chiếu Activity/ViewController ở singleton hoặc domain |
| **Lưu trữ ngoại tuyến** | Domain định nghĩa khi nào ghi/đọc được coi là thành công | Repository tại data, Room/SQLite/SwiftData/Core Data | Cho UI thao tác SQL/DAO, nhầm `saved` với `synced` |
| **Quyền truy cập** | Feature xác định vì sao và lúc nào cần quyền | Adapter kiểm tra/yêu cầu quyền theo Android/iOS | Mọi feature tự xin quyền khi startup, dùng shared module can thiệp luồng UI |
| **Thông báo nhắc việc** | Domain định nghĩa yêu cầu nhắc và kết quả lập lịch | Adapter notification platform | Hứa thời điểm hiển thị chính xác tuyệt đối, bỏ qua quyền và chế độ tiết kiệm pin |
| **Công việc nền/đồng bộ** | Use case nêu điều kiện, idempotency và chính sách retry | WorkManager, BackgroundTasks hoặc hệ thống tác vụ phù hợp | Khởi động vòng lặp nền vô hạn, coi callback nền là luôn được gọi |
| **API và xác thực** | Domain/feature yêu cầu dữ liệu theo nghiệp vụ | Networking + repository và quản lý phiên phù hợp | Đưa token, HTTP response và SDK mạng vào model UI/domain |

**Ví dụ quyền ảnh:** màn hình Biên bản biết khi nào người dùng nhấn “Đính kèm ảnh”; `:platform:photo-picker` (nếu dùng chung) cung cấp API chọn ảnh bằng cơ chế phù hợp với nền tảng; `:data:inspections` lưu tham chiếu/ảnh đã chọn. Nếu Android/iOS cung cấp bộ chọn ảnh hạn chế phạm vi truy cập, đừng yêu cầu quyền toàn bộ thư viện khi không cần. Cần kiểm tra cả luồng người dùng hủy chọn hoặc từ chối quyền.

**Ví dụ tác vụ nền:** `:domain:reminders` có thể cung cấp `ReminderScheduler.schedule(id, time)` với kết quả `Scheduled`, `PermissionRequired` hoặc `Unsupported`. Adapter Android/iOS quyết định cơ chế triển khai, xin quyền khi thích hợp và xử lý hạn chế nền tảng. **Scheduled chỉ xác nhận yêu cầu đã được nhận/thiết lập theo hợp đồng**, không đồng nghĩa thông báo chắc chắn hiện đúng giây trong mọi tình huống.

**Ví dụ đồng bộ:** `:data:tasks` có thể quản lý bảng local, hàng đợi thay đổi và API từ xa. Domain/feature cần quan sát được trạng thái `LocalSaved`, `SyncPending`, `Synced`, `SyncFailed` nếu sản phẩm có đồng bộ. Một `NetworkManager` dùng chung không nên trở thành nơi giữ cả quy tắc xử lý xung đột công việc.

## 8. Khi nào thật sự nên tách một module vật lý?

Tạo module mang theo chi phí: cấu hình, build, public API, dependency graph, các phiên bản thư viện, thiết kế giao tiếp và kiểm thử tích hợp. Vì vậy, **ranh giới logic** có thể xuất hiện trước khi tách **ranh giới build**.

### Bộ câu hỏi quyết định

| Câu hỏi | Dấu hiệu nên tách | Dấu hiệu nên để chung |
|---|---|---|
| Trách nhiệm có độc lập không? | Có một ngôn ngữ nghiệp vụ và hợp đồng rõ | Phần mã chỉ là vài hàm hỗ trợ của một feature |
| Có nhiều nơi thật sự sử dụng không? | Hai hoặc nhiều consumer cần cùng một năng lực ổn định | Chưa có consumer thứ hai, API thay đổi liên tục |
| Tần suất thay đổi khác nhau không? | Feature A thay đổi nhiều, B ổn định và ít liên quan | Mọi thay đổi luôn sửa hai phần cùng nhau |
| Có lợi cho kiểm thử không? | Có thể unit/contract test mà không cần khởi tạo UI/nền tảng | Tách ra chỉ tạo mock và wrapper vô nghĩa |
| Phụ thuộc có thể đi một chiều không? | Có thể nêu rõ bên sở hữu interface và implementation | Phải tạo import hai chiều, singleton hoặc event bus vòng quanh |
| Có cần phân quyền/owner riêng không? | Nhóm phụ trách và quy trình review rõ ràng | Một người duy trì vài file nhỏ |
| Chi phí build/integration có hợp lý không? | Có phép đo hoặc nhu cầu phân phối, tái sử dụng cụ thể | Chỉ vì thấy repo khác có nhiều module |

Quyết định thực tế có thể ở ba mức: **giữ cùng file/package**, **tách thư mục/gói logic**, hoặc **tách Gradle/SwiftPM/package vật lý**. Đừng nhảy thẳng tới mức ba khi mức hai đã giải quyết được vấn đề.

### Ba cảnh huống minh họa

1. **Ứng dụng ghi chú nhỏ, một người phát triển, ba màn hình:** dùng một app module với các package `features/notes`, `features/settings`, `data`. Trích interface domain khi cần kiểm thử; chưa nhất thiết có 12 module build.
2. **Ứng dụng hiện trường nhiều feature, hai nhóm phát triển:** tách các feature chính; đặt model/hợp đồng nghiệp vụ riêng; tách adapter data khi hệ thống lưu trữ hoặc đồng bộ đủ phức tạp; dùng chung design system ổn định.
3. **Bộ sản phẩm nhiều ứng dụng cùng dùng đăng nhập và hệ thống giao diện:** có cơ sở tách authentication client và design system thành package dùng chung, với quy tắc phiên bản và tương thích rõ.

Số màn hình, số dòng mã hoặc số thành viên chỉ là tín hiệu tham khảo. **Mức độ kết dính và hướng phụ thuộc** mới là cơ sở để giải thích một ranh giới.

## 9. Tách dần một ứng dụng đang ở dạng monolith

Giả sử mã ban đầu gồm một app module chứa `TasksScreen`, `InspectionScreen`, `AppDatabase`, `ApiService` và `NotificationHelper`. Nếu tách bằng cách chuyển hàng loạt file mà chưa biết ai gọi ai, nhóm có thể chỉ chuyển lỗi phụ thuộc sang nhiều Gradle target.

### Quy trình từng bước

**Bước 1 — Vẽ bản đồ phụ thuộc hiện có.** Ghi phần nào gọi phần nào, dữ liệu nào được chia sẻ, class nào mang `Context`/ViewController, các singleton nào tồn tại, những API nào được hai feature cùng dùng. Chọn một luồng cụ thể như “đánh dấu Công việc hoàn thành khi ngoại tuyến” để truy dấu từ màn hình đến kho lưu.

**Bước 2 — Xác định trách nhiệm và chủ sở hữu dữ liệu.** Quyết định `Task` được định nghĩa một lần ở đâu, interface `TaskRepository` thuộc về phía consumer/domain nào, ai chịu trách nhiệm lưu cache, ai chịu trách nhiệm scheduling; ghi ra các ngoại lệ phải có trước khi chuyển mã.

**Bước 3 — Làm sạch ranh giới trong app module.** Chuyển UI về gọi use case/interface thay vì gọi thẳng DAO; đặt mapper tại data, loại các tham chiếu UI khỏi domain; giảm singleton. Chạy lại ca tạo/sửa/xóa và offline sau mỗi thay đổi hành vi.

**Bước 4 — Tách module ít phụ thuộc trước.** Một design system thực sự độc lập hoặc `domain:tasks` có API nhỏ thường là điểm bắt đầu thích hợp. Chỉ public các lớp thật sự cần và kiểm tra build của consumer.

**Bước 5 — Tách data và feature.** Di chuyển repository implementation sau khi interface ổn định; đưa wiring về app. Tách `feature:tasks` khi giao diện chỉ dùng API đã xác định; sau đó cân nhắc `feature:inspections`, `feature:settings`.

**Bước 6 — Kiểm tra lại đồ thị.** Cấm vòng phụ thuộc và import trực tiếp sang implementation module. Nếu cần ngoại lệ, ghi rõ lý do, người sở hữu và thời điểm xử lý; tránh phá ranh giới bằng một module “common” chứa tất cả.

**Bước 7 — Đo tác động và quyết định dừng.** Đối chiếu tốc độ build, khả năng tìm mã, số file phải sửa cho một chức năng, kiểm thử độc lập và số lỗi tích hợp. Nếu chi phí tách cao mà lợi ích không rõ, dừng ở ranh giới logic phù hợp.

Chỉ chuyển một cụm trách nhiệm mỗi lần, giữ ứng dụng chạy được sau mỗi mốc. **Tách module về mặt kiến trúc là một thay đổi cấu trúc**; các hành vi lưu ngoại tuyến, xin quyền, vòng đời và đặt lịch vẫn cần kiểm thử hồi quy trên máy thật.

## 10. Kiểm thử kiến trúc module và kiểm thử hành vi

Kiểm tra module có thể build riêng chưa đủ để chứng minh ứng dụng hoạt động. Cần kiểm thử ở nhiều ranh giới:

| Mức | Đối tượng | Ví dụ kiểm tra | Dấu hiệu đạt |
|---|---|---|---|
| **Unit/domain** | Quy tắc nghiệp vụ, use case | `ObserveTasks` hoạt động với `FakeTaskRepository`; kiểm tra dữ liệu không hợp lệ | Không cần UI hay database thực, kết quả đúng |
| **Contract** | Interface giữa domain và adapter | Repository trả danh sách sau `save`; phản ánh lỗi lưu theo hợp đồng | Fake và implementation thực tuân cùng ngữ nghĩa |
| **Integration/data** | Database, API, mapper, migration | Lưu công việc rồi mở lại database; ánh xạ DTO và trạng thái sync | Dữ liệu bền vững, lỗi/migration được xử lý |
| **Feature/UI** | Màn hình, ViewModel, điều hướng | Nhấn hoàn thành, trạng thái UI cập nhật, màn hình liên kết mở đúng `taskId` | Không phụ thuộc vào DAO hay màn hình feature khác |
| **App end-to-end** | Các module được ghép nối và SDK thực | Cài app, tắt mạng, cập nhật công việc, mở lại, bật/tắt quyền nhắc | Luồng xuyên module đúng trên Android/iOS thật |
| **Dependency/build** | Đồ thị mã nguồn | Không có vòng import; feature không phụ thuộc trực tiếp implementation data | Build và quy tắc phụ thuộc được kiểm soát |

Một test hợp đồng hữu ích có thể mô tả như sau:

```text
Given: repository ban đầu rỗng
When:  save(Task(id="T-101", title="Kiểm tra", completed=false))
Then:  observeTasks() chứa đúng T-101 với tiêu đề và trạng thái đã lưu
And:   sau khi tạo lại kho lưu theo điều kiện thử tích hợp,
       T-101 vẫn tồn tại nếu hợp đồng yêu cầu lưu bền vững
```

`FakeTaskRepository` phù hợp cho unit test nghiệp vụ; nó không thể chứng minh database thực ghi xuống đĩa. Test tích hợp cần triển khai lưu trữ thật (hoặc một môi trường có hành vi tương đương đã được xác minh). Tương tự, có thể giả lập `ReminderScheduler` để kiểm tra UI phản hồi quyền bị từ chối, nhưng vẫn cần máy thật để kiểm tra chính sách thông báo và hạn chế chạy nền.

### Kiểm tra ranh giới như một quy tắc review

Với mỗi thay đổi, reviewer có thể hỏi: “Feature này cần biết **hợp đồng** nào?”, “Có import implementation sang tầng khác không?”, “Một sửa đổi có buộc phải đổi model và API của feature không liên quan không?”, “Vì sao lớp này được public?”, “Cần test mức nào để chứng minh?”

Nếu một sửa đổi rất nhỏ luôn kéo theo chỉnh sửa hàng loạt module, có thể ranh giới đang chia theo kỹ thuật quá cứng hoặc hợp đồng bị rò rỉ chi tiết implementation.

## 11. Những lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Cách điều chỉnh |
|---|---|---|
| `:core:common` có mọi loại helper, model và API | Đưa mã vào chung chỉ vì có nhiều nơi import | Chia theo trách nhiệm có hợp đồng; trả mã đặc thù về feature |
| `feature:A` import màn hình/DAO của `feature:B` | Ranh giới không có giao tiếp rõ | Dùng route, định danh, hợp đồng domain hoặc phối hợp ở app |
| Domain cần `Context`, `Activity`, `UIViewController` | Domain phụ thuộc SDK và vòng đời UI | Định nghĩa interface ở domain, viết adapter ở rìa hệ thống |
| Mỗi feature tạo database hoặc HTTP client riêng | Thiếu cơ chế sở hữu và ghép nối | App quản lý vòng đời, data/shared infrastructure hỗ trợ khi thật sự cần |
| Mọi class là một module | Tách quá nhỏ, chi phí build và API tăng | Gom các class thay đổi cùng nhau, giữ package nội bộ |
| `SharedRepository` xử lý mọi bảng nghiệp vụ | Tái sử dụng nhầm loại trách nhiệm | Tách repository theo aggregate/feature, chia sẻ hạ tầng kỹ thuật cần thiết |
| Cross-feature dùng event bus toàn cục | Tránh định nghĩa interface và luồng điều hướng | Dùng hợp đồng có kiểu rõ, người xử lý và vòng đời xác định |
| Unit test đều mock mọi thứ nên xanh nhưng app lỗi offline | Chỉ test logic giả, bỏ data và hệ thống | Thêm integration test, ca mất mạng, khởi động lại |
| Tách build module là tưởng đã tách deploy | Nhầm đơn vị compile với ứng dụng độc lập | Xác định rõ app artifact, dependency và ký/phát hành theo từng nền tảng |

Đặc biệt, **module không đồng nghĩa microservice**. Phần lớn module trong một ứng dụng di động được đóng vào **cùng một ứng dụng** và chạy trong cùng tiến trình/quyền truy cập, trừ khi nền tảng và kiến trúc chọn cơ chế đặc biệt. Vì vậy chia module không tự tạo cách ly bảo mật theo tiến trình, không thay thế quản lý quyền, và không tự giảm kích thước bản cài đặt.

## 12. Bài thực hành: thiết kế sơ đồ module có thể review

### Đề bài

Nhóm chuẩn bị phát triển Android trước, có kế hoạch mở rộng sang iOS. Ứng dụng Công việc hiện trường có đúng các yêu cầu:

- Người dùng tạo và hoàn thành công việc; dữ liệu phải tồn tại khi offline.
- Người dùng tạo biên bản cho một công việc và chọn ảnh bằng bộ chọn ảnh hệ thống.
- Người dùng có thể bật nhắc việc; quyền thông báo và lịch chạy phụ thuộc Android/iOS.
- Tasks và Inspections dùng chung màu, kiểu chữ, một số nút chuẩn.
- Nhóm muốn chạy unit test quy tắc công việc mà không khởi động UI hay database.

**Nhiệm vụ:** đề xuất sơ đồ module theo feature/layer/shared, vẽ hướng phụ thuộc, chỉ ra nơi sở hữu `TaskRepository`, nơi lưu dữ liệu, nơi xin quyền, nơi xử lý nhắc việc và nơi ghép nối implementation. Có thể chọn số module ít hơn ví dụ nếu giải thích được ranh giới. Không cần xây server hay thêm một hệ thống đồng bộ chưa có trong đề.

### Bảng gợi ý để người học điền

| Thành phần | Module sở hữu | Vì sao | Các module được phép phụ thuộc |
|---|---|---|---|
| Màn hình danh sách Công việc | ? | ? | ? |
| `Task`, `TaskRepository`, `ObserveTasks` | ? | ? | ? |
| Room/SQLite implementation của `TaskRepository` | ? | ? | ? |
| Màn hình nhập Biên bản | ? | ? | ? |
| Bộ chọn ảnh theo nền tảng | ? | ? | ? |
| Design system | ? | ? | ? |
| Interface đặt lịch nhắc | ? | ? | ? |
| Android/iOS notification adapter | ? | ? | ? |
| App startup, DI và navigation | ? | ? | ? |

### Tiêu chí đạt

1. **Ranh giới rõ:** mỗi module có một trách nhiệm diễn đạt được trong một hoặc hai câu; không có “common” sở hữu tất cả.
2. **Phụ thuộc đúng chiều:** sơ đồ không có vòng; UI của feature không gọi DAO của feature khác; domain không phụ thuộc SDK giao diện.
3. **Hợp đồng rõ:** mỗi API liên module có chủ sở hữu, model/định danh đầu vào, ngữ nghĩa thành công/thất bại; phân biệt lưu cục bộ và đồng bộ.
4. **Tôn trọng nền tảng:** các quyền, lịch nhắc, vòng đời và adapter được xử lý qua ranh giới phù hợp; không giả định Android/iOS có chính sách giống nhau.
5. **Có kế hoạch kiểm thử:** tối thiểu một unit test domain, một test dữ liệu offline, một kiểm thử luồng UI xuyên module và một phép thử trên máy thật.
6. **Giải thích chi phí:** nêu vì sao tách hoặc không tách module build ở giai đoạn hiện tại.

### Hướng tự đối chiếu sau khi làm

Một lời giải hợp lý là giữ `feature:tasks`, `feature:inspections` và `feature:settings` làm các điểm đến; `domain:tasks` sở hữu `TaskRepository`; `data:tasks` triển khai nó bằng kho cục bộ; `domain:reminders` sở hữu hợp đồng nhắc; adapter platform thực thi; `core:designsystem` chứa thành phần UI tái sử dụng; `:app` ghép dependency và định tuyến. Nếu dự án nhỏ, có thể đặt các lớp domain và data trong **package con của cùng app module** ở giai đoạn đầu, miễn kiểm soát hướng phụ thuộc. Đây là **ví dụ tự đối chiếu**, không phải cấu hình duy nhất được chấp nhận.

### Câu hỏi mở rộng

1. Nếu `feature:inspections` cần hiển thị tiêu đề Công việc, vì sao nó nên dùng hợp đồng/định danh nghiệp vụ thay vì import trực tiếp `TasksViewModel`?
2. `core:designsystem` đang chứa `TaskStatusBadge` với quy tắc “Quá hạn”: phần nào thật sự là component dùng chung, phần nào thuộc nghiệp vụ Công việc?
3. Nếu tính năng nhắc việc chỉ được một feature sử dụng, có cần tạo `:platform:notifications` riêng ngay không? Dấu hiệu nào khiến việc tách thành module vật lý hợp lý?
4. Khi thay Room bằng SwiftData cho nền tảng iOS, phần nào của hợp đồng nghiệp vụ giữ nguyên về ý nghĩa và phần nào bắt buộc là code native riêng?
5. Nếu thay đổi giao diện Công việc làm hỏng hàng chục module không liên quan, bạn sẽ kiểm tra ranh giới API, dependency graph và chiến lược build như thế nào?

**Kết quả cần nộp:** sơ đồ module và hướng phụ thuộc, bảng trách nhiệm, ít nhất hai hợp đồng liên module, cách ghép nối app và danh sách ca kiểm thử đại diện. Một kiến trúc chia module tốt giúp thay đổi **đúng nơi**, làm rõ **ai chịu trách nhiệm**, và giảm phạm vi ảnh hưởng mà không tạo thêm sự phức tạp vượt quá nhu cầu thực tế của ứng dụng.
