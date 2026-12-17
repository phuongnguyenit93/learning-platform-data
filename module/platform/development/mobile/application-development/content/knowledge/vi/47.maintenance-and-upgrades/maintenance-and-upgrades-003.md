# Kiểm thử ứng dụng trên phiên bản hệ điều hành mới trước khi mở rộng hỗ trợ

> **Chương:** Bảo trì và nâng cấp  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng.  
> **Mục tiêu:** Biến một tuyên bố “đã hỗ trợ phiên bản Android/iOS mới” thành **quyết định phát hành có bằng chứng**, kiểm tra trên đúng hệ điều hành/thiết bị, phân biệt thay đổi hành vi của OS và thay đổi bộ SDK, xác định rủi ro còn lại, phát hành có giám sát và có đường giảm thiểu nếu phát sinh lỗi.  
> **Phạm vi bằng chứng:** Những lệnh, ví dụ mã, fixtures và ma trận bên dưới là tài liệu học tập, **chưa chạy trên thiết bị thật, simulator, CI hoặc kho phát hành** trong bước viết. Kết quả kỳ vọng không phải kết quả kiểm thử thực tế.

**Tình huống dẫn nhập.** FieldNotes là ứng dụng nội bộ dùng để ghi biên bản hiện trường, chụp ảnh, lưu nháp offline và đồng bộ khi có mạng. Phiên bản hiện tại chạy ổn trên các bản Android/iOS mà nhóm đã xác nhận. Một phiên bản OS mới được phát hành: trên máy kiểm thử, mở app và xem danh sách biên bản có vẻ bình thường. Nhóm định ghi “hỗ trợ OS mới” trên cửa hàng. Nhưng có thể **quyền truy cập ảnh đã đổi cách hiển thị**, **background upload bị trì hoãn**, **một luồng deep link không khôi phục đúng tài khoản**, **màn hình chạm bị che bởi thanh điều hướng**, hoặc **Keychain/Keystore/backup thay đổi theo trạng thái thiết bị**. Lỗi khó tái hiện xuất hiện sau nhiều giờ dùng, khi app nền bị hệ thống kết thúc, hoặc ngay sau khi nâng cấp OS giữa phiên.

Vì vậy “app khởi động được” chỉ là **một phép thử smoke**. Quyết định mở rộng hỗ trợ cần test cả hành trình người dùng, dữ liệu đã lưu, quyền hệ thống, mạng và nền, các thiết bị/OS thực sự định hỗ trợ, các plugin native và hợp đồng backend. Cần chứng minh các thay đổi không phá trải nghiệm trước khi mở rộng tối thiểu OS hỗ trợ hoặc tuyên bố tương thích rộng. Bài này hướng dẫn **lập ma trận, đo, điều tra, khoanh vùng, phát hành và giám sát** với ví dụ Android/Kotlin, iOS/Swift và các ứng dụng đa nền tảng.

## 1. “Hỗ trợ OS mới” là một cam kết có nhiều chiều

### 1.1. Phân biệt ba câu hỏi thường bị gộp

1. **Bản app đang phát hành có chạy trên OS mới không?** Đây là backward binary compatibility/runtime behavior test. Cần cài **bản production hiện hữu** lên OS mới, kể cả dữ liệu nâng cấp từ thiết bị cũ.
2. **App build bằng SDK mới và target behavior mới có chạy đúng không?** Đây là source/toolchain compatibility và behavioral migration test; Android `targetSdk` và một số thay đổi liên quan SDK iOS có thể làm hành vi khác bản cũ.
3. **Có nên mở rộng tuyên bố hỗ trợ hoặc tăng yêu cầu OS tối thiểu không?** Đây là **quyết định sản phẩm/phát hành**, phụ thuộc thiết bị mục tiêu, số người dùng, mức độ rủi ro, các tính năng yêu cầu SDK mới, bằng chứng QA và rollback plan.

Một test PASS cho câu (1) **không tự** chứng minh (2) hoặc (3).

### 1.2. Thuật ngữ Android

| Thuộc tính | Ý nghĩa thực tế | Không nên suy diễn |
| --- | --- | --- |
| `minSdk` | API level Android thấp nhất mà gói cài công bố hỗ trợ. | Tăng `minSdk` không làm OS mới hoạt động tốt hơn một cách tự động. |
| `targetSdk` | API level mục tiêu dùng để OS áp các hành vi tương thích/tính năng theo target. | Chỉ tăng số target không chứng minh permission/lifecycle/storage đã kiểm. |
| `compileSdk` | SDK dùng biên dịch để truy cập symbols mới. | Compile PASS không chứng minh thiết bị cũ tránh gọi API chưa tồn tại. |
| Gradle/AGP/Kotlin/Compose | Toolchain và dependencies. | Nâng plugin/toolchain không đồng nghĩa đã thử trên OS mới. |
| OS/API trên thiết bị | Runtime platform thực. | Emulator cùng API chưa bao phủ phần cứng/OEM. |

**Ví dụ:** app có thể nâng `compileSdk` để biên dịch với API mới nhưng giữ `targetSdk` cũ trong giai đoạn đầu; vẫn phải kiểm hệ điều hành mới có thay đổi áp **cho mọi app** hay chỉ cho app nhắm target mới. Cửa hàng có quy định target level theo thời kỳ: kiểm tài liệu hiện hành, không mặc định một con số vĩnh viễn.

### 1.3. Thuật ngữ iOS

| Thuộc tính | Ý nghĩa thực tế | Rủi ro cần test |
| --- | --- | --- |
| iOS Deployment Target | Phiên bản OS tối thiểu có thể chạy bản build. | Tăng target có thể loại thiết bị cũ khỏi cập nhật. |
| Base SDK / Xcode | SDK/platform toolchain dùng build, ký, phân phối. | Linked-on-or-after behavior và API/SDK requirements có thể đổi. |
| `@available` / runtime checks | Chặn việc dùng API mới trên runtime cũ. | Một dòng code compile được chưa chắc an toàn khi OS cũ chạy. |
| Scene/SwiftUI/UIKit lifecycle | Cách app nhận foreground/background/scene events. | Nhiều scene/window, restoration và callbacks không đồng nhất. |
| Entitlements/Info.plist/privacy manifest | Các khai báo, quyền và policy hệ thống. | OS/Store có thể đổi enforcement theo build/SDK/feature. |

**Không đồng nhất** “iOS mới xuất hiện trong Xcode” với “ứng dụng buộc phải nâng deployment target”; hai quyết định này tách biệt.

### 1.4. Phân biệt preview, beta và stable

- **Developer preview/beta:** có ích để tìm sớm tương thích; platform behavior, SDK và bug của OS vẫn có thể đổi.
- **Release candidate:** gần bản chính thức hơn, vẫn phải đối chiếu final release nếu có thay đổi.
- **General availability/stable:** là mức chuẩn để tuyên bố hỗ trợ rộng, nhưng còn khác biệt OEM/device, staged OS rollout và patch releases.
- **Security/point release:** cũng có thể ảnh hưởng web networking, push, TLS, storage hoặc UI; không mặc định “chỉ bản major mới cần test”.

Viết rõ build OS thực trong report: “Android API X, build fingerprint…” hoặc “iOS major.minor, device build…”, không chỉ ghi “latest”.

### 1.5. Tương thích không phải một thuộc tính nhị phân

Mức hỗ trợ có thể phân tầng:

| Mức | Diễn giải | Điều kiện tối thiểu |
| --- | --- | --- |
| Not evaluated | Chưa có bằng chứng. | Không tự gọi compatible. |
| Basic launch works | Chỉ smoke được một luồng. | Không cam kết production-ready. |
| Tested with known issues | Luồng chính đạt, có lỗi có thể né/giới hạn. | Cung cấp ma trận và rủi ro rõ. |
| Supported | Các luồng trọng yếu trên cohort định nghĩa đạt gates. | Có regression, telemetry, runbook. |
| Blocked / unsupported | Lỗi nghiêm trọng hoặc policy không cho chạy. | Thông điệp, cách khôi phục dữ liệu và cập nhật phù hợp. |

Nếu một OS beta chạy được trên máy mạnh nhưng app mất nháp sau process death, đó không phải “supported” dù mở màn hình chính thành công.

### 1.6. Vùng tin cậy của quyền và dữ liệu

OS update có thể ảnh hưởng UI quyền và lifecycle. Server phải vẫn kiểm quyền: một thay đổi photo picker không tự cấp quyền đọc dữ liệu server; một deep link đi đúng route không được bỏ auth. **Độ tương thích chỉ đạt khi bảo toàn chức năng và các bảo đảm an toàn** (không mất dữ liệu, không gửi trùng, không lộ tài khoản khác).

### 1.7. Mục tiêu học tập

Sau bài, người học có thể:

1. Lập bảng thay đổi **OS runtime vs target SDK vs build tool vs deployment target**.
2. Chọn tập thiết bị đại diện theo rủi ro thay vì thử chỉ một emulator.
3. Viết phép thử **install/upgrade/restore, permissions, lifecycle, offline, background, push, deep link và UI**.
4. Đo startup, jank, memory, energy và network, tách lỗi OS khỏi lỗi backend/plugin.
5. Thiết kế automated compatibility suites và cách thu thập evidence.
6. Ra quyết định go/no-go, staged rollout và response plan khi OS mới gây regression.
7. Phân biệt “kết quả expected” với **đã chạy thật**; không phóng đại phạm vi hỗ trợ.

## 2. Phân loại thay đổi platform và dựng impact map

### 2.1. Không đọc release notes theo kiểu “đã xem rồi”

Một OS release có nhiều lớp thay đổi: behavioral changes áp dụng cho mọi app, thay đổi áp cho app target mới, API deprecation/removal, permission semantics, background limits, UI/window insets, privacy declarations, networking/TLS, accessibility và security patches. Tạo **impact register**, mỗi mục phải có:

~~~text
Change ID:
Platform + exact OS build:
Applies to: all apps / target SDK threshold / certain device:
Affected app feature:
Required manifest/Info.plist/entitlement/config change:
Risk (user impact × probability × detectability):
Test owner + test case IDs:
Expected behavior:
Observed behavior:
Fix/mitigation + link to evidence:
Status: OPEN / VERIFIED / NOT APPLICABLE / BLOCKED
~~~

“Không áp dụng” phải có lý do, chẳng hạn app không dùng exact API; không để trống rồi xem như PASS.

### 2.2. Ma trận tác động nhanh

| Nhóm thay đổi | Android cần rà soát | iOS cần rà soát | Hành trình có nguy cơ |
| --- | --- | --- | --- |
| Quyền | Runtime permissions, one-time/approximate/selected media, notification. | Limited Photos, location accuracy, privacy authorization. | Chụp/chọn ảnh, vị trí, thông báo. |
| Background | WorkManager/JobScheduler, foreground services, Doze/alarms. | BGTaskScheduler, background URLSession, notifications. | Đồng bộ nháp/ảnh khi app nền. |
| Lifecycle | Activity/process/task/Back/edge-to-edge. | App/scene, state restoration, multitasking. | Mở link, quay lại, tiếp tục chỉnh sửa. |
| Storage | Scoped/URI/document access, backup, database. | Files/Keychain/data protection, backup. | Mở ảnh, offline cache, restore. |
| Network/security | TLS/provider trust, WebView behavior, HTTP client. | ATS, trust policies, WKWebView/URLSession. | Login, upload, deep links. |
| UI | Insets, density, foldables, font sizes. | Safe area, Dynamic Type, iPad windows, orientation. | Form, thanh nút, bàn phím. |
| Notifications | Runtime permission/channel/intent. | Authorization/Focus/category/actions. | Mở biên bản từ push. |
| Camera/sensors | CameraX/Camera2, OEM devices. | AVFoundation, hardware privacy. | Ghi ảnh có metadata đúng. |

Không giả mọi mục đều đổi trên mọi phiên bản OS. Bảng là **bộ câu hỏi kiểm rủi ro**, thay đổi cụ thể phải được xác minh bằng tài liệu platform/version thực.

### 2.3. Risk scoring đủ thực dụng

Một phương án cho **ưu tiên test**, không phải phép tính bảo mật tuyệt đối:

~~~text
Impact I: 1 (cosmetic) .. 5 (data loss/privacy/security)
Likelihood L: 1 (rare) .. 5 (common/cohort-wide)
Detectability D: 1 (easy to detect pre-release) .. 5 (hard to catch)
Priority Score = I × L × D, range 1..125
~~~

Ví dụ mất dữ liệu nháp sau OS update: I=5, L=3, D=4 → 60. Một icon lệch 2 px: I=1, L=4, D=1 → 4. Điểm chỉ giúp **ưu tiên**, không cho phép lờ đi blocker bảo mật chỉ vì likelihood 1.

### 2.4. Một số thay đổi cần test theo trạng thái hệ thống

Thay permission dialog/selector có thể chỉ lộ khi user **chưa từng cấp quyền**; background restriction chỉ lộ sau nhiều phút; OS restore chỉ lộ trên thiết bị có lịch sử cài đặt; Wi-Fi và cellular có thể khác. Vì vậy xây state matrix, không chỉ chọn version string làm test dimension.

### 2.5. Nguồn dữ liệu cần đọc khi dự án thực triển khai

Dùng official Android behavior changes theo từng release/target API, iOS release notes/SDK docs, app store submission requirements và release notes của dependencies. Trong nhiệm vụ viết STEP 4 này **không đọc tài liệu ngoài ba file được giao**, do đó các ví dụ version-specific được nêu có điều kiện và **không tuyên bố giá trị target/current mới nhất**.

### 2.6. Tác động cross-platform

Với Flutter/React Native/KMP, có thêm lớp plugin/engine/native module, toolchain compatibility và permission wrappers. **Một package upgrade không bảo đảm wrapper đã xử lý hành vi OS mới**. Cần phát hiện adapter nào gọi API native có thay đổi, và test trên cả Android/iOS thật.

## 3. Thiết kế ma trận thử nghiệm đủ đại diện

### 3.1. Trục cơ bản của ma trận

~~~text
Platform: Android / iOS
OS: current verified / new stable / preview-beta (discovery)
Device: low-end / common / high-end, form factors where relevant
Installation: fresh install / upgrade app / upgrade OS / restore
Account: signed out / A / B / expired session
Permission: never asked / allowed / limited / denied / revoked
Network: online / slow / flaky / offline / switches interface
Lifecycle: foreground / background / OS process termination / relaunch
Data: empty / few / large / draft pending / migration needed
Locale/UI: large text / screen reader / dark mode / multiwindow
~~~

Tích Descartes mọi trục là quá lớn. Cần **risk-based pairwise** cho phần phổ thông và **end-to-end scenarios bắt buộc** cho dữ liệu/quyền/đồng bộ.

### 3.2. Bộ thiết bị tối thiểu theo vai trò

| Nhóm | Vì sao chọn | Không được suy |
| --- | --- | --- |
| Android low-end thật | CPU/RAM/I/O/thermal yếu, OEM battery policy. | Emulator throttling là bằng chứng thay thế. |
| Android phổ biến | Hành vi app thông thường, OEM-specific UI. | Một OEM đại diện mọi OEM. |
| Android new OS emulator | Dễ điều khiển permission/target API và chạy automation. | Có đủ camera/sensors/energy thật. |
| iPhone cũ còn được hỗ trợ | RAM, graphics và OS upgrade impact. | iOS Simulator cho performance tương đương. |
| iPhone/iPad hiện đại | New OS features, multitasking, form factor. | iPhone đầy đủ tức iPad cũng đúng. |
| iOS Simulator | Logic/layout/permissions giả lập và CI. | Thay push/APNs, camera thật, low-power background. |

Chọn model cụ thể theo telemetry và thị trường thực, ghi **device model, OS build, memory/storage state, refresh rate và app build**. Không khẳng định “máy yếu” chỉ từ giá mua.

### 3.3. Phiên bản trước và mới phải được đối chiếu

Test cùng **bản ứng dụng A0** trên OS hiện tại và OS mới giúp phân tách regression do OS. Test cùng **OS mới** với app A0 và bản ứng dụng A1 (sửa compatibility) giúp đánh giá fix. Khi tăng target/SDK, thêm biến thể A2 nếu cần, đừng gộp:

~~~text
T1: App A0 + OS-OLD     (known baseline)
T2: App A0 + OS-NEW     (new OS compatibility)
T3: App A1 + OS-NEW     (fix validation)
T4: App A1 + OS-OLD     (backward regression)
T5: App A2 new target + OS-NEW (target behavior)
T6: App A2 new target + OS-OLD (old OS runtime guards)
~~~

Đừng tuyên bố A1 sửa được nếu T3 nhanh hơn T2 nhưng A1 cũng bỏ một hành động nghiệp vụ trọng yếu.

### 3.4. Kiểm upgrade path thực

Fresh install trên OS-NEW khác với:

~~~text
OS-OLD + App A0 with account A and durable draft
  -> OS upgrade to OS-NEW
  -> same App A0 launches with old data/permission states
  -> later App upgrade to A1
  -> schema migration, session restoration, sync reconciliation
~~~

Kiểm cả **App upgrade trước OS upgrade** nếu người dùng có thể gặp đường đi đó. Các bước upgrade OS thật chỉ trên thiết bị thử có thể reset và được phép, không thao tác phá dữ liệu người dùng.

### 3.5. Pairwise không đủ cho giao dịch nhiều bước

