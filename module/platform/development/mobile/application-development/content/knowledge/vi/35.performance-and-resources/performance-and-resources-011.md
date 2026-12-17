# So sánh trước, sau tối ưu bằng kịch bản và điều kiện nhất quán

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — phát triển ứng dụng Android/iOS với SDK native, vòng đời, quyền truy cập, lưu offline, tác vụ nền và lựa chọn công nghệ đa nền tảng — một thay đổi được gọi là *tối ưu hiệu năng* chỉ khi có thể **chứng minh lợi ích trên cùng nhiệm vụ, bằng phép đo đủ đáng tin và không đánh đổi tính đúng đắn**.

Sau bài học, người đọc có thể:

1. Viết **câu hỏi hiệu năng có thể kiểm** thay vì nói chung “ứng dụng nhanh hơn”.
2. Định nghĩa **kịch bản đo (scenario)** với trạng thái khởi đầu, dữ liệu, thao tác, điểm bắt đầu/kết thúc và điều kiện PASS.
3. Giữ nhất quán **thiết bị, OS, build variant, compiler/AOT, cache, database, mạng, permissions, pin, nhiệt độ, độ sáng, locale** và các điều kiện khác.
4. Chọn metric đúng: **startup, time-to-interactive, thời gian thao tác, frame timing/jank, memory, CPU, I/O, traffic, năng lượng và chi phí sync**.
5. Dùng **AndroidX Macrobenchmark, Microbenchmark, Perfetto/Android Studio Profiler** và **XCTest performance tests, Instruments, os_signpost** theo đúng phạm vi.
6. Phân biệt **cold/warm/hot launch**, warmup, run đo, run thất bại và cache state.
7. Phân tích nhiều mẫu bằng **median, p90/p95, khoảng biến thiên, paired differences, confidence interval khi phù hợp**, và phân biệt thay đổi thực với noise.
8. Thiết kế **A/B, ABBA/counterbalanced, paired block và control group** để giảm thiên lệch do thiết bị nóng dần hoặc môi trường thay đổi.
9. Kiểm **guardrails chức năng**: không mất phiếu đã lưu, không double-submit, không thay semantics offline, không rò dữ liệu account khác.
10. Ghi **báo cáo trước–sau, bằng chứng traces, giới hạn kết luận và kế hoạch xác minh qua rollout**.

## 1. Vì sao so sánh trước–sau dễ sai?

Một lập trình viên giảm thời gian mở danh sách trên máy cá nhân từ 1.200 ms còn 760 ms. Con số nghe có vẻ tốt, nhưng bản trước được đo khi điện thoại vừa khởi động và database cache lạnh; bản sau đo khi toàn bộ ảnh đã cache trong RAM. Thay đổi 440 ms **có thể do cache, không phải patch**.

Một nhóm khác thấy CPU thấp hơn 30% sau khi bỏ ảnh preview, nhưng người dùng không còn xem được bằng chứng hư hỏng của phiếu kiểm tra. Đây không phải “tối ưu” đáp ứng mục tiêu; nó là **cắt chức năng**.

Một phép đo chất lượng phải trả lời đồng thời:

- **Cùng một công việc?** Số hàng, ảnh, kết nối, kết quả cuối và user action giống nhau?
- **Cùng điều kiện?** Thiết bị/OS/compiler/cache/thermal và phương pháp đo tương đương?
- **Độ biến động có được biết?** Đo một lần hay nhiều lần, có outlier/trượt tần số CPU?
- **Metric liên quan trải nghiệm?** Giảm CPU mà thời gian tải tăng gấp đôi có phải đúng mục tiêu?
- **Không gây regression?** DB save còn bền, permission flow đúng, dữ liệu không bị nhầm account?

### 1.1. Phân biệt ba loại kết luận

| Loại | Phát biểu | Độ mạnh |
| --- | --- | --- |
| Quan sát | “Một lần chạy bản B mất 760 ms.” | Thấp |
| So sánh có kiểm soát | “Median của 10 vòng B thấp hơn A trong cùng kịch bản và máy.” | Tốt hơn |
| Kết luận có điều kiện | “Trên Device A/OS X/build profile P, B giảm median latency và p90 trong các paired runs, không vi phạm guardrails.” | Phù hợp báo cáo |

Đừng biến kết luận có điều kiện thành “mọi thiết bị Android/iOS đều nhanh hơn 36,7%”.

### 1.2. Performance khác correctness

**Correctness** hỏi “có hoàn thành đúng việc không?”, **performance** hỏi “tiêu tốn bao nhiêu thời gian/tài nguyên để làm việc đúng?”. Chạy một truy vấn trả thiếu 20% dòng có thể nhanh hơn nhưng **không tương đương về workload**.

### 1.3. Đo để ra quyết định, không để tô đẹp biểu đồ

Trước khi thay code, xác định sản phẩm đang muốn cải thiện: người dùng không chờ quá lâu khi mở màn, scroll bị giật, app bị kill vì memory hay pin tụt do location polling. Đo **metric gắn với nỗi đau đó**, rồi dùng CPU/trace/memory để tìm nguyên nhân; không chọn metric sau khi đã thấy số đẹp.

## 2. Bài toán xuyên suốt: Field Inspection

Ứng dụng giả định **Field Inspection** cho nhân viên kiểm tra thiết bị trên Android và iOS. Người dùng mở danh sách phiếu offline, tìm phiếu, nhập số liệu, gắn ảnh và đồng bộ sau khi có mạng. Một màn hình danh sách hiện cuộn giật và mở chi tiết mất nhiều thời gian vì ảnh thumbnail đang được decode chưa tối ưu.

### 2.1. Dữ kiện thực hành cố định

| Thành phần | Fixture giả định |
| --- | --- |
| Account | `U7`, tenant thử nghiệm riêng |
| Dataset chính | 1.000 phiếu synthetic, các ID từ `INSP-0001` đến `INSP-1000` |
| Phiếu cần thao tác | `INSP-0204`, áp suất 120 kPa, local revision 7 |
| Trạng thái offline | 200 phiếu `PENDING_SYNC`, 800 phiếu `SYNCED` |
| Thumbnail | 200 ảnh JPEG fixture, mỗi ảnh 512×512 pixels, cùng nội dung và codec |
| Attachment dùng khi lưu | 1 ảnh JPEG `2 MiB`; kích thước pixel được ghi riêng |
| Local DB | Schema v3 với dữ liệu seed xác định, cùng nội dung cho A/B |
| Mạng | Chế độ OFFLINE, hoặc test server giả định có response delay 300 ms cố định |
| Kịch bản người dùng | Cold start → danh sách → scroll 30 hàng → tìm INSP-0204 → mở → sửa → lưu local |
| Biến thể A | Build `1.8.0` trước tối ưu |
| Biến thể B | Build `1.8.1` sau tối ưu thumbnail/cache |

Đây là **dữ kiện synthetic để học**, không phải số liệu thực nghiệm từ sản phẩm. Kích thước dữ liệu, tài khoản, nguồn ảnh và dữ liệu đầu ra phải như nhau khi so A/B. Không có `SPECIAL_NOTE` hoặc `PRACTICE_CONTEXT` bổ sung.

### 2.2. Mục tiêu của thay đổi

Giả thuyết cần kiểm:

> Bản B giải mã thumbnail off-main và tái sử dụng các ảnh đã được resize, giảm jank khi cuộn 30 hàng, trong khi kết quả danh sách và các thao tác offline vẫn đúng.

**Điều kiện thắng dự kiến** (số ngưỡng giả định do nhóm chọn, không phải SLA Android/iOS toàn cầu):

1. Median thời gian mở danh sách giảm ít nhất 10%.
2. p90 frame duration trong đoạn scroll giảm ít nhất 15%.
3. Không tăng peak memory quá 10% so baseline ở cùng workload.
4. Kết quả gồm đúng 1.000 phiếu và 200 pending, không có ID trùng/thiếu.
5. Lưu phiếu INSP-0204 bền vững qua restart, không đổi trạng thái thành synced khi vẫn offline.

### 2.3. Phải có guardrails bên cạnh metric

~~~mermaid
flowchart TD
    A["Chọn kịch bản và fixture"] --> B["Đo baseline A"]
    B --> C["Tối ưu có giả thuyết"]
    C --> D["Đo candidate B với cùng điều kiện"]
    D --> E{"Correctness guardrails PASS?"}
    E -->|Không| R["Không chấp nhận tối ưu"]
    E -->|Có| F{"Lợi ích vượt noise và ngưỡng?"}
    F -->|Có| G["Thử thêm thiết bị và rollout"]
    F -->|Chưa rõ| H["Tăng mẫu/cô lập biến"]
    F -->|Không| I["Đánh giá lại patch"]
~~~

### 2.4. Scope bài này

Trọng tâm là **thiết kế và diễn giải phép so sánh**, không phải liệt kê thủ thuật tăng tốc không có bằng chứng. Bất kỳ tối ưu nào như lazy list, caching, Baseline Profile hay background processing đều phải được đặt dưới một *scenario contract* và đo lại.

## 3. Từ phản hồi “chậm” thành phép đo có thể kiểm

### 3.1. Vấn đề và câu hỏi phải cụ thể

Mơ hồ: “Ứng dụng chậm trên iPhone.”

Cụ thể: “Trong build release-like, từ khi nhấn hàng INSP-0204 đến khi tiêu đề, áp suất và ảnh preview tương ứng được hiển thị đầy đủ, median latency và p90 trên iPhone test có giảm khi dùng thumbnail resize trước không?”

### 3.2. Phải định nghĩa endpoint

Khi đo “mở màn”, có nhiều endpoint:

- App process bắt đầu.
- Activity/Scene tạo xong.
- Frame đầu tiên xuất hiện.
- Nội dung có thể đọc và thao tác được.
- Danh sách đã tải 1.000 records từ local DB.
- Thumbnail của vùng viewport đã decode xong.

**Frame đầu không nhất thiết bằng màn đã sẵn sàng tương tác.** Viết rõ start event và end event; nếu A dừng đo khi spinner hiện còn B dừng khi dữ liệu hiện, so sánh vô nghĩa.

### 3.3. Mục tiêu và hàng rào

Một mục tiêu tốt:

~~~text
Scenario: S03_OpenInspection
Metric: time_to_content_ready_ms (monotonic)
Target: median <= 800 ms; p90 <= 1100 ms
Guardrails:
  inspectionId=INSP-0204
  pressure=120 kPa
  localRevision=7
  imagePreviewChecksum unchanged
  no crash/data loss
Environment:
  same device, OS, data, flags, network, compiler state
~~~

Ngưỡng trên là **hợp đồng thử nghiệm giả định** do nhóm chọn, không phải chuẩn hiệu năng do Google/Apple bảo đảm.

### 3.4. Nguyên nhân gốc chưa cần biết trước phép đo

Trước tiên đo baseline đúng. Sau đó dùng trace để xác định có phải main-thread decode, DB query, GC, excessive recomposition hay network. **Không đổi nhiều đoạn code đồng thời** rồi chỉ đo lại một lần.

### 3.5. Phân biệt throughput và latency

Latency là thời gian một thao tác; throughput là số đơn vị công việc/giây. Nén 100 ảnh/giây không nói gì về thời gian preview của **một ảnh đang thấy** nếu xếp hàng dài; throughput tăng có thể đi kèm p99 latency tệ hơn. Định nghĩa metric theo nhiệm vụ.

### 3.6. Biết khi nào không nên tối ưu

Nếu chậm 20 ms nằm trong nhiễu chạy và không ảnh hưởng user nhưng patch làm cache phức tạp, có thể **không đáng đánh đổi bảo trì, RAM hoặc tính đúng đắn**. Quyết định dựa mục tiêu sản phẩm và dữ liệu, không dựa “số càng nhỏ càng tốt”.

## 4. Scenario contract: đặc tả một phép đo tái lập được

### 4.1. Mỗi kịch bản là một bản hợp đồng

Đặt tên và version cho scenario, không chỉ ghi “chạy benchmark màn hình chính”. Một scenario gồm:

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| `scenario_id` | `S02_ScrollInspections_v1` | Theo dõi thay đổi workload |
| Build A/B | `1.8.0`/`1.8.1` cùng release profile | So code tương đương |
| Fixture | 1.000 phiếu, 200 JPEG 512×512 | Kiểm đúng khối lượng |
| Starting state | Đã login U7, database v3 seed xong | Loại first-run/setup |
| Network | Offline, airplane mode theo thiết bị | Tránh server variance |
| Cache | Cold disk cache hoặc warm thumbnail cache theo định nghĩa | Tránh bias |
| UI action | Fling danh sách 30 hàng từ đầu tới cuối | So cùng thao tác |
| Start marker | `scroll.start` | Mốc đo |
| End marker | `scroll.completed` | Mốc kết thúc |
| Metrics | Frame timing, jank frames, peak memory | Gắn với triệu chứng |
| Validity | Không bỏ hàng; không crash; đủ frame samples | Không lấy run sai |
| Iterations | Warmup 3, measure 10; 3 sessions/ngày thử | Có phân phối |

Các con số warmup/iterations là ví dụ thiết kế. Số vòng đủ hay chưa phải dựa độ biến động và chi phí chạy; không dùng một số vòng như quy tắc toàn ngành.

### 4.2. Đặc tả dạng YAML minh họa

~~~yaml
scenarioId: S02_ScrollInspections_v1
platform: android
user: synthetic-U7
preconditions:
  databaseSchema: 3
  totalInspections: 1000
  pendingSync: 200
  thumbnailCount: 200
  thumbnailDimensions: "512x512"
  network: offline
  listScrollPosition: top
  cacheMode: warm-thumbnail-disk
action:
  kind: fling
  fromRow: 1
  toRow: 30
  targetControl: inspection_list
metrics:
  - frame_duration_p90_ms
  - jank_frame_count
  - peak_memory_mib
validity:
  expectedItems: 1000
  duplicateIds: 0
  noCrash: true
~~~

Đây là **dữ liệu minh họa nằm trong tài liệu**, không phải file cần sinh hay cấu hình thật của framework. Khi triển khai, schema scenario phải được version hóa và kiểm validation.

### 4.3. Thiết lập dữ liệu có checksum

Seed 1.000 records từ một fixture deterministic (random seed cố định, ID cố định, vị trí ảnh cố định). Ghi checksum của fixture; **không dùng production account/data thật**. Nếu bản B dùng SQLite schema mới, phải seed dữ liệu tương đương về **logic** và kiểm query results trước benchmark.

### 4.4. Chọn điểm start và stop có cùng nghĩa

Ví dụ “Mở chi tiết”:

~~~text
Start: UI nhận click có chủ đích vào INSP-0204.
Stop: title + pressure + status + thumbnail đầu tiên
      đều hiển thị và tương tác được.
~~~

Không dừng ở `onCreate` của Android hoặc `onAppear` của SwiftUI nếu người dùng chưa nhìn thấy dữ liệu. Đối với UI automation, cần một element **contentReady** gắn với state đã render, không chỉ màn skeleton.

### 4.5. Không thêm sleep thay readiness

Sai: “Tap phiếu → đợi cố định 2 s → đo xong”. Nếu bản A cần 2,5 s, test đang cắt đuôi; nếu B cần 0,2 s, phần sleep làm che lợi ích. Nên đợi **điều kiện readiness** (node/trace event/query state) với timeout tối đa để phát hiện failure, không dùng timeout làm metric.

### 4.6. Một scenario không nên gồm quá nhiều biến

Đo tổng “mở app → đăng nhập → xin quyền → chụp ảnh → sync” rất gần end-to-end user journey, nhưng khó xác định bottleneck. Tạo **scenario nghiệp vụ lớn** để biết impact và **scenario nhỏ** cho startup, scrolling, image decode, DB query để chẩn đoán nguyên nhân.

### 4.7. Tính tương đương về kết quả

Mọi run chỉ hợp lệ nếu:

- Kết quả list đúng 1.000 IDs, không thiếu pending draft.
- Phiếu INSP-0204 có áp suất và revision đúng.
- Thumbnail thể hiện cùng ảnh (checksum/visual target).
- Không bỏ validation, loading/error hay required permissions.
- Không tắt đồng bộ/offline capability để giảm CPU.
- Không cắt progress indicator khiến người dùng không nhận được feedback.

Nếu guardrail FAIL, ghi run là **INVALID/FAIL FUNCTIONAL** và điều tra, không dùng số nhanh hơn làm evidence tối ưu.

## 5. Giữ điều kiện nhất quán giữa A và B

### 5.1. Thiết bị và hệ điều hành

Ưu tiên **cùng một thiết bị vật lý**, cùng OS build, cùng security patch/system services cho phép; kiểm thêm nhiều device sau khi có kết quả trong cùng device. Nếu đổi điện thoại giữa A và B, khác CPU/RAM/thermal/driver có thể lớn hơn hiệu ứng patch.

### 5.2. Build phải tương đương

Trên Android giữ các biến:

- Release-like variant, debuggable/profileable state và mức tối ưu compiler.
- R8/minification, resource shrinking, baseline profile/profile installer.
- `minSdk/targetSdk`, feature flags và code/data migrations.
- Dependency versions và asset compression.

Trên iOS giữ:

- Build configuration (Release/optimized), Swift compiler settings.
- Signing/entitlements khi ảnh hưởng code path.
- Cùng feature flags, resource bundle, framework version.
- Benchmark harness và test target giống nhau.

Nếu A debug và B release thì **không có phép so sánh tác động một patch đơn lẻ**.

### 5.3. Nhiệt độ và trạng thái nguồn

CPU/GPU có thể bị hạ xung khi máy nóng, pin thấp hoặc bật tiết kiệm pin. Ghi **nhiệt độ/thermal state nếu có API hợp lệ**, battery percentage, charger connected, Low Power Mode/Battery Saver và thời gian nghỉ giữa blocks. Tránh đo A lúc máy mát rồi B khi máy đã nóng.

### 5.4. Nguồn điện có thể thay kết quả

Khi benchmark cần nối máy tính để điều khiển, trạng thái sạc/USB cũng ảnh hưởng power profile. Giữ nhất quán trong cùng cặp chạy; khi đo **pin/energy**, tránh kết luận từ việc pin % thay trong lúc đang sạc, và sử dụng công cụ năng lượng thích hợp.

### 5.5. Network và backend

Nếu màn lấy API, có thể:

1. Dùng **local fake server** cho latency ổn định nhằm so code path.
2. Dùng **network shaping** có tham số (latency/loss/bandwidth) ghi rõ.
3. Có thêm **real-world network validation** sau.

Không so “A trên Wi-Fi công ty” với “B trên LTE ngoài đường”. Real server có cache/load/deploy thay đổi; request IDs và server processing time giúp phân tách client vs backend.

