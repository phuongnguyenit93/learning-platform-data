# Đo startup, cuộn, bộ nhớ và kích thước trên thiết bị đại diện

## Mục tiêu học tập

Trong chương **Giải pháp đa nền tảng** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, lựa chọn giữa native Android/iOS, Flutter, React Native, Kotlin Multiplatform hay một kiến trúc kết hợp phải dựa trên yêu cầu sản phẩm và bằng chứng chạy trên thiết bị. Một demo mở nhanh trên máy flagship không chứng minh app tốt trên điện thoại tầm thấp; một bản debug cuộn giật không chứng minh release build sẽ chậm; một file APK/IPA lớn không cho biết chính xác người dùng tải về bao nhiêu sau khi cửa hàng phân phối theo thiết bị.

Bài này hướng dẫn **đo startup, cuộn, bộ nhớ và kích thước trên thiết bị đại diện** theo quy trình có thể lặp lại và so sánh công bằng. Sau khi học, bạn có thể:

1. Phân biệt cold/warm/hot startup, thời điểm hiện frame đầu tiên, thời điểm giao diện thực sự sẵn sàng và thời điểm tác vụ nền hoàn tất.
2. Đo frame duration, missed deadline, jank, dropped frames và phân vị P50/P90/P95/P99 khi cuộn/animation.
3. Phân biệt memory footprint, RSS/PSS, heap, native allocations, peak memory, retained memory và xu hướng rò rỉ theo vòng lặp.
4. Phân biệt file build, archive, APK/AAB/IPA, download size, installed size, asset delivery và dung lượng cache/tài liệu phát sinh.
5. Thiết kế ma trận thiết bị Android/iOS đại diện theo phân khúc, RAM, refresh rate, OS và điều kiện mạng.
6. So sánh native, Flutter, React Native và Kotlin Multiplatform bằng cùng luồng nghiệp vụ, dataset, cấu hình build và điều kiện đo.
7. Dùng Android Macrobenchmark, Perfetto, Android Studio Profiler, XCTest metrics, Instruments, Flutter DevTools và công cụ profiling React Native.
8. Xác định nút thắt ở startup initialization, render pipeline, bridge/runtime, database, image decoding, memory cache và native plugins.
9. Xây dựng baseline, ngưỡng regression, báo cáo và benchmark trong CI mà không đánh đồng số đo debug/profile/release.
10. Đưa ra quyết định kiến trúc dựa trên trải nghiệm người dùng, mức sử dụng tài nguyên, chi phí vận hành và rủi ro của thiết bị đại diện.

**Phạm vi:** Bài tập trung vào đo hiệu năng app mobile đa nền tảng trên thiết bị thật/thiết bị kiểm thử đại diện. Ví dụ dùng ứng dụng **Field Inspection** có danh sách phiếu, ảnh, tìm kiếm, biểu đồ và đồng bộ offline. Tên thiết bị, build, số đo và bảng benchmark được đánh dấu **dữ liệu synthetic** để học cách phân tích, không phải kết quả benchmark một framework ngoài thị trường. `SPECIAL_NOTE` của nhiệm vụ rỗng. Không có một ngưỡng millisecond, MB hay frame rate phù hợp mọi ứng dụng; nhóm phát triển phải xác định SLO/budget theo thiết bị và trải nghiệm thực tế.

## 1. Vì sao phải đo trên thiết bị đại diện?

### 1.1. Performance là trải nghiệm có thể quan sát

Người dùng cảm nhận app qua các thao tác: chạm icon và chờ mở, chuyển tab, cuộn danh sách, mở ảnh, tìm kiếm, nhập form, chuyển offline/online và quay lại app sau khi hệ điều hành thu hồi process. “App chạy được” chưa cho biết các thao tác này có phản hồi đúng lúc hay có gây nóng máy, hao pin, crash vì thiếu RAM.

### 1.2. Một máy flagship không đại diện toàn bộ người dùng

Máy cao cấp có CPU/GPU mạnh, bộ nhớ rộng, storage nhanh và hệ thống làm mát tốt. Điện thoại tầm thấp có thể dùng SoC chậm hơn, ít RAM, storage chậm, refresh rate khác, OS cũ và nhiều ứng dụng cạnh tranh tài nguyên. Cùng một danh sách 1.000 ảnh có thể mượt trên flagship nhưng tạo memory pressure/OOM trên máy 3–4 GB RAM.

### 1.3. Một thiết bị đại diện không nhất thiết là thiết bị bán chạy nhất

Chọn thiết bị dựa trên **rủi ro cần kiểm**:

- Android low-end: RAM ít, CPU yếu, GPU/băng thông bộ nhớ hạn chế.
- Android mid-range: cấu hình phổ biến, dùng để đo baseline chính.
- Android high-refresh: 90/120 Hz, kiểm deadline frame ngắn hơn 60 Hz.
- iPhone đời cũ còn được hỗ trợ: phát hiện regressions CPU/RAM.
- iPhone đời hiện hành: xác minh trải nghiệm chính và API mới.
- iPad/tablet nếu app hỗ trợ: layout rộng, split view, đa cửa sổ.

Không cần kiểm mọi model; cần một ma trận nhỏ nhưng có lý do và có đại diện cho từng nhóm rủi ro.

### 1.4. Không chọn kiến trúc chỉ bằng cảm giác

Native, Flutter, React Native, Kotlin Multiplatform (KMP) có cách tổ chức runtime, UI, bridge và build artifact khác nhau. Hiệu năng cuối cùng còn phụ thuộc code, thư viện, cách tải ảnh, network, database, cấu hình compiler, OS và phần cứng. Không thể kết luận “framework X luôn nhanh hơn framework Y” từ một video demo hoặc một bài benchmark không cùng điều kiện.

### 1.5. Bốn nhóm chỉ số chính

| Nhóm | Câu hỏi | Chỉ số thường dùng |
| --- | --- | --- |
| Startup | Từ lúc chạm icon tới lúc dùng được mất bao lâu? | cold/warm/hot launch, TTID, TTFD, time-to-interactive |
| Cuộn/render | Giao diện có theo kịp thao tác không? | frame duration, frame overrun, hitch/jank, P95/P99 |
| Bộ nhớ | App chiếm RAM bao nhiêu và có giữ bộ nhớ sau khi rời màn? | PSS/RSS/physical footprint, heap, native allocation, peak |
| Kích thước | User phải tải/cài và app chiếm storage bao nhiêu? | download size, installed size, app bundle, asset/cache footprint |

Các nhóm có liên hệ nhưng không thay thế nhau. App package nhỏ vẫn có thể dùng RAM lớn; startup nhanh không chứng minh scroll mượt; heap nhỏ không đồng nghĩa tổng process footprint nhỏ.

### 1.6. Kết quả benchmark phải trả lời câu hỏi cụ thể

Ví dụ:

- Bản Flutter có làm cold startup chậm hơn baseline native trên Android low-end không?
- Bản React Native có tăng P95 frame duration khi cuộn 1.000 hàng có thumbnail không?
- Shared UI hay shared business logic tác động thế nào tới memory footprint trên iPhone đời cũ?
- Một SDK camera thêm bao nhiêu MB vào download/install size?
- Sau 20 lần mở/đóng màn chi tiết, memory có trở lại gần baseline không?

Không bắt đầu bằng câu hỏi mơ hồ “framework nào nhanh nhất?”.

## 2. Bối cảnh benchmark: Field Inspection

### 2.1. Luồng người dùng

Field Inspection cho kỹ thuật viên xem danh sách phiếu, tìm kiếm theo mã, mở chi tiết, xem ảnh, cập nhật áp suất/nhiệt độ, lưu offline và đồng bộ sau khi có mạng. App có các triển khai thử nghiệm:

| Nhánh | Cách triển khai | Mục tiêu so sánh |
| --- | --- | --- |
| Native Android | Kotlin + Jetpack Compose hoặc Views | Baseline Android |
| Native iOS | Swift + SwiftUI hoặc UIKit | Baseline iOS |
| Flutter | Dart + Flutter UI/runtime | Shared UI trên hai OS |
| React Native | TypeScript/React Native + native modules | Shared JS UI và native integration |
| Kotlin Multiplatform | Shared Kotlin domain/data; native UI hoặc Compose Multiplatform | Mức chia sẻ logic/UI |

Không phải dự án nào cũng cần xây đủ năm phiên bản. Bảng này xác định những phương án có thể được đưa vào một nghiên cứu so sánh nếu đội đã có lý do kỹ thuật/kinh doanh.

### 2.2. Dataset cố định

Một benchmark scroll phải dùng cùng nội dung và độ phức tạp:

| Thành phần | Fixture synthetic |
| --- | --- |
| Danh sách | 1.000 phiếu |
| Dữ liệu mỗi hàng | Mã, ngày, trạng thái, 2–4 trường đo |
| Thumbnail | 1 ảnh/phiếu, cùng kích thước logic |
| Ảnh chi tiết | 8 ảnh độ phân giải đã cố định |
| Search | Tìm theo mã, tên site và trạng thái |
| Database | Cùng số record, index và cache state |
| Network | Fixture local/server ổn định hoặc tắt theo scenario |
| Scroll journey | Cùng start/end index, tốc độ và thời gian |

Không dùng ảnh khác độ phân giải, một app preload 100 hàng còn app kia tải 1.000 hàng, hoặc một nhánh đọc cache còn nhánh kia gọi API thật rồi gọi đó là so sánh framework.

### 2.3. Các hành trình cần đo

1. **Launch:** app đã cài, process không còn, mở vào dashboard và chờ trạng thái usable.
2. **Warm resume:** app ở background, process còn sống, quay lại dashboard.
3. **Hot activity/screen resume:** activity/view đã tồn tại và quay lại foreground.
4. **Long scroll:** cuộn danh sách 1.000 phiếu qua nhiều viewport, có ảnh và text.
5. **Search:** nhập query, debounce, lọc local result và hiển thị.
6. **Detail:** mở/đóng chi tiết, decode ảnh, render biểu đồ.
7. **Memory soak:** lặp mở/đóng detail 20–30 lần và quan sát memory.
8. **Offline sync:** lưu draft, queue operations, reconnect và reconcile.
9. **Install/size:** cài artifact release cho đúng device variant và đo download/install/footprint.

### 2.4. Baseline và treatment

Một so sánh có thể dùng native implementation làm baseline và cross-platform implementation làm treatment. Tuy nhiên cần giữ **feature parity** và cùng chất lượng thiết kế. Nếu bản native có image caching, prefetch và pagination còn bản cross-platform không có, kết quả phản ánh implementation gap chứ không chỉ framework overhead.

### 2.5. Quy định trước khi chạy

Ghi rõ hypothesis, device/build/OS, benchmark journey, cold/warm state, cache policy, data fixture, network, run count, metric definitions và regression rule. Không đổi các điều kiện này giữa hai lần chạy rồi so median như cùng một thí nghiệm.

## 3. Ma trận thiết bị đại diện

### 3.1. Phân nhóm theo khả năng

| Nhóm | Đặc điểm cần đại diện | Rủi ro chính |
| --- | --- | --- |
| Android low-end | RAM thấp, CPU/GPU hạn chế, storage chậm | OOM, jank, startup |
| Android mid-range | SoC phổ biến, refresh 60/90 Hz | Baseline thực tế |
| Android high-refresh | 90/120 Hz, màn lớn | Frame deadline ngắn |
| iPhone older-supported | Thiết bị đời cũ còn trong support matrix | Regression theo CPU/RAM |
| iPhone current | OS/hardware hiện hành | Release behavior |
| iPad/tablet | Màn lớn, split view/multiwindow | Memory, layout, rendering |

### 3.2. Ghi metadata thiết bị

Mỗi kết quả cần có:

- Model/SoC, RAM vật lý nếu biết, GPU và storage class.
- OS version/build, API level hoặc iOS version.
- Display refresh rate thực tế và resolution.
- App binary version, commit/build number, compiler/SDK/framework versions.
- Build mode (release/profile), ABI/architecture và optimization flags.
- Battery/thermal state, power mode, free storage và network state.
- Locale, account/test fixture và cache state nếu chúng tác động journey.

Không ghi số serial, advertising ID, tài khoản cá nhân hoặc dữ liệu định danh không cần thiết trong benchmark report.

### 3.3. Ma trận tối thiểu

Một dự án có thể bắt đầu với:

| ID | Platform | Tier | Mục đích |
| --- | --- | --- | --- |
| AND-L | Android | Low-end | Worst supported memory/CPU |
| AND-M | Android | Mid-range | Primary Android baseline |
| AND-HR | Android | High-refresh | 90/120 Hz scrolling |
| IOS-O | iOS | Older supported | Regression guard |
| IOS-C | iOS | Current | Main iOS experience |
| IPAD-M | iPadOS | Tablet | Wide UI/memory path |

Đây là **ma trận vai trò**, không phải chỉ định một model cụ thể. Chọn model dựa telemetry được thu hợp pháp, thị trường mục tiêu và OS support policy.

### 3.4. Thiết bị thật và simulator/emulator

Emulator/simulator hữu ích cho deterministic UI tests, logic và một số regression. Nhưng CPU scheduling, GPU, memory pressure, storage, radio, thermal behavior và frame pacing không giống hoàn toàn thiết bị thật. Quyết định performance ship phải có dữ liệu từ **physical devices đại diện**, nhất là low-end Android và thiết bị cũ.

### 3.5. Giữ môi trường ổn định

- Dùng cùng thiết bị, cùng OS build và cùng power mode khi so A/B.
- Sạc/battery level tương đương; để thiết bị nguội trước run nếu vừa benchmark nặng.
- Đóng tác vụ không liên quan, nhưng không tắt những dịch vụ hệ thống mà user thật luôn có.
- Giữ brightness, refresh rate và animation scale cố định theo protocol.
- Chờ indexing, install optimization và first-run setup hoàn tất theo kịch bản.
- Không chạy hai benchmark nặng song song trên cùng thiết bị.
- Ghi network latency/packet loss hoặc dùng deterministic local fixture.

### 3.6. Thermal throttling

CPU/GPU có thể giảm xung khi máy nóng; các lần chạy sau có thể chậm dù code giống hệt. Theo dõi thermal state, không chạy 30 vòng liên tục rồi gộp số không ghi trạng thái nhiệt. Nếu benchmark cần sustained performance, hãy thiết kế riêng bài soak và báo cả warm-up/steady-state.

### 3.7. Refresh rate

60 Hz có chu kỳ danh nghĩa khoảng 16,67 ms/frame; 90 Hz khoảng 11,11 ms; 120 Hz khoảng 8,33 ms. Đây là **ngân sách thời gian danh nghĩa**; pipeline display/OS, variable refresh rate và composition làm deadline thực tế phức tạp hơn. Không kết luận frame 12 ms “đạt” trên mọi thiết bị chỉ vì dưới 16,67 ms.

