# So sánh nhiều lần đo trong cùng điều kiện trước và sau khi tối ưu

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao **một lần đo nhanh hơn** chưa đủ kết luận một thay đổi Kotlin/Jetpack Compose làm ứng dụng Android nhanh hơn.
2. Thiết kế phép đo **trước (baseline/A)** và **sau (optimized/B)** với cùng thiết bị, dữ liệu, đường thao tác, build, chế độ khởi động và chính sách biên dịch.
3. Phân biệt **microbenchmark** (hàm nhỏ, ví dụ mapper) với **macrobenchmark** (khởi động, scroll/jank, tác vụ màn hình) và kiểm thử tính đúng nghiệp vụ.
4. Chọn đúng thước đo: thời gian tới frame đầu tiên, thời gian tới nội dung đầy đủ, thời gian truy vấn Room, độ trễ thao tác, frame duration/jank, RAM hoặc pin tùy câu hỏi.
5. Thiết lập **repeated runs** và warmup phù hợp; hiểu biến động do CPU, thermal throttling, battery, animation, network, cache, ART compilation và công việc nền.
6. Tránh lỗi so sánh một build debug với một build release, cold startup với warm startup hoặc hai tập ghi chú khác nhau.
7. Dùng AndroidX **MacrobenchmarkRule** để đo nhiều lần và hiểu kết quả theo từng iteration; biết khi nào nên dùng `BenchmarkRule` cho code thuần.
8. Tính và giải thích **median, p90, min/max, MAD, paired delta** và tỷ lệ thay đổi, không chỉ chọn con số tốt nhất.
9. Tổ chức **AB/BA blocks** hoặc thí nghiệm xen kẽ có kiểm soát để giảm nhiễu theo thời gian; biết khi nào dữ liệu **không đủ điều kiện ghép cặp**.
10. Diễn giải một bảng số liệu 12 cặp đo có thể kiểm tra bằng tay; không gọi các giá trị minh họa là kết quả benchmark thật.
11. Đặt tiêu chí **cải thiện đáng kể về mặt sản phẩm** và ngưỡng **không hồi quy** trước khi nhìn kết quả, thay vì chọn ngưỡng sau khi thấy số đẹp.
12. Kiểm tra tính đúng khi tối ưu Room index/Compose: không đổi thứ tự note, không lộ dữ liệu account và không làm mất tác vụ đồng bộ.
13. Viết báo cáo tái lập được: thiết bị, commit/build, fixture, chiến lược warmup, biến môi trường, số lần đo, cách tính và giới hạn.
14. Biết xử lý khi benchmark có outlier, kết quả chồng lấn, thermal drift, một số lần chạy thất bại hoặc kết quả hai lần đo không ổn định.
15. Phân biệt **đã tạo bài Knowledge** với **đã chạy benchmark thật**: chỉ phép đo trên thiết bị với cấu hình hợp lệ mới tạo bằng chứng hiệu năng.

## 1. Tình huống: mở danh sách ghi chú sau khởi động lạnh

Ứng dụng sổ tay Android thuộc dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** được viết bằng Kotlin và Jetpack Compose. ViewModel/StateFlow hiển thị ghi chú, Room là nguồn dữ liệu local offline-first, WorkManager đồng bộ nền và ứng dụng được kiểm thử trên thiết bị trước khi phát hành Google Play.

Ở chương **Đo hiệu năng**, bài này tập trung một câu hỏi: **“So sánh nhiều lần đo trong cùng điều kiện trước và sau khi tối ưu”**.

Tình huống minh họa:

| Thành phần | Giá trị của fixture |
| --- | --- |
| Tài khoản | **A**, đã đăng nhập bằng fixture an toàn |
| Ghi chú mẫu | **N01** của A |
| Tập dữ liệu | **2.000** ghi chú của A, ID/timestamp/title cố định |
| Nội dung N01 | “Kế hoạch tuần” |
| Màn cần đo | **Home / danh sách ghi chú gần đây** |
| Đường thao tác | **Cold start → Home → danh sách 50 note đầu đã hiển thị** |
| Trạng thái mạng | Offline cố định, chỉ đọc Room |
| Build A | Baseline, truy vấn chưa có composite index phù hợp |
| Build B | Chỉ thêm index hợp lý cho điều kiện lọc + sắp xếp |
| Metric minh họa | **time-to-full-display** (ms) khi Home sẵn sàng cho người dùng |
| Điều kiện đúng | N01/50 note hiển thị đúng, không lẫn account, không có crash |

App đang mở Home với query kiểu:

```sql
SELECT *
FROM notes
WHERE accountId = :accountId
ORDER BY updatedAt DESC
LIMIT 50;
```

Mục tiêu của thay đổi B là tối ưu đường tìm 50 note gần nhất theo account. Nhưng **giả thuyết không tự trở thành kết luận**: thêm index có thể cải thiện truy vấn, chưa chắc làm giảm thời gian frame đầu, và có thể tăng chi phí ghi. Cần đo **toàn luồng user-facing** cùng thêm micro/DAO measurement nếu muốn quy nguyên nhân.

### Điểm đặt thời điểm hoàn tất

- **Time to initial display (TTID)**: lúc activity hiển thị frame đầu; có thể chỉ là màn skeleton/loading.
- **Time to full display (TTFD)**: ứng dụng phát `reportFullyDrawn()` / hook tương ứng sau khi nội dung quan trọng sẵn sàng, theo contract sản phẩm.
- Trong fixture: **Home full display** chỉ khi danh sách đầu đã nạp và composition sẵn sàng, không báo full drawn ngay ở `onCreate()` rồi lấy kết quả đó làm thời gian list-ready.

Nếu ứng dụng chỉ có TTID, không thể lấy TTID thay cho “thời gian 50 ghi chú được hiển thị” rồi tuyên bố list đã nhanh hơn.

## 2. Định nghĩa câu hỏi đo trước khi tối ưu

Một phép đo nên bắt đầu từ câu hỏi **đúng đối tượng**:

> Khi người dùng A khởi động lạnh ứng dụng và vào Home với 2.000 ghi chú có sẵn ở Room, thời gian từ launch đến danh sách 50 note đầu sẵn sàng có giảm sau khi thêm index, trong khi thứ tự ghi chú và đồng bộ vẫn đúng không?

Trước khi đo, chốt:

| Yếu tố | Quy ước minh họa |
| --- | --- |
| Metric chính | `timeToFullDisplayMs`, đơn vị **ms**, thấp hơn tốt |
| Metric phụ | `timeToInitialDisplayMs` và thời gian DAO query nếu có instrumentation phù hợp |
| Kiểm tra phụ | Scroll frame timing, ghi/sửa note, Room migration |
| Baseline A | Commit A cụ thể, cùng build type/ABI/config |
| Optimized B | Commit B, **chỉ một thay đổi index** |
| Run count | **12 cặp** A/B để minh họa, có nhiều iteration |
| Thiết bị | Một máy vật lý test, cùng OS/refresh/nguồn pin |
| Dữ liệu | 2.000 note giống hệt, account A |
| Mạng | Offline trong cả A và B |
| Đồng bộ | Không để WorkManager thay đổi dữ liệu trong vòng đo |
| Kết luận dự kiến | Chỉ sau khi tính phân phối và kiểm correctness |

Không lấy một giá trị “cảm giác mượt hơn” làm thước đo. Không tối ưu đồng thời Room, Compose, network, animation rồi quy công cho index.

## 3. Đo đúng thứ cần cải thiện

| Vấn đề người dùng thấy | Metric nên ưu tiên | Metric không tự đủ |
| --- | --- | --- |
| Mở app chậm | Startup `timeToInitialDisplayMs`, `timeToFullDisplayMs` nếu báo đúng | Chỉ thời gian DAO |
| Nội dung Home hiện muộn | TTFD hoặc marker màn sẵn sàng được đo đúng | Frame đầu đã vẽ |
| Cuộn danh sách giật | `FrameTimingMetric`, frame overrun/jank | Chỉ startup |
| Tìm kiếm chậm | Latency từ submit query đến đúng result visible; thêm DAO/network timing | Một lần đo HTTP call |
| Room query chậm | Query duration trong fixture DB ổn định, kế hoạch truy vấn | Một snapshot Database Inspector |
| Hàm mapper chậm | AndroidX microbenchmark trên data fixture | Macrobenchmark startup toàn app |
| Dùng RAM quá nhiều | Memory metric/heap trend theo workflow, cùng công cụ | Chỉ latency |
| Tiêu hao pin | Power/energy trên thiết bị và môi trường phù hợp | Chỉ p50 frame duration |
| Đồng bộ offline → online chậm | Độ trễ command ACK với mạng điều khiển được | WorkInfo SUCCEEDED đơn lẻ |

**Một thay đổi có thể cải thiện metric A và làm xấu metric B.** Ví dụ composite index tăng tốc SELECT nhưng làm INSERT/UPDATE chậm hơn. Nên chốt một metric chính và guardrail phụ.

### Không dùng nhiều metric để chọn kết quả có lợi nhất

Nếu sau khi chạy mới chọn “metric nào đẹp nhất” để báo cáo, kết luận dễ thiên lệch. Viết giả thuyết, metric chính và ngưỡng chấp nhận **trước khi xem số**.

## 4. Sơ đồ thực nghiệm: kiểm soát biến số và so sánh nhiều lần

