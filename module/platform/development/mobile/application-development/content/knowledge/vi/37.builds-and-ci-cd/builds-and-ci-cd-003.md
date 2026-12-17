# Build iOS bằng công cụ Xcode và scheme được quản lý rõ

## Bối cảnh và mục tiêu học tập

Nhóm phát triển ứng dụng **Kho Di Động** cho Android và iOS. Phiên bản iOS viết bằng Swift, dùng SwiftUI và một số màn UIKit, có cơ sở dữ liệu ngoại tuyến, tác vụ đồng bộ nền và một **Share Extension** nhận PDF từ ứng dụng khác. Nhóm có ba nhu cầu thường gặp:

- Lập trình viên mở Xcode, bấm **Run** trên iPhone Simulator và kiểm tra thay đổi.
- CI chạy unit/UI tests cho nhánh chính, tạo báo cáo lỗi có thể tái hiện.
- Người phụ trách phát hành tạo **archive có ký hợp lệ**, giữ dSYM rồi xuất gói phân phối tới kênh được phép.

Một ngày, máy của lập trình viên chạy thành công nhưng CI báo **“scheme not found”**. Lần khác, UI test chạy với app dùng staging server còn archive lại lấy nhầm cùng staging configuration. Có lần bản `.ipa` được xuất nhưng thiếu provisioning profile của extension; bản khác nhận lỗi upload vì build number trùng. Những sự cố này không giải quyết bằng lời khuyên chung “Clean Build Folder và thử lại”. Chúng phát sinh từ việc **không mô hình hóa rõ Xcode project, target, scheme, configuration, destination, signing và artifact lineage**.

Bài học thuộc chương **Build và CI/CD** trong module **MOBILE_APPLICATION_DEVELOPMENT**, chuyên thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm trực tiếp là **build iOS bằng Xcode và quản lý scheme rõ ràng**. Không có ghi chú đặc biệt bổ sung; tên app, Bundle ID, Team ID, phiên bản, certificate và các con số dưới đây là **dữ liệu minh họa**, không mô tả một dự án đang chạy.

Sau bài, bạn có thể:

1. Phân biệt **Xcode project/workspace, targets, build configurations, schemes, destinations, build phases, build settings và signing assets**.
2. Tạo **shared schemes** mà mọi máy và CI nhìn thấy; kiểm tra cấu hình của các action **Build, Run, Test, Profile, Analyze, Archive**.
3. Chạy `xcodebuild` để **list, showdestinations, resolve packages, build simulator, test, archive và exportArchive**, đồng thời hiểu mục đích từng tham số.
4. Thiết kế cấu hình **Debug, Release, Staging/Production** tránh trộn API endpoints, app identifiers, entitlements, secrets hoặc test fixtures.
5. Quản lý **Xcode/SDK/Swift toolchain, Package.resolved, CI runner, DerivedData, xcresult, xcarchive, IPA, dSYM** và provenance để tái lập build.
6. Phân biệt **automatic/manual signing**, certificate, provisioning profile, Apple Team, App ID, bundle identifiers và từng extension target.
7. Tổ chức CI/CD theo các cổng **compile → unit tests → UI tests → archive → export → kiểm ký → phân phối**; không tự động upload bản chưa được phê duyệt.
8. Chẩn đoán lỗi `scheme not shared`, duplicate resources, `No profiles for…`, signing/entitlement mismatch, missing destination, package-resolution conflict, simulator flakes và lỗi archive/export.
9. Thiết kế test matrix, bài thực hành định lượng và release checklist với kết luận **dựa trên artifact và log thật**, không phải “máy tôi chạy được”.

**Thông điệp chính:** **Xcode scheme là bản hợp đồng về những gì được build, chạy, test, profile và archive.** CI phải thực thi đúng hợp đồng đã version-control, không suy đoán project mặc định hoặc thay đổi âm thầm signing/configuration để vượt qua lỗi.

## 1. Sơ đồ khái niệm của một bản build iOS

### 1.1. Một dự án mẫu

Giả định nhóm có:

```text
Warehouse.xcworkspace
  Warehouse.xcodeproj
    Target: WarehouseApp          (iOS app)
    Target: WarehouseShare        (Share Extension)
    Target: WarehouseUnitTests    (unit tests)
    Target: WarehouseUITests      (UI tests)

Shared schemes:
    Warehouse-Dev
    Warehouse-Staging
    Warehouse-Release

Build configurations:
    Debug
    Release
    Staging             (optional, explicitly defined)
```

Đây là **mô hình học tập**, không phải cấu trúc file được tạo trong lượt viết bài. Nếu app không có extension, bỏ target đó; nếu có widget, notification service extension hoặc app clips, cần xem mỗi target là **sản phẩm riêng có Bundle ID và entitlement/signing tương ứng**.

### 1.2. Bản đồ từ source đến artifact

```mermaid
flowchart TD
    SCM["Git: source, xcodeproj, shared schemes, Package.resolved"] --> TOOL["Pinned Xcode / SDK / Swift toolchain"]
    TOOL --> WS["Workspace / project"]
    WS --> SCHEME["Selected shared scheme + action"]
    SCHEME --> TARGET["Targets + build dependency graph"]
    TARGET --> CONFIG["Build configuration + xcconfig"]
    CONFIG --> DEST["Destination SDK / architecture"]
    DEST --> SIGN["Signing identities + provisioning / entitlements"]
    SIGN --> RUN["Simulator/device build or XCTest"]
    SIGN --> ARC["Device archive: .xcarchive + dSYMs"]
    ARC --> EXP["Export options + signing policy"]
    EXP --> IPA["Signed .ipa or distribution artifact"]
    RUN --> TEST[".xcresult + test metrics"]
    TEST --> GATE["Quality/security release gates"]
    IPA --> GATE
    GATE --> DIST["Approved distribution channel"]
```

**Không phải mọi nhánh đều cần code signing như nhau.** Simulator build/test có thể không dùng provisioning như bản archive cài trên iPhone; còn export cho TestFlight/App Store/Ad Hoc/Enterprise lại có profile và quyền tài khoản khác nhau. Sơ đồ thể hiện các **mối phụ thuộc khái niệm** chứ không buộc mọi build đi qua cùng một bộ chứng chỉ.

### 1.3. Project và workspace khác nhau

| Khái niệm | Chứa gì? | Trường hợp dùng |
|---|---|---|
| **`.xcodeproj`** | Targets, project build settings, build phases, references, scheme metadata | App đơn giản có thể build trực tiếp bằng `-project` |
| **`.xcworkspace`** | Gom một hoặc nhiều projects, cách Xcode mở workspace | Dùng `-workspace` khi CI cần workspace, ví dụ nhiều project hoặc dependency integration |
| **Target** | Sản phẩm có source/resources, build settings, output | App, framework, Share Extension, unit/UI test bundle |
| **Scheme** | Chọn targets và cấu hình các action Run/Test/Profile/Analyze/Archive | Cửa vào tường minh cho developer/CI |
| **Configuration** | Tập build settings như Debug/Release/Staging | Compilation, optimization, bundle ID, API environment theo policy |
| **Destination** | Nền tảng, simulator/device cụ thể hoặc generic destination | Quyết định build/test cho SDK và kiến trúc phù hợp |
| **DerivedData** | Intermediate build products/index/cache | Không là release artifact được phát hành |
| **`.xcarchive`** | Bản archive và metadata, app, dSYM nếu tạo | Đầu vào phân phối/export |
| **`.xcresult`** | Test/build result bundle | Điều tra tests và upload CI artifacts |

Không đưa `-project` và `-workspace` đồng thời như thể chúng là cùng một đối tượng. **Chọn đúng input mà nhóm đã xác nhận**, tránh CI build thiếu targets vì chỉ trỏ vào project trong khi mở workspace mới có dependency integration.

### 1.4. Target và scheme không phải một

**Target** mô tả *sản phẩm cần build*. **Scheme** mô tả *quy trình của các action* sẽ dùng một hoặc nhiều targets. Một app target có thể dùng **ba schemes** cho Dev, Staging, Release, với bundle ID/endpoints/signing policy khác; hoặc một scheme build app cùng các dependencies/test bundles.

Một scheme được quản lý rõ không đồng nghĩa tạo hàng chục schemes tùy tiện. Cần tên thể hiện **đối tượng, môi trường và mục đích** khi thật sự khác; giữ tối thiểu số biến độc lập để CI và developer không chọn nhầm.

### 1.5. Build configuration khác runtime environment

`Debug` thường giúp debug/simulator: tối ưu hóa khác, khả năng kiểm tra dễ hơn. `Release` thường dùng compiler tối ưu và cấu hình gần bản phát hành. `Staging` là **tên tùy nhóm tự tạo**, không có sẵn ở mọi project.

**Không có quy luật** “scheme Release tự chuyển server sang production”: điều này chỉ đúng khi build settings/config files/launch arguments được team cấu hình. Một file API URL được hard-code hoặc một script CI override có thể khiến archive Release kết nối sai server.

### 1.6. Đích build và sản phẩm

| Destination | Bản build hướng tới | Không được suy |
|---|---|---|
| **iOS Simulator cụ thể** | Chạy/tests trên runtime simulator đã cài | Không chứng minh chạy trên máy thật |
| **Generic iOS Simulator** | Có thể build cho simulator mà không chọn một instance test | Không chạy UI tests nếu không có simulator cụ thể |
| **Generic iOS device** | Thường dùng để archive cho iOS device distribution | Không tự chứng minh provisioning/export thành công |
| **Physical iPhone** | Device build/debug/test phù hợp signing/OS | Không tự là App Store-ready archive |
| **Mac/Catalyst/vOS/watchOS** | Platform riêng nếu target hỗ trợ | Không được thay `generic/platform=iOS` cho app iPhone |

### 1.7. Bốn artifact dễ nhầm

```text
DerivedData/Build/Products/...        Intermediate output
TestResults/TestRun.xcresult           Test evidence
Artifacts/Warehouse.xcarchive         Archive for signing/export
Artifacts/Export/Warehouse.ipa         Exported distributable
```

Một file `.ipa` có thể tồn tại nhưng **không hợp lệ cho kênh phân phối dự kiến**. Cần kiểm bundle IDs, embedded profiles/entitlements, Team/signature, archive provenance và store validation. Một green compile trên Simulator **không bảo đảm** archive extension cho device đúng.

## 2. Scheme: hợp đồng quản lý hành động Xcode

### 2.1. Scheme gồm những action nào?

| Action | Mục đích | Kiểm soát cần xác định |
|---|---|---|
| **Build** | Build dependencies/targets | Targets và thứ tự, explicit dependencies |
| **Run** | Launch app và gắn debugger nếu chọn | Executable, Debug config, launch arguments/env variables |
| **Test** | Build/chạy XCTest targets | Test bundles, test plan, configuration, parallelization |
| **Profile** | Chạy app với Instruments | Build config thường giống Release, symbols/instruments |
| **Analyze** | Static analyzer | Target/config |
| **Archive** | Tạo archive phân phối | Release config, device destination, signing |

**Mỗi action có thể dùng build configuration riêng.** Ví dụ Run/Test dùng Debug nhưng Archive dùng Release. Kiểm scheme thực tế trước khi chẩn đoán “Archive lấy nhầm staging”; đừng chỉ nhìn tên scheme.

### 2.2. Shared scheme và user scheme

Xcode cho phép scheme riêng theo user và scheme **Shared**. CI trên máy khác **không nhất thiết nhìn thấy scheme chưa được share/version-control**. Với các schemes CI cần:

1. Trong Xcode chọn **Product → Scheme → Manage Schemes** (tên menu có thể khác theo version).
2. Chọn scheme và đánh dấu **Shared**.
3. Xác nhận file `.xcscheme` thuộc phần **`xcshareddata/xcschemes`** của project/workspace thích hợp đã vào version control.
4. Build agent checkout repository phải thấy đúng scheme bằng `xcodebuild -list`.
5. Review diff scheme khi action/test plan/config bị thay đổi.

Scheme riêng nằm trong phần `xcuserdata` thường phụ thuộc người dùng/máy và không phải hợp đồng build CI đáng tin cậy. Không commit đại trà file local user state chỉ để giải quyết scheme not found.

### 2.3. Địa điểm shared scheme thường gặp

```text
Warehouse.xcodeproj/
    xcshareddata/
        xcschemes/
            Warehouse-Dev.xcscheme
            Warehouse-Staging.xcscheme
            Warehouse-Release.xcscheme

Warehouse.xcworkspace/
    xcshareddata/
        xcschemes/
            Workspace-Level-Scheme.xcscheme  (nếu được tạo ở workspace)
```

Sơ đồ trên là **minh họa đường dẫn**, không phải mọi project phải có cả hai nơi. Điều quan trọng là scheme **được share và checked in ở đúng nơi Xcode thực sự tạo**, build máy sạch nhận ra giống máy người phát triển.

### 2.4. Scheme name không phải secret hoặc policy enforcement

Đặt tên `Warehouse-Release` giúp nhìn đúng action, nhưng không chứng minh:

- Archive action thật sự chọn `Release`.
- Bundle ID là bản chính thức.
- API endpoint là production.
- Signing team/provisioning profiles khớp.
- Không còn debug entitlements.
- Unit/UI test targets được đưa vào Test action.

Vì vậy CI có **preflight kiểm scheme/config/build settings** chứ không tin tên. Một scheme tên `Production` nhưng build bằng Debug là lỗi cấu hình cần chặn trước archive.

### 2.5. Mẫu hợp đồng ba schemes

| Scheme | Run | Test | Profile | Archive | Mục đích |
|---|---|---|---|---|---|
| **Warehouse-Dev** | Debug | Debug unit/UI | Release-like nếu thiết lập | Không dùng để phát hành | Dev feedback |
| **Warehouse-Staging** | Staging/Debug theo thiết kế | Staging tests | Staging/Release-like | Staging profile khi cần nội bộ | QA với backend thử nghiệm |
| **Warehouse-Release** | Release khi cần kiểm | Test release-focused nếu có | Release | **Release** | Candidate phát hành |

Đây là **đề xuất thiết kế**, không phải quy tắc bắt buộc Xcode. Một dự án nhỏ có thể dùng hai schemes với release action riêng. Mỗi scheme nên ghi **owner, môi trường, test plan, signing policy và supported CI commands**; cấu trúc ít nhưng nhất quán thường tốt hơn hàng chục schemes có nội dung gần giống.

### 2.6. Sơ đồ lựa chọn action

```mermaid
flowchart LR
    DEV["Developer selects Warehouse-Dev"] --> RUN["Run / Test on Simulator"]
    CI["CI selects explicit shared scheme"] --> TEST["Test action + xcresult"]
    REL["Release owner selects Warehouse-Release"] --> PRE["Validate settings + signing"]
    PRE --> ARCH["Archive action, Release config"]
    ARCH --> EXPORT["Export per approved method"]
    TEST --> GATE{"Tests & correctness gates pass?"}
    EXPORT --> GATE
    GATE -->|"Yes"| SHIP["Publish with approval"]
    GATE -->|"No"| STOP["Block release, preserve artifacts"]
```

### 2.7. Những gì cần code review khi thay scheme

- Scheme được **Shared** và lưu vào Git.
- Test action có đúng unit/UI test targets hoặc test plan.
- Archive action không dùng Debug/staging config nhầm.
- Run action không đính kèm production secrets/debug flags khó nhìn.
- Build action không vô tình bỏ app extension.
- Scheme/test plan không hard-code thiết bị của một nhân viên.
- Khi thay app target name, các scheme references vẫn hợp lệ.
- CI command sử dụng scheme name khớp, kể cả chữ hoa/chữ thường.

## 3. Build settings, configurations và file xcconfig

### 3.1. Phân lớp của một cấu hình build

Xcode cho phép settings ở nhiều cấp: project, target, configuration, `.xcconfig`, các giá trị inherited và những overrides được phép khi gọi `xcodebuild`. Một setting hiệu lực có thể khác điều thấy ở file gốc vì target override hoặc CI command-line override.

