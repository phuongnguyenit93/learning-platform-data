# Xuất dự án iOS sang Xcode rồi kiểm tra định danh ứng dụng, cấu hình ký và khởi động trên thiết bị

> **Chương:** Build và đóng gói  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.  
> **Thực hành:** `kiem-thu-ban-dung` — *Kiểm tra bản phát hành trên thiết bị*. Tất cả số liệu thiết bị ở bài này là **mẫu giả lập để tập ra quyết định**, không phải số đo thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xuất một bản **Unity iOS → Xcode**, chọn đúng target ứng dụng, kiểm tra Bundle Identifier, version/build number, minimum iOS, signing Team và provisioning.
2. Phân biệt **cài mới bản 42** với **nâng cấp bản 41 lên 42**, bảo vệ hồ sơ 3 màn đã mở và 20 pha lê, đồng thời xác minh tùy chọn *giảm chuyển động* mới.
3. Cài, chạy và đọc **nhật ký khởi động trên iPhone/iPad thật**, ghi bằng chứng cấu hình Xcode mà **không tiết lộ khóa ký**.
4. Sử dụng một ma trận nghiệm thu chung để đối chiếu P95 thời gian khung hình lúc đầu/phút 20, bộ nhớ đỉnh, save data, đổi hướng màn và background/foreground khi tải cảnh.
5. Biết các bằng chứng tương ứng cần thu từ **Android merged manifest, Gradle build variant và upgrade install log**, nhưng không trộn một bản Android với kết quả cài iOS.
6. Chẩn đoán trường hợp **Unity WebGL build dùng Brotli** nhưng server thiếu `Content-Encoding`, kiểm tra hai trình duyệt/cache và hành vi audio, keyboard, gamepad sau gesture đầu.
7. Đưa ra quyết định tạm dừng/mở rộng thử dựa trên dữ liệu và thiết kế đường retest riêng cho Android B và iOS C.

## 1. Bắt đầu từ hợp đồng phát hành và hai tuyến kiểm thử

Giả sử **bản 41** của một trò chơi đã có hồ sơ lưu với **3 màn được mở và 20 pha lê**. **Bản 42** bổ sung tùy chọn **giảm chuyển động** (reduced motion) nhưng **không được làm mất dữ liệu cũ**. Nhóm cần chạy hai tuyến **độc lập**:

| Tuyến | Trạng thái thiết bị trước khi thử | Mục tiêu quan sát | Điều tuyệt đối tránh |
| --- | --- | --- | --- |
| **F — Cài mới (fresh install)** | App chưa cài, không có container dữ liệu app cũ được mang vào ca thử. | Bản 42 cài và khởi động; tạo hồ sơ mới; nút, audio/input, scene, giảm chuyển động và hiệu năng hoạt động. | Dùng kết quả fresh để kết luận save bản 41 được nâng cấp đúng. |
| **U — Nâng cấp (in-place update)** | Bản 41 đã được cài và **đã có 3 màn + 20 pha lê**; giữ nguyên app container. | Cài bản 42 **đè lên** bản 41 qua đường nâng cấp phù hợp, mở lại và xác nhận **3 màn + 20 pha lê không đổi**, có tùy chọn mới. | Gỡ app trước khi cài bản 42, reset PlayerPrefs/xóa save hoặc phục hồi dữ liệu mới rồi gọi đó là kiểm thử nâng cấp. |

**Hai tuyến không dùng chung một lần cài làm bằng chứng.** Khi không có đủ hai thiết bị giống nhau, có thể lần lượt chạy F và U sau khi **khôi phục snapshot/hồ sơ gốc một cách có kiểm soát**; mỗi lượt phải ghi rõ bước tạo lại điều kiện ban đầu. Với iOS, không thể dựa vào việc “cài cùng tên app” nếu **Bundle Identifier hoặc Team/signing khác**: có thể xuất hiện hai ứng dụng riêng hoặc quá trình nâng cấp bị từ chối.

### Bộ điều kiện cố định theo đề

- **Cùng scene, cùng đường đi và mức sáng màn hình** trên các lượt đo tương ứng; ghi độ sáng thực tế hoặc mức cài đặt đã chọn.
- Lúc đầu và **phút thứ 20** đều đo **P95 frame time**, không chỉ FPS trung bình.
- Đo **bộ nhớ đỉnh** trên từng thiết bị trong phạm vi phiên đo đã quy định; ghi công cụ và loại memory metric.
- Sau đổi hướng (orientation), chạm thử các nút **sát mép** và kiểm tra safe area; sau khi đưa app về nền **giữa lúc tải scene**, quay lại và kiểm tra state.
- Ghi **device code, hệ điều hành, Unity engine version, build variant, lỗi và trạng thái nhiệt do thiết bị báo nếu có**. Không suy nguyên nhân nhiệt từ việc frame time xấu đi.

<text>**Giới hạn nghiệm thu của bài:** P95 ≤ **33,3 ms**, bộ nhớ đỉnh ≤ **800 MB**, và **không mất tiến trình**. Đây là ngưỡng do nhóm bài tập đặt, không phải mức an toàn hay hiệu năng được Apple/Unity bảo đảm trên mọi thiết bị.</text>

### Luồng bằng chứng

```mermaid
flowchart TD
    A[Unity: khóa cấu hình build 41/42] --> B[Export iOS Xcode project]
    B --> C[Đối chiếu Bundle ID / Version / Signing]
    C --> D{Chọn tuyến riêng}
    D -->|F: cài mới 42| E[Fresh install & first launch]
    D -->|U: 41 đã có save| F[Update in-place lên 42]
    E --> G[UI, scene, P95, memory, input]
    F --> H[So hồ sơ 3 màn / 20 pha lê, reduced motion]
    G --> I[Device logs, crash, orientation, background]
    H --> I
    I --> J[PASS / FAIL / BLOCKED + quyết định retest]
```

## 2. Chuẩn bị Unity và máy Mac trước khi xuất iOS

Để tạo bản chạy trên iPhone/iPad, cần một môi trường có thể dùng **Xcode trên macOS**, Unity Editor kèm **iOS Build Support**, Xcode/SDK tương thích với phiên bản Unity và thiết bị hỗ trợ phiên bản iOS tối thiểu. Quy định Apple Developer về certificate, provisioning, thiết bị thử và kênh phân phối phụ thuộc loại tài khoản và build; không coi một cấu hình development là cấu hình App Store.

### Kiểm tra trong Unity

1. Chọn **iOS** trong **Build Profiles** hoặc **File > Build Settings** tùy phiên bản Unity; chuyển active platform để import lại tài nguyên/compile phù hợp.
2. Trong **Player Settings > Other Settings**, xác định **Bundle Identifier** duy nhất, ví dụ `com.example.studio.coopgame`. Chuỗi này là *ví dụ*, phải dùng ID thật đã đăng ký/phù hợp với team.
3. Khai báo **Version** hiển thị của bản 42 và **iOS Build Number** tăng theo chiến lược release. Ví dụ Version `1.4.2`, Build `42`; đây chỉ là ví dụ minh họa, **không mặc định “bản 42” chính là CFBundleVersion 42** nếu dự án sử dụng quy ước khác.
4. Kiểm tra **Minimum iOS Version**, **scripting backend IL2CPP** và target architecture phù hợp thiết bị/phiên bản Unity. Một iPhone đời cũ không đáp ứng OS tối thiểu thì phải ghi **BLOCKED/không hỗ trợ**, không coi crash.
5. Kiểm tra các scene cần build, addressable assets/content catalog nếu có, input settings, orientation, safe area, graphics API/render pipeline và quyền truy cập thiết bị cần thiết.
6. Chọn **Development Build + script debugging/Profiler** khi chẩn đoán, ghi rõ variant; chạy một lượt **build đại diện phát hành** (không Deep Profile) để xác nhận xu hướng hiệu năng, không so ms từ hai kiểu instrumentation khác nhau.
7. Nếu build 41 và 42 dùng cách lưu khác nhau, chuẩn bị **save schema migration** và test bảo toàn dữ liệu trước khi thử trên hồ sơ gốc.

### Một bảng manifest cấu hình ở mức release

| Mục | Bản 41 để nâng cấp | Bản 42 thử nghiệm | Quy tắc |
| --- | --- | --- | --- |
| iOS Bundle ID | `com.example.studio.coopgame` | **Giữ y hệt** | Bắt buộc để đi cùng ứng dụng/container theo kênh nâng cấp hỗ trợ. |
| Signing Team / app identity | Team A / profile theo bản 41 | Team A / profile tương thích | Không tự thay Team/signing channel rồi kỳ vọng upgrade luôn thành công. |
| Version/build | Ví dụ `1.4.1` / `41` | Ví dụ `1.4.2` / `42` | Build number tăng theo quy trình phân phối và yêu cầu công cụ. |
| Save schema | Ví dụ `schema=1` | Vẫn đọc được `schema=1`, có thể migrate | Không reset `unlockedLevels` hoặc `crystals` khi thêm setting mới. |
| Gameplay defaults | Chưa có `reduceMotion` | Mặc định được xác định rõ, ví dụ `false` | Setting mới có default nhưng **không** ghi đè dữ liệu cũ. |
| Màn/asset | Scene đường đi thử | Cùng scene/đường đi được ghi | Không thay workload ngầm khi so P95. |

