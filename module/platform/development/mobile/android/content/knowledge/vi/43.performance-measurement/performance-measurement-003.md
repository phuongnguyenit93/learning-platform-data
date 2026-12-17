# Đo cuộn danh sách ghi chú và phân tích khung hình chậm

Danh sách ghi chú của ứng dụng Android hiển thị nhanh khi chỉ có 20 mục, nhưng bắt đầu **khựng một nhịp** khi người dùng cuộn qua hàng nghìn ghi chú. Nhà phát triển nghi ngờ `LazyColumn`, trong khi sự cố thực tế có thể nằm ở việc định dạng ngày quá tốn CPU, decode ảnh trong từng hàng, phát quá nhiều bản cập nhật `Flow`, truy vấn Room trên main thread, garbage collection, hoặc GPU phải xử lý hiệu ứng hiển thị đắt tiền. **Cảm giác cuộn chậm là triệu chứng; cần đo thời gian của từng khung hình và phân tích trace trước khi tối ưu.**

Bài học thuộc chương **Đo hiệu năng** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**, dùng Kotlin và Jetpack Compose, ViewModel/StateFlow, Room, Paging và WorkManager để xây dựng sổ tay offline-first. Trọng tâm là **đo cuộn danh sách ghi chú và phân tích khung hình chậm** bằng **Jetpack Macrobenchmark, FrameTimingMetric, Android Studio/Perfetto, FrameTimeline**; sau đó lựa chọn một thay đổi nhỏ, đo lại và giải thích kết quả có bằng chứng.

> **Điều cần nhớ:** Một bài benchmark phải nói rõ **đo hành vi nào, bằng build và thiết bị nào, dữ liệu nào, cách cuộn nào, metric nào và so với baseline nào**. Không có số liệu từ thiết bị thực thì không được tuyên bố ứng dụng đã đạt mục tiêu hay đã được tăng tốc.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích pipeline tạo khung hình: input → UI thread/recomposition → layout/draw → RenderThread/GPU → SurfaceFlinger → hiển thị.
2. Tính **khoảng cách danh nghĩa giữa các frame** ở 60 Hz, 90 Hz và 120 Hz, đồng thời biết đây không phải phép đo hoàn chỉnh về jank.
3. Phân biệt **frame duration**, **CPU frame duration**, **frame overrun**, **frame deadline** và cảm nhận người dùng.
4. Đọc P50/P90/P95/P99 của `FrameTimingMetric` mà không cộng hoặc lấy trung bình percentile sai.
5. Giải thích dấu âm/dương của `frameOverrunMs` và giới hạn API của metric này.
6. Xây dựng fixture **1.000 ghi chú cố định** trong Room để đo list đã tải, không nhầm startup hoặc network với scroll.
7. Thiết kế một `LazyColumn` có `key`/`contentType` hợp lệ, không dùng index làm identity.
8. Bật `testTagsAsResourceId` để UI Automator tìm được list trong một macrobenchmark.
9. Thiết lập macrobenchmark **ngoài process ứng dụng** và một app target giống release, không debuggable.
10. Viết bài đo `FrameTimingMetric` chỉ bao quanh thao tác cuộn.
11. Chọn compilation/startup mode có chủ đích và cố định trong so sánh.
12. Thu thập lặp lại nhiều lần, kiểm soát nhiệt độ, tần số màn hình, pin và nhiễu hệ thống.
13. Mở trace từng iteration, tìm slow/janky frames trên Expected/Actual Frame Timeline.
14. Liên hệ khung hình chậm với các slice UI thread, RenderThread, GPU, Compose composition/layout/prefetch và Room.
15. Phân biệt **Compose recomposition nhiều lần** với **recomposition gây tốn thời gian**.
16. Sử dụng composition tracing/JankStats đúng mục đích và không đo overhead của công cụ như kết quả sản phẩm.
17. Khoanh vùng root cause bằng giả thuyết có thể kiểm chứng thay vì thay nhiều kỹ thuật tối ưu cùng lúc.
18. Kiểm thử cải thiện từ ổn định `key`, `contentType`, tính toán/format trong item, ảnh, Paging và state reads.
19. Phân biệt chậm vì dữ liệu/thiết bị với lỗi Java/Kotlin crash, ANR hoặc sync nền.
20. Thiết kế kiểm thử hồi quy performance và functional correctness sau khi tối ưu.
21. Viết báo cáo baseline/after có sample size, P95/P99, jank, thiết bị/build/dataset và giới hạn.
22. Không báo PASS cho metric hoặc test thực tế chưa chạy.

## 2. Tình huống mẫu và dữ liệu cố định

Ứng dụng **Notebook** hiển thị danh sách ghi chú của một tài khoản. Mỗi hàng có tiêu đề, đoạn trích, thời gian cập nhật, biểu tượng đồng bộ và tùy chọn nhấn để mở.

| Thành phần | Fixture bài học | Ghi chú |
| --- | --- | --- |
| Package giả định | `com.example.notebook` | Không phải tên package thực của người học. |
| Account | `user-a` | Mọi truy vấn được scope đúng tài khoản. |
| Tập dữ liệu chuẩn | **1.000 ghi chú** | Seed trước khi đo, không sinh ngay trong thao tác cuộn. |
| IDs | `note-0001` đến `note-1000` | Ổn định, duy nhất, dùng làm item key. |
| Nội dung | Tiêu đề 20–40 ký tự, body 100–300 ký tự | Phân phối cố định; không random mỗi iteration. |
| Cập nhật | Timestamp cố định | Tránh thay đổi sort order giữa các lần chạy. |
| Trạng thái đồng bộ | 800 synced, 200 pending | Giả định dùng để có hai kiểu badge. |
| Ảnh đính kèm | **Không có** trong baseline chính | Tách testcase có ảnh riêng để tìm nguyên nhân. |
| Mạng | Tắt hoặc backend giả không phát dữ liệu mới | Tránh network/paging ngoài ý muốn. |
| WorkManager | Không có tác vụ sync hoạt động trong lượt đo chuẩn | Có testcase tranh chấp tài nguyên riêng. |
| Màn hình | List đã load xong; nhìn thấy phần đầu | Startup/load không lẫn scroll. |
| Thiết bị | Ví dụ Pixel test API 35, 60 Hz | Chỉ là **fixture dự kiến**, phải điền thiết bị thật khi chạy. |
| Thao tác | 3 lần fling xuống mỗi iteration | Giữ gesture và starting position nhất quán. |
| Repetitions | Ví dụ 10 iterations | Số vòng gợi ý, không phải kết quả đo sẵn. |

**Chú ý:** Nếu có 1.000 ghi chú nhưng `LazyColumn` chỉ compose các item trong viewport và vùng prefetch, đó là virtualization mong muốn. Không được kết luận “1.000 ghi chú = 1.000 hàng đang được render” hoặc suy chi phí vẽ tuyến tính theo toàn bộ tập mà chưa đo.

### 2.1. Ba luồng cần phân biệt

- **S0 — Cuộn dữ liệu đã có:** Room đã seed, `Flow` đã emit danh sách, app đã render list. **Đây là mục tiêu chính.**
- **S1 — Tải thêm trang:** Khi dùng Paging, tới ranh giới trang sẽ có load trạng thái/DB và placeholder. Đo riêng nếu hành vi đó là rủi ro của sản phẩm.
- **S2 — Cuộn khi đồng bộ nền:** WorkManager/Room liên tục cập nhật 200 pending items. Đo riêng sau khi S0 ổn để phân biệt CPU/DB contention với Compose row cost.

Trong các bảng ở bài này, **S0, S1 và S2 là testcase độc lập** nếu không có lời mô tả chuỗi cụ thể.

## 3. Thế nào là một khung hình và tại sao cuộn bị giật?

Khi người dùng vuốt danh sách, hệ thống cần liên tục tạo frames. Nếu một frame không sẵn sàng đúng thời điểm được dự kiến hiển thị, motion có thể bị lặp frame hoặc bỏ nhịp; người dùng thấy **jank**.

```mermaid
flowchart LR
    INPUT["Touch / fling input"] --> MAIN["Main/UI thread<br/>Compose state - composition - measure/layout"]
    MAIN --> DRAW["Draw commands"]
    DRAW --> RENDER["RenderThread / GPU"]
    RENDER --> SF["SurfaceFlinger / display"]
    DB["Room / Paging / Flow"] -. "State updates" .-> MAIN
    BG["WorkManager / image decode / GC"] -. "Resource competition" .-> MAIN
```

### 3.1. Các bước có thể chồng lấp

Render pipeline được **pipelined**, CPU và GPU có thể thực hiện công việc của các frame khác nhau cùng lúc. Vì vậy không được lấy `time in UI thread + time in RenderThread + GPU time` rồi coi đó luôn là tổng frame latency. Cần xem **frame-specific timeline và deadline**.

### 3.2. Chậm ở đâu?

| Khu vực | Dấu hiệu có thể gặp | Bằng chứng cần |
| --- | --- | --- |
| Main/UI thread | Composition, measure/layout, format, sort hoặc DB blocking lâu. | Trace slices/main thread scheduling. |
| RenderThread/GPU | Nhiều draw commands, blur/shadow/overdraw, texture upload. | RenderThread/GPU/FrameTimeline tracks. |
| Garbage collection | Frame trễ gần GC pause và allocation spikes. | Trace GC + allocation; đối chiếu thời gian. |
| Room/Flow | State emission lớn, sort/query hoặc invalidation bất thường. | Trace Room/DAO/Flow + event timing. |
| Image pipeline | Decode thumbnail/texture upload ngay lúc item vào viewport. | Image loading traces, memory/CPU/GPU. |
| System contention | Background tasks, thermal throttling, CPU scheduling. | System trace, frequency/thermal/context. |

Không kết luận “Compose chậm” chỉ vì timeline có các slice Compose; đó là công việc bình thường của hệ thống UI.

## 4. Ngân sách thời gian theo refresh rate

Tần số làm tươi `f` (Hz) cho khoảng cách thời gian **danh nghĩa** giữa hai lần refresh:

\[
T_{\mathrm{refresh}} = \frac{1000}{f}\ \mathrm{ms}
\]

| Refresh rate | Khoảng cách danh nghĩa giữa frames | Hệ quả thực tế |
| ---: | ---: | --- |
| 60 Hz | **16,67 ms** | Một frame hoàn tất sát deadline có rất ít dư địa. |
| 90 Hz | **11,11 ms** | Ít thời gian mỗi nhịp hơn 60 Hz. |
| 120 Hz | **8,33 ms** | Phát hiện các thao tác từng đủ nhanh ở 60 Hz nhưng có thể chậm ở 120 Hz. |

**Đây là phép chia danh nghĩa, không phải test pass/fail tuyệt đối.** Android có thể thay đổi refresh rate, pipeline có nhiều giai đoạn, và scheduler đặt deadline theo từng frame. Một `frameDurationCpuMs=12` trên thiết bị 60 Hz **không** tự chứng minh frame on-time; một `frameDurationCpuMs=18` **không** tự xác định frame bị rơi bao nhiêu lần nếu chưa thấy deadline/frame overrun. Dùng `frameOverrunMs`/FrameTimeline khi có.

### 4.1. Hai phép tính minh họa

- 60 Hz: `1000 ÷ 60 = 16,666... ms` → viết **16,67 ms**.
- 120 Hz: `1000 ÷ 120 = 8,333... ms` → viết **8,33 ms**.

Nếu hai máy có cùng `P95 frameDurationCpuMs=10 ms`, trải nghiệm **không nhất thiết tương đương**, vì pipeline, GPU, scheduling và refresh rate khác nhau.

### 4.2. Adaptive refresh rate

Thiết bị có thể chuyển đổi 60/90/120 Hz tùy cài đặt hệ thống, tương tác, nội dung và chính sách pin. Khi đo baseline/after, ghi lại refresh rate hoặc display mode thực và **giữ như nhau**. Không so P95 trực tiếp giữa hai chế độ khác nhau rồi khẳng định do patch Kotlin.

## 5. Đọc đúng metric: frame duration và frame overrun

**`FrameTimingMetric`** của Jetpack Macrobenchmark đo frame timing trong journey như cuộn `LazyColumn`. Hai nhóm chính:

- **`frameDurationCpuMs`:** thời gian CPU tham gia dựng frame ở app UI thread và RenderThread. Nó **không** phải toàn bộ wall-clock time cho frame tới lúc present.
- **`frameOverrunMs`:** mức frame hoàn tất so với deadline được hệ thống đặt; **dương** nghĩa vượt deadline (dấu hiệu frame jank), **âm** nghĩa còn dư địa, **0** nghĩa sát deadline. Metric này **chỉ khả dụng từ Android 12 / API 31** trở lên.

Android Developers cung cấp phân phối **P50/P90/P95/P99** cho các metric này; P95/P99 đặc biệt hữu ích để tìm các frames tệ nhất trong khi cuộn.

