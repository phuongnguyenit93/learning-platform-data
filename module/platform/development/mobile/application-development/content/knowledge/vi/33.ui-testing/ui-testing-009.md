# Chạy kiểm thử trên device farm hoặc bộ thiết bị đại diện

## Mục tiêu học tập và tình huống xuyên suốt

Sau bài này, người học có thể:

1. Phân biệt emulator, simulator, thiết bị thật tại chỗ, **device farm** và test matrix; không đồng nhất “đã chạy trên cloud” với “đã kiểm chứng trên thiết bị thật”.
2. Xây hồ sơ thiết bị dựa trên hệ điều hành, OEM, kích thước màn hình, RAM, chipset/ABI, cảm biến, ngôn ngữ, kết nối và tỷ trọng người dùng.
3. Chọn **bộ thiết bị đại diện có căn cứ rủi ro**, dùng ma trận bao phủ, điểm ưu tiên và điều kiện bắt buộc thay vì mua ngẫu nhiên vài điện thoại.
4. So sánh Gradle Managed Devices, thiết bị vật lý nội bộ, Google Developer Device Platform, Firebase Test Lab đang trong giai đoạn ngừng dịch vụ, AWS Device Farm và các nhà cung cấp real-device cloud khác.
5. Chuẩn bị Android app APK + instrumentation APK, iOS app/test artifacts và các môi trường phù hợp Espresso/Compose UI Test/UI Automator/XCTest/XCUITest.
6. Tổ chức smoke tests, compatibility matrix, nightly regression, release certification, exploratory testing và reproduction từ phản hồi thực tế.
7. Điều phối test run, parallelization, sharding, quotas, timeouts, chi phí và tỷ lệ sử dụng device slots.
8. Cô lập dữ liệu người dùng, account, tenant, mạng và backend; tránh test gây hiệu ứng nghiệp vụ ở production.
9. Thu thập logs, video, screenshots, crash traces, JUnit/XML/xctest results và metadata để truy nguyên một lỗi theo model/OS/build.
10. Phân biệt product defect, test defect, device-farm infrastructure failure và **INCONCLUSIVE**; không “rerun đến khi xanh”.
11. Xây release gates và dashboard theo nhóm rủi ro, tỷ lệ pass/flaky, coverage và quy trình xử lý regressions.
12. Thực hành lựa chọn thiết bị cho một ứng dụng Android/iOS, thực hiện runbook, xây ma trận kiểm thử, kiểm soát chi phí và đánh giá hạn chế của kết quả.

**Ngữ cảnh mô-đun:** Bài thuộc chương **Kiểm thử giao diện** trong **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi chung gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu ngoại tuyến và tác vụ nền, và đánh giá khi nào cần giải pháp đa nền tảng. Chủ đề trực tiếp là **“Chạy kiểm thử trên device farm hoặc bộ thiết bị đại diện”**. SPECIAL_NOTE rỗng; không có yêu cầu thực hành riêng do Prime cung cấp.

**Tình huống giả định xuyên suốt — FieldReports:** Một ứng dụng báo cáo hiện trường chạy trên Android và iOS. An đăng nhập tài khoản thử nghiệm **A**, tenant **X**, soạn báo cáo **R-104**, gắn ba ảnh và yêu cầu đồng bộ với operation **P-104**. Sau đó Bình đăng nhập **B**, tenant **Y**, trên cùng máy. Ứng dụng có Android Views hoặc Compose, iOS SwiftUI hoặc UIKit, lưu nháp offline, camera/Photo Picker, vị trí, thông báo và tác vụ nền. Các giá trị này là **fixture minh họa**, không phải số liệu phát sinh từ một hệ thống thật.

**Câu hỏi cốt lõi:** Với nguồn lực hữu hạn, phải kiểm thử **thiết bị nào, loại công việc nào, trong điều kiện nào**, để bảo đảm các lỗi nghiêm trọng có khả năng được phát hiện trước khi phát hành — đồng thời không tuyên bố quá mức từ những điều không thể mô phỏng.

## 1. Vì sao “chạy trên máy của lập trình viên” chưa đủ?

Một ứng dụng có thể chạy hoàn hảo trên một máy Android/ iPhone ở văn phòng nhưng gặp lỗi trên thiết bị khác do:

- Android targetSdk và phiên bản OS thay đổi permission dialog, background execution và chính sách notification.
- Các hãng Android điều chỉnh trình quản lý pin, camera provider, background restrictions và cách resize/multiwindow.
- Chipset/ABI khác khiến native library thiếu symbol hoặc Crashlytics ghi native crash chỉ trên một nhóm.
- RAM nhỏ gây reclaim process khi ứng dụng chuyển nền, làm lộ lỗi lưu trạng thái trong ViewModel/singleton.
- Màn hình nhỏ + font scale lớn khiến nút Lưu bị che, hoặc màn gập/tablet bố cục hai cột sai.
- iOS phiên bản khác có UI permission, safe area, Dynamic Type, multitasking và background limitations khác.
- Camera/HEIC/EXIF orientation, iCloud-backed files và hardware codec không giống simulated data.
- Nhà mạng, DNS, proxy, IPv6, captive portal hoặc kết nối chập chờn làm upload báo timeout sau khi backend đã commit.
- Người dùng rời ứng dụng, khóa màn hình, chuyển tài khoản rồi quay lại: callback cũ đến trong phiên mới.
- Thiết bị đang có permission từ bản cũ nên không hiện dialog như lần cài mới; migration bugs bị che khi chỉ test fresh install.

**Device farm** cho phép chọn nhiều cấu hình và thu bằng chứng có hệ thống. Nhưng device farm **không thay thế** tư duy thiết kế test, một bộ fixtures chuẩn, kiểm soát account, hoặc chạy thực địa ở những điều kiện farm không cung cấp.

### 1.1. Các rủi ro khác nhau cần loại thiết bị khác nhau

| Rủi ro | Thiết bị/điều kiện nên ưu tiên | Không đủ nếu chỉ dùng |
| --- | --- | --- |
| Validation logic | Local unit test, một device smoke | 20 thiết bị chạy cùng một case sai |
| Android OEM background | Vài OEM thật đại diện và battery states | Emulator AOSP |
| Camera focus/quality | Device thật có camera, ánh sáng thực tế | Static gallery fixtures |
| App process death | Device/emulator có thể xác minh process mới | ActivityScenario.recreate đơn thuần |
| iOS file protection/keychain | iPhone/iPad thật có khóa màn hình, state bảo vệ | Simulator luôn mở |
| Tablet/foldable | Kích thước lớn, layout resize, posture tests | Một điện thoại tỉ lệ 16:9 |
| Low memory | Device RAM thấp, stress, test restart | High-end flagship |
| Permission UX | OS version & targetSdk combinations | Screenshot layout cố định |
| Slow network/retry | Controlled network proxy + backend reconciliation | Đo tốc độ Wi-Fi mạnh trong lab |
| Accessibility | Font scale, TalkBack/VoiceOver, real touch | Kiểm tra presence một testTag |

## 2. Thuật ngữ: không nhầm loại thiết bị với nơi chạy

| Loại môi trường | Bản chất | Điểm mạnh | Điểm yếu |
| --- | --- | --- | --- |
| Android Emulator | Môi trường ảo mô phỏng nền tảng Android | Nhanh, snapshot, CI, nhiều API levels | Không đại diện mọi OEM/driver/hardware |
| iOS Simulator | Mô phỏng iOS/iPadOS trên macOS | XCTest/XCUITest nhanh, layout, localization | Không tái hiện đầy đủ cảm biến, phần cứng, hiệu năng |
| Physical device nội bộ | Máy thật do nhóm sở hữu | Kiểm soát, truy cập hardware, điều tra lâu dài | Mua/bảo trì/nâng OS, giới hạn số lượng |
| Cloud **virtual** device | Emulator/simulator trong hạ tầng farm | Parallel, môi trường có thể tạo mới | Cùng giới hạn mô phỏng |
| Cloud **physical** device | Điện thoại/tablet thật trong datacenter | Bao phủ hardware/OEM/OS phong phú | Network/power/location/camera setup khác thực địa |
| Private/dedicated devices | Device slots gắn riêng với nhóm theo hợp đồng | Cấu hình ổn định, kiểm soát compliance | Chi phí duy trì, công suất nhàn rỗi |
| Shared public farm | Thiết bị được chia sẻ theo lịch | Trả theo nhu cầu, nhiều model | Availability/quota, sanitization/tenancy cần xem kỹ |
| Manual remote session | Người kiểm thử điều khiển máy từ xa | Reproduce nhanh, exploratory | Không mặc nhiên tạo automated regression suite |

**Đừng gọi mọi thiết bị trong cloud là “real device”.** Đọc trường `hardwareType`/catalog và xác nhận model/OS/ABI thực tế. Cũng đừng suy một iOS simulator trong cloud có thể kiểm thử chính xác Face ID, cellular calls, thermal throttling hoặc camera như hardware thật.

### 2.1. Thiết bị thật cũng không giống điều kiện hiện trường

Điện thoại thật đặt cố định trong data center vẫn có thể bị hạn chế: ánh sáng không tự nhiên, không có SIM/cellular voice, Bluetooth peripherals ở xa, không thể đi ra vùng GPS thực, hoặc kết nối mạng qua infrastructure provider. Với các feature đó, cần **bộ thiết bị nội bộ hoặc thực địa** có kiểm soát.

## 3. Mô hình thiết kế test matrix: trục nào quan trọng?

Một test matrix có thể chứa các chiều:

| Nhóm | Thuộc tính có thể kiểm tra | Tác động |
| --- | --- | --- |
| Platform | Android, iOS/iPadOS | Framework/API lifecycle |
| OS | Oldest supported, phổ biến, current, beta khi hợp lý | Permissions, storage, background |
| OEM | Google, Samsung, Xiaomi và các hãng đại diện user base | Android OEM policies |
| Phân khúc | RAM thấp, CPU trung, high-end | Process reclaim, animation, native |
| Form factor | Compact, large phone, tablet, foldable | UI adaptive, navigation, input |
| ABI | arm64-v8a, x86_64 emulator, native library requirements | Installation/crash |
| Screen | Density, resolution, cutout, gesture bars | Touch targets/layout |
| Locale | vi-VN, en-US, RTL language nếu hỗ trợ | Overflow, layout direction |
| Accessibility | Font scale lớn, TalkBack/VoiceOver, contrast | Usability |
| Network | Wi-Fi, limited bandwidth, high latency, offline, IPv6 | Retry/upload |
| Permissions | Fresh allow, deny, revoke, approximate location | Fallback/rationale |
| App state | Fresh install, upgrade, restored data, logged out, background | Migration/process death |
| Camera/media | HEIC/JPEG, resolution, memory, provider | Image pipeline |
| Security | Work profile, screen lock, biometrics, protected data | Session/data |
| Farm attributes | Device availability, slots, region, logs/videos, reset policy | Cost/reproducibility |

Nếu dùng Cartesian product, 4 OS × 5 thiết bị × 3 locales × 4 network conditions × 3 permission states = **720 lượt** cho một test suite, trước khi thêm form factor và login states. Phần lớn tổ hợp không có giá trị như nhau. Vì vậy cần **risk-based selection** và chia tầng.

### 3.1. Phân biệt phiên bản hỗ trợ và phổ biến

- **Minimum supported OS** phải có smoke/compatibility theo chính sách hỗ trợ; “ít người dùng” không có nghĩa có thể bỏ qua nếu app vẫn tuyên bố hỗ trợ.
- **Current major OS** cần kiểm tra permission/navigation và app launch.
- **Popular OS/OEM combinations** lấy từ telemetry đã ẩn danh và thống kê người dùng thực, không suy từ thị trường toàn cầu.
- **Prerelease/beta OS** nên là bộ thử sớm, có cờ đánh dấu rủi ro chưa ổn định; không tự fail production release vì một beta ngoài cam kết hỗ trợ khi chưa điều tra.
- **Hardware-specific devices** được chọn theo feature, không theo số lượng tối đa từ danh mục.

## 4. Thu thập dữ liệu chọn thiết bị một cách bảo vệ quyền riêng tư

Nguồn đầu vào nên được tổng hợp:

1. App analytics đã được cấu hình phù hợp quyền riêng tư: phân bố model/OS/app version, tỷ lệ sử dụng.
2. Crash-free sessions và exceptions theo OS/OEM/ABI/phiên bản app, không chứa PII.
3. Backend metrics: upload timeout, authentication churn, attachment failures theo nhóm thiết bị ở mức aggregate khi có cơ sở hợp pháp.
4. CS/support: nhóm lỗi do users báo, hình thức thao tác, thiết bị có ảnh hưởng.
5. Product requirements: minSdk, minimum iOS deployment, hardware features, thị trường/locale chính.
6. Distribution: app store devices supported vs excluded, ABI mapping, enterprise MDM policies.
7. Test infrastructure: loại devices đang sẵn, khả năng reset, region, slots, chi phí.
8. Độ rủi ro của lần thay đổi mới: màn hình ảnh/video, permission, storage, offline queue, subscription.

**Không thu raw GPS, ID quảng cáo, số điện thoại hoặc tài khoản cá nhân chỉ để quyết định device matrix.** Dùng thống kê tổng hợp theo model/OS/form factor đủ cho mục tiêu kỹ thuật. Không gửi raw production crash dumps lên farm công cộng.

### 4.1. Thiết bị có nhiều người dùng chưa chắc bao phủ lỗi lớn nhất

Một OEM chiếm tỷ trọng thấp nhưng thường gây background work bị kill có thể đáng chọn hơn một flagship có telemetry sạch. Ngược lại, một thiết bị rất cũ không còn được hỗ trợ không cần chiếm gate chính nếu release policy đã loại thiết bị ấy. Cân bằng **usage × failure severity × novelty × test cost**.

## 5. Từ test matrix đầy đủ sang bộ đại diện

Không có “5 điện thoại tốt nhất cho mọi ứng dụng”. Phương pháp hữu ích là **weighted coverage với hard constraints**.

Gọi \(F\) là tập đặc trưng/rủi ro cần bao phủ, \(w_f\) là trọng số của đặc trưng, \(D\) là tập thiết bị khả dụng và \(x_d\) cho biết có chọn thiết bị \(d\) hay không. Với một feature \(f\), \(c_{df}=1\) nếu device d bao phủ thuộc tính đó trong bối cảnh bài test.

Mục tiêu minh họa:

\[
\max \sum_{f\in F} w_f \cdot \min(1,\sum_{d\in D} c_{df}x_d)
\]

kèm ràng buộc:

\[
\sum_{d\in D} x_d\leq B,\qquad x_d\in\{0,1\}
\]

Trong đó \(B\) là số thiết bị/slot tối đa cho một tầng test. Có thể thêm **bắt buộc ít nhất một iPhone đời mới, một Android low-RAM, một tablet**; kiểm tra chi phí và khả năng chạy đúng framework.

**Đây là abstraction để ra quyết định**, không phải cam kết rằng một thiết bị đại diện phát hiện mọi bug của cùng nhóm. Những trục tác động tương tác với nhau có thể cần pairwise hoặc full-case cụ thể.

### 5.1. Không dùng “điểm bao phủ” thay xác suất bug

Một số trọng số do nhóm giả định là mức ưu tiên, **không phải xác suất** hoặc phần trăm người dùng. Score 80/100 không có nghĩa ứng dụng chạy đúng trên 80% thiết bị thế giới. Đánh giá phải dùng thêm rủi ro chưa bao phủ, release gates và user telemetry sau phát hành.

