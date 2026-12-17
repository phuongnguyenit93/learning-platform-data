# Giảm recomposition có chi phí cao dựa trên bằng chứng đo

Trong một ứng dụng ghi chú **Kotlin + Jetpack Compose**, người dùng gõ từ khóa “cà phê” vào ô tìm kiếm. Mỗi lần nhập chữ, danh sách 2.000 ghi chú có thể cập nhật, các trạng thái đồng bộ từ **Room + WorkManager** cũng có thể phát sinh liên tiếp và khung hình đôi khi bị giật. Đội phát triển mở **Layout Inspector**, thấy `NoteRow` recompose nhiều lần rồi thêm `remember`, `derivedStateOf`, `@Immutable` gần như khắp dự án. Kết quả có thể là **recomposition count giảm nhưng frame time không cải thiện**, thậm chí một phép `equals()` trên danh sách lớn khiến UI chậm hơn.

Đề bài này thuộc chương **Tối ưu và tương thích** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, màn hình dùng ViewModel/luồng dữ liệu, lưu trữ Room, đồng bộ offline-first bằng WorkManager, kiểm thử nhiều thiết bị và đo hiệu năng trước khi phát hành qua Google Play.

**Luận điểm trung tâm:** không tối ưu theo số lần Compose gọi lại hàm; hãy giảm **công việc thực sự tốn thời gian trên đường tạo frame** dựa trên **số đo có thể lặp lại**, rồi chứng minh rằng chức năng, tính đúng của dữ liệu và tương thích Android **không bị thay đổi**.

> **Cập nhật công cụ:** Theo tài liệu Android Developers được tham chiếu vào tháng 12/2026, **Strong skipping** mặc định bật từ Kotlin 2.0.20; runtime Compose mới cung cấp **recomposition tracing** (với yêu cầu Runtime Tracing 1.13.0+ và API 29+) cùng công cụ `computedStateOf` ở các phiên Compose 1.13+. Vì cấu hình cụ thể của dự án không được cung cấp, các đoạn code chọn API Compose phổ biến và ghi rõ yêu cầu version tại chỗ. Hãy kiểm tra Compose BOM, Kotlin/Compose compiler plugin, AGP và instrumentation dependencies trước khi dùng trên sản phẩm.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **recomposition**, **skipping**, **Composition**, **Layout**, **Draw**, thay đổi state và invalidate frame.
2. Giải thích vì sao **nhiều recomposition** không tự động là bug hay bottleneck.
3. Chọn phép đo **frame timing/jank, CPU, allocation, latency** phù hợp với hành vi gây khó chịu.
4. Thiết kế **baseline** và phép đo trước–sau trên cùng build/device/fixture.
5. Dùng **Android Studio Layout Inspector**, Compose compiler reports, Perfetto composition tracing và Macrobenchmark một cách bổ trợ.
6. Nhận biết sự khác nhau giữa **composition tracing** và **recomposition tracing**, gồm overhead và hỗ trợ phiên bản.
7. Giải thích **stability inference**, **Strong skipping**, so sánh `==`/`equals()` và `===` cho stable/unstable parameters.
8. Phân biệt `remember`, `remember(key)`, `rememberSaveable`, `derivedStateOf` và tính toán sẵn ở ViewModel.
9. Dùng **lambda modifiers**/deferred state reads để chuyển invalidation sang Layout/Draw khi phù hợp.
10. Tránh **backwards writes**, side effect trong composition và state updates lặp vô ích.
11. Thiết kế **LazyColumn key/contentType** đúng khi note title trùng và item có nhiều kiểu layout.
12. Chọn luồng **Room Flow → repository → StateFlow → Compose** không nhân dữ liệu vô ích.
13. Tránh tạo list/model mới hoặc chạy phép sort/filter lớn trong mỗi recomposition.
14. Đánh giá lợi/hại của `@Stable`, `@Immutable` và immutable collections theo **chi phí equality** thực.
15. Tách cải thiện **startup/JIT/Baseline Profile** khỏi cải thiện recomposition.
16. Viết test kiểm **UI correctness** sau các tối ưu: tạo/sửa/archive note, đổi tài khoản A→B, offline-sync state, font scale, Back.
17. Đánh giá kết quả benchmark có phân bố và biến thiên; không suy từ một lần đo.
18. Lập báo cáo tối ưu có **giả thuyết, bằng chứng, thay đổi, thử lại, kết luận và rủi ro**.

## 2. Bài toán xuyên suốt: màn Notes đang giật

Giả định ứng dụng sổ tay có:

- **Notes list**: 2.000 ghi chú đã tải cục bộ từ Room.
- **Search**: tìm title/body tiếng Việt có dấu hoặc không dấu.
- **Sync status**: WorkManager cập nhật hàng đợi và trạng thái `PENDING/SYNCED/FAILED`.
- **Editor**: người dùng có thể nhập title dài, chọn note để sửa, archive/unarchive.
- **Account scope**: account A và B có thể có note ID trùng; không bao giờ để dữ liệu A xuất hiện khi B đăng nhập.

Khi gõ 5 ký tự, màn hình có thể trải qua:

```text
TextField onValueChange
  → ViewModel.setQuery()
  → StateFlow query changes
  → Room search / repository filter
  → UI state emitted
  → Compose observes state
  → recomposition of invalidated scopes
  → measure/place/draw as required
```

Thêm vào đó, một Worker báo “đã đồng bộ 1/20” làm state thay đổi ngay lúc người dùng đang gõ.

### Triệu chứng cần xác nhận

- Bàn phím có bị chậm ký tự?
- Cuộn `LazyColumn` có khựng?
- Chuyển trạng thái icon sync làm cả danh sách giật?
- Nút Archive có phản hồi trễ?
- UI có sai, ví dụ hiển thị note archived hoặc account cũ?
- CPU/frame budget có thực sự tăng khi những event xảy ra?

Không được bắt đầu tối ưu từ giả định “toàn bộ NotesScreen recompose nên phải chặn bằng mọi giá”.

## 3. Khái niệm chính: Compose không phải View redraw toàn cây

Compose ghi nhận các **state reads** và các scope được invalidate. Khi state liên quan thay đổi, nó có thể thực thi lại một phần composition và **bỏ qua (skip)** các composable đủ điều kiện có tham số chưa đổi.

```mermaid
flowchart TD
    A["State write"] --> B{"Scope đọc state bị invalidate?"}
    B -- "Không" --> Z["Không cần recompose scope đó"]
    B -- "Có" --> C["Recomposition được lên lịch"]
    C --> D{"Tham số child đủ điều kiện skip?"}
    D -- "Có" --> E["Skip child"]
    D -- "Không" --> F["Chạy lại child"]
    E --> G["Layout/Draw nếu cần"]
    F --> G
```

### Bốn nhầm lẫn hay gặp

1. Parent chạy lại **không nhất thiết** mọi child cũng chạy lại.
2. Một composable chạy lại **không nhất thiết** gây vẽ lại toàn màn hình.
3. Một state thay đổi **không nhất thiết** composition lại nếu read chỉ diễn ra ở Layout/Draw.
4. Skip được một composable **vẫn có chi phí** lưu và so sánh tham số.

**Tối ưu tốt không phải triệt tiêu mọi lần gọi lại**, mà giảm công việc ở đường nóng và duy trì cập nhật UI đúng.

## 4. Ba giai đoạn quan trọng của Compose

| Giai đoạn | Câu hỏi nền tảng | Ví dụ công việc | Chi phí đáng kiểm |
| --- | --- | --- | --- |
| **Composition** | UI gồm những node/modifier nào? | Gọi composables, đọc state, cấu hình node | Tính toán/sort/filter/list creation lặp |
| **Layout** | Node lớn bao nhiêu, nằm ở đâu? | Measure/placement, text layout | Đo text dài, remeasure quá nhiều |
| **Draw** | Vẽ các pixels thế nào? | Brush, graphics layer, canvas | GPU/overdraw/bitmap xử lý lớn |

### Điểm quan trọng

Một state thay đổi có thể dẫn tới recompose, relayout hoặc redraw **tùy state được đọc ở phase nào**. Nếu chỉ nhìn recomposition count mà frame giật vì bitmap decode trong draw/graphics, ta đang tối ưu sai nguyên nhân.

### Ví dụ

Khi scroll offset thay đổi mỗi frame:

- Đọc offset trong Composition có thể khiến Composition liên tục bị invalidate.
- Đọc offset trong **placement lambda** của `Modifier.offset { ... }` có thể chuyển việc cập nhật sang Layout.
- Đọc alpha trong `Modifier.graphicsLayer { ... }` có thể chuyển invalidation cần thiết sang Draw.
- Đổi phase không bảo đảm toàn bộ frame trở nên miễn phí; Layout/Draw vẫn tốn CPU/GPU tùy nội dung.

## 5. Recomposition nhiều nhưng rẻ vẫn có thể chấp nhận

Giả sử (số liệu **minh họa**, không phải đo thật):

| Màn/đoạn | Số lần composition chạy lại | Tổng CPU composition | Kết quả frame |
| --- | ---: | ---: | --- |
| Counter label | 120 | 3 ms | Không jank quan sát được |
| Notes filter/sort | 18 | 180 ms | Jank khi gõ |
| Animated icon | 120 | 11 ms | Frame vẫn trong ngân sách |
| Heavy chart redraw | 8 | 16 ms composition | Jank vì draw/graphics |

### Kết luận

- Counter 120 lần với tổng 3 ms thường ít đáng lo hơn filter 18 lần với tổng 180 ms.
- Sửa phần filter trước có cơ sở hơn “giảm count 120 xuống 10”.
- Bảng không nói 180 ms là thời gian của **một frame**; phải xem phân bố theo frame/scope trên trace.
- Tối ưu chart có thể cần giảm draw work, không liên quan skipping.

**Metric đích nên mô tả trải nghiệm:** frame pacing, response latency, CPU/battery khi gõ, thay vì chỉ đếm calls.

## 6. Dùng phân biệt ba loại số liệu

| Loại số liệu | Trả lời | Ví dụ |
| --- | --- | --- |
| **Recomposition/skips counts** | Scope nào thường được chạy lại/bỏ qua? | Layout Inspector |
| **Composition CPU time** | Scope composable/tính toán mất bao lâu? | Perfetto composition tracing |
| **Frame timing/jank** | Người dùng nhận khung hình đúng hạn không? | Macrobenchmark FrameTimingMetric, FrameTimeline |
| **Allocation/GC** | Có tạo object mới quá nhiều? | Memory profiler, Perfetto |
| **End-to-end latency** | Save/search/tap tới kết quả mất bao lâu? | Test markers + trace/benchmark |
| **DB/network/worker** | Có phải nguồn state phát quá nhiều hoặc I/O chặn? | Room queries, WorkInfo, fake backend |

Không dùng một cột “recomposition count” làm kết quả cuối khi mục tiêu là giảm giật trong editor.

## 7. Đặt giả thuyết có thể bác bỏ

Ví dụ:

> Khi gõ query, `NotesScreen` sắp xếp và lọc 2.000 note ngay trong composition cho mỗi lần phát state. Nếu chuyển thao tác nặng sang repository/ViewModel với cancellation, và chỉ chuyển kết quả đã tính tới UI, CPU composition sẽ giảm, p95 frame time cải thiện, mà kết quả search theo account/state không đổi.

### Bằng chứng yêu cầu

- Trace trước sửa thấy `filter/sort` nằm ở scope Composition của list.
- CPU time hoặc frame jank tăng theo lượng dữ liệu.
- Đường sửa thật sự đưa sort/filter ra khỏi composition.
- After trace không còn CPU nặng ở scope cũ.
- Benchmark cùng device/fixture cải thiện có ý nghĩa.
- Test title có dấu, title trùng, archive và account A/B vẫn đúng.

