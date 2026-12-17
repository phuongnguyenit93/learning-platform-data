# Đối chiếu Android Manifest sau khi ghép thư viện và đọc lỗi Gradle theo biến thể bản dựng

## 1. Vì sao Unity build thành công ở Editor nhưng APK lại lỗi?

Một game Unity có thể chạy đúng trong Editor và vẫn thất bại lúc xuất Android: thư viện đăng nhập thêm `Activity`, SDK quảng cáo thêm quyền hoặc `ContentProvider`, plugin thông báo yêu cầu phiên bản Android cao hơn, hoặc một biến thể `release` bị thiếu dependency. Nếu chỉ mở `Assets/Plugins/Android/AndroidManifest.xml` rồi thấy “đúng”, ta có thể bỏ sót cấu hình **đã được Gradle ghép từ các nguồn khác**. Một bản APK/AAB được tạo thành công vẫn có thể có quyền, định danh và thành phần không đúng với yêu cầu phát hành.

Bài này thuộc chương **Build và đóng gói** của module `GAME_UNITY`: phát triển và phát hành trò chơi Unity, quản lý Scene, GameObject/Prefab, hành vi C#/`MonoBehaviour`, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu không phải học thuộc mọi thông báo Gradle, mà là xây được **chuỗi chứng cứ từ nguồn manifest → biến thể Gradle → merged manifest → gói cài đặt → hoạt động trên thiết bị**.

Ta dùng tình huống thực hành **`kiem-thu-ban-dung` — Kiểm tra bản phát hành trên thiết bị**. Bản **41** có hồ sơ thử với **3 màn đã mở và 20 pha lê**. Bản **42** bổ sung tùy chọn **giảm chuyển động**. QA phải tách **cài mới bản 42** và **nâng cấp trực tiếp từ bản 41 lên 42**, chạy cùng Scene, đường đi và mức sáng màn hình. Những con số thiết bị của tình huống là **mẫu giả lập để luyện quyết định**, không phải số đo của một dự án thật.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Xác định **manifest nguồn, manifest của plugin AAR, manifest đã ghép** và manifest thực sự nằm trong APK/AAB.
2. Đọc thông báo lỗi theo module/task/variant như `:launcher:processReleaseMainManifest`, phân biệt lỗi manifest với lỗi dependency, Java, signing hoặc đóng gói.
3. Hiểu các nguồn tạo build variants: `debug`/`release`, flavor khi có, Unity Development Build, `applicationId` và signing; không đánh đồng các trục này.
4. Sửa xung đột Android manifest **ở nguồn có chủ sở hữu**, không tùy tiện xóa permission hoặc ép `minSdk`.
5. Kiểm tra gói nâng cấp giữ nguyên tiến trình, định danh và chứng thực ký, song song với phép thử cài mới.
6. Chẩn đoán WebGL tải Brotli sai response headers, đối chiếu iOS/Xcode và xây QA matrix có tiêu chí hiệu năng/dữ liệu rõ.
7. Giao lại hồ sơ có khả năng tái hiện: build ID, máy, OS, engine, biến thể, task log, manifest provenance, lỗi, hướng xử lý và kết quả kiểm thử thiết bị.

## 2. Chuỗi bằng chứng Android: từ Unity đến gói đã cài

```mermaid
flowchart TD
    Unity[Unity Project: Player Settings và Build Profile] --> Export[Gradle project / Unity Android build]
    Plugin[Plugins AAR và AndroidManifest.xml] --> Export
    Export --> Source[launcher + unityLibrary + dependency manifests]
    Source --> Variant[Gradle variant: debug/release và flavor nếu có]
    Variant --> Merge[Manifest merger + báo cáo nguồn]
    Merge --> Package[APK hoặc AAB]
    Package --> Inspect[Kiểm tra packaged manifest]
    Inspect --> Install[Fresh install hoặc upgrade trên thiết bị]
    Install --> Evidence[Logcat + runtime/data/performance QA]
```

| Tầng | Hỏi điều gì? | Bằng chứng phù hợp |
| --- | --- | --- |
| **Unity configuration** | Đúng target Android, package/app ID, min/target SDK, scripting backend, graphics/API và scenes chưa? | Build Profile/Player Settings snapshot, Unity version và build log. |
| **Manifest nguồn** | Ai khai báo permission/activity/provider/intent-filter? | App/library source manifests, AAR dependencies, plugin settings. |
| **Gradle variant** | Đang build `debug`, `release` hay một flavor-specific variant? | Tên Gradle task, build type/flavors/attributes và Gradle log. |
| **Merged manifest** | Element nào tồn tại sau merge, thắng từ nguồn nào và vì sao? | Android Studio **Merged Manifest** hoặc báo cáo manifest-merger của variant tương ứng. |
| **Packaged artifact** | Gói APK/AAB thật sự chứa app ID, permissions, activity và version nào? | APK Analyzer/manifest viewer/bundle inspection của SDK thích hợp. |
| **Installed app** | Có cài mới/nâng cấp đúng package và giữ dữ liệu không? | Android install log, logcat, in-app progress check và runtime QA. |

**Không xem một file manifest trong Assets là “manifest cuối”.** Android Gradle Plugin có thể ghép nhiều manifest theo **variant** và dependency graph. Manifest được ghép có thể khác giữa `debug` và `release`, hoặc giữa `qaRelease` và `prodRelease` nếu project dùng product flavors.

## 3. Các file và module cần biết khi Unity xuất Android

Khi Unity dùng Gradle để build, project xuất ra thường có các module như `launcher` (application module) và `unityLibrary` (Android library module); plugin Android có thể được đóng gói thành AAR/JAR hoặc phụ thuộc Maven. Đường dẫn và cấu trúc **thay đổi theo phiên bản Unity, Android Gradle Plugin (AGP), package và cấu hình Export Project**.

```text
ExportedAndroidProject/                   (ví dụ khái niệm)
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew / gradlew.bat
├── launcher/
│   ├── build.gradle                      (Android application)
│   └── src/main/AndroidManifest.xml     (một manifest nguồn)
└── unityLibrary/
    ├── build.gradle                      (Android library)
    ├── src/main/AndroidManifest.xml     (một manifest nguồn)
    └── libs/ hoặc phụ thuộc plugin
        └── sdk-example.aar               (có AndroidManifest.xml riêng)
```

Trong Unity project, những vị trí thường liên quan gồm:

| Vị trí/thiết lập | Chức năng | Lưu ý |
| --- | --- | --- |
| `Assets/Plugins/Android/AndroidManifest.xml` | Manifest tùy chỉnh có thể được Unity đưa vào quá trình tạo Android project | Không phải luôn là manifest ứng dụng cuối cùng; cách ghép phụ thuộc Unity/version. |
| `Assets/Plugins/Android/*.aar` hoặc dependency qua resolver | SDK/library bổ sung thành phần Android, manifest, resource và native libraries | Plugin có thể thêm permission/provider/activity mà manifest tùy chỉnh không khai báo. |
| `mainTemplate.gradle`, `launcherTemplate.gradle` và template khác nếu được bật | Tùy chỉnh dependency/module/build config ở phiên bản Unity có hỗ trợ | Không chỉnh template theo ví dụ của Unity version khác mà chưa kiểm tra. |
| **Player Settings / Build Profile** | Package ID, min/target API, architecture, scripting backend, Graphics API | Một số giá trị được đưa vào Gradle/manifest lúc export. |
| **Gradle generated project** | Project thực dùng để compile/merge/package | Các thư mục build tạm của Unity có thể bị **tạo lại**, không nên sửa trực tiếp làm giải pháp lâu dài. |

**Lưu ý:** không phải mọi thư viện đều có manifest hoặc mọi file `.jar` đều đóng góp một manifest. AAR có thể chứa manifest, resources, code và native dependencies; JAR chủ yếu là Java bytecode/resources. Hãy xem dependency graph thực, không đoán theo tên file.

## 4. Android Manifest mô tả điều gì?

`AndroidManifest.xml` khai báo định danh/hành vi cấp Android như permissions, activities, services, receivers, providers, features, intent filters và metadata. Nó **không phải danh sách Scene Unity**, cũng không phải nơi triển khai gameplay C#.

| Thành phần | Ví dụ | Rủi ro |
| --- | --- | --- |
| `<uses-permission>` | Internet, camera, notification theo chức năng | Permission bị plugin thêm ngoài nhu cầu; quyền runtime vẫn phải được xử lý. |
| `<uses-feature>` | Yêu cầu camera, touchscreen hoặc hardware feature | Có thể ảnh hưởng thiết bị được phép cài trên store nếu đặt required không phù hợp. |
| `<application>` | Icon, label, theme, meta-data | Hai plugin ghi đè attribute hoặc thiếu resource. |
| `<activity>` | Activity khởi động Unity, login callback | `android:exported`, intent filter và launch mode xung đột. |
| `<service>` / `<receiver>` | SDK chạy tác vụ/nhận event | Lifecycle, exported, permission và chính sách OS. |
| `<provider>` | File sharing/caching/SDK provider | `android:authorities` phải không xung đột; không mở dữ liệu ngoài ý muốn. |
| `<queries>` | Khả năng hỏi sự tồn tại của app khác | Liên quan package visibility, cần mục đích và quyền tối thiểu. |
| `<meta-data>` | SDK IDs, init config, activity metadata | Key/giá trị trùng; không nhúng bí mật server vào client. |

### Hai khái niệm dễ nhầm

- **`applicationId`:** định danh ứng dụng cuối cùng dùng để cài và phát hành trên Android, chịu tác động của cấu hình app/flavor nếu có. Trong Android hiện đại, `namespace` ở Gradle phục vụ code/resource namespace, **không mặc định là applicationId**.
- **`versionCode` và `versionName`:** versionCode phục vụ thứ tự nâng cấp/cơ chế store; versionName là chuỗi hiển thị. Không giả định đổi versionName mà giữ versionCode cũ thì cập nhật được trên mọi đường phát hành.

