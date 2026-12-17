# Kiểm tra khả năng truy cập API mới hoặc tính năng đặc thù thiết bị

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng giả định **Kho Di Động** có bản Android (Kotlin/Jetpack Compose) và iOS (Swift/SwiftUI), dùng một framework đa nền tảng để chia sẻ luồng nghiệp vụ và một phần giao diện. Nhân viên tạo phiếu xuất kho, quét mã, chụp chứng từ, kết nối máy quét/nhãn Bluetooth Low Energy (BLE), xác định vị trí giao hàng, lưu ngoại tuyến và đồng bộ trong điều kiện mạng chập chờn. Một khách hàng yêu cầu tích hợp **máy quét BLE mới**, một khách hàng khác muốn dùng **API định vị nền vừa được hệ điều hành bổ sung**, và nhóm sản phẩm muốn biết có thể đưa các tính năng đó vào app đa nền tảng hiện tại hay phải bổ sung mã native.

Một thư viện trên pub.dev/NPM/Kotlin Multiplatform có thể quảng cáo “hỗ trợ Bluetooth”, nhưng phiên bản hiện tại có thể chỉ hỗ trợ Android, chưa hỗ trợ iOS background restoration, chưa cập nhật API permission mới, hoặc chưa tương thích New Architecture/SDK toolchain của dự án. Ngược lại, việc Android/iOS có API không bảo đảm mọi điện thoại đều có phần cứng, người dùng đã cấp quyền, app có entitlement/background mode, hoặc hệ điều hành cho phép API chạy ở thời điểm cần thiết. **Biên dịch thành công chỉ chứng minh một phần của khả năng tích hợp.**

Bài **“Kiểm tra khả năng truy cập API mới hoặc tính năng đặc thù thiết bị”** thuộc chương **Giải pháp đa nền tảng**, trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá lựa chọn đa nền tảng. Bài hướng dẫn quy trình đánh giá **API availability, hardware capability, permissions, entitlements, lifecycle, plugin/native bridge, fallback, test và release**; có ví dụ Flutter, React Native, Kotlin Multiplatform và BLE. Không có ghi chú đặc biệt bổ sung. Tên sản phẩm, thiết bị, dữ liệu, con số và tình huống đều là **giả định giáo dục**, không phải dự án hoặc sự cố thật.

### Kết quả học tập

Sau bài, học viên có thể:

1. Phân biệt **API tồn tại**, **API được phép dùng**, **phần cứng hỗ trợ**, **hệ điều hành cho phép ở trạng thái hiện tại** và **framework đa nền tảng có bridge hoạt động**.
2. Kiểm tra Android `minSdkVersion`, `targetSdkVersion`, API-level guards, `PackageManager.hasSystemFeature`, manifest `uses-feature` và runtime permissions.
3. Kiểm tra iOS deployment target, Swift `#available`, framework/API availability, `Info.plist` usage descriptions, entitlements, capabilities và authorization status.
4. Đánh giá plugin theo **đúng version, platform, architecture, device, lifecycle, background, permission, privacy, maintenance và license**, không chỉ lượt tải/sao.
5. Chọn giữa plugin có sẵn, platform channel/native module, `expect/actual` hoặc implementation native riêng.
6. Xây dựng **capability contract** có trạng thái supported, unavailable, not authorized, temporarily unavailable, configuration missing và lỗi thực thi.
7. Thiết kế adapter cho API mới mà không buộc toàn bộ domain/UI phụ thuộc Android/iOS framework.
8. Xử lý callback/async stream, cancellation, threading, app background/termination, retry và idempotency.
9. Tạo fallback an toàn khi thiết bị thiếu sensor, người dùng từ chối quyền hoặc API không có trên OS cũ.
10. Viết proof-of-concept (PoC), test matrix, release gate, 100 mã kiểm thử `CAP-001`–`CAP-100`, sáu bài thực hành có lời giải, runbook và checklist.

**Nguyên tắc chính:** **Đánh giá một tính năng theo toàn bộ chuỗi từ yêu cầu nghiệp vụ đến khả năng chạy trên thiết bị thật.** Một API có trong SDK nhưng không có trên OS/device/permission state của người dùng không phải là một capability khả dụng; một plugin có API Dart/JavaScript/Kotlin nhưng thiếu native implementation cho một target cũng không phải hỗ trợ đa nền tảng hoàn chỉnh.