### 3.8. Thiết bị đại diện theo dữ liệu sử dụng

Khi app đã phát hành, xem phân bố OS/device tiers từ telemetry có privacy safeguards. Chọn test matrix bao phủ các nhóm có lượng dùng đáng kể **và** các nhóm rủi ro cao, không chỉ chọn máy dễ mượn trong văn phòng.

### 3.9. Ma trận không cần phình vô hạn

Nếu hàng chục model có cùng SoC/RAM/OS class, có thể phân cụm và chọn đại diện. Bổ sung thiết bị khi có bằng chứng về GPU/vendor driver, memory class, màn hình refresh, chipset hoặc OS-specific regressions.

### 3.10. Định danh thiết bị trong report

Dùng ID lab như `AND-L-01` hoặc `IOS-O-02` và lưu model/OS metadata trong kho benchmark có quyền. Trong tài liệu công khai hoặc dashboard chia sẻ rộng, không cần serial/UDID.

## 4. Startup: đo đúng mốc, không chỉ bấm icon rồi bấm giờ

### 4.1. Ba kiểu launch thường gặp

| Kiểu | Trạng thái | Điều cần đo |
| --- | --- | --- |
| Cold start | Process app không còn; hệ điều hành phải tạo process | Chi phí khởi tạo/runtime/DI/database/first screen |
| Warm start | Process còn nhưng Activity/UI entry cần được tạo lại hoặc khởi động lại | Chi phí dựng screen và khôi phục state |
| Hot start/resume | Process và phần lớn UI state còn; app quay lại foreground | Chi phí resume/refresh dữ liệu |

Thuật ngữ warm/hot có thể được công cụ/OS định nghĩa chi tiết khác nhau. Report phải ghi **cách chuẩn bị process/activity**, không chỉ nhãn.

### 4.2. First frame không phải app đã sẵn sàng

App có thể vẽ splash/dashboard rỗng rất nhanh nhưng dữ liệu chính chưa tải, nút vẫn disabled, navigation chưa sẵn sàng. Phân biệt:

- **Time to initial display (TTID):** thời gian từ launch request tới frame đầu tiên.
- **Time to full display (TTFD):** tới lúc app báo nội dung chính đã vẽ/đầy đủ theo cơ chế platform.
- **Time to interactive (TTI):** mốc user có thể hoàn thành thao tác đại diện; thường cần custom marker/test journey.

TTFD không luôn đồng nghĩa mọi API đã tải xong; app phải định nghĩa chính xác “fully drawn” trong use case.

### 4.3. Android StartupTimingMetric

Jetpack Macrobenchmark cung cấp `StartupTimingMetric`, trong đó Android docs mô tả `timeToInitialDisplayMs` và `timeToFullDisplayMs`. Kết quả có min/median/max; khi so benchmark lặp, median thường phản ánh lần chạy điển hình tốt hơn min đơn lẻ. Với Compose, báo `ReportDrawn`/`ReportDrawnWhen`/`ReportDrawnAfter` phù hợp để báo nội dung async đã vẽ xong, thay vì gọi thủ công cơ chế không phù hợp.

### 4.4. iOS XCTest launch metric

`XCTApplicationLaunchMetric` đo thời lượng launch tới khi app hiển thị frame đầu và hoàn thành extended launch tasks; initializer `waitUntilResponsive` có thể đợi tới khi app responsive. Chọn đúng ý nghĩa mốc và dùng cùng điều kiện trên các builds. Nếu cần TTI nghiệp vụ cụ thể, đánh dấu signpost/điểm hoàn thành luồng riêng.

### 4.5. Định nghĩa startup cho Field Inspection

Ví dụ một contract:

~~~text
Start: system receives launch intent / XCUIApplication launch starts.
Initial display: dashboard shell first frame visible.
Full display: dashboard has local cached rows and primary controls drawn.
Interactive: search field accepts input and first local result can be selected.
Network completion: server sync is separate; not part of interactive startup.
~~~

Không kéo network request không ổn định vào TTFD nếu app được thiết kế offline-first và user có thể thao tác với cache. Nếu sản phẩm yêu cầu login/remote authorization trước khi thao tác, hãy định nghĩa đó là một milestone riêng.

### 4.6. Cold install khác cold process

First install/first run có thể bao gồm OS installation, database creation/migration, permissions, SDK first-run setup và asset extraction. Cold process launch sau khi app đã được cài có process không tồn tại nhưng cache/install state vẫn còn. Đo và báo riêng:

1. Fresh install → first launch.
2. Installed app → force-stop/process-dead cold launch.
3. Process retained → warm activity/screen launch.
4. Background → foreground hot resume.

Không gọi tất cả là “cold start”.

### 4.7. Tác vụ startup nên phân loại

| Tác vụ | Có thể ảnh hưởng |
| --- | --- |
| Runtime/framework initialization | TTID/TTFD, CPU, memory |
| DI/service locator/registry | TTID, startup CPU |
| Database open/migration | TTFD, first interactive |
| Image/font/cache loading | Memory, first screen |
| SDK analytics/crash/network setup | Startup threads/IO |
| Auth/token restore | Navigation readiness |
| Remote config/API fetch | Network-dependent milestone |
| Background sync scheduling | Startup CPU/IO nếu làm đồng bộ |

Đừng trì hoãn công việc bắt buộc cho tới khi user bấm nút chỉ để làm TTID đẹp hơn. Phải đánh giá trải nghiệm hoàn chỉnh và correctness.

### 4.8. Skeleton UI và perceived performance

Skeleton/cached content có thể làm first useful frame xuất hiện sớm, nhưng cần đo cả lúc nội dung thật sẵn sàng, layout shift và interaction. Nếu dashboard hiển thị dữ liệu cũ chưa đồng bộ, phải có trạng thái stale/refresh rõ. Không tính màn hình splash hoặc spinner là “fully interactive”.

### 4.9. Lặp đủ số lần

Chạy nhiều iterations trên cùng device/build, ghi min/median/max và distribution. Không xóa các lần chậm chỉ vì “outlier” nếu không có lý do đo lường được (OS update, thermal event, unrelated process). Báo sample count và raw run data; với launch, phân tích p50/p90 và tail khi user impact lớn.

### 4.10. Startup benchmark report

~~~text
device_id: AND-L-01
os_build: <exact build>
app_build: <release/profile build id>
startup_state: COLD_PROCESS
cache_state: WARM_DISK_CACHE
journey: launch -> dashboard -> search ready
iterations: 20
ttid_ms: p50 / p90 / p95
ttfd_ms: p50 / p90 / p95
tti_ms: p50 / p90 / p95
thermal_state: recorded
network: offline fixture
~~~

Không thay `<exact build>` bằng “latest” trong báo cáo thực; phải ghi phiên bản thật để tái lập.

## 5. Cuộn và frame pacing: đo phân phối, không chỉ FPS trung bình

### 5.1. Frame budget

Chu kỳ danh nghĩa:

| Refresh rate | Budget mỗi frame |
| ---: | ---: |
| 60 Hz | ~16,67 ms |
| 90 Hz | ~11,11 ms |
| 120 Hz | ~8,33 ms |

Frame cần hoàn thành các bước input, layout, drawing, raster/composition theo pipeline của nền tảng. Nếu frame miss deadline, user thấy khựng/giật. Refresh rate variable và OS scheduling có thể làm deadline thực tế thay đổi; dùng số này làm trực giác, không làm ngưỡng pass tuyệt đối.

### 5.2. FPS trung bình che giấu hitch

Một luồng có 58 frame nhanh và 2 frame đứng 100 ms vẫn có thể báo average FPS gần 60 trong khoảng đo, nhưng hai cú khựng rất dễ thấy. Cần frame-time distribution, số frame miss deadline, P95/P99 và longest hitch, không chỉ average FPS.

### 5.3. Chỉ số nên thu

- Frame duration (thời gian tạo/render frame).
- Frame deadline overrun/missed frames (nếu tool cung cấp).
- Jank/hitch count và thời gian hitch.
- P50/P90/P95/P99 frame duration/overrun.
- Số frame dropped/slow theo journey.
- UI/main-thread busy time và render/raster/GPU time.
- Input-to-present latency khi công cụ hỗ trợ.

Metric names giữa Android/iOS/Flutter/RN không nhất thiết giống nhau; đừng gộp hai đại lượng khác định nghĩa vào một cột “frame time”.

### 5.4. Android FrameTimingMetric

Macrobenchmark `FrameTimingMetric` đo frame timings trong journey như scroll/animation. Android docs nêu `frameOverrunMs` (trên Android 12/API 31+) và `frameDurationCpuMs`, cùng phân vị P50/P90/P95/P99. Giá trị overrun dương cho biết frame miss deadline; xem tail P95/P99 để tìm frame xấu nhất, không chỉ trung vị.

### 5.5. iOS XCTHitchMetric và Instruments

XCTest `XCTHitchMetric` thu UI hitches trong performance tests. Instruments/Core Animation/Animation Hitches và SwiftUI Instruments giúp điều tra render loop, main thread, layout/view updates và CPU work. Dùng cùng test journey lặp để so build, rồi mở trace tìm nguyên nhân.

### 5.6. React Native có hai nhịp cần quan sát

React Native có UI/native rendering pipeline và JavaScript thread (business logic/event handling). Nếu JS thread bị block, touch handling/JS-driven work có thể chậm dù native UI vẫn render; nếu native UI/GPU chậm, JS FPS đẹp không đảm bảo màn hình mượt. Performance monitor/trace cần quan sát cả hai. Tắt Development Mode khi profiling release-like behavior.

### 5.7. Flutter profile mode

Flutter DevTools Performance view cung cấp frame chart, frame analysis và timeline. Đo rendering trong **profile mode** (hoặc release-equivalent workflow phù hợp), không lấy debug mode có JIT/debug overhead làm kết quả ship. Xem UI thread/raster thread, shader/asset/image decode và rebuilds trong trace.

### 5.8. Kịch bản scroll phải deterministic

Ví dụ:

~~~text
Reset app to same screen and scroll position.
Load the same 1000-row fixture and same image set.
Wait for image/cache warm-up according to scenario.
Start trace marker.
Swipe from row 1 to row 300 at a fixed gesture profile.
Pause at row 150 and open one detail card.
Return and continue to row 600.
Stop trace and export raw frame samples.
~~~

Đo cold image decode và warm cached image ở **hai scenario khác nhau**. Không warm cache ở một framework nhưng cold cache ở framework khác.

### 5.9. Cuộn có ảnh

Ảnh cần decode, resize, cache và release. Đảm bảo cùng kích thước source/target, same image format/quality, same cache budget và prefetch policy. Nếu app A tải thumbnail 100×100 còn app B decode full-resolution 4000×3000 rồi thu nhỏ, kết quả không cô lập framework.

### 5.10. List virtualization

RecyclerView/LazyColumn, Flutter ListView.builder và React Native FlatList/virtualized list giúp chỉ giữ/render các phần tử cần thiết. So sánh phải dùng tương đương: item count, prefetch, stable keys, recycling, row complexity và image policy. Một list dựng 1.000 widgets/Views cùng lúc không đại diện cách triển khai production tốt.

### 5.11. Animation và scroll riêng biệt

Đo scroll liên tục, animation chuyển màn, expand/collapse, modal và chart interaction thành các journeys riêng. Nếu một scenario trộn scroll+network+camera+animation, trace khó chỉ ra nguyên nhân. Sau khi có từng baseline, mới đo combined workflow thực.

### 5.12. Tail latency và visual evidence

Lưu trace và video/screenshot cho lần có hitch lớn, đối chiếu timestamp frame với CPU/GPU/network/database events. Đừng chỉ nhìn dashboard percentile rồi đoán. P99 cao có thể do một lần decode ảnh lớn hoặc GC; trace sẽ xác nhận.

## 6. Bộ nhớ: phân biệt heap với tổng footprint của process

### 6.1. Một con số memory không nói hết

Ứng dụng đa nền tảng có thể gồm runtime/VM, native libraries, UI toolkit, image buffers, database pages, caches và shared memory. Heap của Dart/JavaScript/Kotlin chỉ là một phần; nhìn heap thấp không có nghĩa process chiếm ít RAM.

### 6.2. Các khái niệm

| Chỉ số | Ý nghĩa gần đúng | Lưu ý |
| --- | --- | --- |
| RSS | Tổng resident pages đang map trong process | Có thể tính shared pages cho mỗi process |
| PSS | Shared pages được phân bổ theo tỷ lệ giữa các process | Hữu ích trên Android khi xem tổng sử dụng |
| USS | Private resident pages của process | Không phải công cụ nào cũng hiển thị |
| Heap | Bộ nhớ do runtime/object allocator quản lý | Không bao gồm toàn bộ native/image/GPU |
| Native allocations | Allocations từ C/C++/native frameworks | Có thể ngoài managed heap |
| Physical footprint (iOS) | Bộ nhớ vật lý quy cho process theo công cụ/OS | Cần cùng cách đo giữa builds |
| Peak memory | Mức cao nhất trong một scenario | Quan trọng cho OOM/termination |
| Retained memory | Bộ nhớ còn giữ sau khi rời workflow | Có thể chỉ cache hợp lệ hoặc leak |

Tên/chính sách đo cụ thể khác theo OS/tool; ghi rõ nguồn và định nghĩa trong report.

### 6.3. Baseline, peak và residual

Đo ít nhất ba mốc:

1. **Idle baseline:** app mở dashboard, đã ổn định, không thao tác.
2. **Peak during journey:** mở ảnh lớn, cuộn danh sách, render chart và chạy sync.
3. **Residual after cleanup:** đóng màn, giải phóng references/cache theo policy, chờ GC/OS ổn định và đo lại.

Nếu memory tăng sau mỗi lần mở/đóng detail và không ổn định sau nhiều vòng, cần điều tra retained objects/caches/listeners. Không yêu cầu memory về đúng baseline tuyệt đối ngay vì allocator/OS có thể giữ pages để tái sử dụng.

### 6.4. Memory soak

~~~text
Start process and capture idle baseline.
Repeat 20 times:
  open detail -> load 8 images -> view chart -> close detail.
After each cycle:
  record process memory and managed/native heap if available.
At cycles 1, 5, 10, 15, 20:
  capture heap/allocation snapshot and active screen state.
End:
  navigate to dashboard, wait for cleanup, record residual.
Compare slope and retained objects across iterations.
~~~

Đừng gọi một peak tạm thời trong lúc decode là memory leak. Cần kiểm allocations, ownership, references, cache bounds và xu hướng theo số vòng.

### 6.5. Android Memory Profiler