### 5.1. Đừng nhầm các con số

| Metric | Ví dụ minh họa | Diễn giải đúng |
| --- | ---: | --- |
| `frameDurationCpuMs P50` | 4,0 ms | 50% mẫu frames có thời gian CPU không vượt 4 ms (theo cách percentile của công cụ). |
| `frameDurationCpuMs P95` | 12,0 ms | 95% frames ở mức không vượt 12 ms; 5% đuôi còn lại có thể tệ hơn. |
| `frameDurationCpuMs P99` | 24,0 ms | Đuôi frame chậm cần điều tra; không tự suy frame đã missed deadline. |
| `frameOverrunMs P95` | +3,0 ms | Tail frame vượt deadline 3 ms ở percentile này, cho thấy jank. |
| `frameOverrunMs P50` | -7,0 ms | Typical frame còn 7 ms dư địa so với deadline. |

**Giá trị trong bảng là ví dụ sư phạm, không phải benchmark đã chạy.**

### 5.2. Phân biệt tỷ lệ janky frames

Một tỷ lệ có thể tính:

\[
\mathrm{JankRate} = \frac{\text{số frame bị hệ thống đánh dấu janky}}{\text{tổng số frame đủ điều kiện đo}}\times100\%
\]

Ví dụ **nếu** có 30 frames bị đánh dấu janky trong tổng 600 frame thì:

\[
30/600 \times 100\% = 5\%
\]

Không lấy `P95 frameOverrunMs` chia cho 16,67 ms để suy `jankRate`. Percentile biểu diễn **phân phối timing**, còn jank rate cần **cờ jank/per-frame data** hoặc metric có định nghĩa tương ứng. Không tự suy 5% jank chỉ vì P95 vừa dương: có thể có tie/discrete distribution, nhiều refresh modes và hệ thống định nghĩa jank riêng.

### 5.3. Không lấy trung bình các percentile

Nếu hai iterations có `P95=10` và `P95=30`, phép tính `(10+30)/2=20` **không bằng P95 của toàn bộ frames hợp nhất** trừ những điều kiện dữ liệu đặc biệt. Khi báo cáo:

- Dùng số percentile mà Macrobenchmark xuất ra cho run cụ thể.
- Nếu cần tổng hợp nhiều runs, giữ **raw per-frame values** hoặc phân tích phân phối với phương pháp được mô tả.
- Nếu chỉ có per-run P95, có thể báo **median of run P95** như một chỉ tiêu phụ, và **gọi đúng tên nó**.
- Không cộng P95 và P99 thành “tổng thời gian chậm”.

## 6. Đặt câu hỏi đo được thay vì nói “app lag”

Một yêu cầu đo hiệu năng tốt:

> “Trên thiết bị D/API 35/60 Hz, build release-like A và dataset cố định 1.000 ghi chú của account A, sau khi list tải xong, đo 10 lần mỗi lần thực hiện ba fling xuống. So `frameOverrunMs P95/P99`, `frameDurationCpuMs P95/P99` và trace của frames bị trễ giữa baseline và bản tối ưu.”

Yêu cầu chưa đủ:

> “Bấm vào app rồi xem có mượt không.”

### 6.1. Tách ba loại độ trễ

| Kỹ năng đo | Tương tác | Metric/Oracle |
| --- | --- | --- |
| Startup | Chạm icon app → frame/ready | `StartupTimingMetric` và TTID/TTFD tùy yêu cầu. |
| List initial load | Navigation → Room/Flow list sẵn sàng | Trace/custom spans/end-to-end readiness. |
| **List scroll** | Fling khi list đã sẵn sàng | **FrameTimingMetric** + FrameTimeline. |

Một bài cuộn không nên vô tình **chỉ đo startup** hoặc **chỉ đo thời gian Room query đầu tiên** rồi kết luận `LazyColumn` chậm. Các hiện tượng có thể liên quan, nhưng cần tách riêng trước rồi kiểm thử combined scenario sau.

## 7. Kế hoạch đo: baseline → trace → patch → đo lại

```mermaid
flowchart TD
    A["Chốt dataset, device, build và scroll script"] --> B["Chạy baseline nhiều lần"]
    B --> C["Xem P50/P90/P95/P99 và trace chậm"]
    C --> D{"Bottleneck có bằng chứng?"}
    D -- Chưa --> E["Thêm trace/an toàn, thử giả thuyết hẹp"]
    E --> C
    D -- Có --> F["Sửa một nguyên nhân"]
    F --> G["Chạy lại cùng test fixture"]
    G --> H{"Tail frame + correctness tốt hơn?"}
    H -- Có --> I["Ghi report và regression gate"]
    H -- Không --> J["Revert/điều tra lại; không tự tuyên bố tối ưu"]
    J --> C
```

### 7.1. Thứ tự test tối thiểu

1. Kiểm tra build/fixture để **không đo sai tính năng**.
2. Benchmark baseline với metrics + traces.
3. Chọn 1–3 frames chậm điển hình (không chỉ một outlier).
4. Truy các slices ở cùng thời điểm CPU/GPU/Compose/Room.
5. Đặt một giả thuyết cụ thể (ví dụ format ngày trong mỗi item).
6. Sửa **một biến** và chạy lại.
7. Kiểm tra tương quan cải thiện qua nhiều iterations/devices.
8. Chạy functional regression (đúng note, scroll position, account isolation, offline).
9. Viết báo cáo với số đo thật và những giới hạn.
10. Nếu chưa có benchmark data → ghi `NOT RUN`, không dựng số.

## 8. Chọn thiết bị và môi trường đo

Android Developers khuyến nghị dùng **điện thoại vật lý** cho các số liệu benchmark mang ý nghĩa trải nghiệm người dùng. Emulator vẫn hữu ích để **thử script và UI Automator**, nhưng hiệu năng phụ thuộc CPU/GPU/tải máy host và không đại diện để so sánh release.

### 8.1. Một checklist trước khi chạy

| Yếu tố | Vì sao quan trọng | Cách cố định |
| --- | --- | --- |
| Thiết bị | Chip, bộ nhớ, thermal khác nhau. | Dùng cùng máy baseline/after. |
| Android API | FrameTimeline và pipeline khác. | Ghi phiên bản và build. |
| Refresh rate | 60/90/120 Hz khác deadline. | Chốt chế độ và ghi nhận. |
| Build variant | Debug và release khác compiler/R8. | Benchmark profileable, non-debuggable, release-like. |
| Compilation mode | JIT/AOT/Baseline Profile ảnh hưởng timing. | Cố định `CompilationMode`. |
| Nhiệt | Throttling làm P95/P99 xấu khi máy nóng. | Cho máy ổn định, xen kẽ runs. |
| Pin/charger | Power policy có thể đổi CPU/GPU mode. | Ghi pin/nguồn; giữ điều kiện. |
| Animations | Mở tắt animation ảnh hưởng timing. | Giữ cấu hình nhất quán. |
| Network | RemoteMediator/WorkManager làm nhiễu. | Tắt/giả lập theo S0. |
| Account/Room | Dữ liệu và sort thay đổi gây work khác. | Seed cùng notes và timestamps. |
| Màn hình/font scale | Số item/độ cao mỗi hàng khác nhau. | Giữ độ phân giải, fontScale, display size. |
| Background apps | Tranh CPU/disk/GPU và GC. | Hạn chế nhiễu, ghi bối cảnh. |
| Trace tooling | Method/recomposition tracing có overhead. | Chế độ benchmark chuẩn trước; tracing sâu riêng. |

### 8.2. Device matrix tối thiểu

- **D1:** Thiết bị trung bình, 60 Hz hoặc chế độ cố định phù hợp với đối tượng người dùng chính.
- **D2:** Thiết bị refresh rate cao, ví dụ 120 Hz, để kiểm tra deadline ngắn hơn.
- **D3:** Thiết bị ít RAM/CPU yếu nếu ứng dụng nhắm nhóm này.
- **D4:** Tablet/large screen nếu màn hình có nhiều cột/chiều rộng khác; số item trong viewport thay đổi.

**Không gộp tất cả thiết bị thành một P95 duy nhất** rồi cho rằng đó là hiệu năng “trung bình Android”. Mỗi thiết bị/refresh/dataset là một distribution khác.

## 9. Tạo fixture Room đại diện và lặp lại được

App offline-first dùng Room làm nguồn hiển thị. Để tách vấn đề cuộn, cần seed dữ liệu **trước** `measureBlock`, tốt nhất thông qua test-only setup rõ và an toàn (không làm ảnh hưởng dữ liệu production).

### 9.1. Entity và DAO cho sổ tay giả

```kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"],
    indices = [Index(value = ["accountId", "updatedAtMillis"])]
)
data class NoteEntity(
    val accountId: String,
    val id: String,
    val title: String,
    val preview: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtMillis DESC, id DESC
        """
    )
    fun observeNotes(
        accountId: String
    ): Flow<List<NoteEntity>>
}

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDb : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

**`version=1` dành cho DB demo mới**, không áp vào app đã phát hành. Trong project thật phải dùng schema/migrations hiện hành, không chạy destructive migration hoặc seed test vào user database.

### 9.2. Sinh 1.000 bản ghi deterministic

```kotlin
fun benchmarkNote(index: Int): NoteEntity {
    require(index in 1..1000)

    val id = "note-" + index.toString().padStart(4, '0')
    val title = "Kế hoạch tuần " + id
    val preview = (
        "Nội dung thử nghiệm của ghi chú " +
        id + ". "
    ).repeat(5)

    return NoteEntity(
        accountId = "user-a",
        id = id,
        title = title,
        preview = preview,
        updatedAtMillis = 1_768_000_000_000L - index,
        pendingSync = index <= 200
    )
}
```

Đây là fixture: timestamp và text là **giả**, không có người dùng thật. Muốn xây dữ liệu gần sản phẩm hơn, cố định phân phối title, preview length, emoji/CJK, số badge, attachments/thumbnail sizes và tỷ lệ trạng thái — nhưng không thay đổi giữa baseline và after.

### 9.3. Seed ngoài vùng đo

```kotlin
import androidx.room.withTransaction

suspend fun seedForBenchmark(db: NotebookDb) {
    db.withTransaction {
        val dao = db.noteDao()
        // Ví dụ đơn giản; production fixture có thể
        // dùng DAO insertAll để giảm thời gian seed.
        for (index in 1..1000) {
            dao.upsert(benchmarkNote(index))
        }
    }
}
```

Điểm quan trọng: **không gọi seed ngay trong body `LazyColumn`, trong `measureBlock` hoặc mỗi recomposition**. Nếu seed gây 1.000 invalidation/update trong lúc cuộn, bài đo chuyển thành S2, không còn là S0. Test setup phải xác minh Room có đúng 1.000 notes và list đã hiển thị đủ sẵn sàng trước khi đo.

### 9.4. Phạm vi xác thực và quyền

Nếu app thật có hai tài khoản, fixture phải truy vấn theo `accountId`. Không dùng note production của user khác để tạo 1.000 rows; dữ liệu test phải thuộc tài khoản test, được dọn đúng scope. Benchmark có thể dùng build variant riêng với fixture injection nhưng phải giữ đường UI/DAO/Compose gần release.

## 10. Compose `LazyColumn`: baseline đúng hợp đồng

Ví dụ tối giản gồm NoteItem UI, item key và content type. Nhờ content type, Compose có thể tái sử dụng composition slots hợp lý giữa các hàng cùng cấu trúc.

```kotlin
data class NoteSummary(
    val id: String,
    val title: String,
    val preview: String,
    val updatedLabel: String,
    val pendingSync: Boolean
)

@Composable
fun NoteList(
    notes: List<NoteSummary>,
    onOpen: (String) -> Unit
) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .testTag("notes_list")
    ) {
        items(
            items = notes,
            key = { note -> note.id },
            contentType = { "note" }
        ) { note ->
            NoteRow(
                note = note,
                onClick = { onOpen(note.id) }
            )
        }
    }
}

