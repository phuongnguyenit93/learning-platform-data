# Rà soát quyền riêng tư, mục đích sử dụng API và SDK theo yêu cầu hiện hành

## Bối cảnh và mục tiêu bài học

Ứng dụng giả định **Kho Di Động** chạy trên iPhone/iPad, được xây dựng bằng **Swift/SwiftUI**, dùng một số thành phần UIKit, Core Location, Camera/Photos Picker, Keychain, SQLite/Core Data, BackgroundTasks và Share Extension. Nhân viên lưu phiếu, ảnh chứng từ và vị trí giao nhận để làm việc ngoại tuyến rồi đồng bộ khi có mạng. Bản **5.2.0** dự kiến phát hành qua **TestFlight và App Store**, đồng thời nâng SDK crash reporting, analytics và thư viện xử lý ảnh.

Khi nâng cấp, QA phát hiện bốn câu hỏi chưa trả lời:

1. App gọi `UserDefaults`, đọc dung lượng ổ đĩa để cảnh báo trước khi lưu ảnh, và một SDK đọc thời gian khởi động hệ thống. **Những API nào cần “approved reason”, ai phải khai báo, lý do có đúng chức năng thực không?**
2. Một SDK analytics báo “không tracking”, nhưng network trace cho thấy một số request truyền định danh liên kết được với tài khoản. **Privacy manifest, App Privacy trên App Store và hành vi thực có khớp không?**
3. App mới xin camera, vị trí và khả năng truy cập ảnh, nhưng người dùng có thể từ chối hoặc chỉ cấp quyền giới hạn. **Purpose strings, runtime permission và cách sử dụng dữ liệu có minh bạch, cần thiết không?**
4. App tích hợp nhiều thư viện qua Swift Package Manager, XCFramework và một thành phần đa nền tảng. **SDK nào thuộc danh sách của Apple yêu cầu privacy manifest và chữ ký; tài liệu của SDK có phản ánh binary cuối cùng được phát hành không?**

Đây là chủ đề **Phát hành iOS** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền, lưu trữ offline, tác vụ nền và lựa chọn đa nền tảng. Bài tập trung **privacy review trước iOS release**, không phải lời khuyên rằng chỉ cần có một file plist là được App Review chấp thuận. Những ví dụ và số liệu về Kho Di Động đều **giả định để học**, không mô tả một ứng dụng thật. Không có ghi chú đặc biệt bổ sung.

**Thời điểm đối chiếu:** 15/12/2026. Theo tài liệu Apple Developer được kiểm tra cho bài này, các yêu cầu đối với **required-reason APIs** và **commonly used third-party SDKs** đã áp dụng từ năm 2024; Apple bổ sung yêu cầu kiểm tính hợp lệ của privacy manifests, trong đó có mốc cập nhật từ 2024–2025. **Danh sách API, approved reasons, SDK, điều kiện phân phối, điều khoản và App Review Guidelines có thể tiếp tục thay đổi**: trước mỗi lần nộp bản thật phải kiểm phiên bản tài liệu và thông báo App Store Connect mới nhất. Không sao chép mã lý do cũ mà không đối chiếu điều kiện sử dụng.

### Sau bài, học viên có thể

1. Phân biệt **purpose string (Info.plist), quyền runtime của iOS, privacy manifest (PrivacyInfo.xcprivacy), required-reason APIs, App Privacy details, ATT, SDK signatures và privacy policy**.
2. Lập **data-flow inventory** có nguồn, loại dữ liệu, mục đích, người nhận, retention, account scope và khả năng tracking.
3. Xác minh chính xác các **required-reason API categories** và chọn reason được Apple phê duyệt đúng với **hành vi thực**, không chỉ qua một mã lý do trông hợp lệ.
4. Tạo và kiểm **PrivacyInfo.xcprivacy** đúng schema, đúng app target/SDK target và vị trí trong archive; dùng Xcode privacy report để đối chiếu App Store Connect.
5. Rà soát **third-party SDK supply chain**, gồm static/dynamic frameworks, Swift packages, XCFrameworks, App Clips, extensions, Flutter/React Native/Unity SDK và danh sách Apple cập nhật.
6. Thiết kế kiểm thử cho **camera, photo library limited, location precise/reduced, background, notifications, ATT denied**, gồm privacy-preserving fallback.
7. Phân biệt **data collection, linking, tracking, profiling/fingerprinting**, tránh lẫn quảng cáo/đo lường với chẩn đoán kỹ thuật nội bộ.
8. Xây **CI/release gates** độc lập cho privacy manifest, required reasons, runtime API/network behavior, SDK provenance và review metadata.
9. Giải bộ 100 tình huống kiểm tra và sáu bài tập thực hành có đáp án, tính tỷ lệ đúng mẫu số và giữ **FAIL/UNKNOWN** cho hard blockers.

**Nguyên tắc xuyên suốt:** “Xcode build thành công”, “đã bật system permission”, “SDK nói không tracking” và “manifest hợp lệ về cú pháp” là **bốn nhận định khác nhau**. Không nhận định nào một mình bảo đảm rằng dữ liệu đang được dùng đúng mục đích, App Privacy details chính xác hoặc bản phát hành có đủ bằng chứng đáp ứng yêu cầu Apple.

## 1. Bảy lớp cần rà soát khi phát hành iOS

### 1.1. Bảng phân biệt chính xác

| Lớp | Nơi khai báo/kiểm | Câu hỏi chính | Không thay thế được |
|---|---|---|---|
| **Usage description / purpose string** | `Info.plist`, ví dụ `NSCameraUsageDescription` | Vì sao app yêu cầu truy cập dữ liệu/tài nguyên do hệ điều hành bảo vệ? | Approved reason cho fingerprinting-sensitive API |
| **Runtime permission** | API iOS: camera, Photos, location, ATT… | Người dùng đã cho phép tới mức nào, có thu hồi không? | App Privacy disclosure và hợp pháp hóa mọi mục đích |
| **Privacy manifest** | `PrivacyInfo.xcprivacy` của app/SDK | Thu thập gì, tracking, domains, required-reason API nào? | Điều khoản chính sách và hành vi thực |
| **Required-reason API declaration** | `NSPrivacyAccessedAPITypes` trong manifest | Đúng API category và approved reason có được dùng đúng giới hạn? | Camera/Photos purpose text |
| **Third-party SDK manifest/signature** | SDK artifacts, archive, Xcode validation | SDK nào phải có manifest/signature và ai chịu trách nhiệm? | Đảm bảo SDK không thu thập ngoài khai báo |
| **App Privacy details / Nutrition Labels** | App Store Connect, mức app/platform | Người dùng được cho biết các data practices thực tế nào? | Manifest của từng SDK hoặc ATT prompt |
| **Actual behavior and governance** | Runtime/network tests, consent, privacy policy, retention, review | App, SDK và backend có đúng mục đích, chủ thể, quyền và retention không? | Bất kỳ checkbox đơn lẻ nào |

Một app được người dùng cho quyền camera **không đồng nghĩa** được phép gửi ảnh sang ad SDK. Một app không dùng IDFA **vẫn có thể tracking** nếu liên kết dữ liệu giữa các công ty theo định nghĩa ATT. Một required reason như “đọc dung lượng để kiểm đủ chỗ lưu ảnh” **không phải** permission để sử dụng dung lượng làm fingerprint của thiết bị.

### 1.2. Sơ đồ kiểm soát từ tính năng tới App Store

```mermaid
flowchart TD
    FEAT["Tính năng: phiếu kho, ảnh, vị trí, offline sync"] --> DATA["Inventory data: nguồn, mục đích, người nhận, retention"]
    FEAT --> API["Inventory APIs + SDKs + embedded targets"]
    DATA --> CONSENT["Info.plist purpose strings + runtime grants + ATT, nếu cần"]
    API --> REASONS["Required-reason API categories + approved reasons"]
    API --> SDKS["Third-party SDK manifest/signature/source review"]
    DATA --> MANIFEST["Privacy manifests: app + SDK, valid declarations"]
    REASONS --> MANIFEST
    SDKS --> MANIFEST
    CONSENT --> RUNTIME["Device tests: permission, offline, account, network, background"]
    MANIFEST --> REPORT["Signed/archive output + Xcode privacy report"]
    RUNTIME --> REAL["Verified actual data flow + consent/retention"]
    REPORT --> LABEL["App Store Connect App Privacy details + policy URL"]
    REAL --> LABEL
    LABEL --> GATE{"All required privacy gates PASS?"}
    GATE -->|"FAIL/UNKNOWN"| HOLD["Block candidate; fix code/SDK/declaration"]
    GATE -->|"PASS"| SUBMIT["Authorized TestFlight/App Store submission"]
```

### 1.3. Không suy hiện trạng từ source tree

Project có thể import một SDK nhưng không liên kết nó vào bản Release, hoặc SDK transitively mang thêm frameworks khi chạy CocoaPods/SPM. Có thể app target chứa `PrivacyInfo.xcprivacy` nhưng bản archived product thiếu vì file không thuộc **target resources**. Vì vậy cần ba mặt bằng chứng:

- **Declared:** source/config trong repository, third-party SDK docs, Info.plist/manifests.
- **Packaged:** nội dung `.xcarchive`/app bundle, extension/embedded framework/resource bundles, signatures, dependencies đã link.
- **Observed:** mạng và quyền/runtime khi chạy Release/TestFlight, actual data sent và đối tác nhận.

Một kết luận “không tracking” cần kiểm cả ba, không chỉ hỏi team marketing hoặc đọc file plist.

### 1.4. Ownership khi app dùng nhiều team

| Chủ thể | Trách nhiệm |
|---|---|
| **Product owner** | Tính năng thực sự cần dữ liệu nào, user-facing purpose và lựa chọn từ chối |
| **iOS engineer** | API calls, permission flow, app manifest, Info.plist, native/extension packages |
| **SDK owner/vendor** | Manifest và chữ ký của SDK, dữ liệu thu thập, required reasons thuộc code SDK |
| **Security/privacy owner** | Data mapping, ATT/tracking interpretation, retention, policy và việc đánh giá incident |
| **Release engineer** | Xcode archive/privacy report, provenance, App Store Connect checks, signed candidate |
| **QA** | Negative permission states, SDK network inspection, offline/account/isolation and user flows |
| **Reviewer được ủy quyền** | Chấp nhận bản phát hành/ngoại lệ đúng phạm vi và audit evidence |

Developer của app chịu trách nhiệm **cả code bên thứ ba được đưa vào app**, không thể chuyển toàn bộ trách nhiệm cho SDK vendor. Tham khảo [Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/).

## 2. Data-flow inventory: bước phải làm trước khi điền manifest

### 2.1. Một data-flow là gì?

Một bản ghi inventory tối thiểu phải trả lời:

```text
Data flow = WHO collects WHAT, FROM WHERE, WHEN, FOR WHAT PURPOSE,
            WHERE it goes, TO WHOM it is linked, WHETHER tracking applies,
            HOW LONG it is kept, HOW deletion/opt-out works.

Evidence = owning module + SDK version + code/API entry point
           + runtime network proof + manifest/label linkage.
```

Các dấu hỏi như “SDK tự quản” hoặc “chỉ analytics” **không đủ**. Cần xác định cụ thể crash data, app instance ID, user ID, performance traces, vị trí, ảnh, email, receipt metadata, diagnostic logs hay device properties.

### 2.2. Ví dụ inventory cho Kho Di Động

| Data/nguồn | Mục đích khả dĩ | Lưu ở đâu | Kiểm về privacy |
|---|---|---|---|
| Phiếu xuất/nhập và account ID | Nghiệp vụ và đồng bộ | Local DB + backend doanh nghiệp | Owner scope, retention, xóa, App Privacy nếu thu thập |
| Ảnh chứng từ do user chọn/chụp | Chứng minh giao nhận | App container, backend khi upload | Consent/purpose; không tự gửi vào analytics |
| Vị trí khi xác nhận giao hàng | Đúng điểm giao, nếu sản phẩm thật cần | Backend theo policy | Precise/reduced; background vs when-in-use |
| App preference trong `UserDefaults` | Cấu hình hiển thị/hàng đợi | On-device | Required reason UserDefaults; tránh secret |
| Disk free space | Kiểm có đủ dung lượng lưu ảnh offline | Chỉ xử lý tại thiết bị theo reason cụ thể | Không gửi device free space ra ad analytics |
| Crash trace | Sửa lỗi | Vendor crash reporting, theo consent/policy | Crash data category, PII scrubbing |
| Performance metrics | Hiệu năng | SDK collector | Data type, linking, retention |
| Push token | Gửi notification nghiệp vụ | APNs + backend | Account binding, logout/revoke, purpose |
| Device advertising ID/measurement | Chỉ nếu thật có quảng cáo/tracking | Ad SDK | ATT, manifest tracking domains, labels |