Android Studio Profiler có thể quan sát memory timeline, Java/Kotlin heap dumps, allocation recording và native allocations (tùy thiết bị/API). Dùng heap dump để tìm objects giữ reference; native allocation recording để xem allocations qua `malloc/new`; Perfetto/System Trace để liên hệ GC, scheduling, rendering và IO. Đo trên đúng build/device vì profiler instrumentation có overhead.

### 6.6. iOS Memory Report và Instruments

Xcode Debug navigator memory report cho biết memory hiện tại/high-water; Instruments Allocations/Leaks/VM Tracker và memory graph giúp điều tra ownership, retain cycles, allocations và leaks. XCTest `XCTMemoryMetric` có thể ghi physical memory của app trong test và so baseline. Metric đó không thay việc phân tích toàn bộ footprint/termination trên nhiều thiết bị.

### 6.7. Runtime riêng của framework

| Kiến trúc | Các phần cần quan sát |
| --- | --- |
| Native Kotlin/Compose | ART heap, native allocations, Compose state, image buffers |
| Native Swift/SwiftUI | Swift/Obj-C heap, ARC retention, native frameworks, image buffers |
| Flutter | Dart heap, Flutter engine/native memory, raster/image cache, platform plugins |
| React Native | Hermes/JS heap, native heap, Fabric/native views, images, modules |
| KMP shared logic | Kotlin runtime/native allocations theo target, native UI, shared caches |

Đừng so `Dart heap` với `Android PSS` hoặc `JS heap` với iOS physical footprint như cùng metric. So tổng process footprint cùng OS/tool, rồi dùng runtime-specific profiles để giải thích nguyên nhân.

### 6.8. Memory pressure và OS termination

Trên iOS, memory pressure có thể khiến app bị terminate; trên Android low-memory killer/process management cũng có thể thu hồi process. Kiểm app có persist state/outbox trước background, xử lý memory warning, release large images và phục hồi sau process death. “App không crash trong lab flagship” không đủ cho thiết bị RAM thấp.

### 6.9. Image memory thường lớn hơn file size

Ảnh JPEG nén 2 MB sau decode có thể chiếm nhiều chục MB tuỳ kích thước pixel/format. Estimate RGBA bitmap cơ bản: width × height × 4 bytes, chưa kể copies, GPU textures và cache overhead. Vì vậy size của ảnh tải về không dự đoán chính xác peak RAM.

### 6.10. Cache cần budget

Định nghĩa memory budget cho image cache, decoded thumbnail, in-memory rows, chart data, JS/Dart caches và native plugin buffers. Cache phải có eviction policy/bounds; không giữ mọi ảnh đã xem vô hạn để tăng tốc lần mở tiếp theo. Report cache hit-rate cùng memory footprint để đánh giá trade-off.

### 6.11. Allocation churn và GC

Tạo nhiều objects/strings/closures trong mỗi frame có thể làm GC hoặc ARC retain/release work tăng, gây jank. Trace allocation cùng frame timeline; tối ưu chỉ khi có bằng chứng. Không né GC bằng cách giữ mọi objects mãi vì sẽ tăng retained memory.

### 6.12. So memory công bằng

Đo cùng screen/state/cache warmness, cùng số ảnh decode, cùng fixture và cùng OS. Ghi peak và residual theo cùng đơn vị, cùng tool; chạy nhiều vòng. Với Android PSS và iOS physical footprint, so sánh **trong cùng platform** trước; không so tuyệt đối chéo OS nếu cách accounting khác.

## 7. Kích thước app: file tải, file cài và dữ liệu sau cài

### 7.1. Ba đại lượng khác nhau

| Đại lượng | Nghĩa |
| --- | --- |
| Build/archive artifact | File developer tạo/đưa lên store |
| Download size | Dung lượng thực tế user phải tải theo device variant/store processing |
| Installed size | Dung lượng code/resources sau khi cài trên thiết bị |
| App data/cache | Database, downloaded files, offline attachments, logs và cache sau khi chạy |

Không gọi kích thước file debug APK/IPA là download size của người dùng. Không cộng cache phát sinh vào installed app bundle mà không tách rõ.

### 7.2. Android APK và Android App Bundle

APK là package cài đặt; `.aab` là publishing format để Google Play tạo APK phù hợp thiết bị, có thể split theo ABI, density và language/resource delivery. Một universal APK lớn không nhất thiết bằng phần tải của một thiết bị cụ thể. Dùng Play Console/App Bundle Explorer hoặc APK Analyzer để xem delivered APK size theo device configuration.

### 7.3. Android APK Analyzer

APK Analyzer cho phép xem file/folder contribution, compressed/raw size và so sánh APK/AAB giữa builds. Kiểm tra DEX/classes, native `.so` theo ABI, resources, assets, fonts, embedded SDKs và dynamic feature modules. Không chỉ nhìn total MB; tìm thành phần tăng mạnh so với bản trước.

### 7.4. iOS IPA và App Thinning

IPA/archive developer upload không đại diện chính xác file user tải. App Store thực hiện app thinning để chỉ phân phối code/assets cần cho thiết bị; Xcode có thể xuất các thinned variants và `App Thinning Size Report` với compressed download size/uncompressed install size. App Store Connect là nguồn chính xác nhất cho build đã xử lý trên store.

### 7.5. Flutter size analysis

Flutter có `--analyze-size`/DevTools App Size để phân tích phần Dart AOT, native code, assets, fonts và packages. Debug build không đại diện release; AOT/tree-shaking chỉ áp dụng theo build mode. Với iOS, size report của `.app` không phải IPA/store download size; cần App Thinning/Store data để xác nhận.

### 7.6. React Native size

Đo release artifacts trên từng platform và ABI/device delivery. Bao gồm Hermes/runtime (nếu dùng), JS bundle/assets, native modules, fonts/images, framework binaries và duplicated dependencies. Metro bundle size riêng không phải app download size; APK/IPA upload cũng không luôn bằng delivered size.

### 7.7. KMP và native dependencies

Shared Kotlin code có thể làm tăng runtime/native artifacts theo target; UI native hay Compose Multiplatform kéo theo dependency/resource khác. Đo từng target Android/iOS, xem linker/tree-shaking/stripping, architecture slices, frameworks, symbols và resources. Không suy app size từ số dòng code được chia sẻ.

### 7.8. App size khác storage footprint

Sau cài, Field Inspection tải thêm 500 ảnh phiếu offline, cache thumbnails và database. Đo riêng:

- Base app installed size.
- Downloaded on-demand modules/resources.
- User documents/offline attachments.
- Cache (có thể xóa/evict).
- Database/WAL and migration growth.
- Logs/temp files.

Nếu user hết storage, cần biết phần nào app có thể dọn mà không mất business records.

### 7.9. ABI, symbols và debug data

Release artifacts có thể khác do ARM64/ARMv7, simulator/device slices, dSYM/debug symbols, stripping và compression. Không đưa dSYM/debug symbols vào app bundle chỉ vì build folder chứa chúng. So artifact đã phân phối hoặc thinned variant, không so hai folder archive không tương đương.

### 7.10. Size diff có ngữ cảnh

Ghi app version, build type, target ABI/device, store delivery configuration, compression method và source artifact. Một build tăng 8 MB có thể do offline maps/font/image asset cần thiết; quyết định dựa trên feature value, network/storage constraints và size budget, không chỉ số tổng.

## 8. Benchmark công bằng giữa native và cross-platform

### 8.1. Feature parity trước khi so số

Hai phiên bản phải có cùng:

- Nội dung màn hình, số lượng trường và mức độ phức tạp layout.
- Dataset, ảnh, kích thước pixel, chất lượng nén và cache policy.
- Logic pagination, prefetch, search debounce và state restoration.
- Network responses, database schema/index và trạng thái cache.
- Accessibility/animation requirements và cùng hành trình test.
- Logging/tracing overhead ở mức tương đương.

Nếu một implementation bỏ animation, không decode ảnh hoặc render ít rows hơn, nó có thể nhanh hơn nhưng không đáp cùng chức năng.

### 8.2. So sánh kiến trúc, không so tên framework

Khi so Flutter với React Native, phải ghi runtime/version, renderer/architecture, native modules, plugin set và compiler flags. Khi so KMP, nêu phần nào shared (domain/data/UI) và phần nào native; “KMP” không phải một UI renderer duy nhất. Một ứng dụng dùng shared logic + native UI có profile khác Compose Multiplatform.

### 8.3. Cùng một device, không cùng một run

Chạy các implementation trên cùng model/OS nhưng **không chạy song song**. Đổi thứ tự test (A/B/B/A hoặc randomize order) để giảm ảnh hưởng thermal/time-of-day. Reinstall/clear data chỉ khi scenario yêu cầu; với warm cache scenario phải chuẩn hóa cache.

### 8.4. Build mode

| Framework | Không dùng làm số ship | Dùng để đo |
| --- | --- | --- |
| Android native | Debug build có debug/inspection overhead | Release-like build, Macrobenchmark |
| iOS native | Debug configuration | Release/archive-like build, XCTest/Instruments |
| Flutter | Debug/JIT mode | Profile mode để trace; release để xác nhận |
| React Native | Development Mode/Metro dev tooling | Release build, profiling workflow phù hợp |
| KMP | Debug artifacts với symbols/logging khác | Release target builds cho từng platform |

Profile mode thường giữ tracing capabilities nhưng vẫn có overhead so với release. Dùng profile để tìm nguyên nhân, rồi xác nhận kết quả bằng release build và telemetry/production-like test khi công cụ hỗ trợ.

### 8.5. Compilation và warm-up

Android ART compilation/Baseline Profiles, JIT/AOT, Hermes bytecode/engine warm-up, Flutter AOT/profile runtime, iOS dyld/launch optimizations và OS caches ảnh hưởng kết quả. Ghi compilation state và install history; không so một app đã warm profile với app vừa cài nếu mục tiêu là cold install experience.

### 8.6. Network control

Đo **UI/local performance** với local deterministic fixture/offline mode để network không làm nhiễu. Đo **end-to-end performance** riêng với cùng server region, payload, latency, throughput và error rate. Cross-platform apps có thể dùng HTTP clients/cache policies khác nhau; nếu không kiểm soát, số đo là tổng của app + backend/network.

### 8.7. Backend fixture

Nếu màn dashboard phải gọi API, dùng server test có dataset/version cố định và warm/cold cache policy giống nhau. Ghi response size, request count, DNS/TLS/connect/TTFB và payload decode. Một app gửi 5 request song song, app khác gửi 1 request sequential sẽ có kết quả khác — đó là khác biệt implementation cần report, không được che.

### 8.8. Công bằng không có nghĩa ép cùng cấu trúc code

Native UI và Flutter/RN không cần cùng component tree; mỗi framework có best practices riêng. Điều cần giống là **chức năng, chất lượng hình ảnh, interaction và dữ liệu**. Cho từng đội tối ưu theo framework, nhưng công khai cấu hình và giới hạn thời gian kỹ thuật.

### 8.9. Tách kết quả Android và iOS

Không gộp 500 ms Android và 400 ms iOS thành “450 ms average” để xếp hạng framework. Mỗi OS có boot/runtime/rendering/memory accounting khác nhau. So native vs cross-platform **trong cùng OS/device class** trước; sau đó tổng hợp theo user population với weights rõ nếu cần business decision.

### 8.10. Không benchmark toy app rồi kết luận sản phẩm

Một counter app có một button không đại diện Field Inspection có camera, offline queue, 1.000 rows và 8 ảnh. Microbenchmark vẫn hữu ích để đo hàm parsing/serialization, nhưng quyết định framework cần macrobenchmark journey thật, memory soak và size của app có dependency thực.

## 9. Android benchmark: Macrobenchmark, Perfetto và Profiler

### 9.1. Macrobenchmark cho end-to-end journey

Jetpack Macrobenchmark chạy app thật trên thiết bị, mô phỏng launch/scroll/interactions và thu các metrics như `StartupTimingMetric`, `FrameTimingMetric` và `TraceSectionMetric`. Nó khác Microbenchmark vốn đo code path nhỏ trong vòng lặp. Dùng Macrobenchmark để đo trải nghiệm user.

### 9.2. Cấu trúc test startup Kotlin

~~~kotlin
@RunWith(AndroidJUnit4::class)
class StartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStartup() = benchmarkRule.measureRepeated(
        packageName = "com.example.fieldinspection",
        metrics = listOf(StartupTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.COLD,
        compilationMode = CompilationMode.DEFAULT
    ) {
        pressHome()
        startActivityAndWait()
    }
}
~~~

Đây là skeleton cần dependency/imports, benchmark module, target app/profileable config và launcher activity phù hợp. Tên package phải đổi theo app thật. Chọn `StartupMode.COLD` cho cold-process launch; chạy thêm WARM/HOT scenarios theo semantics/version của thư viện. Không dùng snippet như dự án build-ready.

### 9.3. Đo scroll journey

~~~kotlin
@Test
fun scrollInspectionList() = benchmarkRule.measureRepeated(
    packageName = "com.example.fieldinspection",
    metrics = listOf(FrameTimingMetric()),
    iterations = 10,
    startupMode = StartupMode.WARM
) {
    pressHome()
    startActivityAndWait()
    val list = device.findObject(
        By.res("com.example.fieldinspection", "inspection_list")
    )
    list.fling(Direction.DOWN)
}
~~~

Skeleton minh họa UiAutomator journey. Cần import/selector ổn định và reset scroll/data trong setup phù hợp; `fling` mặc định có thể không tạo cùng profile gesture trên mọi thiết bị. Với nghiên cứu nghiêm túc, script phải điều khiển start/end position, speed/duration và verify cùng số rows/frame samples.

### 9.4. Startup markers

Android có thể báo `reportFullyDrawn` khi nội dung chính thực sự vẽ xong; với Compose dùng `ReportDrawn`/`ReportDrawnWhen`/`ReportDrawnAfter` phù hợp async UI. Đặt marker quá sớm sẽ làm TTFD đẹp giả; đặt sau mọi background sync sẽ làm TTFD phụ thuộc network không liên quan.

### 9.5. Perfetto/System Trace

Perfetto giúp liên hệ app threads, main thread, RenderThread, binder, CPU scheduling, disk/network activity, frame timeline và system work. Khi frame overrun, trace trả lời CPU có bận JSON parse/SQLite/image decode, main thread block, GC hay GPU/render pipeline. Thu trace cho run có regression thay vì tối ưu mù.

### 9.6. Android Studio CPU/Memory Profiler

CPU profiler/trace xem call stacks, thread activity và hotspots. Memory profiler xem heap/allocation/native. Network inspector xem request timing. Dùng profiler để tìm nguyên nhân sau khi Macrobenchmark xác định journey/metric regress; profiler attach có thể tăng overhead nên không so profiler-attached run với baseline unprofiled.

### 9.7. Android app size