```text
Project-level defaults
    -> Target-level settings
        -> Configuration-specific settings
            -> xcconfig relationships / inherited settings
                -> Explicit CI overrides where intentionally allowed
                    -> Effective build settings for one scheme/action
```

Đây là **mô hình khái niệm**, không phải sơ đồ ưu tiên chính xác cho mọi loại setting; Xcode có quy tắc resolution và inheritance riêng. **Giá trị cuối cùng** cần kiểm bằng **Build Settings UI** hoặc `xcodebuild -showBuildSettings` với **workspace/project + scheme + configuration** đã chọn. Đừng suy một setting thắng chỉ vì file xcconfig được đọc cuối theo tên.

### 3.2. Những setting quan trọng cần quản lý

| Setting/khái niệm | Tác động | Điều phải xác nhận |
|---|---|---|
| `PRODUCT_BUNDLE_IDENTIFIER` | Danh tính target app/extension | Duy nhất, đúng flavor/provisioning |
| `MARKETING_VERSION` | Version người dùng thấy, thường tương ứng `CFBundleShortVersionString` | Thống nhất chiến lược phát hành |
| `CURRENT_PROJECT_VERSION` | Build version, thường tương ứng `CFBundleVersion` | Chính sách số build của kênh/Store |
| `SWIFT_VERSION` | Chế độ ngôn ngữ Swift cho target | Phù hợp toolchain/source |
| `SWIFT_OPTIMIZATION_LEVEL` | Optimization của Swift compiler | Debug/release consistency |
| `SWIFT_ACTIVE_COMPILATION_CONDITIONS` | Compile conditions như DEBUG/STAGING | Không lạm dụng để bypass auth |
| `IPHONEOS_DEPLOYMENT_TARGET` | Minimum iOS supported | Phù hợp API availability |
| `DEVELOPMENT_TEAM` | Apple Team ký code | Khớp signing assets và CI |
| `CODE_SIGN_STYLE` | Automatic/Manual | Không bị CI ghi đè âm thầm |
| `CODE_SIGN_ENTITLEMENTS` | Entitlements file của target | Đúng App Groups/Associated Domains/Push |
| `GENERATE_INFOPLIST_FILE` / Info.plist settings | Metadata product | Privacy usage keys, bundle values, URL schemes |
| `DEBUG_INFORMATION_FORMAT` | Debug symbols/dSYM generation | Có symbols cho crash analysis |
| `TARGETED_DEVICE_FAMILY` / supported destinations | iPhone/iPad | Không build sai device family |

**Không dùng build configuration để chứa bí mật** như refresh token, API private key hay mã người dùng. Bất kỳ chuỗi được nhúng trong app có thể bị trích xuất; backend phải giữ bí mật server và kiểm quyền.

### 3.3. Một thiết kế xcconfig đơn giản

Các file dưới đây là **mẫu nội dung được trình bày trong bài**, không phải file thật cần tạo trong workspace hiện tại:

```text
BuildConfig/
    Common.xcconfig
    Debug.xcconfig
    Staging.xcconfig
    Release.xcconfig
```

Ví dụ nội dung:

```ini
// Common.xcconfig: các cài đặt có thể dùng chung.
IPHONEOS_DEPLOYMENT_TARGET = 16.0
SWIFT_VERSION = 5.0

// Debug.xcconfig
#include "Common.xcconfig"
PRODUCT_BUNDLE_IDENTIFIER = com.example.warehouse.dev
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG

// Staging.xcconfig
#include "Common.xcconfig"
PRODUCT_BUNDLE_IDENTIFIER = com.example.warehouse.staging
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) STAGING

// Release.xcconfig
#include "Common.xcconfig"
PRODUCT_BUNDLE_IDENTIFIER = com.example.warehouse
```

Đây là đoạn **minh họa tổng hợp nhiều files**, không thể copy tất cả vào một xcconfig. Cần liên kết từng `.xcconfig` đến **configuration chính xác của project/target**. `$(inherited)` thể hiện giữ giá trị kế thừa ở setting thích hợp; không áp nó vô điều kiện cho mọi setting.

**Cẩn trọng khi thêm cấu hình mới:** tạo `Staging` ở project nhưng quên ở test/extension target, hoặc scheme Archive vẫn dùng `Staging`, có thể làm sai Bundle ID/cert/endpoint. Tạo configuration mới là thay đổi xuyên các targets, scripts, test plans và CI chứ không phải chỉ thêm một file.

### 3.4. Bundle IDs của app và extension

Ví dụ:

| Môi trường | App Bundle ID | Share Extension Bundle ID |
|---|---|---|
| Dev | `com.example.warehouse.dev` | `com.example.warehouse.dev.Share` |
| Staging | `com.example.warehouse.staging` | `com.example.warehouse.staging.Share` |
| Production | `com.example.warehouse` | `com.example.warehouse.Share` |

Extension phải phù hợp yêu cầu **embedded app extension identifiers, entitlements và signing profile** của Apple. Không giả đổi bundle ID app tự động đổi mọi extension. Nếu một flavor dùng App Groups/Associated Domains, mỗi target có quyền tương ứng phải được kiểm, kể cả provisioning profile hỗ trợ entitlement ấy.

### 3.5. Cấu hình API environment an toàn

Một app có thể chọn endpoint staging/production bằng giá trị cấu hình được đóng gói và kiểm tra lúc runtime:

```text
Warehouse-Dev:
    Build configuration: Debug
    API endpoint category: development
    Bundle ID: com.example.warehouse.dev

Warehouse-Staging:
    Build configuration: Staging
    API endpoint category: staging
    Bundle ID: com.example.warehouse.staging

Warehouse-Release:
    Build configuration: Release
    API endpoint category: production
    Bundle ID: com.example.warehouse
```

URL máy chủ không cần là secret; tuy vậy **API keys có đặc quyền** tuyệt đối không được coi là an toàn chỉ vì nhúng vào file xcconfig/Info.plist. Nếu cần cấp feature flags hoặc cấu hình động, xác minh từ backend phù hợp, có fallback an toàn khi offline và kiểm môi trường/tài khoản rõ ràng.

### 3.6. Version/build number

Ví dụ:

```text
Marketing version: 2.3.0
Build version: 142

Next candidate:
Marketing version: 2.3.0
Build version: 143
```

Để upload build mới của cùng app lên Store/TestFlight, phải tuân theo quy tắc **CFBundleVersion, CFBundleShortVersionString** do Apple áp dụng tại thời điểm upload. Tránh cùng một pipeline tạo hai archives với **cùng build number** nhưng khác commits rồi gửi nhầm kênh. Việc thiết kế number allocation theo commit/run ID cần **tính hợp lệ của định dạng và thứ tự** (không giả mọi chuỗi SHA có thể làm CFBundleVersion).

Một app extension embedded thường cần version metadata nhất quán với container app theo yêu cầu platform; kiểm trong archive. Nếu một workflow thay build number ở phút cuối, cần tạo **archive mới** với metadata/version chính xác, không sửa tay file trong IPA rồi coi signature còn hợp lệ.

### 3.7. Không lạm dụng build setting overrides từ CI

Override kiểu:

```bash
xcodebuild -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Release \
  -configuration Release \
  PRODUCT_BUNDLE_IDENTIFIER=com.example.warehouse.staging \
  build
```

**Là ví dụ cần tránh**: scheme Release nhưng bundle ID staging. Một CI job có thể build thành công về mặt compiler mà tạo binary sai identity. Nhóm nên chỉ cho CI override các setting **được định nghĩa rõ trong pipeline**, ví dụ path derived data hoặc CI build version được duyệt, sau đó xác nhận effective settings và archive metadata.

### 3.8. Build phases và script safety

Xcode target có các phases như Compile Sources, Copy Bundle Resources, Link Binary With Libraries, Embed Frameworks, Run Script. Build scripts có thể:

- Sinh file từ schema/protocol.
- Kiểm cấu hình bắt buộc.
- Chạy lint hoặc chuẩn hóa resources theo policy.

Nhưng scripts cũng có thể làm build **không tái lập** nếu đọc một file ngoài repository, tải “latest” từ mạng hoặc sửa source tracked ngay lúc compile. Tốt nhất xác định **inputs/outputs/dependencies** rõ, chạy script theo thứ tự cần thiết và không dùng script build để gửi dữ liệu hoặc log secrets. Với Xcode user script sandboxing và môi trường mới, scripts phải được cập nhật theo supported input/output rules.

### 3.9. Build-time vs runtime permissions

Chứng chỉ ký hợp lệ không thay quyền riêng tư:

- `NSCameraUsageDescription`/`NSMicrophoneUsageDescription` cần được khai nếu app dùng API tương ứng.
- Associated Domains và App Groups yêu cầu entitlements và provisioning phù hợp.
- App dùng background modes phải cấu hình capabilities/Info.plist theo use case.
- Người dùng vẫn cần **cấp quyền runtime** với API yêu cầu và app vẫn phải xử lý từ chối/thu hồi.

Một archive ký hợp lệ nhưng thiếu mục đích quyền camera có thể crash/reject khi dùng API; build success không đồng nghĩa mobile app đã sẵn sàng phát hành.

## 4. Preflight toolchain: Xcode, SDK, simulator và package resolution

### 4.1. Kiểm máy CI trước khi build

Các lệnh sau được **minh họa** cho terminal macOS của build agent; bài viết này **không thực thi chúng**:

```bash
set -euo pipefail

# Toolchain mà job đang sử dụng:
xcode-select -p
xcodebuild -version
xcodebuild -showsdks
swift --version

# Simulator runtimes và thiết bị đã cài:
xcrun simctl list devices available
```

Ghi vào build metadata: **Xcode version/build number, Swift/SDK version, macOS/runner image, selected simulator runtime, architecture và commit SHA**. Một nhãn runner kiểu `macos-latest` là **con trỏ có thể thay đổi**, không phải cách pin chính xác Xcode.

### 4.2. Chọn đúng Xcode installation

Nếu máy có nhiều bản Xcode, công cụ đang dùng có thể do `xcode-select` hoặc biến `DEVELOPER_DIR` quyết định. Ví dụ:

```bash
# Đường dẫn mẫu: thay bằng Xcode đã thực sự được cài.
export DEVELOPER_DIR="/Applications/Xcode_Example.app/Contents/Developer"
xcodebuild -version
```

**Đường dẫn Xcode_Example.app là placeholder**. Trên CI chạy phiên bản được pin/đã provision sẵn, hãy kiểm sự tồn tại và output thực trước khi tiếp tục. Không tự đổi system-wide Xcode cho người dùng hoặc runner khác khi chưa có quyền và kế hoạch.

### 4.3. Liệt kê schemes của workspace

```bash
xcodebuild -list \
  -workspace Warehouse.xcworkspace

# Trên Xcode hỗ trợ output machine-readable:
xcodebuild -list -json \
  -workspace Warehouse.xcworkspace
```

Khi không thấy `Warehouse-Release`, kiểm: scheme shared chưa? file `.xcscheme` có được commit? build agent có checkout đúng branch và workspace? Scheme tạo dưới project khác? Scheme name viết đúng dấu gạch/chữ hoa? Không sửa bằng cách bảo CI build ngẫu nhiên một scheme khác.

### 4.4. Liệt kê destinations khả dụng

```bash
xcodebuild -showdestinations \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev
```

Nếu simulator mong muốn không hiện, có thể do **runtime chưa cài, simulator unavailable, deployment target không phù hợp, platform không được scheme/target hỗ trợ**. Không hard-code tên thiết bị/OS chỉ có trên máy lập trình viên rồi kỳ vọng runner nào cũng sẵn.

### 4.5. Xem settings hiệu lực

```bash
xcodebuild -showBuildSettings \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Release \
  -configuration Release
```

Trong log, tìm các thuộc tính quan trọng (bundle IDs, Team, configuration, product type, code sign settings, deployment target). **Không công khai toàn bộ build logs** nếu môi trường đã chứa private paths, secrets hoặc biến CI nhạy cảm; nên xuất một **bản tóm tắt đã loại thông tin nhạy cảm** cho kiểm toán.

### 4.6. Pin Swift Package dependencies

Khi dùng Swift Package Manager:

- Track `Package.resolved` của workspace/project ở **vị trí Xcode thực sự sử dụng** theo cấu trúc dự án.
- Dùng phiên bản/gói được kiểm định, tránh biến dependency thành “latest” không được review.
- Để CI resolve theo lockfile; kiểm checksum/source và quyền truy cập private packages.
- Cache packages có key gắn với Xcode/Swift/package lock, nhưng đừng coi cache là nguồn sự thật.
- Không tự động bỏ qua validation của Swift Package plugins để làm pipeline xanh khi chưa đánh giá nguồn thực thi code.

Ví dụ:

```bash
xcodebuild -resolvePackageDependencies \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev
```

Swift Package resolution có thể cần network/credentials trên CI; lỗi fetch package khác lỗi compiler. **Nếu lockfile đổi ngoài dự kiến**, dừng và review dependencies thay vì silently regenerate bản mới trong release job.

### 4.7. Khi nào `Clean Build Folder` có ích?

DerivedData chứa intermediates/cache. Clean có thể giúp kiểm tra nghi vấn **stale build product** hoặc deterministic reproduction, nhưng không sửa:

- Scheme chưa share.
- Wrong package URL/locked version.
- Bundle ID sai hoặc signing entitlements mismatch.
- Provisioning profile thiếu.
- App/test logic thất bại thật.

Không xóa toàn bộ cache mỗi lần CI chạy nếu không có lý do: tăng thời gian và có thể che lỗi reproducibility. Giữ **clean verification lane định kỳ** và cache có version key rõ.

## 5. xcodebuild: build cho Simulator và thiết bị

### 5.1. Cấu trúc câu lệnh

```text
xcodebuild
    -workspace <path-to-workspace> | -project <path-to-project>
    -scheme <shared-scheme>
    -configuration <build-config>
    -destination <platform/device>
    [optional: -derivedDataPath, -resultBundlePath, -archivePath]
    <action: build | test | archive | ...>
```

Một command đáng tin phải xác định **ít nhất đối tượng dự án, scheme, action và destination phù hợp**. Với app có nhiều configs, ghi rõ `-configuration` giúp tránh phụ thuộc default. Nhưng nếu action trong scheme được định nghĩa để dùng config riêng, phải kiểm **action configuration** thay vì giả command-line override luôn là ý định đúng. Tránh ghi đè khó kiểm soát từ CLI.

### 5.2. Build cho iOS Simulator cụ thể

Giả sử CI đã liệt kê một simulator có UUID hợp lệ, ví dụ placeholder `SIMULATOR_UUID`:

```bash
set -euo pipefail

SIMULATOR_ID="SIMULATOR_UUID"   # Thay bằng UUID thật sau preflight.

xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -configuration Debug \
  -destination "platform=iOS Simulator,id=$SIMULATOR_ID" \
  -derivedDataPath "$PWD/Build/DerivedData" \
  build
```

Nếu chưa cần chạy app/test trên simulator cụ thể, có thể build với generic simulator destination (khi scheme/targets hỗ trợ):

```bash
xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -configuration Debug \
  -destination "generic/platform=iOS Simulator" \
  build
```

**Generic simulator không đồng nghĩa có một simulator đang chạy UI tests.** Với test thực thi phải dùng destination đã cài và compatible. Chọn simulator theo **định nghĩa test matrix** (iOS version, iPhone/iPad, architecture), không nhất thiết luôn chọn tên mới nhất có trên máy.

### 5.3. Build và archive cho iOS device

Để tạo archive phát hành, dùng **generic iOS device destination** phù hợp:

```bash
set -euo pipefail

mkdir -p "$PWD/Artifacts"

xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Release \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "$PWD/Artifacts/Warehouse.xcarchive" \
  archive
```

Lệnh này **chỉ minh họa command**, chưa được chạy và không đảm bảo signing/provisioning đã sẵn. Nếu scheme Archive action dùng một config khác hoặc `-configuration` override không phù hợp, preflight phải phát hiện. Khi archive chứa Share Extension, Xcode phải build/sign **app và embedded extension đúng bundle identifiers, capabilities và provisioning**.

### 5.4. Tại sao không archive bằng Simulator destination?