Mô tả “lưu trên thiết bị” không đủ để kết luận chắc chắn không có collection: một SDK có thể **đọc rồi gửi dữ liệu** ngay lúc startup. Ngược lại, chỉ có data cục bộ **không tự có nghĩa App Store collection label phải ghi cùng một cách**; phải đối chiếu định nghĩa “collected” của Apple và dữ liệu thực gửi khỏi thiết bị. Tham khảo [Apple — App privacy details](https://developer.apple.com/app-store/app-privacy-details/).

### 2.3. Phân loại linked, tracking và purpose

Một loại dữ liệu được **linked to user** khi có thể gắn với danh tính theo định nghĩa của Apple; không nhất thiết phải chứa email rõ ràng. Opaque account ID vẫn có thể là linked nếu backend dùng nó để xác định người dùng.

**Tracking** không đồng nghĩa “app lưu một log.” Theo chính sách ATT, tracking liên quan tới việc liên kết dữ liệu người dùng/thiết bị từ ứng dụng với dữ liệu của ứng dụng, website hoặc tài sản ngoại tuyến thuộc công ty khác cho quảng cáo có mục tiêu hoặc đo lường quảng cáo, hoặc chia sẻ với data broker theo định nghĩa áp dụng. Cần xét **thực thể sở hữu và mục đích chia sẻ**, không chỉ loại identifier. Tham khảo [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/).

Một SDK analytics có thể không tracking trong một cấu hình nhưng **có tracking ở cấu hình khác** khi bật advertising features hoặc cross-app measurement. Không dựa vào tên vendor để đánh dấu `NSPrivacyTracking=true/false`; kiểm phiên bản, flags, network destinations và contracts.

### 2.4. Mục đích không phải cột “đẹp” để điền

Apple định nghĩa những purpose categories như App Functionality, Analytics, Product Personalization, Developer Advertising, Third-Party Advertising và Other. Ghi `App Functionality` cho mọi data vì “app cần chạy” **không chính xác** nếu SDK dùng dữ liệu để phân tích marketing. Một data type có thể được dùng cho nhiều purposes và cần khai báo theo thực tế. Tham khảo [Apple — NSPrivacyCollectedDataTypePurposes](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatypepurposes).

### 2.5. Account logout, offline queue và privacy

Nếu tài khoản A tạo phiếu có ảnh/vị trí rồi đăng xuất, app B đăng nhập:

1. Không để worker A dùng token B để gửi ảnh A.
2. Không copy analytics user ID A sang B.
3. Không bật lại tracking/consent của A cho B.
4. Giữ hoặc xóa local drafts theo **product retention và user deletion rights**; không xóa tùy tiện dẫn đến mất dữ liệu.
5. Hủy/park background jobs theo account ownership; backend xác thực resource.
6. Khi khôi phục/reinstall app, không giả SDK device ID hoặc Keychain token còn giữ nguyên.

Privacy review phải kiểm **quyền ở thời điểm xảy ra side effect**, không chỉ lúc xin permission ban đầu.

## 3. PrivacyInfo.xcprivacy: cấu trúc, vị trí và ý nghĩa

### 3.1. Privacy manifest là property list, không phải Privacy Policy

Theo Apple, `PrivacyInfo.xcprivacy` là **property list** mô tả các data practices và required-reason API usage của app hoặc SDK. Những key cấp cao được tài liệu hóa gồm:

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `NSPrivacyTracking` | Boolean | Có dùng data cho tracking theo định nghĩa ATT hay không |
| `NSPrivacyTrackingDomains` | Array of String | Các domains phục vụ tracking khi `NSPrivacyTracking=true` |
| `NSPrivacyCollectedDataTypes` | Array of Dictionary | Loại dữ liệu thu thập, linked, tracking và purposes |
| `NSPrivacyAccessedAPITypes` | Array of Dictionary | Required-reason API categories và các approved reasons |

Đây là bốn nhóm **khác nhau**. Không đặt camera permission vào `NSPrivacyAccessedAPITypes` chỉ vì muốn truy cập camera; runtime permissions thuộc iOS APIs và `Info.plist`. Không dùng `NSPrivacyTracking=false` để khẳng định mọi collected-data category là `false`.

Tham khảo [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files) và [Apple — App Privacy Configuration](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration).

### 3.2. Ví dụ plist hợp lệ về cấu trúc cho chức năng cụ thể

Giả định **code do app team viết** sử dụng `UserDefaults.standard` chỉ để lưu tùy chọn của app và kiểm `volumeAvailableCapacityForImportantUsageKey` để **tránh ghi ảnh khi thiếu dung lượng**, với hành vi thay đổi mà user quan sát được. Theo các approved reasons Apple đã được đối chiếu:

- `NSPrivacyAccessedAPICategoryUserDefaults` + `CA92.1`: app đọc/ghi user defaults **chỉ app của mình truy cập**.
- `NSPrivacyAccessedAPICategoryDiskSpace` + `E174.1`: kiểm đủ dung lượng để ghi hoặc điều kiện thấp dung lượng theo mục đích được phép; không tùy tiện truyền dữ liệu này tới server/SDK.

Ví dụ plist dưới đây chỉ phù hợp **khi hai usages và ràng buộc reason đúng thật**; không phải template để mọi ứng dụng copy.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>NSPrivacyTracking</key>
  <false/>
  <key>NSPrivacyAccessedAPITypes</key>
  <array>
    <dict>
      <key>NSPrivacyAccessedAPIType</key>
      <string>NSPrivacyAccessedAPICategoryUserDefaults</string>
      <key>NSPrivacyAccessedAPITypeReasons</key>
      <array>
        <string>CA92.1</string>
      </array>
    </dict>
    <dict>
      <key>NSPrivacyAccessedAPIType</key>
      <string>NSPrivacyAccessedAPICategoryDiskSpace</string>
      <key>NSPrivacyAccessedAPITypeReasons</key>
      <array>
        <string>E174.1</string>
      </array>
    </dict>
  </array>
</dict>
</plist>
```

**Phạm vi ví dụ:** không khai `NSPrivacyCollectedDataTypes` vì bài này **chưa xác lập dữ liệu thực sự được gửi ra khỏi thiết bị** và muốn tránh tự bịa data practices. App thực có SDK crash/analytics/backend thì phải khai đúng collected types theo dữ kiện kiểm toán. `NSPrivacyTracking=false` **chỉ được giữ khi inventory/network review chứng minh không tracking**; nếu app hoặc SDK thực sự tracking thì cần thiết kế khác và ATT.

Mã `CA92.1` chỉ áp dụng cho **UserDefaults riêng app**; nếu app dùng `UserDefaults(suiteName:)` trong **App Group** cho app và Share Extension, phải kiểm approved reason **`1C8F.1`** và ràng buộc chỉ dữ liệu trong App Group. Không tùy tiện dùng `CA92.1` để đọc managed configuration hoặc dữ liệu ngoài app. Tham khảo [Apple — NSPrivacyAccessedAPITypeReasons](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons).

### 3.3. Ví dụ khai collected data khi thực sự có crash reporting

Nếu app thực sự **gửi crash data** cho crash collector để phục vụ app functionality, không tracking, và **đã có evidence** rằng crash data không linked với user identity theo cách Apple định nghĩa, một mục khai báo có thể mang cấu trúc:

```xml
<key>NSPrivacyCollectedDataTypes</key>
<array>
  <dict>
    <key>NSPrivacyCollectedDataType</key>
    <string>NSPrivacyCollectedDataTypeCrashData</string>
    <key>NSPrivacyCollectedDataTypeLinked</key>
    <false/>
    <key>NSPrivacyCollectedDataTypeTracking</key>
    <false/>
    <key>NSPrivacyCollectedDataTypePurposes</key>
    <array>
      <string>NSPrivacyCollectedDataTypePurposeAppFunctionality</string>
    </array>
  </dict>
</array>
```

**Đây chỉ là đoạn XML bên trong dictionary gốc, không phải file plist độc lập hoàn chỉnh.** Nếu crash SDK liên kết sự kiện với account ID hoặc còn thu analytics, performance, other diagnostics, device data v.v. thì **phải sửa các fields/type/purposes theo đúng thực tế**. Thông tin trong manifest của **SDK** thuộc trách nhiệm SDK, app team phải tổng hợp để cập nhật App Privacy details cho sản phẩm. Không ghi `Linked=false` mặc định chỉ vì crash report dùng một identifier dạng hash.

### 3.4. Manifest của app và manifest của SDK không hoán đổi

Apple quy định app khai **API do app code gọi** trong app manifest, còn third-party SDK khai API do **SDK code gọi** trong manifest của SDK; một SDK **không được dựa vào manifest của host app hoặc SDK khác** để khai thay required-reason API usage của chính nó. Điều này đặc biệt quan trọng nếu SDK được embed như dynamic framework. Tham khảo [Apple — Describing use of required reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api).

Ví dụ:

```text
Warehouse.app/
  PrivacyInfo.xcprivacy               <- first-party app declarations
  Frameworks/
    AnalyticsKit.framework/
      PrivacyInfo.xcprivacy           <- AnalyticsKit SDK declarations
    ImageKit.framework/
      PrivacyInfo.xcprivacy           <- ImageKit SDK declarations
  PlugIns/
    WarehouseShareExtension.appex/
      PrivacyInfo.xcprivacy           <- extension/target declarations if applicable
```

Đây là **layout minh họa** để hiểu ownership; vị trí thực phụ thuộc framework, bundle/resources, Xcode/SDK integration và Apple packaging rules. Đối với static libraries, Swift Packages và XCFrameworks, file manifest có thể được đưa vào **resource bundles** chứ không phải nằm ngay cạnh executable. Cần xác minh nơi Apple yêu cầu và **archive cuối cùng**. Tham khảo [Apple — Adding a privacy manifest to your app or third-party SDK](https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk).

### 3.5. Manifest không phải một file ký riêng tùy tiện

`PrivacyInfo.xcprivacy` được **đóng gói vào signed app/SDK artifacts** theo cơ chế platform; nó không phải file giấy chứng nhận có chữ ký riêng để lập trình viên tự tạo bằng cách thêm field `signature=true`. SDK signature requirements lại là một lớp **supply-chain authenticity** khác: khi dùng binary SDK thuộc diện yêu cầu, Xcode/Apple kiểm chuỗi ký/vendor theo quy trình được hỗ trợ.

### 3.6. Xcode tạo file và target membership

Trong Xcode, thao tác thường gặp:

1. **File > New File > App Privacy File**.
2. Đặt tên đúng `PrivacyInfo.xcprivacy`.
3. Chọn **target membership** của app hoặc SDK/extension phù hợp.
4. Khai đúng keys/types/approved reasons, kiểm schema.
5. Tạo **Archive Release**, xác minh file nằm trong sản phẩm/embedded bundles.
6. Generate Privacy Report, review với App Privacy details và actual data flows.

Với Swift Package, cần đặt manifest trong resources và khai trong `Package.swift` qua `resources: [.process("PrivacyInfo.xcprivacy")]` hoặc cấu hình thích hợp. File có trong repository nhưng **không được resource processing đưa vào binary** sẽ không có tác dụng cho archive. Dùng `plutil -lint` để kiểm cú pháp, sau đó vẫn phải kiểm **keys/values đúng schema và required reasons đúng use case**.

### 3.7. Ví dụ Swift Package resource

```swift
// Đoạn trích Package.swift giả định, không phải manifest của app host.
.target(
    name: "WarehouseSharedSDK",
    resources: [
        .process("PrivacyInfo.xcprivacy")
    ]
)
```

Phải đặt path tương ứng target thực, Xcode/platform version hỗ trợ resource bundling, và xác minh bundle cuối cùng. **Không dùng ví dụ này để thay requirements cho binary XCFramework của vendor khác.**

### 3.8. Ba mức validation

| Cấp | Công cụ/bằng chứng | Giới hạn |
|---|---|---|
| **Cú pháp property list** | `plutil -lint PrivacyInfo.xcprivacy` | Không phát hiện một approved reason sai mục đích |
| **Schema + bundle/package validation** | Xcode archive, kiểm tất cả `PrivacyInfo.xcprivacy`, Xcode privacy report, App Store Connect validation | Không tự khẳng định SDK không gửi data ngoài khai báo |
| **Semantic + runtime review** | Code/SDK inventory, permission tests, network traces, App Privacy + privacy policy review | Phải lặp lại khi SDK/version/features thay |

Theo Apple, manifest có key hoặc value không hợp lệ có thể bị từ chối; `plutil -lint` báo OK **không chứng minh Apple chấp nhận value của mọi key**. Tham khảo [Apple — TN3181](https://developer.apple.com/documentation/technotes/tn3181-debugging-invalid-privacy-manifest).

### 3.9. Tại sao không sửa trực tiếp archive để “qua validate”?

Việc xóa/sửa manifest trong một archive đã ký có thể làm **chữ ký của sản phẩm thay đổi hoặc không còn hợp lệ**, và Xcode có thể cần re-sign khi phân phối. Hành động đúng hơn là **sửa source hoặc cập nhật SDK vendor, build/archive lại, kiểm exact final artifact và test**; mọi thay đổi trong app bundle sau approval cần thực hiện lại xác minh provenance/privacy. Đừng xóa manifest SDK chỉ vì vendor gửi một file lỗi mà không đánh giá hậu quả và yêu cầu Apple.

## 4. Required-reason APIs: chọn lý do nào cho đúng?

### 4.1. Mục tiêu: chống fingerprinting

Một số APIs có thể bị lạm dụng để lấy tín hiệu đặc trưng của thiết bị nhằm tạo fingerprint. Apple yêu cầu **declared approved reason** cho các nhóm được liệt kê, **kể cả API do third-party SDK gọi**. Việc user đồng ý ATT tracking **không làm device fingerprinting trở thành được phép**. Nếu use case không thuộc approved reasons, hướng xử lý là **thiết kế cách làm khác hoặc xin Apple bổ sung reason nếu đủ điều kiện**, không tự bịa mã. Tham khảo [Apple — Describing use of required reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api).

### 4.2. Các nhóm API đã được tài liệu hóa

Tại thời điểm đối chiếu, Apple có các nhóm trong danh sách required reason gồm:

| API category | Ví dụ API | Thẩm định cần làm |
|---|---|---|
| `NSPrivacyAccessedAPICategoryFileTimestamp` | `stat`, `fstat`, file creation/modification date | Đọc metadata file nào, vì sao, gửi đi đâu? |
| `NSPrivacyAccessedAPICategorySystemBootTime` | `ProcessInfo.systemUptime`, `mach_absolute_time` | Đo thời gian trong app hay suy thiết bị? |
| `NSPrivacyAccessedAPICategoryDiskSpace` | `volumeAvailableCapacityForImportantUsageKey`, `statfs` | Có thật kiểm/dùng dung lượng đúng lý do được duyệt? |
| `NSPrivacyAccessedAPICategoryActiveKeyboards` | `activeInputModes` | Có thiết kế UI cần thông tin keyboard theo reason? |
| `NSPrivacyAccessedAPICategoryUserDefaults` | `UserDefaults` | App-only/App Group/managed config khác nhau |

Danh sách **có thể được Apple bổ sung/sửa**. Không dựa vào bảng này như danh mục vĩnh viễn. Tài liệu: [Apple — NSPrivacyAccessedAPIType](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype).

### 4.3. API được gọi “trực tiếp” và “gián tiếp”

Một library gọi `stat` bên trong framework dù app chỉ dùng method `saveImage()` có thể làm ứng dụng chịu yêu cầu ở SDK layer. Nên lập:

```text
Call site / dependency:
  first-party code or third-party SDK version
  required-reason API category
  concrete method/call path, static + runtime evidence
  business reason and user-visible behavior
  approved reason code and its restrictions
  owning target/bundle for PrivacyInfo.xcprivacy
  restrictions on off-device transmission
  reviewer, date, validation evidence
```

Không tự thêm mã reason vào app manifest để che SDK thiếu manifest của chính nó. Với SDK thuộc danh sách Apple, **manifest/signature vendor** phải được kiểm theo yêu cầu áp dụng.

### 4.4. Ví dụ: file timestamps trong app container

Ứng dụng dùng `FileManager` đọc modification date của **file ảnh do chính app lưu** để sắp xếp cleanup/retention. Apple có reason **`C617.1`** cho access file timestamps/metadata trong app container/App Group/CloudKit container với điều kiện đúng phạm vi. Nếu người dùng chọn một tệp từ document picker, reason về tài liệu **user-granted access** là nhóm ngữ nghĩa khác (Apple nêu `3B52.1`). Không dùng C617.1 để quét metadata tệp bất kỳ ngoài quyền app, và không gửi timestamp phục vụ fingerprint. Từng reason có điều kiện data transmission riêng, phải đọc đầy đủ trước khi dùng.

### 4.5. Ví dụ: dung lượng disk trước khi lưu ảnh

Code app:

```swift
import Foundation

struct DiskBudgetResult {
    let canStore: Bool
    let availableBytes: Int64?
}

func checkSpaceBeforeSavingPhoto(
    neededBytes: Int64,
    fileURL: URL
) -> DiskBudgetResult {
    guard neededBytes > 0 else {
        return DiskBudgetResult(canStore: false, availableBytes: nil)
    }
    let values = try? fileURL.resourceValues(
        forKeys: [.volumeAvailableCapacityForImportantUsageKey]
    )
    guard let available = values?.volumeAvailableCapacityForImportantUsage else {
        // Không biết: không giả thiết đủ chỗ để ghi dữ liệu quan trọng.
        return DiskBudgetResult(canStore: false, availableBytes: nil)
    }
    return DiskBudgetResult(
        canStore: Int64(available) >= neededBytes,
        availableBytes: Int64(available)
    )
}
```

**Điều kiện:** `fileURL` phải nằm ở volume phù hợp; đây chỉ là **preflight hint**, dung lượng có thể đổi giữa check và write (TOCTOU). Khi ghi file thật vẫn xử lý `ENOSPC`/write error, bảo vệ bản nháp cũ và hiển thị thông báo. Nếu API được dùng để kiểm đủ chỗ lưu file và app thực sự thay đổi behavior, lý do `E174.1` có thể thích hợp **theo điều kiện Apple**. Không gửi giá trị free space vào ad SDK/tracking; đừng biến một lý do chức năng thành đặc trưng thiết bị. Version Swift/SDK có thể khác về kiểu value, cần compile/test.

### 4.6. Ví dụ: UserDefaults app vs App Group

```swift
import Foundation

// Lưu tùy chọn chỉ thuộc app; mục đích phù hợp reason CA92.1 nếu điều kiện khác đúng.
UserDefaults.standard.set("compact", forKey: "receipt.layout")

// Chia sẻ một tùy chọn với Share Extension trong App Group hợp lệ.
let sharedDefaults = UserDefaults(suiteName: "group.com.example.warehouse")
sharedDefaults?.set("metric", forKey: "units.display")
```

App Group usage cần đánh giá reason **`1C8F.1`** thay vì mặc định `CA92.1`. Đây là **mã lý do Apple**, không phải permission code hoặc entitlement của iOS. App Group capability vẫn cần đúng signing/provisioning; reason trong manifest **không tạo quyền truy cập App Group**.

Không dùng `UserDefaults` lưu access token. Với secret dùng **Keychain** theo security model, tách encryption/backup/retention và account scope.

### 4.7. Ví dụ: system boot time và đo elapsed time

Một app có thể cần `ProcessInfo.processInfo.systemUptime` để đo elapsed time nội bộ. Apple mô tả **`35F9.1`** cho việc tính thời lượng giữa các sự kiện trong app hoặc timers, với **hạn chế về dữ liệu được gửi off-device**. Việc dùng boot time để suy fingerprint **không được hợp pháp hóa** bằng mã 35F9.1. Nếu SDK đo performance rồi gửi raw uptime cùng device identifiers, cần kiểm chính xác rule và hạn chế, không tự kết luận “chỉ để analytics thì được”.

### 4.8. Không chọn “reason gần đúng”

| Hành vi | Cách quyết định |
|---|---|
| Dùng disk space để ngăn lưu ảnh khi hết dung lượng | Xem reason `E174.1` và kiểm behavior thật |
| Gửi disk space + uptime để tạo device ID ổn định | Không được hợp thức bằng reason chức năng |
| Dùng UserDefaults riêng app | Xem `CA92.1` |
| Dùng UserDefaults trong App Group | Xem `1C8F.1` |
| SDK đóng vai wrapper cho required API | Phải đọc reason chỉ dành cho SDK và điều kiện chặt; không tự nhận |
| Đọc file metadata ngoài app do user chọn | Xem reason cho user-granted access, không đoán từ app container |
| Một API không có approved reason phù hợp | Thay thiết kế, loại API/SDK hoặc đề nghị Apple xem xét reason |

**Mỗi mã phải gắn với một use case thật và hạn chế đi kèm.** Hai mã đều xuất hiện trong tài liệu không có nghĩa được tùy chọn một trong hai.

### 4.9. Một danh sách API tĩnh chưa đủ

Static search code và binary symbols có thể bỏ sót:

- SDK gọi API động hoặc qua C/Obj-C/Swift wrapper.
- Generic libraries mang code chỉ chạy trên một OS branch.
- Native frameworks được embed ở app extension.
- SDK plugin của Flutter/React Native/Unity.
- Một SDK mới được transitive dependency đưa vào sau update.

Phối hợp **dependency/SBOM inventory, vendor disclosure, source/binary inspection, runtime tests và App Store validation**. Khi không có quyền audit binary vendor, yêu cầu vendor cung cấp manifest/signature và thông tin có căn cứ; ghi giới hạn UNKNOWN thay vì khẳng định không dùng API.

## 5. Purpose strings, runtime permission, ATT và tracking: bốn bài kiểm khác nhau

### 5.1. Usage description phải giải thích điều người dùng thực sự nhận được

Một purpose string trong `Info.plist` không nên chỉ ghi “App cần quyền để hoạt động”. Nó phải thể hiện **đúng ngữ cảnh cụ thể** và không hứa điều trái behavior. Ví dụ:

| Key (nếu app sử dụng API tương ứng) | Ví dụ giải thích hướng người dùng | Cần kiểm thêm |
|---|---|---|
| `NSCameraUsageDescription` | “Chụp ảnh chứng từ khi bạn tạo phiếu giao nhận.” | Có chỉ mở camera khi user chọn? |
| `NSMicrophoneUsageDescription` | “Ghi lời chú thích âm thanh cho phiếu khi bạn chọn.” | App thật có thu âm không? |
| `NSPhotoLibraryUsageDescription` | “Chọn ảnh chứng từ trong thư viện để đính kèm phiếu.” | Có thể dùng picker giới hạn thay vì truy cập library rộng? |
| `NSPhotoLibraryAddUsageDescription` | “Lưu ảnh chứng từ bạn chọn vào thư viện.” | App có thực sự ghi vào thư viện không? |
| `NSLocationWhenInUseUsageDescription` | “Xác nhận vị trí giao hàng khi bạn bấm hoàn tất phiếu.” | Có thực sự chỉ when-in-use? |
| `NSLocationAlwaysAndWhenInUseUsageDescription` | Mô tả đúng use case background thực, nếu đủ điều kiện | Need background modes, UX, app review |
| `NSUserTrackingUsageDescription` | Mô tả mục đích xin ATT nếu ứng dụng tracking thật | ATT state và tracking behavior |

Những câu trên là **ví dụ text nội dung**, không tự tạo quyền. Các keys áp dụng tùy **API, SDK/platform version và distribution requirements**. Nếu app chỉ dùng system photo picker để user chọn vài ảnh, không mặc định phải xin toàn bộ Photos library; cần kiểm API và purpose strings phù hợp. Không thêm microphone usage chỉ vì camera code dùng AVFoundation nếu **không thực sự ghi âm**.

### 5.2. Quyền là tài nguyên của OS, không là consent blanket

Một người dùng có thể **cho quyền vị trí trong ứng dụng** nhưng không đồng ý để gửi vị trí sang SDK quảng cáo; có thể cho camera để chụp ảnh nhưng không chấp thuận analytics gửi ảnh. **Runtime permission** là một điều kiện kỹ thuật để truy cập protected resource, **không thay purpose limitation, user consent, App Privacy declarations hoặc quyền xóa dữ liệu**.

Ngược lại, user từ chối camera không nên khiến app:

- Crash hoặc xin quyền liên tục mỗi lần mở màn hình.
- Xóa phiếu PENDING đã lưu trước đó.
- Tự đổi sang chụp bằng API khác để né prompt.
- Bật một SDK nhận diện thiết bị thay vì chụp chứng từ.

Thiết kế fallback như **nhập mã thủ công, nhập chứng từ không ảnh, chọn ảnh qua picker** nếu nghiệp vụ cho phép.

### 5.3. Ví dụ Swift xin quyền camera theo hành động

```swift
import AVFoundation

enum CameraDecision {
    case allowed
    case requestFirst
    case deniedOrRestricted
}

func cameraDecision() -> CameraDecision {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .allowed
    case .notDetermined:
        return .requestFirst
    case .denied, .restricted:
        return .deniedOrRestricted
    @unknown default:
        return .deniedOrRestricted
    }
}