Build cùng signing/minification/shrinking/resource config; tạo AAB release và xem App Bundle Explorer/Play delivered APK theo thiết bị. APK Analyzer so sánh APK/AAB, DEX, resources, native libraries và assets. Báo cả artifact file size và estimated download/install size; không lấy universal APK làm con số duy nhất.

### 9.8. Baseline Profile

Baseline Profiles có thể cải thiện startup/critical paths bằng cách cung cấp profile compile cho ART. Khi đo framework, ghi rõ Baseline Profile có/không và trạng thái install/compilation; nếu production sẽ dùng profile thì benchmark release phải bao gồm cấu hình đó. Đừng so baseline app có profile với treatment chưa generate profile rồi kết luận runtime framework chậm.

### 9.9. Kiểm production sau release

Macrobenchmark lab tái lập được, Android vitals/production telemetry cho biết startup/slow rendering/crash/ANR ở nhiều thiết bị thật. Dùng cả hai: lab để phát hiện regression trước release, production để kiểm phân phối và thiết bị ngoài ma trận.

### 9.10. Chọn metrics theo câu hỏi

| Câu hỏi | Macrobenchmark/Profiler |
| --- | --- |
| Cold launch chậm? | StartupTimingMetric + startup trace |
| Scroll jank? | FrameTimingMetric + Frame Timeline |
| Hàm parse JSON chậm? | Microbenchmark + CPU trace |
| Heap tăng sau 20 detail opens? | Memory Profiler/heap dumps |
| Native plugin giữ buffer? | Native allocation recording |
| Package tăng MB? | APK Analyzer/App Bundle Explorer |

## 10. iOS benchmark: XCTest metrics và Instruments

### 10.1. XCTest performance tests

XCTest có metrics như `XCTApplicationLaunchMetric`, `XCTHitchMetric`, `XCTMemoryMetric`, `XCTCPUMetric` và `XCTStorageMetric`. Dùng `measure(metrics:)` để chạy thao tác lặp và đặt baseline; metric giúp phát hiện regressions nhưng cần thiết kế setup/cleanup đúng.

### 10.2. Launch test Swift

~~~swift
import XCTest

final class LaunchPerformanceTests: XCTestCase {
    func testLaunchUntilResponsive() {
        let app = XCUIApplication()
        measure(metrics: [
            XCTApplicationLaunchMetric(waitUntilResponsive: true)
        ]) {
            app.launch()
        }
    }
}
~~~

Đây là skeleton minh họa; project cần target/UI test configuration và quyết định process termination/state reset giữa iterations. Đảm bảo mỗi vòng đo đúng launch state, không để lần sau chỉ resume process còn sống. TTI nghiệp vụ của Field Inspection có thể cần marker/interaction assertion riêng.

### 10.3. Hitch và memory test

~~~swift
import XCTest

final class DetailPerformanceTests: XCTestCase {
    func testDetailScrollHitches() {
        let app = XCUIApplication()
        app.launch()
        let list = app.collectionViews["inspectionList"]
        measure(metrics: [XCTHitchMetric()]) {
            list.swipeUp()
            list.swipeUp()
        }
    }

    func testDetailMemory() {
        let app = XCUIApplication()
        measure(metrics: [XCTMemoryMetric(application: app)]) {
            app.launch()
            app.buttons["openFirstInspection"].tap()
            app.buttons["closeDetail"].tap()
        }
    }
}
~~~

Skeleton cần selectors ổn định, fixture/reset state và đảm bảo test đo app process đúng cách. Nếu launch nằm trong memory measurement, metric bao gồm startup allocations; nếu muốn chỉ đo detail, launch/setup trước block và reset state tương đương. Không trộn hai câu hỏi trong cùng một số.

### 10.4. Instruments

- **Time Profiler:** CPU hotspots/call stacks.
- **Allocations:** object allocations, retain/lifetime.
- **Leaks:** memory leaks có thể phát hiện.
- **VM Tracker/Memory Graph:** memory regions/retained objects.
- **Core Animation/Animation Hitches:** frame/rendering issues.
- **SwiftUI Instruments:** body/view updates và expensive view work.
- **Energy Log:** energy/power-related activity theo tool support.

Chọn instrument theo hypothesis; không bật tất cả rồi giả kết quả không bị observer overhead.

### 10.5. XCTest baseline

Performance tests có thể lưu baseline theo môi trường test và fail khi metric xấu hơn đáng kể. Baseline cần gắn Xcode/device/OS/metric configuration; thay hardware hoặc Xcode có thể làm distribution thay đổi. Review baseline updates thay vì tự động chấp nhận mọi tăng trưởng.

### 10.6. App size iOS

Archive app release, export variants với app thinning phù hợp để xem thinned IPAs và `App Thinning Size Report`; so compressed download và uncompressed installed size. App Store Connect là nguồn gần đúng nhất cho artifact sau processing của Store. Không dùng `.app`, `.xcarchive` hoặc IPA upload làm download size cuối.

### 10.7. Memory footprint và jetsam

Theo dõi memory report/high-water trên thiết bị thật và hành vi khi app nhận memory warning/background/termination. Simulator có thể hữu ích điều tra nhưng không tái hiện đầy đủ giới hạn memory trên mọi iPhone. XCTest XCTMemoryMetric dùng cho regression tests, Instruments để tìm ownership/allocations.

### 10.8. Device configuration

Chạy đúng iPhone/iPad model, OS, refresh rate, orientation, Low Power Mode và background conditions. iOS không cho kiểm soát mọi system process; ghi điều kiện và lặp đủ run. Không gộp số simulator với device thật.

### 10.9. Signposts cho custom milestones

`os_signpost`/signpost APIs có thể đánh dấu “database ready”, “dashboard interactive”, “image decode complete” hoặc “sync queue drained”. Dùng cùng semantic marker trong các builds để trace thời gian tác vụ; không đánh dấu xong trước khi user thực sự có thể thao tác.

### 10.10. Xcode Organizer sau phát hành

Dữ liệu hang/hitch/performance và storage metrics ở Xcode Organizer/App Store Connect giúp kiểm xem lab regression có xuất hiện ngoài production và thiết bị nào bị ảnh hưởng. Production metrics không thay benchmark deterministic, nhưng giúp cập nhật device matrix.

## 11. Flutter và React Native: profiling theo runtime

### 11.1. Flutter: profile mode cho rendering

Flutter debug mode có JIT/debug overhead nên không đại diện release rendering. **Profile mode** chạy gần release và giữ trace/profiling capabilities. Dùng DevTools Performance view để xem frame chart, frame analysis, timeline events và các hoạt động raster/UI; sau khi tối ưu phải xác nhận lại bằng release build.

### 11.2. Flutter DevTools Performance

Trong một scroll trace, xem:

- Frame chart để tìm frame vượt deadline.
- UI thread timeline để phát hiện Dart work/rebuild quá nhiều.
- Raster thread để tìm image decode, shader, clipping, opacity hoặc layer costs.
- Timeline events để nối app work với frame hitch.
- Widget rebuild/debugging overlays để xác định vùng UI update quá rộng.

Nếu giảm clipping/opacity tạm thời làm raster time tốt lên, đó là tín hiệu để điều tra effect/layer; không có nghĩa phải bỏ mọi shadow/clip mà cần đánh đổi UX với measured cost.

### 11.3. Flutter list và image workload

Ưu tiên builder/virtualized list cho danh sách lớn, stable keys, image resize/cache và tránh rebuild toàn cây widget mỗi frame. Dùng cùng 1.000 records/8 ảnh với các implementations khác. Đo warm/cold image cache riêng, theo dõi Dart heap lẫn engine/native memory.

### 11.4. Flutter app size

Tạo release artifacts và dùng app size analysis/DevTools để xem Dart AOT, native code, assets, fonts và package contribution. Tree shaking chỉ có ý nghĩa ở build mode hỗ trợ AOT; debug bundle lớn không dùng làm release size. iOS app bundle size report là một thành phần phân tích, không thay thinned App Store download size.

### 11.5. Flutter plugin overhead

Camera, maps, file picker, database và notifications plugins có native code/dependencies. Đo app tích hợp plugin thật, kiểm platform channel calls, initialization và buffers; không benchmark Flutter shell rỗng rồi áp kết quả cho sản phẩm dùng 20 plugins.

### 11.6. React Native: UI thread và JavaScript thread

React Native có nhiều luồng công việc; JS thread chạy business logic/event handling, native/UI pipeline thực hiện layout/rendering. Khi JS thread block do parse JSON/large state updates, user input/JS-driven work có thể trễ; native UI/rendering có thể tiếp tục trong một số trường hợp. Vì vậy theo dõi **cả JS và UI/native frame behavior**.

### 11.7. Tắt Development Mode

React Native docs khuyến nghị tắt Development Mode khi profiling. Dev menu, redbox, warnings, Metro connection và debug instrumentation làm thay đổi hiệu năng. Dùng release build/profile workflow được hỗ trợ, ghi Hermes/architecture settings và xác nhận behavior production-like.

### 11.8. React Native profiling

Sử dụng Android Studio Profiler/Perfetto cho Android, Instruments cho iOS và React Native profiling tools theo phiên bản RN. Đo JS execution, native UI, bridge/native module interactions, memory và image loading. Công cụ/trace support thay theo RN architecture/version; report phải ghi Hermes/Fabric/New Architecture/legacy mode nếu có.

### 11.9. Virtualized list

Đo FlatList/virtualized list với `keyExtractor`, `getItemLayout` khi row height cố định, `windowSize`/batch settings và image policy phù hợp. Có thể cân nhắc FlashList nếu sản phẩm chọn; nhưng không thay list implementation chỉ để thắng benchmark mà không kiểm correctness, accessibility và memory.

### 11.10. RN bundle và native app size

Metro JS bundle size là một phần, không phải toàn bộ app download size. Tổng còn gồm Hermes/runtime, React Native native libraries, pods/Gradle dependencies, fonts/assets và app-specific native modules. So release artifact/Play delivered size/App Store thinned size, không chỉ đo file JS bundle.

## 12. Kotlin Multiplatform và kiến trúc chia sẻ

### 12.1. KMP không đồng nghĩa một renderer

Kotlin Multiplatform có thể chia sẻ domain/data/network logic nhưng giữ UI native; cũng có thể chia sẻ UI qua Compose Multiplatform. Hai kiến trúc có startup/memory/rendering characteristics khác nhau. Report phải mô tả ranh giới shared/native, không ghi chung một nhãn KMP.

### 12.2. Shared logic và startup

Đo initialization của shared module, dependency graph, serialization, database driver, DI và native bindings. Tránh chạy tất cả dependency initialization đồng bộ trên main thread khi app launch. Nếu shared module chỉ dùng ở một screen, cân nhắc lazy init và đo first access latency riêng.

### 12.3. Native UI với shared domain

Native Compose/SwiftUI UI có thể giữ platform rendering idioms, trong khi domain/use cases được chia sẻ. Đo riêng startup, scroll UI và bridge/interoperability overhead; không gán toàn bộ kết quả native UI cho shared logic.

### 12.4. Shared UI

Compose Multiplatform có renderer/layout behavior khác SwiftUI/UIKit; benchmark phải dùng cùng visual fidelity, accessibility và gestures. Nếu native platform UI được dùng làm baseline, đảm bảo list, image, transitions và interaction parity.

### 12.5. Serialization và data conversion

JSON parsing, model mapping, date/time conversion và database access trong shared code có thể là CPU hotspots. Dùng microbenchmarks cho hot code paths và macrobenchmark cho end-to-end journeys. Không suy app launch performance chỉ từ một benchmark serialization.

### 12.6. Memory ownership

Kiểm object lifetimes, caches và interop references giữa Kotlin/Native và Swift/Objective-C. Một shared singleton giữ hàng nghìn models có thể làm memory footprint tăng dù màn UI đã đóng. Dùng allocation/heap tools theo target; không giả GC/ARC có cùng semantics.

### 12.7. iOS framework size

Đo frameworks/binaries thực được link vào app, architecture slices, dead code stripping và resource duplication. Nếu shared framework bị link tĩnh/động hoặc có nhiều architecture, artifact size khác nhau. So App Store thinned variant thay vì một XCFramework developer artifact.

### 12.8. KMP decision criteria

KMP phù hợp khi chia sẻ domain/data logic giảm duplication nhưng vẫn cần UI native; shared UI có thể hợp nếu đội chấp nhận framework UI và có nhu cầu consistency. Chọn dựa maintainability, skillset, plugin/native API coverage, accessibility, performance evidence và ownership dài hạn.

### 12.9. Kiểm plugin/native integrations

Camera, background tasks, Bluetooth, biometrics và in-app purchases vẫn phụ thuộc native APIs. Đo startup/module registration và method calls thực, xử lý permission/lifecycle đúng. Shared layer không tự loại bỏ native work hay OS constraints.

### 12.10. Không có “chi phí bridge” duy nhất

Overhead phụ thuộc số lần gọi, payload, threading, marshalling, runtime và implementation. Đo bằng trace với realistic call frequency/payload; không nhân một microbenchmark 1 call thành estimate toàn app nếu workload khác.

## 13. Phân tích số đo: percentile, variance và regression

### 13.1. Vì sao median hữu ích?

Startup/scroll có biến thiên do scheduler, cache, background services và thermal state. Median (P50) mô tả run điển hình ít bị một outlier kéo lệch hơn average; P90/P95/P99 cho biết tail mà một số user có thể gặp. Báo cả sample size và distribution, không chỉ một con số.

### 13.2. Một bộ thống kê tối thiểu

| Metric | Báo cáo |
| --- | --- |
| Startup TTID/TTFD/TTI | P50, P90, P95, min/max và số runs |
| Scroll frame duration | P50/P90/P95/P99 |
| Frame overrun/hitches | Count, rate, total duration, worst trace |
| Memory | Idle baseline, peak, residual, delta, repeated-cycle trend |
| App size | Artifact, delivered/download estimate, installed size, app data |
| Energy (nếu đo) | Scenario duration, energy/power estimate, device conditions |

Không báo P99 nếu sample quá ít để percentile đó có ý nghĩa; ghi số mẫu và phương pháp tính.

### 13.3. Đừng so min với median

Nếu build A báo min startup 350 ms và build B báo median 390 ms, không thể kết luận A nhanh hơn 40 ms. So cùng percentile trên cùng protocol, thiết bị, cache state và build mode.

### 13.4. Variance và confidence

Chạy lặp đủ để thấy distribution ổn định. Nếu run-to-run variance lớn, điều tra thermal, background tasks, network, install/compilation state và benchmark determinism trước khi đặt threshold. Với decision quan trọng, có thể bootstrap CI/compare distributions theo run; không xem một run tốt nhất là kết quả.

### 13.5. Regression theo tỷ lệ và tuyệt đối