**Bằng chứng cần lưu** là bảng đã kiểm tra và artifact/hash có thể truy ra commit, không phải ảnh chứa provisioning private key hay mật khẩu Apple ID.

## 3. Xuất Xcode project đúng cách

Trong Unity, chọn **Build** khi platform là iOS rồi chọn một thư mục Xcode export **riêng cho bản 42**. Với một số workflow có tùy chọn **Append** để thêm thay đổi vào dự án cũ, nhưng trong kiểm thử release nên ưu tiên **export sạch** để tránh để lại cấu hình, plugin hoặc file stale từ bản 41. Không xóa bản export phục vụ đối chiếu khi chưa lưu đủ bằng chứng.

### Cấu trúc và target cần hiểu

Trong các dự án Unity iOS hiện đại thường có:

```text
Unity iOS export/
├── Unity-iPhone.xcodeproj
├── Unity-iPhone.xcworkspace    # có thể xuất hiện nếu tích hợp CocoaPods
├── Unity-iPhone/              # target ứng dụng chính
├── UnityFramework/            # framework chứa Unity runtime/game code
└── Data / Libraries / Plugins  # bố trí tùy phiên bản Unity
```

Đây là **sơ đồ khái niệm**, không phải danh sách file chắc chắn có ở mọi Unity/Xcode version. Khi plugin tạo workspace (chẳng hạn qua CocoaPods), mở **`.xcworkspace`** thay vì `.xcodeproj` riêng để giữ dependency. Kiểm tra **target `Unity-iPhone` hoặc target ứng dụng thực tế** và **target `UnityFramework`**: app identifier, app capabilities và provisioning của **app target** không nên bị nhầm với framework. Các framework/extension khác có thể cần signing hoặc Bundle IDs riêng theo yêu cầu cấu hình.

### Quy trình trong Xcode

1. Mở đúng `.xcodeproj`/`.xcworkspace`; chọn scheme **chạy ứng dụng** và destination là **iPhone/iPad vật lý**, không phải chỉ iOS Simulator.
2. Mở project navigator, chọn **app target** và xem **General > Identity**: `Bundle Identifier`, `Version`, `Build`.
3. Trong **Build Settings**, kiểm tra effective values của `PRODUCT_BUNDLE_IDENTIFIER`, `IPHONEOS_DEPLOYMENT_TARGET`, `SUPPORTED_PLATFORMS`/SDK, target architectures, `DEVELOPMENT_TEAM`, `CODE_SIGN_STYLE` và các biến signing khi cần.
4. Trong **Signing & Capabilities**, chọn đúng Team, cấu hình Automatic hoặc Manual Signing theo quy trình dự án; xác nhận App ID/provisioning/capabilities/entitlements đã khớp.
5. Kiểm tra **Info.plist** sinh ra và các key quyền riêng tư (`NSCameraUsageDescription`, microphone, location, tracking…) **chỉ khi game thực sự dùng tính năng tương ứng**. Không xin toàn bộ quyền “cho chắc”.
6. Cắm máy thử, bật chế độ phát triển theo yêu cầu hệ điều hành, chọn thiết bị trong Xcode và **Build & Run**. Lưu kết quả build/install/launch và error code nếu thất bại.
7. Mở logs của process, xác minh **first scene**, UI/input/audio, save route F/U và các sự kiện pause/resume trên thiết bị.

**Đối chiếu “giá trị hiển thị” với “giá trị hiệu lực”.** Một cấu hình ở Unity Player Settings có thể bị thay đổi qua post-build scripts, project-level `.xcconfig`, build configuration hoặc target override trong Xcode. Nếu gặp mâu thuẫn, kiểm tra **effective build settings của đúng scheme/configuration** và **Info.plist nằm trong app đã build**, không chỉ nhìn một trường text trong Editor.

## 4. Định danh, code signing và provisioning: xác minh từng lớp

Để iOS chấp nhận cài/chạy một app lên thiết bị thật, không chỉ cần một tên hiển thị. Hệ thống kiểm tra **ứng dụng là ai, được team nào ký, provisioning/capabilities có hợp lệ và thiết bị/kênh phân phối có được phép hay không**.

| Thuật ngữ | Ý nghĩa | Bằng chứng hữu ích |
| --- | --- | --- |
| **Bundle Identifier** | Danh tính logic của ứng dụng, ví dụ `com.example.studio.coopgame`. | `PRODUCT_BUNDLE_IDENTIFIER` effective + `CFBundleIdentifier` trong app. |
| **Version** | Phiên bản cho người dùng (`CFBundleShortVersionString`). | Version trên Xcode General + `Info.plist` app đã build. |
| **Build Number** | Số bản dựng (`CFBundleVersion`), dùng phân biệt các bản trong cùng chuỗi phát hành. | Build trong General/Info.plist, bản 42 mới hơn bản 41 theo quy ước release. |
| **Development Team** | Team/identity quản lý ký và phân phối app. | `DEVELOPMENT_TEAM`, Team hiển thị trong Signing & Capabilities. |
| **Signing certificate** | Chứng chỉ chứng minh build được ký theo loại phân phối. | Tên/loại identity được Xcode chọn, kết quả codesign **không lộ khóa riêng**. |
| **Provisioning profile** | Cho phép app ID, capabilities, certificate và (với một số kênh) thiết bị tương ứng. | Profile được Xcode sử dụng, tình trạng valid/expired; **không chia sẻ file chứa thông tin nhạy cảm**. |
| **Entitlements** | Quyền tính năng đi cùng app signing, ví dụ push, app groups, iCloud khi cần. | Signing & Capabilities/effective entitlements, so với App ID đã đăng ký. |
| **Info.plist usage descriptions** | Mô tả mục đích xin quyền cho camera/mic, v.v. | Key tương ứng có nội dung đúng chức năng; kiểm tra prompt khi chạy trên thiết bị. |

### Automatic và Manual Signing

- **Automatically manage signing:** Xcode cố gắng tạo/chọn certificate/provisioning phù hợp Team, App ID, capability và thiết bị, theo quyền của tài khoản. Phù hợp quy trình development khi team cho phép.
- **Manual signing:** đội phát hành chỉ rõ signing identity/profile theo build configuration và kênh (development, ad hoc, distribution…). Phù hợp pipeline kiểm soát chặt, nhưng dễ sai profile đã hết hạn hoặc thiếu device/capability.
- **Debug vs Release** có thể dùng các profile/identity khác nhau. Một bản Debug chạy được trên iPhone không chứng minh bản Archive/TestFlight hay bản Release sẽ ký/cài được.

**Không đưa Apple ID password, private key, file `.p12`, API signing key, token hoặc mật khẩu keychain vào tài liệu, screenshot, issue tracker hay nhật ký.** Khi cần đối chiếu, ghi tên Team/build configuration, loại signing, mã lỗi đã khử dữ liệu nhạy cảm và mã định danh app. Không tắt cơ chế kiểm tra chữ ký hoặc sửa quyền thiết bị trái chính sách để “cho chạy”.

### Kiểm tra bằng lệnh trên Mac khi cần

Những lệnh minh họa dưới đây cần chạy **tại máy Mac có Xcode**, theo đường dẫn/target của **bản export thực tế**, không phải một script đã được chạy trong bài học:

```bash
# Xem cấu hình hiệu lực của target và build configuration.
xcodebuild -project Unity-iPhone.xcodeproj \
  -scheme Unity-iPhone -configuration Debug \
  -showBuildSettings

# Sau khi đã build, xem metadata của app bundle đã sinh.
/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleIdentifier' \
  /path/to/BuiltApp.app/Info.plist
/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleShortVersionString' \
  /path/to/BuiltApp.app/Info.plist
/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleVersion' \
  /path/to/BuiltApp.app/Info.plist

# Xem thông tin chữ ký/entitlements nếu pipeline cho phép.
codesign -dv --verbose=2 /path/to/BuiltApp.app
codesign -d --entitlements :- /path/to/BuiltApp.app
```

Nếu dự án có **workspace do CocoaPods tạo**, thay `-project ...xcodeproj` bằng `-workspace ...xcworkspace` và dùng đúng scheme. `-showBuildSettings` in nhiều biến môi trường; **không chia sẻ raw output công khai** nếu có đường dẫn/tài khoản hoặc cấu hình nhạy cảm. `codesign` cho phép kiểm tra chữ ký của app đã build; output không chứng minh logic gameplay đúng hay save migration thành công.