func requestCameraAccessAfterUserAction(
    completion: @escaping (Bool) -> Void
) {
    switch cameraDecision() {
    case .allowed:
        completion(true)
    case .requestFirst:
        AVCaptureDevice.requestAccess(for: .video) { granted in
            // Khi cập nhật UI, dispatch trở về MainActor/main thread.
            completion(granted)
        }
    case .deniedOrRestricted:
        completion(false)
    }
}
```

Đây là logic giáo dục, **chưa mở AVCaptureSession, chưa quản lý app lifecycle, UI thread hoặc error semantics**. App thật cần chuyển callback về MainActor, xử lý Settings return, session interruption, camera không tồn tại/đang bị dùng, quyền khi app background và release resources theo view lifecycle. **Không tự prompt khi app startup** chỉ để có “permissions xanh”. Cần purpose string khớp việc user thao tác.

### 5.4. Photos Picker thay vì truy cập cả thư viện

Nếu chức năng là **người dùng tự chọn một ảnh chứng từ**, nên đánh giá system picker như `PhotosPicker`/PHPicker để giảm phạm vi truy cập thay vì xin quyền duyệt toàn bộ Photo Library. Ví dụ SwiftUI:

```swift
import SwiftUI
import PhotosUI

struct EvidencePickerView: View {
    @State private var selectedItem: PhotosPickerItem?

    var body: some View {
        PhotosPicker(
            selection: $selectedItem,
            matching: .images
        ) {
            Label("Chọn ảnh chứng từ", systemImage: "photo")
        }
        // Sau khi chọn: tải dữ liệu có kiểm kích thước/định dạng,
        // gắn ownership vào account và lưu trong sandbox an toàn.
    }
}
```

Đoạn mẫu không xử lý load/cancel/permission details và **không có upload tự động**. Các APIs picker và quyền Photos khác nhau theo OS version; nếu app vẫn cần đọc library trực tiếp, test **limited access, selected assets, denied, Settings change và user deletion**.

### 5.5. Location precise/reduced và background

Core Location cần phân biệt:

- `notDetermined`, `restricted`, `denied`.
- Quyền `authorizedWhenInUse` và `authorizedAlways` theo API.
- **Reduced accuracy** so với full accuracy.
- Background modes/location updates thực sự được phép.
- Người dùng thay quyền trong **Settings khi app còn sống**.

Nếu Kho Di Động chỉ cần vị trí lúc nhân viên bấm **Hoàn tất phiếu**, xin Always là phạm vi quá rộng trừ khi sản phẩm có use case khác hợp lệ. Khi reduced accuracy, UI cần ghi **độ chính xác thực** hoặc fallback, không bịa tọa độ precise. Nếu vẫn lưu GPS offline và upload sau đó, phải kiểm **purpose/retention/account scope** tại thời điểm upload; permission được cấp trước đó không mặc nhiên hợp pháp hóa mọi use case về sau.

### 5.6. Notifications permission và quyền upload khác nhau

User từ chối notification alerts không có nghĩa ứng dụng phải **xóa hàng đợi đồng bộ** hoặc không được thực hiện network requests khác đã được phép. Cần:

- Lưu `PENDING`/`FAILED` trong app và hiển thị trạng thái thật.
- Không gọi worker completion là server ACK.
- Xử lý APNs token theo account/logout và hạn chế logs.
- Không tự gửi silent marketing notification dưới nhãn “tác vụ nền”.
- Tách notification preferences khỏi ATT/tracking.

Tương tự, background execution là **cơ hội chạy theo OS policy**, không phải quyền thu thập raw vị trí mọi lúc.

### 5.7. ATT: prompt không làm hợp lệ fingerprinting

Với use case tracking theo định nghĩa Apple, cần đánh giá **App Tracking Transparency** trước khi thực hiện tracking hoặc truy cập IDFA theo requirements. Một flow thường gặp:

```swift
import AppTrackingTransparency

func requestTrackingAuthorizationIfAppropriate(
    completion: @escaping (ATTrackingManager.AuthorizationStatus) -> Void
) {
    ATTrackingManager.requestTrackingAuthorization { status in
        // Đảm bảo UI updates được thực hiện trên main thread.
        completion(status)
    }
}
```

Chỉ gọi nếu **app thực sự có tracking use case được review** và prompt phù hợp thời điểm trải nghiệm. Phải cấu hình `NSUserTrackingUsageDescription` và xử lý các trạng thái `authorized/denied/restricted/notDetermined`. Có thiết bị/quyền hệ thống khiến prompt không xuất hiện hoặc status bị hạn chế; **không được suy “không xuất hiện = đã đồng ý”**.

Nếu bị denied/restricted, **không dùng cách khác để tracking vòng qua quyết định của user**: không ghép device identifiers, IP, uptime/disk/keyboard data thành fingerprint. User có thể đổi quyền và privacy settings; SDK phải được cấu hình/khởi tạo để tránh gửi tracking data khi chưa được phép.

### 5.8. Tracking domains trong manifest

Khi app/SDK thực sự tracking theo Apple definition, manifest cần khai `NSPrivacyTracking=true` và `NSPrivacyTrackingDomains` là **danh sách domain** theo định dạng được Apple cho phép. Ví dụ cấu trúc **chỉ để minh họa**:

```xml
<key>NSPrivacyTracking</key>
<true/>
<key>NSPrivacyTrackingDomains</key>
<array>
  <string>tracking.example.invalid</string>
</array>
```

Đây **không phải tên domain thật** và **không tạo exception** để tracking khi ATT chưa được cấp. Một domain trong khai báo phải đúng endpoint tracking mà app/SDK liên hệ. Apple yêu cầu domain không chứa path/query/trailing slash; manifest có `NSPrivacyTracking=false` nhưng vẫn liệt kê domains có thể bị coi là **cấu hình không hợp lệ**. Tham khảo [TN3182](https://developer.apple.com/documentation/technotes/tn3182-adding-privacy-tracking-keys-to-your-privacy-manifest) và [TN3181](https://developer.apple.com/documentation/technotes/tn3181-debugging-invalid-privacy-manifest).

### 5.9. Một permission matrix thực tế

| Trạng thái | Hành vi đúng |
|---|---|
| Camera not determined | Xin sau khi user chọn chụp, với purpose đúng |
| Camera denied | Fallback; không lặp prompt |
| Photos limited | Chỉ đọc ảnh trong scope hệ điều hành, hỗ trợ chọn thêm |
| Location reduced | Không trình bày là tọa độ chính xác |
| Location denied | Cho phép thao tác thay thế nếu business policy cho phép |
| Notification denied | Vẫn hiển thị pending nội bộ |
| ATT denied | Tracking/IDFA theo yêu cầu phải tắt, không fingerprint |
| ATT restricted | Không coi là authorized |
| Background delayed | Offline outbox còn nguyên, không báo đã sync giả |
| Logout A → login B | Không dùng consent/identifier/credentials của A dưới B |

### 5.10. Data-use policy là câu hỏi rộng hơn quyền iOS

Các loại dữ liệu như email, token, receipt content, file chứng từ hoặc ảnh có thể không liên quan một permission runtime cụ thể khi user tự nhập chúng. Dù vậy vẫn có **privacy collection, sharing, retention, deletion, security và policy** phải review. Không giới hạn inventory bằng cách chỉ grep `NSCameraUsageDescription` hay `CLLocationManager`.

## 6. Third-party SDK: manifest, signature, version và transitive dependencies

### 6.1. Quy tắc “SDK vendor khai, app developer chịu trách nhiệm”

Apple có danh sách **commonly used third-party SDKs**. Với các SDK thuộc diện áp dụng, yêu cầu **privacy manifest** và **SDK signatures khi dùng như binary dependencies**; danh sách áp dụng kể cả **SDK đóng gói lại/repackage** thành sản phẩm khác. Xcode có thể giúp phát hiện/chạy validation khi thêm bản SDK đã ký bởi nhà phát triển tương ứng. Theo [Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/), yêu cầu cụ thể phụ thuộc loại dependency và submission.

Do đó:

1. Cần inventory **tất cả dependencies thực sự đóng gói**, không chỉ tên trực tiếp trong `Package.swift`.
2. Đối chiếu danh sách Apple **mỗi kỳ phát hành**, không giữ snapshot một lần.
3. Kiểm manifest của SDK có ở đúng bundle/framework/Swift Package resources.
4. Kiểm binary SDK signature/signer continuity khi thuộc diện phải ký.
5. Đánh giá **data collection và required reasons của SDK**, không tự viết app manifest thay vendor.
6. Đối chiếu manifest và chính sách vendor với **network behavior và feature flags thực**.
7. Nếu SDK không thể đáp ứng, **cập nhật, thay thế hoặc loại bỏ dependency**; không giả đã đạt chỉ vì Xcode compile.

Nguồn: [Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/).

### 6.2. Ví dụ những tên SDK có trên danh sách Apple

Danh sách Apple được kiểm cho bài có những ví dụ như **Alamofire, AppAuth, FirebaseAuth, FirebaseCrashlytics, FirebaseMessaging, Flutter, Capacitor, hermes, image_picker_ios, connectivity_plus, Kingfisher, RxSwift, RealmSwift, SDWebImage, UnityFramework**. Đây **không phải toàn bộ danh sách**, cũng không phải khẳng định mọi app dùng tên đó đều có hành vi thu thập/tracking giống nhau.

| Cách tích hợp | Câu hỏi cần kiểm |
|---|---|
| Swift Package nguồn | Package/resources có manifest đúng target? Có dùng required reasons ở code SDK? |
| Binary XCFramework | Manifest phù hợp platform slices? Chữ ký của developer cung cấp? |
| CocoaPods | Pod trực tiếp + transitive dependencies; dạng source/binary và resources |
| Dynamic framework | Embedded bundle privacy manifest đúng placement và signature |
| Static library | Resource packaging của manifest có được Xcode giữ sau link? |
| Flutter plugin | Native iOS plugin và Flutter runtime dependencies nằm trong danh sách? |
| React Native/Hermes | Hermes/native pods, source maps/SDK component versions và manifest |
| Unity plugin/IL2CPP | UnityFramework và vendor SDKs/embedded targets |
| Share Extension | SDK/linkage/manifest riêng của extension nếu có |

### 6.3. Mốc lịch sử để hiểu “theo yêu cầu hiện hành”

Apple công bố yêu cầu về **required reasons** và manifest/signature cho các SDK phổ biến trong năm 2024, với mốc **01/05/2024** cho các trường hợp được mô tả. Apple tiếp tục yêu cầu **valid privacy manifests** đối với các app submissions/SDK diện áp dụng, với mốc nêu trong tài liệu như **12/11/2024** cho tính hợp lệ của manifest và **12/02/2025** đối với một số commonly used SDKs khi submit for review. Điều kiện áp dụng theo **loại submission và SDK inclusion** cần được đọc trên tài liệu chính thức có hiệu lực; không coi một đoạn lịch sử là quy tắc bất biến cho mọi kiểu phát hành năm 2026.

Nguồn tra: [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files), [TN3181](https://developer.apple.com/documentation/technotes/tn3181-debugging-invalid-privacy-manifest), [Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/).

### 6.4. SDK đã có manifest vẫn có thể sai

Một vendor manifest ghi “không collecting data” nhưng binary thực gửi device/user IDs tới một collector, hoặc SDK dùng UserDefaults cho purpose không khớp declared reason. Các trường hợp:

| Dấu hiệu | Hành động |
|---|---|
| Manifest không có trong final framework bundle | Kiểm version/package resources; update vendor |
| Manifest có keys/values sai | `plutil -lint` + schema validation; vendor fix |
| SDK dùng required API nhưng thiếu reason | Vendor giải trình/cập nhật; không khai thay |
| Binary SDK signature khác developer không rõ | Supply-chain review; không tự bypass |
| SDK tự bật tracking network trước ATT grant | Block feature/update hoặc cấu hình SDK an toàn |
| SDK đổi host/endpoint sau update | Re-run runtime network/data inventory |
| SDK mang code không cần thiết vào extension | Hạn chế linkage/module target, data permission |
| SDK chỉ gửi crash data có PII trong message | Redact ở nguồn, review collector settings |

### 6.5. SDK signature không phải App Store signing certificate

Hai điều cần tách:

**App code signing / provisioning** bảo đảm identity/capabilities của app bundle phân phối theo Apple. **SDK signatures** hỗ trợ xác minh **nguồn cung cấp SDK binary** và integrity trong supply chain khi có yêu cầu. App Store Connect API key dùng upload/management **không phải private signing key**, và chỉ thấy file `PrivacyInfo.xcprivacy` trong framework **không chứng minh vendor signature hợp lệ**.

### 6.6. Không có “SDK sạch 100%” dựa vào manifest

Manifest giúp **khai báo và tổng hợp**. Nó không tự chạy một bộ chứng minh để xác nhận behavior. Nên kết hợp:

- Pin dependency versions/commit/hash.
- Review release notes, vendor privacy docs và Terms.
- Inspect symbols/framework resources (không phân tích vượt quyền/license).
- Xcode privacy report và warnings.
- Runtime traffic trên thiết bị test và test accounts.
- ATT denied/permission denied cases.
- Data flow/retention contract với backend và vendor.
- Re-review khi SDK đổi version, config hoặc endpoint.

Không nên thêm một ad attribution SDK vì “đã có manifest” mà không xác định nhu cầu sản phẩm và tracking implications.

### 6.7. Phân quyền trong CI và phòng chống thay SDK

PR build chạy code từ Xcode build phases, CocoaPods scripts, SPM plugins và shell tasks; nó **không nên có App Store Connect production keys, private distribution certificates hoặc dữ liệu khách hàng thật**. Release candidate cần trusted source/dependency locking, artifact provenance, protected build environment, SDK signature validation và privacy checks trước khi signer/upload job nhận quyền.

### 6.8. Kết nối với module đa nền tảng

Trong Flutter/React Native/Unity, app team vẫn chịu trách nhiệm **từng iOS native SDK, bridge/plugin, tracking behavior và required-reason API**. Việc framework share logic Android/iOS không làm requirements Apple tự được đáp ứng. Đường review:

```text
Cross-platform code
    -> Flutter/React Native/Unity plugins
    -> iOS native frameworks, XCFrameworks and Pods
    -> Required-reason APIs + SDK data collection
    -> Privacy manifests and signatures per bundled SDK
    -> Xcode archive and privacy report
    -> App Privacy details / ATT / runtime behavior