Startup tăng từ 400 lên 440 ms = +40 ms và +10%. P95 frame duration tăng 2 ms có thể nghiêm trọng trên 120 Hz nhưng ít đáng kể hơn trên 60 Hz; cần nhìn deadline/overrun. Report cả delta tuyệt đối, delta phần trăm và impact theo device tier.

### 13.6. Tail regression

P50 có thể giữ nguyên nhưng P99 tăng mạnh vì một phần user gặp image decode/GC spike. Đừng chỉ gate median. Với scroll, theo dõi jank rate/P95/P99; với startup, theo dõi P90/P95 và cold launch; với memory, peak/termination-risk.

### 13.7. Device-weighted aggregate

Nếu cần một chỉ số tổng cho business, tính theo tỷ trọng thiết bị/OS thực tế từ telemetry có quyền và công khai weights. Không average đơn giản số của 2 flagship và 1 low-end rồi nói đó là trải nghiệm user; cũng không để số lượng thiết bị lab tự quyết định trọng số.

### 13.8. Memory regression

Ví dụ baseline idle 180 MB, peak 320 MB, residual 205 MB; build mới idle 190 MB, peak 390 MB, residual 270 MB. Delta peak +70 MB và residual +65 MB cần điều tra; không kết luận leak chỉ từ hai snapshots. Chạy soak, heap/allocation snapshots và xem cache/retained references.

### 13.9. App size regression

So cùng delivered artifact class: Android device-specific download estimate hoặc iOS thinned variant tương ứng. Một universal package tăng 10 MB nhưng delivered split chỉ tăng 2 MB không giống user phải tải thêm 10 MB. Report phân tích component size diff để tìm nguyên nhân.

### 13.10. Không trộn lab và production

Lab benchmark có điều kiện kiểm soát và ít người dùng; production telemetry có sample rộng nhưng noise/coverage khác. Gắn nhãn `LAB`, `BETA` hoặc `PRODUCTION`, ghi build/OS/population và không gộp hai nguồn thành một median.

## 14. Ví dụ phân tích với số liệu synthetic

### 14.1. Android low-end: ba triển khai cùng một journey

Bảng sau là **số liệu synthetic để thực hành đọc kết quả**, không phải kết luận thực tế về Flutter/React Native/native. Giả định ba phiên bản có feature parity, cùng device class, release/profile protocol và cùng fixture.

| Metric | Native Kotlin | Flutter | React Native |
| --- | ---: | ---: | ---: |
| Cold TTID P50 | 620 ms | 680 ms | 740 ms |
| Cold TTFD P50 | 820 ms | 900 ms | 980 ms |
| Scroll frame duration P95 | 12 ms | 14 ms | 17 ms |
| Scroll jank frames | 1.2% | 1.8% | 3.1% |
| Peak process memory | 230 MB | 275 MB | 295 MB |
| Device-delivered download estimate | 38 MB | 49 MB | 54 MB |

### 14.2. Đọc kết quả đúng cách

Trong ví dụ, Native có số thấp hơn trên các metrics đã đo. Tuy nhiên cần kiểm run count/variance, OS version, implementation quality, plugins, feature parity và profiler traces. Chênh 60 ms TTFD giữa native/Flutter không tự nói có ý nghĩa sản phẩm hay đủ để bác Flutter; cần target/SLO và trade-offs.

### 14.3. Android high-refresh device

Giả sử 120 Hz, deadline danh nghĩa ~8,33 ms. Scroll P95 12/14/17 ms đều vượt chu kỳ danh nghĩa, dù số đo trên 60 Hz có thể có nhiều frame trong budget. Điều này cho thấy phải đo high-refresh journey và actual frame overrun, không chỉ FPS average.

### 14.4. iOS phải phân tích riêng

Một bảng iOS có thể có thứ tự khác vì UIKit/SwiftUI, Flutter engine, React Native renderer, OS scheduling và memory accounting khác. Không copy kết quả Android sang iPhone; chạy cùng feature journey và device class trên iOS, ghi riêng metrics.

### 14.5. App size không tự quyết định

Flutter/React Native có download estimate cao hơn trong bảng synthetic, nhưng có thể giảm chi phí duy trì hai UI codebases hoặc giúp ra tính năng nhanh hơn. Cần xem thêm memory, startup, scroll, team skill, plugin reliability và release risk. Nếu app có nhiều native camera/background/biometrics, integration cost/performance phải đo riêng.

### 14.6. Khi nào cần trace sâu?

Nếu P95 scroll Flutter 14 ms trên Android low-end, mở frame timeline để biết UI thread hay raster thread là bottleneck. Nếu React Native P95 17 ms, xem JS event loop/serialization/large list updates và native frame timeline. Nếu native Kotlin 12 ms, cũng có thể có image decode/DB work; “native” không loại bỏ jank.

### 14.7. Kết luận cho ví dụ

Một decision có trách nhiệm có thể là: “Trong fixture này trên AND-L-01, Kotlin native có median startup/scroll/memory thấp hơn. Cần xác nhận thêm iOS, thiết bị mid-range, variance và implementation parity; team sẽ profiling các tail frames và đánh giá size/maintenance trước khi quyết định kiến trúc.” Không khái quát thành “native luôn nhanh hơn”.

## 15. Tìm nguyên nhân: từ triệu chứng đến trace

### 15.1. Startup chậm

Kiểm:

- Số lượng SDK/plugin khởi tạo eagerly.
- Main-thread work, synchronous disk IO, dependency injection graph.
- Database open/migration và đọc file lớn.
- JSON parsing, auth restore, cryptography hoặc image/font decode.
- First screen layout/recomposition/view updates.
- Baseline Profiles/AOT/ART compilation hoặc runtime initialization.

Đặt trace markers quanh từng phase, đo phase duration và chỉ chuyển work sang background khi semantics/lifecycle cho phép.

### 15.2. Scroll jank

Kiểm:

- Main/UI thread có xử lý JSON, DB hoặc network không.
- List có render quá nhiều items/không virtualization không.
- Image decode có chạy đồng bộ hoặc decode full-resolution không.
- Layout/recomposition/SwiftUI body updates có quá rộng không.
- Shadow, clipping, opacity, blur, chart và overdraw.
- JS thread/bridge calls hoặc platform channels có bị burst không.
- GC/allocation churn có trùng thời điểm frame miss không.

Không tối ưu một component chỉ vì nó xuất hiện trong code; trace phải cho thấy nó liên quan frame xấu.

### 15.3. Memory tăng

Kiểm:

- Strong references/retained view models, listeners, closures và observers.
- Image caches không có bound/eviction.
- Large decoded images, GPU textures và duplicate copies.
- Database cursors/result sets hoặc native buffers chưa release.
- Cross-platform runtime/JS/Dart heap và native heap cùng lúc.
- Background tasks giữ state/closures sau khi màn hình đóng.

Phân biệt intentional cache plateau với unbounded growth qua repeated scenario.

### 15.4. App size tăng

Kiểm diff:

- SDK/framework mới hoặc nhiều version bị đóng gói cùng.
- Native binaries theo ABI/architecture.
- Fonts/localizations/assets trùng hoặc không dùng.
- Debug symbols/logging/config không nên nằm trong app.
- Large model/media bundled thay vì on-demand.
- Dependency transitive tăng hoặc tree shaking/linker stripping không hiệu quả.

Giảm size không được xóa tính năng/locale/accessibility cần thiết hoặc phá offline capability.

### 15.5. Network và perceived latency

Nếu launch chờ API, kiểm DNS/TLS/connect/TTFB, payload size, compression, serialization và retry. Nếu offline-first, hiển thị cache nhanh rồi đồng bộ sau có thể cải thiện perceived startup, nhưng cần stale state, conflict handling và truthful sync status.

### 15.6. Camera/image processing

Camera capture/resize/compress có thể làm CPU, memory và disk tăng. Đo riêng capture latency, image processing, preview frame rate, upload và memory peak; không cộng mọi phase vào scroll benchmark. Với camera-heavy app, chọn một journey riêng trên thiết bị thật.

### 15.7. Native module/bridge overhead

Đếm số lần cross-boundary calls và payload size; batch operations nếu trace cho thấy overhead đáng kể. Nhưng batch có thể tăng latency/peak memory và thay semantics; đo end-to-end trước và sau, không tối ưu theo microbench duy nhất.

### 15.8. Thermal/energy

Một app có thể đạt startup nhanh nhưng giữ CPU cao, làm máy nóng và throttling khi dùng lâu. Chạy sustained scroll/sync scenario, ghi thermal state/energy indicators và xem hiệu năng sau vài phút. Không chỉ đo 5 giây đầu rồi ship.

### 15.9. Chọn đúng công cụ

| Triệu chứng | Công cụ/trace bắt đầu |
| --- | --- |
| Android cold startup | Macrobenchmark + Perfetto |
| Android memory growth | Memory Profiler + heap/native allocations |
| iOS launch/hitch | XCTest metrics + Instruments |
| Flutter frame jank | DevTools Performance profile trace |
| React Native JS stalls | RN profiler + system trace |
| KMP interop cost | Instruments/Android profiler + signposts/traces |
| Artifact growth | APK Analyzer / Xcode size report / DevTools App Size |

### 15.10. Đóng vòng lặp

Sau khi tìm nguyên nhân, viết hypothesis, thay đổi nhỏ có kiểm soát, chạy lại đúng benchmark và so cùng metric/device. Nếu một optimization làm startup tốt hơn nhưng memory/size/energy xấu đi, ghi trade-off và quyết định theo product budgets.

## 16. Baseline, performance budgets và CI

### 16.1. Baseline là hợp đồng của sản phẩm

Baseline phải gắn với device tier, OS, build mode, test journey và tool version. Không dùng một con số “startup dưới 1 giây” cho tất cả điện thoại, hoặc một memory budget giống nhau cho app chỉ xem văn bản và app xử lý camera/ảnh lớn.

### 16.2. Đặt budgets theo use case

Ví dụ budget policy cho Field Inspection (chỉ để minh họa):

| Metric | Android low-end | Android mid-range | iPhone supported |
| --- | ---: | ---: | ---: |
| Cold TTFD P50 | ≤ 1.2 s | ≤ 0.9 s | ≤ 0.9 s |
| Search interaction P95 | ≤ 250 ms | ≤ 180 ms | ≤ 180 ms |
| Scroll jank rate | ≤ 2.0% | ≤ 1.0% | ≤ 1.0% |
| Peak memory | Device-tier-specific | Device-tier-specific | Device-tier-specific |
| Download size | Per delivered variant | Per delivered variant | Per thinned variant |

Các số này **không phải tiêu chuẩn ngành** và không nên copy nguyên vào sản phẩm khác. Product/QA/engineering phải đo baseline thực tế, xem user impact và xác định threshold có thể bảo vệ.

### 16.3. Hard gate và warning

Hard gate có thể áp dụng cho crash/OOM, data loss, severe jank ở luồng cốt lõi hoặc artifact vượt giới hạn phân phối. Warning có thể áp dụng cho tăng nhẹ memory/size trong ngân sách còn dư. Đặt threshold theo độ tin cậy của benchmark; không fail CI vì noise 1 ms nếu variance của máy lớn hơn.

### 16.4. Regression rule có hai thành phần

Một rule có thể xét:

1. Delta tuyệt đối (ví dụ startup tăng 80 ms).
2. Delta tương đối (ví dụ tăng 12%).

Chỉ fail khi vượt cả/hoặc một trong các điều kiện theo policy và dữ liệu đủ ổn định. Với P95 frame overrun, có thể gate số frame miss deadline/rate; với memory, gate peak/residual growth. Ghi rõ điều kiện logic để không diễn giải sai.

### 16.5. CI stages

~~~text
Pull request:
  unit/microbenchmarks for hot code paths
  package-size diff on build artifacts (fast signal)
  deterministic UI journey smoke test

Nightly / scheduled:
  Macrobenchmark startup + scroll on representative devices
  XCTest launch/hitch/memory metrics on selected iOS devices
  Flutter/RN/KMP profile traces where relevant
  app-size reports and dependency diff

Pre-release:
  release-like builds and device-specific delivered size
  memory soak and offline/restore scenarios
  full device matrix + human review of regressions

Post-release:
  production startup/hitch/crash/storage monitoring
  compare cohorts by version/device/OS
~~~

### 16.6. Artifact provenance

Mỗi benchmark output gắn git commit, build ID, app version, compiler/toolchain, framework version, dependency lockfile hash, OS build, device ID, test script revision và fixture hash. Nếu thiếu provenance, không thể biết hai kết quả có cùng điều kiện hay không.

### 16.7. Lưu raw data và trace

Lưu JSON/CSV raw samples, trace files, test logs và size reports theo retention/access policy. Dashboard chỉ là summary; khi regression xuất hiện phải mở trace/raw data để điều tra. Không lưu dữ liệu user production nhạy cảm trong fixture benchmark.

### 16.8. Quản lý flakiness

Nếu CI benchmark biến động, kiểm device health, thermal, background activity, USB/debug connection, OS updates và automation timing. Không tự động rerun vô hạn tới khi có một lần PASS rồi bỏ các lần FAIL; ghi retry count và quy tắc xử lý flaky runs.

### 16.9. Baseline update review

Baseline không được tự cập nhật theo mọi build mới. Người review phải xem regression có chấp nhận được không, user/device tiers nào chịu ảnh hưởng, có lý do feature trade-off không và có rollback/optimization plan. Giữ lịch sử baseline.

### 16.10. Production telemetry

Thu các metrics aggregate cần thiết như launch duration, hang/hitch, crash/ANR, memory pressure/termination và app storage theo privacy policy. Không thu nội dung phiếu, ảnh hoặc vị trí chỉ để đo hiệu năng. Phân nhóm device/OS/build để nhận ra một regression chỉ xảy ra trên chipset hoặc OS cụ thể.

## 17. Tối ưu theo bottleneck, không tối ưu theo framework label

### 17.1. Startup

- Chuyển non-critical initialization khỏi main thread khi semantics cho phép.
- Lazy-load modules chỉ dùng ở feature sau, nhưng đo first-use latency.
- Giảm synchronous disk/network IO và dependency graph không cần thiết.
- Cache dữ liệu local hợp lý và báo stale state.
- Dùng Baseline Profiles/compilation settings theo platform khi phù hợp.
- Đo lại TTFD/TTI, không chỉ TTID.

### 17.2. Scrolling

- Virtualize danh sách và giữ stable keys/identities.
- Tránh state updates/rebuild toàn danh sách mỗi frame.
- Pre-size/pre-decode thumbnails phù hợp và bound cache.
- Chuyển JSON/DB work khỏi UI/main/JS thread.
- Giảm layout nesting/overdraw/effects khi trace chứng minh tốn kém.
- Prefetch có giới hạn; không tải toàn bộ 1.000 ảnh một lúc.

