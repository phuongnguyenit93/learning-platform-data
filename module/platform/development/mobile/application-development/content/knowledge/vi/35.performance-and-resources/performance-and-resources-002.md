# Đo cold start, warm start và thời gian sẵn sàng tương tác

## 1. Mở ứng dụng nhanh chưa có nghĩa là dùng được ngay

Người dùng chạm biểu tượng ứng dụng, nhìn thấy giao diện trong chưa đầy một giây nhưng phải đợi thêm hai giây mới có thể mở ghi chú, tìm kiếm hay lưu bản nháp. Nếu nhóm chỉ đo **thời gian xuất hiện khung hình đầu tiên**, bản phát hành có thể được báo là “nhanh” trong khi tác vụ thực tế vẫn bị chặn bởi tải dữ liệu, khóa cơ sở dữ liệu, overlay hoặc quyền truy cập chưa kiểm tra xong.

Để đánh giá trải nghiệm khởi động đúng, cần **phân loại trạng thái tiến trình**, **định nghĩa điểm bắt đầu/kết thúc**, **đo trên cấu hình có thể lặp lại** và **kiểm xem thao tác trọng yếu thực sự hoạt động**. Android và iOS có cơ chế lifecycle, profiling và thuật ngữ khác nhau; không nên ghép các số từ hai hệ điều hành vào cùng một biểu đồ “cold/warm” khi chưa chuẩn hóa ý nghĩa của từng kịch bản.

Bài thuộc chương **Hiệu năng và tài nguyên** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS dùng SDK gốc, hiểu vòng đời, quyền, lưu trữ offline và tác vụ nền; khi lựa chọn giải pháp đa nền tảng cũng cần kiểm riêng phần khởi động và chuyển sang màn hình native. **SPECIAL_NOTE rỗng**, không có dữ liệu bài tập riêng do Prime cung cấp; fixture FieldNotes bên dưới là dữ liệu tổng hợp cho riêng bài học này.

**Mục tiêu không phải đạt một ngưỡng số phổ quát bằng cách che splash screen lâu hơn hay bỏ qua dữ liệu cần thiết**, mà là đo đúng khoảng thời gian từ hành động của người dùng đến trạng thái **đáp ứng tác vụ theo tiêu chí chấp nhận đã định nghĩa**.

### 1.1. Sau bài học, người học làm được gì?

1. Phân biệt **cold/warm/hot Android**, **process launch/resume iOS** và trạng thái **prewarmed/cached**.
2. Định nghĩa **first frame, meaningful content, TTID, TTFD** và một chỉ số **time to interactive readiness (TTI-app)** do sản phẩm kiểm soát.
3. Xây protocol đo với **cùng binary, OS/device profile, tài khoản/dữ liệu, trạng thái mạng, pin/nhiệt và compilation mode**.
4. Dùng **Android Jetpack Macrobenchmark, StartupTimingMetric, reportFullyDrawn, Perfetto/System Trace và Android vitals** đúng mục đích.
5. Dùng **XCTest XCTApplicationLaunchMetric, XCUITest, Instruments App Launch, os_signpost và MetricKit** với chú thích phiên bản.
6. Tính **median, p90, p95**, hiểu **nearest-rank percentile** và giới hạn mẫu nhỏ.
7. Phân tích bottleneck **process/DI, main thread, database, network, render, first interaction** mà không làm mất chức năng.
8. Thiết kế hồi quy **cold start, resume và offline interactive readiness** trên Android/iOS, giữ bằng chứng đúng build.
9. Làm các bài thực hành từ fixture, tự đối chiếu kết quả và lập quyết định release dựa trên rủi ro.

## 2. Ba mốc thời gian không được đánh đồng

| Mốc | Viết tắt trong bài | Ý nghĩa | Câu hỏi chưa được trả lời |
|---|---|---|---|
| **First visible app frame** | **FF** | Hệ điều hành đã render khung hình giao diện đầu tiên. | Nội dung chính đã có chưa? Nút có hoạt động không? |
| **Primary content presented** | **PC** | Danh sách/empty/offline/error state có ý nghĩa đã được trình bày. | Thao tác quan trọng có bị overlay, auth gate hoặc khóa DB chặn không? |
| **Interactive readiness** | **TTI-app** | Người dùng có thể bắt đầu và hoàn thành thao tác cốt lõi trong trạng thái hợp lệ, không chờ một bước khởi tạo cần thiết. | Các tác vụ nền không thiết yếu có thể vẫn đang chạy. |