```

Không dùng Play Data Safety của Android để thay **App Privacy details của iOS**; có thể dùng chung data inventory nhưng câu hỏi phân loại và điều kiện nền tảng khác nhau.

## 7. Xcode Privacy Report, App Store Connect và Privacy Nutrition Labels

### 7.1. Privacy Report tổng hợp gì?

Apple cho phép **Xcode tạo Privacy Report** từ manifests của app và các SDK được liên kết. Một thao tác được mô tả trong tài liệu:

1. Tạo **Product > Archive** cho đúng scheme/Release configuration.
2. Mở **Organizer > Archives** và chọn đúng archive.
3. **Control-click archive > Generate Privacy Report** theo Xcode UI được hỗ trợ.
4. Lưu báo cáo, đọc các data types, tracking, API usage được khai.
5. So khớp với app-team data flow inventory và **App Store Connect privacy details**.

Tài liệu [Apple — Describing data use in privacy manifests](https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests) mô tả quy trình này. **Report là tổng hợp khai báo**, không phải máy phân tích mạng chứng minh SDK nói đúng. Một SDK có manifest “không tracking” nhưng thực tế tracking thì report cũng có thể gây hiểu nhầm; do đó cần runtime verification.

### 7.2. Privacy Report phải gắn với đúng archive

Một báo cáo cho `Warehouse-Staging.xcarchive` không chứng minh bản `Warehouse-Production.xcarchive` giống hệt; flags, SDK variants, compiler settings hoặc target membership có thể khác. Release record cần:

```text
App bundle identifier: com.example.warehouse
Build: 520 (example)
Scheme/configuration: Warehouse / Release
Source commit: trusted commit SHA
Archive hash/identity: immutable reference
Embedded SDK inventory: names + versions + artifact digests
Privacy manifests: paths + normalized content hashes
Privacy report: generated from this archive, stored with release evidence
App Store Connect App Privacy revision/owner: reviewed
Review date: date relevant to submission
```

Không đưa raw private customer data vào report metadata. Nếu exporter/resign quá trình phân phối thay đổi bundle contents, kiểm lại **final exported artifact** và approval scope.

### 7.3. App Privacy details là câu trả lời ở cấp ứng dụng

Theo App Store Connect, developer cần giải thích data practices của **ứng dụng và các đối tác third-party**; với iOS app còn có **privacy policy URL**. App Store Connect dùng các câu trả lời để hiển thị thông tin cho người dùng trên product page. Câu trả lời ở mức app cần phản ánh các nền tảng mà app cung cấp theo hướng dẫn Apple, không chỉ một archive.

Rà soát:

- Loại data app/SDK **thu thập**, mục đích sử dụng.
- Data **linked to user** hay không.
- Data có dùng **tracking** theo định nghĩa Apple không.
- Các trường hợp thông tin thu thập optional/required trong App Privacy questionnaire theo hướng dẫn hiện hành.
- Cách thu thập từ **third-party SDKs**, kể cả SDK load theo feature flag.
- Privacy policy URL mở được, mô tả data flow, retention/deletion/contacts phù hợp.
- Thông tin mới trong App Privacy khi thêm SDK/data flow.

Nguồn [Apple — Manage app privacy](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy/). **Một report của Xcode không tự bấm nút cập nhật App Privacy details trong App Store Connect.**

### 7.4. App Privacy, privacy manifest và privacy policy có thể lệch nhau

Ví dụ:

```text
App privacy manifest:
  NSPrivacyTracking = false
SDK manifest:
  collects crash/performance metrics
App Store Connect:
  "Data Not Collected"
Runtime:
  SDK sends crash session identifiers and diagnostics off-device

Conclusion:
  Review required; at least one declaration may be inaccurate.
  Do not accept App Privacy label just because plist validates.
```

Không suy chính xác loại dữ liệu “collected” cho ví dụ chỉ bằng chữ “session identifier”: phải áp định nghĩa Apple, linking/tracking/retention thực và ngoại lệ được phép nếu có. Nhưng một **mâu thuẫn chưa giải thích** là đủ để chặn “PASS” cho gate đồng bộ khai báo.

### 7.5. Data collection “trong account backend” cũng phải rà soát

Một team có thể nói “app không gửi analytics” nhưng app vẫn gửi email, receipt IDs, địa chỉ giao nhận và ảnh lên backend doanh nghiệp. Nếu thông tin đáp ứng định nghĩa Apple về data collected, App Privacy phải mô tả phù hợp. **Không thu qua SDK quảng cáo** không đồng nghĩa **không thu thập gì**.

### 7.6. Changeset review giữa hai bản phát hành

Trước khi điền App Privacy, lập **diff hành vi**:

| Thay đổi ở 5.2 | Kiểm tra bắt buộc |
|---|---|
| Thêm crash SDK | Crash/performance data, SDK manifest, linkage/collector config |
| Bật location confirmation | Purpose string, runtime grant, precise/reduced, collection/retention |
| Chuyển Photos Picker sang Photos API trực tiếp | Scope và `NSPhotoLibraryUsageDescription` nếu API đòi |
| Thêm analytics SDK | Tracking behavior, device IDs, vendor network, label updates |
| Thêm dynamic framework | SDK signature, manifest placement/required reasons |
| Thêm Share Extension | Resource ownership, App Group files, privacy data flow |
| Dùng UserDefaults App Group | Required reason `1C8F.1` trong code owner |
| Đọc disk space để quản lý offline cache | Approved reason giới hạn và data off-device |
| Đổi endpoint backend | Processor, country/retention/PII flow, privacy policy |
| Loại SDK tracking | Kiểm binary và network thật đã không còn tracking |

**Không chỉ thêm lời mô tả để hợp thức hóa hành vi không được phép**. Nếu SDK có tracking trái user consent, phải **sửa hoặc bỏ tracking code**.

### 7.7. Privacy policy và quyền xóa dữ liệu

Privacy policy nên mô tả **dữ liệu gì được dùng, bởi ai, trong bao lâu, căn cứ/mục đích, quy trình delete/opt-out, liên hệ hỗ trợ** ở mức phù hợp sản phẩm và luật áp dụng. Bài này không thay tư vấn pháp lý theo khu vực. Ở tầng kỹ thuật, cần test rằng:

- Delete/opt-out không bị restore job hồi sinh dữ liệu trái quyền user.
- Crash/analytics custom attributes xóa/đổi theo account scope.
- Offline outbox không upload dữ liệu sau khi user đã thu hồi mục đích xử lý phù hợp.
- SDK nhận các thay đổi consent/config và không còn gửi dữ liệu trái phép.
- Xóa user account không đồng nghĩa xóa logs bắt buộc theo pháp luật ngay nếu retention hợp pháp khác áp dụng; cần policy rõ, không tự suy.

## 8. Kiểm tra trên binary, archive, thiết bị và mạng

### 8.1. Four-stage verification pipeline

```mermaid
flowchart LR
    A["Source + dependency inventory"] --> B["Build signed Release archive"]
    B --> C["Validate every PrivacyInfo and SDK signature"]
    C --> D["Generate Xcode Privacy Report"]
    D --> E["Compare App Privacy details and policy"]
    E --> F["Device tests: permissions + ATT + network data"]
    F --> G{"Hard gates PASS?"}
    G -->|"FAIL/UNKNOWN"| H["Hold release; fix & rebuild"]
    G -->|"PASS"| I["Approve exact IPA/channel"]
```

Không cần chạy tất cả jobs tuần tự nếu evidence được liên kết cùng candidate. Nhưng **không cho privileged signing/upload process lấy raw output của một PR chưa kiểm trust boundary**.

### 8.2. Công cụ kiểm plist trên macOS

Ví dụ lệnh **chỉ đọc/validate**, không dùng để sửa file:

```bash
# Đứng tại root project trên macOS có Xcode Command Line Tools.
plutil -lint "Warehouse/PrivacyInfo.xcprivacy"
plutil -p "Warehouse/PrivacyInfo.xcprivacy"

# Sau khi archive, liệt kê manifests thực đã đóng gói.
find "build/Warehouse.xcarchive/Products/Applications/Warehouse.app" \
  -name "PrivacyInfo.xcprivacy" -type f -print
```

Đường dẫn giả định, tên archive/Products path phải lấy từ **build output thực**. `plutil -lint` chỉ xác minh plist syntax; vẫn phải kiểm allowed keys/values và **có manifest đúng bundle/SDK**. `find` không phân loại owner code nào dùng API hay liệu manifest có được Xcode/Apple chấp nhận; tạo inventory path rồi kiểm bundle/Frameworks/PlugIns/Resources.

### 8.3. Kiểm valid key/value và TrackingDomain

Với mỗi manifest:

1. Đọc bằng property list parser/Xcode, không chỉ grep text.
2. Kiểm top-level là dictionary với keys theo Apple docs.
3. Mỗi `NSPrivacyAccessedAPITypes` entry cần đúng category và nonempty approved reasons phù hợp.
4. Mỗi `NSPrivacyCollectedDataTypes` entry cần đúng data type, linked/tracking booleans và purpose values.
5. Nếu `NSPrivacyTracking=true`, tracking domains được khai đúng format và có thực.
6. Nếu `NSPrivacyTracking=false`, không giữ tracking domains như cấu hình trái quy tắc.
7. App/SDK manifest phải nằm đúng **bundle owner**, không xóa file invalid để né kiểm.
8. Kiểm cả extensions, binary XCFramework slices, target variants có liên quan.

Apple TN3181 ghi rõ một manifest có **plist syntax hợp lệ** vẫn có thể bị từ chối vì **key/value semantics** không đúng.

### 8.4. Kiểm nguồn gốc và signature của SDK binary

Trong bản archive, xác định frameworks và resource bundles thực:

```text
Warehouse.app
  Frameworks/
    ImageKit.framework
    AnalyticsSDK.framework
  PlugIns/
    WarehouseShareExtension.appex
  PrivacyInfo.xcprivacy

For each binary SDK:
  expected vendor and version
  signature identity/provenance
  privacy manifest placement and content
  required-reason calls and reasons
  collected data types/tracking domains
  runtime endpoints and consent controls
```

Khi cần, dùng các tools hệ thống như `codesign` để kiểm signature của đúng signed framework, nhưng **một codesign success không tự chứng minh SDK phải có manifest đã khai đúng**, và không chứng minh source/vendor supply chain theo contract. Với SDK liệt kê của Apple, dùng **Xcode validation chính thức và nguồn vendor đáng tin**.

### 8.5. Kiểm runtime không phải “gắn proxy rồi nhìn có request”

Một bài kiểm network privacy cần:

- Synthetic test account, không gửi PII thật ra một proxy ngoài quyền.
- Traffic capture được cấp phép, thiết bị/simulator test.
- Phân biệt first-party backend, crash collector, push/APNs, tracking domain.
- Đọc **data fields** gửi đi, không chỉ host/IP.
- Kiểm response/trigger ở **app start, login, logout, upload chứng từ, permission change, background/resume, crash/retry**.
- Kiểm behavior khi ATT `denied/restricted` và khi analytics opt-out.
- Bảo vệ TLS/credentials; không chủ động phá certificate pinning trên production app để giám sát.
- Ghi record nguồn/điểm nhận/purpose/retention, không lưu bản dump token/ảnh.

Không tuyên bố “không thấy request = không thu thập” nếu chưa chạy mọi code path, feature flags, OS/device version hoặc SDK lazy initialization. Báo **coverage và giới hạn**.

### 8.6. Kiểm camera/Photos/location trên thiết bị thật

| Fixture | Steps | Expected |
|---|---|---|
| Fresh user | Mở app không dùng camera | Không tự prompt camera |
| Camera denied | User chọn chụp, từ chối | Không crash; fallback |
| Photos limited | Chọn một ảnh trong scope | Không đọc ảnh ngoài selection |
| Location reduced | Bấm xác nhận giao | Không báo vị trí precise giả |
| Location revoked in Settings | Resume app | Recheck OS status |
| Background delayed | Offline 1 giờ | Outbox tồn tại, không upload GPS mới trái policy |
| ATT denied | Chạy app có SDK analytics | Không tracking và không fingerprint |
| Account switch | Logout A, login B | Không gửi A's user ID, GPS, phiếu dưới B |
| SDK network outage | Không kết nối collector | Không loss local drafts hoặc crash |
| Version upgrade | Install old→new, giữ data | Consent/opt-out/retention vẫn chính xác |

### 8.7. iOS physical device vs Simulator

Simulator giúp phát hiện UI/state/code flow nhưng **không thay hoàn toàn** hardware camera, location accuracy, background scheduler, Keychain/device encryption, ATT settings hoặc Store release behavior. Cần test trên physical device theo các OS/device/permission cohorts được hỗ trợ. Không giả một bản TestFlight tự có mọi behavior của App Store production.

### 8.8. Privacy tests không nên upload dữ liệu rủi ro

Khi thử crash SDK, location, camera, background requests, dùng **fake coordinates/ảnh/receipt IDs/synthetic customer**. Không đưa raw data vào screenshots/CI logs hoặc gửi tới vendor support chỉ để chứng minh tracking. Một hệ thống có thể cần redaction/sampling và phân quyền để review chính privacy behavior mà không gây privacy incident.

## 9. Xây release gates và bằng chứng có thể kiểm toán

### 9.1. Ba trạng thái của hard gate

| Verdict | Ý nghĩa | Production action |
|---|---|---|
| **PASS** | Evidence tồn tại, đáng tin, đúng candidate và policy | Có thể tiếp tục khi các gates khác PASS |
| **FAIL** | Đã chứng minh vi phạm requirement | Chặn và sửa |
| **UNKNOWN** | Chưa có đủ evidence, tool lỗi, SDK chưa xác minh | Chặn cho tới khi làm rõ |
| **N/A có lý do** | Requirement thực sự không áp dụng (ví dụ app không dùng tracking hay một API category) | Được chấp nhận nếu scope được xác minh |

Không đồng nghĩa `N/A` với `UNKNOWN`. Một app “không tracking” chỉ được N/A cho ATT-specific tracking flow khi behavior/SDK inventory thực cho thấy **không tracking**. Nếu một SDK chưa được audit, đó là UNKNOWN chứ không phải N/A.

### 9.2. Gợi ý nhóm hard gates

| Gate | Điều kiện PASS | Một lỗi có thể chặn |
|---|---|---|
| **Manifest correctness** | Plist hợp lệ, keys/values đúng, bundle placement đúng | ITMS invalid manifest |
| **Required-reason semantics** | Mọi API category đã inventory có approved reason đúng owner và behavior | SDK dùng reason không phù hợp |
| **Third-party SDK compliance** | SDK trong danh sách có manifest và signature nếu áp dụng | Binary SDK unsigned khi yêu cầu |
| **Purpose strings** | Mô tả rõ và đúng tài nguyên đang dùng | Camera prompt thiếu string hoặc misleading |
| **Tracking/ATT** | Không tracking trái quyền, domains/labels đúng | Gửi ad identifier khi denied |
| **Data collection transparency** | Manifest, report, App Privacy, policy và runtime nhất quán | Label “not collected” dù gửi user data |
| **Account/privacy isolation** | Không leak A→B, consent preserved | SDK giữ user ID A dưới B |
| **Security/provenance** | Sources, SDK versions, archive và approval có evidence | Review artifact khác IPA publish |
| **Runtime functionality** | Permission-denied, limited, offline flows vẫn an toàn | User từ chối location thì app crash |
| **Release authorization** | Đúng reviewer/target/channel được duyệt | Staging metadata tự publish Production |

### 9.3. Swift policy evaluator thuần

Đây là logic minh họa nhận **verdicts từ các verifiers đáng tin**; bản thân nó không mở Xcode, chạy App Store Connect hay kiểm SDK signature:

```swift
enum PrivacyVerdict: String {
    case pass
    case fail
    case unknown
    case notApplicable
}

struct PrivacyGate {
    let name: String
    let required: Bool
    let verdict: PrivacyVerdict
    let canBeNotApplicable: Bool
}

struct PrivacyReleaseDecision {
    let eligible: Bool
    let blockers: [String]
}

func decidePrivacyRelease(gates: [PrivacyGate]) -> PrivacyReleaseDecision {
    let blockers = gates.compactMap { gate -> String? in
        guard gate.required else { return nil }
        switch gate.verdict {
        case .pass:
            return nil
        case .notApplicable:
            return gate.canBeNotApplicable ? nil : gate.name + ":unjustified_na"
        case .unknown:
            return gate.name + ":unknown"
        case .fail:
            return gate.name + ":fail"
        }
    }
    return PrivacyReleaseDecision(
        eligible: blockers.isEmpty,
        blockers: blockers
    )
}
```

**Giới hạn của ví dụ:** `canBeNotApplicable` không được lấy từ text user gửi tùy ý; CI/owner phải xác minh target/SDK/feature thật. Gate `required=false` cần có policy/approval rõ ràng; không cho PR tự chỉnh để vô hiệu mọi check. Kiểm privacy labels/tracking/SDK signatures vẫn phải làm trong build/review pipeline.

### 9.4. Unit test cho decision policy

```swift
import XCTest

final class PrivacyReleaseGateTests: XCTestCase {
    func testUnknownRequiredGateBlocksRelease() {
        let gates = [
            PrivacyGate(
                name: "required_reasons",
                required: true,
                verdict: .pass,
                canBeNotApplicable: false
            ),
            PrivacyGate(
                name: "sdk_signature",
                required: true,
                verdict: .unknown,
                canBeNotApplicable: false
            )
        ]
        let result = decidePrivacyRelease(gates: gates)
        XCTAssertFalse(result.eligible)
        XCTAssertTrue(result.blockers.contains("sdk_signature:unknown"))
    }

    func testVerifiedNotApplicableTrackingIsAccepted() {
        let gates = [
            PrivacyGate(
                name: "tracking_consent",
                required: true,
                verdict: .notApplicable,
                canBeNotApplicable: true
            )
        ]
        XCTAssertTrue(decidePrivacyRelease(gates: gates).eligible)
    }

    func testInvalidManifestBlocksEvenIfOtherGatesPass() {
        let gates = [
            PrivacyGate(
                name: "manifest",
                required: true,
                verdict: .fail,
                canBeNotApplicable: false
            ),
            PrivacyGate(
                name: "app_privacy",
                required: true,
                verdict: .pass,
                canBeNotApplicable: false
            )
        ]
        XCTAssertFalse(decidePrivacyRelease(gates: gates).eligible)
    }
}
```

Mã Swift là ví dụ **độc lập về policy**; khi dùng trong XCTest thật, tổ chức module/target/test imports phải phù hợp. Nó không chứng minh App Store chấp nhận manifest. Không biến một kết quả test “policy evaluator PASS” thành bằng chứng App Review PASS.

### 9.5. CI workflow skeleton cố ý không publish

Đây chỉ là **định hướng tasks**, không phải file workflow copy-chạy ngay:

```yaml
name: iOS release privacy gate (illustrative skeleton)

on:
  workflow_dispatch:
    inputs:
      candidate_id:
        required: true
        type: string

permissions:
  contents: read

jobs:
  review-privacy:
    runs-on: macos-latest
    steps:
      - name: Refuse until verified candidate/privacy pipeline exists
        run: |
          echo "Resolve immutable candidate, archive and SDK manifest inventory"
          echo "Validate privacy plists, approved reasons, signatures"
          echo "Compare Xcode privacy report, App Privacy and runtime evidence"
          exit 1

  publish:
    needs: review-privacy
    environment: production
    runs-on: macos-latest
    steps:
      - name: Refuse unverified App Store upload
        run: |
          echo "Validate approved final IPA, channel, identity and policy"
          exit 1