### 17.3. Memory

- Dùng paging và image downsampling.
- Release screen-specific references khi rời màn.
- Bound caches và evict theo memory pressure.
- Tránh duplicate copies khi serialize/bridge payload lớn.
- Xử lý cancellation cho async tasks khi screen/account thay đổi.
- Persist state quan trọng trước khi process bị OS thu hồi.

### 17.4. App size

- Loại dependency/asset thực sự không dùng.
- Dùng asset catalogs/resource qualifiers và per-device delivery.
- Tối ưu font/image/video và chỉ bundle dữ liệu cần offline.
- Tách on-demand resources khi UX/network policy cho phép.
- Kiểm native library ABI slices và dependency duplication.
- Giữ debug symbols bên ngoài app package nhưng bảo đảm crash symbolication.

### 17.5. Cross-platform boundaries

Đo số lần gọi native module/platform channel, lượng dữ liệu serialize và scheduling. Batch/buffer có thể giảm overhead nhưng cũng tăng memory/latency và phức tạp cancellation. Tối ưu theo trace và kiểm correctness sau thay đổi.

### 17.6. Network/offline

Đặt cache policy, request coalescing, pagination và retry/backoff. Startup không nên chờ tải toàn bộ 1.000 records nếu màn đầu chỉ cần 20; nhưng phải báo đồng bộ đang chạy và không coi cache stale là dữ liệu mới. Đo local responsiveness riêng với server sync.

### 17.7. Background work

WorkManager/BackgroundTasks/OS schedulers có thể làm CPU/memory/network load khi app resume. Đo foreground-only và realistic background-sync scenarios. Không vô hiệu background work trong một implementation nếu app thật cần đồng bộ để hoạt động.

### 17.8. Không đánh đổi correctness

Không xóa offline queue, bỏ encryption, giảm image quality dưới chuẩn, tắt accessibility, bỏ localization hoặc skip server validation để thắng benchmark. Performance budget là ràng buộc cùng correctness/security/privacy, không phải mục tiêu duy nhất.

### 17.9. Kiểm sau tối ưu

Mỗi optimization cần:

1. Hypothesis dựa trace.
2. Thay đổi nhỏ và có owner.
3. Benchmark lại đúng device/scenario.
4. Regression check ở các metrics khác.
5. Review UX/correctness và cập nhật report.

### 17.10. Khi không cần tối ưu

Nếu metric nằm trong budget, không có user pain/production regression và tối ưu có rủi ro làm tăng complexity, có thể giữ implementation. Không tối ưu một microbenchmark 1% tốt hơn trong khi làm release pipeline, memory safety hoặc maintainability tệ đi.

## 18. Mẫu benchmark protocol và report

### 18.1. Protocol template

~~~yaml
benchmark_id: "FI-PERF-001"
product: "Field Inspection"
purpose: "Compare startup and list scrolling"
device:
  lab_id: "AND-L-01"
  model: "FILL_ACTUAL_MODEL"
  os_build: "FILL_ACTUAL_OS_BUILD"
  refresh_rate_hz: "FILL_ACTUAL_REFRESH_RATE"
app:
  variant: "native-kotlin"
  version: "FILL_ACTUAL_VERSION"
  commit: "FILL_ACTUAL_COMMIT"
  build_mode: "release-like"
  framework_version: "FILL_ACTUAL_VERSION"
scenario:
  startup_state: "cold_process"
  cache_state: "defined_and_recorded"
  dataset_hash: "SYNTHETIC_FIXTURE_HASH"
  network: "offline_deterministic"
  scroll_journey: "rows_1_to_600"
measurement:
  iterations: 20
  metrics: ["ttid", "ttfd", "tti", "frame_p95", "memory_peak"]
  summary: ["p50", "p90", "p95", "p99"]
environment:
  thermal_state: "recorded"
  battery_state: "recorded"
  background_load: "controlled"
status: "NOT_RUN"
~~~

### 18.2. Report table

| Field | Nội dung |
| --- | --- |
| Hypothesis | Điều muốn xác minh |
| Device/OS | Model, tier, build |
| App artifact | Version, commit, release/profile |
| Scenario | Cold/warm, scroll path, dataset |
| Metrics | P50/P95/P99, peak/residual, download/install |
| Runs | Count, retries, excluded runs + reason |
| Trace | Link/path có quyền |
| Regression | Absolute + relative delta |
| Decision | PASS/WARN/FAIL/INCONCLUSIVE |
| Owner | Người chịu trách nhiệm |

### 18.3. Status definitions

- **PASS:** đủ dữ liệu và trong budget đã phê duyệt.
- **WARN:** chưa vượt hard gate nhưng có regression/variance cần theo dõi.
- **FAIL:** vi phạm budget/hard gate hoặc data integrity/performance unacceptable.
- **INCONCLUSIVE:** run thiếu/không ổn định/không cùng điều kiện.
- **NOT_RUN:** chưa thực thi trên thiết bị/công cụ.

Không đổi NOT_RUN thành PASS chỉ vì benchmark code đã viết.

### 18.4. Decision record

~~~text
Decision:
Compared variants:
Device tiers covered:
Startup conclusion:
Scroll/frame conclusion:
Memory conclusion:
Download/install/app-data conclusion:
Cross-platform/native integration costs:
Known measurement limitations:
User impact and product trade-offs:
Next action / owner / due release:
~~~

### 18.5. Tính tái lập

Một người khác trong team phải có đủ thông tin để chạy lại scenario và hiểu vì sao kết quả có thể khác. Nếu không biết cache state, device model, build mode hoặc dataset, report chưa đủ để so sánh kiến trúc.

~~~mermaid
flowchart TD
    A["Chọn thiết bị đại diện"] --> B["Khóa fixture, build mode và journey"]
    B --> C["Chạy startup / scroll / memory / size"]
    C --> D["Lưu raw metrics và trace"]
    D --> E["So percentile với baseline"]
    E --> F{"Có regression?"}
    F -- "Không" --> G["Ghi kết quả và decision"]
    F -- "Có" --> H["Tìm bottleneck trong trace"]
    H --> I["Tối ưu có giả thuyết"]
    I --> C
~~~

## 19. Mười hai tình huống benchmark thực tế

### 19.1. Case A — Debug build bị chậm khi cuộn

**Given:** Flutter debug mode trên Android low-end bị jank; release mode mượt hơn. **Sai:** Kết luận Flutter production không dùng được. **Đúng:** Debug mode có JIT/debug overhead; đo profile để trace, release để xác nhận và so cùng build intent với các framework khác. **Evidence:** build mode, trace, frame P95/P99.

### 19.2. Case B — Cold startup nhanh nhưng dashboard chưa dùng được

**Given:** Native app vẽ splash trong 180 ms, nhưng search chưa sẵn sàng tới 1.400 ms. **Sai:** Chỉ báo TTID 180 ms là startup hoàn tất. **Đúng:** Đo TTID, TTFD và TTI riêng; xác định milestone interactive. **Evidence:** startup markers và thao tác search thật.

### 19.3. Case C — Scroll average 60 FPS nhưng có hitch

**Given:** Average gần 60 FPS, nhưng P99 frame duration 90 ms và hai hitch rõ. **Sai:** Báo “60 FPS nên đạt”. **Đúng:** Kiểm distribution, jank count và trace frame miss deadline; điều tra image decode/GC/layout. **Evidence:** raw frame samples, trace và video.

### 19.4. Case D — Flagship tốt, low-end OOM

**Given:** App mở 8 ảnh độ phân giải lớn; flagship không sao, Android low-end bị terminate. **Sai:** Lấy memory flagship làm baseline duy nhất. **Đúng:** Đo peak memory trên low-end, downsample ảnh, bound cache và kiểm process recovery. **Evidence:** heap/native snapshots, memory peak và low-memory behavior.

### 19.5. Case E — Heap nhỏ nhưng process memory lớn

**Given:** Dart heap chỉ 60 MB nhưng total process footprint 300 MB. **Sai:** Tối ưu Dart heap và kết luận memory đã thấp. **Đúng:** Phân tích engine/native/image/GPU buffers, process RSS/PSS/physical footprint và cache. **Evidence:** runtime heap + OS process memory + native allocations.

### 19.6. Case F — Memory tăng qua 20 lần mở detail

**Given:** Residual memory tăng sau mỗi vòng mở/đóng màn chi tiết. **Sai:** Gọi ngay là leak hoặc chấp nhận vì GC sẽ chạy. **Đúng:** Chạy soak, heap snapshots, allocations, inspect references/listeners/caches; phân biệt allocator plateau với unbounded growth. **Evidence:** growth trend và retained objects.

### 19.7. Case G — APK lớn hơn nhưng download split không đổi

**Given:** Universal APK tăng 10 MB, nhưng Play delivered device-specific download tăng 1 MB. **Sai:** Báo user phải tải thêm 10 MB. **Đúng:** So cùng device variant, artifact và download estimate; xem App Bundle delivery. **Evidence:** App Bundle Explorer/APK Analyzer.

### 19.8. Case H — IPA upload không bằng App Store download

**Given:** IPA upload lớn hơn thinned variant. **Sai:** Lấy IPA upload làm kích thước mọi user tải. **Đúng:** Dùng Xcode app thinning report/App Store Connect và ghi compressed/uncompressed size. **Evidence:** variant phù hợp device.

### 19.9. Case I — React Native JS FPS tốt nhưng UI vẫn giật

**Given:** JS frame rate cao nhưng native view animation có hitch. **Sai:** Chỉ nhìn JS monitor. **Đúng:** Đo UI/native frame pipeline và Instruments/Perfetto; kiểm GPU/layout/native module. **Evidence:** trace của cả JS và native.

### 19.10. Case J — KMP shared logic startup tăng

**Given:** Shared module init toàn bộ database/serialization khi app mở dù dashboard không dùng. **Sai:** Đổ lỗi cho “KMP overhead” chung chung. **Đúng:** Trace initialization, lazy-load dependencies phù hợp và đo first-use latency riêng. **Evidence:** signposts phase timing.

### 19.11. Case K — So sánh framework không cùng dataset

**Given:** App A cuộn 100 rows text; app B cuộn 1.000 rows có ảnh. **Sai:** Xếp hạng A nhanh hơn. **Đúng:** Dùng cùng fixture/visual fidelity/cache/pagination/gesture; nếu không thể, báo không so sánh trực tiếp. **Evidence:** fixture hash và journey script.

### 19.12. Case L — Benchmark lab tốt, production chậm

**Given:** Lab P50 tốt, production telemetry cho thấy P95 startup xấu ở OS cũ. **Sai:** Bỏ production vì lab “đã pass”. **Đúng:** Phân nhóm OS/device, bổ sung model vào matrix, kiểm SDK/thermal/network và tạo scenario tái lập. **Evidence:** production cohort aggregate + device lab trace.

### Lưu ý khi trình bày các tình huống

Mỗi case phải tách **triệu chứng**, **giả thuyết**, **phép đo cần thêm**, **kết luận có điều kiện** và **bằng chứng**. Không biến dữ liệu synthetic thành benchmark thực tế của một framework hoặc thiết bị thương mại.

## 20. Ma trận 80 ca kiểm thử hiệu năng (PERF-01 đến PERF-80)

Các mã dưới đây là **đặc tả kiểm thử**, không phải 80 bài đã chạy. Khi thực thi, ghi device/build/OS/framework/fixture/tool/iterations/raw output và PASS/FAIL/NOT_RUN. Một ca chỉ PASS nếu có evidence thực tế và đúng semantics.

### 20.1. Device matrix và môi trường (PERF-01 đến PERF-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-01 | Android low-end supported | Model/SoC/RAM/OS recorded |
| PERF-02 | Android mid-range | Device tier and build metadata recorded |
| PERF-03 | Android 90/120 Hz | Actual refresh rate recorded |
| PERF-04 | Older supported iPhone | Model/OS and memory class recorded |
| PERF-05 | Current iPhone | Device and OS build recorded |
| PERF-06 | iPad split view | Window size/orientation recorded |
| PERF-07 | Emulator vs physical device | Results separated and labeled |
| PERF-08 | Battery/thermal state differs | Run marked/controlled |
| PERF-09 | Background load present | Run repeated or excluded with reason |
| PERF-10 | Network latency varies | Local vs end-to-end scenarios separated |
| PERF-11 | Device storage low | Storage condition captured |
| PERF-12 | Framework/build version changes | Provenance metadata updated |

### 20.2. Startup và launch states (PERF-13 đến PERF-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-13 | Fresh install first launch | Measured separately from cold process |
| PERF-14 | App process killed | Cold process launch measured |
| PERF-15 | Process retained/activity recreated | Warm semantics documented |
| PERF-16 | App background then foreground | Hot resume measured |
| PERF-17 | Splash first frame appears | TTID recorded |
| PERF-18 | Dashboard content ready | TTFD marker semantic verified |
| PERF-19 | Search can accept input | TTI interaction measured |
| PERF-20 | Offline cached dashboard | Network-independent milestone recorded |
| PERF-21 | Remote login required | Auth milestone reported separately |
| PERF-22 | Database migration at launch | Migration cost measured |
| PERF-23 | SDK/plugin init | Phase trace available |
| PERF-24 | 20 launch iterations | P50/P90/P95 and run count available |

### 20.3. Scroll, frame pacing và interaction (PERF-25 đến PERF-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-25 | Same 1000-row fixture | Dataset hash matches |
| PERF-26 | Scroll rows 1→600 | Same gesture profile |
| PERF-27 | 60 Hz device | Deadline interpretation recorded |
| PERF-28 | 90/120 Hz device | High-refresh frame overrun measured |
| PERF-29 | Average FPS looks good | P95/P99/hitches also reviewed |
| PERF-30 | Image cache cold | Cold decode scenario isolated |
| PERF-31 | Image cache warm | Warm cache scenario isolated |
| PERF-32 | Open detail during scroll | Hitch trace captured |
| PERF-33 | Search/filter list | Interaction latency measured |
| PERF-34 | Animation expand/collapse | Separate animation journey |
| PERF-35 | RN JS thread busy | JS and UI/native signals collected |
| PERF-36 | Flutter UI/raster work | DevTools timeline available |

### 20.4. Memory, lifecycle và resource pressure (PERF-37 đến PERF-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-37 | Idle dashboard | Baseline memory recorded |
| PERF-38 | Open 8 large images | Peak memory recorded |
| PERF-39 | Close detail | Residual memory measured |
| PERF-40 | Repeat 20 detail cycles | Growth trend/soak report |
| PERF-41 | Android managed heap | Heap dump/allocation evidence |
| PERF-42 | Android native allocations | Native allocation evidence |
| PERF-43 | iOS physical memory | XCTMemoryMetric/Instruments evidence |
| PERF-44 | Flutter runtime | Dart and process memory distinguished |
| PERF-45 | React Native runtime | JS and native memory distinguished |
| PERF-46 | KMP shared objects | Cross-runtime references reviewed |
| PERF-47 | Low memory warning/pressure | App state recovers safely |
| PERF-48 | Process termination/relaunch | Draft/outbox restoration verified |