**Kiểm bản nâng cấp trên máy:** bản 42 phải giữ đúng **applicationId/đường app identity** và ký bằng khóa/chứng nhận tương thích với bản 41 theo cơ chế phân phối đang dùng; versionCode hợp lệ theo thứ tự tăng. Nếu không, Android có thể từ chối cài nâng cấp **trước cả khi game được chạy**.

## 5. Merge priority: vì sao một thuộc tính bị đổi?

Android manifest merger ghép từ app variant/source sets và các library manifests. Quy tắc ưu tiên cụ thể phụ thuộc **loại source set và AGP version**, nhưng thông thường manifest của application/variant có ưu tiên cao hơn manifest dependency. Khi cùng element/attribute có khai báo mâu thuẫn, merger có thể:

1. **Ghép** các khai báo có thể sống chung.
2. **Lấy giá trị có ưu tiên** theo quy tắc merge.
3. **Báo lỗi conflict** và yêu cầu sửa chủ đích.
4. Tuân theo các **merge markers** qua namespace `tools` nếu project đã chỉ định đúng nơi.

Không mọi trường hợp đều “file cuối cùng thắng”. Android Gradle Plugin dùng quy tắc merge riêng cho từng element và có công cụ hiển thị **blame/source attribution**.

### Ví dụ hai nguồn đối nghịch

Một SDK giả định có manifest library:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application>
        <activity
            android:name="com.example.sdk.AuthActivity"
            android:exported="false" />
    </application>
</manifest>
```

Manifest của ứng dụng muốn `AuthActivity` có `android:exported="true"` để nhận một deep link cụ thể. **Không tự sửa thành true chỉ để build được:** cần kiểm tra SDK contract, thành phần có `intent-filter` nào, nguy cơ cho ứng dụng ngoài mở Activity và yêu cầu Android API/target SDK. Nếu SDK thực sự cần exported, ưu tiên **phiên bản SDK/config chính thức** hoặc thay thuộc tính tại **manifest nguồn hợp lệ** đã được review.

Trong một manifest nguồn cấp cao, đôi khi có thể dùng marker:

```xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">
    <application>
        <activity
            android:name="com.example.sdk.AuthActivity"
            android:exported="true"
            tools:replace="android:exported" />
    </application>
</manifest>
```

Đây là **minh họa cú pháp**, không phải khuyến nghị bật exported cho SDK này. `tools:replace` chỉ giải quyết **xung đột merge ở một attribute**; nó không đảm bảo hành vi hoặc bảo mật đúng. Sau thay đổi phải xem **merged manifest + gói cuối + kiểm tra runtime**.

### Sửa ở đâu mới bền?

- Tìm đúng source bằng **Merged Manifest/blame report**.
- Nếu do một SDK cũ, ưu tiên **nâng cấp/cấu hình SDK từ nhà cung cấp**.
- Nếu do manifest app tự định nghĩa, sửa **file/template trong project nguồn**.
- Chỉ dùng `tools:node="remove"`, `tools:remove` hay `tools:replace` khi biết **chính xác component/permission đang được loại/sửa và tác động của nó**.
- Sau sửa, build lại **đúng variant**, kiểm chứng gói cuối, không tin vào file tạm đã từng bị sửa tay.

## 6. Các xung đột manifest hay gặp

| Triệu chứng trong log | Khả năng nguyên nhân | Phép kiểm tra/sửa trước tiên |
| --- | --- | --- |
| `Manifest merger failed : Attribute ... value=... also present at ...` | App/plugin và library cùng khai báo attribute khác nhau | Mở blame report, xác định nguồn chủ sở hữu; sửa plugin config hoặc marker có chủ đích. |
| `android:exported needs to be explicitly specified` | Component có intent filter nhưng không xác định exported trong điều kiện target SDK/AGP yêu cầu | Kiểm component cụ thể; nâng plugin hoặc đặt giá trị phù hợp với chức năng. |
| `uses-sdk:minSdkVersion ... cannot be smaller than ... declared in library` | Một dependency yêu cầu API tối thiểu cao hơn | Quyết định nâng minSdk nếu phạm vi thiết bị cho phép, hoặc dùng thư viện phiên bản tương thích. |
| `Provider authorities ... already used` hoặc lỗi cài `INSTALL_FAILED_CONFLICTING_PROVIDER` | Hai ứng dụng/components trùng authority | Tìm authority trong merged/final manifest và xác định namespace/placeholder phù hợp. |
| Permission xuất hiện ngoài danh sách dự kiến | Thư viện transitive thêm permission | Xem nguồn với manifest merger; xác minh chức năng cần quyền đó, policy store/runtime. |
| `resource ... not found` ở quá trình manifest/resources | Manifest tham chiếu resource từ package thiếu/sai | Kiểm resource và dependency variant; không sửa text placeholder tùy tiện. |
| Placeholder chưa được thay | Thiếu `manifestPlaceholders`/template variables cho variant | Đối chiếu contract của SDK và Gradle module đang khai báo giá trị. |
| Hai Activity cùng xử lý một deep link | Intent filter/route của app và SDK trùng | Kiểm packaged intent filters và thao tác mở link trên thiết bị. |

### Android 12+ và exported

Với app target API 31 trở lên, các component Android có **intent filter** thường phải khai báo rõ `android:exported` theo quy định nền tảng. Tuy vậy giá trị true/false phải theo mục đích: launcher Activity cần được hệ thống mở từ ngoài theo intent launch hợp lệ; một receiver/service nội bộ có thể cần giới hạn. **Không đặt `exported=true` hàng loạt** để “sửa mọi lỗi Android 12”.

### Tránh `tools:overrideLibrary` như một “fix nhanh”

Nếu plugin yêu cầu `minSdk=26` nhưng dự án hỗ trợ máy Android thấp hơn, ép `tools:overrideLibrary` có thể cho build qua merge trong khi code thực dùng API không tồn tại trên thiết bị thấp. Phải xét phạm vi hỗ trợ, khả năng fallback và thử máy thật. **Xóa dấu hiệu cảnh báo không đồng nghĩa giải quyết tương thích runtime.**

## 7. Tìm merged manifest theo đúng variant

### Quy trình có thể lặp lại

1. Ghi Unity version, Android Build Profile, package/applicationId, target/min SDK và **Gradle task đang lỗi**.
2. **Export Gradle Project** từ Unity nếu cần điều tra sâu và có Android SDK/JDK/Gradle toolchain phù hợp phiên bản Unity.
3. Mở exported project trong Android Studio, chọn **module application/variant thực tế** (thường là `launcher`).
4. Mở manifest của app rồi xem tab **Merged Manifest** nếu Android Studio/AGP hỗ trợ. Đọc **Merged Manifest**, **Merging Log**, **Other Manifest Files** hoặc tên tương ứng.
5. Tìm element/attribute bị lỗi và xem **source attribution**: app manifest, variant overlay, `unityLibrary` hay AAR.
6. Đọc báo cáo merger ở `build/outputs/logs` hoặc `build/intermediates` theo AGP version; **đường dẫn cụ thể có thể thay đổi**, không hardcode một path cho mọi Unity.
7. Chỉnh đúng **source hoặc cấu hình dependency**, build lại **cùng variant**, rồi xem manifest trong **APK/AAB thực sự giao cho QA**.

### Vì sao phải kiểm cả packaged manifest?

Tab Merged Manifest cho biết một giai đoạn merge của Gradle project. Nhưng QA cài **một gói cụ thể**; có thể build sai variant, chọn nhầm APK cũ, upload AAB khác hoặc ký lại. Dùng **Android Studio APK Analyzer**, công cụ Android SDK thích hợp hoặc bundle inspection để kiểm tra **gói artifact cuối**. Ghi hash/package version để ràng buộc với báo cáo.

**Đừng xóa thư mục Library/Bee/Gradle cache hoặc sửa thẳng generated files ngay khi thấy lỗi.** Trước tiên giữ log và xác định nguồn. Xóa cache có thể làm lỗi biến mất nhất thời nhưng phá bằng chứng; sửa generated project không phản ánh thay đổi bền vững ở Unity project hoặc plugin.

## 8. Gradle build variant không đồng nghĩa Unity Development Build

**Gradle variant** thường được tạo từ **build type** và **product flavors** (nếu có). Trong Android app project:

```text
Build types: debug | release
Optional flavor dimension: environment
Flavors: qa | prod