@Composable
fun NoteRow(
    note: NoteSummary,
    onClick: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(16.dp)
    ) {
        Text(note.title, maxLines = 1)
        Text(
            note.preview,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
        Text(note.updatedLabel)
        if (note.pendingSync) {
            Text("Chờ đồng bộ")
        }
    }
}
```

Để biên dịch đoạn minh họa trong project Compose cần imports thích hợp: `androidx.compose.foundation.*`, `foundation.layout.*`, `foundation.lazy.LazyColumn`, `foundation.lazy.items`, `material3.Text`, `runtime.Composable`, `ui.Modifier`, `ui.platform.testTag`, `ui.text.style.TextOverflow` và `ui.unit.dp`. Các hàm trên **chưa có DI/ViewModel/Room wiring**; đây là UI example dùng để thảo luận đo đạc và tối ưu, không phải toàn bộ ứng dụng.

### 10.1. Không lấy position làm item identity

Anti-pattern:

```kotlin
LazyColumn {
    itemsIndexed(notes, key = { index, _ -> index }) {
        _, note ->
        NoteRow(note, onClick = { onOpen(note.id) })
    }
}
```

Nếu Room `Flow` đưa một note mới lên đầu danh sách, index của nhiều item đổi; state có thể đi theo vị trí thay vì note. Dùng **ID ổn định, duy nhất trong danh sách**; nếu có nhiều accounts lẫn một list, key nên bao gồm owner/account theo schema, hoặc mô hình hóa UI chỉ chứa một account.

### 10.2. Một loại item hay nhiều loại?

Nếu list gồm note, section header và sync banner, dùng `contentType` tương ứng:

```kotlin
sealed interface ListEntry {
    data class NoteItem(
        val note: NoteSummary
    ) : ListEntry

    data class Header(
        val id: String,
        val label: String
    ) : ListEntry
}

// Trong LazyColumn thực:
// items(
//     items = entries,
//     key = { entry -> ... stable primitive key ... },
//     contentType = { entry ->
//         when (entry) {
//             is ListEntry.NoteItem -> "note"
//             is ListEntry.Header -> "header"
//         }
//     }
// ) { entry -> ... }
```

`contentType` giúp reuse tương thích cấu trúc, không phải chỉ thị “không recompose”. `key` phải là giá trị duy nhất và saveable qua Bundle (thường String/Long), đừng dùng `hashCode()`/random key thay mỗi lần recompose.

## 11. Những thao tác khiến benchmark đo sai tính năng

| Sai lầm | Tại sao sai | Cách tránh |
| --- | --- | --- |
| Đo debug build | Debug flag, tooling và compiler overhead khác release. | Dùng benchmark/release-like non-debuggable. |
| Seed Room trong measureBlock | Đang đo cả insert/query/invalidations. | Seed trước, xác minh 1.000 items ready. |
| Mỗi iteration cuộn từ vị trí khác | Khác rows/scroll length và cache. | Reset đầu list hoặc restart được kiểm soát. |
| Data random khác lần | Khác title, badge, height và ảnh. | Dùng fixture có ID/timestamp/content cố định. |
| Bật sync WorkManager trong baseline S0 | CPU/DB/network cạnh tranh. | Đo S2 riêng. |
| Một lần fling thủ công rồi kết luận | Sample ít và gesture không nhất quán. | Macrobenchmark nhiều iterations. |
| Chạy emulator rồi so chip di động | Host machine ảnh hưởng kết quả. | Physical device cho kết luận sản phẩm. |
| Đo khi máy quá nóng | Thermal throttling làm méo P95/P99. | Kiểm soát nhiệt, warmup, lặp lại. |
| Sửa code và thay dataset cùng lúc | Không biết cải thiện từ đâu. | One-variable-at-a-time. |
| Dùng `Thread.sleep(5000)` không kiểm readiness | Có thể list chưa load hoặc đã idle lâu thừa. | Đồng bộ theo UI marker/condition. |
| Chỉ nhìn average FPS | Bỏ sót tail frame trễ nghiêm trọng. | P95/P99, frame overrun, trace. |
| Đếm recompositions rồi suy jank | Một recomposition rất rẻ hoặc ít lần nhưng rất nặng. | Đo duration và tương quan frame. |

Một benchmark là **thực nghiệm**, không chỉ là test JUnit có tên `scroll`.


## 12. Cho UI Automator truy cập `testTag` của Compose

Macrobenchmark chạy **ngoài process ứng dụng**. Nó dùng UI Automator để điều khiển list, không truy cập trực tiếp `ViewModel`, `LazyListState` hay `NavController` của app.

`Modifier.testTag("notes_list")` trong Compose **không tự động** làm UiAutomator tìm được `By.res("notes_list")`. Cần bật property `testTagsAsResourceId` ở một parent của list:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId

@Composable
fun NotebookScreenForBenchmark(
    notes: List<NoteSummary>,
    onOpen: (String) -> Unit
) {
    Column(
        modifier = Modifier.semantics {
            testTagsAsResourceId = true
        }
    ) {
        // Test-only readiness contract: marker hiển thị
        // sau khi app thực sự load xong 1.000 note.
        if (notes.size == 1000) {
            Text(
                text = "1.000 ghi chú",
                modifier = Modifier.testTag("notes_ready")
            )
        }

        NoteList(
            notes = notes,
            onOpen = onOpen
        )
    }
}
```

**Ví dụ chỉ để minh họa readiness.** Trong app thực, điều kiện `notes.size == 1000` không đồng nghĩa mọi trường hợp business đã load xong (ví dụ Paging có loaded count/total count khác nhau). Nên định nghĩa test-only indicator phản ánh **trạng thái data-ready có thật** của fixture. Không nhúng “luôn hiển thị 1.000 ghi chú” vào màn hình production bất kể dữ liệu thực tế.

### 12.1. Vì sao `By.res("notes_list")` hoạt động?

Khi `testTagsAsResourceId=true`, Compose có thể phơi `testTag` dưới dạng resource-name semantic mà UiAutomator nhận qua `By.res`. Đây là **interoperability** của Compose và UI Automator. Thử kiểm tra list thật trên device trước khi thu metric; nếu UI Automator không tìm thấy, benchmark phải **FAIL/NOT RUN**, không coi measurement im lặng là một lượt cuộn thành công.

### 12.2. Không dùng `By.text("Kế hoạch tuần")` để tìm list

Một title có thể lặp, bị truncate, dịch ngôn ngữ hoặc không xuất hiện ở viewport hiện tại. Tìm chính list container bằng tag ổn định, thao tác cuộn trên nó, không dựa vào tên một ghi chú cụ thể.

## 13. Thiết lập module Macrobenchmark riêng

Android Developers hướng dẫn tạo một **Benchmark module** qua Android Studio. Module này là test app/runner riêng, dùng `com.android.test`, chạy ngoài target app process và đo hành vi qua UI Automator.

### 13.1. Sơ đồ trách nhiệm

```text
:app
    App Kotlin + Compose + Room
    buildType benchmark ≈ release, debuggable=false
    manifest cho phép profileable
    chứa fixture/test-ready hook phù hợp

:macrobenchmark
    com.android.test
    AndroidJUnitRunner + MacrobenchmarkRule
    FrameTimingMetric
    UI Automator tìm notes_list và fling
    lưu metrics JSON + Perfetto trace
```

Không nhét `MacrobenchmarkRule` vào `src/test` của app rồi chạy trên JVM; đây là **instrumented device benchmark** với kiến trúc process riêng.

### 13.2. App target phải tương tự release

Ví dụ cấu hình Kotlin Gradle DSL trong module `:app`:

```kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            // Các cấu hình R8/signing thực tế của app.
        }

        create("benchmark") {
            initWith(getByName("release"))
            signingConfig =
                signingConfigs.getByName("debug")
            isDebuggable = false
            matchingFallbacks += listOf("release")
        }
    }
}
```

Đoạn là **phần cấu hình mẫu chèn vào `android { }` hiện có**, không phải tệp `build.gradle.kts` hoàn chỉnh. Nếu bản release có minification, baseline nên giữ minification tương ứng; `debuggable=false` quan trọng để tránh overhead debug. `profileable` cho phép hệ thống profiling với app không debuggable.

Trong manifest cho build benchmark/test theo chính sách dự án:

```xml
<application ...>
    <profileable android:shell="true" />
</application>
```

Đây là XML **minh họa phần tử bên trong manifest**, không phải một manifest XML có thể build độc lập. Đảm bảo namespace/import tools/manifest merge đúng project và giữ privacy/security của release; profiler có quyền truy cập hệ thống phù hợp trong môi trường kiểm soát.

### 13.3. Dependencies và phiên bản

Ví dụ dependencies cho `:macrobenchmark`, dùng **version catalog đã cấu hình trong dự án**:

```kotlin
dependencies {
    implementation(libs.androidx.benchmark.macro.junit4)
    implementation(libs.androidx.test.ext.junit)
    implementation(libs.androidx.test.uiautomator)
    implementation(libs.androidx.test.runner)
}
```

Các alias `libs.*` chỉ là **tên gợi ý** và không được đảm bảo tồn tại. Dự án cần thêm các artifact/version thực trong `libs.versions.toml` hay Gradle dependency declarations tương ứng với AGP/Kotlin/AndroidX được sử dụng. Dùng **Benchmark module template** để tránh thiếu plugin/runner/target app config. Đừng trộn UiAutomator thế hệ mới và API `UiDevice` của thế hệ cũ mà không kiểm tra docs/version đang dùng.

### 13.4. Compilation mode cần cố định

`CompilationMode.DEFAULT` của Macrobenchmark có thể cài/use Baseline Profile nếu có và công cụ/platform hỗ trợ. Các chế độ như `None()`/`Partial()`/`Full()` phục vụ các câu hỏi khác nhau.

- **Đo trải nghiệm release:** chọn mode phản ánh cách app phân phối/cài profile ngoài đời.
- **Đo ảnh hưởng Baseline Profile:** chạy hai kịch bản có chính sách compilation khác nhau và ghi tên chúng rõ ràng.
- **So sánh một code change:** giữ compilation mode cố định; không thay nó giữa baseline và after.

Không coi kết quả debug build chạy `CompilationMode.None()` là tương đương người dùng cài app từ Play với Baseline Profile.

## 14. Macrobenchmark: chỉ đo ba thao tác fling danh sách

Đây là code **Kotlin/JUnit4 minh họa** theo MacrobenchmarkRule + UI Automator APIs. Runner/Gradle config phải theo AndroidX version của project.

```kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import androidx.test.uiautomator.Until
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteListScrollBenchmark {

    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun scrollThousandNotes() =
        benchmarkRule.measureRepeated(
            packageName = "com.example.notebook",
            metrics = listOf(FrameTimingMetric()),
            compilationMode = CompilationMode.DEFAULT,
            startupMode = StartupMode.COLD,
            iterations = 10,
            setupBlock = {
                // Không đo thời gian mở app.
                pressHome()
                startActivityAndWait()

                // Chỉ đo khi fixture đã load đủ.
                val ready = device.wait(
                    Until.hasObject(
                        By.res("notes_ready")
                    ),
                    15_000
                )
                check(ready) {
                    "Fixture chưa load đủ 1.000 ghi chú"
                }
            },
            measureBlock = {
                val list = checkNotNull(
                    device.findObject(
                        By.res("notes_list")
                    )
                ) {
                    "Không tìm thấy LazyColumn"
                }

                // Tránh vuốt dính gesture navigation.
                list.setGestureMargin(
                    device.displayWidth / 5
                )

                repeat(3) {
                    list.fling(Direction.DOWN)
                }

                device.waitForIdle()
            }
        )
}
```

### 14.1. Thế nào là measured và unmeasured?

- `setupBlock`: mở app, đợi list sẵn sàng; các frames lúc khởi động/initial load không thuộc vùng `FrameTimingMetric` của `measureBlock`.
- `measureBlock`: các gesture fling xuống và frame của UI trong khoảng đo. `device.waitForIdle()` giúp kết thúc tương tác, có thể bao gồm thời gian UI idle nhưng không phải tất cả thời gian đó đều tạo frames.
- `iterations=10`: ví dụ số lượt lặp; có thể tăng để giảm noise nếu chi phí cho phép.
- `startupMode=COLD`: mỗi lượt vào app từ trạng thái khởi động mới để reset đầu danh sách, **không có nghĩa đo startup**, vì start nằm trong `setupBlock`.

**Điểm quan trọng:** App phải thực sự mở đúng list và dừng tại **đầu danh sách** trong mỗi iteration. Nếu app restore vị trí cuộn trước đó, cần test-only reset hợp lệ hoặc một hành trình navigate-to-list có điều kiện; không chấp nhận measurement nếu vòng sau bắt đầu tại cuối list và ba fling không tạo chuyển động.

### 14.2. Macrobenchmark chạy trên thiết bị thật

Ví dụ lệnh **chỉ để người học chạy trong dự án tương ứng**, không chạy trong bước soạn tài liệu:

```bash
./gradlew :macrobenchmark:connectedCheck
```

Tên module/task thực tế có thể khác (flavor, build type, plugin). Trước khi chạy phải có app benchmark build và thiết bị kết nối. Không báo PASS chỉ vì đoạn Kotlin/Gradle tồn tại trong tài liệu.

### 14.3. Những điểm cần xác thực trước khi đọc kết quả

1. App benchmark `isDebuggable=false`.
2. Build đang dùng đúng commit/target variant.
3. UI Automator tìm thấy `notes_list` và `notes_ready`.
4. Room có đủ 1.000 notes của `user-a`.
5. Không có HTTP/WorkManager load dữ liệu ngoài fixture ở S0.
6. `LazyColumn` thật sự di chuyển sau fling; test không cuộn một `Column` khác.
7. Iteration sau trở về cùng starting position.
8. Không có hệ thống popup/permission overlay che list.
9. Device refresh rate và thermal state tương đương.
10. Perfetto trace/metric output được lưu để phân tích.