### Lỗi signing thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| “No profiles for…” | App ID/team/profile chưa khớp hoặc thiếu thiết bị/kênh phù hợp. | Kiểm tra Bundle ID, Team, Automatic/Manual Signing và quyền tài khoản. |
| “Signing requires a development team” | App target chưa chọn Team. | Gán Team hợp lệ cho app target/build configuration. |
| Capability/entitlement mismatch | Bật quyền trên target nhưng App ID/provisioning chưa hỗ trợ. | Đồng bộ capabilities với cấu hình Developer Portal/provisioning, tạo lại theo quy trình. |
| Có app mới song song bản 41 | Bundle Identifier của bản 42 khác. | Sửa về đúng định danh phát hành khi thử đường upgrade. |
| Cài update bị từ chối | Signing identity/team/distribution profile hoặc version/install source không tương thích. | Xác minh kênh cài, team/app identity, log cài; **không gỡ bản 41** để che lỗi nâng cấp. |
| Build Xcode được nhưng không chạy trên máy | OS/architecture/scheme/device permission/signing hoặc crash ở startup. | Đối chiếu device logs, minimum OS, Developer Mode, crash report, scene startup. |

## 5. Chạy trên iPhone/iPad thật và thu log khởi động

1. **Chuẩn bị thiết bị:** ghi mã ẩn danh như `IOS-C`, model, OS, dung lượng còn trống, pin và điều kiện nhiệt nếu có; dùng cáp/connection tin cậy, bật **Developer Mode** nếu iOS yêu cầu và chấp nhận trust theo chỉ dẫn hệ thống.
2. **Chọn đúng đích:** Xcode destination là iPhone/iPad thật, scheme app, build configuration dự định thử, Team/provisioning hợp lệ.
3. **Build & Run:** theo dõi compile, sign, install, launch; nếu thất bại, lưu **bước hỏng cụ thể**, không gộp tất cả thành “Unity build lỗi”.
4. **Ghi log** từ Xcode Debug Console / Devices and Simulators / device console hoặc crash reports phù hợp. Ghi timestamp, build ID, bundle ID, app version/build, tên scene được tải và các exception đầu tiên.
5. **Chụp mốc first usable frame:** từ launch đến khi scene đầu nhận input, âm thanh/tài nguyên sẵn sàng theo tiêu chí game; không đồng nhất launch success với gameplay ready.
6. **Thử bàn phím/chuột/touch/gamepad theo thiết bị:** ghi trạng thái trước **thao tác đầu tiên** và sau thao tác ấy, kể cả khi input/âm thanh bị khóa vì OS hoặc UI focus. Không giả định mọi tay cầm đều được iOS hỗ trợ.
7. **Pause/resume:** đưa app xuống nền **trong lúc tải scene** theo ca thử; trở lại foreground, xác minh dữ liệu save, progress, UI không bị treo và input không phát lại hai lần.
8. **Orientation/safe area:** chuyển hướng màn nếu app cho phép, chạm các nút sát mép/cạnh notch và kiểm tra text/UI không bị che.

### Mẫu nhật ký thiết bị

```text
TESTCASE=U-IOS-C-42
DEVICE_CODE=IOS-C
OS=iOS <ghi phiên bản đo thực>
UNITY_ENGINE=<version>  XCODE=<version>
BUILD_VARIANT=Debug-or-Release  APP_BUILD=42
BUNDLE_ID=com.example.studio.coopgame
INSTALL_ROUTE=upgrade  BASE_BUILD=41
LAUNCH=success|failure
SCENE_LOAD=begin|complete|failed
BACKGROUND=while-scene-loading  FOREGROUND=recovered|failed
SAVE_BEFORE=3-levels,20-crystals
SAVE_AFTER=<đọc từ lưu trữ thật>
FIRST_INPUT=touch|keyboard|gamepad  AUDIO=<state>
ERROR_CODE=<nếu có>
```

Đây là **mẫu định dạng**, không phải log thật. Những trường có dấu `<...>` phải điền từ bằng chứng; nếu chưa biết, ghi `NOT_MEASURED` chứ không sáng tác. Không log `deviceUniqueIdentifier`, Apple ID, token, file save nhạy cảm hoặc khóa ký.

### Không đánh đồng các loại lỗi khởi động

**Build failure** ở Xcode, **signing failure**, **installation failure**, **launch crash**, **scene load error**, **permission denied** và **lỗi migration save** là các cột nguyên nhân khác nhau. Nếu app mở ra được nhưng còn 10 pha lê thay vì 20, đó là **lỗi dữ liệu khi nâng cấp**, không phải chứng cứ signing đã hỏng.

## 6. Cài mới và nâng cấp iOS: kiểm soát định danh và dữ liệu lưu

### Tuyến F — Cài mới bản 42

1. Xác nhận máy **không có app**/container từ lượt thử trước theo quy trình test (hoặc dùng máy/snapshot sạch). Ghi đã xóa theo đúng quy trình, không gọi đây là tuyến U.
2. Cài bản 42 bằng kênh thử được cấp phép (Xcode development install, TestFlight hoặc kênh phân phối phù hợp); ghi app identity, build và trạng thái sign/install.
3. Mở app, tạo hồ sơ mới, đi qua scene/đường đi và xem tùy chọn **giảm chuyển động** có xuất hiện với giá trị mặc định mà sản phẩm đã quy định.
4. Đo P95 frame time ở **phút đầu và phút 20**, bộ nhớ đỉnh, đổi orientation/safe area và nền/tiền cảnh khi tải scene. Ghi lỗi đầu phiên và sau khi trở lại foreground.
5. Đây là kết quả **fresh-install bản 42**; không thể từ đó suy “migrator giữ 20 pha lê” vì máy chưa có hồ sơ bản 41.

### Tuyến U — Nâng cấp nguyên trạng từ bản 41

1. **Chuẩn bị hồ sơ gốc:** trên máy thử, cài **bản 41**, tạo đúng **3 màn đã mở, 20 pha lê**. Chụp snapshot/bản sao có kiểm soát của file save/giá trị trước nâng cấp, ghi save schema và bản build 41. Với dữ liệu cloud, xác nhận nguồn đồng bộ và phiên tài khoản test để tránh nhầm máy với server.
2. **Lưu bản sao hồ sơ gốc** ở nơi được phép, để retest khi phát hiện lỗi; không sửa bản sao trong khi chạy. Không ghi token, tài khoản hoặc dữ liệu cá nhân vào artifact QA.
3. Xác minh bản 42 giữ **Bundle Identifier và signing identity/channel thích hợp** cho cập nhật, build number theo quy trình tăng, save location ổn định và có migration đọc phiên bản cũ.
4. **Cài đè bản 42 mà không uninstall bản 41.** Nếu installation error, ghi FAIL của đường nâng cấp; không giải quyết bằng cách gỡ rồi thử lại, vì hành động đó hủy điều kiện test.
5. Mở bản 42, kiểm tra đúng **3 màn và 20 pha lê**, sau đó tìm tùy chọn *giảm chuyển động*. Nếu setting mới có default `false`, người chơi có thể bật lên, lưu, thoát và mở lại để xác minh giá trị mới được giữ **mà không sửa tiến trình cũ**.
6. Lặp cùng scene/đường đi/độ sáng, đo hiệu năng và tương tác như tuyến F nhưng **ghi riêng đường U**. Kiểm tra `OnApplicationPause`/resume khi SceneManager/Addressables đang tải.
7. Nếu mất pha lê, **dừng retest trên hồ sơ bị hỏng**, khôi phục bản sao bản 41 rồi thử lại đường nâng cấp bằng chính điều kiện tái hiện. Không “chữa” bản test bằng cách thủ công cộng lại pha lê trước khi tìm nguyên nhân.

### Tại sao giữ Bundle ID chưa đủ?

Trên iOS, giữ cùng Bundle ID thường giúp hệ thống nhận diện **cùng app** và bảo toàn container trong đường nâng cấp được hỗ trợ. Tuy nhiên, việc cài đè còn phụ thuộc **team/signing/distribution**, và giữ container **không chứng minh** code phiên bản 42 đã đọc đúng file/schema, không ghi đè giá trị hay không nhận cloud save cũ. Một số game dùng nhiều kho lưu (PlayerPrefs, JSON ở `Application.persistentDataPath`, iCloud/backend), vì vậy phải ghi rõ **nguồn dữ liệu thật của 20 pha lê**.

### Những quy tắc save không nên vi phạm

- Khi schema 42 thêm `reduceMotion`, chọn **giá trị mặc định** cho người nâng cấp nhưng không reset `unlockedLevels/crystals`.
- Tách **deserialize / migration / validation / write-back**; nên lưu bản sao trước khi ghi đè, ghi file tạm và thay thế sau khi kiểm tra thành công theo khả năng filesystem/platform.
- Nếu đọc file save lỗi, **không im lặng tạo hồ sơ rỗng rồi ghi đè** hồ sơ cũ. Chuyển sang trạng thái recovery/diagnostics.
- Đảm bảo một sự kiện “đổi scene/ứng dụng background” không làm hai nhánh lưu song song ghi đè dữ liệu mới bằng state cũ.
- Nếu nguồn quyền lợi có server authority, đối chiếu transaction/revision. Không tin số pha lê do client tự chỉnh trong PlayerPrefs là bằng chứng chính thức của tài khoản thật.

## 7. C# — logic bảo toàn hồ sơ và kiểm tra nâng cấp bằng NUnit

Ví dụ dùng hai version dữ liệu **thuần C#** để minh họa nguyên tắc migrate và kiểm chứng; nó **không tự đọc/ghi file save của game thật**, vì mỗi dự án phải có repository, schema và xử lý cloud conflict riêng.