=> qaDebug
=> qaRelease
=> prodDebug
=> prodRelease
```

| Khái niệm | Quyết định | Ví dụ |
| --- | --- | --- |
| `buildType` | Tập thuộc tính debug/release, minification, signing theo Gradle config | `debug`, `release`. |
| `productFlavor` | Nhóm cấu hình sản phẩm/đích kết nối nếu project có định nghĩa | `qa`, `prod`. |
| **variant** | Tổ hợp build type + các flavor dimensions | `qaRelease`, `prodDebug`. |
| `applicationIdSuffix` | Có thể đổi ID cài đặt giữa variant | Một bản QA có thể tồn tại song song với bản production. |
| **Unity Development Build** | Lựa chọn build có hỗ trợ chẩn đoán Unity, scripting define và runtime behavior liên quan | **Không nên suy thẳng** nó luôn là Gradle `debug` variant. |
| **AAB/APK** | Kiểu artifact Android được đóng gói/phân phối | AAB dùng cơ chế bundle/distribution; APK cài trực tiếp phù hợp luồng test. |

**Không tự suy** “Unity Release Build = Gradle `release`” hoặc “Development Build = `debug`” trong mọi cấu hình. Nhiều workflow Unity gọi các task Gradle khác nhau tùy profile/version, nhưng điều quan trọng là **tên task và effective Gradle configuration thực tế được log**.

### Manifest thay đổi theo variant như thế nào?

Nếu project Android đã định nghĩa overlay như `src/debug/AndroidManifest.xml`, `src/release/AndroidManifest.xml` hoặc `src/qa/AndroidManifest.xml`, merger chọn bộ source sets phù hợp variant. Do đó một permission có thể xuất hiện ở `qaDebug` mà không có ở `prodRelease`.

**Phải có bằng chứng** source sets/flavors đó thực sự tồn tại trong project; không coi mọi exported Unity Gradle project mặc định đã có flavor `qa`/`prod`. Ví dụ này chỉ để luyện cách đọc tên variant.

## 9. Đọc lỗi Gradle từ task đầu tiên có ý nghĩa

Gradle có thể báo nhiều dòng `FAILURE: Build failed with an exception.` và hàng trăm dòng warning. Người mới thường sao chép đoạn cuối log hoặc chỉ nhìn `CommandInvokationFailure` của Unity rồi thử đổi Java ngẫu nhiên.

### Quy trình đọc log bảy bước

1. **Ghi tên variant/module/task lỗi**: ví dụ `:launcher:processReleaseMainManifest` hoặc `:unityLibrary:mergeReleaseResources`.
2. Tìm khối **`* What went wrong:`** và exception gốc, xem thông báo lỗi đầu tiên có thông tin actionable.
3. Phân loại **manifest merger / dependency resolution / compilation / R8 / native packaging / signing / install**.
4. Xem đường **source file + dòng + element/attribute** hoặc dependency coordinate và attribute mismatch nếu có.
5. Kiểm phiên bản Unity/AGP/Gradle/JDK và template do project chọn; tránh nâng từng thành phần tùy ý khi toolchain do Unity quản lý.
6. Sửa đúng source/plugin/template, chỉ thay **một giả thuyết**, rồi build lại **đúng variant**.
7. Đối chiếu merged manifest/artifact và chạy lại trên thiết bị, không dừng ở “Gradle BUILD SUCCESSFUL”.

### Bảng phân loại theo task

| Task / error fragment | Giai đoạn | Chẩn đoán ưu tiên |
| --- | --- | --- |
| `:launcher:processReleaseMainManifest` | Merge manifest của app release | Attribute/element/permission, overlays và AAR; xem blame report. |
| `:unityLibrary:processReleaseManifest` hoặc task tương đương | Manifest của library module | Plugin manifest, library namespace/SDK; xem module nào có lỗi gốc. |
| `:launcher:mergeReleaseResources` | Merge Android resources | Resource name, AndroidX/AAR versions, references từ manifest. |
| `:launcher:checkReleaseDuplicateClasses` | Class duplication | Hai dependency đưa cùng class; điều tra dependency graph, **không phải** lỗi manifest. |
| `:launcher:compileReleaseJavaWithJavac` | Java compile | Source Java, Java APIs/JDK/plugin classpath. |
| `:launcher:compileReleaseKotlin` | Kotlin compile nếu module dùng Kotlin | Kotlin/AGP compatibility và source plugin. |
| `:launcher:minifyReleaseWithR8` | Code shrink/obfuscation | Missing class, keep rules, dependency không đầy đủ. |
| `:launcher:mergeReleaseNativeLibs` | Đóng gói native libraries | ABI/duplicated .so/packaging options, không phải exported Activity. |
| `:launcher:validateSigningRelease` | Signing | Keystore/alias hoặc cấu hình môi trường build; **không đưa khóa vào log**. |
| `:launcher:packageRelease` / `bundleRelease` | Gói APK/AAB | Duplicate resources, output, signing/bundle settings tùy task. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` khi cài | Android Package Manager | Chứng nhận ký không tương thích với app hiện có; không liên quan manifest merge trực tiếp. |

**Tên task là ví dụ phổ biến, không phải danh sách được AGP bảo đảm mãi mãi.** Product flavor tạo tên như `processQaReleaseMainManifest` và project package mới có thể thay đổi task names.

## 10. Ba mẫu lỗi Gradle cần đọc đúng

### 10.1. Xung đột permission/attribute ở manifest

```text
> Task :launcher:processReleaseMainManifest FAILED
Manifest merger failed : Attribute activity#com.example.sdk.AuthActivity
  @exported value=(true) from app manifest
  is also present at sdk-library AndroidManifest.xml value=(false)
Suggestion: check manifest merger report and source priority
```

Nhận xét: đây là lỗi **manifest merger**, không phải C# compile, lỗi NetworkManager hay GPU. Xác minh SDK có thực sự cần external callback hay không; chỉ khi quyết định exported được xác nhận mới chọn sửa source hoặc merge marker đúng phạm vi. **Không bật true trên mọi Activity.**

### 10.2. Thư viện đòi minSdk cao hơn

```text
> Task :launcher:processReleaseMainManifest FAILED
uses-sdk:minSdkVersion 23 cannot be smaller than version 26
  declared in library [com.example:platform-sdk:4.0]
```

Nhận xét: có mâu thuẫn **phạm vi thiết bị**. Kiểm Android versions tối thiểu mà game phải hỗ trợ. Hai phương án có căn cứ là **nâng minSdk** (sau khi sản phẩm chấp nhận mất thiết bị cũ) hoặc chọn phiên bản plugin còn hỗ trợ API thấp. Không tự dùng marker override để che lỗi rồi phát hành cho thiết bị API thấp.

### 10.3. Không tìm được matching variant

```text
> Could not resolve project :pluginModule
> No matching variant of project :pluginModule was found.
  Consumer requested a release runtime variant ...
  Producer variants do not match build type/flavor/attributes.
```

Nhận xét: đây là **dependency resolution/Gradle attributes**, không phải manifest. Cần xem pluginModule có variant `release` phù hợp không, flavor dimensions có tương ứng không, dependency variant attributes và cấu hình `matchingFallbacks`/`missingDimensionStrategy` (nếu thật sự phù hợp với contract). Đừng ép `tools:replace` trong manifest: nó không tạo Gradle variant còn thiếu.

**Không lấy log ví dụ làm log thực của bản 41/42.** Trong bài thực hành, những dòng này là **mẫu minh họa** để người học nhận dạng giai đoạn build.

## 11. Dùng Gradle diagnostics có mục đích

Sau khi **exported project** đã được tạo và có toolchain tương thích, trên Windows/PowerShell người học có thể tham khảo các lệnh sau để **điều tra trên máy thử của mình**; bài viết này không chạy Gradle:

```powershell
# Xem các task thật có trong project xuất ra
.\gradlew.bat tasks --all

# Ví dụ build variant release của module launcher nếu task tồn tại
.\gradlew.bat :launcher:assembleRelease --stacktrace

# Khi đã xác nhận lỗi manifest ở variant release
.\gradlew.bat :launcher:processReleaseMainManifest --info

# Khi cần điều tra dependency graph của unityLibrary
.\gradlew.bat :unityLibrary:dependencies --configuration releaseRuntimeClasspath
```

| Option | Khi nên dùng | Rủi ro |
| --- | --- | --- |
| `--stacktrace` | Exception chain thiếu chi tiết | Dài; không phải mọi stack trace đều chỉ ra root cause. |
| `--info` | Cần biết task, variant/dependencies và merger output | Log có thể chứa path/env info; kiểm tra trước khi chia sẻ. |
| `--debug` | Chỉ khi có lý do sâu hơn và môi trường an toàn | Rất nhiều log, có thể chứa thông tin nhạy cảm. |
| `--offline` | Chỉ khi cố ý test dependency cache offline | Lỗi không tải dependency không chứng minh dependency không tồn tại. |
| `--scan` | Khi tổ chức cho phép gửi build metadata ra dịch vụ scan | Không tự bật nếu chính sách dữ liệu/chủ dự án không cho phép. |

**Không đổi JDK/AGP/Gradle một cách ngẫu nhiên** để hết lỗi: Unity thường quản lý hoặc cung cấp toolchain được kiểm thử tương ứng phiên bản. Một plugin cũ không tương thích AGP mới có thể cần update plugin/template, không phải bắt Unity dùng Java mới nhất.

### Tách nguyên nhân từ log của Unity

Unity có thể chỉ báo **Gradle build failed** và return code. Lấy **Gradle output đầy đủ** trong Unity Editor log/Console rồi định vị task/What went wrong. Nếu Unity build bằng generated Gradle project tạm, exported project dùng để điều tra có thể cho đường dẫn và variant khác; ghi rõ môi trường tái hiện.

## 12. Android APK và AAB: artifact nào đang thử?

| Artifact | Công dụng | Phép thử |
| --- | --- | --- |
| **APK** | Gói cài trực tiếp lên thiết bị theo luồng test hợp lệ | `adb install`/`adb install -r`, kiểm package/signing và logcat. |
| **AAB** | Gói Android App Bundle cho Play/đường phân phối hỗ trợ | Dùng bundletool/test track để tạo/bàn giao APKs phù hợp thiết bị; không dùng `adb install file.aab`. |
| **Exported Gradle Project** | Nguồn để IDE/Gradle build, điều tra merge và dependencies | Không coi folder xuất ra là artifact người dùng cài. |
| **Merged Manifest** | Kết quả ghép cho một variant/module cụ thể | Đối chiếu với manifest trong APK/AAB cuối. |

**Cần ghi:** ứng dụng trong bài có thể dùng `applicationId` release và một `applicationIdSuffix` ở build QA. Nếu cài bản QA có ID khác, nó thường được xem là **ứng dụng riêng**; không thể dùng kết quả đó để kết luận đã nâng cấp dữ liệu bản 41→42 cùng app ID.

### Bảo vệ chứng cứ ký