## 6. Ví dụ chọn sáu thiết bị ứng viên

Giả định bộ rủi ro có tổng trọng số **100 điểm**:

| Đặc trưng cần bao phủ | Điểm ưu tiên |
| --- | ---: |
| Android API thấp nhất đang hỗ trợ | 18 |
| Android API mới | 15 |
| Android OEM tùy biến đáng chú ý | 13 |
| Android RAM thấp | 12 |
| Android màn lớn/tablet | 12 |
| iOS phiên bản cũ còn hỗ trợ | 12 |
| iOS phiên bản mới | 10 |
| iPad layout | 8 |
| **Tổng** | **100** |

Sáu ứng viên *mô phỏng*, **không đại diện cho một catalog live**:

| ID | Thiết bị giả định | Bao phủ thuộc tính | Điểm thô |
| --- | --- | --- | ---: |
| A1 | Android budget cũ, RAM thấp | Old Android 18 + Low RAM 12 | 30 |
| A2 | Android OEM tùy biến, Android mới | New Android 15 + OEM 13 | 28 |
| A3 | Android tablet, Android mới | New Android 15 + Android large 12 | 27 |
| I1 | iPhone, iOS cũ đang hỗ trợ | Old iOS 12 | 12 |
| I2 | iPhone, iOS mới | New iOS 10 | 10 |
| I3 | iPad, iOS/iPadOS mới | New iOS 10 + iPad 8 | 18 |

### 6.1. Chọn theo marginal gain

Giả sử giới hạn **5 thiết bị** và yêu cầu ban đầu chỉ là cover features. Một chiến lược greedy:

1. Chọn **A1**: cộng 30, tổng 30.
2. Chọn **A2**: cộng 28, tổng 58.
3. Chọn **I3**: cộng 18, tổng 76.
4. Chọn **A3**: thêm **12** cho Android large; New Android đã cover, tổng 88.
5. Chọn **I1**: thêm 12 cho Old iOS, tổng **100**.

Trong mô hình này, tập {A1,A2,A3,I1,I3} bao phủ 100/100 điểm **thuộc tính**. Nhưng có một thiếu sót: **không có iPhone chạy iOS mới**, vì iOS-new chỉ được cover bởi iPad. Nếu yêu cầu release bắt buộc “iPhone mới + iPad”, score 100 vẫn **không đủ**.

### 6.2. Thêm hard constraint thay vì tin điểm số

Có thể:

- Nâng budget lên 6 và thêm **I2**;
- Giữ 5 máy trong nightly nhưng chạy thêm I2 ở **release tier**;
- Hoặc điều chỉnh candidate pool/ràng buộc và chấp nhận feature coverage thấp hơn ở một lượt.

**Bài học:** Device selection = điểm bao phủ **và** điều kiện nền tảng/phần cứng bắt buộc. Người dùng iPhone mới không được thay bằng iPad chỉ vì OS version giống nhau.

## 7. Risk × cost × availability: thiết bị được chọn phải chạy được

Một device “quan trọng” nhưng farm không hỗ trợ target OS, thiếu ABI, đang hết slots, hoặc build không cài được sẽ không tạo bằng chứng.

Ghi hồ sơ từng device:

~~~text
candidateId: A2 (hypothetical)
platform: ANDROID
hardwareType: PHYSICAL
modelCatalogId: read from provider catalog
osVersion: exact reported value
abi: arm64-v8a
screenClass: compact
oemGroup: customized Android
apiCoverage: newest supported
automationProduct: AVAILABLE
permissionsNeeded: camera/location/notifications
dataRegion: approved test artifact region
estimatedExecutionDeviceMinutes: 25
availability: CONFIRMED at scheduling time
criticalFeatureSuites: upload, camera, lifecycle
owner: QA automation
~~~

**Không hard-code model IDs của nhà cung cấp như hằng bất biến.** Catalog và availability thay đổi; mô hình có thể rút khỏi farm, OS image được cập nhật, hoặc device cần maintenance. Lưu **resolved catalog IDs, OS build và hardware type** trong test report của từng run.

### 7.1. Ma trận lựa chọn có thể có các tình trạng

- `ELIGIBLE`: phù hợp OS, build, framework, quota, region.
- `AVAILABLE`: đang có slot hợp lệ; có thể chờ khi bận.
- `UNAVAILABLE`: device/OS không hiện tại, có replacement được kiểm soát.
- `UNSUPPORTED`: test đòi hardware/OS capability farm không cung cấp.
- `INCONCLUSIVE`: job không tạo được điều kiện cần quan sát, dù test code có thể đúng.

Không thay một device không tương đương bằng model khác rồi tuyên bố đạt “Android OEM permission” theo tên test cũ.

## 8. Ba hoặc bốn tầng chạy kiểm thử hợp lý

| Tầng | Thiết bị | Khi chạy | Nội dung |
| --- | --- | --- | --- |
| **T0 — Local fast** | Developer emulator/simulator, một device liên quan | Trước commit và mỗi PR | Unit, component UI smoke, validation |
| **T1 — PR gate** | 1–2 cấu hình cốt lõi, emulated/virtual | Mỗi pull request | Install/launch, Save, navigation, no false SYNCED |
| **T2 — Nightly farm** | 4–8 đại diện Android/iOS, có ít nhất vài physical | Mỗi đêm hoặc trước merge nhóm rủi ro cao | Compatibility, permissions, offline, upgrade, accessibility |
| **T3 — Release certification** | Bộ bắt buộc có cả thiết bị thật, OEM, older OS, tablets | Trước release candidate | Full critical journeys, process death/retry, actual media, user-switch, migration |
| **T4 — Investigative / Field** | Model theo support crash, peripheral thực, mạng hiện trường | Khi phát hiện vấn đề | Reproduction và specialized tests |

**Số lượng 1–2, 4–8 chỉ là ví dụ ngân sách, không là chuẩn bắt buộc.** Khi người dùng tập trung vào một thiết bị công nghiệp chuyên dụng, có thể cần duy nhất vài model nhưng hardware/peripheral fidelity rất cao. Khi app có hàng triệu người dùng đa thị trường, một matrix rộng hơn là cần thiết.

### 8.1. Trigger theo thay đổi mã

- Thay Compose layout → PR UI smoke + adaptive checks.
- Thay Room schema → local migration integration + upgrade device matrix.
- Thay Android permission flow → OS/API/OEM physical devices; UI Automator tests.
- Thay iOS background upload → real iPhone with file-backed URLSession, system termination/force quit riêng.
- Thay token/session → old callback/account-switch tests ở cả hai nền tảng.
- Thay camera/media codec → bộ thiết bị thật, không chỉ screenshot/simulator.
- Thay app signing/native ABI → install + launch checks trên ABI/OS tương ứng.

## 9. Một bộ thiết bị đại diện nội bộ vẫn có thể rất hiệu quả

Không có ngân sách cloud, nhóm vẫn có thể lập **lab nội bộ**:

- 1 Android RAM thấp, minimum supported API;
- 1 Android OEM tùy biến đang phổ biến trong user base;
- 1 Android API mới/Google Play Services model thích hợp;
- 1 tablet Android hoặc thiết bị màn gập nếu UI hỗ trợ;
- 1 iPhone iOS cũ còn trong support window;
- 1 iPhone iOS mới;
- 1 iPad nếu có app iPad layout;
- Thiết bị chuyên dụng có BLE/USB/camera/peripheral nếu sản phẩm sử dụng.

Phải mua **theo actual user distribution và rủi ro**; danh sách chỉ là starting pattern. Nếu bản iOS không hỗ trợ iPad, đừng mua iPad chỉ để đủ “7 máy”; nếu app hỗ trợ barcode scanner công nghiệp Android, thêm scanner này quan trọng hơn một flagship.

### 9.1. Lab nội bộ cũng cần vận hành

Quy trình:

1. Gắn asset ID, model/OS/build, tình trạng pin/cáp, người quản lý.
2. Có ổ cắm, mạng test và auto-lock/power plan phù hợp khi chạy automation.
3. Quản lý cập nhật OS có kiểm soát: một nhóm “frozen baseline”, một nhóm “latest”.
4. Reset test accounts/app data giữa jobs nhưng không xóa dữ liệu thiết bị ngoài mục tiêu.
5. Giới hạn người dùng có quyền kết nối, chụp video/log, cài APK/IPA.
6. Theo dõi device health, storage, thermal/charging, crash thường xuyên.
7. Thực hiện vệ sinh bảo mật trước khi chuyển người dùng nội bộ hoặc thanh lý.
8. Dự phòng cáp/thiết bị khi phiên nightly không thể chạy do hardware lỗi.

Một lab 7 máy không có inventory/fixtures/scheduling có thể kém tin cậy hơn 3 máy được quản lý bài bản.

## 10. Chọn cloud farm: so sánh khả năng và đường nâng cấp

| Phương án | Android | iOS | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Local Gradle Managed Devices | Virtual Android qua AGP, test sharding | Không | Host capacity, AGP/API level, ABI |
| Google Developer Device Platform **Device Run** | Physical + virtual Android automation | Physical iOS XCTest | **Preview**, billing/IAM, CLI/API version, device catalog |
| Firebase **Test Lab** (legacy) | Android instrumentation/Robo/game loop | iOS XCTest/game loop | **Đang ngừng**, shutdown 30/09/2027; cần migration |
| AWS Device Farm | Android instrumentation/Appium | iOS XCTest/XCTest UI/Appium | Physical/virtual options, device slots, test artifacts, region |
| BrowserStack App Automate | Espresso/Appium và tùy gói/framework | XCUITest/Appium | Real-device grid, quota, tunnels, artifacts |
| In-house device lab | Device thật theo thiết bị sở hữu | Device thật với Mac/Xcode phù hợp | Tự quản lý, số model giới hạn |
| Hosted macOS/simulators | Android nếu host được cấu hình | iOS Simulator + Xcode tests | Simulator **không** thay real iPhone features |