```mermaid
flowchart TD
    Q["Chốt câu hỏi và metric chính"] --> F["Tạo fixture 2.000 note cố định"]
    F --> V["Chốt thiết bị / OS / build / compilation"]
    V --> A["Đo baseline A: nhiều iterations"]
    V --> B["Đo optimized B: nhiều iterations"]
    A --> QA["Lưu raw samples, điều kiện và logs"]
    B --> QB["Lưu raw samples, điều kiện và logs"]
    QA --> C["Kiểm comparability / outliers / thermal drift"]
    QB --> C
    C --> D["Median / p90 / MAD / paired delta"]
    D --> G{"Đạt ngưỡng + correctness?"}
    G -->|"Có, có bằng chứng"| R["Báo cải thiện có điều kiện"]
    G -->|"Chưa rõ"| X["Đo thêm hoặc thiết kế lại"]
    G -->|"Không"| Y["Chưa chấp nhận tối ưu"]
```

**Điểm quan trọng:** không phải hai biểu đồ được chụp ở hai ngày bất kỳ là một thí nghiệm công bằng. Nếu A đo trong phòng mát còn B đo khi điện thoại nóng do sạc và chạy suite khác, biến thiên nhiệt có thể lớn hơn tác dụng tối ưu.

## 5. Biến độc lập, biến phụ thuộc và yếu tố gây nhiễu

| Loại | Trong thí nghiệm | Cách xử lý |
| --- | --- | --- |
| Biến độc lập | Có/không composite index của Room | Chỉ khác một thay đổi |
| Biến phụ thuộc | TTFD (ms) | Thu nhiều lần, cùng điểm bắt đầu/kết thúc |
| Thiết bị | Chip, RAM, màn hình, OS/API | Dùng cùng máy/phiên bản |
| Biên dịch ART | JIT/AOT, profile, compilation mode | Chốt và ghi nhận; không so khác chế độ |
| Build | Debug/release/profileable, shrinker | Dùng cùng cấu hình đo tối ưu |
| Dữ liệu | 2.000 note, updatedAt, account A | Seed giống hệt; xác minh checksum/count |
| Bộ nhớ/cache | Process cold, DB page cache, disk | Có protocol; không lẫn cold process với cold filesystem |
| Nhiệt độ | Thermal state, CPU throttling | Dừng/làm nguội theo quy tắc |
| Pin/sạc | Battery level/charging state | Giữ nhất quán, ghi cụ thể |
| Refresh rate | 60/90/120 Hz | Không thay giữa các lượt, nhất là frame metric |
| Network | Online/offline, Wi-Fi, latency | Offline cố định hoặc server giả có timing kiểm soát |
| WorkManager | Sync/retry chạy nền | Dùng fixture ngăn task ngoài kế hoạch |
| Giao diện | Locale, font scale, animation scale | Chốt trạng thái |
| User actions | Launch/home/scroll/tap | Script hóa cùng đường thao tác |

Nếu một biến không thể giữ cố định, **phải ghi vào kết quả** để tránh giải thích quá mức.

## 6. Cold start, warm start và hot start không thay thế được nhau

Khởi động lạnh và màn đang mở có đường mã khác nhau.

- **Cold start:** process app không còn, hệ thống tạo process và Activity; ảnh hưởng startup initialization, class loading, Room mở DB, DI, composition.
- **Warm start:** process có thể còn nhưng Activity cần tạo lại; chi phí khác.
- **Hot start:** app/process/Activity có thể đã nằm trong bộ nhớ; chủ yếu mang UI lên foreground.

Các dạng cụ thể tùy định nghĩa và framework đo. **Không** so A cold start với B hot start rồi tính phần trăm cải thiện.

### Cold process không có nghĩa cold disk cache

Ngay cả khi Macrobenchmark kết thúc process giữa iterations, OS filesystem cache, ART compiled code, disk page cache và các dịch vụ hệ thống có thể **vẫn ấm**. Nếu mục tiêu là cold start, hãy ghi rõ chính sách công cụ, không hứa mọi lớp cache đều bị xóa.

### Điểm quan trọng với Room

Nếu B chỉ thêm index, kết quả có thể phụ thuộc **index đã được tạo khi migration** và DB đã sẵn sàng. Đừng tính thời gian tạo index một lần vào mọi lần mở Home trừ khi mục tiêu là **trải nghiệm upgrade/migration**. Cần hai phép đo khác nhau khi muốn đánh giá cả “mở app bình thường” và “lần khởi động đầu sau nâng cấp”.

## 7. Baseline và optimized phải là hai artifact xác định

Các yếu tố cần ghi:

```text
Experiment: NOTES_HOME_STARTUP
Build A: commit <baseline-hash>, APK checksum A
Build B: commit <optimized-hash>, APK checksum B
App ID: com.example.offlinenotebook
Variant: non-debuggable/profileable benchmark target
ABI: arm64-v8a
OS/API: <record actual>
Macrobenchmark library/version: <record actual>
Compilation mode: <same in both>
Baseline Profile: <same policy in both>
Fixture: notes_seed_v1, 2000 rows, account=A
Launch: COLD -> Home
Finish: reportFullyDrawn after 50 notes ready
Network: OFFLINE
Repetitions: 12 per build/controlled block
```

Các giá trị trong dấu `<...>` là **mục cần đo/ghi trên máy thật**, không phải số liệu được giả định sẵn.

### Không dùng debugger để đo latency

Attach debugger, log tất cả recompositions hay chạy build debuggable có thể thay scheduling, JIT, CPU, strict mode và tốc độ. Thực hiện điều tra logic bằng debugger ở lượt khác, sau đó benchmark target **không debug**, theo cấu hình mà AndroidX Macrobenchmark yêu cầu.

## 8. AndroidX Macrobenchmark và microbenchmark khác nhau thế nào?

| Thuộc tính | Macrobenchmark | Microbenchmark |
| --- | --- | --- |
| Mức đo | App startup, scroll, UI frames, hành vi toàn app | Hàm/thuật toán nhỏ lặp lại |
| Package | Thường có **benchmark test module** riêng khởi chạy target app | Benchmark code đo gần trực tiếp |
| Metric | `StartupTimingMetric`, `FrameTimingMetric`, ... | Thời gian chạy đoạn `measureRepeated` |
| Những gì dễ ảnh hưởng | OS, ART, UI, I/O, cache, JIT, thermal | GC, allocation, inlining, JIT/compilation |
| Có cần nhiều iteration? | **Có**, mỗi lần là một quan sát theo scenario | **Có**, framework tự warmup/đo nhiều lần |
| Đọc kết quả | Per-iteration samples + summary/trace | Distribution từ benchmark framework |
| Dùng cho index Room | Đo user-facing startup/list ready | Có thể đo riêng mapping thuần; DAO cần fixture SQLite và thận trọng timer |
| Rủi ro | So hai bản khác dữ liệu/compilation | Compiler tối ưu bỏ công việc, fixture setup lẫn measurement |

**Không lấy microbenchmark nhanh hơn 30% để mặc nhiên suy ra Home nhanh hơn 30%.** Mức đầu cuối còn UI composition, Room I/O, process startup và các dependency khác.

## 9. Ví dụ Macrobenchmark đo cold startup nhiều lần

Một lớp test minh họa dùng AndroidX Macrobenchmark:

```kotlin
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
@LargeTest
class NotebookStartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStartHome() = benchmarkRule.measureRepeated(
        packageName = "com.example.offlinenotebook",
        metrics = listOf(StartupTimingMetric()),
        startupMode = StartupMode.COLD,
        iterations = 12,
        setupBlock = {
            pressHome()
        },
        measureBlock = {
            startActivityAndWait()
        }
    )
}
```

Mỗi iteration khởi chạy app theo `StartupMode.COLD` trong giới hạn framework. Công cụ xuất metric và trace để xem phân phối; **không cần tự `Thread.sleep()` giữa các iterations**.

### TTFD phải được app phát đúng lúc

Để `StartupTimingMetric` ghi nhận thời gian tới **fully drawn**, ứng dụng cần báo `reportFullyDrawn()` đúng khi công việc quan trọng được hiển thị. Với Compose có thể dùng API trợ giúp như `ReportDrawnWhen` của Activity Compose theo phiên bản tương ứng:

```kotlin
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.runtime.Composable

@Composable
fun HomeRoute(ui: HomeUiState) {
    ReportDrawnWhen {
        ui is HomeUiState.Ready &&
            ui.visibleNotes.size >= 50
    }

    HomeContent(ui)
}
```

`HomeUiState`/`HomeContent` là type minh họa cần định nghĩa. Nếu fixture có ít hơn 50 notes, predicate phải dựa trên cờ **load hoàn tất** chứ không chờ vĩnh viễn. `ReportDrawnWhen`/lifecycle và import phải khớp AndroidX Activity Compose version của project; có thể dùng `Activity.reportFullyDrawn()` ở đúng ranh giới UI-ready thay thế.

**Không gọi report fully drawn sớm để con số đẹp.** Nếu Home chỉ vẽ skeleton mà predicate vẫn true, số TTFD đo được không còn trả lời câu hỏi người dùng quan tâm.

### Một build A và B phải chạy cùng một test contract

Test trên **không tự chạy hai APK cùng một lúc**. Hãy cài A theo protocol, đo và lưu raw results; sau đó cài B với fixture và conditions tương đương, đo lại. Nếu dùng hai applicationId, phải đảm bảo dữ liệu/compilation/permissions và build config thực sự tương đương; khác app ID cũng có thể là yếu tố nhiễu.

## 10. Đo độ mượt của màn danh sách bằng FrameTimingMetric

Nếu tối ưu tập trung `LazyColumn`, image loading hay recomposition, thêm **một thí nghiệm riêng** cho thao tác scroll:

```kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Until
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
@LargeTest
class NotebookScrollBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun scrollHomeList() = benchmarkRule.measureRepeated(
        packageName = "com.example.offlinenotebook",
        metrics = listOf(FrameTimingMetric()),
        iterations = 12,
        setupBlock = {
            pressHome()
            startActivityAndWait()
            device.wait(
                Until.hasObject(By.text("Ghi chú gần đây")),
                5_000
            )
        },
        measureBlock = {
            val list = requireNotNull(
                device.findObject(
                    By.res(
                        "com.example.offlinenotebook",
                        "notes-list"
                    )
                )
            )
            list.fling(androidx.test.uiautomator.Direction.DOWN)
        }
    )
}
```

**Đây là cấu trúc minh họa**. Với Compose, test tags không tự trở thành UiAutomator resource IDs trong mọi cấu hình; cần bật `testTagsAsResourceId` ở cây semantics phù hợp hoặc dùng selector/gesture được UIAutomator hỗ trợ. Kiểm target node có thật trước khi áp test; không mặc định `By.res(..., "notes-list")` hoạt động nếu chưa thiết lập.

### Frame metric phụ thuộc màn hình

- Frame deadline chịu ảnh hưởng refresh rate và version Android. 60 Hz và 120 Hz có deadline khác nhau.
- Các output như frame duration/overrun thay đổi theo API/framework; đọc tên metric và tài liệu đúng bản đang dùng.
- Không biến số frame xấu trong một run thành bằng chứng startup chậm.
- Giữ cùng gesture, vị trí bắt đầu, dataset, kích thước màn hình, refresh rate và animations.
- Nếu test chỉ scroll với dữ liệu còn loading, nó đang đo một scenario khác.

## 11. Microbenchmark một mapper Kotlin với dữ liệu cố định

Giả sử suspect không phải Room mà là mapper `NoteEntity -> NoteCardUi`. Microbenchmark có thể đo riêng thuật toán (không đụng UI/DB):

```kotlin
import androidx.benchmark.junit4.BenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteCardMapperBenchmark {
    @get:Rule
    val benchmarkRule = BenchmarkRule()

    @Test
    fun mapOneThousandNotes() {
        benchmarkRule.measureRepeated {
            val fixture = runWithTimingDisabled {
                stableNoteFixture(count = 1_000)
            }

            val result = fixture.map(::toNoteCardUi)
            check(result.size == 1_000)
        }
    }
}
```

`stableNoteFixture()` và `toNoteCardUi()` là hàm bài học phải định nghĩa ở benchmark source. Tách dữ liệu setup khỏi timer bằng `runWithTimingDisabled`. Trong benchmark thực, **check/validation** cũng có chi phí; có thể thực hiện nó ngoài vùng đo theo API hỗ trợ hoặc giữ một kết quả được sử dụng để compiler không loại bỏ phần việc (tùy framework).

**Không tạo 1.000 objects ở mỗi iteration trong vùng đo** nếu mục tiêu là chỉ đo mapper. Nếu mục tiêu chính là allocation pressure, thiết kế metric riêng thay vì loại setup theo thói quen.

## 12. Room index: thay đổi cần đo, không mặc định là chiến thắng

Baseline A dùng entity giả định:

```kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val updatedAt: Long
)
```

Build B thêm chỉ số theo truy vấn:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAt"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val updatedAt: Long
)
```

Index theo `(accountId, updatedAt)` có thể giúp tìm các hàng của account A và duyệt theo `updatedAt DESC` theo kế hoạch query của SQLite, nhưng tác dụng thật còn phụ thuộc phân phối dữ liệu, selectivity, số hàng, schema, planner và cách truy vấn.

### Không quên migration

Thêm index thay đổi schema Room; phải cung cấp **migration**/schema cập nhật cho app đã cài, hoặc dùng cơ chế migration được công cụ hỗ trợ đúng phiên bản. Test cả:

- **Fresh install**: index được tạo.
- **Upgrade install**: migration tạo index mà không xóa note/outbox.
- `EXPLAIN QUERY PLAN` trong database fixture nếu cần: kiểm planner có dùng index thay vì đoán.
- Correctness: cùng 50 ID/updatedAt ordering, tài khoản A không nhận note B.
- Write path: thêm/sửa note có thể chịu index maintenance cost.

**Đừng lẫn thời gian migration một lần với thời gian cold startup bình thường mỗi ngày.** Nếu user experience lúc nâng cấp cũng quan trọng, đo nó thành thí nghiệm riêng.


## 13. Tạo fixture 2.000 ghi chú một cách tái lập

Tập dữ liệu dùng để benchmark **không được thay đổi tùy lần chạy**. Nếu A có 1.500 ghi chú và B có 2.000 ghi chú, chênh lệch latency không thể quy chỉ cho index.

### Đề xuất contract của fixture

```text
fixtureId          = NOTES_2000_V1
accountId          = A
noteCount          = 2000
noteIds            = N0001 .. N2000
titlePattern       = "Ghi chú thử nghiệm <index>"
updatedAt          = fixedTimestamp(index)
bodyLength         = fixedChars(256)
attachments        = 0
syncState          = SYNCED (fixture)
outboxCount        = 0
screenQuery        = account=A; ORDER BY updatedAt DESC; LIMIT 50
expectedFirstIds   = N2000, N1999, ..., N1951
```

Mọi giá trị là **giả định học tập**, không phải dữ liệu đo hay dữ liệu người dùng thật. Nếu timestamp trùng nhau, cần tie-breaker xác định như `ORDER BY updatedAt DESC, noteId DESC` để 50 dòng đầu có thứ tự ổn định. Trong ví dụ này, updatedAt riêng biệt nên thứ tự đã xác định.

### Kotlin tạo dữ liệu deterministic

```kotlin
data class SeedNote(
    val accountId: String,
    val noteId: String,
    val title: String,
    val updatedAtMillis: Long,
    val body: String
)