Một bộ pairwise có thể bao phủ “OS mới + offline”, “logout + pending upload” nhưng không bao phủ **OS mới + A logout + B login + callback A muộn + reconnect**. Những chuỗi có nguy cơ rò data/race condition phải là test scenario cụ thể, có expected state và server-side assertions.

### 3.6. Ưu tiên theo tần suất và mức độ nguy hại

Luồng bắt buộc tối thiểu cho FieldNotes: login/restore session, mở report, edit/autosave, ảnh (camera/picker), upload/pending sync, push/deep link, logout/account switch, process death và error recovery. Những feature thưa người dùng vẫn có thể là P0 nếu rủi ro mất dữ liệu hoặc bảo mật.

### 3.7. N/A có nghĩa rõ

Nếu app không dùng HealthKit hoặc không hỗ trợ iPad, có thể ghi N/A với lý do. Không đánh N/A cho upload background khi chính app cam kết upload background. Test chưa chạy là **NOT RUN**, không dùng NOT APPLICABLE hoặc PASS cho qua release gate.

## 4. Chuẩn bị phòng thử nghiệm và kiểm soát điều kiện

### 4.1. Ghi bằng chứng thiết bị/OS thay vì tên mơ hồ

Hồ sơ test:

~~~yaml
caseId: COMPAT-START-001
platform: Android
osChannel: stable
osApiLevel: "<actual API level>"
osBuildId: "<record actual>"
deviceModel: "<record actual>"
appVersionCode: "<actual>"
buildType: release-like-profileable
installPath: os-upgraded-from-old
accountFixture: account-A
dataFixture: draft-D17-pending
networkProfile: flaky-configured-and-verified
localeAndFontScale: vi-VN-large
expected: draft survives and pending upload remains exactly once
actual: NOT_RUN
~~~

Đây là schema **mẫu**, không phải báo cáo một thiết bị đã chạy. Với iOS, thay `osApiLevel` bằng `osVersion`/build, ghi Xcode và code signing khi phù hợp.

### 4.2. Tách thiết bị beta khỏi máy làm việc thật

OS preview có thể không ổn định, thay dữ liệu hoặc buộc thiết bị phải khôi phục. Chỉ cài trên test devices, có backup và tài khoản giả; không dùng dữ liệu quan trọng chưa đồng bộ hoặc thiết bị sản xuất của kỹ thuật viên. Nếu test OS downgrade, **không mặc định nó được hỗ trợ hoặc bảo toàn dữ liệu**; reset thiết bị thử và dùng seed fixture.

### 4.3. Reset những thứ ảnh hưởng kết quả

Trước test, ghi:

- Permission grant/deny/limited/one-time state.
- Battery Saver/Low Power Mode và background settings.
- Network Wi-Fi/mobile, proxy/VPN, captive portal và profile loss/latency.
- Local DB version, backup/restore source, pending outbox và app install history.
- Device thermal state, storage free space, font scale, accessibility settings.
- Push token/notification authorization, local notification schedule.
- Auth state, cached tokens/keys, tenant/workspace.

Nếu test yêu cầu “permission never requested” nhưng app đã cấp từ lần trước, **phải reset trạng thái thử nghiệm hoặc dùng device/user profile mới**, không ghi kết quả như test fresh.

### 4.4. Test accounts và backend độc lập

Không chạy smoke dùng user data thật. Cấu hình backend staging với accounts A/B, permissions, reports giả, event/operation ID và server request ledger; một staging quá khác production có thể bỏ lỡ policy, nên có **contract parity checks** mà không truy cập dữ liệu người dùng. Dùng feature flags riêng environment, không lẫn secrets/tokens.

### 4.5. Thiết bị thật và simulator phục vụ mục đích khác

Emulator/simulator phù hợp test lifecycle cơ bản, insets và API guards; nhưng **camera, cellular modem, hardware-backed keys, OEM battery policy, memory pressure và notification delivery** cần target devices/test harness tương ứng. Không dùng một screenshot simulator làm bằng chứng battery/energy hoặc biometrics/attestation trên thiết bị.

### 4.6. Có điều kiện loại kết quả

Test trở nên invalid khi:

- Không chứng minh network shaper ảnh hưởng app.
- App/build/OS bị cập nhật giữa hai biến thể.
- Thiết bị nóng/thiếu storage khác baseline mà không ghi.
- Device data chưa reset, report R-101 đã tồn tại từ case trước.
- Test user A vô tình dùng token B hoặc backend fixture khác.
- Crash xảy ra do lỗi simulator/test runner nhưng bị gán cho app.

Khi nghi contaminated, ghi **INVALID / NOT RUN** và tái thiết lập điều kiện; không sửa kết quả để đạt gate.

### 4.7. Evidence bảo vệ riêng tư

Log nên chứa test ID, app version, OS build, request ID, synthetic report ID và trạng thái, **không** chứa raw tokens, tọa độ thực, ảnh nhạy cảm, tên thiết bị của người dùng hoặc full signed URLs. Nếu thu crash dump/heap, kiểm lưu trữ và retention; artifact có thể chứa dữ liệu ứng dụng.

## 5. Baseline, tiêu chí vào cuộc và mức độ ưu tiên

### 5.1. Baseline phải là một bản có chứng cứ

Chọn **A0 trên OS-OLD** đã phát hành và xác nhận hoạt động. Lưu baseline của:

~~~text
Cold launch: first usable report list
Tap report -> report content visible
Edit -> durable local save
Camera/picker -> media URI/asset usable
Upload intent -> background transition -> verified server ACK
Push/deep link -> authenticated destination
Account A -> B -> no cross-account data
Database migration/restore -> data count and version checks
Crash-free sessions / ANRs / hangs / battery if measured
~~~

Baseline có thể chứa lỗi đã biết; ghi rõ để không kết luận OS mới “gây lỗi” chỉ vì lỗi cũ còn tồn tại.

### 5.2. SLO và gate theo hành trình, không một điểm benchmark

Các SLO phải được nhóm tự chọn theo sản phẩm và cohort, chẳng hạn:

| Loại | Ví dụ mục tiêu *giả định* | Gate |
| --- | --- | --- |
| Integrity | Không mất/nhân nháp và outbox | **Không chấp nhận lỗi** |
| Authorization | Không rò dữ liệu giữa A/B | **Không chấp nhận lỗi** |
| Launch | P95 time-to-meaningful-content không suy giảm quá ngân sách đã chọn | So cùng device/build/fixture. |
| Interaction | Không tăng jank có ý nghĩa ở tác vụ chính | Phân tích frame deadlines. |
| Stability | Crash/ANR/hang rate không vượt threshold theo cohort | Cần đủ mẫu và telemetry. |
| Offline | Save local và reopen offline vẫn hoạt động | Test process death/OS upgrade. |
| Background | Job eventual semantics đúng theo OS contract | Không yêu cầu chạy đúng một phút nếu OS không bảo đảm. |
| Accessibility | Nội dung và hành động thiết yếu vẫn truy cập | Test TalkBack/VoiceOver + large text. |

Một con số như “P95 dưới 2 giây” chỉ là **ví dụ**, không phải chuẩn chung do Android/Apple ban hành.

### 5.3. Severity cho triage

| Mức | Ví dụ | Phản ứng |
| --- | --- | --- |
| P0 blocker | Mất D-17; báo sync thành công sai; rò R-101 sang B; crash liên tục khi mở. | Dừng claim/mở rộng hỗ trợ. |
| P1 high | Login fail thường xuyên; image capture không hoạt động trên thiết bị chính; sync nền kẹt dài. | Fix/mitigate trước rollout rộng, review risk. |
| P2 medium | Một loại navigation bị lệch layout; upload chậm hơn có số đo. | Đánh giá cohort, workaround, rollout có giới hạn. |
| P3 cosmetic | Icon/animation nhỏ lệch, không cản tương tác. | Theo backlog và chính sách release. |

Severity không được tự động lấy từ số bug reports: một lỗi quyền hiếm cũng có thể là P0.

### 5.4. Entry checklist cho test OS mới

- Có app A0/A1 build IDs và baseline evidence.
- Có test devices/OS build thật, không chỉ tên “latest”.
- Đã đọc release notes và đánh dấu hành vi target-specific.
- Có dữ liệu/điểm quan sát cho upload/local-save/auth.
- Có API staging/IdP test, reset fixtures.
- Có test runner, người chịu trách nhiệm và kênh báo lỗi.
- Có định nghĩa gate và rollback/escalation trước khi chạy.

### 5.5. Triangulate khi mới gặp lỗi

Nếu cùng app A0 fail trên OS-NEW, có thể do OS, API backend thay đổi trùng thời điểm, provider SDK hoặc device-specific firmware. Chạy **control OS-OLD** với cùng backend, kiểm request correlation ID, trace system logs và dependency versions. Không mặc định “Apple/Google gây lỗi” từ một lần tái hiện.

## 6. Android: target SDK, API guards và thay đổi hành vi

### 6.1. Thứ tự thực hành nâng SDK

Một quy trình giảm nhiễu:

1. Giữ bản A0 đã phát hành, chạy trên runtime OS-NEW để xác định compatibility trước.
2. Nâng **toolchain/compileSdk** nếu cần (theo ràng buộc AGP/Kotlin/Compose/dependencies), test compile và runtime trên OS-OLD/NEW.
3. Nâng **targetSdk** khi sẵn sàng xử lý behavior changes, ghi những thay đổi chỉ áp dụng khi target tăng.
4. Chạy full regression trên OS mới lẫn OS cũ còn hỗ trợ.
5. Chỉ tăng `minSdk` nếu product decision thực sự bỏ các máy cũ, có communication và data-upgrade plan.

Không thay cùng lúc camera SDK, database schema, navigation framework và targetSdk nếu muốn khoanh vùng regression rõ.

### 6.2. Kotlin runtime guard dùng `SDK_INT`

~~~kotlin
import android.os.Build

fun canUseNewApi(): Boolean {
    return Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
}
~~~

Ví dụ `TIRAMISU` là API 33 trong Android, dùng để minh họa guard một tính năng. Trong production **không dùng một guard chung cho mọi API**: xem mức `@RequiresApi` thật của method/feature, target behavior và permissions. Việc chỉ so `SDK_INT` không thay kiểm feature availability hoặc OEM support.

### 6.3. `compileSdk` không chứng minh `minSdk` chạy được

Khi mã tham chiếu lớp/method chỉ tồn tại trên OS mới, cần guard nhánh thực thi hoặc thư viện AndroidX compat phù hợp; với lớp có thể được load/verified trên OS cũ, thiết kế tách class/path đúng. Test ít nhất một runtime ở **minimum supported API** và một trên OS-NEW; unit tests JVM không thay Android runtime compatibility.

### 6.4. Android behavior changes có nhóm target-specific

Nhiều thay đổi hành vi của Android phân theo **all apps** và **apps targeting API level**; ví dụ các quy tắc liên quan background restrictions, notification permission, edge-to-edge, foreground service hoặc pending intents xuất hiện theo release/target cụ thể. Tránh ghi “Android mới bắt buộc X với mọi ứng dụng” nếu thay đổi chỉ áp một target threshold hoặc API level.

### 6.5. Ví dụ kiểm runtime notification permission

~~~kotlin
import android.Manifest
import android.os.Build
import androidx.core.content.ContextCompat
import android.content.pm.PackageManager

fun hasNotificationPermission(context: android.content.Context): Boolean {
    return if (Build.VERSION.SDK_INT >= 33) {
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED
    } else {
        true // no POST_NOTIFICATIONS runtime check on earlier OS
    }
}
~~~

Mã **minh họa chưa build**. Việc phải request, timing và OS-specific behavior theo **target SDK/channel/notification exemption**. Trả true trên OS cũ **không chứng minh** user chưa tắt notifications ở app settings; cần xem `NotificationManagerCompat.areNotificationsEnabled()` và channel/user settings nếu sản phẩm phải biết khả năng hiển thị. Không spam prompt ngay khi mở app.

### 6.6. Manifest và target migration phải test như một phần của build

~~~xml
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Ví dụ cho Android 13+ khi app dùng thông báo; manifest thật cần cân nhắc use case, target và Play policy. Đừng thêm mọi permissions “phòng hờ” khi nâng target. **Privacy review** là gate, không chỉ compile thành công.

### 6.7. Kiểm app bundle và splits

Với AAB, phân phối qua Play có thể tạo splits theo architecture/language/density. Test bản cài tương đương **distributable artifact**, không chỉ `debug.apk` universal; các dynamic features, native libraries và resources có thể khác. Một x86 emulator PASS không chứng minh arm64 native plugin chạy tốt trên thiết bị thật.

### 6.8. Android Studio/AGP migration warnings

Deprecation warnings, desugaring, Java/Kotlin language versions và dependency resolution cần được giải quyết theo supported toolchain, không tắt warnings toàn bộ để làm CI xanh. Test crash on startup trên OS cũ khi thêm API class mới, kể cả khi static lint pass.

### 6.9. Đổi target không đồng nghĩa đổi điều kiện người dùng đã cấp quyền

OS permission state có thể được migrate, reset hoặc yêu cầu request lại theo feature/release và target. Test cả fresh install lẫn upgrade with pre-granted/denied state; không xoá app rồi cài lại cho mọi ca, vì làm mất kịch bản **permission/backup history**.

### 6.10. Log thay đổi có nguồn chứng minh

Trong change register, ghi:

~~~text
Android target migration:
OLD targetSdk: [actual]
NEW targetSdk: [actual]
runtime OS/build: [actual]
Behavior-change reference: [official release note entry]
Affected path: [feature and test IDs]
Mitigation: [change]
Evidence: [sanitized run]
~~~

Thông số thuộc dự án thật phải được lấy tại build/release, không điền con số phỏng đoán vào report.

## 7. Android: lifecycle, Back, edge-to-edge và đa cửa sổ

### 7.1. Android OS mới có thể phá giả định vòng đời cũ

Activity có thể bị recreate, được tạo lại từ saved state, nhận new intent, hoặc process bị OS kết thúc khi background. Nếu app chỉ giữ draft trong Activity field, có nguy cơ mất dữ liệu khi OS update làm tần suất recreation tăng. Kiểm:

- Cold launch → list → edit → system Back → reopen.
- Rotate/window resize và font scale thay đổi.
- Home → multitask → resume.
- Process death sau khi local save, offline relaunch.
- Notification tap/deep link trong khi Activity đã tồn tại hoặc chưa tồn tại.
- Multi-window, picture-in-picture nếu app hỗ trợ.

**Activity `onDestroy()` không được đảm bảo gọi trước OS process kill.** Nháp quan trọng phải commit vào storage bền, không dựa `onSaveInstanceState` để lưu toàn bộ dữ liệu nghiệp vụ.

### 7.2. Sơ đồ state cần kiểm

~~~mermaid
stateDiagram-v2
    [*] --> Foreground
    Foreground --> Background: Home / window change
    Background --> Foreground: Resume
    Background --> ProcessGone: OS terminates process
    Foreground --> Recreated: Configuration change
    Recreated --> Foreground: Rebuild UI from saved IDs
    ProcessGone --> Foreground: Relaunch / restore durable data
    Foreground --> [*]: User completes or exits
~~~

State machine là sơ đồ logic. Các callback thực và task/back-stack behavior khác nhau theo API/AndroidX/navigation mode; test actual transitions, không chỉ assert `onResume` được gọi sau mọi đường khởi động.

### 7.3. Back gesture và predictive back

Android có những thay đổi về back navigation/predictive back theo OS/target/AndroidX APIs. Nếu app tự intercept Back, cần kiểm:

- Có quay về đúng màn hình trước, không rời form mất dữ liệu.
- Animation preview không lộ thông tin nhạy cảm khi chuyển tài khoản.
- Khi upload đang chạy, Back không tự huỷ outbox nếu user chỉ đóng UI.
- Gesture từ mép cạnh không bị view full-screen hấp thụ sai.
- Điều hướng nested graph và deep link có hành vi nhất quán.

Dùng `OnBackPressedDispatcher`/Navigation/Compose APIs phù hợp phiên bản; không dựa override `onBackPressed()` cũ rồi giả hoạt động như trước trên mọi OS.

### 7.4. Edge-to-edge, status/navigation bars

Một OS mới hoặc tăng target có thể khiến edge-to-edge layout/insets hoạt động khác. Test trên system gesture và 3-button navigation, màn hình có cutout, bàn phím IME mở:

~~~text
Report editor:
  title field visible under status bar?
  Save Draft button reachable above navigation bar and IME?
  media picker sheet respects cutouts?
  TalkBack focus not trapped behind system bars?
  screenshots after rotation and window resize?
~~~

Thêm padding cứng 24 dp không giải quyết tất cả thiết bị/rotation; dùng `WindowInsets`/Compose edge-to-edge APIs hoặc ViewCompat theo design system. Test **nút Save**, không chỉ ảnh chụp màn hình.

### 7.5. Compose và Views đều phải kiểm restoration

Compose `remember` giữ state qua recomposition nhưng không phải durable persistence; `rememberSaveable` có giới hạn về kiểu/dung lượng/OS saved state. Views + ViewModel cũng không bảo vệ dữ liệu khi process chết nếu chưa commit. Trong FieldNotes:

~~~text
UI route: reportId R-101, not a huge mutable Report object.
UI state: current fields and validation feedback.
Durable database: revisioned draft D-17.
Outbox: upload OP-17 with owner A.
Restore: verify user scope, fetch draft from DB by ID.
~~~

OS upgrade không được biến route restoration thành tải report từ một tài khoản khác.

### 7.6. Notification và deep-link entry points

App đang background, user tap notification rồi OS tạo Activity mới; deep link phải:

1. Parse route có kiểm soát và giới hạn tham số.
2. Xác minh current session/account.
3. Điều hướng tới R-101 theo ID, repository/backend check ACL.
4. Nếu chưa login, lưu pending navigation intent đã sanitise, không giữ bearer tokens trong URI.
5. Khi authenticated user là B, không hiển thị cached R-101 của A.

**Verified App Links** và intent filters cần test trên OS mới vì app association/chooser/default behavior có thể khác theo version/settings.

### 7.7. UI test tự động ở mức semantics

~~~kotlin
// Illustrative Compose UI test fragment, not a full runnable test.
composeTestRule.onNodeWithTag("report_save_button")
    .assertIsDisplayed()
    .assertIsEnabled()
    .performClick()

composeTestRule.onNodeWithText("Đã lưu trên thiết bị")
    .assertExists()
~~~

Minh họa cần test rule, semantics tags, seeded ViewModel/database và imports. Assertion UI “Đã lưu” **chưa đủ**: phải kiểm local transaction thành công và sau process death dữ liệu còn nguyên, tránh false success.

### 7.8. Thay đổi kích thước/foldable

Android OS mới có thể cập nhật window metrics, folding posture hoặc resize behavior. Test trên compact, tablet/split screen, landscape và keyboard:

- Không hardcode kích thước từ physical screen rồi bỏ window bounds.
- Không tạo hai upload jobs khi cùng report hiển thị ở hai pane.
- Không mất vị trí scroll và draft khi fold/unfold.
- Đảm bảo touch target, focus order và insets hợp accessibility.

### 7.9. Không gom lỗi system UI với lỗi render

Nếu screenshot cho thấy nav bar che nút, cần xác định app chưa xử lý insets hay OS behavior/target thay đổi. Ghi window configuration, screenshot/Accessibility tree và comparison T1–T4; không đổi random padding rồi claim fix trên mọi API level.

## 8. Android: quyền truy cập, photo picker, storage và privacy

### 8.1. Permission review là bắt buộc khi nâng OS

Các quyền Android có thể thay đổi tên, nhóm, auto-reset, one-time grants, approximate/precise hoặc partial-media access tùy OS/target. Không tự chuyển từ `DENIED` sang `GRANTED` vì tính năng cần chạy. Với mỗi feature, ghi:

~~~text
Feature: attach photo to R-101
Does it need broad library access? No, if system picker suffices.
Permission decision: use Android Photo Picker when supported.
Fallback: platform-compatible document picker and safe URI handling.
Granted URI lifetime: persist when allowed/needed, else copy to app storage.
Failure states: user cancel, photo unavailable, revoked URI, storage full.
~~~

System photo picker có thể giúp chọn media mà không cần broad permission tương ứng trong nhiều use cases. **Không tuyên bố mọi OS/device có cùng provider, URI lifetime hoặc fallback**, kiểm chính xác theo API và AndroidX contract.

### 8.2. Partial media access là tình huống riêng

Một user có thể cho app chỉ thấy một số ảnh; việc app được cấp một số quyền media không đồng nghĩa toàn bộ gallery readable. Test:

- Fresh install, no permission.
- User selects specific photos.
- Re-enter picker to select thêm hoặc chọn khác.
- Revocation trong Settings rồi app resume.
- Media URI không còn đọc được sau process death.
- Tài liệu ảnh được chuyển sang worker nền sau app restart.

Tối ưu là **sử dụng URI/stream do hệ thống cấp**, không giả luôn có file path trực tiếp.

### 8.3. Activity Result API chọn ảnh

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.material3.Button
import androidx.compose.material3.Text

