# Lựa chọn phần chạy trên emulator, simulator và thiết bị thật

Khi kiểm thử ứng dụng di động, câu hỏi quan trọng không chỉ là “test này có chạy được không?” mà còn là **“kết quả trên môi trường này chứng minh được điều gì, và chưa chứng minh được điều gì?”** Một bài test đăng nhập có thể chạy rất nhanh trong Android Emulator; một bài test điều hướng SwiftUI có thể chạy trên iOS Simulator; nhưng một ca đo tiêu thụ pin khi GPS và camera hoạt động, đánh giá chất lượng ảnh, hoặc hành vi OS tự khởi chạy tác vụ nền phải được xác nhận trên **thiết bị vật lý** trong điều kiện phù hợp. Cũng có những quy tắc nghiệp vụ tốt nhất nên test bằng **unit test không cần máy ảo**, thay vì phải khởi động cả ứng dụng.

Bài này thuộc chương **Chiến lược kiểm thử** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS gốc, làm việc với SDK, vòng đời, quyền, offline storage, background work và đánh giá lựa chọn đa nền tảng. Chủ đề cụ thể là **lựa chọn phần chạy trên Android Emulator, Apple Simulator và thiết bị thật** theo rủi ro, mức độ trung thực của môi trường (*fidelity*), tốc độ phản hồi, chi phí và mục tiêu phát hành. Không có chỉ thị bổ sung trong `SPECIAL_NOTE`.

Ví dụ xuyên suốt là app giả định **FieldNotes**: ghi chú khảo sát có thể hoạt động offline, đính ảnh, ghi vị trí khi user cho phép, đồng bộ bằng tác vụ nền và đăng nhập nhiều tài khoản. Để học và kiểm thử, dùng dữ liệu tổng hợp `NOTE-204`, `PHOTO-204`, account `test-A`/`test-B`, **không phải dữ liệu thực hoặc PRACTICE_CONTEXT được giao**. Một số thời gian, số lượng test và ngân sách ở các phần sau là **mục tiêu minh họa của đội dự án**, không phải SLA do Android/Apple/CI cam kết.

> **Quy tắc cốt lõi:** Đặt mỗi rủi ro vào **môi trường rẻ nhất có thể tạo bằng chứng đáng tin**, rồi thêm thiết bị thật cho những đặc tính mà trình giả lập không thể tái tạo. **Pass trong máy ảo không đồng nghĩa pass trên thiết bị thật; fail trong máy ảo cũng chưa chắc là lỗi ứng dụng.**

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt **unit test không có thiết bị**, Android Emulator/AVD, Apple iOS Simulator và Android/iOS **thiết bị vật lý**.
2. Nêu giới hạn **CPU/GPU, chipset, camera, microphone, GPS, IMU, biometrics, NFC/BLE, mạng di động, pin, nhiệt và background execution** của từng môi trường.
3. Không nhầm **Android Emulator** với **iOS Simulator**: hai công cụ chạy các nền tảng khác nhau, không được coi là hai tên thay thế cho cùng một mô hình.
4. Chọn nơi chạy logic/domain tests, component/UI tests, integration, end-to-end, security, accessibility, performance, energy và hardware tests.
5. Phân biệt test **giả lập một trạng thái** với việc kiểm chứng thiết bị thật **phản ứng trước trạng thái đó**.
6. Thiết kế test matrix có các cột **mục tiêu, môi trường, bằng chứng, giới hạn, mức ưu tiên, tần suất và người chịu trách nhiệm**.
7. Tổ chức Android local unit tests (`src/test`), instrumented tests (`src/androidTest`), Compose UI tests và Gradle build-managed devices.
8. Hiểu lợi ích và hạn chế của Android Emulator Extended Controls, managed virtual devices/ATD, và phòng lab thiết bị thật như Firebase Test Lab.
9. Tổ chức iOS unit tests, SwiftUI/XCTest/XCUITest và chạy test trên Simulator/thiết bị thật bằng Xcode schemes, test plans hoặc `xcodebuild`.
10. Chọn đúng phương pháp kiểm quyền, camera, vị trí, cảm biến, Bluetooth, push notifications, StoreKit/Billing, share extensions và tác vụ nền.
11. Biết vì sao **startup/jank/thermal/battery** không được đánh giá bằng một số đo duy nhất từ emulator/simulator.
12. Thiết kế dữ liệu kiểm thử có thể reset, tài khoản sandbox, fake server, fake clock, network controls và xác minh idempotency.
13. Xử lý test flaky do timeout/synchronization/lifecycle, không che lỗi bằng `Thread.sleep` hoặc tăng timeout vô hạn.
14. Ưu tiên một **tập thiết bị đại diện dựa vào phân bố người dùng/rủi ro**, thay vì chọn một máy mới nhất rồi tuyên bố đã bao phủ toàn bộ Android/iOS.
15. Phân bổ các tầng kiểm thử giữa PR, nightly, release candidate và kiểm thử thủ công chuyên biệt một cách có thể giải thích.
16. Thực hành lập ma trận và trả lời bài tập FieldNotes về offline sync, process death, ảnh, GPS, đăng nhập và pin yếu.

## 2. Từ điển: bốn loại môi trường và một ngộ nhận

| Môi trường | Ví dụ | Chạy code nào? | Điểm mạnh | Không chứng minh được |
| --- | --- | --- | --- | --- |
| **Host unit test** | JUnit trên JVM, Swift Testing/XCTest chạy host khi thích hợp | Logic không/ít phụ thuộc OS | Rất nhanh, deterministic, dễ giả lập lỗi | Không chứng minh Android/iOS OS components hoạt động |
| **Android Emulator** | AVD với system image/API, launcher, có thể Google Play services | Android app/instrumented APK trên Android ảo | Đa API, state controls, tự động hóa, debug | Chipset/OEM radio, hiệu năng/pin/camera thực |
| **Apple Simulator** | iPhone/iPad simulated runtime trong Xcode | App xây cho simulator runtime | Đa screen/OS, debug, XCTest UI, network/location simulation | Mọi phần cứng và thời gian/pin hiệu năng iPhone/iPad thật |
| **Thiết bị thật** | Android phone/tablet/foldable, iPhone/iPad | App chạy trên CPU/OS/hardware đích | Radio/camera/sensors/thermal/OEM/power thực | Không tự đảm bảo tái lập mọi lỗi nếu test thiết kế kém |

**Lưu ý:** “UI test” không nhất thiết đồng nghĩa “test trên điện thoại thật”; một UI test có thể chạy trên Android Emulator hoặc iOS Simulator. Ngược lại, một integration test có thể cần thiết bị thật nếu phụ thuộc NFC/biometric hardware hoặc một entitlement chỉ hiện trong môi trường vật lý.

### 2.1. Emulator và Simulator không hoán đổi thuật ngữ

- **Android Emulator** chạy môi trường Android ảo trên máy chủ, với Android system images, có thể mô phỏng các thiết bị, input và cảm biến. Kiến trúc/ABI của system image, Google APIs/Play Store image và GPU backend ảnh hưởng kết quả.
- **Apple Simulator** chạy simulated Apple platform runtime trên macOS, build cho simulator architecture/runtime. Nó **không phải** bản iPhone OS với toàn bộ hardware/firmware/secure enclave và mobile radio thật.
- **Thiết bị thật** có OS build, phần cứng, firmware, thermal/power, modem, secure storage và các giới hạn đặc thù của model, carrier, manufacturer.

### 2.2. Hai loại “có thể test” phải tách

1. **Functional simulation:** có thể khiến API trả trạng thái mong muốn (ví dụ vân tay “thành công”, GPS tới tọa độ X, pin còn 5%).
2. **Physical validation:** chứng minh hệ thống vận hành với phần cứng/thế giới thật (sensor noise, camera image quality, real carrier handover, background scheduling theo pin/nhiệt, crash lúc kill).

Android Emulator có mô phỏng fingerprint, vị trí, battery và virtual sensors. Điều đó **không** chứng minh được chất lượng cảm biến/hệ thống bảo mật vật lý. Tương tự, Simulator có thể mô phỏng một push theo cơ chế hỗ trợ, nhưng không chứng minh cả pipeline token/APNs/provider, notification permissions, relaunch và production delivery trên một iPhone thật.

