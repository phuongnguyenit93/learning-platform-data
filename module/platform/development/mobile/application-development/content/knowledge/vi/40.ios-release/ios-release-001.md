# Chuẩn bị archive và bản ký phù hợp kênh App Store

## 1. “Build chạy trên iPhone” chưa đồng nghĩa “đã sẵn sàng phát hành lên App Store”

Một ứng dụng iOS có thể chạy tốt khi lập trình viên bấm **Run** trong Xcode, nhưng việc **Archive**, ký bằng danh tính phân phối và đưa lên **App Store Connect** lại thất bại: sai Team, bundle identifier, provisioning profile, entitlements, build number, deployment target, SDK upload requirement hoặc thiếu mục đích sử dụng quyền. Một binary ký đúng cũng chưa chắc chạy đúng trên **TestFlight/App Store** vì endpoint, Push Notifications, Keychain, StoreKit sandbox, tối ưu compiler, symbols và chuỗi phân phối có thể khác developer build.

Bài **“Chuẩn bị archive và bản ký phù hợp kênh App Store”** thuộc chương **“Phát hành iOS”** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Trọng tâm ở đây là **quy trình archive–sign–validate–distribute iOS**. Với ứng dụng cross-platform xuất IPA, chính công đoạn Xcode signing/export/Apple review vẫn áp dụng; không thể thay bằng việc test bản Android.

### 1.1. Các kết luận thường sai

- “`xcodebuild build` thành công” **không** chứng minh `.xcarchive` có thể xuất IPA App Store.
- “Tệp có đuôi `.ipa`” **không** chứng minh certificate, Team ID, bundle ID và entitlements phù hợp với App Store Connect.
- “`codesign --verify` PASS” chứng minh chữ ký có thể xác minh trong ngữ cảnh kiểm, **không** thay App Store Connect validation, App Review hoặc backend tenant authorization.
- “Đã upload build” **không** có nghĩa build đã được xử lý, được cấp cho TestFlight testers hay được khách hàng tải.
- “TestFlight chạy tốt” hỗ trợ nhưng **không** chứng minh bản production StoreKit/APNs/account provisioning hoàn toàn giống môi trường beta.
- “App được ký đúng” **không** ngăn dữ liệu ngoại tuyến mất khi migration hoặc tài khoản B thấy chứng từ của A.
- “Có cùng Git SHA” **không** đồng nghĩa IPA giống nhau nếu Xcode version, build settings, provisioning, compiler hay quá trình export khác.
- “Đã ký Release” **không** cho quyền lộ App Store Connect private API key trong một PR job chưa được tin cậy.

### 1.2. Mục tiêu đầu ra

Sau bài, người học có thể giải thích và thực hiện theo quy trình dự án thật:

1. Chọn **scheme, configuration Release và destination generic iOS device**, không nhầm simulator build với archive phân phối.
2. Kiểm `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion`, `IPHONEOS_DEPLOYMENT_TARGET` và SDK/Xcode policy.
3. Phân biệt Apple **Team ID/App ID, signing certificate/private key, provisioning profile và signed entitlements**.
4. Chọn **App Store Connect**, **TestFlight Internal Only**, **Release Testing/Ad Hoc**, **Debugging** hay **Enterprise** theo mục đích; không lấy một IPA cho mọi kênh.
5. Sử dụng Xcode Organizer và `xcodebuild archive/-exportArchive`, kiểm IPA/`.xcarchive` và nested code đúng chặng.
6. Đọc `codesign` metadata, provisioning/capability và hash artifact; lưu `dSYM` khớp Mach-O UUID.
7. Hiểu **App Store Connect có thể ký lại binary** trước khi phân phối: upload IPA hash/certificate khác bản người dùng nhận.
8. Kiểm privacy manifests, required-reason APIs, usage descriptions, SDK signatures và export compliance phù hợp.
9. Thiết kế **protected CI signing** và immutable release manifest, phân biệt upload success, processing, review, publish.
10. Test offline proof, auth, tenant A/B, idempotent outbox và migration khi nâng build iOS theo kênh phát hành thật.

## 2. Fixture Delivery iOS: một release có dữ kiện để đối chiếu

**Delivery** là ứng dụng giao hàng giả định. Tất cả số liệu, tên tài khoản, bundle và URLs dưới đây là **fixture giảng dạy**, không phải app đã được phát hành:

| Thành phần | Developer build | Candidate App Store Connect |
| --- | --- | --- |
| Xcode target/scheme | `Delivery` / `Delivery-Dev` (giả định) | `Delivery` / shared scheme `Delivery` |
| Build configuration | Debug | Release |
| Bundle identifier | `com.example.delivery.dev` | `com.example.delivery` |
| Team ID | `DEMO123456` giả định | `DEMO123456` giả định |
| App ID | `DEMO123456.com.example.delivery.dev` | `DEMO123456.com.example.delivery` |
| Version hiển thị | `2.4.1-dev` ở UI riêng | `CFBundleShortVersionString=2.4.1` |
| Build | `421` (không phải production identity) | `CFBundleVersion=421` |
| App hiện đang cài trên máy production test | — | `2.4.0 (420)` |
| Deployment target | iOS 17 (fixture) | iOS 17 (fixture) |
| Build SDK/toolchain | Xcode developer đã kiểm | **Xcode 26+ / iOS 26 SDK+** phù hợp chính sách upload 2026 |
| Backend | `https://staging-api.example.invalid` | `https://api.example.invalid` |
| Signing | Development signing | Distribution/App Store Connect workflow |
| Kênh | Xcode/dev device | TestFlight → App Review → App Store |
| Dữ liệu kiểm thử | Synthetic | Synthetic, không dùng ảnh hoặc token thật |

Tên miền `example.invalid` **cố ý không hoạt động**, không phải production URLs. `DEMO123456` không phải Apple Team thật, các số 420/421 được chọn làm **nhãn build string tăng** để kiểm tư duy, không được dùng giả định iOS và Android có cùng build counter. **`CFBundleShortVersionString` khi phát hành phải dùng định dạng phiên bản được Apple chấp nhận**; đừng nhét suffix `-dev` vào trường này chỉ vì UI debug hiển thị “dev”.

### 2.1. Bất biến dữ liệu Delivery xuyên bản 420→421

- Nhân viên **A** thuộc `org-1` được phép xử lý **order73**, đã lưu chứng từ `proof-73` dung lượng **18 MiB = 18.874.368 byte** ngoại tuyến, metadata `op-73`.
- Nhân viên **B** thuộc `org-2` chỉ có **order91**; khi A logout rồi B login, UI B **không** được hiển thị chứng từ/thumbnail/cache của A dù callback ảnh đến muộn.
- Backend **B GET /orders/73** phải trả **403** theo authorization dù app là IPA ký chính thức và không bị sửa.
- Nếu server đã commit `op-73` nhưng ACK mất, app retry cùng immutable operation ID thì server tạo **tối đa một receipt `BB-73`**. Không nhầm “một side effect” với “chỉ gửi một HTTP request”.
- Update từ build420→421 cần giữ file private, hash, owner, DB outbox và key access, không tự xóa staged proof vì certificate/profile đổi hay migration gặp lỗi.
- Nhánh “App Store chưa có build mới”, “iOS 17 không hỗ trợ binary mới” và “người dùng offline” là **các tình huống độc lập** khi được nhắc đến; không cộng sự kiện giữa các nhánh.

**Không có PRACTICE_CONTEXT được Prime gửi** trong lượt này. Fixture trên được cung cấp đầy đủ cho bài thực hành cuối bài; mọi phép tính sẽ nêu chính xác đơn vị.

## 3. Ba artifact phải phân biệt: archive, IPA và bản được Apple phân phối

Quy trình iOS phát hành không chỉ có “Build → IPA”:

~~~mermaid
flowchart LR
 A["Source SHA + pinned Xcode/SDK"]
 B["Shared scheme, Release, generic iOS Device"]
 C[".xcarchive with Delivery.app + dSYMs"]
 D["Signing/export/validation (App Store Connect)"]
 E["Exported IPA / uploaded build"]
 F["App Store Connect processing"]
 G["TestFlight or App Review"]
 H["Store-distributed app re-signed by Apple"]
 I["Physical iPhone installed/update tests"]
 A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

| Artifact/chặng | Thứ chứa | Dùng làm gì | Không suy |
| --- | --- | --- | --- |
| `.xcarchive` | `Products/Applications/Delivery.app`, dSYM, metadata, đôi khi BCSymbolMaps theo toolchain | Tài sản gốc của release candidate, symbolication, export | Đã được upload/App Review duyệt |
| Exported `.ipa` | ZIP chứa `Payload/Delivery.app` và assets theo export option | Upload/delivery theo đúng kênh hoặc test phân phối | Tự cài hợp lệ lên mọi iPhone |
| App Store Connect build | Binary đã upload, metadata và processing state | TestFlight groups, chọn build để submit | Người dùng đã tải |
| TestFlight-installed binary | App do Apple xử lý/phân phối cho testers | Beta test trên thiết bị thật | Chính thức approved production |
| App Store-installed app | Binary Apple phân phối và tin cậy theo store rules | Khách hàng tải/cập nhật | API backend cho phép mọi operation |

[Apple: Distributing your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases) xác nhận archive được tạo trước, sau đó tùy chọn phương thức phân phối; App Store Connect xác minh và **ký lại** app cho TestFlight/App Store theo [Apple: Latest code signature](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format). Vì vậy **không bắt certificate/hash của archive, IPA và app store-installed giống nhau**. Phải có **chuỗi provenance** chứng minh chúng xuất phát từ cùng release candidate đã phê duyệt.

### 3.1. Bẫy “đã cài IPA” và “đã thử App Store”

Một exported IPA kiểu Ad Hoc/Release Testing có thể cài trên **thiết bị đã đăng ký** theo profile, còn IPA TestFlight/App Store đi qua Apple distribution. Nếu kỹ sư cài Ad Hoc IPA và nói “ứng dụng trên App Store sẽ giống hệt”, các vấn đề environment/capabilities/Apple processing vẫn chưa được kiểm. Test ở **kênh thực sẽ phát hành**, ghi installer, team, bundle ID, build và device OS.

## 4. Xcode project phải chuẩn bị gì trước khi chọn Archive?