Trên Android, hệ thống cung cấp **TTID (Time to Initial Display)**, thường tương ứng FF theo cơ chế báo cáo của nền tảng, và **TTFD (Time to Full Display)** khi **app báo hoàn tất bằng reportFullyDrawn**. **TTFD phụ thuộc thời điểm app phát tín hiệu**, không chứng minh mọi khả năng tương tác được kiểm thực tế. Trên iOS, **XCTApplicationLaunchMetric** và công cụ App Launch đo quá trình launch theo định nghĩa của Apple; bài sử dụng tên **TTI-app** như metric **tự định nghĩa trong sản phẩm**, không khẳng định Apple công bố một chỉ số hệ thống cùng tên. Xem [Android App startup time](https://developer.android.com/topic/performance/issues/launch-time) và [Apple XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric).

### 2.1. TTI-app cần một acceptance contract

Ví dụ FieldNotes mở vào danh sách ghi chú. Định nghĩa **readyForPrimaryAction** khi:

- Màn đích đã được chọn đúng theo session/user đang đăng nhập.
- Local database/repository có thể trả **danh sách hợp lệ hoặc empty state thực**, không bị chặn bởi migration.
- Nút **Tạo ghi chú** hiển thị và **enabled/tappable**; có thể mở editor.
- Editor cho phép nhập và **lưu local** ngay cả khi offline theo yêu cầu sản phẩm.
- Không có global blocking overlay, startup modal bắt buộc chưa xử lý hoặc dữ liệu tài khoản khác lộ ra.

**Không bắt buộc** ảnh thumbnail phụ, analytics upload, remote recommendations hay prefetch toàn bộ lịch sử phải hoàn tất nếu chúng không cản tác vụ. Ngược lại, nếu danh sách là màn chính mà dữ liệu phải tải trước để quyết định quyền xem/sửa, **placeholder đẹp không đủ**.

### 2.2. “Button enabled” chưa phải kiểm chứng hành động

Tín hiệu **readyForPrimaryAction=true** do app phát là **instrumentation**. Bằng chứng mạnh hơn là UI test **tìm nút, chạm, mở editor, nhập dữ liệu và hoàn tất thao tác thử nghiệm**. Không nên thực hiện ghi thật trên mọi phiên đo telemetry của người dùng; dùng **synthetic test account và UI automation** để xác minh marker, sau đó đo marker nhẹ trong production.

### 2.3. Đừng đổi nghĩa giữa các release

Nếu phiên bản 2.4.0 coi ready khi **nút Tạo** enabled, nhưng 2.4.1 đổi marker thành **splash đã biến mất**, thời gian có thể “cải thiện” giả. Phải version hóa **readiness contract** và ghi thay đổi trong release report; việc sửa code phát marker không được âm thầm thay acceptance criteria.

## 3. Vòng thời gian của một lần khởi động

~~~mermaid
sequenceDiagram
    participant U as User / OS launch request
    participant OS as Android/iOS runtime
    participant App as App process / UI thread
    participant DB as Local storage
    participant UI as Main screen
    U->>OS: Launch hoặc activate app
    Note over OS: t0 (platform measurement boundary)
    OS->>App: Process / activity / scene lifecycle
    App->>UI: First app frame (FF)
    UI-->>U: Thấy UI/skeleton
    par Data initialization
        App->>DB: Read session + local notes
        DB-->>App: Consistent local snapshot
    and UI activation
        App->>UI: Enable primary actions
    end
    UI-->>U: Primary content + action usable
    Note over App,UI: TTI-app marker theo hợp đồng sản phẩm
    App-->>OS: Android reportFullyDrawn khi phù hợp
    U->>UI: Tap Tạo ghi chú
    UI-->>U: Editor hoạt động (test oracle)
~~~

### 3.1. Không trừ mốc thời gian của hai đồng hồ khác nhau

**t0 hệ thống** có thể bắt đầu khi OS nhận launch intent/activation; **ProcessInfo.systemUptime** hoặc đồng hồ monotonic trong app chỉ bắt đầu quan sát được **sau khi process được tạo**. Chênh lệch giữa hai mốc **không thể suy từ một log timestamp theo đồng hồ wall-clock**. Dùng các timestamps cùng clock domain hoặc trace correlation có định nghĩa nguồn rõ.

### 3.2. Thời gian tới màn hình và tới dữ liệu là hai trục

Nếu app render shell ở 700 ms rồi tải note trong 1.200 ms, FF có thể tốt nhưng PC/TTI chậm. Nếu app cố tải tất cả dữ liệu trước khi render, PC có thể xuất hiện đồng thời FF nhưng first frame chậm hơn. **Không có chiến lược luôn đúng**: tối ưu theo tác vụ người dùng và trạng thái offline/permission thực tế.

### 3.3. Một thiết bị không tạo một “giá trị startup” duy nhất

Thời gian khác nhau khi process chưa tồn tại, app đang chạy background, có session token đã cache, database lớn, cold disk cache sau reboot, prewarm được OS hoặc compilation profile khác. Hãy đo **một kịch bản và một metric trên một thiết bị/profile xác định** thay vì công bố một số chung cho mọi tình huống.

## 4. Android: cold, warm, hot là các trạng thái của app start

Tài liệu [Android App startup time](https://developer.android.com/topic/performance/issues/launch-time) phân biệt ba trạng thái theo công việc hệ thống cần làm khi người dùng khởi chạy màn của ứng dụng.

| Android start | Trạng thái/điều kiện tiêu biểu | Việc cần làm | Rủi ro đo sai |
|---|---|---|---|
| **Cold** | Process app chưa tồn tại | Process creation, app init, Activity init, UI first draw | App process vẫn sống hoặc profile/cache không được ghi lại. |
| **Warm** | Có thể process còn sống nhưng Activity/UI phải khởi tạo lại; Android có các trạng thái trung gian | Một phần init/layout xảy ra lại | Đồng nhất mọi warm với “process chắc chắn đã chết”. |
| **Hot** | Host Activity/UI còn trong bộ nhớ, chuyển foreground | Resume/refresh và có thể render lại | Coi hot như cold vì chỉ “mở lại icon”. |

**Chú ý:** Android gọi **warm** cho nhiều trạng thái trung gian, thậm chí sau một số memory eviction; **đừng mô tả một quy tắc process sống/chết tuyệt đối** cho mọi lần warm. Trong benchmark, **StartupMode.COLD/WARM/HOT** là cách thiết lập workload cụ thể của thư viện, cần ghi rõ cả cấu hình và điều kiện dữ liệu.

### 4.1. Cold Android không có nghĩa “xóa toàn bộ dữ liệu ứng dụng”

Cold startup chủ yếu nói **process chưa có**. Xóa app data, logout, wipe Room DB hoặc clear system caches có thể biến một lần đo thành **first-install setup/migration** khác hẳn khởi động lạnh thường gặp. Nếu muốn đo **first-ever launch** thì tạo kịch bản riêng với trạng thái “fresh install” và báo kết quả riêng.

### 4.2. Warm Android không phải iOS warm launch

Apple có cách dùng **warm launch** cho trường hợp **process phải khởi động lại nhưng phụ thuộc/bộ nhớ hệ thống đã được cache**, trong khi **resume** là process vẫn tồn tại. Vì vậy kết quả Android **StartupMode.WARM** không trực tiếp tương đương “iOS warm launch”. Phải so hành vi theo **process lifecycle và cùng user intent**, không chỉ theo tên. Xem [Apple Reducing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time).

### 4.3. Hot start cũng có thể chậm

App quay foreground có thể phải làm **session refresh, đọc lại DB, đồng bộ cache, tạo lại View bị trim hoặc recompose SwiftUI/Compose**. Nếu người dùng thấy màn nhưng input bị chặn bởi một blocking overlay, **resume nhanh theo framework** không bảo đảm TTI-app nhanh.

## 5. iOS: launch, resume, prewarming và caches

Theo [Apple Reducing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time), trên iOS **activation** có thể là **launch** nếu process phải khởi động hoặc **resume** nếu process còn sống (kể cả đang suspended). Khi launch, **cold/warm** phản ánh trạng thái caches/page data; **force quit rồi launch lại thường được xem như warm launch**, không phải tương đương “cold từ reboot” trong mọi trường hợp.

| iOS scenario cần ghi | Ý nghĩa | Cách đo nên dùng |
|---|---|---|
| **Launch sau reboot/thiếu cache** | Gần với cold launch theo điều kiện cold caches | Instruments App Launch trên thiết bị được kiểm soát, ghi cache/reboot. |
| **Launch sau terminate/force quit** | Process tạo mới nhưng system caches có thể còn ấm | XCTApplicationLaunchMetric và App Launch profile, gắn nhãn **process launch / warm-cache**. |
| **Resume từ background/suspended** | Process còn sống, scene/app được activate | Time-to-usable sau activation; Instruments/MetricKit resume metrics phù hợp. |
| **Prewarmed/optimized launch** | OS đã làm một phần công việc trước lúc user mở | Phân đoạn riêng; không coi latency process marker là toàn bộ user-facing launch. |

### 5.1. Không cố ép iOS vào StartupMode.COLD/WARM/HOT

**StartupMode** là API của Android Macrobenchmark, không tồn tại dưới dạng cùng ngữ nghĩa trong XCTest. Một iOS test app.terminate() rồi app.launch() tạo **new process activation trong điều kiện test**, không chứng minh “cold disk/cold OS” như một lần khởi chạy ngay sau reboot.

### 5.2. iOS prewarming làm cách đo naive sai lệch

Hệ điều hành có thể **chuẩn bị một phần process hoặc caches trước khi user chạm icon**; một marker đặt trong app lifecycle có thể được kích hoạt ngoài cửa sổ user-perceived activation. Không lấy **app didFinishLaunching timestamp** làm t0 người dùng trong mọi điều kiện. Apple cung cấp **optimized time to first draw** và **prewarming-related metrics**; đọc theo API/version và phân đoạn riêng khi phân tích dữ liệu thực. Xem [MetricKit](https://developer.apple.com/documentation/metrickit).

### 5.3. Một chỉ số iOS cần định nghĩa mốc bắt đầu

Trong fixture này, **Launch FF** dùng số từ công cụ launch profiling có mốc theo định nghĩa Apple; **TTI-app** là khoảng từ **test harness gửi activation/launch request** đến khi **marker action-ready và UI assertion** đạt. Nếu muốn so TTI-app với metric hệ thống, cần bảo đảm t0 có cùng nghĩa hoặc nêu rõ chúng chỉ là **hai phép đo khác nhau trên cùng scenario**.

## 6. Fixture FieldNotes: một ứng dụng sổ tay offline-first

Ứng dụng giả định có danh sách ghi chú của **USER-A** và nút **Tạo ghi chú**. Người dùng có thể mở editor, nhập **Kiểm tra van A**, lưu bản nháp trong local DB ngay cả khi offline. Ảnh thumbnail và đồng bộ server có thể về sau, nhưng **không được chặn thao tác tạo/lưu local**.

| Trường | Android | iOS |
|---|---|---|
| App build ứng viên | **AND-2.4.0-24070** | **IOS-2.4.0-150** |
| OS profile minh họa | **Android API 35** | **iOS 18** |
| Device profile | **AND-PROFILE-A, physical phone** | **IOS-PROFILE-A, physical phone** |
| Test account | USER-A synthetic | USER-A synthetic |
| Local dataset | 120 ghi chú, có **NOTE-101** | 120 ghi chú, có NOTE-101 |
| User action | Mở app → Tạo → editor usable | Mở app → Tạo → editor usable |
| Network | Stub endpoint 150 ms ổn định; offline case riêng | Cùng policy, endpoint giả lập |
| Session | Token hợp lệ, không cần interactive login | Token hợp lệ |
| UI locale | vi-VN, font scale 1.0 | vi-VN, Dynamic Type mặc định |
| Compilation/optimization | Release-like/profileable; ghi CompilationMode | Release-like/profile configuration, symbolized |
| Power/thermal | Pin đủ, không low-power/thermal throttling | Pin đủ, không Low Power/thermal throttling |

**Các con số là fixture của riêng bài**, không phải kết quả đo trên phần cứng thực. Những chuỗi AND-/IOS- là nhãn build mẫu, không phải artifact đã tồn tại. Android và iOS có **bộ sample riêng**; không lấy đơn vị hay thời gian start mode của nền tảng này làm baseline của nền tảng kia.

### 6.1. Readiness contract của FieldNotes v1

**READY = màn danh sách hợp lệ đã render, session owner được xác minh, nút Tạo ghi chú nhận thao tác và repository cho phép lưu local**. Nếu local DB không có ghi chú, **empty state hợp lệ** vẫn có thể READY. Nếu offline nhưng cache/local repository hợp lệ, **offline banner không phải blocker**. Nếu màn chỉ có skeleton chưa thể mở editor, **chưa READY**.

### 6.2. Cột mốc được ghi

| Marker | Ví dụ tên | Nguồn |
|---|---|---|
| System launch/activation | **t0-platform** | OS/benchmark harness |
| First frame | **FF** | Android TTID / iOS launch profiler |
| App fully drawn | **TTFD-Android** | reportFullyDrawn khi app tự phát |
| App ready | **READY-FieldNotes-v1** | marker monotonic của app + trạng thái |
| User action proof | **OpenEditorSucceeded** | Macrobenchmark/UI test có tap/assert |

### 6.3. Trạng thái kiểm thử độc lập

Đo riêng **Android cold/warm/hot**, **iOS process launch/resume**, **offline local ready**, **first install/migration** nếu có. Không chuyển dữ liệu từ case này sang case khác khi reset; nếu cần so cache warmed vs cache cold, định nghĩa điều đó trong scenario trước khi chạy.

## 7. Bộ số đo tổng hợp để tính toán

Các giá trị bên dưới là **millisecond (ms)**, mỗi dòng một **nhóm 10 giá trị đã sắp xếp tăng để dễ tính percentile**. Đây là **số đo giả lập**, không phải 10 runs thực; các nhóm được coi là **những sample sets riêng** và **không ghép cùng vị trí trong hai nhóm để suy ra thời gian của một run**.

| Nhóm metric | 10 giá trị đã sắp xếp (ms) |
|---|---|
| **A-C-FF** Android cold TTID | 620, 640, 660, 680, 700, 720, 740, 760, 780, 1200 |
| **A-C-FD** Android cold reported TTFD | 1050, 1090, 1110, 1130, 1150, 1170, 1190, 1210, 1250, 1980 |
| **A-C-TTI** Android cold TTI-app | 1190, 1220, 1240, 1270, 1300, 1330, 1360, 1400, 1460, 2200 |
| **A-W-FF** Android warm TTID | 260, 280, 300, 320, 330, 340, 360, 380, 420, 550 |
| **A-H-FF** Android hot first-display proxy | 110, 120, 125, 130, 135, 140, 145, 155, 170, 240 |
| **I-L-FF** iOS process launch first frame | 510, 540, 560, 580, 600, 620, 640, 660, 700, 980 |
| **I-L-TTI** iOS process launch TTI-app | 820, 850, 880, 900, 920, 950, 980, 1000, 1040, 1490 |
| **I-R-TTI** iOS resume TTI-app | 120, 130, 140, 150, 160, 170, 180, 190, 210, 290 |

Trong fixture, **A-C-FD thấp hơn A-C-TTI** ở phần lớn phân vị vì app đang phát **fully drawn trước khi primary action thật sự được kích hoạt**. Đây là **vấn đề instrumentation có chủ đích để phân tích**, không phải khẳng định Android TTID/TTFD luôn sai. Trên hệ thống đo đúng, tín hiệu fully drawn nên bám sát hợp đồng sẵn sàng sử dụng mà app đã xác định.

### 7.1. Tập mẫu sau cải thiện để so sánh

Một nhánh giả định **A-C-TTI-FIX** trên build Android mới **AND-2.4.0-24071** với **cùng protocol**:

~~~text
920, 980, 1010, 1030, 1050, 1070, 1100, 1120, 1150, 1380 (ms)
~~~

Nhánh này chỉ thay **Android cold TTI-app**; không suy rằng iOS, Android warm, TTFD hoặc pin cũng tự cải thiện. Để kết luận cải thiện thật, production cần **nhiều repeats/devices, CI noise controls, regression hypothesis và thống kê phù hợp**.

### 7.2. Một outlier không tự động là dữ liệu bỏ đi

Giá trị **2200 ms** trong A-C-TTI có thể đến từ disk I/O, contention, initialization hoặc random thermal scheduling. Không xóa vì “trông xấu”. Kiểm trace/metadata của run; chỉ loại mẫu nếu có **lỗi thiết lập đã định nghĩa trước** (ví dụ runner không gửi launch request) và ghi số lần bị loại.

### 7.3. Tất cả phép tính dùng cùng đơn vị

**1000 ms = 1 s**. Khi thống kê trên code/test logs, không trộn **nanoseconds từ clock monotonic, milliseconds từ Macrobenchmark và seconds từ wall-time logs**. Chuyển đơn vị và định nghĩa **t0/tend** trước khi tính percentiles.

## 8. Thiết kế giao thức đo trước khi chọn công cụ

Một benchmark có ý nghĩa phải giữ **workload và môi trường xác định**. Nếu bản cũ đo release APK trên máy mát còn bản mới đo debug APK trên máy nóng, so chênh lệch 300 ms không có giá trị kết luận.

| Nhóm điều kiện | Phải ghi |
|---|---|
| **Tác vụ** | Entry point, deeplink/launcher, màn đích, readiness contract version. |
| **Start mode** | Android COLD/WARM/HOT hoặc iOS new-process/cache-warm/resume. |
| **Binary** | Version, build ID/hash, release/profileable, compiler/linker settings, ABI. |
| **Thiết bị** | Model, chip, RAM, OS build, screen refresh, emulator hay physical. |
| **System state** | Power mode, thermal state, battery, background workloads, screen/lock state. |
| **App state** | Đăng nhập, số notes, DB schema/migration, disk caches, state restoration. |
| **Network** | Online/offline, stub/server endpoint, timeout, RTT, cache warm/cold. |
| **Compilation** | Android Baseline Profile, JIT/AOT, CompilationMode; iOS optimized build. |
| **Đo lường** | Metric name, t0/tend, clock source, warmups, iterations, outlier policy. |
| **Bằng chứng** | Result file, trace, unit, start-mode config, CI job/run ID và checksum. |

### 8.1. Lặp có kiểm soát và tính độc lập

Đo ít nhất một **giai đoạn warmup khi protocol yêu cầu**, sau đó nhiều vòng có **setup/teardown đúng start mode**. Không để vòng hai hưởng lợi từ cache của vòng một mà vẫn gọi chúng là **cùng cold condition**. Trong production, tăng số mẫu để ước lượng tail percentile ổn định; **10 mẫu của bài chỉ để học toán**, không phải chứng nhận p95 dùng cho SLA thực tế.

### 8.2. A/B cùng thiết bị cần cân bằng thứ tự

Để so build A và B, nếu chỉ chạy A lúc sáng máy mát rồi B lúc chiều máy nóng, **thermal drift** gây thiên lệch. Có thể dùng **A-B-B-A** hoặc nhiều block đảo thứ tự trên cùng thiết bị, có cooldown, theo đúng cache setup. Chạy song song trên hai thiết bị khác model không cho phép quy chênh lệch hoàn toàn do code.

### 8.3. Chế độ release-like và profiler

**Android debug build** có instrumentation/debuggable overhead, **iOS Debug** thiếu compiler optimizations và chứa debugger work; cả hai có thể phóng đại launch time. Dùng **release-like/profileable artifact** cho benchmark, đồng thời giữ khả năng symbolicate/trace. Khi phải bật tracing chi tiết, ghi overhead và đối chiếu một run ít instrumentation.

### 8.4. Kiểm tra tính công bằng của data

Một lần chạy với **0 notes** và lần chạy với **120 notes** không tương đương. Nếu sau cải thiện nhóm “bỏ” công đoạn local DB và màn chỉ hiển thị skeleton, cần chứng minh contract ready không bị thay đổi. Ngay cả test account vẫn là synthetic, **owner filter** và schema migration cũng phải giống nhau.

## 9. Android đo nhanh bằng Logcat và adb: công cụ chẩn đoán ban đầu

Android có thể báo **Displayed package/.Activity: +...** trong Logcat để xem TTID. Dòng **Fully drawn** xuất hiện khi app gọi reportFullyDrawn theo điều kiện hệ thống. Đây là **chỉ số runtime hữu ích để triage**, nhưng bộ đo chính dùng Macrobenchmark/trace khi cần so phiên bản.

~~~bash
# Ví dụ trên máy đã cài Android SDK platform-tools:
adb shell am start -W -n dev.example.fieldnotes/.MainActivity

# Tìm dòng Displayed và Fully drawn trong Logcat.
adb logcat -d -s ActivityTaskManager ActivityManager
~~~

**Quan trọng:** package/activity là **placeholder** phải thay bằng app thật. Output của **am start -W** như ThisTime/TotalTime/WaitTime có **điểm bắt đầu và quy tắc riêng**, không được lấy bất kỳ trường nào rồi đổi tên thành TTI. Nếu đã chạy app, lệnh có thể chỉ bring-to-front (hot) thay vì tạo process mới. Ghi start mode thực trước khi dùng số.

### 9.1. Không dùng force-stop như một phép xóa mọi cache

**adb shell am force-stop package** có thể dùng chuẩn bị một kịch bản process-not-running nếu phù hợp, nhưng nó còn thay đổi **trạng thái stopped của package/scheduling behavior**; không đồng nghĩa reboot, fresh install hoặc iOS app termination. Dùng **Macrobenchmark StartupMode** để thiết lập lặp nhất quán cho phép đo Android chính, trừ khi scenario cần force-stop có chủ đích.

### 9.2. Khi nào Logcat đủ?

Khi một PR làm TTID tăng từ khoảng 600 ms lên 3.000 ms trên cùng máy, Logcat là tín hiệu ban đầu tốt để mở trace. Khi chênh lệch chỉ khoảng 30 ms hoặc có nhiều variability, **không dùng một dòng Displayed** để quyết định regression; chạy sample set có cùng compilation/thermal/fixture conditions.

### 9.3. Dòng Displayed chưa có nội dung thực

Nếu UI vẽ splash/skeleton trong 650 ms rồi local DB migration chặn 2.000 ms, TTID có thể vẫn 650 ms. Điều đó **không phản ánh nhiệm vụ người dùng hoàn thành**. Thu thêm TTFD và test tương tác, phân đoạn theo trạng thái mạng/DB; không dùng TTID làm đại diện duy nhất.

## 10. Android Macrobenchmark: StartupTimingMetric

[Android Jetpack Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) cung cấp module test riêng với **MacrobenchmarkRule**, **StartupTimingMetric** và **StartupMode**. Nó thiết lập start mode, lặp đo và tạo system traces để điều tra. **Khuyến nghị thiết bị vật lý** khi dùng để ra quyết định hiệu năng; emulator dễ bị noise do tài nguyên host và không đại diện sức mạnh điện thoại thực.

### 10.1. Skeleton JUnit Kotlin cho cold

~~~kotlin
import androidx.benchmark.macro.CompilationMode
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
class FieldNotesStartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStart() = benchmarkRule.measureRepeated(
        packageName = "dev.example.fieldnotes",
        metrics = listOf(StartupTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.COLD,
        compilationMode = CompilationMode.DEFAULT,
        setupBlock = {
            pressHome()
        }
    ) {
        startActivityAndWait()
        // StartupTimingMetric đo framework FF/fully drawn.
        // Nếu cần kiểm task-ready, đặt UI test riêng.
    }
}
~~~

**Đây là mẫu code học tập**, cần Macrobenchmark module, test runner, app package thật và dependencies theo version AndroidX đã chọn. **CompilationMode.DEFAULT** giữ policy mặc định có thể áp Baseline Profile; phải ghi metadata bản benchmark để so cùng điều kiện. Ở COLD, thư viện xử lý process lifecycle theo start mode và có thể **kill app giữa setupBlock và measureBlock**; không dựa setupBlock để giữ app đang chạy.

### 10.2. Thêm warm và hot mà không lặp cả class

~~~kotlin
@Test
fun warmStart() = benchmarkRule.measureRepeated(
    packageName = "dev.example.fieldnotes",
    metrics = listOf(StartupTimingMetric()),
    iterations = 10,
    startupMode = StartupMode.WARM,
    compilationMode = CompilationMode.DEFAULT,
    setupBlock = { pressHome() }
) {
    startActivityAndWait()
}

@Test
fun hotStart() = benchmarkRule.measureRepeated(
    packageName = "dev.example.fieldnotes",
    metrics = listOf(StartupTimingMetric()),
    iterations = 10,
    startupMode = StartupMode.HOT,
    compilationMode = CompilationMode.DEFAULT,
    setupBlock = { pressHome() }
) {
    startActivityAndWait()
}
~~~

**Đoạn thứ hai minh họa các methods bổ sung bên trong class**; không chép chúng ngoài class ở Kotlin source. StartupMode.WARM/HOT có cơ chế điều khiển Activity/process riêng của thư viện. Với hành trình “resume từ background rồi tải lại notes”, có thể cần benchmark **khởi tạo state trước → pressHome → activate** theo setup được định nghĩa, không gọi nhầm mọi lần startActivityAndWait là user resume scenario.

### 10.3. Các metrics đọc từ result

| Macrobenchmark field | Ý nghĩa | Cần chú thích |
|---|---|---|
| **timeToInitialDisplayMs** | Từ launch intent tới first frame đích theo hệ thống | Không đủ cho remote/local content readiness. |
| **timeToFullDisplayMs** | Từ launch intent đến full drawn signal được framework ghi nhận | Chỉ có nếu app reportFullyDrawn, phụ thuộc SDK/cấu hình hỗ trợ. |
| **min/median/max** | Tóm tắt iterations thư viện | Dùng raw samples nếu muốn p90/p95/CI phân tích. |

Tham khảo [Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics). **timeToFullDisplayMs** có thể không có trên một số Android versions (đặc biệt API cũ) hoặc khi app chưa phát báo cáo; **không tự thay bằng 0 ms**.

### 10.4. Chạy từ CI/Android Studio

~~~bash
# Ví dụ Gradle trong project có module macrobenchmark:
./gradlew :macrobenchmark:connectedCheck
~~~

**Không chạy lệnh này trong STEP 4**. Trước khi chạy trong dự án thật, bảo đảm **physical device, release-like target, no debugger, permissions/fixtures và đủ pin**. Macrobenchmark có thể từ chối môi trường không phù hợp; **đừng suppress warnings chỉ để tạo số** mà không gắn cờ dữ liệu đo giảm độ tin cậy.

### 10.5. Không đo startup bằng kết quả của hành động khác

Nếu **measureBlock** có **startActivityAndWait, tap Tạo, nhập note, save**, con số StartupTimingMetric vẫn mô tả **startup** theo t0/TTID/TTFD của nền tảng, không tự biến thành time-to-save. Muốn đo **TTI-app** thì thêm trace marker/test timestamp với định nghĩa t0 riêng; muốn đo time-to-complete task, đặt một scenario metric riêng.

## 11. Android reportFullyDrawn: báo đúng lúc nội dung sẵn sàng

Theo [Android App startup time](https://developer.android.com/topic/performance/issues/launch-time), **TTFD** cần app phát **reportFullyDrawn**; nếu phát quá sớm, số đo có thể bằng TTID hoặc **đẹp giả** trong khi dữ liệu chính còn đang tải. Ở Compose, AndroidX khuyến nghị **ReportDrawn, ReportDrawnWhen, ReportDrawnAfter**; với Views có **ComponentActivity.reportFullyDrawn/FullyDrawnReporter**.

### 11.1. Compose dùng predicate dựa trên hợp đồng ready

~~~kotlin
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.runtime.Composable

data class NotesUiState(
    val sessionVerified: Boolean,
    val localSourceReady: Boolean,
    val editorActionEnabled: Boolean,
    val blockingOverlay: Boolean
) {
    val readyForPrimaryAction: Boolean
        get() = sessionVerified &&
            localSourceReady &&
            editorActionEnabled &&
            !blockingOverlay
}

@Composable
fun NotesHome(state: NotesUiState) {
    ReportDrawnWhen {
        state.readyForPrimaryAction
    }
    // Render list/valid empty/offline state,
    // và nút Tạo ghi chú theo state đang quan sát.
}
~~~

**Chú thích:** đoạn code minh họa vị trí gọi **ReportDrawnWhen** trong Composable của màn khởi động, không phải app hoàn chỉnh. **State ready không được true trước khi UI thật đã render và action handler hoạt động**. Không dùng **notes.isNotEmpty()** làm predicate nếu **empty list là trạng thái hợp lệ**; nếu kết quả là error screen nhưng người dùng vẫn có thể thử lại, cần định nghĩa rõ readiness contract cho lỗi.

### 11.2. Views và FullyDrawnReporter

Trong **Views**, activity có thể gọi reportFullyDrawn sau khi các tác vụ critical đã sẵn sàng và UI được vẽ, hoặc dùng **FullyDrawnReporter** để giữ tín hiệu tới khi async loading quan trọng xong. **Không block UI thread** trong khi chờ: I/O local DB và validation quyền phải chạy qua repository/coroutines thích hợp rồi cập nhật state.

~~~kotlin
// Skeleton trong ComponentActivity sau khi data/state sẵn sàng:
// if (viewModel.readyForPrimaryAction.value) {
//     reportFullyDrawn()
// }
//
// App production cần đảm bảo lời gọi ở thời điểm thích hợp
// sau first draw / lifecycle tương ứng; dùng reporter khi
// các tác vụ async có lifecycle khác nhau.
~~~

**Không dùng Boolean cập nhật ngẫu nhiên trong background callback**; state owner phải quản lý lifecycle và owner/session, tránh response của tài khoản cũ khiến app báo ready khi đã logout.

### 11.3. Vấn đề ngữ nghĩa trong fixture

**A-C-FD** median **1160 ms** còn **A-C-TTI** median **1315 ms**; có thể do app báo fully drawn khi **danh sách đã hiện** nhưng **nút Tạo vẫn bị disable** cho đến khi repository ready. Giải pháp **không phải kéo TTI marker lên bằng cách đổi định nghĩa**, mà là xem code thật đã trì hoãn action vì sao, và phát fully drawn chỉ khi contract ready phù hợp.

### 11.4. Không chờ tất cả background work

Nếu app đợi analytics upload, thumbnail prefetch cho 10.000 ghi chú hoặc sync toàn bộ offline outbox trước khi reportFullyDrawn, TTFD sẽ kéo dài **không phản ánh UX cần thiết**. Cần phân biệt **critical path để dùng ứng dụng** với **background opportunistic tasks**. Một dashboard đã mở editor/lưu local được là READY dù server đang offline và sync pending.

## 12. Android: tách launch path trong Perfetto / System Trace

Macrobenchmark sinh **Perfetto/System Trace**, cho thấy các pha OS/App start, main thread, Binder calls, I/O và rendering. Khi FF chậm, bắt đầu từ **đoạn launch trước first frame**, không tối ưu một composable đang scroll trên màn khác.

### 12.1. Chuỗi chẩn đoán

~~~mermaid
flowchart TD
    S["TTID hoặc TTI tăng"] --> D{"Metric nào chậm?"}
    D -- "TTID" --> P["Mở Perfetto launch slice"]
    P --> P1["Process init / ContentProviders / Application"]
    P --> P2["Main thread startup / class loading / DI"]
    P --> P3["Activity UI inflate / Compose initial composition"]
    D -- "TTFD/TTI" --> Q["Xem sau first frame"]
    Q --> Q1["Local DB query/migration"]
    Q --> Q2["Network/session gating"]
    Q --> Q3["UI overlay/interaction enabled"]
    P1 --> R["Thay đổi một bottleneck, đo lại"]
    P2 --> R
    P3 --> R
    Q1 --> R
    Q2 --> R
    Q3 --> R
~~~

### 12.2. Main thread bị kẹt có nhiều nguyên nhân

| Trace pattern | Giả thuyết | Kiểm chứng |
|---|---|---|
| Main thread **disk read** | Khởi tạo Room/SQLite và đọc file đồng bộ | I/O trace + call stack, tách khỏi UI. |
| Class loading/initializers kéo dài | Dependency graph/DI eager init | CPU sampling + init sections trước/sau. |
| Binder calls nhiều hoặc chờ | System service/ContentProvider IPC | Perfetto slices và bound service work. |
| RecyclerView/Compose layout rất lâu | Inflate/composition quá nặng ở first screen | Frame/layout slices, giới hạn critical content. |
| Chờ network trong startup | Auth/session fetch chặn nút chính | Network fault tests, offline readiness contract. |
| Rất nhiều bitmap decode | Ảnh gốc lớn được decode trước FF | Sample trace + image sizing/lazy load. |
| Chỉ p95 xấu | Contention, thermal, sporadic I/O | Raw runs, device state và per-run trace. |

### 12.3. Khi nào xem frame timing?

TTID đo first frame xuất hiện, **không bao gồm mọi frame sau đó**. Nếu first frame nhanh nhưng animation đầu tiên giật, đo **FrameTimingMetric/system tracing** riêng. Startup và jank có thể liên quan nhưng có **mẫu số/metric khác**; không công bố FrameTimingMetric thay TTID.

## 13. Android Baseline Profiles và compilation mode

**CompilationMode** ảnh hưởng ART AOT/JIT và timing. Macrobenchmark có **CompilationMode.DEFAULT/Full/Partial/None/Ignore** với behavior tùy Android version/tooling. **Baseline Profiles** chỉ đường code quan trọng để tối ưu compilation và có thể giúp launch/scroll, nhưng phải đo đúng setup. Xem [Android Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview) và [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).

### 13.1. Không so compile mode khác rồi kết luận code mới nhanh

Nếu baseline dùng **CompilationMode.None** còn candidate dùng **CompilationMode.Full**, so chênh lệch launch không đại diện thay đổi code. Giữ **cùng device, mode, profile state, app data/OS**, hoặc báo rõ **thí nghiệm so compilation strategy**, không gọi đó là regression/performance delta của feature.

### 13.2. Baseline Profile phải bao phủ critical code path

Nếu quá trình generator chỉ launch tới **first frame skeleton** rồi dừng, có thể bỏ lỡ **DB/list code path** xảy ra sau. Test nên chờ **critical content/UI ready** phù hợp (không phải analytics upload) khi tạo profile. Tài liệu Android lưu ý dùng reportFullyDrawn/ReportDrawnWhen và chờ async content trong benchmark/profile generator. 

### 13.3. Số liệu từ emulator chỉ để phát hiện lỗi lớn

Emulator trên laptop có CPU scheduling, GPU virtualization và host contention khác physical device. Dùng emulator cho **smoke và regression chức năng**, nhưng dùng **physical device cố định** để đưa ra ngưỡng startup P50/P95 có ý nghĩa với người dùng. Không che dấu dữ liệu emulator trong chung dashboard production.

## 14. Android vitals và số liệu ở quy mô người dùng

[Google Play Android vitals: App startup time](https://developer.android.com/google/play/vitals/launch-time) dùng TTID và xác định những mức start được xem là **excessive**: cold **5 giây trở lên**, warm **2 giây trở lên**, hot **1,5 giây trở lên** tại thời điểm tài liệu tham khảo. Đó là **ngưỡng giám sát trải nghiệm kém trên Play**, **không phải mục tiêu mọi ứng dụng nên chờ tới sát 5 giây mới tối ưu**.

### 14.1. So với benchmark phòng lab

| Loại dữ liệu | Ưu điểm | Giới hạn |
|---|---|---|
| Macrobenchmark physical device | Lặp có kiểm soát, trace tới root cause | Không đại diện mọi máy, mạng, dataset. |
| Android vitals production | Phân bố thiết bị/user thật, xu hướng theo release | TTID không mô tả hết TTI; data/aggregation delay. |
| App-defined readiness telemetry | Đo gần tác vụ user, có segmentation | Có thể lỗi marker, cần privacy và clock đúng. |
| Support/UX session reports | Phản ánh tác vụ thất bại, perception | Không tự cung cấp timing root cause. |

### 14.2. Dùng production data một cách an toàn

Chỉ thu **durations, mode/platform bucket, build, coarse device class, readiness version** ở mức cần thiết. Tránh log note text, token, GPS chính xác, user ID thô hoặc traces chứa nội dung riêng tư. **Histogram/percentile** và sampling theo policy giúp giảm chi phí và rủi ro dữ liệu.

### 14.3. Không đọc một đường trend không có phân đoạn

Nếu bản mới được cài nhiều trên điện thoại cấu hình thấp hơn, p95 toàn bộ có thể tăng dù performance mỗi device class không đổi. So theo **cohorts OS/device/network/app version**, kiểm sample counts và độ lệch rollout. Production metrics bổ sung cho lab, không xóa nhu cầu test regression trên binary chính xác.

## 15. iOS XCTest: XCTApplicationLaunchMetric đo launch

Trên iOS, XCTest có **XCTApplicationLaunchMetric** để đo thời gian khởi chạy app theo quy tắc của framework. API có initializer **init()** và **init(waitUntilResponsive: Bool)**; tham số thứ hai có thể đưa việc app **responsive** vào điều kiện đo của metric. Đây vẫn là **Apple-defined launch metric**, không tự chứng minh nút Tạo ghi chú của FieldNotes đã mở editor/lưu local thành công. Xem [Apple XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric).

### 15.1. Performance test với XCUIApplication

~~~swift
import XCTest

final class FieldNotesLaunchPerformanceTests: XCTestCase {
    @MainActor
    func testProcessLaunchDuration() {
        // Giữ fixture/account/network giống nhau qua các iterations.
        measure(
            metrics: [
                XCTApplicationLaunchMetric(
                    waitUntilResponsive: true
                )
            ]
        ) {
            let app = XCUIApplication()
            app.launchArguments = [
                "-ui-testing",
                "-startup-fixture-v1"
            ]
            app.launch()
        }
    }
}
~~~

**Mã là skeleton cho UI test target trên macOS/Xcode**, không có project/runner đi kèm ở STEP 4. App phải hỗ trợ **test-only flags** trong binary test, không đặt fixture switch chứa quyền truy cập production. XCT metric có thể đưa điều kiện responsiveness vào launch-time measurement theo định nghĩa riêng, **không đồng nghĩa READY-FieldNotes-v1** nếu app render một màn shell vẫn nhận tap ở lớp khác.

### 15.2. Một phép đo launch không phân biệt cache lạnh theo ý muốn

**app.launch()** từ XCUITest không thể bảo đảm toàn bộ disk/page caches là cold. Nếu cần **launch sau reboot / cold cache**, phải lên kế hoạch kiểm soát môi trường trên physical device hoặc dùng App Launch profiling theo khuyến nghị Apple. Trong báo cáo, ghi **process launch, warm-cache** nếu không biết cold-cache state, thay vì tự gắn nhãn Cold iOS.

### 15.3. Chọn app target đúng với binary cần phát hành

UI tests có thể chạy bản app build theo scheme test; nếu **debug** thiếu optimizations, số đo launch sẽ sai khác bản phát hành. Cần **Release-like test configuration**, CI build identity, entitlements/flags hợp lệ và thiết bị test profile. Khi dùng TestFlight/app-store distribution, một số behavior signing, launch environment và debug probes khác; **nêu ranh giới evidence reuse**.

### 15.4. Không nhét tương tác và lưu note vào launch metric

Nếu measure block có **launch → tap Tạo → save**, XCTApplicationLaunchMetric không tự đổi định nghĩa thành time-to-save. Dùng **launch metric** cho startup, và **custom readiness interval / UI end-to-end action timing** cho câu hỏi người dùng “bao lâu tới lúc tạo được ghi chú?”.

## 16. iOS: đo task-ready bằng XCUITest ở ngoài app

Một UI test dành cho **READY-FieldNotes-v1** có thể chờ marker **home.ready**, rồi kiểm user tương tác:

~~~swift
import XCTest

final class FieldNotesReadinessUITests: XCTestCase {
    @MainActor
    func testCreateActionReallyWorksAfterLaunch() {
        let app = XCUIApplication()
        app.launchArguments = [
            "-ui-testing",
            "-startup-fixture-v1"
        ]
        app.launch()

        let home = app.otherElements["home.ready"]
        XCTAssertTrue(
            home.waitForExistence(timeout: 10),
            "Home readiness marker không xuất hiện"
        )

        let create = app.buttons["note.create"]
        XCTAssertTrue(create.isEnabled)
        XCTAssertTrue(create.isHittable)
        create.tap()

        XCTAssertTrue(
            app.textFields["note.editor.title"]
                .waitForExistence(timeout: 5)
        )
    }
}
~~~

**Điểm kiểm:** UI test này chứng minh **action thực hiện được** ở thời điểm có marker, nhưng không xuất ra một **startup duration định lượng** nếu chỉ assert true/false. Để đo **TTI-app**, dùng **clock monotonic của test harness** từ trước app.launch tới **khi readiness marker đạt**, hoặc app signpost có tương quan đúng t0; không lấy **timeout=10 giây** làm số đo.

### 16.1. Mốc readiness và oracle khác nhau

Marker home.ready có thể được gắn khi view model nghĩ đã sẵn sàng. **UI assertion** kiểm rằng button/route thật sự dùng được; nếu fail, marker là **false ready signal**. Đừng sửa test để chờ thêm 2 giây sau marker mà vẫn ghi TTI theo marker cũ, vì đo sẽ cố ý che phần người dùng bị chặn.

### 16.2. Một phép đo custom TTI-app minh họa

~~~swift
import XCTest

final class MeasuredReadinessUITests: XCTestCase {
    @MainActor
    func testReadyLatencyAndUsability() {
        let app = XCUIApplication()
        app.launchArguments = [
            "-ui-testing",
            "-startup-fixture-v1"
        ]

        // ProcessInfo.systemUptime: monotonic duration ở test runner.
        let begin = ProcessInfo.processInfo.systemUptime
        app.launch()

        let marker = app.otherElements["home.ready"]
        XCTAssertTrue(marker.waitForExistence(timeout: 10))
        let end = ProcessInfo.processInfo.systemUptime
        let measuredMs = (end - begin) * 1000.0
        XCTAssertGreaterThanOrEqual(measuredMs, 0)

        let create = app.buttons["note.create"]
        XCTAssertTrue(create.isHittable)
        create.tap()
        XCTAssertTrue(
            app.textFields["note.editor.title"]
                .waitForExistence(timeout: 5)
        )

        // Đưa measuredMs vào custom report có build/OS/fixture;
        // không dùng print chứa nội dung account hoặc token.
    }
}
~~~

**Giới hạn:** measuredMs là **test-harness launch-to-marker-observed latency**, bao gồm **automation scheduling/polling overhead**, không phải số đo first frame của OS. Nếu team cần latency chặt hơn, dùng signpost/timeline correlation và đo profiler; so bản build bằng **cùng harness/version/device**. Đây là một đại lượng hợp lệ nếu **đặt tên và nguồn đúng**, không tự gọi **XCTest launch duration**.

### 16.3. Mốc khi action thành công không phải khi user bấm

Trong test, gọi create.tap xong không chứng minh editor đã render; phải **chờ field của editor**. Nếu tác vụ chính là **lưu bản nháp**, cần làm bước nhập/lưu rồi kiểm **local DB result**, nhưng metric nên gọi **time-to-complete-task** thay vì time-to-interactive nếu kết thúc sau toàn bộ hành động.

## 17. iOS signposts: chia nhỏ đường găng khởi động

Xcode Instruments đọc **os_signpost** để xem khoảng thời gian app tự gắn nhãn như **SessionRestore, LocalDBOpen, InitialListQuery và FirstActionReady**. Apple khuyến nghị dùng **Instruments App Launch template/Time Profiler** để phân tích CPU/main thread và thread-state transitions. Xem [Apple Reducing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time).

### 17.1. os_signpost interval minh họa

~~~swift
import Foundation
import os

private let startupSignpostLog = OSLog(
    subsystem: "dev.example.fieldnotes",
    category: "AppStartup"
)

func measureInitialListQuery<T>(
    _ operation: () throws -> T
) rethrows -> T {
    let signpostID = OSSignpostID(log: startupSignpostLog)
    os_signpost(
        .begin, log: startupSignpostLog,
        name: "InitialListQuery", signpostID: signpostID
    )
    defer {
        os_signpost(
            .end, log: startupSignpostLog,
            name: "InitialListQuery", signpostID: signpostID
        )
    }
    return try operation()
}
~~~

**Mẫu synchronous interval** đo một operation đồng bộ; không bọc async task bằng defer mà thoát scope trước khi task hoàn tất, vì interval lúc ấy chỉ đo thời gian **khởi tạo task**, không đo công việc thực. Khi dùng structured concurrency, đặt begin/end cùng lifecycle của operation async hoặc dùng API interval hỗ trợ async, giữ signpost ID để ghép đúng begin/end.

### 17.2. Không log dữ liệu riêng tư trong signpost

Category/name nên là tên chức năng **không nhạy cảm** như InitialListQuery, SessionValidation. Không log token, note body, customer name hoặc location. Nếu cần correlation, dùng **trace ID ngẫu nhiên/opaque có scope ngắn**, lưu dưới policy và không biến ID thành key truy người dùng.

### 17.3. Signpost bắt đầu khi app chạy chưa đo được toàn bộ launch

Nếu bắt đầu signpost trong **application(_:didFinishLaunchingWithOptions:)**, nó **bỏ qua thời gian OS khởi tạo process/dynamic linker trước callback**. Vì vậy khoảng “app init → READY” có thể ngắn hơn Apple launch metric; **không lấy hai số trừ nhau mà không hiểu t0**. Sử dụng signpost để **giải thích các pha app kiểm soát** trong Instruments, không thay hệ thống đo first frame.

## 18. iOS Instruments App Launch: phân tích CPU và block

Apple **App Launch template** thu **time profile và thread-state trace**, phân rã lifecycle thành process/runtime/UI rendering và main-thread activity. Dùng nó khi FF/launch metric chậm hoặc tail p95 xấu; **đừng đo performance bằng việc chỉ nhìn CPU sử dụng ở Xcode debug navigator**.

### 18.1. Các bước thực hành trên Mac

1. Chuẩn bị **release-like build**, symbolication và physical device được kiểm soát.
2. Mở **Xcode → Product → Profile** hoặc Instruments, chọn **App Launch** theo phiên bản công cụ.
3. Chọn đúng app build/device và scenario **process launch / resume**.
4. Record một số lần, ghi **warm-cache/reboot conditions** nếu quan trọng.
5. Quan sát **main thread**: đang chạy CPU, blocked trên lock/Binder/IO hay bị scheduler preempt.
6. Mở **Time Profiler call tree** tại đoạn tới first frame và đoạn tới action-ready do app signpost.
7. Ghi hypothesis, chỉnh một nguyên nhân, đo lại cùng protocol và giữ traces before/after.

### 18.2. Bốn dạng bottleneck iOS

| Nơi chậm | Biểu hiện | Hướng kiểm |
|---|---|---|
| **dyld/init/static initialization** | Trước app delegate/scene UI; FF chậm | App Launch startup stages, binary/framework dependencies. |
| **MainActor/main thread work** | Trước first draw hoặc chặn input | Time Profiler + thread states, di chuyển I/O nặng. |
| **Core Data/SwiftData fetch/migration** | UI shell nhanh nhưng list/action chậm | DB signpost, schema/version, background context. |
| **Remote auth/content gate** | Phụ thuộc mạng, offline readiness tệ | Test offline/timeout, local authority, permission state. |

### 18.3. Đọc blocking khác chạy CPU

Thread có thể “mất” 400 ms vì **chờ lock/semaphore** mà không tiêu CPU tương ứng. Time Profiler sampling chỉ thấy CPU hot functions; kết hợp **thread-state trace** để biết blocking/wait và kiểm call stacks. Không kết luận app đang thực hiện nặng nếu main thread chỉ bị scheduler preempt hoặc đang đợi một worker.

### 18.4. Một splash animation không che được đường găng

Thêm splash kéo dài thêm 700 ms khiến user thấy hình động nhưng **không làm DB init nhanh hơn**; nó có thể làm first meaningful content muộn hơn. Nếu đã mở màn hợp lệ và loading thật sự có ích, UI shell có thể được render sớm, nhưng metric READY và task proof phải tiếp tục đo cho tới khi user dùng được.

## 19. MetricKit: theo dõi launch và resume ở người dùng thật

[Apple MetricKit](https://developer.apple.com/documentation/metrickit) cung cấp metrics/diagnostics do hệ thống thu từ thiết bị người dùng ở dạng report, hỗ trợ phân tích **time to first draw, optimized launch/prewarming, application resume và extended launch** theo API/OS version. Nó không phải một lời gọi “đo xong tức thì” cho một UI test.

### 19.1. Khác biệt SDK/MetricKit phiên bản mới

Ở tài liệu mới, Apple đã đánh dấu **MXAppLaunchMetric** cũ **deprecated** và đưa **MetricResult**, **TimeToFirstDrawMetric, OptimizedTimeToFirstDrawMetric, ApplicationResumeTimeMetric, ExtendedLaunchMetric** (cùng MetricManager/report API mới trên những OS hỗ trợ). Với các ứng dụng hỗ trợ iOS cũ, **MXMetricManagerSubscriber/MXMetricPayload/MXAppLaunchMetric** vẫn là dạng API cần hiểu theo deployment target. **Không trộn dữ liệu metric cũ/mới khi định nghĩa thay đổi**. Xem [MXAppLaunchMetric](https://developer.apple.com/documentation/metrickit/mxapplaunchmetric) và [MetricKit](https://developer.apple.com/documentation/metrickit).

### 19.2. Các metric không đồng nhất với TTI-app

| Metric của Apple | Phản ánh | Không mặc định đo |
|---|---|---|
| **TimeToFirstDrawMetric** | Khoảng tới first draw theo OS | Button Tạo ghi chú thực sự dùng được. |
| **OptimizedTimeToFirstDrawMetric** | Launch có prewarming/optimization context | Cold start sau reboot như nhau. |
| **ApplicationResumeTimeMetric** | App resume duration theo OS | Tất cả repository/data refresh xong. |
| **ExtendedLaunchMetric** | Extended launch tasks theo platform definition | Toàn bộ background sync không thiết yếu hoặc user action completion. |

### 19.3. MetricKit thường trả dạng tổng hợp, có trễ

Metrics phản ánh **nhiều lần chạy** và được hệ thống gửi theo chu kỳ/điều kiện, không bảo đảm một report riêng ngay sau một launch. Với API cũ, metrics thường **được gửi nhiều nhất một lần mỗi ngày** cho giai đoạn trước đó; diagnostic reports có cơ chế riêng. Với phiên bản MetricKit mới hơn, xem **MetricManager AsyncSequence** và supported OS. Đừng dùng histogram daily report để tuyên bố “run UI test hôm nay đã đạt 900 ms”.

### 19.4. Thu dữ liệu production ít nhưng đủ

Phân đoạn **app version, OS/device class, prewarm/resume category** ở độ chi tiết phù hợp privacy. Không log raw user identity/content. Khi report tổng hợp thiếu số mẫu ở một nhóm, đánh dấu **INSUFFICIENT_DATA**, không suy giá trị 0 hoặc tự điền median.

## 20. iOS launch versus resume: kế hoạch chạy riêng

Để đo **process launch**, bảo đảm app process mới được tạo trước mỗi iteration theo công cụ có kiểm soát. Để đo **resume**, chuẩn bị app **đã chạy/suspended** và chuyển foreground, không terminate giữa setup và measurement.

### 20.1. Một trường hợp chuẩn bị resume

~~~text
Setup:
  - Login USER-A, local DB có 120 notes
  - Mở home, đợi UI ổn định
  - Chuyển app sang background (không terminate)
  - Đợi một khoảng xác định, ghi power/scene state

Measured action:
  - Activate app qua UI test/system automation
  - Từ mốc activation đo đến READY-FieldNotes-v1
  - Tap Tạo, kiểm editor thực sự mở
  - Ghi process identity; nếu OS đã kill process, reclassify
~~~

### 20.2. Vì sao phải ghi process identity?

App nằm background có thể bị iOS kill do memory pressure. Nếu bạn tưởng đo resume nhưng OS đã tạo process mới, **nó là launch** theo định nghĩa Apple; gộp vào resume sẽ kéo p95 lên và dẫn tới tối ưu sai. Dùng lifecycle/system trace/process identifier trong test environment để phân loại, không chỉ dựa nút Home đã được bấm trước đó.

### 20.3. Không dùng force quit để giả resume

Force quit/terminate làm process biến mất, không còn là resume theo định nghĩa. Nếu muốn so **user quay lại sau 30 giây** và sau **30 phút**, đó là hai scenarios với xác suất process sống khác nhau; nên đo **observed lifecycle** và báo cả tỷ lệ resume/new launch.

## 21. Cách tính median, p90, p95 minh bạch

Với n=10 giá trị **x1 ≤ x2 ≤ ... ≤ x10**, bài sử dụng **nearest-rank percentile** cho p90/p95 và **median chuẩn cho mẫu chẵn**:

\[
\mathrm{median}=\frac{x_5+x_6}{2}
\]

\[
p_q=x_{\lceil qn\rceil},\qquad q\in(0,1]
\]

Vì n=10, **p90=x9**, **p95=x10**. Một thư viện có thể dùng **percentile interpolation** và cho p95 khác; khi làm báo cáo thực phải chỉ rõ **thuật toán percentile**, không đổi thuật toán giữa các bản build để làm số đẹp.

### 21.1. Ví dụ Android cold TTID

~~~text
620, 640, 660, 680, 700, 720, 740, 760, 780, 1200
                         ^    ^               ^     ^
                         x5   x6              x9   x10

median = (700 + 720) / 2 = 710 ms
p90    = x9             = 780 ms
p95    = x10            = 1200 ms (nearest-rank)
~~~

**p95=giá trị lớn nhất với n=10** làm chỉ số rất nhạy với một run, nên tập số này chỉ thích hợp để **học cách tính**. Khi theo dõi sản xuất, có thể dùng **nhiều mẫu, confidence intervals, cohort segmentation, distribution/histograms**, và giữ raw samples để audit.

### 21.2. Bảng kết quả toàn bộ fixture

| Dataset | Min ms | Median ms | p90 ms | p95 ms | Max ms |
|---|---:|---:|---:|---:|---:|
| **A-C-FF** Android cold TTID | 620 | **710** | 780 | **1200** | 1200 |
| **A-C-FD** Android cold reported TTFD | 1050 | **1160** | 1250 | **1980** | 1980 |
| **A-C-TTI** Android cold task-ready | 1190 | **1315** | 1460 | **2200** | 2200 |
| **A-W-FF** Android warm TTID | 260 | **335** | 420 | **550** | 550 |
| **A-H-FF** Android hot display proxy | 110 | **137,5** | 170 | **240** | 240 |
| **I-L-FF** iOS process launch first frame | 510 | **610** | 700 | **980** | 980 |
| **I-L-TTI** iOS process launch task-ready | 820 | **935** | 1040 | **1490** | 1490 |
| **I-R-TTI** iOS resume task-ready | 120 | **165** | 210 | **290** | 290 |

### 21.3. Vì sao không trừ hai median để đo thời gian xử lý riêng?

**1315 - 710 = 605 ms** là **chênh lệch hai median trong fixture**; nó **không nhất thiết là median của (TTI - TTID)** ở từng lần chạy vì median của hiệu khác hiệu của median nói chung. Để đo giai đoạn **first frame → actionable**, phải có **cùng run ID, cùng clock domain** và tính **delta riêng từng run**, sau đó mới lấy median/p95 của các delta.

### 21.4. Không làm tròn quá sớm

**A-H-FF median = (135+140)/2 = 137,5 ms**. Nếu bạn làm tròn từng mẫu sang giây trước, cả tập thành 0 giây và dashboard trở nên vô nghĩa. Giữ ms hoặc đơn vị đủ chi tiết trong tính toán, chỉ làm tròn khi trình bày kèm chính sách rounding nhất quán.

## 22. So baseline với candidate và tính cải thiện

Nhánh **A-C-TTI-FIX** trong mục 7.1 có median:

\[
\mathrm{median}_{fix}=(1050+1070)/2=1060\ ms
\]

\[
p95_{fix}=1380\ ms
\]

So với Android cold TTI baseline **1315 ms median, 2200 ms p95**:

| Chỉ số | Baseline | Candidate | Thay đổi |
|---|---:|---:|---:|
| Median cold TTI-app | **1315 ms** | **1060 ms** | Giảm **255 ms ≈ 19,39%** |
| p95 cold TTI-app | **2200 ms** | **1380 ms** | Giảm **820 ms ≈ 37,27%** |

\[
\mathrm{improvement}(\%)=
\frac{\mathrm{baseline}-\mathrm{candidate}}{\mathrm{baseline}}\times100
\]

**Không lấy cải thiện này làm kết quả chạy thật**: hai tập số là synthetic. Nên chạy A/B cùng điều kiện, kiểm confidence/variance, readiness contract **không thay đổi** và action test vẫn PASS. Một bản mới có TTI ngắn hơn vì bỏ kiểm account authorization hoặc bỏ local data là **regression chức năng**, không phải tối ưu hợp lệ.

### 22.1. Chênh lệch tuyệt đối và tương đối

Giảm **255 ms** có thể rất đáng giá cho người dùng, còn giảm 19,39% diễn đạt tỉ lệ. Nếu baseline chỉ 100 ms, giảm 19% khoảng 19 ms có thể ít đáng kể hơn với UX. Báo **cả hai**, kết hợp cohort và task outcome.

### 22.2. Tail improvement không tự giải thích root cause

p95 giảm mạnh có thể do xóa contention, prefetch, sửa disk I/O, hoặc điều kiện máy khác. Tìm **trace của những run tail**, kiểm config và nguyên nhân đã thay đổi trước khi nói “sửa được lock contention”. Số liệu là bằng chứng **chênh lệch**, không tự là bằng chứng **cơ chế**.

### 22.3. Outlier và censored samples

Nếu một run **không đạt READY trong 10 giây**, kết quả phải ghi **TIMEOUT/CENSORED** chứ không đơn giản bỏ khỏi danh sách và tính p95 chỉ trên những run thành công. Có thể báo **success rate**, **timeout rate** và latency distribution trên successful runs, đồng thời áp release gate không chấp nhận timeouts ở tác vụ Critical.

## 23. Bài toán readiness có dữ liệu offline và xác thực

FieldNotes có **local source of truth**. Khi offline:

- Người dùng có session hợp lệ theo policy và quyền với local notes.
- Local DB có thể trả dữ liệu đã phân quyền và cho tạo draft mới.
- Hệ thống hiện **Offline / Chờ đồng bộ**, không chặn Tạo/Lưu chỉ vì network không lên.
- Background sync có thể retry sau, nhưng không cần hoàn thành để READY.

### 23.1. Hai cách làm nhanh nhưng sai

**Sai A:** Mở nút Tạo trước khi session owner được xác minh, làm cache **USER-A** lộ cho **USER-B** sau account switch. **Sai B:** Chờ mọi request mạng trong cold start, khiến người dùng hoàn toàn không thể tạo bản nháp dù DB local đã sẵn sàng.

**Đúng:** Tách **auth/owner gate tối thiểu để an toàn**, **local storage ready cho tác vụ thiết yếu**, và **sync/prefetch phụ không blocking**. Điều gì là “tối thiểu” phải được định nghĩa theo threat model và business requirements; không bỏ bước xác thực chỉ để cải thiện TTI.

### 23.2. Trạng thái empty và error không đồng nghĩa

Một **valid empty list** sau local query có thể READY, vì user vẫn tạo ghi chú được. Một **DB migration error** hoặc **session unauthorized** không thể được báo READY như empty: phải hiển thị error/re-authentication state và định nghĩa **error-action readiness** riêng nếu user có thể sửa lỗi. Không bật marker ready khi thực ra app chưa biết có dữ liệu hay không.

### 23.3. Phân đoạn first install và schema migration

First install có tạo DB, generate keys/secure storage, xin permissions, onboarding; schema migration có thể làm cold start lâu hơn. Nếu người dùng vừa nâng cấp, đây là **scenario đáng đo** thay vì loại khỏi báo cáo. Nhưng không trộn với everyday cold startup khi tính baseline; có **migration cohort** và gate riêng.

## 24. Warm/hot và foreground resume cũng cần state consistency

Một app quay lại từ background có thể không tạo lại UI; đó là lý do **Hot/Resume FF** nhanh. Tuy nhiên trong khoảng background:

1. Session A có thể bị logout hoặc token hết hạn.
2. Dữ liệu note có thể đổi trên thiết bị khác.
3. Người dùng có thể thay quyền camera/Health/location trong Settings.
4. OS có thể trim memory hoặc chấm dứt process.
5. Background task có thể cập nhật local DB/outbox.

### 24.1. TTI-app cho resume

Định nghĩa **resume READY** không đòi tải lại mọi remote data nếu cache an toàn còn usable; nhưng nếu user B đang đăng nhập, không cho tương tác trên màn A cũ. **Độ trễ ngắn không bù được data leak**. Ghi một test riêng cho **switch A→B while background** và một test **response A arrives late** nếu app nhạy cảm.

### 24.2. UI thấy ngay nhưng không nhận chạm

Một **blocking overlay** có thể nằm trên Activity/View của Android hoặc SwiftUI/UIKit, dù first frame đã xuất hiện. Nếu overlay chặn tap 800 ms, app **chưa đạt TTI-app** theo hợp đồng. Dùng Compose UI tests/XCUITest **isHittable + tap + assert route** để phát hiện false ready.

### 24.3. Resume sau process eviction cần reclassify

Khi đo **Android warm/hot** hoặc **iOS resume**, nếu OS đã kill process vì low memory, đừng âm thầm tính nó như một sample bình thường của hot/resume. Ghi process ID/startup trace và phân loại lại vào nhóm phù hợp; nếu điều kiện không xác định, báo **UNCLASSIFIED** kèm nguyên nhân.

## 25. Hiệu năng khởi động liên quan CPU, RAM, disk và năng lượng

Tối ưu launch có thể đổi tài nguyên:

| Cách làm | Có thể giảm | Rủi ro |
|---|---|---|
| Lazy init analytics/SDK phụ | Cold FF | Task phụ bị mất nếu app bị kill quá sớm; cần lifecycle đúng. |
| Preload ảnh toàn màn | TTI khi vào editor | Tăng RAM/disk I/O, làm FF hoặc pin xấu đi. |
| Cache local DB query | TTI repeat | Cache stale/owner isolation, bộ nhớ nhiều hơn. |
| Baseline Profile/AOT | Android launch CPU | Kích thước artifact/compilation config thay đổi. |
| Chuyển I/O khỏi UI thread | First frame và responsiveness | Cần thread-safe handoff, không cập nhật UI từ background sai. |
| Chia pagination/local query | PC/TTI | Cần list ổn định/empty state và state restoration. |
| App prewarm theo OS | First visible draw | Không thể giả định OS luôn prewarm mọi phiên. |

### 25.1. TTI tốt nhưng RAM tăng gấp đôi?

Nếu giữ toàn bộ cache ảnh 200 MB để giảm 120 ms TTI, trên máy RAM thấp OS có thể kill app thường xuyên, khiến **tỷ lệ cold launches tăng** và trải nghiệm chung kém đi. Đo **memory footprint/peak/trim rate** cùng startup; chọn tối ưu theo người dùng, không một chiều.

### 25.2. Tối ưu bằng prefetch có chi phí battery/data

Prefetch background liên tục có thể làm pin, dữ liệu di động và scheduler quota xấu hơn. Khi đang đo cold start, kiểm network traffic/energy trong cùng scenario; **chỉ chuyển công việc khỏi critical path** không có nghĩa chi phí đã biến mất. Nếu không thiết yếu, dùng OS-appropriate background scheduling thay polling.

### 25.3. Microbenchmarks không chứng minh startup

Tăng tốc một hàm JSON parser từ 5 ms xuống 2 ms hữu ích, nhưng nếu **critical path không gọi hàm đó** hoặc main thread đang chờ DB lock 700 ms, TTID/TTI có thể không đổi. Dùng **macrobenchmark + trace** xác định bottleneck thực trước khi ưu tiên micro-optimizations.

## 26. Nhiễu môi trường và sai số đo

| Nguồn nhiễu | Dấu hiệu | Kiểm soát |
|---|---|---|
| Thermal throttling | Nhiều run về sau chậm tăng | Cooldown/thermal state, randomize test order. |
| Low Power/Battery Saver | CPU scheduling khác | Cố định power policy/đủ pin. |
| OS background work | Vài sample outlier | Ghi system trace, giảm tác vụ cạnh tranh. |
| Network variance | PC/TTI rung nhưng TTID ổn | Stub/controlled backend, offline riêng. |
| Disk cache và DB WAL | Run đầu khác các run sau | Warmup/clear policy, ghi cache condition. |
| Build compilation | Mode khác làm cold khác | Cố định release/profile config. |
| Simulator/emulator | Host CPU/GPU contention | Physical device cho kết luận chính. |
| UI test automation overhead | Custom TTI-app từ harness chậm hơn app event | Đồng clock/giữ harness version và so relative. |
| Start mode phân loại sai | “Hot” sample mất process | Trace/PID/lifecycle classification. |
| Locale/font/Accessibility | Layout/launch content khác | Test cohorts riêng và expected UI tương ứng. |

### 26.1. Warmup không phải hành động xóa cache

**Warmup** giúp benchmark/OS ổn định với workload theo định nghĩa; **cold-cache** đòi điều kiện khác và có thể gồm reboot/cache eviction. Nếu benchmark mục tiêu là **fresh process với warmed OS caches**, hãy nói rõ thay vì ghi “cold boot toàn thiết bị”.

### 26.2. Một run có debug tracing khác measurement run

Perfetto/Instruments chi tiết có thể thêm overhead. Dùng **measurement runs nhẹ** để báo con số, **diagnostic traced runs** để tìm nguyên nhân. Đôi khi cần run tương ứng cả hai; ghi mode và không trộn chúng vào cùng sample set nếu ảnh hưởng đo chưa được xác nhận.

### 26.3. Khi phép đo thất bại

Test bị mất kết nối ADB, iOS app không launch vì signing, fixture không seed xong hoặc Macrobenchmark từ chối emulator → **INFRA_BLOCKED/INVALID_SAMPLE**, không phải giá trị 0 ms và không tự khẳng định product FAIL. Nếu app thực sự launch rồi **không bao giờ READY**, đó là **readiness timeout/product behavior** cần triage và giữ trong completion rate.

## 27. Chỉ ra bottleneck bằng timeline, không theo cảm giác

Giả định một trace của **một run riêng** (không dùng các sample đã sắp xếp ở mục 7) có:

| Giai đoạn trên cùng run, cùng monotonic clock | Bắt đầu ms | Kết thúc ms | Khoảng |
|---|---:|---:|---:|
| Process/runtime startup | 0 | 260 | **260 ms** |
| DI + config init | 260 | 390 | **130 ms** |
| Main UI first draw | 390 | 680 | **290 ms** |
| DB/session/local notes critical path | 680 | 1080 | **400 ms** |
| Enable/Create route + first tappable | 1080 | 1320 | **240 ms** |
| Optional thumbnail prefetch | 1080 | 1900 | **820 ms (overlap)** |

**First frame=680 ms**, **TTI-app=1320 ms**. **Thumbnail prefetch kết thúc 1900 ms** nhưng là nhánh **không thiết yếu** và chạy song song, nên **không cộng 820 ms vào 1320 ms**. Mốc timeline minh họa đã được chuyển về **t0=0 ms của cùng run**; nếu thực tế có các clock khác domain phải đồng bộ/correlate trước.

### 27.1. Tại sao tổng các duration có thể sai?

Các công việc song song **chồng lấn thời gian**; tổng CPU work hay tổng span duration có thể lớn hơn wall-clock startup. Với trace, quan tâm **critical path**: nếu bỏ 300 ms prefetch nhưng nó không chặn main UI/DB, TTI có thể không đổi. Nếu giảm đoạn DB 400→200 ms và không có dependency mới, kỳ vọng TTI giảm khoảng 200 ms, cần đo lại để xác minh.

### 27.2. Mốc first frame và action-ready khác nhau

\[
\Delta_{\mathrm{FF\to TTI}}=1320-680=640\ ms
\]

Vì **cùng một run và cùng clock domain**, phép trừ có nghĩa. **Không** lấy median của hai sample sets Android cold ở mục 7 rồi coi hiệu số là median khoảng này.

### 27.3. Chỉ có trace mới phân biệt lock với CPU

Nếu đoạn DB/session 400 ms gồm **50 ms CPU và 350 ms lock wait**, tối ưu JSON parser không giúp nhiều; cần xem **thread-state, lock ownership, DB connection contention**, có thể do background sync giữ transaction quá lâu. Một câu trả lời đúng phải nêu **bằng chứng nào xác nhận bottleneck**, không chỉ đề nghị “dùng coroutine”.

## 28. Release gate về startup: ngưỡng và chứng cứ phải tách

Ví dụ nhóm FieldNotes chọn **STARTUP-GATE-V1** trước khi thử RC-03. Các ngưỡng dưới đây **do sản phẩm giả định**, không phải cam kết chính thức của Google/Apple. Chúng **cố ý dùng n=10 của bài để tập ra quyết định**, trong thực tế phải thiết kế sample size/statistical confidence phù hợp.

| Gate | Điều kiện | Fixture RC-03 | Kết quả theo số |
|---|---|---|---|
| **G-01** | Android cold TTI-app **median ≤1200 ms** | **1315 ms** | **FAIL** |
| **G-02** | Android cold TTI-app **p95 ≤1800 ms** | **2200 ms** | **FAIL** |
| **G-03** | Android warm TTID **median ≤400 ms** | **335 ms** | PASS |
| **G-04** | Android hot first-display proxy **median ≤180 ms** | **137,5 ms** | PASS |
| **G-05** | iOS process launch TTI-app **median ≤1100 ms** | **935 ms** | PASS |
| **G-06** | iOS process launch TTI-app **p95 ≤1400 ms** | **1490 ms** | **FAIL** |
| **G-07** | iOS resume TTI-app **p95 ≤350 ms** | **290 ms** | PASS |
| **G-08** | Primary action verified **10/10** mỗi nhóm bắt buộc, evidence đúng build | Chưa có action-run evidence thật | **NOT_VERIFIED** |
| **G-09** | Trace/run metadata + sample validity đủ để phê duyệt | Chỉ có dữ liệu tổng hợp của bài | **NOT_VERIFIED** |

### 28.1. Kết luận với RC-03

**NO-GO theo policy giả định** vì G-01/G-02/G-06 FAIL và G-08/G-09 chưa có evidence thực. Đây không phải kết luận về một sản phẩm đang tồn tại, vì fixture không có binary/test run thật. Nếu nhà phát triển thực hiện benchmark, **mọi gate phải được đánh giá lại từ run data thật**, không bê các số synthetic làm report CI.

### 28.2. Nếu chỉ sửa Android cold TTI

Candidate **A-C-TTI-FIX** có median1060/p95=1380, vì vậy G-01/G-02 có thể PASS về số học trên nhánh đó. **iOS G-06 vẫn FAIL (1490 > 1400)** và evidence/primary action chưa được xác minh; **không đổi quyết định tổng thành GO**.

### 28.3. Không chọn gate sau khi thấy dữ liệu

Nếu thấy p95=1490 rồi âm thầm nâng ngưỡng từ1400 lên1500, báo cáo mất tính audit. Ngưỡng có thể đổi vì lý do product/risk hợp lệ, nhưng cần **policy revision, approver, phạm vi build và hạn áp dụng**. Không sửa raw samples hoặc metric definitions để đạt gate.

### 28.4. Đừng dùng một gate latency để bỏ qua sự cố bảo mật

App startup 300 ms nhưng lộ cache USER-A cho USER-B khi resume là **NO-GO** nếu security/session gate fail. Performance gate là một phần release decision, không thay crash-free, data integrity, privacy, accessibility hay compatibility gates.

## 29. Nếu một startup không thành công, ghi gì vào metrics?

Mọi lần thử phải có **outcome** và **duration nếu có**:

| Trường hợp | Outcome | Duration |
|---|---|---|
| Đạt READY sau 920 ms | **SUCCESS** | 920 ms |
| App crash trước FF | **CRASH** | Không có valid TTI, ghi crash time riêng nếu có |
| FF có nhưng không READY sau timeout 10.000 ms | **TIMEOUT/CENSORED** | Giới hạn quan sát 10.000 ms, không là successful latency |
| Không launch vì signing/runner/device offline | **INFRA_BLOCKED** | Không có valid app startup duration |
| TTI marker xuất hiện nhưng action tap FAIL | **FALSE_READY / FUNCTIONAL_FAIL** | Marker duration không được dùng là proof of readiness |
| Không biết process có sống trước launch | **MODE_UNKNOWN** | Tách khỏi cold/warm cohort |

### 29.1. Không tính timeout bằng 0 ms

Nếu chỉ 9/10 starts đạt READY còn 1 TIMEOUT, **success rate=90%** và percentile trên 9 successful runs phải đi kèm **censoring report**. Không lấy 9 giá trị rồi công bố “p95 tốt” mà bỏ lần thất bại; release gate nên kiểm **completion/success rate** trước latency.

### 29.2. Không gộp INFRA_BLOCKED với product crash

Nếu Instruments không thu được trace vì USB mất kết nối, đó là lỗi môi trường, **không chứng minh app crash**. Nhưng khi app launch và crash log gắn process/build thật, đó là product/test target failure cần triage. Giữ **bằng chứng setup** cho blocker và test lại.

### 29.3. Không tự đổi giá trị thiếu thành ngưỡng đẹp

Nếu **timeToFullDisplayMs** không có vì app chưa reportFullyDrawn, ghi **MISSING/UNINSTRUMENTED**, không lấy TTID thay thế hoặc gán TTFD=TTID. Không thể khẳng định “full display nhanh bằng first frame” khi thiếu tín hiệu.

## 30. Mô hình bằng chứng cho một startup attempt

Mẫu YAML dưới đây **chỉ mô tả schema**, mọi path/hash là placeholder:

~~~yaml
isExample: true
runId: RUN-RC03-AND-COLD-001
scenarioId: AND-COLD-READY-V1
appBuild: AND-2.4.0-24070
osVersion: "Android API 35"
deviceProfile: AND-PROFILE-A
compilerMode: "CompilationMode.DEFAULT"
binaryType: release-like-profileable
processMode: COLD
fixture:
  account: USER-A-SYNTHETIC
  noteCount: 120
  localSchemaVersion: "V4"
  locale: vi-VN
  network: stub-150ms
  readinessContract: READY-FieldNotes-v1
clock:
  systemMetric: Android-Macrobenchmark
  appMarker: monotonic-trace
measurementsMs:
  timeToInitialDisplay: 620
  timeToFullDisplay: 1050
  timeToInteractive: 1190
  actionTestSucceeded: "NOT_EXECUTED"
outcome: "SYNTHETIC_SAMPLE_ONLY"
artifacts:
  traceUri: "UPLOAD_REQUIRED"
  traceSha256: "COMPUTE_AFTER_UPLOAD"
  uiReportUri: "UPLOAD_REQUIRED"
privacyClass: SYNTHETIC_TEST_DATA
~~~

**Không dùng số 620/1050/1190 như thể chúng là 3 mốc có cùng run**; mẫu manifest trên chỉ minh họa **hình dạng bản ghi**, các trị số được lấy từ **ba sample groups khác nhau** ở mục 7 và **không chứng minh một phép đo thực có pairing**. Trong production **bắt buộc điền từ cùng attempt** và kiểm clock domains trước khi tính per-run deltas.

### 30.1. Bản ghi tối thiểu để tái lập

Một run phải trả lời: **đo cái gì, start mode nào, app build nào, OS/device nào, dữ liệu và network ra sao, timestamp/clock nguồn gì, raw result gì, phép đo có hợp lệ không, artifact ở đâu, checksum đúng không**.

### 30.2. TTFD và TTI-app cần lưu cả readiness version

Nếu app thay **READY-FieldNotes-v1** sang v2, old/new cannot be compared directly unless baseline recalc/new dual-marker period. Một metric không có version là nguồn gây **false improvement** khi code đổi điều kiện ready.

### 30.3. Bảo mật evidence

Trace có thể lộ tên class, URL, device identifiers hoặc nội dung ghi chú khi app vô tình log. Thu dữ liệu synthetic, hạn chế truy cập, redact trước khi chia sẻ và **hash đúng bytes sau redaction**; không log token/password/note body. **Artifact ID không thay thế artifact URI thật**, và checksum placeholder không xác minh integrity.

## 31. So sánh Android và iOS: tương đương về nhiệm vụ, không về công thức hệ thống

| Ý định sản phẩm | Android measurement | iOS measurement | Cách so hợp lý |
|---|---|---|---|
| First visible UI khi mở process mới | TTID với COLD | Instruments first frame với new-process launch | So **trải nghiệm theo cohort**, ghi khác biệt OS/t0/hardware. |
| Người dùng có thể tạo ghi chú | Custom TTI-app + UI action | Custom TTI-app + XCUITest action | Cùng **readiness contract** và task oracle. |
| Quay lại app background nhanh | HOT hoặc scenario resume riêng | Process-alive resume | So user action **return to usable**, xác minh process state. |
| Sau UI re-create nhưng process chưa chết | WARM benchmark | Scene/view restoration khi process còn | Phân biệt Activity vs scene lifecycle, không gọi tên giống nhau. |
| Sau force quit/terminate | Process-not-running cold Android (tùy setup) | New process warm-cached iOS | Ghi riêng, không giả tương đương cache cold. |
| Phân bố người dùng thật | Android vitals TTID | MetricKit/Apple launch/resume aggregates | Không cộng thô vào một mean “mobile startup”. |

### 31.1. Không kết luận iOS nhanh hơn 100 ms từ một bảng

Fixture median FF iOS launch **610 ms** và Android cold TTID **710 ms**, nhưng devices/OS/start semantics khác nhau. **100 ms chênh không chứng minh bản native iOS được tối ưu hơn**. Nếu so sản phẩm trên hai platform, báo **mỗi nền tảng vs mục tiêu user/task và cohort tương ứng**, không vẽ race chart như hai phép đo đồng nhất.

### 31.2. Giải pháp đa nền tảng phải đo cả native entry

Flutter/React Native/Kotlin Multiplatform có thể dùng chung business logic, nhưng **Android process/Activity, iOS app/scene, plugin initialization, engine startup, first frame và native permissions** vẫn khác. Cần đo **native launch path + framework engine + first meaningful UI + TTI-app** riêng từng OS, rồi đối chiếu cùng task contract. Không dùng “shared code coverage 100%” thay startup measurements.

### 31.3. Kết hợp quality gates

Một release tốt cần **startup responsiveness, functional correctness, auth/privacy isolation, offline durability, crash/ANR rate và accessibility**. Nếu mở nhanh hơn bằng cách không render prompt permission cần thiết, bỏ authorization check hay làm giả button enabled, đó là **functional/security regression** dù TTI marker giảm.

## 32. Chọn thí nghiệm tối ưu theo pha gây trễ

Ví dụ bạn thấy **Android TTI p95=2200 ms** trong fixture và một trace xác nhận có lock DB:

1. **Hypothesis:** Background sync mở transaction quá lâu, UI list query đợi lock 350 ms.
2. **Bằng chứng:** Main thread/DB worker trace cho thấy wait interval ở đoạn critical path; mock network không đủ giải thích.
3. **Thay đổi đề xuất:** Thu hẹp transaction, không giữ DB lock qua network await, áp query/index phù hợp.
4. **Không làm:** Xóa transaction/owner filter để nhanh hơn; tăng splash time; đánh dấu fully drawn trước DB ready.
5. **Kiểm:** Chạy functional DB consistency tests, cold/warm benchmark cùng compilation/device, và quan sát TTID/TTI/per-run traces trên build mới.

### 32.1. Một phép tối ưu không thể chứng minh nguyên nhân một mình

Nếu TTI giảm từ1315→1060, điều đó không chứng minh riêng DB lock đã được sửa; cần **before/after trace** cho thấy lock wait co lại và những điều kiện khác giữ nguyên. Có thể nhiều thay đổi cùng lúc hoặc hệ thống bớt nóng; báo confidence/limitations.

### 32.2. Defer công việc cần có lifecycle owner

Trì hoãn analytics/image prefetch khỏi critical path giúp UI sớm sẵn sàng, nhưng task cần có **scope/cancelation/retry phù hợp**. Android WorkManager và iOS background APIs **không bảo đảm job chạy vào đúng giây**; nếu dữ liệu phải chắc chắn lưu, COMMIT local DB trước khi user thấy Saved rồi đồng bộ bất đồng bộ. Không chuyển một việc critical sang fire-and-forget rồi tuyên bố TTI cải thiện.

### 32.3. Biến đổi UI state không được thay action semantics

Nếu nút Tạo được enable sớm nhưng khi tap mới blocking synchronous DB open 600 ms, TTI-app đánh dấu sớm là **false ready**. Đo **action latency** ngay sau marker: tap→editor input usable; có thể yêu cầu không vượt threshold riêng. Như vậy benchmark khuyến khích **đem công việc tới đúng pha** thay vì đẩy mọi độ trễ sang lần tap đầu.

## 33. Một ma trận kiểm thử startup theo rủi ro

**E01–E48 là test design ideas**, không phải 48 PASS runs. Mỗi case độc lập theo mô tả, phải seed/reset đúng và gắn test ID khi thực thi.

| Mã | Kịch bản | Expected/oracle |
|---|---|---|
| **E01** | Android COLD process chưa chạy | Ghi TTID với mode COLD, raw iterations. |
| **E02** | Android WARM Activity re-create | Ghi warm TTID riêng, không trộn COLD. |
| **E03** | Android HOT return foreground | Ghi hot/display hoặc resume latency đúng mode. |
| **E04** | Android reportFullyDrawn không gọi | TTFD MISSING, không gán 0/TTID. |
| **E05** | Android reportFullyDrawn trước first frame | Nhận diện tín hiệu quá sớm, xem TTID=TTFD có thể sai intent. |
| **E06** | Compose ReportDrawnWhen dựa empty state hợp lệ | Empty list vẫn READY nếu create usable. |
| **E07** | Compose READY true nhưng Save không dùng được | UI action test FAIL, marker false ready. |
| **E08** | Android Macrobenchmark COLD setup cần app running | Hiểu library kill giữa setup/measure, không giữ state sai. |
| **E09** | Android benchmark trên emulator | Gắn label nonrepresentative, không dùng ra quyết định cuối. |
| **E10** | Android CompilationMode.DEFAULT vs None | Không gọi delta là code speedup nếu mode khác. |
| **E11** | Android Baseline Profile bỏ qua lazy list load | Review generator/readiness, profile chưa cover critical path. |
| **E12** | Android vitals cold TTID ≥5s | Gắn excessive theo Play Vitals, triage production cohort. |
| **E13** | Android TTID nhanh nhưng local DB chưa ready | TTI khác TTID, test tap mở editor. |
| **E14** | Android background sync giữ DB lock | Trace I/O/wait, không đo bằng screenshot. |
| **E15** | Android low battery khi benchmark | Invalid/noisy sample, ghi power state. |
| **E16** | Android warm cache account USER-A nhưng B login | Không mark ready khi dữ liệu A còn trong UI. |
| **E17** | iOS XCTApplicationLaunchMetric new-process | Đo Apple launch metric, không gọi tự là Cold iOS. |
| **E18** | iOS waitUntilResponsive=true | Không đồng nghĩa Create-note task ready. |
| **E19** | iOS prewarmed launch | Phân loại prewarming, không dùng app init marker làm user t0. |
| **E20** | iOS force-quit rồi launch | Process mới, cache có thể warm; ghi rõ. |
| **E21** | iOS background resume process sống | Đo resume TTI-app và action proof. |
| **E22** | iOS đã bị OS kill trước “resume” | Reclassify new launch, không ép resume. |
| **E23** | iOS Instruments App Launch slow dyld | Xem process init và symbolized call stacks. |
| **E24** | iOS main thread blocked 350ms | Thread state/lock stack, không suy chỉ CPU usage. |
| **E25** | iOS SwiftData/Core Data migration sau upgrade | Gắn cohort migration, TTI và correctness. |
| **E26** | iOS os_signpost scope thoát trước Task async | Interval không đo task thật, sửa lifecycle. |
| **E27** | iOS MetricKit legacy MXAppLaunchMetric | Kiểm OS/API/deprecation, không trộn báo cáo mới. |
| **E28** | iOS MetricKit daily histogram đến trễ | Không tuyên bố là benchmark của một run. |
| **E29** | iOS test button enabled nhưng overlay che | XCUITest isHittable/tap phải phát hiện. |
| **E30** | iOS Debug build launch chậm hơn Release | Không so hai config như code regression. |
| **E31** | Offline với local DB có 120 notes | READY khi UI/local create usable, sync không chặn. |
| **E32** | Offline local empty state hợp lệ | READY nếu create/local save được. |
| **E33** | Unauthorized session nhưng UI hiện list cache | NOT_READY/security issue dù first frame nhanh. |
| **E34** | First install secure storage setup | Test cohort riêng, không gộp daily cold. |
| **E35** | Schema migration làm TTI dài | Đo migration đúng schema và data counts. |
| **E36** | Thumbnail prefetch còn chạy khi editor mở được | TTI không cần chờ prefetch phụ. |
| **E37** | App crash trước FF | CRASH, không tự đưa latency=0. |
| **E38** | App treo 10s không READY | TIMEOUT/CENSORED, giữ failure rate. |
| **E39** | Test runner bị mất USB | INFRA_BLOCKED, không gọi product crash. |
| **E40** | TTFD không có trên SDK/missing call | NULL/MISSING, không fake 0. |
| **E41** | Android cold TTID dataset 10 mẫu | Median710, p90=780, p95=1200. |
| **E42** | Android cold TTI dataset 10 mẫu | Median1315, p95=2200. |
| **E43** | iOS launch TTI dataset 10 mẫu | Median935, p95=1490. |
| **E44** | Android TTI fix dataset | Median1060, p95=1380. |
| **E45** | So median của hai nhóm metric | Không suy median phase delta bằng hiệu median. |
| **E46** | Percentile n10 theo nearest-rank | p95 là max, sample quá nhỏ cho gate production. |
| **E47** | Evidence trace chứa note/customer info | Redact, retention và hash bytes thật. |
| **E48** | Android/Apple platform start semantics khác | Không gọi cold Android = warm iOS vì tên tương tự. |

### 33.1. Những ca có tính phủ định

E04, E07, E16, E19, E22, E29, E33, E37–E40 giúp phát hiện **“chỉ số khởi động đẹp nhưng app thực tế không usable hoặc phép đo sai”**. Không chỉ kiểm thành công; một test startup tốt phải có **negative control** nơi readiness marker phát sai và test phải FAIL.

### 33.2. Test design chưa là execution evidence

Các E01–E48 **chưa được build/chạy**. Khi triển khai, tạo stable testcase ID, platform/device requirements, setup, measured metric, expected/actual và evidence links. Một CSV chứa “E01..E48” không được công bố “48/48 PASS”; nếu chưa chạy là **DESIGNED/NOT_RUN**.

## 34. Hai mươi kịch bản Gherkin phân biệt start và readiness

Các kịch bản dưới đây là **Given/When/Then design**, không phải automation đã chạy. Một scenario có thể cần các step definitions/platform runners khác nhau; không ghép Android/iOS thành một test run chỉ vì cùng tên tính năng.

~~~gherkin
Feature: Khởi động FieldNotes và sẵn sàng tương tác

  Scenario: Android cold start báo first frame
    Given process FieldNotes Android không tồn tại
    And device và compilation mode đã được cố định
    When launcher khởi động app dưới StartupMode.COLD
    Then TTID đo từ launch intent tới first frame
    And run ghi app build và device profile

  Scenario: Android warm start không bị gộp cold
    Given Macrobenchmark được cấu hình StartupMode.WARM
    When Activity được mở lại theo test harness
    Then result gắn nhãn Android warm
    And không đưa vào nhóm cold samples

  Scenario: Android hot start vẫn có thể bị chặn tương tác
    Given host Activity đã trong bộ nhớ
    And ứng dụng chuyển foreground
    When hot start đo first-display proxy
    Then app còn phải kiểm action ready riêng
    And first frame nhanh không thay thế task proof

  Scenario: Android fully drawn phải chờ phần nội dung quan trọng
    Given màn chỉ có shell và nút Tạo đang disabled
    When shell render frame đầu tiên
    Then app chưa được coi READY theo FieldNotes-v1
    And reportFullyDrawn không nên báo sớm chỉ vì shell tồn tại

  Scenario: Android empty state hợp lệ vẫn ready
    Given USER-A đã được xác minh
    And local database trả danh sách trống hợp lệ
    When màn empty được render cùng nút Tạo hoạt động
    Then READY-FieldNotes-v1 có thể true
    And không cần đợi server trả một bản ghi mới

  Scenario: Android không có TTFD do thiếu report
    Given activity không gọi reportFullyDrawn
    When startup result được tổng hợp
    Then TTFD được ghi MISSING
    And không gán TTFD bằng 0 hoặc bằng TTID

  Scenario: Android Baseline Profile phải được ghi như metadata
    Given baseline dùng CompilationMode.None
    And candidate dùng CompilationMode.DEFAULT
    When reviewer so kết quả startup
    Then không quy chênh lệch hoàn toàn cho thay đổi code
    And phải chạy lại theo cùng compilation policy

  Scenario: Android physical device là baseline quyết định
    Given một benchmark được chạy trên emulator host đang bận
    When kết quả bị dao động
    Then report đánh dấu nonrepresentative environment
    And final gate cần measured runs trên physical device phù hợp

  Scenario: iOS new process launch không tự là cold cache
    Given XCUIApplication launch app sau terminate
    When XCTApplicationLaunchMetric ghi duration
    Then report ghi process launch và cache condition đã biết
    And không khẳng định cold boot nếu chưa kiểm OS cache state

  Scenario: iOS resume đòi process còn sống
    Given FieldNotes iOS được chuyển background
    And app process còn tồn tại
    When người dùng activate app
    Then metric được phân vào resume scenario
    And task-ready đo tới khi nút Tạo thực sự usable

  Scenario: iOS process bị OS kill khi background
    Given app từng background trước lần activation
    And OS đã chấm dứt process
    When user mở lại app
    Then scenario phải được reclassify thành new-process launch
    And không gộp vào resume cohort

  Scenario: iOS prewarming làm marker app init không phải user t0
    Given OS có thể chuẩn bị app trước user tap
    When app initialization signpost xuất hiện trước activation
    Then không coi app init timestamp là user launch start
    And phân tích theo Apple launch metric và optimized launch cohort

  Scenario: iOS XCUITest xác nhận nút thực sự dùng được
    Given marker home.ready đã xuất hiện
    When test nhấn note.create
    Then editor nhập liệu phải mở được
    And nếu tap bị overlay chặn thì marker là false ready

  Scenario: Offline không chặn tạo bản nháp
    Given USER-A đã được kiểm quyền
    And local DB sẵn sàng nhưng server offline
    When người dùng mở FieldNotes
    Then Tạo và lưu draft local vẫn dùng được
    And background sync không làm điều kiện bắt buộc của READY

  Scenario: Startup crash không biến thành số 0 ms
    Given app crash trước first frame
    When pipeline tổng hợp startup samples
    Then outcome là CRASH
    And sample không được ghi successful startup duration bằng 0

  Scenario: Readiness timeout phải giữ trong báo cáo
    Given app render skeleton nhưng không bao giờ enable action
    When test chờ READY quá timeout 10 giây
    Then outcome là TIMEOUT
    And completion rate giảm thay vì loại run âm thầm

  Scenario: Phân vị p95 của 10 mẫu dùng nearest-rank
    Given nhóm Android cold TTID có 10 mẫu đã sắp xếp
    When áp p95 nearest-rank
    Then lấy phần tử thứ 10 bằng 1200 ms
    And báo giới hạn độ ổn định khi chỉ có 10 mẫu

  Scenario: So Android candidate không đổi readiness contract
    Given baseline Android cold TTI median là 1315 ms
    And candidate là 1060 ms theo cùng contract
    When tính improvement tương đối
    Then giá trị giảm khoảng 19.39 phần trăm
    And không bỏ owner check hoặc local commit để giảm latency

  Scenario: Performance gate phát hiện đuôi iOS xấu
    Given iOS launch TTI median 935 ms đạt ngưỡng
    And iOS launch TTI p95 1490 ms vượt 1400 ms
    When đánh giá STARTUP-GATE-V1
    Then G-06 FAIL
    And kết luận tổng không thể GO chỉ từ median tốt

  Scenario: Tối ưu bản mới không viết lại kết quả cũ
    Given RC-03 có startup run và trace gốc
    And RC-04 chạy lại trên binary khác
    When nhóm so trước và sau fix
    Then lưu run mới cùng metadata và evidence mới
    And raw samples và failures của RC-03 vẫn giữ nguyên
~~~

### 34.1. Dùng dữ liệu để biến scenario thành automation

Khi triển khai Gherkin, Given phải **seed đúng session/DB/network/process/cache**, When phải **gửi action và ghi t0 cùng clock domain**, Then phải **đọc metric và action oracle**, không chỉ nhìn screenshot. Một scenario không có code runner vẫn là **DESIGNED**, không thể ghi PASS.

### 34.2. Các scenario cần kiểm trên thiết bị thật

Cold-cache after reboot, power/thermal effects, background OS process eviction và iOS prewarming có tính phụ thuộc hệ thống khó cố định. Có thể làm **device exploratory/diagnostic runs** thay vì bắt CI mô phỏng hoàn toàn chính xác; nhưng phải gắn nhãn **observed state**, không ép tình huống không kiểm soát vào một metric group.

## 35. Bài thực hành P1–P9 trên fixture FieldNotes

### 35.1. Quy tắc chung

Mỗi bài P1–P9 **độc lập** trừ thứ tự trong chính bài. **Tất cả dữ liệu là số tổng hợp**; không tái sử dụng số liệu từ một scenario sang scenario khác như thể chúng là paired per-run measurements. Nếu đề yêu cầu metric system và app marker, ghi rõ nguồn và boundary. Không tự tạo file result/trace giả rồi khai đó là benchmark đã chạy.

### 35.2. P1 — Chọn tên start mode đúng nền tảng

**Tình huống A:** Android process chưa có, Activity phải tạo mới. **B:** Android process vẫn có nhưng Activity phải được tạo lại. **C:** Android Activity/UI còn memory, foreground trở lại. **D:** iOS vừa force quit rồi mở app lần nữa, process mới nhưng OS caches chưa được reset. **E:** iOS app còn suspended process, foreground được activate. **F:** iOS thiết bị vừa reboot và app phải launch.

**Yêu cầu:** Phân loại A–F, chọn metric/tool đúng; giải thích vì sao không gọi **D** là tương đương **Android WARM** chỉ vì cùng từ “warm”, và vì sao E cần xác minh process vẫn sống.

### 35.3. P2 — Tính phân vị các nhóm Android

**Dữ liệu:** Dùng **A-C-FF, A-C-FD, A-C-TTI, A-W-FF, A-H-FF** ở mục 7, đều n=10 sorted.

**Yêu cầu:**

1. Tính median/p90/p95 cho từng nhóm theo nearest-rank.
2. Nêu ý nghĩa của TTID, reported TTFD và TTI-app.
3. Giải thích vì sao không lấy **1315-710** làm median của time **FF→READY** nếu thiếu paired attempts.
4. Xác định nhóm nào cần điều tra vì reported fully drawn có thể sớm hơn task-ready.
5. Chỉ ra điều gì cần ghi nếu TTFD bị thiếu ở một API level/test setup.

### 35.4. P3 — Tính phân vị iOS và tránh so sánh sai

**Dữ liệu:** Dùng **I-L-FF, I-L-TTI, I-R-TTI** ở mục 7.

**Yêu cầu:**

1. Tính median/p90/p95 cho ba nhóm.
2. Giải thích khác nhau giữa **new-process launch** và **resume**.
3. Nêu vì sao **iOS FF median610 ms** và **Android TTID median710 ms** không chứng minh iOS “nhanh hơn 100 ms” một cách tuyệt đối.
4. Giải thích MetricKit prewarming/optimized time-to-first-draw và vì sao không đồng nhất với custom TTI-app.
5. Nếu XCUITest kiểm nút được enabled nhưng tap không mở editor, trạng thái readiness là gì?

### 35.5. P4 — Android tối ưu sau khi tìm bottleneck

**Dữ liệu:** Baseline A-C-TTI median1315, p95=2200. Candidate **A-C-TTI-FIX** = 920, 980, 1010, 1030, 1050, 1070, 1100, 1120, 1150, 1380 ms.

**Yêu cầu:**

1. Tính median và p95 của candidate.
2. Tính **giảm tuyệt đối** và **tỉ lệ phần trăm cải thiện** median/p95.
3. Nêu ít nhất 5 thuộc tính môi trường phải giữ khi so A/B.
4. Một developer tắt owner check để giảm 100 ms nữa; vì sao không được tính đây là tối ưu hợp lệ?
5. Một trace cho thấy DB lock wait; nên đo thêm điều gì để chứng minh đó là root cause?

### 35.6. P5 — Phân tích timeline có công việc song song

**Dữ liệu của một run độc lập:** process 0–260, DI 260–390, UI draw 390–680, DB critical 680–1080, enable action 1080–1320, thumbnail prefetch 1080–1900 ms.

**Yêu cầu:**

1. Xác định first frame, TTI-app và khoảng FF→TTI.
2. Giải thích vì sao không cộng 820 ms thumbnail vào TTI.
3. Nếu DB critical giảm 400→200 ms và không có dependency mới, dự đoán TTI thay đổi thế nào theo mô hình.
4. Nếu prefetch tranh CPU với main thread, có thể thật sự làm TTI chậm không?
5. Phân biệt **critical path duration**, **sum of CPU work** và **wall-clock elapsed time**.

### 35.7. P6 — Sửa false ready trong Android Compose và iOS SwiftUI

**Hai nhánh riêng:** Android ReportDrawnWhen trả true ngay sau shell render, nhưng nút Tạo vẫn disable trong 250 ms; iOS marker home.ready được đặt ở onAppear, nhưng repository local chưa mở và XCUITest tap không mở editor.

**Yêu cầu:** mô tả cách định nghĩa readiness hợp lệ và sửa điểm phát marker, bổ sung UI action test, phân biệt **system TTFD** với custom TTI-app, và ghi cách thay **readiness contract version** nếu product đổi hành vi cần thiết.

### 35.8. P7 — Chọn công cụ để điều tra hai lỗi

**A:** Android cold TTID chậm thêm 400 ms sau khi thêm SDK mới, trace thấy nhiều class initializers/main-thread I/O. **B:** iOS launch first frame nhanh, nhưng TTI-app p95 bị tăng khi Core Data migration chạy, Instruments cho thấy main thread blocked chờ DB.

**Yêu cầu:** với A và B, nêu tool, metric, trace evidence, giả thuyết root cause, thay đổi ít rủi ro và regression tests. Giải thích vì sao chỉ tăng thời gian splash hoặc chuyển mọi thứ sang async fire-and-forget không phải fix.

### 35.9. P8 — Tình huống lỗi đo và tính completion

**Nhánh độc lập:** 10 lần dự định đo Android cold TTI; **8 SUCCESS** với 8 durations hợp lệ (giả định), **1 TIMEOUT sau 10.000 ms**, **1 INFRA_BLOCKED do mất USB**.

**Yêu cầu:**

1. Có bao nhiêu attempt thực sự bắt đầu app?
2. Tính **success rate trong các app-start attempts thực sự** (không tính INFRA_BLOCKED), cùng mẫu số rõ.
3. Có được tự tính p95 từ 8 successful runs và tuyên bố mọi startup đạt không?
4. Nếu một SUCCESS có UI marker sớm nhưng tap Create FAIL, phân loại lại thế nào?
5. Chọn evidence cho TIMEOUT/INFRA_BLOCKED và trình bày chúng tách nhau.

### 35.10. P9 — Áp release gate và kiểm lịch sử RC-04

**Dữ liệu:** STARTUP-GATE-V1 ở mục 28, toàn bộ fixture RC-03 mục 7; Android candidate chỉ sửa A-C-TTI, các nhóm khác giữ nguyên. Không có binary hoặc test evidence thật trong bài.

**Yêu cầu:**

1. Đánh giá **G-01–G-09** trên RC-03, phân biệt FAIL và NOT_VERIFIED.
2. Quyết định GO/NO-GO, nêu ít nhất ba lý do.
3. Đánh giá lại **G-01/G-02** khi dùng candidate A-C-TTI-FIX và chỉ ra gate vẫn chưa đạt.
4. Nhóm cố tăng iOS p95 threshold từ 1400→1500 sau khi thấy 1490; cần quy trình gì?
5. Nếu RC-04 giả định có **Android median1060/p95 1380**, **iOS launch TTI p95 1260** (với median và mọi gate latency khác đều đạt), toàn bộ mandatory action tests 10/10 PASS trên mỗi nhóm, metadata/evidence được xác minh, không có functional/security regressions, có thể đề xuất GO không?
6. Có được sửa các measurement records của RC-03 thành PASS khi RC-04 đạt không?

### 35.11. Kết quả phải nộp

Bài làm gồm **bảng phân loại lifecycle, phép tính median/p90/p95, so baseline vs candidate, timeline critical path, instrumented readiness contract, bảng tool→symptom, error/timeout handling và release-gate report**. Nêu rõ **synthetic data vs actual measured data**. Nếu không có Android physical device hoặc macOS/Xcode, có thể hoàn thành phân tích và thiết kế test, nhưng **không công bố số benchmark mới từ môi trường chưa chạy**.

## 36. Đáp án tự đối chiếu P1–P9

### 36.1. P1 — Không tráo đổi tên lifecycle

| Nhánh | Phân loại | Công cụ/metric hợp lý |
|---|---|---|
| **A** | Android **cold** process-not-running | Macrobenchmark StartupMode.COLD + StartupTimingMetric. |
| **B** | Android **warm** Activity/UI re-create | Macrobenchmark StartupMode.WARM, ghi process/Activity setup. |
| **C** | Android **hot** foreground | StartupMode.HOT hoặc scenario resume riêng, thêm task-ready. |
| **D** | iOS **new-process launch, warm-cache possible** | XCTApplicationLaunchMetric / Instruments App Launch. |
| **E** | iOS **resume** process-alive | Instruments/MetricKit resume, custom activation-to-ready. |
| **F** | iOS **launch after reboot/cold cache conditions** | App Launch profiler với reboot/cache state, physical device. |

Android **WARM** có thể giữ process và tạo lại Activity theo macrobenchmark setup, còn iOS warm launch thường là **process mới với caches còn ấm**. E phải kiểm process còn sống; nếu bị kill, đây là **new launch**, không tính resume.

### 36.2. P2 — Kết quả phân vị Android

| Nhóm | Median | p90 | p95 | Ý nghĩa |
|---|---:|---:|---:|---|
| **A-C-FF** | **710 ms** | **780 ms** | **1200 ms** | Android TTID first frame. |
| **A-C-FD** | **1160 ms** | **1250 ms** | **1980 ms** | App reported fully drawn. |
| **A-C-TTI** | **1315 ms** | **1460 ms** | **2200 ms** | FieldNotes primary task ready. |
| **A-W-FF** | **335 ms** | **420 ms** | **550 ms** | Android warm TTID. |
| **A-H-FF** | **137,5 ms** | **170 ms** | **240 ms** | Android hot first-display proxy. |

**605 ms = 1315-710** chỉ là **chênh lệch hai median**, không thể gọi median khoảng **FF→TTI** thiếu paired attempts. Nhóm **A-C-FD** cần review **reportFullyDrawn signal quá sớm** vì app action-ready còn muộn hơn. TTFD thiếu phải ghi **MISSING**, không điền TTID/0.

### 36.3. P3 — Kết quả phân vị iOS

| Nhóm | Median | p90 | p95 |
|---|---:|---:|---:|
| **I-L-FF** | **610 ms** | **700 ms** | **980 ms** |
| **I-L-TTI** | **935 ms** | **1040 ms** | **1490 ms** |
| **I-R-TTI** | **165 ms** | **210 ms** | **290 ms** |

**Launch** cần process creation; **resume** process còn sống. Apple **prewarming/optimized launch** có metric cohort riêng, **không** phải READY-FieldNotes-v1. **610 vs 710 ms** là hai OS/hardware/t0 conditions, không thể tuyên bố iOS nhanh hơn 100 ms vì tối ưu code. Nếu marker READY xuất hiện nhưng XCUITest tap Create không mở editor, báo **FALSE_READY / FUNCTIONAL_FAIL**, không PASS task readiness.

### 36.4. P4 — Android baseline và candidate

\[
\mathrm{median}_{candidate}=(1050+1070)/2=1060\ ms
\]

\[
p95_{candidate}=1380\ ms
\]

| | Baseline | Candidate | Cải thiện |
|---|---:|---:|---:|
| Median | 1315 | 1060 | **255 ms / ≈19,39%** |
| p95 | 2200 | 1380 | **820 ms / ≈37,27%** |

Giữ **device/OS, release-like binary, CompilationMode/Baseline Profile, local DB 120 notes, account/session, network stub, power/thermal, readiness contract**, và measurement harness version. Tắt **owner authorization** để nhanh hơn là **data leak/security regression**. Nếu nghi DB lock, cần **paired traces/call stacks, wait duration, transaction spans và per-run TTI**, rồi A/B nhiều mẫu.

### 36.5. P5 — Critical path và overlap

- **First frame = 680 ms**.
- **TTI-app = 1320 ms**.
- **FF→TTI = 1320-680 = 640 ms**.
- Thumbnail prefetch từ1080→1900 chạy **overlap** với enable action; **không cộng 820 ms vào TTI** nếu không là dependency.
- DB duration400→200, giữ các pha sau tương tự và không có bottleneck khác: **TTI kỳ vọng 1120 ms**, cải thiện200 ms; phải đo xác thực.

Nếu prefetch tranh CPU/disk/network với critical task, nó **vẫn có thể gián tiếp kéo dài** TTI, cần trace có thread scheduling. **Critical path duration** là chuỗi phụ thuộc quyết định wall-clock; **sum of CPU work** có thể tăng/giảm khác; **elapsed time** tới ready đo theo clock monotonic, không bằng tổng mọi parallel spans.

### 36.6. P6 — Sửa false ready

**Android:** ReportDrawnWhen chờ **session verified + local source usable + primary create enabled + no blocking overlay**, không chỉ shell rendered. **iOS:** home.ready đặt khi state kết nối với SwiftUI view và action handlers **thực sự có thể hoạt động**; dùng XCUITest tap Create rồi xác nhận editor mở. Android TTFD là **app-declared OS signal**, iOS TTI-app là **custom interval**; cả hai cần **UI interaction proof** để bắt false ready. Nếu product thay action/role phải hoàn tất trước ready, bump **readiness contract version**, không ghép percentile của v1/v2 mù quáng.

### 36.7. P7 — Truy nguyên hai bottleneck

| | Công cụ | Bằng chứng | Fix hướng tới |
|---|---|---|---|
| **A Android** | Macrobenchmark cold TTID + Perfetto, class loading/trace | Main-thread initializer/SDK sections + before/after launch times | Lazy init SDK **không thiết yếu**, tách I/O khỏi UI path, đảm bảo lifecycle. |
| **B iOS** | XCT launch/TTI test + Instruments App Launch/Time Profiler/signposts | Main thread blocked do Core Data migration/DB wait, build/schema | Migration strategy/background work hợp lệ, progress state, data consistency. |

**Splash animation** chỉ đổi perception, không tự giảm I/O; **fire-and-forget** có thể phá commit/permission/session guarantee. Sau fix, test **startup + data integrity + migration + offline + first action** trên chính build mới.

### 36.8. P8 — Outcome và completion

**9 app-start attempts thực**: 8 SUCCESS và 1 TIMEOUT; **1 INFRA_BLOCKED** chưa khởi chạy app hợp lệ.

\[
\mathrm{successRate}=\frac{8}{9}\times100\approx88{,}89\%
\]

**Không công bố “p95 cho mọi startup”** từ 8 successful runs mà giấu timeout. Có thể báo percentile riêng của 8 successful starts **nếu có đủ 8 durations**, luôn kèm **8/9 completion, 1 TIMEOUT, 1 infra invalid** và giới hạn tail sample size. Nếu một “SUCCESS” thực ra marker false ready/tap FAIL, reclassify nó **FALSE_READY/FUNCTIONAL_FAIL**, còn **7/9 ≈77,78%** truly usable attempts. TIMEOUT cần UI/trace/process logs; INFRA_BLOCKED cần runner/device/USB evidence, không tự gán product defect.

### 36.9. P9 — STARTUP-GATE-V1

| Gate | RC-03 | Trạng thái |
|---|---:|---|
| **G-01** Android cold TTI median ≤1200 | 1315 | **FAIL** |
| **G-02** Android cold TTI p95 ≤1800 | 2200 | **FAIL** |
| **G-03** Android warm FF median ≤400 | 335 | PASS |
| **G-04** Android hot FF median ≤180 | 137,5 | PASS |
| **G-05** iOS launch TTI median ≤1100 | 935 | PASS |
| **G-06** iOS launch TTI p95 ≤1400 | 1490 | **FAIL** |
| **G-07** iOS resume TTI p95 ≤350 | 290 | PASS |
| **G-08** Actions 10/10, evidence đúng build | Không có actual runs | **NOT_VERIFIED** |
| **G-09** Metadata và sample validity | Synthetic only | **NOT_VERIFIED** |

**RC-03 NO-GO (fixture)**. Android candidate median1060/p951380 có thể làm G-01/G-02 **PASS**, nhưng iOS G-06 và evidence còn chưa đạt. **Không hạ p95 gate sau khi nhìn số** nếu không có policy revision + approval được lưu. Trong RC-04 giả định của đề, khi **mọi threshold, action proof, evidence và functional/security gates đều đạt** trên build thật, nhóm **có thể đề xuất GO**, vẫn cần release owner phê duyệt theo quy trình. **Không thay historical RC-03 records**: lưu run/trace/baseline mới để so.

### 36.10. Rubric gợi ý

| Trọng số | Tiêu chí |
|---:|---|
| **20%** | Phân biệt Android cold/warm/hot và iOS launch/resume/prewarming. |
| **20%** | Tính median/p90/p95, A/B improvement, mẫu số/outcome đúng. |
| **15%** | First frame vs TTFD vs true readiness, UI action test. |
| **15%** | Android Macrobenchmark/Perfetto và iOS XCTest/Instruments/MetricKit. |
| **10%** | Critical-path analysis và các phép trừ đúng clock/paired run. |
| **10%** | Thiết kế startup protocol không thiên lệch, bảo vệ security/offline. |
| **10%** | Evidence/CI và release gate có lý do, lưu lịch sử. |

Rubric dùng cho tự học, không phải kết quả chấm tự động của hệ thống.

## 37. Quy trình triage một regression startup trên release candidate

Một nhóm phát hiện Android cold TTI-app p95 tăng từ khoảng 1.400 ms lên 2.200 ms khi nâng SDK. **Không đủ** để ghi “do SDK” chỉ vì thay đổi diễn ra cùng thời điểm; phải kiểm giao thức đo, từng run trace, compilation/device state và correctness.

### 37.1. Từ cảnh báo tới một hypothesis có thể kiểm

~~~mermaid
flowchart TD
    A["CI/production báo startup regression"] --> B{"Cùng metric và readiness version?"}
    B -- "Không" --> C["Phân loại lại / đo theo contract chung"]
    B -- "Có" --> D{"Cùng build/device/compilation/fixture?"}
    D -- "Không" --> E["Chuẩn hóa test protocol"]
    D -- "Có" --> F["Kiểm raw samples + timeout/crash"]
    F --> G["Chọn traces của median và tail"]
    G --> H["Tìm critical path + app lifecycle"]
    H --> I["Một thay đổi tối thiểu, giữ correctness"]
    I --> J["New build: benchmark + action tests"]
    J --> K{"Gate và evidence đạt?"}
    K -- "Chưa" --> G
    K -- "Đạt" --> L["Đề xuất release approval"]
~~~

### 37.2. Một defect nên nối với những bản ghi nào?

~~~text
DEF-STARTUP-04 (hypothetical)
  Release baseline: RC-03
  Affected: Android cold STARTUP-GATE G-01/G-02
  Symptom: Median 1315ms, p95 2200ms, policy 1200/1800
  Fixture: USER-A, 120 local notes, physical AND-PROFILE-A
  Evidence needed: raw Macrobenchmark iterations + Perfetto traces
  Candidate root cause: DB lock waiting on background sync
  Verification: new build + no data loss/account leak
  RC-03 remains FAILED even after RC-04 PASS
~~~

**Đây là issue mẫu, chưa có artifact thực.** Không tự tạo EVD link khi chưa upload trace, không chèn raw token/note body vào issue. Lỗi dữ liệu sau sửa hoặc security regression không được đổi thành “performance optimization accepted”.

### 37.3. Khi nào cần rollback

Nếu launch timeout/crash tăng nhiều ở người dùng thật, hoặc TTI xấu khiến tác vụ chính không hoàn thành, nhóm có thể **pause rollout/rollback theo chính sách release**. Tại thời điểm đó, một cấu hình gate đã đạt ở một lab device **không phủ định production regression**; dùng Android vitals/MetricKit/telemetry + incident data để đánh giá thực tế.

### 37.4. Mở lại issue khi giả thuyết sai

Giảm thời gian DI từ130 xuống80 ms trong trace nhưng total TTI không đổi có thể cho thấy **bottleneck khác chi phối**. Cập nhật hypothesis cùng evidence; không ghi “fixed” chỉ vì một hàm nhanh hơn. Giữ nguyên raw measurements và đường găng trace trước/sau.

## 38. Những sai lầm thường gặp khi đo startup

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Coi splash biến mất là TTI | Button/data có thể chưa dùng được | Định nghĩa và kiểm READY với thao tác thật. |
| Coi TTID là nội dung chính đầy đủ | Async loading xảy ra sau first frame | Thêm TTFD/TTI-app và UI action proof. |
| Gọi TTFD là metric luôn được OS tự có | App phải phát reportFullyDrawn | Instrument đúng và kiểm missing data. |
| Gọi reportFullyDrawn khi UI vừa hiện shell | Metric đẹp giả | Đợi critical content/action state. |
| Đợi toàn bộ analytics sync trước full drawn | TTFD kéo dài không cần thiết | Phân critical vs optional work. |
| Dùng button.enabled thay test tap | Overlay/handler có thể lỗi | UI test tap→editor usable. |
| Lấy một lần chạy nhanh nhất để báo cáo | Chọn mẫu có lợi | Raw sample set, median/tail. |
| Dùng p95 n10 như production SLA đáng tin | Nearest-rank p95=max, nhiều noise | Tăng mẫu, CI/production statistics phù hợp. |
| Trộn median và p95 trong cùng biểu đồ không nhãn | Không cùng ý nghĩa percentile | Ghi công thức, sample count, cohort. |
| Trừ hai median để tính median phase gap | Thiếu pairing | Tính delta từng run cùng clock. |
| Trộn nanoseconds và milliseconds | Sai đơn vị x10^6 | Chuẩn hóa units từ nguồn. |
| Lấy wall clock thay monotonic duration | NTP/clock update có thể đổi | Dùng monotonic clock cho elapsed time. |
| So Android cold với iOS warm theo tên | Khác process/cache semantics | So cùng user intent + state/metric rõ. |
| Gọi iOS app.terminate rồi launch là cold reboot | Cache có thể còn ấm | Ghi process launch/warm-cache. |
| Coi iOS resume sau OS kill là resume | Process đã restart | Reclassify new launch. |
| Bỏ qua iOS prewarming | t0 app marker có thể trước user tap | Dùng Apple launch metrics/cohort. |
| Trộn app init signpost với OS launch t0 | Bỏ qua process creation/dyld | Correlate clock domains và ghi boundary. |
| Chạy Android benchmark trên emulator nhưng công bố cho người dùng | Host noise/hardware khác | Dùng physical device cho release performance. |
| So debug với release-like | Optimizations khác | Cùng binary/profile config. |
| Thay CompilationMode giữa A/B | ART precompilation khác | Khóa compilation policy. |
| Không ghi Baseline Profile state | Startup khác do profile | Ghi metadata và generator coverage. |
| Xóa data trước mọi cold run | Đo fresh install, không phải daily cold | Tách use case/data setup. |
| Không reset/kiểm process giữa starts | Trộn cold và hot | Macrobenchmark start mode và PID/trace. |
| Force-stop rồi nghĩ đã xóa OS caches | Process state khác cache state | Phân biệt reboot/cache warm/force-stop. |
| Test network với production API thật | RTT/load thay đổi và dữ liệu rủi ro | Stub hoặc staging kiểm soát. |
| Dùng local DB rỗng thay 120 notes mà không báo | Workload giảm | Giữ fixture hoặc gắn cohort riêng. |
| Không kiểm session/account state | Cache leak có thể che latency | Owner guard/authorization tests. |
| Bỏ migration samples như outlier | Bỏ user upgrade path | Migration cohort + readiness/errors. |
| Không ghi nhiệt độ/pin | Tail biến động do throttling | Thermal/power state, cooldown. |
| Chạy A hết rồi B hết | Drift làm bias | Randomize hoặc A-B-B-A blocks. |
| Bỏ sample lớn nhất vì “lỗi” không có evidence | Che tail risk | Triage, documented exclusion policy. |
| Ghi TIMEOUT=0 ms | Giảm giả median/tail | Outcome TIMEOUT/CENSORED riêng. |
| Bỏ TIMEOUT khỏi success rate | Che false ready | Count completion, report censoring. |
| Ghi runner USB failure là app crash | Sai root cause | INFRA_BLOCKED và rerun. |
| Ghi TTFD=MISSING thành TTID | False fully-drawn data | Missing instrumentation state. |
| Tính time-to-save rồi gọi startup metric | Khác t0/tend | Metric name riêng cho user task. |
| Gộp result của các builds vào một p95 | Không biết release bị lỗi | Filter exact build/OS/cohort. |
| Quên readiness contract revision | App đổi ý nghĩa marker | Version + dual markers khi migration. |
| Dùng signpost begin/defer quanh async Task khởi tạo | Chỉ đo enqueue | Đặt signpost trong async operation lifecycle. |
| Tối ưu chỉ theo CPU count không nhìn wait | Main thread có thể blocked | Instruments thread states/Perfetto. |
| Tổng parallel spans thành wall time | Count overlap nhiều lần | Critical-path analysis. |
| Dời DB commit sau UI Saved | Mất dữ liệu dù nhanh | Commit/ack semantics đúng. |
| Bỏ owner filter để tiết kiệm 100 ms | Lộ dữ liệu | Security gate không thể hy sinh. |
| Cache mọi ảnh để giảm TTI | Memory/energy tăng và app bị kill | Đo tài nguyên, lazy decode. |
| Chuyển toàn bộ tác vụ sang fire-and-forget | Task mất/cancel sai lifecycle | Structured concurrency/background policy. |
| Dùng Android vitals threshold 5s làm target nội bộ | Quá chậm với UX nhiều app | Budget theo sản phẩm/risk. |
| Đọc MetricKit daily report như 1 test attempt | Dữ liệu aggregate/delivery lag | Phân lab vs production. |
| Trộn MetricKit legacy/new API mà không version | Mốc đo khác | API/OS/definition metadata. |
| Có EVD ID nhưng chưa upload trace | Không chứng minh artifact tồn tại | Validate URI/retrieval/checksum. |
| Hash raw artifact nhưng upload bản đã redact | Không kiểm integrity bản được chia sẻ | Hash file sau redaction. |
| Đưa token/PII vào trace/screenshot | Rò thông tin | Synthetic fixtures, access/retention. |
| Xóa FAIL RC-03 khi RC-04 PASS | Mất audit và rollback evidence | Immutable run history. |

### 38.1. Một “cải thiện” phản tác dụng

Nếu app bỏ việc đọc local notes trước khi bật Tạo, TTI giảm 200 ms nhưng tap Tạo làm app freeze 500 ms, **tổng user-perceived time-to-first-edit có thể tệ hơn**. Vì vậy test marker READY phải đi kèm **first-action latency**/functional proof; có thể đặt thêm ngưỡng **tap→editor usable** khi tác vụ quan trọng.

### 38.2. Một benchmark nhanh nhưng không đại diện

Một flagship phone đo Android cold TTID median550 ms không nói điện thoại RAM thấp sẽ đạt mức đó. Cần **device matrix** bao gồm máy đủ thấp để đại diện khách hàng, OS versions, storage/thermal và network variants; báo **per-cohort distributions**, không suy từ một thiết bị nhanh.

## 39. Checklist đo và công bố một kết quả startup

### 39.1. Trước khi chạy

- [ ] Có user task và **readiness contract version** bằng acceptance criteria.
- [ ] Phân biệt **first frame, fully drawn và actual user-action readiness**.
- [ ] Quy định platform start scenarios: Android COLD/WARM/HOT, iOS launch/resume/cache conditions.
- [ ] Định nghĩa t0/tend/clock domain và đơn vị cho từng metric.
- [ ] Chọn physical device/profile đại diện, OS/build/thermal/power policy.
- [ ] Giữ release-like binary/compilation/Baseline Profile state, ghi build SHA/hash.
- [ ] Fixture account synthetic, local DB count/schema và network response cố định.
- [ ] Có kế hoạch warmup/iterations/outlier/censoring trước khi nhìn số.
- [ ] Phân đoạn first install, migration và everyday launch thay vì trộn.

### 39.2. Android

- [ ] Macrobenchmark module riêng, đúng target package/variant.
- [ ] StartupTimingMetric và StartupMode được cấu hình, iterations đủ theo mục tiêu.
- [ ] CompilationMode và Baseline Profile không đổi giữa baseline/candidate.
- [ ] TTID được đo từ first frame theo system definition.
- [ ] reportFullyDrawn/ReportDrawnWhen không phát khi chỉ có shell.
- [ ] Missing TTFD được ghi MISSING, không thay TTID.
- [ ] Perfetto traces có thể giải thích CPU, IO, Binder, lock và UI first draw.
- [ ] Có UI tap→editor task proof sau readiness marker.
- [ ] Android vitals production được phân loại theo build/device/OS.

### 39.3. iOS

- [ ] XCTApplicationLaunchMetric/XCUITest dùng đúng scheme và release-like config.
- [ ] Process launch không bị gọi nhầm cold cache nếu chỉ terminate app.
- [ ] Resume xác minh process/scene còn sống; nếu OS kill thì reclassify.
- [ ] App Launch Instruments có symbolication, thread states và profiler trace khi chậm.
- [ ] os_signpost không bao async task chỉ ở thời điểm enqueue.
- [ ] Clock monotonic/test harness duration được đặt tên khác Apple launch metric.
- [ ] MetricKit API và OS version ghi rõ (legacy/new) trước khi cộng histograms.
- [ ] XCUITest xác minh marker ready và tap→editor usable.
- [ ] Prewarm/caches/force quit có scenario và metadata riêng.

### 39.4. Thống kê và kết luận

- [ ] Raw samples đủ, giữ **min/median/p90/p95/max** theo method công khai.
- [ ] p95 với n nhỏ được cảnh báo, không lạm dụng làm SLA production.
- [ ] Timeout/crash/infra blockers có outcome riêng, completion rate được báo.
- [ ] Khi tính interval giữa các pha, dùng **paired samples cùng clock**.
- [ ] A/B giữ cùng device/OS/fixture/metric/readiness contract.
- [ ] Có absolute và relative delta; không bỏ outliers tùy tiện.
- [ ] Có evidence confirm first action và correctness/security/offline behavior.
- [ ] Performance gate được định nghĩa trước, threshold changes qua approval.
- [ ] Không kết luận GO từ synthetic fixture hoặc incomplete artifact links.

### 39.5. Artifact, privacy và lịch sử

- [ ] Mỗi attempt có run ID, timestamp, build/OS/device/start-mode metadata.
- [ ] Trace/screenshot/xcresult/benchmark output gắn đúng run và đúng binary.
- [ ] UI telemetry không chứa raw user ID, token hay note body.
- [ ] Redaction làm trước khi chia sẻ; checksum là của bytes được lưu.
- [ ] Artifact URI thật đã được truy xuất và kiểm integrity.
- [ ] Retention/access control có owner, không giữ trace chứa PII vô hạn.
- [ ] RC-04 có runs mới, **RC-03 raw measurements vẫn bất biến**.
- [ ] Release owner có thể đi từ gate FAIL tới sample, trace và defect cụ thể.

## 40. Tài liệu tham khảo chính thức

Những đường dẫn dưới đây giúp kiểm tra **ngữ nghĩa platform metrics và API** khi triển khai. Kiểm lại version **Android Studio/AndroidX/Jetpack Benchmark, Android API level, Xcode/iOS deployment target và MetricKit**; tài liệu mới có thể đổi naming/deprecation. Bài biên soạn ngày **15/12/2026**, không khẳng định các ví dụ đã được compile hoặc benchmark trên thiết bị.

### 40.1. Android startup và kiểm soát performance

- [Android Developers — App startup time](https://developer.android.com/topic/performance/issues/launch-time): cold/warm/hot, TTID/TTFD, log Displayed/Fully drawn, reportFullyDrawn và các nguyên nhân startup.
- [Android Developers — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): tạo benchmark module, MacrobenchmarkRule, start modes, compilation modes và traces.
- [Android Developers — Capture Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics): StartupTimingMetric, timeToInitialDisplayMs/timeToFullDisplayMs, FrameTimingMetric và trace sections.
- [Android API — StartupTimingMetric](https://developer.android.com/reference/androidx/benchmark/macro/StartupTimingMetric): định nghĩa từng metric và giới hạn ở Android phiên bản cũ.
- [Android Developers — Create Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/create-baselineprofile): thu code paths quan trọng, reportFullyDrawn và kiểm async content.
- [Android Developers — Compose performance tooling](https://developer.android.com/develop/ui/compose/performance/tooling): composition trace, đo render/benchmark đúng phạm vi.
- [Google Play — Android vitals startup time](https://developer.android.com/google/play/vitals/launch-time): excessive TTID thresholds cold/warm/hot trong production.
- [Android Developers — Overview of measuring app performance](https://developer.android.com/topic/performance/measuring-performance): startup và độ trễ tail, jank và môi trường đo.
- [Perfetto documentation](https://perfetto.dev/docs/): system tracing và cách phân tích CPU/scheduler/I/O.

### 40.2. iOS startup, Instruments, XCTest và MetricKit

- [Apple — Reducing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time): activation launch/resume, cold/warm, force quit, profiling bằng App Launch và Time Profiler.
- [Apple — XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric): launch duration metrics và waitUntilResponsive option.
- [Apple — XCTest](https://developer.apple.com/documentation/xctest): performance tests, expectations và result bundles.
- [Apple — XCTClockMetric](https://developer.apple.com/documentation/xctest/xctclockmetric): elapsed time trên monotonic time base trong test harness.
- [Apple — XCUIApplication](https://developer.apple.com/documentation/xcuiautomation/xcuiapplication): launch, terminate và UI automation.
- [Apple — Instruments](https://developer.apple.com/documentation/xcode/instruments): time profiling, thread states, hitches và performance analysis.
- [Apple — OSLog and signposts](https://developer.apple.com/documentation/os): log/signpost instrumentation, performance event intervals.
- [Apple — MetricKit](https://developer.apple.com/documentation/metrickit): launch/resume/optimized time-to-first-draw metrics và diagnostic reports.
- [Apple — MXAppLaunchMetric](https://developer.apple.com/documentation/metrickit/mxapplaunchmetric): legacy launch histograms và deprecation notes về MetricResult/new metric types.

### 40.3. Hiểu tài liệu và dùng công cụ sao cho đúng

**Tài liệu chính thức định nghĩa phép đo**, nhưng app vẫn cần **readiness contract và hành động thực**. Android TTID tự động phản ánh first frame, không tự biết ghi chú local đã usable. Apple launch/resume metrics không biết nút Create có bị overlay chặn. Kết hợp **platform metric, custom action-ready marker và UI oracle** để không dùng một số sai nghĩa.

## 41. Mười lăm câu hỏi tự kiểm

| Câu hỏi | Đáp án cần đạt |
|---|---|
| **1.** Android cold có nhất thiết xóa toàn bộ app data không? | **Không**, process chưa chạy khác fresh install/reset DB. |
| **2.** Android WARM giống iOS warm launch chứ? | **Không**, lifecycle/cache semantics khác. |
| **3.** Android TTID phản ánh mốc nào? | **First frame** theo Android framework. |
| **4.** App không gọi reportFullyDrawn có TTFD hợp lệ không? | **Không**, báo MISSING thay vì 0/TTID. |
| **5.** TTFD nhỏ hơn TTI-app có thể do đâu? | **Marker full drawn phát trước action thực sự usable**. |
| **6.** Một button enabled đã chứng minh READY chưa? | **Chưa**, còn hit/action oracle. |
| **7.** Android Macrobenchmark dùng API gì để chọn cold/warm/hot? | **StartupMode.COLD/WARM/HOT**. |
| **8.** iOS resume có process mới không? | **Không theo định nghĩa**, nếu process đã chết thì là launch. |
| **9.** MetricKit daily histogram có là số của một run UI test không? | **Không**, aggregate reports và có delay. |
| **10.** Android cold TTID median trong fixture? | **710 ms**. |
| **11.** Android cold TTI-app median/p95? | **1315/2200 ms**. |
| **12.** iOS process launch TTI-app median/p95? | **935/1490 ms**. |
| **13.** A-C-TTI-FIX cải thiện median bao nhiêu? | **255 ms ≈19,39%**. |
| **14.** Một TIMEOUT có được gán latency 0 ms không? | **Không**, ghi censored + success rate. |
| **15.** Android fix PASS có xóa iOS G-06 FAIL không? | **Không**, platform/cohort và release gate riêng. |

### 41.1. Bài cuối: thiết kế một startup benchmark có thể kiểm toán

Chọn một màn trong ứng dụng thật: **danh sách đơn, ví điện tử, sổ tay offline hoặc bản đồ**. Viết rõ:

1. **User journey** từ icon/deeplink tới thao tác chính.
2. **Start modes** cần thử và process/cache state setup.
3. **FF/PC/READY** với những điều kiện không được lược bỏ.
4. **Platform metric + custom metric + UI interaction oracle**.
5. **Device/OS, binary/compiler, DB/network fixture** và số lần lặp.
6. **Ngưỡng release và cách xử lý crash/timeout/infra**.
7. **Bằng chứng trace và code fix hypothesis** sẽ được kiểm sau sửa.

Nếu người học chưa có Android device hay Mac/Xcode, có thể nộp **test plan, công thức và code skeleton**; không bịa result screenshots hoặc nói đã run. Một phép đo tốt phải có **giới hạn và nguồn dữ liệu rõ**.

### 41.2. Khi một metric cải thiện nhưng user vẫn phàn nàn

Hãy tìm **sai mốc đo, false readiness, app process mode khác, device cohorts chậm hoặc input latency sau marker** trước khi kết luận user cảm nhận sai. Bổ sung **task-completion latency, action failure rate và survey/support evidence** nếu cần; sự tin cậy của số liệu phụ thuộc việc chúng phản ánh nhiệm vụ thật.

## 42. Kết luận

**Đo startup không phải cuộc đua để có first frame sớm nhất; điều quan trọng là người dùng có thể thực hiện tác vụ chính nhanh, đúng và an toàn.** Android cung cấp **cold/warm/hot StartupMode**, **TTID**, **TTFD/reportFullyDrawn** và Macrobenchmark/Perfetto; iOS có **launch/resume, caches/prewarming**, **XCTApplicationLaunchMetric**, Instruments và MetricKit. Hai nền tảng cần **protocol riêng theo lifecycle**, dù có thể dùng **một hợp đồng trải nghiệm chung** như READY-FieldNotes-v1.

Fixture của bài minh họa: Android cold TTID **median710 ms**, reported TTFD **1160 ms** và task-ready **1315 ms**, trong khi iOS process launch first-frame **610 ms** và task-ready **935 ms**. Các số này **không phải benchmark Android-vs-iOS trên phần cứng tương đương**. Đặc biệt, **median/p95 TTI-app** có thể khác TTID/TTFD, và một marker sớm không chứng minh nút Tạo đã usable. Android candidate giả lập giảm cold TTI-app median **255 ms (≈19,39%)**, nhưng vẫn phải xác minh action behavior, start-mode fidelity và tail percentile theo đúng release policy.

Khi gặp regression, quy trình bền vững là **định nghĩa readiness → tái hiện đúng state → thu raw samples/trace → xác định critical path → sửa một nguyên nhân → kiểm task và resource side effects → đo lại trên build mới → lưu lịch sử evidence**. Chỉ khi mọi gate liên quan **performance, data integrity, security, offline behavior và khả năng tương tác** đều có chứng cứ hợp lệ, nhóm mới có cơ sở đề xuất phát hành.