Nguồn chính: [Android Emulator Extended Controls](https://developer.android.com/studio/run/emulator-extended-controls), [Apple — Running apps on simulated or physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices).

## 3. Test level không đồng nhất với loại thiết bị

Để chọn nơi chạy, trước hết phân tích **đối tượng đang được kiểm**:

~~~mermaid
flowchart TD
    S["Một yêu cầu kiểm thử"] --> D{"Phụ thuộc Android/iOS runtime?"}
    D -->|Không| U["Host unit test: pure domain logic"]
    D -->|Có| H{"Phụ thuộc hardware/OS-in-the-wild?"}
    H -->|Không| V["Emulator / Simulator + SDK integration"]
    H -->|Có| R["Physical device validation"]
    V --> C{"Rủi ro cao hoặc release critical?"}
    C -->|Có| R
    C -->|Không| CI["Automated CI result"]
    R --> EV["Lưu bằng chứng thiết bị/OS/network/build"]
    U --> EV
    CI --> EV
~~~

### 3.1. Bốn lớp kiểm thử ứng dụng

| Lớp | Ví dụ | Nơi chạy đầu tiên | Lý do |
| --- | --- | --- | --- |
| **L0 — Pure/domain** | Tính pending count, quyền lưu offline, idempotency | Host unit tests | Rẻ, deterministic |
| **L1 — OS integration** | Room/SQLite schema, DataStore, Keychain wrapper, URLSession client, Activity lifecycle | Emulator/Simulator | Cần runtime, chưa nhất thiết cần hardware |
| **L2 — UI/critical flow** | Navigation, accessibility semantics, login form, share input, restore state | Emulator/Simulator đầu tiên | Tự động hóa được nhiều OS/screens |
| **L3 — Physical/operational** | Ảnh thật, GPS noise, Bluetooth, battery drain, power-save, performance release | **Thiết bị thật** | Không thể chứng minh bằng host ảo |

Một flow có thể cần **hai lớp trở lên**. Chẳng hạn camera: parser JPEG/EXIF (L0), permission and ActivityResult/AVCaptureSession state (L1/L2), focus/low light/photo orientation trên phần cứng thật (L3).

### 3.2. Tăng mức tin cậy theo câu hỏi

Tại sao UI chuyển tab sai? → Simulator/Emulator đủ để reproduce ban đầu. Tại sao app nóng khi chụp 100 ảnh? → Thiết bị thật và thermal trace. Tại sao WorkManager lặp request khi timeout? → Unit fake clock/network + instrumented integration, thêm máy thật cho background policy. Tại sao app rớt frame trên một thiết bị giá rẻ? → **Đúng model thật** hoặc model tương đương đáng tin; emulator trên laptop mạnh không có giá trị benchmark cuối.

## 4. Năm tiêu chí quyết định nơi chạy

Không chọn môi trường chỉ theo “test chạy nhanh”. Chấm mỗi ca theo năm trục:

| Tiêu chí | Câu hỏi | Gợi ý |
| --- | --- | --- |
| **Fidelity** | Có cần hardware/OS thực để kết luận? | Camera/thermal/Secure Enclave/BLE → physical |
| **Determinism** | Có cần replay đúng lỗi 100 lần? | Fake clock/network + emulator/simulator |
| **Speed/feedback** | Có cần trả kết quả mỗi PR? | Unit đầu tiên, virtual smoke |
| **Coverage** | Cần bao nhiêu API levels/OS versions/screens? | Virtual matrix rộng + physical representative |
| **Cost/maintainability** | Thiết bị/lab/CI có ổn định và khả dụng? | Targeted release device tests |

**Không có công thức trọng số chung** cho mọi dự án. App đọc báo có ít yêu cầu camera/BLE hơn app y tế hoặc thiết bị đo. Dữ liệu người dùng, deadline phát hành, device market share và pháp luật là input cho ma trận.

### 4.1. Thang đánh giá “mức bằng chứng”

- **E0 — Logic only:** pure function đúng với test fixture.
- **E1 — Simulated OS:** code tương tác OS giả lập đúng với trạng thái nhân tạo.
- **E2 — Physical functional:** hoạt động đúng trên thiết bị thật và cấu hình đã đo.
- **E3 — Physical operational:** có đo pin, frame time, crash, network/hardware trong thời gian/điều kiện representative.
- **E4 — Production observation:** telemetry/rollout/monitoring cho các device models thật của người dùng.

Ví dụ “GPS parser pass E0” không thể được báo cáo như “định vị ổn định trên mọi điện thoại” (E3/E4). Tương tự “XCUITest pass trên Simulator E1” không chứng minh APNs notifications production được giao trong mọi điều kiện.

### 4.2. Ma trận chọn nhanh

| Tính năng / câu hỏi | Host unit | Android Emulator | iOS Simulator | Thiết bị thật |
| --- | --- | --- | --- | --- |
| Reducer và validation thuần | **Chính** | Bổ sung integration | Bổ sung integration | Chỉ smoke |
| UI layout/navigation | Test view model | **Chính Android** | **Chính iOS** | Regression critical |
| Room/Core Data persistence | Mapper/query test | **Chính Android** | **Chính iOS** | Reboot/lock cases |
| HTTP error/retry logic | **Fake network chính** | Network client integration | URLSession integration | Carrier/handover |
| Rotation/state restoration | State reducer | Activity/process tests | Scene/termination tests | Thêm kill/low-memory |
| Quyền camera | Permission state tests | OS dialog/flow nếu supported | OS flow/availability | **Sensor hardware chính** |
| Ảnh low light/autofocus/AR | Image algorithms thuần | Simulated samples | Limited/simulated | **Bắt buộc physical** |
| GPS movement | Location smoothing thuần | Route simulation | Location simulation | **RF/environment chính** |
| Biometric flow | Policy tests | Simulated success/fail | Simulated auth nếu supported | **Security/hardware chính** |
| BLE/NFC/accessory | Protocol parser | Fake adapters | Fake adapters | **Device+accessory bắt buộc** |
| Background scheduler | Eligibility tests | Worker/job integration | Task handler integration | **Real scheduling cần physical** |
| App startup/Jank | N/A | Debug tín hiệu thô | Debug tín hiệu thô | **Performance verdict** |
| Battery/thermal | Policy | Simulated battery flags | State simulations khi supported | **Battery verdict** |
| Store purchase | Product/entitlement fake | Play test flow theo image/config | StoreKit Testing | **Store sandbox/device E2E** |
| Push notification | Payload parser | Push/emulation nếu support | Local simulation; sandbox APNs tùy host/OS | **Production-like APNs/FCM path** |
| Accessibility labels | Semantic unit | TalkBack integration | VoiceOver integration | **Assistive tech physical QA** |
| OEM-specific behavior | N/A | Generic image không đủ | N/A | **Đúng model/OEM** |

“Chính” ở đây là **môi trường ưu tiên cho vòng đầu**, không phải chỉ được chạy ở đó. Với feature critical, cùng một đường đi có thể được kiểm ở E0, E1 và E2/E3.

## 5. Những điều môi trường ảo kiểm rất tốt

Nhiều lỗi **tốt hơn nên được bắt sớm bằng môi trường ảo**, không đốt chi phí thiết bị thật:

1. API level/OS version compatibility; thay screen size/locale/font scale.
2. Empty/loading/error states từ fake repository.
3. Form validation, navigation, lifecycle UI cơ bản, back behavior.
4. Offline cached state khi **cắt network giả lập**.
5. REST client parsing, timeout, HTTP 401/409/429/500 qua mock server.
6. Geofencing/business rules khi route/location được cấp từ fake provider.
7. User permission denied/allowed qua API/test harness, khi trình giả lập hỗ trợ.
8. Crash-free app startup, fatal exception từ các code paths, migration smoke.
9. Compose/SwiftUI semantic tree và basic accessibility labels.
10. Record/replay deterministic user flows với mock data.
11. RTL, dark mode, accessibility font sizes, tablet/foldable window sizes khi host hỗ trợ.
12. Đa phiên bản OS để phát hiện API unavailable trước release.

**Không phải mọi tính năng đều hỗ trợ trên mọi image/runtime.** Android AVD image có/không Google Play/Google APIs; Apple Simulator device/runtime khác nhau về simulated capabilities. Nếu cần API không hiện, hỏi capability trước rồi chuyển test sang thiết bị thật thay vì gán lỗi cho app.

## 6. Những điều phải dành ngân sách cho thiết bị thật

| Nhóm | Tại sao virtual không đủ? | Bằng chứng physical nên lưu |
| --- | --- | --- |
| Camera optics | Focus, noise, exposure, OIS, HDR, multi-camera/HEIF | Real sample files + metadata + capture duration |
| Microphone/speaker | Acoustic environment, route, volume, echo, Bluetooth audio | Recording quality + audio route traces |
| GNSS/location | Sky view, urban canyon, radio/Wi-Fi positioning, power | Accuracy distributions/tracks, consent |
| NFC/BLE/accessories | RF stack, pairing, reconnect, vendor firmware | Model/peripheral/firmware log |
| Biometrics/secure hardware | Sensor/TEE/Secure Enclave, enrollment, lockout | Secure flow behavior, no biometric data saved |
| Mobile radio | 4G/5G transitions, captive portals, weak signal, roaming | Actual transport and handover observations |
| Doze/power policy | OEM app standby/battery optimization, OS discretionary scheduling | Delay distribution, stop/retry outcomes |
| Energy/thermal | Device power supply, clock throttling, heat | Battery and thermal measurements over comparable workloads |
| Performance | CPU/GPU/refresh rate/storage latency/device memory | Release build startup/frame/memory on target models |
| OEM/skin | Notification shade, file pickers, task killers, widgets | Model+OS/build+manufacturer |
| Install/signing | Provisioning, APK/AAB splits, App Store TestFlight, app extension entitlements | Release-like artifacts and logs |
| Security/privacy | Hardware-backed keys, lockscreen, actual biometric entry | Auth/lock/unlock/reboot scenarios |
| Accessibility in use | Screen readers, gestures, device ergonomics | Manual QA with users/assistive tech |

### 6.1. “Physical” vẫn cần chất lượng thiết kế test

Chạy một lần trên iPhone cao cấp không đại diện cho thiết bị Android giá rẻ; hai thiết bị thật cũng chưa đủ để kết luận toàn bộ thị trường. Chọn từ **phân bố người dùng, OS versions, screen classes, RAM tiers, OEMs, feature requirements** và crash/ANR telemetry. Nếu chưa có analytics, dùng market/device matrix giả định có ghi chú nguồn/độ không chắc chắn, rồi hiệu chỉnh sau release.

### 6.2. Điểm kết luận quan trọng cho hiệu năng

Android chính thức khuyến nghị **benchmark trên thiết bị vật lý**; emulator chia sẻ tài nguyên với host và có thể cho số liệu sai. Apple cũng nêu Simulator không tái tạo hiệu năng/feature thật, cần chạy app trên physical devices. Không dùng emulator ảo nhanh để kết luận startup ≤X ms trên điện thoại người dùng.

Nguồn: [Android performance testing](https://developer.android.com/training/testing/instrumented-tests/performance), [Apple — Running app on simulated or physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices).

## 7. Android Emulator: tạo AVD phù hợp mục tiêu

AVD cấu hình **device profile, system image/ABI/API, screen, memory, graphics và khả năng dịch vụ**. Thiết kế tối thiểu:

| AVD | Mục đích | Cần lưu |
| --- | --- | --- |
| Phone-small / API thấp nhất được hỗ trợ | Compatibility/back behavior | API, image type, density |
| Phone-medium / API phổ biến | PR instrumented/UI smoke | Locale, orientation, target SDK |
| Phone-latest stable | Permission/behavior mới | API, Google APIs/Play image |
| Tablet/large screen | Adaptive UI/multicolumn | Window size, fold posture nếu supported |
| Foldable profile | Responsive/hinge/window states | Profile, posture, version |
| Google Play image | Flow phụ thuộc Play services/store | Có Play Store app và đúng account test |
| Automated Test Device image | CI UI logic/resource optimized | Không dùng để đo render fidelity/performance |

### 7.1. Google Play image không giống AOSP image

Một AVD dùng system image thuần AOSP có thể thiếu Google Play services hoặc Play Store. Nếu app dùng Firebase Cloud Messaging, Google Sign-In, Billing, Maps SDK hay API liên quan Play, phải **chọn image có capability phù hợp** và phân loại thành công/không hỗ trợ chính xác. Ngược lại, nếu app yêu cầu chạy trên thiết bị **không GMS**, cần thêm AOSP/no-GMS test, không dùng Play image làm giả định cho mọi máy Android.

### 7.2. Không giả định AVD profile = device model vật lý

Chọn virtual profile mang nhãn “Pixel” không tái tạo đúng camera module, modem, GPU thermal, bộ nhớ flash, OEM launcher hoặc tốc độ CPU của chiếc máy thật. Nó hữu ích để test screen dimensions/API compatibility, **không để benchmark hardware fidelity**.

### 7.3. Reset sạch và kiểm environment drift

- Test mới cần seed data rõ; wipe/restore AVD hoặc Android Test Orchestrator khi cần isolation.
- Lưu emulator version, API image, ABI, locale, timezone, fonts, screen density, Google Play services version và host OS.
- Đừng dùng một AVD developer đã login 20 accounts/cấp quyền vô hạn làm môi trường CI.
- Đảm bảo emulator image cập nhật theo nhịp CI có kiểm soát; nâng phiên bản image phải là một thay đổi được test, không âm thầm gây flaky trong PR.

## 8. Android Emulator Extended Controls: giả lập đúng loại trạng thái

Android Emulator cung cấp Extended Controls cho **Location (single points/routes), Battery, Virtual Sensors, Cellular, Camera, Fingerprint** và nhiều thành phần tùy phiên bản. Bài học quan trọng là **đây là công cụ tạo input có thể tái lập**, không phải mô phỏng toàn bộ phần cứng thật.

~~~text
Example: NOTE-204 offline draft
  t0 Android Emulator: Wi-Fi/network disconnected
  t1 User edits note, save succeeds locally
  t2 Fake server records no upload
  t3 Emulator network restored
  t4 WorkManager becomes eligible; job may be scheduled
  t5 Test verifies eventual server ACK via fake backend

Outcome proved: local save, retry and OS-integrated wiring.
NOT proved: real 4G handover or battery consumption.
~~~

### 8.1. Vị trí và cảm biến

Có thể phát một location fix hoặc route/path, đổi device pose và sensor outputs (acceleration/gyro/proximity theo cấu hình). Test được navigation/filtering và phương thức xử lý callback; **không đo multipath, GPS cold fix, indoor uncertainty hoặc power draw**. Nếu test chỉ cần “người dùng chọn tọa độ X, app format địa chỉ đúng”, không cần device thật. Nếu hứa độ chính xác vị trí ngoài đường, physical field trial bắt buộc.

### 8.2. Pin và nguồn điện

Emulator có thể chỉnh charge level, charging status và battery properties để test UI/policy. Nhưng battery percentage giả không cho phép kết luận “app chỉ tốn 2% pin sau 1 giờ” hoặc “thermal throttling sẽ xảy ra đúng lúc”; cần physical device và phép đo có chuẩn.

### 8.3. Vân tay

Emulator có thể mô phỏng fingerprint accept/reject và kiểm luồng `BiometricPrompt`/error handling ở mức UI; không thay secure enrollment, hardware-backed key attestation, lockout semantics và usability trên sensor thật. Test business authorization vẫn phải kiểm backend, không coi biometric success là đủ để cấp quyền server.

### 8.4. Camera và micro

Android Emulator có thể dùng scene/host webcam/input giả lập tùy cấu hình; nó kiểm được flow preview/capture và permissions **trong phạm vi API được hỗ trợ**. Nó không đánh giá noise/autofocus/HDR/multi-camera và acoustic conditions thật. Nếu app xử lý OCR/EXIF, dùng corpus ảnh kiểm thử riêng, sau đó test ảnh chụp từ device.

Nguồn: [Extended Controls](https://developer.android.com/studio/run/emulator-extended-controls), [Emulator Console](https://developer.android.com/studio/run/emulator-console).

## 9. Android: phần phải chuyển sang thiết bị thật

### 9.1. OEM, background restrictions và process death

Android là một nền tảng nhiều hãng. Hai máy cùng API level có thể khác thermal management, battery restrictions, file picker, permission UX, task scheduling và launcher/widget host. **Android Emulator không tái tạo đầy đủ OEM firmware.**

Với upload ảnh đã lưu local, cần kiểm:

- User mở app, chụp ảnh, lưu vào app-private durable storage và outbox.
- User tắt màn hình/chuyển app; kiểm worker được OS cấp cơ hội khi đủ constraints.
- App process bị OS kill (khác user force-stop); khi app được phép chạy lại, operation được phục hồi.
- User đổi Wi-Fi↔4G, Data Saver/battery saver và trạng thái sạc.
- Device reboot và first unlock; kiểm credential-encrypted storage/protected data.
- Một thiết bị giá rẻ hoặc OEM có chế độ hạn chế chạy nền nghiêm ngặt.
- User force-stop app: không hứa WorkManager tự chạy ngay, cần recovery khi user mở lại.

**Không dùng `adb shell am force-stop` làm phép thử tương đương “OS giết process vì thiếu RAM”.** Force-stop có semantics khác process death bình thường. Phải đặt tên đúng điều kiện test.

### 9.2. Biometrics và hardware-backed security

- `BiometricPrompt` success/failure có thể mô phỏng ban đầu.
- Với `Android Keystore` hardware-backed/StrongBox, key attestation, enrollment invalidation, lockout, boot/unlock, cần physical device hỗ trợ. **Không giả định mọi device đều có StrongBox.**
- Khi feature unavailable, test fallback hoặc mark unsupported đúng, không báo app fail do thiết bị thiếu hardware.
- Security tests tránh đưa raw key material hoặc biometric data vào logs/screenshots.

### 9.3. Camera, media và OEM

Camera2/CameraX có thể kiểm API wiring và permissions bằng emulator/canned media. Nhưng encode video, FPS, focus, multi-camera, camera interruption, CPU/GPU thermal và audio pickup phải kiểm trên physical hardware. Cần nhiều chipset/OS tiers, không chỉ flagship.

### 9.4. Google Play Services

Một app dùng Google Billing/Maps/FCM cần kiểm service config trên AVD có Play Store **và** physical GMS device. Nếu sản phẩm phải hỗ trợ no-GMS/AOSP, thêm thiết bị/hệ điều hành tương ứng; không lấy Play AVD làm đại diện mọi Android.

## 10. Android: logic unit test thuần không cần AVD

Tách quy tắc FieldNotes: ảnh chỉ được sync khi **unmetered và đang sạc**, text chỉ cần network connected và tài khoản hợp lệ.

~~~kotlin
enum class NetworkQuality {
    OFFLINE, METERED, UNMETERED, UNKNOWN
}

data class SyncConditions(
    val network: NetworkQuality,
    val isCharging: Boolean?,
    val accountAuthorized: Boolean,
    val noteSavedLocally: Boolean
)

enum class SyncDecision {
    ELIGIBLE, WAIT_NETWORK, WAIT_CHARGING,
    BLOCK_AUTH, NOT_SAVED
}

fun canSyncPhoto(c: SyncConditions): SyncDecision =
    when {
        !c.accountAuthorized -> SyncDecision.BLOCK_AUTH
        !c.noteSavedLocally -> SyncDecision.NOT_SAVED
        c.network != NetworkQuality.UNMETERED ->
            SyncDecision.WAIT_NETWORK
        c.isCharging != true -> SyncDecision.WAIT_CHARGING
        else -> SyncDecision.ELIGIBLE
    }
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SyncEligibilityTest {
    private val base = SyncConditions(
        network = NetworkQuality.UNMETERED,
        isCharging = false,
        accountAuthorized = true,
        noteSavedLocally = true
    )

    @Test
    fun photoWaitsUntilCharging() {
        assertEquals(
            SyncDecision.WAIT_CHARGING,
            canSyncPhoto(base)
        )
    }

    @Test
    fun photoEligibleAfterAllConditions() {
        assertEquals(
            SyncDecision.ELIGIBLE,
            canSyncPhoto(
                base.copy(isCharging = true)
            )
        )
    }

    @Test
    fun authBlocksEvenWhenNetworkFine() {
        assertEquals(
            SyncDecision.BLOCK_AUTH,
            canSyncPhoto(
                base.copy(
                    isCharging = true,
                    accountAuthorized = false
                )
            )
        )
    }
}
~~~

**Chạy ở:** `src/test/...` trên host JVM với JUnit, không cần AVD. Test chứng minh **policy logic cho snapshot input**, không chứng minh OS thật phân loại `UNMETERED` hoặc WorkManager launch.

### 10.1. Khi nào test thuần tốt hơn Emulator?

- Không cần boot/ADB, chạy mọi commit.
- Fake inputs deterministic, test đủ truth table trong mili giây.
- Khi fail, khoanh vùng function chứ không lẫn network/launcher.
- Rất tốt cho retry, idempotency, authorization, version conflict và outbox reducer.

**Ranh giới:** WorkManager integration phải được kiểm riêng trong Android runtime; real scheduling/thermal/power cần thiết bị vật lý.

## 11. Android instrumented tests trên Emulator: UI và OS wiring

Android thường tách `src/test` (host unit) và `src/androidTest` (instrumented tests trên Android emulator/device). Với Compose, dùng semantics để tìm UI, thao tác và assert.

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@Composable
fun SaveDraftButton(onSave: () -> Unit) {
    Button(
        onClick = onSave,
        modifier = Modifier.testTag("save_draft")
    ) {
        Text("Lưu bản nháp")
    }
}

class SaveDraftButtonTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun tapInvokesSaveOnce() {
        var saves = 0

        composeRule.setContent {
            SaveDraftButton(onSave = { saves++ })
        }

        composeRule.onNodeWithTag("save_draft")
            .assertIsDisplayed()
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, saves)
        }
    }
}
~~~

**Đây là component test nhỏ**, không chứng minh database save hoặc process restoration. Để kiểm local persistence cần inject repository thật/fake và assert sau transaction. `createComposeRule` là API phổ biến; tài liệu Compose hiện có **test environment API v2** và khuyến nghị migrate theo dependency/project version, vì vậy không trộn imports/runtime v1/v2 tùy tiện.