Tạo **`ReleaseProfileRules.cs`**:

```csharp
using System;

[Serializable]
public sealed class ProfileV41
{
    public int unlockedLevels;
    public int crystals;
}

[Serializable]
public sealed class ProfileV42
{
    public int schemaVersion = 42;
    public int unlockedLevels;
    public int crystals;
    public bool reduceMotion;
}

public enum UpgradeAudit
{
    Pass,
    MissingProfile,
    ProgressMismatch
}

public static class ReleaseProfileRules
{
    public static ProfileV42 MigrateFrom41(
        ProfileV41 original, bool defaultReduceMotion)
    {
        if (original == null ||
            original.unlockedLevels < 0 ||
            original.crystals < 0)
            throw new ArgumentException(
                "Hồ sơ bản 41 không hợp lệ.", nameof(original));

        return new ProfileV42
        {
            schemaVersion = 42,
            unlockedLevels = original.unlockedLevels,
            crystals = original.crystals,
            reduceMotion = defaultReduceMotion
        };
    }

    // Dùng trên snapshot TRƯỚC/Sau cùng một ca upgrade.
    // Khi gameplay chưa tiêu/nhận pha lê, kiểm tra exact match.
    public static UpgradeAudit Compare(
        ProfileV41 before, ProfileV42 after)
    {
        if (before == null || after == null)
            return UpgradeAudit.MissingProfile;

        if (after.unlockedLevels != before.unlockedLevels ||
            after.crystals != before.crystals)
            return UpgradeAudit.ProgressMismatch;

        return UpgradeAudit.Pass;
    }
}
```

**Tại sao phải so sánh snapshot trước/sau?** Nếu bản 42 cài mới tạo 3 màn và 20 pha lê, kết quả cuối **tình cờ giống** bản 41, nhưng không chứng minh dữ liệu thực đã được đọc. Ở tuyến U, phải lưu bằng chứng hồ sơ **trước** và đối chiếu **sau**; tốt hơn nữa là có ID/revision nội bộ hoặc marker migration để biết đúng bản save đã được nạp, trong giới hạn bảo mật và riêng tư của hệ thống.

Tạo **`ReleaseProfileRulesTests.cs`** trong Edit Mode test assembly:

```csharp
using NUnit.Framework;

public sealed class ReleaseProfileRulesTests
{
    [Test]
    public void Upgrade41To42_PreservesThreeLevelsAndTwentyCrystals()
    {
        var before = new ProfileV41
        {
            unlockedLevels = 3,
            crystals = 20
        };

        ProfileV42 after =
            ReleaseProfileRules.MigrateFrom41(
                before, defaultReduceMotion: false);

        Assert.AreEqual(42, after.schemaVersion);
        Assert.AreEqual(3, after.unlockedLevels);
        Assert.AreEqual(20, after.crystals);
        Assert.IsFalse(after.reduceMotion);
        Assert.AreEqual(UpgradeAudit.Pass,
            ReleaseProfileRules.Compare(before, after));
    }

    [Test]
    public void IosC_WithTenCrystals_IsAProgressMismatch()
    {
        var before = new ProfileV41
        {
            unlockedLevels = 3,
            crystals = 20
        };
        var after = new ProfileV42
        {
            unlockedLevels = 3,
            crystals = 10,
            reduceMotion = true
        };

        Assert.AreEqual(UpgradeAudit.ProgressMismatch,
            ReleaseProfileRules.Compare(before, after));
    }

    [Test]
    public void MigrationDoesNotMutateOriginalSnapshot()
    {
        var before = new ProfileV41
        {
            unlockedLevels = 3,
            crystals = 20
        };
        ProfileV42 after =
            ReleaseProfileRules.MigrateFrom41(before, true);
        after.crystals = 10;

        Assert.AreEqual(20, before.crystals);
    }

    [Test]
    public void MissingProfileMustNotPassSilently()
    {
        Assert.AreEqual(UpgradeAudit.MissingProfile,
            ReleaseProfileRules.Compare(null, new ProfileV42()));
        Assert.Throws<System.ArgumentException>(
            () => ReleaseProfileRules.MigrateFrom41(null, false));
    }
}
```

**Tầng kiểm thử:** NUnit chỉ chứng minh **quy tắc dữ liệu thuần**; không chứng minh `Application.persistentDataPath`, iOS container, PlayerPrefs, cloud save, Xcode signing hay chính sách background write của game hoạt động. Muốn đóng ca U, phải chạy **bản 41 thật → install bản 42 thật → đọc save thật** trên thiết bị, với hồ sơ gốc có thể khôi phục.

## 8. C# — ghi sự kiện khởi động, đổi hướng và đưa app về nền

Trên thiết bị thật, một lỗi như “mất âm thanh sau khi quay lại từ nền” cần timestamp và trạng thái cụ thể, không chỉ một ảnh chụp khi app đã ổn định. Đoạn mã dưới đây **không thu dữ liệu nhận dạng thiết bị** và chỉ ghi ở các **sự kiện đổi trạng thái**, tránh spam log mỗi frame.

Tạo **`ReleaseDeviceSmokeProbe.cs`**:

```csharp
using System;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ReleaseDeviceSmokeProbe : MonoBehaviour
{
    [SerializeField] private string testDeviceCode = "IOS-C";
    private bool sceneLoading;
    private bool firstInputReported;
    private ScreenOrientation lastOrientation;
    private Rect lastSafeArea;

    private void Awake()
    {
        lastOrientation = Screen.orientation;
        lastSafeArea = Screen.safeArea;
        LogEvent("app-awake");
    }

    private void Start()
    {
        LogEvent("first-scene-started");
    }

    private void Update()
    {
        // Chỉ log khi dimensions/safe area/orientation thực sự đổi.
        Rect currentSafe = Screen.safeArea;
        if (lastOrientation != Screen.orientation ||
            lastSafeArea != currentSafe)
        {
            lastOrientation = Screen.orientation;
            lastSafeArea = currentSafe;
            LogEvent("orientation-or-safe-area-changed");
        }
    }

    // Gọi từ SceneLoader thực tế TRƯỚC/Sau tải cảnh.
    public void NoteSceneLoadBegin()
    {
        sceneLoading = true;
        LogEvent("scene-load-begin");
    }

    public void NoteSceneLoadComplete()
    {
        sceneLoading = false;
        LogEvent("scene-load-complete");
    }

    // Gọi một lần từ Input Action / UI event của game.
    // source là tên loại input, KHÔNG phải raw key text cá nhân.
    public void NoteFirstInput(string source)
    {
        if (firstInputReported)
            return;

        firstInputReported = true;
        LogEvent("first-input-" + source);
    }

    private void OnApplicationPause(bool paused)
    {
        LogEvent(paused ? "app-background" : "app-foreground");
    }

    private void OnApplicationFocus(bool focused)
    {
        LogEvent(focused ? "focus-gained" : "focus-lost");
    }

    private void LogEvent(string eventName)
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log(
            $"[RELEASE_TEST] tsUtc={DateTime.UtcNow:O} " +
            $"device={testDeviceCode} " +
            $"event={eventName} " +
            $"appId={Application.identifier} " +
            $"appVersion={Application.version} " +
            $"unity={Application.unityVersion} " +
            $"scene={SceneManager.GetActiveScene().name} " +
            $"sceneLoading={sceneLoading} " +
            $"screen={Screen.width}x{Screen.height} " +
            $"orientation={Screen.orientation} " +
            $"safeArea={Screen.safeArea} " +
            $"audioPaused={AudioListener.pause}");
#endif
    }
}
```

### Cách dùng và giới hạn

- Gắn lên một GameObject tồn tại trong **đoạn cần quan sát**; nếu scene loader thay scene làm component biến mất, quản lý vòng đời bằng một **đối tượng chuyên dụng được giữ qua scene** hoặc ghi sự kiện từ service log thuộc ứng dụng. Không thêm `DontDestroyOnLoad` cho nhiều bản clone.
- `NoteSceneLoadBegin/Complete` **phải được gọi từ code tải cảnh thật**. Đoạn probe không tự nhận biết chính xác lúc Addressables/AsyncOperation hoàn tất; nếu thiếu callback, `sceneLoading` có thể sai.
- `OnApplicationPause` và `OnApplicationFocus` là các tín hiệu có thể xuất hiện theo thứ tự khác nhau tùy OS. Đừng thiết kế hồi phục dựa trên giả định cả hai callback đều được gọi đúng một lần.
- Trạng thái `AudioListener.pause` **không đo được audio output thật**. Sau gesture đầu, người thử vẫn phải **nghe** âm thanh và xem cấu hình audio/mute/headphone/OS interruptions. Tương tự, probe chỉ biết loại input mà game thông báo, không chứng minh kết nối gamepad vật lý.
- `DateTime.UtcNow` là timestamp để ghép log; để đo duration ổn định trên cùng tiến trình, dùng đồng hồ monotonic như `Time.realtimeSinceStartup`. Không suy thời gian pause từ hai đồng hồ hệ thống của hai thiết bị chưa đồng bộ.
- Ghi sự kiện trước/sau thao tác đầu tiên ở **cả iOS, Android và WebGL khi nền tảng hỗ trợ**; WebGL có ràng buộc gesture/focus riêng được trình bày ở mục 11.