### 14.4. Khi API Macrobenchmark thay đổi

Tài liệu AndroidX có thể thêm overload configuration hoặc UI Automator DSL mới. Mẫu dùng phương pháp `measureRepeated` phổ biến; **nếu compile lỗi do phiên bản mới**, kiểm tra API docs/phụ thuộc thay vì thay thành benchmark tự đo bằng `System.nanoTime` quanh `fling`. `fling` là thao tác asynchronous và lệnh UI automation trả về không bằng frame presented latency.

## 15. Chọn và so sánh iterations có phương pháp

Không phải càng nhiều iterations càng có nghĩa nếu dataset thay đổi hoặc máy nóng dần. Mẫu đo nên:

- Giữ cùng dataset/scroll script.
- Cho thiết bị ổn định trước khi bắt đầu.
- Bỏ công việc nền không liên quan.
- Ghi nhiệt/power/refresh rate nếu thiết bị/hạ tầng cho phép.
- Lặp nhiều lần và giữ trace theo iteration.
- Xen kẽ baseline/after hoặc đảo thứ tự khi có thể để hạn chế ảnh hưởng nhiệt/thời gian.
- Nếu một iteration bị system dialog/call/notification che, **đánh dấu invalid** với nguyên nhân, không âm thầm lấy trung bình.
- Không tùy tiện bỏ “số xấu” nếu không có bằng chứng run bị nhiễu.

### 15.1. So sánh A/B công bằng

| Biến | Baseline A | After B |
| --- | --- | --- |
| Thiết bị/OS/refresh | Giống D1/API35/60Hz | **Y hệt** |
| Account | user-a | user-a |
| Số notes | 1.000 | 1.000 |
| Cấu trúc note | Không ảnh, 200 pending | Y hệt |
| Compilation | DEFAULT | DEFAULT |
| App variant | benchmark release-like | benchmark release-like |
| Script | 3 fling | 3 fling |
| Iterations | 10 | 10 |
| Network/background | S0 tĩnh | S0 tĩnh |
| Khác biệt | Code baseline | **Một thay đổi tối ưu** |

Nếu kết quả B tốt hơn nhưng B chỉ có 100 notes hoặc user đang ở cuối list, so sánh **không có ý nghĩa**.

### 15.2. Không đo và profiling quá nặng cùng một lúc

- Dùng **Macrobenchmark FrameTimingMetric** để có baseline tương đối ít nhiễu.
- Dùng Perfetto/composition tracing để **chẩn đoán**.
- Dùng recomposition tracing/method tracing nâng cao khi cần **tìm state writes**; có overhead nên không trộn trực tiếp số timing đó với baseline không tracing.
- Sau patch, đo lại bằng đúng cấu hình benchmark ban đầu.

## 16. Đọc output của `FrameTimingMetric`

Ví dụ **số liệu giả định, chưa chạy** cho một benchmark 60 Hz:

```text
frameDurationCpuMs
  P50 = 4.1
  P90 = 7.6
  P95 = 11.9
  P99 = 27.4

frameOverrunMs   (API 31+)
  P50 = -6.5
  P90 = -1.0
  P95 = +2.8
  P99 = +17.6
```

**Đọc có kỷ luật:**

- P50 CPU thấp → đa số frames tương đối nhẹ; không chứng minh không có jank.
- P95 CPU 11,9 ms → 5% đuôi có thể nhiều chi phí hơn.
- P99 CPU 27,4 ms → có frames CPU rất nặng so với typical.
- P95 overrun +2,8 ms → đuôi frame đã vượt deadline, cần điều tra.
- P99 overrun +17,6 ms → một nhóm rất chậm, có khả năng cảm nhận rõ.
- Không kết luận đây là “5% frames janky” chỉ từ P95 overrun.
- Không tự kết luận root cause là `LazyColumn` từ các số tổng hợp; **mở trace** để xem frame nào tốn ở đâu.

### 16.1. Percentile là đầu mối, không phải bản chẩn đoán đầy đủ

Một run có P95 tốt nhưng một frame tệ đột biến có thể gây glitch nhận thấy; một run P95 xấu đều đặn thể hiện vấn đề khác. Xem cả P99, worst samples, số frames và hình dạng phân phối. Nếu số frame rất ít, P99 có thể là một/tối đa vài frame và biến động mạnh.

### 16.2. Frame overrun chỉ có trên API 31+

Với Android API 30 hoặc thấp hơn, thiếu `frameOverrunMs` là **hạn chế nền tảng**, không phải kết quả “0 ms overrun”. Có thể dùng `frameDurationCpuMs`, JankStats/FrameMetrics theo API và trace tương ứng, nhưng phải ghi **khác định nghĩa metric**, không so trực tiếp với bảng API 35.

## 17. Mở system trace để tìm các khung hình chậm

Macrobenchmark thường ghi **system trace Perfetto** cho mỗi iteration, truy cập từ Android Studio run results. Android Studio cũng cho thu **System Trace** thông qua Profiler. Mục đích ở đây là **đối chiếu frame chậm với công việc ở cùng khoảng thời gian**.

### 17.1. Các tracks thường hữu ích

| Track | Nói về | Câu hỏi |
| --- | --- | --- |
| FrameTimeline — Expected | Thời điểm/khung dự kiến của các frames. | App được kỳ vọng hoàn thành khi nào? |
| FrameTimeline — Actual | Thời gian app/SurfaceFlinger thực xử lý và present frame. | Frame nào chậm và chậm ra sao? |
| Main thread/Choreographer | Input, composition, measure/layout, Android callbacks. | Có block work dài trong vùng frame không? |
| RenderThread | Xử lý render commands và pipeline CPU đồ họa. | GPU submission/render work có chiếm phần lớn không? |
| GPU/SurfaceFlinger | GPU work, composition/display. | Có deadline missed ngoài UI thread không? |
| Scheduler/CPU frequency | Thread được chạy hay bị chờ CPU, throttling. | Thread ready nhưng không được scheduled? |
| GC | Pause/allocations. | Spike frame có đi cùng collection không? |
| Compose slices | Composition, lazy prefetch, layout hoặc recomposition. | Item nào quá đắt? |
| Custom trace sections | App-specific mapping/format/DB spans. | Đúng bước nghiệp vụ nào gây spike? |

**FrameTimeline cần Android 12 / API 31+**. Nếu không có Expected/Actual tracks do OS/trace config/renderer không hỗ trợ, phải dùng công cụ/metric thay thế và ghi giới hạn; không bịa “Expected vs Actual” từ screenshot frameDuration đơn thuần.

### 17.2. Trình tự điều tra một frame đỏ/janky

1. Mở trace iteration có `frameOverrunMs` cao.
2. Xác nhận timeframe chứa gesture list scroll, không phải launch/exit.
3. Chọn một frame bị đánh dấu missed/janky.
4. Tìm cặp **Expected Timeline** và **Actual Timeline** để xem deadline/độ lệch.
5. Zoom đủ gần để thấy các slices của main/RenderThread/GPU.
6. Xem UI thread bận chạy code app hay bị chặn/chờ scheduler.
7. Nếu có Compose slice dài, xác định composition/layout/item prefetch nào nằm trong frame.
8. Nếu CPU app không đáng kể mà RenderThread/GPU quá dài, điều tra draw/overdraw/image/shader.
9. Nếu GC/Room/WorkManager cùng thời điểm, kiểm tra tương quan qua nhiều frames/runs.
10. Tìm **các frame khác có cùng dạng bottleneck** trước khi đưa ra kết luận.

### 17.3. Đừng nhầm một slice dài với đường nhân quả

Một `Room query` xảy ra gần frame đỏ không chắc là nguyên nhân nếu chạy trên dispatcher khác và không làm main bị block/CPU contention. Một `compose:lazylist:prefetch` xuất hiện khi cuộn cũng có thể là công việc chuẩn. Cần kiểm tra **timing overlap, thread schedule, mức sử dụng CPU/GPU và tính lặp lại**.


## 18. FrameTimeline: Expected và Actual

Perfetto FrameTimeline biểu diễn **Expected Timeline** (frame hệ thống dự kiến) và **Actual Timeline** (thực tế app/pipeline hiển thị), cung cấp cơ sở để tìm frame bỏ deadline. FrameTimeline yêu cầu **Android 12/API 31+**; nếu trace không có các tracks này, không tự suy trạng thái từ tên CPU slice.

```text
Ví dụ phác thảo, không phải số đo:
Expected: |------- frame A -------|
Actual:   |------------- A ---------------|
UI:       [compose][layout]    [waiting]
Render:           [RenderThread]
GPU:                        [work]

Cần lấy thời gian/deadline thật từ trace.
```

### 18.1. CPU thấp mà frame vẫn bị trễ?

Có thể do GPU/RenderThread/SurfaceFlinger, thread chờ scheduler/lock, pipeline backlog, hoặc refresh mode. `P95 CPU` và `P95 overrun` là percentile trên hai phân phối, **không nhất thiết chỉ tới cùng một frame**. Muốn xác nhận nguyên nhân phải xem **frame và những threads liên quan tại cùng timestamp**.

### 18.2. Không cộng tùy tiện các duration

UI thread, RenderThread và GPU có thể chạy song song/chồng lấp cho những frames khác nhau. Tổng số duration của các slices không tự bằng thời gian từ input tới present. Đọc đồ thị timeline và bản ghi frame deadline thay vì cộng các duration lại thành “frame time”.

## 19. Composition tracing và recomposition tracing

Android Developers phân biệt:

- **System tracing:** các thời gian được đánh dấu, overhead thấp hơn method tracing.
- **Composition tracing:** tên composable/slices được ghi trong system trace để biết cái gì đang được compose.
- **Recomposition tracing:** state reads/writes kích hoạt recomposition; có **overhead cao hơn**, phù hợp truy nguyên nguyên nhân, **không** lấy số timing này làm baseline release.

Với Compose BOM tương thích, dự án có thể thêm:

```kotlin
dependencies {
    implementation(
        "androidx.compose.runtime:runtime-tracing"
    )
}
```

**Không cố pin phiên bản từ một snippet cũ**: tính năng composition và recomposition tracing, cách thu trace, API/OS requirements được cập nhật; chọn theo tài liệu và BOM thực tế. Recomposition tracing phiên bản mới có thể cần runtime 1.13+ và Android API tối thiểu phù hợp.

### 19.1. Recomposition nhiều không tự có nghĩa jank

- Một composable recompose 100 lần rất rẻ có thể không ảnh hưởng deadline.
- Một composable recompose 1 lần nhưng tốn 60 ms có thể tạo jank rõ.
- `LazyColumn` có thể có `compose:lazylist:prefetch` khi item sắp vào viewport; đây là behavior bình thường.
- Số lần recompose trong Layout Inspector trên debug build chỉ là tín hiệu, **không tương đương milliseconds/frame**.
- Cần trace thời lượng của composition/layout/draw trong frame chậm, không đếm rồi kết luận.

### 19.2. Tìm state write gây recomposition

Nếu mọi item recompose khi user scroll 1 px, kiểm tra state nào bị đọc ở parent, callback nào tạo immutable List mới, có `firstVisibleItemScrollOffset` hoặc time ticker đặt trong scope quá rộng không. Recomposition tracing có thể giúp tìm state write, rồi tắt mode chẩn đoán và benchmark lại bằng cấu hình baseline.

## 20. Custom trace sections cho vùng code của ứng dụng

Nếu Perfetto cho thấy công việc trong item row nhưng chưa biết nặng ở mapping/format ngày, đánh dấu block cụ thể:

```kotlin
import androidx.tracing.trace

fun noteRowModel(entity: NoteEntity): NoteSummary =
    trace("NoteRowMap") {
        NoteSummary(
            id = entity.id,
            title = entity.title,
            preview = entity.preview,
            updatedLabel = "Gần đây",
            pendingSync = entity.pendingSync
        )
    }
```

`"NoteRowMap"` là tên cố định, không chứa title/body/ID. Có thể thêm `TraceSectionMetric("NoteRowMap", TraceSectionMetric.Mode.Sum)` vào Macrobenchmark phiên bản hỗ trợ để đo số lần/tổng thời gian section. **Section metric không tự chứng minh jank:** phải so thời điểm với frame bị missed.

### 20.1. Giữ instrumentation nhẹ

- Không log 1.000 dòng cho 1.000 items trong thời gian đo.
- Không dùng trace label ghép giá trị note preview hoặc token/URI riêng tư.
- Không bọc mọi phép cộng nhỏ vào trace khiến overhead lớn hơn chính công việc.
- Nếu mục tiêu là benchmark release, đo bằng config ít instrumentation trước; tracing sâu là bước chẩn đoán riêng.