```

**`exit 1` là cố ý** vì chưa có verifiers/permissions thực; nó giúp tránh việc copy snippet rồi vô tình upload Production. Trong pipeline thật, build/symbol/privacy report tasks dùng Xcode/CI version được pin, source/SDK signatures được xác minh, reviewer protection được cấu hình tại **CI host**, và App Store Connect credentials chỉ được cấp tới trusted publisher. Không cho PR job có quyền ký/phát hành chỉ vì nó cần chạy `plutil`.

### 9.6. Release evidence manifest

```json
{
  "candidate": "IOS-RC-052",
  "bundleIdentifier": "com.example.warehouse",
  "build": "520",
  "sourceCommit": "SOURCE_SHA_EXAMPLE",
  "ipaSha256": "FINAL_IPA_HASH_EXAMPLE",
  "privacyManifestDigests": ["APP_MANIFEST_HASH", "SDK_MANIFEST_HASH"],
  "sdkInventoryDigest": "SDK_INVENTORY_HASH_EXAMPLE",
  "privacyReportDigest": "REPORT_HASH_EXAMPLE",
  "requiredReasonsReviewed": true,
  "sdkSignaturesReviewed": true,
  "runtimeDataFlowReviewed": true,
  "appPrivacyDetailsReviewed": false,
  "approvalScope": "internal-testing",
  "releasePolicyVersion": "privacy-policy-v3"
}
```

Tất cả identifiers/hashes là **placeholders**, không phải signed attestation. `appPrivacyDetailsReviewed=false` nghĩa là candidate này **chưa đủ điều kiện Production** theo hard gate giả định; dù các booleans khác true. Một JSON do CI tự ghi chưa được ký/kiểm trust **không phải bằng chứng người thật đã review**.

### 9.7. Staged rollout và trách nhiệm sau phát hành

Privacy incident có thể xuất hiện dù app đã qua review nếu SDK config/endpoint thay đổi từ xa. Sau rollout:

- Phân đoạn logs/metrics theo app build, SDK version, OS, feature flags.
- Monitor network destinations, consent-denied violations và crash payload redaction.
- Khi **confirmed unauthorized data collection/tracking hoặc cross-account leakage**, dừng mở rộng rollout theo quyền phù hợp, tắt SDK/feature nếu có thể và khởi động incident procedure.
- Không kỳ vọng pause rollout **gỡ app đã cài** hoặc xóa dữ liệu đã truyền đi.
- Hotfix cần review **SDK/manifest/App Privacy details một lần nữa**, không chỉ sửa một dòng code.
- Thay đổi privacy policy và disclosure khi practice thực đã đổi; thực hiện nghĩa vụ thông báo/xóa theo yêu cầu áp dụng.

## 10. Ma trận 100 mục tiêu kiểm thử quyền riêng tư iOS Release

Các mã `IOSPRIV-001` đến `IOSPRIV-100` là **mục tiêu test/review/audit**. Không có nghĩa mỗi mục phải là UI automated test; có mục là plist validation, archive analysis, App Store Connect review, SDK signature audit, controlled network test hoặc incident drill. Mỗi case cần gắn **app bundle ID, build/scheme, SDK version, iOS version, target, source/binary evidence, privacy policy revision, verdict và owner**. Không tự đánh dấu PASS khi chỉ có một file config từ source.

### 10.1. Data inventory, collection và ownership

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-001 | App gửi phiếu có account ID tới backend | Data flow được ghi đúng linked/purpose |
| IOSPRIV-002 | Chỉ giữ ảnh local, không có upload | Đối chiếu Apple “collected” definition trước khi kết luận |
| IOSPRIV-003 | Crash SDK gửi diagnostic report | App Privacy và SDK manifest phù hợp thực tế |
| IOSPRIV-004 | Analytics gửi account/device identifiers | Inventory field, receiver, linking và mục đích rõ |
| IOSPRIV-005 | API endpoint đổi sau SDK update | Data-flow diff/re-review |
| IOSPRIV-006 | User opt-out analytics | Data collection trái opt-out phải dừng |
| IOSPRIV-007 | Xóa tài khoản nhưng outbox còn trong user A | Owner/retention/recovery policy đúng |
| IOSPRIV-008 | B đăng nhập trên thiết bị A | Không cross-account data/identifier leak |
| IOSPRIV-009 | Offline upload xảy ra sau revoke consent | Revalidate processing authority tại lúc gửi |
| IOSPRIV-010 | SDK báo không thu data nhưng network có user ID | Gate FAIL/UNKNOWN, điều tra vendor |

### 10.2. PrivacyInfo.xcprivacy syntax, schema và packaging

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-011 | `PrivacyInfo.xcprivacy` đúng plist format | `plutil -lint` PASS |
| IOSPRIV-012 | File parse được nhưng có unknown key | Schema validation FAIL |
| IOSPRIV-013 | `NSPrivacyTracking` dùng string `"false"` | FAIL: phải Boolean |
| IOSPRIV-014 | Tracking false nhưng domains còn liệt kê | Validate/remove invalid config |
| IOSPRIV-015 | Tracking true nhưng domains rỗng/sai định dạng | FAIL/repair |
| IOSPRIV-016 | Required reasons dùng mã không thuộc category | Semantic/schema FAIL |
| IOSPRIV-017 | Source có manifest nhưng archive thiếu | Packaging gate FAIL |
| IOSPRIV-018 | Share Extension dùng required API nhưng thiếu manifest phù hợp | Target ownership review/block |
| IOSPRIV-019 | Swift Package resource manifest chưa khai `.process` | Package resource fix |
| IOSPRIV-020 | Đổi manifest trực tiếp trên archive sau approval | Rebuild/re-sign/re-approve candidate |

### 10.3. Required-reason API semantics

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-021 | App dùng `UserDefaults.standard` riêng app | Reason `CA92.1` nếu điều kiện đúng |
| IOSPRIV-022 | App Group user defaults | Reason `1C8F.1` nếu điều kiện đúng |
| IOSPRIV-023 | App lưu token vào UserDefaults | Security design FAIL, dùng Keychain |
| IOSPRIV-024 | App đọc file timestamp trong own container | Review `C617.1` đúng phạm vi |
| IOSPRIV-025 | App đọc metadata tệp user-granted | Review reason tương ứng user-granted access |
| IOSPRIV-026 | Kiểm đủ disk để ghi ảnh, behavior đổi | `E174.1` nếu Apple conditions đúng |
| IOSPRIV-027 | Gửi free disk space ra ad SDK | Reason chức năng không hợp lệ hóa tracking |
| IOSPRIV-028 | Dùng system uptime đo elapsed events | Review `35F9.1` và off-device limits |
| IOSPRIV-029 | SDK dùng required API nhưng host khai thay | SDK manifest ownership FAIL |
| IOSPRIV-030 | Code dùng API không có approved reason phù hợp | Redesign/remove/Apple request, không bịa |

### 10.4. Purpose strings và iOS runtime permission

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-031 | App mở camera không có purpose string | Gate FAIL/OS behavior handling |
| IOSPRIV-032 | Purpose string “để cải thiện trải nghiệm” quá mơ hồ | Viết đúng lý do chức năng |
| IOSPRIV-033 | Camera denied | UX fallback, no repeated coercion |
| IOSPRIV-034 | Photo library limited | Chỉ xử lý ảnh được chọn |
| IOSPRIV-035 | User chọn một ảnh qua PhotosPicker | Không tự đòi full library access |
| IOSPRIV-036 | Location reduced accuracy | Không báo tọa độ precise giả |
| IOSPRIV-037 | Location permission revoked trong Settings | Recheck on resume |
| IOSPRIV-038 | App chỉ cần when-in-use nhưng xin Always | Scope review, minimize |
| IOSPRIV-039 | Notification alerts denied | Outbox vẫn an toàn, trạng thái in-app |
| IOSPRIV-040 | Permission được cấp rồi user xóa dữ liệu | Consent/retention/deletion được tôn trọng |

### 10.5. ATT, tracking domains và fingerprinting

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-041 | ATT denied nhưng SDK gửi advertising ID | Hard privacy block |
| IOSPRIV-042 | ATT denied nhưng SDK ghép uptime/disk/device ID | Fingerprinting violation/block |
| IOSPRIV-043 | ATT restricted | Không coi authorized |
| IOSPRIV-044 | User thay ATT trong Settings | SDK re-evaluate tracking status |
| IOSPRIV-045 | App không tracking, có evidence | ATT-specific gate N/A hợp lệ |
| IOSPRIV-046 | Manifest tracking true nhưng domains thiếu | Validation FAIL |
| IOSPRIV-047 | Domain có scheme/path/query thay vì hostname | Format FAIL |
| IOSPRIV-048 | SDK mới tự gửi data tới tracking domain khi launch | SDK config/consent FAIL |
| IOSPRIV-049 | Một event linked to user nhưng không quảng cáo | Không tự coi tracking; phân loại đúng |
| IOSPRIV-050 | User consent ATT granted | Vẫn không được device fingerprinting |

### 10.6. Third-party SDK inventory và signatures

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-051 | Listed SDK không có manifest hợp lệ | Review/submission gate FAIL |
| IOSPRIV-052 | Listed SDK dùng binary nhưng signature thiếu/sai | Supply-chain gate FAIL |
| IOSPRIV-053 | SDK repackages listed dependency | Không bỏ qua Apple list |
| IOSPRIV-054 | SDK resource manifest bị loại khỏi Swift Package | Fix bundle resources |
| IOSPRIV-055 | Vendor manifest dùng sai API reasons | Vendor update/replace |
| IOSPRIV-056 | Xcode phát hiện SDK signer thay bất thường | Investigate provenance |
| IOSPRIV-057 | SDK static library có code API nhưng không manifest resource | Package integration fix |
| IOSPRIV-058 | Flutter/React Native plugin thêm iOS native SDK | Full transitive inventory |
| IOSPRIV-059 | SDK vendor doc nói no tracking, runtime khác | Runtime wins, reconcile declarations |
| IOSPRIV-060 | SDK analytics bị remove khỏi source nhưng vẫn trong archive | Packaged artifact inventory FAIL |

### 10.7. Xcode Privacy Report và App Store Connect

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-061 | Privacy report tạo từ Debug thay Release | Correct candidate report required |
| IOSPRIV-062 | Xcode archive chứa SDK manifest ngoài dự kiến | Investigate dependency |
| IOSPRIV-063 | App Store Connect label “Data Not Collected” nhưng backend thu email | Re-review label |
| IOSPRIV-064 | Privacy policy URL không mở được | Fix before submission |
| IOSPRIV-065 | App Privacy thiếu SDK crash data | Add accurate data description |
| IOSPRIV-066 | Manifest tracking false nhưng production SDK tracking | Block, fix code/declaration |
| IOSPRIV-067 | App Privacy revised nhưng report của old build | Link correct version |
| IOSPRIV-068 | Archive rebuild thay SDK version sau privacy approval | Re-run review |
| IOSPRIV-069 | Invalid privacy manifest email từ App Store Connect | Identify path/keys and fix |
| IOSPRIV-070 | App approved trên TestFlight nhưng production disclosures đổi | New review; no assumption |

### 10.8. Runtime, network, lifecycle và data retention

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-071 | SDK tự init network trước user consent | Consent/feature config review |
| IOSPRIV-072 | Background upload dùng token account B cho A | Auth/privacy hard FAIL |
| IOSPRIV-073 | App denied location nhưng backend nhận raw GPS mới | Privacy/permission violation |
| IOSPRIV-074 | Crash payload chứa email/token/receipt body | Redaction hard gate |
| IOSPRIV-075 | Photo attachment nằm ở cache và bị xóa | Business/data retention failure |
| IOSPRIV-076 | User xóa ảnh, restore job tải lại trái policy | Deletion compliance FAIL |
| IOSPRIV-077 | Network capture chỉ có một flow được test | Coverage gaps reported |
| IOSPRIV-078 | ATT changed while app background | Recheck before tracking side effect |
| IOSPRIV-079 | Offline background job bị hoãn | Không sai báo SYNCED hoặc ép quyền |
| IOSPRIV-080 | Device ID đổi sau reinstall | Không giả consent/identity persist |

### 10.9. CI, security và release governance

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-081 | Untrusted PR job có distribution certificate | Security hard FAIL |
| IOSPRIV-082 | `plutil -lint` PASS nhưng approved reason sai | Semantic gate FAIL |
| IOSPRIV-083 | SDK dependency digest khác bản đã review | Candidate mismatch |
| IOSPRIV-084 | Privacy report tồn tại nhưng không rõ archive | Provenance UNKNOWN |
| IOSPRIV-085 | Candidate source commit khác reviewed commit | Deny release |
| IOSPRIV-086 | App Store Connect API key quá rộng | Least privilege/review |
| IOSPRIV-087 | CI parser lỗi rồi mặc định privacy PASS | Fail-closed gate |
| IOSPRIV-088 | Đánh dấu N/A cho SDK chưa được xác minh | Reject unjustified N/A |
| IOSPRIV-089 | Production approval chỉ ghi branch name | Bind final artifact/channel |
| IOSPRIV-090 | Release workflow ghi logs chứa raw PII | Security/privacy incident |

### 10.10. Rollout, incident và hotfix

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| IOSPRIV-091 | Canary phát hiện confirmed tracking without ATT | Pause, contain, review |
| IOSPRIV-092 | SDK collector mới gửi unapproved GPS | Privacy hard block |
| IOSPRIV-093 | SDK provider signature/key compromised | Supply-chain response |
| IOSPRIV-094 | Manifest hotfix khác final IPA | Reverify and approve final artifact |
| IOSPRIV-095 | Pause rollout khi đã có users cài bản lỗi | Mitigate/hotfix, không tự downgrade |
| IOSPRIV-096 | Hotfix bỏ SDK nhưng App Privacy chưa update | Review data practice revisions |
| IOSPRIV-097 | Feature flag bật data flow mới server-side | Privacy gating/consent review |
| IOSPRIV-098 | Incident evidence bị chia sẻ không giới hạn | Access control/redaction |
| IOSPRIV-099 | SDK list Apple cập nhật trước submission | Recheck versioned requirements |
| IOSPRIV-100 | Đóng release privacy review | Manifest, SDK, runtime, App Privacy, signatures và approvals có evidence |

### 10.11. Phân phối kiểm tra theo giai đoạn

- **Pull request:** kiểm source/config, plist syntax, test permission states, code ownership và dependency diff; không dùng production keys.
- **Protected main/nightly:** Xcode archive kiểm manifests/resource packaging, SDK inventory/signatures, approved reason semantic review, runtime network tests với synthetic accounts.
- **Pre-release:** Generate Privacy Report đúng archive, App Privacy/policy review, negative ATT/limited/revoked tests, privacy/security sign-off.
- **TestFlight/internal:** test đúng iOS device/OS/feature config, actual requests và user fallback; không gửi dữ liệu thật trái policy.
- **Production staged rollout:** theo dõi SDK endpoints, privacy incidents, authorization/cross-account flows, readiness to pause/hotfix.

**100 IDs không đồng nghĩa 100% privacy compliance.** Những ca chưa thực hiện vẫn phải ghi UNKNOWN/Not tested; một hard FAIL như unapproved tracking, missing required reason hoặc cross-account leak có thể chặn phát hành dù số lượng PASS lớn.

## 11. Bài thực hành: sáu nhánh độc lập

### 11.1. Quy ước và cách chấm

Các nhánh **A, B, C, D, E, F hoàn toàn độc lập**: không cộng số API/SDK/flow, events hoặc thiết bị giữa các nhánh. Mọi dữ liệu là **giả định giáo dục**, không phải log người dùng thật hay threshold mặc định của Apple. Khi tính phải ghi **tử số, mẫu số, đơn vị**, phân biệt `PASS`, `FAIL`, `UNKNOWN`, `N/A có chứng cứ`.

```text
Verified PASS rate = verified PASS / in-scope required items × 100
Known-case pass rate = PASS / (PASS + FAIL) × 100
Overall satisfied including N/A = (PASS + justified N/A) / all items × 100
Coverage = tested distinct items / total defined items × 100
Parallel wall clock = common stages + max(lane times) + downstream stages
Rate change (percentage points) = candidate% - baseline%
Relative multiplier = candidate rate / baseline rate
```

**Hard gate:** một hành vi confirmed tracking trái phép, missing required reason hoặc cross-account leak **không được chấp nhận** chỉ vì tổng pass rate cao.

### 11.2. Nhánh A — Inventory 20 luồng dữ liệu

Đội Kho Di Động rà soát **20 luồng dữ liệu độc lập** thuộc app 5.2. Kết quả:

- **12 luồng** đã xác minh manifest/App Privacy/actual network/purpose cùng chính sách: PASS.
- **3 luồng** đã xác minh sai mục đích hoặc khai báo không khớp: FAIL (một trong ba gửi vị trí tới collector không được duyệt).
- **3 luồng** chưa lấy được vendor evidence hoặc network/consent tests: UNKNOWN.
- **2 luồng** không có collection/tracking/required-reason API theo scope được chứng minh: N/A hợp lệ cho gate cụ thể.

Chính sách: **mọi luồng in-scope phải PASS**, còn N/A được bỏ qua nếu có bằng chứng; một confirmed unauthorized location upload là **hard blocker**.

Câu hỏi:

1. Có bao nhiêu luồng thực sự nằm trong scope phải xác minh thay vì N/A?
2. PASS rate trên in-scope flows là bao nhiêu %?
3. Trong những luồng đã có verdict PASS/FAIL, pass rate là bao nhiêu %?
4. Tỷ lệ **PASS + justified N/A** trên toàn bộ 20 flows?
5. Release privacy gate PASS hay FAIL/UNKNOWN? Nêu cả hai nguyên nhân độc lập.
6. Có được đổi ba UNKNOWN thành N/A chỉ vì SDK vendor không trả lời?
7. Nêu evidence cần để sửa một luồng FAIL liên quan vị trí.

### 11.3. Nhánh B — Đánh giá tám trường hợp required-reason API

Giả định mọi use case đều được mô tả đủ và chỉ phát sinh khác biệt được ghi; bản Apple approved reasons phù hợp thời điểm của đề:

| Case | Hành vi thực và khai báo | Bằng chứng |
|---|---|---|
| B1 | App dùng UserDefaults riêng app, `CA92.1` | Đầy đủ, đúng scope |
| B2 | App dùng App Group UserDefaults, chỉ khai `CA92.1` | Scope sai, cần đánh giá `1C8F.1` |
| B3 | App kiểm disk space trước khi lưu ảnh, có UI fallback, `E174.1` | Đầy đủ; không gửi off-device ngoài phạm vi lý do |
| B4 | SDK đo system uptime rồi gửi raw uptime để nhận diện thiết bị, khai `35F9.1` | Hành vi không được reason đó cho phép |
| B5 | Third-party SDK dùng timestamp của file trong own SDK/app container, khai `C617.1` trong chính SDK manifest | Đủ evidence, phù hợp |
| B6 | Third-party SDK dùng `stat` nhưng không có manifest trong SDK package | Thiếu declaration bắt buộc |
| B7 | Binary SDK vendor không cung cấp thông tin cần kiểm có dùng required APIs hay không | Không đủ evidence |
| B8 | App dùng metadata của tệp user chọn qua document picker, khai reason `3B52.1` đúng scope | Đủ evidence, phù hợp |

Chính sách: **PASS chỉ khi API có reason phù hợp và được khai ở owner đúng; thiếu bằng chứng = UNKNOWN**.

Câu hỏi:

1. Phân loại B1–B8 thành PASS/FAIL/UNKNOWN.
2. Đếm từng loại và tính PASS rate trên toàn bộ tám cases.
3. Tính known-case pass rate khi không tính UNKNOWN.
4. Vì sao B2 không thể giữ CA92.1 chỉ vì dùng cùng framework UserDefaults?
5. Vì sao B4 không được sửa bằng cách thay reason khác trông gần đúng?
6. Vì sao app manifest không thể khai thay SDK ở B6?
7. B7 nên có hành động gì và release gate xử lý thế nào?
8. Nếu người dùng đã đồng ý ATT, có làm B4 thành PASS không?

### 11.4. Nhánh C — Inventory 15 SDK packages

Trong một archive iOS, có **15 SDK packages** độc lập, cùng distribution scope:

| Nhóm | Số packages | Tình trạng |
|---|---:|---|
| Listed binary SDKs | 6 | Valid manifest + required signature, provenance verified |
| Listed binary SDKs | 2 | Valid manifest nhưng **không có required signature** |
| Listed source SDKs | 1 | Valid manifest, đúng required reasons |
| Listed source SDKs | 2 | **Thiếu manifest**, dù Apple list yêu cầu |
| Unlisted SDKs dùng required APIs | 3 | Có manifest đúng owner và approved reasons |
| Unlisted SDK không required API, tracking hay collection theo audit | 1 | N/A có evidence cho các requirements này |

Giả định không có vấn đề khác, các listed binary SDKs đều thuộc trường hợp Apple yêu cầu signature và các unlisted packages không có yêu cầu chữ ký bắt buộc riêng ngoài dữ kiện.

Câu hỏi:

1. Có bao nhiêu packages thuộc **Apple listed SDK group**?
2. Trong listed group, bao nhiêu compliant và tỷ lệ %?
3. Trong listed binary group, signed compliance rate?
4. Trong toàn bộ 15 packages, bao nhiêu đạt hoặc N/A có chứng cứ?
5. Tổng số packages BLOCKED và nguyên nhân?
6. Có thể cho app manifest khai thêm để thay missing SDK manifest ở hai listed source packages không?
7. Nếu một listed SDK được vendor repackaged vào SDK tên khác, có tự trở thành unlisted không?
8. Vì sao “binary SDK có signed framework” không chứng minh nó không tracking?

### 11.5. Nhánh D — App Privacy details và thực tế network

Đội review đúng **25 loại data-flow fields** có thể xuất hiện qua app/backend/SDK, trong một cửa sổ test synthetic. Kết quả phân loại:

- **17 fields**: manifested/label/purpose/runtime đồng nhất và đã xác minh.
- **4 fields**: mâu thuẫn giữa label hoặc manifest và network thực; trong đó có **một raw GPS** được gửi tới endpoint chưa được product/privacy owner phê duyệt.
- **4 fields**: chưa có traffic coverage hoặc SDK vendor evidence; UNKNOWN.

Chính sách: **toàn bộ in-scope fields PASS**, GPS upload chưa được duyệt là hard blocker. Một code owner đề xuất bỏ hai UNKNOWN khỏi mẫu số vì “có lẽ SDK không dùng”.

Câu hỏi:

1. Tỷ lệ verified PASS trên toàn bộ 25 fields?
2. Tỷ lệ known-case PASS trên những field có PASS/FAIL?
3. Có bao nhiêu fields chưa được xác minh thành PASS?
4. Có thể kết luận app “không tracking” từ 17 fields PASS không?
5. App Privacy và runtime gate PASS hay FAIL/UNKNOWN?
6. Có thể bỏ hai UNKNOWN khỏi mẫu số khi không có evidence N/A không?
7. Cần làm gì với confirmed raw GPS upload?

### 11.6. Nhánh E — Tối ưu critical path của privacy release pipeline

Một release pipeline có thời gian **minh họa**:

```text
Preflight source/SDK provenance:         4 phút