## 9. Đo P95, bộ nhớ đỉnh và đặt quyết định nghiệm thu

Ngưỡng bài tập: **P95 ≤ 33,3 ms**, **peak memory ≤ 800 MB** và **không mất tiến trình**. Để so được các thiết bị, phải xác định thống nhất khung thời gian/công cụ:

1. Bắt đầu cùng scene/đường đi, cùng mức sáng, quality settings, resolution hoặc ghi rõ khác biệt do thiết bị.
2. Lấy **mẫu frame time** trong cửa sổ **phút đầu** và cửa sổ quy định tại **phút 20** (ví dụ, cửa sổ một phút bắt đầu tại mốc 20:00 kể từ lúc vào scene). Ghi mốc bắt đầu/kết thúc thực tế, số frame và loại metric (CPU, GPU hay tổng render).
3. Tính P95 theo định nghĩa công cụ; với danh sách frame time được sắp tăng, một cách minh họa là chọn phần tử ở vị trí **ceil(0,95 × N)**. Dùng cùng phương pháp cho mọi thiết bị.
4. Đo bộ nhớ đỉnh bằng công cụ phù hợp nền tảng (Profiler/Memory Profiler, công cụ OS như Xcode Instruments hoặc Android profiler); ghi **loại memory** (process footprint/resident/native/managed) chứ không so con số không cùng định nghĩa.
5. Ghi trạng thái nhiệt **do thiết bị báo nếu có**, mức pin/nguồn và điều kiện phòng; không bịa nhiệt độ °C hoặc coi “P95 tăng” là đủ chứng minh thermal throttling.
6. Đọc save trước/sau nâng cấp ở đúng kho dữ liệu. Nếu app crash hoặc save mất, **FAIL** dù số ms/RAM có thể đạt.

### Hàm đánh giá mẫu (không tự chạy Profiler)

Tạo **`ReleaseAcceptancePolicy.cs`**:

```csharp
using System;

[Flags]
public enum ReleaseFailure
{
    None = 0,
    FrameTime = 1,
    PeakMemory = 2,
    SaveIntegrity = 4
}

public static class ReleaseAcceptancePolicy
{
    public const double P95LimitMs = 33.3;
    public const double PeakMemoryLimitMb = 800.0;

    // Áp dụng cho tuyến U đã có snapshot 3 màn/20 pha lê,
    // khi không có giao dịch gameplay thay đổi hai giá trị đó.
    public static ReleaseFailure EvaluateUpgrade(
        double firstMinuteP95Ms,
        double minute20P95Ms,
        double peakMemoryMb,
        int unlockedLevels,
        int crystals)
    {
        ReleaseFailure failure = ReleaseFailure.None;

        if (double.IsNaN(firstMinuteP95Ms) ||
            double.IsNaN(minute20P95Ms) ||
            firstMinuteP95Ms < 0 || minute20P95Ms < 0 ||
            firstMinuteP95Ms > P95LimitMs ||
            minute20P95Ms > P95LimitMs)
            failure |= ReleaseFailure.FrameTime;

        if (double.IsNaN(peakMemoryMb) ||
            peakMemoryMb < 0 ||
            peakMemoryMb > PeakMemoryLimitMb)
            failure |= ReleaseFailure.PeakMemory;

        if (unlockedLevels != 3 || crystals != 20)
            failure |= ReleaseFailure.SaveIntegrity;

        return failure;
    }
}
```

**Hàm này chỉ kiểm tra các số liệu đã được đo/nhập đúng ngữ nghĩa.** Không nên gọi `EvaluateUpgrade` với một bản **fresh install** chưa có hồ sơ bản 41. Production cần truyền **snapshot trước/sau** thay vì mặc định mọi tài khoản có đúng 3 màn/20 pha lê; code dùng các số đó vì bài thực hành yêu cầu đúng bộ dữ kiện này.

Tạo **`ReleaseAcceptancePolicyTests.cs`**:

```csharp
using NUnit.Framework;

public sealed class ReleaseAcceptancePolicyTests
{
    [Test]
    public void AndroidA_AllThreeCriteriaPass()
    {
        Assert.AreEqual(ReleaseFailure.None,
            ReleaseAcceptancePolicy.EvaluateUpgrade(
                26, 31, 640, 3, 20));
    }

    [Test]
    public void AndroidB_FailsFrameTimeAndMemory()
    {
        ReleaseFailure failures =
            ReleaseAcceptancePolicy.EvaluateUpgrade(
                30, 46, 920, 3, 20);

        Assert.IsTrue((failures & ReleaseFailure.FrameTime) != 0);
        Assert.IsTrue((failures & ReleaseFailure.PeakMemory) != 0);
        Assert.IsFalse((failures & ReleaseFailure.SaveIntegrity) != 0);
    }

    [Test]
    public void IosC_FailsOnlySaveIntegrity()
    {
        Assert.AreEqual(ReleaseFailure.SaveIntegrity,
            ReleaseAcceptancePolicy.EvaluateUpgrade(
                21, 27, 700, 3, 10));
    }

    [Test]
    public void BoundaryValuesAreAllowed()
    {
        Assert.AreEqual(ReleaseFailure.None,
            ReleaseAcceptancePolicy.EvaluateUpgrade(
                33.3, 33.3, 800, 3, 20));
    }
}
```

**NUnit PASS chỉ xác nhận phép phân loại theo dữ kiện giả lập.** Nó không thay thế Profiler chạy 20 phút, iOS Instruments, bản manifest thực, thao tác cài nâng cấp, xác nhận app không crash hoặc người thử bấm nút sát mép màn hình.

## 10. Android: đối chiếu merged Manifest, Gradle variant và lịch sử cài nâng cấp

Bài có Android A và Android B để đưa ra quyết định phát hành đa nền tảng. **Đây là nhánh kiểm tra Android độc lập**, không phải bước chạy Xcode. Hai tuyến F/U vẫn phải tách như mục 1.

### Vì sao xem file Manifest sau khi merge?

Unity có thể sinh `AndroidManifest.xml` từ Player Settings; Android library, Gradle plugins hoặc AAR cũng có thể đóng góp/chỉnh sửa manifest. File nguồn trong Unity **không nhất thiết là manifest cuối cùng được đóng vào app**.

| Thành phần | Cần so ở Android | Khác biệt với iOS |
| --- | --- | --- |
| Application ID / package name | Effective `applicationId` cho variant, manifest/bundle đã build, package cài trên máy. | Tương ứng về mục đích định danh với iOS Bundle ID, nhưng **không phải cùng một chuỗi bắt buộc**. |
| Version | `versionCode`/`versionName` cuối cùng, đủ điều kiện nâng cấp. | iOS dùng `CFBundleVersion`/`CFBundleShortVersionString`. |
| Permissions | Các `uses-permission` sau merge (Internet, microphone, camera khi cần). | iOS yêu cầu Usage Description và entitlements/provisioning theo quyền tương ứng. |
| Components | Activity, intent filters, exported flags, provider/service và manifest placeholders. | iOS tổ chức Info.plist, entitlements và app lifecycle khác. |
| Build variant | Debug/Release, product flavors, minify, scripting backend/ABI và resource splits. | iOS dùng Xcode build configuration, scheme, archive/export signing. |
| Ký bản update | **Cùng applicationId + chứng chỉ ký/lineage được Android cho phép**; versionCode theo quy tắc update. | iOS cần app identity/team/signing/distribution phù hợp. |

### Quy trình bằng chứng Android

1. Ghi **Gradle variant** thật được build/cài: ví dụ `release`, `debug` hoặc `flavorRelease`. Cùng mã nguồn nhưng variant khác có thể khác `applicationIdSuffix`, permissions, backend, minify và endpoints.
2. Trong Android Studio/Gradle output, mở **Merged Manifest** của **đúng variant**; đối chiếu package/applicationId, minSdk, permissions, exported components và mục plugin đã thêm. Có thể inspect manifest được đóng trong APK/AAB bằng công cụ phù hợp, không chỉ file nguồn trước merge.
3. Cài bản 41 với **package và chứng chỉ** theo đường cập nhật đã định, tạo hồ sơ **3 màn/20 pha lê**, lấy snapshot gốc.
4. Cài **bản 42 đè lên bản 41** bằng APK/AAB/managed store path tương thích. Ghi **nhật ký lệnh cài** hoặc trạng thái Play Store track và lỗi `INSTALL_FAILED_UPDATE_INCOMPATIBLE`/`VERSION_DOWNGRADE` nếu gặp; không uninstall chỉ để cài thành công.
5. Chạy cùng scene/đường đi/độ sáng, ghi P95 phút đầu/phút 20, memory peak, orientation edge UI và background giữa scene load; đọc save sau nâng cấp.
6. Nếu B chậm và tăng RAM, thu bằng chứng **CPU/GPU/GC/native memory**, allocations và OS memory pressure. Nếu thiết bị có thermal status API, ghi trạng thái được báo; nếu không, đánh dấu `NOT_AVAILABLE`.