fun createNotesFixture(
    accountId: String = "A",
    count: Int = 2_000
): List<SeedNote> {
    require(count > 0)

    return (1..count).map { index ->
        SeedNote(
            accountId = accountId,
            noteId = "N" + index.toString().padStart(4, '0'),
            title = "Ghi chú thử nghiệm " + index,
            updatedAtMillis = 1_700_000_000_000L +
                index * 60_000L,
            body = "x".repeat(256)
        )
    }
}
```

**Không dùng `System.currentTimeMillis()` hoặc `Random.Default` không seed** cho dataset khi muốn so sánh số liệu. Nếu thay seed giữa runs, ngay cả query plan và thứ tự list cũng có thể khác.

### Seed khi nào?

- Chuẩn bị fixture **trước khi bắt đầu phần được đo**, không seed 2.000 note bên trong `measureBlock` nếu metric là startup Home.
- Sau khi cài/migrate build, kiểm `COUNT(*)`, account, sample IDs và sort order.
- Nếu test phải reset database giữa builds, reset **cả hai** về cùng fixture/schema logic. Đừng để cache/permission/data state khác.
- Nếu đo cold-start ngay sau migration, ghi đó là một **thí nghiệm riêng**; không trộn với cold-start bình thường.
- Nếu app có WorkManager, giữ queue cố định và không để sync remote làm số note thay đổi giữa các iterations.

## 14. Kiểm soát profile, compiler, device và background work

Một profile ART hoặc trạng thái compilation khác nhau có thể khiến A chậm hơn B dù code path giống nhau.

### Checklist build

- Benchmark **target APK không debuggable** theo yêu cầu Macrobenchmark; cấu hình `profileable`/target test build thích hợp.
- Cùng shrinker/optimization flags, ABI split, min/target SDK và resource config nếu không phải biến cần so.
- Cùng **compilation mode** của benchmark và **Baseline Profile** policy; nếu B tạo Baseline Profile mới, đó đã là thêm một biến.
- Không attach debugger hay bật profiler nặng trong phép đo chính.
- Không in Logcat cho mỗi note trong `LazyColumn` hay cho mọi Flow emission.

### Checklist thiết bị

- Dùng một máy vật lý có đủ pin; nếu cắm sạc, **cắm như nhau** ở cả hai build và theo dõi nhiệt.
- Chốt refresh rate, font scale, locale, theme, animation scale, orientation.
- Tắt/giảm thông báo, sync và ứng dụng nền không liên quan trong giới hạn môi trường test.
- Không chạy suite Android instrumentation khác song song hoặc benchmark cả hai build ở hai cửa sổ.
- Cho thiết bị nguội và dùng chính sách nghỉ giữa blocks; ghi thermal status nếu có.
- Không đo ngay sau cập nhật OS hoặc Play services mà không ghi nhận biến môi trường.
- Với bài offline Room, ngắt kết nối mạng một cách xác định và xác minh app **không cần tải dữ liệu remote** mới hiển thị Home.

### Emulator có dùng được không?

Emulator hữu ích để **phát hiện hồi quy logic, xác nhận script và smoke test**. Nhưng kết quả latency tuyệt đối thường chịu ảnh hưởng host CPU, virtualization và tải máy, nên không dùng làm bằng chứng sản phẩm trên thiết bị thực nếu mục tiêu là trải nghiệm người dùng.

## 15. Warmup và compilation: thế nào là cùng điều kiện?

**Warmup** có thể đề cập đến nhiều hiện tượng:

- JIT/AOT/ART compilation.
- Cache thư viện/class/DB page cache.
- Trạng thái Compose composition sau vòng đầu.
- CPU tần số thay đổi trong vài lần chạy đầu.
- Các service lần đầu được khởi tạo.

Không có quy tắc “bỏ ba kết quả đầu” đúng cho mọi phép đo. AndroidX Benchmark/Macrobenchmark đã có cơ chế quản lý compilation, tracing và repeated measurement theo metric; người học phải hiểu **framework tự xử lý gì** trước khi tự lọc dữ liệu.

### Protocol cho bài

1. Giữ cùng compilation mode và launch mode.
2. Chuẩn bị fixture, kiểm đúng build.
3. Nếu bài đo **steady-state**, thiết lập warmup policy giống nhau và ghi số vòng.
4. Nếu bài đo **cold startup**, lặp cold process start theo `StartupMode.COLD` và ghi rằng OS cache có thể còn warm.
5. Không bỏ kết quả xấu sau khi nhìn số trừ khi có **tiêu chí loại trừ đã viết trước** (ví dụ thiết bị bị quá nhiệt, test thất bại).
6. Ghi lý do của mọi iteration bị loại, đo thay thế theo cùng quy trình và báo cả số run bị loại.

Nếu tối ưu làm giảm chi phí **lần khởi động đầu sau cài**, hãy benchmark **first install/first run** với reset state thích hợp. Không lấy kết quả steady-state làm đại diện.

## 16. Chọn số lần đo: vì sao một lần không đủ?

Một chạy cold-start TTFD trên thiết bị thật có thể dao động vì scheduler, CPU governor, GC, I/O và trạng thái hệ thống.

Nếu chỉ một số:

```text
A: 750 ms
B: 680 ms
=> "nhanh hơn 70 ms"?
```

Bạn chưa biết 70 ms lớn hơn nhiễu tự nhiên hay không; một lượt B có thể tình cờ nhanh và một lượt A tình cờ chậm.

### Mẫu thu thập

- Với mỗi build, thu **nhiều iterations thực sự**; ví dụ bài này dùng 12 giá trị.
- Dùng số lượng đủ để xem median và độ phân tán, không nhảy ngay tới kết luận thống kê khi `n=3`.
- Với metric nhiều biến động, có thể cần 20–30+ runs hoặc nhiều block/thiết bị; số lượng phụ thuộc **độ biến thiên** và kích thước cải thiện cần phát hiện.
- Thu các giá trị **thô per iteration**, không chỉ ảnh chụp dòng tổng kết.
- Nhìn chuỗi kết quả theo thứ tự chạy để phát hiện **trôi do nhiệt** hoặc cache.
- Cần test nhiều dòng máy khi quyết định có ảnh hưởng rộng; một điện thoại chỉ hỗ trợ kết luận trên máy đó.

**Không có ngưỡng “12 lần là luôn đủ”.** 12 được chọn để minh họa thao tác thống kê và cách đọc dữ liệu.

## 17. Thứ tự đo A/B có thể tạo hiệu ứng giả

Thiết kế sơ sài:

```text
Chạy A 12 lượt lúc máy nguội.
Chạy app khác hoặc sạc một giờ.
Chạy B 12 lượt lúc máy nóng.
So median -> nói B tệ hơn.
```

Kết luận này có thể chỉ phản ánh thermal throttling.

### Tổ chức theo block và thứ tự cân bằng

Một thiết kế tốt hơn khi chi phí thay build/seed cho phép:

| Block | Thứ tự | Điều kiện cần giữ |
| --- | --- | --- |
| 1 | A → B | Fixture reset, thermal ổn |
| 2 | B → A | Fixture reset, thermal ổn |
| 3 | A → B | Fixture reset, thermal ổn |
| 4 | B → A | Fixture reset, thermal ổn |
| ... | ... | ... |
| 12 | B → A | Ghi nhiệt/charging/compilation |

Có thể randomize thứ tự trong các block thay vì cứng nhắc ABAB, nhưng phải giữ **số lượng/tiêu chí** có thể so sánh. Một cặp gồm hai lần đo trong **cùng một block điều kiện**, không đơn thuần là “giá trị thứ ba trong danh sách A” ghép với “giá trị thứ ba trong danh sách B”.

### Khi không thể chuyển APK thường xuyên

Thực tế hai build với cùng applicationId thường phải cài lần lượt và bảo toàn/reset fixture. Nếu chỉ chạy **A 12 lần rồi B 12 lần**, bạn vẫn có thể so **hai phân phối độc lập**, nhưng **không gọi từng hàng là một paired trial hợp lệ** khi không có block matching thật.

Nếu yêu cầu nghiêm ngặt về nhân quả, lên lịch xen kẽ theo block, tự động snapshot/seed state và compilation theo protocol. Nếu việc này không khả thi, ghi rõ giới hạn **order bias** trong báo cáo.

## 18. Bảng 12 cặp số liệu minh họa đã kiểm tra

**Quan trọng:** bảng dưới đây là **dữ liệu tổng hợp giả định để học tính toán**, không phải số được đo trên thiết bị. Giả sử mỗi hàng là **một block A/B có điều kiện tương đương**, thứ tự đo đã được cân bằng theo protocol, và metric là thời gian Home tới full display, đơn vị **mili giây (ms)**.

| Block | Baseline A (ms) | Optimized B (ms) | A − B (ms) |
| ---: | ---: | ---: | ---: |
| 1 | 742 | 671 | 71 |
| 2 | 765 | 684 | 81 |
| 3 | 731 | 666 | 65 |
| 4 | 759 | 697 | 62 |
| 5 | 748 | 679 | 69 |
| 6 | 770 | 691 | 79 |
| 7 | 736 | 675 | 61 |
| 8 | 754 | 682 | 72 |
| 9 | 761 | 700 | 61 |
| 10 | 745 | 670 | 75 |
| 11 | 779 | 709 | 70 |
| 12 | 750 | 688 | 62 |

`A-B > 0` có nghĩa B **nhanh hơn** A ở block đó. `A-B < 0` nghĩa B **chậm hơn**. Đơn vị của hiệu là **ms**, không phải phần trăm.

### Vì sao bảng này chưa phải kết quả kỹ thuật?

Nó không kèm trace file, APK hashes, device info, môi trường thật, lần chạy thất bại hay dữ liệu compile profile. Bảng chỉ cho thấy **cách tính, cách diễn giải và cách viết bài thực hành**. Không dùng nó làm bằng chứng release hoặc quảng cáo sản phẩm.

## 19. Median: đại diện bền hơn khi có outlier

Sắp xếp 12 số baseline:

```text
731, 736, 742, 745, 748, 750, 754, 759, 761, 765, 770, 779
```

Vì `n=12` chẵn, median là trung bình của vị trí thứ 6 và thứ 7:

\[
\operatorname{median}(A)=\frac{750+754}{2}=\boxed{752\ \mathrm{ms}}
\]

Sắp xếp 12 số B:

```text
666, 670, 671, 675, 679, 682, 684, 688, 691, 697, 700, 709
```

\[
\operatorname{median}(B)=\frac{682+684}{2}=\boxed{683\ \mathrm{ms}}
\]

Chênh lệch của **hai median**:

\[
752 - 683 = \boxed{69\ \mathrm{ms}}
\]

Tỷ lệ giảm so với baseline:

\[
\frac{752-683}{752}\times100\%
 \approx \boxed{9{,}18\%}
\]

**Diễn giải:** trong số liệu giả định, trung vị TTFD của B thấp hơn A 69 ms, tương ứng khoảng 9,18%. Đây là **mô tả số**, chưa chứng minh thống kê hay nhân quả cho app thật.

### Không viết “nhanh gấp 9,18%”

“Nhanh hơn 9,18%” dựa trên **thời gian giảm** là cách nói thường gặp nhưng dễ nhầm với throughput speedup. Chính xác nhất: **thời gian median giảm khoảng 9,18%**. Nếu muốn nói hệ số tốc độ trong mô hình `speed \propto 1/time`, phải tính khác.

## 20. Paired delta khác với hiệu hai median

Vì bảng có 12 block **được giả định ghép cặp hợp lệ**, có thể tính `d_i = A_i-B_i`.

```text
d = 71, 81, 65, 62, 69, 79, 61, 72, 61, 75, 70, 62
sort(d) =
61, 61, 62, 62, 65, 69, 70, 71, 72, 75, 79, 81
```

Median của **hiệu từng cặp**:

\[
\operatorname{median}(d)
 =\frac{69+70}{2}
 =\boxed{69{,}5\ \mathrm{ms}}
\]

Trong khi đó:

\[
\operatorname{median}(A)-\operatorname{median}(B)
 =\boxed{69\ \mathrm{ms}}
\]

Hai phép tính **không bắt buộc bằng nhau** vì median không tuyến tính theo từng cặp. Trong bảng này, chúng khác 0,5 ms.

### Nếu dữ liệu không thực sự paired

Khi A 12 runs và B 12 runs đo trong hai khoảng độc lập, không được lấy `A_i-B_i` rồi diễn giải như hiệu ghép cặp. Khi đó báo **median của mỗi nhóm**, độ phân tán, có thể tính khoảng tin cậy cho **difference of medians** bằng resampling phù hợp với hai nhóm độc lập.

## 21. P90: xem đuôi chậm, không chỉ nhìn phần giữa

Median mô tả trung tâm nhưng người dùng có thể gặp các lần khởi động chậm hơn. **P90** là một cách nhìn vào phần đuôi (90th percentile).

Bài này dùng **quy tắc nearest rank**, xác định trước:

\[
k = \lceil 0{,}9n\rceil
  = \lceil 10{,}8\rceil = 11
\]

Giá trị vị trí thứ 11 sau khi sắp xếp:

- `P90(A) = 770 ms`
- `P90(B) = 700 ms`

Giảm 70 ms ở percentile theo định nghĩa đã chọn.

**Cảnh báo:** các thư viện thống kê dùng nhiều quy ước percentile (nội suy, nearest rank...). Với `n=12`, p90 có độ bất định lớn; **không giả định p90 chính xác tới từng ms** chỉ vì đầu ra là số nguyên. Luôn ghi cách tính hoặc dùng nhất quán metric summary của benchmark tool.

### Đừng chỉ đọc một p90 “đẹp” rồi bỏ qua failure rate

Nếu B nhanh khi thành công nhưng 2/12 lần crash, việc báo p90 từ 10 lần thành công mà không nói về 2 lần crash là sai. Đo hiệu năng **phải kèm tính đúng, lỗi, số samples hợp lệ và tiêu chí loại trừ**.

## 22. MAD và độ phân tán: kiểm xem phép đo có ổn định không

**Median absolute deviation (MAD)**:

\[
\operatorname{MAD}(X)
 =\operatorname{median}\bigl(|X_i-\operatorname{median}(X)|\bigr)
\]

Với bảng minh họa:

- `MAD(A) = 9,5 ms`
- `MAD(B) = 10 ms`
- `min/max(A) = 731/779 ms`
- `min/max(B) = 666/709 ms`

Một phép tối ưu có thể giảm median nhưng **làm tăng biến động**; khi đó người dùng có thể vẫn thấy nhiều lần khởi động rất chậm. Trong bảng này MAD gần nhau (B hơi lớn hơn 0,5 ms) dù median giảm đáng kể.

### Đọc MAD đúng

- MAD nhỏ thường nghĩa các samples nằm gần median hơn.
- MAD **không** thay cho khoảng tin cậy của hiệu tối ưu.
- Với phân phối nhiều mode (cold cache/hot cache trộn), MAD có thể che sự pha trộn. Hãy kiểm histogram/trace và phân tầng điều kiện.
- **Đừng xoá outlier chỉ vì ở xa median**; outlier có thể phản ánh GC hoặc thermal là trải nghiệm thật.

## 23. Viết hàm tính thống kê đơn giản để tự đối chiếu

Có thể dùng Kotlin trong một bài test/console phân tích **mảng số đã thu**, không chạy trong `measureBlock` để tránh benchmark chính nó:

```kotlin
import kotlin.math.abs
import kotlin.math.ceil