Three independent verification lanes:
    Plist + approved-reason review:     10 phút
    SDK manifest/signature audit:      18 phút
    Runtime privacy/network tests:     14 phút

Archive/Privacy Report generation:      5 phút

Two independent follow-up lanes:
    App Privacy owner review:           8 phút
    App Store/package validation:      12 phút

Authorized final approval:              6 phút
App Store upload action:                3 phút
```

Giả định mỗi nhóm lanes chạy song song trên hạ tầng/nhân sự đủ, các giai đoạn sau chạy theo thứ tự, **không queue, retry, network delay hay provisioning overhead**. Nếu chỉ có một người/runner xử lý mọi lane, tất cả lanes chạy tuần tự. Một cải tiến giảm **SDK audit lane từ 18 xuống 11 phút**, không đổi thời gian khác.

Câu hỏi:

1. Wall-clock khi song song?
2. Wall-clock khi tuần tự?
3. Tiết kiệm song song so tuần tự bao nhiêu phút và %?
4. Critical lane của nhóm verification và follow-up ban đầu là gì?
5. Wall-clock song song sau tối ưu SDK?
6. Tối ưu SDK tiết kiệm bao nhiêu phút trên critical path ban đầu?
7. Nếu App Privacy owner review trả UNKNOWN, pipeline được publish không?
8. Có nên bỏ approval 6 phút chỉ để giảm runtime không?

### 11.7. Nhánh F — Canary SDK update và privacy stop

App có **45.000 thiết bị đủ điều kiện cập nhật**. Canary đang phát hành cho **4% thiết bị**, theo approval đúng 4%. Mở lên **20%** cần approval mới.

Trong cửa sổ quan sát riêng của nhánh này:

| Cohort | Observed sessions | Sessions có lỗi đồng bộ |
|---|---:|---:|
| Baseline v5.1 | 9.000 | 18 |
| Canary v5.2 | 1.200 | 24 |

Policy giả định:

- **PAUSE** nếu canary sync failure rate **lớn hơn 0,8%**.
- **PAUSE ngay** nếu có một **confirmed unauthorized raw GPS upload** bởi SDK mới.
- **Không tăng lên 20% khi chưa có scoped approval mới**.

Test network đã xác nhận một event raw GPS gửi tới collector ngoài mục đích được duyệt; privacy owner xác nhận finding. Chưa có approval 20%.

Câu hỏi:

1. 4% và 20% tương ứng bao nhiêu thiết bị eligible?
2. Baseline và canary sync failure session rates?
3. Chênh lệch bao nhiêu **percentage points**, gấp bao nhiêu lần?
4. Có được expand lên 20% không theo từng điều kiện?
5. Vì sao không so raw 24 vs 18 lỗi để quyết định?
6. Pause rollout có gỡ SDK/bản 5.2 khỏi các thiết bị đã cài không?
7. Nêu các bước containment/hotfix/manifest/label/ATT review.

### 11.8. Hồ sơ học viên nộp

1. Bảng **data-flow inventory** có ít nhất source/data/purpose/recipient/linking/tracking/retention/owner.
2. Privacy manifest app sample **dùng lý do Apple phù hợp**, không khai data types không có evidence.
3. SDK inventory theo binary/source/repackaging/signature/manifest/required API coverage.
4. Xcode Privacy Report và App Privacy detail review plan liên kết **đúng candidate**.
5. Test matrix denied/limited/ATT/account/offline/SDK network.
6. Release gate policy PASS/FAIL/UNKNOWN/N/A, code owner và incident runbook.
7. **Đáp án A–F độc lập** với công thức, mẫu số, thời gian và kết luận.
8. Ít nhất **4 manifest tests, 4 required-reason cases, 4 SDK checks, 4 runtime/ATT tests và 2 rollout drills** trong `IOSPRIV-001`..`IOSPRIV-100`.

## 12. Đáp án và tự đối chiếu sáu nhánh

### 12.1. Nhánh A — 12/18 PASS, hard privacy blocker vẫn FAIL

```text
All flows = 20.
Justified N/A = 2.
Required/in-scope flows = 20 - 2 = 18.

Verified PASS = 12.
Confirmed FAIL = 3.
UNKNOWN = 3.

PASS rate among in-scope:
  12 / 18 × 100 = 66.67%.

Known-case PASS rate (exclude UNKNOWN and N/A):
  12 / (12 + 3) × 100
  = 12 / 15 × 100 = 80.00%.

Overall PASS or justified N/A:
  (12 + 2) / 20 × 100
  = 14 / 20 × 100 = 70.00%.
```

**Release gate = FAIL/BLOCKED**, với **hai lý do**:

1. **3 FAIL đã được xác minh**, trong đó một luồng gửi vị trí tới collector không được duyệt là **hard privacy violation**.
2. **3 UNKNOWN** thiếu vendor/runtime evidence, nên điều kiện tất cả required flows PASS chưa thỏa.

Không chuyển UNKNOWN sang N/A khi chưa kiểm data-flow thực. Với vị trí gửi sai, cần **dừng/disable đường thu thập**, xác định SDK/endpoint/payload/nguồn event, kiểm purpose/consent/retention và mức ảnh hưởng, sửa code/SDK configuration, chạy negative test khi denied và xác minh không còn gửi GPS trái phép trước khi xét release. Mọi incident evidence phải được scrub thông tin vị trí thật; re-review App Privacy/privacy policy nếu practices đổi.

### 12.2. Nhánh B — 4 PASS, 3 FAIL, 1 UNKNOWN

| Case | Verdict | Lý do |
|---|---|---|
| **B1** | **PASS** | UserDefaults riêng app, CA92.1 đúng phạm vi |
| **B2** | **FAIL** | App Group dùng reason chỉ app riêng; phải khai phù hợp 1C8F.1 |
| **B3** | **PASS** | DiskSpace E174.1 với chức năng thật, đủ evidence và hạn chế data |
| **B4** | **FAIL** | 35F9.1 không cho phép gửi raw uptime để nhận diện/fingerprint |
| **B5** | **PASS** | SDK manifest khai C617.1 đúng owner/scope |
| **B6** | **FAIL** | SDK dùng required API nhưng thiếu manifest của chính SDK |
| **B7** | **UNKNOWN/BLOCKED** | Không có vendor/binary evidence về API usage |
| **B8** | **PASS** | File metadata do user cho quyền, 3B52.1 phù hợp |

```text
PASS = B1, B3, B5, B8 = 4.
FAIL = B2, B4, B6 = 3.
UNKNOWN = B7 = 1.

PASS rate all eight = 4 / 8 × 100 = 50.00%.
Known-case PASS = 4 / (4 + 3) × 100
                = 4 / 7 × 100 ≈ 57.14%.
```

B2 cần **sửa khai báo để phản ánh App Group**, không dùng `CA92.1` do cùng tên class UserDefaults. B4 là **sai behavior**, không phải thiếu text: phải bỏ hành vi fingerprinting/truyền uptime trái reason; không tự đổi sang mã khác để hợp lệ hóa. B6 phải có SDK vendor/package manifest đúng target, vì Apple yêu cầu **SDK tự khai API do SDK sử dụng**. B7 cần đối chiếu vendor docs/source/version/Xcode archive/runtime; còn thiếu evidence thì UNKNOWN, không cho release hard gate. **ATT authorization không làm fingerprinting hợp lệ** nên không đổi verdict B4.

### 12.3. Nhánh C — 11/15 packages đạt hoặc N/A có căn cứ

```text
Listed SDK packages:
    6 listed binary compliant
  + 2 listed binary unsigned
  + 1 listed source compliant
  + 2 listed source missing manifest
  = 11 listed.

Listed compliant = 6 + 1 = 7.
Listed compliance = 7 / 11 × 100 ≈ 63.64%.

Listed binary packages = 6 + 2 = 8.
Listed binary signed and valid = 6.
Signed compliance = 6 / 8 × 100 = 75.00%.

All packages = 15.
PASS + justified N/A:
    6 binary compliant
  + 1 source compliant
  + 3 unlisted required API compliant
  + 1 justified N/A
  = 11.

Overall satisfied = 11 / 15 × 100 ≈ 73.33%.
BLOCKED = 2 unsigned binary + 2 missing SDK manifests = 4.
```

**Gate = FAIL/BLOCKED**: bốn packages chưa đáp ứng các yêu cầu áp dụng, không thể coi 73,33% là “đủ gần”. Việc host app tự thêm declarations **không thay** manifest mà SDK cần có. Repackaging một SDK được Apple liệt kê **không tự thoát danh sách**. Binary signature chứng minh một phần supply-chain identity/integrity; **không chứng minh SDK không tracking** — điều đó cần data-flow, manifests và runtime checks khác.

### 12.4. Nhánh D — 68% fields có evidence PASS, vẫn hard FAIL

```text
All in-scope data-flow fields = 25.
Verified PASS = 17.
Confirmed mismatch/FAIL = 4.
UNKNOWN = 4.

PASS rate over all required:
  17 / 25 × 100 = 68.00%.

Known-case PASS rate:
  17 / (17 + 4) × 100
  = 17 / 21 × 100 ≈ 80.95%.

Not verified PASS:
  4 FAIL + 4 UNKNOWN = 8 fields.
```

**Không thể kết luận “app không tracking” chỉ từ 17 fields PASS.** Cần đối chiếu Apple definition, còn 4 mismatches và 4 unknown; một raw GPS upload trái phép đủ làm privacy gate **FAIL**. Không tự bỏ hai UNKNOWN khỏi mẫu số khi không chứng minh N/A.

Hành động với GPS: **contain SDK/endpoint feature, lưu privacy-safe evidence, xác định ảnh hưởng, chặn thu thập ngoài policy, kiểm consent/permissions, sửa code/SDK, làm lại network regression và App Privacy/policy review**. Không chỉ thay manifest thành “có collect GPS” rồi tiếp tục nếu **mục đích thu thập không hợp lệ**.

### 12.5. Nhánh E — Song song 48 phút, tuần tự 80 phút

```text
Preflight = 4 min.

Three verification lanes:
  max(Plist 10, SDK 18, Runtime 14) = 18 min.

Archive/Privacy Report = 5 min.

Two follow-up lanes:
  max(App Privacy 8, Package Validation 12) = 12 min.

Approval = 6 min.
Upload = 3 min.

Parallel wall-clock:
  4 + 18 + 5 + 12 + 6 + 3 = 48 min.

Sequential wall-clock:
  4 + (10 + 18 + 14) + 5 + (8 + 12) + 6 + 3
  = 4 + 42 + 5 + 20 + 6 + 3 = 80 min.

Savings:
  80 - 48 = 32 min.
  32 / 80 × 100 = 40.00%.

Critical verification lane = SDK audit 18 min.
Critical follow-up lane = Package Validation 12 min.
```

Sau khi tối ưu SDK audit từ 18 còn 11:

```text
New verification critical lane = max(10, 11, 14) = Runtime 14 min.

New parallel wall-clock:
  4 + 14 + 5 + 12 + 6 + 3 = 44 min.

Saved from baseline parallel:
  48 - 44 = 4 min.
```

App Privacy owner review UNKNOWN nghĩa là **chưa đủ evidence để publish** theo policy, dù app đã build và chạy Xcode Privacy Report. Approval 6 phút là **quyền chấp thuận và trách nhiệm**, không được bỏ chỉ để tối ưu critical path nếu policy yêu cầu reviewer; thay vào đó có thể cải thiện evidence preparation, giảm false alerts và song song hóa những bước độc lập.

### 12.6. Nhánh F — Canary failure rate tăng 10 lần và có privacy violation

```text
Eligible devices = 45,000.

Canary 4%:
  45,000 × 0.04 = 1,800 eligible devices.

Planned 20%:
  45,000 × 0.20 = 9,000 eligible devices.

Baseline sync-failure session rate:
  18 / 9,000 × 100 = 0.20%.

Canary sync-failure session rate:
  24 / 1,200 × 100 = 2.00%.

Absolute increase:
  2.00% - 0.20% = +1.80 percentage points.

Relative multiplier:
  2.00 / 0.20 = 10× baseline.