Simulator chạy trên một runtime/SDK riêng và không đại diện cho binary iOS device dùng phân phối. Một archive dành cho iOS distribution cần **device products, target architectures, code signing và embedded profiles** đúng. Không đặt `generic/platform=iOS Simulator` rồi cố export App Store IPA.

Mặc dù một bản device build có thể cài lên iPhone ở môi trường development, **build thành công** không tự nghĩa archive/export có đầy đủ metadata và signature để upload.

### 5.5. Build errors khác runtime errors

| Lỗi xuất hiện khi | Ví dụ | Cần làm gì? |
|---|---|---|
| **Resolve packages** | Git tag/credential/package plugin lỗi | Kiểm lockfile, repo credentials, Xcode/SPM |
| **Compile** | Swift syntax/type error, unavailable API | Sửa source, target deployment |
| **Link** | Undefined symbols, duplicate frameworks | Target dependency/ABI/link settings |
| **Copy resources/embed** | Multiple commands produce same file | Build phases/targets/resource ownership |
| **Code sign** | Provisioning/certificate mismatch | Team, Bundle ID, capabilities, keychain |
| **Launch/test** | Simulator unavailable/permissions denied | Destination, test fixture, runtime |
| **Archive** | App extension profile/entitlement missing | Signing từng product |
| **Export** | Export method/profile/team mismatch | ExportOptions & distribution policy |
| **Upload/review** | Duplicate build/version, invalid metadata | App Store Connect rules, build number |

Việc phân loại **phase thất bại** giúp không chữa signing error bằng sửa Swift code hoặc chữa simulator runtime bằng xóa xcconfig.

### 5.6. Exit code và log phải đi cùng

Xcodebuild exit status khác 0 khi job thất bại. Nhưng nếu pipeline dùng `| tee log.txt` mà shell không bật `pipefail`, exit status có thể trở thành của `tee` thay vì lệnh build, gây **CI xanh giả**. Ví dụ minh họa:

```bash
set -euo pipefail

xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -destination "generic/platform=iOS Simulator" \
  build \
  2>&1 | tee Build.log
```

Chỉ ghi log tới vùng CI artifact được phép; build output có thể chứa private paths, bundle IDs, môi trường ký hoặc dữ liệu test. Trong hệ thống thật cần **log redaction, restricted artifact access và retention policy**. Nếu runner bị kill đột ngột, file log có thể chưa flush; không dùng thiếu dòng “BUILD SUCCEEDED” làm bằng chứng duy nhất nếu exit status chưa thu được.

## 6. Test action: XCTest, UI tests và xcresult

### 6.1. Test bundles phải có mặt trong scheme

Một scheme có thể build app thành công nhưng Test action **không có test target nào**, hoặc chỉ có unit tests mà không chạy UI tests. Kiểm Xcode **Edit Scheme → Test** và Test Plans nếu dùng:

- `WarehouseUnitTests`: logic, repository, session/permissions, migrations, parsers.
- `WarehouseUITests`: điều hướng, input/focus, offline/save UX, app relaunch.
- Test plans: nhóm theo môi trường, localization, arguments, test suites hoặc configurations nếu dự án hỗ trợ.

Không dùng “CI chạy xcodebuild test và exit 0” như bằng chứng **đúng số tests được thực thi** nếu test discovery/filter đã vô tình loại hết tests. Cần kiểm summary trong `.xcresult`.

### 6.2. Chạy test trên simulator đã được xác nhận

```bash
set -euo pipefail

SIMULATOR_ID="SIMULATOR_UUID"  # Từ xcrun simctl trước đó.
mkdir -p "$PWD/TestResults"

xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -configuration Debug \
  -destination "platform=iOS Simulator,id=$SIMULATOR_ID" \
  -derivedDataPath "$PWD/Build/TestDerivedData" \
  -resultBundlePath "$PWD/TestResults/Warehouse-Run-001.xcresult" \
  test
```

**Result bundle path phải mới/không trùng với output của lần test trước**. Trong shell ví dụ, nếu `Warehouse-Run-001.xcresult` đã tồn tại, phải dùng path riêng cho run hoặc dọn có kiểm soát (không xóa artifact cần giữ). Cấu hình signing của app/test bundle và simulator phải phù hợp scheme; test action có thể cài app, chạy processes và khởi tạo fixtures.

### 6.3. Chỉ chạy một nhóm test khi điều tra

```bash
xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -destination "platform=iOS Simulator,id=$SIMULATOR_ID" \
  -only-testing:WarehouseUnitTests/ReceiptParserTests \
  test
```

Filter phải khớp **tên test target/class/method thực tế** theo XCTest tooling. Chỉ dùng filter trong giai đoạn điều tra/PR có chủ đích; **release gate phải chạy test suite được quy định**, không để `-only-testing` sót trên job archive và vô tình bỏ tests khác.

### 6.4. Build for testing và test without building

Khi muốn tách compile khỏi test execution, Xcode có các action:

```bash
# Giai đoạn A: build test products bằng scheme/destination đã chọn.
xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -destination "platform=iOS Simulator,id=$SIMULATOR_ID" \
  -derivedDataPath "$PWD/Build/TestDerivedData" \
  build-for-testing

# Giai đoạn B: dùng lại build-for-testing products và settings tương thích.
xcodebuild \
  -workspace Warehouse.xcworkspace \
  -scheme Warehouse-Dev \
  -destination "platform=iOS Simulator,id=$SIMULATOR_ID" \
  -derivedDataPath "$PWD/Build/TestDerivedData" \
  -resultBundlePath "$PWD/TestResults/WithoutBuild-001.xcresult" \
  test-without-building
```

Hai lệnh chỉ có nghĩa khi **test products/xctestrun files và destination vẫn tương thích**. Trên CI runners tách biệt, không thể giả DerivedData từ job A tự có ở job B; cần đóng gói/di chuyển đúng build-for-testing products, paths và Xcode version. Nếu không quản lý được artifact relocation, chạy một lệnh `test` có thể dễ bảo trì hơn.

### 6.5. UI test cần state và permissions ổn định

Khi chạy UI tests, phải kiểm:

1. Simulator đã cài đúng iOS runtime và được boot theo harness.
2. App được reset về dữ liệu/permissions được định nghĩa, không dùng state từ job trước.
3. Không nhập tài khoản production; dùng test tenant và mock backend/fixed fixtures.
4. Location/camera/notifications/biometrics test permissions được cấu hình khi cần.
5. Background/foreground/process death tests có **relaunch** và assert dữ liệu offline tồn tại.
6. UI test chỉ pass khi **assert thực** đã chạy, không bị skip/disable vì launch arguments.

Tăng số simulators song song có thể giảm wall-clock CI nhưng làm **CPU/RAM/I/O contention** trên macOS runner và tăng flaky tests. Cần đo throughput và fail rate, không mặc định “parallel là luôn nhanh hơn”.

### 6.6. Đọc .xcresult và test evidence

Một output `.xcresult` có thể chứa **pass/fail, logs, screenshots, test attachments** theo cấu hình XCTest và Xcode version. Khi điều tra, kết hợp:

- Test suite/test cases nào đã thực thi, skipped hoặc failed.
- Device/OS/destination, app/test bundles, Xcode version.
- Trace/stack/screenshot chỉ được giữ nếu không chứa PII.
- Failure reason có lặp lại trên cùng test fixture/OS không.
- CI job exit code và test count.

`xcresulttool` có nhiều subcommands, một số cú pháp thay đổi theo Xcode version. Trước khi script report, kiểm:

```bash
xcrun xcresulttool help
```

Không hard-code một parser riêng dựa vào nội dung văn bản `TEST SUCCEEDED`; dùng **structured result và schema của toolchain đã pin** khi có thể.

### 6.7. Unit, integration, UI và device tests kiểm các ranh giới khác nhau

| Test loại | Ví dụ | Không chứng minh |
|---|---|---|
| **Unit/domain** | Parser URL, state transitions, idempotency key | Entitlements đã được ký đúng |
| **Repository integration** | SQLite/Core Data migration, offline outbox | UI mượt trên thiết bị thật |
| **UI/E2E Simulator** | Login/logout, deep link, share flow, rotation | Camera/thermal/OS restrictions giống máy thật |
| **Physical device** | Permission changes, camera, push/background, performance | App Store upload/metadata đã pass |
| **Archive/export inspection** | Bundle IDs, signatures, dSYM | Backend logic nghiệp vụ đúng |

**Scheme Test action** phải phản ánh chiến lược tests này; các case chỉ chạy physical device hoặc account riêng cần được ghi dưới **test matrix**, không âm thầm kỳ vọng mọi XCTest đều chạy trên simulator.

### 6.8. Coverage không thay kiểm chất lượng

Code coverage cao có thể đạt mà chưa hề test **recovery sau process death, stale session, account isolation, app group entitlements, release signing**. Hãy đo coverage khi có ích nhưng thiết kế gate từ **risk & observable invariants**, không đặt mục tiêu một tỷ lệ coverage chung rồi bỏ qua đường lỗi OS.

## 7. Code signing: certificate, profile, Team và entitlements

### 7.1. Vì sao build được nhưng không archive/export được?

Compiler chỉ cần source/dependencies và môi trường build phù hợp; **phân phối iOS device** cần thêm **định danh ứng dụng, chứng chỉ ký, provisioning profile, entitlements và chính sách kênh**. Các thành phần này liên hệ nhưng không đồng nghĩa:

| Thành phần | Ý nghĩa | Ví dụ failure |
|---|---|---|
| **Apple Developer Team** | Tổ chức/tài khoản quản lý signing và capabilities | CI dùng Team khác tài khoản |
| **App Identifier / Bundle ID** | Định danh app trong hệ sinh thái Apple | App `com.example.warehouse` nhưng profile staging |
| **Signing certificate** | Chứng chỉ khóa công khai của identity ký | Certificate hết hạn/không đúng loại |
| **Private key** | Bí mật dùng tạo chữ ký gắn với certificate | CI có certificate nhưng thiếu private key |
| **Provisioning profile** | Liên kết App ID, Team, loại phân phối, capabilities và có thể device IDs | Profile không chứa entitlement App Groups |
| **Entitlements** | Quyền năng cấp cho binary theo capabilities | App Group/Associated Domains mismatch |
| **Code signature** | Chữ ký bảo đảm integrity/identity của sản phẩm | App bị sửa sau ký |
| **Export method** | Cách xuất archive cho kênh dự định | App Store profile dùng nhầm Ad Hoc |

**Private key không phải provisioning profile** và không được commit vào Git. Một file `.mobileprovision` không thay private key. Một app có extension có thể cần **provisioning phù hợp cho từng embedded app extension** với Bundle ID riêng.

### 7.2. Các kiểu phân phối thường gặp

| Mục đích | Signing/provisioning ý niệm | Chú ý |
|---|---|---|
| **Run/debug trên thiết bị** | Development signing, thiết bị/capabilities hợp lệ theo program | Có thể cần developer mode/device trust |
| **Ad Hoc** | Distribution signing và profiles gắn thiết bị được phép | Danh sách thiết bị theo program constraints |
| **TestFlight/App Store** | Distribution cho App Store Connect, upload/processing/review | Build/version, metadata, API/privacy rules |
| **Enterprise/internal** | Chỉ dành cho tổ chức đủ điều kiện và chính sách tương ứng | Không giả mọi Apple Team đều được phép |
| **Simulator** | Simulator runtime thường không cần signing như iOS device | Không chứng minh build cài được trên device |

Tên **distribution methods** trong ExportOptions và công cụ Xcode có thể đổi theo phiên bản (ví dụ tên cũ và mới cho App Store/TestFlight). Lấy danh sách hỗ trợ từ **`xcodebuild -help` của Xcode đã pin** và tài liệu Apple, không copy một ExportOptions plist cũ như chân lý vĩnh viễn.

### 7.3. Automatic signing

Với `CODE_SIGN_STYLE = Automatic`, Xcode có thể tự quản lý signing assets/profiles khi tài khoản/capabilities/quyền phù hợp. Ưu điểm: thuận tiện cho developer/nhóm nhỏ; hạn chế:

- CI headless phải có Apple account/API credentials hoặc cơ chế Xcode Cloud/managed signing phù hợp.
- Team/capabilities/signing requests có thể cần network và quyền portal.
- Bản build ở thời điểm khác có thể nhận profile cập nhật khác nếu môi trường không được kiểm.
- Không tự xử lý sai App Group/Associated Domains hoặc role provisioning.

Tham số `-allowProvisioningUpdates` cho phép `xcodebuild` thực hiện những bước provisioning được hỗ trợ khi được ủy quyền. **Không thêm flag này bừa vào mọi job để “chữa signing”**: nó có thể thay đổi trạng thái portal hoặc yêu cầu credential, và không bảo đảm có đủ quyền.

### 7.4. Manual signing

Manual signing chỉ định rõ Team, certificate và provisioning profile cho mỗi product. Ưu điểm là **kiểm soát identity được chọn** và thuận tiện cho một số pipeline ký tách biệt; đổi lại:

- Certificates/profiles có vòng đời và phải được gia hạn.
- App và extension có profiles riêng, cần cập nhật khi capabilities đổi.
- CI cần import private key/certificate vào keychain an toàn.
- Các máy không có signing assets phải vẫn có đường **simulator test không cần release signing** khi phù hợp.
- Sai tên profile/Bundle ID/team dễ gây archive/export fail.

Không đặt provisioning profiles, `.p12` hoặc password trực tiếp vào repository. Những artifacts này dù có phần public metadata vẫn nên được quản lý theo **security policy**, và signing private key cần ở secure secret store/quyền hạn tối thiểu.

### 7.5. Nhiều targets, nhiều entitlements

Ví dụ:

```text
App:
    com.example.warehouse
    Associated Domains: applinks:links.example.com
    App Groups: group.com.example.warehouse

Share Extension:
    com.example.warehouse.Share
    App Groups: group.com.example.warehouse

Tests:
    WarehouseUnitTests / WarehouseUITests
    Signing behavior follows test setup; not automatically same as app.
```

Hai products app/extension có thể cần **cùng App Group entitlement** nhưng profile của từng target vẫn phải cho phép. Không copy toàn bộ entitlements của app sang extension: extension phải nhận **quyền tối thiểu**, khác khả năng về background modes, push hoặc keychain access.

### 7.6. Signing gate trước khi archive

Một bước kiểm không làm lộ secrets cần xác nhận:

1. `Warehouse-Release` là **shared scheme** và Archive action lấy Release.
2. App Bundle ID và extension Bundle ID thuộc môi trường production.
3. Team/Code Sign Style/certificate/profile đúng phương án đã phê duyệt.
4. Entitlements capability có mặt theo từng target và provisioning cho phép.
5. Version/build number là candidate đúng, không trùng build đã upload ở kênh tương ứng.
6. Signing key còn hiệu lực và tồn tại trên **runner có quyền**.
7. CI release job không chạy trên pull request không tin cậy và không tự công khai key.
8. Archive action dùng `generic/platform=iOS`/device destination đúng.

### 7.7. Không dùng `CODE_SIGNING_ALLOWED=NO` như mẹo archive

Trong một số setup **simulator-only compile/test**, tắt signing tạm thời có thể phù hợp. Nhưng với **device archive, extension capabilities hoặc distribution**, bỏ signing để qua compile sẽ che lỗi vốn bắt buộc phải giải quyết. Không xuất bản một unsigned/debug-signed artifact rồi coi đó là App Store IPA.

### 7.8. Điều tra signing identity trên runner

Các lệnh chỉ dành cho macOS runner được ủy quyền:

```bash
# Hiển thị identities có thể dùng để code sign.
security find-identity -v -p codesigning

# Xem hướng dẫn supported signing/export options.
xcodebuild -help
```

Output của `security find-identity` có thể chứa thông tin danh tính/certificate và không nên publish công khai. **Không bao giờ in private key, .p12 password, App Store Connect API key contents hoặc keychain unlock secrets** vào CI log để debug.

### 7.9. Mẫu lỗi ký thường thấy