### 5.6. Database và filesystem

Giữ row count, schema/data equivalence, disk free space, WAL/checkpoint state khi quan trọng, ảnh cache, app install/upgrade path và local storage state. Nếu bạn uninstall app giữa A và B nhưng bản A chạy trên DB cũ có index thiếu, bạn đang đo **migration/data condition**, không chỉ code optimization.

### 5.7. Screen, locale và accessibility

Giữ resolution/window size/orientation, font scale/Dynamic Type, display refresh rate, animation settings, language/locale, dark mode, keyboard state và accessibility services. Những yếu tố này có thể thay work layout/render và thời gian đo.

### 5.8. Background interference

Thông báo, app updates, indexing, cloud backup, push, OS maintenance, recording/video capture có thể chiếm CPU/disk/network. Dùng thiết bị test chuyên dụng, ghi điều kiện và đo theo block; không vô hiệu hóa các dịch vụ bảo mật quan trọng trên thiết bị người dùng chỉ để benchmark.

### 5.9. Cấu hình refresh rate

16,67 ms là ngân sách frame gần đúng ở **60 Hz**; ở **90 Hz** khoảng 11,11 ms, **120 Hz** khoảng 8,33 ms. Điều này **không có nghĩa** mọi frame dài 17 ms ở màn 120 Hz chắc chắn được phân loại jank theo mọi metric; phải dùng frame timeline/deadlines và định nghĩa từng tool.

### 5.10. Bảng kiểm biến trước chạy

| Biến | Cách giữ tương đương | Ghi khi không giữ được |
| --- | --- | --- |
| Device/OS | Cùng máy, cùng OS build | Model/SoC/RAM/OS fingerprint |
| App | Chỉ thay code tối ưu mục tiêu | Mọi thay đổi cùng lúc |
| Compiler | Cùng AOT/JIT/Baseline Profile state | Diff compiler state |
| Data | Restore deterministic fixture | Row count/schema/hash |
| Cache | Reset hoặc warmup theo cùng cách | Cache hit rate |
| Network | Offline/fake server/shaping giống nhau | RTT/loss/backend version |
| Thermal | Chạy blocks cân bằng, nghỉ đủ | Thermal state, battery |
| Display | Cùng Hz, density, orientation, font | Settings của mỗi run |
| Background | Thiết bị test chuyên dụng | Jobs khác và clock conditions |
| Instrumentation | Cùng harness và tracing overhead | Đo bằng tool khác |

**Đừng âm thầm bỏ một biến không kiểm soát được**. Nêu đó là giới hạn của so sánh.

## 6. Cold, warm, hot và warmup có ý nghĩa khác nhau

### 6.1. Cold start

Cold startup thường liên quan **process chưa chạy**, cần khởi tạo app/process và dựng UI. AndroidX Macrobenchmark có `StartupMode.COLD` để tạo điều kiện theo API; XCUITest launch metrics có workflow riêng. Không coi “bấm Home rồi mở lại” mặc nhiên là cold start vì process có thể còn trong RAM.

### 6.2. Warm start

Warm start thường liên quan process đang sống nhưng activity/UI cần tái tạo hoặc resume theo điều kiện test. Đây không phải “cold với cache nóng”; định nghĩa platform/harness cụ thể và giữ nhất quán.

### 6.3. Hot start

Hot start là đường foreground/resume nhanh hơn khi process/activity state vẫn có sẵn. Không so hot start B với cold start A rồi tuyên bố giảm 80% startup.

### 6.4. Warmup là chuẩn bị, không phải tối ưu

Warmup giúp giảm ảnh hưởng JIT/initialization và ổn định trạng thái cho một số loại benchmark; nhưng **cold start chính là bài toán đo khởi đầu lạnh**, không được warmup code path khiến startup trở thành warm. Ghi rõ warmup dùng cho kịch bản gì và ở ngoài vùng đo nào.

### 6.5. Cache state làm khác workload

Các trạng thái cần tách:

| State | Ý nghĩa kiểm thử |
| --- | --- |
| Cold app data cache | Ảnh/file chưa được decode/cache của app |
| Warm disk cache | Có thumbnail bytes đã lưu, bitmap chưa chắc trong RAM |
| Warm memory cache | Bitmap/parsed objects còn trong RAM |
| Cold OS page cache | OS chưa giữ pages; khó reset chính xác không root |
| Fresh install | DB mới, permissions/first-run init khác upgraded install |
| Existing user | DB lớn, migration/history và thumbnails có sẵn |

Không “xóa toàn bộ OS page cache” bằng biện pháp rủi ro trên máy người dùng. Hãy chọn và ghi trạng thái có thể điều khiển hợp lệ, hoặc dùng repeated/paired runs để xử lý phần không kiểm soát.

### 6.6. Không trộn first-run với steady-state

Fresh install có permission dialogs, on-device model downloads, DB create, onboarding và async initialization. Nếu đo startup cho returning user, **setup trước**; nếu tối ưu first-run thì đo riêng `S01_FirstRun`, kể cả required work.

### 6.7. Warmup và measured iterations

Ví dụ: chạy 3 lượt warmup cuộn list để JIT/cache ổn định, sau đó ghi 10 lượt measured với cùng vị trí bắt đầu. Không xóa một run “quá chậm” chỉ vì làm xấu kết quả; nếu có lỗi máy khách quan (incoming call/thermal throttling), ghi run invalid theo **quy tắc loại đã đặt trước**.

### 6.8. Kiểm state trước mỗi vòng

Nếu mỗi vòng cuộn làm list ở cuối, vòng sau phải đặt lại scroll position đầu. Nếu mở chi tiết rồi không quay về list, vòng sau không còn cùng kịch bản. Automation nên kiểm **precondition** rồi mới bật timer.

### 6.9. Thí nghiệm cache hit/miss riêng

Đo một nhóm `cold_thumbnail_cache` và một nhóm `warm_thumbnail_cache`; so A/B **trong mỗi nhóm**, không cộng mọi lần chạy vào một số median chung. Báo cáo sản phẩm có thể ghi hai tác động khác nhau: cold-cache +5% nhưng warm-cache -20%; cần cân nhắc user frequency và regression.

## 7. Chọn metric có thể diễn giải và tái đo

### 7.1. Latency

Các metric thường dùng:

- **App startup:** thời gian từ mốc khởi động tới frame/fully drawn theo definition của tool.
- **Screen navigation:** từ click tới nội dung cần thiết đã hiển thị.
- **Search response:** từ input/query submit đến kết quả cập nhật.
- **DB operation:** từ bắt đầu transaction đến commit hoặc kết quả query.
- **Media preview:** từ request decode đến image hiển thị, không chỉ decode callback.
- **Offline save:** từ nút Save tới durable local commit và UI xác nhận.

Đơn vị ms; bắt buộc ghi **start/end** và path lỗi/timeout. Nếu run fail và không có endpoint, không được ghi thời gian 0 ms hay lờ đi; báo **failure rate** và timeout/censored run riêng.

### 7.2. Percentiles

Median (p50) đại diện giá trị giữa; p90/p95 phản ánh phần đuôi chậm. Trên n=10, p95 phụ thuộc mạnh quy tắc nội suy và ít mẫu; ghi **cách tính percentile** cùng số mẫu. Có thể dùng nearest-rank cho ví dụ giáo dục, nhưng không coi mọi tool áp cùng một công thức.

### 7.3. Frame metrics

Quan tâm **frame duration**, deadline missed, jank count/rate, frozen frames và trải nghiệm cuộn. Frame budget phụ thuộc refresh rate; các tool Android FrameTimingMetric, Perfetto/FrameTimeline, iOS Core Animation/Instruments và XCTHitchMetric có định nghĩa/hệ đo khác nhau. Không sao chép số `jank count` từ Android sang iOS như cùng một đơn vị.

### 7.4. Memory

Phân biệt:

| Metric | Ý nghĩa |
| --- | --- |
| Java/Kotlin heap | Managed allocations, không bao trọn native |
| Native heap | Buffer/NDK allocations, graphics có thể riêng |
| RSS/PSS | Các cách tính process memory với share pages khác nhau |
| Peak memory | Đỉnh trong khoảng quan sát cụ thể |
| Retained heap sau cleanup | Phát hiện nghi leak, cần reference evidence |
| iOS physical footprint/dirty memory | OS/tool-specific account, không tương đương Java heap |

Không so **Android PSS 180 MiB** trực tiếp với **iOS physical footprint 180 MiB** để tuyên bố nền tảng “bằng nhau”. Chỉ so A/B bằng **cùng metric/tool/platform**.

### 7.5. CPU và I/O

CPU utilization phải gắn với số cores/tần số/thời gian quan sát; CPU thấp vì app block I/O có thể khiến latency tăng. Đo disk read/write bytes, DB query count, main-thread blocking, GC pauses và file decode theo scenario. Đừng gọi mọi hoạt động background là waste nếu nó cần cho dữ liệu bền vững.

### 7.6. Network

Các metric:

- Số request theo user action.
- Bytes upload/download, retries, cache hit rate.
- Time-to-first-byte và total request latency theo contract.
- Failed/duplicate submissions.
- Ảnh gửi full resolution hay thumbnail theo đúng chức năng.
- Mức background data usage sau 30 phút hoặc 24 giờ **trong môi trường đo định nghĩa rõ**.

Tiết kiệm 50% bytes nhưng ảnh bằng chứng bị nén không đọc được có thể là regression chất lượng.

### 7.7. Energy và battery

Pin tụt từ 80% xuống 79% không đủ đo năng lượng 1 scenario ngắn; pin phần trăm thường thô, có charging/thermal/background noise. Dùng thiết bị và công cụ năng lượng phù hợp (Battery Historian/Power Profiler tùy Android/tool, Xcode Energy/Instruments tùy Xcode), hoặc đo workload đủ dài với control. **Năng lượng tiêu thụ là tích lũy theo thời gian**, không chỉ CPU% thấp.

### 7.8. Correctness là metric guardrail

| Guardrail | Cách kiểm |
| --- | --- |
| Kết quả danh sách | ID count, unique IDs và row content checksum |
| Offline save | DB + outbox commit, còn sau restart |
| Đồng bộ | No duplicates, idempotency key đúng |
| Permissions | Không bỏ qua camera/location denial handling |
| Sessions | Không render dữ liệu U7 cho U8 |
| Accessibility | Label, focus, loading/status feedback còn truy cập được |
| Privacy | Benchmark log không thu PII/secrets |

### 7.9. Các metric có thể xung đột

Cache thêm ảnh giúp giảm decode CPU nhưng tăng RSS; nén ảnh tiết kiệm network nhưng tốn CPU và battery; preload giảm navigation latency nhưng làm cold startup tăng. Đánh giá **tradeoff có trọng số product**, không “thắng” chỉ vì một metric giảm.

### 7.10. Sổ đăng ký metric

~~~text
metric_name: screen_ready_ms
unit: milliseconds
polarity: lower_is_better
start: user_tap_INSP-0204
end: title_pressure_status_and_preview_visible
aggregation: median, p90 nearest-rank (training example)
validity: content matches fixture; no crash
tool: trace markers + UI automation, same harness
conditions: same build config/device/data/network
~~~

## 8. Đồng hồ, instrumentation và quan hệ nhân quả

### 8.1. Wall-clock khác monotonic elapsed

Không đo elapsed time bằng phép trừ hai giá trị đồng hồ ngày giờ nếu người dùng/OS có thể điều chỉnh NTP/timezone. Dùng monotonic clock cho khoảng thời gian:

- Android: `SystemClock.elapsedRealtimeNanos()` hoặc `System.nanoTime()` trong phạm vi đo phù hợp.
- Kotlin `TimeSource.Monotonic` có thể dùng cho code đa nền tảng khi được hỗ trợ.
- iOS Swift: `ContinuousClock`/`SuspendingClock` tùy semantics hoặc `ProcessInfo.systemUptime` phù hợp.

Phân biệt clock chạy qua device sleep/suspend theo API; nếu workload bao gồm background sleep, **chọn time source theo điều muốn đo**, không giả các clock tương đương.

### 8.2. Android monotonic timer minh họa

~~~kotlin
import android.os.SystemClock

inline fun <T> measureElapsedMs(
    block: () -> T
): Pair<T, Double> {
    val start = SystemClock.elapsedRealtimeNanos()
    val result = block()
    val deltaMs =
        (SystemClock.elapsedRealtimeNanos() - start) / 1_000_000.0
    return result to deltaMs
}
~~~

Đây là ví dụ đo **đoạn code đồng bộ**, không tự đo completion của một hàm suspend nếu bạn chỉ gọi `launch { ... }` bên trong. Với async, start ở event đầu và stop **sau khi công việc thực kết thúc**; nếu đo chỉ time tạo Job, số sẽ sai.

### 8.3. Swift ContinuousClock

~~~swift
import Foundation

func measureSynchronousWork<T>(
    _ work: () throws -> T
) rethrows -> (result: T, elapsed: Duration) {
    let clock = ContinuousClock()
    let start = clock.now
    let result = try work()
    let elapsed = start.duration(to: clock.now)
    return (result, elapsed)
}
~~~

Swift `Duration` cần được chuyển sang units nhất quán khi báo cáo; dùng XCTest metrics cho framework benchmark thay vì chỉ tự in một time value. Không đo async task bằng thời gian khởi tạo Task.

### 8.4. Trace spans

Thay vì bao cả màn bằng một timer, đặt spans có nghĩa:

~~~text
inspection.open
  DB.query (18 ms)
  mapping (11 ms)
  thumbnail.decode (96 ms)
  UI.render_to_ready (42 ms)
total_elapsed (192 ms)
~~~

Các số minh họa; **tổng elapsed không nhất thiết bằng tổng spans** khi nhiều operations overlap, song song hoặc chờ OS scheduling. Đừng cộng double-count nested spans.

### 8.5. Android Trace và Perfetto

Có thể thêm trace section quanh work quan trọng:

~~~kotlin
import androidx.tracing.trace

fun mapInspections(rows: List<InspectionRow>): List<InspectionUi> =
    trace("Inspection_MapRows") {
        rows.map { row ->
            InspectionUi(row.id, row.status)
        }
    }
~~~

`InspectionRow`/`InspectionUi` là data classes của ứng dụng; ví dụ phương pháp trace, không phải mô hình sẵn trong Android SDK. Với thời gian render thực, kết hợp trace với FrameTimeline và UI readiness markers.

### 8.6. os_signpost trên iOS

Apple cung cấp Signposts/Points of Interest để đánh dấu interval trong Instruments; API cụ thể thay đổi theo Swift/OS/signpost SDK. Ví dụ theo interface `os_signpost` truyền thống:

~~~swift
import os.signpost

let log = OSLog(subsystem: "com.example.fieldinspection",
                category: .pointsOfInterest)
let signpostID = OSSignpostID(log: log)
os_signpost(.begin, log: log, name: "LoadInspections",
            signpostID: signpostID)
// Do the synchronous loading block under measurement.
os_signpost(.end, log: log, name: "LoadInspections",
            signpostID: signpostID)
~~~

Trên code Swift hiện đại có thêm API `OSSignposter`; khi viết async thực, phải giữ signpost interval trải qua toàn bộ await, không đóng ngay sau khi schedule Task. Kiểm Xcode/OS availability và trace capture.

### 8.7. Instrumentation overhead

Logcat/LLDB/Instruments/Perfetto tracing có overhead; mức độ tùy tool/tracing config. Giữ **cùng instrumentation** khi so A/B và dùng profiler để giải thích hotspots, không nhất thiết dùng numbers profiler làm benchmark cuối nếu tracing ảnh hưởng timing.

### 8.8. Đặt mốc từ UI thực sự

Mốc `onCreate`/`viewDidLoad` không phải screen-ready. Có thể đánh dấu khi state “ContentReady” đã được commit và khi frame chứa nội dung hoàn tất/hiển thị tùy framework. Nếu mốc dừng được đặt trước render, kết quả sẽ quá lạc quan; test manual/trace kiểm xem end event có khớp cảm nhận người dùng.

### 8.9. Chưa biết end marker thì đừng đo bằng null

Nếu operation timeout hoặc crash, ghi `status=TIMEOUT`/`CRASH` và censored duration/dedicated failure metric. Không coi các failed runs có latency 0 hoặc xóa khỏi phân phối mà không báo tỷ lệ lỗi.

## 9. Android Macrobenchmark: startup đo ở mức ứng dụng

### 9.1. Khi nào dùng Macrobenchmark?

AndroidX **Macrobenchmark** phù hợp đo hành vi của app như **startup, scrolling, navigation** trong môi trường gần production, có thể dùng `StartupTimingMetric`, `FrameTimingMetric`, `TraceSectionMetric`. Nó không thay thế unit test logic hoặc Microbenchmark cho một hàm nhỏ. Benchmark module chạy như một **instrumentation test module riêng** để không đưa code đo vào target app.

### 9.2. Điều kiện chạy đáng tin

Nên dùng **thiết bị vật lý** khi đánh giá quyết định release; giữ battery/thermal state ổn định, cài app tương đương về optimization/profile, dùng build đúng yêu cầu của thư viện. Macrobenchmark có thể cảnh báo khi đo emulator, low battery, target debuggable hoặc cấu hình khác ảnh hưởng accuracy. **Không tắt cảnh báo bằng `androidx.benchmark.suppressErrors` chỉ để có số đẹp**; nếu phải dùng cho thử nghiệm bước đầu, gắn nhãn không đủ độ tin cậy.

### 9.3. Ví dụ kiểm cold start

~~~kotlin
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@LargeTest
@RunWith(AndroidJUnit4::class)
class FieldInspectionStartupBenchmark {
    @get:Rule
    val rule = MacrobenchmarkRule()