### Ví dụ lệnh kiểm tra (chỉ minh họa, không chạy trong bài)

```bash
# Trên máy có Android SDK/ADB và đúng thiết bị thử.
adb devices
adb shell dumpsys package com.example.studio.coopgame

# Nếu dùng APK thử nghiệm có đủ điều kiện cập nhật:
adb install -r path/to/game-42.apk

# Lọc log của lần khởi động/nâng cấp theo PID/tag do game phát.
adb logcat
```

**Lưu ý:** `adb install -r` không vượt qua quy tắc **chữ ký/version/package**. Nếu thất bại, lưu nguyên lỗi; **không** chạy `adb uninstall` trên thiết bị của tuyến U. Việc cài AAB thường thông qua công cụ phân phối hoặc bundletool/splits phù hợp, không nhất thiết giống cài một APK.

### Khi nào Android A/B được coi đạt?

Đọc cả **hai mốc P95** và **memory peak** của cùng thiết bị. Android A P95 **26 → 31 ms**, peak **640 MB**, nâng cấp giữ **3 màn + 20 pha lê**: đạt **các chỉ số trong bảng giả lập**. Android B P95 **30 → 46 ms**, peak **920 MB**, dù vẫn giữ đủ tiến trình: **không đạt cả khung hình ở phút 20 và bộ nhớ**. Không kết luận nguyên nhân là nhiệt chỉ vì P95 tăng 16 ms; phải đo thêm trạng thái nhiệt/CPU/GPU/GC nếu có.

## 11. WebGL: xác minh Brotli, HTTP headers, cache và thao tác đầu tiên

Bản WebGL trong tình huống thực hành có một lỗi riêng: **server thử nghiệm phục vụ tài nguyên đã nén Brotli, nhưng thiếu metadata mã hóa nội dung; không bật fallback decompression của Unity**. Khi đó trình duyệt có thể không giải nén như loader kỳ vọng, dẫn tới lỗi tải JS/Wasm/data. Đây là **lỗi cấu hình phân phối WebGL**, không phải lỗi code signing iOS.

### Vì sao phần mở rộng `.br` là chưa đủ?

Máy chủ cần thông báo cho browser rằng **body đang được nén** bằng Brotli. Trình duyệt xử lý giải nén ở tầng HTTP khi nhận đúng `Content-Encoding: br`. `Content-Type` còn phải tương ứng **loại nội dung sau khi giải nén** để loader/Wasm hoạt động đúng.

| Asset Unity WebGL (ví dụ) | HTTP `Content-Encoding` | HTTP `Content-Type` mong đợi |
| --- | --- | --- |
| `Build/game.framework.js.br` | `br` | `application/javascript` |
| `Build/game.loader.js` (nếu **không nén**) | **Không đặt** `br` | `application/javascript` |
| `Build/game.wasm.br` | `br` | `application/wasm` |
| `Build/game.data.br` | `br` | `application/octet-stream` |
| `Build/config.json.br` (nếu có) | `br` | `application/json` |

**Đây là các đường dẫn minh họa.** Các tên file/hash và bộ đuôi phụ thuộc Unity version, compression options và build template. Đừng gắn `Content-Encoding: br` cho một response **không nén thật**, cũng đừng nhận một file `.gz` rồi gắn `br`. `Content-Encoding` mô tả cách **đóng gói/nén** của HTTP body, không phải cơ chế mã hóa bảo mật.

### Đọc response thật, không đoán theo file trên đĩa

Với **hai trình duyệt khác nhau** được hỗ trợ bởi sản phẩm:

1. Mở trang WebGL trong tab sạch hoặc browser profile thử riêng, bật DevTools **Network** và **Disable cache** khi DevTools mở; làm sạch Cache Storage/service worker/IndexedDB có liên quan theo quy trình thử nếu muốn một ca **cold load** thật.
2. Tải bản 42 qua URL build test. Chọn request **Wasm, framework.js, data**; ghi HTTP status, response `Content-Encoding`, `Content-Type`, transferred size, caching headers và thời điểm loader báo lỗi.
3. Với cấu hình lỗi đã cho, cần thấy **thiếu `Content-Encoding: br` ở response Brotli**; browser/Unity loader không được giả định biết nén chỉ nhờ hậu tố file. Ghi lỗi và **FAIL**, không “chữa” bằng cách bật decompression fallback vì đề xác định fallback **không bật**.
4. Sửa cấu hình server/CDN để trả **đúng response headers và body**, kiểm tra lại sau khi invalidate/purge cache phù hợp. Nếu build đổi phiên bản, dùng tên file/hash hoặc cache policy để không tải nhầm asset cũ.
5. Lặp **cold load** trên cả hai browser. Sau đó **Reload** và xác minh **bản 42 thật sự** được tải (build ID/hash đúng), không lấy bản 41 từ HTTP cache, service worker hay Unity Data Caching.
6. Khi trang đã chạy, kiểm tra trạng thái **âm thanh, bàn phím và gamepad** trước thao tác đầu tiên và sau click/tap/press đầu. Âm thanh Web Audio có thể cần user gesture; keyboard cần focus canvas; Gamepad API có thể chỉ báo thiết bị sau một thao tác theo chính sách browser. Không coi “chưa phát âm thanh trước click” là lỗi build nếu browser cố ý chặn autoplay.

### Ví dụ response headers **đúng** cho file đã nén

```http
HTTP/1.1 200 OK
Content-Type: application/wasm
Content-Encoding: br
Cache-Control: public, max-age=3600
Vary: Accept-Encoding

<body là dữ liệu Brotli của tệp wasm>
```

`Vary: Accept-Encoding` đặc biệt hữu ích khi CDN có thể phục vụ nhiều cách nén cho cùng URL; response phải phù hợp với `Accept-Encoding` mà client hỗ trợ. Nếu server phục vụ `.br` tĩnh qua URL riêng, vẫn phải xác nhận browser có hỗ trợ `br` và **body đúng định dạng**. Không dùng response 304 đơn lẻ để kết luận Content-Type/Encoding của payload mới; cần xem **200 response ở lượt tải thực**, cùng cache metadata khi reload.

### Ví dụ kiểm tra headers bằng curl (không thay thử trong browser)

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: br' \
  'https://example.invalid/Build/game.wasm.br'