### 20.5. App size và storage (PERF-49 đến PERF-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-49 | Android release AAB | Artifact size recorded |
| PERF-50 | Android delivered device variant | Download estimate recorded |
| PERF-51 | APK Analyzer diff | DEX/resources/native/asset delta explained |
| PERF-52 | Universal APK vs split APK | Not reported as same download size |
| PERF-53 | iOS archive/IPA | Not assumed equal to Store download |
| PERF-54 | iOS app thinning export | Variant download/install size recorded |
| PERF-55 | Flutter size analysis | Dart/native/assets breakdown captured |
| PERF-56 | React Native app | JS bundle and native artifact separated |
| PERF-57 | KMP framework link | Framework contribution measured |
| PERF-58 | 500 offline images | App data/cache measured separately |
| PERF-59 | Database growth after migration | Persistent data footprint recorded |
| PERF-60 | Debug vs release artifact | Build mode and comparison validity checked |

### 20.6. Fair comparison, tools và CI (PERF-61 đến PERF-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-61 | Native vs Flutter | Feature/data parity verified |
| PERF-62 | Native vs React Native | Renderer/architecture/version recorded |
| PERF-63 | Native UI + KMP shared logic | Shared/native boundary documented |
| PERF-64 | Flutter profile build | DevTools trace and release confirmation |
| PERF-65 | React Native profiling | Development Mode OFF |
| PERF-66 | Android Macrobenchmark | Startup/FrameTiming metrics captured |
| PERF-67 | iOS XCTest performance | Launch/hitch/memory metrics captured |
| PERF-68 | Perfetto/Instruments trace | Bottleneck hypothesis supported |
| PERF-69 | Repeated runs | Sample count and variance recorded |
| PERF-70 | CI regression threshold | Baseline/device/tool version pinned |
| PERF-71 | CI flaky run | Retry/exclusion reason transparent |
| PERF-72 | Production telemetry regression | Device/OS cohort identified |

### 20.7. User experience và safety (PERF-73 đến PERF-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| PERF-73 | Scroll optimization | Accessibility/semantics unchanged |
| PERF-74 | Image downsampling | Quality/legibility remains acceptable |
| PERF-75 | Startup lazy initialization | First-use latency measured |
| PERF-76 | Cache eviction under pressure | Business records remain intact |
| PERF-77 | Background sync during foreground use | No severe frame/memory regression |
| PERF-78 | Thermal soak | Sustained performance and temperature trend recorded |
| PERF-79 | Optimization changes architecture | Correctness/security/privacy regression checks pass |
| PERF-80 | Final benchmark report | Owner, raw data, decision and limitations present |

### 20.8. Mẫu test chi tiết

~~~text
ID: PERF-26-SCROLL-REPRESENTATIVE-DEVICE
Product: Field Inspection
Device: AND-L-01 (fill actual model and OS build)
Build: release-like, commit and framework version recorded
Given:
  Same 1000 inspection rows and 1000 thumbnails.
  Same decoded image target size, cache state and database index.
  App starts on the same scroll position.
When:
  Execute the fixed swipe journey from row 1 through row 600.
  Repeat 20 iterations after the defined warm-up policy.
Then:
  Collect frame duration/overrun distribution P50/P90/P95/P99.
  Record missed-deadline/jank rate and longest hitch.
  Save trace for worst representative run.
  Verify all rows remain readable and interactions work.
Evidence:
  Fixture hash, gesture script version, raw samples, trace, build ID.
Status: NOT_RUN until executed on the authorized device.
~~~

### 20.9. Thứ tự ưu tiên khi nghiệm thu

Đảm bảo **cùng điều kiện đo và đúng build mode** trước khi đọc kết quả. Nếu PERF-25 dataset khác nhau, PERF-60 debug/release mismatch hoặc PERF-69 sample quá ít, so sánh không đủ tin cậy. Nếu PERF-48 mất draft/outbox hoặc PERF-76 xóa business records, đây là hard failure dù startup/scroll tốt.

## 21. Checklist trước khi đưa ra quyết định kiến trúc

### 21.1. Thiết bị và môi trường

- [ ] Device tiers được chọn theo user base/risk, có low-end và older supported.
- [ ] Model/SoC/RAM/OS/refresh rate/build metadata được ghi.
- [ ] Physical device được dùng cho quyết định ship quan trọng.
- [ ] Thermal, battery, background load, network và cache state được kiểm soát.
- [ ] Các phiên bản không chạy đồng thời trên cùng thiết bị.

### 21.2. Startup

- [ ] Fresh install/first run khác cold process launch.
- [ ] Cold/warm/hot states được định nghĩa.
- [ ] TTID/TTFD/TTI có semantic markers đúng.
- [ ] Startup work/SDK/plugin/database phases có trace.
- [ ] Profile và release build không bị trộn.
- [ ] Median và tail percentiles được báo cùng sample count.

### 21.3. Cuộn/render

- [ ] Dataset/list/image/gesture profile giống nhau.
- [ ] Frame time/overrun/hitch được thu.
- [ ] P95/P99 và jank rate được xem, không chỉ average FPS.
- [ ] 60/90/120 Hz deadlines được diễn giải đúng.
- [ ] Android Macrobenchmark/iOS XCTest/Flutter DevTools/RN profiler dùng đúng workflow.
- [ ] Trace của worst representative run được giữ lại.

### 21.4. Memory

- [ ] Idle baseline, peak và residual được đo.
- [ ] Managed heap và total process footprint phân biệt.
- [ ] Native/image/GPU/runtime allocations được xét.
- [ ] Memory soak lặp đủ và xu hướng được phân tích.
- [ ] Low-memory/process-death restoration không mất dữ liệu.
- [ ] Cache có budget và eviction policy.

### 21.5. App size

- [ ] Debug artifacts không dùng làm release size.
- [ ] Android AAB/delivered split và iOS thinned variants được xét.
- [ ] Download size khác installed size.
- [ ] App bundle khác app data/cache/offline files.
- [ ] JS bundle/Dart AOT/KMP framework contribution được breakdown.
- [ ] Dependency/assets size diff được giải thích.

### 21.6. Fair comparison và decision

- [ ] Feature parity và implementation configuration được công khai.
- [ ] Kết quả Android/iOS được phân tích riêng.
- [ ] CI baseline gắn device/OS/tool/build provenance.
- [ ] Regression có delta tuyệt đối và tương đối.
- [ ] Correctness, accessibility, security, privacy và offline behavior không bị hy sinh.
- [ ] Decision memo nêu assumptions, limitations, trade-offs và owner.
- [ ] Test chưa chạy ghi NOT_RUN.

### 21.7. Definition of Done

~~~text
DEVICE: representative device matrix is justified and recorded.
STARTUP: cold/warm/hot, TTID/TTFD/TTI measured with valid markers.
SCROLL: deterministic journey, frame distribution and hitches captured.
MEMORY: baseline/peak/residual and soak behavior understood.
SIZE: delivered/download/install/app-data figures are distinguished.
FAIRNESS: feature parity, release-like build and same fixtures verified.
TOOLS: platform-native profilers and framework profilers used correctly.
CI: baselines, budgets and provenance are versioned.
SAFETY: no lost data, broken accessibility or unsafe memory behavior.
DECISION: architecture trade-offs documented with evidence.
~~~

## 22. Hai mươi bài tập thực hành độc lập

**Quy ước:** Mỗi bài là một tình huống riêng; không cộng số liệu giữa các bài. Các bảng có số đo synthetic chỉ dùng luyện cách đọc, không phải kết quả framework/thiết bị thật. Nếu đề không cho variance/sample count/OS, không tự bịa confidence hoặc kết luận chung.

### Bài tập 1 — Chọn thiết bị đại diện

Ứng dụng hỗ trợ Android API 26 trở lên và iOS 16 trở lên, người dùng có cả điện thoại low-end, mid-range, flagship và iPad. Hãy đề xuất ma trận 5–6 thiết bị/nhóm, nêu rủi ro mỗi nhóm và dữ liệu telemetry nào giúp xác nhận lựa chọn.

### Bài tập 2 — Phân biệt startup

Một test fresh install mất 2.4 s, cold process launch mất 950 ms, resume foreground mất 180 ms. Vì sao không thể gộp thành một “startup time”? Đề xuất các mốc TTID/TTFD/TTI cho dashboard offline-first.

### Bài tập 3 — TTID nhanh nhưng TTI chậm

Splash xuất hiện 150 ms, dashboard skeleton xuất hiện 400 ms, search sẵn sàng 1.3 s. Product muốn báo startup 400 ms. Bạn cần bổ sung metric và cách diễn giải nào để không đánh lừa người dùng/nhóm quản lý?

### Bài tập 4 — Frame budget

Một device chạy 120 Hz. Tính frame budget danh nghĩa mỗi frame. Scroll P95 frame duration 12 ms, P99 28 ms. Đánh giá theo deadline và nêu vì sao average FPS không đủ.

### Bài tập 5 — Jank tail

Scenario có 1.000 frame, 980 frame hoàn thành nhanh, 20 frame mất 60–100 ms. Dashboard average FPS vẫn khá cao. Chỉ số nào phải xem, trace nào cần lấy và nhóm nguyên nhân nào nên kiểm?

### Bài tập 6 — Fair scroll comparison

Native implementation dùng 1.000 rows + thumbnails 100×100; Flutter dùng 200 rows + ảnh 2.000×2.000; RN dùng cache warm còn native cold. Có thể so P95 scroll không? Hãy liệt kê điều kiện cần chuẩn hóa.

### Bài tập 7 — Memory accounting

Flutter Dart heap 70 MB, total process memory 310 MB; native Kotlin heap 120 MB, PSS 240 MB. Vì sao không thể nói Flutter “tốn RAM hơn 190 MB” chỉ bằng cách trừ hai heap values? Cần lấy thêm metric nào?

### Bài tập 8 — Memory soak

Idle baseline 180 MB; peak 340 MB; residual sau vòng 1 là 205 MB, sau vòng 10 là 250 MB, sau vòng 20 là 310 MB. Đề xuất quy trình điều tra để phân biệt cache growth và leak.

### Bài tập 9 — App size Android

Universal APK 95 MB; Play device-specific delivered estimate 48 MB; installed footprint 130 MB sau cài và 500 MB app data/cache sau 2 tuần. Report nên tách những con số nào? Nếu giảm cache 300 MB, có thể báo app download giảm 300 MB không?

### Bài tập 10 — App size iOS

Xcode archive 120 MB, IPA upload 100 MB, thinned variant 62 MB compressed và 145 MB uncompressed. User download/installed size nào gần nhất với 62/145 MB và nguồn nào xác nhận build đã qua App Store processing?

### Bài tập 11 — Android Macrobenchmark

Bạn cần đo cold startup và scroll list bằng Jetpack Macrobenchmark. Chọn metrics, startup mode, số iterations và giải thích vì sao cần release-like target app. Viết skeleton test hoặc mô tả các bước thiết lập benchmark module.

### Bài tập 12 — iOS XCTest metrics

Bạn cần đo launch tới khi app responsive, scroll hitch và peak memory của màn detail. Chọn các XCTest metrics phù hợp, nêu setup/cleanup để mỗi iteration không bị biến thành hot resume ngoài ý muốn.

### Bài tập 13 — Flutter profile mode

Flutter debug mode có jank nhưng profile mode giảm jank đáng kể. Cần dùng DevTools view/trace nào để phân biệt UI thread và raster thread? Sau tối ưu cần xác nhận ở build nào?

### Bài tập 14 — React Native hai luồng

JS frame rate giảm khi parse một JSON lớn; native UI animation vẫn tương đối mượt, nhưng input/search phản hồi chậm. Giải thích dấu hiệu và cách profiling. Vì sao chỉ nhìn UI FPS hoặc JS FPS đều chưa đủ?

### Bài tập 15 — KMP shared logic

Một app KMP chia sẻ domain/data nhưng dùng SwiftUI và Compose UI riêng. Startup tăng sau khi thêm shared module. Bạn sẽ instrument những phase nào để tách module initialization, serialization, database và UI startup? Vì sao không kết luận “KMP chậm” ngay?

### Bài tập 16 — So sánh synthetic

Trên AND-L-01, cold TTFD P50: Native 820 ms, Flutter 900 ms, RN 980 ms; scroll P95: 12/14/17 ms; memory peak: 230/275/295 MB. Nêu điều có thể kết luận trong phạm vi fixture và ít nhất bốn điều chưa thể kết luận.

### Bài tập 17 — Regression rule

Baseline TTFD P50 500 ms, P95 700 ms. Build mới P50 520 ms, P95 860 ms. Tính delta tuyệt đối/tương đối cho cả hai percentile. Nếu policy fail khi P95 tăng trên 15%, kết quả có vượt gate không? Cần thêm thông tin gì trước khi kết luận.

### Bài tập 18 — CI flakiness

Benchmark scroll chạy 10 lần, 3 lần đầu nóng máy và chậm, 7 lần sau nhanh hơn. Team muốn bỏ 3 lần đầu để đạt PASS. Đánh giá phương pháp, đề xuất warm-up/thermal policy và cách ghi retry/exclusion.

### Bài tập 19 — Chọn optimization

Trace cho thấy scroll jank do decode ảnh 4K trên main/UI thread; memory peak cao vì cache không giới hạn. Đề xuất tối thiểu ba thay đổi và các regression checks cần chạy sau đó.

### Bài tập 20 — Decision memo đa nền tảng

Bạn phải trình bày với lãnh đạo lựa chọn native UI + KMP shared logic hay Flutter/RN shared UI. Hãy lập decision memo dựa trên startup, scroll, memory, size, native integrations, team skills, maintenance và evidence limitations. Nếu chưa có iOS representative device results, bạn phải ghi trạng thái quyết định thế nào?

## 23. Đáp án tham khảo và tự kiểm tra

<details>
<summary>Mở lời giải tham khảo cho 20 bài tập</summary>

**Bài 1 — Ma trận.** Chọn Android low-end (RAM/CPU thấp), Android mid-range (primary), Android high-refresh (90/120 Hz), iPhone đời cũ còn hỗ trợ, iPhone hiện hành và iPad nếu có hỗ trợ tablet/split view. Dùng aggregate device/OS distribution có privacy safeguards, crash/OOM/slow-startup/hitch cohorts để xác nhận. Không chọn chỉ theo thiết bị team đang có.