QA nên ghi **signing identity theo thông tin kiểm chứng phù hợp**, build variant, app ID, versionCode và install result. **Không ghi hoặc đưa vào hồ sơ** keystore password, private key, certificate private material hoặc credential của CI. Chữ ký không tương thích có thể làm `adb install -r` thất bại mà không xóa được vấn đề bằng sửa Gradle manifest.

## 13. Tuyến cài mới và tuyến nâng cấp phải độc lập

Trong `kiem-thu-ban-dung`, hai tuyến dùng cùng Scene/path/brightness nhưng **không dùng chung dữ liệu cũ**:

```mermaid
flowchart LR
    A[Hồ sơ/thiết bị thử nghiệm đã cô lập] --> Fresh[Nhánh 1: Fresh install bản 42]
    A --> Upgrade[Nhánh 2: Backup hồ sơ 41, cài 41, khôi phục bản sao]
    Fresh --> Smoke[Kiểm tra mặc định, giảm chuyển động và gameplay]
    Upgrade --> Install42[Cài nâng cấp 42, KHÔNG uninstall/clear data]
    Install42 --> Read[Đọc lại 3 màn và 20 pha lê]
    Smoke --> Review[Đối chiếu bằng chứng riêng từng nhánh]
    Read --> Review
```

### Nhánh F — Fresh install bản 42

1. Chọn thiết bị/test sandbox sạch **không chứa tiến trình cũ**, hoặc reset riêng vùng dữ liệu thử trên máy được phép.
2. Ghi build 42, applicationId, versionCode, variant, signing identity, OS, thiết bị và giờ kiểm thử.
3. Cài **bản 42 trực tiếp**; xác minh cold start, quyền, scene load, đồ họa/âm thanh/input.
4. Kiểm tra tùy chọn **giảm chuyển động** có mặt, default hợp lý và việc bật/tắt không làm lỗi animation/gameplay.
5. Tạo một hồ sơ **mới** theo quy trình gameplay của sản phẩm, lưu và khởi động lại; xác minh dữ liệu mới đúng.
6. Thực hiện lộ trình/tình huống hiệu năng với cùng độ sáng và cảnh, đo P95 phút đầu/phút 20 và peak memory.

**Không yêu cầu một hồ sơ cài mới phải sẵn có “3 màn và 20 pha lê”**. Đây là dữ liệu nền **chỉ thuộc bản 41 đã chuẩn bị cho tuyến nâng cấp**. Nếu dùng dữ liệu 41 vào nhánh Fresh, phép thử không còn là cài mới.

### Nhánh U — Nâng cấp bản 41 lên 42

1. Chuẩn bị **bản sao an toàn** của hồ sơ thử 41 có đúng **3 màn đã mở, 20 pha lê**, và giữ bản gốc không thay đổi.
2. Cài/chạy bản 41 trên thiết bị/đường phát hành thử thích hợp; xác nhận dữ liệu nền đã đọc đúng. Nếu dữ liệu chưa đúng từ đầu, **dừng** trước khi nâng cấp.
3. Ghi app ID, versionCode, signing identity và **vị trí/phiên bản schema** của dữ liệu theo hệ save của dự án. Không thu thập dữ liệu tài khoản cá nhân thật ngoài phạm vi test.
4. Cài bản 42 **lên trên cùng app** với định danh/ký tương thích, versionCode cho phép nâng cấp; **không uninstall và không clear app data**.
5. Khởi động bản 42, đợi SaveManager/load/migration thực sự hoàn tất; đọc lại **3 màn và 20 pha lê** từ state đã load, không chỉ từ text hiển thị trước load.
6. Bật/tắt tùy chọn giảm chuyển động; kiểm tra đó là **setting mới** không ghi đè save cũ hoặc reset currency.
7. Thực hiện cùng route gameplay, orientation, background/Scene-load, kiểm tra âm thanh và input như nhánh Fresh.
8. Nếu fail, khôi phục **một bản sao khác** của hồ sơ 41 để lặp test; không chạy lại nâng cấp trên hồ sơ đã bị bản 42 ghi sai rồi coi là baseline.

**Độc lập nghĩa là:** hai tuyến có **trạng thái ban đầu, expected state và test report riêng**. Không cộng số pha lê của nhánh F vào U, không lấy FPS nhánh F thay cho U, không trộn cold-start cache với warm-start cache rồi quy nguyên nhân cho build.

## 14. Lý do một bản nâng cấp có thể mất dữ liệu

Mất tiến trình không được quy ngay cho Manifest hoặc Gradle. Manifest/variant **có thể** ảnh hưởng app identity, permission, storage path, signing hay SDK initialization, nhưng nguyên nhân thực còn có thể là **save migration/schema, cloud synchronization, async load, default initialization hoặc storage corruption**.

### Cây giả thuyết với tình huống iOS C chỉ còn 10 pha lê

| Giả thuyết | Bằng chứng cần thu | Hành động an toàn |
| --- | --- | --- |
| Ứng dụng ghi default trước khi đọc save cũ | Log theo thứ tự load/migrate/save; snapshot trước và sau load | Test với bản sao 41, trì hoãn save ghi đè đến khi load thành công. |
| Migration schema 41→42 làm mất một field | Schema version, input/output migration ở môi trường test | Viết test migration có kiểm tra 20→20, không thử trên bản gốc. |
| Cloud save cũ ghi đè local | Server revision, account/test profile, conflict policy | So local/cloud states, test offline/online có chủ đích. |
| App ID/container thay đổi | Bundle identifier, signing/entitlements và đường lưu theo platform | Đối chiếu identity của bản 41/42, không tự cài lại bằng ID khác. |
| UI hiển thị giá trị cache/stale | Log dữ liệu sau LoadCompleted so với UI binding | Kiểm chứng state thực, không chỉ đọc chữ ở HUD. |
| Người chơi/case script tiêu pha lê trong test | Event/currency ledger trong bản sao | Chạy cùng route, tách giao dịch test khỏi migration. |

**Không khẳng định** “mất 10 pha lê vì iOS signing” hoặc “vì Gradle”: đây là **các giả thuyết chưa có bằng chứng**. Số liệu cung cấp chỉ nói **bản 42 sau nâng cấp còn 10**, nên **vi phạm yêu cầu không mất tiến trình**.

### Idempotent migration

Nếu migration được chạy nhiều lần (crash sau khi ghi một phần rồi mở lại), quá trình cần biết đã áp schema version nào, có transaction/backup hoặc cơ chế khôi phục phù hợp. Đừng viết quy tắc “nếu không thấy field reducedMotion thì reset toàn bộ save”. Setting mới nên được khởi tạo **độc lập** với dữ liệu tiến trình cũ.

## 15. Android: lấy bằng chứng merged manifest và nhật ký cài nâng cấp

Một hồ sơ Android cần ít nhất:

| Nhóm bằng chứng | Chi tiết |
| --- | --- |
| **Build identity** | Unity Editor version, Android target, backend/architecture, variant, app ID, versionCode, artifact hash. |
| **Manifest sources** | Danh sách manifest/app/plugin AAR ảnh hưởng component/permission đang quan tâm. |
| **Merged manifest** | File/ảnh/chỉ dẫn tới kết quả merge **đúng variant** cùng source blame hoặc báo cáo merger. |
| **Packaged manifest** | Activity/permission/provider/SDK versions có trong APK/AAB cuối. |
| **Gradle logs** | Task lỗi, What went wrong, module, variant, root cause, build result và thay đổi sau sửa. |
| **Installation/upgrade log** | Cài 41, xác nhận baseline, cài đè 42, result, app identity/signing compatibility. |
| **Runtime evidence** | Save profile sau load, UI reduced motion, safe area, resume giữa Scene load, audio/input. |
| **Performance** | P95 phút đầu/phút 20, peak memory, điều kiện đo, trạng thái thermal được thiết bị báo **nếu có**. |

### Lệnh minh họa trên thiết bị test được phép

Các lệnh sau là ví dụ **cho người học thực hành với thiết bị/ứng dụng của mình**, không được thực thi trong bước viết bài này. `com.example.game` là placeholder, không phải app ID của dữ kiện.

```powershell
# Kiểm tra thiết bị ADB đã kết nối
adb devices

# Xác định package đã cài; thay app ID thật của dự án
adb shell pm path com.example.game

# Với APK của bản 41 đã cài và cùng signing identity,
# nâng cấp tại chỗ sang APK 42, KHÔNG uninstall app
adb install -r .\Build42.apk

# Thu log cài/chạy trên máy thử; tự lọc và redacted dữ liệu nhạy cảm
adb logcat -v time
```

**Không dùng `adb uninstall`, `pm clear` hoặc “Clear Storage” ở nhánh nâng cấp**: đó là thao tác xóa dữ liệu và sẽ khiến phép thử bảo toàn hồ sơ không còn ý nghĩa. Ở nhánh Fresh, chỉ reset đúng vùng thử nghiệm được cấp quyền, sao lưu dữ liệu nếu cần và không xóa profile gốc.

**Lỗi cài đặt ≠ lỗi build:**

- `INSTALL_FAILED_UPDATE_INCOMPATIBLE` thường gợi ý signing identity không tương thích; đối chiếu certificate/distribution chain.
- `INSTALL_FAILED_VERSION_DOWNGRADE` báo versionCode không thỏa thứ tự cập nhật thông thường.
- `INSTALL_FAILED_CONFLICTING_PROVIDER` gợi ý xung đột ContentProvider authorities ở gói cài.
- `INSTALL_FAILED_ALREADY_EXISTS` hoặc khác biệt data path có thể liên quan app ID hoặc cách cài.

Đừng sửa bằng cách **uninstall bản 41 rồi cài bản 42** và ghi “upgrade PASS”: cách đó chỉ kiểm tra fresh install.

## 16. Dữ kiện hiệu năng của bài thực hành