fun median(values: List<Double>): Double {
    require(values.isNotEmpty())
    val sorted = values.sorted()
    val n = sorted.size
    return if (n % 2 == 0) {
        (sorted[n / 2 - 1] + sorted[n / 2]) / 2.0
    } else {
        sorted[n / 2]
    }
}

fun p90NearestRank(values: List<Double>): Double {
    require(values.isNotEmpty())
    val sorted = values.sorted()
    val rank = ceil(0.90 * sorted.size).toInt()
    return sorted[rank - 1]
}

fun mad(values: List<Double>): Double {
    val center = median(values)
    return median(values.map { abs(it - center) })
}

fun pairedImprovements(
    before: List<Double>,
    after: List<Double>
): List<Double> {
    require(before.isNotEmpty() && before.size == after.size)
    return before.zip(after) { a, b -> a - b }
}
```

Kiểm thử số đã biết:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class BenchmarkSummaryTest {
    private val before = listOf(
        742.0,765.0,731.0,759.0,748.0,770.0,
        736.0,754.0,761.0,745.0,779.0,750.0
    )
    private val after = listOf(
        671.0,684.0,666.0,697.0,679.0,691.0,
        675.0,682.0,700.0,670.0,709.0,688.0
    )

    @Test
    fun summariesMatchIllustrativeTable() {
        assertEquals(752.0, median(before), 0.0001)
        assertEquals(683.0, median(after), 0.0001)
        assertEquals(770.0, p90NearestRank(before), 0.0001)
        assertEquals(700.0, p90NearestRank(after), 0.0001)
        assertEquals(9.5, mad(before), 0.0001)
        assertEquals(10.0, mad(after), 0.0001)
        assertEquals(
            69.5,
            median(pairedImprovements(before, after)),
            0.0001
        )
    }
}
```

**Đây là test phép tính trên số liệu giả**, không phải Android macrobenchmark thực, không khẳng định index cải thiện 9,18% trên máy nào cả.

## 24. Ngưỡng chấp nhận phải đặt trước khi xem kết quả

Một quyết định mẫu cho feature Home có thể đặt:

| Tiêu chí giả định | Điều kiện |
| --- | --- |
| Metric chính | Median TTFD giảm **ít nhất 8%** |
| Tail guardrail | P90 TTFD của B **không tăng quá 5%** so với A |
| Correctness | 50 note đầu có cùng IDs và thứ tự, đúng account |
| Reliability | Không tăng lỗi/crash, không thất bại benchmark bất thường |
| Write guardrail | Không có hồi quy đáng kể ở thao tác thêm/sửa note do index |
| Migration | Upgrade từ schema cũ không mất note/outbox |
| Report | Có raw data, môi trường và lý do loại iteration |

**Những ngưỡng này chỉ là ví dụ để học quyết định**, không phải tiêu chuẩn Android/Google Play hoặc SLO được suy ra từ sản phẩm thật. Với ứng dụng thật, ngưỡng phải dựa trên mục tiêu UX và biến thiên phép đo.

### Áp vào bảng minh họa

- Median giảm `9,18%` → **vượt ngưỡng 8%** trong dữ liệu giả.
- P90 từ `770` xuống `700 ms` → không hồi quy trong dữ liệu giả.
- Nhưng dữ liệu chưa có **write latency, migration test, crash count trên máy thật**.
- Vì vậy chỉ có thể kết luận **“bảng giả thỏa các ngưỡng latency minh họa”**, không được ký duyệt production.


## 25. Khoảng tin cậy: hiểu mức bất định của chênh lệch

Median mô tả **độ khác biệt trong những lần đo đã thu**, nhưng chưa đủ nói hiệu ứng sẽ lặp lại khi chạy tiếp. Một cách thăm dò độ bất định của **12 cặp block A/B hợp lệ** là **paired bootstrap**:

1. Tính `d_i=A_i-B_i` cho từng block.
2. Lấy mẫu **có hoàn lại** 12 hiệu từ 12 hiệu hiện có.
3. Tính median của mẫu vừa lấy.
4. Lặp 10.000 lần bằng seed cố định.
5. Lấy percentile 2,5% và 97,5% của median giả lập theo quy ước đã chốt.

```kotlin
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.random.Random

fun pairedBootstrapMedianInterval(
    before: List<Double>,
    after: List<Double>,
    resamples: Int = 10_000,
    seed: Int = 2026
): Pair<Double, Double> {
    val differences = pairedImprovements(before, after)
    require(resamples >= 100)

    val random = Random(seed)
    val simulated = List(resamples) {
        val draw = List(differences.size) {
            differences[random.nextInt(differences.size)]
        }
        median(draw)
    }.sorted()

    val last = simulated.lastIndex
    val low = floor(last * 0.025).toInt()
    val high = ceil(last * 0.975).toInt()
    return simulated[low] to simulated[high]
}
```

**Giới hạn:** Percentile bootstrap đơn giản không phải giải pháp chính xác cho mọi dữ liệu. Với 12 block nhỏ, sai lệch thứ tự, thermal drift và observations phụ thuộc thời gian, CI có thể quá lạc quan. **10.000 mẫu bootstrap vẫn chỉ dựa trên 12 block gốc**, không phải 10.000 lần chạy điện thoại độc lập.

Nếu A và B **không thực sự paired**, cần resample **riêng từng nhóm** rồi tính hiệu giữa hai median; không giả ghép theo index. Không tuyên bố “p-value bằng 0” hoặc “mọi thiết bị cải thiện” từ 12 hiệu dương trong dữ liệu giả.

## 26. Tách ý nghĩa số học, bằng chứng thống kê và giá trị sản phẩm

Ba câu hỏi khác nhau:

| Câu hỏi | Bằng chứng cần | Bẫy |
| --- | --- | --- |
| Median giảm bao nhiêu? | 752 → 683 ms, giảm 9,18% trong bảng **giả** | Tưởng con số là benchmark thật |
| Có vượt nhiễu không? | Phân phối, repeated blocks, A/A, CI phù hợp | Tin một lần đo nhanh |
| Có đáng chấp nhận không? | Ngưỡng đã chốt + correctness + guardrails | Bỏ qua write overhead |

Một cải thiện 30 ms rất ổn định có thể quan trọng với một thao tác thường xuyên; một cải thiện 200 ms chỉ ở máy đang cache sai có thể chưa đại diện cho phần lớn người dùng.

### Guardrails cho index Room

- Cold start/TTFD cải thiện ở scenario đã chốt.
- Insert/update/delete note không chậm đi quá mức chấp nhận.
- Migration không làm mất note hoặc command outbox.
- RAM, DB footprint và scroll jank không tăng bất thường.
- Có đủ 50 note cùng IDs/thứ tự và đúng account.
- Không tăng crash, ANR, timeout.
- Không báo `reportFullyDrawn()` sớm để làm đẹp số.

**Hiệu năng tốt phải giữ nguyên chức năng**, không phải đo bản app đã cắt bỏ việc cần làm.

## 27. Outliers, lần đo lỗi và thermal drift

Giả sử một lần A có TTFD 1.950 ms trong khi đa số quanh 750 ms. Có thể do GC, disk I/O, OS scheduling, migration, thermal, process khác chạy hoặc trải nghiệm thực mà người dùng có thể gặp.

**Không tự xóa sample chỉ vì nó xấu.**

Quy trình đáng tin:

1. Giữ raw result, timestamp tương đối và iteration ID.
2. Xem trace/log an toàn, kiểm nguyên nhân (GC, nhiệt, cache, setup).
3. Đối chiếu **tiêu chí loại trừ đã viết trước**: crash, fixture không đúng, benchmark runner lỗi, thiết bị bị throttle bất thường.
4. Nếu loại, ghi lý do và số lần loại; chạy bù theo cùng protocol.
5. Nếu hợp lệ, giữ trong phân phối và diễn giải p90/MAD/min/max.
6. Vẽ/đọc samples theo thứ tự chạy để phát hiện giá trị tăng dần do nhiệt.