**Tài liệu kỹ thuật đã đối chiếu ngày 15/12/2026:** [Android API/feature/permission documentation](https://developer.android.com/guide/topics/manifest/uses-feature-element), [Flutter native interop](https://docs.flutter.dev/interop), [React Native Native Platform](https://reactnative.dev/docs/native-platform), [Kotlin Multiplatform platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html), [Apple Swift availability](https://docs.swift.org/swift-book/ReferenceManual/Statements.html) và [Apple Core Bluetooth](https://developer.apple.com/documentation/corebluetooth). Version của SDK, plugin, framework và store policy thay đổi; kiểm docs tương ứng trước khi triển khai.

## 1. Phân biệt các lớp khả năng trước khi chọn framework

### 1.1. Một API mới không đồng nghĩa một tính năng đã dùng được

Ví dụ muốn kết nối máy quét BLE từ ứng dụng đa nền tảng:

| Lớp kiểm tra | Câu hỏi | Ví dụ trạng thái không đạt |
|---|---|---|
| **API availability** | API có trong SDK/runtime đang chạy không? | Android OS thấp hơn API introduction |
| **Device capability** | Thiết bị có Bluetooth LE/cảm biến cần thiết không? | Tablet không có BLE radio |
| **Authorization/permission** | User đã cho phép quyền cần thiết chưa? | User denied Nearby Devices |
| **Configuration/entitlement** | Manifest, Info.plist, entitlement, background mode đúng chưa? | Thiếu usage description/capability |
| **Runtime state** | Radio đang bật? Peripheral ở gần? Service đang sẵn sàng? | Bluetooth powered off |
| **Lifecycle/background** | App có được phép nhận callback khi background/terminated không? | OS suspend app |
| **Framework/bridge** | Plugin/native module có implementation cho platform/architecture/version này không? | Plugin chỉ có Android code |
| **Product policy** | Store/policy/security có cho phép cách sử dụng không? | Yêu cầu quyền vượt mục đích |
| **Operational reliability** | Kết nối, retry, timeout, battery và recovery có hoạt động không? | Disconnect làm treo luồng phiếu |

Các lớp này **độc lập nhưng liên quan**. Có API và có phần cứng chưa đủ nếu permission bị từ chối; permission đã grant cũng không chứng minh peripheral đang hiện diện; một callback nhận được ở foreground không bảo đảm app được chạy liên tục trong background.

### 1.2. Tách compile-time, runtime và policy availability

**Compile-time availability**: code có thể tham chiếu symbol khi build với SDK/toolchain đã chọn hay không? Ví dụ Swift compiler kiểm `@available`, Kotlin compiler không tự đảm bảo mọi Android API tồn tại trên minSdk.

**Runtime availability**: thiết bị/OS đang chạy có hỗ trợ symbol và capability hay không? Phải có guard và fallback.

**Authorization/configuration availability**: permission, entitlement, Info.plist purpose string, manifest, background mode, provisioning profile hoặc device policy có cho phép hay không?

**Operational availability**: tính năng đang ở state có thể thực hiện không — Bluetooth bật, sensor calibrated, peripheral ngoài phạm vi, camera không bị app khác chiếm, service kết nối được, network hoặc system task slot sẵn sàng?

**Distribution availability**: cấu hình khai báo có khiến Google Play lọc thiết bị hoặc iOS binary yêu cầu deployment target quá cao? Feature `required`/`minSdk` có thể loại một tập người dùng ngay từ lúc cài.

### 1.3. Capability là trạng thái, không chỉ boolean

Một API như `isBluetoothSupported: Boolean` không đủ cho UX. UI cần biết **vì sao** không thể tiếp tục và có thể hướng người dùng làm gì.

| Trạng thái chuẩn hóa | Ý nghĩa | UI/luồng tiếp theo |
|---|---|---|
| `SUPPORTED_READY` | API, phần cứng, quyền và runtime state đều sẵn sàng | Cho phép bắt đầu thao tác |
| `UNSUPPORTED_OS` | OS version thấp hoặc API không tồn tại | Hiện phương án thay thế/nâng OS |
| `HARDWARE_UNAVAILABLE` | Không có sensor/radio hoặc device feature | Fallback thủ công/thiết bị ngoài |
| `NOT_AUTHORIZED` | Permission denied/restricted/not determined | Giải thích và xin quyền đúng thời điểm |
| `SYSTEM_DISABLED` | Bluetooth/location/camera service đang tắt | Hướng dẫn user bật nếu cần |
| `TEMPORARILY_UNAVAILABLE` | Device bận, peripheral ngoài phạm vi, service chưa sẵn sàng | Retry có giới hạn hoặc chọn khác |
| `CONFIGURATION_MISSING` | Thiếu manifest/plist/entitlement/background mode | Chặn build/release, không yêu cầu user sửa |
| `BRIDGE_UNAVAILABLE` | Native module/plugin chưa có cho platform/version | Native implementation hoặc feature OFF |
| `RESTRICTED_BY_POLICY` | MDM, parental control, enterprise/system policy | Giải thích giới hạn và fallback |
| `FAILED` | Runtime error không phân loại được | Log an toàn, retry hoặc support |

Không gộp `NOT_AUTHORIZED`, `HARDWARE_UNAVAILABLE` và `UNSUPPORTED_OS` thành một thông báo “Thiết bị không hỗ trợ”. Mỗi trạng thái có cách xử lý và mức trách nhiệm khác nhau.

### 1.4. Capability contract dùng chung cho domain

Một kiểu dữ liệu trung lập:

```kotlin
enum class CapabilityStatus {
    SUPPORTED_READY,
    UNSUPPORTED_OS,
    HARDWARE_UNAVAILABLE,
    NOT_AUTHORIZED,
    SYSTEM_DISABLED,
    TEMPORARILY_UNAVAILABLE,
    CONFIGURATION_MISSING,
    BRIDGE_UNAVAILABLE,
    RESTRICTED_BY_POLICY,
    FAILED
}

data class CapabilityResult(
    val status: CapabilityStatus,
    val platform: String,
    val reasonCode: String?,
    val retryable: Boolean,
    val userActionRequired: Boolean
)

interface BleScannerCapability {
    suspend fun inspect(): CapabilityResult
    fun scan(): Flow<BleScanEvent>
    suspend fun stop()
}
```

Đây là **contract minh họa**, không phải API Android/iOS có sẵn. `inspect()` chỉ là snapshot; trạng thái có thể đổi sau đó (permission revoke, Bluetooth off, app resume). `scan()` phải báo state/events và có cancellation; đừng giả định một lần kiểm tra ban đầu bảo đảm scan sẽ thành công.

### 1.5. Quy trình quyết định tổng thể

```mermaid
flowchart TD
    R["Yêu cầu nghiệp vụ cụ thể"] --> S["Xác định thiết bị, OS, privacy, background"]
    S --> A["Kiểm API availability + hardware + permission + config"]
    A --> B{"Đủ điều kiện trên Android và iOS?"}
    B -->|"Có"| P["Tìm API/framework/plugin đã hỗ trợ"]
    B -->|"Không"| F["Xác định fallback và giới hạn sản phẩm"]
    P --> Q{"Plugin đúng versions/platform/architecture?"}
    Q -->|"Có"| V["Prototype trên device thật + review dependency"]
    Q -->|"Không"| N["Thiết kế native bridge/adapter"]
    N --> V
    V --> T{"Lifecycle, background, privacy, test đạt?"}
    T -->|"Có"| G["Release gate + monitoring + rollback"]
    T -->|"Không"| F
    F --> U{"Fallback đáp ứng nghiệp vụ?"}
    U -->|"Có"| G
    U -->|"Không"| X["Hoãn/giới hạn tính năng hoặc chọn native"]
```

**Bắt đầu từ hành vi cần người dùng hoàn thành**, ví dụ “quét máy quét BLE và lưu mã phiếu”, thay vì bắt đầu từ câu “chúng ta cần plugin BLE”. Nhờ vậy, nếu BLE không có hoặc quyền bị từ chối, đội vẫn biết có thể cho nhập mã thủ công, dùng camera QR, hoặc yêu cầu thiết bị ngoài hay không.

## 2. Thu thập yêu cầu kỹ thuật và phạm vi tương thích

### 2.1. Viết capability brief trước khi tìm thư viện

Mỗi tính năng mới cần một brief ngắn:

| Trường | Cần xác định |
|---|---|
| Business outcome | Người dùng phải hoàn thành hành động nào? |
| Platform targets | Android phone/tablet, iPhone/iPad, phiên bản OS tối thiểu |
| Device models | Sensor/radio/secure hardware cụ thể cần gì? |
| Native APIs | Android API/framework, iOS framework, vendor SDK |
| Availability | API introduced version, deprecated/replacement, target requirements |
| Authorization | Runtime permission, privacy description, entitlement |
| Lifecycle | Foreground only, background event, extension, process restoration |
| Data | Payload, privacy class, storage, retention, network/offline |
| Performance | Latency, throughput, memory, CPU, battery, thermal |
| Failure behavior | Unsupported, denied, disconnected, timeout, OS killed |
| Framework bridge | Existing plugin or custom native module/interop |
| Support contract | Vendor/device/OS versions and response SLA |
| Fallback | Manual entry, camera scan, cached data, web flow or disabled feature |
| Release criteria | Device matrix, test evidence, store review, monitoring and rollback |

Không bắt đầu PoC khi chưa xác định **device/OS floor, quyền và fallback**. Thiếu một trong các yếu tố đó thường làm PoC “chạy được trên máy developer” nhưng không thể phát hành.

### 2.2. Xây platform/device matrix

Ví dụ giả định cho tính năng BLE scanner:

| Trục | Android | iOS | Cần kiểm |
|---|---|---|---|
| OS floor | `minSdkVersion` của app | iOS deployment target | API mới có nằm trên floor không? |
| API | Android Bluetooth stack | Core Bluetooth | API tương đương về kết quả hay chỉ tương tự tên? |
| Hardware | BLE radio và profile | Bluetooth LE và peripheral compatibility | Máy có radio và hỗ trợ phiên bản/protocol? |
| Permission | `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT` theo use case/target SDK | Bluetooth authorization/usage description | Quyền theo OS version và hành động? |
| Runtime state | Adapter enabled, scan permission, service | Central manager powered on, authorization | Có thể scan ngay? |
| Background | Android foreground service/background policy theo tác vụ | iOS background execution/Core Bluetooth state restoration theo nhu cầu | OS có thể suspend/terminate? |
| Native integration | Kotlin/Java SDK, AAR | Swift/Objective-C framework | Plugin bridge có đủ hai bên? |
| Hardware test | Nhiều hãng/chipsets Android | Các iPhone/iPad được hỗ trợ | Simulator không thay được radio thật |
| Fallback | Nhập mã/QR | Nhập mã/QR | Cùng business outcome? |

Một hàng trong matrix nên có **version/build, model, state, expected, actual, evidence và owner**. “Android: supported, iOS: supported” là quá thô nếu không biết API/permission/background path cụ thể.

### 2.3. Phân biệt `minSdk`, `targetSdk` và API mới

Trên Android:

- `minSdkVersion`: API level tối thiểu để app được cài/chạy theo manifest.
- `targetSdkVersion`: API level mà app khai đã target/test; ảnh hưởng compatibility behaviors và yêu cầu platform/store.
- `compileSdk`: SDK headers/symbols dùng để biên dịch; **không có nghĩa runtime trên mọi máy có API đó**.

Ví dụ build với compile SDK mới nhưng minSdk thấp: code gọi API mới cần runtime guard hoặc abstraction/fallback. Nếu không, app có thể crash trên thiết bị cũ dù build thành công. Không nâng `minSdk` chỉ để dùng một API nếu fallback hoặc optional feature vẫn đáp ứng nhu cầu.

Nguồn [Android <uses-sdk>](https://developer.android.com/guide/topics/manifest/uses-sdk-element).

### 2.4. iOS deployment target và API availability

Trên iOS:

- **Deployment target** đặt phiên bản OS thấp nhất binary hỗ trợ.
- SDK/Xcode hiện tại có thể khai báo symbol mới, nhưng app chạy trên OS thấp hơn introduction version phải có `#available` guard hoặc implementation thay thế.
- `@available` đánh dấu availability cho declaration; `#available` kiểm tra runtime.
- Một API có thể có nhưng **không được phép dùng** nếu thiếu Info.plist purpose string, capability/entitlement, authorization hoặc thiết bị phù hợp.

Không nâng deployment target toàn app chỉ vì một tính năng phụ có API mới, trừ khi sản phẩm chấp nhận bỏ toàn bộ thiết bị cũ. Nguồn [Swift — Availability Conditions](https://docs.swift.org/swift-book/ReferenceManual/Statements.html) và [Apple protected resources](https://developer.apple.com/documentation/bundleresources/protected-resources).

### 2.5. Ma trận API introduction và support floor

Ví dụ:

```text
Feature: Live device location

Android:
  Compile SDK: current project SDK
  minSdk: project-supported floor
  runtime API:
    new API path if SDK_INT >= introducedApi
    legacy API path otherwise, if product policy supports it

iOS:
  Deployment target: project-supported floor
  runtime API:
    new async API under #available(iOS introducedVersion, *)
    existing Core Location path otherwise, if supported

Cross-platform:
  common contract exposes outcome/stream
  Android and iOS adapters each implement their native path
```

Các placeholder `introducedApi` và `introducedVersion` phải được thay bằng **giá trị đã kiểm chứng từ tài liệu API chính xác**; không sao chép số phiên bản từ blog cũ hoặc đoán theo năm phát hành. Khi API bị deprecated, kiểm replacement và behavior khác biệt chứ không chỉ compile warning.

### 2.6. Phân biệt “có hardware” và “đang sẵn sàng”

Thiết bị có camera không có nghĩa camera có thể mở ngay (permission, privacy state, app khác đang sử dụng, camera service lỗi). Tương tự:

- BLE radio có nhưng Bluetooth đang off.
- GPS có nhưng location services tắt hoặc user chỉ cấp approximate location.
- NFC hardware có nhưng NFC disabled, region/device restrictions hoặc app thiếu entitlements.
- Biometric hardware có nhưng chưa enroll, user lockout hoặc policy cấm.
- Secure enclave/keystore có nhưng key/algorithm/configuration chưa đáp ứng yêu cầu.
- AR camera/depth sensor có nhưng không đủ capability/format cho feature.

**Capability snapshot** phải tách hardware, authorization và operational state. Không cache vĩnh viễn `isAvailable=true` sau khi user đổi Settings hoặc thay thiết bị.

### 2.7. Chọn `required` hay `optional` cho Android device feature

Android manifest `<uses-feature>` thông báo tính năng phần cứng/phần mềm app sử dụng; Google Play có thể lọc thiết bị theo khai báo. Nếu tính năng **thực sự bắt buộc để app hoạt động**, `required="true"` có thể phù hợp. Nếu chỉ một flow tùy chọn và app có fallback, cân nhắc `required="false"` rồi kiểm capability tại runtime.

Ví dụ BLE tùy chọn:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />
</manifest>
```

Khai báo này **không tự bật Bluetooth, không xin quyền và không xác nhận scanner có mặt**. Nó tránh lọc app khỏi thiết bị thiếu BLE khi sản phẩm vẫn cho phép nhập mã thủ công. Nguồn [Android <uses-feature>](https://developer.android.com/guide/topics/manifest/uses-feature-element).

### 2.8. iOS device support và hardware capability

Không có một `uses-feature` tương đương cho toàn bộ iOS hardware. Kiểm API/framework support và các method capability do framework cung cấp; ví dụ:

- Core Bluetooth: central manager state, authorization, feature support nếu API phù hợp.
- Core Location: service availability, authorization/accuracy và location services.
- ARKit: `isSupported`/configuration support cho feature cụ thể.
- Camera/AVFoundation: discovery session/devices, formats và capture capabilities.
- Biometrics/LocalAuthentication: `canEvaluatePolicy` và error reason.

Một capability query cần được gọi **ngay trước thao tác liên quan** nếu state có thể đổi. Đừng dùng model-name allowlist làm nguồn sự thật duy nhất; thiết bị/OS/region/hardware variants có thể khác nhau. Nguồn [Apple Device Sensors](https://developer.apple.com/documentation/technologyoverviews/device-sensors) và [Apple Core Location](https://developer.apple.com/documentation/corelocation).

### 2.9. Phạm vi OS, device, vendor và phụ kiện

Khi yêu cầu có **máy quét/thiết bị ngoài**, matrix phải bao gồm:

- Vendor/model/firmware/protocol version.
- Bluetooth service UUID, GATT characteristics, pairing/security requirements.
- Android manufacturer/OS skin, iOS device family và OS version.
- Phạm vi khoảng cách, môi trường RF và concurrent connections.
- Thời gian reconnect, battery state, sleep/wake, device firmware update.
- Peripheral có nhiều firmware versions hay có cùng service UUID nhưng behavior khác?
- Mẫu test device có đại diện fleet thật không?

**“Bluetooth 5.x” trên datasheet không bảo đảm hai thiết bị tương thích với custom GATT service**; phải test protocol/firmware và security pairing.

## 3. Đánh giá plugin và thư viện đa nền tảng

### 3.1. Kiểm tra đúng package, đúng platform và đúng version

Một plugin có tên `bluetooth`, `camera`, `health` hoặc `nfc` chưa chứng minh nó hỗ trợ use case cần thiết. Kiểm:

- Package có **native implementation cho cả Android và iOS** không? Nếu không, platform nào thiếu?
- API của plugin có expose đầy đủ chức năng cần dùng (scan/connect/stream/background restoration), hay chỉ một happy path?
- Version hiện tại có hỗ trợ framework/runtime/architecture của project không?
- Android source có tương thích Kotlin/Java, Gradle, AGP, compile/target SDK và `minSdk` của app không?
- iOS source có tương thích Swift/Xcode, deployment target, CocoaPods/SPM, architecture simulator/device và signing không?
- Có hỗ trợ **New Architecture** của React Native (TurboModules/Fabric) nếu project đang bật không?
- Plugin có phụ thuộc vendor AAR/XCFramework binary mà source không xem được? Binary có đủ simulator/device slices/architectures không?
- Có issue mở về API/OS versions mục tiêu? Lịch phát hành và thời gian phản hồi maintainer?
- License, privacy disclosures, data collection, transitive SDKs và supply-chain provenance có phù hợp không?
- Có test, example app, CI matrix, migration guide và release notes không?

**Đừng lấy số lượt tải, sao hoặc một demo video làm bằng chứng tương thích.** Một package có nhiều người dùng nhưng không xử lý permission mới hoặc background event có thể không phù hợp với sản phẩm này.

### 3.2. Plugin scorecard

Chấm mỗi tiêu chí **0–3** (0 = thiếu/không đạt; 1 = một phần; 2 = đạt có giới hạn; 3 = có evidence phù hợp). Trường `BLOCKER` không được bù bằng điểm cao của tiêu chí khác.

| Tiêu chí | Trọng số gợi ý | Evidence |
|---|---:|---|
| API coverage cho yêu cầu cụ thể | 3 | Mapping API ↔ native method, limitations |
| Android + iOS support | 3 | Source/release notes/test trên hai target |
| OS/device versions | 3 | minSdk/deployment target/feature support |
| Permission/entitlement handling | 3 | Request flow, revoke, denied/restricted |
| Lifecycle/background/recovery | 3 | Suspend, kill, restore, event replay |
| Architecture/toolchain compatibility | 3 | Gradle/AGP/Kotlin/Xcode/React Native New Architecture |
| Correctness/performance | 2 | Latency, event loss, memory, battery |
| Tests/CI/examples | 2 | Test suite, real-device matrix |
| Maintenance/security/privacy | 3 | Release cadence, advisories, data practices |
| License/vendor support | 2 | License, SLA, contract, support owner |

**Blocker ví dụ:** iOS implementation thiếu; plugin không support OS floor; quyền/entitlement sai; không thể khôi phục background events theo yêu cầu; data loss hoặc crash; không có license phù hợp; privacy review không đạt. Nếu blocker xuất hiện, score tổng không được dùng để chấp thuận.

### 3.3. Kiểm source trước khi phụ thuộc API wrapper

Đọc tối thiểu:

1. Android entry point/Gradle dependency và class native thực hiện API.
2. iOS entry point/Swift/Objective-C implementation, Info.plist requirements.
3. Permission declarations và runtime permission request behavior.
4. Callback/event stream, threading, main-thread constraints và cancellation.
5. Background modes/foreground service/state restoration.
6. Mapping error codes, timeout, reconnection và device disconnect.
7. Test code, fixtures và behavior khi feature không có.
8. Changelog/migration và issue liên quan đúng OS/device/architecture.

Một wrapper có method `startScan()` nhưng không có `stopScan()` đáng tin, không stream authorization changes hoặc không trả reason code sẽ buộc app viết workaround. Workaround đó là **chi phí sở hữu lâu dài**, phải tính vào quyết định.

### 3.4. Phân biệt plugin wrapper với vendor SDK

Plugin có thể chỉ gọi vendor SDK; vendor SDK có thể:

- Chỉ hỗ trợ một số OS/hardware/firmware.
- Có binary closed-source và lịch cập nhật riêng.
- Yêu cầu entitlement, API key, provisioning hoặc license runtime.
- Gửi telemetry/diagnostics ra ngoài thiết bị.
- Có giới hạn concurrent connections hoặc data rate.
- Có điều khoản sử dụng/thương mại riêng.

Kiểm **toàn bộ dependency tree**, không dừng ở README plugin. Nếu SDK không có source, cần vendor documentation, support commitment, security review và PoC trên đúng thiết bị.

### 3.5. Khi nào tự viết native adapter?

Tự viết adapter hợp lý khi:

- API mới chưa có plugin đáng tin cậy.
- Plugin không support đúng OS floor, device hoặc lifecycle.
- Cần vendor SDK/feature đặc thù hoặc API mới ngay khi ra mắt.
- Cần kiểm soát security, permission, background và error mapping.
- Existing native app/module đã có implementation được kiểm chứng.

Nhưng phải tính:

- Hai code paths Kotlin/Swift và test fixtures riêng.
- Native build/CI, toolchain và signing/provisioning.
- Bridge contract, serialization, concurrency/cancellation.
- API version changes và maintenance sau OS upgrade.
- Native reviewers/owners cho mỗi nền tảng.

Nếu tính năng là P0 hoặc cần hành vi hệ điều hành phức tạp (Bluetooth background, HealthKit/Health Connect, AR, camera capture, biometric), **native bridge mỏng có thể đáng tin hơn việc ép toàn bộ behavior vào một API cross-platform giả đồng nhất**.

### 3.6. Chọn một boundary ổn định

Bridge nên mô tả **business capability** thay vì expose toàn bộ native SDK:

```text
App/domain:
  inspectScannerCapability()
  startScan(configuration)
  scanEvents()
  stopScan()

Android adapter:
  PackageManager + BluetoothAdapter + runtime permissions
  Android BLE/GATT implementation

iOS adapter:
  CoreBluetooth authorization + CBCentralManager state
  CoreBluetooth scan/connection implementation

Common output:
  capability status, scan event, device summary, typed error
```

Đừng trả một `BluetoothDevice`/`CBPeripheral` native object xuyên bridge vào domain code. Chuyển sang **data transfer objects** trung lập (device ID/advertised name/service IDs/RSSI/status) và giữ native handles bên trong adapter. Khi một nền tảng có trường không tồn tại ở nền tảng kia, dùng optional/capability extension, không bịa dữ liệu.

## 4. Flutter: plugin, platform channels, Pigeon và native interop

### 4.1. Thứ tự đánh giá

Với Flutter:

1. Kiểm Flutter core package/plugin chính thức hoặc package cộng đồng phù hợp.
2. Kiểm từng platform implementation và minimum SDK.
3. Nếu plugin chưa đủ, viết **platform-specific code** trong app/plugin.
4. Dùng **Pigeon** để sinh typed client/host API cho boundary có nhiều method/model.
5. Dùng FFIgen/JNIgen khi cần direct bindings tới C/Objective-C/JNI APIs và team hiểu memory/threading.
6. Dùng raw platform channels cho low-level message passing hoặc duy trì codebase hiện có.

Flutter docs khuyến nghị Pigeon, FFIgen và JNIgen cho dự án mới. **Pigeon mặc định tạo typed bindings qua platform channels**; riêng tùy chọn để Pigeon sinh direct native interop bindings dùng FFIgen/JNIgen đang ở trạng thái preview trong tài liệu được đối chiếu. Không nhầm Pigeon channel bindings với preview direct-interop path. Nguồn [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels) và [Native interop](https://docs.flutter.dev/interop).

### 4.2. Platform channels: contract và threading

Platform channel truyền message giữa Dart và host platform (Kotlin/Java hoặc Swift/Objective-C). Phù hợp cho:

- Method request/response.
- Event stream cho sensor/scan state.
- Structured data qua codec.
- Một feature nhỏ có native API và không cần trực tiếp quản lý memory phức tạp.

Điểm cần review:

- Channel/method names và payload types phải versioned/typed.
- Handler mặc định chạy trên main/UI thread; có thể dùng task queue/background handler khi native operation phù hợp. **Không chạy scan/parsing nặng trên UI thread**.
- Mọi channel method invocation phải tuân thủ main-thread rule của Flutter; khi trả kết quả cập nhật UI, quay về UI thread và đăng ký plugin/channel đúng isolate lifecycle.
- Async event streams phải có stop/cancel, listener lifecycle và cleanup.
- Serialization có chi phí; không gửi frame/camera data dung lượng lớn qua method channel nếu cần throughput cao.

### 4.3. Pigeon: typed contract từ Dart

Pigeon tạo API typed từ schema Dart và generate bindings cho host platforms. Phù hợp khi nhiều method/DTO/error codes và muốn phát hiện mismatch sớm lúc build:

```dart
import 'package:pigeon/pigeon.dart';

class ScannerRequest {
  String? serviceUuid;
  int? scanWindowMs;
}

class ScannerCapabilityDto {
  String? status;
  String? reasonCode;
  bool? retryable;
}

@HostApi()
abstract class NativeScannerApi {
  ScannerCapabilityDto inspect();
  void startScan(ScannerRequest request);
  void stopScan();
}
```

**Ví dụ schema rút gọn**: syntax/options và generated host implementation cần tuân theo đúng Pigeon version trong dự án. Event streams có thể cần Flutter EventChannel/Pigeon-supported event pattern tùy phiên bản; không giả định `void startScan()` tự trả stream. Cần xác định rõ callback/event channel, error mapping và lifecycle.

### 4.4. Flutter native plugin implementation

Một plugin package có thể triển khai:

```text
my_scanner/
  lib/
    my_scanner.dart              # Public Dart API
    src/
      scanner_platform.dart      # Platform interface
      scanner_method_channel.dart
  android/
    src/main/kotlin/...          # Kotlin implementation
  ios/
    Classes/...                  # Swift/Objective-C implementation
  pigeons/
    scanner_api.dart             # Typed schema, if using Pigeon
  example/
    lib/main.dart                # End-to-end sample app
```

Tổ chức trên là gợi ý; plugin có thể khác theo package template. Tách **public API**, **platform interface** và **host implementation** giúp test fake adapter, thay native path mà không sửa UI. Phải kiểm package thật có hỗ trợ cả hai platform, không chỉ có folder tên `ios/`.

### 4.5. FFIgen/JNIgen: khi cần direct native bindings

Flutter docs mô tả FFIgen tạo binding từ C/Objective-C headers và JNIgen từ Java/Kotlin classes/JAR/AAR/Android packages. Cách này có thể giảm serialization overhead, nhưng:

- Dart code phải quản lý native memory lifetime/ownership đúng.
- Threading và callback từ native cần được thiết kế rõ.
- ABI/architecture/device vs simulator binaries phải phù hợp.
- Swift APIs không expose Objective-C compatibility có thể cần wrapper phù hợp; không giả mọi Swift API gọi trực tiếp qua FFI.
- Native crash/memory corruption khó cô lập hơn lỗi method-channel payload.

**Không chọn FFI chỉ vì “nhanh hơn”** nếu workload là vài lệnh điều khiển/scan events nhỏ. Chỉ benchmark trên thiết bị và đo bottleneck thật.

### 4.6. Flutter API fallback

Nếu plugin không hỗ trợ API mới trên một platform:

- Tạo interface chung trả `CapabilityResult`.
- Android/iOS host implementations trả status cụ thể.
- Nếu có legacy native path tương đương, dùng adapter legacy có test.
- Nếu không có, hiện fallback nghiệp vụ.
- UI không được tự suy `Platform.isAndroid` là tính năng sẵn sàng; platform chỉ là một input.
- Test app khi plugin bị gỡ/bridge không được register để tránh crash lúc startup.

## 5. React Native: Turbo Native Modules, Fabric Native Components và platform files

### 5.1. Chọn Native Module hay Native Component?

React Native phân biệt:

| Nhu cầu | Cơ chế thường phù hợp |
|---|---|
| Không có UI: BLE scan, sensor readings, secure storage, OS service | Native Module/Turbo Native Module |
| Native view/widget/controller cần render trong React tree | Native Component/Fabric |
| Khác biệt nhỏ về style/behavior theo platform | `Platform` module |
| Logic lớn có native implementation khác nhau | `.android.*` và `.ios.*` files |
| Native C++ library dùng chung | Cross-platform C++ integration nếu hợp kiến trúc |

Native Modules cung cấp native functions/events cho JS; Native Components expose platform views/controllers dưới React Components. Nguồn [React Native — Native Platform](https://reactnative.dev/docs/native-platform).

### 5.2. Turbo Native Module: typed spec → Codegen → native implementation

Với New Architecture, luồng thường là:

1. Định nghĩa typed specification bằng TypeScript hoặc Flow.
2. Cấu hình Codegen để sinh native interfaces.
3. Gọi module từ JavaScript/TypeScript.
4. Viết implementation Android và iOS tương ứng, kết nối vào React Native runtime.

```typescript
import type {TurboModule} from 'react-native';
import {TurboModuleRegistry} from 'react-native';

export interface Spec extends TurboModule {
  inspectCapability(): Promise<{
    status: string;
    reasonCode: string | null;
    retryable: boolean;
  }>;
  startScan(serviceUuid: string): void;
  stopScan(): void;
}

export default TurboModuleRegistry.getEnforcing<Spec>(
  'NativeScanner',
);
```

Đây là **specification minh họa**. Cần tạo spec theo naming/type rules của đúng React Native version, chạy Codegen và implement native modules; không chỉ copy TypeScript file là bridge tự hoạt động. Với scan events, cần thiết kế event emitter/typed event pattern đúng API hiện hành, tránh dùng polling quá dày.

### 5.3. Native Components/Fabric cho UI thiết bị

Nếu feature cần native camera preview, NFC sheet, secure keypad hoặc custom system view:

- Native Component phù hợp hơn nếu cần native view lifecycle/layout/gesture.
- React component chỉ nên expose props/events cần thiết.
- Host view phải có create/update/destroy semantics rõ.
- Không giữ Activity/ViewController reference sau khi view unmount.
- Event listener phải remove khi component unmount hoặc app background.
- Native UI permissions/entitlements vẫn do Android/iOS quản lý.

Đừng đưa toàn bộ native SDK object lên JS; chỉ expose model/action contract cần cho màn hình.

### 5.4. Platform module và file extensions

React Native có `Platform` module và file extensions `.ios.*`/`.android.*` để tổ chức khác biệt. Dùng `Platform.OS` cho nhánh nhỏ; tách file khi implementation phức tạp. Nguồn [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code).

Ví dụ:

```text
src/scanner/
  Scanner.ts                  # Shared public interface/hooks
  Scanner.android.ts          # Android adapter
  Scanner.ios.ts              # iOS adapter
  ScannerScreen.tsx           # Shared UI
  capability.ts               # Normalized capability states
```

Đừng nhét toàn bộ permission, lifecycle và GATT logic vào một component React chỉ vì component có thể kiểm tra `Platform.OS`. Tách native adapter giúp unit test domain và integration test native độc lập.

### 5.5. Legacy Native Modules và New Architecture

React Native docs hiện đánh dấu legacy Native Modules/Native Components APIs là deprecated; một số thư viện cũ có thể chạy qua interop layer, nhưng nên ưu tiên thư viện hỗ trợ first-class New Architecture, nâng version hoặc port sang Turbo Native Modules/Fabric khi cần. Nguồn [React Native — Native Platform](https://reactnative.dev/docs/native-platform).

Trước khi chọn plugin:

- Kiểm module có codegen spec và native implementation tương thích không.
- Kiểm interop layer chỉ là tạm thời hay có support plan.
- Kiểm dependencies native có còn dùng API đã deprecated không.
- Chạy build với New Architecture bật/tắt nếu dự án cần migration.
- Kiểm events, threading, JSI/native object lifetime và cancellation.

### 5.6. JS runtime không thay thế native lifecycle

Một promise ở JS không thể bảo đảm OS sẽ giữ app sống để hoàn thành tác vụ. Với BLE/background:

- Android foreground service/permission/notification rules vẫn áp dụng.
- iOS Core Bluetooth background modes/state restoration có giới hạn và cần cấu hình phù hợp.
- React component unmount không đồng nghĩa peripheral connection đã đóng nếu native manager còn giữ.
- JS reload/process termination cần khôi phục state từ native/system events hoặc persistent storage.
- Không giữ JS promise pending vô hạn cho operation có thể bị OS kill; dùng persistent operation IDs và event reconciliation.

## 6. Kotlin Multiplatform: common contract và native source sets

### 6.1. Tìm thư viện multiplatform trước khi tự bridge

Kotlin Multiplatform docs khuyến nghị kiểm thư viện multiplatform có sẵn trước khi tự viết platform-specific API wrapper. Có thể chia sẻ common API nhưng mỗi platform có implementation khác nhau. Nguồn [Kotlin — Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html).

Kiểm:

- Library hỗ trợ `androidMain` và `iosMain`/Apple targets cần dùng chưa?
- iOS framework được build/test cho device và simulator architectures?
- API thực sự expose feature cần dùng hay chỉ cung cấp abstraction hẹp?
- Permission/lifecycle có do library xử lý hay app host phải tự xử lý?
- Có thể thay implementation native khi library chưa cập nhật API mới?

### 6.2. Interface ở commonMain, implementation theo platform

Một hướng thường linh hoạt:

```kotlin
// commonMain
interface ScannerPlatform {
    suspend fun inspect(): CapabilityResult
    fun scanEvents(): Flow<ScannerEvent>
    suspend fun stop()
}

// androidMain
class AndroidScannerPlatform(
    private val appContext: Context
) : ScannerPlatform {
    override suspend fun inspect(): CapabilityResult {
        // Check Android hardware, API and permission states.
        TODO("Implement with Android Bluetooth APIs")
    }

    override fun scanEvents(): Flow<ScannerEvent> = TODO()
    override suspend fun stop() = TODO()
}

// iosMain
class IosScannerPlatform : ScannerPlatform {
    override suspend fun inspect(): CapabilityResult {
        // Check CoreBluetooth authorization and manager state.
        TODO("Implement with CoreBluetooth")
    }

    override fun scanEvents(): Flow<ScannerEvent> = TODO()
    override suspend fun stop() = TODO()
}
```

Code trên là skeleton, chưa compile vì các types/imports/DI setup được lược bỏ. Platform-specific code không nên được import trong `commonMain`. Common code chỉ biết **contract/result/event**, còn implementation Android/iOS dùng API native tương ứng.

### 6.3. Khi nào dùng expect/actual?

`expect` ở common source set và `actual` ở platform source set giúp compiler yêu cầu implementation tương ứng cho từng target. Hữu ích cho **function/property nhỏ, platform identity, factories** hoặc entry point cần implementation theo platform. Nguồn [Kotlin — Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html).

```kotlin
// commonMain
expect fun createScannerPlatform(): ScannerPlatform

// androidMain
actual fun createScannerPlatform(): ScannerPlatform =
    AndroidScannerPlatform(appContext = /* injected context */ TODO())

// iosMain
actual fun createScannerPlatform(): ScannerPlatform =
    IosScannerPlatform()
```

Đây là pseudocode vì Android `Context` cần được inject từ application/DI scope. Với service lớn, **interface + dependency injection** thường dễ thay fake trong test và hỗ trợ nhiều implementation hơn một expect class. Kotlin docs cũng khuyến nghị xem xét interface/DI; expected/actual classes hiện có trạng thái Beta theo tài liệu được đối chiếu, nên kiểm trạng thái compiler/version trước khi chọn.

### 6.4. Swift/UIKit APIs từ iOS target

Kotlin/Native có thể truy cập nhiều Objective-C-compatible iOS APIs qua platform libraries, nhưng không nên giả mọi Swift-only API đều xuất hiện trực tiếp. Khi cần:

- Bọc Swift-only API bằng Objective-C-compatible wrapper hoặc gọi từ Swift app module.
- Dùng DI/entry point để inject implementation Swift vào shared interface.
- Giữ lifecycle/UI/entitlement ownership ở iOS app host khi phù hợp.
- Kiểm framework export, concurrency/ARC, callbacks và error mapping.
- Test Swift↔Kotlin boundary trên thiết bị/simulator đúng kiến trúc.

### 6.5. Chia sẻ logic đến đâu?

| Nên chia sẻ | Nên cân nhắc native riêng |
|---|---|
| Domain rules, validation, state models | Camera session/preview |
| Network API/data repository contracts | BLE/Core Bluetooth background lifecycle |
| Offline queue, sync policy, idempotency | ARKit/ARCore advanced rendering |
| Common capability states/events | Biometric prompts/system UI |
| Formatting-independent business rules | HealthKit/Health Connect permission workflows |
| Retry/backoff algorithms | Vendor SDK cần native thread/callback |

Không tối ưu tỷ lệ code share bằng mọi giá. **Chi phí debug, review và bảo trì native bridge** có thể thấp hơn một abstraction chung ép hai hệ điều hành vào semantics không tương đương.

## 7. Ví dụ xuyên nền tảng: đánh giá máy quét Bluetooth Low Energy

### 7.1. Yêu cầu nghiệp vụ

Máy quét kho phát BLE advertisements và hỗ trợ GATT service UUID do nhà cung cấp công bố. App cần:

1. Tìm scanner trong phạm vi, lọc đúng service/device model.
2. Hiển thị tên/ID/RSSI và cho người dùng chọn thiết bị.
3. Pair/connect theo quy trình thiết bị hỗ trợ.
4. Nhận mã hàng, xác thực checksum/protocol rồi đưa vào phiếu.
5. Cho phép dừng scan/disconnect, reconnect có kiểm soát.
6. Không làm mất phiếu khi radio tắt, app background hoặc thiết bị rời phạm vi.

**BLE support** không đồng nghĩa “mọi thiết bị Bluetooth đều hoạt động”. Máy quét có thể dùng GATT profile riêng, vendor-specific characteristic, pairing/bonding hoặc firmware handshake khác. Cần **specification của scanner**, không chỉ tên sản phẩm.

### 7.2. Android: feature declaration, permission và adapter state

Nếu BLE là tính năng tùy chọn và app vẫn hoạt động bằng camera QR/nhập mã, manifest có thể khai `required=false`:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-feature
        android:name="android.hardware.bluetooth_le"
        android:required="false" />

    <!-- Legacy Bluetooth declarations for older target/device paths. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH"
        android:maxSdkVersion="30" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_ADMIN"
        android:maxSdkVersion="30" />
    <!-- Declare when required by the Android 11-and-lower BLE scan use case. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION"
        android:maxSdkVersion="30" />

    <!-- Declare only the actions the app actually performs. -->
    <uses-permission
        android:name="android.permission.BLUETOOTH_SCAN" />
    <uses-permission
        android:name="android.permission.BLUETOOTH_CONNECT" />
</manifest>
```

**Lưu ý quan trọng:** đây là skeleton cho app target Android 12/API 31 trở lên, cần điều chỉnh theo **target SDK và đúng hành động**. `BLUETOOTH_ADVERTISE` chỉ cần nếu app quảng bá chính nó. Với Android 11/API 30 trở xuống, scan BLE có thể yêu cầu location permission vì scan results có thể suy ra vị trí. Nếu thực sự không derive location trên Android 12+, cần khai báo policy `neverForLocation` theo tài liệu; không thêm assertion này khi nghiệp vụ dùng scan để suy vị trí. Nguồn [Android — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).

Runtime probe rút gọn:

```kotlin
import android.Manifest
import android.bluetooth.BluetoothAdapter
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

enum class BleReadiness {
    READY,
    NO_BLE_HARDWARE,
    PERMISSION_REQUIRED,
    BLUETOOTH_OFF,
    ADAPTER_UNAVAILABLE
}

fun inspectBleReadiness(
    context: Context,
    adapter: BluetoothAdapter?
): BleReadiness {
    val pm = context.packageManager
    if (!pm.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE)) {
        return BleReadiness.NO_BLE_HARDWARE
    }

    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        val scanGranted = ContextCompat.checkSelfPermission(
            context, Manifest.permission.BLUETOOTH_SCAN
        ) == PackageManager.PERMISSION_GRANTED
        val connectGranted = ContextCompat.checkSelfPermission(
            context, Manifest.permission.BLUETOOTH_CONNECT
        ) == PackageManager.PERMISSION_GRANTED
        if (!scanGranted || !connectGranted) {
            return BleReadiness.PERMISSION_REQUIRED
        }
    } else {
        // Check the location permission required by the app's
        // Android 11-and-lower BLE scan use case and target SDK.
    }

    if (adapter == null) return BleReadiness.ADAPTER_UNAVAILABLE
    if (!adapter.isEnabled) return BleReadiness.BLUETOOTH_OFF
    return BleReadiness.READY
}
```

Đoạn Kotlin là **probe minh họa**, không phải toàn bộ permission flow: adapter cần lấy từ BluetoothManager, permission cần request bằng Activity Result API tại thời điểm user chọn Scan, xử lý rationale/denial, và phải kiểm tra lại mỗi lần thực hiện thao tác. Với Android 11 trở xuống, cần implement nhánh location theo đúng manifest/target/use case; không bỏ qua bằng cách trả READY mặc định. Nguồn [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting) và [PackageManager.hasSystemFeature](https://developer.android.com/reference/android/content/pm/PackageManager).

### 7.3. iOS: Core Bluetooth authorization và central state

Với app liên kết Core Bluetooth trên iOS 13 trở lên, cần purpose string `NSBluetoothAlwaysUsageDescription` trong Info.plist. Với app cũ/linked theo iOS 12 trở xuống, tài liệu Core Bluetooth nêu `NSBluetoothPeripheralUsageDescription`. Kiểm chính xác build/deployment/SDK target trước khi chọn key. Nguồn [Apple — Core Bluetooth](https://developer.apple.com/documentation/corebluetooth).

```xml
<key>NSBluetoothAlwaysUsageDescription</key>
<string>Kho Di Động dùng Bluetooth để kết nối máy quét mã hàng mà bạn chọn.</string>
```

Không yêu cầu quyền Bluetooth ngay khi app mở nếu user chưa vào chức năng scanner. Mô tả phải đúng mục đích thực, không dùng một chuỗi chung “để cải thiện trải nghiệm”.

Ví dụ quản lý trạng thái central:

```swift
import CoreBluetooth
import Foundation

final class BleCentralProbe: NSObject, CBCentralManagerDelegate {
    private var central: CBCentralManager?

    func beginCapabilityCheck() {
        central = CBCentralManager(
            delegate: self,
            queue: nil
        )
    }

    func centralManagerDidUpdateState(
        _ central: CBCentralManager
    ) {
        switch central.state {
        case .poweredOn:
            // BLE is supported by this central device and Bluetooth
            // is currently on. The product may now offer scanning.
            break
        case .poweredOff:
            // Hardware/service exists, but Bluetooth is disabled.
            break
        case .unauthorized:
            // User/system authorization does not permit access.
            break
        case .unsupported:
            // This device/platform does not support this feature.
            break
        case .resetting, .unknown:
            // Wait for a stable state; don't report READY yet.
            break
        @unknown default:
            // Preserve safe fallback for future framework states.
            break
        }
    }
}
```

Đoạn Swift minh họa state delegate, chưa scan/connect peripheral, chưa triển khai `CBCentralManagerDelegate` methods khác, cancellation hoặc state restoration. Apple mô tả `poweredOn` là trạng thái central device hỗ trợ BLE và Bluetooth đang bật; cũng có `CBManager.authorization`/`CBManagerAuthorization` để kiểm quyền (`notDetermined`, `denied`, `restricted`, `allowedAlways`). Nguồn [CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager) và [CBManagerAuthorization](https://developer.apple.com/documentation/corebluetooth/cbmanagerauthorization).

### 7.4. Android và iOS không có cùng permission semantics

| Vấn đề | Android BLE | iOS Core Bluetooth |
|---|---|---|
| Hardware | PackageManager feature + adapter | Central manager/device support |
| Permission | Runtime permissions theo OS/target/action | Core Bluetooth authorization và system prompt |
| Manifest/config | Uses-feature + permissions | Info.plist usage description |
| Scan state | Adapter enabled + permission + scanner state | Central manager `poweredOn` |
| Background | Service/permission/background policy | Core Bluetooth background modes/state restoration, giới hạn hệ thống |
| Device identity | Android scan result/address có policy/privacy riêng | Peripheral identifier do Core Bluetooth quản lý |
| Error handling | SecurityException, adapter/scanner errors | CBManagerState/CBError/delegate callbacks |

**Không ép Android và iOS vào một enum permission y hệt** nếu semantics khác. Domain có thể chuẩn hóa `NOT_AUTHORIZED` và `SYSTEM_DISABLED`, nhưng adapter vẫn phải giữ `reasonCode`/diagnostic platform-specific để support và telemetry có nghĩa.

### 7.5. Background BLE không phải cam kết chạy liên tục

Nếu scanner cần nhận dữ liệu khi app không ở foreground:

- Android phải xác định có cần foreground service, user-visible notification, service type/permission và background execution limits nào áp dụng.
- iOS phải kiểm tra Core Bluetooth background modes, state restoration và điều kiện OS cho scan/connection events.
- App bị terminate/process death cần khôi phục operation/session state theo cơ chế được platform hỗ trợ.
- Không giả định plugin có một callback `background = true` là đủ.
- Không dùng background scan liên tục nếu sản phẩm không cần; cân nhắc event-driven reconnect, user-initiated scan và battery impact.
- Kiểm quyền/authorization sau khi user thay Settings hoặc app resume.

### 7.6. Capability contract và event mapping

Một luồng trung lập có thể biểu diễn:

```text
inspect()
  -> SUPPORTED_READY
  -> NOT_AUTHORIZED
  -> HARDWARE_UNAVAILABLE
  -> SYSTEM_DISABLED
  -> CONFIGURATION_MISSING

startScan(config)
  -> ScanStarted
  -> DeviceDiscovered(deviceSummary)
  -> PermissionRevoked
  -> RadioDisabled
  -> ScanTimedOut
  -> Failed(reasonCode)

stopScan()
  -> ScanStopped
```

Adapter cần:

- Một operation/session ID để correlate start/events/stop.
- Một cách cancel subscription/listener ở Flutter/RN/KMP boundary.
- Không emit device events sau khi session đã stop.
- Dedupe discovery events theo stable device identity/service policy.
- Map errors sang reason code có ý nghĩa, không ném raw native exception vào UI.
- Giữ native peripheral/connection handles bên trong adapter.

### 7.7. Fallback cho BLE scanner

Nếu thiếu hardware/quyền/peripheral:

1. Cho phép quét QR bằng camera nếu có camera path và permission riêng.
2. Cho phép nhập mã thủ công có validation.
3. Cho phép chọn scanner khác đã tương thích.
4. Lưu phiếu PENDING offline nếu nghiệp vụ cho phép; không tự mark SYNCED.
5. Hướng dẫn user bật Bluetooth/permission khi state phù hợp.
6. Nếu API mới chỉ có một platform, feature flag có thể bật theo platform nhưng phải thể hiện rõ giới hạn trong UX/support.

**Fallback phải giữ cùng business invariant**: một mã hàng chỉ tạo một operation/receipt, không duplicate khi user thử BLE rồi chuyển sang nhập tay.

## 8. Các tính năng đặc thù khác và mức độ tương đương giữa nền tảng

### 8.1. Ma trận ví dụ theo API domain

| Capability | Android | iOS | Rủi ro khi giả định tương đương |
|---|---|---|---|
| Camera capture | CameraX/Camera2, permission và camera hardware | AVFoundation, usage description, formats | Camera session/format/lifecycle khác |
| NFC tag | NfcAdapter, feature/permission và tag technology | Core NFC, supported tag/session/entitlement/region rules | API/tag types không giống nhau |
| Biometrics | BiometricPrompt, device credential/authenticator policy | LocalAuthentication, Face ID/Touch ID/passcode policy | Fallback/auth strength và enrollment semantics khác |
| Health data | Health Connect, permissions/data types/availability | HealthKit, entitlements/authorization/data types | Data types, permission model và background delivery khác |
| AR | ARCore, device certification/configuration | ARKit, device/sensor/configuration support | Tracking features, plane/depth semantics khác |
| Location background | Location permissions, foreground service/background policy | Core Location authorization/background capabilities | OS suspension và delivery model khác |
| Push | FCM/Android notification permission/channel | APNs, push entitlement/authorization | Token, delivery/notification categories khác |
| Secure hardware | Android Keystore/StrongBox/attestation support | Keychain/Secure Enclave/App Attest | Hardware guarantees và attestation model khác |
| Nearby devices | Bluetooth/Wi-Fi/Nearby APIs | Core Bluetooth/MultipeerConnectivity/Nearby APIs | Discovery, permission, background policy khác |
| Document access | Storage Access Framework/Photo Picker | UIDocumentPicker/Photos picker | User-granted scoped URLs and lifecycle differ |

Tên capability có thể giống nhau (“camera”, “health”, “biometric”) nhưng **data access, user consent, system guarantees và lifecycle** có thể khác. Chỉ chuẩn hóa phần outcome thật sự tương đương.

### 8.2. Camera: có camera không có nghĩa có format cần thiết

Kiểm:

- Camera device tồn tại (front/back/external) và có quyền.
- Resolution, frame rate, pixel format, autofocus/flash/depth formats.
- Concurrent camera use và camera in-use errors.
- Orientation, rotation, preview vs captured image dimensions.
- Background/foreground, interruption, audio session khi ghi video.
- Vendor SDK cần camera metadata/RAW/HEIF/ProRes/Depth có hỗ trợ đúng model?

Android CameraX giúp chuẩn hóa nhiều use cases nhưng không đảm bảo mọi extension/hardware feature có trên mọi device. iOS AVFoundation cung cấp device/input/output capabilities; vẫn cần query devices/formats. **Không dùng plugin camera “supported” làm bằng chứng sensor/format cụ thể có sẵn.**

### 8.3. Biometric: phân biệt xác thực, enrollment và fallback

Android BiometricPrompt có authenticator types và device credential; iOS LocalAuthentication kiểm policy có thể evaluate và trả error. App cần xác định:

- Chấp nhận biometric class nào (strong/weak) theo threat model?
- Có cho phép passcode/PIN fallback?
- User chưa enroll hoặc lockout thì flow gì?
- OS/device không hỗ trợ thì fallback có an toàn không?
- Kết quả biometric chỉ xác thực user presence hay mở khóa key?
- Server cần challenge/attestation riêng hay chỉ local gate?

**Không coi `isBiometricAvailable=true` là đã xác thực.** Kết quả policy evaluation cần kiểm đúng context, error, key/cryptographic operation và server verification khi nghiệp vụ yêu cầu.

### 8.4. Health data: không chuẩn hóa quá mức permission model

Android Health Connect và Apple HealthKit khác nhau về:

- Data types/records, units, sources và provenance.
- Quyền read/write theo loại dữ liệu và thời điểm.
- Background read/sync, history access và availability theo OS/device.
- User có thể thu hồi quyền từng phần.
- Store policy/privacy disclosures.

Common domain model có thể chuẩn hóa **workout summary/steps/heart-rate sample** nếu semantics tương thích, nhưng giữ metadata source, unit, timestamp, permission và quality. Không biến “không đọc được vì user chưa cấp quyền” thành “không có dữ liệu sức khỏe”.

### 8.5. AR/NFC/Secure hardware: cần PoC trên device thật

Với ARKit/ARCore, NFC và Secure Enclave/Keystore:

- Simulator không mô phỏng đầy đủ sensor/secure hardware.
- Device support có thể phụ thuộc camera/sensor/SoC/OS/region.
- API availability không chứng minh vendor SDK có binary tương thích.
- Secure hardware có các capability/algorithm/policy khác nhau.
- NFC tag type/session/entitlement không đồng nhất.
- AR world tracking/depth/mesh/light estimation có khác biệt đáng kể.

Nếu feature là yêu cầu P0, **test trên ít nhất một số model thực đại diện fleet** và có fallback hoặc giới hạn thiết bị được phê duyệt.

## 9. Permission, privacy, entitlement và cấu hình hệ điều hành

### 9.1. Quyền là một phần của capability contract

Trước khi request permission:

1. Xác định dữ liệu/operation thực sự cần.
2. Kiểm API có thể hoạt động không cần permission không.
3. Giải thích cho user đúng thời điểm, đúng hành động.
4. Kiểm current status trước mỗi operation nhạy cảm.
5. Request quyền theo platform flow.
6. Xử lý granted/denied/restricted/limited/one-time/revoked.
7. Cung cấp fallback nếu user từ chối.

Android docs khuyến nghị request quyền theo ngữ cảnh, giải thích lý do và graceful degradation khi denied. Nguồn [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting).

### 9.2. Android manifest và runtime permissions

Android có:

- **Manifest permissions**: khai quyền app có thể yêu cầu.
- **Runtime dangerous permissions**: cần user approval trên OS/API level áp dụng.
- **Special permissions/app-op/system settings**: có quy trình riêng.
- **Feature declarations**: khai hardware/software requirement, có thể ảnh hưởng Google Play filtering.
- **Target SDK compatibility**: thay đổi permission semantics và platform behavior.

Đừng nhầm “permission đã khai trong manifest” với “user đã cấp quyền”. Kiểm lại status ngay trước operation vì user có thể revoke/one-time permission hết hạn hoặc system reset unused permissions.

### 9.3. iOS Info.plist, capabilities và entitlements

Phân biệt:

| Thành phần | Vai trò |
|---|---|
| `Info.plist` usage description | Giải thích lý do app xin truy cập protected resource |
| App capability/Signing & Capabilities | Bật một khả năng được hệ điều hành quản lý |
| Entitlement | Quyền cụ thể được ký vào app/profile khi platform yêu cầu |
| Runtime authorization | User/device có cho phép ở thời điểm hiện tại không |
| Provisioning profile | Cho phép app/team/bundle/signing sử dụng cấu hình entitlement tương ứng |
| Background modes | Khai báo loại hoạt động nền mà app thực sự dùng |

Thiếu usage description có thể khiến app crash khi gọi API protected resource; thiếu entitlement/provisioning có thể khiến feature không hoạt động hoặc build/signing fail. **Không thêm mọi entitlement “cho chắc”** — quyền phải đúng use case, policy và App Store review.

Nguồn [Apple — Protected resources](https://developer.apple.com/documentation/bundleresources/protected-resources) và [Apple — Device Sensors](https://developer.apple.com/documentation/technologyoverviews/device-sensors).

### 9.4. Privacy review trước khi tích hợp plugin

Với từng plugin/vendor SDK, xác định:

- Dữ liệu nào được đọc (location, contacts, health, camera, Bluetooth, motion, files)?
- Dữ liệu được xử lý local hay gửi server/vendor?
- Mục đích, retention, region, encryption, access controls?
- SDK có analytics/advertising/diagnostics mặc định không?
- Có privacy manifest/SDK disclosure hoặc data safety declaration cần cập nhật?
- Có yêu cầu consent, ATT hoặc policy/store disclosure không?
- Có cách disable telemetry hoặc giới hạn data collection?
- Logs/crash reports có chứa device IDs, scan results, location hoặc payload không?

**Không coi plugin mã nguồn mở là mặc nhiên privacy-safe**; kiểm cả native dependencies và behavior thực tế.

### 9.5. Permission revocation và state changes

Capability có thể chuyển từ `READY` sang `NOT_AUTHORIZED` khi:

- User vào Settings thu hồi quyền.
- One-time permission hết hạn.
- Device policy/MDM thay đổi.
- User tắt Bluetooth/location/camera service.
- App chuyển account hoặc logout.
- OS update thay đổi behavior/permission granularity.

Adapter phải phát event/status update hoặc re-check trước operation. UI cần dừng scan/capture/stream đúng cách, giải phóng resource, giữ draft và giải thích lý do. Không tiếp tục dùng cached `READY` sau một khoảng thời gian dài nếu state nhạy cảm.

### 9.6. Quyền tối thiểu và fallback privacy-safe

Ví dụ BLE:

- Nếu chỉ cần connect với thiết bị đã paired, không request scan permission không cần thiết.
- Nếu chỉ cần scan BLE không derive physical location, chỉ khai/assert `never-for-location` khi đúng thực tế và policy.
- Nếu chỉ cần location khi user đang xem bản đồ, ưu tiên mức authorization phù hợp với use case thay vì xin Always/background.
- Nếu user từ chối, vẫn cho tạo phiếu thủ công/QR khi product cho phép.

Không dùng một permission rộng hơn để bù cho plugin thiếu API đúng; permission rộng hơn làm tăng rủi ro privacy và review.

## 10. Lifecycle, background execution và reliability của native API

### 10.1. API access phải theo lifecycle

Một native API có thể chỉ được dùng trong một số lifecycle states:

| Trạng thái app | Câu hỏi cần kiểm |
|---|---|
| Foreground/active | Có thể request permission, start camera/BLE/location? |
| Inactive/transition | Có cần pause sensor, save state, stop animation? |
| Background | OS có cho phép operation tiếp tục? Có cần user-visible notification/capability? |
| Suspended | Native callback có được queue hay không? Có thể không chạy code app |
| Process terminated | Có state restoration/event relaunch được platform hỗ trợ? |
| Relaunched | Recreate native manager/session thế nào? Có reconcile event cũ? |
| Permission revoked | Stop resource, invalidate capability snapshot và yêu cầu user action |

Đừng coi callback thành công ở foreground là bằng chứng background behavior đạt. Test riêng app switch, screen lock, low-memory kill, reboot, force stop và user thay Settings.

### 10.2. Android background work: chọn API theo loại tác vụ

Android cung cấp nhiều lựa chọn:

- **Async work/coroutines/threads** cho tác vụ khi app còn foreground; không bảo đảm hoàn thành sau khi app rời lifecycle phù hợp.
- **WorkManager** cho persistent, deferrable work, constraints và retry.
- **Foreground service** cho tác vụ cần chạy ngay/tiếp tục với user-visible notification và phải đáp ứng loại service/permission/start restrictions.
- **Companion Device Manager** cho một số luồng pairing/kết nối thiết bị đồng hành.
- **BLE PendingIntent scan/CompanionDeviceService** cho một số background discovery/connection scenarios theo API và policy.

Không dùng WorkManager để giả continuous BLE stream nếu cần giữ kết nối sống; cũng không tạo foreground service cho một lần quét ngắn nếu có API phù hợp hơn. Nguồn [Android — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks), [BLE background communication](https://developer.android.com/develop/connectivity/bluetooth/ble/background).

### 10.3. iOS background execution: task scheduling không phải daemon

iOS có các loại background execution khác nhau:

- `BGAppRefreshTask` cho refresh ngắn, hệ thống chọn thời điểm.
- `BGProcessingTask` cho xử lý dài hơn khi điều kiện thiết bị phù hợp; hệ thống vẫn có thể interrupt.
- Continuous background task trong trường hợp API/use case cụ thể và user-initiated, theo capability/OS version hiện hành.
- Framework-specific background events như Core Location/Core Bluetooth có lifecycle và configuration riêng.
- `beginBackgroundTask` cho thời gian hoàn tất công việc quan trọng khi app chuyển background, có expiration handler; không phải quyền chạy vô hạn.

Nguồn [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks), [Using background tasks](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app), [Performing long-running tasks](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados).

**Không port tên API background từ Android sang iOS và mong behavior tương đương.** Hãy mô tả business requirement (ví dụ upload phiếu có thể retry sau), rồi chọn platform mechanism phù hợp.

### 10.4. Async contract và cancellation

Native bridge nên hỗ trợ:

- Request/response với timeout rõ.
- Event stream có subscription ID.
- Cancel/stop và release native resources.
- State changes: permission revoked, radio off, peripheral lost, app background.
- Backpressure/buffering policy khi event đến nhanh.
- Error mapping và retryability.
- Idempotency cho operations có side effects.

Nếu event stream không thể backpressure, adapter cần quy định drop/coalesce events và giữ những event nghiệp vụ không được mất. Không buffer vô hạn RSSI/sensor readings trong memory khi app background.

### 10.5. Threading và main thread

Native APIs thường có thread/queue requirements:

- UI operations trên main/UI thread.
- Sensor/scan/data parsing có thể chạy trên background queue phù hợp.
- Flutter platform channel có thread rules và task queues.
- React Native TurboModules/JSI/native callbacks cần đúng runtime/thread contract.
- Swift concurrency/actors và Kotlin coroutines cần chuyển thread có kiểm soát.

Không block main thread chờ native synchronous method hoàn thành. Không gọi UI callback từ background queue nếu API yêu cầu main thread. Threading bugs thường chỉ xuất hiện khi tải cao, permission dialog hoặc app background.

### 10.6. Process death và recovery

Với một operation upload/scan đang chạy:

1. Ghi operation ID và state bền vững trước khi bắt đầu side effect.
2. Native adapter quản lý handle/session và trả trạng thái.
3. Khi app suspend/kill, không giả state RAM còn tồn tại.
4. Khi resume/relaunch, query native/system state nếu API hỗ trợ.
5. Reconcile event đã commit nhưng ACK bị mất bằng operation ID/idempotency key.
6. Nếu không thể restore session, báo `INTERRUPTED` và cho người dùng bắt đầu lại an toàn.

**Không tạo operation ID mới khi retry một operation đã commit nhưng callback mất**, nếu backend cần dedupe theo operation ID. Đây là invariant dữ liệu, không chỉ chi tiết bridge.

### 10.7. API maturity và deprecation

Trước khi dùng API mới, phân loại:

| Mức | Cách xử lý |
|---|---|
| Stable/public | Có docs, availability, release support và tests |
| Beta/preview | Đánh giá chấp nhận rủi ro, giới hạn rollout, theo dõi migration |
| Deprecated | Xác định replacement, thời điểm removal và migration |
| Private/undocumented | Không dùng trong production nếu không có phê duyệt/chính sách hợp lệ |
| Vendor-specific | Xác minh license, support matrix, firmware và vendor SLA |

Đừng dùng API preview cho P0 feature mà không có fallback và owner chịu trách nhiệm nâng cấp. Đừng dựa private selector hoặc reflection để truy cập API không được public.

## 11. Thiết kế native bridge và chiến lược fallback

### 11.1. Chia boundary theo capability, không theo class native

Bridge tốt mô tả hành động nghiệp vụ:

```text
DeviceScanner:
  inspectCapability() -> CapabilityResult
  startScan(ScanConfig) -> ScanSessionId
  events(ScanSessionId) -> Stream<ScanEvent>
  stopScan(ScanSessionId) -> StopResult

ScanEvent:
  Started
  DeviceFound(DeviceSummary)
  Connected(DeviceSummary)
  DataReceived(ScanPayload)
  PermissionChanged(CapabilityResult)
  Disconnected(DisconnectReason)
  Failed(NormalizedError)
```

Đừng expose toàn bộ BluetoothAdapter/CBCentralManager/CBPeripheral qua cross-platform API. Native handles phải được sở hữu và giải phóng ở platform adapter; shared code chỉ nhận DTOs/events.

### 11.2. Typed errors và recovery hints

Một lỗi cần ít nhất:

| Field | Ví dụ | Ý nghĩa |
|---|---|---|
| `code` | `PERMISSION_DENIED` | Nhóm lỗi ổn định, không phụ thuộc text OS |
| `platformCode` | Android permission/CBError raw code | Hỗ trợ debug có kiểm soát |
| `retryable` | true/false | Có nên retry? |
| `userAction` | `OPEN_SETTINGS`, `ENABLE_BLUETOOTH`, `RETRY` | UX có hướng xử lý |
| `operationId` | UUID | Correlate log/event/retry |
| `occurredAt` | UTC timestamp | Chẩn đoán timing |
| `diagnosticRef` | Opaque reference | Link log bảo mật, không chứa PII |

Không dùng raw exception description làm contract; string có thể đổi theo OS locale/version và chứa dữ liệu nhạy cảm.

### 11.3. Fallback phải được thiết kế trước

Fallback nên cùng đạt business outcome:

| Capability unavailable | Fallback có thể cân nhắc | Invariant phải giữ |
|---|---|---|
| BLE scanner không có | Camera QR/nhập mã | Một item/receipt không duplicate |
| Camera permission denied | Chọn ảnh qua system picker/nhập tay | Không truy cập thư viện trái phép |
| Location unavailable | Chọn địa chỉ thủ công | Không giả vị trí hiện tại |
| Biometric unsupported | Device credential/password theo policy | Mức xác thực không bị hạ lén |
| Health API không có | Nhập dữ liệu thủ công/ẩn tính năng | Không biến “không có quyền” thành “zero data” |
| AR sensor thiếu | Chuyển sang 2D workflow | Không làm mất calibration/measurement |
| Background execution bị defer | Lưu outbox và sync khi foreground/network phù hợp | Không mất operation |
| Native bridge load fail | Tắt riêng feature, app vẫn mở | Không crash toàn app |

Fallback cần nêu rõ **điều gì giảm**, ví dụ “Không thể quét tự động trên thiết bị này; nhập mã hoặc dùng QR”. Không nói “đã đồng bộ” nếu operation mới chỉ được lưu local.

### 11.4. Feature flag và capability flag

Hai khái niệm khác nhau:

- **Release/rollout flag**: đội có cho phép mở feature theo cohort/build/platform không?
- **Runtime capability**: thiết bị/OS/user state hiện có thực sự dùng được không?

Tính năng chỉ bật khi cả hai điều kiện thỏa:

```text
featureEnabledForCohort
    AND nativeBridgeRegistered
    AND apiAvailable
    AND hardwareSupported
    AND authorizationGranted
    AND runtimeStateReady
```

Không dùng remote config để “bật API” khi binary cũ chưa có native implementation. Feature flag cũng không thể cấp entitlement hoặc bỏ qua permission dialog. Khi tắt feature, phải giữ dữ liệu pending và cho người dùng đường thay thế.

### 11.5. Versioned bridge contract

Khi app/host/plugin phát hành độc lập, cần:

- Bridge schema version/capability negotiation.
- Optional fields có default rõ.
- Không đổi meaning của status/error code đã public.
- Event ordering/at-least-once semantics được mô tả.
- Compatibility tests giữa Dart/JS/Kotlin common code và native binary.
- Migration path khi plugin/native module được nâng.

Nếu một Flutter app bundle chứa Dart code mới nhưng native plugin binary cũ, bridge method có thể không tồn tại. Cần build cùng một release artifact hoặc kiểm version handshake và fail gracefully.

### 11.6. Security boundary

Native bridge là ranh giới giữa runtime/framework và OS:

- Validate tất cả input từ JS/Dart/shared code.
- Không tin permission state do UI tự truyền; native side kiểm tra trước operation.
- Không expose raw tokens/biometric secrets/private keys.
- Không giữ Activity/UIViewController sau lifecycle.
- Giải phóng file descriptor, sensor handles, BLE connections.
- Kiểm account/session owner trước khi ghi data.
- Không log raw location/scan payload nếu không cần và không có quyền.
- Dùng secure storage/Keychain/Keystore theo threat model, không tự mã hóa bằng hardcoded key.

## 12. PoC, test matrix và quyết định release

### 12.1. PoC phải chứng minh capability, không chỉ chứng minh bridge gọi được

Một PoC tốt có phạm vi nhỏ, thời gian giới hạn và các câu hỏi cần trả lời:

1. API có compile với SDK/toolchain dự án?
2. Runtime guard hoạt động trên OS thấp hơn và cao hơn introduction version?
3. Hardware thật có capability cần thiết?
4. Permission/entitlement/configuration được khai và cấp đúng?
5. Operation chạy ở foreground, background hoặc restored theo requirement?
6. Bridge chuyển request/event/error/cancel chính xác?
7. Native resource được release khi user stop/leave screen?
8. Offline/process death/retry không mất hoặc nhân dữ liệu?
9. Plugin/vendor dependency có tương thích architecture/build/signing/release?
10. Fallback có đạt business outcome tối thiểu?

PoC nên có **một app host tối giản cho từng platform** trước khi nhúng vào toàn bộ cross-platform app. Đừng viết UI phức tạp để che một native API chưa xác định được lifecycle/permission.

### 12.2. PoC workflow có thể tái lập

```mermaid
flowchart TD
    A["Capability brief + platform matrix"] --> B["Native API research"]
    B --> C{"Plugin có đủ coverage?"}
    C -->|"Có"| D["Build isolated plugin spike"]
    C -->|"Không"| E["Build minimal native adapters"]
    D --> F["Device/OS/permission tests"]
    E --> F
    F --> G["Lifecycle/background/data recovery"]
    G --> H["Security/privacy + dependency review"]
    H --> I{"Acceptance gates pass?"}
    I -->|"Có"| J["Estimate integration + maintenance"]
    I -->|"Không"| K["Fallback / defer / native-only scope"]
    J --> L["ADR and release approval"]
    K --> L
```

Lưu PoC evidence: build IDs, SDK versions, device models, OS versions, permission state, log/event sequence, timing, memory/battery observations, test result và giới hạn đã biết. **Không chỉ lưu một video demo**.

### 12.3. Test matrix nhiều chiều

Một feature thường cần test theo các trục:

| Trục | Giá trị đại diện |
|---|---|
| Platform | Android / iOS |
| OS version | Dưới API introduction / đúng version / mới hơn / OS floor |
| Build target | minSdk, targetSdk, compileSdk; deployment target/Xcode SDK |
| Hardware | Có / không / capability thấp / firmware khác |
| Permission | Not determined / granted / denied / restricted / limited / revoked |
| Runtime service | Bluetooth on/off, sensor busy, camera occupied, location disabled |
| Lifecycle | Foreground / inactive / background / suspended / terminated / restored |
| Network | Online / offline / captive portal / timeout / reconnect |
| Bridge | Plugin present / plugin missing / old version / native module failure |
| Device vendor | Model reference / OEM variant / tablet / foldable |
| Account/policy | Signed in / signed out / MDM restricted / consent changed |
| Load | Single event / high event rate / concurrent operations |

Không cần chạy mọi tổ hợp nếu quá lớn; dùng **risk-based pairwise/targeted coverage** và giữ đủ test cho từng hard dependency. Với P0 sensor/payment/identity, phải có physical device coverage và negative cases.

### 12.4. Kiểm thử API availability trên Android

Ví dụ dùng API mới có introduction level được thay bằng constant thật sau khi tra tài liệu:

```kotlin
fun useNewApiWhenAvailable(): FeatureResult {
    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        // Use the API introduced at or before this API level.
        // Also check hardware and permission before invoking it.
        runNewPath()
    } else {
        runSupportedFallback()
    }
}
```

Đây chỉ là cấu trúc minh họa với API level S; **không được dùng API 31 như introduction version của một tính năng bất kỳ**. Thay bằng đúng `VERSION_CODES` tương ứng từ Android API reference. Runtime permission và hardware checks vẫn cần riêng.

### 12.5. Kiểm thử API availability trên iOS

```swift
func runLocationFeature() async -> FeatureResult {
    if #available(iOS 17.0, *) {
        // Example of a newer API path; verify the exact symbol's
        // introduced version and required authorization.
        return await runModernLocationPath()
    } else {
        return await runCompatibleLocationPath()
    }
}
```

Ví dụ minh họa cú pháp availability; không khẳng định mọi Core Location API mới bắt đầu từ iOS 17.0. Với API thực, kiểm `@available` documentation của **symbol cụ thể**, authorization, Info.plist, background capabilities và device/service state. `canImport(Module)` chỉ kiểm module có sẵn ở compile-time, **không thay `#available` runtime guard**.

### 12.6. Simulator và thiết bị thật

Simulator hữu ích để:

- Kiểm API compile/runtime guard, UI states, error mapping.
- Chạy unit/UI tests và mock native responses.
- Test một số camera/location/notification simulation có hỗ trợ.
- Kiểm fallback khi hardware absent.

Nhưng simulator không chứng minh:

- BLE radio/peripheral discovery, RF range, firmware interoperability.
- NFC tag/session trên phần cứng.
- Biometric enrollment/secure hardware/attestation.
- Camera formats, sensor fusion, thermal throttling, AR tracking/depth.
- Battery, OEM background behavior.
- Entitlement/provisioning/store behavior trên signed production artifact.

**P0 feature phụ thuộc hardware phải có physical-device test** trên thiết bị đại diện. Nếu test lab không có model/firmware cần thiết, ghi UNKNOWN và nêu giới hạn; không suy PASS từ simulator.

### 12.7. Kiểm build và dependency theo target

Trước release, kiểm:

- Android Gradle Plugin/Gradle/Kotlin/JDK/NDK versions theo plugin requirements.
- minSdk/targetSdk/compileSdk và manifest merge output.
- ABI/architecture của AAR/native libraries, arm64/x86_64/simulator support nếu cần.
- iOS Xcode/Swift/deployment target/CocoaPods/SPM/binary framework slices.
- Code signing, provisioning profiles, capabilities và entitlements.
- React Native New Architecture/Codegen hoặc Flutter plugin registration.
- KMP iOS framework export, Swift interoperability và device/simulator targets.
- Release build (R8/minification/strip symbols) vì plugin có thể hoạt động debug nhưng fail release.

Không chỉ build app host: **mỗi plugin/native submodule cũng cần compile/test với version matrix đã chọn**.

### 12.8. Test theo framework

| Framework | Unit/domain | Host/native integration | End-to-end |
|---|---|---|---|
| Flutter | Dart tests với fake capability adapter | Kotlin/JUnit + Swift/XCTest/plugin tests | Flutter integration_test trên device thật |
| React Native | Jest/logic tests với fake module | Android instrumentation + iOS XCTest/TurboModule tests | E2E trên Android/iOS devices |
| Kotlin Multiplatform | commonTest | androidTest + iOS test target | Native app host trên simulator/device |
| Native Android/iOS | Domain/unit tests | Instrumented XCTest/XCUITest/host tests | Physical device + OS/permission matrix |

Test doubles chỉ chứng minh common contract xử lý đúng; **không chứng minh native bridge, permission dialog, hardware hoặc lifecycle thật hoạt động**.

### 12.9. Acceptance gates trước release

| Gate | Điều kiện PASS |
|---|---|
| API/OS | Introduction version, min OS, runtime guards đúng |
| Device | Hardware capability được query/test |
| Permission | Denied/revoked/limited/one-time flows hoạt động |
| Configuration | Manifest/plist/entitlement/background config đúng |
| Bridge | Request/event/error/cancel/version contract ổn định |
| Lifecycle | Background/suspend/terminate/relaunch được xử lý |
| Data | Offline/retry/idempotency/ownership không sai |
| Privacy/security | Minimal permissions, disclosure, no sensitive logging |
| Fallback | Unsupported state vẫn có luồng an toàn |
| Release | Signed release build, device matrix, rollback/monitoring owner |

**Hard NO-GO:** crash khi API thiếu, cross-account data leak, permission bypass, data loss/duplicate, incorrect security/attestation result, unauthorized sensor access, hoặc feature bắt buộc nhưng không có fallback/support trên platform mục tiêu.

### 12.10. Quyết định plugin/native/hybrid

| Phương án | Phù hợp khi | Chi phí/rủi ro chính |
|---|---|---|
| Plugin sẵn có | API phổ biến, plugin đủ hai nền tảng và lifecycle | Phụ thuộc maintainer/version |
| Plugin fork/patch | Thiếu một behavior nhỏ, source/license cho phép | Phải maintain fork/rebase |
| Native bridge riêng | API mới/device-specific, native lifecycle quan trọng | Hai implementation và test matrix |
| Native screen/module | Feature sâu, UI/system flow đặc thù | Tăng platform-specific surface |
| Native app cho feature | Nhiều API P0 không thể abstraction ổn định | Ít code sharing hơn, nhưng native ownership rõ |
| Defer/feature disabled | Chưa có support/evidence/fallback | Delay roadmap, cần truyền thông sản phẩm |

Đưa quyết định vào **Architecture Decision Record (ADR)**: context, options, evidence, chosen option, trade-offs, owner, revisit trigger. Đừng chỉ ghi “plugin chưa hỗ trợ” mà không có issue/version và phương án tiếp theo.

## 13. Ma trận 100 mục tiêu kiểm thử capability và native integration

Các mã CAP-001 đến CAP-100 là **mục tiêu kiểm thử/kiểm toán**, không phải khẳng định tests đã chạy. Mỗi case cần ghi build, framework/plugin version, platform/OS/device, permission/configuration, expected/actual, evidence, owner và PASS/FAIL/UNKNOWN/N/A có lý do. Một UNKNOWN về hardware hoặc entitlement không tự chuyển thành PASS.

### 13.1. Requirement, API availability và version guards

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-001 | API symbol có trong compile SDK nhưng OS thấp hơn introduction | Runtime fallback, không crash |
| CAP-002 | Android minSdk thấp hơn API mới | Code guarded bằng API-level check |
| CAP-003 | iOS deployment target thấp hơn API introduction | #available path và fallback |
| CAP-004 | API deprecated nhưng còn compile | Có replacement/migration owner |
| CAP-005 | API beta/preview dùng cho P0 | Release gate yêu cầu risk approval/fallback |
| CAP-006 | Feature chỉ hỗ trợ một platform | Product scope/UX thể hiện platform limitation |
| CAP-007 | Plugin docs nêu “Android/iOS” nhưng version app không tương thích | Không chấp thuận trước khi PoC |
| CAP-008 | OS update đổi permission/behavior | Regression test và compatibility review |
| CAP-009 | API có module compile nhưng runtime framework thiếu | Runtime capability trả unavailable |
| CAP-010 | Capability brief thiếu OS/device floor | Không bắt đầu implementation/release approval |

### 13.2. Android API, hardware và manifest

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-011 | Device không có BLE feature | HARDWARE_UNAVAILABLE |
| CAP-012 | BLE feature optional trong manifest | App vẫn được cài, fallback hiện |
| CAP-013 | BLE feature required | Google Play filtering được review |
| CAP-014 | Bluetooth radio tắt | SYSTEM_DISABLED, không báo unsupported hardware |
| CAP-015 | Adapter trả null | Adapter unavailable, không crash |
| CAP-016 | Android API dưới feature introduction | Legacy path hoặc fallback |
| CAP-017 | targetSdk đổi và permission semantics thay | Manifest/runtime tests được cập nhật |
| CAP-018 | API cần permission nhưng chỉ khai manifest | Operation bị chặn cho đến khi runtime grant |
| CAP-019 | PackageManager feature query false | Không gọi native API yêu cầu feature đó |
| CAP-020 | API-level guard thiếu trên thiết bị cũ | Test phát hiện crash, release FAIL |

### 13.3. iOS API, device và framework state

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-021 | iOS thấp hơn API introduction | Fallback qua #available |
| CAP-022 | Framework có API nhưng hardware không hỗ trợ | HARDWARE_UNAVAILABLE |
| CAP-023 | Core Bluetooth central poweredOff | SYSTEM_DISABLED |
| CAP-024 | Core Bluetooth unauthorized | NOT_AUTHORIZED |
| CAP-025 | Core Bluetooth unsupported | Feature unavailable, UI fallback |
| CAP-026 | Camera device có nhưng format không hỗ trợ | Chọn format khác hoặc fallback |
| CAP-027 | AR configuration không support device | Không khởi tạo session giả |
| CAP-028 | Biometric policy không thể evaluate | Password/device credential fallback theo policy |
| CAP-029 | Usage description thiếu | Build/runtime release test bắt lỗi |
| CAP-030 | API chỉ có trên simulator/SDK preview | Không claim device support |

### 13.4. Permission, privacy và configuration

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-031 | Android permission granted | Native operation được phép tiếp tục |
| CAP-032 | Android permission denied | UX giải thích/fallback, không loop prompt |
| CAP-033 | Android one-time permission hết hạn | Re-check và dừng operation an toàn |
| CAP-034 | Android permission revoke trong khi đang scan | Dừng/cleanup, state đổi |
| CAP-035 | iOS authorization not determined | Request đúng ngữ cảnh |
| CAP-036 | iOS authorization denied/restricted | Fallback, không lặp prompt |
| CAP-037 | Info.plist usage description sai/missing | Release gate FAIL |
| CAP-038 | Entitlement thiếu hoặc provisioning không chứa | Signing/integration FAIL, không giả READY |
| CAP-039 | MDM/policy chặn sensor | RESTRICTED_BY_POLICY |
| CAP-040 | Plugin thu telemetry ngoài mô tả | Privacy/security review BLOCKER |

### 13.5. Flutter plugin, channel và native interop

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-041 | Plugin chỉ có Android implementation | iOS trả BRIDGE_UNAVAILABLE/fallback |
| CAP-042 | Platform channel method name mismatch | Typed integration test fail sớm |
| CAP-043 | Pigeon generated API stale | CI Codegen diff/test phát hiện |
| CAP-044 | Channel handler chạy blocking trên UI thread | Performance test bắt jank/ANR |
| CAP-045 | EventChannel listener không cancel | Leak/duplicate events bị phát hiện |
| CAP-046 | Plugin gọi native method trên background isolate chưa đăng ký | Integration test fail rõ |
| CAP-047 | FFI memory lifetime sai | Sanitizer/device test phát hiện crash/leak |
| CAP-048 | JNIgen binding dùng class/ABI không có ở target | Build matrix fail |
| CAP-049 | Plugin đăng ký thiếu trên release build | Release integration test phát hiện |
| CAP-050 | Plugin binary cũ, Dart API mới | Version handshake/fail graceful |

### 13.6. React Native native modules/components

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-051 | TurboModule spec thiếu native implementation Android | Codegen/build gate fail |
| CAP-052 | TurboModule spec thiếu iOS implementation | Codegen/build gate fail |
| CAP-053 | Codegen output stale sau đổi spec | CI regenerate/compare |
| CAP-054 | Legacy module không tương thích New Architecture | Upgrade/interop/port decision documented |
| CAP-055 | Fabric component unmount nhưng native view còn giữ resource | Lifecycle cleanup test pass |
| CAP-056 | Event emitter không remove listener | No duplicate/leak sau remount |
| CAP-057 | .ios/.android module import sai | Platform-specific build test fail |
| CAP-058 | JS reload khi native operation đang chạy | Recovery state rõ, không orphan |
| CAP-059 | Native callback gọi JS sau runtime destroyed | Safe cancellation/guard |
| CAP-060 | JS promise chờ background task vô hạn | Operation ID/reconciliation thay thế |

### 13.7. Kotlin Multiplatform

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-061 | Common code import Android framework | Compile/common source-set test fail |
| CAP-062 | expect không có actual cho target | Compiler/build fail sớm |
| CAP-063 | actual signature/package mismatch | Compiler catches mismatch |
| CAP-064 | iOS device target build được nhưng simulator target thiếu | CI iOS simulator build fail |
| CAP-065 | iOS Swift-only API không expose qua interop | Swift wrapper/entry point documented |
| CAP-066 | Common interface không thể fake | Testability/design review fail |
| CAP-067 | DI cung cấp implementation sai platform | Platform integration test fail |
| CAP-068 | expect/actual class Beta migration risk | Version/risk documented |
| CAP-069 | Shared library chỉ hỗ trợ Android | iOS adapter/fallback explicitly scoped |
| CAP-070 | Native implementation có error semantics khác | Common contract giữ platform reason codes |

### 13.8. Lifecycle, background, async và reliability

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-071 | App background khi scan/upload | Behavior đúng platform policy |
| CAP-072 | Android process killed giữa BLE connection | Reconnect/recovery theo requirement |
| CAP-073 | iOS app suspended khi background | Không giả code vẫn chạy liên tục |
| CAP-074 | iOS BGTask bị expiration | Cleanup/checkpoint, reschedule hợp lệ |
| CAP-075 | Permission revoked khi stream active | Stop và emit state change |
| CAP-076 | Native event đến sau khi user stop | Event cũ bị ignore/correlate đúng session |
| CAP-077 | Event rate vượt consumer speed | Backpressure/coalescing policy hoạt động |
| CAP-078 | Device radio off/on liên tục | State machine không tạo duplicate session |
| CAP-079 | Main thread blocked bởi native sync call | ANR/jank test fail |
| CAP-080 | Reconnect sau offline/reboot | Retry bounded, no resource leak |

### 13.9. Data, security, account và fallback

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-081 | User từ chối BLE nhưng nhập QR thủ công | Cùng business outcome |
| CAP-082 | BLE scan và nhập tay cùng tạo một item | Operation idempotency tránh duplicate |
| CAP-083 | Account A logout, B login khi native session còn | A's peripheral/data không leak |
| CAP-084 | Bridge nhận payload sai type/oversized | Validate và reject an toàn |
| CAP-085 | Native error chứa PII/device data | Redaction trước log/analytics |
| CAP-086 | Biometric success nhưng server challenge invalid | Không grant access |
| CAP-087 | Sensor data cache sau permission revoke | Data access dừng theo policy |
| CAP-088 | Local outbox operation đã commit nhưng ACK mất | Reconcile same operation ID |
| CAP-089 | Fallback path thiếu authorization check | Security review FAIL |
| CAP-090 | Plugin gửi dữ liệu tới endpoint vendor ngoài scope | Privacy review BLOCKER |

### 13.10. Release, compatibility và monitoring

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| CAP-091 | Debug build PASS nhưng minified release fail | Release smoke test bắt lỗi |
| CAP-092 | AAR/XCFramework thiếu architecture slice | CI packaging check fail |
| CAP-093 | iOS entitlement khác provisioning profile | Signing test fail |
| CAP-094 | Android manifest merge thêm permission ngoài ý muốn | Manifest audit fail |
| CAP-095 | OS beta/preview update thay API behavior | Compatibility canary/owner |
| CAP-096 | Plugin không có maintainer/release plan | Risk acceptance hoặc replace |
| CAP-097 | Unsupported device trong pilot | Fallback + capability metrics |
| CAP-098 | Crash/ANR tăng theo OS/device | Segmented alert và rollback |
| CAP-099 | Native bridge version mismatch | Feature disables safely, app vẫn mở |
| CAP-100 | Release closure | ADR, device matrix, test evidence, support owner và rollback plan đầy đủ |

## 14. Thực hành: sáu tình huống độc lập về API và device capability

### 14.1. Quy ước và phạm vi

Sáu nhánh **A–F độc lập hoàn toàn**. Không cộng số plugin nhánh A vào thiết bị nhánh B, không dùng CI minutes nhánh E để tính tỷ lệ thiết bị nhánh C. Tất cả dữ liệu, build IDs, tỷ lệ, score và thời gian là **giả định để luyện**, không phải benchmark thị trường hoặc yêu cầu chính thức của Apple/Google.

Quy ước:

```text
Rate (%) = matching numerator / matching denominator × 100%.
Score coverage (%) = points achieved / maximum points × 100%.
Sequential critical path = sum of all required lane durations.
Parallel critical path = longest independent lane + shared work.
UNKNOWN is not PASS and is not automatically N/A.
```

### 14.2. Nhánh A — Đánh giá plugin BLE theo scorecard và blocker

Một plugin scanner được đánh giá theo **8 tiêu chí đồng trọng số 0–3**, tối đa **24 điểm**:

| Tiêu chí | Điểm | Evidence |
|---|---:|---|
| API coverage cho scan/connect/events | 3 | Đủ foreground scan/connect và data events |
| Android implementation | 3 | Build/test trên Android versions mục tiêu |
| iOS implementation | 1 | Chỉ scan foreground; connection state chưa đầy đủ |
| Permission handling | 2 | Có request/check, nhưng chưa cover revoke trong stream |
| Background lifecycle | 0 | Không có support cho requirement scanner phải tiếp tục khi app background |
| Architecture/toolchain | 2 | Tương thích Flutter/Gradle hiện tại, cần patch iOS build |
| Tests/examples | 2 | Unit/example có, chưa có physical device matrix |
| Maintenance/security | 2 | Có release gần đây, chưa có SLA và security advisory policy rõ |

Product brief yêu cầu:

- Android **và iOS** đều phải hỗ trợ kết nối scanner khi người dùng chuyển app.
- Phải xử lý permission revoke, process death/recovery và duplicate scan events.
- Fallback QR/nhập mã chỉ là phương án dự phòng; không đáp ứng yêu cầu chính của nhóm vận hành liên tục.
- Chưa có phê duyệt giảm scope.

Câu hỏi:

1. Tổng điểm plugin trên 24 và tỷ lệ score coverage?
2. Có bao nhiêu tiêu chí đạt mức 3?
3. Tiêu chí nào là blocker so với product brief?
4. Plugin có được release production dù score coverage trên 50% không?
5. Chọn fork, native adapter hay defer? Nêu evidence cần có trước khi chọn.
6. Nếu product bỏ yêu cầu background ở iOS bằng quyết định được phê duyệt, blocker nào vẫn còn?
7. Tại sao một plugin có API scan/connect không chứng minh lifecycle đáp ứng?
8. Những test/device evidence nào cần bổ sung?

### 14.3. Nhánh B — Tính tỷ lệ capability-ready theo từng lớp

Một pilot giả định có **1.000 thiết bị Android mục tiêu**. Các nhóm là tập lồng nhau, mỗi bước chỉ xét các thiết bị vượt bước trước:

| Bước | Thiết bị còn lại |
|---|---:|
| Tổng thiết bị mục tiêu | 1.000 |
| OS/API version đủ hỗ trợ | 900 |
| Có phần cứng BLE | 810 |
| Plugin/native bridge đúng version, load thành công | 780 |
| Permission cần thiết đã granted | 624 |
| Bluetooth bật, adapter/runtime state sẵn sàng | 561 |

Mỗi bước có số liệu verified; không có UNKNOWN trong nhánh B. Nếu một thiết bị rớt ở bước nào, nó không tiếp tục vào mẫu số của bước sau.

Câu hỏi:

1. Tỷ lệ OS/API-ready trên tổng thiết bị?
2. Tỷ lệ có BLE hardware trên nhóm OS/API-ready?
3. Tỷ lệ bridge-ready trên nhóm có hardware?
4. Permission grant rate trên nhóm bridge-ready?
5. Runtime-ready rate trên nhóm đã granted?
6. Tổng capability-ready trên 1.000 thiết bị?
7. Có được gọi 439 thiết bị còn lại là “không hỗ trợ phần cứng” không?
8. Nên hiển thị/ghi nhận reason nào cho từng nhóm bị loại?

### 14.4. Nhánh C — Android/iOS permission và runtime state

Một cohort test có **600 Android devices và 400 iOS devices**, tất cả đã xác nhận có BLE hardware và API nền tảng phù hợp. Các nhóm permission/runtime không chồng lấn theo mô tả:

**Android:**

- **180 devices** chạy Android 11 hoặc thấp hơn; **144** có location permission phù hợp với BLE scan use case, **36** bị denied.
- **420 devices** chạy Android 12 trở lên; **336** có cả BLUETOOTH_SCAN và BLUETOOTH_CONNECT, **84** thiếu ít nhất một quyền.

**iOS:**

- **340 devices** có Core Bluetooth authorization allowed; **40** denied; **20** restricted.
- Trong 340 allowed, **306** central manager poweredOn; **34** poweredOff.

Giả định các nhóm đã được kiểm tra đúng API/target/configuration và không có lỗi bridge. Các nhóm denied/restricted/poweredOff được giữ riêng, không được gọi là hardware absent.

Câu hỏi:

1. Android permission-ready là bao nhiêu thiết bị và tỷ lệ trên 600?
2. iOS authorization-allowed là bao nhiêu và tỷ lệ trên 400?
3. iOS runtime poweredOn là bao nhiêu và tỷ lệ trên nhóm allowed?
4. Tổng ready trên cả 1.000 devices?
5. Overall readiness rate?
6. Tổng số chưa ready và phân loại theo lý do?
7. Vì sao không thể gộp denied/restricted/poweredOff thành HARDWARE_UNAVAILABLE?
8. UI cần hướng dẫn user khác nhau thế nào cho denied, restricted và radio off?

### 14.5. Nhánh D — Feature parity có trọng số giữa Android và iOS

Product brief cho một phiên bản mới gồm **5 capabilities** với trọng số phản ánh giá trị nghiệp vụ, tổng **100 điểm**:

| Capability | Trọng số | Android | iOS |
|---|---:|---|---|
| QR scanning foreground | 30 | Full support | Full support |
| BLE scan/connect foreground | 25 | Full support | Full support |
| BLE continuity khi app background | 20 | Full support theo approved native design | Partial: nhận một số events, không bảo đảm continuous stream |
| AR depth measurement | 15 | Partial: chỉ một số device/configuration | Full support trong device matrix đã chọn |
| NFC write cho tag type yêu cầu | 10 | Full support trên device matrix | Unsupported trong target matrix hiện tại |

Quy ước tính: Full = 100% trọng số; Partial = 50%; Unsupported = 0%. Các trạng thái đã được xác minh trên device matrix; chưa có UNKNOWN. Product brief yêu cầu **100 điểm trên cả hai platform** trước khi công bố parity đầy đủ.

Câu hỏi:

1. Android feature coverage theo trọng số?
2. iOS feature coverage theo trọng số?
3. Chênh lệch coverage theo percentage points?
4. Capability nào tạo ra khoảng cách lớn nhất?
5. Có thể tuyên bố “feature parity 100%” không?
6. Có thể ra mắt iOS với scope giới hạn không? Cần ai phê duyệt và cách công bố?
7. Vì sao không nên tạo một API chung giả định background BLE giống nhau?
8. Đề xuất cách chia platform-specific implementation và shared business logic.

### 14.6. Nhánh E — Critical path kiểm thử PoC

CI/release validation có thời gian **giả định**:

```text
Common capability fixture + build preflight:       5 phút

Three independent validation lanes:
  Android OS/permission/device integration:        18 phút
  iOS API/entitlement/device integration:          22 phút
  Vendor scanner firmware/physical lab test:       30 phút

After all lanes complete:
  Cross-platform offline/idempotency audit:          8 phút
  Security/privacy review sign-off:                  6 phút
  Release approval and artifact check:               4 phút
```

Khi có đủ runners/lab reviewers, ba lanes độc lập chạy song song. Nếu chỉ có một runner/reviewer và ba lanes phải chạy tuần tự, các bước chung không đổi. Sau đó team tối ưu vendor lab lane từ **30 xuống 20 phút**, không thay các lane khác.

Câu hỏi:

1. Wall-clock khi ba lanes song song?
2. Wall-clock khi ba lanes tuần tự?
3. Song song tiết kiệm bao nhiêu phút và tỷ lệ so với tuần tự?
4. Lane nào là critical path ban đầu?
5. Sau tối ưu vendor lab lane, wall-clock song song còn bao nhiêu?
6. Tiết kiệm bao nhiêu phút so với pipeline song song ban đầu?
7. Có được bỏ physical lab test nếu emulator/Simulator PASS không?
8. Nếu offline/idempotency audit FAIL, có được release vì ba lanes PASS không?

### 14.7. Nhánh F — Offline operation, process death và idempotency

Một thiết bị Android/iOS có **500 logical scan/upload operations**, mỗi operation có stable ID:

- **360** đã có server ACK và local status SYNCED.
- **80** đã commit ở backend nhưng app bị kill trước khi nhận ACK; local vẫn PENDING.
- **60** chưa được backend commit; local PENDING.
- User đổi framework screen và app bị background/terminated. Khi resume, app cần reconcile 80 lost ACK bằng **cùng operation IDs**, sau đó gửi 60 operation chưa commit.

Implementation đúng dùng backend idempotency theo `(accountId, operationId)`. Implementation lỗi tạo **80 operation IDs mới** cho 80 operations đã commit nhưng ACK mất; backend không nhận ra là cùng operation và chấp nhận duplicate.

Câu hỏi:

1. Trước recovery, local SYNCED/PENDING/TOTAL?
2. Backend đã commit bao nhiêu unique logical operations?
3. Sau reconcile 80 lost ACK (trước khi gửi 60 mới), local state thế nào?
4. Sau recovery đúng, backend unique operations và local SYNCED/PENDING?
5. Với implementation lỗi, backend record count là bao nhiêu và duplicate count?
6. Có được xóa 140 PENDING khi app bị kill không?
7. Những invariant nào phải giữ qua process death/framework bridge restart?
8. Nêu test cho logout/login, network retry, plugin update và account ownership.

### 14.8. Hồ sơ học viên cần nộp

1. Capability brief cho một API mới hoặc device feature có target Android/iOS.
2. Platform/device matrix gồm API version, hardware, permission, configuration, lifecycle và fallback.
3. Plugin scorecard có blocker review, source evidence, dependency/version/security assessment.
4. Một native bridge contract có status, events, errors, cancellation và versioning.
5. Ví dụ Android runtime feature/permission check và iOS availability/authorization check.
6. Flutter, React Native hoặc Kotlin Multiplatform integration plan; có native path riêng cho target thiếu plugin.
7. Test matrix trên simulator và physical devices, negative permission/background cases.
8. Đáp án A–F độc lập có công thức, denominator, đơn vị và release decision.

## 15. Đáp án và tự đối chiếu sáu nhánh

### 15.1. Nhánh A — 15/24 điểm nhưng có blocker

```text
Score:
  API coverage                3
  Android implementation     3
  iOS implementation         1
  Permission handling        2
  Background lifecycle       0
  Architecture/toolchain     2
  Tests/examples             2
  Maintenance/security       2
                            --
  Total                     15 / 24

Score coverage:
  15 / 24 × 100 = 62.5%.

Criteria at full score 3:
  API coverage and Android implementation = 2 criteria.
```

**Không release production** dù score coverage là 62,5%, vì:

- iOS implementation chưa đủ connection state để đáp ứng yêu cầu connect.
- Background lifecycle score 0, trong khi requirement bắt buộc tiếp tục khi app background trên cả hai platform.
- Permission revoke chưa được xử lý đầy đủ trong stream.
- Chưa có physical device matrix để chứng minh peripheral thật.

Nếu product phê duyệt bỏ yêu cầu background iOS, blocker đó được thay đổi scope nhưng **iOS connection state, permission revoke và physical-device validation vẫn phải đạt**. Chọn native adapter/port để hoàn thiện hai nền tảng hoặc defer đến khi plugin có release hỗ trợ; fork chỉ hợp lý nếu source/license cho phép và có owner maintain. API scan/connect không chứng minh lifecycle vì việc kết nối có thể bị OS suspend, process kill, permission revoke hoặc peripheral disconnect.

### 15.2. Nhánh B — 561/1.000 thiết bị capability-ready

```text
OS/API-ready:
  900 / 1,000 × 100 = 90.00%.

BLE hardware among OS/API-ready:
  810 / 900 × 100 = 90.00%.

Bridge-ready among hardware-ready:
  780 / 810 × 100 ≈ 96.30%.

Permission grant among bridge-ready:
  624 / 780 × 100 = 80.00%.

Runtime-ready among permission-granted:
  561 / 624 × 100 ≈ 89.90%.

Overall capability-ready:
  561 / 1,000 × 100 = 56.10%.
```

Các nhóm rớt theo từng bước:

| Lý do đầu tiên không đạt | Số thiết bị |
|---|---:|
| OS/API không hỗ trợ | 1.000 - 900 = 100 |
| Không có BLE hardware | 900 - 810 = 90 |
| Bridge không sẵn sàng | 810 - 780 = 30 |
| Permission chưa granted | 780 - 624 = 156 |
| Bluetooth/runtime state chưa ready | 624 - 561 = 63 |
| **Tổng chưa ready** | **439** |

Không thể gọi 439 thiết bị là “không hỗ trợ phần cứng”: chỉ 90 thiết bị được xác định thiếu BLE hardware. Các nhóm khác lần lượt là OS/API, bridge, permission và runtime state. UI/telemetry cần ghi đúng reason để đội sản phẩm biết nên nâng OS, cập nhật app, xin quyền, hướng dẫn bật Bluetooth hay dùng fallback.

### 15.3. Nhánh C — 786/1.000 thiết bị ready

```text
Android permission-ready:
  144 older OS + 336 newer OS = 480.
  480 / 600 × 100 = 80.00%.

iOS authorization allowed:
  340 / 400 × 100 = 85.00%.

iOS poweredOn among authorized:
  306 / 340 × 100 = 90.00%.

Total ready:
  Android 480 + iOS 306 = 786 devices.

Overall readiness:
  786 / 1,000 × 100 = 78.60%.

Not ready:
  1,000 - 786 = 214 devices.
```

Phân loại 214 chưa ready:

| Lý do | Số thiết bị |
|---|---:|
| Android location permission denied trên OS cũ | 36 |
| Android thiếu ít nhất một BLE runtime permission trên OS mới | 84 |
| iOS authorization denied | 40 |
| iOS authorization restricted | 20 |
| iOS Bluetooth powered off | 34 |
| **Tổng** | **214** |

Không gộp các nhóm thành HARDWARE_UNAVAILABLE vì tất cả thiết bị trong đề đã xác nhận có BLE hardware/API. Denied cần giải thích/quy trình Settings; restricted có thể do policy và không phải lúc nào user tự bật được; poweredOff cần hướng dẫn bật Bluetooth. Khi quyền hoặc runtime state đổi, capability cần được kiểm lại.

### 15.4. Nhánh D — Android 92,5 điểm, iOS 80 điểm

```text
Android:
  QR foreground            30 × 100% = 30
  BLE foreground           25 × 100% = 25
  BLE background           20 × 100% = 20
  AR depth                 15 ×  50% =  7.5
  NFC write                10 × 100% = 10
                                      ----
  Android weighted score                 92.5 / 100.

iOS:
  QR foreground            30 × 100% = 30
  BLE foreground           25 × 100% = 25
  BLE background           20 ×  50% = 10
  AR depth                 15 × 100% = 15
  NFC write                10 ×   0% =  0
                                      ----
  iOS weighted score                     80 / 100.

Coverage gap:
  92.5 - 80 = 12.5 percentage points.
```

Khoảng cách lớn nhất là **BLE background** (chênh 10 điểm) và **NFC write** (chênh 10 điểm), cùng lớn nhất; AR depth chênh 7,5 điểm. Không thể tuyên bố parity 100%. Có thể ra mắt iOS scope giới hạn **chỉ khi product owner phê duyệt**, ghi rõ NFC write không hỗ trợ và background BLE chỉ nhận một số event, cập nhật support matrix/marketing, cung cấp fallback và không gán status giả. Shared business logic có thể dùng chung; BLE background/NFC/AR cần adapter/native behavior riêng.

### 15.5. Nhánh E — Song song 53 phút, tuần tự 93 phút

```text
Common preflight = 5 min.

Parallel lanes:
  max(Android 18, iOS 22, Vendor lab 30) = 30 min.

Trailing shared work:
  Offline/idempotency audit 8
  Security/privacy review 6
  Release approval/artifact check 4
  Total trailing = 18 min.

Parallel wall-clock:
  5 + 30 + 18 = 53 min.

Sequential wall-clock:
  5 + (18 + 22 + 30) + 18 = 93 min.

Savings:
  93 - 53 = 40 min.
  40 / 93 × 100 ≈ 43.01%.
```

Critical lane ban đầu là vendor physical lab **30 phút**. Sau khi tối ưu còn 20 phút, lane dài nhất trở thành iOS **22 phút**:

```text
New parallel wall-clock:
  5 + max(18, 22, 20) + 18 = 45 min.

Saved vs original parallel:
  53 - 45 = 8 min.
```

Không bỏ physical lab test vì emulator/Simulator không chứng minh RF range, peripheral firmware, pairing và real hardware lifecycle. Nếu offline/idempotency audit FAIL, không release dù ba lanes pass; audit là gate chung bảo vệ dữ liệu nghiệp vụ.

### 15.6. Nhánh F — 500 logical operations, implementation lỗi tạo 80 duplicates

```text
Before recovery:
  Local SYNCED  = 360.
  Local PENDING = 80 + 60 = 140.
  Local TOTAL   = 500.

Backend already committed:
  360 acknowledged + 80 ACK-lost = 440 unique operations.

After reconciling 80 ACK-lost operations:
  Local SYNCED  = 360 + 80 = 440.
  Local PENDING = 60.
  Backend unique = 440.

After sending/committing 60 never-committed operations:
  Local SYNCED  = 500.
  Local PENDING = 0.
  Backend unique = 500.

Wrong implementation with 80 new operation IDs:
  Backend records = 500 + 80 = 580.
  Duplicate logical operations = 80.
```

Không được xóa 140 PENDING khi app bị kill: 80 đã commit nhưng ACK mất và 60 chưa commit. Invariants cần giữ:

- account/session owner;
- stable operation ID/idempotency key;
- scanner payload/receipt ID và timestamp gốc;
- data checksum/validation result;
- authorization/permission state;
- native session lifecycle và reconciliation status.

Test logout/login A→B, network retry, plugin upgrade/bridge mismatch, process death trước/sau backend commit, account ownership, permission revoke và duplicate callback. Recovery phải dùng **cùng operation ID** để backend trả lại kết quả đã commit thay vì tạo record mới.

### 15.7. Mười hai nhận định đúng/sai

1. “API compile được đồng nghĩa thiết bị có hardware.” — **Sai**.
2. “minSdk và compileSdk có cùng ý nghĩa.” — **Sai**.
3. “Manifest permission đồng nghĩa user đã grant runtime permission.” — **Sai**.
4. “uses-feature required=false có thể giữ app cài được trên thiết bị thiếu feature nếu có fallback.” — **Đúng**.
5. “Flutter Pigeon typed schema tự tạo native implementation cho Android/iOS.” — **Sai**.
6. “React Native TurboModule cần Codegen/spec và native implementation.” — **Đúng**.
7. “Kotlin Multiplatform có thể dùng common interface với platform-specific implementations.” — **Đúng**.
8. “Core Bluetooth central poweredOn chứng minh peripheral scanner đang ở gần.” — **Sai**.
9. “Android WorkManager và iOS BGProcessingTask có thể coi là cùng một scheduler.” — **Sai**.
10. “Một native API cần permission nên phải xin quyền ngay khi app launch.” — **Sai**.
11. “Simulator PASS có thể thay mọi physical-device test cho BLE/NFC.” — **Sai**.
12. “ACK bị mất sau server commit phải retry cùng operation ID.” — **Đúng**.

## 16. Anti-patterns khi tích hợp API mới hoặc tính năng thiết bị

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| API compile được nên coi runtime luôn có | Crash trên OS thấp | Runtime availability guard |
| Compile SDK mới bị nhầm với min OS | Nâng yêu cầu thiết bị không cần thiết | Tách compile/target/min/deployment |
| Có API nghĩa là có hardware | Call thất bại trên thiết bị thiếu sensor | Runtime feature detection |
| Có hardware nghĩa là radio/service đang bật | Feature không thể khởi động | Query runtime state |
| Khai permission nghĩa là user đã grant | SecurityException/access denied | Check runtime authorization |
| Request mọi permission khi app launch | User từ chối, privacy risk | Request in context |
| Gộp denied và unsupported thành một trạng thái | UX hướng dẫn sai | Typed capability states |
| Đặt feature required=true vì plugin cần | Google Play lọc thiết bị có fallback | Khai optional khi đúng nghiệp vụ |
| Dùng neverForLocation dù có suy ra vị trí | Permission declaration sai | Khai theo mục đích thực |
| Thiếu Info.plist usage description | API có thể crash | Release configuration gate |
| Thêm mọi entitlement “cho chắc” | Signing/policy/privacy risk | Least privilege |
| Plugin README nói hỗ trợ hai platform | Có thể thiếu native implementation | Kiểm source/build/tests mỗi target |
| Chọn plugin chỉ theo sao/downloads | Bỏ qua lifecycle/version/security | Scorecard + PoC |
| Không kiểm transitive vendor SDK | Data collection/licensing bất ngờ | Dependency/privacy audit |
| Plugin cũ chạy được debug nên release cũng được | Minification/signing/ABI fail | Signed release smoke test |
| Bỏ qua React Native New Architecture | Native module/codegen mismatch | Verify TurboModule/Fabric support |
| Dùng legacy module mà không có migration plan | Upgrade risk | Interop assessment/port plan |
| Dùng FFI chỉ vì được quảng cáo nhanh | Memory/threading errors | Benchmark đúng bottleneck |
| Dùng method channel cho video/frame streaming lớn | Serialization/latency/memory cost | Native view/FFI/stream design phù hợp |
| Expose native objects qua bridge | Lifetime/ownership coupling | DTO + native handle registry |
| Chạy native scan/parsing trên main thread | Jank/ANR | Background queue/coroutines |
| Không có cancellation | Native resource leak | Explicit stop/dispose |
| Không unsubscribe event listener | Duplicate events/memory leak | Lifecycle-bound subscription |
| Native callback đến sau stop vẫn ghi dữ liệu | Stale operation | Session ID/generation guard |
| Chỉ test simulator | Bỏ sót BLE/NFC/sensor/secure hardware | Physical device matrix |
| Dùng model name làm nguồn truth duy nhất | Hardware variants bị bỏ qua | Framework capability APIs |
| Cache READY vĩnh viễn | Permission/radio state đã đổi | Re-check trước operation |
| Coi iOS background như Android service | App bị suspend, event mất | Platform-specific lifecycle |
| Dùng WorkManager làm continuous sensor stream | Task bị defer/interrupt | Chọn đúng background API |
| Coi BGProcessingTask chạy theo giờ chính xác | Hành vi không bảo đảm | System-scheduled expectations |
| JS promise được coi là background guarantee | JS runtime bị kill | Native/persistent operation state |
| Không lưu operation ID trước side effect | Retry tạo duplicate | Durable ID + idempotency |
| Retry bằng ID mới sau ACK mất | Backend nhận duplicate | Reconcile same operation ID |
| Permission state chỉ kiểm ở UI | Native call bypass/revoke race | Native side re-check |
| Raw native error text thành public API | OS/version/localization changes | Stable reason codes |
| Không phân biệt API unsupported và bridge unavailable | Hướng điều tra sai | Status taxonomy |
| Common abstraction ép hai platform giống hệt | Mất semantics/capability | Capability-based contract |
| Chia sẻ code bằng mọi giá | Platform exceptions khó bảo trì | Shared domain, native edges |
| Chỉ có happy-path PoC | Failure states không biết | Negative/lifecycle/fallback tests |
| Không test permission revoke giữa operation | Crash/leak/data loss | Revocation integration test |
| Không test process death | Session/outbox mất | Recovery test |
| Không test firmware/vendor variants | Kết nối chập chờn production | Device/firmware matrix |
| Không ghi API introduction version | Guard sai | Official API reference |
| Dùng preview API cho P0 không fallback | Breaking change | Risk approval/feature defer |
| Dùng private API/reflection | App review/security risk | Public supported APIs |
| Không kiểm provisioning/entitlements | Device build/signing fail | Signed artifact verification |
| Không kiểm manifest merge | Permission/feature declarations bất ngờ | Inspect merged manifest |
| Không kiểm architecture slices | Simulator/device linker fail | Validate AAR/XCFramework binaries |
| Không kiểm plugin license/SLA | Không được dùng hoặc không support | Legal/vendor review |
| Bỏ qua privacy manifests/data safety | Disclosure sai | SDK data-flow inventory |
| Ghi scan/location payload vào logs | PII/location leakage | Redaction/data minimization |
| Fallback tự bỏ authorization | Quyền truy cập bị hạ | Same security policy across paths |
| Fallback báo SYNCED dù chỉ local | Data state sai | Pending vs server-ACK states |
| Tắt feature flag xóa pending operations | Mất dữ liệu | Preserve outbox and reconcile |
| Không có rollback owner | Incident kéo dài | Named owner/runbook |
| Chỉ đo crash toàn app | Không biết platform/device segment | Capability-specific observability |
| Coi 0 event là unsupported | Có thể là permission/data outage | Separate capability and telemetry |
| Không ghi UNKNOWN | Báo cáo support matrix sai | Unknown remains visible |

### 16.1. Ba điều không được đánh đổi

1. **Data integrity:** native bridge retry không tạo duplicate; operation/account identity không đổi.
2. **Privacy/security:** không vượt quyền, không log raw sensor/private data, không bypass entitlement.
3. **User control:** request permission đúng ngữ cảnh, có fallback và không ép bật hardware/system setting.

Một feature có tỷ lệ thiết bị hỗ trợ cao nhưng vi phạm một trong ba điều trên vẫn **không đạt release gate**.

## 17. Chín runbook chẩn đoán integration failures

### 17.1. Runbook A — API mới không tồn tại trên một số thiết bị

**Triệu chứng:** app crash hoặc trả lỗi “method not found” trên OS cũ dù build/QA máy developer thành công.

1. Thu thập app build, OS version/API level, device model, framework/plugin version.
2. Kiểm API introduction version từ official reference của đúng symbol.
3. Kiểm compile SDK, minSdk/targetSdk hoặc iOS deployment target.
4. Tìm mọi call site thiếu API-level/availability guard.
5. Kiểm fallback path có cùng business result hoặc status unsupported rõ.
6. Chạy trên thiết bị ở dưới/đúng/trên introduction version.
7. Nếu native bridge thiếu implementation, trả BRIDGE_UNAVAILABLE và disable feature an toàn.
8. Ghi compatibility matrix và quyết định có nâng minimum OS hay không.

Không khắc phục bằng cách nâng minSdk/deployment target toàn app trước khi tính số thiết bị bị loại và fallback.

### 17.2. Runbook B — Thiết bị không có phần cứng hoặc capability thực tế

**Triệu chứng:** API tồn tại, permission đã cấp nhưng không tìm thấy scanner/sensor.

- Kiểm framework feature query/manager state, không dựa tên model.
- Kiểm firmware, service UUID, protocol, pairing và radio state.
- Phân biệt hardware absent, powered off, peripheral out of range và unsupported profile.
- Test trên device thật, vendor firmware variants và môi trường RF.
- Cập nhật capability reason và fallback QR/manual.
- Nếu hardware bắt buộc, kiểm khai báo required/filtering và product support scope.

Không hiển thị “bật quyền” nếu thực tế thiết bị không có BLE radio.

### 17.3. Runbook C — Permission bị denied/revoked hoặc usage description thiếu

**Triệu chứng:** scanner hoạt động lúc đầu nhưng thất bại sau khi user thay Settings, hoặc iOS app crash khi truy cập protected API.

1. Kiểm permission status ngay trước operation.
2. Kiểm Android manifest + target SDK + runtime permission request/rationale.
3. Kiểm iOS usage description, capability/entitlement/provisioning.
4. Kiểm user đã denied/restricted/limited/one-time/revoked.
5. Dừng native stream/cleanup handles khi authorization mất.
6. Giải thích quyền và cung cấp Settings/fallback khi hợp lệ.
7. Thêm regression test revoke trong khi operation đang chạy.

Không lặp permission prompt hoặc tự bật system service khi user chưa đồng ý.

### 17.4. Runbook D — Plugin không build hoặc không hoạt động trên một target

**Triệu chứng:** Flutter plugin có Dart API nhưng iOS registration thiếu; React Native TurboModule Codegen fail; KMP iOS target không link framework.

- Xác định chính xác framework/plugin/native toolchain versions.
- Kiểm platform source files và generated bindings.
- Kiểm Gradle/AGP/Kotlin/NDK, Xcode/Swift/SPM/CocoaPods, binary slices.
- Kiểm New Architecture/Codegen/interoperability.
- Build minimal example app trên từng target.
- Chọn upgrade, patch/fork, native adapter hoặc disable feature theo scope.
- Thêm CI build/test cho cả Android/iOS và signed release artifact.

Không chấp nhận “chỉ iOS build fail” như một warning nếu app công bố support iOS.

### 17.5. Runbook E — Native bridge không nhận event hoặc deadlock

**Triệu chứng:** scan bắt đầu nhưng UI không nhận event, callback đến trễ, app treo hoặc event bị lặp.

1. Log operation/session ID, timestamps, thread/queue và platform reason code (không log payload nhạy cảm).
2. Kiểm method/event channel names và schema versions.
3. Kiểm callback thread/main-thread constraints.
4. Kiểm event listener đăng ký/unregister, cancellation và lifecycle.
5. Kiểm serialization/backpressure và payload size.
6. Kiểm native handle ownership và stale callbacks sau stop.
7. Reproduce với event burst, app background/resume và runtime reload.
8. Thêm tests cho start→events→stop→restart.

### 17.6. Runbook F — Background event mất sau app switch/termination

**Triệu chứng:** BLE hoặc upload chỉ chạy khi app foreground, nhưng product yêu cầu tiếp tục khi background.

- Xác định requirement có thật sự cần continuous background hay chỉ deferred sync.
- Android: chọn WorkManager, foreground service, Companion Device API/PendingIntent scan theo use case.
- iOS: kiểm BGTaskScheduler/Core Bluetooth background modes/state restoration và OS limits.
- Kiểm capability/permissions/usage/notification requirements.
- Test screen lock, app switch, process kill, reboot, battery saver/low power.
- Lưu operation/session state bền vững, hỗ trợ recovery/reconcile.
- Nếu OS không bảo đảm behavior, điều chỉnh product contract/fallback thay vì hứa chạy liên tục.

### 17.7. Runbook G — Retry tạo duplicate hoặc mất operation

**Triệu chứng:** sau network timeout/app kill, backend có hai bản ghi cùng mã phiếu hoặc local báo SYNCED sai.

1. So local outbox, operation ID và backend commit receipt.
2. Xác định request đã commit nhưng ACK mất hay chưa commit.
3. Retry cùng account + operation ID/idempotency key.
4. Không tạo ID mới chỉ vì app không nhận callback.
5. Reconcile server status trước khi gửi lại.
6. Kiểm plugin/native callback có thể emit duplicate events không.
7. Thêm process death, offline retry, logout/login tests.

Không xóa toàn bộ outbox để sửa duplicate; cần audit và khôi phục records đúng.

### 17.8. Runbook H — Privacy, entitlement hoặc signing không đạt

**Triệu chứng:** app store reject, runtime protected API fail, hoặc plugin gửi dữ liệu ngoài scope.

- Kiểm Info.plist purpose strings, Android permission declarations và target SDK.
- Kiểm entitlements, provisioning profile, signing và background capabilities.
- Kiểm privacy manifests/SDK disclosures/data safety và vendor SDK endpoints.
- Kiểm permission được request in context và user có fallback.
- Redact logs/analytics; kiểm crash reports và native diagnostics.
- Xác định SDK/plugin version gây ra data collection/entitlement behavior.
- Tắt hoặc thay dependency nếu không thể đáp ứng policy/security.

Không sửa bằng cách xin mọi permission hoặc khai entitlement rộng hơn cần thiết.

### 17.9. Runbook I — API/OS update làm regression

**Triệu chứng:** sau nâng OS/Xcode/Android target/plugin version, API behavior hoặc permission flow đổi.

1. Ghi phiên bản OS/SDK/framework/plugin trước và sau.
2. Đọc release notes/deprecation/migration guide chính thức.
3. Chạy compatibility matrix, API-level/availability tests và physical-device cases.
4. Kiểm merged manifest, Info.plist, entitlements, ABI và Codegen output.
5. So capability-ready/error/fallback metrics theo platform/device.
6. Nếu ảnh hưởng P0, tắt rollout feature hoặc phát hành hotfix phù hợp.
7. Cập nhật support matrix, ADR và regression tests.

### 17.10. Mẫu incident report

```text
Incident: CAP-INC-EXAMPLE-044
Feature: BLE warehouse scanner
Platform: Android + iOS
App/framework/plugin versions: record exact builds
Device/OS/firmware: record test and affected matrix
Symptom: capability READY but scan events missing after background.

Evidence:
  permission/configuration snapshot
  native manager/adapter state
  bridge session ID + lifecycle timestamps
  background mode/service configuration
  vendor peripheral firmware/protocol
  synthetic event sequence and server operation IDs

Containment:
  disable only affected feature path if necessary;
  preserve offline outbox and manual/QR fallback.

Resolution:
  native lifecycle fix or approved product-scope change;
  physical-device regression, privacy review and rollout gate.

Status: INVESTIGATING until all acceptance evidence passes.
```

Đây là mẫu giả định; không đưa raw location, Bluetooth identifiers, health data, camera images hoặc account tokens thật vào ticket công khai.

## 18. Checklist 80 điểm trước khi phát hành API/device feature

Checklist dùng cho **một feature, một build candidate, danh sách platform/OS/device và phạm vi người dùng cụ thể**. Mỗi mục đánh dấu PASS/FAIL/UNKNOWN/N/A có lý do, evidence, owner và version. Không lấy tỷ lệ PASS chung để che hard blocker về security, data integrity hoặc quyền truy cập.

### 18.1. Business requirement và capability scope

1. [ ] User/business outcome được mô tả bằng hành động cụ thể.
2. [ ] Target Android/iOS, OS floor, device families được xác định.
3. [ ] Hardware/protocol/vendor/firmware requirements được ghi rõ.
4. [ ] Foreground/background/continuous execution requirement được phân biệt.
5. [ ] Data sensitivity, retention, account owner và server flow được xác định.
6. [ ] Feature được phân loại P0/P1/optional và có owner.
7. [ ] Fallback/unsupported UX đã được thiết kế trước PoC.
8. [ ] Support scope và giới hạn không được quảng bá quá mức.

### 18.2. API và version compatibility

9. [ ] API introduction/deprecation/availability được tra official docs.
10. [ ] Android compileSdk/targetSdk/minSdk đã được phân biệt.
11. [ ] iOS SDK/deployment target/#available guard đã được xác định.
12. [ ] Compile-time symbol check không bị nhầm với runtime availability.
13. [ ] API preview/beta/private status được đánh giá và phê duyệt rủi ro.
14. [ ] Legacy path/fallback hoạt động trên OS floor.
15. [ ] Plugin/native dependency versions tương thích toolchain.
16. [ ] Release notes/migration/deprecation impact được lưu evidence.

### 18.3. Hardware và device matrix

17. [ ] Hardware feature được query bằng framework API phù hợp.
18. [ ] Không dùng model-name allowlist làm nguồn sự thật duy nhất.
19. [ ] Hardware absent khác runtime service disabled.
20. [ ] BLE/NFC/camera/sensor protocol/format được xác minh trên device thật.
21. [ ] Vendor/model/firmware variants được ghi trong matrix.
22. [ ] Simulator limitations được mô tả.
23. [ ] P0 capability có physical-device test trên đại diện fleet.
24. [ ] Unsupported hardware có fallback và reason code đúng.

### 18.4. Permission, privacy và system configuration

25. [ ] Android manifest permission/uses-feature đúng use case.
26. [ ] Runtime permission request diễn ra in context, có rationale/fallback.
27. [ ] iOS Info.plist usage description đúng mục đích và đầy đủ.
28. [ ] Entitlements/capabilities/provisioning profile được kiểm.
29. [ ] Permission denied/restricted/limited/one-time/revoked được test.
30. [ ] Background mode/foreground service được khai đúng và tối thiểu.
31. [ ] Plugin/vendor data collection và transitive dependencies được review.
32. [ ] Privacy disclosure/SDK manifest/data safety/consent phù hợp policy.

### 18.5. Framework/plugin support

33. [ ] Plugin có native implementation cho mọi platform target.
34. [ ] Plugin support API coverage đúng business requirement.
35. [ ] Flutter Pigeon/channel/FFI/JNI path có version/threading contract.
36. [ ] React Native TurboModule/Fabric/Codegen/New Architecture compatibility được kiểm.
37. [ ] KMP common/platform source sets và iOS interop được kiểm.
38. [ ] Plugin maintenance, license, security advisories và support owner rõ.
39. [ ] Binary dependencies có ABI/device/simulator slices đúng.
40. [ ] Có example app/test/CI evidence và source review khi cần.

### 18.6. Native bridge contract

41. [ ] Capability status phân biệt unsupported/permission/hardware/runtime/config.
42. [ ] Request/response/event schemas được typed và versioned.
43. [ ] Error codes ổn định, có platform reason code/diagnostic reference.
44. [ ] Async operations có timeout và cancellation.
45. [ ] Event listeners/native handles được cleanup theo lifecycle.
46. [ ] Thread/main-thread/background queue rules được tuân thủ.
47. [ ] Payload validation/size limits/backpressure có policy.
48. [ ] Bridge mismatch/plugin missing không làm crash toàn app.

### 18.7. Lifecycle, background và reliability

49. [ ] Foreground/inactive/background/suspended/terminated states được test.
50. [ ] Android background API đúng loại WorkManager/foreground/companion use case.
51. [ ] iOS BGTask/CoreBluetooth/CoreLocation behavior đúng framework contract.
52. [ ] Process death/relaunch/session restoration có kế hoạch.
53. [ ] Permission/radio state được re-check trước operation.
54. [ ] Disconnect/timeout/retry/reconnect có giới hạn và backoff.
55. [ ] Battery/thermal/memory/network impact được đo phù hợp.
56. [ ] OS không bảo đảm continuous execution thì product/fallback nói rõ.

### 18.8. Data integrity, security và fallback

57. [ ] Stable operation IDs/idempotency keys được ghi bền vững.
58. [ ] Lost ACK/retry không tạo duplicate backend operations.
59. [ ] Account/session ownership được kiểm ở native và server boundary.
60. [ ] Native errors/logs không chứa PII/sensitive sensor payload.
61. [ ] Fallback giữ business invariants và authorization rules.
62. [ ] Offline outbox không bị xóa khi feature/bridge disabled.
63. [ ] Secure storage/attestation/biometric semantics đúng threat model.
64. [ ] Security/privacy review không có blocker.

### 18.9. Test, CI và release artifact

65. [ ] Unit/domain tests có fake capability providers.
66. [ ] Native host tests chạy trên Android/iOS.
67. [ ] Permission negative/revoke tests đã chạy.
68. [ ] Background/process death/recovery tests đã chạy.
69. [ ] Physical hardware/firmware tests có evidence.
70. [ ] Debug và signed/minified release builds đều được kiểm.
71. [ ] Manifest merge, Info.plist, entitlements và ABI packaging được audit.
72. [ ] Simulator PASS không thay physical-device test cho sensor-specific P0.

### 18.10. Rollout, monitoring và ownership

73. [ ] ADR ghi options, evidence, trade-offs và revisit trigger.
74. [ ] Feature rollout flag khác runtime capability flag.
75. [ ] Unsupported/denied/bridge errors có segmented metrics.
76. [ ] Crash/ANR/disconnect/event-loss/data-duplicate alerts có owner.
77. [ ] Rollback/fallback không xóa pending data hoặc bypass permissions.
78. [ ] Support team có device/OS/plugin compatibility matrix.
79. [ ] Có owner bảo trì native adapter/plugin qua OS/framework upgrades.
80. [ ] Release sign-off lưu build, versions, test evidence và unresolved UNKNOWN.

### 18.11. Hard blockers không được bù bằng score

- App crash khi OS không có API hoặc plugin native implementation thiếu.
- Permission/entitlement bị bypass hoặc request vượt mục đích.
- Sensor/location/health/private data bị gửi/log ngoài scope.
- Account A có thể truy cập native session/data của B.
- Retry làm duplicate hoặc mất operation đã commit.
- P0 feature không có fallback trên platform/device đã công bố support.
- Signed release artifact không chứa binary/capability cần thiết.

Nếu có một hard blocker, release cần **FAIL/NO-GO** cho phạm vi bị ảnh hưởng, dù các mục checklist khác PASS.

## 19. Tài liệu kỹ thuật chính thức

Các nguồn dưới đây được đối chiếu khi soạn ngày **15/12/2026**. Trước khi triển khai, kiểm version cụ thể của SDK/framework/plugin, OS, target/deployment settings và store policy. Tài liệu thay đổi theo phiên bản; các code samples trong bài là ví dụ giáo dục, không phải dự án đã build.

| Chủ đề | Nguồn |
|---|---|
| Android API-level/min SDK | [Android — uses-sdk element](https://developer.android.com/guide/topics/manifest/uses-sdk-element) |
| Android hardware feature declaration/filtering | [Android — uses-feature element](https://developer.android.com/guide/topics/manifest/uses-feature-element) |
| Android runtime permissions | [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting) |
| Android Bluetooth permissions/target SDK | [Android — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions) |
| Android hardware feature detection | [PackageManager.hasSystemFeature](https://developer.android.com/reference/android/content/pm/PackageManager#hasSystemFeature(java.lang.String)) |
| Android background task choice | [Android — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks) |
| Android BLE background communication | [Android — Communicate in the background](https://developer.android.com/develop/connectivity/bluetooth/ble/background) |
| Flutter platform channels | [Flutter — Write platform-specific code](https://docs.flutter.dev/platform-integration/platform-channels) |
| Flutter Pigeon | [Flutter — Pigeon](https://docs.flutter.dev/interop/pigeon) |
| Flutter native interop/FFI/JNI | [Flutter — Native interop](https://docs.flutter.dev/interop) |
| React Native native APIs | [React Native — Native Platform](https://reactnative.dev/docs/native-platform) |
| React Native Turbo Native Modules | [React Native — Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction) |
| React Native platform-specific files | [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code) |
| Kotlin Multiplatform platform APIs | [Kotlin — Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html) |
| Kotlin expect/actual | [Kotlin — Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html) |
| Swift API availability | [Swift — Availability conditions](https://docs.swift.org/swift-book/ReferenceManual/Statements.html) |
| Apple protected resources | [Apple — Protected resources](https://developer.apple.com/documentation/bundleresources/protected-resources) |
| Apple Core Bluetooth | [Apple — CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager) |
| Apple Bluetooth authorization | [Apple — CBManagerAuthorization](https://developer.apple.com/documentation/corebluetooth/cbmanagerauthorization) |
| Apple hardware/sensors | [Apple — Device sensors](https://developer.apple.com/documentation/technologyoverviews/device-sensors) |
| Apple background execution | [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks) |
| Apple scheduled background tasks | [Apple — Using background tasks](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app) |
| Apple long-running work | [Apple — Performing long-running tasks](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados) |

### 19.1. Những câu hỏi cần tra lại khi nâng version

1. API symbol đã được introduced/deprecated/renamed chưa?
2. minSdk/deployment target có còn phù hợp fleet?
3. target SDK mới có thay permission/foreground/background requirements?
4. Flutter plugin có cập nhật Pigeon/native interop/ABI không?
5. React Native library có hỗ trợ New Architecture và Codegen version mới?
6. Kotlin Multiplatform source sets/Swift interop có thay đổi?
7. iOS entitlement/usage descriptions hoặc Android manifest merge có đổi?
8. Vendor firmware/SDK có protocol/security update?
9. OS background policies có thay đổi?
10. Privacy disclosures/SDK manifests/store policy có yêu cầu mới?

### 19.2. Khi dùng giải pháp đa nền tảng khác

Nguyên tắc vẫn giữ:

- **Flutter:** plugin/Pigeon/platform channel/FFI chỉ là boundary; native API, permissions và lifecycle vẫn là Android/iOS.
- **React Native:** TurboModule/Fabric/Codegen đưa native API vào JS runtime; không thay thế OS feature checks.
- **Kotlin Multiplatform:** common logic/interface có thể chia sẻ, native source sets vẫn cần implement/verify từng platform.
- **Các framework khác:** tìm adapter/plugin tương đương, nhưng giữ capability contract, permission, fallback, idempotency và test matrix độc lập framework.

Đừng chọn framework chỉ vì có package tên giống feature; đánh giá **API semantics, device support, lifecycle, permission, maintenance và fallback** trên đúng target.

## 20. Kết luận

**Kiểm tra khả năng truy cập API mới hoặc tính năng đặc thù thiết bị** là một quy trình kiểm chứng nhiều lớp. Trước khi chọn plugin hay viết native bridge, đội phải xác định **API có trên OS nào, phần cứng nào hỗ trợ, quyền/capability nào cần, lifecycle/background nào được bảo đảm và phiên bản framework nào có implementation thật**. Android cần kiểm min/target/compile SDK, API-level guards, feature declarations và runtime permissions; iOS cần deployment target, availability checks, Info.plist, entitlements, authorization và framework state.

Flutter platform channels/Pigeon/FFIgen/JNIgen, React Native Turbo Native Modules/Fabric/Codegen và Kotlin Multiplatform expect/actual đều có cách đưa native APIs vào code chia sẻ. Tuy vậy, **bridge chỉ chuyển lời gọi và dữ liệu; nó không tạo ra phần cứng, permission, entitlement hoặc thời gian chạy nền mà hệ điều hành không cung cấp**. Một abstraction chung nên chuẩn hóa business outcomes và errors, đồng thời giữ platform-specific semantics bên trong adapter.

Để release an toàn, hãy làm capability brief và PoC trên **thiết bị thật**, kiểm permission negative cases, process death/background, bridge cancellation, data integrity, privacy và signed release artifacts. Khi một capability không có, hãy trả reason chính xác và fallback bảo toàn nghiệp vụ. Khi API/plugin chưa đủ evidence, ghi UNKNOWN hoặc hoãn scope thay vì tuyên bố support.

**Điểm cần nhớ:** **Một tính năng đa nền tảng chỉ thực sự được hỗ trợ khi từng nền tảng có API và implementation phù hợp, thiết bị đáp ứng capability, người dùng/cấu hình cho phép, lifecycle được xử lý và dữ liệu vẫn đúng sau lỗi hoặc khôi phục.** Tỷ lệ code dùng chung không quan trọng bằng khả năng chứng minh toàn bộ chuỗi đó trên Android và iOS.