Các số liệu dưới đây là **mẫu giả lập** cho bài tập quyết định, không phải kết quả đo Unity/Android/iOS ngoài thực tế. Chúng được cung cấp theo thiết bị, gồm P95 tại **phút đầu** và **phút 20**, memory peak và kết quả **nâng cấp**. Dữ liệu **chưa tách riêng kết quả hiệu năng của nhánh Fresh và Upgrade**; khi QA thật phải thu hai báo cáo độc lập.

| Máy | P95 phút đầu | P95 phút 20 | Bộ nhớ đỉnh | Trạng thái nâng cấp 41→42 |
| --- | ---: | ---: | ---: | --- |
| **Android A** | 26 ms | 31 ms | 640 MB | Còn **3 màn, 20 pha lê**. |
| **Android B** | 30 ms | 46 ms | 920 MB | Còn **3 màn, 20 pha lê**. |
| **iOS C** | 21 ms | 27 ms | 700 MB | Còn **3 màn nhưng chỉ 10 pha lê**. |

**Ngân sách bắt buộc của bài:** P95 **không vượt 33,3 ms**, bộ nhớ đỉnh **không vượt 800 MB**, và **không mất tiến trình**. P95 của từng mốc thời gian là số đo riêng theo cửa sổ đo tương ứng, không cộng `26 + 31` hay lấy trung bình hai mốc để thay tiêu chí.

### Diễn giải kiểm tra ba tiêu chí

| Máy | P95 so với 33,3 ms | Memory so với 800 MB | Tiến trình | Đánh giá theo ba tiêu chí trong bảng |
| --- | --- | --- | --- | --- |
| **A** | 26 và 31 ms đều đạt; phút 20 còn **2,3 ms** dư ngân sách | 640 MB; còn **160 MB** | 3 màn, 20 pha lê | **ĐẠT** ba tiêu chí số liệu mẫu. |
| **B** | 30 ms phút đầu đạt, **46 ms phút 20 vượt 12,7 ms** | 920 MB, **vượt 120 MB** | Bảo toàn 3 màn, 20 pha lê | **KHÔNG ĐẠT** cả P95 sustained và memory. |
| **C** | 21 và 27 ms đều đạt; phút 20 còn **6,3 ms** | 700 MB; còn **100 MB** | **Mất 10/20 pha lê** | **KHÔNG ĐẠT** vì mất dữ liệu dù hiệu năng đạt. |

### Không tự diễn giải quá mức

- Android A đạt **ba điều kiện trong bảng**, **chưa được công bố toàn bộ build đạt release** khi chưa kiểm tra orientation, background scene load, audio/input, merged manifest và cài mới.
- B có P95 tăng **30 → 46 ms** sau 20 phút, nhưng chỉ là **tương quan theo thời gian**. Có thể liên quan nhiệt, memory pressure, workload, loading, rendering hoặc state khác; **không kết luận thermal throttling** khi chưa có bằng chứng.
- C còn 10 pha lê sau nâng cấp; điều đó là **data-loss regression**. Không có bằng chứng nguyên nhân đến từ signing, migration hay UI cho tới khi kiểm tra logs và state.
- Ngân sách `800 MB` là **giới hạn bài tập**, không phải quy tắc RAM cho mọi điện thoại.
- Ngân sách 33,3 ms gần với frame time 30 FPS (`1000/30 ≈ 33,33 ms`), nhưng mục tiêu kiểm tra ở đây là **P95 ≤ 33,3 ms** đúng như dữ kiện.

### Quyết định phát hành theo bài tập

**Tạm dừng mở rộng** bản 42. Kiểm tra lại B theo cùng điều kiện đo, thu memory/CPU/GPU/thermal nếu OS có cung cấp. Chạy lại đường nâng cấp **iOS C từ bản sao hồ sơ 41 gốc** để xác định nơi mất 10 pha lê. Không cho QA tự điều chỉnh dữ liệu C bằng tay để làm case PASS.

## 17. Cách đo hai mốc phút đầu và phút 20

Để so sánh công bằng:

1. Trên mỗi thiết bị, ghi **mã máy thử** (A/B/C hoặc ID không nhận dạng cá nhân), OS, Unity version, build variant và build hash.
2. Chọn **cùng Scene, đường di chuyển/camera, số NPC/VFX, góc nhìn, độ sáng màn hình**, render scale, quality, FPS target và trạng thái mạng khi liên quan.
3. Xác định rõ cửa sổ tính P95: ví dụ 30 giây gameplay ổn định quanh phút 1 và 30 giây quanh phút 20. Đây là **đề xuất quy trình**, không phải thông số đã được cung cấp.
4. Thu frame time bằng Player/OS tooling phù hợp; ghi số mẫu và percentile. Tách thời gian Scene loading khỏi gameplay steady nếu tiêu chí yêu cầu đo riêng.
5. Thu **peak process memory** theo công cụ phù hợp platform, ghi cách tính/đơn vị MB. Không gộp báo cáo OS process footprint với Unity managed heap rồi nói cùng một số.
6. Ghi nhiệt độ/trạng thái thermal **chỉ khi thiết bị/OS có báo**; nếu không có, ghi `Not available`, không tự đoán bằng tay nóng hay FPS tụt.
7. Lặp cùng thao tác trên tuyến Fresh và Upgrade **như hai bài test độc lập**; ghi sự khác biệt bằng chứng, không trộn hai lượt.

### Frame interval không phải tổng CPU + GPU

CPU và GPU có thể chạy pipeline, còn frame pacing chịu VSync/target frame rate. Nếu P95 frame interval là 46 ms, không cộng CPU P95 và GPU P95 để suy nguyên nhân. Hãy dùng CPU Timeline/Profiler, GPU metrics trên thiết bị được hỗ trợ và memory/thermal evidence, sau đó kiểm tra một giả thuyết mỗi lượt.

## 18. Đổi hướng màn hình và nút sát mép

Bản 42 thêm tùy chọn giảm chuyển động có thể làm đổi cách UI/HUD hiển thị, dù không thay Scene gameplay. Phải thử **portrait/landscape hoặc các orientation mà sản phẩm hỗ trợ** và xác nhận các nút nằm sát mép không bị notch/cutout, thanh hệ thống hoặc vùng chạm bị che.

### Quy trình

1. Ở bản Fresh và Upgrade, mở cùng một UI có nút sát mép màn hình; ghi Screen size, orientation, Canvas scale và `Screen.safeArea`.
2. Xoay từ orientation A sang B **theo những hướng app hỗ trợ**, để Unity hoàn tất cập nhật layout.
3. Thử nhấn **tất cả nút sát mép**, cả bằng touch lẫn input ngoại vi khi thiết bị hỗ trợ.
4. Chuyển lại orientation ban đầu, xác minh anchor/safe area và vùng click/touch thực sự còn khớp visual.
5. Bật chế độ **giảm chuyển động** và thử lại chuyển Scene/UI. Không làm animation biến mất kèm hit target hoặc feedback thiết yếu.
6. Ghi ảnh trước/sau, tọa độ tương đối nút và expected/actual. **Không chấp nhận** chỉ nhìn thấy nút là PASS nếu không bấm được.

**Không hardcode inset 30 px cho “notch Android”.** Vùng an toàn phụ thuộc thiết bị, OS, rotation và UI presentation. Trên iOS, test Safe Area phù hợp; trên Android cũng xem navigation/cutout/insets. Cần chạy **Player trên thiết bị thật** để xác nhận chạm và thanh hệ thống.

## 19. Đưa ứng dụng về nền giữa lúc tải Scene

Tình huống thực hành yêu cầu background app **ngay giữa Scene loading**. Đây là stress test lifecycle, asset ownership và save consistency — không chỉ phép kiểm tra “có nhận `OnApplicationPause` hay không”.

### Trình tự thử

1. Từ bản thử đang chạy, ghi scene hiện hành, tiến trình/hồ sơ đã load và giai đoạn tải tiếp theo.
2. Bắt đầu chuyển Scene hoặc Addressables/AssetBundle load; tại mốc đã định nghĩa, đưa ứng dụng về nền.
3. Giữ app ở nền đủ cho OS có thể suspend; tùy nền tảng thử resume ngay và resume sau một khoảng hợp lý.
4. Mở lại; xác minh không có **Scene trùng**, `DontDestroyOnLoad` manager trùng, missing reference, UI treo, audio phát đôi, mất asset handles hoặc kết nối mạng bị áp trạng thái cũ.
5. Chỉ sau khi save load/migration hoàn tất mới đọc progress. Với nhánh U, kỳ vọng **3 màn và 20 pha lê**.
6. Thử một lần với app bị OS chấm dứt trong nền nếu test bench/thiết bị hỗ trợ theo chính sách; log khả năng khôi phục, **không giả định callback OnApplicationQuit luôn đến**.

### Biên giới trách nhiệm

`OnApplicationPause` và `OnApplicationFocus` hữu ích nhưng thứ tự có thể khác trên mobile, và OS có thể kill process trước khi code kịp ghi log. Scene async loading không có nghĩa coroutine luôn tiếp tục trong background. Save/Addressables/service nên có **state machine và lifecycle policy**, tránh ghi một nửa hồ sơ khi resume.

**Đừng gán ngay việc C mất pha lê cho background test:** tình huống C là kết quả nâng cấp, còn background Scene load là một tuyến kiểm tra bổ sung. Chỉ được kết luận có liên hệ khi tái hiện riêng với trace dữ liệu trước/sau pause.

## 20. iOS C: đối chiếu định danh, ký Xcode và log khởi động

Dù tiêu đề bài tập trung Android Manifest/Gradle, tình huống cũng yêu cầu chứng cứ iOS. **iOS không dùng Android Manifest hay Gradle để build Player**; không tìm nguyên nhân mất pha lê C trong file `AndroidManifest.xml`.