Nếu trace cho thấy bottleneck ở image decoding/SQLite chậm, giả thuyết này **bị bác bỏ**; không tiếp tục viết `remember` chỉ vì đã lên kế hoạch.

## 8. Thiết lập baseline đo công bằng

### Các biến cần khóa

- Cùng **APK/build variant** ở mức tối ưu phù hợp, cùng target/compile settings.
- Cùng **device/emulator model, API level, density, refresh rate**.
- Cùng **số lượng note**, body dài/ngắn, ảnh đính kèm và trạng thái archived.
- Cùng **account**, query string và lịch sự kiện WorkManager.
- Cùng **font scale, locale vi-VN, dark mode, orientation**.
- Cùng **network mode/fake backend** nếu test có sync.
- Có warmup/repetitions, không so một run cold với một run warm.
- Ghi thermal/battery/power-save state trên thiết bị thật.
- Tách **debug tracing** khỏi **performance benchmark** để tránh overhead.

### Hai bài đo khác nhau

1. **Diagnostic trace**: bật instrumentation để tìm nguyên nhân. Có thể chấp nhận overhead để thấy call stacks.
2. **Performance benchmark**: tắt diagnostic overhead cao và đo release-like build để xác nhận cải thiện.

## 9. Fixture chứa cả trường hợp dương và âm

Một fixture có giá trị:

| Account | noteId | Title | State | Sync |
| --- | --- | --- | --- | --- |
| A | n-01 | Cà phê sáng | ACTIVE | SYNCED |
| A | n-02 | Cà phê sáng | ACTIVE | PENDING |
| A | n-03 | Cà phê với bạn | ARCHIVED | SYNCED |
| A | n-04 | ĐIỆN THOẠI | ACTIVE | FAILED |
| A | n-05 | Hà Nội | DELETED | PENDING |
| B | n-01 | Cà phê sáng | ACTIVE | SYNCED |

Với `query="ca phe"` ở account A, UI mặc định phải trả **n-01 và n-02**, không được gộp title, không trả archived n-03 hoặc row B/n-01.

### Dữ liệu tải lớn

Bổ sung tập 2.000, 10.000 hoặc 50.000 notes **chỉ để benchmark**, với phân bố tiêu đề/body/state đại diện. Các con số chỉ là fixture thiết kế, không phải dữ liệu production.

### Vì sao test correctness quan trọng?

Một “tối ưu” lọc bớt 90% note có thể làm frame time đẹp hơn, nhưng nếu bỏ sót note hợp lệ thì đây là bug, không phải cải thiện.

## 10. Thiết kế phép đo lặp lại

Mỗi kịch bản nên có:

```text
Measurement ID: NOTES_SEARCH_TYPING
Build: before / after SHA
Device: Pixel-class API xx, 60/120 Hz recorded
Fixture: account A, 2000 ACTIVE notes
Input: type "ca phe" with deterministic cadence
Warmup: fixed policy
Iterations: >= repeatable count
Outputs:
  frame timing p50/p90/p95,
  jank count/percentage,
  composition trace for diagnostics,
  UI search result identities
```

Không chỉ ghi “chạy mượt hơn”. Ghi **sample count**, phân bố và biến thiên giữa runs. Khi dữ liệu ít hoặc noise lớn, kết luận nên là “chưa đủ bằng chứng”, không tự công bố tốc độ tăng.

## 11. Tần số quét màn hình và ngân sách frame

Với màn hình có tần số quét khác nhau, ngân sách trung bình giữa các cơ hội vẽ frame cũng khác:

| Tần số | Khoảng thời gian lý tưởng giữa frame |
| --- | ---: |
| 60 Hz | khoảng 16,67 ms |
| 90 Hz | khoảng 11,11 ms |
| 120 Hz | khoảng 8,33 ms |

**Đây là phép chia 1000 ms/tần số**, không phải ngưỡng “cứ frame > 16,67 ms là ANR”. Android hiện đại có FrameTimeline/deadlines và nhiều nguồn scheduling, nên dùng **metrics/framework** đúng cấu hình thay vì tự so bằng đồng hồ thiếu ngữ cảnh.

### Đừng nhầm jank và ANR

Jank: frame bị trễ, nhưng app vẫn phản hồi các sự kiện khác. ANR: một đường phản hồi được Android giám sát bị block/timeout. Một đoạn composable rất nặng có thể góp vào cả hai, nhưng cơ chế và test khác nhau.

## 12. Xây bản đồ đường dữ liệu trước tối ưu

```mermaid
flowchart LR
    DB["Room Notes/Outbox"] --> FLOW["Flow / Repository"]
    WM["WorkManager result"] --> FLOW
    FLOW --> VM["ViewModel UI State"]
    VM --> ROUTE["NotesRoute collectAsStateWithLifecycle"]
    ROUTE --> LIST["NotesList"]
    LIST --> ROW["NoteRow per note"]
    ROUTE --> BANNER["SyncStatusBanner"]
    ROUTE --> SEARCH["Search field"]
```

### Câu hỏi khi đọc code

- Thay đổi `syncStatus` có tạo **UiState mới chứa toàn bộ list** không?
- Có `map { notes.sortedBy... }` với mỗi state emission không?
- `List<NoteUiModel>` có bị tạo lại từng lần?
- Child row nhận cả `UiState` khổng lồ dù chỉ cần title và noteId không?
- Row có đọc scrolling offset hoặc text input query **không liên quan** không?
- Có `remember` keyed sai, giữ dữ liệu stale sau đổi account không?

**Mục tiêu không phải mọi child luôn skip.** Mục tiêu là vùng bị invalidate và công việc chạy tương xứng với dữ liệu thực sự thay đổi.

## 13. Layout Inspector: tìm vùng nghi ngờ

Android Studio **Layout Inspector** có thể hiển thị chỉ số số lần composable **recompose** và **skipped** trong phiên debug/tooling phù hợp.

### Quy trình

1. Chạy app với fixture đã chuẩn bị trên emulator/thiết bị đại diện.
2. Mở màn Notes, reset/ghi số đếm ở các scope cần theo.
3. Gõ `ca phe` rồi quan sát `NotesScreen`, `NotesList`, `NoteRow`, `SyncStatusBanner`.
4. Thực hiện một biến đổi khác, ví dụ Worker cập nhật `PENDING→SYNCED`.
5. Xác định scope nào recompose, scope nào bị skip.
6. Ghi loại event, device/API, state và screenshots của inspector.
7. **Chưa sửa ngay**: chuyển sang trace để biết scope ấy tốn thời gian bao nhiêu.

### Đọc kết quả đúng

- `NoteRow recompose 200 lần` là **tín hiệu cần điều tra** nếu row đắt, không phải kết luận lỗi.
- `NoteRow skip 200 lần` không có nghĩa không có chi phí so sánh parameters.
- Một child không recompose nhưng Layout/Draw bị invalidate vẫn có thể gây jank.
- Inspector có overhead; không dùng số đo khi Inspector mở như performance benchmark release.

## 14. Phân biệt recomposition count và CPU cost

Giả định có hai phương án đo:

| Metric | Trước | Sau thử nghiệm A |
| --- | ---: | ---: |
| NoteRow recompositions | 1.000 | 100 |
| Composition CPU tổng | 75 ms | 70 ms |
| p95 frame | 23 ms | 24 ms |
| Extra equals CPU | 2 ms | 15 ms |
| UI correctness | PASS | PASS |

Ở đây count giảm 90%, nhưng p95 frame **xấu hơn** và CPU equality tăng. Không thể tuyên bố tối ưu thành công.

### Cách trình bày kết luận

> “Thử nghiệm A giảm số lần recomposition nhưng không cải thiện frame timing; chi phí so sánh tham số tăng. Chúng tôi không giữ thay đổi A hoặc cần thử phương án khác.”

**Tránh KPI “100% composables skippable”** — có những composable rất rẻ để recompose, trong khi cưỡng ép skipping có thể đắt hơn.

## 15. Compose compiler reports: xem inference chứ không suy đoán

Compose compiler có thể xuất báo cáo những composable được đánh dấu `restartable/skippable` và các tham số được suy luận `stable/unstable`.

### Ví dụ Kotlin DSL

```kotlin
// Trong build.gradle.kts của module dùng Compose Compiler plugin:
composeCompiler {
    reportsDestination =
        layout.buildDirectory.dir("compose_compiler")
    metricsDestination =
        layout.buildDirectory.dir("compose_compiler")
}
```

### Để tránh cấu hình sai

- Cấu hình này áp dụng với Compose compiler Gradle plugin tương ứng phiên Kotlin/AGP của dự án.
- Nếu project dùng cấu hình compiler cũ, phải xem docs của version đó; không trộn flags/versions tùy tiện.
- **So reports của release-like build**, không tự suy từ một report debug.
- Compiler report là chẩn đoán tính ổn định/khả năng skip, **không phải profile thời gian chạy**.
- Tham số `unstable` không đồng nghĩa composable bắt buộc recompose với Strong skipping đang bật.