```

`example.invalid` là **địa chỉ minh họa không hoạt động**. Trong dự án, thay bằng endpoint thử nghiệm do nhóm kiểm soát. Lệnh in **headers của GET response** để đối chiếu; nếu URL có redirect/CDN, theo dõi request cuối cùng và cache policy. Chỉ nhìn output `curl` vẫn chưa chứng minh Unity WebGL thực sự compile/run trên browser; cần làm các bước ở trên.

### Nhầm lẫn phổ biến khi sửa lỗi WebGL

- Server đã gửi `Content-Encoding: br` nhưng `Content-Type` của Wasm sai; browser có thể không hỗ trợ đường streaming compilation như kỳ vọng.
- CDN trả `200` với file cũ vì cache key/version không đổi; cần log build ID, response URL/hash và purge/invalidation đúng.
- Trình duyệt cache trống nhưng **service worker/IndexedDB** còn bản cũ. Kiểm tra cả dữ liệu ứng dụng khi bài thử yêu cầu một lượt cold load thật.
- Không có âm thanh trước click vì chính sách autoplay, không phải do file Brotli. Chỉ kết luận sau khi xác minh app chạy và đã có user gesture.
- Gamepad được trình duyệt nhận nhưng **canvas chưa focus**, input action chưa bind hoặc browser yêu cầu user interaction để expose thiết bị.
- WebGL code có browser memory limit khác iOS/Android; không dùng số 640/920/700 MB trong bảng mobile để suy WebGL memory.

## 12. Bài thực hành `kiem-thu-ban-dung`: kiểm tra bản phát hành trên thiết bị

### Đề bài và các tuyến phải thực hiện

Giả định **bản 41** lưu hồ sơ có **3 màn mở, 20 pha lê**; **bản 42** thêm tùy chọn **giảm chuyển động**. Nhóm kiểm thử dùng **cùng scene, đường đi, mức sáng**, có thể mở/tắt setting mới, nhưng **không chủ động tiêu pha lê** trong tuyến U. Dùng các số liệu ở bảng dưới để **tập quyết định trước khi đo thực**.

**Tuyến F — cài mới bản 42:** tạo môi trường sạch, xuất/cài bản 42, xác minh first launch, setting giảm chuyển động, âm thanh/input, scene, orientation, background/resume; đo P95 và peak memory. Ghi rõ **không có hồ sơ bản 41** trong ca này.

**Tuyến U — nâng cấp 41 → 42:** cài bản 41, tạo snapshot gốc 3 màn/20 pha lê, **không uninstall**, cài đè bản 42, đối chiếu dữ liệu trước/sau và kiểm tra setting mới. Dùng chính tuyến này để phân loại lỗi “mất 10 pha lê” của iOS C.

**Cả hai tuyến:** chạy đến phút 20, bấm thử nút **sát mép sau khi đổi orientation** nếu platform cho phép; đưa ứng dụng xuống nền **giữa lúc tải scene**, quay lại và kiểm tra scene/Save, âm thanh, keyboard/touch/gamepad. Ghi **mã thiết bị, OS, Unity engine version, build variant, lỗi, tình trạng nhiệt được thiết bị báo nếu có**.

### Bảng dữ kiện mô phỏng để phân loại

| Thiết bị | P95 phút đầu (ms) | P95 phút 20 (ms) | Bộ nhớ đỉnh (MB) | Hồ sơ sau nâng cấp |
| --- | ---: | ---: | ---: | --- |
| **Android A** | **26** | **31** | **640** | **3 màn / 20 pha lê** |
| **Android B** | **30** | **46** | **920** | **3 màn / 20 pha lê** |
| **iOS C** | **21** | **27** | **700** | **3 màn / 10 pha lê** |

Mục tiêu: **P95 ≤ 33,3 ms** ở cả hai mốc, **peak memory ≤ 800 MB**, và **tiến trình không giảm**. Các con số trên là **giả lập**, không phải log đã đo trên những thiết bị được nêu.

### Phần A — Hoàn thành chuỗi bằng chứng iOS C

1. Trong Unity, chọn iOS Build Support, xác minh Player Settings (Bundle ID, Version/Build Number, Minimum iOS, Scenes in Build) rồi **export sạch bản 42 sang Xcode**.
2. Chọn đúng app target, Signing & Capabilities và Team/provisioning. Ghi ảnh/metadata **đã che khóa và thông tin nhạy cảm**, đối chiếu `PRODUCT_BUNDLE_IDENTIFIER`, effective version/build, entitlements/usage descriptions.
3. Build & Run trên **iOS C thực**. Phân biệt Xcode compile, sign, install và launch trong log. Nếu fail ở bước nào, phân loại đúng trước khi thử lại.
4. Chạy tuyến **F** ở môi trường sạch; ghi setting giảm chuyển động, orientation/safe area, nút sát mép, SceneLoader background/foreground và audio/input trước/sau thao tác đầu.
5. Chuẩn bị **bản sao hồ sơ gốc bản 41** với đúng 3 màn/20 pha lê. Chạy tuyến **U**: cài đè bản 42 **không uninstall**, đọc save từ kho dữ liệu của game.
6. Nếu nhận dữ kiện mô phỏng **3 màn/10 pha lê**, ghi **FAIL — SaveIntegrity**. Không đánh giá “đạt” chỉ vì iOS C có P95 21/27 ms và peak 700 MB.
7. **Dừng mở rộng thử**, giữ nguyên hồ sơ gốc đã sao, khôi phục điều kiện ban đầu theo quy trình retest; kiểm tra migration, thứ tự save, app container, revision/cloud sync rồi **chạy lại nâng cấp trên bản sao hồ sơ gốc**.

### Phần B — Android A/B và WebGL là hai ca bằng chứng riêng

**Android:** lưu đúng **merged Manifest sau Gradle merge** cho biến thể đã cài, effective `applicationId`, versionCode, quyền ứng dụng; ghi Gradle variant, keystore **identity** không chứa private key và nhật ký `adb install -r`/store update. Trên Android B, nếu P95 tăng từ 30 lên 46 ms và memory peak là 920 MB, cần profile CPU/GPU, memory/native/GC và thông tin nhiệt thiết bị nếu có trước khi quy nguyên nhân.

**WebGL:** mở **hai trình duyệt** với bộ nhớ đệm được dọn theo kịch bản, tải bản 42. Trong lần lỗi, server trả tệp **Brotli** nhưng **không** trả `Content-Encoding: br` và Unity **không bật fallback decompression**. Ghi FAIL và body/headers thực tế. Sau khi sửa, đối chiếu `Content-Encoding`, `Content-Type`, file hash/build ID, làm cold load rồi reload trên cả hai trình duyệt; kiểm tra browser không nhận lại tệp cũ. Ghi audio/keyboard/gamepad **trước và sau tương tác đầu tiên**, phân biệt hạn chế autoplay/focus với lỗi HTTP.

### Phần C — Phiếu kết quả đo thực

Điền bảng sau bằng **giá trị đo** sau khi chạy trên thiết bị; không chép các số mô phỏng vào cột “thực đo” mà không ghi nguồn:

| Trường | F: cài mới 42 | U: nâng cấp 41 → 42 |
| --- | --- | --- |
| Device code, OS, Unity/Xcode hoặc Gradle variant | ... | ... |
| Build ID, app ID, signing/configuration đã kiểm tra | ... | ... |
| Save trước / sau | Không có bản 41 / hồ sơ mới | 3 màn/20 pha lê → ... |
| P95 phút đầu (ms) | ... | ... |
| P95 phút 20 (ms) | ... | ... |
| Peak memory (MB, nêu metric) | ... | ... |
| Thermal status thiết bị trả về (nếu có) | ... / N/A | ... / N/A |
| Orientation + nút sát mép | PASS/FAIL | PASS/FAIL |
| Background giữa scene load / resume | PASS/FAIL | PASS/FAIL |
| Audio/keyboard/touch/gamepad trước/sau first input | ... | ... |
| Crash, exception, sign/install/launch error | ... | ... |
| Tổng kết và link artifact/log nội bộ | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED |

Ghi link tới artifact đã được lưu **trong hệ thống kiểm thử thật**. Không tự chế screenshot, profiler captures hoặc URL bằng chứng khi chưa thu thập.

### Tự đối chiếu — câu trả lời từ bảng giả lập

| Thiết bị | Kiểm tra ngân sách frame | Kiểm tra memory | Tiến trình sau nâng cấp | Kết luận |
| --- | --- | --- | --- | --- |
| **Android A** | **26 ≤ 33,3** và **31 ≤ 33,3** → đạt | **640 ≤ 800 MB** → đạt | **3 màn, 20 pha lê** → đủ | **Đạt cả ba nhóm chỉ số trong bảng**. |
| **Android B** | Phút đầu 30 đạt, **phút 20: 46 > 33,3** → không đạt | **920 > 800 MB** → không đạt | **3 màn, 20 pha lê** → đủ | **FAIL khung hình và bộ nhớ**. |
| **iOS C** | **21 ≤ 33,3**, **27 ≤ 33,3** → đạt | **700 ≤ 800 MB** → đạt | **3 màn, 10 pha lê** thay vì 20 → mất **10** | **FAIL bảo toàn tiến trình**. |

**Quyết định theo bài:** **tạm dừng mở rộng phát hành/thử nghiệm** cho tới khi **đo lại Android B** và **tái hiện đường nâng cấp iOS C từ bản sao hồ sơ gốc bản 41**. Android A đạt ngưỡng từ dữ kiện mô phỏng nhưng điều đó **không** xóa hai lỗi của B và C, cũng chưa là kết quả ký/khởi động hoặc kiểm thử thực địa.

### Điều chưa được phép suy ra

- Android B P95 tăng **16 ms** (30 → 46) và memory peak cao hơn ngưỡng **120 MB** (920 − 800), nhưng **chưa chứng minh** thermal throttling, memory leak hay một Unity plugin cụ thể gây lỗi.
- iOS C mất **10 pha lê** (20 → 10), nhưng dữ kiện **chưa cho biết** vì save migration, cloud sync, ghi file giữa background hay một sự kiện gameplay bị xử lý hai lần.
- P95 dưới 33,3 ms **không chứng minh** mọi frame dưới 33,3 ms hoặc người chơi cảm nhận mượt; P95 không phải maximum.
- Một lần WebGL reload thành công với cache ấm không chứng minh đã sửa lỗi **cold load**, CDN stale files hoặc gesture/audio trên trình duyệt thứ hai.
- Một build Xcode ký thành công **không bảo đảm** nâng cấp không làm mất dữ liệu hoặc app sẽ chạy đủ 20 phút trên iOS C.

## 13. Xử lý lỗi theo đúng giai đoạn

| Triệu chứng | Nguyên nhân có thể | Cần làm trước khi kết luận |
| --- | --- | --- |
| Unity export Xcode thất bại | Module iOS Build Support/IL2CPP, scenes, asset import, build scripts hoặc plugin lỗi. | Lưu Editor/build log và bước export; không vội sửa signing vì Xcode project còn chưa tạo xong. |
| Xcode báo không có signing Team/profile | Chọn sai app target, Team chưa cấu hình, App ID/capabilities không khớp. | Xem Signing & Capabilities, `DEVELOPMENT_TEAM`, effective provisioning và quyền tài khoản. |
| Xcode build được nhưng app không cài | App identity, version, profile/device, trust/Developer Mode hoặc kênh cài không phù hợp. | Kiểm tra **installation log**, không gỡ bản 41 của tuyến U để che lỗi. |
| iOS C chạy bản 42 như app khác bên cạnh bản 41 | Bundle Identifier đã thay hoặc build track/signing khác. | Đối chiếu `CFBundleIdentifier` của **app đã build** và kênh cài; chuẩn hóa trước retest. |
| App cài được rồi crash lúc mở | Native plugin/IL2CPP/scene bootstrap, permission hoặc cấu hình thiết bị. | Xcode device console, crash report, first exception, build ID và scene đầu. |
| Bản 42 mất 10 pha lê trên iOS C | Migration đọc sai schema, ghi đè/khôi phục cloud data, đổi save path hoặc race khi background. | Khôi phục bản sao **41 gốc**, log từng bước read/migrate/write, so dữ liệu trước/sau và retest tuyến U; chưa gán nguyên nhân. |
| Android update báo chữ ký không tương thích | Khác signing cert/lineage hoặc `applicationId`/variant. | Xem APK/variant ký thực, merged Manifest, install log; không uninstall trong tuyến U. |
| Android B P95 tăng 30 → 46 ms | CPU/GPU, scene load, GC, memory pressure, thermal, scheduler hoặc task nền. | Profiler timeline CPU/GPU/GC, memory peak và thermal **nếu OS có báo**, thử lại cùng điều kiện; không đoán “vì nóng”. |
| Nút sát mép biến mất khi xoay máy | Canvas anchors cố định, bỏ qua safe area/orientation hoặc layout chưa refresh. | Thử xoay thực, chụp safe area và hitbox; sửa layout, đo lại điểm chạm. |
| Quay lại từ nền làm scene kẹt/asset trắng | Async scene load, Addressables handles, lifecycle callback, asset unloading hoặc OS resource pressure. | Log begin/complete/cancel của scene load, pause/focus và state save; thử đúng lúc tải cảnh. |
| WebGL tải asset Brotli nhưng browser báo lỗi giải nén | Body `.br` không có `Content-Encoding: br`, MIME sai hoặc response bị CDN biến đổi. | So response GET thực với file nén, header encoding/MIME và cache; không bật fallback nếu bài không cho phép. |
| WebGL một browser chạy, browser kia vẫn nhận file cũ | Cache/Service Worker/IndexedDB/CDN hoặc browser support khác. | Hai cold loads, hai reloads, content hash/build ID và caching headers. |
| WebGL im tiếng trước click nhưng sau click có tiếng | Chính sách autoplay/Web Audio yêu cầu gesture. | Ghi trạng thái **trước/sau** thao tác đầu tiên; không quy cho Brotli nếu assets đã tải đúng. |
| Gamepad không nhận ở lần đầu | Browser/OS chưa expose gamepad, canvas focus, Input Actions binding hoặc pairing. | Kết nối và thao tác thực, kiểm tra input module/permissions, log first action và test lại. |
| Memory peak đã vượt 800 MB dù GC Alloc thấp | Native textures/graphics/memory retention/asset duplication, khác loại metric. | Memory Profiler/Instruments theo mục tiêu; không đồng nhất GC alloc với process memory peak. |

## 14. Checklist bàn giao và câu hỏi tự kiểm tra

### Checklist hoàn thành một vòng thử

1. **Đúng ứng dụng:** Unity build profile/scene, Xcode app target, Bundle ID, Version/Build, Signing Team, capabilities và app bundle đã build **được đối chiếu**.
2. **Đúng tuyến:** F cài mới và U nâng cấp từ bản 41 **có hồ sơ gốc** được ghi riêng; không xóa bản 41 trước update.
3. **Đúng thiết bị:** mã A/B/C, OS, Unity/Xcode/Gradle version, build variant và các điều kiện scene/độ sáng/đường đi đã được ghi.
4. **Đúng thời điểm:** P95 ở phút đầu và phút 20 có cùng định nghĩa, số frame và window; memory peak ghi **công cụ và metric**.
5. **Đúng chức năng:** còn 3 màn/20 pha lê sau U; tùy chọn giảm chuyển động của bản 42 có mặt, dùng được và lưu được.
6. **Đúng gián đoạn:** nút sát mép sau orientation, app background khi đang tải scene, resume không kẹt, âm thanh/input trước và sau thao tác đầu.
7. **Đúng bằng chứng Android:** merged Manifest, Gradle variant, app signing identity và **install/update log** đúng APK/track.
8. **Đúng bằng chứng iOS:** app identity/Info.plist, Signing & Capabilities, build/install/first-launch log trên **máy thật**; không chia sẻ signing keys.
9. **Đúng bằng chứng WebGL:** hai browser, cold cache rồi reload; response Brotli đúng `Content-Encoding`/`Content-Type`, build ID mới, không lấy asset bản cũ.
10. **Đúng quyết định:** Android B và iOS C chưa đạt, chưa mở rộng trước khi có B retest và C upgrade retest trên bản sao hồ sơ gốc.

### Câu hỏi tự kiểm tra

1. Vì sao trong Xcode phải phân biệt **app target** với `UnityFramework` khi kiểm tra Bundle ID và Signing & Capabilities?
2. Hai trường `CFBundleIdentifier` và `CFBundleVersion` khác nhau ở vai trò nào?
3. Vì sao cài bản 42 sau khi **uninstall bản 41** không phải kiểm thử nâng cấp?
4. Nếu bản 42 giữ Bundle ID nhưng còn 10 pha lê, có thể khẳng định lỗi signing không?
5. Khi một iOS development build chạy được, có chắc bản distribution build ký đúng hoặc TestFlight hoạt động không?
6. Android cần xem **merged Manifest** vì sao, và vì sao phải ghi đúng Gradle variant?
7. Trong bảng giả lập, Android A đạt các giới hạn như thế nào?
8. Android B vượt ngân sách khung hình ở mốc nào và vượt ngưỡng bộ nhớ bao nhiêu MB?
9. iOS C đạt hiệu năng nhưng không đạt mục tiêu nào? Mất bao nhiêu pha lê?
10. Vì sao P95 tăng từ phút đầu tới phút 20 **chưa đủ** để kết luận máy bị quá nóng?
11. Trường hợp WebGL trả `.wasm.br` nhưng thiếu `Content-Encoding: br` trong khi không bật fallback là lỗi gì?
12. Vì sao `Content-Type: application/wasm` và `Content-Encoding: br` **không thay thế nhau**?
13. Vì sao cần cả lượt **cache trống** lẫn lượt **reload** trên hai trình duyệt?
14. Âm thanh WebGL không phát trước click nhưng phát sau gesture đầu có nhất thiết là lỗi game không?
15. Những bước kiểm tra nào chỉ có thể xác minh đáng tin cậy trên iPhone/Android thật thay vì Editor/Simulator?
16. Nhóm nên làm gì sau khi thấy Android B P95 46 ms/920 MB và iOS C chỉ còn 10 pha lê?

**Gợi ý đáp án:** (1) App target là đơn vị ký/định danh ứng dụng; framework là thành phần nhúng. (2) Bundle ID xác định app, build number xác định bản dựng. (3) Uninstall có thể xóa container/save và biến thành cài mới. (4) Không; cần điều tra migration/cloud/save path. (5) Không; signing theo kênh khác nhau. (6) Plugins/AAR/variant có thể thay manifest cuối. (7) 26/31 ms đều ≤ 33,3; 640 MB ≤ 800; 3 màn/20 pha lê không đổi. (8) **Phút 20**; 920 − 800 = **120 MB**. (9) Bảo toàn save, mất **10 pha lê**. (10) Có nhiều yếu tố CPU/GPU/GC/OS và chưa có bằng chứng thermal. (11) Sai HTTP content encoding của tài nguyên Brotli, browser không được bảo đảm giải nén. (12) MIME mô tả dạng nội dung sau giải nén, encoding mô tả body đã nén. (13) Bắt lỗi cấu hình server và nội dung cũ từ caches/CDN. (14) Không, browser có chính sách autoplay. (15) Signing/install thực, permission/lifecycle, orientation/safe area, cảm ứng/âm thanh, memory/thermal thật, update save và input vật lý. (16) **Tạm dừng mở rộng, đo lại B và retest U trên C với bản sao hồ sơ 41 gốc**.

## Kết luận

Để xuất một trò chơi Unity sang **iOS qua Xcode** và chứng minh bản 42 chạy đúng trên thiết bị, phải kiểm tra từ **Bundle Identifier/Version/Build, app target, signing Team và provisioning** tới **install, first launch, save migration, orientation và background/resume**. Hai tuyến **cài mới** và **nâng cấp** có điều kiện dữ liệu khác nhau; không được dùng một tuyến thay thế tuyến còn lại. Từ số liệu giả lập của `kiem-thu-ban-dung`, **Android A đạt**, **Android B không đạt P95 phút 20 và bộ nhớ**, còn **iOS C mất 10 pha lê dù thời gian khung hình và RAM đạt**; vì vậy nhóm phải tạm dừng mở rộng, đo lại B và lặp nâng cấp C từ bản sao hồ sơ gốc. Bằng chứng Android merged Manifest/Gradle và WebGL Brotli headers/caches là **các nhánh kiểm tra riêng**, không thay thế việc xác minh app iOS đã ký và chạy trên máy thật. Một vòng nghiệm thu đáng tin cậy luôn ghi rõ **build, thiết bị, điều kiện, số liệu đo thực, log và nguyên nhân chưa xác minh**, trước khi quyết định phát hành.