    @Test
    fun coldStartup() = rule.measureRepeated(
        packageName = "com.example.fieldinspection",
        metrics = listOf(StartupTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.COLD
    ) {
        startActivityAndWait()
    }
}
~~~

Đây là ví dụ cho module benchmark đã cấu hình AndroidX, JUnit4/instrumentation runner, target package giả định. **Chưa build hoặc chạy** ví dụ trong bài; dependency/imports có thể cần điều chỉnh theo AndroidX Benchmark version. Lưu package, APK, compilation mode, device, trace và artifacts khi chạy A/B.

### 9.4. COLD mode là một phần của contract

`StartupMode.COLD` trong Macrobenchmark tạo launch từ trạng thái process chưa chạy theo cơ chế harness. Nếu scenario cần **chuẩn bị database/account** trong `setupBlock`, phải biết framework có thể kill process trước `measureBlock` đối với COLD. Chuẩn bị bằng **persistent data/fixtures**, không lưu state setup chỉ ở static object RAM rồi kỳ vọng nó tồn tại sau process kill.

### 9.5. TTID và TTFD không giống nhau

Android có:

- **TTID (time to initial display):** tới frame đầu được hiển thị.
- **TTFD (time to full display):** tới khi app thông báo đã fully drawn/usable qua `reportFullyDrawn` (khi được triển khai đúng).

Nếu màn đầu chỉ có skeleton còn danh sách chưa tải, TTID có thể tốt nhưng user vẫn phải chờ. Với Compose, `ReportDrawnWhen`/`ReportDrawnAfter` hoặc AndroidX fully drawn reporting giúp chỉ báo khi nội dung chính sẵn sàng; **không gọi fully drawn sớm để làm đẹp dashboard**.

### 9.6. Ví dụ Compose signal readiness

~~~kotlin
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.runtime.Composable

@Composable
fun InspectionRoot(
    inspectionsReady: Boolean,
    content: @Composable () -> Unit
) {
    ReportDrawnWhen { inspectionsReady }
    content()
}
~~~

`inspectionsReady` phải có nghĩa: dữ liệu chính và điều kiện usability đã đạt, không chỉ API request bắt đầu. Nếu image preview là thiết yếu trong screen-ready contract, readiness phải phản ánh điều đó. Đảm bảo nguồn `inspectionsReady` không bị “luôn true” trong benchmark variant.

### 9.7. CompilationMode

ART có JIT/AOT, Baseline Profiles và trạng thái compilation ảnh hưởng startup. Macrobenchmark cho chọn `CompilationMode` và mặc định có behavior profile theo hệ thống/AndroidX version. **Giữ compilation mode giống nhau khi so A/B**. Nếu patch thực chất thêm Baseline Profile, cần đo cả tác động của profile như một thay đổi có chủ đích và báo rõ; không vô tình cài profile chỉ cho B.

### 9.8. Kết quả Macrobenchmark không tự là user experience

Benchmark startup cho first frame không nói thời gian tải 1.000 inspections, và một trace không tự xác nhận offline save đúng. Kết hợp readiness metric/guardrails và real-user monitoring để hiểu tác động.

## 10. Android Macrobenchmark: scrolling và frame timing

### 10.1. Workload cuộn phải tái tạo được

Đo cùng danh sách, vị trí bắt đầu, cỡ màn, refresh rate, số lượt fling, hướng và mức gesture. Nếu phiên A cuộn 3.000 px còn B chỉ 500 px do màn khác layout, p90 frame không còn so cùng công việc.

### 10.2. Ví dụ FrameTimingMetric

~~~kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@LargeTest
@RunWith(AndroidJUnit4::class)
class InspectionScrollBenchmark {
    @get:Rule val rule = MacrobenchmarkRule()