Nguồn: [Compose UI testing](https://developer.android.com/develop/ui/compose/testing), [Compose testing v2 migration](https://developer.android.com/develop/ui/compose/testing/migrate-v2).

### 11.1. Compose, Espresso hay UI Automator?

| UI | Công cụ | Phù hợp |
| --- | --- | --- |
| Compose screen | Compose Test APIs | Semantics/click/text state |
| Android View screen | Espresso/ViewMatchers | View hierarchy |
| Cross-app/system UI | UI Automator | Permission dialogs, share sheet, Settings |
| Critical E2E | Kết hợp công cụ + test harness | Navigation và OS integration |

Dùng semantic tags/roles và localized assertions, không chỉ click tọa độ màn hình cố định. Với network, dùng fake backend/TestDispatcher/Idling Resources chứ không `Thread.sleep(5000)`. Timeout là **giới hạn fail**, không thay điều kiện chờ xác định.

### 11.2. Lifecycle tests

Kiểm Activity recreate khi rotation, navigate away/back và recovery sau process death bằng **dữ liệu local đã persist**. Nếu fake repo vẫn ở RAM của process cũ, một test “relaunch” không chứng minh dữ liệu tồn tại qua process death.

## 12. Gradle build-managed virtual devices trong CI

Android Gradle Plugin hỗ trợ build-managed devices để provision/run/dispose virtual devices; tài liệu hiện hành ghi API level 27+ cho feature. DSL phụ thuộc version pin của project. Ví dụ Kotlin DSL **minh họa**:

~~~kotlin
// app/build.gradle.kts; AGP-version dependent.
android {
    testOptions {
        managedDevices {
            localDevices {
                create("pixelApi35") {
                    device = "Pixel 6"
                    apiLevel = 35
                    systemImageSource = "aosp"
                }
            }
        }
    }
}
~~~

~~~powershell
# Windows PowerShell example. Not executed in this lesson.
.\gradlew.bat :app:pixelApi35DebugAndroidTest
~~~

Tên task phụ thuộc module/variant/device. Project có thể dùng một SDK/API khác: **pin AGP, Gradle, emulator image, ABI, locale** rồi kiểm cấu hình thật trước khi chạy.

### 12.1. Automated Test Device (ATD)

ATD là emulator image tối ưu cho instrumented test CI, giảm overhead bằng cách bỏ một số thành phần không cần. Tài liệu Android cảnh báo **screenshot tests phụ thuộc hardware rendering không phù hợp với ATD**; chọn standard emulator hoặc physical khi cần đánh giá rendering fidelity.

### 12.2. Quản trị CI virtual devices

- Chạy headless, hardware virtualization/emulator acceleration phù hợp.
- Cấp RAM/CPU vừa đủ; tránh nhiều AVD đua tài nguyên.
- Reset state hoặc dùng snapshots/clean provision có kiểm soát.
- PR smoke 1 cấu hình; nightly matrix nhiều API/screen classes.
- Lưu system image, API, emulator version, host và app build SHA vào report.
- Không dùng AVD/ATD làm performance/energy release gate.
- Khi CI không có GPU acceleration, dùng software graphics phù hợp nhưng screenshot/performance có thể lệch.
- Test trên một VM overloaded timeout không chứng minh app production chậm.

Nguồn: [Scale tests with build-managed devices](https://developer.android.com/studio/test/managed-devices).

### 12.3. Test Orchestrator và isolation

Với suites lớn, cân nhắc Android Test Orchestrator/test runner setup để giảm ảnh hưởng giữa tests; tách DB cleanup, permissions, fake backend và test account namespace. TC-02 không được cần TC-01 chạy trước. Test fixtures reset **trước từng test** hoặc có isolation đủ mạnh, tránh false pass khi emulator đã login.

## 13. Firebase Test Lab: virtual để mở rộng độ phủ, physical để tăng fidelity

Firebase Test Lab cung cấp Android **virtual và physical devices**, chạy test matrices với model/API/locale/orientation và xuất logs/screenshots/videos khi cấu hình. Với các features không được mô phỏng đầy đủ trên virtual, tài liệu khuyên dùng physical devices trước những bản cập nhật quan trọng.

| Suite | Gợi ý ngân sách | Mục tiêu |
| --- | --- | --- |
| PR smoke | Một AVD đại diện | Feedback nhanh |
| Nightly | 3–5 AVD API/screen configs | Catch OS/UI regressions |
| Weekly | Hai physical Android families | Camera, OEM, OS integrations |
| Release candidate | Physical phone + tablet/foldable nếu relevant | Confidence trước rollout |
| Hotfix | Physical model tái hiện incident | Xác minh fix đúng device |

Các con số là **ví dụ về chiến lược của nhóm**, không phải yêu cầu Firebase. Test Lab catalog/capacity thay đổi; chọn model hiện có qua dashboard hoặc `gcloud firebase test android models list`. Cloud lab cũng có queue, timeouts, quotas, device stability; **một physical device trong lab không tái tạo được vùng phủ sóng/carrier/ngoại vi tại hiện trường**.

Nguồn: [Firebase Test Lab available testing devices](https://firebase.google.com/docs/test-lab/android/available-testing-devices), [Get started](https://firebase.google.com/docs/test-lab/android/get-started).

### 13.1. Bảo vệ dữ liệu kiểm thử trong lab

- Dùng synthetic accounts/notes, fake backend, store sandbox và credentials giới hạn quyền.
- Không tải lên cloud lab dữ liệu người dùng thực, camera roll riêng, raw bearer tokens hoặc bản backup sản xuất.
- Quản lý quyền xem/retention của screenshots, videos, test logs; lab artifacts có thể chứa nội dung màn hình.
- Nhà cung cấp lab có cơ chế cleanup, nhưng tự hủy test sessions, rotate secrets, tách staging backend là lớp phòng thủ cần thiết.
- Nếu dùng real-device farm của tổ chức, có checklist sạc, reset, OS updates và quy trình test data isolation trước/giữa các lần sử dụng.

## 14. Apple Simulator: chọn runtime, scheme và device type

Apple Simulator trong Xcode cho chạy iOS/iPadOS apps trên simulated iPhone/iPad cùng nhiều phiên bản OS và screen classes. Các phiên bản Xcode mới có **Device Hub** quản lý simulated và physical devices. **Không dùng Android Emulator để kiểm binary iOS**, cũng không coi SwiftUI Preview như XCUITest chạy một user flow.

| Thành phần | Ý nghĩa |
| --- | --- |
| Xcode scheme | Target, build config, test target, launch settings |
| Simulator runtime | iOS/iPadOS version được cài |
| Simulated device type | Screen size và form factor ảo |
| Test plan | Các cấu hình test/locale/iterations khi project hỗ trợ |
| Test destination | Simulator hoặc physical device |
| XCTest/XCUITest target | Logic/unit và UI test suites |
| SwiftUI Preview | Nhanh cho layout nhưng không phải OS integration test |
| `xcodebuild` | CLI build/test trên destination phù hợp |

### 14.1. Simulator không có fidelity của iPhone SoC

Simulator dùng tài nguyên/kiến trúc runtime trên Mac và không tái tạo đầy đủ **CPU/GPU iPhone, modem/firmware, camera optics, Secure Enclave, radio, thermal**. Một màn hình SwiftUI chạy mượt trên Mac không chứng minh chạy mượt trên iPhone đời cũ. Apple khuyên dùng Simulator để debug đa device nhưng vẫn phải test physical cho performance/hardware.

### 14.2. Chọn ít cấu hình có cơ sở

Một matrix thực dụng:

- iPhone màn nhỏ / minimum supported iOS.
- iPhone phổ biến / current supported iOS.
- iPhone có Dynamic Island/Always-On khi app dùng các surfaces đó.
- iPad / landscape/multitasking khi hỗ trợ.
- iOS old/new để kiểm `@available` và permission changes.
- Locale `vi_VN`/`en_US`, timezone khác, large text và dark mode.

Tên model trong Simulator không chứng minh performance/camera của model thật cùng tên. Cài đúng Simulator runtime và lưu version toolchain trong CI.

Nguồn: [Apple — Running app on simulated or physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices), [Device Hub](https://developer.apple.com/documentation/xcode/device-hub/).

## 15. Apple Simulator: mô phỏng được gì, chưa chứng minh gì?

| Tình huống | Simulator có thể kiểm | Physical cần kiểm thêm |
| --- | --- | --- |
| Navigation/tabs/sheets | SwiftUI/UIKit interaction | Ergonomics/gesture thực |
| Dynamic Type/locale/dark | Test configs/launch args | VoiceOver và thiết bị thực |
| SQLite/SwiftData/UI state | Persistence behavior | File protection, reboot/lock |
| Simulated location | UI/callback, route scenarios | GNSS accuracy/energy |
| Network offline/throttling | Retry/error behavior | Actual carrier handovers |
| Push handler | Local `simctl push`; một số sandbox APNs workflows | APNs tokens/permissions/background delivery thực |
| Store purchases | StoreKit Testing/sandbox nếu cấu hình | Account/signed purchase/release-like UX |
| Camera | Mock source/UI/availability | Real sensor/lens/autofocus/video |
| Biometric auth | Simulated success/failure khi supported | Face ID/Touch ID enrollment/security |
| BLE/NFC | Mock adapters/protocol | Real radio/peripheral |
| Live Activity/widget | Extension/layout smoke | Real Lock Screen/Always-On/budgets |
| Graphics rendering | Smoke/UI correctness | GPU/thermal/performance |
| BackgroundTasks | Handler integration/debug simulation theo OS | Real scheduling/expiration distributions |

### 15.1. Không nói “Simulator không nhận push” một cách tuyệt đối

Xcode hỗ trợ `xcrun simctl push` để gửi **simulated notification payload**; từ Xcode 14, Apple còn hỗ trợ **remote APNs Sandbox** trên một số kết hợp host hardware/macOS và runtime. Những đường test đó hữu ích cho parser/handler/push integration theo điều kiện hỗ trợ, **không thay** việc xác minh token/provisioning, APNs provider, notification user permissions, silent push delivery và relaunch trên iPhone thật.

Nguồn: [Xcode 14 release notes — Simulator APNs](https://developer.apple.com/documentation/xcode-release-notes/xcode-14-release-notes), [Xcode 11.4 release notes — simctl push](https://developer.apple.com/documentation/xcode-release-notes/xcode-11_4-release-notes).

### 15.2. Unsupported environment khác application failure

Nếu `isAvailable`/device capability API trả false trong Simulator, test nên ghi `UNSUPPORTED_ENVIRONMENT` hoặc mock adapter để kiểm fallback. Feature thật phải được kiểm trên physical device. Không tự suy “Simulator không hỗ trợ NFC” có nghĩa app iOS production không hỗ trợ NFC.

## 16. iOS physical devices: phần không thể bỏ qua trước phát hành

**Có tối thiểu một iPhone cho release QA**, và nếu app target iPad thì cân nhắc ít nhất một iPad theo risk/traffic. Mở rộng theo distribution/feature requirements.

### 16.1. Camera, media và sensor

Với FieldNotes ảnh hiện trường:

- Chụp trong điều kiện ánh sáng yếu, flash/no-flash, autofocus, xoay máy.
- Đo thời gian encode HEIC/JPEG, memory spike khi tải ảnh 40 MB.
- EXIF/GPS privacy: không upload location nếu người dùng chưa đồng ý.
- Camera permission denied/restricted, app vẫn bảo vệ local note.
- Camera interruption (cuộc gọi/app khác) và session recovery.
- Multiple camera modules vs single camera; dùng capability discovery, không hardcode model.

### 16.2. Data Protection, Keychain và biometric

iOS Keychain accessibility, file protection, passcode/Face ID/Touch ID, first unlock after reboot có semantics vật lý. Simulator permission prompt không chứng minh Secure Enclave/Protected Data behavior thực. Đặt locked/reboot/account switch/biometric enrollment tests với **đúng device hỗ trợ**.

### 16.3. BGTaskScheduler, nhiệt và mạng

OS quyết định `BGAppRefreshTask`/`BGProcessingTask`/background URLSession theo policy. Debugger có thể giúp ép handler chạy để test, nhưng **không chứng minh production sẽ tự launch đúng giờ**. Trên device, ghi actual launch window, expiration, retry, pending age, server ACK và điều kiện pin/network trong nhiều phiên đo.

### 16.4. Release signing và entitlements

APNs, Associated Domains, App Groups, Sign in with Apple, in-app purchases và background modes phụ thuộc signing/provisioning/entitlements. Kiểm TestFlight/release-like archive trên physical device cho feature quan trọng; không suy từ Simulator build debug rằng release bundle đã đúng.

## 17. iOS unit test: đặt policy ngoài UI và device

Swift function không phụ thuộc camera, iOS status bar hoặc OS background scheduler có thể test bằng **XCTest/Swift Testing** trong test target phù hợp, không cần tương tác với Simulator UI. Tùy project/test host và target type, không phải tất cả unit test iOS đều chạy như một Swift command-line tool trên macOS; xác định đúng test host/destination.

~~~swift
import Foundation

enum ConnectionType {
    case offline, metered, unmetered, unknown
}

enum UploadDecision: Equatable {
    case eligible
    case waitingNetwork
    case waitingForPower
    case blockedAuth
}

struct UploadContext {
    let network: ConnectionType
    let isCharging: Bool
    let isAuthorized: Bool
}

func decidePhotoUpload(
    _ c: UploadContext
) -> UploadDecision {
    guard c.isAuthorized else { return .blockedAuth }
    guard c.network == .unmetered else {
        return .waitingNetwork
    }
    guard c.isCharging else {
        return .waitingForPower
    }
    return .eligible
}
~~~

~~~swift
import XCTest

final class UploadDecisionTests: XCTestCase {
    func testUnmeteredStillNeedsPower() {
        XCTAssertEqual(
            decidePhotoUpload(
                UploadContext(
                    network: .unmetered,
                    isCharging: false,
                    isAuthorized: true
                )
            ),
            .waitingForPower
        )
    }

    func testValidConditionsAllowUpload() {
        XCTAssertEqual(
            decidePhotoUpload(
                UploadContext(
                    network: .unmetered,
                    isCharging: true,
                    isAuthorized: true
                )
            ),
            .eligible
        )
    }
}
~~~

**Test chứng minh:** business policy với input cố định. **Không chứng minh:** iOS có một `BGTaskScheduler.requiresUnmetered` flag (không có tương đương đơn giản với Android WorkManager), radio/network path hiện tại, pin state hoặc iOS task launch.

### 17.1. iOS integration test cần runtime

Khi kiểm `URLSession`, Keychain wrapper, SwiftData/Core Data, Scene phase hoặc WidgetKit/App Group, cần platform runtime/config phù hợp. Simulator rất hữu ích cho integration; **data protection, signing, hardware crypto** vẫn phải được kiểm physical.

## 18. iOS XCUITest: kiểm màn hình thay vì CPU thật

Một UI test đơn giản với `XCUIApplication` có thể chạy trên **Simulator hoặc iPhone được Xcode kết nối**:

~~~swift
import XCTest

final class FieldNotesUITests: XCTestCase {
    func testCanOpenNewNoteEditor() {
        let app = XCUIApplication()
        app.launchArguments += ["-uiTesting", "-seedEmptyNotes"]
        app.launch()

        let newNote = app.buttons["new_note"]
        XCTAssertTrue(
            newNote.waitForExistence(timeout: 10)
        )
        newNote.tap()

        XCTAssertTrue(
            app.textViews["note_body"]
                .waitForExistence(timeout: 10)
        )
    }
}
~~~

Ứng dụng cần gán `accessibilityIdentifier("new_note")` và `accessibilityIdentifier("note_body")` vào controls tương ứng; `-uiTesting`/`-seedEmptyNotes` là **launch arguments do app tự triển khai**, không phải XCTest tự seed dữ liệu. Nếu là SwiftUI `TextEditor`, kiểm element type/identifier trên host thực thay vì đoán luôn là textViews.

### 18.1. Đặt test đúng độ tin cậy

- XCUITest trên Simulator có thể chứng minh user bấm nút, editor được mở và UI code path đúng.
- XCUITest trên physical chứng minh cùng flow chạy trên OS/hardware đã chọn, có thể bắt lỗi keyboard/permission/scene khác.
- Chỉ vì một UI tap pass trên iPhone vật lý **không** đo pin, độ chính xác GPS hoặc StoreKit renewal correctness; cần test đặc thù.

### 18.2. Ưu tiên identifiers/conditions, tránh sleep

Dùng `waitForExistence(timeout:)`, expectation hoặc state-bound waiting. Không dựa `sleep(3)` với network thật để quyết định khi nào UI sẵn; đường này sẽ flaky khi CI tải cao hoặc thiết bị chậm.

Nguồn: [XCTest](https://developer.apple.com/documentation/xctest), [XCUIApplication](https://developer.apple.com/documentation/xctest/xcuiapplication).

## 19. Xcode CLI: phân bổ tests vào destinations

Các lệnh dưới đây là **ví dụ kỹ thuật, chưa được thực thi**, cần thay scheme/project/runtime/destination theo project thật.

~~~bash
# Show schemes and available test destinations.
xcodebuild -list -project FieldNotes.xcodeproj

# Simulator test on a chosen runtime/device.
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  -resultBundlePath ./artifacts/FieldNotes-Simulator.xcresult

# Physical device test: choose a paired device ID.
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS,id=DEVICE_UDID' \
  -resultBundlePath ./artifacts/FieldNotes-Physical.xcresult
~~~

Trong một CI thật, thay destination bằng **Simulator ID/OS version được pin** để tránh “name ambiguous”, và `-resultBundlePath` phải trỏ tới output path chưa tồn tại theo yêu cầu Xcode. Không lưu artifact thật vào đường dẫn của bài học — những lệnh này chỉ minh họa cách tách test runs, không phải yêu cầu thực thi.

### 19.1. Test plans và scheme configurations

Có thể tách smoke UI, localization, API compatibility và release suite vào test plans/schemes. Với test nhiều locale, truyền launch arguments/environment hoặc test plan configurations; không để test dựa vào ngôn ngữ/tài khoản của người phát triển đang đăng nhập Simulator.

### 19.2. Đừng biến việc chạy trên Simulator thành build signing gate

Simulator build có thể không đi qua đúng provisioning/entitlements như physical release archive. Với App Groups, Push, In-App Purchase, Associated Domains và extension targets, có **bước archive/release-like physical verification** độc lập.

## 20. Mạng offline, chậm và chuyển mạng: ba tầng kiểm khác nhau

Trong ứng dụng offline-first, network failures là logic nghiệp vụ bình thường, không chỉ “test một lần tắt Wi-Fi”.

| Tình huống | Host fake | Virtual OS | Physical |
| --- | --- | --- | --- |
| API trả 500/429/401/409 | **Chính:** fake HTTP | Client integration | Smoke |
| Timeout trước request body | **Chính** | Có thể network shaping | Carrier edge-case |
| Server commit nhưng ACK mất | **Chính:** fake backend/idempotency | Integration | E2E critical |
| Ứng dụng offline lúc save | Repository fake/unit | **Chính:** disable network | Physical smoke |
| Network trở lại | Fake network state | OS integration | Real Wi-Fi↔cellular |
| Captive portal/DNS failure | Mock errors | Partial simulation | **Real carrier/Wi-Fi** |
| Android UNMETERED policy | Pure eligibility | Emulator OS constraints | **Physical metered/unmetered** |
| iOS expensive/constrained network | Domain tests | URLSession config test | **Carrier/device policy** |
| Handover trong ảnh upload | Transport fake | Controlled network conditions | **Physical** |
| Packet loss, latency/jitter | Deterministic fake | Network conditioner/network tools | Real weak signal |
| Data Saver/Low Data Mode | Policy tests | OS settings khi supported | Real behavior |
| Mạng mất khi màn hình khóa | Work state machine | Handler/worker wiring | **Real OS discretion** |

### 20.1. Kịch bản ba bước dành cho FieldNotes

~~~mermaid
sequenceDiagram
    participant User
    participant App as Mobile app
    participant DB as Local DB/outbox
    participant Net as Network/OS
    participant API as Fake/real test server
    User->>App: Edit NOTE-204 while offline
    App->>DB: Commit note and operation
    DB-->>App: LOCAL_SAVED
    App-->>User: Đã lưu trên máy
    Net-->>App: Network restored
    App->>API: Upload stable operationId
    API->>API: Commit once
    API--xApp: ACK lost
    App->>API: Retry same operationId
    API-->>App: Return original ACK
    App->>DB: Persist ACKED
~~~

- **Unit:** fake server commit/drop ACK để assert không duplicate operations.
- **Virtual:** WorkManager/URLSession integration, offline UI, retry, process recreation theo OS.
- **Physical:** thật sự đổi Wi-Fi↔4G, tắt màn hình, có throttling/Low Power, quan sát resume và backend ACK.

Không nhất thiết cùng test script chạy hoàn toàn cả ba nơi; dùng một **acceptance contract** và các test chuyên tầng, tránh duplicate tốn kém.

### 20.2. Network state khác server reachability

Android `NetworkType.CONNECTED` hoặc iOS path status satisfied không đảm bảo DNS/TLS/auth/API reachable. Vì vậy ngay cả khi OS báo có mạng, request vẫn phải có timeout, retry, idempotency và recovery. Test 404/409/401/429 không cần bật tắt network thật; fake server response giúp deterministic hơn.

## 21. Vòng đời và process death: lựa chọn môi trường theo cơ chế gây lỗi

| Sự kiện | Unit/state test | Emulator/Simulator | Thiết bị thật |
| --- | --- | --- | --- |
| Rotation/resizing | State reducer | Activity/window/scene tests | Smoke |
| App chuyển background | Domain cancellation | OS lifecycle APIs | Background policy |
| Activity destroyed nhưng process sống | Saved state | **Android integration** | One device |
| OS kill app process | Persisted recovery contract | Có thể mô phỏng có kiểm soát | **Real low-memory/relaunch** |
| User force-stop/force-quit | Recovery spec | Test UI/OS behavior có giới hạn | **Required physical** |
| Reboot trước first unlock | Data protection policy | Hạn chế mô phỏng | **Required physical** |
| BG worker bị stop do constraint mất | Pure worker cancellation | WorkManager/BGTask handler integration | Real scheduling/expiration |
| Foreground service restrictions | Permission/policy | Android virtual integration | OEM/target SDK behavior |
| iOS App Group/Keychain locked | Fallback policy | Partial runtime | Real protected-data behavior |

### 21.1. Phân biệt ba hành động

1. **Close UI:** user rời màn hình hoặc hệ thống destroy Activity/Scene, app process có thể vẫn sống.
2. **OS process termination:** app bị thu hồi process vì tài nguyên; persisted state phải đủ để phục hồi.
3. **User force-stop/force-quit:** người dùng có chủ đích dừng app; OS hạn chế relaunch/background khác. Không dùng case 3 như đại diện case 2.

**Cách test đúng:** tạo bản nháp, commit vào DB/file, kill theo cơ chế phù hợp, mở lại, xác nhận cùng NOTE-204 và operation ID; không để dependency chỉ có trong RAM đóng vai source of truth.

### 21.2. iOS BGTask debug launch không bằng actual schedule

Apple cho phép một số debug facilities để mô phỏng `BGTaskScheduler` launch/expiration ở development. Điều đó kiểm được **handler/cancellation** (E1); nó không kiểm được thời điểm OS có tự launch khi screen off/pin yếu (E2/E3). Trên device, log actual observed windows và pending operation age, không assert “iOS phải chạy sau 10 phút”.

### 21.3. Android Doze kiểm riêng

Android Emulator có thể hỗ trợ lệnh/chế độ thử Doze, nhưng real OEM standby/quota/power optimization có biến động. Test WorkManager constraints với synthetic driver trước, sau đó physical battery/background observation; không dùng một emulator test để cam kết WorkManager chạy ngay khi Wi-Fi có lại.

## 22. Hiệu năng, năng lượng và nhiệt: physical device là nguồn số liệu chính

Với startup, frame time, memory pressure, upload throughput hoặc thermal, **mục tiêu đo phải xác định theo thiết bị và build**.

| Chỉ số | Emulator/Simulator làm được | Physical bắt buộc để kết luận |
| --- | --- | --- |
| App launches without crash | Có | Smoke |
| CPU code hotspot logic | Có thể profile | Có nếu quyết định tối ưu thực |
| Cold-start duration | Có thể debug relative | **Có để đặt release threshold** |
| Frame jank/slow frames | Có thể thấy vấn đề | **Có, chọn refresh rate tiers** |
| Memory leak | Có thể bắt bằng tools | **Có cho low-memory model** |
| Camera encode/render duration | Code path/canned files | **Có cho real capture pipeline** |
| GPU/Metal performance | Rendering smoke | **Có cho target hardware** |
| Battery drain per hour | Không có fidelity đáng tin | **Có trong conditions kiểm soát** |
| Thermal throttling | Không có fidelity đáng tin | **Có sau sustained workload** |
| Cellular transfer cost/energy | Network fake | **Có khi cần carrier validation** |

### 22.1. Quy trình benchmark tối thiểu

1. Pin release-like build/variant, compiler optimizations, Baseline Profiles khi Android dùng, build SHA.
2. Chọn thiết bị thật đại diện, ghi model, OS, storage state, refresh rate và battery/thermal state.
3. Đặt điều kiện ổn định: sạc/trạng thái nguồn rõ, không chạy background apps không liên quan, tránh thiết bị đang nóng.
4. Chạy nhiều iterations, warmup/cold start theo định nghĩa, record median/p90/p95 và biến thiên.
5. Dùng công cụ OS phù hợp: Android Macrobenchmark/Perfetto/JankStats/Memory Profiler, Apple Instruments/Xcode Organizer/MetricKit theo mục tiêu.
6. So sánh cùng loại máy/build/test conditions, không lấy số từ emulator máy Mac làm baseline của Android phone.
7. Nếu regression vượt threshold, tái hiện ít nhất trên một physical device khác cùng tier trước khi kết luận.
8. Lưu report artifacts và ticket, không chỉ màn hình log “pass”.

**Ví dụ threshold nội bộ** (không phải tiêu chuẩn Google/Apple): “p95 cold start ≤ 1,8 giây trên điện thoại Android RAM trung bình của tập thiết bị mục tiêu”. Threshold phải có device list và data baseline; không tuyên bố “mọi máy sẽ mở trong 1,8 giây”.

Nguồn: [Android — Performance tests](https://developer.android.com/training/testing/instrumented-tests/performance), [Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview), [Apple — Instruments](https://developer.apple.com/documentation/xcode/improving-your-app-s-performance).

### 22.2. Đừng đo trên debugger rồi công bố

Debugger, profiling overhead, Debug build, Simulator host load và network lab ảnh hưởng thời gian; cần release/profileable build và điều kiện đo nhất quán. Nếu cần tìm bug, debug instrumentation hữu ích, nhưng con số **không đại diện production** trừ khi quy trình đã kiểm chứng.

### 22.3. Pin và nhiệt cần thời gian quan sát

Một lượt 30 giây trong simulator không chứng minh app tiêu hao 2% pin/giờ. Physical energy tests cần run đủ dài, có kịch bản app foreground/background, controlled network/brightness, mẫu nhiều lần, nhiệt độ môi trường và phân biệt battery health. Đừng tự kết luận battery drain từ một lần đo đơn lẻ.

## 23. Phần cứng và sensor: chỉ phân tầng theo phép đo cần thiết

### 23.1. Camera/Media

- **Pure:** EXIF parser, image orientation math, codec data processing với ảnh mẫu.
- **Virtual:** camera permission/preview UI, cropping flow, file save và error states với input giả.
- **Physical:** actual autofocus/low-light/exposure, HEIC/JPEG codec/device GPU, video FPS, shutter and camera interruption.

### 23.2. GPS, geofence và background location

- **Pure:** smoothing/accuracy thresholds, geofence calculations, permission state reducer.
- **Virtual:** simulated location route, permission dialog, map markers, callback wiring.
- **Physical:** multipath/urban canyon, cold start/no signal, user movement với device locked, location permission restricted/background policy và power draw.
- **Privacy:** không chạy field GPS tests trên dữ liệu di chuyển người thật không consent; dùng khu vực test, làm mờ vị trí trong logs.

### 23.3. BLE/NFC và peripheral firmware

- **Pure:** protocol framing, CRC, retry/backoff, state machine, packet parser.
- **Virtual:** fake peripheral adapter, timeout/error injection, fallback UI.
- **Physical:** pairing/bonding, disconnect/reconnect, MTU/throughput, NFC tag detection, firmware quirks, interference, accessory power and OS permissions.

Một test parser packet pass không chứng minh radio pairing. Ngược lại, một manual tap trên NFC thiết bị thật không thể thay loạt property tests cho parser.

### 23.4. Biometrics/Keystore/Keychain

- **Pure:** protected action không chạy khi auth denied, token/session policy.
- **Virtual:** system prompt behavior và simulated success/failure khi runtime hỗ trợ.
- **Physical:** enrollment/lockout, Secure Enclave/StrongBox availability, key invalidation, reboot/first unlock và passcode changes.

Đừng coi virtual biometric success như chứng cứ về security strength. Permission checks của OS cần hỗ trợ hardware có thật và threat model của product.

## 24. Security, privacy và account isolation: môi trường ảo vẫn có giá trị lớn

Một số bảo mật tốt nhất test deterministic:

- Invalid access token, expired refresh token, HTTP 401 và account switch.
- Không gửi bản nháp account A dưới credential B.
- Deep-link ID của note thuộc tenant khác phải trả 403/not found an toàn.
- Server rejects unauthorized resource access dù UI bị bypass.
- SQLite migration không vô tình gán data của người dùng trước cho người dùng mới.
- Không log raw token, GPS, note body, signed attachment URLs.
- File import accepts only size/type/path constraints.

### 24.1. Ma trận phân công

| Test bảo mật | Unit | Virtual | Physical |
| --- | --- | --- | --- |
| Authorization decision/policy | **Chính** | Integration | E2E smoke |
| Server-side deny | Backend integration | API calls | Optional |
| Android exported components | Source/manifest tests | **Instrumented** | Physical smoke |
| iOS App Groups/entitlements | Config parser | Simulator when supported | **Release-like physical** |
| Hardware-backed keys | Policy | Limited | **Required** |
| Biometric lockout | State machine | Simulated | **Required** |
| Lock screen redaction | Reducer | Host UI | **Required** |
| Offline encrypted data | Crypto/unit | Storage API | Real reboot/protection |
| External share content URI / NSItemProvider | Type checks | Integration | Cross-app flows physical |

### 24.2. Device farms không được chứa dữ liệu thật

Test lab với thiết bị vật lý vẫn là môi trường **chia sẻ** hoặc remote: dùng synthetic accounts, scoped credentials và host test backend. Giữ test artifacts trong ACL/retention đúng; tránh screenshot email khách hàng, payment token hoặc note body. Nếu muốn test deletion/backup restoration, dùng dữ liệu nhân tạo.

## 25. Push notifications, Store purchases và authentication

Đây là nhóm thường bị phân bổ sai vì chỉ test “một notification đẹp trên simulator”.

| Use case | Virtual trước | Physical sau |
| --- | --- | --- |
| Notification payload parser | Fake JSON/JWS | Không cần cho parser |
| Permission prompt + UI notification | OS simulator/emulator nếu supported | User settings/Lock Screen |
| Local simulated push | Android test intent/FCM setup, iOS `simctl push` | Full production-like provider path |
| APNs/FCM auth token/signing | Test provider configs ở staging | **Physical signed installation** |
| Silent/background push | Handler/queue tests | **Real OS scheduling/restrictions** |
| Billing/StoreKit UI | Play-enabled AVD/StoreKit Test | Sandbox/release-like physical |
| Subscription renew/refund | Backend fake store + signed sandbox | Real account flow/physical as appropriate |
| Deep link/login | Emulator/Simulator | Sign-in providers on real OS |
| Passkeys/biometric login | Fake policy/virtual prompt | **Authenticator hardware and credential flows** |

### 25.1. Mua hàng không đồng nghĩa có entitlement ngay

Với Google Play Billing, app phải verify purchase token qua backend/Developer API và acknowledge theo lifecycle. Với StoreKit 2, app kiểm verified transactions và backend gắn quyền đúng account. Test offline/restore/refund/out-of-order server notifications bằng **backend fake + sandbox**; không nhầm virtual store purchase thành transaction production có giá trị. Test device thật khi việc ký app, Store account, phương thức thanh toán, attestation hoặc account restore liên quan.

### 25.2. Push mô phỏng vs end-to-end

Mệnh đề “đã test push” nên kèm một trong:

- Parser fixture pass (L0).
- Simulated notification handler pass (L1).
- Sandbox APNs/FCM delivery tới runtime hỗ trợ pass (L1/L2).
- Physical installed app nhận notification trong foreground/background/lock screen với đúng entitlements và user permission (L3).

Tránh gom bốn mệnh đề thành một dấu tích xanh.

### 25.3. Không dùng giao dịch tiền thật để tạo lỗi

Dùng Play license testing, StoreKit Testing/App Store Sandbox và signed test notifications theo chính sách provider; không tạo các khoản chi phí production để thử duplicate/retry. Với refund/dispute, dùng sandbox/backend controlled fixtures. Kết quả cuối backend phải dựa verified Store API và account mapping.

## 26. Accessibility, localization và responsive layouts

Emulator/Simulator rất tốt cho **độ rộng biến thể**; physical devices cần cho **trải nghiệm sử dụng thực**.

| Điều kiện | Virtual matrix | Physical QA |
| --- | --- | --- |
| `vi_VN`, `en_US`, RTL | Chạy nhiều locale tự động | Chọn một máy test end-to-end |
| Font scale/Dynamic Type | Max font, long strings | Đánh giá legibility và action targets |
| Dark/high contrast | Snapshot/screenshot | Kiểm màu và màn hình thật |
| Screen reader semantics | UI test tree | TalkBack/VoiceOver user flow |
| Tablet/foldable/multi-window | Responsive profiles | Physical foldable/tablet khi support |
| Reduced motion | UI state | Animation/interaction real OS |
| Keyboard/input method | Basic typed text | Hardware keyboard, IME/autocorrect/OEM |
| Locale/timezone | Fake time/date, i18n | OS settings integration |

### 26.1. Đặt assertion theo ý nghĩa, không theo pixel cố định

Một nút phải có label phù hợp, có thể focus/click bằng screen reader và không bị che ở font 200%. UI tests nên dựa semantics/accessibility identifiers. Screenshot comparison hữu ích cho visual regressions nhưng cần pin image, font/locale/host, và **không thay** manual VoiceOver/TalkBack QA.

### 26.2. Android OEM và iOS form factors

Virtual tablets/foldables giúp sớm bắt layout overspec; physical foldable cho kiểm hinge/posture/insets thật, multiwindow/lifecycle và tập quán cầm nắm. iPad physical cho kiểm keyboard/multitasking, pointer và accessibility thực; iPhone simulator scale không đại diện phần cứng.

## 27. Chọn tập thiết bị từ rủi ro, không phải từ sở thích của tester

Một phòng QA không thể giữ mọi model/OS. Cần chọn **một tập tối thiểu có khả năng bắt các nhóm lỗi khác nhau**, sau đó mở rộng khi có crash/ANR/analytics.

### 27.1. Bốn phân bố nên xem

1. **OS/version:** minimum supported, most common, newest stable và phiên bản vừa thay permission/background behavior.
2. **Hardware tier:** RAM thấp/trung bình/cao, GPU class, storage tốc độ thấp, refresh rate khác nhau.
3. **Form factor:** phone nhỏ/lớn, tablet, foldable, notch/cutout, Dynamic Island, iPad multitasking khi app hỗ trợ.
4. **OEM/vendor/carrier:** Android skin, power management, GMS/no-GMS, camera stack; iOS device generation/cellular conditions.

Không dùng số lượng “10 thiết bị” như bằng chứng đầy đủ nếu cả 10 đều một chipset/model. **Diversity of failure modes quan trọng hơn số lượng device list.**

### 27.2. Ma trận đội dự án FieldNotes mẫu

| ID | Môi trường | Profile | Mục tiêu | Tần suất gợi ý |
| --- | --- | --- | --- | --- |
| V-AND-01 | Android Emulator | Phone, min supported API | Permission/compatibility | Nightly |
| V-AND-02 | Android Emulator/ATD | Phone, representative API, clean state | PR UI smoke | Mỗi PR |
| V-AND-03 | Android Emulator | Tablet/large window/latest supported API | Adaptive layout | Nightly |
| P-AND-01 | Android physical | Mid-range/low-RAM GMS OEM | Process death, perf, power | Weekly + RC |
| P-AND-02 | Android physical | OEM khác/chipset khác | Background/camera/notifications | RC |
| V-IOS-01 | iOS Simulator | iPhone small/min supported runtime | Availability/UX | Nightly |
| V-IOS-02 | iOS Simulator | iPhone current runtime | PR XCUITest smoke | Mỗi PR |
| V-IOS-03 | iOS Simulator | iPad + large text | Responsive/i18n | Nightly |
| P-IOS-01 | iPhone physical | Older supported tier | Perf, battery, Keychain, APNs | Weekly + RC |
| P-IOS-02 | iPhone physical | Current supported tier | Camera/Store/Lock Screen | RC |
| P-IOS-03 | iPad physical nếu supported | iPad multitasking | Physical adaptive UX | RC |

**Không phải danh sách phải mua**. Nếu app không hỗ trợ iPad/foldable thì bỏ đúng dòng; nếu app phụ thuộc NFC phải thêm physical NFC + tag; nếu market chính tập trung một Android OEM thì thay P-AND-02 theo telemetry. Physical devices có thể được mượn hoặc chạy trong cloud device lab; availability và security policies là một phần selection.

### 27.3. Điểm ưu tiên gợi ý, không dùng thay expert judgment

Một thang nội bộ:

~~~text
Severity S: 1..5
Likelihood L: 1..5
CoverageGap G: 1..3  (virtual cannot prove? higher G)
RiskScore = S * L * G

1..15   -> automate L0/L1 initially
16..35  -> include virtual integration and targeted physical
36..75  -> physical release gate plus virtual/unit controls
~~~

Vì `S*L*G` tối đa 75, các bands trên chỉ minh họa cách phân loại nội bộ. **Không coi RiskScore là công thức chuẩn ngành**: có lỗi severity=5 (lộ token/truy cập account B) phải **block release** dù frequency nhỏ; pháp luật/privacy/security overrides score.

Ví dụ:

| Rủi ro | S | L | G | Điểm | Quyết định |
| --- | --- | --- | --- | --- | --- |
| UI label lỗi ở large text | 3 | 4 | 1 | 12 | Virtual + a11y smoke |
| App nóng sau chụp 50 ảnh | 4 | 3 | 3 | 36 | Physical benchmark |
| Photo worker mất file sau reboot | 5 | 3 | 2 | 30 | Virtual integration + physical reboot gate |
| Token của A bị gửi dưới B | 5 | 2 | 1 | 10 | **Release blocker** do privacy, dù score thấp |

**Điểm số không được biện hộ việc bỏ test nguy hiểm.** Nó giúp phân bổ ngân sách, không thay security review/ownership.

## 28. Ma trận lựa chọn theo khả năng, tính tái lập và nguồn lực

Một decision table gọn cho mỗi ca test:

~~~yaml
# This is an educational test-case manifest, not a tool config.
id: FN-OFFLINE-003
requirement: "Note persists across process death"
risk: "Data loss"
platform: ["android", "ios"]
evidence_needed:
  - local_database_transaction
  - process_recreation
  - physical_reboot_first_unlock
layers:
  unit: "Verify repository state machine with fake storage"
  virtual: "Instrumented emulator/Simulator with real local DB"
  physical: "At least one device with locked/reboot condition"
release_gate: true
owner: "Mobile QA + Android/iOS engineers"
~~~

Một test case record tốt còn có **input fixture, steps, expected, timeout, cleanup, OS versions, test environment owner, artifact links và known limitations**. Đối với physical gates, ghi rõ máy nào đã chạy, không để “tested on device” chung chung.

### 28.1. Các quyết định dễ sai

| Đề nghị | Quyết định đúng |
| --- | --- |
| “Mọi test phải lên thiết bị thật” | Không: unit/domain và đa API UI virtual tốt hơn cho feedback |
| “Emulator pass là đủ release” | Không: hardware/background/perf/real integrations cần physical |
| “Simulator không hỗ trợ push” | Quá tuyệt đối: có simulated/sandbox options tùy host |
| “Dùng iPhone mới nhất là đại diện iOS” | Không: older device/OS versions thường bắt regression |
| “Android Pixel AVD là điện thoại Pixel thật” | Không: hardware/driver/modem khác |
| “Tắt network thì đã test mọi offline case” | Không: need lost ACK/partial write/reboot/account switch |
| “Mua hàng chỉ cần sandbox virtual” | Không đủ cho release signing/account/restore và server correctness |
| “Benchmark trên cloud emulator rồi áp threshold” | Không đại diện device; dùng physical |
| “Device farm physical = đã test real-world RF” | Chưa: lab không thay field carrier/GNSS/accessory |

### 28.2. Tối ưu bằng tập bao phủ (pairwise) một cách có chủ đích

Giả sử có 4 OS versions × 3 screen sizes × 3 locales × 2 themes × 2 network types = **144 combinations**, không hợp lý chạy toàn bộ UI suite cho mỗi PR. Chọn pairwise hoặc risk-based covering set, nhưng **không dùng pairwise bỏ các tương tác có rủi ro cao** như “offline + logout + pending photo” hoặc “locked + first unlock + file protection”. Đó là **critical combinations** cần test explicit.

## 29. CI/CD: tầng nào chạy khi nào?

Một pipeline cân bằng tốc độ và tin cậy có thể chia:

**Cổng 1 — Mỗi commit/PR (nhanh, deterministic):**

- Lint/static analysis; unit tests domain Kotlin/Swift.
- Serialization/migration/model tests, fake HTTP error/idempotency/auth.
- Một Android managed AVD UI smoke.
- Một iOS Simulator XCTest/XCUITest smoke trên macOS runner.
- Không chạy battery/thermal benchmark trên runner ảo.

**Cổng 2 — Nightly/merge (mở rộng):**

- Android AVD nhiều API/device classes và locales.
- iOS Simulator iPhone/iPad/older supported iOS.
- DB migration/permission/rotation/process recreation.
- Integration với backend staging, contract tests, simulated push, import and restore fixtures.
- Nếu có remote physical capacity, chạy một physical smoke subset.

**Cổng 3 — Release candidate (fidelity):**

- Android mid-range/OEM physical camera, network handover, battery/background tests.
- iPhone older/current physical Keychain/notification/Store/account restore.
- Release-like signing/manifest/entitlements, install/upgrade/downgrade policies.
- Accessibility device QA; real screenshot/render on target hardware.
- Startup/jank/thermal measurements trên physical builds và thresholds nội bộ.
- Manual exploratory tests cho gesture, low-light, accessory, lockscreen.
- Báo cáo device/model/OS/build/risks, triage trước khi rollout.

**Cổng 4 — Rollout và sau phát hành:**

- Staged rollout, crash/ANR/MetricKit/Android vitals theo khả năng.
- Phân tích model-specific regressions, OS-version adoption, permission drop-offs.
- Đưa device models có lỗi phổ biến vào physical regression set.
- Có rollback/feature flag nếu backend/client contract không tương thích.

### 29.1. Không để test tầng sau vá lỗi của tầng trước

Một API timeout là lỗi domain nên unit test bắt; không đợi CI physical để mới thấy spinner. Ngược lại, một biến cố thermal thực không được đánh “unit coverage cao nên khỏi thử”. **Mỗi gate có phạm vi chứng minh rõ**.

### 29.2. Không dùng build variant sai để đánh giá

Debug build có logging/strict modes/profiler làm thay thời gian. Performance release gate phải dùng release-like optimized build, không đổi build flags giữa baseline và candidate. User auth/Keychain/camera permissions có thể khác khi bundle ID, signing hoặc entitlement khác; có một bước kiểm RC bằng đúng cách phân phối dự kiến.

### 29.3. Cấu trúc report khuyến nghị

~~~text
Pipeline: PR-4821
Android:
  JVM unit 418/418 pass
  AVD API-35 phone 52/52 pass
  AVD API-28 min-supported compatibility 48/48 pass
iOS:
  XCTest unit 360/360 pass
  iPhone Simulator latest 46/46 pass
  iPad Simulator 16/16 pass

Physical gate: NOT RUN on PR
Release verdict: NOT YET VERIFIED on hardware
~~~

**Các con số là minh họa, không phải báo cáo kiểm thử đã chạy.** Dòng cuối phải thể hiện rằng PR green trong virtual matrix **không tự đồng nghĩa đã pass release physical gate**.

## 30. Dữ liệu kiểm thử, đồng hồ giả và khả năng tái lập

Một test khó có giá trị khi không thể tái hiện. Thiết kế **fixtures có thể reset**, tài khoản test scope, session fake và network controlled ở L0/L1; physical tests giữ một phần tương tác OS thật.

| Thứ cần cố định | Cách làm | Rủi ro nếu không |
| --- | --- | --- |
| User/data | Seed synthetic account + note IDs | Test phụ thuộc account cũ |
| Server replies | Fake/mock HTTP, explicit 401/409/429 | API production thay đổi |
| Clock | TestClock/injectable time source | Retry/expiry flaky |
| Random | Seeded RNG/unique deterministic IDs | Khó reproduce |
| Network | Fake network monitor + controlled disconnect | Carrier/CI khác nhau |
| OS permission | Test setup/revoke and cleanup | Test thứ tự phụ thuộc |
| DB schema | Fresh test DB + migrations | Bản ghi cũ che lỗi |
| Locale/timezone | Pin runtime/test plan | Screenshots đổi |
| Device image | Pin API/ABI/emulator version | CI drift |
| Keychain/Keystore | Dedicated test namespace/careful cleanup | Cross-test auth leaks |
| User gesture | Accessibility/test identifiers | Bấm nhầm vị trí |
| Cleanup | Teardown fixture and staging data | Cloud lab secrets persist |

### 30.1. Fake clock không có nghĩa đổi OS time bừa bãi

Retry scheduler và server expiry nên có injectable clock để test state logic. Việc chỉnh thời gian hệ thống trong một test có thể ảnh hưởng TLS cert, StoreKit sandbox, token expiry và những suites khác; khi không cần OS-level behavior, **dùng fake clock trong domain**. Nếu phải test time zone/calendar OS thực, tách suite và restore settings.

### 30.2. Một fake network không được che lỗi socket/reachability

Pure fake HTTP trả 500 kiểm retry logic; nhưng không kiểm DNS, TLS, connection reuse hay background URLSession. Bổ sung một integration client test trên virtual OS và vài physical network cases. Ghi rõ **fake contract assumption** để tránh hiểu nhầm test đã đi qua carrier.

### 30.3. Test accounts thuộc đúng môi trường

Tách test backend/Sandbox/Production, không dùng cùng user email/token/payment method để chạy automated tests. Khi test app login A→B, cả hai accounts phải là synthetic, cùng tenant hoặc khác tenant theo test case, với dữ liệu nằm trong namespace có thể dọn. Không dùng note thật của nhân viên để kiểm privacy.

## 31. Flaky tests: phân biệt race trong app và bất ổn môi trường

Một test lâu lâu fail trên Emulator không đồng nghĩa toàn bộ emulator vô dụng; một test pass 100 lần trên Simulator cũng không loại trừ race khi app vào background trên iPhone thật.

### 31.1. Các nguồn flake phổ biến

| Biểu hiện | Có thể do | Cách điều tra |
| --- | --- | --- |
| UI element chưa tìm thấy | Animation, state chưa idle, code lỗi | Semantics, await state |
| Backend chưa phản hồi | Network/mock leak, queue delay | Fake server contract, trace |
| AVD boot timeout | Host VM thiếu RAM/acceleration | CI capacity/emulator logs |
| XCUITest tap nhầm | Keyboard covering control, split view | Accessibility IDs, screenshots |
| Tests fail theo thứ tự | Shared DB/preferences | Isolation/clean setup |
| Test pass khi sleep 10s | Timing race chưa được giải | Deterministic wait/reducer |
| Push không đến trên device | Permissions/APNs token/provisioning/OS discretion | Separate provider vs handler |
| Worker không chạy trong một phút | OS scheduling discretion | Không gán exact-timer expectation |
| Performance fluctuates | CPU thermal/host load/build flags | Controlled physical measurements |
| Physical farm fail một model | Device lab instability hoặc app bug | Compare lab status/cross-device reproduction |

### 31.2. Quy trình triage

1. Lưu **test name, build SHA, device/OS/runtime, seed, locale, logs, screenshots/video/trace** (đã redact).
2. Chạy lại có giới hạn để đo xác suất fail; **không coi retry-pass = hoàn toàn không có lỗi**.
3. Xác định layer: domain logic, fake backend, OS integration, test harness hay hardware/OEM.
4. Với virtual, reproduce trên local AVD/Simulator cùng image/OS; với physical, thử cùng model hoặc model tương đương.
5. Giảm testcase còn tối thiểu, thay `sleep` bằng state-bound await; kiểm concurrency/clock.
6. Fix nguyên nhân, thêm regression test ở **tầng rẻ nhất** bắt được lỗi.
7. Nếu test flaky không ổn định, quarantine có owner/deadline và **không xóa test âm thầm**; critical security/data-loss test vẫn là release blocker nếu chưa chứng minh.
8. Track flake rate trong CI, không chỉ tổng số passes.

### 31.3. Thời gian chờ hợp lý khác “tăng timeout tới 5 phút”

Với UI element, chờ đến khi element ready + max bound; với OS background task trên device, **không có exact schedule guarantee**, nên test tiêu chí khác: state persists, eventual opportunity khi có điều kiện, manual/foreground fallback và telemetry. Một `Thread.sleep(300_000)` không khiến một deadline không tồn tại thành deterministic.

## 32. Test evidence và quyền kết luận

Một dòng “PASS” chỉ có giá trị khi đi kèm điều kiện chạy:

~~~yaml
# Example only. Do not treat as an executed test report.
case_id: FN-PHOTO-042
build_sha: "example-sha"
platform: "android"
environment: "physical"
device_model: "mid-range-oem-profile"
os_version: "supported-os-example"
network: "real-WiFi-to-cellular-handover"
power: "battery-saver-enabled"
account: "synthetic-test-A"
result: "PASS"
observed: "single logical remote attachment, ACK persisted"
artifacts: ["redacted-log-ref", "test-run-ref"]
limitations:
  - "not representative of all carriers"
  - "single device model tested"
~~~

**Đừng lưu raw purchase tokens, location traces thật, note bodies hoặc camera roll** trong artifacts chỉ để chứng minh test. Nếu cần GPS hiện trường, chỉ lưu dữ liệu đã tổng hợp/consented, giảm độ chính xác hoặc xóa theo retention. Screenshots/video của test device có thể chứa PII; review trước khi upload vào CI artifact store.

### 32.1. Ba câu hỏi trước khi viết “đã kiểm thử”

1. **Điều kiện môi trường cụ thể nào đã tồn tại?** OS version, emulator image/device model, capability, account, network, build mode.
2. **Test chứng minh một mệnh đề nào?** UI visible, local persisted, server ACK, hardware quality, battery budget hay chỉ parser.
3. **Điều gì vẫn chưa được chứng minh?** Phần cứng khác, OS scheduling tự nhiên, user data, carrier thực, privacy/production signing.

### 32.2. Phân loại kết quả

- **PASS:** mệnh đề được kiểm và đã đạt trong môi trường nêu rõ.
- **FAIL_APP:** lỗi thuộc ứng dụng/contract trong điều kiện test hợp lệ.
- **FAIL_INFRA:** môi trường không cung cấp điều kiện (AVD crash, lab outage).
- **SKIP_UNSUPPORTED:** device/OS không có capability và use case có fallback hợp lệ.
- **INCONCLUSIVE:** thiếu bằng chứng (ví dụ system không cấp BG task window).
- **NOT_RUN:** chưa chạy, tuyệt đối không đánh PASS.

Một bộ suite cần thống kê **SKIP/INCONCLUSIVE** rõ, không chỉ 100% pass của các tests đã chạy nếu những ca critical thực tế đều bị skip.

## 33. Case Study FieldNotes: phân bổ một chuỗi kiểm thử qua ba môi trường

### 33.1. Bối cảnh giả định

~~~text
App: FieldNotes, Android + iOS native
User: test-A, test-B (synthetic)
Note: NOTE-204, text ~2 KB
Attachment: PHOTO-204, image ~40 MB
User policy: photo upload only on unmetered + charging
Text policy: any connected network, if account authorized
Offline: user can save/edit without internet
Backend: idempotent operation ID + server ACK
Known risk: process death, account switch, stale background callback

Release goals (team-defined examples):
- No local note/data loss after process recreation
- No PHOTO-204 uploaded under account B token if owned by A
- No duplicate remote attachment if HTTP ACK lost
- Photo respects user network/power preference
- UI reports "Saved locally" until verified server ACK
- Real-device camera/thermal/background behavior verified
~~~

Đây là **một tình huống tổng hợp minh họa**. Nó không phải bộ dữ liệu PRACTICE_CONTEXT từ Prime và không mang tính toán doanh thu, OS SLA hay kết quả kiểm thử đã chạy.

### 33.2. Phân bổ theo rủi ro (không lặp test đắt vô ích)

| ID | Giả thuyết cần kiểm | Host unit | Virtual Android/iOS | Physical | Loại bằng chứng |
| --- | --- | --- | --- | --- | --- |
| FN01 | Edit offline không mất state | Repository transaction | DB/API runtime | Reboot/first unlock | Local note intact |
| FN02 | Khi offline UI ghi “Đã lưu trên máy” | State reducer | Compose/XCUITest | Smoke | Correct label |
| FN03 | Text eligible khi network connected | Pure policy | Worker/Task handler | Background observation | Eligibility ≠ launch |
| FN04 | Photo đợi UNMETERED + charging | Pure AND truth table | Android constraints/iOS app policy | Real network+power | No improper upload |
| FN05 | Server commit nhưng ACK mất | Fake server/idempotency | Transport integration | Targeted E2E | One logical attachment |
| FN06 | User A logout, B login | State+owner guard | End-to-end account switch | Physical security smoke | No cross-account leak |
| FN07 | App process bị OS kill | Durable state machine | Process recreation integration | Physical OS kill/reopen | Same op ID |
| FN08 | Camera chụp ảnh đủ lớn | EXIF parser/canned images | Camera permission/preview flow | **Real photo** | Actual JPEG/HEIC/metadata |
| FN09 | Wi-Fi↔cellular khi upload | Retry network fake | Controlled network variation | **Real handover** | Resume/duplicate safety |
| FN10 | Background work khi screen off | Scheduling policy | Handler/worker test | **OS discretionary** | Pending+ACK over windows |
| FN11 | Ảnh 40MB không quá nhiệt/OOM | Buffer/chunk logic | Memory smoke | **Low/mid device** | Peak RAM/temp/encode |
| FN12 | Giao diện có thể dùng TalkBack/VoiceOver | Semantic labels | Virtual accessibility | **Physical QA** | Usable voice navigation |
| FN13 | Release entitlements và permissions đúng | Config lint | Debug/sim test | **Release-like build** | Signed capabilities |
| FN14 | Restore account sau mất mạng | Auth state machine | Fake backend/SDK | Physical auth provider | No wrong tenant |
| FN15 | API 409 conflict không ghi đè note | Pure merge policy | HTTP integration | Optional smoke | Conflict UX |
| FN16 | No-GMS Android fallback nếu hỗ trợ | Policy/feature gate | AOSP AVD | Physical no-GMS nếu thị trường cần | Correct fallback |

**Quan trọng:** FN04 trên Android có `WorkManager.RequiresCharging/UNMETERED`, nhưng iOS BGTaskScheduler không có một flag tương đương UNMETERED; cần app-side/network policy. **Không viết một test “unmetered flag đã true trên iOS BGTaskScheduler”** vì đó không phải hợp đồng OS được hỗ trợ như Android.

### 33.3. Kịch bản kiểm thử theo ba lượt

**Lượt A — L0 host unit (trước mọi UI):**

~~~text
Setup:
  NOTE-204 saved offline, operationId=OP-TEXT-204
  PHOTO-204 staged 40 MB, operationId=OP-PHOTO-204
  FakeNetwork=OFFLINE, FakeCharging=false

Assertions:
  note commit durable in repository contract
  text/picture outbox PENDING
  photo decision WAIT_NETWORK
  after METERED+charging -> still WAIT_NETWORK
  after UNMETERED+notCharging -> WAIT_CHARGING
  after UNMETERED+charging -> ELIGIBLE
  after account A logout -> BLOCK_AUTH for A upload
  duplicate HTTP retry uses same operationId
~~~

**Lượt B — L1/L2 Emulator và Simulator:**

~~~text
Android:
  AVD, test account and fake backend
  save note offline in real Room/SQLite
  user rotates activity; note still present
  WorkManager test wiring and UI pending state
  simulate network/battery constraints
  verify API request and persisted ACK
  verify logout A/login B guard

iOS:
  Simulator, XCTest/XCUITest
  save note in test SQLite/Core Data/SwiftData stack
  navigate/recreate scene and inspect state
  URLSession fake server/transport errors
  BGTask handler cancellation in controlled test harness
  locked/unsupported state uses placeholder
  verify A/B owner guard and pending UX
~~~

**Lượt C — L3 physical acceptance:**

~~~text
Android phone + iPhone:
  real 40MB photo capture/import
  real Wi-Fi -> cellular handover during upload
  unplugged -> charging and battery saver conditions
  screen off; observe OS scheduling (no exact deadline)
  system process termination and app reopen
  A logout -> B login during pending upload
  release-like app signed and permissions configured

Evidence:
  local file and DB persist; same operation IDs
  network/power preference not bypassed
  backend has one logical attachment after retries
  no cross-account upload
  real-device memory/thermal/frames measured
  all outstanding work displayed honestly
~~~

### 33.4. Tính số lượng test trong kế hoạch mẫu

Giả sử mỗi đợt build có:

- **18 host unit cases** cho policy/owner/idempotency.
- **8 Android Emulator integration/UI cases** cho Room, WorkManager, navigation và error states.
- **7 iOS Simulator integration/UI cases** cho SwiftUI, URLSession, app state và auth.
- **6 physical acceptance cases** dùng Android/iPhone cho hardware/background/network/permission.

Tổng **39 test cases được thiết kế** (18 + 8 + 7 + 6), **không phải 39 môi trường/test executions**. Nếu 6 physical cases chạy trên 2 models thì có thể thành nhiều executions; không cộng nhầm cases với device × executions. **Những số này chỉ là phép tính ví dụ**, chưa có test nào được thực sự chạy trong bài.

### 33.5. Quyết định phát hành theo case

| Tình huống | Verdict minh họa |
| --- | --- |
| L0/L1 pass nhưng FN08 camera physical chưa chạy | NOT READY: missing hardware evidence |
| OS BGTask không launch ngay, nhưng pending/restore đúng | Không auto fail nếu không có OS SLA; ghi INCONCLUSIVE với natural scheduling |
| FN06 A token được dùng upload B note | **BLOCK RELEASE** dù 99% tests pass |
| FN05 duplicate remote attachment sau ACK lost | **BLOCK RELEASE** do data integrity |
| FN11 jank p95 vượt team threshold trên mid-range | Fix hoặc documented exception/rollout decision |
| Một external lab physical device không boot | FAIL_INFRA, rerun trên device khác; chưa kết luận app pass |
| AV test screenshot khác do renderer/image drift | Điều tra baseline/toolchain trước khi kết luận layout bug |

## 34. Ma trận 50 tình huống nên phân bổ theo môi trường

Quy ước: **U** = host unit; **A** = Android Emulator; **S** = iOS Simulator; **P** = physical Android/iOS phù hợp; dấu **+** biểu thị nhiều tầng **bổ sung**, không phải test cùng script lặp vô ích.

| ID | Rủi ro/câu hỏi | Nơi chạy | Bằng chứng chính |
| --- | --- | --- | --- |
| TC01 | Email/form validation | U + A/S | Input errors và semantics |
| TC02 | Domain merge conflict | U + A/S | No overwrite |
| TC03 | Auth token refresh single-flight | U + A/S | One refresh, replay safe |
| TC04 | A logout/B login khi request pending | U + A/S + P | No cross-account token |
| TC05 | Local DB migration v1→v2 | U + A/S | Data intact/schema valid |
| TC06 | Note saved offline | U + A/S | Durable local note |
| TC07 | Server ACK lost | U + A/S | One remote logical operation |
| TC08 | HTTP 401/403/409/429 | U + A/S | Correct error UX/retry |
| TC09 | Android back navigation | A + P smoke | Correct state restoration |
| TC10 | iOS scene switch/modal | S + P smoke | Correct navigation |
| TC11 | Android API minimum | A + P as needed | Compatible components |
| TC12 | iOS minimum deployment | S + P as needed | Availability guards |
| TC13 | UI small phone/long text | A/S + P smoke | No clipping |
| TC14 | Tablet/fold adaptive layouts | A/S + P if supported | Responsive content |
| TC15 | TalkBack/VoiceOver semantics | A/S + P | Assistive navigation |
| TC16 | Dark/large text/RTL | A/S + P smoke | Clear layout |
| TC17 | Android Runtime permission deny | A + P | No unauthorized access |
| TC18 | iOS camera permission denied | S policy + P | Correct camera fallback |
| TC19 | Camera capture low light | U sample + P | Image quality |
| TC20 | 40MB photo encode/memory | A/S smoke + P | OOM/thermal threshold |
| TC21 | Geolocation route calculation | U + A/S | Correct map behavior |
| TC22 | GPS accuracy on streets | P | Real GNSS distribution |
| TC23 | BLE peripheral disconnect | U fake + P | Reconnect with hardware |
| TC24 | NFC tag detection | U parser + P | Actual tag read |
| TC25 | Fingerprint/Face ID UI states | A/S + P | Prompt/fallback/lockout |
| TC26 | StrongBox/Secure Enclave keys | U policy + P | Hardware protection |
| TC27 | Keychain/File Protection after reboot | S fallback + P | First unlock behavior |
| TC28 | WorkManager constraints | U + A + P | Policy + OS |
| TC29 | BGTaskScheduler expiration | U + S + P | Cancellation/recovery |
| TC30 | Real Doze/OEM background limits | P | Scheduling variance |
| TC31 | Wi-Fi↔4G handover | U fake + P | Transport recovery |
| TC32 | Captive portal/DNS failure | U + A/S + P | Error handling |
| TC33 | Battery 5% state UI | U + A | Policy output |
| TC34 | Actual battery drain/hour | P | Real energy |
| TC35 | Startup p95/frame jank | P | Real hardware benchmark |
| TC36 | Screen reader focus after modal | A/S + P | Accessible order |
| TC37 | Google Play Billing UI | A Play image + P | Correct store integration |
| TC38 | Apple StoreKit purchase | S StoreKit Test + P | Signed account flow |
| TC39 | Android FCM notification | A supporting image + P | Foreground/background delivery |
| TC40 | iOS local simulated push | S + P APNs E2E | Handler vs real delivery |
| TC41 | Exported Android share target | A + P smoke | Safe content URI |
| TC42 | iOS Share Extension | S + P | NSItemProvider file lifetime |
| TC43 | App Groups/entitlements Release | S + P | Shared container correct |
| TC44 | Widget home/lockscreen | A/S + P | Privacy and host behavior |
| TC45 | Android OEM notification handling | P | Vendor OS behavior |
| TC46 | AVD startup/CI test isolation | A | Repeatable virtual run |
| TC47 | XCUITest launch arguments/seed | S | Repeatable setup |
| TC48 | Physical install/upgrade from RC | P | Schema/permissions/signing |
| TC49 | Low RAM + memory pressure | A/S prelim + P | No data loss/crash |
| TC50 | Multi-day offline resume | U fake time + A/S + P | Persistent backlog/recovery |

### 34.1. Đừng chuyển mọi TC thành physical full E2E

Nếu có 50 test cases × 10 models, không nhất thiết cần 500 executions mỗi PR. Dùng host/unit, virtual matrix rộng rồi một **physical high-risk subset**; release candidate tăng physical coverage theo market mix và bugs. Ngược lại, không dùng “cost savings” để loại bỏ **TC04/07/19/26/27/30/34/35** khi các feature đó là cốt lõi của sản phẩm.

### 34.2. Mọi P test phải có model/capability cụ thể

“Test camera trên P” không có nghĩa tất cả physical phones đều có cùng sensor. Record model, OS/build, camera type, orientation, input sample, permissions, charging/thermal/network conditions và artifact URI đã redact. Khi case đòi BLE/NFC, peripheral/tag model/firmware cũng nằm trong test fixture.

## 35. Anti-patterns khi chọn môi trường kiểm thử

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Mọi test đều chạy trên điện thoại thật | Chậm, đắt, khó tái lập, unit bugs trễ phát hiện | Domain/unit trên host, UI trên virtual, physical theo risk |
| Chỉ chạy trên Emulator/Simulator rồi cho phép phát hành | Không kiểm phần cứng/nhiệt/pin/OEM | Physical release gate |
| Dùng Android Emulator để đánh giá iOS | Không cùng platform/runtime | Apple Simulator hoặc iOS device |
| Gọi simulator là emulator và suy fidelity như nhau | Khác kiến trúc, hardware capabilities | Nêu đúng công cụ/OS/limits |
| Android AVD profile Pixel coi là Pixel thật | Không đúng SoC/camera/modem | Physical Pixel/device tier |
| Apple Simulator iPhone tên mới nhất coi là phần cứng mới nhất | Host Mac CPU/GPU khác | Device benchmark |
| So startup emulated 0,7s với physical 1,2s | Không cùng môi trường đo | Same model/build baseline |
| Đo % battery thật từ slider AVD | Chỉ là simulated battery state | Power test trên physical |
| Dùng `Thread.sleep` để chờ network/animation | Flaky/slow | Fake clock, idling, bounded condition |
| UI test 100 bước chứa mọi logic nghiệp vụ | Khó debug, chậm | Unit logic + một số E2E critical |
| Ấn nút login pass tức auth đã an toàn | Server authorization chưa kiểm | Backend API/security tests |
| App launch trên AVD có Google APIs nhưng prod target no-GMS | Che compatibility issue | AOSP/no-GMS test khi supported |
| Camera emulator nhận ảnh đẹp -> camera quality pass | Chỉ canned scene/webcam | Real sensor/low-light |
| GPS giả tọa độ X -> location accuracy pass | Không có GNSS error/noise | Field physical |
| Fingerprint simulated success -> Secure Enclave/StrongBox verified | Không có physical security proof | Biometric/Keystore physical |
| Simulator không thể nhận push bất kỳ | Sai với `simctl push` và một số sandbox APNs | Phân biệt simulated, sandbox và physical |
| `simctl push` pass -> APNs production pass | Không kiểm provider/relaunch/rate limits | Signed physical E2E |
| App Store/Google purchase fake -> paid entitlement pass | Không có verify/ownership | Sandbox/backend verified purchase |
| BGTask debug force-launch -> có SLA thực | OS tự quyết định scheduling | Physical observations, no exact deadline |
| Android force-stop = OS process death | Lifecycle semantics khác | Test riêng OS kill, force-stop và UI close |
| Emulator Wi-Fi on = server reachable | DNS/TLS/API vẫn lỗi | Fake HTTP error + actual network |
| 1 screenshot preview = accessibility pass | Semantics/VoiceOver/gestures chưa kiểm | Automated semantics + physical a11y |
| Chỉ test phone nhỏ, bỏ tablet/foldable dù app support | UI/insets/lifecycle regressions | Responsive virtual + target physical |
| Test trên mọi device combo cho mỗi PR | Quá chậm/chi phí cao | Risk/pairwise + dedicated critical combos |
| Bỏ physical vì release deadline | Không có hardware evidence | Risk acceptance rõ, không gọi pass |
| Vài physical test pass -> mọi device đều pass | Overgeneralization | Device model/OS coverage report |
| Dùng screenshots thật với email/token người dùng | Lộ dữ liệu | Synthetic fixtures/redacted artifacts |
| Gộp SKIP thành PASS | Che gaps capability | PASS/FAIL/SKIP/INCONCLUSIVE riêng |
| Inconclusive OS scheduling -> tự đánh success | Không có bằng chứng | Đánh inconclusive, kiểm invariant/retry |
| Flaky test retry vô hạn tới khi xanh | Che race/app bug | Triage và giới hạn retry |
| Thay đổi emulator image không lưu version | Không reproduce regression | Pin toolchain/images |
| Chạy virtual smoke nhưng gọi “physical gate completed” | Báo cáo sai | Report test environment |
| Benchmark với Debug build đang profiler | Overhead làm sai số | Release/profileable physical |
| Chỉ test ở Wi-Fi nhanh của văn phòng | Bỏ sót handover/captive portal | Real network scenarios + fake failures |
| Test photo thật trong release nhưng không kiểm content URI/file retention | Mất local data sau app kill | Durable storage/reconcile tests |
| Cloud physical farm = test mọi carrier/địa điểm | Lab RF không đại diện hiện trường | Field test khi yêu cầu |
| Dùng prod user/payment token để làm test | Rủi ro privacy/fraud/cost | Sandbox/synthetic accounts |
| Manual test không lưu thiết bị/OS/build | Không thể giải thích result | Evidence metadata/repro |
| Test UI bằng tọa độ cứng trên nhiều kích thước | Flaky, accessibility tệ | Semantic IDs/roles |
| Test chỉ “không crash” khi camera denied | Chưa kiểm UX/business outcome | Assert fallback và data preservation |
| Dùng 100% unit coverage làm proof camera quality | Lẫn test coverage với fidelity | Coverage + physical acceptance |
| Bỏ ranh giới Android/iOS khi dùng Flutter/KMP | Native integrations bị thiếu | Shared domain tests + native device gates |

### 35.1. Quy tắc báo cáo

Mọi câu “đã test trên thiết bị thật” cần có **model/OS/build/test conditions**. Mọi câu “đã test offline” cần nói có kiểm **local persistence, no data loss, retry và eventual ACK** hay chỉ bật Airplane Mode 5 giây. Mọi câu “đã đạt hiệu năng” cần có physical benchmark protocol và threshold đúng device tier.

## 36. Bài tập thực hành A–Z

Các bài ưu tiên **quyết định môi trường và loại bằng chứng**, không chỉ liệt kê công cụ. Trừ khi có dữ liệu khác, dùng FieldNotes và giả định ở mục 33; các con số đều là minh họa.

### Bài A — Chọn tầng cho quy tắc thuần

Kiểm một hàm `canSyncPhoto` với bốn inputs: network, charging, auth, local file saved. Chạy trên JVM, Android Emulator, Simulator hay máy thật trước? Test thêm tầng nào để xác nhận OS constraints?

### Bài B — Camera low light

Sản phẩm hứa chụp mã QR trong ánh sáng yếu. Emulator có camera scene và test pass. Đã đủ phát hành chưa? Nêu corpus ảnh và loại physical tests cần thiết.

### Bài C — Thời gian startup

Một iOS Simulator trên Mac đo startup 0,5 giây, iPhone cũ của khách mở app 2,2 giây. Giá trị nào dùng release threshold? Những điều kiện benchmark cần pin?

### Bài D — Pin thấp

Android Emulator giả battery 5%, ứng dụng hiển thị “Đang hoãn upload ảnh”. Nó chứng minh gì và không chứng minh gì về pin tiêu thụ/nhiệt?

### Bài E — NFC/BLE

App dùng một thiết bị BLE ngoài để đọc số đo. Lập ba tầng test: protocol parser, connection state machine và physical radio/peripheral.

### Bài F — APNs trên Simulator

Developer nói “iOS Simulator không thể nhận bất kỳ push nào”, tester khác nói “`simctl push` pass nghĩa APNs production ổn”. Cả hai khẳng định sai ở đâu?

### Bài G — Google Play image

Một test BillingClient fail trên AOSP AVD không có Play Store. Đó có phải bug BillingClient không? Chọn image/test physical nào?

### Bài H — Minimum OS

Ứng dụng target Android API cũ nhất được hỗ trợ và iOS cũ nhất. Lập virtual matrix nào bắt compatibility regressions sớm?

### Bài I — Process death

Test chỉ rotate màn hình, lưu note trong singleton RAM rồi mở lại thấy text. Đã chứng minh process death recovery chưa? Thiết kế lại test.

### Bài J — Force-stop khác OS kill

Vì sao `adb shell am force-stop` không mô phỏng chính xác app process bị OS kill do thiếu RAM? Hai test cần assert điều gì?

### Bài K — Background tasks

Một iOS BGProcessingTask được debug launch ngay trên Simulator, đội dự đoán ngoài đời sẽ sync trong 1 phút sau cắm sạc. Vấn đề bằng chứng là gì?

### Bài L — Server ACK mất

Trên thiết bị thật user upload ảnh, backend đã commit nhưng response mất. Có cần test logic idempotency bằng 100 real-device uploads không? Đề xuất cách chia test.

### Bài M — Nhiều models giống nhau

QA có 5 flagship Android cùng hãng nhưng không có máy RAM thấp. Đây có phải tập thiết bị đại diện tốt không? Hãy sửa.

### Bài N — UI localization

Bốn locales, ba screen sizes và dark/light. Có cần chạy toàn bộ tổ hợp trên physical devices cho mỗi PR không? Có tổ hợp nào nên bắt buộc explicit?

### Bài O — XCUITest trên iPhone Simulator

Một test tìm app.buttons["new_note"] và tap pass, nhưng tính năng “chụp ảnh” crash trên iPhone thật. Vì sao test đầu không bao trùm lỗi thứ hai?

### Bài P — Failing permission dialog

Android Compose UI test bấm button trong app nhưng permission screen là UI do OS quản lý. Nên dùng tool gì để điều khiển phần ngoài app khi cần?

### Bài Q — Test Lab physical vs field RF

Firebase Test Lab physical device pass upload qua mạng lab. Đội muốn tuyên bố app chịu được mọi Wi-Fi↔4G handover trên đường. Có hợp lý không?

### Bài R — Tính test cases vs executions

Kế hoạch FieldNotes có 18 unit, 8 Android virtual, 7 iOS virtual và 6 physical cases. Có tổng bao nhiêu **test cases thiết kế**? Nếu 6 physical cases mỗi cái chạy 2 physical models, riêng phần physical có bao nhiêu executions (giả định mỗi test một lần mỗi model)?

### Bài S — RiskScore

Dùng `S×L×G` của mục 27, test data leak account A→B có S=5, L=2, G=1. Điểm bao nhiêu? Có được bỏ physical/security gate vì score thấp không?

### Bài T — ATD cho screenshot

Team dùng Android ATD để so screenshot pixel-perfect UI animation/graphics. Tài liệu Android cảnh báo điều gì? Thay bằng test target nào?

### Bài U — Keychain/Data Protection

iOS Simulator có thể đọc local test file khi app đang chạy, nhưng physical iPhone sau reboot chưa unlock lại không đọc được. Môi trường nào cần test và policy nào phải giữ?

### Bài V — Account A/B và cloud lab

Team định login bằng tài khoản nhân viên thật trên Firebase Test Lab rồi chụp screenshots làm bằng chứng. Rủi ro và giải pháp?

### Bài W — Flaky UI test

Test pass sau khi tăng `Thread.sleep` từ 2 lên 30 giây. Điều gì vẫn chưa được chứng minh? Đề xuất điều kiện wait/fixtures tốt hơn.

### Bài X — STOP vs INCONCLUSIVE

Một BG task trên iPhone không được OS launch trong cửa sổ test. App không crash, pending data còn nguyên. Test có được ghi PASS “background scheduler runs every 10 min” không? Ghi result nào?

### Bài Y — 50 cases và 10 devices

Có 50 ca trong mục 34 và 10 device configs. Có bắt buộc chạy 500 executions mỗi PR không? Cách chọn subset nào bảo vệ critical risk?

### Bài Z — Kế hoạch phát hành MVP

Bạn có 1 Android midrange, 1 iPhone cũ, Android Emulator và iOS Simulator, ngân sách 4 giờ trước RC. Phân bổ test theo bốn cổng để đánh giá app FieldNotes có offline notes, camera và background sync; nêu hai rủi ro chưa được bao phủ.

## 37. Gợi ý tự đối chiếu bài tập

<details>
<summary>Mở đáp án A–Z và tiêu chí chấm</summary>

- **A:** Chạy unit logic trên JVM/Swift equivalent trước, vì deterministic và không cần device. Android tiếp theo kiểm WorkManager constraints trên AVD; iOS kiểm app-side eligibility/BGTask integration trên Simulator. Real network/power scheduling cần physical device.
- **B:** Chưa đủ. Dùng corpus QR ở ánh sáng/góc/nhòe khác nhau cho pure image pipeline, virtual cho permission/camera flow, physical low-light trên nhiều camera tiers để đo recognition rate, latency, autofocus và user UX.
- **C:** Dùng physical iPhone target tier để đặt threshold. Pin build mode, OS, model, device thermal state, screen, cold/warm start, background noise, sample count và percentile; Simulator là debug signal, không production performance.
- **D:** Chứng minh UI/policy phản ứng với battery state giả. Không chứng minh energy draw, thermal throttling, real discharge rate hay background scheduler thực; cần physical battery/thermal test.
- **E:** Parser/CRC bằng unit, connection retries bằng fake BLE adapter ở unit/virtual integration, pairing/reconnect/throughput/RF interference trên physical phone + actual peripheral/firmware.
- **F:** Apple Simulator hỗ trợ simulated `simctl push` và một số sandbox APNs configurations, nên “không thể” là sai. Simulated push pass không chứng minh production provider token/signing/background/Lock Screen trên physical iPhone.
- **G:** Không nhất thiết bug; chọn Google Play-enabled AVD với account/license test khi cần Billing và physical GMS test cho production-like behavior; AOSP/no-GMS AVD dùng để test fallback nếu supported.
- **H:** AVD min Android API + representative/current API, iOS Simulator min supported runtime + latest runtime, và physical targeted checks cho OS permission/security behaviors; pin build versions, không cần mọi API × screen × locale mỗi PR.
- **I:** Chưa. Rotation/recreate không giống process death. Persist note/outbox/file local, terminate process theo test harness đúng, relaunch with fresh dependencies, assert same note/operation IDs; physical thử OS kill/reboot.
- **J:** Force-stop package có OS semantics khác memory pressure kill và hạn chế background. Test OS termination recovery riêng, user force-stop recovery sau manual reopen riêng; không hứa worker auto-relaunch.
- **K:** Debug force launch chỉ chứng minh handler/expiration path, không chứng minh hệ thống sẽ chọn lịch sau 1 phút. Physical test actual scheduling với SLO chỉ mang tính mục tiêu, không hard timer.
- **L:** Không. Unit fake server ACK-lost + idempotency ledger, virtual HTTP integration + process interruption; physical chỉ chạy một số handover/device E2E critical. Repeated production-like uploads không thay server uniqueness.
- **M:** Không có diversity; thêm mid/low RAM, khác OEM/chipset, minimum OS, physical camera/background targets. Virtual giữ OS/screen breadth.
- **N:** Không cần physical exhaustive. Pairwise/risk-based virtual matrix, explicit critical combinations như RTL+font max+small screen nếu UI risk cao; physical a11y representative.
- **O:** XCUITest navigation chỉ chứng minh button/editor; camera hardware, capture API, sensor/permissions và memory là các rủi ro khác, cần physical feature tests.
- **P:** UI Automator cho cross-app/system UI; Compose/Espresso cho app UI, với permission state setup rõ và không phụ thuộc bấm tọa độ.
- **Q:** Không. Lab device network khác real carrier handover/coverage/captive portal; thêm controlled field test hoặc network lab có model rõ và limitations.
- **R:** **39 test cases** (18+8+7+6). Nếu 6 physical cases chạy trên 2 models thì **12 physical test executions** (6×2), chưa tính reruns/shards và virtual executions.
- **S:** 5×2×1 = **10**. Không được bỏ security release gate: account leak là blocker theo severity/policy, vượt quy tắc điểm số.
- **T:** ATD tối ưu automated tests và có hạn chế screenshot phụ thuộc hardware rendering. Dùng normal emulator với rendering phù hợp, physical target cho visual/perf verdict.
- **U:** Physical iPhone cần test protected data/Keychain với lock/reboot/first unlock. Không hạ file protection chỉ vì Simulator hoạt động; dùng fallback/defer theo threat model.
- **V:** Rủi ro lộ PII, tài khoản, token qua shared lab/artifacts và mất quyền kiểm soát retention. Dùng synthetic accounts, scoped sandbox credentials, redacted logs, cleanup + ACL.
- **W:** Sleep dài có thể giấu race; không chứng minh app đồng bộ đúng. Chờ state/element/HTTP fake ACK bằng bounded conditions, seed data, use test clock and idling strategy.
- **X:** Không: thiếu evidence cho timer claim. Ghi `INCONCLUSIVE` cho natural scheduling, riêng state persistence/recovery có thể PASS; bỏ exact-time claim và thêm physical observation/monitoring.
- **Y:** Không. Unit tất cả domain cases, virtual broad API/locale/screen combos và physical subset theo risk, plus explicit critical combinations; chọn test executions có coverage rationale.
- **Z:** Ví dụ: 30 phút unit/contract, 45 phút Android AVD và iOS Simulator smoke (song song khi resources cho phép), 120 phút physical camera/offline/process/account tests, 45 phút fix/triage/RC report. Đây chỉ là thời lượng nhóm tự lập, không phải dự báo OS. Rủi ro còn lại: iPad/foldable/OEM khác và long-duration battery/carrier/scheduler observation. **Nếu critical acceptance thiếu evidence, không biến giới hạn thời gian thành PASS.**

</details>

### 37.1. Rubric đánh giá lời giải

Một lời giải tốt cần có:

1. **Một phát biểu cần chứng minh**, không chỉ nêu công cụ.
2. **Môi trường rẻ nhất đủ chứng minh phần logic** của phát biểu.
3. **Môi trường physical** cho hardware/operational risk khi cần.
4. **Bằng chứng/điều kiện chạy/thiết bị/OS/build/fixture** được xác định.
5. **Một giới hạn chưa được chứng minh**, tránh khẳng định toàn bộ thế giới từ một test.
6. **Release decision** rõ: pass, fail, skip unsupported, inconclusive hoặc not run.

Nếu người học trả lời “tất cả test trên emulator là được” hoặc “mua thật 100 lần trên máy thật chắc hơn”, người học chưa phân biệt **fidelity, determinism, cost và risk**.

## 38. Checklist trước khi phát hành chiến lược kiểm thử

**Phân bổ tests đúng tầng**

- [ ] Đã phân biệt host unit, Android Emulator, Apple Simulator và physical devices.
- [ ] Mỗi test có requirement, expected behavior và failure risk.
- [ ] Test level không bị nhầm với loại thiết bị: UI test có thể ở virtual và physical.
- [ ] Business logic/policy/idempotency có unit tests deterministic.
- [ ] OS integration có Android instrumented và iOS runtime integration suites.
- [ ] Hardware-specific features có physical acceptance criteria.
- [ ] Không dùng emulator/simulator performance numbers làm production benchmark.
- [ ] Test không hỗ trợ trên virtual được chuyển physical hoặc mark unsupported, không bỏ silently.
- [ ] Có selection rationale và gap report với những device/tính năng chưa thử.
- [ ] Risk-score không vượt security/privacy/data-loss release blockers.

**Android Emulator và CI**

- [ ] AVD images/API/ABI được pin trong CI.
- [ ] Có min supported API và API hiện hành/đại diện.
- [ ] Có lựa chọn Google Play-enabled vs AOSP/no-GMS đúng sản phẩm.
- [ ] Battery/location/fingerprint/sensor simulations dùng để test state không tuyên bố hardware fidelity.
- [ ] `src/test` chứa pure/domain tests; `src/androidTest` chứa instrumented/UI tests.
- [ ] Compose/Espresso/UI Automator được chọn đúng UI boundary.
- [ ] Đã xét thay đổi test environment APIs v2 của Compose theo version pin.
- [ ] Có Idling/condition waiting; không lạm dụng `Thread.sleep`.
- [ ] Gradle managed devices/ATD đúng AGP; screenshot tests không dựa ATD rendering khi unsupported.
- [ ] Test fixture có reset DB, permissions, accounts và emulator state.
- [ ] Launcher/font/locale/rotation tests trên virtual phù hợp.
- [ ] Có physical OEM test cho Doze, vendor policies, camera, power và foreground restrictions.
- [ ] Macrobenchmark/performance release gate chạy physical release-like build.
- [ ] Device lab ghi device capacity/stability/quotas và data cleanup.

**iOS Simulator và thiết bị thật**

- [ ] Xcode scheme/test plan/destinations được pin.
- [ ] Có Simulator trên minimum supported và runtime đại diện.
- [ ] XCUITest dùng accessibility identifiers và deterministic fixtures.
- [ ] UI simulation không được báo như hardware performance.
- [ ] Push thử theo khả năng Simulator thực tế; không nói không thể/production-complete tuyệt đối.
- [ ] `Transaction.currentEntitlements`/StoreKit Testing không bị nhầm với server purchase verification.
- [ ] App Group/Keychain/entitlements có release-like physical QA.
- [ ] Camera/mic/GNSS/BLE/NFC chỉ được kết luận sau physical khi feature dùng.
- [ ] BGTask debug handler tests không được ghi là exact OS scheduling SLA.
- [ ] Lock/reboot/first-unlock/Data Protection được kiểm trên physical.
- [ ] Xcode `xcodebuild` examples được thay scheme/destination thực, không dùng placeholder ID trong CI thật.
- [ ] iPad/multiwindow/accessibility physical được xét nếu sản phẩm hỗ trợ.

**Mạng, lifecycle, security và offline**

- [ ] Có test offline save trên repository và trên OS runtime.
- [ ] Có test request timeout/429/401/409/5xx với fake API.
- [ ] Có test server ACK lost và idempotent retry với operationId ổn định.
- [ ] Có test process death, rotation, force-stop/quit riêng, không đánh đồng.
- [ ] Có test network Wi-Fi↔mobile thật nếu app dùng upload lớn.
- [ ] Có test A logout/B login khi task pending, không leak data/token.
- [ ] Có test secure storage/biometric/lockscreen trên physical nếu feature cần.
- [ ] Không dùng dữ liệu người dùng thật trong test lab/CI.
- [ ] Có recovery khi OS background opportunity không đến ngay.
- [ ] Pending state/last verified state được UI diễn đạt đúng.
- [ ] Release QA tôn trọng permission/consent, không tự bật camera/GPS ngoài use case.

**Hiệu năng, bằng chứng và vận hành**

- [ ] Startup/frame/memory/battery có physical methodology và baseline.
- [ ] Không so trực tiếp numbers Emulator/Simulator với actual hardware.
- [ ] Không dùng Debug build/profiler như release performance verdict.
- [ ] Có multiple runs/percentiles và device/thermal/network metadata.
- [ ] Có một physical model RAM thấp hoặc mid-range khi market cần.
- [ ] Có test a11y TalkBack/VoiceOver theo bề mặt OS.
- [ ] Có quy trình triage flaky test, không retry tới khi xanh vô hạn.
- [ ] Report tách PASS/FAIL_APP/FAIL_INFRA/SKIP/INCONCLUSIVE/NOT_RUN.
- [ ] PR green không tự đánh physical release gate pass.
- [ ] Mỗi physical acceptance có model/OS/build/permissions/network evidence.
- [ ] Có redaction/ACL/TTL cho screenshots, device logs, videos, test artifacts.
- [ ] Có owner và deadline cho các test bị skip/không thể thực thi.
- [ ] Device matrix được cập nhật theo crash/ANR/telemetry sau rollout.
- [ ] Đã rà test gaps trước khi cho phép staged production rollout.

## 39. Tổng kết

- **Chọn môi trường theo mệnh đề cần chứng minh.** Unit tests giải bài toán logic nhanh; Emulator/Simulator kiểm OS integration và UI; physical devices kiểm hardware/performance/background conditions thật.
- **Android Emulator và Apple Simulator không phải hai tên gọi cho cùng hệ thống**, và không mô phỏng toàn bộ camera, modem, thermal, secure hardware hoặc trạng thái nguồn của thiết bị đích.
- **Giả lập pin/GPS/vân tay có giá trị để test policy và UX**, nhưng không chứng minh pin tiêu hao, độ chính xác GNSS hay chất lượng biometric hardware.
- **UI tests có thể chạy trên virtual**, nhất là Compose/Espresso/UI Automator và XCTest/XCUITest. Đưa một subset critical lên physical, không tốn tiền chạy tất cả test thuần trên máy thật.
- **Android managed virtual devices/ATD và Firebase Test Lab** giúp tự động hóa/cung cấp độ phủ; ATD có giới hạn với screenshot rendering, physical cloud lab không thay carrier/field trials.
- **Apple Simulator có thể kiểm một số push workflows**, nên không khẳng định push hoàn toàn unavailable; tuy nhiên APNs/FCM production-like delivery và device entitlements vẫn cần test physical.
- **Performance, jank, thermal, energy, camera quality, BLE/NFC và protected data** phải có physical acceptance trên devices đại diện.
- **Process death, user force-stop và UI close là các trạng thái khác nhau**; OS background task launch không bảo đảm deadline, test phải ghi INCONCLUSIVE thay vì PASS giả khi không có cơ hội chạy.
- **Mỗi test có thể cần nhiều tầng**: fake server kiểm idempotency, virtual kiểm network/OS wiring, physical kiểm Wi-Fi↔4G và background scheduling.
- **Chọn device matrix bằng risk và device diversity**, không chỉ dùng máy đắt mới nhất. Pairwise giảm chi phí nhưng critical combos phải test explicit.
- **CI có nhiều cổng với bằng chứng khác nhau:** PR deterministic, nightly virtual breadth, RC physical fidelity, rollout production observation.
- **Dữ liệu và artefacts phải an toàn**: synthetic accounts, scoped credentials, redacted logs/video, retention cho cloud labs.
- **Cùng một “PASS” không có ý nghĩa như nhau giữa các môi trường**. Luôn ghi device/OS/build, điều kiện, expected và limitations; không che FAIL_INFRA/INCONCLUSIVE/NOT_RUN.
- **Release readiness không chỉ là số test xanh**, mà là việc các rủi ro dữ liệu, bảo mật và phần cứng quan trọng đã có bằng chứng đủ tin cậy.

Với FieldNotes, bài học thực tế là: **không cần đem mọi hàm lên thiết bị thật**, nhưng cũng **không được bỏ thử thực địa** đối với ảnh, bảo mật tài khoản, năng lượng, mạng và phục hồi sau gián đoạn. Một chiến lược kiểm thử tốt tạo feedback nhanh trong CI **và** cung cấp bằng chứng đúng độ trung thực trước khi sản phẩm đến tay người dùng.

## Tài liệu tham khảo chính thức

- Android Developers — [Test in Android Studio](https://developer.android.com/studio/test/test-in-android-studio).
- Android Developers — [Fundamentals of testing Android apps](https://developer.android.com/training/testing/fundamentals).
- Android Developers — [Build local unit tests](https://developer.android.com/training/testing/local-tests).
- Android Developers — [Build instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
- Android Developers — [Test your Compose layout](https://developer.android.com/develop/ui/compose/testing).
- Android Developers — [Compose testing common patterns](https://developer.android.com/develop/ui/compose/testing/common-patterns).
- Android Developers — [Compose testing v2 environment API migration](https://developer.android.com/develop/ui/compose/testing/migrate-v2).
- Android Developers — [UI Automator](https://developer.android.com/training/testing/other-components/ui-automator).
- Android Developers — [Espresso](https://developer.android.com/training/testing/espresso).
- Android Developers — [Android Emulator](https://developer.android.com/studio/run/emulator).
- Android Developers — [Extended Controls, settings and help](https://developer.android.com/studio/run/emulator-extended-controls).
- Android Developers — [Emulator console commands](https://developer.android.com/studio/run/emulator-console).
- Android Developers — [Scale tests with build-managed devices](https://developer.android.com/studio/test/managed-devices).
- Android Developers — [Performance tests](https://developer.android.com/training/testing/instrumented-tests/performance).
- Android Developers — [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).
- Android Developers — [Inspect app performance with Macrobenchmark](https://developer.android.com/codelabs/android-macrobenchmark-inspect).
- Android Developers — [Benchmark Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/measure-baselineprofile).
- Android Developers — [WorkManager integration testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- Android Developers — [Android Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby).
- Android Developers — [Offline-first app architecture](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Android Keystore system](https://developer.android.com/privacy-and-security/keystore).
- Android Developers — [Biometric authentication](https://developer.android.com/identity/sign-in/biometric-auth).
- Android Developers — [Google Play Billing testing](https://developer.android.com/google/play/billing/test).
- Firebase Test Lab — [Android Get started](https://firebase.google.com/docs/test-lab/android/get-started).
- Firebase Test Lab — [Available testing devices](https://firebase.google.com/docs/test-lab/android/available-testing-devices).
- Firebase Test Lab — [Android virtual devices](https://firebase.google.com/docs/test-lab/android/avds).
- Firebase Test Lab — [Analyze test results](https://firebase.google.com/docs/test-lab/android/analyzing-results).
- Apple Developer — [Running your app on simulated or physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices).
- Apple Developer — [Device Hub](https://developer.apple.com/documentation/xcode/device-hub/).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [XCUIApplication](https://developer.apple.com/documentation/xctest/xcuiapplication).
- Apple Developer — [Testing your apps in Xcode](https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode).
- Apple Developer — [Swift Testing](https://developer.apple.com/documentation/testing).
- Apple Developer — [Xcode 14 release notes — APNs Simulator support](https://developer.apple.com/documentation/xcode-release-notes/xcode-14-release-notes).
- Apple Developer — [Xcode 11.4 release notes — simctl push](https://developer.apple.com/documentation/xcode-release-notes/xcode-11_4-release-notes).
- Apple Developer — [Developing Metal apps that run in Simulator](https://developer.apple.com/documentation/metal/developing-metal-apps-that-run-in-simulator).
- Apple Developer — [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler).
- Apple Developer — [Starting and terminating tasks during development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development).
- Apple Developer — [URLSession background transfers](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29).
- Apple Developer — [StoreKit testing in Xcode](https://developer.apple.com/documentation/xcode/setting-up-storekit-testing-in-xcode).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
- Apple Developer — [File protection types](https://developer.apple.com/documentation/foundation/fileprotectiontype).
- Apple Developer — [Instruments and performance analysis](https://developer.apple.com/documentation/xcode/improving-your-app-s-performance).
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