**Bài 2 — Startup states.** Fresh install bao gồm install/first-run setup; cold process là process không còn nhưng app đã cài; foreground resume là hot. Dashboard offline-first nên báo TTID first frame, TTFD cached rows + primary controls drawn và TTI khi search nhận input/cho kết quả local. Network sync là milestone riêng.

**Bài 3 — TTID vs TTI.** Product không nên báo 400 ms như thời gian dùng được nếu search sẵn sàng ở 1.3 s. Báo TTID/TTFD/TTI, định nghĩa skeleton/interactive; có thể truyền thông first content 400 ms và interactive 1.3 s. Marker phải đo đúng semantics.

**Bài 4 — Frame budget.** 120 Hz ~8,33 ms/frame. P95 12 ms vượt budget danh nghĩa; P99 28 ms là tail rất xấu. Cần frame overrun/hitch rate và trace; average FPS có thể che các frame chậm.

**Bài 5 — Jank tail.** Xem P95/P99, missed deadline, longest hitch và jank rate. Lấy trace/video của worst representative runs, đối chiếu main/UI thread, image decode, GC, GPU/raster, JS event loop và network/DB. Không chỉ đọc average FPS.

**Bài 6 — Fairness.** Không thể so trực tiếp. Cần cùng 1.000 rows, cùng thumbnail dimensions/quality, same cache state, same pagination/virtualization/prefetch, same DB/fixture, same scroll gesture and duration, same release/profile intent, same device/OS, same network. Nếu không thể, đánh dấu INCOMPARABLE.

**Bài 7 — Memory.** Dart heap và Kotlin heap là các managed heap khác định nghĩa, không đại diện total process. So total process footprint trên cùng OS/device/tool; trên Android có PSS/RSS/native allocation; Flutter cần Dart heap + engine/native; iOS cần physical footprint + allocations. Cross-platform cross-OS absolute comparisons phải thận trọng.

**Bài 8 — Soak.** Residual tăng 205→250→310 MB có xu hướng không ổn định. Chụp heap/native allocations ở vòng 1/10/20, inspect retained objects, listeners, image caches, screen references; kiểm cache eviction/bounds và chờ cleanup/GC. So thêm vòng sau, phân biệt cache plateau với unbounded growth.

**Bài 9 — Android size.** 95 MB universal APK là artifact; 48 MB device-delivered estimate gần download hơn; 130 MB installed footprint là app sau cài; 500 MB app data/cache là dữ liệu phát sinh. Giảm cache 300 MB giảm app data/storage, **không** làm app download size giảm 300 MB.

**Bài 10 — iOS size.** 62 MB compressed thinned variant gần download size của variant đó; 145 MB uncompressed gần installed app size. App Store Connect là nguồn chính xác nhất sau store processing; Xcode app thinning size report là estimate trong workflow export. Archive/IPA upload không phải con số user tải.

**Bài 11 — Android Macrobenchmark.** Dùng `StartupTimingMetric` với `StartupMode.COLD` cho cold-process startup; `FrameTimingMetric` cho scroll. Lặp đủ (ví dụ 10–20 iterations), kiểm compilation mode/profile state và dùng release-like target app. Tạo benchmark module, UI Automator selectors và deterministic fixture/setup. Với warm/hot phải chuẩn bị process/activity state tương ứng.

**Bài 12 — XCTest.** `XCTApplicationLaunchMetric(waitUntilResponsive: true)` cho launch responsive, `XCTHitchMetric` cho scroll hitches, `XCTMemoryMetric(application:)` cho memory của app. Setup/cleanup phải đảm bảo launch state đúng, terminate/reset process giữa launch iterations khi cần; nếu chỉ đo detail, launch app/setup trước measurement block.

**Bài 13 — Flutter.** Dùng DevTools Performance view, frame chart/timeline để xem UI thread và raster thread, frame analysis và rebuilds. Profile mode để trace, release build để xác nhận hiệu năng ship; debug mode không đại diện.

**Bài 14 — React Native.** JSON parse lớn chặn JS thread, input/search/JS event handling chậm; native animation có thể vẫn chạy nếu không phụ thuộc JS. Profile JS execution và UI/native frame timeline cùng nhau; chỉ JS FPS không phản ánh native render, chỉ UI FPS không phản ánh JS interaction latency.

**Bài 15 — KMP.** Đặt signposts quanh app entry, shared module init, DI, serialization, database open và first UI frame/interactive. So startup có/không lazy init, đo first-use latency riêng. Có thể bottleneck là dependency graph/IO chứ không phải shared code nói chung.

**Bài 16 — Synthetic comparison.** Trong fixture AND-L-01, native có TTDF/scroll P95/peak memory thấp hơn các số synthetic khác. Chưa thể kết luận framework luôn nhanh hơn, kết quả iOS, production distribution, variance/significance, feature parity thực, plugin mix, size impact business, maintenance/team productivity hoặc năng lượng. Cần thêm device/OS/run metadata và trace.

**Bài 17 — Regression.** P50: +20 ms, +4%. P95: +160 ms, khoảng +22,86% (160/700). Theo policy P95 >15% thì vượt gate. Cần kiểm sample count/variance, cùng device/OS/build/cache state, raw data, trace và policy có điều kiện tuyệt đối/relative nào khác.

**Bài 18 — Flakiness.** Không tự bỏ 3 lần đầu vì chúng có thể đại diện cold/thermal state của user. Định nghĩa warm-up riêng, làm mát thiết bị và kiểm thermal before each measured run; nếu scenario là sustained use, giữ thermal progression trong protocol. Ghi mọi exclusion/retry và lý do; không cherry-pick PASS.

**Bài 19 — Optimization.** Chuyển decode khỏi UI thread, downsample đúng kích thước hiển thị, prefetch có giới hạn, bound image cache/eviction, tránh duplicate copies. Sau thay đổi đo lại scroll P95/P99, memory peak/residual/soak, image quality, cache hit rate, startup, app data và low-memory behavior.

**Bài 20 — Decision memo.** So native UI + KMP shared logic với Flutter/RN shared UI trên từng OS/device tier; ghi metrics, feature parity, native integration coverage, team skill/ownership, release/build size, memory, startup/scroll và maintenance. Nếu thiếu iOS representative results, quyết định **INCONCLUSIVE/HOLD hoặc conditional prototype**, không tuyên bố phương án thắng toàn nền tảng.

</details>

## 24. Tài liệu chính thức và công cụ tham khảo

Các tài liệu dưới đây là nguồn để kiểm tra API/tooling hiện hành. Phiên bản Android Gradle Plugin, Macrobenchmark, Xcode/XCTest, Flutter DevTools và React Native thay đổi theo release; cần đọc docs đúng version dự án. Link không chứng minh benchmark trong bài đã được thực thi trên thiết bị thật.

### 24.1. Android startup và frame metrics

1. **Jetpack Macrobenchmark overview:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
2. **Capture Macrobenchmark metrics:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics
3. **Android Macrobenchmark inspection codelab:** https://developer.android.com/codelabs/android-macrobenchmark-inspect
4. **App startup time:** https://developer.android.com/topic/performance/vitals/launch-time
5. **Perfetto tracing:** https://perfetto.dev/docs/

**Áp dụng:** Macrobenchmark hỗ trợ StartupTimingMetric/FrameTimingMetric/TraceSectionMetric và các startup modes cold/warm/hot; metric documentation mô tả TTID/TTFD, frame overrun và percentile. Chọn đúng scenario/compilation state, không dùng một nhãn startup mà không mô tả process state.

### 24.2. Android memory và app size

1. **Android Studio Memory Profiler:** https://developer.android.com/studio/profile/memory-profiler
2. **Record native allocations:** https://developer.android.com/studio/profile/record-native-allocations
3. **Analyze your build with APK Analyzer:** https://developer.android.com/studio/debug/apk-analyzer
4. **Android App Bundle:** https://developer.android.com/guide/app-bundle
5. **Baseline Profiles:** https://developer.android.com/topic/performance/baselineprofiles/overview
6. **Android Vitals:** https://developer.android.com/topic/performance/vitals

**Áp dụng:** Dùng heap/native allocation profiles để giải thích process memory; APK Analyzer/App Bundle delivery để phân tích code/resources/ABI và size. Baseline Profiles là một phần build/installation condition phải được ghi trong benchmark.

### 24.3. Apple launch, frame, memory và size

1. **Xcode performance and metrics:** https://developer.apple.com/documentation/xcode/performance-and-metrics
2. **XCTest XCTApplicationLaunchMetric:** https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric
3. **XCTest XCTMemoryMetric:** https://developer.apple.com/documentation/xctest/xctmemorymetric
4. **XCTest performance tests:** https://developer.apple.com/documentation/xctest/performance-tests
5. **Gathering information about memory use:** https://developer.apple.com/documentation/xcode/gathering-information-about-memory-use
6. **Preventing memory-use regressions:** https://developer.apple.com/documentation/xcode/preventing-memory-use-regressions
7. **Reducing your app’s size:** https://developer.apple.com/documentation/xcode/reducing-your-app-s-size
8. **Monitoring your app’s storage metrics:** https://developer.apple.com/documentation/xcode/monitoring-your-app-s-storage-metrics

**Áp dụng:** XCTest có launch/hitch/memory/CPU/storage metrics; Instruments dùng để phân tích CPU, allocations, leaks, hitches và energy. Đo size bằng app thinning report và App Store Connect thay vì lấy archive/IPA upload làm download size thực tế.

### 24.4. Flutter performance và size

1. **Flutter performance profiling:** https://docs.flutter.dev/perf/ui-performance
2. **DevTools Performance view:** https://docs.flutter.dev/tools/devtools/performance
3. **Improving rendering performance:** https://docs.flutter.dev/perf/rendering-performance
4. **Measuring app size:** https://docs.flutter.dev/perf/app-size
5. **DevTools App Size tool:** https://docs.flutter.dev/tools/devtools/app-size

**Áp dụng:** Profile mode gần release và giữ tracing capabilities; DevTools xem frame chart/timeline/UI-raster work; app size analysis phân rã Dart AOT/native/assets. Debug build không đại diện performance/size release.

### 24.5. React Native performance

1. **React Native Performance Overview:** https://reactnative.dev/docs/performance
2. **React Native Profiling:** https://reactnative.dev/docs/profiling
3. **React Native FlatList:** https://reactnative.dev/docs/flatlist

**Áp dụng:** Quan sát JS thread và UI/native frame pipeline; Development Mode phải tắt khi profiling. Dùng profiler phù hợp RN version/architecture và kiểm list virtualization với dataset thật.

### 24.6. Gợi ý phương pháp đo

- Giữ cùng device/OS/build mode/dataset/cache state và deterministic user journey.
- Lưu raw samples và trace, không chỉ screenshot dashboard.
- So median và tail percentiles; giải thích variance/outliers.
- Đo Android/iOS riêng trước khi tổng hợp theo user population.
- Dùng profile trace để tìm bottleneck, release build để xác nhận.
- Báo download size/installed size/app data riêng.
- Chỉ kết luận trong phạm vi device matrix đã đo.

### 24.7. Mẫu trạng thái kiểm thử trung thực

~~~yaml
benchmark_id: "FI-PERF-001"
device_matrix: "NOT_RUN"
android_macrobenchmark: "NOT_RUN"
ios_xctest_metrics: "NOT_RUN"
flutter_profile_trace: "NOT_RUN"
react_native_profile_trace: "NOT_RUN"
memory_soak: "NOT_RUN"
android_delivered_size: "NOT_RUN"
ios_thinned_size: "NOT_RUN"
cross_platform_parity: "NOT_VERIFIED"
production_telemetry: "NOT_AVAILABLE"
decision: "PENDING"
~~~

Không ghi PASS khi chỉ có tài liệu hướng dẫn hoặc code skeleton; trạng thái phải phản ánh bằng chứng thực tế.

## 25. Tổng kết

**Đo startup, cuộn, bộ nhớ và kích thước trên thiết bị đại diện là điều kiện để so sánh kiến trúc mobile có trách nhiệm.** Một máy flagship, một debug build hoặc một demo ngắn không đại diện trải nghiệm user thật. Chọn thiết bị theo tier, OS, RAM, refresh rate và rủi ro; cố định fixture, cache, network, thermal state, build mode và thao tác trước khi so.

Startup cần tách **fresh install, cold process, warm và hot resume**, đồng thời báo TTID, TTFD và TTI theo mốc có ý nghĩa. Scroll cần frame-time distribution, frame overrun, jank/hitch và P95/P99; average FPS có thể che những frame làm người dùng thấy khựng. Memory cần đo idle baseline, peak, residual và soak trend, phân biệt managed heap với total process footprint/native/image/GPU memory. App size cần tách developer artifact, download size, installed size và app data/cache; Android AAB delivery và iOS app thinning khiến file upload không đại diện file user tải.

**Native, Flutter, React Native và Kotlin Multiplatform phải được đo theo implementation thực tế.** Dùng Android Macrobenchmark/Perfetto/Profiler, XCTest/Instruments, Flutter DevTools profile và React Native profiling với đúng release-like build và cùng journey. KMP cần mô tả rõ shared logic hay shared UI; RN cần nhìn JS và native UI; Flutter cần xem UI/raster/runtime; native cũng có thể chậm nếu initialization, database, image decode hoặc layout không hợp lý.

Một benchmark tốt có **protocol tái lập, raw data, trace, baseline, device/build provenance và decision rule**. Phân tích theo từng platform/device tier trước, sau đó mới tổng hợp theo tỷ trọng người dùng. Không bỏ các run chậm không có lý do, không so min với median, không gộp lab với production và không tự động cập nhật baseline để che regression.

Tối ưu phải dựa bottleneck đã xác minh. Chuyển decode khỏi UI thread, giới hạn image cache, lazy initialization, list virtualization, baseline profiles hoặc giảm dependency chỉ là giải pháp khi trace cho thấy vấn đề tương ứng. Không đánh đổi dữ liệu offline, accessibility, security, privacy hay correctness để làm startup/scroll đẹp hơn.

Bộ **12 tình huống, 80 ca PERF-01..PERF-80 và 20 bài tập có đáp án** trong bài là tài liệu học tập và đặc tả test; chưa phải kết quả đã chạy trên thiết bị. Với sản phẩm thật, chỉ ghi PASS khi có build, device, OS, fixture, iterations, raw output và trace. Nếu thiếu iOS/Android representative evidence, kết luận đúng là **INCONCLUSIVE/HOLD**, không tuyên bố một framework thắng toàn bộ nền tảng.

Nguyên tắc ghi nhớ: **đo cùng một trải nghiệm trên thiết bị đại diện, dùng build gần release, phân tích startup/frames/memory/size theo đúng định nghĩa và quyết định dựa trên bằng chứng của cả Android lẫn iOS.**