**Thông tin quan trọng theo tài liệu Google cập nhật 14/12/2026:** Firebase Test Lab **deprecated**, sẽ ngừng hoàn toàn **30/09/2027**. Google hướng dẫn chuyển sang **Developer Device Platform (Device Run)**. Device Run lúc này ở **preview**; Android Device Streaming vẫn được hỗ trợ như một tính năng của Developer Device Platform. Một nhóm bắt đầu pipeline mới cần cân nhắc Device Run, đồng thời có phương án fallback và theo dõi giới hạn preview. [Nguồn: Google — Migrate from Firebase Test Lab](https://firebase.google.com/docs/test-lab/migrate).

### 10.1. Không xem “có hỗ trợ framework” là đủ

Với mỗi dịch vụ hỏi rõ:

- Có chạy Android instrumentation APK và app APK từ cùng build variant không?
- Có chạy **XCTest/XCUITest** của iOS device build, đúng Xcode/iOS versions không?
- Test runner có được cài vào device theo signing/entitlements hợp lệ không?
- Có hỗ trợ test sharding, retries, orchestrator, network shaping và logs/video không?
- Device catalog có exact OEM/model/OS/ABI cần thiết không?
- Có private network tunnel? Secret injection? Artifact retention và data region phù hợp không?
- Farm cấp **physical device** hay simulator/emulator ở từng loại run?
- Pricing tính theo device minutes, concurrency slots hay thuê thiết bị chuyên dụng? Có phí chờ/egress/storage?
- Có cách chứng minh một job thực sự chạy đúng model/OS đã chỉ định và không bị silently substituted không?
- Có migration path khi thiết bị/provider bị loại bỏ?

### 10.2. Vì sao không nên neo kiến trúc vào một provider

Nếu mọi UI test gọi trực tiếp một provider SDK hoặc lưu artifacts chỉ bằng URL riêng của provider, việc đổi farm tốn kém. Nên tách:

~~~text
Build application and test artifacts
    -> Provider-neutral test manifest
    -> Adapter: Local / Device Run / AWS / BrowserStack
    -> Normalized TestRunResult and artifact refs
    -> CI quality gates + defect triage
~~~

Provider adapter chứa CLI/API-specific logic; test case ID, expected outcomes, feature mapping và normalized result vẫn thuộc dự án. Việc migration Firebase Test Lab sau này sẽ dễ hơn nếu các tầng được tách rõ.

## 11. Đóng gói Android: app APK và instrumentation test APK

Một Android instrumentation test chạy qua AndroidJUnitRunner thường cần **hai gói phù hợp nhau**:

1. **Target app APK** chứa mã ứng dụng và tài nguyên cần kiểm.
2. **AndroidTest APK** chứa test runner và các test Espresso/Compose/UI Automator với target package tương ứng.

Ví dụ luồng chuẩn ở bản debug:

~~~text
Source and Gradle build variant
  ├── :app:assembleDebug            -> target APK
  ├── :app:assembleDebugAndroidTest -> test APK
  └── provenance manifest: commit, variant, applicationId,
                          testApplicationId, targetSdk, minSdk,
                          versionCode, signature, buildHash
              |
              v
     Device farm / managed emulator
              |
              v
    Install target app and test APK
              |
              v
    AndroidJUnitRunner / instrumentation
              |
              v
    JUnit case results + logs + screenshots
~~~

Mã lệnh mẫu **chỉ để người học áp dụng trong pipeline đã cấu hình**, không chạy trong bước viết tài liệu này:

~~~sh
./gradlew :app:assembleDebug :app:assembleDebugAndroidTest
~~~

Đường dẫn APK phụ thuộc Gradle build variant, product flavors, AGP version và cấu hình outputs. **Không hard-code** một đường dẫn app-debug.apk cho mọi project. Nhận path từ build system/CI artifacts rồi truyền vào farm adapter.

### 11.1. Kiểm tra version và khả năng cài đặt

- `applicationId` của app cần được test APK target đúng.
- `minSdk` phải phù hợp API level của device.
- APK phải chứa ABI native libraries tương ứng device nếu có NDK.
- Android instrumentation runner được khai báo đúng ở test package.
- Permissions, feature flags, network security config của **test build** phải nhất quán với mục tiêu; không “bỏ qua” security chỉ để tests pass.
- Khi app dùng dynamic features/splits/App Bundle, xác định cách provider cài đầy đủ các splits.
- Cần phân biệt **fresh install** với **upgrade in place**: cài app mới sạch không tự test data migration.
- Signature/build identity phải được ghi lại để lỗi trên farm truy ngược về đúng source commit.

### 11.2. Espresso/Compose UI Test chạy trên device farm như thế nào?

Cả Espresso và Compose UI Test thông thường được đóng gói dưới Android instrumentation. Device farm không phải “máy phát sinh test cases”: nó phân bổ thiết bị, cài gói, chạy test runner rồi tổng hợp kết quả. Nếu app dùng Robo test khám phá tự động thì cơ chế khác với assertion do kỹ sư viết.

### 11.3. Kiểm thử UI Automator và giao diện hệ thống

Các test UI Automator chạy trên device, nhưng quyền truy cập system UI, launcher, notification shade, Settings, picker thay đổi theo OS/OEM. Test phải có expected version-specific behavior và điền fixture permission state đúng; farm không thể bảo đảm mọi popup có text/màu/position giống nhau.

## 12. Đóng gói iOS: app build, XCTest/XCUITest và signing

Trên iOS, **Simulator build** và **physical device build** không phải một:

| Mục | iOS Simulator | iPhone/iPad thật |
| --- | --- | --- |
| Compilation destination | Simulator SDK/architecture | iOS device SDK/architecture |
| Cài đặt | Qua Simulator runtime | Qua device provisioning/signing phù hợp |
| XCTest/XCUITest | Xcode simulator test runner | Test runner trên device thật |
| Hardware fidelity | Hạn chế camera/sensors/biometrics/cellular | Có hardware thật trong điều kiện thiết bị |
| OS scheduling | Có thể khác device thật | Đúng iOS device, nhưng cloud vẫn có hạn chế môi trường |
| Distribution artifact | Simulator app/test products | IPA + test runner artifacts/archives tùy farm |

Tài liệu Xcode hỗ trợ `build-for-testing` và `test-without-building` để build một lần, chạy test ở các destinations phù hợp. Ví dụ khái niệm:

~~~sh
xcodebuild build-for-testing \
  -project FieldReports.xcodeproj \
  -scheme FieldReports \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID' \
  -derivedDataPath ./ci-derived-data

xcodebuild test-without-building \
  -project FieldReports.xcodeproj \
  -scheme FieldReports \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID' \
  -derivedDataPath ./ci-derived-data \
  -resultBundlePath ./ci-results/FieldReports.xcresult
~~~

**Tiền đề:** Scheme có test action, simulator UDID tồn tại, Xcode/SDK có sẵn, project path đúng. Đây là các command snippets để học, **không phải các lệnh đã chạy**. Với một số tổ hợp Xcode/test plans, cần cung cấp `.xctestrun` và cấu hình build-for-testing/test-without-building tương ứng. Không giả test archive của simulator dùng nguyên vẹn trên iPhone thật.

### 12.1. Artifacts gửi cloud farm phụ thuộc provider

- AWS Device Farm cần `.ipa` của loại thiết bị tương ứng và XCTest/XCUITest package theo contract AWS.
- Google Developer Device Platform Device Run hỗ trợ iOS XCTest với **test archive `.zip`** theo hướng dẫn của dịch vụ và tùy trường hợp thêm helper `.ipa`; iOS submission dùng `gcloud alpha device-run` theo tài liệu hiện tại.
- Một số real-device clouds có quy trình upload app/test packages/runner tự động qua CLI/CI plugin.
- Apple Xcode chạy simulator/paired physical devices qua local Mac/Xcode; cấu hình Xcode Cloud hoặc hosted macOS không tự tương đương farm physical devices.

**Không tái sử dụng** zip/IPA của dịch vụ này cho dịch vụ khác khi packaging/runner conventions khác nhau. Đọc tài liệu upload cho từng provider và lưu provenance của app build/test build.

### 12.2. Signing và entitlement không phải khâu trang trí

Camera, push notification, keychain/app groups, background modes, associated domains, universal links hoặc StoreKit có thể đòi entitlements/provisioning/app identity thực. Một test build ký sai vẫn có thể mở màn đầu rồi thất bại ở deep link/background upload. Đừng “sửa” bằng cách tắt security kiểm soát tất cả trong production; giữ cấu hình thử nghiệm riêng và ghi rõ khác biệt.

## 13. Google Developer Device Platform Device Run: mô hình vận hành

Tính đến 15/12/2026, **Google Cloud Developer Device Platform — Device Run đang ở preview** và hỗ trợ Android instrumentation trên thiết bị ảo/thật, iOS XCTest trên thiết bị iOS vật lý, và nhiều device IDs trong cùng session. Sử dụng device catalog và `PRODUCTS` phải có **Automation** trước khi đưa ID vào run.

Luồng điển hình:

~~~mermaid
flowchart LR
    CI["CI build"] --> APK["App/Test APKs or iOS archive"]
    APK --> CATALOG["Query device catalog / eligibility"]
    CATALOG --> SUBMIT["Submit Device Run session"]
    SUBMIT --> JOBS["Jobs per selected device"]
    JOBS --> RESULTS["JUnit logs + artifacts in Cloud Storage"]
    RESULTS --> NORMAL["Normalize result by case/device"]
    NORMAL --> GATE["CI release decision"]
~~~

### 13.1. Truy vấn catalog trước khi đặt lịch

Ví dụ tham khảo đã được mô tả trong Google Cloud quickstart:

~~~sh
gcloud beta device-run devices list
gcloud beta device-run devices list --filter="platform=ANDROID"
gcloud beta device-run devices list --filter="platform=IOS"
~~~

Các lệnh cần Google Cloud project, IAM, billing, API `devicerun.googleapis.com`, Cloud SDK có beta component và quyền theo hướng dẫn Quickstart. Device ID được lấy từ catalog **tại thời điểm chạy**, không phải một tên model do bài học tự tạo.

### 13.2. Android instrumentation submit

Ví dụ chạy với các placeholder rõ ràng:

~~~sh
gcloud beta device-run sessions submit instrumentation \
  --device=DEVICE_CATALOG_ID \
  --target-app=./artifacts/fieldreports-debug.apk \
  --test=./artifacts/fieldreports-debug-androidTest.apk \
  --async

gcloud beta device-run sessions wait SESSION_ID
~~~

**Chỉ chạy sau khi thay placeholder, xác thực và kiểm tra gói.** `--async` chỉ trả session ID sau khi submit; **không có nghĩa test đã hoàn tất**. Pipeline phải đợi terminal status, kiểm tra từng device job và exit/policy trước khi PASS. Với nhiều devices, `--device` có thể lặp hoặc dùng IDs phân tách bằng dấu phẩy theo CLI contract. iOS XCTest submission khác Android instrumentation và theo tài liệu hiện tại dùng `gcloud alpha device-run`; không đổi tên lệnh Android rồi giả nó chạy iOS.

### 13.3. Artifacts và IAM

Device Run dùng Google Cloud Storage cho input/output artifacts, theo cấu hình bucket. Cần:

- Quyền IAM tối thiểu để submit/đọc metadata và ghi/đọc objects đúng bucket.
- Phân tách service identities cho CI và developer interactive runs.
- Lifecycle policies cho video/screenshots/logs.
- Bucket location/data residency/retention phù hợp policy.
- Artifact filename/job metadata không chứa secrets hoặc thông tin nhận diện khách hàng.
- Chi phí storage/egress/slots và quota alarms.
- Lưu session ID, job ID, model ID, OS, run labels để triage.

**Không giả preview API ổn định vĩnh viễn.** Pin CLI/provider adapter version theo process; có bước review release notes trước nâng cấp pipeline.

## 14. Gradle Managed Devices: tự động hóa emulator matrix trong build

Android Gradle Plugin có thể quản lý vòng đời virtual devices phục vụ instrumentation, thường hữu ích ở PR/CI hoặc local. Tài liệu Android nêu build-managed devices dùng cho **API 27+** và hỗ trợ nhóm thiết bị, snapshots, sharding tùy phiên bản/loại device.

Ví dụ `build.gradle.kts` mang tính mẫu:

~~~kotlin
import com.android.build.api.dsl.ManagedVirtualDevice

android {
    testOptions {
        managedDevices {
            localDevices {
                create<ManagedVirtualDevice>("pixelApi35") {
                    device = "Pixel 8"
                    apiLevel = 35
                    systemImageSource = "google"
                }
                create<ManagedVirtualDevice>("tabletApi35") {
                    device = "Pixel Tablet"
                    apiLevel = 35
                    systemImageSource = "google"
                }
            }
            groups {
                create("smokeMatrix") {
                    targetDevices.add(devices["pixelApi35"])
                    targetDevices.add(devices["tabletApi35"])
                }
            }
        }
    }
}
~~~

**Điều kiện:** Device definitions, `ManagedVirtualDevice` DSL, system image availability và AGP plugin phù hợp project thực tế. Ví dụ có thể cần điều chỉnh tên model cho version emulator catalog đã cài. Không mặc định API 35 là latest hoặc minSdk của mọi ứng dụng. Build-managed device grouping được triển khai theo tài liệu và AGP version đang dùng.

Ví dụ tên task trong dự án có cấu hình tương ứng:

~~~sh
./gradlew pixelApi35DebugAndroidTest
./gradlew smokeMatrixGroupDebugAndroidTest
~~~

Số `numManagedDeviceShards` có thể đặt theo tài liệu plugin, nhưng **mỗi shard cần tài nguyên emulator/CPU/RAM**. Bật quá nhiều sharding trên CI thiếu tài nguyên có thể làm suite chậm hơn hoặc timeout provisioning. Emulator chạy bằng hardware-accelerated virtualization cũng có yêu cầu host.

### 14.1. Automated Test Devices có giới hạn

Android Gradle Managed Devices có images tối ưu cho test automation, giảm RAM/CPU nhưng có tính năng đồ họa/hardware khác emulator thường. Google cảnh báo một số screenshot/hardware rendering tests không phù hợp ATD. Khi mục tiêu là visual fidelity/animation, chọn image phù hợp hoặc physical device, không ép chạy ATD chỉ để nhanh.

### 14.2. Không coi Gradle Managed Devices là “trăm model thật”

Managed virtual devices rất phù hợp matrix OS/layout/permission trong phạm vi emulator. Với OEM battery policies, camera hardware, codec hay BLE peripherals, physical farm/internal devices vẫn cần thiết.

## 15. Nhà cung cấp khác: đánh giá theo contract, không chỉ marketing

### 15.1. AWS Device Farm

AWS ghi nhận Device Farm hỗ trợ Android **Instrumentation** (bao gồm Espresso/JUnit) và Appium, cùng iOS **XCTest/XCTest UI** và Appium; có devices vật lý và các lựa chọn virtual theo loại service. Có cơ chế remote access, automated testing, device slots, logs/videos/screenshots.

Một số caveats từ tài liệu AWS:

- Môi trường device farm có Internet nhưng thiết bị trong lab không có carrier connection để nhận/gọi cuộc gọi/SMS như mạng di động thông thường.
- Camera thiết bị thật có thể chụp ảnh thiếu ánh sáng do vị trí vật lý trong rack.
- Test slots/parallel capacity phụ thuộc hợp đồng và loại devices.
- Build app/test artifacts phải đúng platform/runner.
- Không coi thử nghiệm “5G/voice SMS” là PASS chỉ vì device có modem ngoài đời.

Đọc [AWS Device Farm — Supported test types](https://docs.aws.amazon.com/devicefarm/latest/developerguide/test-types.html) và [Device support](https://docs.aws.amazon.com/devicefarm/latest/developerguide/devices.html) trước khi chọn.

### 15.2. BrowserStack App Automate

Tài liệu BrowserStack mô tả real-device grid cho Android **Espresso** và iOS **XCUITest**, thêm các tùy chọn Appium/network testing/tunnels, logs/videos và parallelization theo sản phẩm/plan. Cần kiểm tra:

- Framework versions được image hỗ trợ;
- Thiết bị model/OS đúng, không chỉ “Android 13”;
- Network tunnel tới staging có đáp ứng data policies;
- Xử lý app signing/IPA runner và installation;
- Có hay không permissions/biometric/notification behaviors bạn cần;
- Artifact retention, cleanup và quota/cost.

Không khẳng định “một cloud nào đó chạy mọi cảm biến” khi camera, GPS spoofing hoặc BLE không có hardware/permissions tương đương môi trường thực địa.

### 15.3. In-house lab và hybrid cloud

Kết hợp thường hiệu quả:

- Local emulator/simulator để phát triển nhanh.
- Cloud farm physical devices cho compatibility/nightly.
- 2–3 physical internal devices cho debug sâu, BLE/camera/location hiện trường.
- Provider-neutral test cases để cùng assertions có thể chạy nhiều nơi.

Không có một hạ tầng duy nhất bắt buộc phải dùng. Chọn theo **rủi ro sản phẩm, compliance, budget, khả năng vận hành và độ trung thực của môi trường**.

## 16. Test suite inventory: gắn nhãn để chọn đúng nơi chạy

Không phải mọi test đều cần mọi thiết bị. Tạo inventory:

| Test suite | Android / iOS | Framework | Cần real hardware? | Chạy ở đâu |
| --- | --- | --- | --- | --- |
| Validation reducer | Both | Kotlin/JUnit, Swift/XCTest | Không | Local/CI unit |
| Android report form | Android | Espresso/Compose UI Test | Không nhất thiết | Emulator + vài physical |
| iOS report form | iOS | XCTest/XCUITest | Không nhất thiết | Simulator + iPhone |
| Permission UX | Both | UI Automator / XCUITest | Có thể cần OS thật | Device/controlled simulator |
| Offline outbox | Both | Component/UI + backend fake | Không nhất thiết cho state | CI + device E2E |
| Camera capture | Both | Instrumented/XCUITest + manual | **Có** cho sensor quality | Physical |
| Background sync | Both | System tests | **Có** cho policy thực | Physical/internal |
| ABI install | Android | Installation smoke | Theo ABI target | Matching device/virtual |
| Large-screen UI | Both | UI tests/screenshot | Có thể dùng virtual trước | Tablet/resize + physical |
| Secure storage/biometric | Both | Security/device tests | Có thể cần hardware | Physical |

### 16.1. Nhanh: tag theo hành vi

Ví dụ nhóm logical tags:

~~~text
@Smoke       launch, basic login, report list
@Critical    local save, upload, owner fence
@Offline     no network and recovery
@Permission  camera/location/notifications
@Camera      physical capture/metadata
@Upgrade     keep schema/account/outbox after install update
@Adaptive    compact/tablet/foldable/large text
@System      process death, background, force quit
@Security    no cross-tenant display, no secret in logs
@FlakyWatch  previously unstable tests under investigation
~~~

Tag là metadata do test runner/CI xác định, **không là cơ chế cấp quyền**. Một test critical không nên bị loại khỏi release chỉ vì developer đổi tên method và filter chọn sai.

### 16.2. Test không phụ thuộc thứ tự

Mỗi test case nên có preconditions/setup/teardown. Một test `uploadSucceeds()` không được phụ thuộc `loginWorks()` đã chạy trước trên cùng device. Nếu một end-to-end journey cần trạng thái nối tiếp, đóng gói các bước có chủ đích trong **một test journey** và ghi riêng kết quả của các mốc nghiệp vụ quan trọng.

## 17. Tạo run manifest không phụ thuộc nhà cung cấp

Một manifest của hệ thống CI, *không phải file cần tạo trong bước học này*:

~~~yaml
runId: "ui-farm-rc42"
commit: "<COMMIT_SHA>"
appVariant: "qaDebug"
backendEnvironment: "STAGING"
testDataNamespace: "run-rc42"
suite: "CriticalOffline"
provider: "DEVICE_RUN"
devices:
  - catalogId: "<ANDROID_DEVICE_ID>"
    hardwareType: "PHYSICAL"
    requiredFeatures: ["Camera", "OEMBackground"]
  - catalogId: "<IOS_DEVICE_ID>"
    hardwareType: "PHYSICAL"
    requiredFeatures: ["BackgroundURLSession"]
testPolicy:
  timeoutMinutes: 25
  maxInfrastructureRetries: 1
  rerunFlakyCases: true
  failOnCriticalFlaky: true
artifacts:
  redactPII: true
  retentionDays: 14
  labels: ["test", "synthetic-data"]
~~~

**Tất cả ID/version là ví dụ.** Manifest có thể được build pipeline sinh tạm nhưng người học không cần lưu file này trong module content. Trước khi thực thi, provider adapter xác nhận `catalogId` tồn tại, hardwareType và requiredFeatures đúng. Không đặt access tokens, service-account keys hoặc ảnh người dùng vào manifest.

### 17.1. Reproducibility bằng provenance

Mọi test run cần ghi:

- Source commit, app/test binary digest, build variant, test runner versions;
- Provider, account/project, region, device catalog ID, hardware type, actual OS build;
- Test suite/filter/shard, locale, screen orientation, permission state;
- Backend fixture namespace/version, network profile, start/end timestamps;
- Result/infra failure distinction và paths đến JUnit/video/logs;
- Release decision cùng lý do/rule version.

Một video không có app build hoặc OS info có thể khó tái hiện bug trên đúng model.

## 18. Parallel execution, device slots và sharding

Có hai cách tăng tốc khác nhau:

1. **Device matrix parallelization**: chạy cùng suite trên nhiều thiết bị khác nhau.
2. **Test sharding**: chia suite thành nhiều phần, thường trên các thiết bị cấu hình giống nhau.

Không nhầm hai loại; sharding có thể làm **mất** coverage nếu các tests được phân chia và mỗi device không chạy toàn bộ suites critical cần trên cấu hình đó.

### 18.1. Ước lượng thời gian với đơn vị rõ ràng

Giả sử mỗi trong **6 devices** chạy một suite dài **20 phút** (không gồm provisioning). Tổng nhu cầu:

\[
6\times20=120\;\text{device-minutes}.
\]

Có **3 automated testing slots** tương thích, lý thuyết tối thiểu:

\[
T_{\min}\geq 120/3=40\;\text{phút}.
\]

Với 6 jobs dài đều 20 phút, hai đợt mỗi đợt 3 jobs cũng cho **40 phút**, nhưng thực tế cần thêm thời gian **queue, cài app, reset state, upload artifacts, retries**. Không được dựa vào 40 phút như SLA nếu provider còn quotas/availability không chắc.

### 18.2. Khi shard một suite 100 cases

Giả sử 100 tests, mỗi test trung bình 25 giây → 2.500 giây (~41,7 phút) nếu chạy tuần tự, chưa setup. Chia đều 4 shards thì cận dưới **625 giây (~10,4 phút)** cộng overhead. Nhưng chi phí device-minutes có thể tăng và fixtures cần độc lập giữa shards.

### 18.3. Vấn đề shard mất consistency

- Test 1 tạo R-104, test 2 đọc nó — không được thiết kế phụ thuộc thứ tự.
- Hai shards dùng cùng account A và xóa report của nhau.
- Mỗi shard tự gửi email/notification/SMS từ staging gây side effect.
- Backend rate limiting khiến nhiều devices tạo 429 giả.
- Bản ghi operationId P-104 bị dùng chung trong concurrent tests.

Giải pháp: `runId`/`shardId`/`deviceId` namespace riêng, tài khoản/fixtures cách ly, seed ổn định. Một cross-device sync test thì **cố ý dùng chung operation identity** nhưng phải orchestrate có barrier rõ; không trộn với test thông thường.

## 19. Test isolation: fresh install, upgrade và privacy

Mỗi run xác định test mode:

| Mode | Thiết lập | Có thể kiểm |
| --- | --- | --- |
| CLEAN | Uninstall app/cài mới, reset sandbox fixture | First-run permissions/onboarding |
| WARM | App data còn, login có từ fixture | Resume navigation/cache |
| UPGRADE | Cài version N rồi upgrade N+1 giữ data | DB migration, storage, session |
| OFFLINE | Mạng bị điều khiển qua test profile | Outbox pending/retry |
| ACCOUNT_SWITCH | A đăng nhập rồi B đăng nhập | Owner/cache isolation |
| TERMINATED | OS kill/relaunch trong điều kiện xác minh | Process-death recovery |
| FORCE_STOP/QUIT | User/system force-stop riêng | Policy stop khác reclaim |
| DEVICE_LOCKED | Lock screen/protected data | File/Keychain behavior |

**Không chạy `clearPackageData` trên UPGRADE case**, vì thao tác đó làm mất dữ liệu cần kiểm thử. Nếu test Orchestrator dùng clear data mặc định theo cấu hình, phải tách các tests migration/session persistence khỏi suite ấy.

### 19.1. Cách đảm bảo fixture công bằng

- Dùng backend staging có test tenants A/X và B/Y, không dùng account cá nhân thực.
- Dataset R-104/operation IDs được tạo theo namespace mỗi test run; nếu cùng ID được dùng xuyên cases, phải reset theo contract.
- Mỗi app/test session có quyền tối thiểu; không cấp quyền quản trị production.
- StoreKit/Play Billing test dùng sandbox/test identities, không giao dịch tiền thật.
- Remote API requests được log với opaque correlation ID, redacted body.
- Secret storage trong CI dùng secret manager/masked variables, không ghi vào screenshots/CLI args nếu provider lưu command logs.

### 19.2. Tái hiện user upgrade

Tối thiểu:

1. Tạo fixtures ở app version cũ N, lưu R-104 local và P-104 outbox.
2. Xác nhận DB/file state trước upgrade.
3. Cài version mới N+1 **không xóa data**, đúng signing/application ID.
4. Mở app, xác nhận migration và session/account compatibility.
5. Reconcile pending upload có idempotency.
6. Không lộ dữ liệu A cho B và không tạo hai reports.
7. Chỉ cleanup sau khi thu evidence.

Fresh install test pass không chứng minh upgrade safety; cả hai suites cần riêng.

## 20. Đồng bộ UI tests: không bù lỗi bằng sleep

| Framework | Đồng bộ mặc định | Khi cần thêm |
| --- | --- | --- |
| Espresso | Main thread/message queue và registered IdlingResources | Background repository/network task |
| Compose UI Test | Compose main clock/idle và registered idleness | Async work ngoài Compose, custom animation |
| UI Automator | Wait for device/UI element/state | System dialogs khác phiên bản/locale |
| XCTest/XCUITest | Test runner synchronization và expectations | Network fake, async state, animations |
| Backend E2E | Server logs/events hoặc status query | Remote outcome unknown, retries |

Tránh:

~~~text
tap Sync
sleep(10000)
assert "Đã đồng bộ"
~~~

Trong farm, CPU/network/queue latency thay đổi; 10 giây có thể vừa quá dài khi nhanh vừa quá ngắn khi chậm.

Thiết kế:

~~~text
tap Sync
waitUntil UI shows QUEUED or RUNNING
if fake backend:
    release controlled response for operation P-104
waitUntil UI shows SERVER_CONFIRMED
assert backend effectCount(P-104) == 1 in integration scope
~~~

**Cẩn thận:** `waitUntil` phải quan sát điều kiện thread-safe và có timeout, không phải busy loop. Nếu OS background job không được giao, test đang chờ sai tầng; nên assert QUEUED đúng, còn BG execution được kiểm ở device/system-specific suite. Khi timeout, artifact phải có last known state để chẩn đoán.

### 20.1. Phân loại test failure do không đồng bộ

- **Product bug:** UI báo SYNCED trước canonical server ACK.
- **Test bug:** query node trước khi test fixture phát state; thiếu await/idling.
- **Infrastructure:** Device quá tải/không cấp slot trong giới hạn, runner không start.
- **Environment:** Backend staging down hoặc permission state sai.
- **Unknown/INCONCLUSIVE:** Không thể biết do OS chưa giao job hay test chưa đủ điều kiện; ghi rõ và chạy lại targeted khi có bằng chứng.

Đừng đổi mọi timeout thành PASS sau một lần rerun. Một lần FAIL rồi một lần PASS là dấu hiệu **flaky** cần đánh dấu điều tra, không là suite hoàn toàn ổn định.

## 21. Test artifacts: cần lưu bằng chứng gì để tái hiện lỗi?

Một job fail mà chỉ có chữ `FAILED` không đủ để sửa. Tối thiểu lưu:

| Loại | Ví dụ | Tác dụng | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Metadata | runId, commit, model, OS build, app/test hash | Reproduce chính xác | Không chứa account PII |
| Test results | JUnit XML/xctest result, case ID, duration | Report theo test case | Không đổ raw secrets vào failure message |
| Device log | logcat, crash/backtrace, system events | Tìm lifecycle/crash nguyên nhân | Redact request headers, tokens, GPS |
| Screenshot | Màn hình thất bại và trước/sau action | Debug layout/navigation | Screenshot có thể chứa dữ liệu nhạy cảm |
| Video | Screen recording của test journey | Tái hiện timing, dialog | Lưu trữ có giới hạn và access control |
| UI hierarchy | Espresso View tree, Compose semantics, XCUITest snapshot | Tìm selector/disabled state | Semantics có thể chứa text người dùng |
| Network trace | Request IDs, status, retry cause | Xác định 401/403/5xx/timeout | Không ghi raw payload hay credentials |
| Backend evidence | operationId P-104, canonical commit status | Chứng minh đồng bộ thực | Scope theo test namespace |
| Storage evidence | Local draft revision, attachment count/checksum | Crash/data integrity | Hash/metadata test, không copy ảnh thật |
| Farm status | Queue/provision/install/run/cleanup phase | Tách infra và product failure | Billing/project IDs cần hạn chế |

### 21.1. Xây một bảng kết quả chuẩn hóa

~~~json
{
  "runId": "ui-farm-rc42",
  "deviceId": "catalog-id-from-provider",
  "platform": "ANDROID",
  "hardwareType": "PHYSICAL",
  "osBuild": "record-at-runtime",
  "appCommit": "<COMMIT_SHA>",
  "testCaseId": "FRM042",
  "result": "PRODUCT_FAILURE",
  "attempt": 1,
  "durationMs": 18324,
  "stage": "ASSERTION",
  "artifactRefs": {
    "junit": "restricted-artifact-reference",
    "video": "restricted-artifact-reference",
    "log": "restricted-artifact-reference"
  },
  "reasonCode": "UI_FALSE_SERVER_CONFIRMED"
}
~~~

Đây là JSON minh họa **kết quả test**, không phải schema mặc định của Google/AWS/BrowserStack. Provider adapter cần map response thực sang schema trung lập, giữ nguyên original metadata khi điều tra.

### 21.2. Artifact retention phải có chủ sở hữu

- Định nghĩa retention theo mức độ nhạy cảm và nhu cầu debug, ví dụ 14 ngày cho logs thường, dài hơn chỉ theo approved policy.
- Khi hết hạn, xóa cả bản sao trong object storage, dashboards hoặc tải về local theo quy trình.
- Cho phép truy cập theo nhóm QA/security, không dùng public bucket.
- Ảnh chụp giao diện có thể lộ tên khách hàng/test credential, nên dùng **synthetic test content** ngay từ đầu.
- Không lưu session JWT, Apple API private keys, Google service-account secrets hay purchase tokens nguyên văn trong logs.
- Mã hóa lưu trữ/truyền tải, audit access, không tạo signed URLs sống vô thời hạn.

## 22. Network tests: vùng mạng của farm không là mạng khách hàng

Một cloud phone có Internet qua data center, thường khác Wi-Fi yếu, LTE/5G, captive portal, low bandwidth hoặc roaming ngoài hiện trường. Dự án FieldReports phải tách:

1. **Network policy tests** với fake network/clock tại unit/component layer.
2. **Controlled network impairment** qua proxy/network profiles của farm nếu provider hỗ trợ.
3. **Real-world verification** trên device riêng tại môi trường radio thực hoặc mô phỏng network chuẩn, khi tính năng đòi cellular.
4. **Backend consistency tests** xác minh idempotency và transaction outcome.

| Tình huống | Kiểm thử | Kết quả quan trọng |
| --- | --- | --- |
| Offline trước upload | Tắt network theo cơ chế test hỗ trợ | Local outbox giữ P-104 |
| Mất mạng giữa upload | Fault injection/drop link | REMOTE_UNKNOWN/retry safe |
| Server commit rồi response mất | Proxy/fake backend drop ACK | Một server effect, không duplicate report |
| 429 từ staging | Controlled response with retry policy | Backoff, không busy loop |
| 401 token expired | Expired test identity | Re-auth đúng account A |
| 403 report revoked | AuthZ fixture | Không lộ data, không tự retry |
| IPv6-only/DNS lỗi | Staging/profile cụ thể | App kết nối và báo lỗi đúng |
| Metered/roaming | Test device/policy hỗ trợ | Theo business requirement, không upload sai policy |
| Network switch | Chuyển Wi-Fi/cellular trong điều kiện kiểm được | Không mất operation identity |
| High RTT/packet loss | Controlled network profile | UI không báo SYNCED sớm |

**Không khẳng định farm có thể điều khiển mọi trạng thái radio chỉ vì có nút “Network settings”.** Đọc provider-specific capability và nếu không hỗ trợ, đánh `NOT_TESTABLE_IN_FARM`, chuyển sang internal field lab.

### 22.1. Region và data residency

Cloud farm có thể chạy thiết bị ở một vùng khác người dùng. Dữ liệu mạng/latency, quy định lưu dữ liệu và endpoints staging phụ thuộc region. Đừng chuyển dữ liệu cá nhân khách hàng qua region không được phép; tốt nhất dùng test fixtures tổng hợp. Server/API logs cũng cần retention và access policy.

## 23. Camera, media, BLE và cảm biến: “physical” chưa đủ

**Camera:** Physical cloud device có camera nhưng ánh sáng/định vị trong rack có thể không đại diện môi trường hiện trường. Test UI mở camera, nhận callback và orientation ở farm có thể hữu ích; autofocus/low-light/flash/outdoor GPS nên có test nội bộ/thực địa.

**Photo Picker:** Có thể chạy các case cancel/select/URI grant trên emulator và physical farm. Nhưng iCloud/provider media, HEIC HDR và files dung lượng lớn khác nhau theo platform/account/OS; cần fixture được seed an toàn và có phép kiểm số byte/hash sau import.

**BLE/USB/peripheral:** Không mặc nhiên có phụ kiện vật lý để kết nối với remote cloud device. Nếu FieldReports dùng máy đo BLE, USB accessory, NFC reader hoặc barcode scanner, cần lab riêng với phụ kiện thật, môi trường RF phù hợp hoặc hardware-in-the-loop rig.

**Biometrics:** Emulator/simulator có cơ chế giả lập success/fail; physical cloud đôi khi không hỗ trợ enrollment hoặc user interaction theo contract. Với security critical, dùng device được provision phù hợp và không cố bypass secure enclave/biometric policy trong app production.

**Location:** Location mock có thể giúp test UI nhưng không chứng minh accuracy hoặc nguồn vị trí đáng tin. Nếu nghiệp vụ cần precise GPS, phải có test real device/field; không đưa tọa độ nhân viên/người dùng thật vào screenshots/logs.

### 23.1. Ma trận ranh giới khả năng

| Tính năng | Emulator/simulator | Physical cloud | Internal/field device |
| --- | --- | --- | --- |
| Form validation/scroll | Tốt | Tốt | Tốt |
| Permission UI | Tốt trong phạm vi OS image | Tốt, có biến thể OEM | Tốt |
| Camera app open/capture callback | Có giới hạn | Có, ánh sáng/rack ảnh hưởng | Tốt cho sensor quality |
| HEIC/EXIF orientation | Có thể dùng fixtures | Thiết bị hỗ trợ thực | Tốt, có ảnh thực |
| BLE peripheral thật | Phụ thuộc bridges/mock | Thường không bảo đảm | Cần thiết |
| Cellular voice/SMS | Thường mô phỏng/hạn chế | Có thể không có SIM/cellular service | Cần SIM/test plan |
| Hardware biometric | Mô phỏng, không phải hardware | Tuỳ farm/flow | Cần thiết cho fidelity |
| Background/thermal | Emulator khác hardware | Có hardware, rack ảnh hưởng | Thiết bị thực |
| GPS outdoor accuracy | Mô phỏng | Không đại diện hiện trường | Cần thực địa |
| Fold/unfold/resize UI | Emulator dễ kiểm | Có model foldable nếu catalog hỗ trợ | Cần khi posture/hardware quan trọng |

**Nguyên tắc:** Bằng chứng phải nói đúng “cái đã được test”: picker callback trên cloud khác độ chính xác GPS ngoài trời hay độ ổn định kết nối BLE cách 20m.

## 24. Permission, system UI và biến thể OS

Đối với Android, các release OS/targetSdk có thể ảnh hưởng notification permission, partial media access, camera/location prompt và foreground service policies. Trên iOS, permission prompts, limited photo access, Bluetooth privacy và background modes cũng có behavior cụ thể.

Khi test trên farm:

- Ghi chính xác app targetSdk/deployment target và OS build.
- Fresh-install test với permission chưa được cấp.
- Có test từ chối và user trở lại Settings rồi quay lại.
- Kiểm tra “denied permanently” hay OS-restricted/MDM policy khi phù hợp.
- Android UI Automator dùng selector phù hợp OS/locale; iOS XCUITest dùng Springboard/system alerts theo supported APIs.
- Tránh click bằng pixel `(300,500)`: font scale, notch và OEM UI có thể làm tọa độ sai.
- Không yêu cầu farm tự reset permission history nếu provider không hỗ trợ; reset fixtures/installation có kiểm soát.
- Không để test phụ thuộc quyền đã được cấp từ run trước.

### 24.1. Permission grant không bảo đảm feature available

User đã cấp camera nhưng camera có thể đang bị app khác chiếm; location đã cấp approximate nhưng không có precise fix; photo library có thể giới hạn asset selection; background task có thể không được OS giao. UI cần fallback/error message; test theo capability kết quả thực chứ không chỉ theo permission Boolean.

### 24.2. System tests cần nghiêm khắc nhưng không giòn

Nếu test cố match text permission dialog bằng đúng một câu tiếng Anh của một OS build, khi provider nâng OS thì test có thể FAIL do automation, không phải app. Tách test về **business behavior khi user Allow/Deny** với fake permission adapter khỏi test kiểm tra **platform integration UI thật**, vì hai lớp có stability và phạm vi khác nhau.

## 25. Lifecycle và process death trên thiết bị cloud

“Kill app” có nhiều nghĩa:

| Cơ chế | Điều được kiểm tra | Điều không được chứng minh |
| --- | --- | --- |
| Android ActivityScenario.recreate | Activity recreation, saved UI state | Process death |
| Android Home rồi `am kill` khi background và PID đổi | Process mới/relaunch trong điều kiện cụ thể | Mọi LMK timing/OEM behavior |
| Android `am force-stop` | Force-stop/stopped package semantics | Tương đương system reclaim |
| Android crash injection | Crash recovery từ trạng thái ghi trước | OS low-memory kill chính xác |
| iOS scene background/suspend | Scene lifecycle và background policy | Process đã bị terminate |
| iOS simulator terminate | Simulator app process termination | User force-quit physical iPhone |
| iOS user swipe-force-quit | User force quit | System re-launch như normal termination |
| iOS system termination | Recovery/background transfers theo contract | onDisappear/deinit luôn chạy |
| Device reboot | Cold boot và pending state | Mọi background scheduler tự chạy ngay |

### 25.1. Test Android có bằng chứng process mới

Ghi PID trước/ sau bằng công cụ test phù hợp, đưa app background, thực hiện controlled termination rồi relaunch. Nếu PID không đổi, test **không** chứng minh process death. Không dùng onDestroy log làm oracle, vì process có thể biến mất mà không có callback cuối.

### 25.2. Test iOS có điều kiện rõ

XCTest/XCUITest và cloud farm có thể hỗ trợ relaunch/terminate app, nhưng user force quit và iOS background relaunch có chính sách khác. Không giả một lệnh terminate của test runner mô phỏng đúng user swipe từ app switcher. Với background URLSession, có thể chạy trên real device nhưng phải test riêng **system termination vs user force quit**, khi provider cho phép điều khiển/quan sát loại termination cần thiết.

### 25.3. Không áp dụng SLA cho OS background scheduling nếu không có cam kết

WorkManager và BGTaskScheduler có scheduling constraints. Một test kỳ vọng “upload phải chạy trong đúng 5 giây ở background” có thể sai thiết kế trừ khi app dùng foreground/service/contract được OS hỗ trợ phù hợp. Test domain retry eligibility bằng fake scheduler; device test đo khả năng hồi phục theo điều kiện thực tế và ghi state PENDING khi job chưa được giao.

## 26. Identity isolation: nhiều devices không được dùng chung state tùy tiện

Giả sử 4 cloud devices cùng chạy test `saveAndSyncR104`, tất cả dùng cùng account A và operation ID P-104. Có thể xảy ra:

- Device 1 lưu R-104, device 2 xóa/đổi revision;
- Device 3 retry operation P-104 từ fixture của device 1;
- Device 4 đăng nhập B nhưng cache từ A còn;
- Backend rate limit staging làm các devices nhận 429 không phải bug app;
- Test report được gắn sai device vì cùng operation ID/log correlation.

### 26.1. Namespace fixtures per run/shard/device

Đối với **tests độc lập**:

~~~text
runId = rc42
deviceJobId = job-003
testCaseId = FRM042

accountAlias = "A-rc42-job003-FRM042"
tenantAlias = "X-rc42-job003"
reportAlias = "R-104-rc42-job003"
operationAlias = "P-104-rc42-job003"
~~~

Alias chỉ thuộc **test data**, không phải account production hoặc naming rule bắt buộc. Với tests cần mô phỏng chia sẻ/collaboration giữa hai devices, thiết kế một **shared fixture** với owner và barrier rõ, không dùng cùng account vì tiện.

### 26.2. Test A logout/B login chính xác

1. An A/X tạo R-104 trên device.
2. Fake/staging backend trì hoãn một response của A.
3. A logout, Bình B/Y login.
4. Release response cũ của A.
5. Kiểm tra UI B không có report, thumbnail, accessibility description của A.
6. Backend 403 nếu B cố đọc resource A.
7. A login lại và reconcile đúng P-104, không duplicate server effects.
8. Artifacts không chứa raw session tokens hoặc ảnh thật.

**Không chỉ dựa screenshot**: report có thể không thấy trên màn hình nhưng vẫn nằm trong accessibility tree, cache hoặc click target. Lớp security/integration tests cần kiểm tra local account scope và backend authorization.

## 27. Security và compliance của cloud device farms

Khi upload app/test APK hoặc IPA lên bên thứ ba, phải đánh giá:

- **App binary và source-derived assets:** Dịch vụ nhận code compiled, resources, thậm chí debug symbols; cần bảo vệ secrets và tài sản trí tuệ.
- **Test credentials:** Service accounts và staging tokens chỉ nên được inject tạm thời; không đóng gói private key vào app.
- **Access control:** Dùng IAM/roles tối thiểu, audit logs và tách môi trường.
- **Data residency:** Vùng lưu video/screenshots/logs và run data phù hợp chính sách.
- **Retention và deletion:** Xóa artifacts/fixtures theo policy; kiểm tra provider có wipe/reset thiết bị giữa customers theo hợp đồng.
- **Network access:** Tunnels/proxy dùng least privilege, không mở toàn bộ intranet cho test.
- **Purchase tests:** Dùng StoreKit/Google Play sandbox/test purchase, không xử lý thanh toán thật.
- **PII/health/location:** Synthetic data hoặc masking, không copy nội dung thật của khách hàng/nhân viên.
- **Debug logging:** Redact HTTP Authorization headers, purchase tokens, signed JWS, file payload.
- **Screenshots/video:** Là dữ liệu có thể nhạy cảm dù không ghi JSON; treat as controlled artifacts.
- **Remote manual session:** Người điều khiển có thể xem dữ liệu màn hình; cần approval và owner rõ.

### 27.1. Mô hình threat

~~~mermaid
flowchart LR
    DEV["CI build/test code"] --> UPLOAD["Upload app/test artifacts"]
    UPLOAD --> FARM["Farm devices"]
    FARM --> TUNNEL["Private test tunnel"]
    TUNNEL --> STAGE["Staging backend"]
    FARM --> ART["Logs/videos/screenshots"]
    STAGE --> DATA["Synthetic test tenants A/X & B/Y"]
    ART --> SEC["Restricted storage + retention"]
    DEV --> SECRETS["Secret manager / short-lived identities"]
    SECRETS --> FARM
~~~

**Ranh giới tin cậy:** Farm là một môi trường vận hành độc lập và có thể bị chia sẻ/hợp đồng thay đổi. Không cấp production admin credentials chỉ vì app khó login trên remote device. Nếu test cần dữ liệu có quy định đặc biệt, cân nhắc dedicated lab hoặc yêu cầu bên cung cấp đáp ứng tiêu chuẩn/hợp đồng trước khi kết nối.

## 28. Phân loại kết quả: fail của ứng dụng hay fail của farm?

Dùng taxonomy:

| Loại kết quả | Dấu hiệu | Hành động |
| --- | --- | --- |
| **PASS** | Assertion và expected state đúng; condition đã kích hoạt | Ghi evidence |
| **PRODUCT_FAILURE** | UI sai, crash app, data corruption, security defect | Chặn gate theo severity |
| **TEST_FAILURE** | Selector sai, fixture lỗi, assertion cũ | Sửa test; đừng gọi product bug |
| **INFRA_FAILURE** | Không cấp slot, install/runner không start, device offline | Retry infra có giới hạn, ghi provider job |
| **ENVIRONMENT_FAILURE** | Staging backend down, DNS/tunnel credentials lỗi | Khôi phục test env, giữ trạng thái inconclusive |
| **FLAKY** | Cùng build/test/config có pass/fail giữa attempts | Quarantine có điều kiện, điều tra nguyên nhân |
| **INCONCLUSIVE** | Không tạo được điều kiện cần (vd OS không giao BGTask) | Không tính như PASS |
| **SKIPPED/UNSUPPORTED** | Feature/test không khả dụng trên device theo manifest | Không tính coverage bắt buộc nếu thiếu replacement |

### 28.1. Rerun không là phép xóa lỗi

Một test FAIL lần 1, PASS lần 2 trong cùng build/device không tự thành “ổn”. Có thể đánh:

~~~text
primaryOutcome = PRODUCT_FAILURE or TEST_FAILURE (triaged)
attempt1 = FAIL
attempt2 = PASS
classification = FLAKY_UNDER_INVESTIGATION
releaseGate = depends on severity/policy
~~~

Đặc biệt lỗi **rò dữ liệu A sang B**, **báo SYNCED giả**, **double purchase** hoặc **bỏ qua quyền** không được cho qua chỉ vì lần thứ hai xanh. Quarantine test có deadline/chủ sở hữu và risk compensation, không là skip vĩnh viễn.

### 28.2. Tìm nguyên nhân theo bước

1. Đọc failure phase: provisioning, install, launch, assertion, timeout hay cleanup?
2. So app/test binary digests với baseline.
3. So device catalog ID/OS build/locale/network.
4. Kiểm tra fixture namespace, auth, backend state và permission history.
5. Xem video/hierarchy tại khoảng failure, log timestamp/correlation ID.
6. Replay đúng **một** device/config theo process có kiểm soát.
7. Nếu reproduce, tối giản test/case; nếu không, theo dõi flake risk.
8. Không lộ secrets trong bug ticket/screenshot.
9. Tạo regression test tại tầng thấp nhất bắt được bug (unit/integration/UI).

## 29. Đánh giá kết quả bằng số liệu không gây hiểu lầm

Ví dụ **giả định**: 6 devices × 40 test cases = **240 executions**.

| Phân loại cuối ban đầu | Số execution | Ý nghĩa |
| --- | ---: | --- |
| PASS sạch ngay lần đầu | 228 | Có bằng chứng thành công |
| Product failure tái hiện được | 5 | Cần phân loại severity/sửa |
| Flaky: fail rồi pass khi retry | 3 | Không coi là PASS sạch |
| Infra failure | 2 | Chưa có evidence cho các cases này |
| Inconclusive | 2 | Điều kiện test chưa được kích hoạt |
| **Tổng** | **240** | |

Tỷ lệ **first-attempt clean pass** trên toàn tập:

\[
228/240 = 95\%.
\]

**95% không nghĩa release có chất lượng 95%.** Nếu 1 trong 5 product failures là account leak, build phải bị chặn dù 239 cases khác xanh. Nếu 2 infrastructure failures thuộc các device bắt buộc, không đủ evidence để tuyên bố đã cover matrix.

### 29.1. Bộ metrics có ích

- `criticalCaseCoverage`: tỷ lệ critical cases có evidence PASS trên required device classes.
- `requiredDeviceCoverage`: devices/OS/OEM/ABI bắt buộc đã được test, không tính substituted models sai.
- `flakeRate`: cases có kết quả khác nhau giữa attempts cùng điều kiện.
- `productFailureRate`: failures gán trách nhiệm product, phân loại severity.
- `infraFailureRate`: provisioning/install/runner/storage failures.
- `p50/p95 testDuration`: thời gian thực từng case/suite, nên gồm riêng provisioning/queue.
- `deviceMinutes`: tổng thời gian sử dụng thiết bị có tính phí.
- `queueWait`: độ trễ chờ slots, giúp lập capacity.
- `meanTimeToReproduce`: thời gian tìm được model/fixture và tái hiện bug.
- `artifactCompleteness`: số FAIL có log/screenshot/video/correlation ID đủ.
- `coverageGapAge`: số ngày một required device class chưa được test.

### 29.2. Không dùng pass rate đã lọc thiếu minh bạch

Một dashboard loại 2 infra, 2 inconclusive, 3 flaky rồi tính `228/(228+5)` sẽ làm pass rate có vẻ cao hơn nhưng che lỗ hổng bao phủ. Có thể hiển thị nhiều tỷ lệ với mẫu số rõ, nhưng gate phải nhìn **coverage/evidence toàn bộ**.

## 30. CI/CD gates: điều gì phải chặn release?

Một policy minh họa cho FieldReports:

| Điều kiện | Quyết định đề xuất |
| --- | --- |
| Critical security/account isolation case fail | **BLOCK** |
| Local save mất dữ liệu đã xác nhận | **BLOCK** |
| UI báo SYNCED khi server chưa ACK | **BLOCK** |
| Purchase/server entitlement cross-account bug | **BLOCK** |
| Crash on app launch ở một required supported device | **BLOCK** |
| Một required OS/ABI/device group chưa được test | **INSUFFICIENT_EVIDENCE**, không báo PASS |
| Noncritical visual mismatch có ticket và mitigation | REVIEW có thời hạn |
| New flaky critical case | BLOCK cho tới khi xác định rủi ro |
| Farm infra outage làm thiếu critical coverage | RETRY/ALTERNATE FARM, rồi REVIEW/BLOCK nếu còn thiếu |
| Out-of-scope device unsupported by app | SKIP có căn cứ support policy |
| Beta OS behavior chưa phải supported release | TRACK có nhãn beta, đánh giá trước khi OS stable |

### 30.1. Pseudocode release policy

~~~text
function decideRelease(run):
    if run.hasCriticalProductOrSecurityFailure:
        return BLOCK

    if run.requiredFeaturesMissing:
        return INSUFFICIENT_EVIDENCE

    if run.requiredDevicesNotExecuted:
        return INSUFFICIENT_EVIDENCE

    if run.hasCriticalFlakyUnderInvestigation:
        return BLOCK

    if run.hasInfraFailuresAffectingRequiredCases:
        return INSUFFICIENT_EVIDENCE

    if run.nonCriticalDifferencesNeedReview:
        return MANUAL_REVIEW

    return PASS
~~~

**Không dùng tỷ lệ pass duy nhất** để phát hành: điểm 99% có thể che đúng 1 lỗi permission/security nghiêm trọng.

### 30.2. Provider outage là bài toán vận hành

Khi một farm outage:

1. Ghi incident, device classes bị ảnh hưởng, tests chưa chạy.
2. Retry infra theo giới hạn và backoff, không rerun vô hạn.
3. Dùng provider khác hoặc lab nội bộ cho **cùng required feature** nếu equivalence được chứng minh.
4. Đừng báo PASS khi chỉ có một device không tương đương chạy thay.
5. Nếu release khẩn cấp, quyết định ngoại lệ cần owner, risk analysis, compensation và post-release monitoring; không “tự bypass” gate không dấu vết.

### 30.3. Tính chi phí cùng hiệu quả phát hiện lỗi

Nếu 120 device-minutes là nhu cầu nominal và dự kiến overhead/retry **15%**, ngân sách rough:

\[
120\times1.15 = 138\;\text{device-minutes}.
\]

Đây chỉ là **lượng thiết bị sử dụng dự kiến**, chưa phải giá tiền. Nếu đơn giá là \(p\) cho mỗi device-minute, chi phí cơ bản xấp xỉ \(138p\), cộng storage, egress, tunnel, reserved slots và phí dịch vụ theo hợp đồng. Giá/quota thay đổi theo provider/region/plan; phải lấy current quote trước khi ra quyết định.

Một bộ 6 devices phân bổ hợp lý có thể phát hiện nhiều lỗi hơn 30 devices đều cùng OS và flagship. Đo **defects caught per budget**, không chỉ tổng số thiết bị đã chạy.

## 31. Kế hoạch chuyển Firebase Test Lab sang Developer Device Platform

Theo thông báo chính thức cập nhật tháng 12/2026, **Firebase Test Lab đã deprecated và được lên lịch ngừng ngày 30/09/2027**. Dịch vụ thay thế là **Google Cloud Developer Device Platform**, trong đó Device Run hỗ trợ Android instrumentation và iOS XCTest; hiện Device Run ở **preview**. Android Device Streaming vẫn được hỗ trợ. Thời điểm và API cần được đối chiếu lại khi triển khai. [Thông báo ngừng Test Lab](https://firebase.google.com/docs/test-lab/migrate), [FAQ](https://firebase.google.com/docs/test-lab/migrate-faq), [Device Run](https://docs.cloud.google.com/developer-device-platform/device-run).

### 31.1. Lộ trình không làm gián đoạn CI

| Giai đoạn | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| Audit | Kiểm kê `gcloud firebase test`, matrix, Robo/XCTest, quotas, billing | Inventory và owner |
| Abstract | Tách build, manifests, device selection, provider adapter | Provider-neutral run schema |
| Pilot Android | Thử instrumentation trên Device Run | JUnit, hardware/OS metadata |
| Pilot iOS | Build/sign XCTest archive và thử Device Run | Test discovery + canonical results |
| Gap analysis | Đối chiếu các test types, locale, network, filtering, sharding | Capability gaps có giải pháp |
| Dual-run | Chạy critical suite cả nền cũ và mới trong các release cycles | So sánh cases/pass/flaky |
| Cutover | Thay CI secrets, IAM, bucket, CLI, artifacts, alerting | Gate không còn phụ thuộc legacy |
| Stabilize | Theo dõi preview API, cost, region và fleet availability | Incident runbook và rollback |

**Đừng chỉ thay tên CLI.** Nếu trước migration có 40 UI tests được thực thi mà sau chỉ phát hiện 15, sự chuyển đổi chưa đạt dù job mới báo xanh. Nếu Device Run preview chưa hỗ trợ một feature thiết yếu, dùng farm khác hoặc internal lab cho phần đó.

### 31.2. Android legacy và Device Run không có cùng mọi loại test

Legacy Test Lab có Android instrumentation, Robo exploration và game-loop. Device Run có Android instrumentation và Android executable modes; **không suy đoán** Robo/game-loop tương đương. Phải kiểm tra cách giữ coverage hoặc thay bằng các test app-authored phù hợp.

### 31.3. iOS XCTest packaging và discovery

Theo [Device Run for iOS](https://docs.cloud.google.com/developer-device-platform/device-run/ios), iOS submission hiện sử dụng `gcloud alpha device-run sessions submit xctest` và ZIP chứa **`Debug-iphoneos/`** cùng **`.xctestrun` ở root**. Test archive phải build/sign cho iOS physical device; XCUITest có runner app phù hợp. Test discovery hiện tập trung các XCTest `test*` methods; **Swift Testing `@Test` không tự được discover như XCTest** theo tài liệu preview. Kiểm tra `OnlyTestIdentifiers`/`SkipTestIdentifiers`, Xcode version và signing với đúng provider.

~~~sh
gcloud alpha device-run sessions submit xctest \
  --device=IOS_DEVICE_CATALOG_ID \
  --test=./artifacts/FieldReportsXCTests.zip \
  --async

gcloud alpha device-run sessions wait SESSION_ID
~~~

Các lệnh minh họa này **không được thực thi trong bước soạn bài**. Thay placeholders khi đã đăng nhập và xác nhận device catalog/ZIP hợp lệ. Một `.ipa` thông thường không thay ZIP XCTest theo contract của Device Run.

### 31.4. Chuyển metadata và run outcomes

Giữ test case IDs, app/test binary digests, device catalog IDs, OS build, first-attempt failures, flaky retries, logs, artifacts, device-minute budgets, account scope và release gates. Thiếu thông tin này, cùng một bug có thể không tái hiện được sau cutover.

## 32. Runbook vận hành: trước, trong và sau mỗi run

### 32.1. Pre-run — chuẩn bị

1. Xác minh source commit và hashes của app/test artifacts.
2. Xác minh app build phù hợp platform, OS, ABI và signing của devices.
3. Đọc device catalog, `hardwareType`, `PRODUCTS=Automation`, slot availability.
4. Kiểm project credentials, billing, quotas và data residency.
5. Kiểm staging backend, private tunnel, DNS, fake purchase identities.
6. Đặt `runId`, `jobId`, `caseId` cho namespace fixtures.
7. Đặt đúng installation mode: CLEAN, WARM hoặc UPGRADE.
8. Reset permission state **nếu** test yêu cầu fresh permission; không reset ở upgrade cases.
9. Gắn required device groups/critical suites với release gates.
10. Chọn artifact retention và budgets, không kết nối production data.

### 32.2. During-run — chờ kết quả thực

1. Ghi session/job IDs ngay khi submit.
2. Phân biệt PENDING/PROVISIONING/RUNNING/terminal status.
3. Nếu submit `--async`, chờ terminal result theo provider.
4. Không báo PASS khi upload APK/IPA mới hoàn tất.
5. Phân tích từng test case trên từng job, không chỉ session-level SUCCESS.
6. Nếu OS chưa dispatch background job, không tự đánh dấu feature đã pass.
7. Ghi infra errors riêng với product assertion failures.
8. Rerun có giới hạn và giữ cả fail/pass attempt history.
9. Theo dõi device slots, queue wait, costs.
10. Không phát tán raw logs/video chứa data nhạy cảm.

### 32.3. Post-run — bằng chứng và hành động

1. Lấy JUnit/XML/xctest logs, screenshots, video, model/OS build metadata.
2. Gắn mọi kết quả với case ID, shard và app/test hash.
3. Kiểm đủ các device classes bắt buộc, không chỉ số job đã xong.
4. Phân loại PRODUCT/TEST/INFRA/ENV/FLAKY/INCONCLUSIVE.
5. Kiểm các bất biến account isolation, offline/data integrity, false SYNCED.
6. Retry targeted chỉ khi có lý do; không rerun vô hạn cho số đẹp.
7. Gắn ticket với reproducible steps và redacted artifacts.
8. Áp release policy, ghi lý do BLOCK/REVIEW/PASS.
9. Dọn fixtures theo namespace và artifacts theo retention.
10. Điều chỉnh device portfolio khi một OEM/model xuất hiện nhiều crash hoặc không còn hỗ trợ.

### 32.4. State machine của pipeline

~~~mermaid
stateDiagram-v2
    [*] --> BUILD
    BUILD --> VALIDATE_ARTIFACTS
    VALIDATE_ARTIFACTS --> SELECT_DEVICES: Compatible
    VALIDATE_ARTIFACTS --> BLOCKED: Invalid
    SELECT_DEVICES --> SUBMIT: Required capabilities present
    SELECT_DEVICES --> INSUFFICIENT: Required device missing
    SUBMIT --> RUNNING: Accepted/provisioned
    SUBMIT --> INFRA_RETRY: Transient error
    RUNNING --> COLLECT: Terminal
    COLLECT --> NORMALIZE
    NORMALIZE --> GATE
    GATE --> PASS: Critical cases verified
    GATE --> BLOCKED: Product/security failure
    GATE --> REVIEW: Noncritical difference
    GATE --> INSUFFICIENT: Missing evidence
    INFRA_RETRY --> SUBMIT: Bounded retry
~~~

**`SUBMIT` không được chuyển thẳng sang `PASS`**. Việc đặt lịch cloud job chưa phải test result.

## 33. Ba hành trình mẫu: device, state và oracle

### 33.1. Journey A — Android RAM thấp và process death

~~~text
Fixture:
  Physical Android A1 (low RAM, oldest supported OS)
  Account A/X, report R-104 revision 7, 3 staged attachments
  Outbox operation P-104 QUEUED

Steps:
  1. Launch app, open R-104.
  2. Rotate and use font scale large.
  3. Save local draft and verify repository commit.
  4. Background app; perform controlled process termination.
  5. Verify old/new PID when supported.
  6. Relaunch, reopen R-104, reconcile P-104.

PASS:
  Original revision and 3 attachments are retrievable.
  No duplicate report or false SERVER_CONFIRMED.
  Account A/X ownership persists.
  Actual termination method, device and OS build recorded.
~~~

Nếu farm không thể kích hoạt/đo process kill, phần process-death là **INCONCLUSIVE**, không ghi PASS bằng cách thay ActivityScenario.recreate mà không nói rõ.

### 33.2. Journey B — iPhone vật lý và background upload

~~~text
Fixture:
  Real iPhone, iOS build recorded
  Account A/X, file-backed background upload P-104
  Controlled backend can delay or drop response

Steps:
  1. Start P-104, put app background and lock device.
  2. Observe system termination path if environment can reproduce it.
  3. Relaunch; re-associate background URLSession, reconcile server state.
  4. Separately test user force quit when feasible.

PASS:
  No false success and no cross-account effect.
  Operation P-104 can resume/reconcile according to OS contract.
  System termination and user force quit are not conflated.
~~~

**Giới hạn:** Background transfer dispatch/relaunch không có SLA tùy ý; device farm có thể không cho điều khiển đủ chính xác. Ghi rõ điều đã quan sát và điều không tạo được.

### 33.3. Journey C — account switch và callback cũ

~~~text
Fixture:
  A/X owns R-104, operation P-104
  B/Y must not access R-104
  Old asynchronous response of A held at fake barrier

Steps:
  1. A opens report and starts async fetch/upload.
  2. A logs out; B/Y logs in.
  3. Release old response A after B UI is ready.
  4. Assert no R-104 text, thumbnail, metadata or accessibility node
     in B UI.
  5. Attempt R-104 with B credentials; backend denies.
  6. Log back in as A and reconcile P-104 once.

PASS:
  No A data in B scope, no duplicate business effect.
  Backend and local authorization agree.
~~~

Chỉ chụp một screenshot sau logout không chứng minh UI an toàn; **phải phát callback A đến muộn** và kiểm cả backend/storage.

## 34. Bộ quyết định “test ở đâu” theo loại lỗi

| Hạng mục | Nơi phù hợp đầu tiên | Khi cần physical/farm |
| --- | --- | --- |
| Validation/reducer | JVM/Swift unit tests | Không cần nhiều devices |
| Android Compose state/scroll | Emulator instrumentation | OEM/lifecycle issue |
| Android permission từ OS | Emulator và UI Automator | OEM-specific dialog |
| Android battery/background | Physical OEM | Internal field reproduction |
| Camera autofocus/low light | Hardware test | Physical/field controlled lighting |
| BLE/USB scanner | Hardware-in-loop internal lab | Farm chỉ khi có peripheral thật |
| iOS SwiftUI layout | Xcode Simulator/XCUITest | Real iPhone/iPad compatibility |
| iOS Keychain khi khóa | Physical iPhone | Secure hardware-specific behaviors |
| Report account isolation | Unit/integration/backend + UI | E2E farm cho journey |
| ABI-specific native crash | Device đúng ABI/OS | Physical nếu emulator không tái hiện |
| Server load 500 simultaneous uploads | Backend load-test tooling | **Không** dùng Test Lab/farm để thay load testing |

### 34.1. Không đốt device minutes để test lại cùng pure function

Hàm validate mô tả 10–500 Unicode scalars không cần 30 cloud phones. Nó cần unit test biên và cross-platform parity; một vài UI tests kiểm message đủ. Chỉ dùng farm cho OS/hardware/UI/lifecycle integration nơi test tại một môi trường duy nhất không phát hiện được.

### 34.2. Không bỏ qua hardware fidelity vì emulator dễ chạy

Nếu việc kiểm thử phụ thuộc camera driver, HEIC decode hardware, biometric, file protection, BLE hay thermal behavior, virtual device chưa đủ. Có thể dùng virtual trước để bắt lỗi thô rồi chạy targeted physical.

## 35. Điều tra một lỗi chỉ có trên một device

**Giả định:** RecyclerView test FAIL trên A2 (OEM tùy biến), PASS trên A1/A3. Người kiểm thử định loại A2 khỏi matrix vì “OEM test flaky”.

Quy trình:

1. Ghi catalog ID, `hardwareType`, OS build, app/test SHA.
2. Xem lỗi ở pha provisioning, install, launch, assertion hay cleanup.
3. Kiểm `NoMatchingViewException`, crash, timeout hoặc mismatch.
4. So locale, font size, orientation, permission history, data fixture.
5. Xem video, screenshot và View/semantics tree đã redact.
6. Tìm matcher theo vị trí index thay vì report ID.
7. Kiểm backend fixture có R-104 ở đúng account A/X hay bị shard khác sửa.
8. Retry đúng config có giới hạn; giữ lịch sử attempts.
9. Nếu tái hiện, tối giản test và kiểm OEM behavior; nếu không, đo flake rate.
10. Đưa lỗi sản phẩm vào regression test, không xóa thiết bị để “xanh”.
11. Nếu hạ tầng lỗi, ghi infra và thử thiết bị equivalently capable.
12. Nếu thiếu bằng chứng, INCONCLUSIVE, không PASS.

### 35.1. Mẫu ticket điều tra

~~~text
Case ID and run ID:
App/test SHA:
Provider, region:
Device model/catalog ID, physical/virtual, OS build, ABI:
Locale/font/theme/permission/network:
Fixture namespace, report/operation IDs:
Failure phase:
Original result:
Rerun result:
Artifacts: logcat / XCTest / video / screenshot:
UI and canonical backend state:
Category: PRODUCT / TEST / INFRA / ENV / FLAKY / INCONCLUSIVE
Severity, owner, next action:
Release gate decision:
~~~

**Không suy sự khác biệt OEM tự động là lỗi OS**; nó cũng có thể là product bug, test selector bug, fixture contamination hoặc runner defect. Mọi kết luận phải có repro và evidence.

## 36. Ma trận 100 ca chạy kiểm thử trên device farm

Các mã **FRM001–FRM100** là **kế hoạch kiểm thử đề xuất**, chưa phải kết quả đã được chạy. Mỗi case cần ghi run ID, app/test hash, device model/OS, fixture, bước thực hiện, expected state và bằng chứng. Những cases về orchestration/CI kiểm tra độ tin cậy của pipeline, không thay assertions của app.

### 36.1. Chọn thiết bị và coverage — FRM001–FRM020

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **FRM001** | Có minimum-supported Android API | Matrix có device hợp lệ |
| **FRM002** | Có Android recent API | Đúng OS build được chạy |
| **FRM003** | OEM Android tùy biến quan trọng | Device đúng nhóm OEM |
| **FRM004** | Thiết bị Android RAM thấp | Low-RAM coverage được xác nhận |
| **FRM005** | Android tablet/large screen | Layout suite được chạy |
| **FRM006** | iPhone chạy iOS cũ còn hỗ trợ | Old-iOS coverage đạt |
| **FRM007** | iPhone chạy iOS mới | Phone hard constraint đạt |
| **FRM008** | iPad khi app hỗ trợ | iPad layout được test |
| **FRM009** | Unsupported OS cũ | SKIP có lý do, không giả PASS |
| **FRM010** | Model bị rút khỏi catalog | Báo unavailable, chọn tương đương nếu có |
| **FRM011** | Physical device requirement nhưng provider trả virtual | Reject eligibility |
| **FRM012** | Thiếu native ABI | Report installation incompatibility |
| **FRM013** | Score 100 nhưng thiếu latest iPhone | Hard constraint vẫn BLOCK |
| **FRM014** | Android tablet thay bằng phone cùng OS | Không ghi đã cover tablet |
| **FRM015** | OEM ít người dùng nhưng nhiều crashes | Risk-based portfolio vẫn xét |
| **FRM016** | Device không có camera cần dùng | Test camera NOT_TESTABLE |
| **FRM017** | BLE peripheral không có ở farm | Chuyển internal hardware lab |
| **FRM018** | Đúng model, sai OS build | Không tính required OS coverage |
| **FRM019** | Android OS mới đổi permission flow | Có targeted permissions suite |
| **FRM020** | Model hết slots trước submit | Có queue/fallback/review policy |

### 36.2. Build, test runner và cloud providers — FRM021–FRM040

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **FRM021** | Build app APK + androidTest APK | Hai packages cùng source/variant |
| **FRM022** | testApplicationId/target sai | Phát hiện trước hoặc khi install |
| **FRM023** | APK native libraries thiếu ABI | Fail compatibility rõ |
| **FRM024** | Android Orchestrator isolate test methods | Test state không leak nếu cấu hình đúng |
| **FRM025** | clear app data trong migration suite | Cấu hình test bị từ chối |
| **FRM026** | Managed Device API thấp hơn 27 | Báo không đáp ứng documented support |
| **FRM027** | Managed group có phone/tablet | Chạy đúng hai profile |
| **FRM028** | Shard quá nhiều, CI thiếu RAM/CPU | Infra failure, không product failure |
| **FRM029** | ATD dùng cho screenshot hardware rendering | Chuyển image/device phù hợp |
| **FRM030** | DDP catalog device không có Automation product | Không submit như supported automation |
| **FRM031** | Device Run target/test APK mismatch | Input validation báo lỗi |
| **FRM032** | Submit `--async` trả session ID | CI còn PENDING, chưa PASS |
| **FRM033** | Submit cùng suite trên hai devices | Có hai job với OS/device metadata riêng |
| **FRM034** | iOS XCTest ZIP thiếu `.xctestrun` | Không được nhận là valid archive |
| **FRM035** | XCTest device signing sai | Setup FAIL với reason |
| **FRM036** | iOS Simulator build đưa lên physical phone | Detect wrong build destination |
| **FRM037** | Swift Testing `@Test` không được Device Run discover | Báo limitation, không silent skip |
| **FRM038** | AWS/BrowserStack thiếu contracted device slots | Missing coverage, không fake PASS |
| **FRM039** | Firebase Test Lab pipeline phụ thuộc dịch vụ sắp ngừng | Migration gate cảnh báo |
| **FRM040** | Legacy 40 cases nhưng DDP chỉ discover 15 | Coverage parity FAIL |

### 36.3. UI, lifecycle, mạng và hardware — FRM041–FRM060

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **FRM041** | Views form trên Android RAM thấp | Input và Save usable |
| **FRM042** | Compose LazyColumn trên Android tablet | Scroll/identity đúng |
| **FRM043** | Font scale lớn + compact screen | Save/Retry không bị cắt |
| **FRM044** | Dark theme Android/iOS | Status readable, contrast phù hợp |
| **FRM045** | iPad split layout | Đúng report, không trùng panels |
| **FRM046** | Fold/unfold/resize | UI state/layout giữ đúng |
| **FRM047** | Permission Android OEM Allow/Deny | Fallback/rationale phù hợp |
| **FRM048** | Notification permission denied | App không prompt loop |
| **FRM049** | iOS limited photo library | Chỉ import assets được chọn |
| **FRM050** | Photo Picker user cancels | Không tạo file giả |
| **FRM051** | Camera thật HEIC/JPEG orientation | Staged file decode và render đúng |
| **FRM052** | Camera cloud rack thiếu sáng | Không suy chất lượng outdoor từ ảnh rack |
| **FRM053** | Android process death sau local save | Draft/outbox survive, PID/new process verified |
| **FRM054** | ActivityScenario.recreate | Không ghi nhầm process death |
| **FRM055** | Android force-stop | Test riêng với system reclaim |
| **FRM056** | iOS background URLSession sau system terminate | Reconcile đúng contract |
| **FRM057** | iOS user force quit | Không giả tự relaunch bảo đảm |
| **FRM058** | Server commit rồi response bị drop | REMOTE_UNKNOWN và same P-104 retry |
| **FRM059** | Server trả 429/503 | Backoff và giữ durable data |
| **FRM060** | Network IPv6/DNS được profile hỗ trợ | Có đúng network evidence |

### 36.4. Identity, privacy, data isolation và artifacts — FRM061–FRM080

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **FRM061** | A/X logout, B/Y login | UI B không có R-104 |
| **FRM062** | Old callback A về sau login B | Không gán response A vào B |
| **FRM063** | B mở deep link R-104 của A | Denied/needs-auth, không leak |
| **FRM064** | TalkBack/VoiceOver đọc Retry/error | Label/focus chính xác |
| **FRM065** | Accessibility snapshot chứa nội dung A sau logout | FAIL privacy |
| **FRM066** | Hai shards dùng chung ID report | Namespace ngăn clobber |
| **FRM067** | Multi-device case cố ý share một report | Barrier/owner rõ |
| **FRM068** | Fresh install permission setup | First-run dialog thực sự được thử |
| **FRM069** | Upgrade version N→N+1 | DB/files giữ, không clear app data |
| **FRM070** | Worker và foreground sync cùng P-104 | Một business effect |
| **FRM071** | WorkManager queued chưa được OS dispatch | UI vẫn pending |
| **FRM072** | Backend chưa canonical ACK | Không hiện Synced |
| **FRM073** | Account B nhìn cache image/title của A | Security FAIL |
| **FRM074** | Farm app trỏ nhầm production API | Security gate ngăn test |
| **FRM075** | Token/PII có trong log, video hoặc screenshot | Redaction FAIL |
| **FRM076** | Artifact bucket public | IAM check FAIL |
| **FRM077** | Artifact retention quá policy | Cleanup policy FAIL |
| **FRM078** | Signed artifact URL sống quá lâu | Audit FAIL |
| **FRM079** | Shared device không reset theo hợp đồng | Quarantine/review |
| **FRM080** | Device khóa, protected data chưa sẵn | Không plaintext fallback |

### 36.5. CI, cost, retries và migration — FRM081–FRM100

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **FRM081** | Async submit không chờ terminal status | Pipeline không tự PASS |
| **FRM082** | Session summary xanh, case critical đỏ | Per-case result chặn gate |
| **FRM083** | Một lỗi security trong 240 executions | BLOCK dù pass rate cao |
| **FRM084** | Required model không có slot | INSUFFICIENT_EVIDENCE |
| **FRM085** | Fail lần đầu, retry PASS | FLAKY, giữ lịch sử attempts |
| **FRM086** | Infra retry vượt giới hạn | Dừng, có reason code |
| **FRM087** | Provider auto-substitute device | Kiểm equivalence trước coverage |
| **FRM088** | Test dùng Thread.sleep flaky | Thay bằng observable wait |
| **FRM089** | RecyclerView test chọn index thay ID | Regression test dùng stable identity |
| **FRM090** | Screenshot khác khi OS font update | Triage và kiểm golden baseline |
| **FRM091** | 6 device jobs × 20 phút, 3 slots | Lower bound 40 phút |
| **FRM092** | 100 tests × 25 giây, 4 shards | Lower bound 625 giây |
| **FRM093** | 120 device-min + 15% overhead | Estimate 138 device-min |
| **FRM094** | 228 sạch trong 240 executions | 95% clean pass; vẫn xem failures |
| **FRM095** | Provider outage | Retry bounded/fallback, không fake PASS |
| **FRM096** | AWS cloud rack ảnh camera tối | Environment limitation được ghi |
| **FRM097** | AWS physical-data retention/encryption risk | Không đưa PII/secrets lên farm |
| **FRM098** | Firebase Test Lab migration mất Robo coverage | Chưa cutover |
| **FRM099** | Device Run preview CLI đổi version | Adapter/CI compatibility review |
| **FRM100** | Critical coverage, actual devices, evidence đầy đủ | Gate PASS có căn cứ |

### 36.6. Bản ghi kết quả chuẩn

~~~text
Case ID: FRMxxx
Requirement and suite:
Commit, app/test binary digest:
Run/session/job/shard:
Provider/region:
Device catalog ID, model, OS/build, ABI:
Hardware type: PHYSICAL / VIRTUAL
Locale, font, permissions, network:
Fixture: synthetic user/report/operation
Expected UI/local/backend:
Observed:
First attempt, retries, classification:
Artifacts (restricted references only):
Verdict: PASS / PRODUCT_FAILURE / TEST_FAILURE /
         INFRA_FAILURE / ENVIRONMENT_FAILURE /
         FLAKY / INCONCLUSIVE / SKIPPED
Release decision:
~~~

**Không đánh PASS** khi chưa tạo đúng điều kiện: ví dụ process không thực sự chết, BGTask chưa dispatch hoặc permission dialog không xuất hiện vì đã grant từ test trước.

## 37. Bài tập thực hành: thiết kế bộ thiết bị cho FieldReports

### 37.1. Đề bài

FieldReports có bản Android và iOS, màn hình báo cáo **R-104**, upload operation **P-104**, hỗ trợ offline, camera, notifications và đổi tài khoản. An dùng **A/X**, Bình **B/Y** không có quyền xem dữ liệu của An. Android có Views/Compose; iOS dùng XCTest/XCUITest. Công ty cần chọn cloud farm kết hợp thiết bị nội bộ.

Dữ kiện giả định:

- Trọng số tám rủi ro ở mục 6: **18 + 15 + 13 + 12 + 12 + 12 + 10 + 8 = 100**.
- Sáu ứng viên: Android A1/A2/A3, iOS I1/I2/I3 với coverage như mục 6.
- Tối đa **5 devices nightly**, có thể dùng **6 devices khi release**.
- Release bắt buộc có low-RAM Android, OEM Android, Android tablet, iPhone iOS cũ/mới và iPad; app này **có hỗ trợ iPad**.
- Một suite 20 phút trên mỗi trong 6 devices, có **3 parallel device slots**.
- Suite khác gồm 100 cases trung bình 25 giây, có 4 shards.
- Ví dụ 240 executions: 228 clean PASS, 5 product failures, 3 flaky, 2 infra và 2 inconclusive.
- Theo thông báo Google 2026, Firebase Test Lab ngừng **30/09/2027**, Device Run đang preview.
- Chỉ dùng synthetic test data, không gửi ảnh/tài khoản khách hàng thật lên farm.

**Đề xuất cần phản biện:**

~~~text
Chọn năm flagship mới nhất, chạy 100 UI tests trên tất cả trong mỗi PR.
Dùng Thread.sleep(10000) sau mỗi upload.
Khi cloud trả session ID thì đánh PASS.
Fail thì rerun cho tới khi xanh, chỉ giữ kết quả cuối.
95% pass rate có nghĩa sẵn sàng phát hành.
Copy ảnh khách hàng và access token vào farm để test thực tế.
Firebase Test Lab ngừng thì chỉ cần đổi tên câu lệnh.
iPhone Simulator đủ để chứng minh camera/BLE hardware.
~~~

### 37.2. Nhiệm vụ

1. Liệt kê ít nhất **12 sai lầm** trong đề xuất trên.
2. Xây bảng candidates, feature coverage và trọng số từ mục 6.
3. Chọn tối đa năm devices cho nightly; tính marginal coverage.
4. Chứng minh score 100 vẫn có thể thiếu hard constraint iPhone iOS mới.
5. Chọn sáu devices cho release có đủ hard constraints.
6. Đề ra tiêu chí thay device tương đương khi catalog model rút khỏi farm.
7. Chia tests thành unit, emulator/simulator, cloud physical và internal lab.
8. Chọn năm trường hợp không nên coi cloud physical là bằng chứng đầy đủ.
9. Mô tả Android APK/test APK build và provenance.
10. Mô tả iOS XCTest package/signing và Device Run test discovery.
11. Vẽ provider-neutral pipeline và chuẩn hóa run schema.
12. Tính tổng device-minutes và lower-bound thời gian 6 jobs/3 slots.
13. Tính thời gian cận dưới của 100 cases/4 shards.
14. Tính budget có 15% overhead/retry.
15. Tính clean pass rate và phân tích các failures/missing evidence.
16. Lập checklist pre-run, during-run, post-run.
17. Đặt release gates cho data loss, false SYNCED và cross-account leak.
18. Thiết kế Android process-death test với PID proof.
19. Thiết kế iOS background upload test, phân biệt system termination/user force quit.
20. Thiết kế fake delayed callback sau A logout/B login.
21. Xây infra retry policy khác product retry policy.
22. Lập kế hoạch chuyển Firebase Test Lab → Developer Device Platform.
23. Chọn ít nhất **40 cases FRM001–FRM100** từ đủ platform/risk groups.
24. Soạn artifact retention/privacy policy cho farm công cộng.
25. Nêu release decision nếu thiếu một required iPhone/Android model.

### 37.3. Mẫu bài nộp

~~~text
A. Requirements and risk
  supported OS/API, OEM, form factor, hardware
  critical invariants R-104/P-104/A-X/B-Y

B. Device selection
  feature weights, marginal scores, hard constraints
  nightly matrix and release certification matrix

C. CI architecture
  Android app/test APKs, iOS XCTest packages
  provider-neutral manifest, IAM, staging fixtures

D. Capacity and costs
  device-minutes, slots, shards, queue, overhead

E. Verification evidence
  FRMxxx, actual model/OS/build, pass/fail/flaky
  JUnit/XCTest, video/logs redacted, backend oracle

F. Decision
  PASS / BLOCK / REVIEW / INSUFFICIENT_EVIDENCE

G. Provider migration
  legacy Test Lab inventory, dual-run, parity, cutover
~~~

### 37.4. Gợi ý tự đối chiếu sau khi đã làm

<details>
<summary>Hướng tính và đáp án tham khảo</summary>

**Chọn devices:** Với bảng minh họa, tập nightly `{A1,A2,A3,I1,I3}` đạt **100/100 điểm feature coverage** nhưng không có iPhone iOS mới I2. Release có hard constraint iPhone mới và iPad nên cần I2 bổ sung hoặc thay đổi kế hoạch. Dùng 6 devices A1/A2/A3/I1/I2/I3 để thỏa toàn bộ các hard constraints giả định.

**Capacity:** 6 × 20 = **120 device-minutes**. Ba slots → **40 phút cận dưới**, chưa queue/setup/retry. 100 × 25 = 2.500 giây; bốn shards → **625 giây (~10,4 phút)** trước overhead. 120 × 1,15 = **138 device-minutes** dự kiến, không phải báo giá.

**Đánh giá:** 228/240 = **95% clean pass**. Vẫn có 5 product failures, 3 flaky, 2 infra và 2 inconclusive: không đủ để gọi release PASS. Chỉ một lỗi cross-account cũng đủ chặn phát hành.

**Hạ tầng:** Emulator/simulator không thay sensor/hardware fidelity; cloud physical vẫn có giới hạn radio, peripherals, camera lighting, data region. Phần nào chưa test phải ghi rõ.

**Migration:** Google đã công bố shutdown Firebase Test Lab vào 30/09/2027; Device Run preview. Cần kiểm capability gaps, Android instrumentation, iOS signed XCTest ZIP, JUnit/report parity, IAM/billing và dual-run.

**Business:** P-104 retry giữ identity; status SYNCED chỉ khi canonical ACK; B/Y không thấy dữ liệu A/X sau callback cũ.

</details>

## 38. Checklist trước khi chạy trên device farm và phát hành

### 38.1. Ma trận thiết bị và lựa chọn

- [ ] Phạm vi Android minSdk/current API và iOS deployment target được nêu rõ.
- [ ] Có older-supported Android và current-supported Android.
- [ ] Có older-supported iPhone và current-supported iPhone.
- [ ] Có iPad/tablet/foldable khi app hỗ trợ.
- [ ] Có low-RAM và OEM priority từ usage/crash/support evidence.
- [ ] Có các devices cần thiết cho camera/cảm biến/ABI.
- [ ] Không gán device ảo là physical device.
- [ ] Actual model/OS/ABI được ghi sau allocation.
- [ ] Hard constraints được kiểm độc lập với weighted coverage score.
- [ ] Device catalog availability được kiểm lại trước khi submit.
- [ ] Có fallback tương đương hoặc INSUFFICIENT_EVIDENCE khi model thiếu.
- [ ] Không mặc định một provider hỗ trợ mọi peripherals/cellular/biometric.

### 38.2. App/test artifacts và runner

- [ ] Android app APK và instrumentation APK từ cùng source/variant.
- [ ] applicationId/test target/runner/ABI hợp lệ.
- [ ] Gradle managed devices có AGP/API/system images phù hợp.
- [ ] ATD không dùng để thay hardware rendering visual tests không được hỗ trợ.
- [ ] iOS build đúng physical/simulator destination.
- [ ] iOS code signing, entitlements, provisioning và test runner đúng.
- [ ] iOS Device Run ZIP có Debug-iphoneos và .xctestrun ở root.
- [ ] Device Run iOS không silently skip XCTest/Swift Testing cases.
- [ ] App/test hash, Git commit, plugin/CLI versions đã ghi.
- [ ] Không nhúng production credentials vào test APK/IPA.

### 38.3. Bảo mật và dữ liệu

- [ ] Mỗi run/shard/device có namespace và synthetic accounts riêng.
- [ ] Account A/X, B/Y không bị trộn dữ liệu.
- [ ] Fixture backend staging tách khỏi production.
- [ ] App trả 403 cho cross-tenant resource đúng policy.
- [ ] Local Saved và Server Confirmed không bị đánh đồng.
- [ ] Operation P-104 giữ stable ID khi retry.
- [ ] Test migration không clear app data trước khi đo upgrade.
- [ ] Permission state/fresh install được cấu hình đúng testcase.
- [ ] Tunnels, IAM, billing và device access dùng least privilege.
- [ ] Provider region/retention/data protection policy được review.
- [ ] Theo [AWS Data Protection](https://docs.aws.amazon.com/devicefarm/latest/developerguide/data-protection.html), dữ liệu physical mobile testing tại AWS Device Farm không được mã hóa khi lưu; không nhập credentials/PII nhạy cảm vào các phiên đó.
- [ ] Screenshots, logcat, xctest traces và video được redact.
- [ ] Object storage buckets và artifact URLs không public/vĩnh viễn.
- [ ] Artifacts hết hạn được dọn theo retention.
- [ ] Không chạy destructive shell/reset trên device production của người dùng.

### 38.4. Chạy, kết quả, triage

- [ ] Test cases có tags, criticality, owner và fixture preconditions.
- [ ] Test không phụ thuộc thứ tự chạy trên một shard.
- [ ] Device slots/shards và device-minutes được dự toán.
- [ ] Submit async chỉ hoàn thành khi có terminal job results.
- [ ] Test IDs, actual device IDs, OS builds, logs được gắn cùng nhau.
- [ ] Espresso/Compose/XCUITest dùng synchronized waits, không sleep tùy tiện.
- [ ] Process death khác Activity recreation và Android force-stop.
- [ ] iOS user force quit khác system termination.
- [ ] BG work không bị ép kỳ hạn OS không bảo đảm.
- [ ] Per-case failures được đọc, không chỉ session summary.
- [ ] Primary attempts và reruns đều được lưu.
- [ ] Flaky phải có reason/owner/deadline, không skip vĩnh viễn.
- [ ] Infra failures và inconclusive không tính PASS.
- [ ] Nếu required device/class chưa chạy, gate INSUFFICIENT_EVIDENCE.
- [ ] Test reports không chứa tokens/ảnh dữ liệu thật.
- [ ] Có reproducible bug ticket và artifacts khi fail.

### 38.5. Release/migration

- [ ] Security/cross-account/data loss/false Synced/invalid entitlement là BLOCK.
- [ ] Không dựa vào pass rate tổng một mình.
- [ ] Có coverage evidence cho mỗi required feature/device.
- [ ] Noncritical deviations có owner và review deadline.
- [ ] Cost quota alerts được bật phù hợp.
- [ ] Legacy Firebase Test Lab runs có inventory/migration owner.
- [ ] Đã lưu kế hoạch xử lý deadline 30/09/2027 theo thông báo Google 2026.
- [ ] Device Run preview/CLI/package changes được theo dõi.
- [ ] Android/iOS dual-run có coverage và results parity trước cutover.
- [ ] Robo/game loop gaps có replacement tests/capability plan.
- [ ] Không coi **đã viết bài** đồng nghĩa **đã chạy UI tests**.
- [ ] QA học thuật STEP 6 được thực hiện ở bước riêng sau.

## 39. Tài liệu tham khảo chính thức

Các model, OS images, CLI flags, chi phí và trạng thái preview có thể thay đổi. Đối chiếu ngày tài liệu và phiên bản công cụ trước triển khai. Ví dụ nội dung FieldReports không phải dự án thực và các command snippets không được chạy trong bước tạo bài.

### 39.1. Android

1. [Android — Gradle Managed Devices](https://developer.android.com/studio/test/managed-devices).
2. [Android — Testing overview](https://developer.android.com/training/testing).
3. [Android — Testing fundamentals](https://developer.android.com/training/testing/fundamentals).
4. [Android — Instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
5. [Android — Espresso](https://developer.android.com/training/testing/espresso).
6. [Android — Compose UI Test](https://developer.android.com/develop/ui/compose/testing).
7. [Android — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator).
8. [Android — Espresso IdlingResource](https://developer.android.com/training/testing/espresso/idling-resource).
9. [Android — Espresso Intents](https://developer.android.com/training/testing/espresso/intents).
10. [Android — RecyclerView testing](https://developer.android.com/training/testing/espresso/lists).
11. [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
12. [Android — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
13. [Android — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
14. [Android — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
15. [Android — Runtime permissions](https://developer.android.com/training/permissions/requesting).
16. [Android — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
17. [Android — Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing).
18. [Android — Large screen quality guidelines](https://developer.android.com/docs/quality-guidelines/large-screen-app-quality).
19. [Android — Benchmarking](https://developer.android.com/studio/profile/benchmark).
20. [AndroidX Test releases](https://developer.android.com/jetpack/androidx/releases/test).

### 39.2. Google Device Run và Firebase Test Lab

21. [Google Cloud — Device Run Overview](https://docs.cloud.google.com/developer-device-platform/device-run).
22. [Google Cloud — Device Platform Quickstart](https://docs.cloud.google.com/developer-device-platform/quickstart).
23. [Google Cloud — Device Run Android instrumentation](https://docs.cloud.google.com/developer-device-platform/device-run/android-instrument).
24. [Google Cloud — Device Run iOS XCTest](https://docs.cloud.google.com/developer-device-platform/device-run/ios).
25. [Google Cloud — Find Device Run logs](https://docs.cloud.google.com/developer-device-platform/device-run/find-logs).
26. [Google Cloud — Device Run migration](https://docs.cloud.google.com/developer-device-platform/device-run/migrate).
27. [Google Cloud — Device Platform troubleshooting](https://docs.cloud.google.com/developer-device-platform/troubleshooting).
28. [Google Cloud CLI — gcloud beta device-run](https://docs.cloud.google.com/sdk/gcloud/reference/beta/device-run).
29. [Firebase — Test Lab migration announcement](https://firebase.google.com/docs/test-lab/migrate).
30. [Firebase — Test Lab deprecation FAQ](https://firebase.google.com/docs/test-lab/migrate-faq).
31. [Firebase — Test Lab overview](https://firebase.google.com/docs/test-lab).
32. [Firebase — Android Test Lab get started](https://firebase.google.com/docs/test-lab/android/get-started).
33. [Firebase — iOS Test Lab get started](https://firebase.google.com/docs/test-lab/ios/get-started).
34. [Firebase — Run XCTest in Test Lab](https://firebase.google.com/docs/test-lab/ios/run-xctest).
35. [Firebase — Android Device Streaming](https://firebase.google.com/docs/test-lab/android/android-device-streaming).

### 39.3. AWS/BrowserStack

36. [AWS Device Farm — Getting started](https://docs.aws.amazon.com/devicefarm/latest/developerguide/getting-started.html).
37. [AWS Device Farm — Test frameworks](https://docs.aws.amazon.com/devicefarm/latest/developerguide/test-types.html).
38. [AWS Device Farm — Devices and slots](https://docs.aws.amazon.com/devicefarm/latest/developerguide/devices.html).
39. [AWS Device Farm — Android instrumentation](https://docs.aws.amazon.com/devicefarm/latest/developerguide/test-types-android-instrumentation.html).
40. [AWS Device Farm — iOS tests](https://docs.aws.amazon.com/devicefarm/latest/developerguide/test-types-ios-tests.html).
41. [AWS Device Farm — Data protection](https://docs.aws.amazon.com/devicefarm/latest/developerguide/data-protection.html).
42. [AWS Device Farm — Custom environments](https://docs.aws.amazon.com/devicefarm/latest/developerguide/custom-test-environments.html).
43. [AWS Device Farm — FAQs](https://aws.amazon.com/device-farm/faqs/).
44. [BrowserStack — App Automate Espresso](https://www.browserstack.com/docs/app-automate/espresso/overview).
45. [BrowserStack — App Automate XCUITest](https://www.browserstack.com/docs/app-automate/xcuitest/overview).

### 39.4. Apple/Xcode

46. [Apple — Run apps on simulator/physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices).
47. [Apple — Run and interpret tests](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results).
48. [Apple — Device Hub](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub).
49. [Apple — XCTest](https://developer.apple.com/documentation/xctest).
50. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
51. [Apple — Background URLSession configuration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
52. [Apple — Sandbox IAP testing](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox).

### 39.5. Security và networking

53. [OWASP MASVS — Platform](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
54. [OWASP MASVS — Network](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
55. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
56. [OWASP MASTG](https://mas.owasp.org/MASTG/).
57. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
58. [JUnit 4](https://junit.org/junit4/).

## 40. Mười hai bất biến và kết luận

**I01 — Selection based on risk:** Bộ thiết bị phải được chọn theo OS/OEM/hardware/usage/rủi ro, không chọn ngẫu nhiên flagship.

**I02 — Physical vs virtual:** Emulator, simulator, physical cloud và internal/field device có mức chứng minh khác nhau.

**I03 — Coverage with constraints:** Weighted feature coverage không thay hard requirements như iPhone mới/iPad/low RAM.

**I04 — Build reproducibility:** App/test hashes, actual device model/OS/build và CI runner version phải được ghi cùng result.

**I05 — Submit is not PASS:** Session ID, upload thành công và queue accepted chưa phải test terminal PASS.

**I06 — Isolated fixtures:** Jobs/shards không ghi đè dữ liệu nhau, trừ cross-device collaboration test được orchestrate có chủ đích.

**I07 — Stable business state:** LOCAL_SAVED khác SERVER_CONFIRMED; P-104 retry idempotent và không tạo report trùng.

**I08 — Owner isolation:** A/X logout thì B/Y không được nhìn thấy dữ liệu A dù callback cũ trả về.

**I09 — Privacy by default:** Artifacts cloud, screenshots, device storage và remote tunnels không được chứa production secrets/PII.

**I10 — Honest outcomes:** PRODUCT, TEST, INFRA, ENV, FLAKY và INCONCLUSIVE là khác nhau; retry PASS không xóa lần FAIL.

**I11 — Cost and capacity:** Device slots, device-minutes, queue delays, shards và overhead phải được tính trước khi chạy diện rộng.

**I12 — Migration before shutdown:** Theo thông báo năm 2026, Firebase Test Lab sẽ ngừng 30/09/2027; Device Run đang preview và cần migration/dual-run evidence.

**Kết luận:** Chạy UI tests trên device farm **không** chỉ là đưa APK/IPA lên cloud rồi xem dấu xanh. Cần chọn đúng thiết bị, xây fixtures cô lập, xác minh job thực sự chạy đúng model/OS, hiểu giới hạn của hardware trong datacenter, thu artifacts đủ để tái hiện lỗi và áp release gates theo tính nghiêm trọng. Với FieldReports, mọi cấu hình cần bảo vệ dữ liệu R-104 sau gián đoạn, không tạo trùng operation P-104, không báo Synced khi backend chưa xác nhận và không để B/Y nhìn thấy dữ liệu A/X. Khi đạt những điều này bằng **bằng chứng trên bộ thiết bị đại diện**, kết quả kiểm thử mới có ý nghĩa để quyết định phát hành.