Đừng nhập missing TTFD thành **0 ms** khi không có marker `reportFullyDrawn()`; đó là **lần đo thất bại/thiếu metric**, không phải startup tức thời.

## 28. A/A test: đo nhiễu của chính protocol

**A/A** là thử nghiệm dùng **cùng một build A** nhưng giả làm hai nhóm đo theo thứ tự/setup khác nhau. Một mục tiêu là xem protocol có tạo “cải thiện” giả không.

Ví dụ:

```text
A1 = baseline APK, fixture 2000 notes
A2 = CHÍNH baseline APK, cùng fixture
Run blocks: A1/A2 theo AB/BA như benchmark thật
Expected: Không có thay đổi code có hệ thống
Observed difference: chủ yếu là nhiễu / order / thermal
```

Nếu A/A thường cho chênh lệch 10–12% chỉ vì thứ tự cài/chạy, thí nghiệm B/A đang có **order bias nghiêm trọng**. Sửa warmup, seeding, compilation, thermal và block ordering trước khi đưa ra quyết định.

**A/A không bắt buộc chênh lệch chính xác 0 ms.** Nó giúp đo nền nhiễu mà protocol tạo ra.

## 29. So sánh nhiều thiết bị mà không đếm sai số mẫu

Một kết quả trên điện thoại vật lý chỉ đủ kết luận **theo thiết bị/điều kiện đó**. Khi sản phẩm hướng tới nhiều cấu hình, cần kiểm cả máy thấp, trung và cao, API level khác, refresh rate khác, storage khác.

| Nhóm máy | Tình huống dễ khác |
| --- | --- |
| Cấu hình thấp | Room I/O, CPU, memory pressure chi phối |
| Tầm trung | Scheduling, app background và thermal dao động |
| Cấu hình cao | Index có thể ít ảnh hưởng vì query chưa phải bottleneck |
| Màn 90/120 Hz | Deadline frame metric thay đổi so với 60 Hz |
| Android API khác | ART và framework startup khác |

**Không gộp 12 samples máy A + 12 samples máy B thành 24 observations độc lập** rồi bỏ qua cấu trúc theo thiết bị. Báo median, p90, delta **per device**; khi tổng hợp, cần phương pháp giữ cấu trúc phân tầng hoặc trọng số theo use case.

Một thay đổi có thể tốt ở low-end nhưng hầu như không đổi ở high-end. Đó là thông tin cần báo, không phải lý do xóa kết quả không hợp giả thuyết.

## 30. Dùng trace xác định bottleneck thay vì chỉ nhìn số cuối

Sau khi thấy median B giảm, mở các trace có điều kiện so sánh được:

1. TTID có giảm hay chỉ TTFD giảm?
2. DAO query có thực sự nằm trên critical path của Home-ready?
3. Index có giảm cost của query theo account/sort không?
4. Compose composition/layout/draw hay mapper mới là nơi tốn nhiều thời gian?
5. GC, allocation, I/O wait hoặc class loading có tăng ở B không?
6. Worker/background task có vô tình chạy ở một build không?
7. Trace instrumentation có giống nhau giữa A và B không?

Các diễn giải cần dè dặt:

- **TTID giảm, TTFD không đổi:** user có thể nhìn skeleton sớm nhưng vẫn chờ note.
- **TTFD giảm, TTID không đổi:** đường list-ready nhanh hơn, phù hợp mục tiêu.
- **DAO nhanh hơn nhưng TTFD không đổi:** DAO có thể không phải bottleneck cuối.
- **Startup nhanh, scroll chậm hơn:** guardrail tương tác chưa đạt.
- **Hai phân phối chồng mạnh hoặc A/A biến thiên lớn:** kết quả còn chưa chắc chắn.

Một trace của **một iteration** là manh mối, không tự đại diện cho cả phân phối 12 runs.

## 31. Tính đúng nghiệp vụ phải được đo song song

Một benchmark nhanh hơn nhưng bỏ mất việc hiển thị note hoặc sai quyền truy cập là **hồi quy**, không phải tối ưu.

```kotlin
data class NoteListSnapshot(
    val accountId: String,
    val noteIds: List<String>,
    val syncStates: List<String>
)

fun assertEquivalentVisibleNotes(
    baseline: NoteListSnapshot,
    optimized: NoteListSnapshot
) {
    require(baseline.accountId == optimized.accountId)
    check(baseline.noteIds == optimized.noteIds) {
        "Tối ưu đổi thứ tự ghi chú"
    }
    check(baseline.syncStates == optimized.syncStates) {
        "Tối ưu đổi trạng thái đồng bộ"
    }
}
```

Test trên mới kiểm một phần projection, production cần title, updatedAt, quyền theo account, pagination cursor và các fields liên quan. Gắn assert dataset count/query expected IDs trước khi lấy số hiệu năng.

### Các cách “tối ưu” không hợp lệ

- Chỉ vẽ 10 note thay cho 50 rồi gọi `reportFullyDrawn()`.
- Đánh dấu Ready ngay sau skeleton chưa có danh sách.
- Tắt authorization theo account để query nhanh hơn.
- Bỏ transaction/outbox làm thao tác Lưu nhanh hơn nhưng mất sync.
- Tắt WorkManager vĩnh viễn ở production rồi đo startup.
- Bỏ index migration với người dùng cũ và chỉ thử fresh install.
- Chỉnh trace/marker để cải thiện metric mà không cải thiện UX.

## 32. Cấu trúc báo cáo tái lập được

Một báo cáo **thật** cần điền giá trị quan sát, không dùng số giả trong bài:

```text
Experiment: NOTES_HOME_STARTUP_001
Question: Index Room có giảm Home TTFD không?
Primary metric: timeToFullDisplayMs (lower is better)
Device: <model, API level, OS, ABI, refresh rate>
Thermal/power: <protocol + observed status>
Baseline build: <git SHA + APK SHA-256>
Optimized build: <git SHA + APK SHA-256>
Build profile: non-debuggable/profileable target
CompilationMode: <actual, identical>
Baseline Profile policy: <actual, identical>
Fixture: NOTES_2000_V1, notes=2000, account=A
Network: OFFLINE for both
WorkManager: deterministic state / no background sync
Scenario: COLD -> Home -> 50 notes ready
Collection: <number of iterations, block design>
Quantile method: <nearest-rank or tool default>
Missing/failed runs: <count, reasons>
A: median / p90 / MAD = <observed>
B: median / p90 / MAD = <observed>
Pair delta: <only if actual paired blocks>
CI: <method + assumptions if calculated>
Correctness: <test ids/results>
Raw artifacts: <paths under experiment archive>
Decision: <improve / regression / inconclusive>
```

Thêm dữ liệu raw per iteration, ví dụ columns:

| runId | blockId | variant | order | metric | valueMs | valid |
| --- | --- | --- | --- | --- | ---: | --- |
| r01 | b01 | A | AB-1 | TTFD | 742 | true |
| r02 | b01 | B | AB-2 | TTFD | 671 | true |

**Hai dòng trên chỉ minh họa cách lưu bảng giả**, không phải file/kết quả đo đã được tạo ở môi trường hiện tại.

## 33. Tự động hóa không được làm thay đổi điều kiện ngầm

Một pipeline có thể:

1. Build A/B với cấu hình tương đương, lưu checksum.
2. Cài app theo block order đã định; seed fixture 2.000 notes.
3. Kiểm account login, Room count/sort, compilation và device readiness.
4. Chạy Macrobenchmark với cùng startup/metric/iterations.
5. Thu raw results, traces và trạng thái thiết bị.
6. Đánh dấu missing/invalid sample theo quy tắc đã chốt.
7. Tính median/p90/MAD và paired deltas nếu có matched blocks.
8. Kiểm migration/read-write/scroll correctness guardrails.
9. Lưu report rõ limitation và kết luận.

Tránh:

- `pm clear` chỉ ở A hoặc chỉ ở B.
- Uninstall một build làm mất DB nhưng dùng `adb install -r` cho build kia.
- Đo schema migration trong A nhưng đo regular cold startup trong B.
- Dùng khác Baseline Profile/compilation flags.
- Chạy benchmark song song cùng thiết bị.
- Chọn subset đẹp nhất sau khi xem số.

**Mọi thay đổi trong workflow cũng là một biến của thí nghiệm**; cần freeze phiên bản script/fixture/reporting.

## 34. Khi kết quả chưa rõ, xử lý thế nào?

| Quan sát | Phân tích đúng | Bước tiếp |
| --- | --- | --- |
| Median cải thiện 8%, p90 tăng 15% | Tail latency hồi quy | Trace slow runs, chưa chấp nhận |
| Chênh lệch 2 ms, MAD 20 ms | Hiệu ứng chìm trong biến thiên | Thêm block, điều chỉnh metric/protocol |
| App nhanh hơn nhưng thiếu 50 note | Đo chức năng bị cắt bớt | Sửa correctness rồi đo lại |
| A/A cho chênh lệch 12% | Protocol/order bias | Sửa seeding/thermal/compilation |
| Một số run không có TTFD | Marker/Ready condition không hoạt động | Ghi missing, sửa marker |
| Query SELECT nhanh nhưng INSERT chậm rõ | Trade-off của index | Đo workload thực và thử thiết kế khác |
| B nhanh khi warm nhưng chậm khi first install | Hai scenario khác nhau | Báo tách biệt, đo migration/first run |
| Các máy cho kết quả trái chiều | Phụ thuộc hardware/data scale | Phân tích per-device |
| Benchmark fail vì app crash | Không phải outlier có thể bỏ | Debug lỗi, tính vào reliability |
| Thời gian giảm nhưng jank tăng | Regression guardrail | Mở frame traces và điều tra |