| Thông báo/dấu hiệu | Giả thuyết | Điều kiểm |
|---|---|---|
| No profiles for `com.example.warehouse` | Bundle ID/Team/profile sai/thiếu | Product ID, profile type, portal |
| Signing certificate not found | Identity/private key thiếu/không trust | Keychain, cert expiry, CI import |
| Provisioning doesn't include entitlement | Capability thay nhưng profile chưa cập nhật | App Groups, Associated Domains, APS |
| Embedded extension failed validation | Extension signed sai/bundle identity không khớp | Extension target config + profile |
| Automatic signing requires account | Runner không được ủy quyền | Managed signing/API credential policy |
| Simulator works, device fails | Simulator không cần device provisions | Device signing/destination |
| Archive works, export fails | Export method/profile/signingStyle khác archive | ExportOptions/team and archive contents |

Không sửa bằng cách **đổi Bundle ID tạm** cho hết lỗi nếu đó là release candidate: có thể tạo app mới, mất dữ liệu Keychain/App Groups/Universal Links hoặc không nâng cấp được bản đang cài.

## 8. Archive, export, symbols và provenance

### 8.1. Archive là đầu ra trung gian có thể kiểm

Khi `xcodebuild archive` thành công, thường có thư mục `.xcarchive` chứa **Products/Applications**, Info.plist của archive, dSYM/BCSymbolMaps nếu có trong cấu hình/SDK tương ứng. Đường dẫn chi tiết có thể thay đổi; **không giả mọi archive đều có cùng danh sách file**, đặc biệt với toolchain mới.

```text
Warehouse.xcarchive/
  Info.plist
  Products/
    Applications/
      Warehouse.app/
        Info.plist
        PlugIns/
          WarehouseShare.appex/
  dSYMs/
    Warehouse.app.dSYM/
    WarehouseShare.appex.dSYM/  (nếu được tạo)
```

Một archive không phải “file ZIP có thể sửa tay rồi tiếp tục dùng” nếu thay đổi binary, Info.plist, entitlements hoặc embedded frameworks sau khi ký; hãy **rebuild/rearchive/re-sign theo quy trình hợp lệ**.

### 8.2. Export archive bằng xcodebuild

Ví dụ:

```bash
set -euo pipefail

mkdir -p "$PWD/Artifacts/Export"

xcodebuild -exportArchive \
  -archivePath "$PWD/Artifacts/Warehouse.xcarchive" \
  -exportPath "$PWD/Artifacts/Export" \
  -exportOptionsPlist "$PWD/Config/ExportOptions.plist"
```

**ExportOptions.plist là file cấu hình bên trong dự án mẫu**, không phải file tạo ra trong lượt viết bài này. Phải dùng method theo Xcode version và kênh đã được phê duyệt. Ví dụ conceptual cho automatic signing với Xcode có hỗ trợ method tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
  <dict>
    <key>method</key>
    <string>app-store-connect</string>
    <key>signingStyle</key>
    <string>automatic</string>
    <key>teamID</key>
    <string>TEAMID1234</string>
  </dict>
</plist>
```

`TEAMID1234` là placeholder; tên `method` và các keys khác **cần kiểm `xcodebuild -help` đúng phiên bản**. Nếu archive ký manual, một số export signing settings có semantics khác hoặc bị ignore theo tooling; không giả thêm `signingStyle=automatic` sẽ chữa mọi archive. Kênh TestFlight/App Store có thể dùng upload workflow khác với chỉ `export` IPA.

### 8.3. Archive và export phải tách trách nhiệm

**Archive** chọn source/build/config/destination và tạo một candidate. **Export** chọn method/signing policy/distribution packaging dựa trên archive đó. Tách hai bước giúp:

- Giữ **một archive bất biến** có hash/commit/build number xác định.
- Kiểm QA/entitlements/dSYMs trước khi phát hành.
- Xuất cho kênh được phép mà không rebuild vô tình.
- Điều tra lỗi export riêng với compile/link errors.

Tuy nhiên nếu export method đổi loại signing hoặc App Store cần processing, phải tuân thủ chính sách Apple và tính hợp lệ của archive. **Không tự lấy một IPA được xuất cho kênh A rồi tuyên bố hợp lệ cho kênh B** nếu signing/method khác.

### 8.4. dSYM và điều tra crash sau phát hành

Release symbols là đầu vào thiết yếu để symbolicate crash reports; `dSYM` của app/framework/extension cần **match exact binary UUID**. Ví dụ tra cứu:

```bash
xcrun dwarfdump --uuid \
  "Artifacts/Warehouse.xcarchive/dSYMs/Warehouse.app.dSYM"
```

So UUID của dSYM với binary image trong crash report/archives, không dùng dSYM của bản “cùng số version” nếu build lại từ commit khác. Cần retention policy an toàn cho dSYMs và mapping/metadata tương ứng mỗi release; **không xoá hết archive sau upload** khi điều tra production crashes vẫn cần.

### 8.5. Những artifact nên lưu cho một release

| Artifact | Để làm gì? | Cần quản lý gì? |
|---|---|---|
| Git commit SHA/tag | Nguồn code tái dựng | Tránh tag bị sửa, review |
| Xcode/SDK/build environment manifest | Toolchain tái lập | Version, macOS runner |
| Scheme/configuration/destination | Build contract | Đúng shared scheme |
| Package.resolved / dependency evidence | Lock dependencies | Version/source integrity |
| xcresult | Test evidence | Access control/screenshots |
| xcarchive + dSYMs | Archive provenance/crash symbolication | Encrypted retention/access |
| ExportOptions method/policy | Kênh phân phối | Không chứa secrets |
| IPA + checksum | Distributable artifact | Không public internal builds |
| Signing metadata | Team, profile/capabilities/expiry | Không lộ private key |
| CI job/run ID + approvals | Audit trail | Owner và retention |

**Checksum SHA-256** giúp xác nhận artifact bytes không đổi khi chuyển nơi lưu trữ, nhưng **không tự xác thực publisher/nguồn gốc** nếu checksum cũng bị kẻ tấn công thay. Kết hợp access controls, signed provenance/CI attestations khi tổ chức dùng và kiểm code signature.

### 8.6. Xem metadata của archive

Các lệnh minh họa cho một archive đã tồn tại:

```bash
# Xem plist của app trong archive:
plutil -p \
  "Artifacts/Warehouse.xcarchive/Products/Applications/Warehouse.app/Info.plist"

# Xem thông tin signing (không phải mọi entitlement validation):
codesign -dv --verbose=4 \
  "Artifacts/Warehouse.xcarchive/Products/Applications/Warehouse.app"
```

Cần kiểm cả **embedded .appex** và entitlements/provisioning, không chỉ app container. Các đường dẫn và tools xuất output có thể thay đổi theo build. Không public nguyên signing metadata/log chứa thông tin nhạy cảm.

### 8.7. Không “tối ưu CI” bằng dùng lại bản IPA sai nguồn

Giả sử CI có IPA từ commit C1, nhưng code review đã merge commit C2 thay đổi quyền và migrations. Upload IPA C1 với release notes của C2 là **provenance failure**. Một candidate phải được gắn duy nhất với **source commit, scheme/config, dependency lock, Xcode/SDK, signing identity, archive hash và test result**. Các bước phân phối chỉ được nhận artifact đã qua gate của **chính candidate ấy**.

## 9. Thiết kế CI/CD cho Xcode: kiểm trước, ký sau, phát hành khi được duyệt

### 9.1. Hai luồng phải phân biệt

**Validation pipeline** trên pull request/merge:

- Checkout source và kiểm shared schemes.
- Xác định toolchain, khóa dependencies và environment test.
- Build/test với **Simulator** hoặc targeted device test agent theo khả năng.
- Thu test result, fail nếu tests quan trọng không chạy.
- Không cần release signing keys hoặc quyền upload Store.

**Release pipeline** khi code đã được phê duyệt:

- Chỉ chạy từ commit/tag/ref được tổ chức cho phép.
- Kiểm version/build number, signing/capabilities, backend rollout compatibility.
- Archive bằng Release scheme/config đã xác nhận.
- Kiểm archive, dSYM, signatures, app/extension metadata.
- Export đúng channel, kiểm checksum/provenance.
- Được người/cổng điều khiển **phê duyệt phân phối** theo policy.

**Không cấp App Store Connect API key/production signing secrets cho job chạy code từ pull request của người chưa được tin cậy.** Xcode build phases, SwiftPM plugins và scripts có thể thực thi mã khi build; vì thế chính build job là một trust boundary.

### 9.2. Sơ đồ pipeline và rollback points

```mermaid
flowchart TD
    PR["Untrusted PR / source change"] --> STATIC["Static audit: scheme, manifest, dependencies"]
    STATIC --> SIM["Simulator build + unit/UI tests"]
    SIM --> Q{"CI validation gate"}
    Q -->|"Fail"| BLOCK["Reject merge; keep redacted xcresult/logs"]
    Q -->|"Pass"| MERGE["Protected branch / reviewed commit"]
    MERGE --> REL["Release approval + version allocation"]
    REL --> SIGN["Restricted signing runner"]
    SIGN --> ARCH["Archive + verify app/extension + dSYM"]
    ARCH --> EXP["Export approved method + checksum"]
    EXP --> RQ{"Release gate: privacy, tests, artifacts"}
    RQ -->|"Fail"| HOLD["Hold artifact; investigate"]
    RQ -->|"Approve"| STORE["Upload/distribute through approved channel"]
    STORE --> CANARY["Phased rollout / TestFlight telemetry"]
    CANARY --> RESP{"Significant regression?"}
    RESP -->|"Yes"| MIT["Pause rollout, feature flag or hotfix plan"]
    RESP -->|"No"| CLOSE["Record provenance and support"]
```

Điểm rollback cần tính tới **mobile app đã cài trên thiết bị** và dữ liệu database đã migration; dừng rollout không tự gỡ bản lỗi. Quản lý tương thích backend/outbox là một phần release gate, không chỉ câu chuyện build.

### 9.3. Bộ nguyên tắc cho runner

1. Mac runner có **Xcode/macOS đúng version** và quyền chạy build/tests.
2. Scheme, configuration, destination được truyền **tường minh**.
3. Job kiểm cấu hình trước khi chạy phần tốn thời gian.
4. Source/dependency locks có hash và commit đã biết.
5. Build/test outputs được lưu theo **job/run ID riêng**, không đè artifact cũ.
6. Keychain/signing credentials chỉ có ở **restricted release job**.
7. CI logs được sanitize, retention và access theo policy.
8. Artifacts lưu source commit, toolchain manifest và checksum.
9. Mọi failure có owner và link tới `.xcresult` hoặc archive log thích hợp.
10. Job fail ngay khi preflight phát hiện **sai flavor/environment**, không “tự sửa” manifest trong lặng lẽ.

### 9.4. Shell script preflight mẫu

Ví dụ shell cho runner macOS; tên schemes/config phải thay theo project thật:

```bash
#!/usr/bin/env bash
set -euo pipefail

WORKSPACE="Warehouse.xcworkspace"
SCHEME="Warehouse-Dev"

test -d "$WORKSPACE" || {
  echo "ERROR: expected workspace is missing" >&2
  exit 1
}

echo "Xcode:"
xcodebuild -version
echo "Available destinations:"
xcodebuild -showdestinations \
  -workspace "$WORKSPACE" -scheme "$SCHEME"

echo "Schemes:"
xcodebuild -list -workspace "$WORKSPACE"

echo "Environment preflight passed only for files/tool invocation."
# CI vẫn phải check actual scheme action, build settings và test plan.
```

Đây **không phải validator đầy đủ**: sự hiện diện của scheme trong output hoặc workspace folder không chứng minh Archive config, signing hoặc test suite đã đúng. Với pipeline trưởng thành, kiểm cụ thể XML scheme/test plan và effective settings theo bản Xcode đã pin; tránh parser ngây thơ chỉ tìm substring trong log.

### 9.5. Ví dụ workflow CI ở mức khung

Dưới đây là **mẫu YAML minh họa cấu trúc**, chưa phải workflow copy-chạy vì runner image, Xcode path và simulator UUID phải được cấu hình cho tổ chức:

```yaml
name: iOS Validation (illustrative)
on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  ios-test:
    # Thay bằng macOS runner image đã được pin/được phép.
    runs-on: macos-15
    timeout-minutes: 60
    steps:
      - name: Checkout reviewed source
        uses: actions/checkout@v4
      - name: Verify Xcode toolchain and destinations
        run: |
          xcodebuild -version
          xcodebuild -list -workspace Warehouse.xcworkspace
          xcodebuild -showdestinations \
            -workspace Warehouse.xcworkspace \
            -scheme Warehouse-Dev
      - name: Build and test
        env:
          SIMULATOR_UUID: YOUR_CONFIGURED_SIMULATOR_UUID
        run: |
          set -euo pipefail
          xcodebuild \
            -workspace Warehouse.xcworkspace \
            -scheme Warehouse-Dev \
            -destination "platform=iOS Simulator,id=$SIMULATOR_UUID" \
            -resultBundlePath "$PWD/WarehouseTests.xcresult" \
            test