## 21. JankStats để theo dõi frame khi app chạy

JankStats (`androidx.metrics:metrics-performance`) lấy timing và heuristic đánh dấu frames bị jank theo **Window**; có thể gắn UI state như `screen=notes_list` hoặc `interaction=scroll`.

### 21.1. JankStats khác FrameTimingMetric

| Công cụ | Dùng khi | Không thay thế |
| --- | --- | --- |
| `FrameTimingMetric` | Benchmark điều khiển được, nhiều iterations, P50–P99. | Root cause cụ thể khi chưa mở trace. |
| Perfetto | Điều tra từng frame, CPU/GPU/FrameTimeline. | Báo cáo nhiều device tự động. |
| JankStats | Theo dõi có ngữ cảnh UI state trong app. | Percentile cùng định nghĩa với Macrobenchmark. |
| Layout Inspector | Xem recomposition counts/trạng thái trong debug. | Frame timing của release. |
| Android vitals | Quan sát xu hướng hiệu năng người dùng. | Fixture và script cuộn deterministic. |

### 21.2. Skeleton JankStats listener

```kotlin
import android.view.Window
import androidx.metrics.performance.JankStats

class JankCountObserver(
    window: Window,
    private val report: (Int, Int) -> Unit
) {
    private var totalFrames = 0
    private var jankyFrames = 0

    private val jankStats = JankStats.createAndTrack(
        window
    ) { frame ->
        totalFrames++
        if (frame.isJank) jankyFrames++

        if (totalFrames % 300 == 0) {
            // report phải làm cực ít việc, tránh I/O.
            report(jankyFrames, totalFrames)
        }
    }

    fun stop() {
        jankStats.isTrackingEnabled = false
    }
}
```

**Đây chỉ là skeleton:** Tạo sau khi `Window` có DecorView hợp lệ; quản lý `isTrackingEnabled` theo lifecycle; callback có thể chạy trên frame-metrics thread nên không ghi DB/network/log nặng tại đây. Đối tượng `FrameData` trong callback **được tái sử dụng**, phải copy các giá trị cần giữ trước khi return. `isJank` theo **heuristic** của JankStats, không phải tự động đúng với định nghĩa `frameOverrunMs > 0` của Macrobenchmark.

### 21.3. Privacy

Nếu dùng `PerformanceMetricsState` cho ngữ cảnh, chỉ gắn `screen=notes_list`, `dataset_bucket=1000`, `scrolling=true`; xóa state khi rời màn hình. Không ghi note body/account ID/token vào performance telemetry hoặc trace name.

## 22. Nhận dạng bottleneck qua Perfetto

| Dấu vết lặp lại | Giả thuyết cần thử | Test xác nhận |
| --- | --- | --- |
| Composition dài khi item mới vào viewport. | Row composable quá nặng, format trong body. | Đánh dấu row/formatter span, giảm riêng chúng. |
| List sort/map liên tục trên main. | Mapping/sort trong composition. | Đưa tính toán ra data layer rồi đo lại. |
| `compose:lazylist:prefetch` trùng spikes. | Row mới vào viewport tốn nhiều. | Đo cost mỗi row, contentType, placeholder. |
| Whole-list recompose theo scroll offset. | Đọc state đổi nhanh ở scope quá rộng. | Composition/recomposition trace và hoist/defer. |
| Room blocking main. | DAO đồng bộ hoặc mapping I/O trên UI thread. | Thread trace, suspend/Flow đúng cách. |
| Room invalidation dày khi sync. | 200 updates gây liên tiếp emissions. | S0 vs S2, transaction/batching. |
| RenderThread/GPU dài, UI CPU thấp. | Hiệu ứng blur/shadow/texture upload. | GPU track/render profiling. |
| GC pause sát frames chậm. | Allocation churn, bitmap/formatter mỗi row. | GC/allocations + thử giảm allocations. |
| Chậm khi page boundary. | Paging load/DB/RemoteMediator. | S1 trace, page loads và UI placeholders. |
| Chậm tăng theo thời gian. | Thermal throttling/CPU frequency. | Device context, A/B xen kẽ. |
| Chỉ chậm lần cuộn đầu. | Cold code/cache, prefetch. | Cold vs warm scroll, compile mode cố định. |
| Chậm lúc mở detail, không phải lúc fling. | Navigation/initial load. | Benchmark navigation riêng. |

Không xem **sự trùng thời gian một lần** là chứng minh nhân quả. Chọn nhiều frames, đặt giả thuyết có thể bác bỏ và đo lại sau một thay đổi nhỏ.


## 23. `key` và `contentType` trong `LazyColumn`

Stable `key` giúp Compose theo dõi identity item khi danh sách đổi vị trí, và `contentType` mô tả cấu trúc item để tái sử dụng composition slots phù hợp. Hai thuộc tính này không tự bảo đảm mọi frame mượt.

### 23.1. Key theo note ID

```kotlin
LazyColumn {
    items(
        items = notes,
        key = { note -> note.id },
        contentType = { "note" }
    ) { note ->
        NoteRow(
            note = note,
            onClick = { onOpen(note.id) }
        )
    }
}
```

**Không dùng index hoặc hashCode ngẫu nhiên làm identity** khi Room sort theo `updatedAtMillis` và ghi chú có thể nhảy lên đầu list. Key phải **duy nhất trong scope và Bundle-saveable** (ví dụ String/Long). Nếu list trộn nhiều accounts, id đơn lẻ có thể trùng; tốt nhất chỉ hiển thị một account hoặc dùng key kết hợp owner+note ID có định dạng ổn định.

### 23.2. Header và note rows

Nếu list có header, banner, loading row, không gán mọi cấu trúc vào cùng một `contentType="note"`. Dùng các loại `"header"`, `"note"`, `"load_state"` theo item type, để Compose không tái sử dụng slot giữa những item không tương thích.

### 23.3. Tránh `indexOf` cho mỗi row

Anti-pattern:

```kotlin
LazyColumn {
    items(notes) { note ->
        val index = notes.indexOf(note)
        Text(index.toString() + ": " + note.title)
    }
}
```

`indexOf` quét list cho mỗi item; với nhiều item có thể tạo chi phí không cần thiết. Dùng:

```kotlin
LazyColumn {
    itemsIndexed(
        items = notes,
        key = { _, note -> note.id },
        contentType = { _, _ -> "note" }
    ) { index, note ->
        Text(index.toString() + ": " + note.title)
    }
}
```

**Không kết luận O(N²) luôn gây jank trên viewport nhỏ**; đây là rủi ro thuật toán và có thể đo bằng trace. Cần import `itemsIndexed` của Compose phù hợp.

## 24. Không format ngày và sort trong composition khi quá nặng

### 24.1. Anti-pattern

```kotlin
@Composable
fun SlowNoteRow(note: NoteEntity) {
    val formattedDate =
        java.text.SimpleDateFormat(
            "dd/MM/yyyy HH:mm",
            java.util.Locale("vi", "VN")
        ).format(
            java.util.Date(note.updatedAtMillis)
        )

    Text(note.title + " · " + formattedDate)
}
```

Tạo formatter và định dạng mỗi lần row compose có thể tốn tài nguyên; với nhiều row vào viewport hoặc recomposition dày, chi phí này có thể cộng dồn.

### 24.2. Chuyển thành UI model sẵn sàng hiển thị

```kotlin
fun toSummary(
    note: NoteEntity,
    dateLabel: (Long) -> String
): NoteSummary =
    NoteSummary(
        id = note.id,
        title = note.title,
        preview = note.preview,
        updatedLabel = dateLabel(note.updatedAtMillis),
        pendingSync = note.pendingSync
    )
```

Map/format tại data/UI mapper và dispatcher phù hợp, tránh sort cả 1.000 notes trên main mỗi lần viewport đổi. `SimpleDateFormat` **không thread-safe nếu dùng chung instance**; với project thật dùng formatter thread-safe/desugaring hoặc tạo instance theo lần tính có cache policy rõ. Khi locale/timezone/updatedAt đổi, label phải được tính lại; tối ưu không được làm ngày hiển thị sai.

### 24.3. `remember` và invalidation

```kotlin
@Composable
fun NoteDateLabel(
    updatedAtMillis: Long,
    formatter: (Long) -> String
) {
    val label = remember(updatedAtMillis, formatter) {
        formatter(updatedAtMillis)
    }
    Text(label)
}
```

`remember` giúp cache trong composition nhưng item có thể bị dispose khi cuộn xa; nếu formatter lambda được tạo mới không ổn định thì key có thể invalidated. Với việc format tốn kém, đo giữa preformat ở ViewModel, memoization và mapper trên background, không áp dụng cache máy móc.

### 24.4. Một thay đổi phải có oracle correctness

Nếu thay `SimpleDateFormat` bằng cache hoặc preformatted label mà timezone người dùng đổi, ứng dụng vẫn phải hiển thị ngày đúng. Tối ưu sai chức năng không phải tối ưu thành công. Functional regression test và locale test phải đi cùng performance experiment.

## 25. Đọc state biến đổi nhanh có phạm vi phù hợp

`LazyListState.firstVisibleItemIndex` và `firstVisibleItemScrollOffset` biến đổi khi cuộn. Không để những values thay đổi mỗi frame làm cả list recompose nếu chỉ một nút cần biết “đã cuộn khỏi đầu”.

```kotlin
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember

@Composable
fun ListHeaderStateExample() {
    val listState = rememberLazyListState()

    val showScrollToTop by remember {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }

    // Truyền listState vào LazyColumn; chỉ đọc
    // showScrollToTop ở composable cần hiển thị nút.
}
```

`derivedStateOf` có chi phí và phù hợp khi output đổi **ít thường xuyên hơn** input. Với offset cập nhật từng frame và UI cần thay đổi layout/draw, cân nhắc defer state reads/lambda modifiers theo Compose guidelines. Kiểm tra trace composition/layout/draw rồi mới chọn.

### 25.1. Tách state của list và state của từng hàng

Không bắt tất cả `NoteRow` subscribe trực tiếp tới `viewModel.uiState` nếu từng row chỉ cần một `NoteSummary`. Truyền dữ liệu tối thiểu; khai báo models theo immutable policy, tránh mutation in-place làm Compose không quan sát được thay đổi.

### 25.2. Đừng tối ưu bằng cách chặn mọi cập nhật

Một danh sách “mượt” vì không render trạng thái `pendingSync` mới hoặc không cập nhật ghi chú được sửa là **không đúng yêu cầu**. Test phải đo tốc độ và kiểm tra data correctness cùng lúc.

## 26. Khi ghi chú có thumbnail, ảnh và hiệu ứng GPU

| Scenario | Fixture | Tầng nghi ngờ |
| --- | --- | --- |
| **I0** | 1.000 text rows, không ảnh. | Baseline composition/layout. |
| **I1** | 100 thumbnail đã cache. | Rendering/texture cache. |
| **I2** | 100 ảnh chưa cache. | Decode/I/O/GPU upload. |
| **I3** | Nhiều shadow/blur/clipping. | RenderThread/GPU/overdraw. |
| **I4** | Badge animation trên nhiều rows. | Recomposition/draw/animation. |

Dùng thumbnail kích thước phù hợp viewport, image cache/prefetch theo thư viện, placeholders có height tương đương, tránh decode ảnh gốc trên main. Không đưa ảnh/note thật của người dùng vào fixture/log. **Không** lấy I2 after so với I0 baseline rồi tuyên bố một patch đã làm scroll chậm.

Nếu CPU duration thấp nhưng frame overrun dương, phải xem RenderThread/GPU tracks trước khi đổ lỗi cho CPU format. Mọi “GPU bottleneck” vẫn cần bằng chứng từ trace.

### 26.1. Vấn đề text và font

Text dài/biến đổi font style có thể tăng công việc layout. Test thay đoạn preview ngắn/dài trong **hai fixture cố định**, không dùng Lorem ipsum rất ngắn rồi suy mọi note thực đều rẻ. Với fontScale lớn, chiều cao hàng và số hàng trong viewport thay đổi; có thể cần benchmark ở cỡ chữ accessibility, không chỉ default.

## 27. Room, Paging và WorkManager: ba phép đo cần tách

### 27.1. S0 — Room đã sẵn, cuộn không tải thêm

Đây là ca chính. Seed 1.000 notes, giữ account/sort ổn định, không có WorkManager sync. `Flow` đã emit list và scroll không nhận thêm page/network data.

### 27.2. S1 — Paging tới ranh giới trang

Với Paging 3 Compose:

```kotlin
import androidx.paging.compose.LazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun PagedNoteList(
    notes: LazyPagingItems<NoteSummary>,
    onOpen: (String) -> Unit
) {
    LazyColumn {
        items(
            count = notes.itemCount,
            key = notes.itemKey { it.id },
            contentType = notes.itemContentType {
                "note"
            }
        ) { index ->
            val note = notes[index]
            if (note == null) {
                Text("Đang tải")
            } else {
                NoteRow(note) {
                    onOpen(note.id)
                }
            }
        }
    }
}
```

Mẫu chỉ minh họa API `itemKey`/`itemContentType` và placeholder. Production cần xử lý `LoadState`, error/retry/header/footer, item dimensions/RemoteMediator và imports theo Paging version. Placeholder quá thấp có thể khiến RemoteMediator tiếp tục load vì viewport chưa đầy; đó là **data loading problem** cần đo riêng, không phải tự động lỗi `LazyColumn`.

### 27.3. S2 — WorkManager sync làm Room thay đổi liên tục

Nếu Worker cập nhật trạng thái sync của 200 notes bằng 200 transactions riêng, mỗi bước có thể gây DB invalidation/Flow emission và UI updates. Đo:

1. Baseline S0 để xác định UI cost khi ổn định.
2. Chạy S2 với script sync **cố định và lặp lại**.
3. Trace thời gian Room writes, Flow emits, UI thread/RenderThread.
4. Đánh giá batching transactions hoặc mapping/state handling nếu phù hợp nghiệp vụ.
5. Đo lại **cả S0 và S2** sau thay đổi; kiểm tra không làm sai account/ACK/`pendingSync`.

**Không hủy WorkManager production chỉ để có số đẹp**. Tắt sync trong fixture S0 chỉ là phép cô lập; S2 mới đại diện trường hợp người dùng cuộn cùng lúc đồng bộ.

### 27.4. ViewModel/StateFlow

UI route dùng `collectAsStateWithLifecycle` theo lifecycle, không tạo collector/query trong từng row. Phát `StateFlow` với mô hình trạng thái hợp lý, tránh sort/format lặp trong composition, nhưng vẫn đảm bảo updates từ Room được hiển thị đúng. `distinctUntilChanged` chỉ phù hợp khi equality semantics đúng, không được dùng để che mất dữ liệu thay đổi.

### 27.5. Query/database optimization cũng phải đo

Nếu Room là nguồn bottleneck, xem SQL query, `EXPLAIN QUERY PLAN`, index trên `(accountId, updatedAtMillis)`, thời gian SQLite I/O và schema. Không tạo index theo cảm tính (index có chi phí ghi và storage), không giảm dữ liệu bằng cách xóa notes hoặc cắt body tùy tiện.

## 28. Phân tích kết quả A/B: một ví dụ tính toán

Giả sử ta có **hai bộ kết quả mô phỏng** từ cùng device/dataset, nhưng **chưa chạy trên thiết bị thực**:

| Chỉ tiêu (ms) | A — Baseline giả | B — Sau tối ưu giả |
| --- | ---: | ---: |
| `frameDurationCpuMs P50` | 4,1 | 3,9 |
| `frameDurationCpuMs P95` | 11,9 | 8,2 |
| `frameDurationCpuMs P99` | 27,4 | 16,0 |
| `frameOverrunMs P50` | -6,5 | -7,3 |
| `frameOverrunMs P95` | +2,8 | -0,8 |
| `frameOverrunMs P99` | +17,6 | +6,2 |
| Số frames có jank flag | 30/600 | 12/600 |

### 28.1. Tính biến đổi có ý nghĩa

Ví dụ P95 CPU:

\[
\Delta_{\mathrm{P95CPU}} = 8{,}2 - 11{,}9 = -3{,}7\ \mathrm{ms}
\]

Tỷ lệ giảm so với baseline:

\[
\frac{11{,}9 - 8{,}2}{11{,}9}\times100\%
\approx 31{,}1\%
\]

Jank flag rate:

- A: `30 ÷ 600 × 100% = 5,0%`.
- B: `12 ÷ 600 × 100% = 2,0%`.
- Chênh lệch tuyệt đối: `2% - 5% = -3 điểm phần trăm`.
- Giảm tương đối số janky frames: `(30 - 12)/30 × 100% = 60%`.

**Không nói “frame overrun cải thiện 128,6%”** khi metric đi từ dương sang âm: lấy phần trăm trên baseline gần 0 hoặc băng qua 0 dễ gây hiểu nhầm. Nói rõ chuyển từ `+2,8 ms` vượt deadline sang `-0,8 ms` còn dư địa tại P95.

### 28.2. Giới hạn của số liệu mô phỏng

- Các con số trên chỉ là **bài tính**.
- Không thể suy một thay đổi Kotlin cụ thể đã tạo hiệu quả như vậy.
- `30/600` và `12/600` là các counts giả định riêng; phải xác định cách công cụ đánh dấu jank.
- Không tính tổng P95 qua iterations nếu chỉ có per-run percentiles.
- Không suy “người dùng thật sẽ bớt jank 60%” từ đúng một device fixture.
- Nếu B đổi kiểu dữ liệu/font/refresh rate, so sánh không hợp lệ.

### 28.3. Nếu P50 cải thiện nhưng P99 xấu hơn

Đó có thể là vấn đề tail latency, GC/memory pressure, cache eviction, image load hay paging boundary. Không tự kết luận thành công vì “average tốt hơn”. Mở trace tail frames, kiểm tra tính lặp lại và user impact trước release.

## 29. Functional regression sau một patch hiệu năng

Một patch performance phải giữ hành vi quan trọng của ứng dụng. Các test gợi ý:

| Thay đổi tối ưu | Functional regression cần |
| --- | --- |
| Thêm stable key. | Chèn note lên đầu, remembered row state và scroll vị trí hợp lý. |
| Thêm contentType. | Header, note, placeholder hiển thị đúng cấu trúc. |
| Preformat date. | Timezone/locale/timestamp đổi hiển thị lại đúng. |
| `derivedStateOf` và defer reads. | “Scroll to top” xuất hiện/ẩn đúng; a11y semantics còn. |
| Batched Room sync. | `pendingSync`/remoteRevision đúng từng account. |
| Đổi Paging config. | Không mất/repeat notes, load errors/retry đúng, placeholders đủ height. |
| Thumbnail resize/caching. | Ảnh đúng note, không lộ attachment của account khác. |
| Baseline Profile/R8. | App release khởi động/điều hướng đúng, symbols/mapping lưu cho debug crash. |
| Thay sort/mapping. | Thứ tự updatedAt đúng; note vừa sửa lên vị trí phù hợp. |
| Hủy side effect trong rows. | Note detail vẫn mở đúng khi chạm, không tạo network call dư. |

**Không đánh dấu functional PASS chỉ nhờ P95 giảm**. Performance metric không quan sát được note ID, quyền truy cập hoặc dữ liệu Room có bị mất hay không.

## 30. Đặt mục tiêu và ngưỡng cảnh báo một cách có trách nhiệm

Một team có thể đặt SLO nội bộ sau khi thu thập baseline trên thiết bị mục tiêu, ví dụ:

- Trong S0/60 Hz/D1, `frameOverrunMs P95 ≤ 0` và P99 không tăng quá mức team chấp nhận.
- Jank flag rate giảm hoặc không tăng so baseline nếu số liệu đủ tương thích.
- Không có regression functional hoặc memory leak khi cuộn lâu.
- Trong S2 sync, mức tail latency cao hơn S0 có thể có nhưng cần kiểm soát UX.

**Đây là ví dụ chính sách, không phải Android chuẩn bắt buộc.** P95 ≤ 0 chỉ áp dụng khi metric có trên API 31+, đúng refresh/device/dataset. Threshold nên lấy từ dữ liệu thực và mức trải nghiệm người dùng, không tự sao chép số cố định giữa máy 60 Hz và 120 Hz.

### 30.1. CI gate

- PR smoke: unit/Compose functional + một benchmark nhỏ nếu có device lab ổn định.
- Nightly: Macrobenchmark S0 10 iterations, S1/S2 chọn lọc, thiết bị đại diện.
- Release candidate: thêm device yếu, 120 Hz, fontScale lớn, production-like build/Baseline Profile.
- Trend: xem P95/P99 theo thời gian, cảnh báo khi vượt ngưỡng trong **nhiều runs**, không block cả release vì một outlier chưa được xác nhận.
- Lưu kết quả metrics JSON và Perfetto traces với quyền truy cập phù hợp, **không** lưu note body/token riêng tư.

### 30.2. Nếu không có device

Emulator có thể giúp xác nhận test script compile/chạy/scroll list đúng, nhưng số timing **không đại diện** cho hardware Android cuối. Báo cáo `NOT RUN — PHYSICAL_DEVICE_UNAVAILABLE` cho nghiệm thu hiệu năng; có thể báo riêng `SCRIPT_SMOKE_PASS_ON_EMULATOR` nếu đã thật sự chạy và phân biệt hai kết quả.


## 31. Quy trình chẩn đoán khi kết quả không như mong đợi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Macrobenchmark báo app `DEBUGGABLE`. | Target build đang ở debug variant. | Dùng benchmark/release-like `isDebuggable=false`. |
| Test không tìm thấy `notes_list`. | Chưa bật `testTagsAsResourceId` hoặc tag đặt sai. | Kiểm tra semantics, `By.res` và UI tree. |
| Test kết thúc cực nhanh, metric rất ít frames. | List chưa cuộn, đang ở cuối hoặc không đủ items. | Reset starting position, assert list di chuyển. |
| Iteration đầu khác hẳn các iteration sau. | Cold caches/compilation/data load. | Chốt compilation/launch mode, tách cold/warm. |
| P95 đo trên emulator “nhanh bất thường”. | GPU/CPU host, cấu hình emulator, workload quá nhẹ. | Dùng physical device; không so emulator vs phone. |
| P95 xấu dần theo lần chạy. | Nhiệt, battery saver, background activity. | Theo dõi thermal/frequency, giãn runs/so baseline xen kẽ. |
| `frameOverrunMs` không xuất hiện. | API thấp hơn 31, metric/trace không hỗ trợ. | Đọc OS/FrameTimingMetric docs, không thay bằng 0. |
| P50 đẹp nhưng cuộn vẫn giật. | Tail frames nặng, P99 cao. | Xem P95/P99 và Perfetto per-frame. |
| CPU frame time thấp nhưng jank cao. | GPU/render/scheduling bottleneck hoặc khác metric. | Expected/Actual + RenderThread/GPU/CPU scheduler. |
| CPU main có nhiều Compose slices. | Có thể là bình thường. | Đo duration và trùng frame deadline, không chỉ đếm. |
| `compose:lazylist:prefetch` dài. | Row composition đắt/placeholder phức tạp. | Đo item composition + contentType. |
| List bị giật khi vừa scroll vừa sync. | Room invalidations/Flow emissions hoặc CPU contention. | So S0/S2, trace DB/WorkManager. |
| Chậm đúng tại trang mới. | RemoteMediator/Paging load. | So S0/S1, phân tích load state. |
| Hàng ảnh giật, hàng text mượt. | Decode, disk, GPU upload/overdraw. | Tách I0/I1/I2 và xem image traces. |
| Recomposition count tăng. | State read quá rộng hoặc update hợp lệ. | Đo **thời lượng** rồi quyết định. |
| Patch giảm CPU nhưng tăng GPU time. | Chuyển chi phí sang draw/shader/overdraw. | So FrameTimeline/GPUs, không chỉ P95 CPU. |
| Patch tăng FPS nhưng click mở sai note. | Key/index hoặc state identity sai. | Functional list/navigation regression. |
| Baseline/after có số item khác nhau. | Test data seed hoặc account/Flow filter sai. | Kiểm tra fixture 1.000 note và owner. |
| Benchmark lẫn màn hình login. | Session chưa chuẩn bị, popup quyền. | Setup account/test route và readiness marker. |
| Trace quá chậm sau khi bật method tracing. | Tooling overhead. | Thu baseline không heavy tracing; dùng trace để debug. |
| JankStats logging khiến app lag. | Ghi I/O trong frame callback. | Chỉ snapshot nhỏ và xử lý async. |
| Số đo giảm chỉ một iteration. | Noise/outlier. | Lặp nhiều lần, kiểm tra thống kê và thermal. |
| CI machine/device farm không ổn định. | Nhiễu và cấu hình khác. | Dedicated physical device + controlled state. |
| Release jank cao nhưng lab đẹp. | Fixture chưa đại diện hoặc thiết bị khác. | Tái hiện distribution và kiểm tra Android vitals. |

### 31.1. Thứ tự gỡ lỗi ngắn