**Phán quyết hợp lệ có thể là “inconclusive”**. Không cần ép mọi kết quả thành “thành công” hoặc “thất bại” khi môi trường đo chưa đủ tốt.


## 35. Bài thực hành: kết luận từ phép đo nhiều lần

### Dữ kiện đầu vào

Một ứng dụng Android sổ tay có:

| Thuộc tính | Giá trị |
| --- | --- |
| Tài khoản đang dùng | **A** (khác ký hiệu build A) |
| Ghi chú ví dụ | N01 |
| Dataset | 2.000 ghi chú của account A; fixture `NOTES_2000_V1` |
| Scenario | Cold start → Home → danh sách 50 ghi chú hiện đầy đủ |
| Metric | `timeToFullDisplayMs`; **thấp hơn tốt** |
| Baseline | **Build A**, chưa có index theo account+updatedAt |
| Optimized | **Build B**, thêm index Room cho truy vấn trên |
| Test setup | Cùng device, offline, profile/compilation, font/refresh, trạng thái đồng bộ |
| Giả định bảng chính | 12 **matched blocks** A/B đã đo dưới điều kiện so sánh được |
| Dữ liệu | Bảng 12 cặp tại **mục 18** |
| Ngưỡng minh họa | Median giảm ít nhất **8%**, P90 B không tăng quá **5%** |
| Nghiệp vụ | 50 note giống nhau đúng thứ tự, không lộ note B (account), không mất outbox |

Các số liệu là **dữ liệu giả để thực hành thống kê**, không phải kết quả benchmark trên điện thoại. **Mỗi câu A–L độc lập**; khi câu đưa giả định mới, chỉ dùng giả định đó cho câu tương ứng, không cộng dồn.

### Câu A — median của 12 lần

Từ bảng mục 18, median TTFD của Build A và Build B là bao nhiêu ms? Vì sao median của 12 số không lấy nguyên một số ở giữa?

### Câu B — tỷ lệ cải thiện

Tính `(median(A)-median(B))/median(A) × 100%`. Hãy nói kết quả bằng câu có đúng **đại lượng và đơn vị**.

### Câu C — P90

Dùng **nearest-rank** với `n=12`, xác định `k` và P90 của A/B. Vì sao người học phải ghi rõ cách tính p90?

### Câu D — paired delta

Tính median của 12 hiệu `A_i-B_i` và so với `median(A)-median(B)`. Hai số đó có nhất thiết bằng nhau không?

### Câu E — chỉ đo một lượt

Một người chạy A đúng một lần (745 ms), B đúng một lần (670 ms), rồi báo “tối ưu 75 ms, chắc chắn thành công”. Thiếu những bằng chứng nào?

### Câu F — hai dãy không ghép cặp

Trong tình huống khác, A được chạy 12 lần vào thứ Hai, B chạy 12 lần vào thứ Sáu; không có matched block hoặc kiểm thermal. Có được coi giá trị A thứ i và B thứ i là paired trial hợp lệ không?

### Câu G — A/A chênh lệch bất thường

Cùng một APK A được chạy dưới hai nhãn A1/A2, và median chênh 12% theo thứ tự chạy. Người học nên làm gì trước khi kết luận B nhanh hơn A 9%?

### Câu H — outlier do GC

Một lượt B có TTFD 1.950 ms và trace cho thấy GC lớn; đây là iteration hợp lệ, không có crash hay sai fixture. Có được xóa vì nó làm xấu p90 không?

### Câu I — chỉ TTID cải thiện

Build B báo TTID giảm 80 ms, nhưng TTFD không đổi; người dùng vẫn đợi 50 note đúng như trước. Có nên báo “danh sách ghi chú tải nhanh hơn 80 ms” không?

### Câu J — index làm chậm ghi

Build B giảm median TTFD hơn 8%, nhưng phép đo viết note (cùng fixture) hồi quy rõ rệt, đồng thời migration chưa kiểm. Có được duyệt chỉ dựa trên metric chính không?

### Câu K — nhiều thiết bị

Có 12 run trên máy mạnh và 12 run trên máy yếu. Người lập báo cáo gộp 24 run rồi coi tất cả sample độc lập và báo một median chung. Cần sửa gì?

### Câu L — báo cáo kết luận

Số liệu mục 18 thỏa threshold latency minh họa, nhưng **chưa có APK hash, device info, trace, correctness và số liệu write/migration**. Kết luận khoa học/kỹ thuật hợp lệ nhất là gì?

## 36. Đáp án và cách tự kiểm

| Câu | Đáp án |
| --- | --- |
| **A** | Median A = **752 ms**; median B = **683 ms**. Với `n=12` chẵn, lấy trung bình hai phần tử ở vị trí thứ 6 và 7 sau sắp xếp. |
| **B** | `(752-683)/752 × 100% ≈ 9,18%`. Nói: **“Thời gian TTFD trung vị giảm 69 ms, khoảng 9,18% so với baseline.”** |
| **C** | `k=ceil(0,9×12)=11`; P90 A = **770 ms**, P90 B = **700 ms**. Các hệ thống dùng nearest-rank hoặc percentile nội suy khác nhau. |
| **D** | Median của hiệu từng cặp = **69,5 ms**; hiệu hai median = **69 ms**. Hai phép toán không có tính tuyến tính nên không cần bằng nhau. |
| **E** | Thiếu repeated samples, dispersion, cold/warm equivalence, compilation, thermal, fixture, metric correctness, correctness checks và raw traces; một lượt có thể do nhiễu. |
| **F** | **Không.** Không có paired blocks hợp lệ; so hai phân phối độc lập với giới hạn order/thermal bias hoặc đo lại AB/BA cân bằng. |
| **G** | **Sửa protocol trước.** A/A tạo chênh 12% từ cùng code gợi ý order/cache/compilation/thermal bias, không dùng chênh 9% của B/A để kết luận chắc chắn. |
| **H** | **Không tự xóa.** Giữ sample nếu hợp lệ, báo phân phối và trace; chỉ loại theo tiêu chí định trước và ghi lý do. GC là một phần trải nghiệm có thể xảy ra. |
| **I** | **Không.** TTID là frame đầu, TTFD là màn sẵn sàng. Có thể chỉ báo frame đầu nhanh hơn nếu phép đo hợp lệ, không nói list-ready nhanh hơn. |
| **J** | **Chưa.** Phải kiểm write guardrail và migration/correctness, tránh một lợi ích read làm xấu nghiệp vụ khác. |
| **K** | Báo **per device**, tránh pseudo-replication; tổng hợp theo phương pháp phân cấp hoặc thiết kế mẫu phù hợp, không coi mọi run hoàn toàn độc lập. |
| **L** | **“Bảng số liệu giả thỏa threshold latency minh họa, nhưng chưa có bằng chứng để chấp nhận tối ưu trên sản phẩm.”** Cần đo trên APK/thiết bị thật và hoàn tất guardrails. |

### Bài tập lập trình mở rộng

1. Viết benchmark `NotebookStartupBenchmark` với `StartupTimingMetric` và `StartupMode.COLD`, target non-debuggable phù hợp.
2. Cài fixture deterministic 2.000 notes, chốt 50 note đầu và Ready predicate.
3. Chạy smoke test bảo đảm `ReportDrawnWhen` không bị báo trước content.
4. Thu raw metrics per iteration và iteration IDs thay vì chỉ ảnh summary.
5. Cài hai build theo block order đã xác định; ghi compilation/profile/thermal.
6. Tính median, nearest-rank p90, MAD, paired delta bằng Kotlin.
7. Viết test số học đối chiếu 752/683/770/700/69,5.
8. Thêm paired bootstrap chỉ khi blocks thật sự ghép cặp.
9. Tạo A/A test để đánh giá nhiễu trước khi benchmark B/A.
10. Đo một guardrail khác: thêm hoặc cập nhật 50 ghi chú, tránh hồi quy index maintenance.
11. Kiểm migration fresh install và upgrade; không để mất outbox.
12. Tạo report phân biệt observed effect, uncertainty, correctness và decision.

**Tiêu chí đạt:** người học trình bày được **kế hoạch đo công bằng, bảng raw samples, phép tính có thể lặp lại, giới hạn thống kê và quyết định dựa trên guardrails**, không chỉ một số “B nhanh hơn”.