Nguồn: [Diagnose stability issues](https://developer.android.com/develop/ui/compose/performance/stability/diagnose).

## 16. Đọc báo cáo stability có ngữ cảnh

Đoạn giả định:

```text
restartable skippable scheme("[androidx.compose.ui.UiComposable]") fun NoteRow(
  stable noteId: String
  unstable note: NoteUiModel
  stable onClick: Function1<...>
)
```

Cách đọc:

- `restartable`: đây có thể là điểm bắt đầu recomposition scope.
- `skippable`: có khả năng skip nếu điều kiện tham số hợp lệ.
- `unstable note`: compiler không thể bảo đảm semantics stable theo contract.
- Với Strong skipping, tham số unstable được so bằng **reference identity**; nếu truyền đối tượng mới mỗi lần, row vẫn chạy lại.
- Tham số stable được so bằng **Object.equals**; phép so sánh lớn có thể tốn chi phí.

### Những suy luận sai

- “Unstable là bug”: sai. Một model có mutable data hoặc standard List có thể được coi unstable đúng lý do.
- “Skippable thì chắc chạy nhanh”: sai. Equality/slot storage tốn chi phí.
- “Thêm @Immutable là tự sửa”: sai nếu model thực chất mutable.
- “Hãy đổi mọi List thành ImmutableList”: chưa chắc có lợi nếu equality trên collection rất lớn.

## 17. Composition tracing trong Perfetto

Trace composition giúp xem **composable scope nào thực thi và chiếm bao nhiêu thời gian** gần sự kiện người dùng. Đây là bước liên kết recomposition count với chi phí CPU.

### Quy trình thực tế

1. Chạy phiên app và công cụ tracing tương thích.
2. Bắt trace quanh đoạn gõ search/scroll/worker status update.
3. Mở trong **Perfetto** và tìm main thread, các sections composition, frame timeline.
4. Xác định composable nào lặp, duration mỗi lần và tổng CPU.
5. So với Room query, bitmap decode, GC, binder/worker nếu có.
6. Gắn giả thuyết tới **một phần có thể sửa**.
7. Sau sửa, bắt trace cùng kịch bản và so.

### Thận trọng với trace overhead

Trace làm thay đổi lượng công việc được đo. Đừng lấy composition trace có overhead rồi công bố số p95 frame production. Dùng trace để **giải thích nguyên nhân**, Macrobenchmark để **đo tác động**.

Nguồn: [Composition tracing](https://developer.android.com/develop/ui/compose/tooling/tracing).

## 18. Recomposition tracing: tìm state write gây invalidation

Ở Compose Runtime Tracing **1.13.0+** trên thiết bị/emulator **API 29+**, chế độ recomposition tracing hỗ trợ liên kết **state writes và recompositions** trong Perfetto theo tài liệu cập nhật.

### Luồng minh họa

```text
WorkManager ACK r7
  → repository emits SyncProgress
  → UI state write
  → NotesRoute recomposes
  → NotesList may recompose
```

Trace giúp hỏi:

- State write **nào** gây recompose?
- Có phải `SyncProgress` vô tình nằm trong model truyền xuống từng `NoteRow`?
- Nếu note list không đổi, vì sao list child phải chạy lại?
- Có state read quá cao trong cây UI?
- Thay đổi này thực sự chiếm bao nhiêu composition CPU?

### Cài đặt (khi phiên thư viện đủ mới)

```kotlin
// Module app, phiên lấy từ Compose BOM tương thích:
// implementation("androidx.compose.runtime:runtime-tracing")
// Yêu cầu Runtime Tracing 1.13.0+ cho recomposition tracing.
```

Tài liệu cung cấp script `record_recomposition_trace.py` cho phiên tương thích; run script/flags phải lấy từ phiên tools thực dùng. **Recomposition tracing có overhead cao hơn composition tracing**: dùng để tìm nguồn invalidation, **không dùng số đo ấy làm benchmark chính thức**.

## 19. Macrobenchmark để xác nhận người dùng có được lợi không

Sau khi tìm và sửa nguyên nhân, đo hành trình thực bằng `Macrobenchmark` trên **release-like build** và thiết bị được kiểm soát.

### Metric phù hợp

- `FrameTimingMetric()` cho thời gian frame/jank theo hỗ trợ của framework.
- `StartupTimingMetric()` nếu thay đổi liên quan cold/warm startup.
- `TraceSectionMetric` hoặc custom tracing khi cần xác định một section đã định nghĩa.
- Memory/CPU profiling bổ sung, không suy trực tiếp từ frame timing.

### Hành trình benchmark

```text
Launch app with seeded Room database
→ Open Notes list
→ Search "ca phe" with deterministic input
→ Scroll through first 100 visible items
→ Toggle sync status from fake server
→ Open and archive a note
→ Repeat across iterations
```

Tách **setup/fixture** khỏi khoảng đo để không vô tình đưa việc cài app/seed DB vào số đo search. Cùng kịch bản cho before/after.

## 20. Mẫu Macrobenchmark test (khung minh họa)

```kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import androidx.test.ext.junit.runners.AndroidJUnit4

@RunWith(AndroidJUnit4::class)
class NotesSearchBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun searchAndScroll() = benchmarkRule.measureRepeated(
        packageName = "com.example.notebook",
        metrics = listOf(FrameTimingMetric()),
        compilationMode = CompilationMode.Partial(),
        startupMode = StartupMode.WARM,
        iterations = 8,
        setupBlock = {
            // Test fixture và trạng thái phải đã được
            // seed qua kênh riêng, không tạo note random.
        }
    ) {
        startActivityAndWait()

        // TODO: điều khiển UI với UiAutomator:
        // nhập từ khóa, scroll danh sách có định danh.
        // Không đặt Sleep(2000) thay cho idle/condition.
    }
}
```

> **Đây là skeleton, không phải benchmark hoàn chỉnh.** Khi tích hợp, thêm UiAutomator selectors/test data setup thực và chỉnh plugin/variant/permissions phù hợp. Các chỉ số đo chỉ có ý nghĩa khi block đo **thật sự thực hiện search/scroll** chứ không phải chỉ launch. Chọn `CompilationMode`/Baseline Profile theo mục đích và test runner API hỗ trợ.

## 21. Strong skipping mặc định ở Kotlin 2.0.20+ nghĩa là gì?

Với Compose compiler hiện đại, **Strong skipping** mặc định bật từ Kotlin **2.0.20**. Một restartable composable có thể được đánh dấu skippable ngay cả khi nhận tham số unstable, theo những điều kiện của compiler.

| Tham số | Khi Strong skipping bật | So sánh dùng để skip |
| --- | --- | --- |
| Kiểu stable | Có thể skip nếu giá trị không đổi | `equals()`/`==` theo contract |
| Kiểu unstable | Có thể skip nếu đối tượng không đổi | `===` (cùng instance) |
| Composable non-restartable | Không tự biến thành skippable | Không suy từ Strong skipping |
| Lambda trong composable | Có thể được compiler nhớ theo captures | Phụ thuộc captures và compiler |

### Ví dụ quan trọng

```kotlin
data class NoteRowUi(
    val id: String,
    val title: String
)

@Composable
fun NoteRow(note: NoteRowUi) {
    Text(note.title)
}
```

Nếu `NoteRowUi` được suy stable, `equals()` trên hai instance cùng nội dung có thể cho phép skip. Nếu một tham số là `List<NoteRowUi>` unstable, với Strong skipping **cùng một instance list** có thể được skip nhanh bằng `===`.

### Cảnh báo

- Không coi `unstable` đồng nghĩa “luôn phải recompose”.
- Không mặc định compiler sẽ skip **mọi** composable: restartability, context và state reads còn quyết định.
- Không sửa code bằng cách tạo mới toàn bộ unstable objects ở mỗi parent recomposition.
- Ngược lại, không mutate object/MutableList tại chỗ rồi hi vọng `===` phát hiện thay đổi: đó là **lỗi correctness**.

Nguồn: [Strong skipping mode](https://developer.android.com/develop/ui/compose/performance/stability/strongskipping).

## 22. Tối ưu đúng vùng bị invalidate thay vì chia Composable tùy hứng

Ví dụ một `NotesRoute` đọc **toàn bộ** state:

```kotlin
data class NotesUiState(
    val notes: List<NoteRowUi>,
    val syncProgress: Int,
    val query: String
)

@Composable
fun NotesRoute(state: NotesUiState) {
    Column {
        Text("Đồng bộ: ${state.syncProgress}%")
        SearchField(state.query)
        NotesList(state.notes)
    }
}
```

Mỗi `syncProgress` thay đổi làm parent scope cần xem xét cập nhật. Điều này **không chứng minh toàn bộ item recompose** nếu child skippable và tham số được giữ ổn định.

### Giả thuyết nên kiểm

Nếu trace cho thấy cả `NotesList` bị gọi lại đắt, có thể:

- Parent tạo `state.notes.map { ... }` mới mỗi lần.
- `NotesList` nhận cả `NotesUiState` chứ không chỉ list.
- `syncProgress` được truyền xuống mọi row dù chỉ banner cần.
- Có state read trong list scope không cần thiết.
- Parameter equality trên một model lớn tốn CPU.

### Sửa với phạm vi tối thiểu

Tách `SyncBanner(progress)` khỏi `NotesList(notes)`; truyền **giá trị cần thiết**, không phải mọi field trong một state lớn. Nhưng nên benchmark: một parent rất rẻ để recomposition có thể không đáng refactor phức tạp.

## 23. Anti-pattern: sort/filter trong Composition

```kotlin
@Composable
fun BadNotesList(
    notes: List<NoteRowUi>,
    query: String
) {
    // Có thể chạy lại khi scope này recompose.
    val visible = notes
        .filter { it.title.contains(query, ignoreCase = true) }
        .sortedBy { it.title }

    LazyColumn {
        items(visible) { note ->
            NoteRow(note)
        }
    }
}
```

Nếu list có 10.000 item, mỗi lần gọi lại có thể phải:

- Tạo list trung gian.
- Quét `O(n)` để lọc.
- Sắp xếp `O(n log n)`.
- Tạo allocations làm tăng GC.
- Gây jank nếu computation nằm trên main UI path.

### Không suy chỉ từ đoạn code

Nếu 5 note và composable hiếm recompose, thao tác ấy có thể đủ nhanh. Phải đo CPU/file trace. Việc cải thiện hiệu quả cần dựa **khối lượng thực tế** và phạm vi invalidation.

## 24. `remember` có key khi tính toán thật sự đắt

Nếu tập note được cung cấp dưới dạng **snapshot bất biến theo emission** và query được truyền có thay đổi kiểm soát, có thể cache:

```kotlin
@Composable
fun RememberedNotesList(
    notes: List<NoteRowUi>,
    query: String
) {
    val visible = remember(notes, query) {
        notes.filter {
            it.title.contains(query, ignoreCase = true)
        }.sortedBy { it.title }
    }

    LazyColumn {
        items(
            items = visible,
            key = { it.id }
        ) { note ->
            NoteRow(note)
        }
    }
}
```

### `remember` thực sự làm gì?

- Cache kết quả trong lifetime composition tại callsite.
- Tính lại khi **key khác theo equality semantics** mà Compose áp dụng.
- Không cache bền qua process death.
- Không tự chuyển công việc sang background thread.
- Không tránh một phép lọc lớn **khi query đổi mỗi phím gõ**.
- Không sửa bug nếu input list bị mutate tại chỗ mà hệ thống không quan sát.

### Dùng khi nào?

Khi cùng `notes/query` được dùng lại qua các recompositions **không liên quan** và trace chứng minh filter/sort tốn CPU. Nếu query đổi mỗi keystroke, upstream ViewModel/DAO vẫn thường phù hợp hơn.

## 25. Key thiếu có thể giữ dữ liệu stale

Ví dụ sai:

```kotlin
@Composable
fun WrongCachedList(
    notes: List<NoteRowUi>,
    query: String
) {
    // SAI: query thay đổi nhưng cache không tính lại.
    val visible = remember(notes) {
        notes.filter {
            it.title.contains(query, ignoreCase = true)
        }
    }
    // ...
}
```

Nếu user đổi `"ca"` thành `"ca phe"` khi list reference không đổi, UI vẫn có thể hiển thị kết quả của query cũ.

### Test bắt lỗi

1. Seed hai note `Cà phê` và `Cá cảnh`.
2. Nhập `"ca"`: cả hai có thể match theo chính sách normalization.
3. Đổi thành `"ca phe"`: chỉ note `Cà phê` match.
4. Assert đúng ID, account, trạng thái.
5. Test lại khi account A→B và khi note archived.

**Tối ưu giữ kết quả stale là regression nghiêm trọng hơn một khung hình trễ.**

## 26. `rememberSaveable` không phải cache xử lý nặng

`rememberSaveable` nhằm giữ một số **UI state phù hợp SaveableStateRegistry** qua Activity recreation/system recreation trong giới hạn Android Bundle, ví dụ field input nhỏ.

Không dùng nó để cất:

- Danh sách 50.000 `NoteEntity`.
- Bitmap ảnh đính kèm.
- Room database/repository object.
- HTTP response hàng MB.
- Search index hoặc cache lâu dài.
- Bí mật/tài khoản từ một session khác.

### Mẫu phù hợp

```kotlin
@Composable
fun SearchBox(onQueryChange: (String) -> Unit) {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    OutlinedTextField(
        value = query,
        onValueChange = { next ->
            query = next
            onQueryChange(next)
        }
    )
}
```

Khi app có ViewModel làm source of truth cho query, tránh vô tình tạo **hai trạng thái** (Composable và ViewModel) không đồng bộ. Với draft ghi chú phải tồn tại sau process death lâu dài, Room là giải pháp bền vững, không phải `rememberSaveable`.

## 27. `derivedStateOf` khi dữ liệu thay đổi thường xuyên nhưng output ít đổi

`derivedStateOf` hữu ích khi input state biến động liên tục nhưng **trạng thái UI quan sát** thay đổi ít.

Ví dụ scroll index đổi từ 25→26→27, nhưng một nút “Lên đầu” chỉ quan tâm người dùng đã rời vị trí đầu chưa.

```kotlin
@Composable
fun NotesWithScrollToTop(
    notes: List<NoteRowUi>
) {
    val listState = rememberLazyListState()

    val showScrollToTop by remember {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }

    Column {
        if (showScrollToTop) {
            Text("Đã cuộn khỏi đầu danh sách")
        }

        LazyColumn(state = listState) {
            items(
                items = notes,
                key = { it.id }
            ) { note ->
                NoteRow(note)
            }
        }
    }
}
```

### Vì sao hiệu quả?

`firstVisibleItemIndex` thay đổi nhiều lần khi scroll; kết quả boolean `>0` chỉ đổi tại ngưỡng. Parent chỉ quan sát giá trị derived khi có thay đổi hữu ích, giúp giảm unnecessary composition cho UI cần boolean.

### Vì sao không dùng mọi nơi?

- `derivedStateOf` có chi phí theo dõi dependencies và tính toán.
- Không giúp nếu output đổi tương ứng **mỗi input** (ví dụ hiển thị từng ký tự query).
- Không tự chuyển CPU-heavy filtering khỏi main.
- Có thể làm phức tạp code và khiến đọc state khó hiểu khi dùng quá mức.

## 28. `computedStateOf` ở Compose 1.13+

Tài liệu performance hiện hành có đề cập `computedStateOf` (Compose **1.13+**) như một lựa chọn mới bên cạnh `derivedStateOf` cho trạng thái tính toán theo state.

### Nguyên tắc áp dụng

- Chỉ dùng khi **Compose runtime của dự án có API này**.
- Đọc signature và semantics của đúng phiên BOM/library, không tự thay một API v1 khác tên theo trí nhớ.
- So chi phí tính toán, lượng invalidation và correctness bằng benchmark; không mặc định API mới luôn nhanh hơn.
- Nếu project chưa nâng runtime, `derivedStateOf` là lựa chọn quen thuộc cho trường hợp output đổi ít hơn input.

Tập trung vào **mối quan hệ giữa input và output**, không chọn tên API để “có tối ưu”.

## 29. Đọc scroll state quá sớm có thể ép Composition mỗi frame

Một ví dụ gây recomposition không cần thiết:

```kotlin
@Composable
fun TitleFollowingScrollBad(
    listState: LazyListState
) {
    // Đọc scroll offset trong Composition.
    val offset = listState.firstVisibleItemScrollOffset

    Box(
        Modifier.offset(
            y = offset.dp
        )
    ) {
        Text("Ghi chú")
    }
}
```

### Vấn đề

Khi offset thay đổi theo pixel, scope Composition đọc state ấy có thể bị invalidate liên tục dù chỉ cần **dịch vị trí** một node.

### Thận trọng về unit

`firstVisibleItemScrollOffset` trả **pixel**, còn `Modifier.offset(y = ...dp)` dùng **dp**. Code trên còn sai về chuyển đổi unit, làm UI dịch khác ở mật độ màn hình khác.

Chuyển state read vào placement lambda vừa có lợi về phase, vừa giữ đúng unit pixel.

## 30. Lambda modifier: chuyển cập nhật sang Layout

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.offset
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.IntOffset
import androidx.compose.foundation.lazy.LazyListState

@Composable
fun TitleFollowingScrollBetter(
    listState: LazyListState
) {
    Box(
        Modifier.offset {
            IntOffset(
                x = 0,
                y = listState.firstVisibleItemScrollOffset
            )
        }
    ) {
        Text("Ghi chú")
    }
}
```

Ở đây `listState.firstVisibleItemScrollOffset` được đọc khi **placement** lambda chạy thay vì trong composition scope. Khi offset đổi, Compose có thể cập nhật placement mà không recompose toàn bộ phần title.

### Điều phải kiểm

- Vị trí có đúng khi density, font scale, scroll, orientation thay đổi không?
- Có layout constraints/clip khiến element bị che không?
- Có jank thật từ composition trước đó không?
- Sau sửa, composition trace giảm nhưng **layout time** có tăng không?
- Nếu cần animation translation không làm thay đổi hit area/layout như mong muốn, cân nhắc dùng graphics layer thay vì layout offset.

Nguồn: [Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices).

## 31. Đọc alpha trong Draw thay vì Composition

Mẫu đọc alpha trực tiếp:

```kotlin
@Composable
fun AlphaBad(alphaState: State<Float>) {
    val alpha = alphaState.value // Composition read.

    Box(
        Modifier.alpha(alpha)
    ) {
        Text("Đồng bộ")
    }
}
```

Phiên bản dùng graphics layer:

```kotlin
@Composable
fun AlphaBetter(alphaState: State<Float>) {
    Box(
        Modifier.graphicsLayer {
            alpha = alphaState.value
        }
    ) {
        Text("Đồng bộ")
    }
}
```

### Cơ chế

Lambda `graphicsLayer` đọc state tại Draw/layer update thay vì đọc alpha trong Composition. Khi chỉ alpha đổi, có thể tránh composition/layout không cần thiết.

### Không đánh đồng hai modifier ở mọi trường hợp

- Graphics layer có overhead và có thể ảnh hưởng clipping/blending/rendering.
- Với một icon nhỏ/recomposition rẻ, tạo layer có thể không đem lại lợi ích.
- Nếu animation còn đổi layout size, chỉ chuyển alpha chưa xử lý layout work.
- Đo trên thiết bị đích: Perfetto + FrameTimingMetric, kiểm screenshot correctness.

## 32. Không cần hoist mọi state lên màn cha

State hoisting có lợi cho quản lý state, nhưng đưa mọi thay đổi pixel/animation lên route cấp cao có thể làm phạm vi invalidation rộng nếu route **đọc tất cả state**.

Ví dụ:

```text
NotesRoute reads:
  user account
  query
  all notes
  WorkManager progress every 100 ms
  per-item animation alpha every frame
```

Nếu mỗi per-item alpha là state riêng có thể được đọc ở `graphicsLayer` của row, không cần route đọc alpha mỗi frame.

### Cân bằng

- Hoist **business state** cần chia sẻ (account, danh sách note, search query).
- Để **local ephemeral UI state** ở owner thích hợp (pressed/hover, animation), nhưng vẫn có lifecycle rõ.
- Truyền lambda/state có chủ đích để child đọc trễ khi hợp lý.
- Không tạo hai nguồn sự thật cho cùng business value.
- Mọi refactor phải giữ accessibility/Back/navigation và account isolation.

## 33. Đừng ghi state đã đọc ngay trong Composition

Anti-pattern gây vòng recomposition:

```kotlin
@Composable
fun BadCounter() {
    var count by remember { mutableIntStateOf(0) }
    Text("Count: $count")
    count++ // SAI: write trong Composition sau read.
}
```

Read → Write → invalidate → Recompose → Write... có thể tạo recomposition loop và CPU/jank rất cao.

### Cách đúng

```kotlin
@Composable
fun GoodCounter() {
    var count by remember { mutableIntStateOf(0) }
    Button(onClick = { count += 1 }) {
        Text("Count: $count")
    }
}
```

Business state khác được khởi tạo/refresh bằng ViewModel event hoặc effect có key phù hợp, không ghi state tùy ý trong body composable.

## 34. Side effect bên trong composable cũng gây lỗi hiệu năng

Sai:

```kotlin
@Composable
fun BadNotesRoute(viewModel: NotesViewModel) {
    viewModel.refreshFromServer() // Gọi mỗi lần body chạy.
    NotesScreen()
}
```

Nếu `refreshFromServer` tạo coroutine/request, mỗi recomposition có thể kích hoạt thêm fetch, dẫn tới bão network → Room emissions → recompose thêm.

### Hướng đúng

- ViewModel init/load theo lifecycle thực.
- `LaunchedEffect(key1=accountId)` khi muốn trigger effect theo account.
- `DisposableEffect` khi cần register/unregister observer.
- Business sync bền vững vào WorkManager/outbox, không phụ thuộc recompose.
- Không tự tin `LaunchedEffect(Unit)` luôn đúng nếu cùng route reused cho account B; key và cancellation phải phản ánh owner.

### Test hồi quy

Tạo state emission liên tục trong màn Notes và đếm fake backend requests. Một emission không liên quan không được sinh HTTP refresh thừa; đổi account phải hủy/đổi đúng request.

## 35. Dùng UI models nhỏ thay vì truyền toàn entity

Room `NoteEntity` có thể chứa:

```kotlin
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val attachmentUris: List<String>,
    val updatedAtMillis: Long,
    val syncRevision: Long,
    val syncState: String
)
```

Nếu `NoteRow` chỉ hiển thị title/preview/status, truyền nguyên entity chứa body lớn và attachment lists có thể làm equality/allocations đắt hơn cần thiết.

### View model cho row

```kotlin
data class NoteRowUi(
    val accountId: String,
    val noteId: String,
    val title: String,
    val preview: String,
    val syncState: String
)
```

Đưa logic map từ entity → row model vào repository/ViewModel nếu profiling thấy cần. Không map mọi note mỗi lần WorkManager progress thay đổi không liên quan.

### Chú ý

Tách model không tự động tiết kiệm CPU nếu bạn **tạo lại hàng nghìn model** trên mỗi event. Cần giữ instance/revision đúng, quan sát allocations và tránh stale state.

## 36. Standard List, ImmutableList và chi phí equals

Theo tài liệu Compose hiện hành:

- `List<T>` tiêu chuẩn thường được compiler coi là **unstable**.
- Với Strong skipping, cùng instance `List` có thể được so nhanh bằng `===`.
- Nếu ép collection thành stable (ví dụ `ImmutableList` hoặc wrapper `@Immutable`), Compose có thể dùng **structural equals**.
- Với list lớn, phép `equals()` có thể phải so nhiều phần tử `O(n)`, khiến skip **đắt hơn** một recomposition rẻ.

### Tình huống

```kotlin
data class NotesSection(
    val title: String,
    val notes: List<NoteRowUi>
)
```

Đừng gắn `@Immutable` lên `NotesSection` chỉ để compiler thấy stable: standard `List` không bảo đảm bất biến và `equals` trên list lớn có chi phí.

### Ưu tiên

1. Xác minh Strong skipping đang bật.
2. Quan sát cùng list instance có được tái sử dụng không.
3. Tránh cấp phát list mới vô ích.
4. Nếu cần bất biến thật, dùng cấu trúc immutable đúng contract, **nhưng vẫn benchmark equality cost**.
5. Chỉ thêm stability annotation khi model và phép so sánh phù hợp; không viết annotation để che bug mutation.

## 37. Mô hình stable nhỏ có thể có lợi

Một UI model đơn giản:

```kotlin
data class NoteHeaderUi(
    val noteId: String,
    val title: String,
    val archived: Boolean
)
```

Nếu compiler biết các property stable và model bất biến theo semantics, `equals()` thường khá rẻ. Hai instance cùng nội dung vẫn có thể skip một child khi parent chạy lại, tiết kiệm đáng kể nếu child rất đắt.

### Khi nào không đáng?

- Row chỉ có một `Text` rẻ.
- Model có 50 nested collections và `equals` sâu.
- Child ít khi recompose.
- List UI luôn thay đổi cùng lúc với child (không có cơ hội skip).
- Chính phép compare đã chiếm phần lớn CPU.

**Phân tích code/compiler report là bước chẩn đoán; benchmark quyết định giữ phương án.**

## 38. `@Stable` và `@Immutable` là cam kết, không phải công tắc tối ưu

Hai annotation có ý nghĩa contract khác nhau:

- `@Immutable`: kiểu được coi bất biến theo semantic contract; các public values không thay đổi sau khi tạo.
- `@Stable`: tính ổn định và thông báo thay đổi tuân contract Compose; có thể dùng khi lớp mutable nhưng updates được quan sát đúng.

### Anti-pattern

```kotlin
@Immutable
data class WrongNoteUi(
    val title: String,
    val tags: MutableList<String>
)
```

Dù annotation tồn tại, `tags` có thể mutate mà Compose không biết. UI có thể skip khi lẽ ra cần cập nhật.

### Quy tắc

- Không gắn annotation để “làm đỏ thành xanh” trong report.
- Kiểm model không chứa mutable fields bị mutate ngoài observable state.
- Với lớp ở module không chạy Compose compiler, cân nhắc **wrapper UI nhỏ** thay vì buộc dependency Compose cho mọi domain model.
- Đo so sánh `equals()` trên model lớn.
- Kiểm rendering sau khi note title/body/archive/sync đổi, không chỉ count.

## 39. Không sửa stale UI bằng ép recomposition mọi nơi

Nếu `MutableList` bị sửa tại chỗ và UI không thấy thay đổi:

```kotlin
val notes = mutableListOf<NoteRowUi>()
notes.add(newNote)
// Không phải Compose observable State.
```

Sửa bằng cách:

- Dùng immutable snapshot mới trong `StateFlow`, ví dụ `state.value = state.value + newNote`.
- Hoặc dùng `SnapshotStateList` (`mutableStateListOf`) khi local UI state thực sự thuộc Compose và operations được Compose quan sát.
- Với dữ liệu business, ưu tiên Room transaction và `Flow<List<...>>`.
- Không dùng một `forceRecomposeCounter++` để che mutation bất hợp pháp.

### Lưu ý StateFlow

`MutableStateFlow` có cơ chế conflation dựa trên `equals`. Mutate cùng một mutable list rồi gán lại cùng reference có thể **không emit** thay đổi. Hãy coi dữ liệu đầu ra UI là immutable snapshots theo event.

## 40. Không tạo lambda mới vô ích một cách máy móc

Trước đây nhiều ví dụ khuyên `remember` mọi lambda:

```kotlin
@Composable
fun NoteRow(
    noteId: String,
    onOpen: (String) -> Unit
) {
    val click = remember(noteId, onOpen) {
        { onOpen(noteId) }
    }

    Button(onClick = click) { Text("Mở") }
}
```

Với **Strong skipping**, compiler có thể **memoize lambdas được tạo trong composables theo captures**. Thêm `remember` thủ công cho mọi callback không nhất thiết tăng tốc.

### Bẫy với key sai

```kotlin
val click = remember(noteId) {
    { onOpen(noteId) }
}
```

Nếu `onOpen` thay đổi mà `noteId` giữ nguyên, callback cũ có thể bị giữ. Cần key đúng hoặc dùng cách xử lý current callback theo contract; không đánh đổi hành vi click chỉ để giữ reference.

### Cần đo

- Callback thường xuyên được tạo lại và thực sự làm child expensive recompose?
- Compiler đã memoize chưa?
- Refactor có đổi sự kiện navigation/back/analytics không?
- Phí `remember`/slot table có lớn hơn lợi ích?

## 41. LazyColumn: `key` bảo toàn identity

Sai nếu dùng title làm key:

```kotlin
LazyColumn {
    items(
        items = notes,
        key = { it.title } // Sai khi hai note cùng tên.
    ) { note ->
        NoteRow(note)
    }
}
```

Hai ghi chú có thể cùng title `“Cà phê sáng”` nhưng khác `noteId`. Key trùng gây lỗi state/identity, không phải một phép tối ưu hợp lệ.

### Đúng

```kotlin
LazyColumn {
    items(
        items = notes,
        key = {
            "${it.accountId}:${it.noteId}"
        }
    ) { note ->
        NoteRow(note)
    }
}
```

Trong cùng một lazy list, key phải duy nhất và ổn định xuyên các lần update; **không dùng index** nếu item có thể thêm/xóa/reorder. Nếu accountId/noteId có dấu phân cách `:`, encode key theo scheme không va chạm hoặc dùng một value object saveable phù hợp tùy API.

### Vì sao key hỗ trợ performance?

Compose liên kết identity của item qua reorder, cho phép tái sử dụng state/slot đúng hơn. Nhưng key đúng chủ yếu là **correctness**, lợi ích performance cần đo thực tế.

## 42. LazyColumn `contentType` khi có nhiều loại item

```kotlin
@Composable
fun NotesFeed(items: List<FeedItem>) {
    LazyColumn {
        items(
            items = items,
            key = { it.id },
            contentType = { item ->
                when (item) {
                    is FeedItem.Note -> "note"
                    is FeedItem.SectionHeader -> "header"
                    is FeedItem.SyncHint -> "sync_hint"
                }
            }
        ) { item ->
            when (item) {
                is FeedItem.Note -> NoteRow(item.data)
                is FeedItem.SectionHeader -> Text(item.title)
                is FeedItem.SyncHint -> SyncBanner(item.message)
            }
        }
    }
}
```

`FeedItem` là sealed model app chưa khai báo trong đoạn code; ví dụ minh họa cách khai báo các loại layout.

### Khi hữu ích?

Một list xen kẽ header/note/image/sync banners; khai báo `contentType` giúp lazy layout tái sử dụng composition giữa item **cùng loại** phù hợp hơn.

### Không làm

- Không đặt mọi item một `contentType` ngẫu nhiên theo noteId; nó sẽ mất lợi ích pooling.
- Không dùng `contentType` để gộp dữ liệu khác identity.
- Không giả định `contentType` luôn giảm CPU nếu cả list chỉ có một loại row.
- Benchmark với scroll và dataset thực tế.

## 43. Tổ chức Room Flow, search query và StateFlow

Khi gõ từ khóa, một đường dữ liệu hợp lý:

```text
Query input (StateFlow)
      │
      ├── debounce theo UX
      │
Account state ──► Room / repository search
      │                │
      └───────────────► map to UI models (background)
                       │
                    StateFlow
                       │
               collectAsStateWithLifecycle
                       │
               NotesList/NoteRow
```

### Tránh ba lỗi

1. Chạy `notes.filter/sort` nặng trong body Compose mỗi phím.
2. Giữ kết quả tìm kiếm cũ sau khi người dùng đổi query/account.
3. Cho một event progress của WorkManager tạo lại **toàn bộ danh sách note models** dù nội dung note không đổi.

Compose hiển thị UI state. Repository/DAO xử lý tìm kiếm/cancel request cũ, còn accountId/state được lọc ở **SQL/repository** chứ không lấy tất cả note rồi lọc trên màn hình.

## 44. Ví dụ ViewModel chuyển công việc khỏi Composition

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.*

interface NotesRepository {
    fun observeActive(
        accountId: String
    ): Flow<List<NoteRowUi>>
}

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val accountId =
        MutableStateFlow<String?>(null)

    private val query = MutableStateFlow("")

    val rows: StateFlow<List<NoteRowUi>> =
        combine(
            accountId.flatMapLatest { id ->
                if (id == null) flowOf(emptyList())
                else repository.observeActive(id)
            },
            query.debounce(150).distinctUntilChanged()
        ) { notes, text ->
            notes to text
        }
            .mapLatest { (notes, text) ->
                val key = normalizeForSearch(text)
                if (key.isBlank()) notes
                else notes.filter {
                    normalizeForSearch(it.title)
                        .contains(key)
                }
            }
            .flowOn(Dispatchers.Default)
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                emptyList()
            )

    fun updateQuery(next: String) {
        query.value = next
    }

    fun switchAccount(next: String?) {
        accountId.value = next
    }
}
```

`normalizeForSearch` là hàm domain minh họa (xử lý dấu tiếng Việt, `đ`, NFC/NFD); `NoteRowUi`/`NotesRepository` là model của app.

### Giới hạn để không copy sai

- Đây là **khung dạy về dòng dữ liệu**, không phải tối ưu đầy đủ cho 50.000 note.
- `mapLatest` hủy coroutine cũ khi có emission mới, nhưng **một phép lọc CPU thuần chạy dài không tự ngắt ngay** nếu thiếu suspension/cancellation check; với dữ liệu lớn nên search trong Room SQL/FTS hoặc xử lý chunk có kiểm soát.
- `distinctUntilChanged`/`StateFlow` có thể tốn `equals()` trên model lớn; đo trước khi thêm nhiều lớp.
- `debounce(150)` là tham số UX minh họa, không phải chuẩn cho mọi máy.
- Khi A→B, StateFlow có thể giữ snapshot A trong lúc chờ B emit. UI cần state account-aware **Cleared/Loading** để không render A dưới B; chỉ có `flatMapLatest` chưa đủ bảo đảm điều này.
- Nếu backend trả response ngoài luồng, gắn request/account/revision để kết quả cũ không được ghi đè mới.

## 45. Tìm kiếm nên đặt ở DAO/FTS khi dữ liệu rất lớn

Với 50.000 note, nếu mỗi query:

```text
Room emits 50,000 rows
  → map 50,000 NoteRowUi
  → normalize 50,000 titles
  → filter
  → allocate list
  → Compose renders visible items
```

Ngay cả khi Compose chỉ dựng vài item đang nhìn thấy, upstream vẫn có thể tạo nhiều CPU/memory.

### Hướng cải thiện

- Xây `titleSearchKey`/`bodySearchKey` khi ghi/sửa.
- Query Room có WHERE accountId/state và pattern đúng chính sách.
- Cân nhắc FTS nếu cần full-text và dữ liệu lớn.
- Với `LIKE '%query%'`, leading wildcard thường ngăn B-tree prefix range optimization.
- Projection chỉ trả cột UI cần nếu phù hợp.
- Dùng Paging nếu dataset/UX cần và giữ `key` ổn định.
- Test tiếng Việt có dấu, tiêu đề trùng, archived/deleted, account A/B sau chuyển engine.

**Giảm DAO CPU có thể cải thiện frame time dù recomposition count không đổi.**

## 46. WorkManager progress không nên tạo lại toàn bộ list

```kotlin
data class NotesScreenUi(
    val items: List<NoteRowUi>,
    val pendingCommands: Int,
    val progressPercent: Int
)
```

Nếu mỗi progress tick đều chạy:

```kotlin
val newScreen = NotesScreenUi(
    items = roomNotes.map { it.toRowUi() },
    pendingCommands = pendingCount,
    progressPercent = progress
)
```

thì `items` là instance mới dù Room notes không đổi. Với Strong skipping, `List` unstable có thể được so bằng `===`: list mới làm child khó skip.

### Phương án

- Map rows **khi Room notes đổi**, không khi chỉ progress đổi.
- Tách `notesFlow` và `syncProgressFlow` khi đã có chứng cứ về lợi ích.
- `SyncBanner` chỉ đọc progress nếu các row không cần.
- `combine` vẫn dùng được, nhưng không remap toàn list trong lambda khi chỉ progress thay đổi.
- Đo allocations, composition CPU và số subscription; chia quá nhiều Flow cũng có chi phí.

## 47. Flow emissions khác số lần recomposition

| Event | Tầng quan sát | Không chứng minh |
| --- | --- | --- |
| Room emit | DAO/repository Flow | UI đã recompose |
| ViewModel emit | StateFlow | Mọi child đã recompose |
| Invalidation | Compose runtime | Frame bị jank |
| Recompose execute | Inspector/tracing | CPU cao nếu body rẻ |
| Skip | Compiler/runtime | So sánh tham số miễn phí |
| Layout/Draw | UI rendering pipeline | Lỗi nằm ở Composition |

Compose có thể gộp công việc theo scheduling, nên không nên mong số `Room emissions` bằng số `NoteRow recompositions`.

### Diagnostics an toàn

Log `emissionCount`, `rowCount`, revision, status và duration, không log raw body, authorization token, hay dữ liệu ghi chú của người dùng.

## 48. Banner cập nhật không nhất thiết cập nhật mọi row

```kotlin
@Composable
fun NotesScreen(
    notes: List<NoteRowUi>,
    syncProgress: Int,
    onOpen: (String) -> Unit
) {
    Column {
        SyncBanner(progress = syncProgress)

        LazyColumn {
            items(
                items = notes,
                key = {
                    "${it.accountId}:${it.noteId}"
                }
            ) { note ->
                NoteRow(
                    note = note,
                    onClick = { onOpen(note.noteId) }
                )
            }
        }
    }
}
```

Row không nhận `syncProgress`. Với Strong skipping và cùng list reference/memoized callbacks, row có cơ hội skip khi parent cập nhật banner.

**Đúng nghiệp vụ vẫn ưu tiên:** khi sync state của chính note thay đổi, row ấy phải cập nhật; account A→B không được giữ callback mở note A. Không được coi việc tách banner là thành công cho tới khi benchmark đo lợi ích.

## 49. Granularity hợp lý cho cập nhật một note

Giả sử chỉ `A/n-42` chuyển `PENDING→SYNCED` trong list 2.000 note. Cần:

- Row IDs/keys ổn định qua reorder.
- UI row model chỉ chứa dữ liệu row cần.
- Không đọc một `GlobalSyncProgress` trong mọi row nếu không liên quan.
- Repository giữ/không tạo lại snapshot của phần dữ liệu không đổi theo thiết kế.
- Flow vẫn cập nhật đúng row khi trạng thái thay đổi.

Có thể dùng per-item state khi thật sự hợp lý, nhưng **không mở 2.000 collectors hoặc state maps toàn cục** mà chưa đánh giá memory/lifecycle/maintenance.

## 50. Nhận diện phép `equals()` đắt

Model `NoteListSection` có 10.000 rows và bị ép stable:

```kotlin
data class NoteListSection(
    val items: List<NoteRowUi>,
    val selectedId: String?
)
```

Nếu compiler phải so structural equality, mỗi attempt skip có thể đi qua nhiều phần tử `items.equals`.

### Điều tra

- CPU trace có `ArrayList.equals`/`NoteRowUi.equals` nổi bật không?
- Tổng CPU giảm không dù recomposition count thấp?
- Compare same-instance vs new-but-equal list trong thí nghiệm riêng.
- `distinctUntilChanged` upstream có phát sinh deep equality không?
- Phép `equals` có đúng semantic khi một field thay đổi không?

Đừng override `equals()` trả `true` để UI dễ skip: làm thế có thể ngăn cập nhật title/status thật.

## 51. Thí nghiệm A/B/C cho filter/search

```text
Variant A:
  filter/sort trong NotesList body

Variant B:
  remember(notes, query) { filter/sort }

Variant C:
  DAO/repository filter/sort rồi emit UI rows
```

| Kết quả quan sát | Giải thích khả dĩ |
| --- | --- |
| B tốt hơn A khi query/notes không đổi | remember cache phép tính lặp |
| B vẫn chậm khi gõ từng ký tự | Query đổi liên tục, cache miss |
| C giảm CPU Compose và query latency | Đẩy computation ra khỏi composition |
| C chậm do DB scan/FTS config | Cần query/index/FTS tuning |
| C không cải thiện frame | Bottleneck có thể ở Layout/Draw/bitmap |

**Giữ cùng fixture và hành trình đo**, không đổi query, device hoặc account giữa A/B/C.

## 52. Báo cáo benchmark phải nêu biến thiên, không chỉ “tốt hơn”

Bảng sau là **số liệu giả định để học cách trình bày**, không phải kết quả đo trong dự án:

| Metric | Baseline | Variant C | Khác biệt |
| --- | ---: | ---: | --- |
| p50 frame duration | 14 ms | 11 ms | Giảm 3 ms |
| p95 frame duration | 27 ms | 19 ms | Giảm 8 ms |
| Jank rate | 18% | 10% | Giảm 8 điểm % |
| Composition CPU tổng | 150 ms | 65 ms | Giảm 85 ms |
| Query latency p95 | 90 ms | 43 ms | Giảm 47 ms |
| UI correctness | PASS | PASS | Không đổi |
| Account isolation | PASS | PASS | Không đổi |

### Tính diễn giải

- p95 giảm tương đối: `(27 - 19)/27 × 100 ≈ 29,6%`.
- Jank rate giảm **8 điểm phần trăm**, không phải 8%.
- Giảm từ 18% xuống 10% tương đương khoảng 44,4% tương đối; phải ghi rõ cách đo.
- Nếu biến thiên giữa các run lớn hơn phần cải thiện, **chưa có bằng chứng đủ mạnh**.

### Cần thu thêm

Ghi số iterations, CI host/device, API/refresh rate, thermal state, baseline compile mode, median/IQR hoặc khoảng tin cậy nếu phương pháp đủ mẫu, CPU/allocations và test data. Không suy từ một run.

## 53. Count giảm 8 lần nhưng frame time không đổi

```text
Before:
  800 recompositions, p95 frame 20 ms

After:
  100 recompositions, p95 frame 20 ms
  CPU composition nearly unchanged
```

**Không thể tuyên bố UI nhanh 8 lần.**

Có thể:

- Lỗi thật nằm ở Draw/Layout/Room/bitmap.
- Chi phí equals/slot storage thay thế phần CPU tiết kiệm.
- Một số scopes recompose ít hơn nhưng vẫn có cùng expensive drawing.
- Benchmark chưa thực hiện đúng search/scroll.
- Mẫu ít và noise che mất chênh lệch nhỏ.

Kết luận khoa học: “count giảm nhưng **chưa thấy cải thiện rõ ở frame time**”. Cân nhắc revert nếu refactor tăng complexity/rủi ro mà không có lợi.

## 54. Ảnh đính kèm và jank không đồng nhất với recomposition

Nếu note có ảnh lớn, đường nóng có thể là:

```text
Scroll new item
→ image source loaded from content URI
→ decode bitmap quá lớn trên main
→ native heap / GC pressure
→ frame missed deadline
```

### Sửa đúng nguồn chi phí

- Dùng image loader phù hợp Compose, decode thumbnail theo kích thước target.
- Không load full-resolution bitmap chỉ để hiển thị hàng 80dp.
- Cache có ngân sách và policy eviction.
- Dùng placeholder/error UI không block main.
- Không giữ mutex/Room transaction qua content URI/Binder call.
- Profile bitmap/native/graphics memory và frame time.

Gắn `@Immutable` vào model ảnh không tự sửa chuyện decode quá lớn.

## 55. Baseline Profile cải thiện khía cạnh khác

**Baseline Profiles** giúp tối ưu quá trình biên dịch/khởi động và những code paths trọng yếu trên Android có hỗ trợ. Chúng có thể giảm startup/jank nhưng **không trực tiếp thay đổi đồ thị state reads/recomposition**.

### Tách thí nghiệm

- Variant A: thay logic Composition/Flow.
- Variant B: chỉ bổ sung/cập nhật Baseline Profile.
- Variant C: A + B.
- Ghi `CompilationMode` và thiết bị/Android khi benchmark.
- Không quy cải thiện của B cho `remember` hoặc ngược lại.

Một đường profile đại diện có thể gồm: launch, Notes list, gõ query, scroll, mở Editor, Save. Không chứa dữ liệu ghi chú thật trong fixture.

## 56. Tương thích qua API/thiết bị vẫn phải được đo

Compose compiler quyết định phần skipping nhưng chi phí thực thay đổi theo thiết bị:

| Môi trường | Vấn đề đáng chú ý |
| --- | --- |
| API thấp nhất được hỗ trợ | CPU/RAM yếu, runtime compatibility |
| API mới nhất | Thay đổi window/lifecycle/IME |
| Thiết bị RAM thấp | Allocation/GC spikes |
| Màn 120 Hz | Ngân sách frame chặt hơn |
| Tablet/foldable | 2-pane, nhiều content/text layout |
| Thiết bị OEM | GPU/driver/power manager |
| Dark mode/font scale lớn | Text đo lại/không gian hiển thị |

### Giới hạn công cụ

Recomposition tracing Runtime Tracing 1.13+ yêu cầu thiết bị **API 29+** theo tài liệu hiện hành. App vẫn có thể hỗ trợ API thấp hơn; ở đó dùng các phép đo/diagnostics phù hợp, không coi absence của tracing là absence của jank.

Không chỉ benchmark flagship khi phần lớn người dùng chạy máy cấu hình thấp.

## 57. Đừng so debug emulator trước với release máy thật sau

So sánh sai:

```text
Before: debug build + Layout Inspector bật
        emulator cold, background load cao
After: release build + tracing tắt
       flagship thật đã warmup
```

Nếu kết quả tốt hơn không thể quy cho code, vì **quá nhiều biến cùng đổi**.

### So sánh công bằng

- Cùng device/API, build type/compile settings phù hợp.
- Cùng fixture, query, thao tác scroll và trạng thái sync.
- Cùng warmup, số iterations và network mode.
- Ghi thermal/battery state.
- Chẩn đoán bằng Perfetto có overhead riêng, kết luận performance bằng benchmark riêng.
- Khi bắt buộc đổi device để kiểm compatibility, so **baseline và candidate trên cùng device đó**, không so chéo device.

## 58. Correctness gate sau tối ưu

| Luồng | Kỳ vọng |
| --- | --- |
| Tìm `ca phe` | Chỉ trả note Cà phê đúng policy |
| Title trùng | Hai note khác ID đều hiện |
| Archive | ACTIVE ẩn, Archived vẫn có note |
| Edit title | Search key mới hoạt động, không stale |
| Sync PENDING→SYNCED | Đúng note thay icon/status |
| Offline Save | Room note+outbox commit trước nhãn saved |
| Account A→B | Không replay data A dưới UI B |
| Worker ACK cũ | Không đánh dấu revision mới đã synced |
| IME tiếng Việt | Không mất ký tự/cursor/draft |
| Back/rotation | State theo policy |
| Font scale lớn | Nút Save có thể tiếp cận |
| Scroll/reorder | Lazy key giữ đúng identity |
| Empty query | Vẫn giữ account/state filter |
| Process restart | Note đã commit còn, outbox recover |

**Một phương án giảm frame time nhưng làm sai dữ liệu/account/Save là regression, không phải tối ưu.**

## 59. Benchmark regression không phải “không recompose”

Test đơn vị ép `NoteRow` tuyệt đối không bao giờ recompose có thể:

- Phụ thuộc implementation của compiler/runtime.
- Chặn các cập nhật UI hợp lệ.
- Không đo người dùng thấy frame giật hay không.
- Bỏ qua Layout/Draw/GC bottleneck.

### Cần test ở đúng tầng

- Compose tests: tương tác, selectors, item identity, accessibility.
- Room/repository: query đúng, emissions, outbox transaction.
- Macrobenchmark: frame timing trên cùng kịch bản.
- Diagnostic tracing: CPU composition và state triggers.
- CI performance gate: dựa trên ngưỡng được hiệu chỉnh từ data thực, có phương pháp xử lý noise.

## 60. Mẫu quyết định giữ/bỏ một tối ưu

```text
Issue:
  Typing query on 2k notes causes jank.

Hypothesis:
  Sort/filter repeats in composition on every emission.

Before:
  Same device/API and fixture.
  Trace shows filter/sort cost, benchmark p95=X ms.

Change:
  Move search to DAO/repository,
  keep correct LazyColumn keys,
  do not force @Immutable on giant lists.

After:
  Same journey, p95=Y ms,
  CPU and variance recorded,
  all UI/Room/account tests passed.

Decision:
  Keep / Reject / Inconclusive.
  Risks: migration, low-RAM devices, memory/DB load.
```

**X/Y phải là số đo thật**. Không đưa các số liệu minh họa của bài vào release note như thể đã benchmark.

## 61. Quy trình điều tra nhanh khi team báo “Compose bị recompose quá nhiều”

```mermaid
flowchart TD
    A["User thấy jank / delay"] --> B["Tái hiện với fixture/device cố định"]
    B --> C["Macrobenchmark baseline frame timing"]
    C --> D{"Có performance bottleneck đáng kể?"}
    D -- "Không" --> E["Không tối ưu mù; theo dõi"]
    D -- "Có" --> F["Layout Inspector + Perfetto trace"]
    F --> G{"Nguồn chi phí?"}
    G -- "Composition" --> H["State reads, list allocation, stability, remember"]
    G -- "Layout / Draw" --> I["Deferred reads, graphics, text/bitmap"]
    G -- "DB / I/O" --> J["DAO queries, WorkManager, main-thread blocking"]
    H --> K["Thay đổi nhỏ theo giả thuyết"]
    I --> K
    J --> K
    K --> L["UI/Room/account regression tests"]
    L --> M["Benchmark cùng thiết bị/fixture"]
    M --> N{"Frame/CPU cải thiện và correctness pass?"}
    N -- "Có" --> O["Giữ change + rollout đo vitals"]
    N -- "Không" --> P["Revert/refine hypothesis"]
```

### Báo cáo tối thiểu nên có

- Màn và event gây chậm.
- Số lượng note/query/locale/API.
- Baseline frame time và CPU.
- Layout Inspector scope nghi ngờ.
- Composition/state-write trace với timestamps.
- Mã nguồn gây tính toán/invalidations.
- Thay đổi được giới hạn một giả thuyết.
- Trước–sau cùng kịch bản.
- Test correctness, account isolation và accessibility.
- Quyết định giữ/bỏ với caveats.

Nếu team chưa có benchmark thực, ghi rõ **đang điều tra** thay vì công bố “đã tối ưu”.

## 62. Case study tổng hợp: icon sync gây giật khi gõ

### Bối cảnh trước sửa

```text
Account A, 2,000 ACTIVE notes trong Room.
TextField nhập "ca phe" qua IME.
WorkManager emit progress 0..100.
ViewModel combine Room notes + progress.
Mỗi emission map 2,000 NoteEntity thành NoteRowUi.
NotesScreen filter/sort list ngay trong Composition.
UI có thêm ảnh thumbnail một số note.
```

### Ba giả thuyết

1. **Flow:** mỗi progress tick tạo lại 2.000 row models.
2. **Composition:** filter/sort 2.000 rows lặp trên main thread.
3. **Draw:** thumbnail decode/graphics là bottleneck thật.

### Kế hoạch xác nhận

- Ghi baseline cùng account/fixture trên máy có API đại diện.
- Inspector xem `NotesList`/`NoteRow` có thực thi nhiều không.
- Composition trace xem `filter/sort` có tốn CPU không.
- Recomposition trace (nếu phiên hỗ trợ) xem progress state write ảnh hưởng scope nào.
- Perfetto tìm bitmap/draw/GC, không bỏ qua vì count cao.
- Thử **chỉ** chuyển filter khỏi composition, không đổi ảnh.
- Thử **chỉ** tách progress Flow/map rows.
- Thử **chỉ** resize thumbnails.
- Chạy benchmark cùng inputs sau từng variant.
- Không công bố biến thể nào tối ưu nhất trước khi có số đo.

### Correctness bắt buộc

Query `ca phe` của A ra đúng hai note cùng title theo fixture; note archived không hiện trong ACTIVE; worker ACK cũ không ghi đè revision mới; account A→B không thấy dữ liệu A. Tránh phương án “làm nhẹ UI” bằng cách không hiển thị sync state hoặc xóa bớt note.

## 63. Bài thực hành

Mỗi bài là **một tình huống độc lập**, trừ khi đề nêu dùng chung fixture. Trước khi xem mục đáp án, hãy viết **Observed → Hypothesis → Measurement → Change → Regression test → Decision**. Các số liệu được ghi rõ là **giả định** và không đại diện cho sản phẩm thật.

### Bài 1 — Count tăng, frame vẫn tốt

Inspector báo `CounterLabel` recompose 300 lần trong 5 giây. Macrobenchmark frame p95 12 ms ở thiết bị 60 Hz; không có jank đáng kể ở đường thao tác.

**Yêu cầu:** Có phải tối ưu ngay count không? Nêu phép đo bổ sung trước quyết định.

### Bài 2 — Count thấp nhưng composition nặng

`NotesList` chỉ recompose 15 lần khi gõ query, nhưng trace cho thấy mỗi lần tính sort/filter 12 ms CPU trên main.

**Yêu cầu:** Ưu tiên sửa gì? Có thể dùng `remember` hay phải chuyển sang DAO/repository?

### Bài 3 — Số liệu before/after

Baseline p95 frame 30 ms, sau tối ưu 24 ms; test cùng thiết bị, fixture và build mode. Count recompose 800→250.

**Yêu cầu:** Tính tỷ lệ giảm p95 và giải thích vì sao không gọi đây là “tăng tốc 3,2 lần”.

### Bài 4 — Đọc state tại Composition

`listState.firstVisibleItemScrollOffset` được đọc trong body composable rồi truyền `Modifier.offset(y=offset.dp)`, tăng liên tục khi scroll.

**Yêu cầu:** Phân tích vấn đề performance và lỗi unit; đề xuất lambda modifier.

### Bài 5 — Alpha animation làm recompose

`val a = alphaState.value` được đọc ở Composition; modifier `alpha(a)` chạy trong một animation liên tục.

**Yêu cầu:** Có thể chuyển read sang phase nào, bằng API nào? Cần kiểm những hệ quả gì?

### Bài 6 — derivedStateOf có đáng dùng?

Nút “Lên đầu” chỉ cần boolean `firstVisibleItemIndex > 0` nhưng scroll index đổi nhiều lần mỗi giây.

**Yêu cầu:** `derivedStateOf` có hợp lý không? Khi nào nó lại không đáng?

### Bài 7 — remember thiếu key

`val visible = remember(notes) { filter(notes, query) }`. Người dùng đổi query, nhưng `notes` giữ nguyên reference.

**Yêu cầu:** Lỗi là gì, sửa key thế nào và test nào phát hiện?

### Bài 8 — Phương án cache không đổi mỗi phím

Team đổi `notes.filter` trong composition thành `remember(notes, query) { ... }`, nhưng mỗi ký tự query thay đổi và benchmark gần như không cải thiện.

**Yêu cầu:** Vì sao? Hướng tiếp theo?

### Bài 9 — Strong skipping và List

Compiler thấy `List<NoteRowUi>` unstable. Team lập tức chuyển thành `ImmutableList` để “nâng skippability”.

**Yêu cầu:** Giải thích `===` vs `equals()` khi Strong skipping bật, rủi ro với list 10.000 phần tử.

### Bài 10 — @Immutable trên MutableList

`@Immutable data class Row(val title: String, val tags: MutableList<String>)` được dùng. App mutate `tags.add(...)` mà UI không đổi.

**Yêu cầu:** Tại sao annotation không chữa được? Đề xuất model đúng.

### Bài 11 — WorkManager làm list map lại

Progress tick mỗi 100 ms làm ViewModel gọi `notes.map { it.toUi() }`, dù Room note không đổi.

**Yêu cầu:** Thiết kế lại nguồn state/mapper thế nào và cần đo gì?

### Bài 12 — Item key trùng title

Hai ghi chú khác ID cùng title `“Cà phê sáng”`. LazyColumn dùng `key = { it.title }`, team muốn đổi sang `index`.

**Yêu cầu:** Vì sao cả hai cách có rủi ro? Key tốt hơn là gì?

### Bài 13 — contentType

LazyColumn xen kẽ section header, note text-only, note có ảnh và sync hint. Không có `contentType`.

**Yêu cầu:** Chọn các content types hữu ích, phân biệt với key, cách kiểm performance.

### Bài 14 — StateFlow giữ snapshot A

Account A logout, B login. Vì query Flow của B chưa emit, StateFlow rows vẫn chứa ghi chú A trong một thời gian ngắn.

**Yêu cầu:** Đây là bug gì? Vì sao tối ưu `flatMapLatest` đơn lẻ chưa đủ?

### Bài 15 — MutableList sửa tại chỗ

`MutableStateFlow<List<NoteRowUi>>` đang giữ một MutableList; app gọi `mutableList.add(note)` rồi set lại cùng instance.

**Yêu cầu:** Vì sao UI có thể không cập nhật? Sửa theo snapshot/Room thế nào?

### Bài 16 — Image decode gây jank

Inspector thấy một vài row recompose, nhưng Perfetto phát hiện decode ảnh lớn/GC đúng thời điểm cuộn giật.

**Yêu cầu:** Có nên thêm `@Stable` vào row không? Tối ưu cái gì và đo gì?

### Bài 17 — Compose v1/v2/Tracing compatibility

Dự án dùng Compose runtime cũ trên thiết bị API 27; tài liệu về **recomposition tracing 1.13+** yêu cầu API 29+.

**Yêu cầu:** Có kết luận dự án không thể đo hiệu năng không? Đường thay thế là gì?

### Bài 18 — Baseline Profile và recomposition

Sau khi thêm Baseline Profile, startup/frame jank tốt hơn nhưng Inspector count không đổi.

**Yêu cầu:** Có mâu thuẫn không? Làm sao phân biệt cải thiện compilation và logic Compose?

### Bài 19 — Trước/sau sai môi trường

Before đo debug emulator có Layout Inspector bật; after đo release app trên máy thật flagship, cả hai cùng nhập query “ca phe”.

**Yêu cầu:** Vì sao kết luận tăng tốc từ code là không hợp lệ? Thiết kế lại benchmark.

### Bài 20 — Kế hoạch tối ưu tổng thể

Ứng dụng sổ tay có 2.000 ACTIVE notes, query tiếng Việt, 100 ticks WorkManager, title trùng, archived và hai account. Người dùng thấy jank trong lúc gõ.

**Yêu cầu:** Thiết kế một thí nghiệm có baseline, diagnostic tools, ít nhất 3 giả thuyết, 3 phương án sửa, phép đo trước–sau và tối thiểu 8 correctness assertions. Nêu tiêu chí chấp nhận/bác bỏ.

## 64. Tự đối chiếu và đáp án

**Bài 1:** Không tối ưu chỉ vì count 300. Cần biết tổng CPU composition, frame timing/jank/response latency và chi phí thực; scope rất nhẹ có thể recompose hợp lệ. Nếu không có bottleneck người dùng, ưu tiên phần rủi ro hơn.

**Bài 2:** Trace chứng minh filter/sort 12 ms/lần trên main là ứng viên. `remember(notes, query)` có thể giảm lần tính khi inputs không đổi, nhưng nếu query đổi từng phím thì vẫn chạy; thử DAO/repository/Dispatchers.Default, debounce/FTS khi thích hợp, benchmark và kiểm dữ liệu.

**Bài 3:** Giảm `(30-24)/30=20%` về p95. Count 800→250 giảm 68,75%, không đồng nghĩa latency nhanh 3,2 lần. Cần lặp đo, xác minh noise/variance và correctness.

**Bài 4:** Đọc scroll offset trong Composition gây invalidation liên tục; offset là **px** nhưng `offset(y=...)` thường nhận **dp**. Dùng `Modifier.offset { IntOffset(0, listState.firstVisibleItemScrollOffset) }` để đọc ở Layout placement và giữ đơn vị px đúng.

**Bài 5:** Dùng `Modifier.graphicsLayer { alpha = alphaState.value }` để đọc state ở Draw/layer phase. Kiểm rendering/blending/layer overhead, hit area, accessibility và frame timing; không mặc định tạo layer luôn nhanh hơn.

**Bài 6:** Hợp lý nếu input index đổi thường xuyên còn output boolean ít đổi; `remember { derivedStateOf { listState.firstVisibleItemIndex > 0 } }` giúp hạn chế composition không cần. Không dùng nếu output thay đổi mỗi input hoặc computation đã rẻ hơn overhead derived state.

**Bài 7:** Cache không theo `query` khiến search stale. Dùng `remember(notes, query)` hoặc chuyển search tới ViewModel/repository. Test thay query với cùng notes, assert danh sách IDs, archived và account.

**Bài 8:** Query đổi mỗi phím làm key thay đổi, `remember` tính lại. Chuyển filtering sang upstream với debounce/cancellation, search key/SQL/FTS; giữ kết quả chính xác. Đo CPU, query latency, frame timing.

**Bài 9:** Strong skipping mặc định Kotlin 2.0.20+: unstable List có thể skip qua `===` khi cùng reference; ép stable có thể dùng `equals()` trên nhiều phần tử `O(n)`. Với 10k items equality đắt; đo trước khi đổi. Hơn nữa bất biến thật phải được đảm bảo, không chỉ annotation.

**Bài 10:** `@Immutable` là contract, không làm MutableList bất biến. Mutate tags tại chỗ có thể không được Compose quan sát. Dùng immutable snapshots/thay model đúng, hoặc `SnapshotStateList` nếu state local cần observable mutation; test UI thay đổi sau cập nhật.

**Bài 11:** Map note list một lần theo Room note changes, tách progress signal để banner quan sát riêng, tránh map lại khi chỉ worker tick. Đo allocations, recomposition CPU, frame p95 và giữ row sync status cập nhật đúng.

**Bài 12:** Title có thể trùng; index thay đổi khi reorder/insert/archive dẫn đến state identity sai. Dùng key ổn định theo `accountId + noteId`, bảo đảm không va chạm, test reorder và mở từng note đúng ID.

**Bài 13:** Dùng contentType đại diện **layout kind** như `section_header`, `note_text`, `note_image`, `sync_hint`; key vẫn là identity riêng. Benchmark scroll/reuse với dataset có các loại, không dùng contentType theo từng noteId.

**Bài 14:** Đây là rò dữ liệu cross-account, không chỉ hiệu năng. `flatMapLatest` hủy collection cũ nhưng StateFlow có thể còn giá trị cuối trước khi B phát. UI phải gắn accountID với state, clear/hide A ngay khi session đổi, kiểm auth/Room query và test A→B khi backend chậm.

**Bài 15:** MutableStateFlow dựa vào equality để conflation; sửa cùng list instance rồi gán lại có thể không emit và Compose không biết list đổi. Phát immutable list mới hoặc Room transaction/Flow; không mutate model chia sẻ ngầm. Test add/archive/edit làm UI đổi đúng.

**Bài 16:** Không. Bottleneck là bitmap decode/GC/Draw. Dùng bounded thumbnail/image loader, cache hợp lý, off-main decode, profiler memory/Perfetto/FrameTimingMetric; benchmark khi cuộn và kiểm ảnh hiển thị đúng.

**Bài 17:** Không. Runtime/OS cũ không dùng được **chế độ recomposition tracing mới**, nhưng vẫn có Layout Inspector khi được hỗ trợ, composition tracing theo phiên tương thích, Perfetto/system tracing, Macrobenchmark/Profiler phù hợp và behavioral tests trên device API cũ. Có thể nâng runtime theo kế hoạch test compatibility.

**Bài 18:** Không mâu thuẫn: Baseline Profile cải thiện execution/compilation của code paths mà không đổi số state invalidations. Tách variants logic Compose và profile, giữ compilation mode/devices cố định khi đo.

**Bài 19:** Build variants, hardware, warmup, Inspector overhead và CPU khác nhau nên không cô lập biến code. Đo before/after trên cùng device, API, fixture, release-like build, không bật inspector trong performance benchmark và lặp nhiều lần.

**Bài 20:** Baseline trên cùng device/API/fixture, Macrobenchmark frame timing, trace Composition, Inspector counts và profiler CPU/allocations. Giả thuyết: Flow map toàn list theo progress; filter/sort trong Composition; bitmap decode/Draw. Sửa từng biến: tách progress, move search upstream, bounded image decode. Kiểm note đúng account/state/title tiếng Việt, duplicate title IDs, archived exclusion, rename search key, sync status đúng row, offline Room commit/outbox, stale ACK/revision, A→B isolation, Back/draft và scroll key. Chấp nhận khi frame/CPU cải thiện lặp lại và tất cả correctness tests pass; bác bỏ hoặc ghi inconclusive nếu chỉ count giảm/noise lớn hoặc có regression.

## 65. Checklist trước khi chấp nhận một tối ưu Compose

| Kiểm tra | PASS khi |
| --- | --- |
| Vấn đề gốc | Có hành vi chậm/jank tái hiện được |
| Baseline | Cùng build/device/fixture, có frame/CPU numbers |
| Hypothesis | Mô tả được state read/composition/DB/draw path |
| Inspector | Dùng để định vùng, không kết luận chỉ từ count |
| Compiler reports | Xác minh stability/skippability theo phiên |
| Trace | Có composition/CPU evidence gần sự kiện |
| Recomposition trace | Dùng khi version/API hỗ trợ, hiểu overhead |
| Strong skipping | Biết unstable `===`, stable `equals()` |
| @Stable/@Immutable | Không phá contract/không ép deep equality mù |
| remember | Keys đầy đủ, không giữ query/account stale |
| derived state | Output đổi ít hơn input đáng kể |
| Deferred reads | Đọc ở phase đúng, không sai px/dp |
| Lazy keys | ID ổn định; không dùng title/index khi reorder |
| contentType | Phân theo layout kind, không theo item ID |
| Flow | Không remap toàn list khi chỉ progress đổi |
| Search | Đúng dấu tiếng Việt, duplicate title, archived |
| Room | Local transaction vẫn nguyên tử |
| WorkManager | Sync ACK đúng revision/account |
| Account switch | Không replay A dưới B |
| Allocation | Không tạo model/list/bitmap vô ích |
| Frame timing | p50/p95/jank có lợi ích đáng tin |
| Device matrix | Không chỉ flagship; có máy RAM thấp/API đích |
| Correctness | Unit/Room/Compose/E2E tests vẫn pass |
| Accessibility | Font scale, content descriptions, focus không kém |
| Rollout | Theo dõi vitals/performance regressions |
| Decision | Keep/reject/inconclusive, minh bạch data và giới hạn |

## 66. Tài liệu chính thức

Các nguồn dưới đây đặc biệt hữu ích khi phiên Compose Compiler/runtime được nâng cấp:

1. [Android Developers — Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance): overview, recommended practices.
2. [Follow best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices): nhớ phép tính đắt, `derivedStateOf`, state reads và modifiers.
3. [Stability in Compose](https://developer.android.com/develop/ui/compose/performance/stability): stable/unstable/skip semantics.
4. [Strong skipping mode](https://developer.android.com/develop/ui/compose/performance/stability/strongskipping): Kotlin 2.0.20+, equality và lambda memoization.
5. [Diagnose stability issues](https://developer.android.com/develop/ui/compose/performance/stability/diagnose): Layout Inspector và compiler reports.
6. [Fix stability issues](https://developer.android.com/develop/ui/compose/performance/stability/fix): cân nhắc collections, annotations và chi phí compare.
7. [Composition tracing](https://developer.android.com/develop/ui/compose/tooling/tracing): Perfetto và recomposition tracing ở runtime phù hợp.
8. [Modifier breakdown by phase](https://developer.android.com/develop/ui/compose/performance/modifier-phases): Composition/Layout/Draw.
9. [Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo hành trình release-like.
10. [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): profile-guided compilation.
11. [Room — Accessing data using DAOs](https://developer.android.com/training/data-storage/room/accessing-data): Flow/query hợp lý.
12. [Android architecture](https://developer.android.com/topic/architecture): ViewModel/repository, UI state.

> **Phạm vi mã nguồn:** `NoteRowUi`, `NotesRepository`, `normalizeForSearch`, `FeedItem`, fake backend và fixture trong bài là **mẫu tự định nghĩa**, chưa có trọn bộ project/Gradle. Một vài đoạn là skeleton hoặc anti-pattern có chủ đích; cần ghép imports, dependencies, UI tags, database và macrobenchmark selectors phù hợp phiên app trước khi chạy. Không có Gradle, Macrobenchmark hoặc tracing nào được thực thi trong bước viết tài liệu này; kiểm thử và Content QA chuyên môn là quy trình tiếp theo.

## 67. Ghi nhớ

**“Giảm recomposition có chi phí cao” không đồng nghĩa “cấm mọi recomposition”.** Hãy bắt đầu từ triệu chứng người dùng, dựng baseline với **frame timing/jank/CPU**, dùng Layout Inspector và compiler reports để khoanh vùng, Perfetto để xác định scope/state write tốn chi phí, rồi mới chọn thay đổi **nhỏ và có thể bác bỏ**.

Nếu vấn đề là filter/sort trong composition, thử `remember` có key đúng hoặc chuyển search về ViewModel/Room. Nếu scroll/animation chỉ thay đổi vị trí/alpha, đọc state muộn bằng `Modifier.offset { ... }` hoặc `graphicsLayer { ... }` khi phép đo ủng hộ. Nếu danh sách thay reference mỗi WorkManager tick, xem lại upstream Flow/maps; đừng vội ép `@Immutable` cho một list hàng nghìn phần tử. Với Strong skipping hiện đại, **tham số unstable có thể được skip bằng `===`**, trong khi stable dùng `equals()` và phép equality lớn có thể gây hại.

**Mọi tối ưu phải bảo toàn nghiệp vụ Android offline-first:** ghi chú lưu trong Room, outbox, Sync state và revision đúng, hai title trùng không bị gộp, archived/deleted không lọt danh sách, tài khoản B không thấy note A, UI editor/Back/IME vẫn hoạt động. Đo **trước–sau cùng thiết bị, fixture và build mode**, lặp đủ lần và công bố cả biến thiên. Khi count giảm nhưng p95 không cải thiện, kết luận đúng là **chưa có lợi ích hiệu năng được chứng minh**.

**Bất biến cuối cùng:** chỉ giữ một thay đổi khi đã chứng minh rằng **chi phí thực trên đường tạo frame giảm**, người dùng thấy kết quả tốt hơn trên các thiết bị đại diện, và toàn bộ hành vi dữ liệu/giao diện còn đúng. Đây là cách tối ưu Compose dựa trên bằng chứng thay vì dựa trên hình thức của compiler report hoặc số lần recomposition.