    @Test
    fun flingList() = rule.measureRepeated(
        packageName = "com.example.fieldinspection",
        metrics = listOf(FrameTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.WARM,
        setupBlock = { pressHome() }
    ) {
        startActivityAndWait()
        val list = device.findObject(By.res("inspection_list"))
        requireNotNull(list) {
            "Không tìm được danh sách; run không hợp lệ"
        }
        list.setGestureMargin(device.displayWidth / 5)
        list.fling(Direction.DOWN)
    }
}
~~~

`inspection_list` là resource ID giả định cho UI Automator. Với Compose `testTag`, nếu muốn UI Automator tìm như resource ID cần cấu hình semantics `testTagsAsResourceId` theo AndroidX/Compose API phù hợp. Các thao tác cụ thể có thể khác theo AndroidX Benchmark/UI Automator version; kiểm tài liệu phiên bản đang dùng.

### 10.3. “Một fling” khác “30 hàng”

Đoạn ví dụ trên đo **một fling**; khoảng cách thực phụ thuộc display/velocity/dataset. Nếu contract là cuộn đúng 30 hàng, cần thiết lập gesture/scroll-to-item/đếm IDs rõ hơn và giữ cùng cách giữa A/B. Không tự gắn kết quả fling một lần vào kịch bản 30 hàng nếu chưa kiểm độ tương đương.

### 10.4. FrameTimingMetric nói gì?

Đối chiếu kết quả do AndroidX Benchmark phiên bản đang dùng xuất ra: frame duration percentiles, metric về frame timing/overrun và trace. Không định nghĩa jank bằng quy tắc “frame >16 ms” trong mọi refresh rate; nên xem deadline, slow frames và context trên màn 60/90/120 Hz.

### 10.5. Chỉ đo những frames của hành động mục tiêu

Nếu measurement block bao gồm startup, animation vào màn, rồi scroll, frame statistics có thể bị pha startup + scroll. Tách setup trước đo khi framework hỗ trợ, hoặc trace sections để phân biệt đoạn; bảo đảm **màn hình đã sẵn sàng trước khi bắt đầu fling**.

### 10.6. Kiểm frame count đủ

Một run có 2 frames do fling không xảy ra không thể so với run có 100 frames. Ghi **frame_count, gesture outcome và list end position**; rule validity loại run không thực hiện đúng thao tác.

### 10.7. Với Compose LazyColumn

Độ ổn định của item keys, image decode, snapshot state và recomposition ảnh hưởng scroll. Tối ưu caching có thể giảm decode nhưng làm retained bitmaps tăng; cần đo **frame timing và memory cùng lúc hoặc trong các phiên cùng điều kiện**, tránh cùng lúc bật profiler nặng làm méo frame stats.

### 10.8. Chạy trace để tìm nguyên nhân

Nếu frame dài, xem Perfetto/FrameTimeline, main thread, RenderThread, image decode, GC và I/O. Trace giúp thấy **bottleneck**; benchmark nhiều lần mới giúp xác định **mức thay đổi có lặp lại**.

## 11. Android Microbenchmark và ranh giới đo

### 11.1. Microbenchmark dùng khi nào?

AndroidX Benchmark `BenchmarkRule` phù hợp các **đơn vị công việc tương đối nhỏ**, ví dụ map 1.000 DB rows sang UI models, formatter, checksum/decoder helper. Macrobenchmark phù hợp toàn app startup/scroll; không thay nhau chỉ vì cùng tên “benchmark”.

### 11.2. Ví dụ BenchmarkRule

~~~kotlin
import androidx.benchmark.junit4.BenchmarkRule
import androidx.benchmark.junit4.measureRepeated
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MappingBenchmark {
    @get:Rule val benchmarkRule = BenchmarkRule()

    private val fixture = (1..1_000).map {
        "INSP-%04d".format(it)
    }

    @Test
    fun mapIds() = benchmarkRule.measureRepeated {
        val summaries = fixture.map { id -> id.uppercase() }
        check(summaries.size == 1_000)
    }
}
~~~

Đây là ví dụ benchmark logic theo phiên bản AndroidX Benchmark có API `measureRepeated`. Nó không đo UI rendering, DB transaction hay behavior người dùng; giữ fixture đủ thực tế, không để test chỉ benchmark code được compiler loại bỏ hoặc tạo dữ liệu random trong vùng đo.

### 11.3. Setup và đo không cùng phạm vi

Khởi tạo fixture, đọc file, chuẩn bị DB state nên ở ngoài vùng đo nếu scenario chỉ đo mapping. Nhưng nếu product question là “parse file 2 MiB từ disk”, **file I/O phải được tính vào measurement**; đừng “tối ưu” bằng cách load sẵn vào RAM trước timer.

### 11.4. So hai implementations trong cùng harness

Hãy có `mapOld` và `mapNew` cùng input, trả output tương đương, rồi đo từng variant theo randomized/counterbalanced order. Đừng bỏ correctness assertion vì đo nhanh; có thể assert output checksum ngoài measured block để giảm overhead mà vẫn bảo vệ tính đúng.

### 11.5. CPU time khác elapsed time

Một hàm suspend chờ disk/network nhiều có **elapsed cao nhưng CPU thấp**. Microbenchmark đo CPU-bound helper không trả lời toàn bộ screen latency; cần end-to-end Macrobenchmark sau khi có giả thuyết hotspot.

### 11.6. Một regression ở Microbenchmark chưa chắc là product regression

Giả sử helper map chậm thêm 5 μs nhưng được gọi một lần, còn scroll giảm 40 ms. Cần đánh giá theo frequency, impact và guardrails. Ngược lại, cải thiện helper 10 μs nhưng gọi 10.000 lần có thể quan trọng.

### 11.7. Đừng dùng test debug như benchmark release

JIT/AOT, optimizer, assertions, logging và debugger thay kết quả. Giữ harness, build, CPU state và code paths tương đương; dùng Microbenchmark chính thức có warmup/timing controls thay vì tự chạy `System.currentTimeMillis()` một lần.

## 12. iOS: XCTest performance tests với workload nhất quán

### 12.1. XCTest đo gì?

XCTest cung cấp các metric cho performance tests như:

| Metric | Mục tiêu |
| --- | --- |
| `XCTApplicationLaunchMetric` | Thời lượng launch theo định nghĩa XCTest |
| `XCTClockMetric` | Elapsed monotonic time của measured block |
| `XCTCPUMetric` | CPU activity trong block |
| `XCTMemoryMetric` | Thay đổi physical memory theo định nghĩa metric |
| `XCTHitchMetric` | UI hitches, trong điều kiện API hỗ trợ |
| `XCTStorageMetric` | Lượng dữ liệu ghi storage |
| `XCTOSSignpostMetric` | Đo interval được đánh signpost |

**Không hiểu `XCTMemoryMetric` là peak RAM trong mọi thời điểm**: tài liệu Apple mô tả nó đo chênh lệch memory trước–sau measured block. Nếu cần peak trong quá trình decode, dùng Instruments/metric phù hợp và định nghĩa riêng.

### 12.2. XCTest launch performance

~~~swift
import XCTest

final class InspectionLaunchPerformanceTests: XCTestCase {
    func testAppLaunch() {
        measure(metrics: [XCTApplicationLaunchMetric()]) {
            XCUIApplication().launch()
        }
    }
}
~~~

Đây là code mẫu trong UI test target có XCTest. **Không mặc định cùng semantics `StartupMode.COLD` của Android**: phải kiểm app/process lifecycle, launch measurement options và kết quả thực tế của XCTest/Xcode đang dùng.

### 12.3. Đo tới khi main responsive

Ở SDK hỗ trợ, `XCTApplicationLaunchMetric(waitUntilResponsive: true)` có thể đo tới khi main thread responsive sau frame đầu, theo định nghĩa của Apple. Đây không tự là mốc **toàn bộ dữ liệu Field Inspection đã tải**. Muốn biết list usable, cần app-specific readiness marker hoặc UI automation check phù hợp.

~~~swift
import XCTest

final class ResponsiveLaunchTests: XCTestCase {
    func testResponsiveLaunch() {
        measure(metrics: [
            XCTApplicationLaunchMetric(waitUntilResponsive: true)
        ]) {
            XCUIApplication().launch()
        }
    }
}
~~~

Kiểm API availability của Xcode/iOS SDK trước khi dùng initializer mới. Khi so A/B, sử dụng **cùng initializer và test runner**, không so một bản đo first-frame với bản kia đo responsive.

### 12.4. Đo một thao tác UI

~~~swift
import XCTest

final class InspectionListPerformanceTests: XCTestCase {
    func testScrollWorkflow() {
        let app = XCUIApplication()
        app.launch()
        let list = app.tables["inspection_list"]
        XCTAssertTrue(list.waitForExistence(timeout: 10))

        measure(metrics: [XCTClockMetric()]) {
            list.swipeUp()
            list.swipeDown()
        }
    }
}
~~~

Kịch bản này **bao gồm chi phí UI automation gestures**, hữu ích khi A/B dùng cùng harness nhưng không đại diện riêng frame time. Trước mỗi iteration phải kiểm **danh sách lại ở cùng vị trí**, số hàng/gesture tương đương; ví dụ chỉ minh họa API, không đảm bảo swipeUp+swipeDown đưa đúng về top ở mọi kích thước màn.

### 12.5. Thao tác cần reset và dữ liệu cố định

Nếu bài đo mở/đóng chi tiết:

~~~text
setup outside timed region:
  app logged in as U7
  list at top
  INSP-0204 visible, DB fixture unchanged
measurement:
  tap INSP-0204
  wait for content-ready signal
  return to list
verification:
  IDs/content match
~~~

Nếu return-to-list được tính vào latency ở A nhưng không ở B, endpoint đã thay. Với XCTest `measure`, xác định chính xác phần nằm trong block measured và các waits/gestures. Đừng đặt `sleep(3)` vào block rồi cho đó là kết quả mở màn.

### 12.6. XCTest baseline không thay tính đúng thống kê

XCTest có thể lưu baseline và cảnh báo regressions khi metric xấu đi; nó không tự trả lời “có đủ ý nghĩa đối với người dùng không?”, “A/B có cùng dữ liệu không?” hay “ngưỡng độ tin cậy của quyết định sản phẩm là bao nhiêu?”. Vẫn cần protocol, guardrails và báo cáo phân phối.

### 12.7. Test target và production app

UI tests hoạt động qua test runner, có overhead và permissions khác production. Giữ test configuration, launch arguments/feature flags và trạng thái dữ liệu tương đương. **Không giả debug-running app với LLDB attached tương đương bản App Store đã tối ưu**.

### 12.8. Mốc launch Android và iOS không được nhập chung

| Android | iOS | Rủi ro so trực tiếp |
| --- | --- | --- |
| Macrobenchmark StartupTimingMetric TTID | XCTApplicationLaunchMetric theo Xcode/SDK | Endpoint không hoàn toàn giống |
| Android TTFD/reportFullyDrawn | Custom app readiness/extended launch tasks | App tự định nghĩa usable khác |
| FrameTimingMetric | XCTHitchMetric/Core Animation trace | Jank/hitch metric definitions khác |
| Android PSS/heap | XCTMemoryMetric/physical footprint | Memory accounting khác |

So cải thiện **trong Android A vs B** và **trong iOS A vs B**, rồi báo xu hướng/impact tương đối có điều kiện; không ghép ms từ hai công cụ không cùng endpoint thành một average cross-platform.

## 13. iOS Instruments, signposts và MetricKit

### 13.1. Đúng công cụ cho đúng triệu chứng

| Triệu chứng | Công cụ gợi ý |
| --- | --- |
| Launch latency | XCTest launch metric, App Launch template khi có |
| UI hitch/scroll | Core Animation/Hangs/System Trace tùy Instruments version |
| CPU hotspot | Time Profiler |
| Peak/retained memory | Allocations/Leaks, memory instrumentation |
| DB/file I/O | File Activity/System Trace, app signposts |
| Energy/background work | Energy diagnostics/Instruments, OS-reported metrics |
| Production regressions | MetricKit/organizer/telemetry theo version |

Tên templates và capabilities thay đổi theo Xcode, nên kiểm Instruments trên máy chạy thử và ghi tool version. **Instruments profiling** hữu ích tìm lý do; **XCTest benchmark** có repeated measurement phù hợp so A/B.

### 13.2. os_signpost/OSSignposter

Một signpost interval quanh image decode/DB query cho thấy stage nào đang chậm. Bảo đảm `begin` và `end` được ghép bằng đúng signpost ID, kể cả error path, và không vô tình kết thúc interval ngay sau khi tạo asynchronous Task.

### 13.3. Swift structured concurrency và main actor

Nếu optimization chuyển decode ảnh khỏi MainActor, kiểm UI vẫn update trên main actor an toàn và không tạo race khi user đóng màn. Giảm main-thread time nhưng ảnh đến sai phiếu do stale callback là **regression correctness**.

### 13.4. Memory footprint

Một ảnh JPEG 2 MiB có thể giải nén thành hàng chục MiB tùy dimensions/pixel format. Nếu B giữ cache RAM lâu hơn, scroll nhanh hơn nhưng peak/retained footprint tăng. Đo memory ở **cùng tiến trình sau cùng số lần cuộn và cùng cleanup window**; nếu đo chỉ ngay sau cold start, cache tradeoff bị che.

### 13.5. MetricKit là quan sát vận hành, không A/B lab

MetricKit/OS diagnostics hữu ích theo dõi performance ngoài thực tế, nhưng data availability, aggregation và delivery không giống một per-iteration benchmark. Với SDK mới, Apple có những thay đổi API/deprecation trên một số lớp `MX...` cũ; kiểm API availability và giải pháp tương ứng OS khi triển khai. Khi kết luận rollout, phân tích theo build/OS/device cohort và nguồn metric.

### 13.6. Đo background work trên iOS

Một `BGTaskScheduler` task không được OS bảo đảm chạy chính xác lúc requested. Đừng benchmark “tác vụ được gọi sau 30 giây” bằng cách đặt timer trong simulator rồi tuyên bố pin/OS behavior. Test riêng **logic sync** bằng fake scheduler và **thời điểm system scheduling** bằng device observation/OS constraints.

### 13.7. Năng lượng với iOS

So cùng device, brightness, network, battery/thermal, thời lượng workload và số operations hoàn thành. Một metric “energy impact” từ Instruments có thang/thuật toán riêng; không trực tiếp chuyển sang mAh hay Wh nếu công cụ không cung cấp phương pháp quy đổi đáng tin.

### 13.8. Kiểm kết quả ở dark mode, Dynamic Type, accessibility

Một optimization custom drawing làm scroll tăng FPS nhưng mất VoiceOver accessibility elements hoặc khiến text không scale theo Dynamic Type là regression. Performance acceptance phải gồm **các chế độ tương tác sản phẩm thực sự hỗ trợ**, không chỉ ảnh màn hình mặc định.

## 14. Chọn tầng test và phạm vi kết luận

### 14.1. Mô hình nhiều tầng

~~~mermaid
flowchart LR
    U["Unit / Microbenchmark"] --> C["Component & DB integration"]
    C --> M["Macrobenchmark / XCTest"]
    M --> D["Physical device scenarios"]
    D --> R["Rollout & real-user monitoring"]
    R --> F["Feedback và regression budget"]
~~~

Một tầng không thay tầng còn lại:

| Tầng | Có thể khẳng định | Chưa thể khẳng định |
| --- | --- | --- |
| Unit/BenchmarkRule | Hàm map/format/codec helper có latency mới | Screen scroll mượt hơn |
| DB integration | Query/index/transaction nhanh hơn đúng fixture | Startup người dùng giảm |
| Macrobenchmark | App startup/scroll cải thiện dưới điều kiện test | Mọi máy/mạng trên thị trường |
| XCTest performance | UI/launch metrics trên iOS test environment | Android có metric tương đương |
| Device energy/thermal | Workload tiêu thụ tài nguyên ra sao trong lab | Pin thực tế của mọi người dùng |
| Production monitoring | Mức phổ biến theo cohort/rollout | Nguyên nhân nếu có confounders chưa phân tách |

### 14.2. Có thể dùng emulator/simulator để làm gì?

Dùng để phát hiện regression sớm, debug repeatability và xây automation. Với những kết luận quan trọng về CPU/GPU/battery/thermal, cần chạy **physical devices**; máy host/emulator load thay đổi có thể ảnh hưởng lớn.

### 14.3. So app-code chứ không so hai nền tảng

Ví dụ tối ưu query ở Android Room và iOS Core Data có thể đều giảm latency, nhưng không coi “Android p90 800 ms, iOS p90 600 ms” là bằng chứng iOS architecture tốt hơn nếu devices/tools/definitions khác nhau.

### 14.4. Các quan sát “performance” có thể do thay đổi feature

Nếu B tắt animation, disable server validation hoặc gửi thumbnail thay ảnh gốc, xác minh product contract. Mục tiêu có thể giảm bytes/CPU nhưng **không được mất chức năng hoặc privacy**.

### 14.5. Lab và field cùng có vai trò

Lab cho biết patch có gây ra thay đổi trong điều kiện có kiểm soát. Field cho biết biến động theo các loại người dùng/thiết bị/mạng. Nếu lab tốt mà rollout xấu, xem device distribution, feature flags, resource constraints và data volumes thực thay vì phủ nhận một trong hai nguồn.

## 15. Phân tích số liệu trước–sau: một ví dụ tính đủ

### 15.1. Mười cặp đo giả lập

Giả định cùng **Device A**, cùng OS, compiler state, dataset U7, cache mode và network. Mỗi cặp `block` có bản A trước và B sau theo một lịch cân bằng giữa sessions; trong bảng sắp theo ID block, **không phải theo độ lớn latency**.

| Block | A: trước (ms) | B: sau (ms) | B − A (ms) |
| ---: | ---: | ---: | ---: |
| 1 | 1.000 | 850 | −150 |
| 2 | 1.050 | 900 | −150 |
| 3 | 950 | 840 | −110 |
| 4 | 1.100 | 930 | −170 |
| 5 | 1.000 | 820 | −180 |
| 6 | 1.250 | 1.060 | −190 |
| 7 | 1.020 | 880 | −140 |
| 8 | 1.180 | 920 | −260 |
| 9 | 930 | 830 | −100 |
| 10 | 1.200 | 980 | −220 |

Đây là **bộ dữ liệu synthetic**, không có thử nghiệm hoặc thống kê production nào đã được thực hiện. Một cặp cần thực sự tương ứng cùng block/điều kiện; không lấy ngẫu nhiên điểm trước và sau rồi tự gọi “paired”.

### 15.2. Tính median

Sau khi sort:

~~~text
A = [930, 950, 1000, 1000, 1020, 1050, 1100, 1180, 1200, 1250]
B = [820, 830, 840, 850, 880, 900, 920, 930, 980, 1060]
~~~

Với n=10, median là trung bình số thứ 5 và 6:

\[
\operatorname{median}(A)=\frac{1020+1050}{2}=1035\text{ ms}
\]

\[
\operatorname{median}(B)=\frac{880+900}{2}=890\text{ ms}
\]

Chênh lệch **hai medians** là `890 − 1035 = −145 ms`.

### 15.3. Relative improvement

Với latency mà **thấp hơn là tốt hơn**, công thức phần trăm giảm:

\[
\text{Reduction (\%)}=\frac{A-B}{A}\times 100\%.
\]

Ở đây:

\[
\frac{1035-890}{1035}\times100\%
\approx 14.01\%.
\]

Nói đúng: **median latency giảm khoảng 14,01% trong fixture, trên Device A và điều kiện đo đã mô tả**. Không nói “mọi máy nhanh hơn 14,01%”.

### 15.4. Median paired differences khác difference of medians

Sắp xếp chênh lệch theo từng block:

~~~text
[-260, -220, -190, -180, -170, -150, -150, -140, -110, -100]
~~~

Median paired difference:

\[
\frac{-170+(-150)}{2}=-160\text{ ms}.
\]

**−160 ms khác −145 ms.** Hai phép tính trả lời hai câu hỏi:

- `median(B) − median(A) = −145 ms`: độ dịch chuyển hai trung vị.
- `median(B_i − A_i) = −160 ms`: mức thay đổi điển hình *trong từng cặp*.

Không hoán đổi chúng trong biểu đồ/báo cáo.

### 15.5. p90 bằng nearest-rank

Chọn định nghĩa `nearest-rank: rank = ceil(p × n)`. Với p90 và n=10, rank=9:

~~~text
p90(A) = 1200 ms
p90(B) =  980 ms
delta  = -220 ms
reduction = (1200 - 980) / 1200 * 100% = 18.33%
~~~

**Quy tắc percentile khác** (linear interpolation chẳng hạn) có thể trả kết quả khác. Chọn và ghi rõ công thức; p90 từ 10 mẫu rất nhạy dữ liệu, nên cần thêm mẫu/session nếu quyết định release quan trọng.

### 15.6. Mean và outliers

Mean dễ bị các lần spike kéo lên; median bền hơn trước outlier đơn lẻ nhưng **không chứng minh tail latency không có vấn đề**. Giữ distribution/histogram, p90/p95 khi mẫu đủ, max và failure rate. Không “xóa outlier” vì run khó chịu; chỉ loại theo quy tắc invalid predeclared như incoming phone call hoặc fixture không sẵn sàng.

### 15.7. Kiểm một metric khác

Giả định trong **cùng thí nghiệm scroll và cùng công cụ**:

| Metric | A | B | Thay đổi | Kết luận sơ bộ |
| --- | ---: | ---: | ---: | --- |
| Scroll frame p90 | 22 ms | 17 ms | −22,73% | Vượt target giảm ≥15% |
| Peak memory | 210 MiB | 230 MiB | +9,52% | Dưới guardrail +10%, sát ngưỡng |
| Row count | 1.000 | 1.000 | 0 | Kết quả số lượng tương đương |
| PENDING_SYNC rows | 200 | 200 | 0 | Không ẩn pending drafts |
| Data correctness tests | PASS | PASS | Không đổi | Cần có evidence thật |

Chính các con số này cũng chỉ là synthetic. Một **peak memory** đo một lần sát ngưỡng +10% chưa đủ khẳng định chắc chắn guardrail PASS qua noise; cần lặp và xem phân phối.

### 15.8. Relative improvement không phải speedup

Nếu latency giảm từ 1.000 ms còn 800 ms:

- **Giảm thời gian:** 20%.
- **Speedup (tỉ số tốc độ lý tưởng theo latency):** 1000/800 = 1,25×.

Không gọi 1,25× là “giảm 25% latency”; đó là hai đại lượng khác.

### 15.9. Độ lớn tuyệt đối quan trọng

Giảm 60% từ 5 ms tới 2 ms chỉ tiết kiệm 3 ms; giảm 12% từ 2.000 ms tới 1.760 ms tiết kiệm 240 ms. Với nhiệm vụ người dùng, cả **ms tuyệt đối và % tương đối** đều cần được báo.

### 15.10. Giữ raw samples

Không chỉ lưu chart “−14%”. Lưu đủ per-run measurements, timestamp, scenario/version, device, validity, compiler/cache state và code revision. Khi có nghi vấn nhiệt độ hoặc p90, nhóm khác có thể tính lại bằng công thức đã khai báo.

## 16. Thống kê thực nghiệm và nhiễu đo

### 16.1. Phép đo di động có nhiễu

Nguồn noise: OS scheduler, thermal throttling, JIT/AOT, filesystem/page cache, GC, battery, radio state, screen refresh rate, daemon background, debugger/instrumentation, server load và thermal dissipation. Cần **repeated measures**, không nhất thiết lấy “n=30” làm quy tắc cố định.

### 16.2. Paired blocks giảm biến động thiết bị

Nếu dùng cùng Device A, chạy bản A/B trong các blocks gần điều kiện có thể so, ghi mỗi block cùng fixture, cache/thermal. Dạng paired giúp kiểm soát bớt biến thiên giữa blocks; nhưng nếu bản B luôn chạy sau A trên máy đang nóng lên, nó vẫn bị **order bias**.

### 16.3. Counterbalanced order

Một lịch minh họa:

~~~text
Session 1: A -> B -> B -> A (ABBA)
Session 2: B -> A -> A -> B (BAAB)
Session 3: A -> B -> A -> B (ABAB)
~~~

Giữa các lần đổi binary, phải cài lại đúng build, reset/restore **data và cache theo scenario**, chờ thermal ổn định. Lịch trên là cách cân đối thứ tự, **không tự xóa mọi carryover effect** nếu app cache/JIT hoặc device thermal khác.

### 16.4. Randomization

Randomize thứ tự A/B theo block hoặc dùng thiết kế counterbalanced với random seed ghi lại. Khi ABBA không khả thi vì cài app lâu, có thể dùng phiên chạy độc lập và **matched environment**; ghi tradeoff, không tự gọi paired nếu các samples không có cặp thực.

### 16.5. Không giả từng frame là một lần đo độc lập

Một lần scroll phát 150 frames; các frames chịu cùng thermal/workload và tương quan theo thời gian. Không lấy 150 frames × 10 scroll = 1.500 **independent device observations** để làm CI giả chính xác. Đơn vị quan sát cho tác động patch có thể là **run/session/device**, tùy mục tiêu thống kê.

### 16.6. Khoảng tin cậy

Có thể dùng **bootstrap** trên paired-block differences để ước lượng uncertainty cho median/mean effect. Mỗi lần bootstrap **lấy mẫu lại cả cặp A/B theo block**, không trộn giá trị giữa phiên hay sample từng frame độc lập. Với n=10 và 1 thiết bị, CI vẫn có thể hẹp giả nếu blocks tương quan mạnh; cần nhiều sessions/devices cho kết luận rộng.

### 16.7. Pseudo-code bootstrap minh họa

~~~text
input:
  pairs = [(A1,B1), ..., (An,Bn)]
  statistic(pairs) = median([Bi-Ai for each pair])
repeat 5000 times:
  draw n indices with replacement from 1..n
  bootstrapSample = pairs at those indices
  estimates += statistic(bootstrapSample)
CI = [percentile(estimates, 2.5), percentile(estimates, 97.5)]
~~~

Đây là thuật toán giáo dục, **chưa tính CI cụ thể** cho dữ liệu trên; ứng dụng thực cần nêu interpolation, seed, phương pháp CI và giả định independence. Với thời gian chạy có autocorrelation/thermal drift, xem session/device hierarchical design thay vì bootstrap naïve.

### 16.8. Không đồng nhất “p nhỏ” với “đáng triển khai”

Một thay đổi rất nhỏ có thể statistically detectable khi có nhiều samples nhưng không đáng về UX; ngược lại một lợi ích lớn có thể chưa đủ evidence vì quá ít device. Báo **effect size, CI, regression guardrails và product impact**, không chỉ p-value.

### 16.9. Multiple metrics và multiple hypotheses

Nếu thử 20 transformations và chọn transformation có p-value đẹp nhất, nguy cơ “winner's curse”/multiple comparisons tăng. Đặt **primary metric**, guardrails và decision threshold trước thí nghiệm; báo những attempts không đạt, tránh cherry-pick.

### 16.10. Khi chưa đủ mẫu

Kết luận nên là: “B có median thấp hơn A trong 10 paired blocks; chưa đủ xác nhận mức giảm trên các OS/thiết bị khác. Cần kiểm thêm Device B và B phiên offline/online.” Đây là báo cáo hữu ích mà không giả chắc chắn.

## 17. Tradeoff CPU, memory, năng lượng và network

### 17.1. Tối ưu đa mục tiêu

Một cache ảnh có thể cải thiện scroll bằng cách giữ bitmaps trong RAM, nhưng gây tăng memory pressure và nhiều thời gian GC. Một thuật toán nén tốt giảm bytes upload nhưng tốn CPU. Không có một metric duy nhất tóm tắt **độ nhanh, ổn định, pin và chức năng**; phải quy định primary metric cùng guardrails.

### 17.2. CPU giảm không chứng minh energy giảm

Giả sử A dùng CPU 70% trong 500 ms, B dùng CPU 40% trong 2.000 ms. Tổng CPU-time thô gần:

~~~text
A: 0.70 * 0.5 s = 0.35 CPU-seconds (quy ước đơn giản)
B: 0.40 * 2.0 s = 0.80 CPU-seconds
~~~

CPU utilization còn phụ thuộc số cores và frequency; phép tính chỉ minh họa **không thể suy tiêu thụ năng lượng từ % CPU đơn lẻ**. Đo đúng energy/CPU time theo công cụ thích hợp và hoàn thành cùng số operations.

### 17.3. Memory peak và retained footprint

Một allocation lớn có thể tăng peak nhưng được giải phóng nhanh; một cache nhỏ nhưng leak dần qua nhiều lần mở màn có thể nguy hiểm hơn. Trong scenario nhớ đo **peak trong vùng thao tác**, retained sau cleanup và phiên lặp 10/50 lần khi nghi leak.

### 17.4. Android thermal và battery

Nếu B chạy sau 30 phút stress, thermal throttling có thể làm B chậm mặc dù patch tốt. Tách:

- **Burst performance:** hành động ngắn khi thiết bị mát.
- **Sustained performance:** workload lâu sau khi nhiệt ổn định.
- **Energy efficiency:** năng lượng cho cùng completed work.

Các kết luận khác nhau cần kịch bản khác, không pha số burst với sustained.

### 17.5. Energy per completed operation

Nếu công cụ đo được năng lượng ở hai workload tương đương:

~~~text
A: 120 mWh cho 100 uploads thành công
B: 105 mWh cho 100 uploads thành công
Reduction: (120 - 105) / 120 = 12.5%
Energy per upload:
  A = 1.20 mWh
  B = 1.05 mWh
~~~

Các con số synthetic; cần đo energy bằng công cụ có độ tin cậy phù hợp, có idle baseline nếu cần và kiểm upload output giống nhau. Không dùng “% pin giảm 1%” như phép thay thế có độ chính xác tương đương.

### 17.6. Background sync và backlog

Nếu B giảm battery bằng cách trì hoãn sync thêm 24 giờ, đó có thể vi phạm SLA nghiệp vụ. Guardrails:

- `pending_outbox_count` khi hết chu kỳ.
- `oldest_pending_age_minutes`.
- Tỉ lệ sync thành công/không trùng server records.
- Hạn mức data usage và wakeups nếu đo được.
- Không có thông báo success khi chưa remote commit.

### 17.7. Kiểm upload bytes theo chất lượng đầu ra

Một ảnh 2 MiB gửi đi còn 500 KiB giúp tiết kiệm bytes nhưng phải xác minh **đủ chi tiết để kiểm định thiết bị**; có thể cần thumbnail cho UI và original resolution cho bằng chứng. Benchmark chỉ hợp lệ nếu cả A/B thực hiện cùng product requirement.

### 17.8. Offline-first tạo ít traffic nhưng có thể nhiều disk I/O

Ưu tiên local DB render có thể giảm API calls và làm UI nhanh khi mạng chậm, nhưng tăng disk usage/indexing, migration cost và background retries. Cần kịch bản riêng:

1. **Offline read:** DB warm/cold cache, 1.000 rows.
2. **Online refresh:** API request + transaction + invalidation.
3. **Offline save:** local row + outbox commit.
4. **Reconnect sync:** retry/idempotency + cache reconciliation.

Không thay cả bốn bằng một tổng “app load faster” không rõ phạm vi.

### 17.9. Screen brightness và radio state

Khi đo energy, độ sáng, màn tắt/bật, Wi-Fi vs cellular, radio tail và location services ảnh hưởng đáng kể. Nếu A đo màn sáng 100% còn B 20%, kết luận pin “bản B tiết kiệm” không có giá trị. Có thể dùng thiết bị lab cố định điều kiện; ghi limitations của công cụ đo.

### 17.10. Khả năng tiếp cận là guardrail

Không xóa accessibility labels/semantics, tắt announcements quan trọng hoặc giảm Dynamic Type support để đỡ layout cost. Nếu B có frame time tốt hơn nhưng người dùng TalkBack/VoiceOver không hoàn thành được phiếu, tối ưu **không đạt**.

## 18. Offline-first và background: so cùng kết quả cuối

### 18.1. Định nghĩa trạng thái kết quả

Flow đo:

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> SavingLocal: Tap Save
    SavingLocal --> SavedLocal: Durable DB + outbox commit
    SavingLocal --> SaveError: DB failure
    SavedLocal --> Syncing: Network available/worker scheduled
    Syncing --> Synced: Server accepts and local reconciliation
    Syncing --> SavedLocal: Retryable failure
    Syncing --> Conflict: HTTP 409 or revision mismatch
~~~

Không dừng timer local save ở `Tap Save` nếu persistence còn chờ. Không dùng thời gian remote sync làm thước đo local save; đây là hai scenario độc lập.

### 18.2. Kịch bản S04_LocalSave

~~~text
Precondition:
  U7 owns INSP-0204 at localRevision 7.
  Network OFFLINE.
  No pending save operation for this item.
Action:
  Enter pressure=120 kPa; tap Save once.
Start:
  Save intent accepted by ViewModel.
End:
  Room/Core Data transaction including outbox is durably committed.
Output:
  localRevision incremented; one pending outbox command.
Metrics:
  local_save_commit_ms; disk_write_bytes; peak_memory_mib.
Validity:
  No duplicate operation; restart keeps row/outbox.
~~~

### 18.3. Kịch bản S05_ReconnectSync

~~~text
Precondition:
  Exactly 200 synthetic pending commands.
  Same server fixture and idempotency configuration.
  Network test shaping: RTT 300 ms, no loss.
Action:
  Trigger reconnect/scheduled sync.
End:
  All eligible commands reconciled or terminal failure recorded.
Metrics:
  time_to_sync_completion; retry_count; bytes; energy.
Validity:
  Same server final state, no duplicate records/conflicts ignored.
~~~

Nếu A đồng bộ 200 phiếu còn B chỉ đồng bộ 180, B không được coi là nhanh hơn theo latency toàn job. Ghi **completed work** làm mẫu số và guardrail.

### 18.4. Process death recovery

Một tối ưu thay transaction bằng in-memory buffer có thể làm UI nhìn nhanh, nhưng khi OS kill app trước flush dữ liệu sẽ mất. Test forced process death/restart ở **thiết bị test được phép**, sau mốc local commit; unit fake không thay device-level evidence.

### 18.5. WorkManager/BackgroundTasks không phải đồng hồ chính xác

Android WorkManager và iOS background scheduling phụ thuộc constraints, quota và OS. Không benchmark “worker luôn chạy sau 5 giây” bằng cách chỉ advance virtual time; time-to-reconciliation cần môi trường system test và reporting như SLA range, không áp deadline mà OS không hứa.

### 18.6. Tách latency của người dùng và công việc nền

User có thể hoàn thành thao tác ở local commit sau 150 ms, trong khi sync sau 10 phút. Báo **local save latency**, **background queue age** và **sync completion distribution** riêng. Gộp hai thước đo khiến tối ưu có vẻ xấu hoặc tốt sai mục tiêu.

### 18.7. Tài nguyên bền vững

Nếu B batch write để tiết kiệm I/O, xác minh:

- Batch không làm mất 1 outbox operation khi process kill.
- Duplicate keys vẫn bị chặn.
- DB locks không làm UI không đáp ứng.
- Phiếu có attachment file và DB metadata nhất quán.
- Batch size không khiến memory vượt guardrail trên máy RAM thấp.

### 18.8. Account switch là tình huống điều kiện nhất quán

Chạy U7→U8 với response U7 đến muộn. Cả A/B không được render U7 records trong U8. Một build nhanh hơn vì bỏ tenant guard là **regression bảo mật**, không phải tối ưu hợp lệ.

### 18.9. Đo cùng chế độ permissions

Nếu Android B được cấp quyền background location còn A bị từ chối, không so energy và sync timing như cùng nhiệm vụ. Trên iOS, Background App Refresh/Low Power Mode/entitlements khác có thể ảnh hưởng scheduling. Ghi và giữ permissions/capabilities đúng.

### 18.10. Hành vi thực tế quan trọng hơn single timer

Benchmark local DB có thể cải thiện nhưng người dùng vẫn thấy list chậm do image decoding; ngược lại backend sync chậm nhưng local UI usable. Chọn metric ở **điểm người dùng cảm nhận** cùng metrics ở boundary để chẩn đoán.

## 19. Regression budgets và “không tối ưu bằng cách làm sai”

### 19.1. Đặt ngân sách trước khi code

| Metric | Mục tiêu giả định | Guardrail |
| --- | --- | --- |
| Median open-detail latency | Giảm ≥10% | Không bỏ preview |
| Scroll p90 frame duration | Giảm ≥15% | Cùng 30 hàng/cuộn |
| Peak memory | — | Không tăng >10% khi cùng workload |
| Local save p95 | Không tăng >5% | Commit bền, không mất phiếu |
| Network bytes | Giảm ≥10% nếu khả thi | Ảnh bằng chứng đủ chất lượng |
| Sync backlog | — | Không tăng quá SLA giả định |
| Crash/ANR/error rate | — | Không xấu đi có ý nghĩa |

Đây là **ngân sách học tập**, cần điều chỉnh theo mục tiêu sản phẩm, đo đủ mẫu và tính khả thi. “Không xấu đi có ý nghĩa” nên được lượng hóa bằng giới hạn/phương pháp cụ thể trước experiment.

### 19.2. Một thay đổi không thể thắng bằng mọi giá

Ví dụ B giảm median 18% nhưng giữ bitmap cache 600 MiB trên máy RAM 2 GiB và có OOM. Không chấp nhận chỉ vì primary metric thắng. Cần xem **tổ hợp platform/resource classes** và có thể dùng adaptive cache size thay vì một cấu hình cố định.

### 19.3. Tách hard blockers và soft budgets

**Hard blockers:** mất dữ liệu, cross-account leak, duplicate charge, crash nghiêm trọng, không thể hoàn thành thao tác. **Soft budget:** latency tăng vài phần trăm gần noise; cần review/đàm phán theo UX. Không trade hard blocker cho perf gain.

### 19.4. Lập performance budget theo thiết bị

Máy tầm thấp/memory thấp có thể cần ngưỡng khác flagship, nhưng phải phục vụ được core journey. Ví dụ cùng 1.000 rows, quy định p90 per-device-tier; tránh lấy trung bình giữa flagship và low-end để che trải nghiệm rất tệ của một nhóm.

### 19.5. Định nghĩa “No regression”

Khi số mẫu thấp, không chứng minh tuyệt đối “không bao giờ regression”. Viết: “Không phát hiện regression vượt budget trong 10 runs trên Device A; memory gần ngưỡng nên cần xác minh thêm Device B.” Đây là cách trình bày trung thực.

### 19.6. Error budget gắn với performance

Nếu server timeout rate tăng từ 0,1% lên 2% nhưng các request thành công nhanh hơn, trải nghiệm tổng có thể xấu. Báo **error/failure rate** cùng latency, tránh chỉ so các request thành công (survivorship bias).

### 19.7. Data quality là tiền đề

Nếu seed fixture B vô tình chứa 800 rows thay vì 1.000, kết quả đo không hợp lệ, kể cả UI output “có dữ liệu”. Thêm assertions về count/IDs/hash trong setup và sau measured action.

### 19.8. Không dùng viewport ẩn để gian lận jank

Một patch chỉ render 10 rows trong viewport có thể nhanh hơn nếu UI thật chỉ cần 10, nhưng nếu nó làm mất scroll tới các rows khác, test correctness phải FAIL. Lazy rendering hợp lệ khi người dùng vẫn có thể truy cập toàn bộ list theo product contract.

## 20. Tích hợp benchmark trong CI và device lab

### 20.1. Tại sao không chạy benchmark trên runner bất kỳ?

Shared CI host có CPU contention, virtualization, emulator GPU và background processes thay đổi. Nếu chỉ cần phát hiện regression rất lớn thì vẫn có ích như smoke signal, nhưng **không coi số trên VM đa thuê là đo latency thiết bị production**. Với release decision quan trọng, dùng physical device lab ổn định.

### 20.2. Môi trường benchmark riêng

Một pipeline thực tế có các stage:

~~~text
1. Build A/B (locked dependencies & toolchains).
2. Unit tests + correctness integration tests.
3. Provision dedicated device with known OS.
4. Check battery/thermal/permissions/storage.
5. Seed deterministic fixture; verify checksum.
6. Run warmups as defined by scenario.
7. Run measured iterations under recorded order.
8. Collect metrics, traces, build IDs and validity flags.
9. Compare distributions and guardrail outcomes.
10. Publish report, not a lone green/red badge.
~~~

Không dùng `gradle test` (JVM unit) để suy đã chạy Android Macrobenchmark instrumentation. Những phép đo này cần Android device/emulator runner và module test phù hợp. Với iOS cần Xcode/UI test runner và device/simulator phù hợp.

### 20.3. Artifact identity

Mỗi run có:

~~~text
run_id: perf_20261215_0007
scenario_id: S02_ScrollInspections_v1
app_build: 1.8.1+1801
git_revision: <commit SHA của build thật>
benchmark_harness_revision: <commit SHA>
device_id: <anonymized lab device id>
os_build: <OS version/build>
compilation_mode: <mode>
cache_mode: warm-thumbnail-disk
fixture_hash: <SHA-256 of synthetic seed fixture>
status: VALID / INVALID / CRASH / TIMEOUT
metrics: <per-run values>
~~~

Các placeholder trong code block là **trường cần điền khi chạy thật**, không phải data production hay output đã xác minh. Không lưu serial thiết bị cá nhân hoặc account thật nếu không cần; dùng lab device ID.

### 20.4. Preflight từng block

Trước khi chạy:

- Xác minh đúng app package/bundle ID và build hash.
- Kiểm fixture row count, attachment checksums và schema.
- Kiểm OS/device, màn, refresh rate, keyboard/locale.
- Kiểm network, permissions, account, background jobs.
- Kiểm thermal/battery và nghỉ nếu vượt quy tắc đã đặt.
- Đảm bảo không bật debugger/tracer khác so với phiên A.
- Reset scroll position/session state; không để result của run trước chảy sang run sau.

### 20.5. Tự động loại run theo quy tắc định trước

~~~text
invalid if:
  app crash or wrong data
  content-ready marker missing after timeout
  dataset checksum mismatch
  device thermal state outside allowed range
  unexpected background call/notification during measurement
  UI automation did not perform target scroll
  measured frame_count below minimum specified in scenario
~~~

**Crash là outcome xấu phải báo riêng**, không chỉ vứt run ra khỏi distribution rồi bảo B nhanh hơn. Nhóm valid runs và run failures đều phải xuất trong summary.

### 20.6. Không chặn CI bằng một sample không ổn định

Hãy đặt budgets với tolerance, confidence/runs và severity. Ví dụ CI chỉ block khi regression lớn được lặp ở các phiên hoặc correctness fails; các thay đổi sát ngưỡng tạo ticket để đo lại trên lab. Không tăng tolerance vô hạn để mọi bản build PASS.

### 20.7. Lưu raw data

Lưu metrics theo iteration, block order, run validity và traces; artifacts theo retention phù hợp. Chỉ lưu bản tóm tắt phần trăm có thể khiến người khác **không thể tính lại percentile hoặc phát hiện outlier do thermal**.

### 20.8. Không tải production data vào CI

Sử dụng synthetic account U7 và ảnh fixture; benchmark logs/screen recordings có thể ghi PII nếu dùng dữ liệu thật. Kiểm redaction và access controls, tránh ghi bearer token/precise GPS vào artifacts.

### 20.9. Có version riêng cho benchmark harness

Nếu UI Automator gesture được đổi từ fling một lần sang swipe 3 lần, dù app không đổi, metric cũng đổi. Version `scenario_id`/harness và đánh dấu **baseline invalidated** khi thay phương pháp. Không ép so A của harness cũ với B của harness mới.

### 20.10. Device lab không nhất thiết chạy tất cả mọi commit

Một thiết kế hợp lý:

- Unit/lint/correctness chạy mỗi PR.
- Benchmark smoke ngắn trên các PR ảnh hưởng performance.
- Physical device A/B repeated measurement theo nightly/release.
- Định kỳ đo sustained/energy/low-end devices.
- Theo dõi production cohort sau staged rollout.

Tần suất phụ thuộc chi phí và rủi ro sản phẩm, nhưng **nơi ra quyết định phải có bằng chứng đúng tier**.

## 21. Báo cáo hiệu năng trước–sau và quyết định triển khai

### 21.1. Cấu trúc báo cáo chuẩn

Một báo cáo đầy đủ cần:

1. **Executive question:** Tối ưu thumbnail có làm scroll/mở chi tiết nhanh hơn không?
2. **Scenario identity:** Kịch bản nào, version nào, start/end ra sao?
3. **Environment:** Device, OS, compiler, data, cache, network, thermal.
4. **Variants:** Chỉ thay đổi gì giữa A/B? Có dependency khác không?
5. **Sampling:** Iterations, sessions, order, invalid runs và loại trừ.
6. **Raw distribution:** Median, p90, per-run data/histogram.
7. **Effect:** ms tuyệt đối, % thay đổi, uncertainty.
8. **Guardrails:** memory, correctness, energy, crashes, offline.
9. **Traces/hypothesis:** Vì sao thay đổi có khả năng tạo lợi ích?
10. **Decision:** Ship, hold, redesign, cần test thêm — với lý do.

### 21.2. Mẫu báo cáo trên dữ liệu minh họa

~~~text
REPORT: PERF-EXAMPLE-001 (SYNTHETIC, NOT EXECUTED)
Question:
  Does thumbnail pre-sizing improve scrolling/open detail?
Variants:
  A: build 1.8.0; B: build 1.8.1, thumbnail strategy changed.
Environment:
  Device A, OS/API recorded; identical data/cache/network.
Samples:
  10 matched blocks, order balanced by session (hypothetical).
Open detail latency:
  Median A=1035 ms, B=890 ms, reduction=14.01%.
  p90 nearest-rank A=1200 ms, B=980 ms, reduction=18.33%.
  Median paired difference=-160 ms.
Scroll:
  Frame duration p90 A=22 ms, B=17 ms, reduction=22.73%.
Memory:
  Peak A=210 MiB, B=230 MiB, increase=9.52%.
Correctness:
  1000 rows, 200 pending rows on both variants (assumed PASS).
Confidence:
  No statistical CI computed; one device; short sample.
Decision:
  Promising; repeat on low-memory device and sustained workload,
  monitor memory guardrail, verify actual UI/data before rollout.
~~~

Không chuyển đoạn trên thành một báo cáo “đã chạy và PASS” vì toàn bộ dữ liệu là **synthetic**. Trong dự án thật, các trường `device/OS/validity` phải điền từ runner logs và có liên kết artifacts.

### 21.3. Kết luận nên có phạm vi

Tốt: “Trên Android Device A, build release-like, với 1.000 rows và cache state warm-thumbnail-disk, median giảm 14,01% ở 10 cặp giả lập; cần xác minh thêm ở máy RAM thấp.”

Không tốt: “Ứng dụng Android nhanh hơn 14% trên tất cả thiết bị.”

### 21.4. Dữ liệu có cùng benchmark nhưng khác scenario không cộng bừa

Đo cold start 12 lần và warm start 20 lần; không gộp thành một median startup tổng không có weighting/product intent. Báo cáo riêng hoặc xây phân phối trọng số theo real user mix, ghi rõ nguồn và cách weighting.

### 21.5. Bản A/B có code khác như thế nào?

Ghi diff mục tiêu:

~~~text
A: Thumbnail decode full image for every visible row.
B: Decode to target dimensions + bounded memory cache.
Same:
  list UI, data, business state, network, error handling.
Changed:
  image pipeline only (verified by diff/config review).
~~~

Nếu B đồng thời thay Room query, navigation và Compose version, kết quả vẫn có thể hữu ích như **bundle change**, nhưng không được gán toàn bộ lợi ích cho thumbnail strategy.

### 21.6. Nếu B xấu hơn?

Ghi kết quả, không bỏ. Điều tra với traces, chia theo cold/warm cache, devices và data size. Có thể B tăng first-run latency do precompute thumbnails nhưng giảm steady-state scroll; đây là tradeoff cần product decision, không phải tự chọn đoạn có lợi.

### 21.7. Unknown/invalid phải xuất hiện

Một ví dụ:

~~~text
A: 10 VALID, 0 failures
B: 7 VALID, 3 crashes during image decode
~~~

Nếu chỉ so median 7 lần B thành công với 10 lần A, B có thể trông nhanh hơn vì các trường hợp nặng nhất đã crash. **Chặn quyết định tối ưu** và xem crash rate/guardrails trước; không dùng “successful runs only” để che thất bại.

### 21.8. Tại sao không chỉ trình bày một p-value?

Nhà phát triển cần biết **tiết kiệm bao nhiêu ms, có xảy ra ở tail/low-end không, bộ nhớ/pin có xấu hơn không, số lỗi có tăng không**. Một p-value không trả lời các câu đó. Ưu tiên raw data, effect size, confidence assumptions và product budgets.

## 22. Production rollout: phân tầng theo thiết bị và thực tế

### 22.1. Lab không phủ toàn bộ thị trường

Sau lab, triển khai canary/staged rollout nếu rủi ro cho phép. Theo dõi:

- Startup/slow frames theo app version và OS.
- Crash/ANR/low-memory kills.
- Tỉ lệ mở chi tiết/lưu phiếu thành công.
- Đồng bộ pending backlog và duplicate writes.
- Dữ liệu theo device memory class/ABI nếu có coverage.
- Privacy/accessibility regressions từ phản hồi thực tế.

### 22.2. Denominator và cohort

Không so **100 crashes của 90% traffic** với **10 crashes của 10% traffic** bằng số tuyệt đối. Chọn metrics per session/user/device đúng định nghĩa, cùng thời gian và cohorts tương đương. “Daily active device-user” không giống “session”.

### 22.3. Simpson’s paradox và mix thiết bị

Nếu A chủ yếu chạy trên flagship còn B rollout nhiều trên low-end, aggregate latency B có thể cao dù B nhanh hơn trong từng device tier. Phân tầng theo OS/model/thermal/network/locale hoặc dùng cách chuẩn hóa trọng số có cơ sở, không tự làm trung bình chưa giải thích.

### 22.4. Thay đổi hệ sinh thái không chờ app update

Play services, WebView, OS patch, backend deploy, remote config, certificate rotation, app data growth có thể thay performance giữa các tuần. Dùng **concurrent control/holdout** khi hợp lệ, không so một tuần mùa thấp điểm với tuần cao điểm rồi quy hết cho patch.

### 22.5. Real user monitoring có selection bias

Không phải mọi thiết bị gửi metrics như nhau: opt-in, platform reporting rules, low-end kill trước telemetry upload, người dùng tắt analytics. Ghi coverage/source; một metric báo giảm ANR có thể phản ánh thay đổi reporting thay vì performance.

### 22.6. Rollback trigger

Ví dụ điều kiện tạm dừng:

~~~text
Rollback or stop rollout if:
  data-loss / privacy guardrail fails (immediate)
  crash/ANR rate crosses predeclared threshold
  key user action p95 worsens beyond budget in matched cohort
  peak memory / OOM signal increases on low-memory devices
  sync backlog age exceeds service objective
~~~

Threshold cụ thể cần do nhóm đặt trước dựa business risk, sample size và monitoring delay; không lấy con số minh họa thành policy sản xuất.

### 22.7. Không “ship” chỉ vì median tốt

Một optimization có thể giảm median nhưng p95 xấu ở máy RAM thấp hoặc tăng số lần crash. Quyết định cần **primary objective, tail, failures, resource guardrails và giá trị người dùng**.

### 22.8. Cần quay về lab khi field bất đồng

Tạo synthetic fixture mô phỏng cohort bị ảnh hưởng: 20.000 rows thay 1.000, ảnh độ phân giải cao, OS API 34 với target SDK mới, mạng RTT 900 ms. Benchmark lại theo **scenario version mới**; không sửa fixture cũ rồi so results mới với baseline cũ như thể tương đương.

## 23. Mười hai tình huống nhận diện phép so sánh sai

### 23.1. Case A — Cache ấm khiến B trông nhanh hơn

**Bối cảnh:** Màn danh sách A mất 1.000 ms khi thumbnails chưa cache; B mất 500 ms ngay sau khi cuộn cùng danh sách ba lần.

**Giả thuyết:** Sự khác biệt chủ yếu từ cache, không phải code tối ưu.

**Thí nghiệm:** Reset cache A/B theo cùng protocol; đo **cold cache** riêng và **warm cache** riêng; dùng checksum để xác nhận cùng ảnh. Chạy A/B cân bằng thứ tự.

**Kết luận được phép:** Chỉ nói B cải thiện khi cùng cache state và output; một lần 1.000→500 ms không đủ.

**Regression:** Test cache reset/seed, measured output IDs và two cache-mode scenarios.

### 23.2. Case B — Warmup quá mức che cold-start cost

**Bối cảnh:** B preload 1.000 rows khi app khởi động, nên navigation tới list nhanh hơn nhưng cold startup chậm thêm 400 ms.

**Giả thuyết:** Tối ưu chỉ **dịch chi phí** từ thao tác sang startup.

**Thí nghiệm:** Đo cold startup TTID/TTFD, warm navigation và tổng time-to-first-usable-list; giữ DB data và compiler state. Báo tradeoff.

**Guardrail:** User không chờ lâu hơn trong core first-use journey; không nói B nhanh hơn toàn app chỉ vì một navigation metric.

### 23.3. Case C — Baseline Profile chỉ cài cho bản B

**Bối cảnh:** Macrobenchmark cho A với compilation mode không tương ứng trạng thái B có Baseline Profile. B giảm startup 25%.

**Giả thuyết:** Cải thiện đến từ profile/AOT state, không chỉ refactor ViewModel.

**Thí nghiệm:** Ma trận code A/B × compilation/profile ON/OFF với điều kiện tool/platform hỗ trợ. Giữ AOT/compiler và app data khi so code-only change; nếu mục tiêu là profile optimization, báo nó như biến can thiệp.

**Kết luận:** Không gán kết quả cho refactor trước khi tách profile effect.

### 23.4. Case D — Scroll mượt nhưng peak memory chạm ngưỡng

**Bối cảnh:** B cache 200 thumbnails; frame p90 giảm 22,73%, peak RAM tăng từ 210 lên 230 MiB.

**Thí nghiệm:** Test màn khác, 50 lần mở/đóng list, máy RAM thấp, cache eviction và process kills; xem memory distribution, không chỉ một peak.

**Quyết định:** B promising nhưng **memory tăng 9,52% gần ngưỡng +10%**. Chưa chấp nhận ở low-end khi chưa có evidence OOM/eviction.

### 23.5. Case E — App “nhanh hơn” vì bỏ 20% dữ liệu

**Bối cảnh:** A query 1.000 hàng, B chỉ query 800 hàng do filter `SYNCED`, 200 `PENDING_SYNC` không còn.

**Thí nghiệm:** Assert row count, ID set, pending count trước khi đo; benchmark giống workload sau fix filter.

**Kết luận:** B **FAIL FUNCTIONAL**, không được đánh “20% faster” dù latency giảm.

### 23.6. Case F — Local Save báo thành công trước commit

**Bối cảnh:** A chờ Room transaction commit 220 ms; B hiển thị “Đã lưu” sau 20 ms vì chỉ enqueue coroutine ghi.

**Giả thuyết:** Mốc dừng bị chuyển từ durable commit sang schedule time.

**Thí nghiệm:** Fault-inject DB delay/failure, kiểm outbox và restart; stop timer sau commit thật. Nếu B không chờ, nó không cùng scenario.

**Guardrail:** Không có phantom saves hay mất draft dù process kill ngay sau user nhận thông báo.

### 23.7. Case G — 90 Hz so với 60 Hz

**Bối cảnh:** B đo trên máy 120 Hz, A 60 Hz; jank count được công cụ gắn theo deadline khác.

**Thí nghiệm:** So A/B trên cùng thiết bị, cùng refresh-rate mode và tool definition; ghi frame budget. Không quy đổi “60 fps đẹp” thành “không jank 120 Hz”.

**Kết luận:** Cross-device jank counts thiếu tương đương, cần thiết kế lại.

### 23.8. Case H — CPU giảm nhưng pin tệ hơn

**Bối cảnh:** B giảm foreground CPU trong thao tác Save nhưng retry worker thức mỗi phút thay vì 15 phút, làm pin tụt nhanh.

**Thí nghiệm:** Đo foreground Save và 24-hour-equivalent background workload theo same completed work, network, constraints, brightness; xem wakelocks/retry events/energy.

**Kết luận:** CPU metric đơn lẻ không đủ; tổng resource/time-to-completion có thể xấu đi.

### 23.9. Case I — Production cohort khác lab

**Bối cảnh:** Lab flagship cho B tốt hơn 15%; production rollout chủ yếu lên máy RAM thấp, p95 launch lại xấu hơn.

**Thí nghiệm:** So matched cohorts OS/device memory class, build flags, data size và cache; tạo fixture 10.000 rows và ảnh lớn hơn trên low-end physical device.

**Quyết định:** Hold/mitigate với memory cache policy adaptive; không phủ nhận production metrics chỉ vì lab pass.

### 23.10. Case J — Chọn metric chỉ từ những lần không crash

**Bối cảnh:** B chạy 10 lần, 3 lần crash khi decode, 7 lần thành công rất nhanh. A chạy 10 lần, không crash.

**Thí nghiệm:** Ghi 7 valid latency cùng **3 failures**; reproduce crash/trace. So full completion rate và latency distribution của các runs thành công chỉ như metric phụ.

**Kết luận:** B thất bại ở hard guardrail, không triển khai dựa vào median của 7 runs còn lại.

### 23.11. Case K — Xcode và Android đo điểm kết thúc khác

**Bối cảnh:** Android TTID tới frame đầu (skeleton), iOS XCT launch metric chờ extended launch tasks. Một bảng xếp hạng nói “Android nhanh hơn iOS 300 ms”.

**Thí nghiệm:** Định nghĩa app-specific ready marker tương đương trên từng platform; đo A/B **trong mỗi nền tảng**. Không lấy công cụ đo khác endpoint để so tốc độ hai hệ.

### 23.12. Case L — CI chạy nóng dần

**Bối cảnh:** Nightly A chạy 10 vòng khi máy lạnh, B chạy 10 vòng liên tiếp sau 30 phút stress, CPU thermal throttled.

**Thí nghiệm:** Kiểm thermal, battery, randomize ABBA/BAAB order, cooldown và monitor per-block drift; ghi run validity.

**Kết luận:** Không gọi B regression chắc chắn trước khi khử order/thermal bias.

**Lưu ý:** Cả **12 tình huống** (A–L) chỉ là ví dụ phân tích; mọi con số đều giả định, không phải benchmark đã chạy.

## 24. Ma trận 80 ca kiểm thử trước–sau tối ưu

Đây là **test specifications**, chưa phải kết quả đã thực thi. Mỗi ca ghi **scenario ID/version, A/B build, device/OS, compiler/cache/network/thermal, dữ liệu fixture, N runs, primary metric, guardrail, actual, evidence link và PASS/FAIL/INVALID/NOT_RUN**. Cùng một mã PERF phải được chạy lại cho từng platform/device khi phù hợp; không dùng một kết quả giả để tuyên bố đã kiểm Android/iOS thật.

### 24.1. Scenario và điều kiện đo (PERF-01 đến PERF-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-01 | Hai builds A/B cùng `S02` | Scenario ID/version và thao tác giống hệt |
| PERF-02 | A dùng 1.000 rows; B seed 800 rows | Run B bị đánh INVALID, không đưa vào perf comparison |
| PERF-03 | Dataset có 200 `PENDING_SYNC` | A/B cùng render 200 pending rows |
| PERF-04 | Một ảnh fixture có checksum khác | Bị phát hiện trước measurement |
| PERF-05 | A cold cache; B warm cache | Không ghép hai mẫu vào cùng so sánh |
| PERF-06 | A offline; B online | Bị phát hiện mismatch network state |
| PERF-07 | A/bản B khác locale/font scaling | Ghi confounder, không kết luận patch-only |
| PERF-08 | Thời gian đo dừng tại skeleton của B | Invalid endpoint, test yêu cầu content-ready thật |
| PERF-09 | UI automation không cuộn đủ 30 hàng | Invalid run, không giả frame samples hợp lệ |
| PERF-10 | Build B thay UI logic và SDK cùng lúc | Ghi multi-variable change hoặc thiết kế thí nghiệm khác |
| PERF-11 | Permission camera khác giữa A/B | Không so như cùng workflow |
| PERF-12 | Input pressure/attachment khác | Correctness fixture mismatch chặn kết luận |

### 24.2. Thiết bị, thermal, cache và runtime (PERF-13 đến PERF-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-13 | A đo trên physical A; B trên máy khác | Không claim paired-device improvement |
| PERF-14 | A/B cùng OS API nhưng WebView khác | Version được ghi, tách nếu liên quan |
| PERF-15 | Pin thấp gây macrobenchmark warning | Run có cảnh báo được gắn invalid/qualify theo protocol |
| PERF-16 | Máy nóng sau block A | Thermal/cooldown và order bias được kiểm |
| PERF-17 | B đo khi đang sạc; A không | Không dùng kết quả làm energy comparison |
| PERF-18 | Refresh rate thay 60→120 Hz | Frame thresholds được tái định nghĩa hoặc so cùng Hz |
| PERF-19 | Màn xoay dọc→ngang giữa run | Invalid hoặc scenario riêng |
| PERF-20 | Keyboard hiện ở B nhưng không ở A | Reset UI state trước timer |
| PERF-21 | Background indexing chạy khi B đo | Run flagged; control condition ghi rõ |
| PERF-22 | App database upgrade state khác fresh install | Đo riêng upgrade/fresh scenarios |
| PERF-23 | ART Baseline Profile chỉ ở B | Không quy toàn bộ gain cho code-only change |
| PERF-24 | Lượt warmup bị tính vào B nhưng không A | Harness bị phát hiện và sửa |

### 24.3. Android và iOS tools (PERF-25 đến PERF-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-25 | Android COLD launch | `StartupMode.COLD` và process state được áp đúng |
| PERF-26 | Startup đo TTID thay vì TTFD | Metric/endpoint được dán nhãn đúng |
| PERF-27 | `reportFullyDrawn` gọi trước list ready | Test phát hiện marker báo sớm |
| PERF-28 | Compose Macrobenchmark FrameTimingMetric | Same gesture/data/frame-count và trace có evidence |
| PERF-29 | Benchmark target debuggable/cảnh báo | Không suppress warning để coi số release-grade |
| PERF-30 | Android Macrobenchmark trên emulator | Ghi diagnostic-only, test physical để kết luận |
| PERF-31 | Android Microbenchmark mapping | Same input/output, không trộn DB load/fixture setup |
| PERF-32 | XCUITest `XCTApplicationLaunchMetric` | App process/start state được kiểm theo XCTest contract |
| PERF-33 | XCT launch responsive vs Android TTID | Không xếp hạng cross-platform như cùng metric |
| PERF-34 | XCTest UI swipe đo bằng XCTClockMetric | Automation overhead và reset được ghi |
| PERF-35 | `XCTMemoryMetric` được gọi “peak RSS” | Sửa tên metric/diễn giải theo tài liệu Apple |
| PERF-36 | Instruments/Perfetto trace bật khác A/B | Kiểm instrumentation overhead, so cùng protocol |

### 24.4. Metric và thống kê (PERF-37 đến PERF-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-37 | Paired 10-block latency dataset | Median A=1.035, B=890 ms |
| PERF-38 | Paired differences được tính | Median `B_i − A_i = −160 ms` |
| PERF-39 | Difference of medians được tính | `890 − 1035 = −145 ms`; không nhầm với PERF-38 |
| PERF-40 | Phần trăm median reduction | Khoảng 14,01% |
| PERF-41 | p90 nearest-rank với n=10 | A=1.200, B=980 ms |
| PERF-42 | p90 reduction | Khoảng 18,33% |
| PERF-43 | Metric giảm 1.000→800 ms | Giảm latency 20%, speedup 1,25× |
| PERF-44 | 10 frames trong một scroll được xem độc lập | Test methodology sửa sampling unit/correlation |
| PERF-45 | B có 3 crashes/10 và 7 successful samples | Báo failure rate, không chỉ median successful |
| PERF-46 | Bootstrap paired differences | Resample nguyên cặp, ghi assumptions và CI method |
| PERF-47 | p90 tính bằng quy tắc interpolation khác | Formula được khai báo, không so giá trị lẫn lộn |
| PERF-48 | A/B chỉ có 1 sample | Không tuyên bố có phân phối/CI đáng tin |

### 24.5. CPU, memory, disk, network và năng lượng (PERF-49 đến PERF-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-49 | Scroll frame p90 22→17 ms | Reduction khoảng 22,73%, dưới điều kiện giống nhau |
| PERF-50 | Peak memory 210→230 MiB | Increase khoảng 9,52%; lưu ý sát guardrail 10% |
| PERF-51 | Memory sau 50 lần mở list tiếp tục tăng | Xác định retained/leak, không chỉ xem một peak |
| PERF-52 | CPU utilization giảm nhưng elapsed tăng | Không tự kết luận tiết kiệm energy |
| PERF-53 | JPEG 2 MiB decode full bitmap lớn | Đo decoded footprint/dimensions, không suy từ compressed size |
| PERF-54 | B giảm network bytes do bỏ original image | Functional guardrail fail nếu bằng chứng ảnh không đủ |
| PERF-55 | B cache images nhiều hơn | Kiểm frame gains cùng memory/GC tradeoff |
| PERF-56 | DB query nhanh hơn do thiếu filter tenant | Cross-account guardrail phải chặn kết luận |
| PERF-57 | 100 uploads tiêu thụ 120→105 mWh | Reduction 12,5% và cùng hoàn thành 100 uploads |
| PERF-58 | Đo pin qua 1% battery change | Không kết luận chính xác năng lượng từ số thô |
| PERF-59 | B sync worker thức quá thường | Đo retry/wakeups/backlog và total energy |
| PERF-60 | Đồng bộ B thiếu 20/200 pending | Performance run invalid vì không hoàn thành cùng work |

### 24.6. Offline, correctness, lifecycle (PERF-61 đến PERF-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-61 | B hiển thị SavedLocal trước DB commit | Test fail và sửa marker để chỉ báo sau commit |
| PERF-62 | B mất INSP-0204 sau process kill | Hard blocker; không nhận tối ưu |
| PERF-63 | A/B có cùng 1.000 rows nhưng content sai | Checksum/field assertions phát hiện |
| PERF-64 | Outbox có duplicate operation IDs | Hard blocker; idempotency test fail |
| PERF-65 | Network reconnect khi có 200 pending rows | Cả A/B reconcile đủ 200 hoặc explicit terminal status |
| PERF-66 | HTTP timeout sau server commit | Retry cùng operation ID, không duplicate |
| PERF-67 | API 409 conflict | Không bỏ qua conflict để đạt completion latency nhỏ |
| PERF-68 | U7 logout, U8 login khi request pending | Không có dữ liệu U7 trong UI/cache U8 |
| PERF-69 | Permission camera denied | Core save đúng nếu ảnh optional, không crash |
| PERF-70 | WorkManager chưa chạy do constraints | Đánh giá queue-age/SLA, không gán kết quả 0 ms |
| PERF-71 | Accessibility descriptions bị bỏ để render nhanh | Functional/accessibility guardrail FAIL |
| PERF-72 | Screenshot Ready nhưng không có dữ liệu thật | Readiness marker FAIL, time-to-content measurement invalid |

### 24.7. CI, rollout và phát hành (PERF-73 đến PERF-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-73 | Hai lần benchmark có harness versions khác | Không so trực tiếp như same scenario version |
| PERF-74 | CI trên shared VM bị thermal/host noise | Gắn diagnostic-only, physical device validation |
| PERF-75 | Staged rollout B 5% users, A 95% users | So rates theo denominator, không absolute events |
| PERF-76 | B chủ yếu lên low-memory cohort | Stratify matched cohorts, tránh aggregate bias |
| PERF-77 | Data collection bị opt-out trên nhiều máy | Coverage/selection bias được ghi |
| PERF-78 | Một case device chưa thử | Ghi NOT_RUN, không tự coi PASS |
| PERF-79 | Optimization diff chạm 3 SDKs và Room | Báo bundled change hoặc cô lập tác động |
| PERF-80 | Báo cáo A/B được duyệt | Có raw data, context, guardrails, uncertainties và decision |

### 24.8. Mẫu record cho một ca

~~~text
ID: PERF-37
Scenario: S03_OpenInspection_v1
Platform: Android, physical Device A
Variants: A=1.8.0, B=1.8.1
Fixture: U7, 1000 rows, same image cache mode
Clock: monotonic elapsed, tap -> content-ready
Workload:
  Open INSP-0204 from list; preview and pressure must load.
Measurement:
  10 paired blocks; warmup/order/thermal recorded.
Expected:
  Median(A)=1035 ms, Median(B)=890 ms for provided synthetic table.
Evidence if executed:
  Per-run samples, device/OS/build, trace, validity log.
Result:
  NOT_RUN until actual benchmark exists.
~~~

### 24.9. Hai quy tắc khi điền PASS

**PASS functional** nghĩa là output/state đúng theo kịch bản. **PASS performance** nghĩa là metric đạt target dưới điều kiện đo đủ tin cậy. Không nhập một status duy nhất nếu functional FAIL và performance metric nhanh. Với dữ liệu giả lập trong tài liệu, tất cả cases chỉ mô tả **expected**, không có actual runs.

## 25. Các sai lầm thường gặp khi báo cáo tối ưu hiệu năng

**“Chạy trước một lần, chạy sau một lần là đủ.”** Không có ước lượng biến động; cần repeated runs và điều kiện tương đương.

**“B nhanh hơn vì tôi cảm thấy mượt hơn.”** Cảm nhận là tín hiệu hữu ích, nhưng cần endpoint/metric rõ và số đo.

**“Chỉ cần báo % giảm, không cần ms.”** Giảm 50% của 10 ms khác giảm 10% của 2.000 ms.

**“Giảm latency 20% nghĩa là tốc độ tăng 20%.”** Không. Thời gian 1.000→800 ms là giảm 20%, speedup 1,25×.

**“p90 luôn được tính cùng công thức ở mọi tool.”** Không. Nearest-rank và interpolation khác nhau; nêu định nghĩa.

**“Đo 10 lần rồi chỉ chọn lần nhanh nhất.”** Chọn best-run che tail và noise; cần distribution.

**“Outlier chậm là bug của benchmark, cứ xóa.”** Chỉ loại nếu vi phạm validity rule đã định trước và ghi số runs bị loại.

**“Ba lần crash được xóa, bảy lần còn lại nhanh hơn là thắng.”** Không. Crash là hard regression, không biến thành missing data vô hại.

**“Đếm 10.000 frames nghĩa là có 10.000 mẫu độc lập.”** Không; frames cùng session/device tương quan mạnh.

**“Bootstrap từng frame độc lập sẽ cho CI chính xác.”** Có thể gây pseudoreplication; dùng run/block/device làm đơn vị phù hợp.

**“Median(B−A) luôn bằng median(B)−median(A).”** Không. Ví dụ bài này là −160 ms so với −145 ms.

**“p-value nhỏ chứng minh UX cải thiện.”** Không. Cần effect size, cost, tail và correctness.

**“n=30 là bắt buộc cho mọi benchmark.”** Không. Quy mô mẫu phụ thuộc variance, effect, risk và independence.

**“Thử 40 cấu hình rồi chỉ công bố cấu hình thắng.”** Selection bias/multiple comparisons khiến effect dễ bị phóng đại.

**“A được đo cold cache, B warm cache cũng hợp lệ.”** Không, trừ khi mục tiêu là so toàn bộ first-run experience có contract được thiết kế rõ.

**“Warmup trước một cold-start benchmark là không ảnh hưởng.”** Có thể làm cache/compiler state khác; phải dùng harness đúng `COLD`.

**“Bấm Home rồi reopen chắc chắn là cold start.”** Không; process có thể vẫn còn.

**“TTID = màn đã sẵn sàng tương tác.”** Không. Skeleton/first frame có thể xuất hiện trước dữ liệu.

**“Gọi reportFullyDrawn ngay để cải thiện TTFD.”** Đó là thay đổi marker, không phải tối ưu thực sự.

**“Đợi Thread.sleep(2 s) đo screen ready là chính xác.”** Thời gian ngủ cố định che thay đổi và không phản ánh UI readiness.

**“Từ lúc tạo Job tới lúc tạo Job xong là latency của async work.”** Không. Phải chờ completion/commit theo scenario.

**“System.currentTimeMillis phù hợp mọi elapsed timing.”** Clock thời gian thực có thể bị điều chỉnh; dùng monotonic clock thích hợp.

**“Mọi monotonic clock đều đếm thời gian suspend/deep sleep như nhau.”** Không. Chọn API theo semantics workload.

**“Có trace tổng 200 ms thì cộng mọi nested spans phải ra 200.”** Không nếu spans overlap/sóng song.

**“Chạy dưới LLDB/debugger cho hiệu năng y hệt release.”** Không. Instrumentation và compiler state ảnh hưởng timing.

**“Macrobenchmark trên emulator là kết quả release-grade.”** Thường không đủ; physical device quan trọng cho hardware/thermal/perf.

**“Có thể suppress mọi cảnh báo Macrobenchmark để build xanh.”** Không nếu warning ảnh hưởng tính hợp lệ.

**“XCTest memory metric luôn là peak RSS.”** Không. Phải kiểm ý nghĩa metric; Apple mô tả `XCTMemoryMetric` là thay đổi memory của measured block.

**“Android FrameTimingMetric và iOS XCTHitchMetric tính jank giống nhau.”** Không đảm bảo, nên báo theo từng nền tảng/tool.

**“Màn 120 Hz có cùng frame budget 16,67 ms như 60 Hz.”** Không; refresh interval khoảng 8,33 ms ở 120 Hz.

**“Tắt animation là tối ưu luôn hợp lệ.”** Nếu làm mất feedback/accessibility hoặc thay product behavior, cần review guardrails.

**“Giảm CPU% tự động giảm năng lượng.”** Không; thời gian chạy, tần số, radio/thermal và background work đều ảnh hưởng.

**“Đọc một phần trăm pin trước–sau là năng lượng chính xác.”** Quá thô và bị nhiễu; dùng công cụ/protocol phù hợp.

**“JPEG 2 MiB chỉ tốn 2 MiB memory.”** Decoded bitmap có thể lớn hơn nhiều.

**“Tối ưu bằng cache RAM không bao giờ ảnh hưởng người dùng.”** Có thể tăng OOM/low-memory kills và background pressure.

**“Một request dùng ít bytes hơn nghĩa là kết quả tốt hơn.”** Có thể giảm chất lượng ảnh hoặc thiếu records.

**“Giảm 20% row count làm truy vấn nhanh hơn là thành công.”** Không nếu bản B bỏ 200 pending drafts.

**“Hiển thị toast SavedLocal trước DB commit là latency tốt hơn.”** Đó là kết thúc sai mốc và có thể mất dữ liệu.

**“App update UI nhanh, không cần đo dữ liệu có persist sau restart.”** Offline app phải giữ durable row/outbox.

**“Worker chạy chậm do OS là lỗi SDK.”** WorkManager/BGTask có constraints/scheduling; kiểm queue age/SLA theo đúng contract.

**“Bảo đảm 200 sync jobs bắt đầu đủ để gọi hoàn thành.”** Cần server acceptance/reconciliation và không duplicate.

**“Không chạy được test trên low-end thì ghi PASS nhờ flagship.”** Không. Ghi NOT_RUN và phạm vi đã kiểm.

**“Một con số p95 trong lab có thể trực tiếp so với production telemetry khác definition.”** Không nếu sampling/endpoint/cohort khác.

**“A/B rollout 10%/90%, cứ so crash count.”** Phải dùng rates cùng denominator/cohort, không dùng raw count.

**“B tốt hơn aggregate nghĩa là tốt hơn trên từng device tier.”** Không; có thể gặp Simpson’s paradox.

**“Một ngày canary không có crash chứng minh không có regression.”** Chưa đủ coverage/time/sample; cân nhắc expected rate và rollout monitoring.

**“Đổi harness cùng patch là không ảnh hưởng baseline.”** Không. Nếu gesture/start marker khác, version scenario và đo baseline lại.

**“Chỉ cần giữ cùng OS, không cần giữ WebView/Play services.”** Các components có thể cập nhật độc lập.

**“Cùng máy thì thermal state chắc bằng nhau.”** Không. Máy nóng dần qua các runs; cần counterbalance/cooldown.

**“Chạy A trước, B sau liên tục loại được noise.”** Có thể tạo order bias; dùng ABBA/BAAB hoặc randomization.

**“Có thể làm mới fixture cho B từ production vì tiện.”** Không nên lộ dữ liệu; dùng synthetic deterministic fixture, đảm bảo cùng workload.

**“Benchmark không cần test correctness.”** Sai. Chính correctness quyết định phép đo có tương đương hay không.

**“Metric tốt trong lab thì cứ ship, không cần production monitor.”** Lab có giới hạn thiết bị/data/network; staged rollout phát hiện cohort khác.

**“Benchmark code snippet trong tài liệu là đã chạy qua Gradle/Xcode.”** Không. Mọi snippet cần được cấu hình/chạy thật trước khi ghi verified.

### 25.1. Ba câu hỏi ngăn kết luận sai

Trước khi ghi “tối ưu thành công”, tự hỏi: **(1) B có làm đúng cùng công việc không? (2) A/B có cùng điều kiện đo không? (3) hiệu ứng có vượt biến động và không vi phạm guardrails không?** Nếu bất kỳ câu nào chưa trả lời được, mức kết luận phải được hạ xuống.

## 26. Checklist thực thi một nghiên cứu trước–sau

### 26.1. Quy trình 20 bước

1. Xác định triệu chứng người dùng và tác vụ cần cải thiện.
2. Viết hypothesis và primary metric trước khi code.
3. Đặt guardrails về dữ liệu, crash, security, memory, battery.
4. Version scenario và xác định start/end events.
5. Chuẩn bị deterministic synthetic fixture.
6. Xác minh cùng output/content từ A và B.
7. Khóa build/toolchain/SDK/profile state theo mục tiêu.
8. Chọn thiết bị/OS và lập device matrix.
9. Khóa cache/network/locale/permissions/display settings.
10. Ghi pin/charging/thermal và điều kiện background.
11. Thiết kế warmup và measured iterations.
12. Chọn paired/counterbalanced hoặc randomized protocol.
13. Chạy baseline với instrumentation thống nhất.
14. Thực hiện thay đổi code nhỏ và ghi diff.
15. Chạy B theo protocol, không đổi endpoint.
16. Thu raw samples/trace và valid/invalid/crash counts.
17. Tính median, p90 và effect size có định nghĩa.
18. Xem uncertainty, memory/energy/correctness tradeoffs.
19. Quyết định test thêm/ship/hold/rollback theo budgets.
20. Monitor rollout theo cohort, cập nhật regression suite.

### 26.2. Checklist tính tương đương

- [ ] `scenario_id` và scenario version giống hoặc baseline được đo lại.
- [ ] Mục tiêu người dùng, input và output A/B giống nhau.
- [ ] Row count/ID set/hash và status pending đúng.
- [ ] Cache mode và DB schema/state được ghi.
- [ ] Network mode/server fixture đúng và ổn định.
- [ ] Device/OS/build configuration/profile state tương ứng.
- [ ] Locale, display, font scale, accessibility tương đương.
- [ ] Precondition trước mỗi iteration được xác minh.
- [ ] Start/end markers có cùng nghĩa.
- [ ] Retry/permission/timeout path được tính và kiểm riêng.

### 26.3. Checklist measurement

- [ ] Dùng monotonic clock hoặc tool metric thích hợp.
- [ ] Không dùng real sleep làm định nghĩa readiness.
- [ ] Warmup tách khỏi measured iterations theo protocol.
- [ ] Cold/warm/hot start không trộn.
- [ ] Mỗi run có timestamp, raw metric và validity.
- [ ] Có đủ frame counts/work completed trong mỗi run.
- [ ] Không suppress warnings quan trọng của benchmark.
- [ ] Debugger/profiler overhead được kiểm và giữ thống nhất.
- [ ] Có repeated runs và order/thermal control.
- [ ] Có failure/crash/timeout rate chứ không chỉ successful latency.

### 26.4. Checklist thống kê

- [ ] Đã báo median và tail percentile phù hợp với số mẫu.
- [ ] Đã ghi percentile interpolation/nearest-rank.
- [ ] Không nhầm median paired differences với difference of medians.
- [ ] Effect size được báo cả ms tuyệt đối và % tương đối.
- [ ] Không cherry-pick run tốt nhất hoặc loại outlier tùy tiện.
- [ ] Đơn vị độc lập (run/block/session/device) được xác định.
- [ ] Có uncertainty/CI hoặc nói rõ chưa tính.
- [ ] Multiple hypotheses/metrics được quản lý.
- [ ] Không mở rộng kết luận ngoài devices/OS đã kiểm.

### 26.5. Checklist Android

- [ ] Macrobenchmark module và target app tương thích.
- [ ] `StartupTimingMetric` đo đúng COLD/WARM/HOT theo scenario.
- [ ] TTID và TTFD/readiness không bị đánh tráo.
- [ ] `CompilationMode`/Baseline Profile state nhất quán.
- [ ] `FrameTimingMetric` có cùng gesture/frames.
- [ ] BenchmarkRule đo helper thật, không bỏ setup vào timed block sai.
- [ ] Perfetto/System Trace dùng để chẩn đoán hotspot khi cần.
- [ ] Physical device validates emulator result quan trọng.
- [ ] Room/outbox persistence/WorkManager được test ở tier đúng.

### 26.6. Checklist iOS

- [ ] XCTest performance metric phù hợp endpoint.
- [ ] Launch measurement không tự coi là Android COLD.
- [ ] `XCTMemoryMetric` được diễn giải đúng thay đổi footprint.
- [ ] XCUITest gestures và reset state cùng nhau A/B.
- [ ] Instruments signposts có begin/end đúng và không double-count.
- [ ] Release-like build/config/entitlements được ghi.
- [ ] Physical iPhone test khi claim hardware/energy behavior.
- [ ] MetricKit field data được phân tầng/cohort phù hợp.

### 26.7. Checklist functional, privacy và phát hành

- [ ] App vẫn trả đủ 1.000 rows và 200 pending trong fixture.
- [ ] Local Save báo success chỉ sau DB/outbox commit.
- [ ] Process death/restart không làm mất draft đã lưu.
- [ ] Không duplicate backend writes khi timeout/retry.
- [ ] Session/tenant isolation U7/U8 đúng.
- [ ] Font/VoiceOver/TalkBack và permission flow không regress.
- [ ] Benchmark log/screenshots không rò dữ liệu.
- [ ] Memory/battery/network guardrails được xem cùng latency.
- [ ] Có rollback/canary trigger và ownership.
- [ ] Case chưa chạy ghi NOT_RUN, không ghi PASS.

### 26.8. Exit criteria

~~~text
Equivalent:
  Same workload, same outcome, same measurement endpoint.
Controlled:
  Environment/cache/compiler/network/thermal documented.
Repeatable:
  Enough runs, order balanced, raw distributions preserved.
Statistically legible:
  Median/tail/effect size/uncertainty reported correctly.
Safe:
  No data loss, duplicate writes, cross-account exposure, OOM.
Actionable:
  Targeted fix, regression test, rollout plan and rollback trigger.
Honest:
  Unmeasured platforms and limitations explicitly noted.
~~~

## 27. Bài tập thực hành trước–sau tối ưu

**Quy ước:** 20 bài sau **độc lập**. Mọi số liệu, thiết bị, runs và accounts là giả định đào tạo, chưa được đo trong dự án thật. Không dùng kết quả của bài khác trừ khi đề nói rõ. Khi tính %, làm tròn 2 chữ số thập phân và nêu đơn vị; khi có thiếu evidence, ghi câu hỏi cần kiểm tiếp.

### Bài tập 1 — Viết một scenario có thể tái hiện

Ứng dụng hiển thị danh sách 1.000 phiếu của U7, 200 phiếu `PENDING_SYNC`. Product muốn giảm thời gian **từ lúc nhấn INSP-0204 đến khi trường áp suất=120 kPa và ảnh thumbnail sẵn sàng**, trong mạng offline.

Hãy viết ít nhất 8 trường scenario: ID, precondition, fixture, start/end, metrics, iterations, validity, guardrails và môi trường. Giải thích vì sao dừng timer khi spinner vừa xuất hiện là sai.

### Bài tập 2 — Workload không còn tương đương

Bản A render 1.000 rows; bản B render 800 rows vì query mới chỉ lấy `SYNCED`. Measured medians lần lượt là 950 ms và 680 ms. Hỏi có được báo “giảm latency 28,42%” và ship patch không? Hãy đề xuất kiểm dữ liệu/SQL/guardrail trước khi đo lại.

### Bài tập 3 — Tính median trên 4 lần chạy

Cho bốn paired runs:

| Run | A (ms) | B (ms) |
| --- | ---: | ---: |
| 1 | 900 | 700 |
| 2 | 1.000 | 850 |
| 3 | 1.100 | 900 |
| 4 | 1.200 | 950 |

Tính `median(A)`, `median(B)`, chênh lệch hai medians và phần trăm giảm median. Với n=4, mẫu quá ít cho những kết luận gì?

### Bài tập 4 — Paired median khác difference of medians

Sử dụng cặp dữ liệu 10 blocks ở mục 15:

~~~text
A: 1000,1050,950,1100,1000,1250,1020,1180,930,1200
B: 850,900,840,930,820,1060,880,920,830,980
~~~

Tính **median của mười chênh lệch B_i − A_i** và **median(B) − median(A)**. Có được gọi hai số bằng nhau không?

### Bài tập 5 — Percentile nearest-rank

Với chính 10 samples ở mục 15, dùng `rank = ceil(0.9 × n)` để tìm p90 A/B và phần trăm giảm p90. Nếu công cụ iOS dùng nội suy khác, có thể so p90 trực tiếp không?

### Bài tập 6 — Latency reduction và speedup

Một hàm decode giảm từ **800 ms xuống 600 ms** cho cùng input. Tính % giảm latency và speedup ratio. Một thành viên viết “tăng tốc 25% (1,25×)”; nhận định đó đúng hay sai?

### Bài tập 7 — Refresh rate và frame budget

Một thiết bị chạy **60 Hz**, thiết bị khác **120 Hz**; mỗi frame cùng mất **14 ms** trong một đoạn scroll. Tính refresh interval lý tưởng của mỗi máy và giải thích vì sao không nên nói “14 ms là mượt trên mọi máy” chỉ từ phép so này.

### Bài tập 8 — Cache gây bias

A được đo ngay sau xóa image disk cache, B sau khi cuộn ba lần để cache đầy. A p90 open-detail = 1.400 ms, B = 650 ms. Viết phép đo lại tách cold/warm cache và tiêu chí output tương đương; có được quy toàn bộ giảm cho patch không?

### Bài tập 9 — Thermal order bias

Thiết bị nóng dần trong 40 phút. Nhóm chạy 10 vòng A trước, rồi 10 vòng B. B chậm hơn 12%. Lập một lịch counterbalanced có ít nhất 2 sessions, nêu điều kiện thermal/cooldown và cách phát hiện drift.

### Bài tập 10 — Android startup measurement

Ứng dụng Android báo TTID=400 ms và TTFD=1.600 ms, vì danh sách 1.000 rows tải sau frame đầu. Một developer đổi `reportFullyDrawn` để gọi sau 500 ms mà không làm dữ liệu tải nhanh hơn. Metric nào có thể “đẹp” lên và tại sao đây không phải optimization hợp lệ? Viết một cách kiểm bằng Macrobenchmark và content-ready guardrail.

### Bài tập 11 — XCTMemoryMetric không phải peak

Trong XCTest, B tăng `XCTMemoryMetric(application: app)` thêm 8 MiB sau một đoạn thao tác. Một người kết luận “peak RAM của B tăng chính xác 8 MiB”. Giải thích điểm sai và nêu công cụ/kịch bản cần dùng để đo **peak/retained memory** khi mở ảnh 50 lần.

### Bài tập 12 — Memory guardrail sát ngưỡng

Trong cùng fixture, peak memory A=210 MiB, B=230 MiB. Budget cho B là tăng không quá **10%**. Tính % tăng; liệu có thể tuyên bố chắc chắn PASS chỉ từ một run? Cần test tiếp thế nào trên máy memory thấp?

### Bài tập 13 — Năng lượng trên cùng workload

Giả định công cụ đo có độ tin cậy phù hợp: A tốn **120 mWh** cho **100 uploads hoàn tất**; B tốn **105 mWh** cho **100 uploads hoàn tất** trong cùng môi trường. Tính % giảm tổng năng lượng và mWh/upload cho A/B. Tại sao chưa đủ để nói “mọi điện thoại tiết kiệm 12,5% pin”?

### Bài tập 14 — Báo thành công trước durable commit

A đợi Room transaction ghi phiếu+outbox xong sau 220 ms. B báo “Đã lưu” sau 20 ms ngay khi launch coroutine, DB vẫn đang ghi. B gọi đây là latency cải thiện 90,91%. Xác định điểm sai, mô tả mốc đo đúng và viết một test dùng fake commit gate.

### Bài tập 15 — Sync nhanh bằng cách bỏ việc

Server fixture có đúng **200 pending operations**. A reconcile đủ 200 sau 90 s. B reconcile 180 sau 50 s và bỏ qua 20 conflicts. Có được coi B nhanh hơn 44,44% theo cùng scenario không? Xác định outcome đúng và metrics cần báo.

### Bài tập 16 — Rollout rate và denominator

Trong một ngày với cùng định nghĩa “daily active device-users”:

~~~text
Build B (new): 500 device-users, 15 có slow session.
Build A (old): 9500 device-users, 190 có slow session.
~~~

Tính tỉ lệ slow-session theo users của từng build. Có được nói B tốt hơn vì 15 nhỏ hơn 190 không? Nêu hai confounders có thể vẫn còn.

### Bài tập 17 — Crash bị bỏ khỏi mẫu

A có 10/10 operations thành công, median completion latency 1.000 ms. B có 7/10 thành công, median của 7 thành công 650 ms; 3 lần crash ngay khi decode. Một dashboard chỉ báo “B nhanh hơn 35%”. Hãy đánh giá decision và sửa bảng metric tối thiểu.

### Bài tập 18 — Cross-platform đo sai endpoint

Android bản A/B đo `StartupTimingMetric` cho TTID; iOS bản A/B đo `XCTApplicationLaunchMetric(waitUntilResponsive: true)`. Người quản lý so Android TTID 450 ms với iOS 650 ms và kết luận Android nhanh hơn 200 ms. Hãy nêu lý do phép so sai và kế hoạch báo hiệu năng hai nền tảng đúng.

### Bài tập 19 — Bootstrap nhưng các frames tương quan

Nhóm có 10 lần scroll, mỗi lần 100 frames. Họ bootstrap 1.000 frames như độc lập để tạo 95% CI cực hẹp. Vì sao sai về đơn vị quan sát? Đề xuất cách resampling và nguồn dữ liệu bổ sung để mở rộng kết luận.

### Bài tập 20 — Thiết kế một benchmark plan hoàn chỉnh

Hãy lập **tối thiểu 12 ca Given–When–Then** cho:

- Cold startup và TTID/TTFD.
- Open-detail, UI readiness.
- Frame timing khi cuộn list.
- Cache cold/warm, image decode.
- Database query và local commit.
- Offline/reconnect sync và idempotency.
- Memory/CPU/energy/network bytes.
- Android Macrobenchmark vs Microbenchmark.
- iOS XCTest/Instruments.
- Thermal/refresh/compile order.
- Paired statistics/percentiles.
- Functional/privacy/accessibility guardrails và rollout.

Mỗi ca phải nêu **scenario version, build A/B, data, môi trường, số runs/warmup, start/end, expected metric, control condition, evidence và result state**. Không điền PASS khi chưa chạy.

## 28. Gợi ý đáp án và tiêu chí tự kiểm

<details>
<summary>Mở đáp án 20 bài tập độc lập</summary>

**Bài 1 — Scenario.** Ví dụ:

~~~text
S03_OpenInspection_v1
Given:
  U7 logged in; DB v3 seed 1000 rows/200 pending.
  INSP-0204 pressure=120 kPa, thumbnail checksum X.
  Network offline; same cache state; list at top.
When:
  Tap INSP-0204.
Start:
  User tap accepted by app.
End:
  Title, pressure, status and preview visible and interactive.
Metrics:
  open_detail_ms median/p90, memory peak, error rate.
Warmup / iterations:
  Defined separately (e.g. 3 warmups + 10 measured).
Guardrails:
  Same data, no crash, no permission skip or stale data.
Environment:
  Same physical device/OS/build profile/cache/network/thermal.
~~~

Spinner chỉ chứng minh UI đã bắt đầu Loading, không chứng minh dữ liệu đã sẵn sàng. Nếu dừng ở spinner, cải thiện có thể chỉ là render spinner nhanh hơn.

**Bài 2 — B thiếu 200 rows.** Phép tính lý thuyết từ 950 xuống 680 ms là `270/950≈28,42%` nhưng **không được coi tối ưu hợp lệ** vì B không hoàn thành cùng việc. Assert ID set=1.000, pending=200, SQL/DAO filter và account scope. Fix query rồi đo lại với fixture giống A. Không xóa các pending drafts để “chạy nhanh”.

**Bài 3 — Bốn mẫu.** `median(A)=(1000+1100)/2=1050 ms`; `median(B)=(850+900)/2=875 ms`. Difference = `875−1050=−175 ms`; reduction = `175/1050≈16,67%`. n=4 quá ít để ước lượng tail hay kết luận rộng về thiết bị khác; kiểm thêm runs, variance, thermal và output equivalence. Median paired difference ở bảng này là `−200 ms`, minh họa khác difference of medians.

**Bài 4 — Không bằng nhau.** Các chênh lệch B−A là `−150, −150, −110, −170, −180, −190, −140, −260, −100, −220 ms`. Sau sort, median = `(−170−150)/2=−160 ms`. Difference of medians = `890−1035=−145 ms`. Hai phép thống kê khác nhau; phải ghi đúng tên.

**Bài 5 — p90.** Với n=10, `ceil(0.9×10)=9`. Sorted A phần tử 9 = 1.200 ms, B phần tử 9 = 980 ms. Reduction = `220/1200×100≈18,33%`. Nếu iOS tool dùng nội suy hoặc endpoint khác, phải tính lại từ cùng raw samples/cùng công thức trước khi so.

**Bài 6 — % và speedup.** Reduction latency = `(800−600)/800×100=25%`. Speedup ratio = `800/600≈1,333×`. Phát biểu “1,25×” là sai; 1,25× tương ứng 800→640 ms nếu mức work tương đương.

**Bài 7 — Refresh budget.** Một refresh interval lý tưởng: 60 Hz ≈ **16,67 ms**, 120 Hz ≈ **8,33 ms**. Frame 14 ms nhỏ hơn chu kỳ 60 Hz nhưng lớn hơn chu kỳ 120 Hz; deadline/scheduling của metric cụ thể vẫn cần xem. Không suy trực tiếp phân loại jank của mọi tool chỉ từ số 14 ms.

**Bài 8 — Cache confounder.** Đo A-cold vs B-cold trên fixture identical; A-warm vs B-warm trong protocol warmup giống nhau. Ghi disk/memory cache state, app process, thumbnails, backend. Chỉ khi B nhanh hơn trong nhóm **cùng trạng thái** mới hỗ trợ patch effect. Số 1400→650 ms ban đầu chưa đủ.

**Bài 9 — Thermal.** Thiết kế, ví dụ Session 1 `ABBA`, Session 2 `BAAB`, cùng device/OS/data và nghỉ đến ngưỡng thermal cho phép trước mỗi block. Ghi battery/thermal, start time, CPU frequency indicators khi hợp lệ; plot latency theo thứ tự run để phát hiện drift. Không khẳng định B regression 12% khi B luôn ở giai đoạn máy nóng.

**Bài 10 — Marker sai.** TTID vẫn 400 ms nhưng app **có thể báo TTFD ≈500 ms** thay vì thời gian ready thật 1.600 ms vì gọi fully drawn quá sớm. Đây là gian lận endpoint, không rút ngắn user wait. Dùng Macrobenchmark StartupTimingMetric và kiểm `ReportDrawnWhen`/`reportFullyDrawn` chỉ khi 1.000 rows/preview cần thiết đã ready; assert UI content và timeline.

**Bài 11 — XCTMemoryMetric.** Metric Apple mô tả **chênh lệch physical memory trước và sau measured block**; tăng 8 MiB không đồng nghĩa đỉnh tăng đúng 8 MiB. Đo bằng Instruments Allocations/Memory/Leaks hoặc instrumentation chuyên dụng qua 50 vòng open/close, giữ same device/OS/build/data, ghi peak và retained memory sau cleanup. Xem có retained objects/leaks và ảnh bitmap cache được giữ cố ý hay không.

**Bài 12 — Memory guardrail.** `(230−210)/210×100≈9,52%`; giá trị trung tâm của fixture dưới +10% nhưng **một peak đo một lần sát ngưỡng không đủ PASS chắc chắn**. Đo lặp trên Device A và low-memory Device B, nhiều lần mở list, ghi p95/peak distribution, GC, OOM/low-memory kills và cache eviction. Nếu có OOM thì hard blocker dù average dưới threshold.

**Bài 13 — Energy.** Reduction `(120−105)/120×100=12,5%`; A = `120/100=1,20 mWh/upload`, B = `105/100=1,05 mWh/upload`. Chỉ áp cho **công cụ, device, 100 operations, cùng network/thermal/brightness** đã định; không chuyển thẳng thành “mọi máy tiết kiệm 12,5% pin” vì pin capacity, OS, radio và workload khác nhau.

**Bài 14 — Save reported early.** `(220−20)/220×100≈90,91%` chỉ là *mức giảm của thời gian báo UI* khi thay điểm dừng, không phải giảm durable save latency. Mốc đúng là **DB + outbox commit** và trạng thái SavedLocal được phát sau commit. Fake `CompletableDeferred<Unit>` giữ save suspended; assert đang Saving trước `complete(Unit)` và chỉ trở SavedLocal sau commit. Integration test Room/Core Data bảo đảm durability/restart.

**Bài 15 — Sync bỏ 20 phiếu.** `(90−50)/90≈44,44%` tính được nhưng **không là phép so hợp lệ** vì B chỉ reconciled 180/200 và bỏ conflicts. Outcome phải là 200 terminal states được xử lý đúng (synced/explicit conflict), không được âm thầm bỏ. Báo completed count, conflict count, total time-to-reconciliation, duplicate writes, retries; sau khi fix B xử lý đúng workload rồi đo lại.

**Bài 16 — Slow-session rate.** B = `15/500=3,00%`; A = `190/9500=2,00%`. B có rate cao hơn **1 điểm phần trăm**, gấp **1,5 lần** A trong sample; raw 15 nhỏ hơn 190 không cho biết tốt hơn. Các confounders: device/OS mix, time-of-day/network, feature flags, differing reporting coverage, small canary sample. Cần matched cohorts và khoảng thời gian dài hơn.

**Bài 17 — Survivorship bias.** B có `7/10=70%` completion, `3/10=30%` crash, so A `10/10=100%`. So median successful latency 650 vs 1000 chỉ là metric phụ; B **FAIL hard guardrail**, không được ship. Báo total attempts, success/failure counts, crash types, latency distribution của successful runs và time-to-complete (kể cả timeouts/unknown). Sửa crash rồi đo lại.

**Bài 18 — Khác endpoint/nền tảng.** TTID Android là mốc frame đầu; `XCTApplicationLaunchMetric(waitUntilResponsive:true)` chờ main responsive theo XCTest, không cùng endpoint và hardware/tool khác. Báo A→B cải thiện **riêng Android**, **riêng iOS** với workload và các điều kiện tương đương trên từng platform. Nếu cần user-level cross-platform outcome, định nghĩa một readiness marker cùng nghĩa (list usable) nhưng vẫn ghi khác biệt tool/hardware.

**Bài 19 — Pseudoreplication.** 100 frames trong một scroll tương quan do cùng thermal, scheduler, UI state. 10 scroll là 10 runs chứ không phải 1.000 quan sát device độc lập. Bootstrap **cả scroll run/block** và tính frame p90 trên các run được lấy mẫu lại; cần nhiều sessions/days/devices để kết luận rộng, cân nhắc hierarchical uncertainty. Không tạo CI cực hẹp giả bằng resample từng frame.

**Bài 20 — Kế hoạch đủ tầng.** Có thể thiết kế 14 cases: (1) Android COLD TTID, (2) Android TTFD, (3) iOS launch, (4) open-detail content-ready, (5) scroll p90 frames, (6) cold thumbnail cache, (7) warm thumbnail cache, (8) DB query, (9) durable local save, (10) sync 200 outbox operations, (11) memory peak/retained, (12) energy per completed operation, (13) network bytes/quality, (14) low-memory device + staged cohort. Mỗi case ghi **A/B builds, fixture hash, cache/compiler/OS/thermal, warmups, runs, metric/endpoint, functional guardrails, raw evidence và status**. Kế hoạch chưa chạy phải ghi NOT_RUN; không thay manual/device/production evidence bằng một unit benchmark.

</details>

## 29. Nguồn tài liệu chính thức và lưu ý khi áp dụng

Các URL dưới đây là **điểm tham khảo ưu tiên** cho API và phương pháp đo; các framework, metrics và giao diện công cụ có thể thay đổi theo AndroidX, Android Studio, Xcode và OS. Mã nguồn trong bài là **ví dụ đào tạo**, không phải chương trình đã build, chạy hoặc chứng minh performance thực.

### 29.1. Android Developers

1. **Write a Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
2. **Macrobenchmark metrics:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics
3. **Write a Microbenchmark:** https://developer.android.com/topic/performance/benchmarking/microbenchmark-overview
4. **App startup time — TTID/TTFD:** https://developer.android.com/topic/performance/issues/launch-time
5. **Slow rendering and frames:** https://developer.android.com/topic/performance/issues/render
6. **Android app quality/performance:** https://developer.android.com/topic/performance
7. **Android vitals:** https://developer.android.com/topic/performance/vitals
8. **AndroidX Benchmark library reference:** https://developer.android.com/reference/androidx/benchmark/macro/package-summary
9. **Perfetto tracing documentation:** https://perfetto.dev/docs/

Khi viết `MacrobenchmarkRule.measureRepeated`, so API của **chính phiên bản AndroidX** đang dùng: điều kiện target app, compilation mode, startup mode, UI Automator/Compose selectors và metrics có thể thay. AndroidX benchmark warnings về emulator, battery, debuggable/compilation cần được xử lý chứ không che.

### 29.2. Apple Developer Documentation

1. **XCTest Performance Tests:** https://developer.apple.com/documentation/xctest/performance-tests
2. **XCTApplicationLaunchMetric:** https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric
3. **XCTClockMetric:** https://developer.apple.com/documentation/xctest/xctclockmetric
4. **XCTMemoryMetric:** https://developer.apple.com/documentation/xctest/xctmemorymetric
5. **XCTMetric:** https://developer.apple.com/documentation/xctest/xctmetric
6. **Instruments:** https://developer.apple.com/documentation/xcode/instruments
7. **MetricKit:** https://developer.apple.com/documentation/metrickit
8. **OSSignposter:** https://developer.apple.com/documentation/os/ossignposter

Đặc biệt cần phân biệt **`XCTApplicationLaunchMetric()`** và initializer có `waitUntilResponsive` khi SDK hỗ trợ; mục tiêu “main responsive” không đương nhiên giống Android TTID/TTFD hoặc một content-ready marker của Field Inspection.

### 29.3. Những điểm phải kiểm theo phiên bản

| Thành phần | Điều cần xác nhận |
| --- | --- |
| AndroidX Benchmark | `MacrobenchmarkRule`, `FrameTimingMetric`, Startup/CompilationMode |
| Android app | `reportFullyDrawn`, Compose `ReportDrawnWhen`/`ReportDrawnAfter` |
| ART/compiler | JIT/AOT/Baseline Profile và cách benchmark set compilation |
| Android UI Automator | Device gesture/selectors, testTag as resource ID |
| Android Perfetto | Frame timeline, tracing overhead, sampled events |
| Xcode XCTest | Launch/CPU/memory/hitch metrics, XCTest baseline support |
| Xcode Instruments | Template names và metric definitions |
| Apple MetricKit | API availability, diagnostic delivery, deprecations |
| WorkManager/BGTask | Scheduling constraints, test harness vs system behavior |
| App architecture | Scenario data/caching/session/permissions/feature flags |

### 29.4. Báo cáo nên có phương pháp, không chỉ tài liệu

Một tài liệu chính thức cho biết cách gọi `FrameTimingMetric`; nó **không chứng minh** benchmark của riêng app đã có dataset chuẩn hoặc patch cải thiện thực tế. Bằng chứng thực phải là **run output/trace/fixture/build ID/functional assertions**, có thể tái tạo, lưu theo chính sách privacy và được kiểm ở đúng tier.

## 30. Tổng kết

**Một thay đổi không thể được gọi là tối ưu chỉ vì một phép đo sau code nhanh hơn một phép đo trước code.** Muốn kết luận có giá trị, cần so **cùng nhiệm vụ, cùng trạng thái dữ liệu/cache, cùng cấu hình thiết bị/OS/compiler/mạng/thermal và cùng điểm bắt đầu–kết thúc**. Kịch bản và guardrails phải được định nghĩa trước khi biết kết quả.

Trên **Android**, Macrobenchmark đo startup/scroll ở mức app, Microbenchmark đo phần việc nhỏ, còn Perfetto/Profiler hỗ trợ tìm bottleneck. Phân biệt **COLD/WARM/HOT**, **TTID với TTFD**, compilation/Baseline Profile và refresh-rate-specific frame metrics. Trên **iOS**, XCTest performance metrics và Instruments/signposts phục vụ đo/trace, MetricKit bổ sung quan sát khi phát hành; không ghép những số đo khác định nghĩa của Android/iOS thành một bảng xếp hạng đơn giản.

Với dữ liệu synthetic của bài, median latency giảm từ **1.035 ms xuống 890 ms** (khoảng **14,01%**) nhưng median paired difference là **−160 ms**, không phải −145 ms; p90 nearest-rank giảm từ **1.200 xuống 980 ms** (khoảng **18,33%**). Những số này minh họa cách tính, **không phải kết quả performance đã chạy thật**. Phân tích đầy đủ còn cần raw runs, variance/uncertainty, tail latency, invalid/failure count và thiết bị khác.

Quan trọng nhất, **performance chỉ có ý nghĩa khi ứng dụng vẫn đúng**: 1.000 phiếu vẫn đủ, 200 pending không biến mất, local save chỉ báo hoàn tất sau durable commit, đồng bộ không tạo bản ghi trùng, dữ liệu U7 không lộ sang U8, ảnh và accessibility vẫn phục vụ nhu cầu sản phẩm. Nếu một patch làm thiếu dữ liệu, crash, tăng OOM hoặc sai trạng thái, không được đánh đổi những lỗi đó bằng một biểu đồ latency đẹp hơn.

Quy trình nên trở thành thói quen kỹ thuật: **định nghĩa kịch bản → baseline có kiểm soát → thay đổi có giả thuyết → đo lại nhiều lần → so phân phối và guardrails → xác minh trên thiết bị thật → theo dõi rollout**. Một báo cáo tốt phải trình bày cả những gì đã chứng minh lẫn các phép kiểm **NOT_RUN/BLOCKED**, để nhóm Android/iOS có thể tự tin lựa chọn tối ưu nào đáng giữ và tối ưu nào cần sửa hoặc hoàn tác.