## 37. Những lỗi thường gặp khi so sánh trước/sau

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đo một lần A và một lần B | Nhiễu ngẫu nhiên | Repeated runs + spread |
| Chọn sample nhanh nhất mỗi bên | Cherry-picking | Giữ mọi sample hợp lệ, median/p90 |
| Dùng `Thread.sleep()` để cố “làm nguội” theo giờ cố định | Không kiểm thermal thực | Theo dõi thermal/điều kiện ổn định |
| Đo A khi nguội, B khi nóng | Thermal confounding | AB/BA blocks và nghỉ có kiểm |
| So A debug với B release | Compilation/debug overhead lệch | Cùng profileable/non-debug config |
| Khác Baseline Profile/compilation | Nhiều biến cùng thay | Khóa compilation policy |
| Khác Room fixture count | So dữ liệu khác nhau | Seed deterministic, assert count |
| Chỉ đo TTID khi list còn loading | Chệch user outcome | TTFD/Ready marker đúng |
| Tạo index nhưng chưa migrate dữ liệu cũ | App có thể fail upgrade | Migration test |
| Đếm thời gian tạo index trong một bên | So khác scenario | Tách fresh/upgrade/regular |
| Trộn cold và warm start | Không cùng điều kiện | Cùng startup mode |
| Coi cold process là cold toàn bộ OS cache | Overclaim | Ghi cache assumptions |
| Ghép A_i/B_i chỉ theo thứ tự bảng | Paired statistics sai | Dùng matched block thật |
| Gộp samples nhiều điện thoại | Pseudo-replication | Phân tích per device |
| Xóa outlier sau khi xem số | Bias | Exclusion criteria trước đo |
| Tính p90 nhưng không nêu định nghĩa | Kết quả khác công cụ | Chốt nearest-rank/interpolation |
| Coi bootstrap resamples là runs thật | Confidence giả | Báo số block gốc |
| B làm TTFD giảm bằng báo Ready sớm | Benchmark gaming | Correctness của marker |
| B chỉ tải 10 note thay vì 50 | Lấy tốc độ đổi chức năng | Assert IDs/list length/order |
| Không đo thao tác ghi sau khi thêm index | Bỏ hồi quy write path | Write guardrail |
| Không ghi APK hash/device info | Khó tái lập | Report artifacts/conditions |
| Chỉ trình bày % giảm, không có ms | Khó đánh giá UX | Báo cả ms và % |
| Thấy 2 ms khác biệt, MAD 20 ms vẫn nói tốt | Không đủ bằng chứng | Inconclusive, thêm block |
| Tin simulator/emulator đại diện mọi máy | Thiếu tính đại diện | Xác minh physical devices |
| Chạy benchmark cùng profiler nặng | Đổi điều kiện đo | Thu trace theo tool, không attach debugger |
| Có crash nhưng chỉ lấy run thành công | Reliability bias | Báo lỗi/missing runs |
| Đổi nhiều tối ưu cùng lúc | Không thể quy nguyên nhân | Thí nghiệm một biến / factorial design |
| Chỉ test startup, bỏ offline sync correctness | Lộ lỗi nghiệp vụ | Data/WorkManager tests song song |

## 38. Quy trình ngắn để tái lập khi về dự án

1. **Đặt câu hỏi và metric.** Ví dụ Home list-ready TTFD, không dùng TTID thay thế.

2. **Đóng băng dữ liệu và môi trường.** Cùng fixture, account, hardware, compilation, startup mode và trạng thái mạng.

3. **Chạy baseline A nhiều lần.** Thu raw data/traces và thông tin điều kiện.

4. **Chạy optimized B với protocol tương ứng.** Nếu có thể, dùng matched AB/BA blocks; nếu không, báo independent samples.

5. **Kiểm độ tin cậy.** Median, p90, MAD, thermal drift, missing samples, A/A control và uncertainty khi phù hợp.

6. **Kiểm correctness/guardrails.** Không mất note, không lộ account, không lỗi migration, write path không hồi quy.

7. **Kết luận có giới hạn.** Cải thiện, hồi quy hoặc chưa đủ bằng chứng trên đúng thiết bị/điều kiện.

### Một decision record mẫu

```text
Decision: NOT YET APPROVED
Why:
  Illustrative samples suggest lower median TTFD
  No actual APK/device trace evidence provided yet
  Write path and migration guardrails not measured
Next verification:
  Run Macrobenchmark on physical device
  Validate app-ready marker and 50 note results
  Repeat with stable fixture and balanced blocks
  Review tails, A/A drift, and data correctness
```

Đây là **decision record mẫu cho dữ liệu giả**, không phải quyết định thực tế về sản phẩm đang triển khai.

## 39. Checklist trước khi công bố tối ưu

- [ ] Câu hỏi đo và metric chính được viết trước khi chạy.
- [ ] Metric đo hành vi người dùng, không chọn metric dễ đẹp.
- [ ] Baseline A và Optimized B có commit/APK hash rõ.
- [ ] Hai build cùng compilation mode, Baseline Profile policy, ABI và target config.
- [ ] Build đo phù hợp Macrobenchmark, không debuggable/không attach debugger.
- [ ] Cùng thiết bị, API, refresh rate, animation scale, locale/font scale.
- [ ] Battery/charging, thermal và background tasks được kiểm hoặc báo.
- [ ] Offline/network conditions đúng protocol và giống A/B.
- [ ] Fixture 2.000 notes deterministic được assert count/IDs/order.
- [ ] Cùng account A và cùng quyền với note, không trộn dữ liệu account khác.
- [ ] Cùng startupMode COLD và đúng màn Home cho mọi iteration.
- [ ] `ReportDrawnWhen`/fully drawn marker không báo trước 50 notes ready.
- [ ] Không trộn metric TTID với TTFD trong cùng cột.
- [ ] Có đủ repetitions và raw per-iteration data.
- [ ] Warmup/caches/ART compilation được ghi nhận.
- [ ] Paired blocks có thật nếu dùng paired delta/paired bootstrap.
- [ ] AB/BA/randomized ordering kiểm soát drift khi có thể.
- [ ] Không bỏ outlier hợp lệ hoặc failed runs mà không báo.
- [ ] Có quy tắc quantile/MAD/summary nhất quán.
- [ ] TTFD median, p90, MAD được báo theo ms.
- [ ] Có tỷ lệ cải thiện, mẫu gốc và độ bất định phù hợp.
- [ ] A/A protocol không tạo chênh lệch giả đáng kể.
- [ ] Đã xem samples theo thứ tự để phát hiện thermal drift.
- [ ] Có kiểm migration fresh install và upgrade path.
- [ ] Index/query plan được kiểm, không giả định index luôn có lợi.
- [ ] Không đổi chức năng: 50 note đúng, thứ tự và nội dung đúng.
- [ ] Room/outbox/WorkManager correctness vẫn được kiểm.
- [ ] Write/update/delete path không hồi quy vượt budget.
- [ ] Scroll jank/memory guardrails được xem nếu tối ưu ảnh hưởng.
- [ ] Có ít nhất một lượt đo thiết bị vật lý phù hợp use case.
- [ ] Nếu nhiều thiết bị, báo results per device.
- [ ] Có report đủ device/build/metric/fixture/exclusions/raw artifacts.
- [ ] Kết luận phân biệt dữ liệu đo thật với số liệu minh họa.
- [ ] Không xem STEP 4 viết Markdown là đã hoàn thành STEP 6 QA hoặc benchmark production.

## 40. Ghi nhớ

- **Một lần nhanh hơn không đủ chứng minh tối ưu.** Đo lặp nhiều lần trong cùng điều kiện và giữ raw results.
- **TTID khác TTFD.** Dùng metric đúng với lúc người dùng thật sự sử dụng được danh sách ghi chú.
- **Thay một biến ở mỗi thí nghiệm**, trong khi giữ build/profile/compilation/dữ liệu/thiết bị/thermal giống nhau.
- **Cold process không đồng nghĩa mọi cache đều cold**; ghi rõ giao thức đo.
- **Median đánh giá trung tâm, p90 đánh giá tail, MAD đánh giá phân tán**; đọc chung thay vì chọn một số đẹp.
- **Hiệu hai median không luôn bằng median của paired deltas**; paired analysis đòi matched blocks có thật.
- **12 cặp số trong bài là dữ liệu giả.** Median A 752 ms, B 683 ms, giảm 69 ms (~9,18%), paired median delta 69,5 ms; không phải số benchmark được chạy.
- **Bootstrap/A/A giúp đánh giá độ tin cậy**, nhưng không thay thêm observations thật hoặc sửa một protocol sai.
- **Outlier hợp lệ là dữ liệu**, không xóa vì trái kỳ vọng; failed run cũng phải báo cáo.
- **Index có thể cải thiện đọc và làm tăng chi phí ghi/migration.** Tối ưu hiệu năng phải giữ dữ liệu và chức năng đúng.
- **Không kết luận từ một máy cho mọi thiết bị**; báo kết quả theo nhóm máy và scenario khi cần.
- **Báo cáo tái lập được phải có build hash, fixture, điều kiện, metric, samples, phương pháp và giới hạn**.
- **Quyết định “chưa đủ bằng chứng” là kết quả hợp lệ** khi dữ liệu không đủ hoặc guardrails chưa được kiểm.

### Tài liệu tham khảo chính thức

- [Android Developers — Benchmark your app](https://developer.android.com/topic/performance/benchmarking/overview): tổng quan đo hiệu năng và chọn công cụ.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo startup/jank và điều kiện target app.
- [Android Developers — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-write): `MacrobenchmarkRule`, `measureRepeated`, iterations và setup.
- [Android Developers — Benchmark metrics](https://developer.android.com/topic/performance/benchmarking/metrics): startup/frame metrics và cách đọc kết quả.
- [Android Developers — Microbenchmark overview](https://developer.android.com/topic/performance/benchmarking/microbenchmark-overview): `BenchmarkRule` và warmup/measurement.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): điều kiện compilation/profile cần giữ nhất quán.
- [Android Developers — App startup time](https://developer.android.com/topic/performance/vitals/launch-time): TTID/TTFD và fully drawn signal.
- [Android Developers — Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance): tối ưu Compose, frame và trace.
- [Android Developers — Performance tracing](https://developer.android.com/topic/performance/tracing): trace khi tìm bottleneck.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): thiết kế database/index, migration và DAO.
- [SQLite — Query Planner](https://www.sqlite.org/queryplanner.html): index, sort, query plan; xác minh trên dữ liệu thật.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền có thể tác động môi trường đo.
- [Android Developers — Android Vitals](https://developer.android.com/topic/performance/vitals): hiệu năng và chất lượng trên người dùng thật.