```

Chú ý:

- `macos-15` và `actions/checkout@v4` là **giá trị ví dụ**, chưa xác nhận khả dụng/đúng policy của mọi nhà cung cấp CI ở thời điểm thực thi; production nên dùng runner image được quản lý và **pin action vào commit SHA đã duyệt**.
- `YOUR_CONFIGURED_SIMULATOR_UUID` **không phải UUID thật**; phải khám phá runtime/thiết bị trên runner và truyền đúng test matrix.
- Workflow ví dụ **không cấp signing secrets** cho pull requests.
- Job thực tế cần upload `xcresult` sau failure theo policy, kiểm result summary/test count và dùng cancellation/concurrency controls khi cần.
- Không để job test tự động upload IPA hoặc gọi release API chỉ vì `test` exit 0.

### 9.6. GitHub Actions, Xcode Cloud và CI khác

Khái niệm **scheme, configuration, destination, signing, artifacts và test gate** giữ nguyên khi dùng GitHub Actions, GitLab CI, Jenkins, Buildkite hoặc Xcode Cloud; điểm khác là **cách provision macOS, caching, managed certificates, secrets, approvals và log artifacts**. Xcode Cloud có thể tích hợp signing/distribution theo cơ chế Apple quản lý; không có nghĩa app tự pass privacy/security/functional tests.

Đội ngũ phải chọn nền tảng CI theo: **runner availability, OS/Xcode pinning, device test requirements, privacy/security, signing ownership, chi phí và khả năng phục hồi**, không chỉ số dòng cấu hình YAML.

### 9.7. Tách thông tin không nhạy cảm khỏi secrets

| Thông tin | Có thể lưu trong repo/CI config? | Lưu ý |
|---|---|---|
| Shared scheme, xcconfig không có secret | **Có** | Review diff |
| Bundle ID, Team ID | Thường có thể, theo policy | Không phải private key |
| Package.resolved | **Có** | Dependency provenance |
| Export method/name | **Có** nếu không có secret | Version-sensitive |
| Signing certificate public metadata | Có thể theo policy | Không cung cấp private key |
| Private signing key/.p12 và password | **Không** | Secret store/restricted runner |
| App Store Connect API key material | **Không** | Scope, rotation, audit |
| Session token của test account | **Không** | Test secret store, synthetic tenant |
| Production API/server private keys | **Không** | Chỉ backend nắm giữ |
| dSYM/xcresult chứa metadata nhạy cảm | Restricted artifacts | Retention/access control |

Mã app/mobile binary không thể giữ **server secret** an toàn mãi. Nếu một CI job inject “secret API key” vào `Info.plist`, người dùng có thể trích xuất từ IPA sau phân phối. Cần phân biệt **public client identifier** và secret có đặc quyền.

### 9.8. Cache cần keyed, không biến thành nguồn tin cậy

CI có thể cache:

- SwiftPM downloads/build intermediates tùy policy.
- DerivedData để tăng tốc một số bước nếu toolchain và settings tương thích.
- Simulator runtime/package caches theo hạ tầng.

Cache key cần xét **Xcode/SDK, platform/architecture, dependency lock, project config và vị trí build**. Tuy nhiên cache restore success không chứng minh source integrity; CI vẫn phải **kiểm dependencies và fresh source checkout**. Tránh đưa keychain/provisioning/private data vào cache chung dùng bởi untrusted PR.

### 9.9. Reproducibility không có nghĩa mọi build byte-for-byte giống nhau

Build iOS có thể nhúng timestamps, UUIDs, signing metadata, absolute paths hoặc toolchain-dependent outputs. Vì vậy **deterministic/reproducible build** cần định nghĩa phạm vi:

- **Logical reproducibility:** cùng source/toolchain/settings cho cùng tính năng/test result theo điều kiện.
- **Artifact provenance:** biết chính xác binary đã phát hành bắt nguồn từ commit/scheme/runner nào.
- **Byte-for-byte reproducibility:** đầu ra có checksum y hệt, yêu cầu cao hơn, không mặc định có.

Không gắn nhãn “reproducible” chỉ vì cùng version marketing hoặc compilation thành công hai lần. Đối với phát hành, tối thiểu cần **provenance và kiểm hash artifact được sử dụng xuyên pipeline**.

### 9.10. Tách jobs nhưng không làm mất liên kết artifact

Nếu có jobs build, test, archive, export riêng:

1. Mỗi job phải biết **cùng source commit và config** hoặc tiêu thụ artifact được kiểm.
2. Nếu job Test xây lại app ở config khác, nó không chứng minh archive Release đã được test ở đúng mức cần.
3. Dùng đúng test environment/certificate scope, không đưa signing key qua untrusted jobs.
4. Archive xuất ra được nhận diện bằng **checksum + run ID**, không lấy “file mới nhất” từ bucket.
5. Release approval gắn với **artifact immutable**, không gắn chung chung với branch main.

### 9.11. Release gates nên bao phủ dữ liệu và quyền

Ứng dụng Kho Di Động có:

- Cơ sở dữ liệu offline với migrations.
- Outbox sync idempotent.
- Camera/microphone permissions và privacy descriptions.
- Associated Domains/App Links tương ứng trên iOS.
- Share Extension/App Groups.
- Background tasks.

Một IPA được ký hợp lệ nhưng **đổi App Group sai** có thể khiến extension không chia sẻ được tài liệu; một migration lỗi có thể làm mất pending drafts; một build dùng staging server có thể làm lộ dữ liệu doanh nghiệp sang môi trường thử. **Release gate phải kiểm functional/privacy/permission data contracts cùng compile/signing**, không chỉ “upload API chấp nhận file”.

## 10. Ma trận lỗi Xcode: chẩn đoán theo giai đoạn, không đoán mò

### 10.1. Scheme không tìm thấy

**Triệu chứng:** CI chạy `xcodebuild -scheme Warehouse-Release` báo không có scheme.

**Thứ tự kiểm:**

1. `-workspace` hay `-project` đã đúng?
2. `xcodebuild -list` trên **chính runner** có tên scheme đó không?
3. Scheme đã được chia sẻ và file `xcshareddata/xcschemes/*.xcscheme` đã commit?
4. CI checkout nhánh/commit đúng chưa?
5. Scheme có phụ thuộc targets đã bị rename hoặc thư viện không được resolve?

**Sai lầm:** tạo local scheme mới trên runner bằng thao tác tay không lưu vào Git; job hôm sau lại lỗi.

### 10.2. “Multiple commands produce” cùng output

Có thể xảy ra khi resources/framework/file được copy hoặc generate hai lần, build phases trùng nhau, target membership sai hoặc script outputs không tường minh. Hướng giải:

- Xem exact conflicting output paths trong build log.
- Kiểm Copy Bundle Resources và Run Script phases/target membership.
- Loại **duplicate producer** hoặc chia lại output ownership.
- Không xóa file generated thủ công sau build để che cấu hình sai.

### 10.3. Swift module/version compatibility

Một binary framework được build bằng compiler/toolchain khác có thể không tương thích như kỳ vọng; Swift Package nguồn có thể sử dụng Swift API mới hơn deployment target/Swift language mode. Kiểm:

1. Xcode/Swift/SDK version trên developer và CI.
2. Framework XCFramework slices/platform/architecture.
3. SwiftPM lock/source requirement.
4. Deployment target và availability annotations.
5. Whether library evolution/stable module interfaces were part of binary distribution contract.

Không “cứ thêm EXCLUDED_ARCHS arm64” để vượt lỗi trên Apple Silicon: có thể làm hỏng device/simulator matrix và che thiếu binary slice. Tìm nguyên nhân ở distribution/framework build.

### 10.4. Simulator unavailable hoặc UI tests time out

Không tìm thấy simulator: kiểm `xcrun simctl list devices available`, runtime, deployment target. UI test time out: kiểm launch/crash, permission dialogs, network fixture, simulator CPU/RAM saturation, scene lifecycle, test wait conditions. Không tăng mọi timeout vô hạn; dùng **deterministic synchronization/accessibility identifiers** và tách test infrastructure flakes khỏi product failures.

### 10.5. Package resolution hỏng chỉ trên CI

| Nghi vấn | Kiểm chứng |
|---|---|
| Private repository credential | Runner được cấp read-only scope tương ứng? |
| Package.resolved không commit | CI đang resolve version khác máy dev? |
| Lockfile conflicts | Review resolution changes có chủ đích? |
| Network outage | Separate fetch failure from compiler error |
| Swift package plugin blocked | Kiểm plugin trust/security policy |
| Dependency requires newer SDK | Kiểm source/API/toolchain compatibility |

Đừng sửa bằng cách vô hiệu hóa toàn bộ dependency validation hoặc cho package quyền không giới hạn; một SwiftPM plugin có thể chạy code trong build runner.

### 10.6. Archive chứa app nhưng thiếu Share Extension

Lỗi có thể từ **scheme Build action không include dependency**, target embed phase, build configuration của extension, excluded architectures, signing hoặc script condition. Kiểm:

- `Warehouse.app/PlugIns/WarehouseShare.appex` thực sự có trong archive.
- Bundle ID extension đúng prefix/production identity.
- Extension Info.plist có extension point đúng.
- Profile/entitlements đúng; không vô tình dùng staging App Group.
- Test end-to-end share từ ứng dụng khác trên device được hỗ trợ.

Không chỉ nhìn source target tồn tại trong project: **artifact archive mới là sản phẩm thực tế**.

### 10.7. Archive có nhưng upload bị từ chối

Các nhóm nguyên nhân thường gồm version/build number đã sử dụng, metadata/plist, signing, entitlements, unsupported APIs, privacy descriptions, bundle ID hoặc validation policy của kênh. Tách:

- Lỗi **export** trên máy build.
- Lỗi **upload/processing** ở dịch vụ phân phối.
- Lỗi **review/metadata** hoặc policy sau processing.

Một artifact đã được Store nhận để processing **không đồng nghĩa** được phát hành hoặc qua App Review. Đừng biến “upload success” thành success condition duy nhất của release job.

### 10.8. “No profiles for bundle identifier”

Phân biệt:

```text
Current scheme: Warehouse-Release
Current Archive configuration: Release
App bundle: com.example.warehouse
Extension:  com.example.warehouse.Share
Team:       TEAMID1234 (example)
Signing:    Automatic or Manual (as designed)

Does each product have matching signing assets/entitlements?
```

Nếu app signing pass nhưng extension fail, **không đổi Bundle ID extension thành app ID** để “khớp”: hai targets cần identities riêng. Cấp đúng profile/capability và kiểm lại archive.

### 10.9. CI build thành công nhưng crash trên máy người dùng

Có thể là lifecycle/process death, thiếu permission description, migration, native library, entitlements, API server configuration, dynamic loading hoặc OS version-specific bug. Xcodebuild chỉ chứng minh phần **build/test đã chạy theo scheme**; không thay thế device regression, crash symbolication, staged rollout và production diagnostics.

## 11. Ma trận 100 mục tiêu kiểm tra Xcode build và CI/CD

Các mã `XCD-001` đến `XCD-100` là **test objectives / review gates**, không bắt buộc biến thành 100 UI tests. Có mục là static config check, unit/integration test, simulator/device test, signing audit hoặc điều kiện bảo mật/phát hành. Chọn theo **critical path và rủi ro dự án**; với mỗi mục được áp dụng cần ghi **toolchain, scheme, action, configuration, destination, app build, expected oracle và artifact evidence**.

### 11.1. Project, workspace và shared schemes

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-001 | CI trỏ vào sai `.xcodeproj` khi dự án dùng workspace | Preflight fail, dùng input đúng |
| XCD-002 | Scheme chỉ tồn tại trong `xcuserdata` | Chuyển thành Shared/commit nếu CI cần |
| XCD-003 | Shared scheme file chưa commit | CI nhìn thấy đúng scheme sau checkout |
| XCD-004 | Scheme bị đổi tên nhưng workflow không đổi | Contract/schema check chặn job |
| XCD-005 | Run action dùng Debug như thiết kế | Effective configuration xác nhận |
| XCD-006 | Test action bỏ `WarehouseUITests` | Test target enumeration phát hiện |
| XCD-007 | Archive action dùng Debug nhầm | Gate ngăn archive |
| XCD-008 | Build action bỏ Share Extension dependency | Archive content review phát hiện |
| XCD-009 | Scheme phụ thuộc local executable path | Shared scheme không chứa local path |
| XCD-010 | Scheme diff thay action/test plan | Code review và release owner phê duyệt |

### 11.2. Configuration, Bundle ID và version

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-011 | Production scheme lấy staging endpoint | Effective config gate fail |
| XCD-012 | Staging App Bundle ID bằng Production ID | Fail môi trường isolation |
| XCD-013 | Share Extension Bundle ID không theo app flavor | Fix target ID, retest signing |
| XCD-014 | App Group entitlement staging trong Release | Reject mismatch |
| XCD-015 | Target Release override project xcconfig | ShowBuildSettings phát hiện |
| XCD-016 | CI override PRODUCT_BUNDLE_IDENTIFIER | Reject unauthorized override |
| XCD-017 | Marketing/build version không khớp archive | Metadata gate fail |
| XCD-018 | Hai candidates dùng cùng build number cho cùng app/version | Version allocation gate fail |
| XCD-019 | Hard-code server private key trong Info.plist | Security gate fail |
| XCD-020 | Deployment target khác device OS test | Explicit compatibility result |

### 11.3. Toolchain, SDK và destinations

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-021 | CI Xcode khác developer baseline | Recorded/pinned toolchain |
| XCD-022 | `macos-latest` silently đổi SDK | Runner drift detected |
| XCD-023 | `DEVELOPER_DIR` trỏ Xcode không tồn tại | Fail early |
| XCD-024 | `xcodebuild -showsdks` thiếu iOS SDK | Preflight fail |
| XCD-025 | Simulator runtime thiếu | Destination validation fail |
| XCD-026 | Unit tests dùng generic simulator (không có instance) | Select runnable destination |
| XCD-027 | Archive dùng generic iOS Simulator | Reject device distribution path |
| XCD-028 | Physical device chưa trust/provisioning | Device test setup error |
| XCD-029 | Apple Silicon/Intel binary slice mismatch | Platform/architecture diagnosis |
| XCD-030 | Targeted iOS minimum tăng ngoài policy | Device compatibility review |

### 11.4. Swift Packages, scripts và cache

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-031 | `Package.resolved` không version-controlled khi cần | Lock dependencies/review |
| XCD-032 | Package tự đổi version trên release | Dependency mismatch gate fail |
| XCD-033 | Private package credential lộ trong logs | Secret redaction/access gate |
| XCD-034 | Plugin chạy với trust validation bypass | Security review required |
| XCD-035 | Cache từ Xcode cũ được dùng cho toolchain mới | Invalidate by versioned key |
| XCD-036 | Build script lấy “latest” binary từ mạng | Pin artifact/integrity check |
| XCD-037 | Run Script sửa tracked source trong build | Fail reproducibility review |
| XCD-038 | Duplicate Copy Bundle Resources output | Single producer in build phases |
| XCD-039 | Cache warm build green, clean build fail | Clean reproduction gate |
| XCD-040 | Build intermediate được coi là release binary | Reject unverified provenance |

### 11.5. Build/test và test results

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-041 | Simulator app build green | Không suy device archive green |
| XCD-042 | Test action không discover tests | Enforce minimum required suites/count |
| XCD-043 | `-only-testing` còn trong release job | Reject incomplete test selection |
| XCD-044 | XCTest skip do permission setup | Gate theo required tests |
| XCD-045 | UI test chậm vì simulator RAM contention | Infra vs app failure evidence |
| XCD-046 | Test fixture chứa production account | Privacy/security fail |
| XCD-047 | `xcresult` path trùng đã tồn tại | Use unique result per run |
| XCD-048 | Job dùng pipe tee nhưng không `pipefail` | Propagate xcodebuild exit code |
| XCD-049 | Build-for-testing product không transfer qua runner | Validate artifact compatibility |
| XCD-050 | Unit pass nhưng migration/outbox fails | Release blocked by integration gate |

### 11.6. Signing identities và profiles

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-051 | Certificate có nhưng thiếu private key | Signing runner fail safely |
| XCD-052 | Signing profile sai Bundle ID | Exact target/profile match |
| XCD-053 | Profile sai Team | Match approved Apple Team |
| XCD-054 | Distribution certificate hết hạn | Renew through approved process |
| XCD-055 | App Group entitlement thiếu trong profile | Capability/provisioning alignment |
| XCD-056 | Share Extension không có profile riêng | Sign embedded product correctly |
| XCD-057 | Automatic signing có quyền portal quá rộng | Least privilege/approval review |
| XCD-058 | `-allowProvisioningUpdates` dùng trên untrusted PR | Reject security escalation |
| XCD-059 | `CODE_SIGNING_ALLOWED=NO` dùng trong release archive | Reject invalid distribution setup |
| XCD-060 | CI in `.p12` password/private key | Secret leakage incident |

### 11.7. Archive, export và symbols

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-061 | Release scheme Archive config nhầm | Preflight/Archive gate fail |
| XCD-062 | `.xcarchive` thiếu .appex | Archive product inspection |
| XCD-063 | ExportOptions method không hỗ trợ Xcode | `xcodebuild -help`-driven setup |
| XCD-064 | Archive pass nhưng export profile mismatch | Separate export diagnosis |
| XCD-065 | App Store channel dùng Ad Hoc artifact | Reject channel/signing mismatch |
| XCD-066 | dSYM UUID khác binary release | Do not trust symbolication |
| XCD-067 | Debug symbols không được lưu | Retention gate fail |
| XCD-068 | IPA hash không khớp artifact đã approve | Fail provenance |
| XCD-069 | Re-sign IPA bằng sửa bundle thủ công | Reject tampered binary |
| XCD-070 | Commit tạo archive khác commit đã test | Explicit provenance mismatch |

### 11.8. Extension, permissions và lifecycle

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-071 | Share Extension embedded sai target | App/appex packaging verified |
| XCD-072 | Extension App Group khác app | Entitlements aligned |
| XCD-073 | Associated Domains staging trong production | Reject wrong entitlement |
| XCD-074 | Camera permission description thiếu | Runtime/privacy gate |
| XCD-075 | Background modes bật mà app chưa xử lý | Verify OS policy/compliance |
| XCD-076 | Notification extension build không có native slice phù hợp | Multi-target build test |
| XCD-077 | Offline drafts biến mất sau nâng cấp | Migration/process-death test blocks |
| XCD-078 | Share import sau logout ghi vào B sai scope | E2E account isolation |
| XCD-079 | Scene/window lifecycle khác trên iPad | Device/adaptive test |
| XCD-080 | TestFlight build chạy nhưng App Store metadata chưa pass | Release stage distinct |

### 11.9. Security, CI access và audit

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-081 | Production signing keys nằm trong PR job | Restricted job only |
| XCD-082 | Unknown contributor sửa build script có access secrets | No untrusted code execution with keys |
| XCD-083 | Pull request tự trigger upload App Store | Approval/ref gate blocks |
| XCD-084 | Runner dùng shared persistent keychain | Ephemeral/isolated key management |
| XCD-085 | Test screenshots có PII | Restricted artifacts/redaction |
| XCD-086 | Package supply-chain source đổi không review | Dependency integrity audit |
| XCD-087 | CI logs chứa App Store Connect credential | Secret scan + revoke response |
| XCD-088 | Cache chung lưu signing assets | Prevent secret persistence |
| XCD-089 | Release artifact được truy cập công khai | ACL/retention and encryption policy |
| XCD-090 | Phê duyệt chỉ gắn branch chứ không gắn hash | Approve immutable artifact |

### 11.10. Release validation và monitoring

| ID | Trường hợp | Oracle |
|---|---|---|
| XCD-091 | App upload trùng version/build number | Allocation/Store status gate |
| XCD-092 | Candidate green nhưng backend API sai environment | Runtime config smoke |
| XCD-093 | Code signature pass nhưng privacy strings thiếu | Privacy runtime gate |
| XCD-094 | Canary crash sau DB migration | Pause rollout/mitigate |
| XCD-095 | Build signed bởi Team khác khiến không upgrade app | Identity compatibility check |
| XCD-096 | dSYM mất trước production crash | Symbol retention policy |
| XCD-097 | Build matrix skip minimum supported OS | Device coverage gap |
| XCD-098 | Sửa CI bằng xóa tests flaky | Require reproducible fix/triage |
| XCD-099 | CI exit 0 nhưng result bundle thiếu cases | Test count/oracle gate |
| XCD-100 | Release complete | Commit, scheme, toolchain, test, archive hash, signing, approval recorded |

### 11.11. Chọn loại kiểm thử cho từng giai đoạn

```text
Pull request:
  - Scheme/config validity & critical unit tests
  - SwiftPM lock and script/security review
  - Simulator build/test from checked-in shared scheme

Main branch:
  - Integration migration/network tests
  - UI tests on supported simulator profiles
  - Optional clean reproducibility lane

Release candidate:
  - Device smoke/permissions/offline tests
  - Archive and export with gated signing job
  - App + extension metadata, dSYMs, build number, hash checks

Distribution:
  - Approved immutable artifact only
  - Upload/processing/review statuses tracked separately
  - Phased rollout, crash/hang and outbox metrics
```

**100 mã không có nghĩa chạy 100 test cases trên mỗi PR.** Nên chọn các mục chặn **mất dữ liệu, lộ secret, sai identity, archive sai config và test coverage rỗng** ở nơi có thể xác định sớm, rồi mở rộng device matrix ở merge/nightly/release. Mọi bài kiểm liên quan signing phải được chạy trên môi trường **được cấp quyền hợp lệ**.

## 12. Thực hành: sáu nhánh độc lập về Xcode build và CI/CD

### 12.1. Quy tắc bài tập

Sáu nhánh **A–F độc lập hoàn toàn**. Không cộng số jobs, targets, build numbers, thời gian CI hay artifacts của các nhánh vào cùng một kế hoạch. Tên Xcode scheme, app IDs, Team IDs, Xcode versions, durations, số tests và checksum **chỉ là dữ liệu học tập**. Những điều kiện “PASS/FAIL” ghi trong đề là **policy của nhóm giả định**, không phải quy định ngầm của Apple.

Khi cần phép tính:

```text
Pass rate (%) = Passed / PlannedOrExecuted × 100
Correctness of a scheme = matching action configuration
Parallel critical-path time = shared stages + max(parallel branch times)
Sequential time = shared stages + sum(branch times)
Saved time = Baseline − Candidate
Improvement (%) = Saved / Baseline × 100
MiB = bytes / 1,048,576 (khi có dữ liệu bộ nhớ)
```

Phải **nêu mẫu số** của tỷ lệ (số action slots, số tests, số candidates, số jobs) thay vì chỉ trình bày một phần trăm. Không tự diễn giải **“xcodebuild exit 0”** thành tất cả required tests và signing đã pass.

### 12.2. Nhánh A — Kiểm ma trận ba shared schemes

Nhóm có ba schemes, mỗi scheme dùng cấu hình mong muốn như sau:

| Scheme | Run | Test | Archive |
|---|---|---|---|
| Warehouse-Dev | Debug | Debug | **Disabled** |
| Warehouse-Staging | Staging | Staging | Staging |
| Warehouse-Release | Release | Release | Release |

Đây là các **8 action slots đang enabled**; Dev Archive bị disabled nên không đếm trong tỷ lệ enabled slots. Review nhận được **actual configurations**:

| Scheme | Run actual | Test actual | Archive actual |
|---|---|---|---|
| Warehouse-Dev | Debug | Debug | Disabled |
| Warehouse-Staging | Staging | **Debug** | Staging |
| Warehouse-Release | Release | Release | **Debug** |

Giả định **tất cả schemes đã shared/commit**, không có configuration override khác và chỉ kiểm đúng config của ba action này.

Câu hỏi:

1. Có bao nhiêu enabled action slots, bao nhiêu slot khớp policy, bao nhiêu sai?
2. Tỷ lệ đúng trên **enabled action slots** là bao nhiêu %?
3. Chỉ rõ hai lỗi và sửa action nào trong Xcode.
4. Scheme nào có thể vô tình chạy unit tests với môi trường khác expected?
5. Scheme nào đặc biệt nguy hiểm cho archive phát hành?
6. Vì sao nhìn tên `Warehouse-Release` không phát hiện lỗi?
7. Nếu cần app dùng Staging API nhưng scheme Test action đang Debug, có được tự đổi backend URL bằng env tạm không có review rồi coi tests tương đương không?

### 12.3. Nhánh B — Signing cho app, share extension và widget

Nhóm có **hai môi trường Staging, Production**, mỗi môi trường chứa **ba signed products**: app, Share Extension và widget. Giả định **cả ba products ở mỗi môi trường đều phải có App Group entitlement cùng namespace của môi trường đó**, và mỗi product cần provisioning profile hợp lệ theo Bundle ID/Team.

| Mã | Môi trường / product | Trạng thái signing và entitlement |
|---|---|---|
| B1 | Staging App | Đúng bundle, profile, Team, App Group |
| B2 | Staging Share Extension | Đúng bundle, profile, Team, App Group |
| B3 | Staging Widget | Đúng bundle/profile/Team nhưng **thiếu App Group** |
| B4 | Production App | Đúng bundle, profile, Team, App Group |
| B5 | Production Share Extension | Profile trỏ tới **Staging Share ID** |
| B6 | Production Widget | **Không có provisioning profile** |

Câu hỏi:

1. Có bao nhiêu products được mô tả? Có bao nhiêu PASS và FAIL theo policy?
2. Tỷ lệ products cấu hình đúng là bao nhiêu %?
3. Nêu nguyên nhân và hướng sửa cho B3, B5, B6.
4. Nếu B4 app đã ký đúng, archive Production có thể được duyệt khi B5/B6 sai không?
5. Khi chuyển sang automatic signing, có thể bỏ audit entitlements không?
6. Có nên copy nguyên private key/.p12 vào Git để hai runner dùng chung không?
7. Vì sao một simulator build thành công không đủ chứng minh nhóm B đã giải quyết?

### 12.4. Nhánh C — Critical path của pipeline có hai lanes test

Giả định pipeline của **một candidate** có các giai đoạn **chỉ chạy sau khi giai đoạn trước thành công**:

```text
Preflight:             2 phút
Resolve dependencies:  4 phút
Compile app/tests:     9 phút
Unit tests:            5 phút
UI tests:             13 phút
Archive:              11 phút
Export:                3 phút
Approval/validation:   4 phút
```

**Unit và UI tests chạy song song trên hai runners độc lập sau Compile.** Archive chỉ được bắt đầu **khi cả hai lanes test kết thúc thành công**. Các bước khác chạy nối tiếp. Không có queue time, runner startup hoặc overhead khác trong đề. Nếu chỉ có một runner, Unit và UI phải chạy lần lượt. Một phương án cải tiến **rút UI lane từ 13 còn 6 phút**, mọi duration khác giữ nguyên.

Câu hỏi:

1. Wall-clock ban đầu với **hai runners cho test lanes** là bao nhiêu phút?
2. Wall-clock ban đầu nếu Unit và UI nối tiếp là bao nhiêu phút?
3. Chạy song song tiết kiệm bao nhiêu phút và bao nhiêu % so pipeline nối tiếp?
4. Đường găng test lane ban đầu là lane nào?
5. Sau khi UI giảm còn 6 phút, wall-clock song song mới là bao nhiêu?
6. Đường găng mới là lane nào? Cải thiện wall-clock so bản song song cũ bao nhiêu phút?
7. Nếu UI tests bị FAIL, có được chạy archive+export để tiết kiệm thời gian chờ sửa không?
8. Vì sao kết quả thực tế có thể khác do simulator boot, contention, package cache và signing?

### 12.5. Nhánh D — Một xcresult “gần xanh”

Scheme `Warehouse-Dev` phải chạy chính xác **180 unit tests + 24 UI tests**. CI tạo `.xcresult` và report:

```text
Unit:
    176 passed
      4 skipped
      0 failed

UI:
     21 passed
      0 skipped
      3 failed
```

Policy của nhóm: **tất cả 204 required tests phải PASS** trước candidate release; mọi skipped/failed phải được chủ sở hữu review và không được tự bỏ qua. Giả định không có tests khác.

Câu hỏi:

1. Tổng planned/required tests là bao nhiêu?
2. Tổng passed, skipped và failed?
3. Pass rate trên **required tests** là bao nhiêu %?
4. Test gate có PASS không?
5. Nếu script CI có `xcodebuild ... | tee test.log` nhưng không bật `pipefail` và report job exit 0, có được xem như test gate đã pass không?
6. Cần lưu artifact/log nào để phân biệt test failure với simulator setup failure?
7. Vì sao không được xóa ba UI tests lỗi khỏi scheme để build candidate nhanh hơn?

### 12.6. Nhánh E — Chọn artifact đúng provenance

Có **bốn release candidates độc lập** cho cùng app. Nhóm yêu cầu: **test commit = archive commit, signing app+extension hợp lệ, đúng build number được phân bổ và checksum của exported artifact khớp bản được duyệt**. Mỗi dòng liệt kê đủ các điều kiện có hoặc không; không cộng kết quả ký của candidate khác.

| Candidate | Test commit / archive commit | Signing & extension | Build number / checksum |
|---|---|---|---|
| E1 | C101 / C101 | Hợp lệ | Build 201, hash đã duyệt H1 |
| E2 | C101 / C102 | Hợp lệ | Build 202, hash đã duyệt H2 |
| E3 | C103 / C103 | **Extension profile sai Team** | Build 203, hash đã duyệt H3 |
| E4 | C104 / C104 | Hợp lệ | Build 204, **exported hash khác hash H4 đã duyệt** |

Giả định tất cả build numbers 201..204 riêng biệt, đúng định dạng và hợp lệ với policy; không có lỗi nào ngoài bảng.

Câu hỏi:

1. Candidate nào đạt **tất cả các điều kiện**, candidate nào không?
2. Có bao nhiêu candidates eligible? Tỷ lệ trên tổng là bao nhiêu %?
3. E2 sai vì lý do gì dù both test/archive jobs đều “green”?
4. E3 có thể được cứu bằng re-export mà không sửa signing/entitlement phù hợp không?
5. E4 có được upload nếu “chỉ đổi tên file” nhưng checksum thay đổi?
6. Vì sao SHA-256 checksum không đủ để chứng minh publisher authenticity?
7. Để đưa E2/E3/E4 trở lại xét duyệt, cần bằng chứng nào?

### 12.7. Nhánh F — Lợi ích cache và điều kiện không được phá

Nhóm chạy **12 CI build jobs độc lập** theo cùng profile cho bài toán **compile-only**. Không tính test, queue, artifacts upload hay signing.

- **Không cache:** mỗi job compile trong 15 phút.
- **Có cache:** restore cache tốn 2 phút mỗi job; 9 jobs cache hit, compile còn 9 phút/job; 3 jobs cache miss, compile vẫn 15 phút/job.
- Các jobs trong nhánh này được **cộng tổng compute-minutes**, không tính wall-clock khi chạy song song. Điều kiện khác không đổi.

Câu hỏi:

1. Tổng compute-minutes khi không cache?
2. Tổng compute-minutes khi có cache, tách hit/miss?
3. Tiết kiệm bao nhiêu compute-minutes, bao nhiêu % so không cache?
4. Hit rate của cache là bao nhiêu %?
5. Nếu cache được tạo bằng **Xcode khác hoặc Package.resolved khác**, có được dùng tự động không?
6. Có nên cache signing private keys/keychain để tiết kiệm 2 phút setup?
7. Nếu cache làm clean build fail nhưng warm build pass, nhóm phải xử lý thế nào?
8. Vì sao kết quả compute-minutes không tự bằng wall-clock của 12 jobs chạy trên nhiều runners?

### 12.8. Bài nộp thực hành

Mỗi học viên/nhóm gửi:

1. **Scheme contract** gồm shared scheme path, action config table, test targets và archive policy.
2. **Preflight commands** để xem Xcode version, SDKs, schemes, destinations và effective settings.
3. Mẫu lệnh `xcodebuild` simulator build/test/archive/export với đường dẫn artifact có ý nghĩa.
4. Bảng signing **app + Share Extension** và entitlement/provisioning per target.
5. Kế hoạch CI tách untrusted PR job và restricted release signing job.
6. Cách lưu `.xcresult`, `.xcarchive`, dSYM, IPA và checksum/commit mapping.
7. Đáp án riêng biệt A–F với **công thức, đơn vị, mẫu số và điều kiện PASS/FAIL**.
8. Tối thiểu **3 config audits, 4 simulator/integration tests, 3 signing/archive checks và 2 release governance checks** từ `XCD-001`..`XCD-100`.

## 13. Đáp án và cách tự đối chiếu

### 13.1. Nhánh A — 6 trong 8 action slots đúng (75%)

Theo policy của đề:

```text
Dev:
    Run = Debug        PASS
    Test = Debug       PASS
    Archive = Disabled (excluded from enabled slots)

Staging:
    Run = Staging      PASS
    Test = Debug       FAIL (expected Staging)
    Archive = Staging  PASS

Release:
    Run = Release      PASS
    Test = Release     PASS
    Archive = Debug    FAIL (expected Release)

Enabled action slots = 2 + 3 + 3 = 8
Correct slots = 2 + 2 + 2 = 6
Incorrect slots = 2
Correct rate = 6 / 8 × 100 = 75%
```

Hai thay đổi cần làm trong scheme:

1. `Warehouse-Staging → Test → Build Configuration`: chuyển **Debug → Staging**.
2. `Warehouse-Release → Archive → Build Configuration`: chuyển **Debug → Release**.

Staging Test chạy Debug có thể trỏ nhầm environment/flags và làm kết quả QA không đại diện. Release Archive dùng Debug có thể tạo một archive với compiler/debug behavior và build settings không đúng phát hành. **Scheme name không tự áp cấu hình.** Không tự sửa API endpoint bằng env ad-hoc không được review rồi tuyên bố tương đương; phải cố định **configuration contract + fixture + effective settings**.

**Lưu ý triển khai:** `Disabled` ở bảng là **policy nhóm không cho Dev scheme archive trong CI**, không phải khẳng định Xcode mọi phiên bản có nút “disable Archive action” đúng như chữ. Chính sách có thể được thực thi bằng workflow/permissions và scheme build settings.

### 13.2. Nhánh B — 3/6 signed products đúng (50%)

```text
Products = 2 environments × 3 products = 6.
PASS: B1, B2, B4 = 3.
FAIL: B3, B5, B6 = 3.
PASS rate = 3 / 6 × 100 = 50%.
```

Sửa:

- **B3:** Staging Widget cần **App Group entitlement** đúng namespace và provisioning/capability tương ứng.
- **B5:** Production Share Extension phải dùng **profile tương ứng Production Share Bundle ID, Team và capabilities**, không dùng staging profile.
- **B6:** Cấp/chọn provisioning profile hợp lệ cho Production Widget với đúng Bundle ID/Team/entitlements.

Production app B4 đúng **không thể bù** lỗi B5/B6 của embedded products. Automatic signing có thể quản lý một phần assets, nhưng **audit entitlements và Bundle IDs vẫn bắt buộc**. Private signing key/`.p12` không được commit vào Git; dùng secret store và restricted signing runner. Simulator build không tạo bằng chứng đủ về device/archive/export signing.

### 13.3. Nhánh C — 46 phút song song, 51 phút nối tiếp

Giả định Unit và UI bắt đầu sau cùng Compile và Archive đợi cả hai thành công:

```text
Shared stages:
    Preflight 2 + Resolve 4 + Compile 9 = 15 minutes.
    Archive 11 + Export 3 + Approval 4 = 18 minutes.

Two parallel test lanes:
    max(Unit 5, UI 13) = 13 minutes.

Parallel pipeline:
    15 + 13 + 18 = 46 minutes.

One runner (Unit + UI sequential):
    15 + (5 + 13) + 18
    = 15 + 18 + 18 = 51 minutes.

Savings:
    51 - 46 = 5 minutes.
    5 / 51 × 100 ≈ 9.80%.

Original test critical path = UI (13 minutes).
```

Khi UI giảm xuống 6 phút:

```text
New test critical path = max(Unit 5, UI 6) = 6 minutes.
New parallel wall-clock = 15 + 6 + 18 = 39 minutes.
Improvement from 46-minute parallel baseline = 7 minutes.
Relative improvement = 7 / 46 × 100 ≈ 15.22%.
Critical lane after change = UI (6 minutes).
```

**Điều đáng chú ý:** UI vẫn là critical path khi giảm xuống 6 phút; nếu Unit tăng vượt 6 phút thì critical path mới chuyển sang Unit. Không được chạy archive/export và coi candidate đủ điều kiện khi **test gate FAIL**, trừ khi tổ chức có workflow chuyên thu thập artifact không phát hành được đánh dấu rõ; điều đó không được gắn nhãn approved release.

Trong thực tế, parallel lanes có queue/simulator startup, contention, dependencies và artifact transfer; nên đo CI telemetry trước khi cam kết tiết kiệm 5/7 phút trên runner thật.

### 13.4. Nhánh D — Pass rate 96,57% nhưng gate FAIL

```text
Required tests = 180 + 24 = 204.

Passed = 176 + 21 = 197.
Skipped = 4 + 0 = 4.
Failed = 0 + 3 = 3.
Check: 197 + 4 + 3 = 204.

Pass rate on required tests:
    197 / 204 × 100 ≈ 96.5686% ≈ 96.57%.
```

Vì policy yêu cầu **204/204 PASS**, test gate **FAIL**: bốn skipped và ba failed phải được xử lý/được review theo quy trình. Nếu script thiếu `set -o pipefail`, exit status của `tee` có thể che exit status thất bại của `xcodebuild`. **Phải kiểm cả process status và structured `.xcresult` summary/case counts**. Lưu redacted xcresult, Xcode version, destination, simulator log, failure screenshot có kiểm privacy và test fixture.

Không xóa ba UI tests lỗi khỏi Test action để “được xanh”: việc đó **thay đổi coverage contract** mà không giải quyết bug. Nếu tests thực sự không còn phù hợp, phải có code review/test plan update và bài test thay thế hoặc một rationale được phê duyệt.

### 13.5. Nhánh E — Chỉ E1 đủ điều kiện

| Candidate | Phân loại | Lý do |
|---|---|---|
| **E1** | **ELIGIBLE** | Commit test/archive khớp, signing đúng, build/hash khớp |
| **E2** | FAIL | Test C101 nhưng archive C102: provenance mismatch |
| **E3** | FAIL | Extension profile thuộc sai Team |
| **E4** | FAIL | Exported artifact checksum khác bản đã duyệt H4 |

```text
Eligible candidates = 1 of 4.
Eligible rate = 1 / 4 × 100 = 25%.
```

**E2** cần chạy/ghi bằng chứng test cho **chính C102 archive candidate** hoặc xây dựng lại candidate từ commit đã test, bảo đảm artifact mapping chính xác. **E3** cần sửa signing/provisioning/entitlements hoặc archive-export workflow theo kiểu được Apple hỗ trợ và **kiểm lại embedded product**; không đơn thuần đổi tên IPA hoặc bỏ extension để né lỗi. **E4** cần điều tra vì sao bytes đổi (re-export, re-sign, corruption, thay file), tính checksum của artifact cuối, review/phê duyệt lại **chính artifact** trước upload.

SHA-256 checksum chỉ chứng minh **nội dung khớp với một giá trị tham chiếu**, không xác thực giá trị đó do bên có thẩm quyền cấp. Publisher authenticity cần chain of trust, code-signing identity, access controls và provenance/approval integrity. **Tên file giống nhau không đồng nghĩa bytes giống nhau**.

### 13.6. Nhánh F — 180 xuống 150 compute-minutes, tiết kiệm 16,67%

```text
No cache:
    12 jobs × 15 min = 180 compute-minutes.

Cache hits:
    9 jobs × (2 min restore + 9 min compile)
    = 9 × 11 = 99 compute-minutes.

Cache misses:
    3 jobs × (2 min restore + 15 min compile)
    = 3 × 17 = 51 compute-minutes.

With cache:
    99 + 51 = 150 compute-minutes.

Savings:
    180 - 150 = 30 compute-minutes.
    30 / 180 × 100 ≈ 16.67%.

Cache hit rate:
    9 / 12 × 100 = 75%.
```

Nếu cache được tạo với Xcode/SDK hoặc `Package.resolved` khác, phải **invalidate hoặc chứng minh compatibility**, không tự dùng rồi đổ lỗi cho Swift compiler khi build hỏng. Không cache keychain, signing private keys hoặc secrets chung để tiết kiệm thời gian. Nếu warm cache pass nhưng clean build fail, đây là **reproducibility regression** phải điều tra: dependency/build script/generated file có thể dựa vào cache mà không có source-of-truth.

Đây là **tổng compute-minutes của 12 jobs**, không phải wall-clock nếu jobs chạy trên nhiều runners. Wall-clock phụ thuộc số runners, scheduling, queue, critical path và concurrency limits; đề không cho đủ dữ kiện để suy một con số wall-clock duy nhất.

### 13.7. Tự kiểm hiểu đúng Xcode

1. “Target chính là scheme.” — **Sai**; target là product, scheme là action contract.
2. “Scheme nằm trong xcuserdata chắc chắn sẽ có trên CI.” — **Sai**.
3. “Archive action của Warehouse-Release luôn dùng Release config vì tên scheme.” — **Sai**.
4. “Build Simulator green chứng minh device IPA có signing đúng.” — **Sai**.
5. “Một private key có thể thay thế provisioning profile.” — **Sai**.
6. “App và Share Extension đều có thể cần profile/entitlement riêng.” — **Đúng**.
7. “Upload Store thành công chứng minh bản đã được review/phát hành.” — **Sai**.
8. “Dùng `tee` mà thiếu `pipefail` có thể che exit code của xcodebuild.” — **Đúng**.
9. “XCTest exit 0 đủ chứng minh 204 tests đã được chạy.” — **Sai**, cần test count/result.
10. “Các bản cache khác Xcode version luôn có thể dùng lại an toàn.” — **Sai**.
11. “Giữ dSYM đúng binary UUID có ích cho crash symbolication.” — **Đúng**.
12. “Release approval phải gắn với artifact/hash, không chỉ tên branch.” — **Đúng**.

## 14. Anti-patterns khi dùng Xcode và xây CI/CD

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Để scheme chỉ trong `xcuserdata` | CI không có scheme | Share và commit `.xcscheme` |
| CI chọn scheme đầu tiên tìm thấy | Build nhầm app/flavor | Explicit scheme name |
| Tên Release được coi tự định nghĩa archive config | Có thể archive Debug | Review Edit Scheme → Archive |
| Scheme Test action không có test targets | Green job rỗng | Verify targets/test counts |
| Một scheme cho Dev/Staging/Prod không có quy ước | Trộn endpoint/signing | Contract từng action hoặc schemes rõ |
| Tạo rất nhiều schemes copy-paste | Drift, khó review | Tối thiểu biến độc lập cần thiết |
| Đổi action config ngoài Git | Developer/CI lệch | Track scheme changes |
| Chỉ kiểm source `.xcodeproj` mà app dùng workspace | Bỏ dependencies/targets | Chọn đúng `-workspace` |
| Đưa cả `-project` và `-workspace` vào script suy đoán | Ambiguous invocation | Một input xác định |
| Hard-code tên simulator của một laptop | Runner không có runtime | Preflight destinations/test matrix |
| Dùng generic simulator để chạy UI tests | Không có instance để thực thi | Concrete simulator destination |
| Dùng simulator build làm App Store archive | Platform/signing khác | Generic iOS device archive |
| Không pin Xcode/macOS phiên bản | Toolchain drift | Environment manifest/version gate |
| Luôn dùng `macos-latest` mà không kiểm output | CI thay đổi qua đêm | Managed/pinned runner |
| SwiftPM dependencies floating | Build khác ngày khác code | Lock dependencies, review changes |
| Xoá `Package.resolved` khi release fail | Mất reproducibility | Debug resolver/credentials |
| Tự disable Swift package plugin validation | Supply-chain execution risk | Review/trust plugins |
| Build script tải “latest” không kiểm hash | Binary khác source đã review | Pin source/artifact and integrity |
| Build script ghi file tracked ngoài quy trình | Dirty tree/drift | Deterministic inputs/outputs |
| CI override bundle ID production thành staging | Identity/capability mismatch | Validate effective settings |
| Cho API private key vào xcconfig | Bí mật nằm trong IPA | Backend secret store |
| Xcode `SWIFT_VERSION` được hiểu là pin exact Xcode | SDK/compiler có thể khác | Pin Xcode installation |
| Team ID được dùng như secret cần ẩn bằng mọi giá | Nhầm trọng tâm security | Bảo vệ private keys/tokens |
| Một profile dùng cho app và extension không kiểm ID | Embedded signature lỗi | Product-specific profiles |
| Thêm entitlements vào app quên extension | Extension lỗi App Group | Audit per target |
| Auto signing được coi bỏ qua team/capability review | Profile thay đổi không kiểm | Approval and entitlement validation |
| Thêm `-allowProvisioningUpdates` vào mọi job | Quyền portal không cần thiết | Release-only authorization |
| Commit `.p12`/keychain vào Git | Rò khóa ký | Secret store/ephemeral runner |
| Để PR không tin cậy truy signing secrets | Code injection khi build | Trust-separated jobs |
| `CODE_SIGNING_ALLOWED=NO` để vượt archive lỗi | Tạo artifact không phân phối được | Fix signing cho device release |
| Export IPA từ Debug archive rồi phát hành | Sai optimization/identity/policy | Release archive + method gate |
| Sửa Info.plist trong archive sau ký | Signature/provenance sai | Rebuild/re-sign correctly |
| Reuse IPA từ commit khác đã test | Test evidence không khớp | Link artifact hash/commit |
| Ném mất dSYM sau khi upload | Không symbolicate crash | Preserve matching UUID symbols |
| Dùng dSYM của build gần giống | Wrong stack line/function | Exact UUID matching |
| Chỉ lưu IPA, không lưu archive/config | Khó điều tra signing/export | Retain provenance artifacts |
| Hash đúng nhưng không có trustworthy source | Hash có thể bị thay cùng file | Protected signed provenance |
| Tính “uploaded” là “released” | Quên processing/review/rollout | Track each stage |
| Không kiểm duplicate build numbers | Upload bị từ chối | Version allocation policy |
| Test dùng production account | Rủi ro privacy/side effects | Synthetic test tenant |
| Bỏ xcresult hoặc skipped test count | False-green pipeline | Structured result gate |
| Dùng `tee` nhưng không `pipefail` | Build fail job green | Fail-fast shell/exit validation |
| UI tests flaky thì tăng timeout vô hạn | Che app/test race | Deterministic waits/fixtures |
| Xóa test flaky khỏi scheme để release | Mất coverage | Root cause/quarantine with review |
| Chạy parallel UI tests tối đa mọi máy | Simulator contention | Benchmark runner capacity |
| Cache key thiếu Xcode/Package.resolved | Incompatible intermediates | Keyed cache/invalidation |
| Cache signing keychain giữa untrusted jobs | Lộ quyền phát hành | Never cache secrets |
| Luôn clean mọi build không có lý do | CI chậm và che cache defect | Selective clean test |
| Không bao giờ clean build | Ẩn missing generated files | Periodic clean reproducibility lane |
| PR build cùng privilege với release | Supply-chain/exfiltration risk | Least privilege, protected release |
| Manual approval chỉ gắn branch main | Artifact có thể thay sau duyệt | Approve immutable commit/hash |
| UI đẹp trên Simulator nên bỏ physical test | Native/permission/lifecycle gap | Device smoke |
| Archive signing đúng nên bỏ offline migration test | Data loss lọt release | Data correctness hard gate |
| App Group ID staging trong release không kiểm | Extension không nhận tài liệu | Entitlement/policy audit |
| Không test backend environment production config | Gửi dữ liệu tới staging | Release config smoke |
| Dừng phased rollout rồi coi app lỗi biến mất | App cũ đã cài vẫn tồn tại | Monitor installed cohorts/hotfix |
| Tuyên bố build tái lập chỉ vì trùng version string | Không xác nhận source/artifact | Commit, toolchain, hash lineage |

### 14.1. Điều gì nên chuẩn hóa thành “hợp đồng”?

Một nhóm không nhất thiết có quy trình hoàn toàn tự động, nhưng phải định nghĩa được:

```text
Scheme contract:
    name, shared path, action configurations, test plan, target list.

Build contract:
    workspace/project, Xcode version, SDK, config, destination,
    Package.resolved, environment and output paths.

Signing contract:
    Team, app/extension bundle IDs, entitlements, certificates/profiles,
    distribution channel and approver.

Artifact contract:
    commit, build number, xcresult, xcarchive, IPA checksum, dSYM UUID,
    signing/approval and storage/retention.
```

Nhờ hợp đồng này, khi CI fail có thể so **trạng thái mong muốn với trạng thái thật** thay vì “thử Clean / restart Xcode / đổi Signing Team” một cách ngẫu nhiên.

### 14.2. Tự động hóa không được đổi quyết định bảo mật

CI có thể giảm sai sót thao tác tay, nhưng không được tự:

- Tạo/rotate private signing keys ngoài policy.
- Thêm App Groups/Associated Domains mới cho extension không có review.
- Tự cấp quyền App Store Connect cho contributor.
- Upload production IPA từ branch chưa bảo vệ.
- Bỏ qua tests dữ liệu/permissions để đạt thời gian phát hành.
- Viết production secrets vào generated plist hoặc Git.

Các quyết định này cần **owner, quyền tối thiểu, audit trail và điều kiện phê duyệt**; automation thực thi một quyết định đã được phép, không tự cấp quyền.

### 14.3. Tại sao sửa “scheme not found” bằng git commit là tốt hơn thao tác trong GUI CI?

Nếu nguyên nhân là **scheme không được share**, đổi trạng thái Shared và commit `.xcscheme` làm **mọi máy nhận cùng hợp đồng**. Tạo scheme tùy ý trên build agent chỉ sửa triệu chứng nhất thời, trong khi cấu hình CI trở nên không thể review/reproduce. Nhưng trước khi commit, phải xác minh **scheme đó thực sự đúng targets/actions/configs**, không chỉ làm lệnh tìm thấy tên.

### 14.4. Tại sao code signing không thay QA trên thiết bị?

Chữ ký xác nhận identity/integrity theo chính sách Apple; nó không biết **offline database migration đúng, async callbacks không lộ dữ liệu giữa tài khoản, camera permissions hợp lệ hoặc UI không treo**. Thêm signing gates làm rõ provenance, còn chức năng và quyền dữ liệu cần **test riêng trên simulator/device/backend**.

## 15. Runbook: bốn tình huống thường gặp

### 15.1. Runbook 1 — CI báo scheme not found

```text
Symptom:
  Developer can Run app using Warehouse-Release locally.
  CI: scheme Warehouse-Release not found.

Evidence:
  xcodebuild -list output on CI runner
  exact workspace/project path and Git commit
  shared xcscheme tracked file presence
  Xcode version

Hypotheses:
  scheme only exists under xcuserdata
  CI points to wrong project instead of workspace
  scheme renamed but workflow not updated

Fix:
  share scheme in Xcode and commit generated file
  point CI to canonical workspace and scheme

Verification:
  fresh checkout on clean runner
  xcodebuild -list and simulator build/test
  scheme action configs verified
```

Không cố “sửa cho nhanh” bằng dùng scheme khác mà chưa biết có build/test/Archive cùng targets và config không.

### 15.2. Runbook 2 — Archive app pass nhưng extension signing fail

```text
Symptom:
  App target compiles; archive/export fails for WarehouseShare.appex.

Evidence:
  archive/build log, app & extension PRODUCT_BUNDLE_IDENTIFIER,
  DEVELOPMENT_TEAM, CODE_SIGN_STYLE, entitlements and profile type.

Hypotheses:
  Share extension bundle ID belongs to staging flavor
  production extension profile missing
  App Group capability added to app but not extension/profile

Fix:
  assign correct bundle ID, Team and profile per product
  align App Group entitlement with intended access
  update signing assets through approved process

Verification:
  archive on generic iOS device
  inspect app/PlugIns contents and entitlements
  export appropriate IPA
  device test Share Extension import path
```

Không xoá Share Extension khỏi archive chỉ để upload được IPA nếu đó là tính năng sản phẩm đã cam kết. Nếu feature tạm thời phải bị vô hiệu hóa, đó là quyết định release có đánh giá dữ liệu, UX và compatibility.

### 15.3. Runbook 3 — UI tests đỏ trên CI nhưng xanh trên máy dev

```text
Symptom:
  WarehouseUITests pass locally; fail intermittently on CI.

Evidence:
  .xcresult screenshot/stack, simulator OS/device, app build, fixture,
  CI CPU/RAM, test launch state and permissions.

Hypotheses:
  simulator runtime mismatch
  permission dialog not handled
  network fixture nondeterministic
  UI test uses fixed sleep instead of observable state
  too many parallel simulators exhaust runner resources

Fix:
  pin destination/fixtures, wait for stable accessibility state,
  reset test data and isolate backend account,
  adjust parallelism based on measured capacity.

Verification:
  repeat on same CI profile and clean runner;
  preserve required test count and no new skips.
```

Không mặc định UI test đỏ là lỗi CI: một race trên máy chậm có thể là **lỗi product thật**. Cần test fake/reproduction để phân biệt infrastructure và concurrency/lifecycle bug.

### 15.4. Runbook 4 — App Store Connect từ chối candidate

```text
Symptom:
  xcodebuild archive succeeded.
  export or Store upload/processing rejected.

Evidence:
  archive commit and checksum,
  app + embedded extension Info.plist,
  build/marketing version, Team/signing and entitlements,
  export method used by current Xcode,
  Store validation error (sanitized).

Hypotheses:
  duplicate/reused build number,
  unsupported export method,
  missing/invalid provisioning of embedded product,
  privacy or metadata requirement not satisfied.

Fix:
  identify failing stage and exact rule,
  create new candidate when binary/version must change,
  preserve old archive for diagnosis,
  verify signing/provenance and approval.

Validation:
  tests and archive for the actual new candidate,
  new checksum + dSYM recorded,
  upload/processing/review statuses tracked separately.
```

Không sửa trực tiếp `.ipa` rồi upload lại với tên mới để xử lý lỗi metadata hoặc version. Nếu thay executable/Info.plist/entitlements, cần pipeline ký/phát hành hợp lệ.

### 15.5. Khép một incident CI/CD

Một báo cáo đóng incident phải gồm:

1. **Triệu chứng và giai đoạn fail**: resolve, compile, test, sign, archive, export, upload hay review.
2. **Môi trường**: commit, Xcode/macOS, scheme/config/destination, app/extension targets.
3. **Root cause có bằng chứng**: log/xcresult/effective settings, không chỉ suy đoán.
4. **Minimal fix**: config/code/signing assets/runner, quyền cần review.
5. **Regression guard**: test hoặc preflight check bắt đúng failure.
6. **Impact**: candidate nào ảnh hưởng, có bí mật/phiếu offline bị lộ/mất không.
7. **Release resolution**: archive/hash/approval/rollout còn đúng hay phải tạo lại.
8. **Owner và preventive action**: cập nhật pipeline docs/scheme contract.

## 16. Checklist build, kiểm thử, ký và phát hành iOS

Checklist này được dùng như **bản kiểm tra kỹ thuật theo ứng dụng/runner/target version thực tế**, không phải tuyên bố app đã pass Apple review. Với dự án không dùng extension hoặc không dùng manual signing, các mục tương ứng được ghi **N/A có lý do**, không âm thầm bỏ.

### 16.1. Project và shared schemes

1. [ ] Xác định đúng canonical `.xcworkspace` hoặc `.xcodeproj`.
2. [ ] Mọi scheme CI cần đều được đánh dấu **Shared**.
3. [ ] Các file `xcshareddata/xcschemes/*.xcscheme` liên quan được commit.
4. [ ] Không phụ thuộc scheme trong `xcuserdata` của một developer.
5. [ ] CI truyền tên scheme tường minh, không chọn scheme đầu tiên.
6. [ ] Build action bao phủ app và các embedded target cần thiết.
7. [ ] Run action dùng đúng executable/build configuration.
8. [ ] Test action có đúng unit/UI test targets hoặc test plans.
9. [ ] Profile action dùng build config đại diện hiệu năng theo policy.
10. [ ] Archive action dùng **Release config** cho candidate production.
11. [ ] Thay đổi scheme có code review và owner.
12. [ ] Tất cả scheme action configs được kiểm trên clean checkout.
13. [ ] Không có debug-only privileged target trong release candidate.
14. [ ] CI scheme name khớp chữ hoa/thường và naming policy.
15. [ ] Có tài liệu **scheme → môi trường → action → configuration**.

### 16.2. Build settings, Xcode và dependency

16. [ ] Xcode version/build number đã ghi và đúng policy.
17. [ ] macOS runner image và Swift/SDK versions được xác định.
18. [ ] `DEVELOPER_DIR`/`xcode-select` trỏ đúng installation.
19. [ ] Simulator runtime và destination có thật trước khi test.
20. [ ] Deployment target không vượt thiết bị/OS được support.
21. [ ] Debug/Release/Staging configs có hiệu lực đúng từng target.
22. [ ] Bundle ID app và extension đúng flavor/môi trường.
23. [ ] Marketing/build versions được phân bổ theo quy tắc kênh.
24. [ ] Không có CI override settings ngoài danh sách được phép.
25. [ ] API endpoint staging/production đúng, không có secret nhúng.
26. [ ] Package.resolved và dependency metadata được commit/review phù hợp.
27. [ ] Swift Package plugins/scripts có nguồn và quyền được tin cậy.
28. [ ] Cache keyed theo toolchain/dependencies và có clean-build lane.

### 16.3. Build, tests và test reports

29. [ ] `xcodebuild -list` có các shared schemes cần chạy.
30. [ ] `-showdestinations` khớp với test matrix.
31. [ ] Simulator build compile/link thành công từ fresh checkout.
32. [ ] Test action thực sự chạy required XCTest suites.
33. [ ] `.xcresult` được lưu theo run ID unique, không overwrite.
34. [ ] Số passed/failed/skipped đúng test contract.
35. [ ] `-only-testing` không vô tình tồn tại trong release gate.
36. [ ] CI dùng exit status đúng, không mất lỗi vì pipeline thiếu `pipefail`.
37. [ ] Tests dùng synthetic account/data, không chạm production.
38. [ ] UI tests có wait/permissions/fixture deterministic, không lệ thuộc sleep may rủi.
39. [ ] Offline DB migration/process death/account switching có integration/device tests.
40. [ ] Device smoke kiểm camera, background, share extension và permissions khi áp dụng.

### 16.4. Signing, provisioning và entitlements

41. [ ] Môi trường ký/Apple Team là tổ chức được phê duyệt.
42. [ ] Signing certificates còn hạn và keychain/private key đúng.
43. [ ] Không commit `.p12`, password, App Store Connect API key.
44. [ ] Release signing jobs không chạy từ untrusted pull requests.
45. [ ] Automatic/manual signing policy được ghi rõ theo target.
46. [ ] App provisioning profile khớp App ID, Team và kênh.
47. [ ] Share/Widget/Notification extensions có identity/profile riêng khi cần.
48. [ ] Embedded app extension Bundle IDs đúng quan hệ với container.
49. [ ] App Groups/Associated Domains/Push entitlements khớp profiles.
50. [ ] Không để staging App Groups/links trong production artifact.
51. [ ] Keychain/secrets chỉ ở restricted runner và đúng access scope.
52. [ ] Không đưa `-allowProvisioningUpdates` vào jobs thiếu quyền/approval.
53. [ ] Không dùng `CODE_SIGNING_ALLOWED=NO` để qua release signing lỗi.
54. [ ] Signing metadata kiểm được mà không log secrets.
55. [ ] Có quy trình renew/revoke certificates/profiles khi hết hạn hoặc lộ.
56. [ ] Thay đổi capabilities hoặc Bundle IDs đều trigger signing/device retest.

### 16.5. Archive, export và symbols

57. [ ] Archive dùng `generic/platform=iOS`/device destination phù hợp.
58. [ ] Archive action thật sự dùng Release config theo policy.
59. [ ] `.xcarchive` có app, frameworks và extensions dự kiến.
60. [ ] Info.plist app/extension có chính xác bundle/version/privacy metadata.
61. [ ] `.xcarchive` và release commit được lưu cùng artifact provenance.
62. [ ] ExportOptions method được xác nhận bằng Xcode help/version.
63. [ ] Export signing/channel hợp lệ với app/extension capabilities.
64. [ ] IPA cuối có checksum và được gắn với bản approval.
65. [ ] dSYM của app, frameworks, extensions được lưu theo UUID/binary.
66. [ ] Không chỉnh sửa source/binary/IPA sau ký nếu không tái tạo/sign theo quy trình.

### 16.6. CI governance và sau phát hành

67. [ ] Pull request validation dùng least privileges và không có production secrets.
68. [ ] Release pipeline chạy từ protected ref/candidate đã review.
69. [ ] Không tự upload từ PR hoặc build chưa qua test gate.
70. [ ] Approval gắn với immutable commit/artifact hash, không chỉ branch.
71. [ ] Test và archive evidence thuộc **cùng candidate**.
72. [ ] CI logs/xcresult screenshots được redacted và access controlled.
73. [ ] Cache không chứa private signing keys hoặc account secrets.
74. [ ] Có owner và audit cho certificate/profile/API key rotation.
75. [ ] App Store/TestFlight upload, processing, review, rollout được theo dõi riêng.
76. [ ] Build number/version phù hợp rule của phân phối tại thời điểm upload.
77. [ ] Staged rollout/feature flag có plan giảm tác động khi có lỗi.
78. [ ] Backend/schema compatibility được kiểm nếu cần rollback/hotfix.
79. [ ] Crash, hang, migration, outbox và account-scope metrics được theo dõi sau phát hành.
80. [ ] Release record chứa source, scheme, Xcode, signing, test results, dSYM và hash IPA.

### 16.7. Nguyên tắc khi checklist phát hiện lỗi

**Fail early** khi sai **scheme, effective config, Bundle ID, secret scope, signing identity, test count hoặc archive provenance**. Không chuyển lỗi bắt buộc thành warning chỉ để giữ pipeline xanh. Nếu một điều kiện không áp dụng (ví dụ không có Share Extension), ghi **N/A** kèm lý do; không xây capability giả chỉ để thỏa checklist.

## 17. Tài liệu kỹ thuật tham khảo

Khi triển khai, cần tra **tài liệu Apple/Xcode và quy định phân phối ứng dụng cập nhật của bản toolchain đang dùng**. Một số flag, ExportOptions keys/methods, tên menu, Xcode Cloud workflow và CLI outputs đổi theo phiên bản; **ví dụ trong bài không thay việc xác minh bằng `xcodebuild -help`**.

| Chủ đề | Nguồn tham khảo |
|---|---|
| Xcode và tổ chức project | [Apple — Xcode documentation](https://developer.apple.com/documentation/xcode) |
| Xcode build schemes | [Apple — Customizing the build schemes for a project](https://developer.apple.com/documentation/xcode/customizing-the-build-schemes-for-a-project) |
| Xcode build settings | [Apple — Build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference) |
| Build bằng dòng lệnh | [Apple — TN2339: Building from the Command Line with Xcode](https://developer.apple.com/library/archive/technotes/tn2339/_index.html) |
| XCTest và test plans | [Apple — XCTest](https://developer.apple.com/documentation/xctest) |
| Xcode testing | [Apple — Testing your apps in Xcode](https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode) |
| Swift Package Manager | [Swift — Package Manager](https://www.swift.org/documentation/package-manager/) |
| Swift package dependencies trong Xcode | [Apple — Adding package dependencies to your app](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app) |
| App signing và provisioning | [Apple — Certificates, Identifiers & Profiles](https://developer.apple.com/help/account/) |
| Phân phối app và archive | [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases) |
| Provisioning profiles | [Apple — Provisioning profiles](https://developer.apple.com/help/account/provisioning-profiles/) |
| App capabilities/entitlements | [Apple — Adding capabilities to your app](https://developer.apple.com/documentation/xcode/adding-capabilities-to-your-app) |
| App extensions | [Apple — App Extension Programming Guide](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/) |
| App Store Connect builds | [Apple — App Store Connect Help](https://developer.apple.com/help/app-store-connect/) |
| Xcode Cloud CI/CD | [Apple — Xcode Cloud](https://developer.apple.com/xcode-cloud/) |
| iOS crash symbolication | [Apple — Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report) |
| GitHub Actions macOS runners | [GitHub Docs — GitHub-hosted runners](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners) |

**Tài liệu trên là địa chỉ tra cứu, không phải chứng nhận đã chạy build.** Các mẫu như `Warehouse.xcworkspace`, `Warehouse-Release`, `macos-15`, `app-store-connect`, `TEAMID1234`, `SIMULATOR_UUID` và `actions/checkout@v4` phải được đối chiếu/điều chỉnh theo **runner, Xcode, signing và tổ chức thật** trước khi thực thi. Không sao chép thông tin nhận dạng hoặc bí mật vào public issue/README để debug.

## 18. Kết luận

**Build iOS bằng Xcode** không chỉ là thao tác **Product → Build** hay lệnh `xcodebuild build`. Một sản phẩm có thể tái lập và phát hành an toàn cần xác định đúng **workspace/project, targets, shared scheme, action configuration, destination, toolchain, dependency lock, signing identity và distribution method**. **Shared scheme** cho developer và CI cùng một hợp đồng; **configuration và effective build settings** phân biệt Debug/Staging/Production; **XCTest/xcresult** cho bằng chứng tests; **xcarchive/IPA/dSYM cùng checksum/provenance** cho bằng chứng đúng candidate được phát hành.

Trong pipeline trưởng thành, validation trên untrusted PR tách khỏi restricted release signing, mỗi product app/extension có entitlements/profiles hợp lệ, và mọi artifact được gắn với **source commit + Xcode version + scheme/config + tests + approval**. Một Simulator build xanh không chứng minh device archive ký đúng; một archive hợp lệ không chứng minh dữ liệu ngoại tuyến an toàn; một IPA đã upload không đồng nghĩa được phát hành hay có thể rollback ngay lập tức trên thiết bị người dùng.

**Điểm cần nhớ:** **Hãy quản lý Xcode scheme như một hợp đồng được review và version-control; build/test bằng cùng một cấu hình có thể xác minh, ký đúng từng target, giữ symbols và nguồn gốc artifacts; chỉ phân phối ứng dụng sau khi các cổng kiểm thử, bảo mật và phê duyệt thực sự đạt.**