| Bằng chứng iOS | Hỏi gì? |
| --- | --- |
| **Bundle identifier** bản 41/bản 42 | Có cùng ứng dụng mà OS coi là nâng cấp không? |
| **Xcode target/build configuration** | Debug/Release, build settings và entitlements nào có hiệu lực? |
| **Signing team/provisioning/certificate compatibility** | Gói 42 có cài đè được 41 theo phân phối đã dùng không? |
| **App container/persistent storage policy** | Save cũ có còn ở nơi app có thể đọc không? |
| **Startup + migration logs** | Đã đọc file/hồ sơ nào, migration thành công/chưa, UI bind state nào? |
| **Reduced Motion preference** | Setting mới có tác động vào data schema và đường save không? |
| **Player/OS memory/frame data** | P95 phút 1/20 và peak memory có đúng tuyến đo không? |

### Tuyến xử lý C mất 10 pha lê

1. **Ngừng ghi đè hồ sơ gốc**; chỉ nâng cấp trên bản sao 41 đã xác nhận **3 màn, 20 pha lê**.
2. Ghi bundle ID, build/version, signing configuration từ Xcode **mà không đưa private key hoặc mật khẩu vào hồ sơ**.
3. Ghi log khởi động trước khi SaveManager hoạt động, lúc đọc dữ liệu, sau migration, sau đồng bộ cloud và trước khi UI hiển thị.
4. Nếu state nội bộ giữ 20 nhưng UI hiện 10, kiểm tra UI binding/cache. Nếu state đã thành 10, tiếp tục điều tra migration/default overwrite/cloud conflict.
5. Reproduce bằng cùng Scene/path/brightness nhưng tách trường hợp **không background** và **background khi tải Scene**, tránh hai biến cùng lúc.
6. Chỉ đánh dấu sửa xong khi **đọc lại 3 màn, 20 pha lê** sau nâng cấp, đóng app, mở lại và vẫn giữ nguyên.

Định danh và signing là điều kiện cần để cài đè đúng app, nhưng **không chứng minh save data đã được migrate đúng**. iOS C phải FAIL tiêu chí progression cho tới khi có test lặp PASS.

## 21. WebGL: trường hợp Brotli nén đúng nhưng HTTP headers sai

Tình huống thực hành còn có hai trình duyệt. Máy chủ thử cung cấp **file đã nén Brotli**, nhưng response thiếu thông tin **mã hóa nội dung** và **không bật Decompression Fallback** của Unity WebGL. Đây là một lỗi **server deployment/HTTP header**, không thể sửa bằng `tools:replace` trong Android Manifest.

### Cơ chế

Nếu file `.wasm.br` chứa bytes Brotli nhưng server gửi nó như bytes `.wasm` chưa nén, browser/Unity loader có thể không decode/compile được. Khi **không dùng fallback decompression**, cách phục vụ chuẩn thường yêu cầu HTTP response có:

- `Content-Encoding: br` cho file **thực sự nén Brotli**.
- `Content-Type` phù hợp loại payload **sau giải nén**, ví dụ Wasm/JS/data.
- Caching headers/versioning không khiến browser/CDN lấy asset của build 41 khi HTML/loader đã là bản 42.

| File sau build (ví dụ) | Compression thực tế | `Content-Encoding` | `Content-Type` tham khảo |
| --- | --- | --- | --- |
| `game.wasm.br` | Brotli | `br` | `application/wasm` |
| `game.framework.js.br` | Brotli | `br` | `application/javascript` |
| `game.data.br` | Brotli | `br` | `application/octet-stream` |
| `game.loader.js` (không nén) | Không nén | **Không đặt br** | `application/javascript` |

**Không gán header theo đuôi file mà bỏ qua bytes thật.** Một tệp không được nén Brotli mà mang `Content-Encoding: br` cũng sẽ lỗi decode. Với gzip dùng `gzip` tương ứng, không ghi `br` chỉ vì máy chủ đã bật tính năng nén tự động. Tệp có thể được CDN nén động; cần nhìn **response thực tế trong Network panel**.

### Ma trận hai trình duyệt

| Lượt | Trạng thái cache | Việc cần xác minh |
| --- | --- | --- |
| **Browser 1 — Fresh** | Bộ nhớ đệm trống | Tất cả requests của bản 42 có URL/version đúng, Content-Encoding/Type đúng, tải và chạy được. |
| **Browser 1 — Reload** | Cache có nội dung từ lượt Fresh | Reload không trộn assets cũ, đúng ETag/cache-control/hashed filenames. |
| **Browser 2 — Fresh** | Bộ nhớ đệm trống độc lập | Kết quả tương tự browser 1; ghi browser/version/OS. |
| **Browser 2 — Reload** | Cache của browser 2 đã có assets bản 42 | Không trả 304/stale content sai phiên bản, audio/input hoạt động theo browser policy. |

Nếu quy trình còn có **nâng cấp WebGL từ bản 41 đã cache sang 42**, tạo một **tuyến kiểm thử riêng** với cache 41 trước đó; đừng tráo với phép thử “empty cache” dành cho fresh.

### Bằng chứng cần lưu

- URL request (ẩn domain/token nhạy cảm khi chia sẻ), HTTP status, `Content-Encoding`, `Content-Type`, `Cache-Control`, `ETag`, tên/hash asset và dấu hiệu từ cache/service worker nếu có.
- Console lỗi giải nén, parse/compile Wasm hoặc JavaScript; loader/runtime version.
- Sau sửa, chứng minh **hai trình duyệt đều load**, cả **fresh + reload**, không chỉ một lượt hard refresh.
- Đừng coi bật Decompression Fallback là giải pháp duy nhất: khi fallback đang **tắt** theo dữ kiện, trước hết cấu hình máy chủ **serve đúng encoding/type** và chính sách cache. Nếu muốn thay policy fallback, coi đó là **thay đổi cấu hình build** cần QA lại.

## 22. Âm thanh và input trước/sau thao tác đầu tiên

Trên WebGL, trình duyệt có thể giới hạn **autoplay/audio start** cho tới khi người dùng tương tác. Trên mobile, output route, focus và permission có thể thay đổi; trên desktop, bàn phím/gamepad có thể hoạt động theo cửa sổ được focus.

### Một kịch bản kiểm thử có chứng cứ

1. **Trước lần nhấn đầu tiên:** ghi trạng thái AudioContext/âm thanh nếu browser cung cấp, Unity AudioSource đang phát dự kiến hay chưa, input devices được nhận diện, UI focus và quyền tương ứng.
2. **Thao tác đầu tiên:** click/tap nút “Bắt đầu” hoặc xác nhận bằng phím/controller theo đường được sản phẩm hỗ trợ.
3. **Ngay sau thao tác:** xác minh âm thanh bắt đầu/tiếp tục đúng policy, nút UI phản hồi, action map/keyboard/controller hoạt động, không có double-trigger.
4. **Thay input:** rút/cắm controller hoặc đổi focus theo điều kiện hỗ trợ; kiểm tra binding và UI hints.
5. **Sau pause/resume hoặc đổi orientation:** kiểm tra lại audio focus, input và UI, không kết luận “audio hỏng” khi browser đang chặn autoplay trước user gesture.
6. Thực hiện trên **Player build và trình duyệt/thiết bị thật**, không đánh dấu PASS chỉ nhờ Editor Input/Audio simulation.

Không tự khẳng định mọi browser/OS có cùng policy. Ghi **nền tảng, browser version, trạng thái trước/sau gesture** và lỗi console khi có.

## 23. Ví dụ C#: logging build, Scene lifecycle và Safe Area

Ví dụ dùng `UnityEngine`, không yêu cầu editor-only API và có thể gắn vào một GameObject `BuildDiagnostics` tạo **một lần** trong Scene bootstrap của Player thử. Nó ghi thông tin không nhạy cảm khi vào game, đổi orientation/safe area, Scene load, pause/resume và thông báo `Application.lowMemory` khi Unity nhận được.

Đây là **bộ dò bằng log**, không đo peak memory, nhiệt độ hay FPS P95. Những số đó vẫn cần công cụ profiling trên thiết bị.

### `BuildRouteDiagnostics.cs`

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class BuildRouteDiagnostics : MonoBehaviour
{
    private static BuildRouteDiagnostics instance;
    private int lastWidth = -1;
    private int lastHeight = -1;
    private ScreenOrientation lastOrientation;
    private Rect lastSafeArea;

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void OnEnable()
    {
        if (instance != this) return;

        SceneManager.sceneLoaded += OnSceneLoaded;
        Application.lowMemory += OnLowMemory;
    }

    private void Start()
    {
        if (instance != this) return;
        Debug.Log(
            $"[BUILD] app={Application.identifier}; " +
            $"version={Application.version}; " +
            $"unity={Application.unityVersion}; " +
            $"platform={Application.platform}; " +
            $"os={SystemInfo.operatingSystem}; " +
            $"api={SystemInfo.graphicsDeviceType}");
        CheckScreen(force: true);
    }

    private void Update()
    {
        if (instance == this)
            CheckScreen(force: false);
    }

    private void CheckScreen(bool force)
    {
        if (!force && lastWidth == Screen.width &&
            lastHeight == Screen.height &&
            lastOrientation == Screen.orientation &&
            lastSafeArea == Screen.safeArea)
            return;

        lastWidth = Screen.width;
        lastHeight = Screen.height;
        lastOrientation = Screen.orientation;
        lastSafeArea = Screen.safeArea;

        Debug.Log(
            $"[SCREEN] {lastWidth}x{lastHeight}; " +
            $"orientation={lastOrientation}; " +
            $"safeArea={lastSafeArea}");
    }

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log(
            $"[SCENE] loaded={scene.name}; mode={mode}");
    }

    private void OnApplicationPause(bool paused)
    {
        if (instance == this)
            Debug.Log($"[LIFECYCLE] paused={paused}");
    }

    private void OnApplicationFocus(bool focused)
    {
        if (instance == this)
            Debug.Log($"[LIFECYCLE] focus={focused}");
    }

    private void OnLowMemory()
    {
        Debug.LogWarning("[MEMORY] lowMemory callback");
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= OnSceneLoaded;
        Application.lowMemory -= OnLowMemory;
    }

    private void OnDestroy()
    {
        if (instance == this)
            instance = null;
    }
}
```

### Diễn giải đúng ví dụ

- `Screen.safeArea` và orientation được log khi đổi, nhưng **không tự sửa layout**. UI cần SafeAreaFitter/anchor phù hợp và người kiểm thử phải **bấm nút thật** sau khi xoay.
- `OnApplicationPause` có thể không đến ở một số kiểu OS kill; thiếu log không chứng minh app không bị đưa về nền.
- `Application.lowMemory` là một tín hiệu khi Unity nhận cảnh báo, **không phải phép đo bộ nhớ đỉnh 640/920/700 MB**.
- Log Scene loaded không chứng minh save đã load, migration đã commit hoặc UI đã bind. Các thao tác này phải được instrument tại **SaveManager/load coordinator**.
- `DontDestroyOnLoad` chỉ giữ GameObject chẩn đoán giữa Scene; dùng **một bootstrap**, tránh duplicate khi reset flow. Không nhúng mã logging dày đặc vào bản production nếu không có policy về overhead/privacy.

## 24. Ví dụ C#: xác nhận tiến trình **sau** khi SaveManager load xong

Để không nhầm “HUD hiện 0 pha lê vì chưa load” với “save thực mất 20→10”, hãy lấy ảnh chụp state **read-only** từ nguồn dữ liệu của game **sau callback load đã xác nhận thành công**.

### `UpgradeProgressEvidence.cs`

```csharp
using UnityEngine;