@Composable
fun AttachImageButton(onChosen: (android.net.Uri) -> Unit) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onChosen(uri)
    }
    Button(onClick = {
        launcher.launch(
            androidx.activity.result.PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Chọn ảnh")
    }
}
~~~

Đây là **skeleton chưa compile/run**; phụ thuộc AndroidX Activity/Compose versions, provider availability, lifecycle và URI access contract. `onChosen` chỉ nhận reference; **phải copy/persist media vào app-owned durable storage nếu background upload cần sau khi grant mất hiệu lực**.

### 8.4. Camera permission khác photo picker

Nếu FieldNotes dùng camera trong app/CameraX/Camera2, cần kiểm permission và camera device states; nếu dùng external capture intent, cơ chế quyền có thể khác. Không thêm `CAMERA` nếu code không thật sự cần, không bỏ permission nếu embedded camera còn dùng. Test canceled capture, camera busy, orientation, external storage/MediaStore và output URI sau relaunch.

### 8.5. Location accuracy và background privacy

Nếu form tự điền tọa độ:

- Chỉ request location sau khi giải thích mục đích và user action.
- Test Denied, ServicesOff, one-time, approximate vs precise, location fix stale.
- Không ép user bật precise nếu tính năng cho phép approximate/manual pin.
- Foreground và background location là use cases khác, có riêng permission/policy.
- Khi OS thay permission sau update, UI phải phát hiện trạng thái thật thay vì dùng cached boolean.

Quyền OS và backend account authorization không thay nhau; khi user B login, dữ liệu location A cũng cần isolation.

### 8.6. Document provider và scoped storage

Không giả app có quyền truy cập raw filesystem path như OS cũ. Dùng URI permission/Storage Access Framework/MediaStore phù hợp và streaming I/O; test:

~~~text
Select document -> copy to local pending upload folder.
User revokes document access -> local copy remains per policy.
OS kills process -> outbox references durable local file.
Storage nearly full -> UI reports save failure, not false success.
User deletes original document -> pending attachment semantics remain clear.
~~~

Đây là flow test; **không kéo toàn bộ file lớn lên main thread**, kiểm content provider errors và limits.

### 8.7. Backup/restore của credential và drafts

Android Auto Backup có thể lưu app data theo policy, nhưng Keystore key material thường không được chuyển sang thiết bị khác. Nếu app restore ciphertext không còn key, yêu cầu login lại và phục hồi nháp theo policy bảo mật. **Đừng giải quyết bằng cách nhúng key giải mã chung trong app**. Kiểm restore bằng test account, xem dữ liệu nào backup/noBackup, data protection và account-bound keys.

### 8.8. Test permission theo trạng thái, không chỉ prompt UI

Một UI test click Allow chỉ chứng minh một nhánh. Test app behavior sau **settings revoke, one-time expiration, process death, delayed callback và chuyển tài khoản**. Khi quyền không còn, show manual/Retry/Settings route có chủ đích và thông báo, không tạo vòng lặp request vô hạn.

### 8.9. Kiểm thông tin quyền/chính sách cửa hàng

Nếu target migration đổi runtime permissions, manifest declarations hoặc OS privacy APIs, đánh giá các khai báo dữ liệu/permissions tại Google Play phù hợp. Chính sách thay đổi theo thời kỳ; kiểm nguồn chính thức phiên bản hiện hành trước submission, không ghi một yêu cầu permission cố định cho mọi năm.

## 9. Android: background execution, notification, alarms và bảo toàn outbox

### 9.1. Background đúng không có nghĩa chạy đúng giây

Android áp những giới hạn theo OS version, target level, trạng thái pin, Doze/App Standby, foreground-service types và đặc thù OEM. WorkManager/JobScheduler thích hợp cho **việc có thể hoãn và cần bền**, không bảo đảm “chắc chắn upload lúc 10:00:05”. Khi OS mới siết scheduling, UI nên hiển thị **LOCAL_SAVED/PENDING_SYNC** chính xác và retry khi điều kiện cho phép.

### 9.2. Bảng mục tiêu về nền

| Tác vụ | Lựa chọn nền tảng thường phù hợp | Cần kiểm |
| --- | --- | --- |
| Đồng bộ nháp khi mạng trở lại | WorkManager với constraints và durable outbox. | Retry, account owner, idempotency, backend ACK. |
| Tác vụ người dùng đang quan sát rõ | API phù hợp foreground/user-initiated work theo OS/target. | Policy, permission, notification và giới hạn runtime. |
| Alarm đúng giờ | AlarmManager/API đúng user-exact need. | Eligibility/permission/battery restrictions. |
| Push mới tới user | FCM + system notifications. | Permission/channel/foreground/denied/OS delivery rules. |
| Chạy timer 5s vô hạn | Thường **không phù hợp** cho background sync. | Wakeups, battery, process kill. |

Không đổi tất cả jobs thành foreground services để lách OS policies; quyền, mục đích và store policy có thể giới hạn use case.

### 9.3. WorkManager skeleton

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueAccountSync(
    context: android.content.Context,
    scopedWorkName: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()
    val request = OneTimeWorkRequestBuilder<SyncPendingReportsWorker>()
        .setConstraints(constraints)
        .build()
    WorkManager.getInstance(context).enqueueUniqueWork(
        scopedWorkName,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

`SyncPendingReportsWorker` là placeholder, missing implementation/imports và code **chưa build/run**. `scopedWorkName` phải do repository/session policy tạo và **không dùng chung cho A/B** nếu outbox độc lập; `CONNECTED` không xác minh backend reachable. `KEEP` có semantics cụ thể khi work pending/running/finished: test requeue sau ACK/retry/cancel, không coi nó là exactly-once server.

### 9.4. Foreground-service type và notification policy

Khi OS/target yêu cầu khai báo foreground-service type, permission hoặc visibility phù hợp, test app có thực hiện đúng purpose (ví dụ media upload hoặc location tracking theo trường hợp), không copy manifest template chung. Nếu app chỉ cần đồng bộ có thể trì hoãn, foreground service có thể không phù hợp; **phân loại use case trước khi thêm permission**.

### 9.5. Doze, battery saver và OS kill

Kịch bản:

~~~text
A edits D-17 and local DB commits successfully.
One OP-17 outbox entry remains PENDING_SYNC.
App backgrounds; device enters battery-saving policy.
OS kills app process; upload may be deferred.
User reopens offline; D-17 and OP-17 are still present.
After network returns, authorized retry uses OP-17.
Server effect occurs once, verified receipt transitions ACKED.
~~~

Test logic bằng fake scheduler để deterministic và test device thật cho timing policy, không đặt assertion “worker starts in 60 seconds” khi OS không cam kết.

### 9.6. Push delivery vs deep-link correctness

Notification có thể không hiển thị vì user denied, channel muted, Focus/DND tương đương hoặc network disconnected. Ghi **provider accepted → device received → system displayed → user tapped → app navigated** là các giai đoạn khác nhau. Không đánh lỗi UI navigation khi notification chưa tới; không đánh push PASS chỉ vì FCM API trả success.

### 9.7. PendingIntent flags và mutability

Các Android target/OS có những yêu cầu về `PendingIntent` mutability, export và intent handling. Test notification tap khi app cold/warm, đúng extras, không lộ token qua intent hoặc mở arbitrary external component. Chỉ dùng mutable intent khi use case bắt buộc và xử lý input từ bên ngoài như untrusted.

### 9.8. Retry là correctness và performance

Nếu OS mới retry worker nhiều lần do process kill, cùng logical OP-17 phải có **server-side idempotency**, không chỉ unique work client. Server commit có thể thành công rồi client mất ACK; retry cần reconcile. Không tăng retry frequency vô hạn để “bù” do OS trì hoãn, vì sẽ gây hao pin và phí dữ liệu.

### 9.9. Background permission/location không được tự nâng

Một workflow theo dõi vị trí nền là feature riêng, cần review permission/privacy/store policy theo OS version, không mặc định một lần `When In Use`/foreground grant cho phép always/background tracking. Với FieldNotes chỉ lấy vị trí lúc tạo biên bản, không xin quyền background để khắc phục bug permission OS mới.

### 9.10. Evidence WorkManager cần gồm trạng thái thật

Ghi work ID, operation ID, owner, constraints, enqueue time, actual start/finish time, stop reason khi API hỗ trợ, network condition và server receipt ID. Không log bearer token, full signed upload URL hoặc ảnh người dùng.

## 10. iOS: Xcode, deployment target, API availability và packaging

### 10.1. Ba biến iOS cần giữ riêng

~~~text
Old installed app built with SDK-S on iOS-NEW:
  verifies compatibility of an existing distributable.

Rebuilt app with SDK-S+1, same deployment target:
  verifies SDK/linkage/toolchain behavior and runtime safeguards.

Rebuilt app with raised deployment target:
  changes minimum install eligibility; requires product/support decision.
~~~

Không tăng deployment target chỉ để hết cảnh báo API khi có thể dùng availability guard/compat path. Đồng thời không giữ deployment target quá cũ nếu framework/safety fixes đòi hỏi cao hơn và product đã quyết định bỏ hỗ trợ.

### 10.2. Swift availability branch

~~~swift
import Foundation

func platformFeatureDescription() -> String {
    if #available(iOS 17, *) {
        return "Can evaluate APIs introduced for iOS 17+"
    } else {
        return "Use an older compatible implementation"
    }
}
~~~

`iOS 17` ở đây **chỉ minh họa syntax availability guard**, không ngụ ý là OS mới nhất. `#available` chỉ kiểm runtime availability, không tự bảo đảm API hoạt động trên mọi model/entitlement/permission. Code chưa compile/test và không thực thi API cụ thể.

### 10.3. Linked-on-or-after behavior và SDK

Apple có những thay đổi hành vi gắn OS/runtime và SDK linked version. Khi build bằng Xcode mới, có thể thay behavior kể cả deployment target giữ nguyên; test **binary A0 vs A1** trên cùng iOS-NEW và trên OS cũ còn hỗ trợ. Ghi SDK/Xcode build version và release notes entries cho mỗi thay đổi.

### 10.4. Swift/Objective-C binary dependencies

Khi Xcode mới, third-party frameworks (static/dynamic, Swift modules, xcframework slices) có thể lỗi build, load hoặc runtime architecture. Test:

- Build đúng target architectures/variants, không giả simulator binary tương đương device.
- Dynamic frameworks embed/sign đúng; không crash `dyld` lúc startup.
- Native plugin có symbol/availability guards.
- Build Store/TestFlight tương đương release settings.
- Không dùng undocumented/private APIs khiến App Review lỗi.

### 10.5. Entitlements, Info.plist và privacy manifests

Khả năng dùng camera/photos/location, keychain groups, background modes và notification cần khai báo đúng. Một OS/SDK/Store policy mới có thể yêu cầu privacy manifest/required-reason APIs theo điều kiện cụ thể; **kiểm hướng dẫn hiện hành**, không đoán tất cả app đều cần cùng một manifest. Test case review metadata và quyền thực, không chỉ compile passes.

### 10.6. App Store/TestFlight packaging

Development-signed build và TestFlight/App Store build có thể khác entitlements, push environment, optimizations và signing profiles. Kiểm **distribution-like build** trên thiết bị thật, có beta entitlement đúng, và đối chiếu Crash/MetricKit/TestFlight reports. Một lệnh `xcodebuild build` trên simulator chưa chứng minh archive/export/upload và runtime trên iPhone.

### 10.7. Nâng Xcode phải giữ back-compat

Sau khi nâng toolchain, chạy smoke trên **OS tối thiểu hiện hỗ trợ**. SDK API mới có thể compile nhưng crash do symbol không tồn tại khi path cũ chạy; thư viện có thể tự nâng minimum iOS version. Kiểm dependency resolution, conditional compilation, runtime guards và actual device tests.

### 10.8. iOS OS update với dữ liệu đang lưu

Không chỉ kiểm fresh install. Thiết bị test cần có Keychain/DB/drafts trên OS-OLD, nâng OS mà không xóa app rồi khởi động lại. Kiểm session restore, encrypted data keys, Core Data/SwiftData migrations và file protection; sau đó nâng app version để xác minh migration chain. Nếu công cụ không hỗ trợ OS downgrade, không thử quay về OS cũ với dữ liệu thật.

### 10.9. Mức cam kết App Review cũng là gate

Khi OS/SDK mới kèm yêu cầu cửa hàng, submission có thể bị hạn chế dù app vẫn chạy local. Check Store review guidelines, SDK cutoffs, privacy nutrition labels/data disclosure và entitlement eligibility vào **release checklist**, nhưng tách khỏi runtime compatibility để dễ phân loại lỗi.

## 11. iOS: SwiftUI/UIKit scene, quyền và trạng thái hệ thống

### 11.1. Scene lifecycle khác application singleton

SwiftUI `scenePhase`, UIKit `UISceneDelegate` và `UIApplicationDelegate` có tương tác khác nhau theo iOS version/multiwindow. Không dùng một global currentScene khi iPad có hai windows hoặc khi app nhận external URL. Test:

- Cold launch và restore R-101 từ URL.
- Foreground → inactive → background → relaunch.
- Scene A đóng nhưng scene B vẫn mở.
- Login account B khi callback tải data A về muộn.
- Rotate/resizing, Stage Manager/multitasking nếu hỗ trợ.

### 11.2. Scene phase chỉ điều khiển UI, không bảo đảm background work

~~~swift
import SwiftUI

struct ReportRootView: View {
    @Environment(\.scenePhase) private var scenePhase
    let onBecameActive: () -> Void

    var body: some View {
        Text("FieldNotes")
            .onChange(of: scenePhase) { _, newPhase in
                if newPhase == .active { onBecameActive() }
            }
    }
}
~~~

**Minh họa chưa build/run**: API `onChange` overload có availability yêu cầu OS/SDK thích hợp, dùng overload thay thế cho deployment target thấp hơn. `onBecameActive` không được tự tạo duplicate uploads mỗi lần scene active; repository điều phối theo account/outbox. Test Scene multi-instance và phase events thực.

### 11.3. Photos limited access và picker

iOS Photos authorization có limited-library selection, và PHPicker/PhotosPicker có workflows được thiết kế giảm nhu cầu broad library access trong nhiều trường hợp. Test:

~~~text
User chooses one image without broad library access.
User cancels picker.
Previously selected asset is no longer available.
Permission changes from full to limited/denied in Settings.
App reopens with pending attachment after process termination.
~~~

Khi chọn file/media, copy hoặc persist dữ liệu với API/permissions thích hợp nếu offline upload phải sống lâu; không giả một `UIImage` trong memory đủ qua OS kill.

### 11.4. Core Location precise/reduced và session

Nếu app cần location, test `notDetermined`, `denied`, `restricted`, `authorizedWhenInUse`, reduced/full accuracy, ServicesOff và temporary accuracy flows theo deployment/OS. Khi feature chấp nhận manual pin/approximate, không yêu cầu Always/precise chỉ vì UI form. OS mới có thể thay permission prompt UX mà không thay business privacy obligations.

### 11.5. Keychain và data protection

Một iOS update/device restore có thể làm lộ assumption về Keychain accessibility và “thiết bị đang khóa”. Test token available/locked, lost item, reinstall, account switch, refresh rotation. Không fallback sang shared master secret hoặc hiển thị cached A under B. Files có data protection classes và backup behavior riêng; kiểm theo policy.

### 11.6. Accessibility và Dynamic Type

VoiceOver focus, rotor, Dynamic Type, bold text, reduce motion/contrast và keyboard safe area có thể khác theo OS/font rendering. Test:

- Button Save/Cancel nằm trong vùng chạm và accessibility tree.
- Error summary được announce một lần, không spam network status.
- Khi font tăng, nội dung không bị cắt/che bởi navigation bar/keyboard.
- Tab/detail route khi VoiceOver focus không nhảy sang account khác.

Một snapshot pixel khác giữa iOS versions có thể chỉ do system font change; kiểm **semantics và hành vi** trước khi chấp nhận/bỏ một golden snapshot.

### 11.7. Camera, Photos và orientation

AVFoundation/UIImagePickerController/PhotosPicker/camera preview có permission, device availability và orientation semantics khác nhau. Test camera thật trên thiết bị target, capture/cancel/interrupt bởi phone call/lock, output file durability và metadata privacy. Simulator camera mock không chứng minh shutter, HDR/decode hoặc memory footprint thực.

### 11.8. Không suy UIViewController deinit nghĩa dữ liệu bền

UIKit/SwiftUI có thể giải phóng view đúng nhưng nháp vẫn chỉ nằm trong memory; app cần persist report D-17 trước background/interrupt đúng policy. Nếu app dùng Core Data/SwiftData, test transaction commit, migrations, iCloud/sync conflicts theo tính năng thực; không trông đợi `sceneDidEnterBackground` luôn có thời gian đủ để upload hoặc ghi file lớn.

### 11.9. iPad và multiwindow là compatibility vector

Nếu app công bố hỗ trợ iPad, cần test hai scenes cùng report, shared repository state và durable edits conflict. OS mới có thể thay multitasking/window sizing; không cho hai scenes cùng upload tạo OP-18 ngoài ý muốn hoặc mở B data trên A screen. Nếu sản phẩm không hỗ trợ iPad, ghi N/A có căn cứ theo distribution targets.

## 12. iOS: background tasks, push, networking và các ràng buộc hệ thống

### 12.1. BackgroundTasks không phải lịch hẹn chính xác

`BGTaskScheduler` và background processing có eligibility, system policy, power/network conditions và time budget theo loại task. `earliestBeginDate` chỉ là thời điểm không nên bắt đầu trước, **không cam kết OS sẽ chạy ngay lúc đó**. Việc app không được gọi một background callback ở mốc tester tự đặt có thể là policy hợp lệ, không tự là bug.

### 12.2. Bền dữ liệu trước khi vào nền

Đưa nháp vào DB/files bằng transaction/atomic behavior thích hợp khi user lưu, không đợi đến `applicationDidEnterBackground`. Với upload:

~~~text
Local transaction: D-17 revision 5 committed.
Outbox entry: OP-17 PENDING for account A.
App backgrounded / suspended / terminated by OS.
App relaunched offline -> draft and OP-17 still present.
OS/network allow retry -> same OP-17 and server receipt.
~~~

Như vậy background scheduling có thể bị trì hoãn mà **tính đúng và không mất nháp** vẫn đạt.

### 12.3. Background URLSession cho transfer phù hợp

Trên iOS, `URLSessionConfiguration.background(withIdentifier:)` hỗ trợ một số loại file-based transfers theo OS rules, với callback/delegate/session restoration; không tự đồng nghĩa **mọi async task** tiếp tục chạy sau OS kill. Thiết kế file upload, operation identity, owner scopes, cleanup và authenticated backend receipts độc lập với cảnh UI.

### 12.4. Swift background session skeleton

~~~swift
import Foundation

func makeBackgroundSession(
    identifier: String,
    delegate: URLSessionDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: identifier
    )
    config.sessionSendsLaunchEvents = true
    config.isDiscretionary = true
    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

Đây là **mã minh họa chưa compile/run**, không có task creation hoặc completion callbacks. `isDiscretionary` có thể khiến transfer trì hoãn để tiết kiệm tài nguyên; **không chọn true cho user-urgent flow mà không thử UX**. Identifier phải ổn định/unique theo session ownership policy, delegate phải xử lý relaunch, OS restrictions và logout/account switch. Test trên device thật, không mặc định simulator tái hiện đầy đủ.

### 12.5. APNs permission/Focus và delivery pipeline

Khi iOS mới thay notification behavior/Focus presentation, tách kiểm:

1. App có permission/category/entitlement đúng.
2. Server/APNs accepted message, đúng environment/device token.
3. Device received/presented theo OS/user policy.
4. User tapped notification/action.
5. App cold/warm route tới đúng account/report.

Silent push không phải cơ chế background execution chắc chắn; delivery có thể bị hạn chế bởi OS/network/user settings. Không gắn logic cứu dữ liệu nháp quan trọng vào một push bắt buộc phải đến.

### 12.6. URLSession/TLS và OS trust updates

OS update có thể cập nhật CA trust, TLS implementation, certificate validity enforcement, ATS behavior hoặc network proxy/VPN interactions. Kiểm:

- HTTPS endpoint production-like có certificate chain hợp lệ.
- Identity provider OIDC browser session và callback.
- Storage signed URL domain/redirect không nhận FieldNotes Authorization header.
- Network fail/timeout/cellular switch, DNS/backend-unreachable.
- Pinning policy nếu có, rotation/expiration và khôi phục an toàn.

Không “sửa compatibility” bằng tắt TLS validation hoặc ATS toàn hệ thống. Tách lỗi network trust khỏi lỗi credential/403.

### 12.7. Background upload và Keychain locked state

Nếu token được bảo vệ bằng Keychain accessibility chỉ truy cập khi device unlocked, một background callback khi máy khóa có thể không đọc được token. Cần policy: file-based transfer đã được ủy quyền, token refresh lúc được phép, hoãn finalize hoặc yêu cầu reauth khi app foreground. **Đừng hạ accessibility cho mọi token chỉ để background worker chạy**, hãy đánh giá rủi ro và behavior thực.

### 12.8. Low Power Mode và thermal

Khi iOS mới trên iPhone cũ, Low Power Mode/thermal state làm thời gian transfer, animation và background scheduling khác. Test riêng foreground tap feedback, local save latency, deferred sync và file restore. Dùng Instruments/MetricKit theo khả năng dữ liệu, không tự báo “tiết kiệm 20% pin” từ một simulator run.

### 12.9. Foreground vs background consistency

User nhìn ảnh upload 100% bytes nhưng server chưa xác nhận finalize: UI phải nói `UPLOADED_PENDING_FINALIZE`, không “Đã đồng bộ” nếu chưa có verified server receipt. Nếu app bị kill giữa server commit và client ACK, retry cần same OP-17/idempotency. OS mới thay timing không được tạo duplicate attachments.

### 12.10. Push/URLSession/BackgroundTasks có plugin native

Nếu app Flutter/React Native, test plugin native callbacks sau app cold start, plugin registration, headless background behavior và generated iOS entitlements. Một Dart/JS unit test của state machine **không chứng minh** iOS background transfer/configuration hoạt động trên actual OS version.

## 13. Dữ liệu, backend, authentication và migration trên OS mới

### 13.1. OS upgrade không được làm thay đổi business identity

Backend nhận user access token, report ID, outbox operation ID và revision; những định danh phải nhất quán dù app được mở từ notification, deeplink hay sau OS restore. Khi hệ thống thay callback timing, response cũ có thể đến sau user đổi tài khoản. Kiểm invariant:

~~~text
For any report operation:
  operation.ownerId == authenticatedSession.userId
  operation.reportId belongs to authorized tenant/report
  server verifies ACL independently of client fields
  local durable operation ID remains stable across retries
  user-visible ACKED requires verified server receipt
~~~

Đây là **yêu cầu kiến trúc/test oracle**, không là code backend đã triển khai. Token/claim có thể có cấu trúc khác; phân quyền luôn thuộc server.

### 13.2. Thứ tự thay đổi dữ liệu cần test

| Chuỗi | Rủi ro |
| --- | --- |
| App A0 + OS-OLD → OS-NEW, giữ DB schema | OS file/data protection/permission changed. |
| App A0 + OS-NEW → App A1 với migration | DB migration, new plugin format, token restore. |
| App A0 → App A1 trên OS-OLD | Backward compatibility khi tăng SDK/library. |
| Restore backup vào thiết bị OS-NEW | Keychain/Keystore mismatch, data model và ACL. |
| App process killed giữa migration | Transaction/atomicity/recovery. |
| User A logout → B login giữa sync | Cross-account leakage và wrong token. |

Nếu chỉ test fresh install, có thể bỏ lỡ **phần lớn rủi ro migration** của người dùng hiện có.

### 13.3. Room/SQLite/Core Data/SwiftData migration

Đảm bảo schema migration được xác định bởi version, chạy transaction trong phạm vi được hỗ trợ, có recovery policy khi storage full/corruption. Không dùng `fallbackToDestructiveMigration()` cho dữ liệu nháp quan trọng chỉ để app không crash. Ở iOS, tránh tự xóa persistent store khi lightweight migration fail mà chưa kiểm cứu dữ liệu.

Test migration bằng **fixture DB từ bản phát hành A0**, rồi so:

- Số record trước/sau theo owner và tenant.
- Nội dung draft/revision/attachments checksums.
- Outbox PENDING/ACKED và operation IDs.
- Foreign keys/index/access path.
- Không có record B xuất hiện trong cache A.
- Reopen sau process interruption và storage pressure.

### 13.4. Mô hình data-state khi sync

~~~mermaid
stateDiagram-v2
    [*] --> EDITING
    EDITING --> LOCAL_SAVED: durable commit
    LOCAL_SAVED --> PENDING_SYNC: outbox persisted
    PENDING_SYNC --> SYNCING: OS/network allow worker
    SYNCING --> ACKED: verified backend receipt
    SYNCING --> PENDING_SYNC: retryable failure
    SYNCING --> CONFLICT: server version mismatch
    EDITING --> LOCAL_FAILED: disk write error
    PENDING_SYNC --> AUTH_REQUIRED: session revoked/expired
~~~

OS upgrade không được làm `PENDING_SYNC` → `ACKED` chỉ vì network traffic đã gửi 100% bytes. Nếu upload POST đã commit nhưng client mất response, retry cùng OP-17 phải reconcile, không sinh attachment trùng.

### 13.5. Encryption/backup/key material không được đánh đồng

Android Keystore và iOS Keychain/Secure Enclave có lifecycle/backup khác app DB; khi OS/device restore, key có thể không còn hoặc bị khóa. Test decrypt failure path: clear stale credential, reauth và giữ local data theo privacy/retention policy. Không tự cấp global shared key để giải mã mọi người dùng, không xuất secret vào logs khi migration lỗi.

### 13.6. Authentication browser và redirect

OS mới có thể thay browser authentication session, verified links, URI scheme chooser, cookies, session restore hoặc default browser behavior. Kiểm:

~~~text
Start auth with fresh PKCE verifier and state.
Return from system auth session via registered redirect.
Validate state/nonce/issuer/audience according to flow.
Account A session becomes current only after valid auth.
Late callback for previous login does not replace account B.
Expired token refresh is serialized; no infinite retry on 401.
~~~

Không khắc phục lỗi browser callback bằng nhúng `client_secret` vào mobile hoặc chuyển password login vào WebView tự chế. Giữ public-client OAuth/OIDC design và sửa deep-link/redirect implementation.

### 13.7. Network TLS, DNS, IPv6 và proxy

Các bản OS có thể cập nhật trust store/TLS/security defaults. Test:

- HTTPS và chứng chỉ hợp lệ trên thiết bị thật.
- Server/IdP/storage/CDN endpoints được cấp phép.
- IPv4/IPv6, Wi-Fi/cellular/VPN/proxy theo trường hợp thị trường.
- Captive portal, DNS resolution, connection resets, certificate rotation.
- HTTP caching/ETag 304 with valid account-scoped cache.
- Không rò bearer token qua redirect sang third-party origin.

Nếu lỗi chỉ xảy ra trên OS-NEW, lấy network task metrics/traces đã redact; không tắt certificate validation chỉ để làm test xanh.

### 13.8. Backend vẫn có thể thay độc lập với OS

Nếu nhóm cùng deploy server API mới khi OS beta ra mắt, cần control: **app A0 trên OS-OLD với cùng backend version** và nếu có thể staging backend pinned. Với mỗi incident, ghi server deployment timestamp và request IDs để phân biệt OS regression với API/IdP outage. Không đánh thiếu bằng chứng là OS bug.

### 13.9. Data retention và logout policy

Khi nâng OS, app có thể restore user A data từ backup dù session đã logout. Quyết định xem cache nào được giữ mã hóa/offline, loại nào phải purge, và backend có cho offline read hay không; **không hiển thị dữ liệu A trong session B**. Test deep link và pending upload sau account switch ở cả Android/iOS.

### 13.10. Không tự động xóa store để “repair”

Một lỗi migration hiếm có thể là data loss blocker. Đừng áp `deleteDatabase()` hay xóa Core Data store làm fallback mặc định. Thiết kế backup/recovery/export cho dữ liệu nháp theo policy, thu snapshot sanitized từ test fixture và báo lỗi có đường hỗ trợ.

## 14. Kiểm thử giao diện, accessibility, hiệu năng, bộ nhớ và pin

### 14.1. Visual changes có thể là thay đổi OS hợp lệ

System components, keyboard, navigation/gesture bars, typography, safe areas, dark mode và permission dialogs có thể thay diện mạo. Golden screenshots có thể fail dù chức năng đúng; không tự “accept all snapshots” hoặc ẩn test. Triage:

~~~text
Pixel-only difference in system UI? -> inspect platform update.
Save button clipped/untappable? -> functionality regression.
Screen reader cannot reach field? -> accessibility regression.
Status inaccurate after background? -> correctness regression.
~~~

Không đoán pixel diff là bug nghiệp vụ, nhưng cũng không bỏ qua lỗi thật vì “OS đổi giao diện”.

### 14.2. Font scale và Dynamic Type

Test tăng cỡ chữ, bold text, localization strings dài, TalkBack/VoiceOver, high contrast/reduce motion. Trong FieldNotes:

- Có thể mở R-101 và đọc label/kết quả sync.
- Form cho nhập đầy đủ, không bị IME che Save.
- Error/auth-required message có semantics rõ.
- Nút đi tới Settings có label phù hợp, không lặp prompt permission.
- Thao tác camera/photo picker có thông báo/alternate path nếu không có quyền.

### 14.3. Lưu ý frame deadline thay vì FPS chung

Frame target phụ thuộc refresh rate và scheduler; 60 Hz khoảng 16,67 ms mỗi chu kỳ, 120 Hz khoảng 8,33 ms. Android dùng FrameTimeline/Perfetto/Macrobenchmark frame metrics phù hợp; iOS dùng Instruments animation hitches/Core Animation. **Không lấy ngưỡng 16 ms chung cho mọi thiết bị**, hay dùng `assertTrue(frameTime < 16)` cho mọi màn hình.

### 14.4. Android startup benchmark

~~~kotlin
// AndroidX Macrobenchmark skeleton; imports/test dependencies omitted.
@Test
fun coldStartOnTargetOs() = benchmarkRule.measureRepeated(
    packageName = "com.example.fieldnotes",
    metrics = listOf(StartupTimingMetric()),
    startupMode = StartupMode.COLD,
    iterations = 10
) {
    startActivityAndWait()
}
~~~

Chưa build/test; benchmark module, profileable/release-like build, AndroidX versions và test rule cần cấu hình. `StartupTimingMetric` cung cấp startup metrics theo contract, **không tự đo lúc cached report list đã usable**; thêm business TTMC marker/signal theo tool/lifecycle nếu cần.

### 14.5. iOS Instruments/XCTest không tương đương Android metrics

Time Profiler, Allocations, Animation Hitches, MetricKit và XCTest performance metrics hữu ích, nhưng sample/aggregation/definition khác Macrobenchmark. So user-level milestones (tap R-101 → content visible, Save → durable commit), báo platform metrics riêng; không tính chung P95 Android/iOS như một cohort.

### 14.6. Memory, images và OS kill

App hiển thị 5 ảnh độ phân giải 3000×2000 pixel có thể tốn 5×3000×2000×4 = **120 MB** ở model RGBA đơn giản, chưa tính native/GPU copies; file JPEG trên đĩa nhỏ hơn decoded RAM. OS mới có thể tăng resource cost khiến máy cũ bị pressure. Test thumbnails/downsampling, cache size bounds, camera capture và process death; không xóa draft/outbox trong cache eviction.

### 14.7. Mạng chậm và thermal/power

Nâng OS có thể thay radio scheduling, background restrictions, TLS negotiation và thermal behavior. Cùng app build/cùng payload/network profile cần đo:

- P50/P90/P95 user journey với N và percentile method.
- Number of HTTP requests, retries, bytes và timeout rate.
- Battery Saver/Low Power Mode state, thermal trend.
- Peak RAM/native graphics memory, disk I/O.
- Crash/ANR/hangs, frame deadline misses.

Không lấy một energy estimate của simulator làm “số mAh tiêu thụ thực”. Chênh lệch do nhiệt/phiên bản backend phải được ghi.

### 14.8. So sánh bằng median không che tail regressions

Ví dụ tính **nearest rank** cho 10 mẫu giả được sắp:

~~~text
OS-OLD (ms): 900 920 940 960 980 1000 1020 1050 1100 1180
OS-NEW (ms): 850 870 890 910 950 990 1040 1130 1500 2400
~~~

Nearest-rank P50 là phần tử thứ `ceil(0.5 × 10)=5`: OS-OLD **980 ms**, OS-NEW **950 ms**; P90 là phần tử thứ 9: **1100 ms** vs **1500 ms**; P95 là phần tử thứ 10: **1180 ms** vs **2400 ms**. Dù median cải thiện, tail worse; 10 mẫu quá ít để suy rộng production. **Đây chỉ là fixture minh họa, chưa đo thực**.

### 14.9. Không tối ưu bằng bỏ chức năng

Nếu bản A1 đạt startup nhanh vì bỏ local data migration hoặc không fetch authorized report, đó là **false performance gain**. Mỗi benchmark phải kèm correctness assertions (draft still intact, user A/B isolation, buttons usable, business receipt correct).

### 14.10. Các nguyên nhân thường bị quy nhầm cho OS

Debug build/instrumentation slowdown; plugin analytics bật verbose logs; backend deploy; cache warm/cold khác; low storage; thiết bị nóng; network traffic shaping khác; test fixture 5.000 rows vs 20 rows. Mỗi kết luận cần control và trace; không sửa code theo cảm giác.

## 15. Flutter, React Native và Kotlin Multiplatform khi OS thay đổi

### 15.1. Framework chia sẻ code vẫn phụ thuộc native platform

Flutter, React Native (RN) và Kotlin Multiplatform (KMP) có thể chia sẻ UI hoặc domain layer; vẫn chịu sự thay đổi permission APIs, camera, background transfer, Keychain/Keystore, system rendering và app-store policies trên Android/iOS. Khi OS mới xuất hiện, cần lập **dependency impact map**:

~~~text
App user journey
  -> shared UI/state/repository
  -> plugin/bridge/native module
  -> Android framework / iOS frameworks
  -> OS version + SDK + device hardware
  -> backend contracts and app entitlements
~~~

**Common-code unit tests PASS không thay thiết bị thật** trong API native interactions.

### 15.2. Flutter: engine, plugin và build mode

Trước khi nâng Flutter SDK, kiểm phiên bản engine/Dart, Gradle/AGP/Kotlin, Xcode/iOS deployment target, pods/Swift modules, plugin compat và build output. Khi nâng OS:

- Camera/photo_picker/geolocator/local_notifications/background tasks plugins có native implementations khác nhau.
- Kiểm permission prompt, platform channels, lifecycle/resume, background callback registration.
- Dùng Flutter integration tests và DevTools để quan sát UI/raster/CPU; so **profile/release** build trên device.
- Không dùng hot reload/debug performance làm benchmark production.
- Test app đang có dữ liệu được **nâng bản** (not just fresh launch) với storage plugin version mới.

### 15.3. React Native: JS thread và native bridge

RN có thể chuyển runtime/architecture theo framework version, và packages native có thể chưa hỗ trợ OS behavior hoặc target API mới. Test:

- JS app startup và native root view mount.
- Permission results được map đúng sau resume/settings.
- `AppState`, deep link và notification headless entry points.
- `FlatList` virtualization trên thiết bị RAM thấp và accessibility.
- Background uploads không dựa `setInterval` JS chạy vô hạn.
- Native module linking, JSI/TurboModules/bridges nếu được sử dụng.

Không “sửa Android  mới” bằng chỉ nâng npm package mà không chạy Android/iOS device regression.

### 15.4. Kotlin Multiplatform: common logic và platform adapters

KMP có thể chia sẻ repository, state machine và validation, nhưng Android/iOS HTTP engine, filesystem, secure storage và background scheduling khác nhau. Tổ chức:

~~~text
commonTest: serialization, retry/idempotency, account-scoped cache.
Android integration: Room/Keystore/WorkManager/permissions/Compose.
iOS integration: URLSession/Keychain/BGTasks/SwiftUI/UIKit.
End to end: same authorized report and receipt on both OS cohorts.
~~~

Kiểm Native/Swift concurrency bridging, coroutine cancellation và resource ownership; một test `commonTest` không chứng minh iOS background URLSession callback được gọi.

### 15.5. Plugin OS compatibility phải có owner

Inventory dependencies:

| Thành phần | Chủ sở hữu kiểm thử | Failure signature |
| --- | --- | --- |
| Camera/gallery plugin | Media team | Missing permission, invalid URI, crash native. |
| Auth/browser plugin | Identity team | Callback lost, wrong redirect, cookies/session. |
| Notifications plugin | Engagement team | No delivery/tap routing, channel error. |
| Background sync plugin | Data team | Job never enqueued, duplicate operations. |
| Map/location plugin | Privacy team | ServicesOff/accuracy not handled. |
| Secure-storage plugin | Security team | Restore failed or token leak. |
| UI engine | Client platform team | Jank, unresponsive tap, large-text overflow. |

Nếu package upstream chưa hỗ trợ OS mới, có thể dùng native adapter/feature fallback có kiểm, thay plugin, hoặc **chưa tuyên bố hỗ trợ feature đó**. Đừng fork vội plugin chứa security bugs mà không có owner bảo trì.

### 15.6. Dependency compatibility không phải compatibility matrix riêng

Một thư viện ghi “supports Android API X / iOS Y” chỉ là tín hiệu. Bài test vẫn phải chạy **tổ hợp app version + plugin version + OS build + device** và xác minh user-level behavior. Kiểm upstream release notes, breaking changes và API deprecations, nhưng không chỉ dựa badge README.

### 15.7. A/B test native vs cross-platform

Nếu cùng user journey được triển khai bằng native và cross-platform, đo **thời gian đến content có ý nghĩa, UI accessibility, offline durability và background semantics** theo definition chung; báo riêng native frame metrics và engine/JS/Dart metrics. Không tự khẳng định framework A “nhanh hơn 30%” từ emulator demo một màn hình.

### 15.8. OS new build có thể đi kèm framework migration

Thay đổi đồng thời Flutter engine major version và Android targetSdk làm khó causal attribution. Tách builds:

~~~text
F0: framework old + OS-NEW
F1: framework upgraded + OS-NEW, same target behavior where possible
F2: target/SDK upgraded + OS-NEW
F3: F2 on OS-OLD still supported
~~~

Ghi dependency lockfile versions và compile artifacts. Nếu không thể tách hoàn toàn, ghi rõ **confounded variables** và dùng traces/commit bisect để phân tích.

### 15.9. Vendor SDK update là security/deployment constraint

Các SDK auth/payment/maps/analytics có thể bắt nâng minimum OS hoặc target SDK vì security fixes. Quyết định bỏ OS cũ phải dựa tác động người dùng, thời gian hỗ trợ vendor và privacy/security risk, không chỉ convenience của đội build.

## 16. Tự động hóa test và pipeline CI cho OS mới

### 16.1. Ba tầng automation riêng

~~~mermaid
flowchart TD
    U["Unit/contract tests"] --> I["Instrumentation + UI tests"]
    I --> D["Real-device compatibility lab"]
    D --> R["Release decision with evidence"]
    U --> U1["State machine, retries, migrations, ACL"]
    I --> I1["Permissions, navigation, user-visible states"]
    D --> D1["Hardware, OS policy, camera, push, thermal"]
~~~

Mục tiêu là bắt lỗi nhanh nhất ở tầng rẻ nhưng không tuyên bố unit coverage đủ cho OS compatibility.

### 16.2. Android unit và instrumentation tests

JVM tests cho state reducer, token/account scope, idempotency, migration models; Android instrumentation/UIAutomator/Espresso/Compose tests cho permission, Activity lifecycle và UI. Macrobenchmark dùng module/build phù hợp, không gộp với debug instrumentation rồi kết luận performance.

### 16.3. Android permission test bằng UIAutomator

~~~kotlin
// Pseudocode: platform-specific permission UI text may change.
// Arrange fresh state for the selected API/device and launch app.
device.waitForIdle()
val permissionScreen = device.findObject(
    By.pkg("com.google.android.permissioncontroller")
)
// Assert with resource IDs/semantic properties on the actual OS build.
// Never assume a localized text button is stable across releases.
~~~

Mã này **không hoàn chỉnh và chưa chạy**; package name/permission UI implementation có thể thay theo OS/OEM. Ưu tiên launcher, permission state API/test framework và kiểm app-visible behavior; đừng hardcode English “Allow while using app” rồi để test vỡ do dịch thuật hệ thống.

### 16.4. iOS XCTest/XCUITest

XCTest unit tests cho pure logic; XCUITest kiểm navigation, login mock, photos/permissions (trong giới hạn automation), text scaling và recovery states. XCTest UI launching arguments có thể chọn synthetic account/fixture trong internal builds nhưng **không tạo bypass auth production**. Instruments đo performance riêng trên target iPhone.

### 16.5. Swift unit test cho API availability abstraction

~~~swift
import XCTest

protocol PlatformFeaturePolicy {
    func shouldUseModernPicker(osMajor: Int) -> Bool
}

struct ExampleFeaturePolicy: PlatformFeaturePolicy {
    func shouldUseModernPicker(osMajor: Int) -> Bool {
        osMajor >= 17
    }
}

final class FeaturePolicyTests: XCTestCase {
    func testOldRuntimeUsesFallback() {
        let policy = ExampleFeaturePolicy()
        XCTAssertFalse(policy.shouldUseModernPicker(osMajor: 16))
        XCTAssertTrue(policy.shouldUseModernPicker(osMajor: 17))
    }
}
~~~

**Đây chỉ là test thuần của một policy giả**, không tự chứng minh PhotosPicker API support trên thiết bị iOS mới hoặc mọi iOS 17. Trong production, dùng actual `#available`/feature guards và test OS thật, không phụ thuộc số major được user nhập.

### 16.6. Không nên kiểm background timer bằng `sleep`

Một test deterministic nên inject fake clock/scheduler để kiểm **state machine** khi job chạy, khi cancel và khi retry. Device test đo OS thực sự cho phép job chạy khi nào, nhưng tránh assertion deadline mà OS không hứa. Dùng lệnh điều khiển Doze/BackgroundTasks testing theo official toolchain **nếu được hỗ trợ**, ghi rõ nó chỉ mô phỏng một phần policy.

### 16.7. Một CI matrix khả thi

| Lane | Khi nào | Mục tiêu |
| --- | --- | --- |
| Android JVM / iOS unit | Mỗi PR | Domain, migrations, session/owner, retry. |
| Android emulator current/min/new API | PR/nightly | Permission and lifecycle, UI smoke, app links. |
| iOS simulator min/current/new | PR/nightly | Build, navigation, SwiftUI/layout, mock auth. |
| Real Android low-end and OEM | Nightly/release | Camera, network, WorkManager, performance. |
| Real iPhone old + new OS | Nightly/release | Keychain, notifications, background, accessibility. |
| Distribution-like package | Release | AAB/APK/IPA signing, entitlements, Store policy. |
| OS upgrade path on dedicated device | Release candidate | Durable data and permission migration. |
| Shaped network/device suite | Release | Offline/slow/flaky, retries, energy/thermal. |

**Không tất cả lanes bắt buộc chạy mỗi PR**; gate cần dựa risk/effort và release stage. Báo lane nào NOT RUN.

### 16.8. Test quarantines không được che lỗi P0

Một test flaky có thể do automation/OS UI timing, nhưng không disable vô thời hạn nếu nó liên quan login, data durability hay privacy. Quarantine với bug/owner/expiry và vẫn có manual/device validation trước release. Nếu test fail ở OS-NEW nhưng pass ở OS-OLD, lưu artifacts để triage thay vì cập nhật expected mù quáng.

### 16.9. Artifact retention/privacy

CI reports, screenshots, logcat, sysdiagnose/crash, network traces có thể chứa tokens/user info; dùng synthetic data và scrub sensitive content. Không upload test secrets hoặc full signed URLs vào public issue tracker. Retain đủ lâu cho regression debugging nhưng giới hạn quyền và thời hạn.

### 16.10. Kết quả test phải gắn OS build cụ thể

Một beta seed B1 PASS không tự chứng minh seed B2, final release hay patch release PASS. Pin và annotate runner images/OS builds; khi platform updates, đánh dấu suite cần revalidate. **“Latest simulator” không phải tên build tái lập được.**

## 17. Quy trình chấp nhận, staged rollout và giám sát sau phát hành

### 17.1. Có hai quyết định phát hành khác nhau

**App release decision:** Có phát hành app A1/A2 đã sửa compatibility?  
**OS support statement decision:** Có công bố OS-NEW được hỗ trợ và cho phép cohort rộng dùng không?

Đối với iOS/Android, OS có thể được người dùng cài độc lập với app release, nên **không phải lúc nào nhóm có thể chặn mọi máy OS mới cài app cũ**. Kế hoạch phải gồm ứng phó với bản app cũ trên OS-NEW, remote feature controls an toàn và thông điệp nâng cấp rõ; không đồng nhất rollout app với rollout OS.

### 17.2. Staged rollout là giảm blast radius, không thay QA

Một chuỗi ví dụ chỉ mang tính hướng dẫn:

~~~text
Stage 0: internal dev/beta on dedicated devices.
Stage 1: small opted-in production cohort or store rollout slice.
Stage 2: expand after observing release gates.
Stage 3: broad distribution after stable cohort evidence.
At any stage: halt/mitigate if data-loss/privacy/auth blocker.
~~~

Tỷ lệ % và cadence phải dựa số lượng users, dữ liệu telemetry đủ mẫu và loại app; không có một con số 1%/10% nào đảm bảo an toàn cho mọi sản phẩm. Quy tắc Store rollout/pausing có thể thay theo platform, kiểm hiện hành.

### 17.3. Staged rollout không bảo đảm đã thử đúng OS mới

Nếu chỉ 0,2% users ở OS-NEW, rollout 10% tổng users có thể tạo quá ít observations cho OS-NEW. Cần **OS-specific cohorts** khi telemetry/permissions cho phép, và xét device model/OEM/OS build/feature use case; không suy “10.000 sessions crash-free chung” nghĩa mọi OS-NEW cohort ổn.

### 17.4. Metrics production hữu ích

| Nhóm | Ví dụ metric | Tránh nhầm |
| --- | --- | --- |
| Stability | Crash-free users/sessions, ANR/hangs, launch crash | Cần denominator theo OS cohort. |
| Journey | Login completion, photo selection success, local save completion | Có hành trình nào bị ngắt giữa chừng? |
| Sync | Pending outbox age, retries/operation, verified ACK rate | Upload 100% bytes không là ACK. |
| Permissions | Feature denied/limited/error handling success | Không log raw sensitive permission content. |
| Rendering | P95 startup/TTMC, frame jank/hitches | Không gộp simulator và device. |
| Battery/network | Requests, wakeups, bytes, energy estimates nếu đo | Cẩn thận platform interpretation. |
| Security | 401/403 spikes, wrong-origin requests blocked, auth redirects | Không ghi tokens trong logs. |

Chính sách telemetry phải tôn trọng quyền riêng tư, sampling và retention.

### 17.5. Crash-free rate là phân số có điều kiện

Giả sử **fixture** OS-NEW có 1.000 sessions, 12 sessions crash:

\[
\text{Crash-free sessions}=\frac{1000-12}{1000}\times100\%=98.8\%.
\]

Đây không phải production benchmark, và **12 crashed sessions có thể đến từ 1 user hoặc 12 users**. Nếu product gate dựa crash-free users, cần denominator users riêng; không thay thế metric bằng tỷ lệ sessions.

### 17.6. Số liệu cần khoảng thời gian, build và độ trễ

MetricKit, Play vitals và analytics có sampling/delivery delays, eligibility và privacy thresholds. Một release chưa có report trong vài phút không có nghĩa crash rate bằng 0. Ghi:

~~~text
Analysis window and timezone:
OS exact build/cohort:
App version and deployment time:
Sessions/users and event counts:
Instrumentation/sample coverage:
Crash/ANR/hang categories:
Security/data-integrity guardrails:
Missing/late telemetry:
Decision owner and next review:
~~~

### 17.7. Rollback có nhiều loại

- **Halt store rollout:** ngăn mở rộng phân phối bản A1/A2 mới, không xóa binary đã cài.
- **Remote kill switch:** tạm ẩn/tắt feature không thiết yếu, **phải fail-safe** và không làm mất pending user data.
- **Backend compatibility:** giữ API backward-compatible hoặc version routing trong window đã định; không bật lại key/bảo mật yếu bị revoke.
- **Hotfix release:** sửa app kèm dữ liệu migration/permission tests, vẫn chịu review/installation delay.
- **OS rollback:** nói chung **không phải phương án có thể yêu cầu người dùng thực hiện**; không đặt nó làm kế hoạch khôi phục chính.

Không có cách “thu hồi ngay tất cả app binaries đã phát hành” như thu hồi một request server. Phải có **mitigation cho installed base**.

### 17.8. Feature flag có ranh giới

Flags có thể disable camera scanner phụ, animation mới hoặc prefetch; nhưng **không cho phép client bypass auth/ACL** và không nên khiến user mất local draft. Nếu tắt upload tạm, UI phải báo “Đã lưu trên thiết bị, chờ đồng bộ” và giữ outbox bền.

### 17.9. Quyết định mở rộng min OS support

Hai hướng sản phẩm khác nhau:

1. **Thêm OS mới** vào danh sách supported mà vẫn giữ OS cũ: cần validate backward/forward runtime, SDK/permission behavior và hỗ trợ cả hai.
2. **Nâng OS tối thiểu** (bỏ OS cũ): cần biết tỷ lệ người dùng bị ảnh hưởng, device upgrade eligibility, data export/offline drafts, store min-OS distribution và support communication.

Đừng ghi “nâng `minSdk` là test OS mới” hoặc “nâng deployment target là công bố hỗ trợ iOS mới”.

### 17.10. Go/no-go review có ownership

Một biên bản trước phát hành:

~~~text
Candidate app, commit, Android/iOS target/deployment settings
OS versions/builds tested and excluded
Device cohort and upgrade-path coverage
P0/P1 defects and known issues
Automated suite PASS/FAIL/NOT RUN
Real-device regression and battery/background checks
Backend/data migration/authorization results
Telemetry and rollback mitigation readiness
Approvers and decision: GO / LIMITED GO / NO-GO
Residual risks and review date
~~~

Không duyệt GO chỉ vì người viết code nói “máy em chạy ổn”; phải xem **evidence, phạm vi chưa kiểm và rủi ro nghiệp vụ**.

## 18. Ma trận 80 ca OS01–OS80: kiểm thử trước khi mở rộng hỗ trợ

**Mọi ca OS01–OS80 là kế hoạch kiểm thử, không phải kết quả đã chạy.** Một ca chỉ PASS khi có Actual/evidence, OS build/app commit, thiết bị, điều kiện đã thiết lập và assertions. Các ca **độc lập** trừ khi ghi rõ bước trong cùng một chuỗi; không cộng số draft, jobs hoặc crash giữa các dòng. Nếu feature không tồn tại, ghi N/A có lý do; nếu test chưa chạy, ghi NOT RUN.

### 18.1. OS01–OS10: xác định phạm vi và môi trường

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS01** | Bản A0 cũ chạy trên OS-OLD đã xác nhận. | Lưu baseline launch, permission, sync, build. |
| **OS02** | Cùng A0 chạy trên runtime OS-NEW. | Kiểm compatibility không trộn nâng app version. |
| **OS03** | A1 có nâng compileSDK/SDK và chạy OS-NEW. | Phân tách SDK/toolchain change khỏi OS runtime. |
| **OS04** | A2 nâng Android targetSdk, cùng OS-NEW. | Check target-specific behavior/permission gates. |
| **OS05** | iOS A1 rebuild bằng Xcode SDK mới, deployment target giữ nguyên. | Test linked-on behavior và runtime availability. |
| **OS06** | Test OS beta seed nhưng chưa stable release. | Ghi discovery-only, không claim stable OS supported. |
| **OS07** | Chỉ emulator/simulator chạy, không có device thật. | Đánh device coverage NOT RUN, không claim broad compatibility. |
| **OS08** | OS build đổi giữa benchmark baseline và variant. | Mark comparison invalid/confounded, rerun đúng build. |
| **OS09** | OS tối thiểu vẫn thuộc support matrix. | A1/A2 chạy trên minimum OS hoặc gap được ghi. |
| **OS10** | Nâng minSdk/deployment target bỏ OS cũ. | Có product impact, data path, communication và approval. |

### 18.2. OS11–OS20: cài đặt, nâng cấp và dữ liệu

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS11** | Fresh install A1 trên OS-NEW, no local state. | Login/onboarding, permissions, local DB init hợp lệ. |
| **OS12** | Có A0/R-101/D-17 trên OS-OLD → nâng OS. | Nháp và revision còn nguyên, không đòi fresh install. |
| **OS13** | OS-NEW giữ A0, sau đó cài A1 có DB migration. | Migration không xóa draft/attachment/outbox. |
| **OS14** | A0→A1 trước, rồi OS-OLD→OS-NEW. | Cả hai thứ tự nâng cấp đều có behavior đúng. |
| **OS15** | Device restore dữ liệu app từ backup theo policy. | Phục hồi hợp lệ, Keychain/Keystore mất key thì reauth an toàn. |
| **OS16** | OS kill process sau local transaction. | D-17 durable, đúng owner, không mất dữ liệu. |
| **OS17** | App process bị kill giữa DB migration. | Transaction/recovery không để schema dở dang hoặc xóa dữ liệu. |
| **OS18** | Storage gần đầy khi save/migrate. | Báo lỗi thật, không false “Đã lưu”, có đường recovery. |
| **OS19** | 5.000 reports/ảnh cache và nâng OS. | Không OOM/hang bất hợp lý, query/paging đúng. |
| **OS20** | OS upgrade đi kèm offline, pending OP-17. | Outbox đúng một ID, không upload khi chưa có auth/network. |

### 18.3. OS21–OS30: Android quyền, UI và lifecycle

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS21** | Android permission never asked, mở photo picker. | Picker/URI trả về hoặc fallback hợp lệ, không xin broad permission vô cớ. |
| **OS22** | Android partial media selection và chọn thêm ảnh. | Chỉ đọc media được cấp, xử lý reselect/revoke. |
| **OS23** | Android user hủy picker khi đang tạo report. | App không tạo ảnh rỗng hoặc false success. |
| **OS24** | URI grant ảnh không còn khi OS kill/process relaunch. | Pending upload có durable local copy hoặc recovery đúng. |
| **OS25** | Android location approximate/denied/services off. | Hiển thị precision/fallback đúng, không ép precise nếu không cần. |
| **OS26** | Android target mới + predictive Back. | Không mất form, không nhầm navigation/back-stack. |
| **OS27** | Android gesture nav + IME + edge-to-edge. | Nút Save và form có thể chạm/đọc. |
| **OS28** | Rotate/window resize khi đang sửa R-101. | Restore by report ID; edit không bị nhân/ghi chồng. |
| **OS29** | Android push tap khi app cold/warm. | Route đúng tài khoản, không bỏ ACL. |
| **OS30** | Android notification runtime denied/channel muted. | UI vẫn usable; không coi delivery thành công. |

### 18.4. OS31–OS40: Android nền, camera và phân phối

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS31** | WorkManager CONNECTED nhưng server unreachable. | Job retry bounded, no false server ACK. |
| **OS32** | Battery Saver/Doze hoãn sync. | D-17/OP-17 bền, UI báo PENDING, không hứa deadline. |
| **OS33** | OS kill giữa POST commit và client ACK. | Retry cùng OP-17, server effect đúng một lần. |
| **OS34** | Android FGS type/policy mới áp cho use case thật. | Permission/type/notification đúng, không lách policy. |
| **OS35** | PendingIntent mutability/notification tap. | Đúng component/extras, không intent spoofing. |
| **OS36** | External camera capture bị interrupt/rotate. | File đúng, không mất URI hoặc lộ ảnh khác. |
| **OS37** | CameraX/Camera2 trên thiết bị OEM cụ thể. | Preview/capture/result hợp lệ, không chỉ emulator mock. |
| **OS38** | Android backup restore ciphertext thiếu Keystore key. | Reauth, không hardcoded fallback và không xóa draft vô ý. |
| **OS39** | AAB Play-like split arm64 trên OS mới. | Native plugins/assets/load ổn ở distributable build. |
| **OS40** | App link verified/domain association thay đổi. | Cold/warm external URL route đúng report/account. |

### 18.5. OS41–OS50: iOS quyền, scenes, UI và install

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS41** | iOS A0 từ OS cũ được nâng iOS mới, giữ Keychain/DB. | Session restore/migration hợp lệ, không mất draft. |
| **OS42** | iOS app rebuild với SDK mới, deployment target giữ. | API availability/linked-on behavior đúng. |
| **OS43** | iOS deployment target tối thiểu, API mới chỉ trong guard. | Old OS không crash missing symbol, fallback usable. |
| **OS44** | iOS PhotosPicker user cancel hoặc limited selection. | Không truy cập ảnh không cấp, có fallback. |
| **OS45** | iOS permission Photos full→limited/denied sau Settings. | App đọc state thật, không dùng quyền cached cũ. |
| **OS46** | iOS location reduced/denied/restricted. | Accuracy/error đúng và manual input khi sản phẩm cho phép. |
| **OS47** | SwiftUI scene inactive→active khi upload pending. | Không enqueue duplicate OP-17, UI refresh đúng. |
| **OS48** | iPad multiwindow: hai scenes cùng report. | Edit conflict/idempotency xử lý đúng, no cross-account view. |
| **OS49** | Dynamic Type rất lớn + VoiceOver + keyboard. | Mọi action quan trọng tappable, focus/labels đúng. |
| **OS50** | TestFlight-like archive device trên iOS mới. | Entitlements/signing/native framework hoạt động, không chỉ simulator. |

### 18.6. OS51–OS60: iOS background, notification và bảo mật

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS51** | BGTask earliestBeginDate đến nhưng OS hoãn. | App không false fail hoặc xoá outbox, không đòi chạy đúng giây. |
| **OS52** | Background URLSession upload file khi OS suspend. | Callback/receipt reconcile theo OS contract/device test. |
| **OS53** | iOS app bị system kill giữa server commit và ACK. | Same OP-17, one business effect, ACK chỉ sau receipt. |
| **OS54** | iOS Low Power Mode, phone locked, token Keychain unavailable. | Deferred/reauth path rõ, không fallback admin key. |
| **OS55** | APNs notification permission denied/Focus on. | Phân biệt accepted/delivered/displayed; UX fallback. |
| **OS56** | Push tap mở app từ cold start sau logout. | Pending route reauth, không bypass report ACL. |
| **OS57** | OS trust store/certificate validation thay đổi. | HTTPS hợp lệ, TLS không bị tắt để né lỗi. |
| **OS58** | Apple Sign In/OIDC browser redirect callback trễ. | `state` và transaction scope đúng, không account confusion. |
| **OS59** | Keychain data restored nhưng user session server revoked. | Client reauth, không coi local token là quyền hiện tại. |
| **OS60** | iOS app update đã đổi Privacy/Info.plist entitlement. | Khai báo/chức năng hợp lý, privacy/Store review theo version. |

### 18.7. OS61–OS70: network, tài nguyên và đa nền tảng

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS61** | Wi-Fi→cellular trong request list. | Retry/fallback an toàn, không render stale response B cho A. |
| **OS62** | API 304 với cached list A sau update. | Dùng body hợp lệ owner A, không cho B dùng A ETag. |
| **OS63** | API trả 401/403/409/429/503. | Reauth/deny/conflict/backoff tương ứng, không loop tất cả như timeout. |
| **OS64** | Slow uplink upload attachment 2 MB. | Pending UI, timeout/backoff hợp lý, no false ACK. |
| **OS65** | Cold TTMC benchmark trên low-end Android OS-NEW. | N/P95/thermal data đúng, no splash-only measurement. |
| **OS66** | iPhone cũ scroll list có thumbnail dưới iOS mới. | Instruments frame/memory data và correct rendered content. |
| **OS67** | App mới trên 120 Hz vs 60 Hz device. | Frame deadlines theo refresh rate, không cứng 16 ms. |
| **OS68** | Flutter camera/location plugin với OS-NEW. | Native permission/result/callback device test, không chỉ widget test. |
| **OS69** | React Native JS runtime/background plugin sau OS update. | Headless/foreground behavior và native resource ownership đúng. |
| **OS70** | KMP shared retry PASS, chưa test iOS platform engine. | Common PASS, iOS device NOT RUN, không claim all OS supported. |

### 18.8. OS71–OS80: release gate, telemetry, rollback

| ID | Tiền điều kiện / thao tác | Expected và evidence |
| --- | --- | --- |
| **OS71** | Chỉ có OS beta tests, final stable release chưa thử. | Không tự công bố production support; mark final NOT RUN. |
| **OS72** | One device model PASS, OEM còn lại chưa thử. | Báo limitation và cohort coverage, không claim universal. |
| **OS73** | Crash-free sessions overall ổn nhưng OS-NEW tệ. | Phân tích riêng exact OS/app/version cohort. |
| **OS74** | P50 startup nhanh hơn nhưng P95 xấu hơn. | Gate đánh giá tail, không chỉ median; phân tích trace. |
| **OS75** | OS-NEW có P0 data loss trong upgrade path. | NO-GO, chặn claim, plan phục hồi dữ liệu. |
| **OS76** | OS-NEW có lỗi UI P3 đã có workaround. | Review limited GO theo risk, không tự gọi blocker. |
| **OS77** | Staged rollout 10% không đủ OS-NEW samples. | Không nâng lên 100% dựa overall rate; cần cohort evidence. |
| **OS78** | Flag tắt attachment upload trên OS-NEW. | Durable outbox còn, UI truthful, không xoá pending data. |
| **OS79** | Stop rollout A1 sau bug, A1 đã được cài. | Backend/feature mitigation và hotfix, không giả binary bị thu hồi. |
| **OS80** | Final release review có unit PASS nhưng device/upgrade NOT RUN. | Document NO-GO hoặc limited decision có owner, residual risk, evidence. |

### 18.9. Mẫu run evidence cho một ca

~~~text
Case ID: OS33
Platform: Android new stable OS (exact build required)
App: A1 distribution-like
Device: specified model/SoC/RAM
Fixture: account A, R-101, D-17, one OP-17
Setup: server fake commits before dropping client ACK
Action: OS kills app process during network uncertainty
Expected: durable outbox OP-17, same idempotency key on retry,
          one server effect, only verified receipt marks ACKED
Actual: [fill after test]
Evidence: sanitized client trace + server operation ledger
Status: PASS / FAIL / NOT RUN
Limit: fake server does not prove actual network radio behavior
~~~

### 18.10. Ma trận chỉ có ý nghĩa khi gắn kết quả thực

Những dòng trên **không phải 80 ca PASS**. Mỗi record cần Actual, OS build, test account, app/dependency versions, CI job/device run ID, artifacts đã scrub và người xác nhận. Nếu một số ca chỉ chạy trên emulator, ghi emulator-only; nếu app không hỗ trợ iPad hoặc location, nêu điều kiện N/A. Giữ fixture từng ca độc lập để không vô tình xem lỗi ở case sau là do OS mới.

## 19. Bài thực hành FieldNotes: đánh giá ứng viên hỗ trợ OS-NEW

### 19.1. Bối cảnh và fixture rõ ràng

FieldNotes đang chuẩn bị app A1 để chạy trên hệ điều hành mới. Ứng dụng cần đọc R-101, tạo D-17, dùng photo picker/camera, hiển thị push, đồng bộ OP-17 và phục hồi sau OS upgrade. **OS-OLD/OS-NEW chỉ là nhãn giả**: người học phải thay bằng phiên bản Android/iOS và build ID thật khi thực nghiệm, không xem các nhãn là thông tin thị trường hiện hành.

| Nhãn | Giá trị giả định | Vai trò |
| --- | --- | --- |
| App A0 | FieldNotes 1.3.0 | Bản phát hành baseline. |
| App A1 | FieldNotes 1.4.0 | Ứng viên sửa compatibility. |
| OS-OLD | Bản stable đã xác nhận trước đây | Control group. |
| OS-NEW | Bản stable mới cần đánh giá | Target group. |
| Android device | `ANDROID-LOW-1` | Thiết bị yếu thử nghiệm, model/OS phải ghi khi chạy. |
| iOS device | `IOS-OLD-1` | iPhone cũ thử nghiệm, model/OS phải ghi khi chạy. |
| Tenant | T-1 | Không có dữ liệu thực. |
| Account A | user-A | Có quyền trên R-101. |
| Account B | user-B | Có quyền trên R-202, không được mở R-101. |
| Report R-101 | title giả “Kiểm tra trạm bơm” | Dữ liệu synthetic. |
| Local draft D-17 | revision 5, owner A | Durable local record. |
| Outbox OP-17 | PENDING_SYNC, owner A, R-101 | Một logical operation, idempotent. |
| Attachment IMG-17 | File ảnh giả 2 MB | Không dùng ảnh người thật. |
| Backend | staging, ledger theo OP-17 | Có thể fake ACK-lost/409/503. |
| Network | offline/online/slow có kiểm chứng | Test từng state độc lập. |
| App build artifacts | Release-like AAB/IPA, commit IDs | Khi thực hiện phải cung cấp hash/build ID. |

Những nhánh A–L sau đây **độc lập**, trừ khi một nhánh ghi timeline T0–Tn. Không cộng request count, số bản nháp, crash count, permission grants hay trạng thái account giữa nhánh này và nhánh khác.

### 19.2. Phần A — Phân biệt các chiều hỗ trợ

Team đề xuất ba thay đổi:

~~~text
Change 1: Build A0 unchanged, test it on OS-NEW.
Change 2: Build A1 with a newer SDK/target behavior, same min OS.
Change 3: Raise Android minSdk or iOS Deployment Target.
~~~

Yêu cầu xác định thay đổi nào kiểm **compatibility của bản cài cũ**, thay đổi nào kiểm **SDK/target migration** và thay đổi nào là **quyết định loại bớt thiết bị cũ**. Nêu ít nhất hai tổ hợp OS/app bắt buộc trong ma trận để không gây regression ngược.

### 19.3. Phần B — Lập ma trận upgrade path

Cho app A0 đã lưu D-17 revision 5, OP-17 PENDING. Hãy thiết kế test cho:

~~~text
B1: A0/OS-OLD -> upgrade OS -> A0/OS-NEW.
B2: B1 -> upgrade app -> A1/OS-NEW.
B3: A0/OS-OLD -> upgrade app -> A1/OS-OLD.
B4: B3 -> upgrade OS -> A1/OS-NEW.
~~~

Đầu ra cần ghi precondition, bất biến dữ liệu/owner/outbox, rollback/data recovery khi migration fail và loại bằng chứng (DB assertions, UI, server ledger). Không tự thử downgrade OS bằng dữ liệu thật.

### 19.4. Phần C — Permission/camera/notification

Người dùng đang trên OS-NEW, app mới, ở **ba scenario độc lập**:

- C1: Android Photo Picker trả URI nhưng user revokes access trước background upload.
- C2: iOS PhotosPicker user cancels; không có ảnh mới.
- C3: Android/iOS notification bị user deny hoặc tắt hiển thị theo OS settings.

Yêu cầu mô tả UI expected, grant/URI lifetime, fallback và điều kiện “đã upload thành công” hợp lệ. Với C3, phân biệt push transport acceptance, OS presentation và deep-link routing, không viết chung là “push failed”.

### 19.5. Phần D — Process death trong OS upgrade

~~~text
D0: A signs in, D-17 local revision 5 committed, OP-17 pending.
D1: app is backgrounded.
D2: OS terminates app process during memory pressure.
D3: app is relaunched offline on OS-NEW.
Expected:
  D-17 revision 5 still readable for account A;
  exactly one OP-17 remains PENDING_SYNC;
  no misleading SERVER_ACKED;
  no unauthorized A data becomes visible under B.
~~~

Hãy nêu vì sao **Activity recreation** không đủ thay process-death test, và những gì phải là durable DB/files/outbox thay vì ViewModel/`remember`/SwiftUI `@State`.

### 19.6. Phần E — Callback muộn khi chuyển tài khoản

~~~text
E0: user A opens R-101, an HTTP request begins.
E1: user A logs out.
E2: user B logs in and opens R-202.
E3: A's old response arrives after account B becomes active.
~~~

Yêu cầu định nghĩa session generation / request owner guard để **không render R-101 trong màn hình B**. Server API của B phải từ chối truy cập R-101; kiểm backend ACL riêng với UI assertion. Nếu app OS-NEW đổi timing, không được xem request A được trả về muộn là lý do bypass quyền.

### 19.7. Phần F — Background upload và lost ACK

~~~text
F0: local D-17 and exactly one OP-17 PENDING.
F1: OS delays worker while app is backgrounded.
F2: worker eventually sends OP-17 with valid session.
F3: server commits and client loses response.
F4: worker retries SAME OP-17 after allowed backoff.
Expected: one business effect, server receipt reconciled,
          no OP-18, local UI ACKED only after verified receipt.
~~~

Yêu cầu xác định **fake scheduler unit test** và **device background-policy test** cần tách thế nào. Không assert deadline cứng khi WorkManager/BGTask không bảo đảm, và không báo “sync success” khi mới gửi xong bytes.

### 19.8. Phần G — Tính percentile và quyết định performance

Một phép thử **giả, độc lập với A–F**, trên cùng thiết bị/fixture và mốc đo TTMC, N=10 mỗi nhánh, đã sắp tăng, đơn vị ms:

~~~text
OS-OLD: 900 920 940 960 980 1000 1020 1050 1100 1180
OS-NEW: 850 870 890 910 950 990 1040 1130 1500 2400
Method: nearest-rank, rank = ceil(p * N), 1-based.
Performance gate: new P95 <= old P95 * 1.20.
~~~

Yêu cầu tính P50/P90/P95 của từng OS, mức % thay đổi P95, kiểm điều kiện gate. Có thể P50 cải thiện nhưng P95 thoái hóa không? Vì sao dữ liệu N=10 chưa đủ để suy production cohort?

### 19.9. Phần H — Tính stability cohort

Scenario **riêng**: phép đo sessions giả, không dùng cùng bộ mẫu G:

~~~text
OS-OLD baseline: 1,000 sessions; 3 sessions crashed.
OS-NEW candidate: 1,000 sessions; 12 sessions crashed.
Stability gate: at least 99.5% crash-free sessions
for the specified OS cohort.
~~~

Yêu cầu tính crash-free sessions và chênh lệch theo **percentage points**, không nhầm với percent relative; giải thích tại sao không thể kết luận crash-free **users** từ sessions count.

### 19.10. Phần I — Độ phủ của staged rollout

Một planning fixture khác:

~~~text
Hypothetical total relevant daily sessions = 2,000.
Staged rollout = 10% of sessions, assuming uniform allocation.
Proportion with OS-NEW in the same population = 5%.
Assume rollout allocation independent of OS version.
~~~

Yêu cầu tính số session thuộc rollout và **số OS-NEW sessions kỳ vọng**, nêu vì sao 10 sessions quá ít để cam kết crash rate của toàn bộ OS-NEW population. “10% rollout” trong thực tế stores có thể phân bổ theo user/install, không theo sessions, nên công thức này **chỉ đúng khi giả định phân bổ trên sessions**.

### 19.11. Phần J — P0 release blocker

Scenario hoàn toàn độc lập:

~~~text
On OS-NEW, after A0 -> OS upgrade -> A1:
  1 out of 5 controlled runs loses durable D-17 after migration.
  Test fixture confirmed D-17 was committed before upgrade.
  Backend shows no remote copy of the missing revision.
~~~

Yêu cầu nêu GO/NO-GO dựa integrity gate, cách giữ forensic evidence không chứa PII, điều cần điều tra (schema transaction, file protection, backup, app/OS upgrade sequencing) và vì sao “chỉ 1/5” không làm mất dữ liệu thành P3.

### 19.12. Phần K — Rollback sau phát hành

Scenario:

~~~text
10:00: A1 distributed to some Android/iOS users.
10:40: OS-NEW cohort shows elevated attachment failures.
11:00: rollout halted for new installations.
11:05: existing A1 installs still on users' devices.
~~~

Yêu cầu thiết kế mitigate: disable nonessential upload pathway only if outbox preserved, backend compatibility, hotfix, user messaging, telemetry by OS build. Tại sao halt rollout **không** tự uninstall A1? Tại sao không yêu cầu người dùng downgrade OS?

### 19.13. Phần L — Báo cáo release gate

Điền theo kết quả test thật hoặc **NOT RUN**:

~~~text
Decision dossier: FIELDNOTES-OS-COMPAT-1
Platform: Android / iOS
OS build IDs / channel / release date:
Device models and minimum OS tested:
App A0/A1 commits, target SDK/deployment target/SDK:
Fixture versions and account/tenant setup:
Upgrade path B1-B4 and data counts:
Permissions/camera/notification/URL tests:
Background/worker/session and receipt tests:
OS-OLD control and OS-NEW candidate performance:
Crash-free cohorts and sample sizes:
P0/P1 known bugs:
Actual automation/device/staging evidence:
Unverified work / exclusions:
Decision GO / LIMITED GO / NO-GO:
Rollback/monitoring owner and decision date:
~~~

Không ghi giả “OS-NEW supports all devices” nếu chỉ có iOS simulator và Android emulator. Cần nêu bug severity, cohort và tình trạng beta/stable.

### 19.14. Đáp án tự đối chiếu — chỉ cho fixture giả

- **A:** Change 1 kiểm binary runtime compatibility của **A0 trên OS-NEW**; Change 2 kiểm SDK/target migration của **A1** và yêu cầu regression trên OS-OLD; Change 3 tăng minimum OS eligibility, là quyết định sản phẩm về thiết bị bị loại. Các tổ hợp cần ít nhất A0/OS-OLD, A0/OS-NEW, A1/OS-NEW, A1/OS-OLD.
- **B:** B1–B4 đều phải giữ D-17 revision 5, đúng owner A, OP-17 còn một entry pending nếu chưa có server receipt; kiểm DB version/attachments/checksum, session reauth khi key restore thất bại. App rollback sau schema migration không phải lúc nào an toàn; dùng recovery/export/forward-fix theo thiết kế.
- **C:** C1 nếu grant URI mất, dùng app-owned durable copy nếu đã tạo hợp lệ hoặc báo cần chọn lại; không tự đọc URI đã bị revoke. C2 hủy picker không tạo ảnh/file/upload. C3 cần tách provider/device/system/user-action stages; app vẫn cho mở báo cáo thủ công và kiểm deep-link ACL khi user tap.
- **D:** Process death cần giết **process thật**, không chỉ recreate Activity/View; D-17 revision 5, một OP-17 PENDING và không false ACK. Data domain bền trong DB/files/outbox, UI chỉ restore IDs/state được phép.
- **E:** Response A phải bị hủy hoặc bỏ qua nếu request owner/session generation khác B; cache/queries phân vùng theo account. Backend riêng rẽ reject token B cho R-101 theo ACL.
- **F:** Fake scheduler kiểm state transitions/backoff/idempotency deterministically; device test đo OS scheduling thực tế, không assert fixed due time. Giữ OP-17, server effect một lần, verified receipt mới ACKED.
- **G:** Nearest-rank N=10: OS-OLD P50 **980 ms**, P90 **1100 ms**, P95 **1180 ms**; OS-NEW P50 **950 ms**, P90 **1500 ms**, P95 **2400 ms**. New P95 vượt allowed **1416 ms**. P95 tăng **(2400−1180)/1180×100 ≈ 103,39%**, vì vậy **performance gate FAIL** dù median giảm 30 ms. N=10 chỉ là minh họa.
- **H:** OS-OLD crash-free = **(1000−3)/1000×100 = 99,7%**; OS-NEW = **(1000−12)/1000×100 = 98,8%**. Chênh **−0,9 percentage points**, OS-NEW không đạt ngưỡng **99,5%**, chưa tính statistical uncertainty/sampling. Không có số unique users.
- **I:** Theo **giả định phân bổ theo sessions và độc lập OS**, rollout có **200 sessions**, OS-NEW kỳ vọng **200×0,05 = 10 sessions**. Đây là expectation, không guaranteed count; không đủ để kết luận broad OS support. Store rollout thường dựa tỷ lệ user/install chứ không phải sample sessions ngẫu nhiên như bài toán này.
- **J:** **NO-GO** vì đã chứng minh mất D-17 sau migration trong test controlled, bất kể chỉ 1/5; phải triage P0, giữ test artifact/DB snapshots sanitized, không deploy fix chưa regression đủ. Không tự xóa DB để “fix”.
- **K:** Halt rollout chỉ ngăn phát bản mới cho thêm một số users, không xóa A1 đã cài; cần feature mitigation an toàn, backend-compatible flow và hotfix. OS downgrade không phải recovery plan thực tế cho người dùng.
- **L:** Nếu chưa có Actual của device/CI/staging, trạng thái tương ứng **NOT RUN**. Các số G–I là bài tập tính, không được chép vào report như production evidence.

### 19.15. Bài bổ sung: quyết định hỗ trợ theo nhánh

Nếu tất cả OS-NEW smoke/UI tests PASS nhưng **nền chỉ chạy sau 30 phút thay vì 5 phút**, chưa chắc là defect nếu OS contract không hứa thời điểm bắt đầu. Test xác định pending outbox bền và workflow có tiến triển khi scheduler cho phép; riêng business có deadline bắt buộc thì phải thiết kế user-visible/foreground API phù hợp hoặc giới hạn claim. Nếu **ACL B cho R-101** hoặc **local draft bị mất**, đây là blocker thực sự không thể “chờ thêm telemetry”.

## 20. Checklist nghiệm thu và runbook khi OS mới gây regression

### 20.1. Checklist về phạm vi hỗ trợ

- [ ] Định nghĩa rõ “app A0 chạy trên OS-NEW”, “app A1 với SDK/target mới” và “nâng OS tối thiểu”.
- [ ] Ghi exact OS release/build, stable/beta channel, app version/commit/packaging.
- [ ] Ghi Android `compileSdk`, `targetSdk`, `minSdk`, Gradle/AndroidX versions.
- [ ] Ghi iOS Xcode/base SDK, deployment target, entitlements, native dependency versions.
- [ ] Kiểm OS release notes **all-apps vs target-specific** và change register.
- [ ] Có control OS-OLD/app A0, và so regression A1 trên OS-OLD.
- [ ] Không quảng bá support toàn bộ device từ một emulator/simulator.
- [ ] Có phê duyệt product nếu loại thiết bị cũ khỏi min OS.
- [ ] Định nghĩa support status, known issues và thời gian hỗ trợ rõ ràng.

### 20.2. Checklist lab và install paths

- [ ] Test trên device yếu/thường/mới thật nếu thuộc cohorts mục tiêu.
- [ ] Test iPhone cũ trên iOS mới và thiết bị Android OEM thực.
- [ ] Test fresh install, app upgrade, OS upgrade và restore theo policy.
- [ ] Test A0→OS-NEW→A1 và A0→A1→OS-NEW nếu cả hai xảy ra ngoài đời.
- [ ] Test minimum supported OS sau toolchain/SDK migration.
- [ ] Ghi permission state, lock state, storage free, background settings.
- [ ] Ghi low-power/thermal/network shaping, cache warm/cold, dataset size.
- [ ] Sử dụng test accounts/synthetic data, không tác động người dùng thật.
- [ ] Cài preview/beta trên dedicated test devices, có reset/backup plan.
- [ ] Teardown/restoration settings giữa các case, tránh contaminated results.

### 20.3. Checklist Android

- [ ] Target-related behavioral changes đã map tới chức năng và test cases.
- [ ] Manifest/permissions đúng use case, không xin broad rights không cần.
- [ ] Photo Picker/SAF/media permissions/URI grants hoạt động khi revoke/restore.
- [ ] Camera/capture/cancel/interrupt tests trên thiết bị thật.
- [ ] Approximate/precise/denied location và manual alternatives đúng.
- [ ] Edge-to-edge/insets/IME/gesture nav/3-button nav không che nút chính.
- [ ] Predictive Back hoặc navigation callbacks không gây mất form hoặc double submit.
- [ ] Activity recreate/process death/app links/push launch khôi phục đúng IDs.
- [ ] WorkManager/background constraints và FGS types theo OS/target đúng.
- [ ] PendingIntent/channel/notification permissions được xử lý rõ.
- [ ] Backup/Keystore/data migration không xóa nháp vô ý.
- [ ] AAB/splits/native libs/profileable release-like build đã kiểm.

### 20.4. Checklist iOS

- [ ] Base SDK mới được test trên iOS mới **và** deployment target tối thiểu.
- [ ] `#available` và fallback paths được test đúng runtime, không chỉ compile.
- [ ] IPA/TestFlight-like distribution, frameworks/signing/entitlements hợp lệ.
- [ ] Info.plist/privacy manifests/required-reason API review theo policy hiện hành.
- [ ] SwiftUI/UIKit scene lifecycle, multiwindow và restoration được kiểm.
- [ ] PhotosPicker/limited Photos/denied/location accuracy xử lý đúng.
- [ ] Keychain/data protection/restore/reinstall và locked device states có evidence.
- [ ] BGTasks/background URLSession test trên device, không assert chạy đúng giây.
- [ ] APNs/Focus/authorization/notification actions được kiểm từng giai đoạn.
- [ ] App/Universal Links/auth callbacks đúng `state`, không route cross-account.
- [ ] Dynamic Type/VoiceOver/safe areas/keyboard đạt accessibility gates.
- [ ] Camera/AVFoundation/orientation/capture interruption được thử trên iPhone thật.

### 20.5. Checklist dữ liệu, network và security

- [ ] D-17/revision/outbox OP-17 bền sau OS upgrade, app upgrade, process death.
- [ ] DB migration không tự dùng destructive fallback đối với nháp có giá trị.
- [ ] Account A/B cache, job và token không trộn sau delayed callbacks.
- [ ] Backend xác minh report/tenant ACL độc lập client.
- [ ] 401/403/409/429/503, timeout và offline khác trạng thái và cách retry.
- [ ] Local commit không bị nhầm server ACK, kể cả upload progress 100%.
- [ ] Idempotent operation ID giữ qua OS kill/server commit/ACK lost.
- [ ] Keychain/Keystore key loss có reauth an toàn, không hardcoded secret fallback.
- [ ] TLS/ATS/cert trust không bị vô hiệu để khắc phục regression.
- [ ] Auth browser redirect/App Links/Universal Links không làm lộ credential.
- [ ] Network/telemetry logs được scrub trước lưu/chia sẻ.
- [ ] Partial failure có đường recovery và trạng thái UI dễ hiểu.

### 20.6. Checklist hiệu năng và công cụ

- [ ] Macrobenchmark/Perfetto hoặc Instruments/XCTest dùng đúng device/cohort.
- [ ] TTMC là **nội dung có ích**, không chỉ splash/skeleton.
- [ ] P50/P90/P95 có N, percentile convention, warm-up, thermal condition.
- [ ] Frame timing theo actual refresh rate, không áp 16 ms cho mọi device.
- [ ] Native/decoded image memory, disk I/O và low-memory process death được đo.
- [ ] Battery Saver/Low Power Mode và thermal không bị bỏ khỏi test report.
- [ ] Emulator/simulator performance được gắn nhãn, không so trực tiếp device thật.
- [ ] Trước/sau có cùng build/OS/network/backend/data hoặc nêu confounders.
- [ ] Performance improvement không bỏ chức năng hay làm sai authorization.

### 20.7. Checklist release gate và vận hành

- [ ] OS01–OS80 có PASS/FAIL/NOT RUN/N/A và evidence theo case.
- [ ] P0 data loss/security/privacy không còn open; P1 được duyệt risk rõ.
- [ ] Có exact final app artifact đã test, không chỉ debug source build.
- [ ] Có phase rollout và OS-specific guardrail metrics/denominator.
- [ ] Không đánh “0 crash” nếu telemetry chưa được gửi/thiếu sample.
- [ ] Có rollback/halt rollout/hotfix/backend mitigation owner và kế hoạch.
- [ ] Feature flags không tự xóa outbox hoặc bypass quyền.
- [ ] App cũ trên OS mới có support/update messaging dù đã ngừng phát bản cũ.
- [ ] Có support communication về model/OS không hỗ trợ, recovery/backup.
- [ ] Release decision được ký nhận GO/LIMITED GO/NO-GO với residual risks.

### 20.8. Runbook: app không khởi động được trên OS-NEW

~~~text
1. Reproduce on exact device+OS build with A0 distribution binary.
2. Confirm same A0 starts on OS-OLD control.
3. Capture startup crash stack, logs and exact binary architectures.
4. Check native plugin/dyld/class loading, SDK API availability.
5. Check App/Activity startup, provider initialization and permissions.
6. Verify new build A1 separately without changing backend simultaneously.
7. Recheck OS-OLD minimum runtime after fix.
8. Block compatibility claim if launch crash persists on supported cohort.
~~~

Đừng sửa crash bằng xóa app/data nếu người dùng đang giữ draft quan trọng; đó có thể che lỗi migration cần sửa.

### 20.9. Runbook: quyền ảnh/vị trí thay đổi

~~~text
1. Identify OS/target/permission history (fresh vs upgraded).
2. Inspect actual permission and precision/limited-media states.
3. Test system picker/SAF/PhotosPicker availability and URI lifetime.
4. Separate user cancel, denied, restricted and lost content grant.
5. Confirm durable attachment file before starting background upload.
6. Provide manual entry/reselect/Settings route as appropriate.
7. Reproduce revoke and relaunch on real device.
8. Check app never requested broader permissions only to bypass issue.
~~~

Không reset quyền và chỉ test nhánh Allow khi sự cố đến từ user từng Deny hoặc partial selection.

### 20.10. Runbook: pending uploads không đồng bộ trên OS mới

~~~text
1. Check local durable outbox and operation owner/session.
2. Determine whether OS legally deferred scheduling.
3. Check network/constraints, token/keychain availability and backend.
4. Confirm worker/task resumed/recovered after process termination.
5. Check server commit/receipt and same idempotency key on retry.
6. Ensure PENDING/AUTH_REQUIRED/CONFLICT UI status is truthful.
7. Test battery saver/Low Power Mode on target device.
8. Fix policy/API use without creating permanent polling or broad privileges.
~~~

Một worker bị trì hoãn có thể hợp lệ; một nháp bị xóa hoặc báo ACKED sai là lỗi correctness không chấp nhận.

### 20.11. Runbook: crash/memory regression trên máy cũ

~~~text
1. Pin exact OS build, device model, app build, cache/data fixture.
2. Compare A0 on OS-OLD vs OS-NEW and A1 on OS-NEW.
3. Capture managed/native/graphics memory and frame/CPU traces.
4. Check full image decoding, camera buffers, DB migration, leaks.
5. Observe thermal/power and storage pressure.
6. Apply one scoped optimization (thumbnail/cache/paging/ownership).
7. Rerun same conditions and correctness checks.
8. Verify offline draft, attachment fidelity, accessibility retained.
~~~

Không kết luận một `deinit`/GC log chứng minh GPU/native buffers không còn leak.

### 20.12. Runbook: lỗi chỉ thấy khi đổi tài khoản sau OS upgrade

~~~text
1. Reproduce with synthetic account A/R-101 and B/R-202.
2. Capture request IDs and session generation, not raw tokens.
3. Verify late callbacks cannot render A data after B login.
4. Inspect cache key, DB owner filtering and background outbox.
5. Test backend B->R-101 access independently and expect denial.
6. Reproduce on both OS-OLD/OS-NEW controls.
7. Fix client isolation and server ACL, not only hide UI.
8. Mark privacy blocker until both layers tested.
~~~

### 20.13. Runbook: staged rollout xấu đi sau một OS patch release

~~~text
1. Determine exact OS patch/build when anomaly started.
2. Segment app-version/OS/device cohorts; inspect denominator.
3. Check telemetry collection delay/sampling and backend deployments.
4. If P0, halt expansion and activate safe mitigation immediately.
5. Preserve outbox/data and don't disable authentication checks.
6. Reproduce patched OS on real target device with A0/A1 controls.
7. Deliver hotfix or backend-compatible workaround.
8. Monitor cohort recovery and update support statement.
~~~

### 20.14. Mười hai câu hỏi chặn phát hành

1. **Bản A0 đang phân phối** đã được thử trên đúng OS mới chưa?
2. Đã tách thay đổi **OS runtime, SDK, target và minimum OS** chưa?
3. Đã chạy đường nâng OS/app **không xóa dữ liệu cũ** chưa?
4. Nháp, outbox và account-bound storage có sống qua process death không?
5. Android/iOS quyền ảnh, vị trí, notification, background có được thử theo trạng thái denied/limited/revoked không?
6. Login/callback/deep link/notification có giữ đúng account/report authorization không?
7. Đã test thiết bị thật cho camera, OS scheduling, memory, push và battery chưa?
8. Bản build phân phối giống production có cùng entitlements/assets/native libraries không?
9. Performance P95, crash rate và background work có bằng chứng theo **OS cohort** không?
10. Test chưa chạy có được ghi NOT RUN, không gộp thành PASS không?
11. Có thể **ngăn mở rộng phân phối** và xử lý các bản đã cài nếu OS mới gây lỗi không?
12. Có đủ evidence/owner/risk review để tuyên bố hỗ trợ hay cần limited GO/NO-GO?

Nếu còn P0 về **mất dữ liệu, rò thông tin, sai tài khoản, giao dịch bị nhân hoặc không thể khôi phục phiên**, không được công bố hỗ trợ rộng chỉ vì startup và vài screenshot đã PASS.

## 21. Nguồn tham khảo, câu hỏi củng cố và kết luận

### 21.1. Android: phiên bản OS, SDK và hành vi tương thích

- [Android Developers — Android releases and API levels](https://developer.android.com/about/versions): điểm vào tài liệu từng release, behavior changes và APIs.
- [Android Developers — Android version compatibility](https://developer.android.com/guide/topics/manifest/uses-sdk-element): `minSdkVersion`, `targetSdkVersion` và ứng dụng.
- [Android Developers — Android API levels](https://developer.android.com/guide/topics/manifest/uses-sdk-element#ApiLevels): giải thích quan hệ API runtime và manifest.
- [Android Developers — App compatibility](https://developer.android.com/guide/app-compatibility): testing and behavior compatibility theo version.
- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle): vòng đời và state restoration.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): media selection và URI handling.
- [Android Developers — Permissions on Android](https://developer.android.com/guide/topics/permissions/overview): runtime grants, rationale, protection levels.
- [Android Developers — App links](https://developer.android.com/training/app-links): verified links, deep-link entry behavior.
- [Android Developers — Background work](https://developer.android.com/develop/background-work/background-tasks): OS task scheduling và constraints.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work, constraints và testing.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo startup/scroll trên thiết bị.
- [Android Developers — Google Play target API requirements](https://developer.android.com/google/play/requirements/target-sdk): yêu cầu target level thay đổi theo thời gian.

**Lưu ý version:** Các thay đổi Android có thể áp cho mọi app hoặc chỉ app nhắm `targetSdk` mới. Khi triển khai, đối chiếu **release notes cho exact OS/API và Play policy tại thời điểm phát hành**. Các ví dụ trong bài không xác nhận số API “mới nhất” hay ngày hiệu lực hiện tại.

### 21.2. Apple: iOS SDK, testing, lifecycle và phát hành

- [Apple Developer — Xcode](https://developer.apple.com/xcode/): toolchain, SDK, Simulator, Instruments và platform build support.
- [Apple Developer — iOS](https://developer.apple.com/ios/): release/SDK information và liên kết tới platform guidance.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): unit/UI/performance testing.
- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui): state, navigation, Scene và view lifecycle APIs.
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit): app/scene lifecycle, UI APIs và compatibility.
- [Apple Developer — PhotosUI](https://developer.apple.com/documentation/photosui): PHPicker/PhotosPicker và media selection.
- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation): authorization và accuracy.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): background task scheduling theo policy.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking và background transfer behavior.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): aggregated diagnostics và app performance metrics.
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/): beta distribution và testing.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): review và privacy/deployment policy theo thời kỳ.

Xcode version, Swift language/runtime availability, deployment target, TestFlight entitlements, privacy manifests và App Store submission requirements có thể thay đổi. **Không dùng link tổng quát để suy một API hay chính sách luôn giống nhau**; xem tài liệu exact framework/version khi thực hiện.

### 21.3. Tài liệu đa nền tảng và bảo mật

- [Flutter — Supported platforms](https://docs.flutter.dev/reference/supported-platforms): phiên bản OS/toolchain hỗ trợ theo Flutter release.
- [Flutter — Integration testing](https://docs.flutter.dev/testing/integration-tests): tests trên thiết bị và emulator.
- [Flutter — Performance profiling](https://docs.flutter.dev/perf/ui-performance): đo frame và hiệu năng Flutter.
- [React Native — Environment setup](https://reactnative.dev/docs/environment-setup): toolchain và platform requirements theo release.
- [React Native — Performance](https://reactnative.dev/docs/performance): JS/native performance và troubleshooting.
- [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html): platform-specific code/targets/testing.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security controls, token/session/storage và backend interaction boundaries.

Nguồn được đưa để người học **tra cứu tài liệu chính thức** khi thực hiện công việc thật. Trong lượt viết STEP 4 này **không duyệt web, không chạy lệnh thiết bị/CI hoặc thử nghiệm SDK**; vì vậy không có dữ liệu thực tế để xác nhận tất cả link/API phù hợp với một cấu hình dự án cụ thể.

### 21.4. Mười bốn câu hỏi tự kiểm tra

1. **Tại sao A0 chạy trên OS-NEW không chứng minh nâng targetSdk an toàn?** Hai dạng thay đổi behavior khác nhau; nâng target có thể bật các hạn chế mới.
2. **`compileSdk` khác `minSdk` như thế nào?** Một cái là SDK biên dịch, một cái là runtime tối thiểu được công bố; compilation không bảo đảm API mới chạy trên OS cũ.
3. **Xcode SDK mới buộc tăng deployment target không?** Không tự động; cần xem toolchain/framework constraints và product decision.
4. **Vì sao test OS upgrade cần giữ bản nháp cũ?** Fresh install bỏ qua data/permission/key/history path thực của users.
5. **Có thể coi Activity recreate là test OS process death không?** Không; process death cần phục hồi durable state, không dựa ViewModel.
6. **Một app có runtime notification permission là sẽ hiển thị push?** Không; user settings, channel, Focus, provider/device delivery khác nhau.
7. **WorkManager và BGTaskScheduler chạy đúng một mốc giờ đã chọn?** Không có cam kết tổng quát; phải test eventual semantics và giữ outbox bền.
8. **Android Keystore và iOS Keychain có migrate mọi secret qua backup không?** Không thể mặc định; key material/backup/accessibility policies khác nhau.
9. **Một P50 tốt hơn có thể đi kèm P95 xấu đi?** Có. Ví dụ fixture G: P50 950 vs 980 ms nhưng P95 2400 vs 1180 ms.
10. **Crash-free 98,8% trên 1.000 sessions chứng minh 98,8% users crash-free?** Không; user có thể tạo nhiều sessions.
11. **Tại sao phải kiểm A/B account khi OS mới?** Callback timing/session restoration có thể làm hiển thị data của actor cũ, server ACL vẫn phải được kiểm.
12. **Một unit test Flutter/KMP PASS có chứng minh plugin camera native hoạt động?** Không; cần OS/device integration.
13. **Tại sao dừng staged rollout không phải rollback toàn bộ?** Bản đã cài vẫn ở trên thiết bị; cần feature/backend mitigation và hotfix.
14. **Khi nào có thể công bố supported?** Khi cohort/device/OS build tương ứng đạt correctness, security, UX, stability/telemetry gates có Actual và còn rủi ro đã được duyệt.

### 21.5. Cây quyết định cho một báo cáo “OS mới bị lỗi”

~~~text
Report: "FieldNotes broke on the new Android/iOS version"
  |
  +-- Reproduces with unchanged App A0 on OS-NEW?
  |     -> Compare A0/OS-OLD and capture platform/system trace.
  |
  +-- Only after rebuilding with newer target/SDK?
  |     -> Check target-specific behavior, SDK linkage, API guards.
  |
  +-- Only after app/OS upgrade with old stored data?
  |     -> DB migration, permission history, backup/secure key restore.
  |
  +-- Only permission denied/partial or camera/photo picker?
  |     -> Actual OS authorization, picker/URI lifetime, fallback.
  |
  +-- Only background/offline or after process termination?
  |     -> Durable outbox, OS task scheduling, auth, idempotency.
  |
  +-- Only deep link/notification/account switch?
  |     -> Scene/Activity restore, login callback, owner ACL.
  |
  +-- Only one device or performance cohort?
  |     -> Memory/thermal/graphics/native plugins, SLO trace.
  |
  +-- Appears only during live rollout?
        -> Segment exact OS build, app version, cohort + backend,
           halt when P0, preserve user data, ship safe mitigation.

For every path:
  record baseline + exact build + reproduction + Actual + evidence
  -> fix one scoped issue
  -> rerun OS-NEW and OS-OLD regressions
  -> review rollout/rollback and communicate support status.
~~~

### 21.6. Mười nhầm lẫn cần tránh

~~~text
"Installed on OS-NEW" == fully supported                    -> FALSE.
"compileSdk raised" == app is target behavior compatible    -> FALSE.
"Xcode builds" == iPhone distribution runs correctly       -> FALSE.
"Fresh install passed" == upgrade path/data migration safe  -> FALSE.
"Emulator passed" == hardware background/camera passed      -> FALSE.
"Permission prompt appeared" == feature authorization valid -> FALSE.
"Worker didn't run in 1 minute" == scheduler broken         -> FALSE.
"Upload bytes sent" == backend verified ACK                 -> FALSE.
"Overall crash rate okay" == every OS cohort okay           -> FALSE.
"Rollout halted" == all installed binaries were reverted   -> FALSE.
~~~

Mỗi mệnh đề sai vì thiếu ranh giới trạng thái hoặc bằng chứng, dù trong một tình huống cụ thể kết quả có thể tình cờ trùng nhau.

### 21.7. Kết luận

**Kiểm thử ứng dụng trên phiên bản hệ điều hành mới trước khi mở rộng hỗ trợ** là công việc kiểm soát thay đổi, không chỉ là nhấn Run trên simulator. Bước đầu phải phân biệt **bản app đang phân phối chạy trên OS mới, bản app build bằng SDK/target mới, và quyết định thay đổi OS tối thiểu**. Từ release notes, lập impact register, chọn device/OS cohort, kiểm đúng thứ tự nâng cấp, permission history, lifecycle và trạng thái dữ liệu.

Với Android, kiểm **target/compile/min SDK**, Activity/Compose/Views, Photo Picker/URI, edge-to-edge/Back, WorkManager và notification policies trên thiết bị phù hợp. Với iOS, kiểm **Xcode SDK/deployment target**, SwiftUI/UIKit scenes, Photos/Keychain, BackgroundTasks/URLSession và APNs/Focus theo phiên bản. Flutter, React Native và KMP cần test cả **plugin native/platform adapters**, không chỉ code chia sẻ. Ở cả hai OS, **nháp bền, idempotent upload, quyền A/B, TLS và khả năng phục hồi** là điều kiện không được hy sinh để giải quyết lỗi compatibility.

Ma trận **OS01–OS80** và bài tập FieldNotes cho người học cách tạo **case độc lập với trạng thái, kết quả mong đợi, Actual và evidence**, tính các chỉ số cohort, và đưa ra GO/NO-GO minh bạch. Phát hành theo giai đoạn và giám sát **OS-specific crash, latency, sync và privacy guardrails** giảm rủi ro nhưng không thay kiểm tra thiết bị và dữ liệu nâng cấp trước đó. Khi chưa đủ bằng chứng, cần báo rõ **NOT RUN/known issues/limited support**; một cam kết hỗ trợ đáng tin là cam kết có **phạm vi, điều kiện, người chịu trách nhiệm và kế hoạch khôi phục**.