```

**PAUSE, không mở rộng 20%**, vì ba điều kiện độc lập:

1. Canary failure rate **2,00% > 0,8%** threshold giả định.
2. Đã xác minh **raw GPS upload không được duyệt**, là privacy hard stop.
3. **Chưa có scoped approval** tăng từ 4% lên 20%.

Không thể so raw 24 lỗi với 18 lỗi để suy chất lượng vì **mẫu số sessions khác nhau** (1.200 vs 9.000); phải dùng rates, cohorts và observation time. Số **1.800 thiết bị** thuộc 4% canary khác **1.200 observed sessions** là hai đại lượng khác nhau.

Pause rollout **không tự xóa SDK/binary đã cài và không thu hồi được dữ liệu đã gửi**. Cần dừng/khóa luồng GPS thực nếu có kill switch đủ an toàn, xử lý privacy incident, xác định data recipients/retention, cập nhật SDK/manifest/labels khi cần, tạo hotfix có signing/provenance, kiểm **bad build→hotfix**, và giám sát người dùng đã bị ảnh hưởng. Không cố “fix privacy” chỉ bằng xóa tracking domain khỏi plist.

### 12.7. Mười hai nhận định đúng/sai

1. “`NSCameraUsageDescription` thay thế required reason cho UserDefaults.” — **Sai**.
2. “PrivacyInfo.xcprivacy là plist resource thuộc app hoặc SDK target.” — **Đúng**.
3. “`plutil -lint` PASS chứng minh approved reason đúng mục đích.” — **Sai**.
4. “SDK dùng required API có thể dựa hoàn toàn vào manifest app host để khai thay.” — **Sai**.
5. “ATT authorized cho phép fingerprinting dùng uptime và disk space.” — **Sai**.
6. “Listed binary SDK có thể phải có manifest và chữ ký đúng vendor theo yêu cầu.” — **Đúng**.
7. “Xcode Privacy Report luôn phát hiện mọi request mạng mà SDK bí mật gửi.” — **Sai**.
8. “User cấp quyền camera cho phép gửi ảnh vào advertising SDK.” — **Sai**.
9. “App Privacy details cần phản ánh third-party partners trong app.” — **Đúng**.
10. “Privacy report của bản Debug chứng minh bản IPA Release giống hệt.” — **Sai**.
11. “Verified N/A khác UNKNOWN thiếu evidence.” — **Đúng**.
12. “Pause phased rollout tự gỡ app đã cài và xóa data bên collector.” — **Sai**.

## 13. Anti-patterns: lỗi thường khiến iOS Privacy Review sai

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Chỉ thêm `PrivacyInfo.xcprivacy` là coi đã compliant | Không xét data flows/SDK/runtime | Audit tất cả lớp |
| Coi permission prompt = consent mọi mục đích | Thu thập/chia sẻ ngoài phạm vi | Purpose-specific review |
| App Privacy “Data Not Collected” vì app không chạy quảng cáo | Backend/crash SDK vẫn có data | Inventory first-party + third-party |
| Không phân biệt tracking với app analytics | ATT/labels sai | Theo định nghĩa Apple và thực thể sở hữu |
| Ghi mọi data `linked=false` chỉ vì hashed IDs | Account hash vẫn có thể linked | Identity linkage review |
| Ghi `NSPrivacyTracking=false` rồi bật ad SDK | False declaration | SDK configuration + network evidence |
| ATT denied nhưng vẫn gửi ad identifiers | Theo dõi trái permission | Disable tracking paths |
| ATT allowed rồi fingerprinting thiết bị | Fingerprinting vẫn bị cấm | Remove fingerprinting |
| Luôn xin ATT khi app start dù không tracking | UX rối, privacy không cần thiết | Chỉ xin khi use case hợp lệ |
| Dùng `UserDefaults` lưu token dài hạn | Secret dễ bị truy cập hơn | Keychain phù hợp |
| Dùng `CA92.1` cho App Group defaults | Wrong required reason | Review `1C8F.1` |
| Dùng `E174.1` để gửi disk space tới ad SDK | Sai purpose/điều kiện | Chỉ dùng disk để xử lý file hợp lệ |
| Dùng `35F9.1` để gửi uptime tạo fingerprint | Misuse of reason | Remove fingerprinting |
| Điền random approved reason cho có mã | Manifest misleading | Map reason-to-actual behavior |
| Chọn reason của nhóm API khác | Schema semantic invalid | Exact category/reason mapping |
| SDK dùng required API nhưng app khai hộ | SDK requirements chưa đáp ứng | Vendor's own manifest |
| Copy SDK manifest mới vào app target | Không đúng ownership | Fix SDK integration |
| Xcode project có manifest nhưng Archive không chứa | Thiếu target/resource membership | Inspect final archive |
| `plutil -lint` PASS = App Store Privacy PASS | Chỉ validate cú pháp | Schema + semantic + runtime |
| Tracking false + tracking domains nonempty | Invalid/inconsistent plist | Follow TN3181/TN3182 |
| Domain nhập `https://host/path` | Tracking domain format sai | Hostname/domain only |
| Đưa một domain giả vào manifest | Không phản ánh network thật | Verified tracking endpoints |
| Bỏ `NSPrivacyCollectedDataTypes` dù SDK gửi diagnostics | Missing declaration | Vendor/app manifest as appropriate |
| Ghi `NSPrivacyCollectedDataTypeCrashData` nhưng quên performance | Data type coverage sai | Inventory actual SDK fields |
| Dùng một privacy report cho mọi schemes/flavors | Bản Release có thể khác | Exact archive report |
| Không xem resource bundles trong XCFramework | SDK manifest bị bỏ sót | Inspect bundled resources |
| Danh sách SDK hard-coded năm 2024 mãi mãi | Apple list thay đổi | Review current Apple list |
| Listed binary SDK thiếu signature nhưng có manifest | Supply-chain requirement fail | Signed vendor distribution |
| SDK repackaged dưới tên khác nên coi unlisted | Lách yêu cầu | Inspect transitive/repackaged code |
| SDK source version khác version ghi trong manifest | Không khớp binary | Version/digest/provenance |
| Coi codesign success là SDK privacy correct | Signature ≠ behavior | Multi-layer audit |
| Coi vendor “no tracking” là bằng chứng duy nhất | Runtime có thể khác | Traffic/feature-config tests |
| Không kiểm SDK network khi user logout | Leakage cross-account | Account/consent revalidation |
| Bật SDK analytics mặc định trước ATT state | Early tracking/collection | Consent-safe init |
| Chỉ test camera authorized | Denied/restricted paths crash | Negative permission matrix |
| Xin vị trí Always để tránh code fallback | Excessive permission scope | Minimum scope + purpose |
| Người dùng chọn một ảnh nhưng app đọc cả Photos Library | Overcollection | System picker/limited access |
| Dùng reduced location rồi báo precise | Sai độ chính xác | Honest accuracy semantics |
| Notifications denied thì xóa local outbox | Mất dữ liệu | In-app pending state |
| BGTask chạy muộn được coi consent exception | Background không cấp quyền data-use | Policy/permission recheck |
| Analytics custom logs chứa raw GPS/ảnh/email | Privacy incident | Redact/opaque IDs |
| Cập nhật SDK marketing chỉ kiểm changelog | Side effects có thể đổi | Binary+runtime+vendor report |
| Dùng certificate/credential production trên PR runner | Supply-chain risk | Trust isolation/least privilege |
| Debugging bằng cách copy raw traffic user thật vào issue | PII leak | Synthetic/test accounts |
| Sửa trực tiếp IPA sau privacy approval | Signature/provenance thay đổi | Rebuild/re-sign/re-approve |
| Metadata update xong nhưng không cập nhật privacy policy | Public practices lệch | Synchronize policy/labels |
| Chỉ cập nhật App Privacy text mà không đổi SDK trái phép | Lỗi behavior còn | Fix code/SDK first |
| Privacy checker error => mark PASS | Fail-open gate | UNKNOWN blocks |
| Vendor chưa trả lời => mark N/A | Che thiếu evidence | UNKNOWN + owner/escalation |
| Test 99/100 case PASS vẫn gửi GPS trái phép | Hard blocker bị trung bình hóa | Stop on confirmed violation |
| Thấy TestFlight upload thành công là App Review PASS | Hai trạng thái khác nhau | Distinct publication gates |
| Pause rollout là toàn bộ thiết bị tự downgrade | App lỗi đã cài vẫn còn | Feature mitigation + hotfix |
| Xóa local data khi phát hiện privacy bug mà không review | Mất offline drafts/audit | Controlled recovery/retention |
| Không bao gồm App Clips/extensions | Embedded target privacy gaps | Per-target inventory |
| Không kiểm ad/tracking tại backend | Server có thể gắn dữ liệu | End-to-end data flow |
| Nghĩ Android Data Safety thay App Privacy của iOS | Platform khác | Shared inventory, platform-specific labels |

### 13.1. Từ “khai báo đủ” tới “sử dụng đúng”

Một privacy manifest có thể **hợp lệ cú pháp**, thậm chí có mã reason chính xác, mà ứng dụng vẫn vi phạm mục đích khai báo. Ví dụ `NSPrivacyAccessedAPICategoryDiskSpace` + `E174.1` dành cho check không gian ghi file, nhưng code lại gửi free bytes kèm user/device IDs vào ad measurement. **Sửa chỉ metadata không đủ**; phải loại bỏ data use sai.

### 13.2. Khi “không thu thập” cũng cần bằng chứng

Không phải mọi app đều có tracking hoặc advertising. Với một app thuần internal/offline, có thể không dùng ATT. Nhưng để kết luận **không tracking/no SDK collection**, cần kiểm:

1. First-party APIs/backend logs.
2. Third-party SDK default configs.
3. Network endpoints trên các code paths quan trọng.
4. Data của push/crash/analytics services nếu tích hợp.
5. Linked user identifiers và SDK persistent IDs.
6. Feature flags, A/B tests, tracking-disabled state.
7. Mô tả trên App Store Connect/privacy policy.

Đừng áp một mẫu “tracking=true” cho tất cả app; cũng đừng áp mặc định false chỉ vì app không có quảng cáo hiển thị.

### 13.3. Không biến privacy review thành “xin nhiều quyền hơn”

Khi UI fail do thiếu permission, giải pháp thường là:

- Giải thích lý do và cho user lựa chọn.
- Giảm scope (picker, when-in-use, reduced accuracy).
- Tôn trọng denial/restrictions.
- Bảo đảm offline data không mất.
- Không truyền dữ liệu ngoài business purpose.

Thêm `NSLocationAlwaysAndWhenInUseUsageDescription` và hỏi Always chỉ để né fallback không phải một cải tiến privacy. Các permissions và background modes cần hợp mục đích thực, từ quan điểm user cũng như App Review.

### 13.4. Nhận dạng ranh giới supply-chain

**First-party code:** team có thể sửa, kiểm runtime và khai app manifest. **Third-party source package:** có thể review source/vendored code tùy license, manifest thuộc SDK. **Binary SDK:** có thể yêu cầu signature và manifest, vendor cung cấp nguồn gốc. **System frameworks:** Apple platform APIs có permissions/required reasons riêng; không nên liệt kê hệ thống như vendor SDK.

Không chuyển ownership của SDK API usage sang host app chỉ bằng đổi tên binary SDK thành “InternalFramework”.

## 14. Runbooks xử lý lỗi privacy trước và sau iOS Release

### 14.1. Runbook A — App Store Connect báo invalid privacy manifest

**Triệu chứng:** upload/submit báo invalid `PrivacyInfo.xcprivacy`, ví dụ key/value/format không đúng.

```text
Evidence to capture:
  App Store Connect ITMS error and exact affected path
  app bundle ID, version/build and archive reference
  manifest owner: host app / embedded SDK / extension
  Xcode version and SDK integration method

Checks:
  plutil -lint on the exact archived file
  allowed top-level keys, types and enum values
  required API category + reason mapping
  tracking/domain field consistency
  SDK version and resource placement

Repair:
  fix first-party manifest at source, or obtain vendor SDK fix;
  rebuild/archive, regenerate privacy report, re-sign as needed;
  verify final candidate and resubmit under policy.
```