// Game tự viết adapter cho save model thật; không sửa state.
public interface IReadOnlyProgressSnapshot
{
    int OpenedLevelCount { get; }
    int CrystalBalance { get; }
    string SchemaVersion { get; }
}

public sealed class UpgradeProgressEvidence : MonoBehaviour
{
    [SerializeField] private MonoBehaviour progressAdapter;

    // SaveManager gọi SAU khi load/migration đã hoàn tất.
    public void CaptureAfterLoad(string testRoute)
    {
        var snapshot = progressAdapter as IReadOnlyProgressSnapshot;
        if (snapshot == null)
        {
            Debug.LogWarning(
                "[PROGRESS] Chưa có read-only adapter hợp lệ.");
            return;
        }

        Debug.Log(
            $"[PROGRESS] route={testRoute}; " +
            $"schema={snapshot.SchemaVersion}; " +
            $"openedLevels={snapshot.OpenedLevelCount}; " +
            $"crystals={snapshot.CrystalBalance}");
    }
}
```

**Dùng đúng:** với tuyến nâng cấp U từ bản sao 41, sau khi game load hoàn tất kỳ vọng `openedLevels=3` và `crystals=20`. Với tuyến Fresh F, kỳ vọng theo **default của game bản 42**, không tự áp giá trị 3/20. Nếu iOS C trả 3/10, lưu log và trace migration để điều tra; **không sửa số dư trong diagnostic script**.

**Giới hạn của ví dụ:** `progressAdapter` cần một `MonoBehaviour` hiện thực interface do dự án tự viết; không thể tự biết save schema của game. Hệ QA nên tách tiến trình gameplay giả lập khỏi dữ liệu thật, giới hạn log và không ghi token, user ID hoặc toàn bộ save raw.

## 25. Phiếu điều tra một lỗi Android Gradle

Đối với mỗi lỗi, điền theo cấu trúc:

```text
Practice context: kiem-thu-ban-dung
Device code: Android A / Android B / test device ID
OS version:
Unity Editor version / Android target toolchain:
Build ID / source revision:
Build variant / exact Gradle task:
Target SDK / min SDK / applicationId / versionCode:
Artifact: APK | AAB | exported project