Trong Xcode, rà từng **target** và **extension**, không chỉ tên project. Apple yêu cầu app record trong App Store Connect có **bundle ID khớp**, version/build string, icon và launch screen, và các usage descriptions nếu truy cập tài nguyên bảo vệ. [Apple: Preparing for distribution](https://developer.apple.com/documentation/xcode/preparing-your-app-for-distribution).

### 4.1. Các trường Identity có ràng buộc độc lập

| Thuộc tính | Ví dụ release Delivery | Lỗi nếu sai |
| --- | --- | --- |
| `PRODUCT_BUNDLE_IDENTIFIER` | `com.example.delivery` | Upload vào app record khác hoặc không là cùng app |
| `CFBundleShortVersionString` | `2.4.1` | Không khớp version record App Store Connect |
| `CFBundleVersion` | `421` | Trùng build number/chưa tăng theo policy khi upload lại |
| `DEVELOPMENT_TEAM` | `DEMO123456` fixture | Certificate/profile/entitlement team mismatch |
| `IPHONEOS_DEPLOYMENT_TARGET` | iOS 17 (fixture) | Không cài được trên thiết bị dưới target |
| `SDKROOT`/toolchain | iPhoneOS SDK từ Xcode 26+ | Không đáp ứng upload SDK requirement hiện hành |
| `SUPPORTED_PLATFORMS` | `iphoneos` cho device | Archive sai platform/simulator artifact |
| `ASSETCATALOG_COMPILER_APPICON_NAME` | Icon `AppIcon` | Missing app icon/asset errors |
| `INFOPLIST_KEY_*` hoặc plist | Camera/Photo access usage strings | Prompt sai/crash khi truy cập resource |
| `CODE_SIGN_ENTITLEMENTS` | `Delivery.entitlements` | Capabilities không khớp signed artifact |

`CFBundleShortVersionString` và `CFBundleVersion` có quan hệ nhưng **không hoán đổi**. Theo [Apple: Preparing for distribution](https://developer.apple.com/documentation/xcode/preparing-your-app-for-distribution), Xcode có tùy chọn **Manage version and build number** khi export/upload, nên số build **trong archive** và **số được Apple nhận sau processing** cần có evidence thực; không cố mặc định chúng không bao giờ bị tự điều chỉnh. Khi muốn reproducible build identity, chọn policy quản lý build number và test upload result.

### 4.2. “Minimum OS” khác “SDK build”

- **Deployment target iOS17**: app chủ động yêu cầu thiết bị iOS17+ để cài; không phải Apple nói app bắt buộc target iOS17.
- **Build SDK iOS26**: dùng headers/frameworks của SDK Xcode26; không có nghĩa app **chỉ chạy iOS26**. Code gọi API mới phải dùng availability checks nếu support iOS17.
- **Apple submission minimum**: từ **28/04/2026**, App Store Connect yêu cầu apps upload được build bằng **Xcode26+ dùng SDK26 tương ứng**. <https://developer.apple.com/support/upcoming-requirements/requirement-20260428a>.
- **Minimum supported iOS for uploaded apps**: từ **09/09/2026**, Apple yêu cầu app iOS/iPadOS upload target **iOS13 trở lên**. <https://developer.apple.com/support/upcoming-requirements/>.
- Thời điểm bài viết **15/12/2026**: hai mốc trên đã có hiệu lực, không coi là deadline tương lai. **Kiểm lại chính sách tại thời điểm nộp** vì Apple có thể tiếp tục tăng.

### 4.3. Cập nhật một app đã có người dùng

Nếu trước đó App Store app dùng `com.example.delivery`, đổi bundle ID thành `com.example.delivery2` **thường tạo app identity khác**, không update-in-place và có thể làm mất đường truy cập data sandbox cũ. Giữ bundle ID/Team/Keychain groups trong kế hoạch nâng cấp hoặc xây quy trình transfer/legacy migration có kiểm quyền. App icon và tên hiển thị **không** chứng minh app identity liên tục.

## 5. Scheme và Build configuration: Archive phải chọn đúng nhánh Release

Một shared scheme `Delivery` có hành động Run, Test, Profile, Analyze và Archive; mỗi action có thể dùng **configuration khác**. Phải kiểm riêng trong **Edit Scheme → Archive → Build Configuration**. `Run=Debug` hoàn toàn không cản `Archive=Release`, và một scheme tên “Release” cũng có thể bị cấu hình Archive=Debug nếu người tạo nhầm.

### 5.1. Bảng điều tra khác biệt

| Yếu tố | Run Debug trên device | Archive Release cho Store |
| --- | --- | --- |
| Scheme action | Run | Archive |
| `SWIFT_OPTIMIZATION_LEVEL` | Thường `-Onone` | Thường `-O` hoặc option tối ưu tương ứng |
| `DEBUG_INFORMATION_FORMAT` | Debug symbols | `DWARF with dSYM File` theo yêu cầu diagnostics |
| Code signing | Apple Development / dev profile | Distribution/Store signing workflow |
| Backend | Staging | Production (theo config được phê duyệt) |
| App bundle | Debug-signed `.app` | `.app` trong `.xcarchive` |
| App extensions/frameworks | Debug nested code | Release nested code signed/validated |
| Capabilities | Dev APNs/Keychain group tùy config | Production entitlements, Associated Domains đúng |
| Simulator | Có thể chạy | **Không** dùng simulator archive để thay store device archive |
| Telemetry | Verbose synthetic | Redacted, sampled, release crash symbols |
| Release permission copy | Có thể thử dev alerts | Privacy Info.plist strings và camera/Photo Picker access đúng |

**Không lấy `#if DEBUG` làm security boundary**: nếu debug-only endpoint/server không kiểm quyền, có thể bị client sửa/call trực tiếp. Production Release phải chứng minh auth/token/tenant server logic độc lập compile flags.

### 5.2. Kiểm scheme khi chạy CI

Với CI `xcodebuild -scheme Delivery`, scheme cần được **shared** và commit `xcshareddata/xcschemes/Delivery.xcscheme` nếu project không sử dụng automated scheme management. Kiểm `-workspace` hay `-project` tương ứng; nếu project dùng SwiftPM/CocoaPods/XCFramework, phải xử lý dependencies trước khi archive. **Không đổi signing Team ID hoặc scheme name tùy ý chỉ để lệnh thoát lỗi**.

## 6. Chứng chỉ, khóa riêng, App ID, profile và entitlements không phải một “file ký”

### 6.1. Năm lớp danh tính iOS

1. **Apple Developer Team ID**: tổ chức đã đăng ký/được phép phát hành, thường xuất hiện trong code signature và App ID.
2. **App ID/bundle ID**: danh tính logical app và capabilities. Với fixture: `DEMO123456.com.example.delivery`.
3. **Apple Development/Distribution certificate**: public certificate gắn signing identity; **private key** tương ứng phải được bảo vệ/được ký trong keychain/cloud-managed flow.
4. **Provisioning profile** (khi cần theo phương thức): chứng minh mối liên hệ Team/App ID/certificate/entitlements và đôi khi device whitelist.
5. **Signed entitlements/code signature**: quyền hệ thống OS thực sự kiểm trên binary đã ký; source plist không phải bằng chứng cuối.

| Asset | Development/device debugging | App Store Connect/TestFlight | Lưu ý |
| --- | --- | --- | --- |
| Signing certificate | Apple Development | Apple Distribution/cloud-managed signing theo team | Không dùng dev identity giả production |
| Private key | Dev machine keychain | Protected release runner/cloud key manager | Không commit `.p12` vào Git |
| App ID | `com.example.delivery.dev` nếu dev package riêng | Explicit `com.example.delivery` trong Apple account | App record phải khớp |
| Provisioning profile | Development, thiết bị phù hợp | App Store Connect distribution hoặc Xcode tự quản lý | Không ad hoc UDID whitelist cho App Store |
| Entitlements | Debug/provisioning capabilities | Release capabilities theo production policy | Keychain, Push, App Groups, Associated Domains |
| Certificate validity | Dev provisioning/expiry | Store upload signing and Apple processing | Không suy mọi app đã cài chết khi local cert hết hạn |
| Store authorization | Không cần App Store release role để build dev nếu đã cấu hình | Account permissions, app record và review | Certificate alone không cấp quyền submit |

[Apple: App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile) nêu **explicit App ID** và distribution certificate; Xcode có thể tự quản lý distribution provisioning profiles khi chọn automatic signing. Với Xcode hiện hành, **cloud-managed signing certificates** cũng được dùng khi cấu hình/ủy quyền phù hợp. Không áp một script cũ yêu cầu có `.p12` cục bộ cho **mọi** workflow.

### 6.2. Chữ ký hợp lệ không đồng nghĩa app là an toàn

Theo [Apple: Using latest signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format), signature giúp kiểm code không bị thay đổi ngoài ý muốn, nhưng một SDK độc hại đã được link vào app **trước khi ký** vẫn có thể nằm trong một binary ký hợp lệ. Code signing không thay threat modeling, dependency review, backend auth, dữ liệu người dùng hay privacy compliance.

## 7. Chọn đúng kênh: App Store Connect, TestFlight Internal Only, Release Testing và Enterprise

Tên phương thức trong Xcode Organizer có thể thay theo **phiên bản Xcode**. Với Xcode hiện đại, các lựa chọn thường gặp theo [Apple: Distributing beta and release](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases):

| Mục đích | Lựa chọn Xcode/Apple | Ai được cài? | Điều cần kiểm |
| --- | --- | --- | --- |
| Gửi TestFlight và chuẩn bị App Review | **App Store Connect / TestFlight & App Store** | Testers được mời, sau đó khách hàng khi approved/released | App record, Team, bundle, distribution signing, processing |
| Chỉ kiểm nội bộ, không đưa ra external testing/review | **TestFlight Internal Only** | Nhóm internal testers đủ quyền | Build “internal” không thể được dùng submit external/App Store |
| Cài bản gần giống phát hành trên thiết bị đã đăng ký | **Release Testing** | Thiết bị được team đăng ký/được cho phép | Distribution profile, signing, capabilities, không thay TestFlight |
| Gỡ lỗi trực tiếp trên thiết bị được phép | **Debugging** | Developer/lab devices được đăng ký | Dev signing, test entitlements, không là Store production |
| Phân phối trong tổ chức Enterprise Program | **Enterprise** | Nhân viên/thiết bị tổ chức theo điều kiện chương trình | Certificate/profile/MDM policy, không là lối vượt App Review |
| macOS trực tiếp ngoài App Store | **Direct Distribution** | Người dùng macOS theo Developer ID/notarization | **Không áp dụng** cho IPA iOS App Store |

**Không chọn “Release Testing/Ad Hoc” rồi tự cho rằng IPA đó là file App Store đã được duyệt.** Kênh đó có thể phù hợp để test trước nhưng store pipeline vẫn là bước riêng. [Apple: Distributing apps to development devices](https://developer.apple.com/documentation/xcode/distributing-apps-to-your-development-devices) mô tả Release Testing/Debugging export trên thiết bị đã đăng ký. Bản TestFlight có quá trình Apple processing và re-signing riêng.

### 7.1. Giới hạn quan trọng của TestFlight Internal Only

Apple cho phép upload build dưới nhãn **TestFlight Internal Only** để hạn chế nội bộ; theo [TestFlight internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/), build được đánh dấu internal-only **chỉ được đưa vào internal groups**, **không** được submit cho external testing hoặc khách hàng. Vì vậy nếu định submit bản build cuối đến App Review, chọn **App Store Connect** thường phù hợp; đừng tạo nhầm internal-only rồi yêu cầu “đẩy lên production” bằng thay tên group.

### 7.2. Bẫy automatic updates

- App upload thành công lên App Store Connect chưa thành bản có thể cài; cần processing và nhóm/phát hành phù hợp.
- TestFlight build được phép thử tối đa **90 ngày** theo chính sách TestFlight hiện hành. [Apple: TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/).
- TestFlight external testing có thể cần **Beta App Review**, trong khi production submission dùng **App Review** theo workflow riêng.
- App Store rollout/phased automatic updates, region/OS/device eligibility có thể khiến người dùng chưa nhận build mới ngay khi approved.
- Build `421` cùng tên không cho phép “đè” build `420` bất kỳ kênh nào: app identity, signing distribution, App Store processing và install/update rules phải phù hợp.
- TestFlight IAP thường dùng sandbox transaction environment; phải test App Store production transaction và backend verification theo hợp đồng thực, không lấy TestFlight sandbox làm bằng chứng production commerce 100%.

## 8. Automatic signing hay manual signing: quyền kiểm soát khác nhau

**Automatic signing**: Xcode có thể quản lý App ID/provisioning và chọn certificate phù hợp theo Apple account/Team/role. **Manual signing**: tổ chức chọn signing identity/provisioning profile cụ thể, thường dành cho CI cần explicit governance. Cả hai đều có thể cho release phù hợp khi được cấu hình đúng; sự khác nhau ở **quyền và provenance của assets**, không phải một loại “an toàn” còn loại kia “không an toàn”.

### 8.1. Ưu tiên cho mỗi môi trường

| Môi trường | Cách quản lý | Ràng buộc |
| --- | --- | --- |
| Dev máy cá nhân | Automatic development signing | App/team đúng, dev profile, không có quyền upload production mặc định |
| CI PR từ fork | Build/test không cần production signing secrets; khi cần simulator test | Không đưa App Store Connect keys/cert private |
| Protected release runner | Automatic cloud-managed signing hoặc manual authorized cert/profile | Role/IAM và approvals, log signing identity |
| App Store Connect upload | Xcode Organizer/Transporter/authorized API workflow | App record, build processing, signing identity match |
| Release testing on registered devices | Profile/eligible device list theo method | Không dùng IPA này để giả App Store build |
| Enterprise/MDM | Enterprise policy và ký đúng kênh | Không để enterprise signing bypass Apple distribution rules |

### 8.2. Kiểm trước khi dùng automatic signing trong CI

- Apple Developer Team được chọn đúng; app record/bundle ID có quyền.
- Account/CI role đủ tạo hoặc dùng signing assets, nhưng **không cấp Account Holder cho mọi build job**.
- Nếu dùng cloud-managed signing, làm rõ truy cập, audit và cách revoke/rotate thay vì sao chép `.p12` ra disk.
- Nếu dùng manual profile, kiểm `UUID, TeamIdentifier, application-identifier, Entitlements, ExpirationDate` và certificate liên kết phù hợp channel.
- Apple App Store Connect API key `.p8` có thể dùng upload automation nhưng **không phải code-signing private key**; giữ hai loại bí mật tách biệt.
- Một file `.cer` public không thay private key; `.p12` có thể chứa private key, phải được coi là secret.
- Không copy `.mobileprovision` từ email/Slack không tin cậy rồi cho là chính thức, cần xác minh Team/App ID/authority.

## 9. Entitlements và nested code: bản ký chính thức có đúng quyền không?

iOS cấp nhiều năng lực qua **signed entitlements** và provisioning/App ID settings. Một file `Delivery.entitlements` trong source code chỉ là **ý định cấu hình**; kết quả sau archive/export và signing mới phản ánh capability mà OS kiểm.

### 9.1. Các entitlement cần review cho Delivery

| Năng lực | Signing/capability | Lỗi release-only cần test |
| --- | --- | --- |
| Push Notifications | `aps-environment` và App ID capability | APNs environment/provider setup token không nhận push |
| Keychain | `keychain-access-groups` và Team/App ID prefix | Build421 không truy cập token/crypto key đã lưu ở build420 |
| App Groups | `com.apple.security.application-groups` (theo capability) | Extension lộ A proof sang B hoặc container không truy cập được |
| Universal Links | `com.apple.developer.associated-domains` | Link không mở đúng production bundle/domain |
| Sign in with Apple | Capability/app identity | Redirect/service ID khác Team, account mapping fail |
| Background Modes | `UIBackgroundModes` trong Info.plist; một số capabilities riêng | Background URLSession không resume đúng |
| App Attest | App identity/attestation environment | Backend nhận sai environment/challenge |
| App Clip/widget/share extension | Each extension bundle/signing/profile | Nested code invalid hoặc extension entitlement mismatch |

**Đừng suy** `UIBackgroundModes` là một entitlement cryptographic giống `keychain-access-groups`; nó nằm trong Info.plist với OS capabilities/permissions liên quan. Không tự thêm entitlement không được App ID/profile cho phép để “bật” chức năng. Xcode Organizer/codesign phải được kiểm đúng version.

### 9.2. Mẫu entitlement fixture (không dùng nguyên xi)

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>aps-environment</key>
  <string>production</string>
  <key>keychain-access-groups</key>
  <array>
    <string>DEMO123456.com.example.delivery</string>
  </array>
  <key>com.apple.developer.associated-domains</key>
  <array>
    <string>applinks:delivery.example.invalid</string>
  </array>
</dict>
</plist>
~~~

Chỉ là XML minh họa các **khóa có thật** và **giá trị fixture**; không chứng minh provisioning profile/capability đã được cấp. `aps-environment` có thể do Xcode tự điều khiển theo signing mode. Nếu muốn Push/App Groups/Keychain production, cần chỉnh Apple Developer portal/Signing & Capabilities và xác minh **signed entitlements sau export**.

### 9.3. App extensions và frameworks phải có chữ ký phù hợp

Một archive Delivery có thể chứa:
- `Delivery.app` host;
- `PlugIns/DeliveryShare.appex`, `PlugIns/DeliveryWidget.appex`;
- `Frameworks/ProofCodec.framework`;
- assets/metadata phù hợp.

Không sửa embedded framework/extension sau khi host app được ký. Với iOS 15+ và các hệ sinh thái hiện đại, signature định dạng **DER entitlements** và nested signed code quan trọng; [Apple: Latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format) hướng dẫn kiểm code signature mới. **Không dùng `codesign --deep --force` để ký đè đại trà** thay việc thiết lập đúng signing từng target.

## 10. Info.plist, quyền hệ thống và dữ liệu cá nhân trước App Store Review

App Review và OS yêu cầu các usage-description strings khi code truy cập tài nguyên bảo vệ. Không lấy việc debug đã grant permission trên thiết bị của developer thành chứng cứ user mới sẽ thấy prompt đúng.

### 10.1. Permission copy (trích đoạn fixture)

~~~xml
<!-- Các phần tử bên trong Info.plist <dict>, không là plist đủ -->
<key>NSCameraUsageDescription</key>
<string>Chụp ảnh chứng từ giao hàng để xác nhận đơn.</string>
<key>NSPhotoLibraryUsageDescription</key>
<string>Chọn ảnh chứng từ từ thư viện khi bạn yêu cầu.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Hiển thị vị trí đơn đang giao khi bạn bật tính năng bản đồ.</string>
~~~

Các strings chỉ cần/được sử dụng theo **API thực mà app gọi**. Dùng Photos Picker API phù hợp có thể **không cần xin toàn bộ quyền thư viện** chỉ để chọn ảnh; đừng thêm quyền privacy không dùng. Với Location, phân biệt foreground/background, approximate/precise và hệ quả privacy. Với Camera, test user deny/revoke; đừng cố chuyển hướng sang photo library không được phép hoặc làm mất form đã nhập.

### 10.2. Các trường ngoài Privacy

- App icon (asset catalog hoặc Icon Composer tùy Xcode), launch screen, display name, localized strings.
- `UIBackgroundModes` cần đúng use case đã được Apple hỗ trợ; không bật `audio` giả để giữ upload chạy vô hạn.
- Supported orientations/iPad scenes/multiwindow lifecycle, UIScene/app lifecycle tests.
- URL schemes/Universal Links/App Groups and Keychain group continuity.
- ATS/TLS: không dùng `NSAppTransportSecurity/NSAllowsArbitraryLoads=true` trong release chỉ vì staging test. Apple có cơ chế exceptions trong use cases đặc biệt nhưng cần rationale.
- Truy cập dữ liệu local/private: App backup/file protection, không giữ proof 18 MiB chỉ trong temporary cache có thể bị OS xóa.
- Third-party SDK permissions/SDK privacy declarations cũng phải review; bundle cuối chứa những gì quan trọng hơn source plist.

### 10.3. App Store metadata không nằm trong IPA

Ở App Store Connect còn cần metadata về app: tên, version, screenshots, privacy details, age rating, review notes, demo account nếu reviewer cần, content/legal/distribution regions và các yêu cầu bổ sung theo loại sản phẩm. Chữ ký IPA **không** điền chúng. Khi reviewer cần kiểm chức năng đăng nhập Delivery, cung cấp **tài khoản demo có dữ liệu synthetic** và chỉ những quyền cần thiết; không gửi credential production hoặc chứng từ khách hàng thật.

## 11. Privacy manifest, required-reason APIs, SDK signatures và export compliance

**Privacy manifest** `PrivacyInfo.xcprivacy` có thể nằm trong app hoặc SDK; nội dung mô tả dữ liệu thu thập/tracking và **required-reason API** được dùng. Apple quy định các **SDK phổ biến** nhất định phải có privacy manifest và chữ ký khi được tích hợp theo điều kiện. [Apple: Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/) và [Apple: Adding a privacy manifest](https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk).

### 11.1. Tối thiểu cần biết

| Lĩnh vực | Phải xác minh | Không nên kết luận |
| --- | --- | --- |
| `PrivacyInfo.xcprivacy` | File tồn tại nếu yêu cầu, keys/values theo schema, nằm đúng bundle target | “Có file là đã privacy compliant” |
| Required-reason APIs | Mỗi category/reason khai báo hợp lệ khớp behavior SDK/app | Cứ thêm mọi reason là đúng |
| Listed third-party SDKs | SDK version, privacy manifest và signatures khi policy áp dụng | Chỉ module chính cần kiểm, transitive SDK vô can |
| App Privacy “nutrition labels” | Data collected/tracking và third-party SDK practices | Từ Info.plist tự sinh đầy đủ privacy disclosure |
| ATT khi có tracking | Consent flow/phân biệt nontracking | SDK quảng cáo sẽ tự tuân mọi quy tắc |
| Encryption/export compliance | Mô tả mã hóa đã sử dụng, khai báo tài liệu nếu thuộc diện yêu cầu | “Dùng TLS là luôn miễn mọi khai báo” |
| Subscription/IAP metadata | StoreKit/App Store Connect items, sandbox receipt tests | Code signature chứng minh commerce hợp lệ |
| Reviewer demo access | Credential synthetic, feature access và notes | Đưa production account/token thật |

Apple nêu **App Store Connect từ chối submissions có privacy manifest invalid** với keys hoặc values không mong đợi. Nếu privacy report có warning, cần phân tích và sửa tại app/SDK source; không chỉ xóa manifest để làm warning biến mất. Nên có SBOM/inventory third-party SDKs, giấy phép, đích mạng/PII retention và review trước khi archive.

### 11.2. Khác biệt beta và production khi app dùng StoreKit/APNs

- TestFlight cho IAP thử nghiệm qua sandbox; App Store production có transaction thực, server verification và entitlement handling riêng.
- APNs credentials/topic/environment phải khớp distribution; device token có thể thay và permission hiển thị thông báo khác registration token.
- App Attest/DeviceCheck hỗ trợ backend đánh giá integrity; **không** thay auth user/tenant data.
- Khi R8 không tồn tại trên iOS, Swift optimizer, link-time optimization, dead code stripping và framework linking vẫn có thể làm Release khác Debug. Không copy Android keep rules sang Swift.
- Release phải test privacy prompts với device/user chưa cấp permission, không lấy simulator/cached permission làm đủ bằng chứng.

## 12. Tạo `.xcarchive` bằng Xcode Organizer đúng scheme/destination

Quy trình trực quan từ tài liệu Apple [Xcode distribution](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases):

1. Mở đúng workspace/project, chọn **shared scheme `Delivery`** và configuration Archive=**Release**.
2. Kiểm target **Generic iOS Device/Any iOS Device (arm64)** hoặc destination tương ứng của Xcode, không chọn một iOS Simulator như artifact distribution.
3. Chọn **Product → Archive**. Xcode tạo archive rồi mở **Organizer → Archives**.
4. Chọn archive theo đúng source SHA/build/time/Team, không tin “latest archive” vô điều kiện.
5. Kiểm app metadata và signing, dSYMs trong archive, nested targets, release backend flags.
6. **Validate App** trước khi upload nếu workflow có; Xcode làm initial automated validation nhưng chưa App Review.
7. Chọn **Distribute App → App Store Connect**, hoặc đúng phương thức khác như **TestFlight Internal Only** khi **thực sự chỉ cần internal**.
8. Chọn automatic/manual signing theo governance, review certificate/profile and export options, upload hoặc export IPA.
9. Theo dõi **App Store Connect processing** và upload logs; sửa lỗi nếu processing rejected.
10. Sau TestFlight/Review mới đánh giá release được công bố; không nói “đã có trên Store” từ trạng thái upload.

### 12.1. Archive chứa gì?

~~~text
Delivery-421.xcarchive/
  Info.plist
  Products/
    Applications/
      Delivery.app/
        Info.plist
        Delivery                  # Mach-O app executable
        Frameworks/...
        PlugIns/...
        _CodeSignature/...
  dSYMs/
    Delivery.app.dSYM/...
    ProofCodec.framework.dSYM/... # nếu có
~~~

Cấu trúc trên là **minh họa**, không phải cam kết mọi archive chứa đúng mọi file (extensions, frameworks, symbols phụ thuộc app). Vì `.xcarchive` chứa diagnostics gắn binary cụ thể, cần giữ retention policy cho dSYMs và mapping từ `build=421`/Git SHA sang archive khi xử lý crash. Không xóa archive ngay khi upload thành công rồi hy vọng tái build cùng SHA tạo symbols giống hệt.

## 13. CLI `xcodebuild archive` trong protected macOS runner

Xcode hỗ trợ archive bằng `xcodebuild` trên **macOS có Xcode/iPhoneOS SDK**, không thể thực sự build bằng PowerShell trên Windows chỉ vì một bài Markdown có shell script. Runner phải pin Xcode, SwiftPM/CocoaPods dependencies, simulator runtimes cho tests nếu dùng và toolchain output cho provenance.

### 13.1. Lệnh archive minh họa

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Ví dụ: dự án Delivery.xcworkspace đã có, shared scheme
# Delivery, Release config, signing authority do CI cấp.
# Không chạy trong tác vụ viết bài và KHÔNG chứa secret.
xcodebuild -version
xcodebuild -showsdks

# Xác định scheme/config trước khi archive:
xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Release \
  -showBuildSettings > "release-build-settings.txt"

# Trên protected macOS runner đã có Apple Team/signing.
xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "artifacts/Delivery-421.xcarchive" \
  archive
~~~

Lệnh trên **không tạo được archive** khi workspace/scheme không tồn tại, signing certificate/profile thiếu hoặc project dùng `Delivery.xcodeproj` thay vì workspace. Nó là tài liệu thao tác, chưa chạy. Không upload toàn bộ `release-build-settings.txt` ra kênh công khai: một số build settings có thể chứa đường dẫn nhạy cảm, tokens injected hoặc signing metadata; **redact khi lưu evidence**.

### 13.2. Kiểm sau archive

- `Products/Applications/Delivery.app` tồn tại và chạy đúng bundle ID `com.example.delivery`, build `421`, version `2.4.1`.
- `Code Signing Identity` và Team ID của **actual app** phù hợp App Store profile, không dùng dev certificate sai kênh.
- `embedded framework`/`.appex` nếu có đều được ký, entitlements đúng target.
- Build chứa architecture/OS deployment target phù hợp, không phải `iphonesimulator` slice làm IPA Store.
- `dSYMs` tồn tại cho binaries có symbols được yêu cầu; từng Mach-O UUID trùng dSYM tương ứng.
- Kiểm Swift optimization và Release backend flags, no debug-only permissions/ATS exceptions/credentials.
- Lưu hash/archive metadata/source SHA và generated logs, nhưng không coi `ARCHIVE_SUCCEEDED` là `UPLOAD_ACCEPTED`.

### 13.3. Tại sao “generic iOS device” quan trọng?

Build iOS Simulator được biên dịch/chạy theo platform `iphonesimulator` với trust/runtime khác. Xcode 15+ có khả năng tạo archive cho simulator, nhưng **một simulator archive không thay archive device iPhoneOS để submit App Store**. Dùng `-destination "generic/platform=iOS"` cho target iOS thật; validate `SDKROOT/PLATFORM_NAME` trong final build. App có app extensions/watchOS/visionOS liên quan cần kiểm platform-specific targets/capabilities.

## 14. Export archive theo App Store Connect: chọn method từ Xcode đang chạy

Sau khi archive, Xcode Organizer có thể **upload thẳng** hoặc **Export** theo kênh. Với CI, `xcodebuild -exportArchive` cần một `ExportOptions.plist` đúng phiên bản Xcode và mục tiêu phân phối. **Không hardcode tên method từ blog cũ**: Xcode mới dùng tên như `app-store-connect` và `release-testing`, trong khi bản cũ dùng `app-store`/`ad-hoc`; kiểm chính xác output `xcodebuild -help`/Xcode Organizer trên runner được pin.

### 14.1. Lệnh export minh họa

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# ExportOptions.plist là file cấu hình có thật của project,
# tạo từ Xcode Organizer hoặc review theo xcodebuild -help.
# Không hứa một plist generic dùng cho mọi Team/channel.
xcodebuild -help > "xcodebuild-help.txt"

xcodebuild -exportArchive \
  -archivePath "artifacts/Delivery-421.xcarchive" \
  -exportOptionsPlist "ci/AppStoreExportOptions.plist" \
  -exportPath "artifacts/Delivery-421-export"

# Kiểm output thực, không mặc định export ra IPA khi
# method/destination đã yêu cầu upload trực tiếp.
find "artifacts/Delivery-421-export" -maxdepth 2 -type f
~~~

Trên một số export options `destination=upload`, Xcode tiến hành upload thay vì chỉ tạo IPA local; do đó câu “`xcodebuild -exportArchive` luôn sinh .ipa trên disk” là **sai**. Để kiểm IPA cuối, chủ động chọn export destination phù hợp **rồi** upload chính những bytes được approve. Nếu pipeline upload trực tiếp từ archive, approval/provenance phải liên kết **actual Xcode processing/export result** và App Store Connect build identifiers.

### 14.2. Plist minh họa cho một exported App Store package

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>method</key>
  <string>app-store-connect</string>
  <key>teamID</key>
  <string>DEMO123456</string>
  <key>signingStyle</key>
  <string>automatic</string>
  <key>destination</key>
  <string>export</string>
</dict>
</plist>
~~~

Đây là **cấu hình minh họa** và **Team ID giả**, các keys/allowed values phải được xác nhận bằng `xcodebuild -help` trên Xcode đang dùng và method có thể có ràng buộc riêng theo archive. Trường `signingStyle` có thể bị giới hạn bởi cách archive ban đầu được ký; với manual signing có thể cần `provisioningProfiles` mapping, certificate và quyền tương ứng. Không copy plist giả rồi tuyên bố đã upload thành công.

### 14.3. Metadata export đáng lưu

Apple có thể tạo `ExportOptions.plist`, `DistributionSummary.plist`, `Packaging.log`, `AppStoreInfo.plist` hoặc báo cáo App Thinning tùy method. [Apple: Archive export files](https://help.apple.com/xcode/mac/current/en.lproj/deva1f2ab5a2.html). Các file này giúp giải thích **archive→export IPA** và signer/entitlements; cần **redact secrets hoặc private workspace paths** khi đưa cho QA, không tự coi file log này là chứng cứ đã qua App Review.

## 15. Kiểm chữ ký, identity và entitlements bằng `codesign`

Trên macOS, `codesign` có thể hiển thị và xác minh chữ ký **một code object**. Đường dẫn đang kiểm quan trọng: `Delivery.app` trong archive **không** đồng nghĩa final exported IPA được ký giống hệt.

### 15.1. Verify app trong archive

~~~bash
#!/usr/bin/env bash
set -euo pipefail

APP="artifacts/Delivery-421.xcarchive/Products/Applications/Delivery.app"

# Signature verification: exit status quan trọng.
codesign --verify --strict --verbose=2 "$APP"

# Read signing metadata:
codesign -dv --verbose=4 "$APP" 2>&1

# Read signed entitlements (not source entitlement plist):
codesign -d --entitlements :- "$APP" 2>&1

# App identifier/version:
 /usr/libexec/PlistBuddy \
  -c "Print :CFBundleIdentifier" "$APP/Info.plist"
 /usr/libexec/PlistBuddy \
  -c "Print :CFBundleVersion" "$APP/Info.plist"
 /usr/libexec/PlistBuddy \
  -c "Print :CFBundleShortVersionString" "$APP/Info.plist"
~~~

Các dòng có khoảng trắng đầu lệnh shell vẫn chạy, nhưng trong CI nên format sạch và kiểm `exit code` của tất cả commands. `codesign -d` thường xuất metadata qua stderr; vì vậy chuyển hướng `2>&1` khi lấy log là có chủ đích. Không dùng output `codesign -dv` như token authorization backend hoặc dựa vào thông báo “satisfied” khi package/certificate nằm ngoài allowlist.

### 15.2. Verify exported IPA đúng cách

Sau khi export đúng mục đích, trên runner **giải nén an toàn** IPA từ nguồn tin cậy vào temporary directory rồi:
1. kiểm `Payload/Delivery.app` tồn tại, bundle ID/build/TeamIdentifier;
2. `codesign --verify --strict` main app và nested executable/framework/extension cần thiết;
3. đọc **signed entitlements**, so với expected capability set;
4. kiểm profile metadata nếu loại phân phối dùng `embedded.mobileprovision`;
5. tính **SHA-256 của chính IPA** cuối, lưu manifest immutable;
6. không sửa resource/frameworks/Info.plist **sau khi ký**;
7. với TestFlight/App Store, hiểu Apple **re-signs** app ở chặng phân phối.

Đối với archive từ nguồn chưa tin cậy, không giải nén bằng script có nguy cơ **ZIP path traversal**, không chạy nội dung IPA. Một lệnh `unzip`/`ditto` phải chạy trong thư mục tạm kiểm soát và có validation file entries phù hợp. Không dựa chỉ vào `codesign --deep --force`, vì tham số `--force` có thể ký đè thay vì chỉ xác minh; **không** dùng nó trong verify gate.

### 15.3. Xem provisioning profile (khi có)

~~~bash
#!/usr/bin/env bash
set -euo pipefail

PROFILE="Payload/Delivery.app/embedded.mobileprovision"
if test -f "$PROFILE"; then
  security cms -D -i "$PROFILE" > "profile-decoded.plist"
  /usr/libexec/PlistBuddy \
    -c "Print :TeamIdentifier" "profile-decoded.plist"
  /usr/libexec/PlistBuddy \
    -c "Print :ExpirationDate" "profile-decoded.plist"
else
  echo "No embedded profile: evaluate distribution method"
fi
~~~

Đoạn này không tự xác minh **full code signature**, Team role hoặc App Store approval. Trong profile, các trường `ProvisionedDevices`, `ProvisionsAllDevices` không xuất hiện ở mọi method; **absence** không tự chứng minh profile giả. Ở App Store installed artifact, provenance được Apple xử lý khác developer-export IPA; kiểm đúng loại đang phân tích.

## 16. dSYM, UUID và Release optimization: archive không được mất công cụ chẩn đoán

Swift/Objective-C Release compiler tối ưu code; crash stack trong production có thể chứa addresses cần **symbolication**. App Store Connect có thể nhận/upload symbols trong quá trình phân phối, nhưng **nhóm phát triển vẫn cần giữ dSYM theo exact binary**. [Apple: Building with debug information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information).

### 16.1. Tại sao cùng source mà dSYM không tương thích?

Một `Delivery.app` từ Xcode26 và một bản rebuild bằng Xcode khác có thể có **Mach-O UUID khác** dù cùng Git commit. Một `dSYM` chỉ khớp code image khi **UUID tương đồng**, không phải vì:
- cùng `CFBundleVersion=421`;
- cùng Team ID/certificate;
- cùng tên binary/file;
- cùng source revision mà flags/toolchain khác.

Do đó, lưu `Delivery.app.dSYM` và mọi nested framework/extension dSYMs theo archive và release manifest, đối chiếu `dwarfdump --uuid`.

### 16.2. Kiểm UUID minh họa

~~~bash
#!/usr/bin/env bash
set -euo pipefail

ARCHIVE="artifacts/Delivery-421.xcarchive"
BIN="$ARCHIVE/Products/Applications/Delivery.app/Delivery"
DSYM="$ARCHIVE/dSYMs/Delivery.app.dSYM"

xcrun dwarfdump --uuid "$BIN"
xcrun dwarfdump --uuid "$DSYM"

# CI phải parse UUIDs và assert chúng match cho từng
# binary architecture/image, không đọc hai lines rồi PASS.
# Duy trì evidence cho frameworks/extensions nếu có.
~~~

**App Store có thể reprocess binary**, và việc có symbols trong archive không đảm bảo mọi third-party binary đều có dSYM đầy đủ hoặc crash report đã symbolicated. Kiểm crash report với UUID thật và dSYM đúng build. Không upload dSYM vào public bucket có quyền truy cập tùy ý; symbols có thông tin code structure và cần retention/access controls.

### 16.3. Release-specific crash không nhất thiết do signing

- Swift optimizer/Whole Module Optimization/inlining khiến race hoặc undefined behavior lộ ra.
- Obj-C reflection/`NSClassFromString`/resource dynamic name hoạt động debug nhưng release packaging khác.
- Embedded XCFramework thiếu iOS device slice hoặc chứa simulator-only slice.
- Dynamic library rpath/install name sai trong exported IPA.
- JSON decoder/schema migration và dữ liệu offline không tương thích.
- Keychain/App Groups entitlement hoặc APNs environment đổi sau signing.
- Third-party SDK privacy manifest invalid, dù app unit tests PASS.
- Library compiled with bitcode cũ hoặc version/compiler ABI mismatch theo toolchain; xác minh actual Xcode/SDK support thay vì áp chỉ dẫn deprecated.

## 17. Upload App Store Connect: upload success khác processing và App Review

Theo [Apple: Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds), có thể upload bằng Xcode, Transporter hoặc các workflow được hỗ trợ và đủ quyền. App Store Connect gắn build vào **app record + version** theo bundle ID/version. File binary được Apple **xử lý** trước khi hiển thị; upload receipt không phải processing success.

### 17.1. Máy trạng thái phân phối

~~~mermaid
flowchart TD
 A["Archive candidate 421 verified"]
 B["Export/upload using App Store Connect method"]
 C{"Upload validation accepted?"}
 D["App Store Connect Processing"]
 E{"Processing complete?"}
 F["Select build for TestFlight testers"]
 G["Submit final build for App Review"]
 H{"App Review approved?"}
 I["Publish release / schedule / phased"]
 J["Monitor installed versions and feedback"]
 X["Correct signing/metadata, new upload/retry"]
 A --> B --> C
 C -->|No| X
 C -->|Yes| D --> E
 E -->|No| X
 E -->|Yes| F --> G --> H
 H -->|No| X
 H -->|Yes| I --> J
~~~

Đây là **dòng mô tả điển hình**, không có nghĩa mọi build TestFlight phải đi theo thứ tự F→G ngay hoặc mọi error buộc upload build mới; các thao tác retry/metadata fixes tùy App Store Connect state. Điều bất biến là **trạng thái phải được ghi đúng**.

### 17.2. Tách giai đoạn và chứng cứ

| Giai đoạn | Evidence tối thiểu | Không được tuyên bố |
| --- | --- | --- |
| `ARCHIVE_PASS` | Source SHA, scheme, Release config, `.xcarchive`, dSYM | Đã được App Store Connect nhận |
| `SIGNING_VALID` | Team/App ID, certificate/provisioning/entitlements, nested code | App Review đã chấp thuận |
| `EXPORT_PASS` | Export options, final IPA hash/log nếu export | IPA đã có trên App Store |
| `UPLOAD_ACCEPTED` | App Store Connect build/upload receipt | Processing thành công |
| `PROCESSING_COMPLETE` | Build visible/ready, warnings addressed | Testers đã cài |
| `TESTFLIGHT_AVAILABLE` | Assigned group/build và tester eligibility | Public production |
| `APP_REVIEW_APPROVED` | Review state for exact app version/build | Đã release theo region/time |
| `READY_FOR_SALE`/published | Store availability and storefront eligibility | Tất cả users đã nhận update |
| `INSTALLED_VERSION_VERIFIED` | Device/runtime bundle build actual | Server authorization tenant PASS |

### 17.3. Upload thông qua service credential

App Store Connect API key là credential có quyền và cần được bảo vệ, không nên hardcode `.p8` hoặc issuer/key IDs trong script công khai. Với automation có thể dùng Transporter/`xcodebuild`/App Store Connect API theo tài liệu từng phiên bản. Một **JWT để gọi App Store Connect** không phải certificate/private signing key của app; ngược lại, một `Apple Distribution .p12` không tự cấp quyền upload qua API nếu account thiếu role.

## 18. TestFlight và App Review: cần kiểm đúng bản build đã chọn

Theo [Apple: TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/):

- Internal testers có thể lên tới **100** App Store Connect users đủ quyền; external testers lên tới **10.000**, phụ thuộc invitations/groups/criteria.
- TestFlight builds có thời hạn tối đa **90 ngày** cho tester.
- External testing có thể cần **Beta App Review**; internal-only builds không dùng để submit external/public.
- TestFlight được Apple phân phối dưới dạng các app variants đã xử lý, thường khác Ad Hoc IPA export thủ công.
- Có feedback/crash/session data nhưng phụ thuộc consent/thiết bị và logs; không đủ chứng minh mọi user có trải nghiệm giống nhau.

### 18.1. Một release TestFlight có nghĩa với Delivery

1. Testers được cấp build `421` qua **App Store Connect** (không phải internal-only nếu chính build ấy sẽ đem review/public).
2. Device chạy bản `420` đã có `proof-73` staged của A trước khi update, không fresh install.
3. Test `421` qua TestFlight route phù hợp, kiểm `CFBundleVersion`/Team/Keychain group sau update.
4. Test A logout/B login, WorkManager **không có trên iOS**: ở iOS kiểm `URLSession` background tasks, `BGTaskScheduler` nếu áp dụng, file owner/session callbacks.
5. Backend synthetic B→73 trả 403, `op-73` ACK-loss retry tạo một `BB-73`.
6. Test notifications/APNs environment, Associated Domains, IAP sandbox (nếu app có), camera/Photo Picker và permission denial.
7. Kiểm crash diagnostics có đúng dSYM UUID; UI privacy/a11y/locale không bị đánh giá qua một thiết bị.
8. Có sign-off QA/backend/security/PM theo policy, sau đó chọn đúng **build TestFlight cuối** để submit App Review nếu phù hợp.

**Không mặc định một update TestFlight sang App Store luôn giữ mọi trạng thái Keychain/sandbox trong mọi hoàn cảnh**; test transfer channel trên thiết bị thật theo behavior/terms của Apple. Đừng khuyên uninstall app khi còn file unsynced mà chưa có recovery đã xác minh.

## 19. Khác biệt Debug–Release iOS: tối ưu, endpoint, entitlement và quyền hệ thống

Khi thay Run Debug bằng Archive Release, binary có thể thay đổi cả code path. Vì vậy `Debug simulator tests PASS` chỉ là một lớp của release readiness.

### 19.1. Bảng điều tra khác biệt

| Thành phần | Debug/device dev | Release/App Store Connect | Hậu quả |
| --- | --- | --- | --- |
| Swift optimization | `-Onone` thường gặp | `-O` hoặc tối ưu theo build settings | Timing, race, reflection, inlining |
| Swift compiler flags | `DEBUG` thường có | Không có `DEBUG` mặc định | Mock/tracing code không chạy |
| `PRODUCT_BUNDLE_IDENTIFIER` | `com.example.delivery.dev` | `com.example.delivery` | Keychain/App Links/auth redirect khác |
| Code signing | Development | Distribution/Store process | Profile/entitlements, install/update |
| APNs | Development provisioning | Production distribution | Token/topic/environment differences |
| Keychain groups | Prefix theo App ID/team | Production team/group | Token/encryption key migration issues |
| App Groups | Debug extensions | Release extensions/widgets | Shared container ownership |
| API base URL | Staging | Production HTTPS | Auth/schema/TLS changes |
| ATS trust | Dev exception có điều kiện | Production policy | `NSURLErrorDomain` release-only |
| StoreKit | Sandbox test | TestFlight sandbox, App Store production | Receipt/entitlement handling khác |
| Crash symbols | Xcode debugger | dSYM archive + UUID | Không symbolicate nếu mất archive |
| Compiler/linker | Debug architecture/profile | Device ARM64 optimized/signed | XCFramework architecture, ABI |
| Privacy manifests | có thể chưa QA | App Store validation required | Processing rejects invalid manifest |

### 19.2. Swift compile-time gates không phải authorization

~~~swift
import Foundation

struct DeliveryBuildEnvironment {
    let apiBaseURL: URL
    let enablesDeveloperTools: Bool
}

func currentEnvironment() -> DeliveryBuildEnvironment {
    #if DEBUG
    return DeliveryBuildEnvironment(
        apiBaseURL: URL(
            string: "https://staging-api.example.invalid"
        )!,
        enablesDeveloperTools: true
    )
    #else
    return DeliveryBuildEnvironment(
        apiBaseURL: URL(
            string: "https://api.example.invalid"
        )!,
        enablesDeveloperTools: false
    )
    #endif
}
~~~

**Đây là ví dụ fixture**, các domain là `example.invalid`. Một chuỗi endpoint trong client **không phải secret** và có thể bị đọc từ binary. Nhưng private server keys, bearer tokens và App Store Connect API credential không được nhúng. `#if DEBUG` chỉ điều khiển code path, không chứng minh backend sẽ từ chối user B nếu request order73.

### 19.3. Lỗi Release cần test thay vì vô hiệu hóa bảo vệ

- Swift optimized code làm data race latent xuất hiện; dùng concurrency correctness tests/Thread Sanitizer ở môi trường thích hợp, sau đó signed Release regression.
- `NSClassFromString`, Objective-C runtime selectors hoặc dynamic resources sai vì target/configuration khác.
- `XCFramework` không có iOS device slice hoặc embedded executable không ký đúng; simulator debug vẫn chạy.
- App dùng `NSAllowsArbitraryLoads` để staging HTTP rồi Release vẫn bật: security blocker, không xem là “fix nhanh”.
- Production OAuth redirect app scheme/Associated Domains mismatch vì bundle ID khác dev.
- Signed Keychain access group khác làm đọc token/crypto key thất bại; không tự xóa data/outbox khi gặp `errSecMissingEntitlement`.
- App Clip/share extension được App Store xử lý khác dev provisioning; kiểm nested code/entitlements.
- Background `URLSession` delegate event đến sau khi account switch, không được gửi data A trong session B.
- UI permission prompts trên device user mới khác máy dev đã được grant nhiều lần.

## 20. Archive và nâng cấp iOS 420→421 khi còn chứng từ 18 MiB

Code signing đúng cho một bản IPA **không tự đảm bảo dữ liệu cục bộ qua update**. Delivery cần đặc biệt bảo vệ `proof-73` đang chờ đồng bộ. Một lỗi migration từ DB schema cũ, File Protection/Keychain group thay hoặc session callback giữ tham chiếu account A có thể gây mất dữ liệu/cross-tenant leak.

### 20.1. State machine durable outbox

~~~mermaid
flowchart TD
 A["A/org-1 stages proof-73 (18 MiB)"]
 B["Commit private file/hash + op-73 durable record"]
 C["Background URLSession / upload"]
 D{"Server receipt BB-73 received?"}
 E["Mark ACKED; safe cleanup after verification"]
 F["PENDING/UNKNOWN; preserve op-73"]
 G["Signed app update 420→421"]
 H["Transactional DB/schema/keygroup migration"]
 I{"Authorized owner A active and session fresh?"}
 J["Reconcile op-73 with server"]
 K["No A proof visible/submitted in B session"]
 A --> B --> C --> D
 D -->|Yes| E
 D -->|No| F --> G --> H --> I
 I -->|Yes| J --> C
 I -->|No| K
~~~

Các trạng thái `PENDING/UNKNOWN/ACKED` là design đề xuất cho repository/outbox, **không** là enum tự có của URLSession/BGTaskScheduler. App phải stage file bền trong protected app container và dùng background upload theo OS APIs thích hợp. Không đưa chứng từ 18 MiB chỉ trong RAM hoặc temporary cache xóa bất kỳ lúc nào.

### 20.2. Bất biến cần test theo channel

| Khi | Assertion bắt buộc |
| --- | --- |
| Build420 trước archive/update | Private proof18MiB, checksum, owner A/org-1 và `op-73` có record durable |
| Apple processing / TestFlight install | Source build identity, distribution channel, bundle ID và Team match |
| Build421 lần đầu launch | DB migration hoàn tất hoặc recovery state; không destructive fallback |
| Thiết bị locked / file protected | Không mất file/key; retry khi protection class cho phép |
| App background/terminated | `URLSession` callbacks/reconciliation không bị giả guaranteed run |
| Server commit, ACK lost | Retry immutable `op-73`; đúng một receipt `BB-73` |
| A logout, B login | B không thấy proof thumbnail/cache A, server B→73=403 |
| Keychain group/profile mới | Có kế hoạch continuity/reauth, không tự reset outbox A |
| App Store build chưa khả dụng cho iOS17 | Recovery/support và bảo toàn local state |
| User uninstall để “cài lại” | **Không** hứa sandbox được giữ; cảnh báo khi còn unsynced data |

### 20.3. Migration không nên giả fallback destructive

Nếu Core Data/SQLite/SwiftData schema thay giữa build420 và421, test update từ **database có dữ liệu synthetic thật**, process kill trong migration, thiếu dung lượng và encryption key continuity. Trước khi client xóa staged files, cần receipt authoritative và owner policy. Không dùng `try? database.reset()` cho release migration lỗi. Nếu signed Keychain group thay, cần **kế hoạch re-auth/recovery có kiểm quyền**, không tự lưu raw chứng từ A ra public Files để “cứu dữ liệu”.

### 20.4. Dấu hiệu fake successful update

- Chỉ chạy release421 fresh install: không kiểm old→new migration.
- Chỉ chạy Dev IPA trên registered device: chưa kiểm Apple/TestFlight processing.
- Tài khoản A còn login nhưng không thử A→B switch: bỏ lỡ callback leak.
- Test upload khi có mạng, không chèn ACK loss: bỏ qua duplicate receipt.
- 18 MiB file được tạo trên disk nhưng metadata/owner/op ID thiếu: file “tồn tại” không đồng nghĩa outbox hồi phục được.
- User bấm App Store link rồi quay lại build420: **chưa nâng cấp**, không tự mở unsafe protocol.
- App Store app dùng certificate Apple re-signed khác local export: đúng pipeline không tự chứng minh migration; vẫn phải đo app state.

## 21. Swift: release readiness gate để tránh “có archive là GO”

Một pipeline nên nhận **evidence** từ Xcode/`codesign`/CI/test lab/App Store Connect, rồi đưa ra quyết định. Pure Swift dưới đây **không tạo chữ ký hoặc thực hiện App Review**, chỉ đánh giá chứng cứ đã được thu từ công cụ tin cậy.

### 21.1. Mô hình release candidate

~~~swift
import Foundation

struct IosReleaseEvidence {
    let bundleId: String
    let version: String
    let build: String
    let deploymentTargetMajor: Int
    let xcodeMajor: Int
    let sdkMajor: Int
    let releaseArchiveVerified: Bool
    let appStoreSigningValidated: Bool
    let signedEntitlementsValidated: Bool
    let privacyManifestValidated: Bool
    let symbolsUuidMatched: Bool
    let requiredDeviceTestsPassed: Bool
    let backendTenantIsolationPassed: Bool
    let immutableIpaDigest: String
    let approvedIpaDigest: String
}

enum ReleaseGate: Equatable {
    case readyForReview
    case blocked(String)
}

func evaluateDeliveryRelease(
    _ e: IosReleaseEvidence
) -> ReleaseGate {
    guard e.bundleId == "com.example.delivery" else {
        return .blocked("BUNDLE_ID")
    }
    guard e.version == "2.4.1",
          e.build == "421" else {
        return .blocked("VERSION_OR_BUILD")
    }
    // Fixture là iOS app gửi lên ASC vào 15/12/2026.
    guard e.xcodeMajor >= 26, e.sdkMajor >= 26,
          e.deploymentTargetMajor >= 13 else {
        return .blocked("APPLE_SUBMISSION_REQUIREMENT")
    }
    guard e.releaseArchiveVerified else {
        return .blocked("ARCHIVE_NOT_VERIFIED")
    }
    guard e.appStoreSigningValidated else {
        return .blocked("SIGNING_NOT_VALIDATED")
    }
    guard e.signedEntitlementsValidated else {
        return .blocked("ENTITLEMENTS")
    }
    guard e.privacyManifestValidated else {
        return .blocked("PRIVACY")
    }
    guard e.symbolsUuidMatched else {
        return .blocked("DSYM_UUID")
    }
    guard e.requiredDeviceTestsPassed else {
        return .blocked("DEVICE_TESTS")
    }
    guard e.backendTenantIsolationPassed else {
        return .blocked("TENANT_SECURITY")
    }
    guard !e.immutableIpaDigest.isEmpty,
          !e.approvedIpaDigest.isEmpty,
          e.immutableIpaDigest.caseInsensitiveCompare(
            e.approvedIpaDigest
          ) == .orderedSame else {
        return .blocked("ARTIFACT_DIGEST")
    }
    return .readyForReview
}
~~~

**Giới hạn rõ:** trường `deploymentTargetMajor` không cho biết minor/capability; validation production cần **OS version semantics thực**, target channel/form factor, exact Apple policies, schema, signing Team/App ID, supported devices, third-party SDK requirements, exports. `sdkMajor≥26` không có nghĩa app nhắm iOS26 để chạy. `Bool` chỉ đáng tin nếu được tạo từ actual verified evidence; một JSON `"appStoreSigningValidated":true` do user tự gửi **không là xác minh cryptographic**. `readyForReview` không có nghĩa Apple đã approve.

### 21.2. Khi dùng protected CI, có thể fail-closed như thế nào?

- Nếu `codesign` không chạy vì runner chưa cài provisioning assets: `BLOCKED_INFRA`, không gán `true`.
- Nếu xcodebuild archive thành công nhưng nested code check fail: `ENTITLEMENTS/SIGNING_BLOCKER`, dừng upload.
- Nếu privacy manifest invalid hoặc required-reason API inventory incomplete: `PRIVACY_BLOCKER`, không bỏ qua vì app chạy.
- Nếu IPA tested digest A nhưng upload một IPA khác digest B: `ARTIFACT_DIGEST`, **không** dùng test result của A.
- Nếu Apple processing chưa xong: giữ stage `UPLOAD_ACCEPTED`, không gán `APP_REVIEW_APPROVED`.
- Nếu B token đọc được order73: `TENANT_SECURITY` fail, dù archive, signing, symbols đều pass.

## 22. XCTest: unit tests cho policy, sau đó phải có TestFlight/physical QA

### 22.1. XCTest mẫu

~~~swift
import XCTest

final class IosReleaseGateTests: XCTestCase {
    private let valid = IosReleaseEvidence(
        bundleId: "com.example.delivery",
        version: "2.4.1",
        build: "421",
        deploymentTargetMajor: 17,
        xcodeMajor: 26,
        sdkMajor: 26,
        releaseArchiveVerified: true,
        appStoreSigningValidated: true,
        signedEntitlementsValidated: true,
        privacyManifestValidated: true,
        symbolsUuidMatched: true,
        requiredDeviceTestsPassed: true,
        backendTenantIsolationPassed: true,
        immutableIpaDigest: "IPA-421-FAKE-DIGEST",
        approvedIpaDigest: "IPA-421-FAKE-DIGEST"
    )

    func testExactApprovedCandidateIsReadyForReview() {
        XCTAssertEqual(
            evaluateDeliveryRelease(valid),
            .readyForReview
        )
    }

    func testWrongBundleIdBlocks() {
        let e = IosReleaseEvidence(
            bundleId: "com.example.delivery.dev",
            version: valid.version,
            build: valid.build,
            deploymentTargetMajor: 17,
            xcodeMajor: 26,
            sdkMajor: 26,
            releaseArchiveVerified: true,
            appStoreSigningValidated: true,
            signedEntitlementsValidated: true,
            privacyManifestValidated: true,
            symbolsUuidMatched: true,
            requiredDeviceTestsPassed: true,
            backendTenantIsolationPassed: true,
            immutableIpaDigest: valid.immutableIpaDigest,
            approvedIpaDigest: valid.approvedIpaDigest
        )
        XCTAssertEqual(
            evaluateDeliveryRelease(e),
            .blocked("BUNDLE_ID")
        )
    }

    func testNoDeviceEvidenceBlocks() {
        let e = IosReleaseEvidence(
            bundleId: valid.bundleId,
            version: valid.version,
            build: valid.build,
            deploymentTargetMajor: 17,
            xcodeMajor: 26,
            sdkMajor: 26,
            releaseArchiveVerified: true,
            appStoreSigningValidated: true,
            signedEntitlementsValidated: true,
            privacyManifestValidated: true,
            symbolsUuidMatched: true,
            requiredDeviceTestsPassed: false,
            backendTenantIsolationPassed: true,
            immutableIpaDigest: valid.immutableIpaDigest,
            approvedIpaDigest: valid.approvedIpaDigest
        )
        XCTAssertEqual(
            evaluateDeliveryRelease(e),
            .blocked("DEVICE_TESTS")
        )
    }

    func testDifferentExportBytesBlock() {
        let e = IosReleaseEvidence(
            bundleId: valid.bundleId,
            version: valid.version,
            build: valid.build,
            deploymentTargetMajor: 17,
            xcodeMajor: 26,
            sdkMajor: 26,
            releaseArchiveVerified: true,
            appStoreSigningValidated: true,
            signedEntitlementsValidated: true,
            privacyManifestValidated: true,
            symbolsUuidMatched: true,
            requiredDeviceTestsPassed: true,
            backendTenantIsolationPassed: true,
            immutableIpaDigest: "CHANGED-BYTES",
            approvedIpaDigest: valid.approvedIpaDigest
        )
        XCTAssertEqual(
            evaluateDeliveryRelease(e),
            .blocked("ARTIFACT_DIGEST")
        )
    }
}
~~~

Các tests chỉ xác minh **phép quyết định** với inputs giả. Chúng **không chạy** `codesign`, `xcodebuild archive`, không kiểm Keychain group thật, không cài TestFlight, và không thực hiện 18 MiB file migration. `IPA-421-FAKE-DIGEST` không phải SHA-256; dùng SHA-256 thực lấy từ binary, registry và signed manifest trong pipeline thực.

### 22.2. Một reducer riêng cho callback owner/session

~~~swift
import Foundation

struct LoginEpoch {
    let account: String
    let tenant: String
    let epoch: Int
}

struct FileUploadEvent {
    let ownerAccount: String
    let ownerTenant: String
    let loginEpoch: Int
    let operationId: String
}

func canShowUploadEvent(
    session: LoginEpoch,
    event: FileUploadEvent
) -> Bool {
    session.account == event.ownerAccount &&
    session.tenant == event.ownerTenant &&
    session.epoch == event.loginEpoch
}
~~~

~~~swift
import XCTest

final class IosPostUpgradePrivacyTests: XCTestCase {
    func testLateACallbackCannotAppearInB() {
        let active = LoginEpoch(
            account: "B", tenant: "org-2", epoch: 8
        )
        let event = FileUploadEvent(
            ownerAccount: "A",
            ownerTenant: "org-1",
            loginEpoch: 7,
            operationId: "op-73"
        )
        XCTAssertFalse(
            canShowUploadEvent(
                session: active, event: event
            )
        )
    }
}
~~~

Đây là local-state guard; **backend** vẫn phải kiểm ownership, token/session scopes, operation ID uniqueness, reject B→73. Trong app thực, test Core Data/SQLite cache keys, SwiftUI/UIKit scene state, extension shared files và background URLSession callbacks bằng synthetic data.

## 23. CI/CD: archive và signing phải ở protected macOS job

Một build iOS thực cần **macOS + Xcode**, Apple Developer signing assets và/hoặc cloud-managed signing được cấp quyền. Đừng để untrusted pull request code chạy cùng App Store Connect API keys, Apple Distribution private key hay certificate store không bị cô lập.

### 23.1. DAG pipeline

~~~mermaid
flowchart TD
 A["PR source, untrusted code"]
 B["Static checks, SwiftLint, unit/XCTest"]
 C["Dependency/privacy manifest and license scans"]
 D{"PR gates pass?"}
 E["Protected merge SHA / locked toolchain"]
 F["macOS release runner with signing authority"]
 G["xcodebuild archive Release generic iOS"]
 H["codesign Team/entitlements/nested code + dSYM UUID"]
 I["Export IPA / validate / digest manifest"]
 J["TestFlight device + backend/privacy/offline E2E"]
 K{"All required gates PASS?"}
 L["Approve exact artifact and ASC build"]
 M["Submit App Review, release, monitor"]
 X["FAIL / NOT_RUN / BLOCKED — no release"]
 A --> B
 A --> C
 B --> D
 C --> D
 D -->|No| X
 D -->|Yes| E --> F --> G --> H --> I --> J --> K
 K -->|No| X
 K -->|Yes| L --> M
~~~

### 23.2. Các quyền tối thiểu

- PR lint/unit không được cấp signing private keys, App Store Connect `.p8`, passwords, production backend secrets.
- Signing runner macOS khóa access by branch/tag/approval, environment, Team roles; không dùng personal Apple ID có quyền Account Holder trong job thường.
- Nếu dùng Xcode Cloud-managed signing, lưu bằng chứng Team và certificate resources, access audit; không giả mọi runner bắt buộc có `.p12`.
- `ExportOptions.plist`/scheme/config/versioned profile policy được review; các file có thể chứa identifiers, không chứa plain passwords.
- Tách `DEVELOPMENT_TEAM` của development/Release; không override qua untrusted PR env.
- Dùng SwiftPM `Package.resolved`, CocoaPods lock và XCFramework hashes/signatures để giảm supply-chain drift.
- Công cụ ký/CLI logs phải được redacted, không in `security find-identity -p codesigning` kèm bất kỳ secret hoặc `env` toàn bộ.
- Version/Build, source SHA, Xcode/SDK/Swift compiler, entitlements/IPA hash và test results gắn với immutable release registry.
- Upload đúng release candidate đã được QA/approve; **không rebuild sau QA** rồi giả digest mới đã pass.

## 24. Release manifest: nối archive, IPA, App Store Connect và kết quả test

Manifest không thay Xcode/Apple validation, nhưng giúp tránh nhầm **một archive** với **một build Apple đã nhận**.

### 24.1. JSON ví dụ chưa có evidence

~~~json
{
  "schemaVersion": 1,
  "releaseId": "delivery-ios-2.4.1-421",
  "sourceRevision": "REPLACE_PROTECTED_SHA",
  "xcodeVersion": "NOT_CAPTURED",
  "sdkVersion": "NOT_CAPTURED",
  "scheme": "Delivery",
  "archiveConfiguration": "Release",
  "bundleId": "com.example.delivery",
  "version": "2.4.1",
  "build": "421",
  "teamId": "DEMO123456",
  "channel": "app-store-connect",
  "archivePath": "Delivery-421.xcarchive",
  "archiveEvidence": "NOT_RUN",
  "codeSignatureVerification": "NOT_RUN",
  "signedEntitlementValidation": "NOT_RUN",
  "nestedCodeValidation": "NOT_RUN",
  "dSymUuidMatching": "NOT_RUN",
  "exportOptionsApproved": "NOT_RUN",
  "exportedIpaSha256": "NOT_CAPTURED",
  "privacyManifestAndSdkReview": "NOT_RUN",
  "uploadStatus": "NOT_UPLOADED",
  "processingStatus": "NOT_STARTED",
  "testFlightDeviceState": "NOT_RUN",
  "offlineProof18MiB": "NOT_RUN",
  "accountBForbiddenOrder73": "NOT_RUN",
  "op73OneReceipt": "NOT_RUN",
  "appReviewStatus": "NOT_SUBMITTED",
  "approvals": [],
  "decision": "NO_GO_UNTIL_EVIDENCE"
}
~~~

`DEMO123456`, `.xcarchive` name, 421 và `REPLACE_*` đều là fixture. Một manifest production không nên chứa raw proofs, tokens, customer IDs hay private keys; lưu hashed/opaque evidence identifiers và link tới artifact registry có access control. Trường `exportedIpaSha256` có ý nghĩa **khi pipeline thực sự export IPA**; nếu upload từ Xcode trực tiếp, cần mô hình provenance cho **archive→Apple upload result**, không bịa IPA không tồn tại.

### 24.2. Bộ evidence tối thiểu cho release

| Nhóm | Data/evidence |
| --- | --- |
| Source/build | Full commit SHA, clean tree, Xcode/Swift/SDK, dependency locks, scheme/config |
| Archive | Path/creation metadata, Info.plist identity/version, valid signed app and nested code |
| Signing | Team ID/certificate policy, provisioning if needed, signed entitlements exact set |
| Export | ExportOptions and distribution method, packaging log, actual IPA hash if exported |
| Symbols | Mach-O UUID vs dSYM UUID per target/framework/extension |
| Compliance | Privacy manifest/schema, required reason APIs, SDK signatures, export compliance/age rating |
| Device QA | iOS17/26 coverage, signed 420→421 migration, camera/photo permissions, App Groups |
| Backend | Token scopes, B→73 denied, one `BB-73` for `op-73`, upload timeout reconciliation |
| Apple | ASC build ID/upload, processing, TestFlight group, App Review, publish state |
| Governance | Signed/approved manifest, key access audit, release owner, rollback/monitor plan |

### 24.3. Phép kiểm hash phải đúng nguồn tin cậy

Trên macOS có thể dùng `shasum -a 256 Delivery.ipa`; `codesign --verify` kiểm chữ ký code object; `security cms -D` giải mã provisioning profile khi có. **Ba thứ này đo các ranh giới khác nhau**, không một lệnh nào tự kết luận người dùng B có quyền xem order73. Một hash IPA chỉ chứng minh bytes bằng expected digest khi expected được lấy từ **signed/immutable registry độc lập**, không phải một website không tin cậy tự công bố cả binary và hash.

## 25. Triage: Archive/Export/Upload lỗi vì chặng nào?

Một câu “iOS release không được” chưa có giá trị chẩn đoán. Trước tiên xác định **đang thất bại ở Swift build, archive, code signing, export, upload, processing, beta review, App Review hay runtime sau khi cài**. Mỗi tầng có nguyên nhân và owner khác nhau.

### 25.1. Bảng symptom → evidence → hành động

| Triệu chứng | Cần kiểm | Hành động đúng |
| --- | --- | --- |
| `xcodebuild archive` fail vì scheme không tìm thấy | Shared scheme, workspace/project path và Xcode version | Chia sẻ scheme/đúng target, không tạo scheme tùy tiện |
| `No signing certificate` | Apple Team, certificate/keychain/cloud signing roles | Provision authorized signing identity, không chuyển private key qua chat |
| `No provisioning profiles found` | Automatic/manual signing, App ID/capabilities/Team/profile | Tạo/chọn đúng profile hoặc dùng automatic có quyền |
| `Provisioning profile doesn't include entitlement` | Signed entitlements + App ID capability/profile | Sửa capability/trust, không xóa entitlement cần thiết để lách |
| `Bundle identifier conflict` | App record, `CFBundleIdentifier`, Team | Không đổi bundle ID khi đang cập nhật app |
| `ExportOptions.plist method invalid` | `xcodebuild -help` của runner, archive type, chosen channel | Dùng method có hỗ trợ; không lấy blog cũ |
| `Invalid Swift Support / unsupported architecture` | iOS device slices, embedded frameworks/XCFramework, toolchain | Build lại đúng device target và phụ thuộc |
| `codesign --verify` fails after post-processing | Resource/framework/Info.plist changed after sign | Sửa packaging flow, sign/export lại đúng quy trình |
| `App Store Connect upload rejects SDK` | Xcode major/SDK actual và upload requirement 2026 | Build bằng Xcode26+ SDK26+ phù hợp |
| `Uploaded build not in App Store Connect` | Processing state, bundle ID/version/build, delivery logs | Chờ/điều tra processing; không tự cho rằng published |
| `Privacy manifest invalid` | `PrivacyInfo.xcprivacy` schema, SDK vendors | Sửa manifest/SDK; không xóa privacy disclosure |
| `Third-party SDK signature required` | SDK nằm trong list Apple, binary signature/manifest | Cập nhật SDK/vendor theo policy |
| `Invalid Icon/usage description` | App icon, Info.plist usage keys, locale | Sửa assets/plist, archive lại và validate |
| `TestFlight internal-only build cannot submit` | Xcode distribution option/build marker | Chọn đúng App Store Connect method và build mới |
| `dSYM missing or UUID mismatch` | Archive path, DWARF with dSYM, Mach-O UUID | Giữ symbols đúng candidate, không rebuild artifacts để giả |
| `APNs works dev, fails beta` | `aps-environment`, topic, APNs provider credentials | Test distribution environment, không bypass token/auth |
| `Keychain key missing after update` | Team/App ID access group, Data Protection, migration | Recovery/reauth có quyền, không reset DB/outbox |
| `Deep link production fails` | Associated Domains entitlement/AASA/Team/App ID | Cấu hình domain, ký đúng app/extension |
| `App crashes only Release` | Swift optimization/race, frameworks, async lifecycle | Release regression tests + dSYMs/UUID đúng |
| `B sees order73 from A` | Local cache owner/epoch/repository; server authorization | P0 NO_GO; backend B→73=403 không đủ nếu UI leak |
| `op-73` creates 2 `BB-73` receipts | Backend dedup uniqueness, operation key migration | P0 fix idempotency, signed IPA không cứu |
| Apple review requests demo login | App Review notes/demo fixture | Cấp tài khoản synthetic scoped, không gửi production keys |
| Store shows app but no update for iOS17 | Deployment target, rollout/region/account | Verify eligible build, support/recovery, không khuyên uninstall |
| App Store re-signed app differs from local cert | Correct stage provenance | Không gọi tampering chỉ từ khác certificate |

### 25.2. Crash diagnostics và privacy

Khi production/TestFlight crash:
1. Thu app version/build + OS/device + source SHA/release manifest.
2. Thu crash report với proper user consent/access controls; không log proof bytes hoặc bearer token.
3. So UUID image ở crash report với archived `.dSYM` tương ứng.
4. Phân loại Swift optimizer, plugin/native XCFramework, Keychain/data protection, memory/outbox, UI/scene lifecycle.
5. Viết reproduction bằng synthetic data. Một lỗi xuất hiện khi session B nhận callback A có thể là P0 dù không crash.
6. Fix code, tạo **candidate mới**, chạy verify/signing/privacy/device tests lại; không gán kết quả cũ cho artifact mới.

### 25.3. Không “sửa sign” bằng re-sign IPA thủ công tùy tiện

[Apple: Using latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format) khuyến nghị dùng Xcode/cơ chế signing chính thức. Chỉnh sửa binaries, provisioning hoặc nested code sau archive mà không hiểu Apple trust/signature có thể làm code signature sai. **Không** xóa `_CodeSignature` hay gọi `codesign --force` trên IPA đã export để vượt validation; phải xác định root cause và export bằng cấu hình đúng.

## 26. Ma trận test trước App Store: nhiều loại bằng chứng khác nhau

### 26.1. Test pyramid và điều gì chưa được chứng minh

| Lớp | Tool/evidence | Kiểm được | Không thay |
| --- | --- | --- | --- |
| Swift pure unit | XCTest cho policy, owner/epoch, upload reducer | Quyết định đúng theo inputs | Real certificate/OS store |
| Data-layer | SwiftData/Core Data/SQLite migration tests | Old DB→new, file metadata | Store-installed update |
| iOS integration | XCTest on simulator/device, Test Plans | Keychain/permission/API flows có setup | App Review |
| UI/accessibility | XCUITest, VoiceOver/Dynamic Type test | Form/Photo Picker/login A→B | Backend tenant enforcement |
| Security contract | API synthetic A/B, auth scopes, idempotency | B→73 forbidden, one `BB-73` | UI local cache isolation |
| Signing/Entitlements | `codesign`/profile/nested codesign/Team IDs | Code signing identity/capabilities | App behavior correct |
| Archive/IPA | Xcode metadata/UUID/hash/validation | Candidate provenance | TestFlight/Store availability |
| TestFlight device | Apple-processed build installed | Beta distribution and runtime | Production StoreKit/commerce |
| App Store validation | ASC processing/Review | Store rules/metadata state | Every user adopted build |
| Release telemetry | Crash/ANR analogue, launch/data stats | Regressions by build/cohort | Privacy proof complete |

### 26.2. Test matrix theo iOS OS và device

Fixture deployment target **iOS17** nhưng compile bằng iOS26 SDK, nên **tối thiểu phải test iOS17** hoặc thiết bị hỗ trợ thấp nhất được khai báo. Nếu chỉ test iOS26, những cuộc gọi API không có availability guards và thay đổi File Protection/Photo Picker trên OS cũ có thể bị bỏ sót.

| Nhóm | Ví dụ cần test | Kết quả phải ghi |
| --- | --- | --- |
| iOS17 thấp nhất | Launch, camera/photo, login, offline and background | API/OS/device, PASS/FAIL/BLOCKED |
| iOS26 hiện hành | New OS permissions, UI, multiwindow/scene | Same exact build/candidate |
| iPhone low-memory | Proof 18 MiB, decode/upload, process killed | File persists, no crash/data leak |
| iPad if supported | Layout/scene lifecycle and file workflows | Device class/OS |
| TestFlight beta | Apple processing/re-signing and IAP sandbox | Distribution channel, actual build |
| App Store existing version420→421 | Owner data migration, Keychain, outbox | Same bundle/channel eligibility |
| App Clips/extensions if included | Nested signing/App Groups and shared keys | Each target identity |
| Poor network/offline | Background upload/cancel/resume, ACK loss | Exact op ID and server receipt |
| User denies permissions | Camera/Photo Picker/notifications/location | Graceful UX and data safety |
| Wrong profile/Team test device | Controlled negative install/export test | Reject/FAIL_SIGNING, no user data loss |

### 26.3. Nghĩa của trạng thái test

- `PASS`: **actual run** trên đúng candidate/OS/device/tool với assertions và artifact evidence rõ.
- `FAIL_APP`: app/data/auth/performance behavior không đạt.
- `FAIL_SIGNING`: code signature/certificate/profile/entitlements/nested code không đúng.
- `FAIL_POLICY`: Xcode/SDK upload requirements, privacy SDK/required-reason API, App Store validation rule.
- `BLOCKED_INFRA`: runner/macOS/Xcode signing/device lab không sẵn.
- `BLOCKED_DISTRIBUTION`: build chưa processed, TestFlight group không eligible, App Store chưa có candidate.
- `NOT_RUN`: không có execution result.
- `WAIVED_APPROVED`: ngoại lệ có owner/expiry/compensating control theo release governance; **không** dùng để bỏ P0 cross-tenant hoặc mất proof nếu policy không cho.

### 26.4. GO/NO_GO theo hậu quả, không theo phần trăm xanh

Một release có **500 XCTest PASS** nhưng **một test P0 B thấy thumbnail A** thì **NO_GO**. Một `xcodebuild archive` PASS nhưng `codesign`/device/Apple upload `NOT_RUN` thì **chưa thể nói đã sẵn sàng phát hành**. Một app TestFlight beta đã chạy nhưng version record/age rating/export compliance chưa hoàn tất thì **chưa thể submit Review**. Ngược lại, một report `BLOCKED_INFRA` không tự chứng minh app lỗi, nhưng **không được** gán PASS để thông qua quality gate.

### 26.5. Kiểm toán phát hành theo vai trò

| Nhóm | Quyền/nhóm test phải chịu trách nhiệm |
| --- | --- |
| iOS engineers | Scheme, archive, build settings, Swift, nested code, entitlement functionality |
| Release/DevOps | macOS CI, signing identity/cloud signing, Apple API key, archive/IPA provenance |
| QA devices | iOS17/26, TestFlight, update420→421 with staged proof, camera and offline |
| Backend | A/B tenant auth, idempotent upload, API compatibility, production TLS |
| Security/privacy | Certificate/key access, third-party SDK signatures/privacy manifests/required-reason APIs |
| Product/Legal | App metadata, privacy labels, export compliance, screenshots/age ratings |
| Support/on-call | Review/demo access, unable-to-upgrade users, phased rollout/incident triage |

## 27. Ma trận 48 tình huống Archive/Signing/App Store Release

Ma trận **AR-01…AR-48** là **kế hoạch kiểm thử synthetic chưa chạy**. Các tình huống độc lập, trừ khi một hàng mô tả timeline update. Mặc định: Delivery app `com.example.delivery`, Team `DEMO123456` giả định, version `2.4.1`/build `421`, Xcode26+/iOS26 SDK, min iOS17, TestFlight/App Store Connect; bản cũ420; proof A18MiB/`op-73`, B không có order73. Ký hiệu `PASS` trong expected mô tả tiêu chí, **không phải test result thực**.

| ID | Điều kiện đầu vào | Expected/kiểm chứng |
| --- | --- | --- |
| **AR-01** | Xcode `Run Debug` PASS, Archive chưa chạy | Archive `NOT_RUN`, chưa phát hành |
| **AR-02** | Scheme `Delivery` chưa shared trong CI | Archive fail/config blocker, sửa scheme |
| **AR-03** | Archive action dùng Debug configuration | Wrong build config, **NO_GO** |
| **AR-04** | iPhone simulator archive thay iOS device archive | Sai platform distribution, dùng `generic/platform=iOS` |
| **AR-05** | Archive Release đúng nhưng Xcode25/SDK25 upload 15/12/2026 | `FAIL_POLICY`: Xcode26+/SDK26 theo requirement |
| **AR-06** | iOS app upload target deployment iOS12 ở 15/12/2026 | `FAIL_POLICY`: yêu cầu iOS13+ từ 09/09/2026 |
| **AR-07** | Build SDK26, deployment target iOS17 | Hợp lý khi API availability guards và policy đáp ứng |
| **AR-08** | Bundle ID `com.example.delivery.dev` nhưng ASC record release không có suffix | Identity mismatch, không upload như bản chính thức |
| **AR-09** | `CFBundleShortVersionString` sai format | Validation/review blocker, sửa identity |
| **AR-10** | Build421 trùng build đã upload cho cùng version | Cần number/version policy, không overwrite blindly |
| **AR-11** | Apple Team `OTHER12345` thay `DEMO123456` | Signing/app-record mismatch, **NO_GO** |
| **AR-12** | Development certificate dùng cho App Store export | Wrong signing method/certificate |
| **AR-13** | Automatic signing không đủ role/capability | Signing blocked; grant scoped role/managed cert |
| **AR-14** | Manual profile không khớp App ID | Provisioning validation FAIL |
| **AR-15** | Keychain group production khác build420 | Token/key migration risk, test continuity |
| **AR-16** | App Group entitlement thiếu ở share extension | Nested signed entitlement/capability FAIL |
| **AR-17** | `aps-environment` dev trong signed release khi policy cần production | APNs release config FAIL; verify credential/topic |
| **AR-18** | Associated Domains thiếu `applinks:...` | Universal Links release FAIL |
| **AR-19** | Embedded XCFramework bị sửa sau signing | Nested/main code verification FAIL |
| **AR-20** | `codesign --verify` PASS nhưng wrong Team/Bundle | Reject via expected identity policy |
| **AR-21** | `.xcarchive` hash khác exported IPA hash | Bình thường hai artifact khác; audit export provenance |
| **AR-22** | Export plist dùng legacy method Xcode26 từ blog cũ | Kiểm `xcodebuild -help` và method mới |
| **AR-23** | Export `destination=upload` nhưng CI tìm local IPA | Kiểm actual output, không giả file đã tạo |
| **AR-24** | App Store Connect re-signs distributed app | Không so device signer với local dev cert như byte-identical |
| **AR-25** | dSYM UUID khác Mach-O UUID build421 | Symbolication blocker; giữ correct archive |
| **AR-26** | App icon/launch/usage description thiếu | Xcode/ASC validation, fix before upload |
| **AR-27** | `PrivacyInfo.xcprivacy` invalid keys/values | Processing reject/privacy blocker |
| **AR-28** | Listed SDK binary thiếu required signature/manifest | Vendor SDK/privacy compliance blocker |
| **AR-29** | Export compliance encryption unresolved | App submission metadata blocker; review actual crypto |
| **AR-30** | Upload accepted nhưng processing chưa xong | `UPLOAD_ACCEPTED`, không ghi TESTFLIGHT_AVAILABLE |
| **AR-31** | Internal-only TestFlight build muốn submit public | Không được; chọn proper App Store Connect build |
| **AR-32** | TestFlight build đã hết 90 ngày | Không còn testable; upload eligible new build |
| **AR-33** | External TestFlight invitation chưa được Beta Review approved | Chưa thể kết luận testers có build |
| **AR-34** | TestFlight IAP sandbox transaction được coi production purchase | Sai; verify StoreKit environment/backend riêng |
| **AR-35** | App Review reject vì reviewer không login được | Demo synthetic account/review notes đúng quyền |
| **AR-36** | App approved nhưng region chưa phát hành | Chưa là available cho mọi user |
| **AR-37** | iOS17 không cài update chỉ hỗ trợ iOS18 | Unsupported device recovery; không ép gỡ bản cũ |
| **AR-38** | A staged proof18MiB trước TestFlight update420→421 | File/hash/owner/`op-73` được giữ, migration test |
| **AR-39** | Process kill khi Core Data migration | Transaction/recovery, không reset proof |
| **AR-40** | Build421 Keychain group đổi khiến không mở được encrypted proof | Data recovery/keychain continuity FAIL |
| **AR-41** | A logout/B login, callback upload A đến sau | UI B không hiện A, epoch/tenant guard |
| **AR-42** | B token GET `/orders/73` trên App Store signed binary | Backend 403, signing không thay auth |
| **AR-43** | `op-73` server commit, ACK lost, client retry | Same immutable ID, tối đa một `BB-73` |
| **AR-44** | Chỉ có release policy unit PASS, chưa thử device/App Store signing | Required distribution gate `NOT_RUN` |
| **AR-45** | PR từ fork được cấp Apple Distribution private key `.p12` | Security blocker, tách protected signing |
| **AR-46** | QA IPA digest A, upload reexport IPA digest B | `NO_GO`, revalidate/reapprove B hoặc dùng A |
| **AR-47** | 500 XCTest PASS nhưng một P0 B nhìn thấy A proof | **NO_GO**, privacy fails |
| **AR-48** | Staged rollout build421 tăng crash/unsynced outbox | Pause/mitigate, diagnose by build/cohort |

### 27.1. Phân nhóm, owner và evidence

| Nhóm | Cases | Evidence cần |
| --- | --- | --- |
| Scheme/SDK/bundle/version | AR-01…AR-10 | Xcode CLI settings, app record, actual archive |
| Certificate/Team/entitlements | AR-11…AR-20 | Signer/profile/capability/nested code |
| Export/IPA/dSYMs | AR-21…AR-26 | ExportOptions/Packaging/codesign/dwarfdump |
| ASC privacy/TestFlight/review | AR-27…AR-36 | Privacy schema and Apple build/processing/Review states |
| Data offline/tenant | AR-37…AR-43 | File 18MiB, DB/migration, backend, App Store installed build |
| Governance/rollout | AR-44…AR-48 | Test evidence, secret access, immutable digest, monitoring |

### 27.2. Trạng thái một test record chưa chạy

~~~json
{
  "caseId": "AR-21",
  "platform": "ios",
  "archive": "Delivery-421.xcarchive",
  "expected": "archive and exported IPA may differ",
  "actualArchiveSha256": "NOT_CAPTURED",
  "actualIpaSha256": "NOT_CAPTURED",
  "exportOptionsVersion": "NOT_CAPTURED",
  "status": "NOT_RUN",
  "evidenceUri": null
}
~~~

**Không** ghi `PASS` cho AR-21 chỉ vì câu trả lời lý thuyết “khác hash là bình thường”. Phải xác minh IPA do chính archive này sinh ra, với method/certificate/Team approved. Tương tự, AR-42 cần backend response 403 thực và AR-41 cần UI assertion, không dùng Apple code signing approval thay thế.

### 27.3. Một lỗi trên một tầng có thể che tầng khác

**AR-20**: `codesign --verify` PASS nhưng Team/Bundle sai → không là Delivery approved. **AR-42**: app signing đúng nhưng B cố GET order73 → vẫn backend403. **AR-38**: signing đúng và TestFlight cài thành công, nhưng mất proof18MiB → release vẫn NO_GO. Những điều kiện này **không đồng nhất**; nhận diện đúng cổng giúp không che lỗi privacy bằng một certificate hợp lệ.

## 28. Bài thực hành: tạo hồ sơ release Delivery 421 để quyết định GO/NO_GO

### 28.1. Bộ dữ kiện D1–D4 tự chứa

Mỗi câu **P01–P20 độc lập**, ngoại trừ câu nêu một chuỗi update của riêng nó. Không cộng receipts, test statuses hay số devices từ các nhánh khác nhau.

**D1 — Xcode project và signing:**

~~~text
Platform: iOS / physical iPhone
Deployment target: iOS 17
Required submission build tool as of 15 Dec 2026: Xcode26+,
  using iOS26 SDK or later under Apple requirements.
Scheme: Delivery (shared), Archive action: Release
Release bundle ID: com.example.delivery
Dev bundle ID: com.example.delivery.dev
Expected Team ID: DEMO123456 (fiction)
App Store App ID: DEMO123456.com.example.delivery
Version: CFBundleShortVersionString = "2.4.1"
Build: CFBundleVersion = "421"
Candidate archive: Delivery-421.xcarchive
Export method: app-store-connect (validate with local xcodebuild -help)
Production backend URL: https://api.example.invalid
~~~

**D2 — Phân phối (các nhánh riêng):**

~~~text
X: Archive A has correct Team, signed entitlements and UUIDs.
   IPA A exported with reviewed ExportOptions, hash symbol H-A.
   TestFlight tests for A passed (synthetic fixture only).

Y: CI reexports / rebuilds to IPA B, hash H-B != H-A,
   without rerunning tests (independent candidate).

Z: Candidate "TestFlight Internal Only" is marked internal;
   release owner wants submit exact build for external/public.

W: A TestFlight install had sandbox StoreKit transaction;
   release owner assumes this equals a production charge.
~~~

`H-A/H-B` là **nhãn biểu tượng**, không phải SHA-256 thật. Một phần case sẽ yêu cầu nhận diện **chưa có bằng chứng** ngoài dữ kiện giả lập. Đừng đổi testcase `NOT_RUN` thành `PASS` nếu nhánh đó chỉ đặt giả định test pass.

**D3 — Dữ liệu và quyền:**

~~~text
Old App Store build420 -> new build421 (same release bundle)
Owner A / org-1: order73, proof-73 staged 18 MiB, op-73
Owner B / org-2: order91 ONLY
Server B GET /orders/73 = 403
Server must record at most one BB-73 receipt for op-73,
even after lost ACK or three retries.
App offline proof is held in private storage with durable
metadata and access governed by owner/tenant.
~~~

**D4 — Tính toán và test status (các tập độc lập):**

~~~text
D4-A: proof size 18 MiB, chunk size 256 KiB, exact division.
D4-B: Eligible App Store users 10,000, rollout target 5%
      then 20% cumulative (synthetic planning, not installs).
D4-C: 240 mandatory test cases, 231 PASS, 3 FAIL,
      6 NOT_RUN; one FAIL is cross-tenant privacy P0.
D4-D: A sample unthinned package 38 MiB and device
      variant 30 MiB, measured in separate test fixture.
~~~

`MiB = 1.048.576 bytes`, `KiB = 1.024 bytes`. Rollout tỉ lệ chỉ là **ước tính target**, không bảo đảm Apple đã phân phối/thiết bị đã cài.

### 28.2. Hai mươi nhánh cần quyết định

| Nhánh | Input | Câu hỏi |
| --- | --- | --- |
| **P01 — D1** | `xcodebuild build` PASS nhưng chưa `archive` | Sẵn sàng TestFlight upload chưa? |
| **P02 — D1** | Archive action cấu hình Debug | Đúng loại candidate không? |
| **P03 — D1** | Bundle ID dev có suffix `.dev` | Có update App Store bundle chính không? |
| **P04 — D1** | Archive bằng Xcode25/SDK25 ngày 15/12/2026 | Có đủ chính sách SDK upload? |
| **P05 — D1** | Deployment iOS17 nhưng SDK iOS26 | Có mâu thuẫn không, cần guards nào? |
| **P06 — D1** | Certificate Apple Development thay Distribution cho export | Verdict và fix? |
| **P07 — D1** | Keychain entitlement khác build420 | Những tests/data recovery nào cần? |
| **P08 — D1** | Extension `DeliveryShare.appex` không ký đúng | Check main app PASS đã đủ chưa? |
| **P09 — D2-X** | Archive A/IPA A Team/signature verified | Có thể gọi đây là App Review approved chưa? |
| **P10 — D2-Y** | IPA B hash khác H-A sau QA | Có thể upload B dựa vào QA A không? |
| **P11 — D2-Z** | TestFlight Internal Only build muốn public | Có thể submit exact build không? |
| **P12 — D2-W** | TestFlight sandbox StoreKit succeeded | Có chứng minh IAP production không? |
| **P13 — D3** | Signed update420→421 còn proof18MiB | Bắt buộc kiểm những bất biến nào? |
| **P14 — D3** | A logout, B login, background upload A callback | Guard và API auth phải ra sao? |
| **P15 — D3** | `op-73` retry 3 lần sau ACK-loss | Số receipt authoritative tối đa? |
| **P16 — D4-A** | 18 MiB, chunk256 KiB | Có bao nhiêu chunks, bao nhiêu bytes? |
| **P17 — D4-B** | 10.000 users, 5%→20% cumulative | Mỗi stage target bao nhiêu, phần tăng? |
| **P18 — D4-C** | 231/240 PASS, 3 FAIL, 6 NOT_RUN | % PASS và release GO/NO_GO? |
| **P19 — D4-D** | Unthinned38MiB, device variant30MiB | Giảm bao nhiêu MiB và % so 38? |
| **P20 — Release** | IPA signature PASS nhưng `PrivacyInfo.xcprivacy` invalid và B thấy proof A | Quyết định phát hành? |

### 28.3. Bài nộp bổ sung để kiểm năng lực thực tế

1. Thiết kế `Delivery.xcworkspace` shared scheme và Archive=Release, biểu diễn đường CLI `-destination generic/platform=iOS`.
2. Viết bản so sánh `CFBundleVersion` và version record ASC, giải thích tại sao App Store Connect không tự có bản mới khi archive xong.
3. Vẽ hai chuỗi **App Store Connect** và **Release Testing** từ cùng source, nêu điều gì khác signing/provisioning/eligibility.
4. Thiết kế chính sách automatic/cloud-managed vs manual signing theo IAM/role và dữ liệu audit.
5. Kiểm `DEVELOPMENT_TEAM`, profile, entitlement `keychain-access-groups`, `aps-environment`, Associated Domains.
6. Viết thủ tục `codesign --verify` cho main app và nested frameworks/extensions; không dùng `--deep --force`.
7. Viết thủ tục `xcrun dwarfdump --uuid` và giữ dSYMs khớp từng binary.
8. Thiết kế `ExportOptions.plist` đã review cho phiên bản Xcode có thật, không copy method deprecated.
9. Tạo inventory `PrivacyInfo.xcprivacy`/SDK signatures/required reason APIs, đối chiếu App Store metadata.
10. Viết release manifest chứa source SHA, Xcode/SDK, archive ID, exported IPA hash, ASC build ID và các statuses phân phối.
11. Tạo TestFlight test suite cho camera/Photo Picker deny, background URLSession, encryption Data Protection và login A/B.
12. Tạo update test 420→421 bằng **same App Store bundle**, giữ `proof-73` staged 18 MiB/metadata/op ID.
13. Tạo synthetic API integration `B GET order73=403` và server unique constraint `op-73`.
14. Thiết kế cảnh báo không uninstall app khi có dữ liệu chưa đồng bộ; lối hỗ trợ old OS/store unavailable.
15. Đề xuất cách phân biệt App Store Connect upload accepted/processing complete/Review approved/published.
16. Mô tả đầy đủ bốn statuses `PASS/FAIL/BLOCKED/NOT_RUN` với evidence rules, không cho manual PASS.
17. Tạo protected macOS CI: PR no secrets, release restricted signing, immutable artifacts, controlled upload.
18. Thiết kế một privacy/age-rating/export-compliance checklist trước Review.
19. Viết chiến lược staged rollout + telemetry crash/Keychain migration/outbox backlog và phương án pause/hotfix.
20. Ra quyết định GO/NO_GO có sign-off QA, release, backend, security, product và Apple workflow state.

### 28.4. Đáp án tự đối chiếu

| Nhánh | Đáp án/hướng giải |
| --- | --- |
| **P01** | **Chưa**; cần Release archive, signed validations, export/upload và tests |
| **P02** | **Không**; đổi Archive action=Release, rebuild/retest |
| **P03** | **Không**; `.dev` là bundle ID khác; không phải same-app update |
| **P04** | **Không**; Apple yêu cầu Xcode26+ SDK26+ từ 28/04/2026 |
| **P05** | **Không mâu thuẫn**; SDK compile và deployment minimum khác; kiểm `#available` với APIs mới |
| **P06** | **NO_GO**; chọn authorized distribution signing/profiles và validate lại |
| **P07** | Keychain continuity/reauth and encryption key access + file/DB migration, không reset outbox A |
| **P08** | **Chưa đủ**; nested code/entitlements cần check riêng |
| **P09** | **Không**; verify archive/IPA không chứng minh ASC processing hay Review approved |
| **P10** | **Không**; B là artifact khác, kiểm lại B hoặc upload exact A |
| **P11** | **Không**; internal-only chỉ internal testers, tạo đúng App Store Connect candidate |
| **P12** | **Không**; sandbox vs production StoreKit/backend receipts và entitlement logic khác |
| **P13** | File hash/size/owner A, immutable `op-73`, DB/Keychain, reauth và migration tests |
| **P14** | UI B không hiện A (tenant/epoch guard); server B→73=403; không gửi token B cho A upload |
| **P15** | **Tối đa một `BB-73`** từ backend idempotency; số requests có thể nhiều |
| **P16** | 18×1.048.576 = **18.874.368 bytes**; 18×1.024/256 = **72 chunks** |
| **P17** | Stage5% = **500**, stage20% cumulative = **2.000**, phần tăng = **1.500** |
| **P18** | `231/240 = 96,25% PASS`; **NO_GO** vì P0 fail và mandatory NOT_RUN |
| **P19** | `38−30=8 MiB`; `8/38×100 ≈ 21,05%`; không suy 100% do optimization |
| **P20** | **NO_GO** (privacy manifest invalid và P0 cross-tenant) dù signature PASS |

### 28.5. Rubric đánh giá

- **Project/scheme/archive, Xcode/SDK and identities (25%)**: đúng Xcode requirement, Team, bundle, build, Release configuration.
- **Signing/channels/export/provenance (25%)**: profile, signed entitlement, IPA vs archive, ASC processing, TestFlight Internal Only.
- **Offline/privacy/backend correctness (30%)**: 18 MiB staged proof, owner A/B, one receipt idempotency, signed update.
- **Số học/evidence/GO-NO_GO (20%)**: 72 chunks, rollout 500/2.000, 231/240, IPA size, statuses trung thực.

**Điểm chốt:** không được coi một certificate hợp lệ, một archive đã tạo hoặc 231 tests PASS là đủ để bảo đảm dữ liệu người dùng và chính sách App Store. Mọi `NOT_RUN` trong bài học vẫn **NOT_RUN** cho tới khi có execution evidence.

## 29. Runbook cuối cùng: từ archive chưa ký tới App Store release có thể hỗ trợ

### 29.1. Hai mươi bước chuẩn bị bản phát hành iOS

1. **Xác nhận sản phẩm/đối tượng**: iOS App Store hay TestFlight/Release Testing/enterprise; app bundle hiện có và nhóm thiết bị/OS được hỗ trợ.
2. **Khóa source revision**: full Git SHA được review, không uncommitted file, SwiftPM/CocoaPods/dependency lock và SDK inventory.
3. **Pin macOS Xcode/SDK**: trước upload ngày 15/12/2026 tối thiểu Xcode26/SDK26 theo Apple, kiểm `xcodebuild -version/-showsdks` và toolchain fingerprint.
4. **Rà bundle ID/App Store record**: `com.example.delivery` chính xác, không `.dev`, CFBundleVersion tăng phù hợp cùng version record.
5. **Rà Scheme/Archive**: shared `Delivery`, configuration **Release**, generic iOS physical device; không nhầm simulator.
6. **Rà Info.plist/icon**: `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion`, launch screen, usage descriptions, deployment iOS17 fixture.
7. **Rà signing authority**: Apple Developer Team, certificate/private key hoặc cloud-managed signing, profile và permissions của CI runner.
8. **Rà signed capabilities**: Keychain group, App Groups, Push, Associated Domains, Watch/Clip/extension entitlements, nested code.
9. **Rà privacy/compliance**: `PrivacyInfo.xcprivacy`, required reason APIs, SDK signatures, third-party libraries, App Privacy labels, export compliance và age rating.
10. **Rà Release code/config**: Swift optimizer, production HTTPS endpoint, no debug/dev auth bypass, redacted logs và backend schema.
11. **Chạy tests cơ bản**: XCTest/unit, integration, lint/Swift concurrency validation, security/SDK scans; không chấp nhận zero tests discovered.
12. **Archive trong protected macOS runner** bằng `xcodebuild archive` hoặc Organizer, lưu archive/run ID và error log.
13. **Verify archive**: main/nested code signatures, Team/bundle/cert/profile/signed entitlements và dSYM UUID cho mỗi Mach-O.
14. **Export App Store Connect** theo `ExportOptions.plist` được review và xcodebuild version; tính SHA-256 của actual IPA **nếu export ra file**.
15. **Kiểm TestFlight/ASC pipeline**: upload accepted → processing complete → assigned testers; không bỏ qua warning/processing failures.
16. **Test Apple-processed build trên thiết bị**: camera/Photo Picker/permissions, offline, APNs, Universal Links, Keychain, iOS17/26, IAP sandbox nếu có.
17. **Test nâng cấp thực 420→421**: proof18MiB, `op-73`, owner A, account B isolation, server idempotency, Data Protection/Background URLSession.
18. **Phê duyệt đúng candidate**: release manifest signed/immutable, archive/IPA hash, Apple build ID, raw test evidence, QA/backend/security/product sign-off.
19. **Submit App Review/Publish**: app version, screenshots/metadata, review notes/test account, applicable export/privacy compliance; chọn distribution/release options.
20. **Theo dõi và ứng cứu**: crash reports/dSYM, launch failures, auth/Keychain failures, outbox backlog, phased rollout, pause/hotfix/user support.

### 29.2. Checklist có thể audit trước khi đổi trạng thái release

- [ ] App Store Connect app record có đúng `com.example.delivery` và Team được phép.
- [ ] Shared scheme/Archive=Release, generic iOS device destination, no simulator-only artifact.
- [ ] `CFBundleShortVersionString=2.4.1`, `CFBundleVersion=421` theo policy và actual uploaded metadata.
- [ ] iOS SDK/Xcode submission requirement hiện hành PASS, minimum deployment supported/iOS17 verified.
- [ ] Apple Developer Program team/cert signing/profile mode phù hợp App Store Connect channel.
- [ ] Không nhầm development/Release Testing/Ad Hoc/TestFlight Internal Only với App Store Connect production.
- [ ] Main app, app extensions, embedded frameworks signed/verified; expected Team/bundle ID.
- [ ] Signed entitlements đúng Keychain/App Groups/APNs/Associated Domains/capabilities.
- [ ] Release Info.plist privacy usage strings, icons, launch assets, ATS và background modes đúng.
- [ ] Swift Release optimizer/concurrency/device architecture tests, không dựa chỉ Run Debug.
- [ ] `PrivacyInfo.xcprivacy`/required-reason API/SDK signatures đã đối chiếu Apple policies.
- [ ] App Privacy labels/age rating/export compliance/review demo account/release notes đúng và được duyệt.
- [ ] `xcodebuild archive` actual run PASS và archive được giữ với source SHA/toolchain metadata.
- [ ] `codesign --verify --strict` main/nested code, signed entitlements và profile được kiểm thực tế.
- [ ] Archive dSYM UUID match Mach-O images; retaining correct symbols.
- [ ] Export options đúng method/channel/Xcode; actual exported IPA hash nếu có file.
- [ ] Upload App Store Connect có receipt và processing **complete**, không coi upload là published.
- [ ] TestFlight build đúng loại, testers eligible, beta review hoàn tất khi áp dụng, không quá 90 ngày.
- [ ] Test iOS17/iOS26/thiết bị thật theo deployment/OS support; permission deny và offline cases.
- [ ] Build420→421 update giữ `proof-73` **18.874.368 byte**, hash, metadata/owner A, `op-73`.
- [ ] Keychain group/Data Protection/DB migration không làm mất token hoặc encryption keys trái dự kiến.
- [ ] A logout/B login: UI không hiện A proof; backend B→73 trả 403.
- [ ] Backend `op-73` ACK loss retry chỉ tạo một `BB-73` authoritative.
- [ ] StoreKit IAP beta sandbox vs production handled correctly nếu app có IAP.
- [ ] CI signing private key/App Store Connect `.p8` trong protected jobs, PR untrusted không có quyền.
- [ ] IPA/archive/distributed builds được nối bằng immutable manifest, không rebuild sau QA rồi reuse PASS.
- [ ] Error/warning `NOT_RUN/BLOCKED/FAIL` không bị đổi tay thành PASS.
- [ ] TestFlight build cuối được chọn đúng cho App Review (không phải internal-only build).
- [ ] QA/backend/security/release/product approvals được ghi đầy đủ và đúng trách nhiệm.
- [ ] Release monitoring + pause/hotfix/recovery cho old OS, Keychain, background outbox và crash.
- [ ] Nội dung Markdown này được đọc lại, YAML status được đổi riêng; **không** tuyên bố đã chạy Xcode/device/App Review hoặc QA STEP6.

### 29.3. Anti-pattern quan trọng cần loại bỏ

| Anti-pattern | Rủi ro | Thay bằng |
| --- | --- | --- |
| Run Debug PASS ⇒ App Store ready | Không test archive/signing/Release | Archive Release + device distribution |
| Simulator archive để upload iOS Store | Sai platform artifact | Generic physical iOS device archive |
| Đổi bundle ID để sửa lỗi profile | Mất update continuity | Fix app record/Team/profile đúng |
| Cho PR fork dùng `.p12`/App Store Connect `.p8` | Secret exfiltration | Protected signing/upload jobs |
| Copy dev provisioning profile sang Store | Entitlements/role/device mismatch | App Store Connect automatic/manual profile |
| So archive certificate với App Store-installed app y hệt | Store re-signing | Stage-specific signer/provenance |
| Không kiểm extensions/nested frameworks | Invalid code/capabilities | Verify every signed code object |
| `codesign --force` “sửa” IPA sau QA | Chữ ký/bytes khác approved candidate | Proper archive/export and retest |
| Thấy `.xcarchive` rồi báo UPLOADED | Chưa upload processing | ASC upload evidence |
| Thấy UPLOADED rồi báo REVIEW_APPROVED | Chưa App Review | Explicit workflow statuses |
| TestFlight Internal Only để public trực tiếp | Wrong channel semantics | Proper App Store Connect build |
| Chọn `app-store` method cũ không kiểm Xcode26 | Export validation fail | `xcodebuild -help` per pinned tool |
| Không lưu dSYM, rebuild từ source cho crash | UUID có thể lệch | Keep exact archive/symbols |
| Tắt ATS để tránh HTTPS lỗi | Security/data exposure | Fix TLS configuration |
| Privacy manifest có keys invalid | ASC processing reject | SDK/app manifest schema validation |
| Chỉ test signed IPA fresh install | Không test DB migration | Real 420→421 update synthetic proof |
| App signing PASS ⇒ B được đọc order73 | Nhầm identity và authorization | Server tenant 403 + UI isolation |
| Xóa outbox khi update/Keychain fail | Mất 18 MiB proof | Durable migration and recovery |
| Retry với operation ID khác khi ACK loss | Trùng receipt | Immutable `op-73` + server dedup |
| Nhìn 231/240 green rồi GO | Che P0/NOT_RUN | Severity-based mandatory gates |
| App Store shows build nhưng rollout disabled | User không nhận update | Verify region/cohort availability |
| Tuyên bố update installed từ user mở Store link | URL ≠ installed binary | Read actual CFBundleVersion after relaunch |

### 29.4. Incident mẫu có trạng thái minh bạch

~~~yaml
incident: "DELIVERY-IOS-ARCHIVE-001"
status: "NOT_RUN"
sourceRevision: "REPLACE_VERIFIED_SHA"
scheme: "Delivery"
archiveConfiguration: "Release"
xcodeAndSdkRequirement: "NOT_VERIFIED"
bundleId: "com.example.delivery"
build: "421"
teamId: "DEMO123456"
signingValidity: "NOT_VERIFIED"
signedEntitlements: "NOT_VERIFIED"
dSymUuidMatching: "NOT_VERIFIED"
exportMethod: "app-store-connect (TO_VERIFY_WITH_XCODE)"
ipaSha256: "NOT_CAPTURED"
appStoreConnectBuildId: "NOT_CAPTURED"
processingStatus: "NOT_STARTED"
testFlightDistribution: "NOT_RUN"
proof18MiBMigration: "NOT_RUN"
accountBOrder73Forbidden: "NOT_RUN"
op73Idempotency: "NOT_RUN"
reviewStatus: "NOT_SUBMITTED"
decision: "NO_GO_UNTIL_EVIDENCE"
owner: "release-engineering"
~~~

Đây là **mẫu ghi incident/release**, không phải sự cố hoặc execution thực. Không đưa Apple Distribution private key, App Store Connect token, proof/customer images, raw user IDs vào log/ticket. Nếu một device không cài bản 421 được do iOS version/region/channel, cần lưu hỗ trợ và không khuyên user xóa app khi `op-73` chưa đồng bộ.

### 29.5. Quyết định khi không thể phát hành ngay

- **Chưa có signing certificate/profile**: `BLOCKED_INFRA`; không ký bằng identity lạ/đổi Team để vượt.
- **Xcode SDK cũ hơn chính sách**: `FAIL_POLICY`; nâng toolchain và test các behavior changes.
- **ASC processing fail do privacy manifest/SDK**: `FAIL_POLICY`; sửa dependencies/manifest, tạo candidate mới khi code đổi.
- **App đã được xử lý nhưng external beta group chưa approved**: `BLOCKED_DISTRIBUTION`, không báo beta đã public.
- **Migration làm mất proof hoặc B thấy data A**: **P0 NO_GO**, xử lý privacy/data trước.
- **Store phát hiện crash spike sau rollout**: cân nhắc pause/phased distribution, server compatibility/feature controls, hotfix và support; **không** giả có thể ngay lập tức downgrade mọi máy đã cập nhật.

## 30. Nguồn chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Apple: project, archive, distribution và SDK requirements

- Apple Developer — [Preparing your app for distribution](https://developer.apple.com/documentation/xcode/preparing-your-app-for-distribution): bundle ID, Team, `CFBundleShortVersionString`/`CFBundleVersion`, supported destinations, icons/launch screen và usage descriptions.
- Apple Developer — [Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): tạo archive, Validate App, TestFlight/Internal Only, App Store Connect, Release Testing và cloud-managed signing.
- Apple Developer — [Distribution overview](https://developer.apple.com/documentation/xcode/distribution): lifecycle của archive, export và kênh Store/Enterprise/Mac trực tiếp.
- Apple Developer — [Distributing apps to your development devices](https://developer.apple.com/documentation/xcode/distributing-apps-to-your-development-devices): Debugging/Release Testing, registered devices và Ad Hoc provisioning.
- Apple Developer — [Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): test bản Release thực, không nhầm debug simulator.
- Apple Developer — [SDK minimum requirements effective Apr 28, 2026](https://developer.apple.com/support/upcoming-requirements/requirement-20260428a): App Store Connect upload cần **Xcode26+ cùng SDK26 phù hợp**.
- Apple Developer — [Upcoming requirements](https://developer.apple.com/support/upcoming-requirements/): **từ 09/09/2026**, iOS/iPadOS apps upload cần target iOS13 trở lên, cùng các yêu cầu cập nhật khác.
- Apple Developer — [Archive export files](https://help.apple.com/xcode/mac/current/en.lproj/deva1f2ab5a2.html): `ExportOptions.plist`, `DistributionSummary.plist`, `Packaging.log`, IPA export và App Thinning reports.
- Apple Developer — [Xcode build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference): `CODE_SIGN_STYLE`, `CODE_SIGN_ENTITLEMENTS`, `DEVELOPMENT_TEAM`, optimization và build configuration.
- Apple Developer — [Using the latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format): iOS signature/DER entitlements/nested code và App Store Connect verification/re-signing.
- Apple Developer — [App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile): explicit App ID, distribution certificate, automatic vs manual provisioning.
- Apple Developer — [Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): `DWARF with dSYM File`, Mach-O UUID và đúng symbol file.
- Apple Developer — [Diagnosing issues using crash reports](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): giữ archive và dùng symbolication per build.

### 30.2. App Store Connect/TestFlight/App Review và compliance

- Apple Developer — [Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds): Xcode/Transporter, roles, processing và build association.
- Apple Developer — [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/): internal/external test groups, 90-day test duration, beta review và feedback.
- Apple Developer — [Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/): **TestFlight Internal Only** không được dùng external testing/public App Store submission.
- Apple Developer — [Overview of submitting apps for review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/overview-of-submitting-for-review/): workflow chọn build/metadata/review.
- Apple Developer — [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): kỹ thuật, quyền riêng tư, UX và mô hình nghiệp vụ cần tuân theo.
- Apple Developer — [Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/): danh sách SDK thuộc diện privacy manifest/signatures và yêu cầu khi tích hợp.
- Apple Developer — [Adding a privacy manifest](https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk): `PrivacyInfo.xcprivacy` schema và required-reason API declarations.
- Apple Developer — [Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files): các keys và data-use disclosures của app/SDK.
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/): dữ liệu thu thập/tracking và App Store listing disclosures.
- Apple Developer — [Encryption and export compliance](https://developer.apple.com/help/app-store-connect/manage-app-information/determine-and-upload-app-encryption-documentation): thông tin mã hóa/xuất khẩu theo chức năng thật.
- Apple Developer — [StoreKit testing in Xcode](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-xcode): local StoreKit tests không thay production transaction.
- Apple Developer — [App Attest](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server): runtime app attestation là lớp khác với OS code signing và tenant authorization.
- GitHub Docs — [Secure use of GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use): quyền CI tối thiểu, ranh giới untrusted PR, protect secrets.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): mobile threat models/privacy/test practices.

**Cập nhật theo thời điểm:** Các tên phân phối, `xcodebuild -exportArchive` method, chính sách SDK/Xcode, privacy manifests và SDK signature rules có thể thay đổi. Bài ghi nhận các mốc Apple áp dụng **tới 15/12/2026**, nhưng khi triển khai dự án thật vẫn phải kiểm Apple Developer/App Store Connect và `xcodebuild -help` trên toolchain đang dùng; không chỉ áp một plist từ bài giảng mà bỏ validation.

### 30.3. Hai mươi câu hỏi tự kiểm

1. Vì sao bấm **Run** thành công trong Xcode chưa chứng minh App Store archive sẵn sàng?
2. Archive, exported IPA và App Store-installed app khác nhau ở điểm nào?
3. Team ID/App ID/certificate/provisioning profile/signed entitlements có vai trò gì khác?
4. Dựa vào đâu biết Archive action dùng Release thay vì Debug?
5. `CFBundleShortVersionString` và `CFBundleVersion` có được dùng hoán đổi không?
6. Tại sao iOS17 deployment target vẫn có thể build bằng SDK iOS26?
7. Theo chính sách có hiệu lực 15/12/2026, Xcode/SDK upload tối thiểu là gì?
8. Mốc 09/09/2026 về minimum iOS upload có nghĩa gì và không có nghĩa gì?
9. TestFlight Internal Only có được submit external testers/App Review public không?
10. Vì sao `codesign --verify` PASS chưa đủ để khẳng định đúng App Store Team/app record?
11. Dùng `ExportOptions.plist` có tên method cũ mà không kiểm `xcodebuild -help` có rủi ro gì?
12. Tại sao App Store-installed signature có thể khác archive code signature?
13. Archive/IPA cùng source Git SHA nhưng SHA-256 khác nhau có luôn là tampering không?
14. Một `dSYM` chỉ khớp crash binary theo build number hay theo UUID nào?
15. `PrivacyInfo.xcprivacy` và required-reason APIs có thể khiến App Store processing fail thế nào?
16. TestFlight sandbox IAP chứng minh production IAP đã tính tiền thật chưa?
17. Khi build421 Keychain group đổi khiến không đọc `proof-73`, có nên xóa outbox không?
18. Khi A logout/B login, app ký chính thức có tự ngăn B xem ảnh A không?
19. Nếu server đã commit `op-73` nhưng ACK mất, điều kiện nào bảo đảm chỉ một `BB-73`?
20. Khi archive/signing PASS nhưng device tests NOT_RUN và privacy P0 FAIL, kết luận GO/NO_GO?

**Tự đối chiếu:** (1) Release schemes/compile/signing/export/Store processing khác; (2) archive diagnostics, IPA export, Apple re-signed distributed binary; (3) quyền/team/certificate/profile/capability không hoán đổi; (4) shared scheme Edit Scheme Archive config và actual build settings; (5) không; (6) compile SDK khác min runtime OS, có `#available`; (7) **Xcode26+/SDK26+** từ 28/04/2026; (8) iOS/iPadOS apps upload phải target iOS13+, không có nghĩa min deployment phải bằng SDK26; (9) không; (10) phải đối chiếu expected Team/bundle/entitlements và channel; (11) export method validation fail; (12) ASC verify và re-signs; (13) không, khác artifacts/packaging nhưng cần provenance; (14) Mach-O UUID khớp dSYM UUID; (15) invalid schemas/SDK requirements; (16) không, sandbox khác production; (17) không, recovery/reauth/migration; (18) không, backend authorization và local owner checks; (19) server dedup immutable operation key; (20) **NO_GO**.

### 30.4. Mười nguyên tắc cần giữ khi phát hành iOS

1. **Archive Release/device đúng scheme** trước khi chọn kênh.
2. **Bundle ID + version/build + Team/App ID** xác định ứng dụng được upload, không phải tên IPA.
3. **Certificate/profile/entitlements** phải khớp method; development signing không thay App Store signing.
4. **App Store Connect, TestFlight Internal Only và Release Testing** không hoán đổi.
5. **Archive, exported IPA, ASC build và Apple-distributed binary** là các giai đoạn khác nhau.
6. **Kiểm codesign/nested code/entitlements, dSYM UUID và artifact hash** theo đúng chặng.
7. **Privacy manifest/third-party SDKs/App Review metadata** là cổng riêng ngoài code compile.
8. **macOS CI signing cần protected credentials**, PR untrusted không được cầm khóa phân phối.
9. **Cập nhật phải giữ dữ liệu ngoại tuyến và quyền tài khoản**: A proof18MiB, B không thấy A, op-73 một receipt.
10. **Chỉ công bố trạng thái dựa trên evidence**: archive PASS ≠ upload PASS ≠ processing complete ≠ TestFlight available ≠ Review approved ≠ distributed.

**Kết luận:** chuẩn bị **archive và bản ký phù hợp kênh App Store** không phải là nhấn “Archive” một lần rồi coi như sản phẩm đã phát hành. Quy trình đúng bắt đầu từ **scheme Release + iOS device archive**, cấu hình **bundle ID/version/build/SDK** và Apple Team, chọn **automatic/cloud-managed hoặc manual distribution signing**, kiểm chứng **provisioning/entitlements/nested code**, rồi **Validate/Export/Upload** theo đúng method. Kế tiếp là **App Store Connect processing, TestFlight beta, App Review và storefront release** — mỗi chặng có trạng thái, signer và bằng chứng riêng. Một binary đã ký hợp lệ cũng có thể vi phạm privacy, mất file staged hoặc hiển thị chứng từ tài khoản A cho B: vì thế bài thực hành luôn kiểm **`proof-73` 18 MiB, owner A/B và idempotent `op-73`**. Người làm release phải giữ archive/dSYMs, phiên bản Xcode, artifact digests và kết quả QA của **đúng candidate**, không chuyển mọi ô test thành PASS bằng tay.

**Phạm vi hoàn thành:** Đây là **tài liệu Markdown được biên soạn cho một bài**, chưa chạy `xcodebuild` hoặc `codesign` trên project thật, chưa ký certificate thật, chưa dùng thiết bị/TestFlight/App Store Connect/App Review và **chưa chạy vòng QA học thuật STEP 6**.