Không xóa bừa manifest của SDK yêu cầu khai báo để qua lỗi. Theo [Apple TN3181](https://developer.apple.com/documentation/technotes/tn3181-debugging-invalid-privacy-manifest), plist syntax validation có thể không phát hiện semantic invalid keys; đọc exact error path và key. Nếu Apple docs cho phép một phương án xử lý archive trong tình huống đặc biệt, phải hiểu **code signing/re-signing và required SDK compliance**, không biến workaround thành policy mặc định.

### 14.2. Runbook B — App dùng required API nhưng thiếu approved reason

**Triệu chứng:** App Store upload/checker nhắc API required reason không có trong manifest.

1. Xác định API category và **call owner** từ source/SDK inventory.
2. Dùng tài liệu [Apple — Describing use of required reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api) phiên bản có hiệu lực.
3. Ghi use case, user benefit, dữ liệu phát sinh, off-device rules, code path.
4. Chỉ khai **approved reason đúng**, trong đúng app hoặc SDK target.
5. Nếu SDK owner, yêu cầu vendor sửa/đổi bản SDK; không khai hộ.
6. Nếu không có approved reason phù hợp, đổi thiết kế/bỏ API và cân nhắc request Apple.
7. Test runtime/negative cases, re-archive và validate.
8. Ghi source commit, manifest digest và reviewer.

**Không thay bằng mã random** chỉ để qua một static checker. API vẫn dùng ngoài approved reason có thể vi phạm policy dù manifest không bị tool báo lỗi.

### 14.3. Runbook C — SDK trong Apple list thiếu manifest hoặc chữ ký

**Triệu chứng:** SDK được Xcode/Apple xem là commonly used listed SDK, binary artifact không có manifest đúng hoặc ký bởi developer không xác định.

```text
Inventory:
  SDK name, vendor, version, source or binary integration
  framework/resource path in xcarchive
  transitive/repackaged component identity
  source/expected signer identity and SDK signature result
  PrivacyInfo.xcprivacy content/version

Resolution options:
  vendor-supported update with valid manifest/signature;
  pin compatible released version with verified integrity;
  remove/replace SDK if compliant version unavailable;
  reject candidate when hard requirement is unmet.
```

Không dùng private app distribution certificate để ký lại **vendor SDK** rồi gọi nó là “original vendor signature”. Nếu công cụ thấy signer đổi, đánh giá **supply-chain authenticity**; một malicious binary SDK có manifest đẹp vẫn nguy hiểm. Sau update kiểm lại **data collection and approved reasons** chứ không chỉ chữ ký.

### 14.4. Runbook D — ATT denied nhưng tracking network vẫn hoạt động

**Triệu chứng:** user chọn “Ask App Not to Track” hoặc OS restricted, nhưng endpoint tracking vẫn nhận data được link giữa companies hoặc IDFA.

1. Tạm **ngăn tracking traffic** trên release/feature config theo thẩm quyền (kill-switch nếu có).
2. Ghi synthetic captured requests/SDK version/ATT status, không giữ PII.
3. Kiểm thời điểm SDK init, ad features, network plugins, server-side attribution.
4. Kiểm `NSUserTrackingUsageDescription`/ATT handling và `NSPrivacyTrackingDomains` khi applicable.
5. Sửa behavior để **không tracking khi không authorized**, không dùng fingerprinting fallback.
6. Đối chiếu privacy manifest/App Privacy/policy với behavior mới.
7. Test `notDetermined/denied/restricted/authorized` trên OS/device được hỗ trợ.
8. Review incident impact, vendor data retention và obligations theo policy.

Nếu một SDK không hỗ trợ tắt tracking đúng yêu cầu, cần **thay/loại SDK hoặc giới hạn feature**, không chỉ ẩn UI tracking permission.

### 14.5. Runbook E — App Privacy label nói không thu thập nhưng crash SDK có data

**Triệu chứng:** Xcode report và network cho thấy crash/performance/user identifier data, nhưng App Store Connect mô tả “Data Not Collected”.

- Đối chiếu definitions collected/linked/tracking, nguồn backend và third-party.
- Kiểm crash SDK custom attributes có email/token/GPS không; **redact tại nguồn**.
- Cập nhật data flow inventory và Apple App Privacy details theo sự thật.
- Xem privacy policy URL và retention/deletion.
- Kiểm có cần thêm/manifests của SDK đúng version.
- Nếu SDK đang thu trái mục đích/consent, **dừng hành vi**, không chỉ sửa label.
- Revalidate bằng synthetic network/SDK tests và review exact candidate.

Một app có crash SDK không tự luôn “tracking”; phải phân loại mục đích và linking riêng.

### 14.6. Runbook F — Camera/Photos/Location permission có regression

**Triệu chứng:** sau update app 5.2 xin Always location hoặc full photo access dù chỉ cần chụp/chọn ảnh theo thao tác.

Điều tra:

1. App code, SDKs và OS permissions trên đúng iOS versions.
2. Usage descriptions trong packaged `Info.plist`, không chỉ source.
3. Picker vs direct library access; when-in-use vs background location.
4. UX khi denied, limited, reduced, revoked Settings, app lifecycle.
5. Data actually uploaded lúc foreground/background.
6. Consent/retention, app privacy details cho location/photos.

Ưu tiên **giảm quyền**, dùng system picker hoặc manual entry khi phù hợp, không tự xin Always vì có kỹ thuật hỗ trợ. Test offline receipts còn bền vững khi user từ chối; không xóa dữ liệu chứng từ vì permission thay.

### 14.7. Runbook G — App/Share Extension truyền dữ liệu tài khoản A dưới B

**Triệu chứng:** Share Extension lưu chứng từ từ account A, user logout A, login B; host app hoặc worker nhập/upload dữ liệu A với credentials B.

```text
Contain:
  stop unsafe import/sync path; retain existing secure files/outbox safely.

Investigate:
  account ID in staging record
  session generation at import and upload
  App Group file ownership and manifest/data flow
  SDK user ID reset on logout
  background work callback after app update

Fix:
  owner-authorized import, generation fence,
  backend authorization, idempotent operation IDs,
  data retention/deletion policy and signed hotfix.
```

Đây là **cross-account privacy/security hard blocker**. Đừng tự gửi toàn bộ App Group container hoặc user files cho vendor support; tạo synthetic reproduction. Manifest không tạo được account isolation tự động.

### 14.8. Runbook H — Canary thấy SDK mới gửi raw GPS ngoài policy

1. **Pause staged rollout** theo thẩm quyền và stop SDK collection bằng cơ chế an toàn khi có.
2. Bảo vệ privacy-safe evidence về endpoints, SDK/build/flags và impacted cohorts.
3. Kiểm raw GPS/user ID/consent/recipient/retention; thông báo privacy/security/legal owners.
4. Review App Privacy, manifest, SDK vendor docs và các approved reasons (nếu có).
5. Không sửa bằng cách thêm reason bất kỳ hoặc đổi tên domain để che tracking.
6. Thay/disable SDK, sửa app networking/permissions và tạo hotfix có manifest mới.
7. Test **bad build→hotfix** và hành vi trên users đã cập nhật, account/offline workflows.
8. Follow up bên nhận dữ liệu về deletion/retention/incident obligations, không giả pause làm biến mất data.

**Dừng rollout không tự xóa IPA đã cài, không hoàn tác network requests đã gửi**. Release tiếp theo vẫn cần App Store validation/reviewer và cập nhật khai báo nếu practices đổi.

### 14.9. Mẫu incident record

```text
Incident: IOS-PRIV-052 (fictional)
App: com.example.warehouse, build 520
SDK: AnalyticsSDK example-version
Finding: raw location sent to unapproved collector after feature update
Consent state: location when-in-use granted, ATT denied
Privacy impact: under investigation

Evidence:
  privacy-safe network trace ID
  SDK digest and manifest hash
  App Store Connect App Privacy revision
  Xcode Privacy Report from exact signed candidate
  permissions and test device OS build

Containment:
  pause rollout, disable outgoing SDK event path if safe

Remediation:
  remove unapproved collection, vendor update,
  correct declarations as needed, negative tests,
  hotfix with fresh privacy review.

Status:
  cause hypothesis pending reproduction/owner approval.
```

Đây là **mẫu giả định**, không mô tả sự cố thực. Dùng thông tin đã scrub thay vì raw GPS/token/ảnh trong ticket.

## 15. Checklist 80 điểm rà soát iOS Privacy trước phát hành

Checklist dùng cho **một app/IPA candidate, SDK dependency graph, App Store submission và privacy policy revision cụ thể**. Mỗi mục phải có trạng thái **PASS / FAIL / UNKNOWN / N/A có lý do** cùng evidence/owner. Không đánh dấu hoàn thành chỉ vì file plist có mặt trong repository. Với một hard FAIL — ví dụ tracking chưa được phép, một required reason không phù hợp, SDK signature bắt buộc bị thiếu hoặc cross-account leak — **không được publish**.

### 15.1. Product purpose và data-flow inventory

1. [ ] Đã ghi chính xác bundle ID, app build, source SHA và production channel.
2. [ ] Đã có inventory first-party features dùng dữ liệu cá nhân/thiết bị.
3. [ ] Đã liệt kê SDKs, embedded extensions/App Clips/third-party dependencies.
4. [ ] Mọi data flow có nguồn, type, purpose, recipient, linked và tracking state.
5. [ ] Data retention/deletion và offline storage paths được mô tả.
6. [ ] Backend, push, crash/analytics collectors và third parties đều trong scope.
7. [ ] Data inventory tách on-device-only khỏi data thực gửi ra theo Apple definition.
8. [ ] Những luồng chưa có evidence được đánh UNKNOWN, không tự N/A.
9. [ ] Đã đánh giá account switch/logout và old→new upgrade privacy isolation.
10. [ ] Không có user PII/real documents được đưa vào test/CI release evidence.

### 15.2. First-party PrivacyInfo.xcprivacy

11. [ ] App có privacy manifest phù hợp khi cần, đặt đúng target/resources.
12. [ ] `plutil -lint` và schema/type validation đều đạt với manifest đã đóng gói.
13. [ ] `NSPrivacyTracking` phản ánh behavior thực, dùng Boolean.
14. [ ] Tracking domains được khai đúng format và đúng điều kiện khi tracking.
15. [ ] Collected data types dùng đúng Apple enum và mục đích thực tế.
16. [ ] `NSPrivacyCollectedDataTypeLinked` được quyết định bằng identity linkage thật.
17. [ ] `NSPrivacyCollectedDataTypeTracking` không suy từ “có analytics” đơn thuần.
18. [ ] Required reason API declarations đúng category và key structure.
19. [ ] Không có unexpected keys/values hoặc missing target resource.
20. [ ] Archived manifest hash gắn exact IPA/Xcode archive candidate.

### 15.3. Required-reason APIs và approved reasons

21. [ ] Đã audit API calls trong first-party app, extensions và SDKs.
22. [ ] `UserDefaults` own-app có reason phù hợp nếu dùng.
23. [ ] `UserDefaults` App Group có reason phù hợp scope riêng.
24. [ ] File timestamp APIs được khai đúng phạm vi own/user-granted container.
25. [ ] Disk-space API dùng đúng lý do, không làm fingerprinting.
26. [ ] System boot time API có reason và off-device limits phù hợp.
27. [ ] Active keyboards API (nếu dùng) có reason đúng app functionality.
28. [ ] Mỗi approved reason có code-owner/test evidence và Apple docs reference.
29. [ ] App manifest không được dùng để khai hộ SDK required APIs.
30. [ ] Không có API use case không được Apple phê duyệt mà vẫn giữ trong release.

### 15.4. iOS permissions và user experience

31. [ ] `NSCameraUsageDescription` rõ và khớp camera use case nếu dùng.
32. [ ] Microphone usage text có mặt khi app thực thu âm và phù hợp.
33. [ ] Photos picker/library permission scope tối thiểu, purpose khi cần.
34. [ ] Location When-In-Use/Always keys phản ánh đúng feature được phép.
35. [ ] Denied/restricted camera state có fallback, không crash.
36. [ ] Photos limited access không dẫn tới full library overcollection.
37. [ ] Location reduced accuracy không được báo như precise.
38. [ ] App refreshes permission on resume/Settings change.
39. [ ] Notification denied không làm mất pending offline work.
40. [ ] Background tasks không dùng permission cũ để thu thập ngoài policy.

### 15.5. ATT, tracking và SDK behavior

41. [ ] Đã phân loại ATT applicability theo **tracking thực**, không theo tên SDK.
42. [ ] `NSUserTrackingUsageDescription`/ATT flow đúng nếu có tracking.
43. [ ] ATT denied/restricted tắt tracking và IDFA access khi bị cấm.
44. [ ] Không có fingerprinting bằng disk/uptime/keyboard/device signals.
45. [ ] SDK init/feature flags tôn trọng user consent và privacy options.
46. [ ] Tracking domains khớp actual endpoints và Apple manifest rules.
47. [ ] Network tests kiểm app start/login/logout/background và denied states.
48. [ ] App/SDK không gửi user location/ảnh/token ngoài mục đích được duyệt.
49. [ ] Device/SDK identifiers được reset hoặc scope theo owner/policy hợp lệ.
50. [ ] Third-party data sharing và server-side tracking đều được audit.

### 15.6. Third-party SDK requirements

51. [ ] Dependency inventory từ **archive** khớp lockfile/SBOM đã duyệt.
52. [ ] Đã đối chiếu danh sách Apple commonly used SDKs tại submission.
53. [ ] Listed SDKs có privacy manifest hợp lệ khi yêu cầu áp dụng.
54. [ ] Listed binary SDKs có chữ ký/provenance của SDK provider khi yêu cầu.
55. [ ] SDK repackaging và transitive dependencies được kiểm.
56. [ ] Static SDK/Swift Package resources đã được đóng gói manifest đúng.
57. [ ] XCFramework slices/platform resources có manifest theo required coverage.
58. [ ] Vendor uses of required APIs được khai trong SDK manifest, không host.
59. [ ] SDK behavior/endpoint/consent đã được đối chiếu với vendor declarations.
60. [ ] SDK thiếu evidence/invalid signature được update/replace/block, không bypass.

### 15.7. Xcode Privacy Report, App Privacy và release gates

61. [ ] Đã tạo **Release Archive** cho chính candidate sẽ phân phối.
62. [ ] Đã kiểm actual app bundle + extensions/manifests/embedded SDKs.
63. [ ] Xcode Privacy Report được tạo từ **đúng archive**.
64. [ ] App Privacy details mô tả cả first-party và third-party data practices.
65. [ ] Privacy policy URL và nội dung phù hợp data processing thật.
66. [ ] App Privacy labels, manifests, SDK docs và network behavior được reconcile.
67. [ ] Plist syntax PASS không bị coi là semantic compliance PASS.
68. [ ] SDK signatures/required reasons/ATT/security có hard gates độc lập.
69. [ ] Privacy reviewer/owner đã duyệt **final IPA + App Store target**.
70. [ ] App Store Connect warnings/errors được giải quyết có evidence, không lờ đi.

### 15.8. Rollout, incident và bảo trì

71. [ ] Có staged rollout plan và stop conditions cho privacy/data leaks.
72. [ ] Synthetic test accounts/locations/images được dùng trong incident drills.
73. [ ] Có khả năng disable SDK data flow trái policy mà không phá offline drafts.
74. [ ] Backend/SDK data retention/deletion/opt-out được kiểm theo scope.
75. [ ] Cross-account worker/app extension leakage tests đạt.
76. [ ] Có runbook xử lý invalid manifest, missing reason, SDK signature, ATT violation.
77. [ ] Hotfix re-review SDK versions/manifests/App Privacy và test bad→fixed.
78. [ ] Tổ chức biết pause rollout không xóa app đã cài/dữ liệu đã gửi.
79. [ ] Apple docs/SDK list/API reasons được kiểm lại trước submission và mỗi update.
80. [ ] Release closure record giữ privacy report, manifest hashes, SDK evidence, runtime tests, approvals và owners.

### 15.9. Một mục hard FAIL có thể chặn cả release

“79/80 checklist PASS” không tự có nghĩa **được phát hành**. Ví dụ nếu mục 44 phát hiện fingerprinting hoặc mục 48 phát hiện unauthorized raw GPS upload, **hard gate FAIL**; cần containment/code fix, không chỉ bổ sung text. Nếu một SDK bên thứ ba không cung cấp manifest hoặc signature theo yêu cầu áp dụng, giữ trạng thái BLOCKED thay vì tự đánh dấu N/A.

Một checklist tốt ghi **evidence IDs, candidate SHA và reviewer**. Nó không phải yêu cầu chạy 80 tests trên thiết bị thật; một số mục thuộc security/privacy governance, nhưng tất cả phải được đánh giá theo rủi ro và policy.

## 16. Nguồn Apple chính thức và cách cập nhật yêu cầu

Các nguồn dưới đây đã được dùng để đối chiếu cho bài học tại thời điểm **15/12/2026**. Tài liệu Apple có thể thay đổi ngay trước khi phát hành, đặc biệt approved reason codes, third-party SDK list và submission rules. Trước release thực, mở tài liệu mới nhất và kiểm **App Store Connect warnings/Review Guidelines/SDK release notes**. Đừng coi ví dụ bài này là một sự xác nhận hay phê duyệt của Apple cho ứng dụng thật.

| Chủ đề | Nguồn chính thức |
|---|---|
| Apple privacy manifest files | [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files) |
| Thêm manifest cho app/SDK/Swift Package | [Apple — Adding a privacy manifest](https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk) |
| App Privacy Configuration keys | [Apple — App Privacy Configuration](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration) |
| Required-reason API overview | [Apple — Describing use of required reason API](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api) |
| API category list | [Apple — NSPrivacyAccessedAPIType](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype) |
| Approved reason codes/limits | [Apple — NSPrivacyAccessedAPITypeReasons](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons) |
| TN3183 — Required reason entries | [Apple — TN3183](https://developer.apple.com/documentation/technotes/tn3183-adding-required-reason-api-entries-to-your-privacy-manifest) |
| Data collected in manifests | [Apple — Describing data use in privacy manifests](https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests) |
| Data type enum | [Apple — NSPrivacyCollectedDataType](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatype) |
| Collection purpose enum | [Apple — NSPrivacyCollectedDataTypePurposes](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatypepurposes) |
| TN3184 — Collected-data entries | [Apple — TN3184](https://developer.apple.com/documentation/technotes/tn3184-adding-data-collection-details-to-your-privacy-manifest) |
| Tracking domains in manifests | [Apple — TN3182](https://developer.apple.com/documentation/technotes/tn3182-adding-privacy-tracking-keys-to-your-privacy-manifest) |
| Invalid privacy manifest troubleshooting | [Apple — TN3181](https://developer.apple.com/documentation/technotes/tn3181-debugging-invalid-privacy-manifest) |
| List/conditions of listed SDKs | [Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/) |
| App privacy labels/product page | [Apple — App privacy details](https://developer.apple.com/app-store/app-privacy-details/) |
| App Store Connect privacy metadata | [Apple — Manage app privacy](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy/) |
| ATT/privacy data-use rules | [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/) |
| App Tracking Transparency framework | [Apple — AppTrackingTransparency](https://developer.apple.com/documentation/apptrackingtransparency) |
| Camera permission APIs | [Apple — AVFoundation](https://developer.apple.com/documentation/avfoundation) |
| Photos picker/privacy UX | [Apple — PhotosUI](https://developer.apple.com/documentation/photosui) |
| Core Location authorization | [Apple — Core Location](https://developer.apple.com/documentation/corelocation) |
| App privacy and app review | [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) |
| Xcode app distribution | [Apple — Distributing your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases) |
| Security/privacy app verification | [OWASP — MASVS](https://mas.owasp.org/MASVS/) |

### 16.1. Mỗi lần chuẩn bị release cần đọc lại những gì?

1. **Apple SDK/API requirements:** danh sách required-reason APIs, reasons, restrictions và ngày hiệu lực.
2. **Apple SDK requirements:** tên listed SDKs, binary signature applicability, repackaged dependency rules.
3. **Xcode/OS version:** Privacy Report generation, archive embedding, toolchain validation differences.
4. **App Store Connect metadata:** App Privacy details, privacy policy URL, submission error notices.
5. **Privacy/data-use requirements:** ATT, tracking, fingerprinting, data retention và App Review Guidelines.
6. **SDK vendors:** manifest version, signature identity, release notes, new endpoints/flags và data collection.
7. **App behavior:** camera/location/Photos permissions, account/offline worker data flow, analytics and crash data.
8. **Legal/policy context:** lưu trữ/xóa/chuyển dữ liệu theo thị trường liên quan, nhờ owner có chuyên môn khi cần.

Một đoạn code dùng mã `CA92.1` hôm nay không mặc nhiên phù hợp cho mọi ứng dụng khác hoặc use case sau này; reason code luôn gắn **API category, hành vi và giới hạn**.

### 16.2. Nội dung mẫu không phải script phát hành

Các đoạn plist, Swift, SwiftUI, XCTest, GitHub Actions và sơ đồ đều là **minh họa**:

- Bundle ID và source SHA giả định.
- Privacy manifest app chỉ có hai approved-reason entries, không đủ cho một app có thêm SDK/data flows.
- Tracking domain `tracking.example.invalid` chỉ là placeholder không đại diện domain thật.
- Xcode CI workflow có `exit 1` để không thể publish khi copy nguyên.
- Chưa có mã nào được build, ký, chạy trên iOS simulator/physical device hay upload App Store Connect trong bước viết bài.
- Chưa chạy vòng Content QA/refactor chuyên môn của **STEP 6** theo quy trình phân công.

Để áp dụng vào dự án thật, nhóm phải **kiểm chính xác source/binary, API usage, vendor SDK docs, OS behavior, privacy policy và App Store requirements**, dùng tài khoản/credential được ủy quyền và dữ liệu test không nhạy cảm.

## 17. Kết luận

**Rà soát quyền riêng tư, mục đích sử dụng API và SDK theo yêu cầu hiện hành** là một **bài toán xác thực sự phù hợp giữa khai báo, hành vi và thẩm quyền**, không phải thao tác thêm một file `PrivacyInfo.xcprivacy` để vượt qua bước upload. Một bản iOS Release cần cho thấy **app và SDK dùng dữ liệu gì, để làm gì, dưới quyền và phạm vi nào, có tracking hay không, bao lâu lưu, ai nhận, và người dùng có thể từ chối/xóa thế nào**.

Các khái niệm phải được tách: **purpose string trong Info.plist** giải thích việc truy cập tài nguyên bảo vệ, **runtime permission** phản ánh lựa chọn người dùng, **required-reason API declaration** ràng buộc các API có nguy cơ fingerprinting vào approved reasons cụ thể, **SDK manifest/signature** giúp trách nhiệm và supply-chain rõ ràng, **Xcode Privacy Report** tổng hợp khai báo, còn **App Privacy details và privacy policy** truyền đạt data practices cho người dùng. Không công cụ nào trong số đó một mình xác minh toàn bộ hành vi mạng của ứng dụng.

Đội phát hành nên bắt đầu bằng **data-flow và SDK inventory**, map từng call tới owner/approved reason, kiểm archive và SDK signatures, tạo Privacy Report, so App Store Connect details, rồi chạy **negative permission/ATT/account/offline/network tests** trước khi chấp thuận đúng final IPA. **FAIL và UNKNOWN của hard gate phải chặn phát hành**, vì một sai lệch như unauthorized GPS upload hoặc SDK tracking khi ATT denied không trở nên chấp nhận được khi 99% test khác PASS.

**Điểm cần nhớ:** **Đừng chỉ hỏi “manifest có hợp lệ không?”; hãy hỏi “ứng dụng và từng SDK có thực sự thu thập, sử dụng và chia sẻ dữ liệu đúng điều đã khai, đúng approved reason, đúng quyền người dùng và đúng bản phát hành đang ký hay không?”** Đó là tiêu chuẩn giúp một quy trình iOS Release vừa đáng tin, vừa tôn trọng quyền riêng tư và dữ liệu ngoại tuyến của người dùng.