1. Có đo **đúng list** và đúng số items không?
2. Build target có gần release, đúng benchmark variant không?
3. Gesture có cuộn được và lặp từ cùng vị trí không?
4. Device/refresh/thermal có so sánh được không?
5. `frameOverrunMs` có khả dụng và P95/P99 thế nào?
6. Frame chậm thuộc main, RenderThread/GPU hay scheduler?
7. Compose slice nào nằm trên critical path?
8. Room/Flow/Paging/WorkManager có tạo workload khác S0 không?
9. Giả thuyết cụ thể nào giải thích được nhiều frames chậm?
10. Một patch nhỏ có giảm tail frames qua nhiều lần đo không?
11. Có giữ đúng note/owner/sort/scroll position không?
12. Đã lưu metrics, traces và ghi hạn chế kết luận chưa?

## 32. Ba bản ghi trace giả định để luyện tìm nguyên nhân

Các trace sau là **mô phỏng sư phạm**, không lấy từ thiết bị thật. Cần so với traces của app thực nếu người học muốn kết luận sản phẩm.

### 32.1. Trường hợp A — Chậm trên main lúc row vào viewport

```text
Frame 302 (minh họa)
Expected deadline: 16.67ms
Actual frame: 31.4ms
Main thread:
  Choreographer#doFrame
    Compose:lazylist:measure
      NoteRow
        NoteDateFormat   9.2ms
        NotePreviewMap   3.1ms
RenderThread:
  submit work        2.0ms
GPU:
  draw               1.4ms
```

**Nhận xét:** Trace có một section format ngày 9,2 ms trong critical path. Giả thuyết hợp lý: format ngày trong composition mỗi khi row được tạo gây tail CPU. Không thể kết luận từ riêng một frame; hãy tìm nhiều frames có dấu giống nhau, sau đó preformat theo UI model và đo lại.

**Cần test:** P95/P99 CPU/overrun, correctness của date label sau locale/timezone change, không tràn bộ nhớ vì cache.

### 32.2. Trường hợp B — CPU UI không cao, nhưng frame vẫn chậm

```text
Frame 481 (minh họa)
Expected deadline: ~16.67ms
Main/Compose active CPU: 4.0ms
RenderThread: 7.0ms
GPU composition/texture: expensive interval
Actual present late versus expected
Device state: image rows + shadows
```

**Nhận xét:** Không nên chỉ bỏ `remember`/giảm recomposition. Ưu tiên xem GPU/RenderThread slices, kích cỡ bitmap, cache và effects. Thử tách I0 (text), I1 (warm cache), I2 (cold cache) và I3 (effects); đo từng biến.

**Cần test:** Image fidelity, placeholder dimensions, account-scoped file access, GPU/system trace và P95/P99 overrun.

### 32.3. Trường hợp C — Chậm khi WorkManager cập nhật note

```text
Timeline giả:
  T=0ms    User bắt đầu fling
  T=120ms  Sync worker bắt đầu cập nhật 200 note flags
  T=160ms  Room table invalidation -> Flow emission
  T=170ms  UI map 1.000 note summaries
  T=185ms  Compose list receives updated state
  T=205ms  Several frames exceed expected deadline
```

**Nhận xét:** Đây là tương quan có thể kiểm chứng bằng S0/S2. Thử batching writes, map trên dispatcher phù hợp, tránh full-list recomposition không cần thiết, đồng thời giữ đúng per-note `pendingSync`. **Không** xóa tín hiệu thay đổi Room chỉ để giảm emissions.

**Cần test:** Worker ACK đúng, mọi note còn trong Room, list mới hiển thị trạng thái sync và không lộ note của account khác.

## 33. Ma trận 40 trường hợp đo cuộn danh sách

Các ca dưới đây **độc lập** trừ khi mô tả rõ một chuỗi trong chính ca. Chúng không phải kết quả đã chạy: cột kỳ vọng chỉ mô tả **bằng chứng cần có**.

| Mã | Trường hợp | Kỳ vọng/bằng chứng | Loại |
| --- | --- | --- | --- |
| **PF-01** | D1 60 Hz, 1.000 notes, S0. | Có FrameTimingMetric + trace, 3 fling/iteration. | Benchmark chính. |
| **PF-02** | D2 120 Hz, cùng data. | Báo metric theo device, không gộp D1. | Device matrix. |
| **PF-03** | Chạy bản debug thay benchmark. | Cảnh báo/sửa variant; không báo kết quả release. | Environment. |
| **PF-04** | Thiếu `notes_list` tag. | Script fail, không có “PASS 0 frames”. | UI Automator. |
| **PF-05** | Không bật `testTagsAsResourceId`. | Không tìm tag bằng `By.res`; sửa semantics. | Integration. |
| **PF-06** | List không đạt 1.000 notes. | `notes_ready` không xuất hiện, test fail setup. | Data readiness. |
| **PF-07** | Seed Room trong measureBlock. | Bị phát hiện, chuyển seed ra setup. | Benchmark isolation. |
| **PF-08** | Fling ở cuối list, không di chuyển. | Kiểm starting position/độ dài. | Script validity. |
| **PF-09** | Các iterations bắt đầu ở vị trí khác. | Reset/navigate đúng trước mỗi lượt. | Reproducibility. |
| **PF-10** | CPU P50 thấp, P99 cao. | Điều tra tail frame, không kết luận mượt. | Metric. |
| **PF-11** | P95 overrun dương trên API 35. | Có frames miss deadline ở tail. | Metric. |
| **PF-12** | Không có overrun trên API 30. | Ghi unavailable, dùng metric phù hợp. | Compatibility. |
| **PF-13** | So 60 Hz baseline với 120 Hz after. | Không đưa ra kết luận A/B. | Comparison. |
| **PF-14** | Bản after chỉ chứa 100 notes. | Không so với 1.000-note baseline. | Fixture control. |
| **PF-15** | Bản after có BaseProfile nhưng A không có. | Ghi rõ compilation mode; so riêng câu hỏi. | Compilation. |
| **PF-16** | Bật heavy method tracing khi chạy benchmark A. | Không so với B không trace. | Measurement overhead. |
| **PF-17** | Overrun cao, CPU main thấp. | Xem GPU/RenderThread/SF/scheduler. | Root-cause. |
| **PF-18** | Main compose row dài. | Tìm hot formatter/mapper, đo lại patch. | Compose performance. |
| **PF-19** | Rất nhiều recompositions nhưng time nhỏ. | Không tối ưu vô cớ. | Recomposition. |
| **PF-20** | Ít recompositions nhưng một row mất 50 ms. | Tập trung row đắt thay vì counts. | Critical path. |
| **PF-21** | Key theo index khi list reorder. | Thử stable note key, test state identity. | Lazy layout. |
| **PF-22** | Note/header dùng cùng contentType. | Phân loại cấu trúc và benchmark. | Lazy layout. |
| **PF-23** | Row gọi `notes.indexOf(note)`. | Đổi `itemsIndexed` rồi benchmark. | Algorithm cost. |
| **PF-24** | Tạo date formatter mỗi row. | Đo NoteDateFormat; preformat/cache có invalidation. | CPU. |
| **PF-25** | Bật `derivedStateOf` cho một boolean. | Quan sát tần suất state changes và frame impact. | State reads. |
| **PF-26** | Thumbnail kích thước rất lớn. | Kiểm bitmap decoding/cache/texture. | Image performance. |
| **PF-27** | Cold images vs cached images. | Chạy I1/I2 tách biệt. | Cache. |
| **PF-28** | Nhiều blur/shadows. | Trace GPU/RenderThread và thử giảm effects. | GPU. |
| **PF-29** | Paging đến cuối loaded page. | Đo S1, LoadState/placeholder đúng. | Paging. |
| **PF-30** | RemoteMediator tải trang liên tục. | Kiểm placeholder height/viewport. | Paging. |
| **PF-31** | WorkManager cập nhật 200 notes. | Đo S2 vs S0 và trace DB invalidations. | Background contention. |
| **PF-32** | Batched Room writes sau patch. | Không làm sai `pendingSync`/account. | Correctness. |
| **PF-33** | A/B cùng P95 CPU nhưng khác P99 overrun. | Ưu tiên phân tích deadline tail. | Statistical reading. |
| **PF-34** | Median of per-run P95 được báo là pooled P95. | Sửa cách ghi thống kê, không gán nhãn sai. | Reporting. |
| **PF-35** | GC pause ngay trước janky frame. | Kiểm allocation/traces nhiều frames. | Memory. |
| **PF-36** | Thiết bị nóng dần sau 10 iterations. | Kiểm thermal, A/B xen kẽ và rerun. | Noise. |
| **PF-37** | Refactor không còn mở đúng note. | Navigation/account regression tests. | Functional. |
| **PF-38** | FontScale 1,5 khiến item cao. | Benchmark scenario riêng, a11y không lỗi. | Adaptive UI. |
| **PF-39** | Emulator rất nhanh nhưng máy yếu giật. | Không thay benchmark physical device. | Device validity. |
| **PF-40** | Chưa chạy nhưng báo P95 cải thiện. | Phải ghi `NOT RUN`, không bịa số. | QA. |

### 33.1. Cách phân nhóm case

- **Thiết kế phép đo:** PF-01–09, PF-13–16, PF-36, PF-39–40.
- **Đọc kết quả/trace:** PF-10–12, PF-17–20, PF-33–35.
- **Compose/CPU/GPU:** PF-21–28.
- **Room/Paging/WorkManager:** PF-29–32.
- **Bảo toàn chức năng:** PF-21, PF-24, PF-32, PF-37–38.

Một test có thể thuộc nhiều nhóm. **Không có số liệu thực** thì mọi scenario đo trong bài đang là tiêu chí, không phải PASS.

## 34. Bài thực hành: đo cuộn 1.000 ghi chú và tìm frame chậm

### 34.1. Đề bài

Nhóm phát triển Notebook cần biết liệu màn hình danh sách ghi chú có bị giật khi cuộn 1.000 ghi chú offline-first. Tạo fixture và benchmark theo S0; sau đó xem trace để chọn một nguyên nhân tối ưu. Thực hiện thêm S1 và S2 nếu có hạ tầng.

Dữ liệu bắt buộc:

| Tham số | Giá trị |
| --- | --- |
| Account | `user-a` |
| Notes | **1.000** |
| IDs | `note-0001` … `note-1000` |
| Pending | **200**; synced **800** |
| Images | Không ở S0 |
| App | `com.example.notebook` benchmark target |
| Target | Non-debuggable, release-like |
| Device D1 | Một điện thoại vật lý, refresh ghi nhận |
| Iterations | **10** |
| Gesture | **3 flings xuống/lượt** |
| Metrics | CPU P50/P90/P95/P99, overrun P50/P90/P95/P99 (API31+) |
| Trace | Perfetto iteration có P95/P99 xấu |
| Việc nền | Tắt trong S0, script deterministic trong S2 |
| Kết quả | Ghi **thực đo** hoặc `NOT RUN` |

### 34.2. Nhiệm vụ T1 — Thiết lập fixture và measurement validity

1. Tạo seed 1.000 note cố định bằng Room transaction.
2. Bảo đảm query account đúng `user-a`; không dùng dữ liệu người dùng thật.
3. Bật UiAutomator access tới `notes_list` bằng `testTagsAsResourceId`.
4. Có readiness marker khi dataset đúng.
5. Tạo benchmark module và target app gần release.
6. Chạy smoke test để xác nhận list thật cuộn.
7. Ghi thiết bị/OS/refresh/compilation/font scale.
8. Không bắt đầu thống kê khi một điều kiện chưa đúng.

**Oracle:** Test phải quan sát được cuộn trên đúng list, không chỉ mở app thành công.

### 34.3. Nhiệm vụ T2 — Macrobenchmark S0 và đọc metric

1. Đo 10 iterations × 3 flings.
2. Thu `FrameTimingMetric` và trace cho các iterations.
3. Tách start/list load ra `setupBlock`.
4. Ghi P50/P90/P95/P99 theo metric available.
5. Chọn ít nhất ba frames chậm trong traces để phân tích.
6. Trả lời frame chậm do main/RenderThread/GPU/scheduler/GC bằng **evidence**, không đoán.
7. Ghi rõ frames nào của gesture và frames nào không thuộc vùng đo.

**Oracle:** Có metrics JSON và trace trên thiết bị thật (hoặc báo không chạy), không chỉ screenshot số FPS.

### 34.4. Nhiệm vụ T3 — Một patch và A/B

Chọn **một** vấn đề có bằng chứng, ví dụ:

- `NoteRow` format date quá nặng.
- `key`/`contentType` không phù hợp.
- `notes.indexOf(note)` trong mỗi item.
- State read scroll offset khiến scope rộng recompose.
- Thumbnail decode trên main thread.
- Paging placeholder không đúng kích thước.

Đo lại chính S0 với cùng device/dataset/build settings. Ghi P95/P99 và functional regression. Không thay dataset/refresh rate/số flings cùng lúc.

### 34.5. Nhiệm vụ T4 — S1/S2, rollout và giới hạn

Nếu hạ tầng hỗ trợ:

1. Đo scroll lúc Paging load trang (S1).
2. Đo scroll khi Worker cập nhật 200 note flags (S2).
3. Test Room `pendingSync`, sắp xếp note và account scope sau optimization.
4. Thử thêm D2 refresh rate cao và thiết bị yếu.
5. Phân biệt kết quả benchmark lab với dữ liệu Android vitals ngoài hiện trường.
6. Báo test thiếu hardware là **NOT RUN**.

### 34.6. Phiếu báo cáo

| Mã | Bằng chứng cần có | Quan sát thực | Kết quả |
| --- | --- | --- | --- |
| **E01** | Release-like non-debuggable target. | [Điền] | PASS/FAIL/NOT RUN |
| **E02** | Dataset 1.000 notes/200 pending. | [Điền] | PASS/FAIL/NOT RUN |
| **E03** | Tag notes_list và readiness. | [Điền] | PASS/FAIL/NOT RUN |
| **E04** | 10 iterations, 3 flings, có frames cuộn. | [Điền] | PASS/FAIL/NOT RUN |
| **E05** | CPU frame P50/P90/P95/P99. | [Điền] | PASS/FAIL/NOT RUN |
| **E06** | Overrun P50/P90/P95/P99 nếu API31+. | [Điền] | PASS/FAIL/NOT RUN |
| **E07** | Perfetto trace gắn đúng iteration. | [Điền] | PASS/FAIL/NOT RUN |
| **E08** | FrameTimeline Expected/Actual nếu API31+. | [Điền] | PASS/FAIL/NOT RUN |
| **E09** | Nêu ít nhất một root-cause hypothesis có trace. | [Điền] | PASS/FAIL/NOT RUN |
| **E10** | Patch chỉ thay một nguyên nhân. | [Điền] | PASS/FAIL/NOT RUN |
| **E11** | A/B so trên cùng device/dataset/refresh. | [Điền] | PASS/FAIL/NOT RUN |
| **E12** | P95/P99 after từ số đo thật. | [Điền] | PASS/FAIL/NOT RUN |
| **E13** | Correct note identity/order/owner. | [Điền] | PASS/FAIL/NOT RUN |
| **E14** | Paging S1 đo riêng nếu có. | [Điền] | PASS/FAIL/NOT RUN |
| **E15** | Sync S2 đo riêng nếu có. | [Điền] | PASS/FAIL/NOT RUN |
| **E16** | Không lộ user data trong trace/report. | [Điền] | PASS/FAIL/NOT RUN |

Không tự điền PASS vì có đoạn code benchmark trong tài liệu; **chỉ số đo từ một phép chạy thành công trên môi trường được mô tả** mới là bằng chứng performance.

## 35. Hướng dẫn tự đối chiếu bài thực hành

### 35.1. T1: fixture hợp lệ

- Room chứa đúng note IDs, owner `user-a` và 1.000 rows.
- 200 pending/800 synced, sort order cố định.
- App benchmark target không debuggable, gần release.
- `notes_list` và `notes_ready` được UiAutomator tìm thấy.
- Dataset không random theo iteration, không seed trong `measureBlock`.
- Fling thật làm list di chuyển; không đo nhầm màn hình login.

### 35.2. T2: đọc metric chính xác

- `frameDurationCpuMs` là thời gian CPU cho frame, không đồng nghĩa total present time.
- `frameOverrunMs` âm = còn dư địa; dương = deadline missed; chỉ API31+.
- Báo P50/P90/P95/P99, xem tail frames.
- FrameTimeline giúp tìm frames bị missed và nguồn CPU/GPU/scheduler.
- Một lần trace có Room slice gần frame đỏ **chưa đủ** kết luận SQL gây chậm.

### 35.3. T3: patch có bằng chứng

- Nêu rõ baseline nào chậm và trace section nào chứng minh giả thuyết.
- Chỉ đổi một nhóm code và chạy lại cùng fixture.
- Nếu P95/P99 cải thiện nhưng note order/owner bị sai, bài **không đạt**.
- Nếu số đo không cải thiện rõ/không tái lập, báo chưa chứng minh thay vì khẳng định thành công.

### 35.4. T4: phạm vi đúng

- S1 kiểm Paging/page load, S2 kiểm Room/WorkManager contention.
- Kết quả khác S0 **không mặc định là regression** vì workload khác; so A/B bên trong từng scenario.
- Thiếu physical device → metric nghiệm thu performance là NOT RUN.
- Mọi số minh họa ở mục 16/28/32 chỉ là fixture, **không phải kết quả học viên**.

## 36. Câu hỏi tự kiểm tra

1. Một khung hình chậm và một thao tác mở note chậm có phải cùng metric không?
2. Vì sao phải chọn đúng vùng đo trong `measureBlock`?
3. 60 Hz cho khoảng cách danh nghĩa bao nhiêu ms?
4. 90 Hz là bao nhiêu?
5. 120 Hz là bao nhiêu?
6. CPU frame duration có phải wall time tới lúc present không?
7. `frameOverrunMs` dương nghĩa gì?
8. `frameOverrunMs` âm nghĩa gì?
9. `frameOverrunMs` có từ Android API nào?
10. P50 khác P95/P99 thế nào?
11. Vì sao average FPS có thể che giấu giật?
12. P95 CPU và P95 overrun có nhất thiết cùng frame không?
13. Có thể lấy trung bình P95 của hai runs rồi gọi pooled P95 không?
14. Khi không có jank flag count, có thể suy jank rate chỉ từ P95 không?
15. Vì sao không đo debug build làm kết luận release?
16. Benchmark module chạy chung process app không?
17. UiAutomator cần gì để tìm Compose `testTag`?
18. Khi nào `notes_ready` được hiện trong fixture?
19. Vì sao `startupMode=COLD` vẫn có thể đo riêng scroll?
20. Vì sao mỗi iteration phải bắt đầu từ cùng vị trí?
21. Vì sao cần nhiều iterations?
22. Vì sao emulator không là nguồn số liệu hardware end-user đáng tin?
23. Trace Expected/Actual có điều kiện OS nào?
24. Vì sao xem cả UI thread, RenderThread và GPU?
25. Khi Compose recompose nhiều, có chắc chậm không?
26. `compose:lazylist:prefetch` có phải bug tự thân không?
27. `key` tốt nên lấy từ đâu?
28. Vì sao index key có thể sai khi Room list reorder?
29. `contentType` giúp ích gì?
30. Vì sao không tính `notes.indexOf` trong nhiều rows?
31. Tại sao định dạng ngày trong item có thể gây jank?
32. `SimpleDateFormat` có an toàn khi chia sẻ giữa threads không?
33. `derivedStateOf` dùng khi nào?
34. Vì sao thumbnail lớn có thể gây GPU/GC cost?
35. Paging page boundary và baseline S0 khác nhau ra sao?
36. WorkManager sync 200 notes ảnh hưởng list thế nào?
37. Có thể tắt mọi update Room trong production để tối ưu không?
38. A/B có thể so D1 60 Hz với D2 120 Hz không?
39. Vì sao performance patch vẫn cần functional tests?
40. Nếu chưa có thiết bị để chạy thì phải báo cáo gì?

### 36.1. Đáp án ngắn

1. Không, startup/navigation/scroll cần định nghĩa tương tác và metric riêng.
2. Để không lẫn startup/seed/load với frame cuộn.
3. Khoảng 16,67 ms.
4. Khoảng 11,11 ms.
5. Khoảng 8,33 ms.
6. Không, pipeline có scheduling/GPU/display.
7. Vượt deadline theo metric.
8. Còn dư địa trước deadline theo metric.
9. Android 12/API 31+.
10. P50 là median; P95/P99 mô tả tail chậm.
11. Có thể trung bình cao nhưng một số frames trễ rất nhiều.
12. Không; hai percentile không chỉ cùng frame.
13. Không, trừ khi gọi đúng đó là mean of per-run P95.
14. Không.
15. Debug/IDE tooling làm timing khác release.
16. Không, Macrobenchmark chạy ngoài target app process.
17. `testTagsAsResourceId=true` trên parent và `By.res` phù hợp.
18. Khi app có đủ fixture và ở state sẵn sàng.
19. Vì app start nằm trong setupBlock không đo.
20. Để tránh cuộn vùng trống/khác items.
21. Giảm ảnh hưởng noise và có phân phối.
22. Phụ thuộc hiệu năng máy host và mô phỏng hardware.
23. FrameTimeline từ API 31+.
24. Jank có thể không nằm ở UI CPU.
25. Không, phải đo thời lượng và frame deadline.
26. Không, thường là prefetch của lazy layout.
27. ID ổn định duy nhất của note trong scope.
28. Item index đổi làm remembered state/identity không theo note.
29. Cho Compose biết cấu trúc nào tương thích reuse.
30. Chi phí tìm kiếm tuyến tính không cần thiết trong mỗi row.
31. Tạo formatter/format trong composition khi row vào viewport.
32. Không, instance chia sẻ không thread-safe.
33. Khi derived output đổi ít thường xuyên hơn input nhanh.
34. Decode, allocation, texture upload, render effects.
35. S1 có data/page loading, S0 không.
36. Room invalidation/Flow emissions và resource contention.
37. Không, UI phải cập nhật đúng và giữ dữ liệu.
38. Không cho một so sánh code A/B tương đương.
39. Để giữ đúng note ID, account, sort, accessibility và sync.
40. `NOT RUN`, ghi rõ thiếu physical device và phạm vi test còn thiếu.

## 37. Ghi nhớ và tài liệu tham khảo

- **Đo một hành vi rõ:** Cuộn `LazyColumn` của 1.000 ghi chú đã load, không trộn startup/Room seed vào vùng đo.
- **So sánh công bằng:** Cùng device, OS, refresh rate, build/compilation, fixture, gesture, iterations và trạng thái nhiệt.
- **Khung danh nghĩa 60/90/120 Hz:** khoảng 16,67/11,11/8,33 ms, nhưng không dùng phép chia này thay FrameTimeline deadline thật.
- **Hai metric khác nhau:** `frameDurationCpuMs` đo active CPU frame work; `frameOverrunMs` (API31+) đo vượt deadline.
- **Đọc P95/P99:** Những frames xấu trong đuôi phân phối quan trọng; không cộng hoặc trung bình percentile sai định nghĩa.
- **Macrobenchmark + Perfetto:** Benchmark định lượng; trace giải thích frame chậm do main, RenderThread/GPU, GC, scheduler, Room hoặc Paging.
- **Compose recomposition không tự là jank:** Phải đo thời lượng và critical path.
- **Tối ưu có bằng chứng:** Stable `key`/`contentType`, tránh tính toán đắt trong item, quản lý state reads, thumbnail/Paging hợp lý.
- **Room/WorkManager:** S0 scroll ổn định, S1 page load và S2 background sync là những workloads cần so riêng.
- **Đừng tối ưu sai chức năng:** Date, note identity, account isolation, offline state và accessibility cần regression tests.
- **Không gán số giả thành số thật.** Chưa chạy thiết bị thì `NOT RUN`, có thể ghi script smoke result riêng nếu thực sự có.

### Tài liệu chính thức

- [Android Developers — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).
- [Android Developers — Capture Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics).
- [Android Developers — Control your app from Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-control-app).
- [Android Developers — Inspect app performance with Macrobenchmark](https://developer.android.com/codelabs/android-macrobenchmark-inspect).
- [Android Developers — Inspect system traces](https://developer.android.com/studio/profile/inspect-traces).
- [Perfetto — Android FrameTimeline](https://perfetto.dev/docs/data-sources/frametimeline).
- [Android Developers — Jetpack Compose Performance](https://developer.android.com/develop/ui/compose/performance).
- [Android Developers — Compose Performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices).
- [Android Developers — Practical performance problem solving in Compose](https://developer.android.com/codelabs/jetpack-compose-performance).
- [Android Developers — Composition tracing](https://developer.android.com/develop/ui/compose/tooling/tracing).
- [Android Developers — Compose and UiAutomator interoperability](https://developer.android.com/develop/ui/compose/testing/interoperability).
- [Android Developers — Lazy lists and grids](https://developer.android.com/develop/ui/compose/lists).
- [Android Developers — JankStats library](https://developer.android.com/topic/performance/jankstats).
- [Android Developers — Benchmark in CI](https://developer.android.com/topic/performance/benchmarking/benchmarking-in-ci).
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview).
- [Android Developers — Paging and Compose](https://developer.android.com/topic/libraries/architecture/paging/v3-overview).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Test Android apps](https://developer.android.com/training/testing).

> **Phạm vi của bài:** Các số frame timing, timestamps và device fixtures được gắn “minh họa/giả định” là bài tập phân tích, **không phải kết quả đã thu trên điện thoại**. Để đưa ra kết luận về hiệu năng release, phải chạy benchmark trên build và thiết bị được mô tả, lưu metrics/traces và báo rõ sai số/giới hạn.