Observed error (redacted):
Root failure task:
First actionable error:
Relevant manifest element / dependency coordinate:
Source manifest or AAR origin:
Merged manifest evidence:
Packaged manifest evidence:
Proposed fix (owner + scope):
Same variant rebuild result:
Fresh-install result:
41->42 in-place upgrade result (on a copy of original 41 profile):
Player logcat / gameplay check:
PASS / FAIL / N/A, unresolved risks:
```

Nếu muốn báo vấn đề iOS hoặc WebGL, dùng cùng ý tưởng về **build identity, artifact, request/log và kết quả runtime** nhưng thay phần Android Manifest/Gradle bằng **Xcode signing/bundle** hoặc **HTTP headers/cache** thích hợp. Không gửi keystore, private key, Apple signing certificate private material, auth token hoặc save data cá nhân vào báo cáo.

## 26. Ma trận kiểm thử cho bản 42

| Mã | Tuyến/nền tảng | Hành động | Tiêu chí PASS |
| --- | --- | --- | --- |
| Q01 | Android A — F | Cài mới bản 42 trên môi trường test sạch | App launch, giảm chuyển động, Scene/input/audio đúng; không đòi hồ sơ 41. |
| Q02 | Android A — U | Từ bản sao 41 có 3 màn/20 pha lê, cài đè 42 | Giữ đúng 3 màn và 20 pha lê; signing/app ID hợp lệ. |
| Q03 | Android B — F | Cài mới và chạy đường gameplay chuẩn | Có P95 phút 1/20 và peak memory của riêng nhánh F. |
| Q04 | Android B — U | Nâng cấp không clear data, test 20 phút | Dữ liệu 3/20 giữ nguyên; P95 ≤33,3 ms, peak ≤800 MB. |
| Q05 | Android release variant | Xem merged/packaged manifest | Đúng permission, exported Activity, provider authority và SDK versions. |
| Q06 | Android debug/QA variant nếu có | So manifest với release | Khác biệt được giải thích bằng source/variant, không đoán theo tên. |
| Q07 | Gradle manifest conflict | Tái hiện ở sandbox, sửa nguồn đúng owner | Same task/variant build PASS, packaged manifest đúng. |
| Q08 | Gradle dependency variant mismatch | Đọc attributes và graph | Fix đúng dependency/config, không dùng manifest marker để chữa. |
| Q09 | Android install upgrade | Giữ app ID/signing/versionCode | Không uninstall/clear data, install log xác nhận cập nhật. |
| Q10 | Android A/B | P95 phút 1 và phút 20 | Không vượt 33,3 ms ở cả hai mốc; ghi điều kiện đo và sample count. |
| Q11 | Android A/B | Peak memory | Không vượt 800 MB; phân biệt memory metric của công cụ. |
| Q12 | Android B | Điều tra P95 46 ms/peak 920 MB | Có trace CPU/GPU/memory và nhiệt **nếu OS báo**, không quy nguyên nhân vô căn cứ. |
| Q13 | iOS C — F | Cài mới bản 42 và mở UI/cảnh | Không lỗi bundle/permissions/audio/input, save mới hoạt động. |
| Q14 | iOS C — U | Nâng cấp từ bản sao hồ sơ 41 | **3 màn, 20 pha lê** sau load và restart; 3/10 là FAIL. |
| Q15 | iOS C | Đối chiếu Xcode identity/signing | Bundle ID, build config, provisioning hợp lệ; không lưu khóa ký. |
| Q16 | Android/iOS — F & U | Xoay orientation với nút sát mép | Safe area đúng, nút bấm được, UI reduced motion hoạt động. |
| Q17 | Android/iOS — F & U | Background giữa Scene load, rồi resume | Không kẹt loading/duplicate Scene/mất progress/audio. |
| Q18 | WebGL browser 1 | Empty cache và reload | Brotli response có encoding/type phù hợp và cache đúng bản 42. |
| Q19 | WebGL browser 2 | Empty cache và reload | Kết quả như browser 1, không lấy asset phiên bản cũ. |
| Q20 | WebGL | Thao tác đầu tiên sau load | Audio unblock theo browser policy; keyboard/controller state được ghi. |
| Q21 | Android/iOS/desktop khi hỗ trợ | Bàn phím/tay cầm trước-sau first interaction | Không nhận sai device/action map; touch không bị mất khi đổi orientation. |
| Q22 | Android/iOS/WebGL | Build metadata và logs | Mỗi case có thiết bị/OS/Unity/build variant/error/repro/evidence. |
| Q23 | Android/iOS | Đổi giảm chuyển động, đóng mở app | Preference giữ đúng, không can thiệp save tiến trình. |
| Q24 | Release decision | Tổng hợp cả F và U theo từng máy | Không “PASS toàn bản” khi B vượt budget hoặc C mất dữ liệu. |

**F = Fresh, U = Upgrade**. Khi nền tảng không hỗ trợ một thao tác (ví dụ orientation cố định, không có controller hoặc không có API thermal), đánh dấu **N/A kèm lý do**, không ghi PASS bằng suy đoán. Trên các ca đòi hardware signing/permissions, simulator hoặc Editor không đủ chứng minh.

## 27. Bài tập thực hành: điều tra build 42 trước khi mở rộng

### Dữ kiện

Game Unity bản **41** có một hồ sơ chuẩn **3 màn đã mở, 20 pha lê**. Bản **42** thêm tùy chọn **giảm chuyển động**. Trước khi phát hành, QA chạy hai tuyến **cài mới 42** và **nâng cấp 41→42** trên các thiết bị A, B, C; Scene, đường đi và độ sáng màn hình được giữ như nhau.

Ngân sách bài tập là **P95 ≤33,3 ms**, **peak memory ≤800 MB** và **không mất tiến trình**. Kết quả mẫu dành cho luyện quyết định:

| Thiết bị | P95 phút 1 → phút 20 | Peak memory | Hồ sơ sau nâng cấp |
| --- | --- | ---: | --- |
| Android A | **26 → 31 ms** | **640 MB** | 3 màn, 20 pha lê |
| Android B | **30 → 46 ms** | **920 MB** | 3 màn, 20 pha lê |
| iOS C | **21 → 27 ms** | **700 MB** | 3 màn, 10 pha lê |

Máy chủ thử WebGL cung cấp file **Brotli** nhưng thiếu `Content-Encoding`, không bật Decompression Fallback. Hai trình duyệt phải thử **empty cache rồi reload**. Với Android, hồ sơ còn yêu cầu **merged Manifest, Gradle variant và log cài nâng cấp**; với iOS cần **bundle identity/Xcode signing settings/startup log** nhưng không thu khóa ký. Các nút sát mép phải được thử sau khi đổi hướng và app phải được đưa về nền **giữa lúc tải Scene**. Ghi trạng thái âm thanh, bàn phím/tay cầm trước-sau thao tác đầu tiên.

### Yêu cầu cho người học

1. Giải thích **manifest nguồn**, **merged manifest** và **packaged manifest** khác nhau thế nào; vì sao phải xem đúng variant thay vì chỉ nhìn `Assets/Plugins/Android/AndroidManifest.xml`.
2. Với `:launcher:processReleaseMainManifest FAILED`, nêu thứ tự tìm cause, blame/source, sửa đúng plugin/template rồi xác nhận trên APK/AAB. Khác gì với `checkReleaseDuplicateClasses` hoặc `No matching variant`?
3. Viết hai tuyến test **F/U độc lập**. Nêu cách bảo toàn hồ sơ 41 gốc và vì sao không được uninstall app trước khi kết luận nâng cấp.
4. Tính **mức dư/vượt** P95 phút 20 và peak memory của A/B/C theo ngân sách. Đánh giá dữ liệu tiến trình riêng, không cộng các kết quả độc lập.
5. Chọn trạng thái **PASS/FAIL** theo ba tiêu chí dữ liệu mẫu cho từng máy; đề xuất quyết định release khi B và C vẫn chưa được xác minh lại.
6. B có P95 tăng 16 ms sau 20 phút. Liệt kê ít nhất **ba giả thuyết** và bằng chứng cần thu; không mặc định thermal là nguyên nhân.
7. C chỉ còn 10 pha lê. Đề xuất quy trình chạy lại **từ bản sao hồ sơ 41** và thứ tự log để tìm nguyên nhân mà không sửa dữ liệu gốc.
8. Viết hai cặp HTTP headers đúng cho `.wasm.br` và `.framework.js.br`, nêu lỗi nếu thiếu `Content-Encoding` khi fallback tắt; thiết kế test hai browser empty cache và reload.
9. Nêu bằng chứng Android/iOS cần thu mà **không ghi secrets**; phân biệt lỗi cài upgrade với lỗi runtime save migration.
10. Đưa ra sáu trường hợp regression về Safe Area, nút sát mép, background Scene load, âm thanh, keyboard/gamepad và reduced motion, chỉ ra bước phải chạy trên thiết bị thật.

### Tự đối chiếu sau khi hoàn thành bài

- **A:** 31 ms so ngân sách 33,3 ms còn **2,3 ms**; 640 MB so 800 MB còn **160 MB**. Tiến trình 3/20 giữ đủ → **đạt ba tiêu chí trong bảng**.
- **B:** 46 ms vượt **12,7 ms** (dù phút đầu 30 ms đạt); 920 MB vượt **120 MB**. Tiến trình giữ 3/20 → **không đạt** do sustained frame time và memory.
- **C:** 27 ms còn **6,3 ms**; 700 MB còn **100 MB**. Dữ liệu còn **10 thay vì 20 pha lê**, mất **10/20 (50%)** → **không đạt** vì data loss.
- **Kết luận:** **tạm dừng mở rộng**. Kiểm tra B bằng phép đo lặp có CPU/GPU/memory/thermal state nếu có; kiểm tra lại C bằng **bản sao 41 gốc**, không ghi đè hồ sơ ban đầu.
- **Android:** theo dấu `unityLibrary`/`launcher`/AAR tới merged manifest rồi APK/AAB, phân biệt task `process...Manifest` và `check...DuplicateClasses`. Ghi variant và log nâng cấp.
- **iOS:** đối chiếu bundle ID, signing/entitlements Xcode, startup/save migration; **không** tìm Android Manifest của iOS và không thu khóa ký.
- **WebGL:** `Content-Encoding: br` cho payload thực sự Brotli; `Content-Type: application/wasm` với Wasm, `application/javascript` với JS; kiểm cache ở **hai trình duyệt, mỗi trình duyệt cả fresh/reload**.
- **Trình tự test:** Fresh không sẵn có hồ sơ 41, Upgrade phải giữ 3/20; cùng cảnh/đường đi/độ sáng nhưng state đầu độc lập.

## 28. Những lỗi tư duy cần tránh

| Hiểu nhầm | Sửa cách hiểu |
| --- | --- |
| “Có file AndroidManifest trong Assets là biết APK sẽ có gì.” | Phải xem **merged + packaged manifest** của đúng variant. |
| “Unity Development Build chính là Gradle debug variant.” | Hai lớp cấu hình khác nhau; xem task/config được dùng. |
| “Task Gradle nào fail cũng là lỗi Android Manifest.” | Phân loại task dependency/resources/compile/R8/signing/package trước. |
| “tools:replace sửa được mọi lỗi build.” | Chỉ xử lý mâu thuẫn manifest attribute được chỉ định, không chữa missing dependency/code. |
| “Ép minSdk override là đã hỗ trợ máy cũ.” | Runtime có thể crash vì API không có; đánh giá phạm vi hỗ trợ. |
| “BUILD SUCCESSFUL nghĩa là app nâng cấp giữ dữ liệu.” | Phải cài đè **không uninstall** và đọc state sau migration. |
| “Fresh install có thể dùng hồ sơ 41 để tiện thử.” | Đó là tuyến upgrade, không còn fresh. |
| “Một nút nhìn thấy sau rotation tức là click được.” | Phải thử hit target, safe area và input trên thiết bị. |
| “P95 tăng ở phút 20 là vì nóng.” | Cần dữ liệu thermal/CPU/GPU/workload, không suy nguyên nhân chỉ từ tương quan. |
| “iOS C chạy 27 ms nên PASS.” | C mất 10 pha lê; yêu cầu bảo toàn tiến trình bị vi phạm. |
| “WebGL .br có tên file đúng thì browser tự giải nén.” | Server phải gửi **encoding** và **content type** phù hợp; kiểm Network panel. |
| “Hai browser đã load một lần là đủ.” | Cần cả **empty cache + reload**, kiểm versioned assets. |
| “App pause callback luôn đến dù OS kill.” | Lifecycle callbacks không được bảo đảm trong mọi kiểu termination. |
| “Có keyboard/gamepad trong Editor là đủ.” | Browser gesture, mobile focus, controller mapping cần test Player thực. |

## 29. Checklist bàn giao trước khi chấp nhận bản 42

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Có bản 41 chuẩn để nâng cấp không? | Bản sao bất biến được xác minh **3 màn, 20 pha lê** trước mỗi lượt U. |
| F và U có báo cáo độc lập không? | Fresh có default mới; Upgrade giữ tiến trình 41 và có log install. |
| Android build có đúng variant và task log không? | Ghi build type/flavor thực, Gradle root cause và source manifest. |
| Đã xem merged/packaged manifest Android chưa? | Component, permissions, exported, provider authorities đúng. |
| App ID/signing/versionCode hợp lệ cho upgrade chưa? | Không uninstall hoặc clear data để “qua” test. |
| iOS bundle/Xcode signing có được đối chiếu chưa? | Có log setup, không lộ private signing material. |
| WebGL Brotli response có đúng chưa? | Encoding/type thực và cache/version đã được kiểm cả hai browser. |
| UI reduced motion/safe area có usable không? | Nút sát mép bấm được sau đổi hướng và khi giảm chuyển động. |
| Background giữa Scene load có phục hồi không? | Không duplicate Scene, không mất state, input/audio đúng khi resume. |
| Audio/keyboard/controller có chứng cứ trước-sau gesture không? | Ghi platform policy và trạng thái thực trên thiết bị. |
| P95 và memory có đạt ngân sách ở phút 1/20 không? | ≤33,3 ms và ≤800 MB, điều kiện/nguồn đo minh bạch. |
| B và C đã được retest đúng vấn đề chưa? | B kiểm sustained/memory; C nâng cấp lại từ bản sao 41 đủ 3/20. |
| Có ghi thermal chỉ khi đo được không? | `Not available` nếu OS không cung cấp, không tự gán nguyên nhân. |
| Release decision đã dựa trên tất cả tiêu chí chưa? | Không rollout mở rộng khi còn P95/memory/data loss FAIL. |

**Ghi nhớ:** đọc lỗi Android Unity phải bắt đầu ở **Gradle module/task/variant**, lần theo các **manifest nguồn của app và thư viện** tới **merged manifest**, rồi kiểm chứng **gói APK/AAB cuối**. Một build thành công chưa đủ: tuyến **cài mới** và **nâng cấp từ bản 41** phải được kiểm riêng, với dữ liệu cũ được bảo vệ. Trong dữ kiện `kiem-thu-ban-dung`, **A đạt ba ngân sách mẫu, B vượt P95 và bộ nhớ, C mất 10 pha lê**; vì vậy chưa thể mở rộng bản 42. Cùng lúc, lỗi WebGL Brotli thuộc **HTTP encoding/cache**, còn iOS cần **Xcode signing và save migration evidence**, không phải Android Manifest. Bằng chứng đúng nguồn, kiểm thử trên thiết bị thật và quyết định dựa trên cả **hiệu năng, dữ liệu lẫn trải nghiệm** mới làm nên một quy trình phát hành có thể tin cậy.
