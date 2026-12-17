# Kiểm tra bundle ID, version, build number và capability

Một ứng dụng iOS có thể **biên dịch thành công, ký được và có file IPA** nhưng vẫn không thể upload lên App Store Connect, không nhận được push notifications, Universal Links không mở ứng dụng hoặc một Share Extension không đọc được tệp chung. Những lỗi này thường bắt nguồn từ **Bundle ID**, **version/build number** hoặc **capabilities/entitlements** không khớp giữa project Xcode, Apple Developer account, provisioning profile, binary đã xuất và App Store Connect.

Bài **“Kiểm tra bundle ID, version, build number và capability”** thuộc chương **Phát hành iOS** của module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời hiểu khi nào chọn giải pháp đa nền tảng. Trọng tâm ở đây là **preflight kiểm nhận dạng app và quyền đã ký trên iOS** trước TestFlight/App Store, không phải tạo tài khoản Apple hay hướng dẫn nhấn Publish mà thiếu xác minh.

Tình huống xuyên suốt là ứng dụng giả định **FieldNotes** dành cho kỹ thuật viên: lưu phiếu ngoại tuyến, đính kèm ảnh, đồng bộ bằng background tasks, gửi push thông báo trạng thái và mở phiếu qua Universal Links. Bản production giả định có **Bundle ID com.example.fieldnotes**, Share Extension **com.example.fieldnotes.share**, App Group **group.com.example.fieldnotes**. Đây là **mã minh họa**, không có App ID, certificate, provisioning profile, Team ID hoặc binary thật được cung cấp. Lệnh shell/Xcode trong bài là ví dụ để chạy trong môi trường macOS đã cấu hình; **không lệnh nào được thực thi khi viết bài**.

**Nguyên tắc:** project là **expected**; dữ liệu trong binary archive/export và chữ ký là **observed**; so với App Store Connect/Developer portal/provisioning profile rồi kiểm chứng mới gọi **verified**. Điểm không khớp hoặc bằng chứng bắt buộc còn thiếu phải chặn bước upload/phát hành cho tới khi điều tra xong.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **Bundle ID**, App ID, Team ID, App Store Connect App ID, SKU và application identifier entitlement.
2. Đọc Bundle ID từ target và từ **Info.plist thực trong xcarchive/IPA**.
3. Kiểm **Bundle ID trong App Store Connect khớp Bundle ID của build** và biết tác động sau khi đã upload.
4. Phân biệt **CFBundleShortVersionString** (marketing version) với **CFBundleVersion** (build number/string).
5. Xác minh tổ hợp **Bundle ID + version + build string**, kiểm upload history tránh trùng.
6. Hiểu **PRODUCT_BUNDLE_IDENTIFIER, MARKETING_VERSION, CURRENT_PROJECT_VERSION** và generated Info.plist.
7. Kiểm Release scheme/configuration, target, archive settings và **exported IPA thực**.
8. Phân biệt Xcode Signing & Capabilities, entitlement file, **actual signed entitlements**, App ID allowlist và provisioning profile.
9. Biết thay capability trên App ID có thể yêu cầu **tạo lại provisioning profile**.
10. Kiểm **Team ID, signing certificate, profile UUID/type/expiry** đúng distribution channel.
11. Kiểm **application-identifier, keychain-access-groups, App Groups**.
12. Kiểm **aps-environment** và production/sandbox APNs context.
13. Kiểm **Associated Domains** cùng cấu hình AASA website cho Universal Links.
14. Kiểm iCloud, Sign in with Apple, Push Notifications, In-App Purchase và service setup ngoài entitlement.
15. Phân biệt **Background Modes/Info.plist** với entitlements và constraints tác vụ nền.
16. Phân biệt usage descriptions/permissions (camera/photos/location) với capabilities.
17. Kiểm target phụ: **Share Extension, Notification Service Extension, Widgets, App Clips**.
18. Không giả extension thừa hưởng mọi quyền của main app.
19. Dùng macOS tools đọc **Info.plist, signature, entitlements, profile, SHA-256** từ đúng artifact.
20. Xây **CI gate** so expected/observed, fail-closed khi app identity/version/capability sai.
21. Phân tích lỗi duplicate build, sai APNs environment, App Group drift, domain thiếu.
22. Phân biệt App Store Connect upload accepted, TestFlight processed và App Store released.
23. Tạo manifest có **commit, Xcode run, archive, IPA, signing, provider IDs**.
24. Kiểm version/identity/entitlements lần cuối **sau export**, không chỉ source.
25. Giải bài FieldNotes và test matrices có kiểm số liệu.

## 2. Năm lớp nhận dạng và quyền phải khớp

Một release có ít nhất năm lớp; lỗi thường xảy ra khi người phát hành thấy đúng một lớp rồi kết luận các lớp còn lại cũng đúng.

| Lớp | Ví dụ FieldNotes | Nguồn xác minh |
|---|---|---|
| **Xcode target** | PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes | Resolved Build Settings của Release |
| **Built app** | CFBundleIdentifier/ShortVersionString/Version | Info.plist trong xcarchive/IPA |
| **Code signature** | Actual entitlements/certificate | codesign và signing evidence |
| **Developer account** | Explicit App ID, capability allowlist, profiles, Team | Certificates, Identifiers & Profiles |
| **App Store Connect** | App record Bundle ID, version, build string | Provider UI/API và receipts |

**Lớp thứ sáu khi publish:** store processing, TestFlight group, review, distribution. Upload xong chưa chứng minh build đã available.

### 2.1. Vì sao phải đọc actual binary?

Trong Xcode, Build Settings có thể bị override bởi **xcconfig, command-line flags, schemes hoặc CI**. Generated Info.plist có giá trị đã expand; export có thể thay ký. Chỉ đọc source Info.plist dễ bỏ sót Bundle ID/version/entitlements **thực có mặt trong IPA upload**.

### 2.2. Mô hình expected–observed–verified

~~~text
Expected:
  Release policy -> BundleID/version/buildNumber/capabilities

Observed:
  Xcode resolved build settings
  Archive Info.plist + signed entitlements
  Exported IPA Info.plist + signed entitlements
  Developer App ID/profile + App Store Connect records

Verified:
  Correct target and app identity match
  Signature/profile/Team/capability agree
  Version/build uniqueness and upload eligibility
  Submitted artifact digest = approved IPA digest
~~~

### 2.3. Khi nào dùng N/A?

Ứng dụng không dùng iCloud, App Groups hoặc Push thì field tương ứng có thể **NOT_APPLICABLE**, kèm lý do. Nếu không đọc được profile UUID hoặc App Store build records mà đó là dữ liệu required, dùng **UNKNOWN/BLOCKED**, không tự tạo UUID/hồ sơ giả.

### 2.4. Bộ ID mẫu FieldNotes

~~~text
Developer team:          TEAM_FIELDNOTES (placeholder)
Main app Bundle ID:      com.example.fieldnotes
Share Extension ID:      com.example.fieldnotes.share
App Group:               group.com.example.fieldnotes
Universal Link domain:   notes.example.invalid
APNs for distribution:   production
Marketing version:       2.4.0
Build number:            2407
~~~

Các chuỗi là fixtures. Từng target có Info.plist, signing/entitlements và profile riêng khi applicable.

## 3. Bundle ID là danh tính hệ thống, không phải tên ứng dụng

**CFBundleIdentifier** là chuỗi định danh app sử dụng trên iOS và App Store Connect, ví dụ **com.example.fieldnotes**. Nó khác display name, SKU, Team ID, marketing version hay numeric App Store app ID.

### 3.1. Bundle ID từ Xcode Build Settings

~~~text
TARGET: FieldNotes
CONFIGURATION: Release
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
MARKETING_VERSION = 2.4.0
CURRENT_PROJECT_VERSION = 2407
~~~

Một project có thể cấu hình Info.plist từ **$(PRODUCT_BUNDLE_IDENTIFIER)** hoặc generated settings. Tùy Xcode version, cách sinh file plist khác nhau; cần kiểm **resolved value của Release target** và Info.plist trong archive/IPA.

### 3.2. Display name không đồng nghĩa Bundle ID

**CFBundleDisplayName** có thể được địa phương hóa hoặc đổi marketing mà không đổi CFBundleIdentifier. Đổi Bundle ID ảnh hưởng app identity, app data container, keychain groups, APNs tokens, Universal Links, provision và App Store records. **Không đổi Bundle ID production chỉ để đổi tên hiển thị.**

### 3.3. App Store Connect yêu cầu match

Apple nêu rõ Bundle ID trong App Store Connect **phải khớp Bundle ID trong Xcode build**; sau khi upload build, thuộc tính Bundle ID của app record không thể thay dễ dàng. Preflight cần đối chiếu App Store Connect app record với actual app bundle **trước upload đầu tiên**. Nếu sai, xử lý bằng quy trình Apple phù hợp, không sửa IPA tùy tiện rồi gắn vào app record cũ.

### 3.4. Extensions có Bundle ID riêng

Share, Notification Service, Widget và App Clip targets có bundle identifiers riêng theo quy tắc platform, cùng profile/capabilities riêng nếu áp dụng. Không dùng Bundle ID chính cho mọi appex. Khi thêm target, cập nhật inventory và kiểm các nested bundles trong signed archive/IPA.

### 3.5. Debug, staging và production

Ví dụ:
- Debug: **com.example.fieldnotes.dev**
- Staging: **com.example.fieldnotes.staging**
- Production: **com.example.fieldnotes**

Mỗi app identity cần Developer portal/profiles phù hợp và có thể cần App Store records riêng nếu upload. **Không** dùng staging Bundle ID cho production chỉ vì backend URL đang là production.

### 3.6. Bundle ID đúng chưa chứng minh authorization

FieldNotes vẫn cần backend kiểm USER-B không đọc phiếu USER-A, và cache phải tách user/tenant. Một Bundle ID đúng không bảo đảm data isolation. Preflight release và security tests là hai lớp khác.

## 4. App ID, Team ID, App Store Connect App ID và SKU

### 4.1. Explicit và wildcard App ID

Trong Apple Developer account, **explicit App ID** dành cho một app; **wildcard App ID** cho một nhóm apps. Nhiều capabilities cần explicit App ID và không được wildcard hỗ trợ. FieldNotes dự kiến dùng Push, App Groups, Associated Domains: phải kiểm eligibility và cấu hình explicit identities theo target.

### 4.2. Application identifier entitlement

**application-identifier** trong ký mã thường kết hợp **App ID Prefix + Bundle ID**. Không hardcode giả định mọi App ID Prefix nhất thiết bằng Team ID, vì tài khoản/profiles lịch sử có thể khác. Đọc actual signed entitlement và so với provisioning policy.

### 4.3. App Store Connect ID và SKU

App Store Connect có numeric Apple ID và **SKU** do đội đặt để tracking. Đây không phải CFBundleIdentifier, cũng không thay Team ID, certificate hay build string. Lưu trong các trường release manifest khác nhau.

### 4.4. Team ID và membership

Một developer có thể thuộc nhiều Apple Developer teams. Chọn nhầm Team trong Xcode có thể dẫn tới profile, keychain/App Group entitlements hoặc upload permissions sai. CI phải đối chiếu **expectedTeam** với actual signature/profile/team context, không nhìn mỗi tên project.

### 4.5. App ID capability allowlist

Theo Apple, capabilities bật trên App ID là **allowlist** những quyền app có thể dùng; Xcode Signing & Capabilities cấu hình request trên target. Bật trong portal không tự khiến chức năng hoạt động; nhiều services cần thêm App Store Connect, domain hoặc backend configuration.

### 4.6. Đổi capability có thể làm profile cũ không hợp lệ

Khi App ID capabilities thay đổi, provisioning profiles dùng App ID đó có thể phải **regenerate/refresh**. Nếu manual signing CI vẫn cầm cached old profile, archive/export có thể fail hoặc ký ra entitlement mismatch. Ghi profile UUID/expiry và xác minh lại sau khi đổi capability.

## 5. Version và build number: hai trường khác vai trò

Apple dùng **CFBundleShortVersionString** cho version hiển thị và **CFBundleVersion** cho build string. App Store Connect liên kết một build bằng tổ hợp **Bundle ID + version number + build string**. Cần kiểm cả hai; kiểm mỗi marketing version là thiếu.

### 5.1. CFBundleShortVersionString — marketing version

Ví dụ **2.4.0** thể hiện release cho người dùng, thường theo các thành phần major/minor/patch; format phải tuân thủ yêu cầu Apple hiện hành. Khi phát bản phiên bản mới của ứng dụng, tạo version record tương ứng trên App Store Connect. **Không dùng bản 2.4.0 để ngụ ý một commit duy nhất**; nhiều builds có thể cùng marketing version.

### 5.2. CFBundleVersion — build string

Ví dụ **2407**, **2408** hoặc chuỗi số dạng x.y.z nếu đáp ứng quy tắc áp dụng. Build string phục vụ phân biệt các builds cùng version. Trong pipeline upload, mỗi lần gửi binary mới cần **chọn build string hợp lệ và chưa va chạm trong phạm vi App Store Connect của app/version**. Không chỉ dựa thời gian máy local; tốt hơn dùng build counter có điều phối và truy vấn lịch sử upload.

### 5.3. Hai giá trị không nhất thiết cùng nhịp

| Phiên bản marketing | Build | Diễn giải |
|---|---|---|
| **2.4.0** | **2407** | Candidate internal đầu |
| **2.4.0** | **2408** | Candidate sửa lỗi trong cùng version |
| **2.4.0** | **2409** | Candidate nộp review |
| **2.4.1** | **2410** | Version patch sau phát hành |
| **2.5.0** | **2500** | Feature release theo kế hoạch |

Bảng chỉ minh họa numbering scheme, không phải yêu cầu Apple phải chuyển **2.4.1 -> build 2410**. Policy có thể chọn monotonically increasing build counter trên mọi app versions để đơn giản; vẫn phải tuân thủ Apple provider rules của từng nền tảng/thời điểm.

### 5.4. Những lỗi phổ biến

- Đổi **MARKETING_VERSION** nhưng quên cập nhật **CURRENT_PROJECT_VERSION**, dẫn tới build string đã upload trước đó.
- Xcode project Debug đúng version nhưng Release có override khác.
- CI cập nhật version sau khi archive, làm metadata manifest không bằng app bytes.
- Share Extension có build string/version không phù hợp validation/distribution requirement.
- Two parallel release pipelines lấy cùng build counter, cả hai muốn upload **2.4.0 (2408)**.
- Thử nghiệm TestFlight upload trước đó đã chiếm build string mà team quên kiểm.

### 5.5. Không coi build number là source SHA

Build 2408 cho biết chuỗi build theo chính sách nội bộ, **không chứng minh commit cụ thể**. Release manifest phải lưu thêm Git full SHA, Xcode run/attempt, archive/export IPA SHA và signing evidence. Ngược lại, same source commit có thể tạo hai builds với numbers hoặc code signing khác nhau.

### 5.6. Khi nào giữ hoặc tăng build number?

Theo workflow thông thường, **mỗi lần upload binary mới** cho cùng version phải phân biệt build string và đáp ứng App Store Connect rules. Khi archive lại để phát candidate khác, hãy kiểm upload history và dùng build number mới nếu cần. Khi chỉ **promote cùng build đã xử lý** từ TestFlight sang App Store review, không tự rebuild để thay build string; đó là action phân phối trên cùng provider build identity.

## 6. Khóa ba thành phần của một build trên App Store Connect

Từ Apple App Store Connect Help: một build được nhận diện bằng **Bundle ID, version number và build string**. Ngoài tổ hợp này, quản trị vận hành nên dùng **provider build ID**, content hash và CI build attempt để chống mơ hồ.

### 6.1. Ví dụ hai bản hợp lệ khác nhau

~~~text
Build A:
  Bundle ID: com.example.fieldnotes
  CFBundleShortVersionString: 2.4.0
  CFBundleVersion: 2407
  IPA sha256: HASH-A (symbolic)
  CI source: COMMIT-C1

Build B:
  Bundle ID: com.example.fieldnotes
  CFBundleShortVersionString: 2.4.0
  CFBundleVersion: 2408
  IPA sha256: HASH-B (symbolic)
  CI source: COMMIT-C2
~~~

Hai builds có marketing version giống nhưng build string khác nên được phân biệt. **HASH-A/HASH-B** là ký hiệu, không phải SHA-256 thật và không được dùng làm fixture ký số thực.

### 6.2. Trùng tổ hợp khi upload

Nếu app record đã có build **(com.example.fieldnotes, 2.4.0, 2408)**, việc upload một IPA mới với đúng bộ ba có thể bị từ chối hoặc không tạo build mới theo provider policy. Điều tra provider history thay vì xóa record cũ hay tự giả status processing failed. Nếu upload command timeout, truy vấn provider state trước khi thử lại.

### 6.3. Không tạo app mới chỉ vì build string trùng

Bundle ID xác định app record; build string khác dùng cho binary revision. Không đổi Bundle ID thành **com.example.fieldnotes2** để né duplicate build, vì đó là **app identity mới** và có thể làm mất đường cập nhật, account/services, keychain, data và links.

### 6.4. App Store Connect App ID khác Bundle ID

App Store Connect có App ID số do Apple cấp. Khi tra history qua API, gắn **app record ID + bundle ID + version/build + provider build ID**. Một sai sót chọn nhầm account/team/app record có thể không được phát hiện nếu chỉ dựa marketing version.

### 6.5. TestFlight build và production version record

Một build được upload/processed có thể được đưa vào TestFlight, rồi chọn cho App Store review nếu đáp ứng yêu cầu. **App Store approved/released** là trạng thái riêng; không coi việc tester nhìn thấy build là người dùng production đã nhận. Ghi **provider build ID, TestFlight group, app version record, review/release state** riêng.

### 6.6. Có bao nhiêu build được phép cùng marketing version?

Có thể có nhiều builds trong cùng version, nhưng build strings phải được quản lý theo quy tắc provider. Khi cần chính xác eligibility, dùng App Store Connect Help/API theo account và Xcode version. **Không hardcode giới hạn số builds hoặc thời gian chờ review** nếu không có official evidence.

## 7. Cấu hình version trong Xcode và CI: resolved value mới đáng tin

Cùng một target có thể có Debug, AdHoc, Release configurations; scheme của FieldNotes có thể map Archive action sang Release nhưng Test action sang Debug. Build settings, xcconfig và CLI overrides xác định giá trị cuối cùng.

### 7.1. Những tên build settings hay gặp

| Setting | Mục đích |
|---|---|
| **PRODUCT_BUNDLE_IDENTIFIER** | Bundle ID của target |
| **MARKETING_VERSION** | Version hiển thị (thường dùng cho CFBundleShortVersionString) |
| **CURRENT_PROJECT_VERSION** | Apple Generic Versioning build number (thường dùng CFBundleVersion) |
| **INFOPLIST_FILE** | Source Info.plist nếu cấu hình bằng file |
| **GENERATE_INFOPLIST_FILE** | Generated Info.plist behavior tùy Xcode |
| **INFOPLIST_KEY-prefixed settings** | Generated Info.plist key overrides theo Xcode |
| **CODE_SIGN_STYLE** | Automatic/Manual signing |
| **DEVELOPMENT_TEAM** | Chọn developer team |
| **CODE_SIGN_ENTITLEMENTS** | Source entitlement file được dùng khi ký |

Một số dự án custom scripts có thể ghi Info.plist khác logic phổ biến. **Kiểm file đã build** thay vì giả từng setting luôn được đưa đúng vào artifact.

### 7.2. Ví dụ xcconfig theo environment

~~~text
// Release.xcconfig — illustration only.
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
MARKETING_VERSION = 2.4.0
CURRENT_PROJECT_VERSION = 2408
DEVELOPMENT_TEAM = TEAM_PLACEHOLDER
~~~

Không dùng literal Team placeholder để ký thật. File này chỉ là source config; CI phải kiểm correct scheme/configuration, source commit và actual signed IPA. Đừng để staging xcconfig được Include/Override sau Release rồi upload sai ID.

### 7.3. Lệnh xem resolved build settings

~~~bash
# From a configured project on macOS with Xcode.
xcodebuild -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -configuration Release \
  -showBuildSettings -json
~~~

Lệnh trả nhiều settings/targets; parser cần chọn đúng **target FieldNotes**, không lấy entry đầu tùy tiện. Nếu project dùng workspace/CocoaPods, dùng workspace và scheme tương ứng. Ghi output đã sanitize vào artifact report để kiểm hậu kỳ; không lộ secrets từ custom build settings.

### 7.4. agvtool chỉ dùng khi project hỗ trợ

~~~bash
# Verify configuration before running in a real repository.
xcrun agvtool what-version -terse
xcrun agvtool what-marketing-version -terse

# Example mutation command (NOT executed for this lesson):
xcrun agvtool new-version -all 2408
~~~

**agvtool** phụ thuộc project thiết lập Apple Generic Versioning/CURRENT_PROJECT_VERSION đúng. Lệnh new-version **chỉnh file dự án** nên không chạy bừa trong protected release job hoặc ghi đè source sau commit đã approve. Nếu CI tự cấp build number, hãy chọn cách update có audit, build input identity và source policy rõ ràng.

### 7.5. Không patch IPA để đổi CFBundleVersion

IPA chứa app bundle được ký; sửa Info.plist bên trong **sau ký sẽ làm hỏng chữ ký hoặc khiến signing identity/provenance thay đổi**. Cách đúng là sửa source/build settings rồi build/archive/export/ký lại, tạo **artifact mới** với hash mới, test và phê duyệt lại theo policy.

### 7.6. Không coi archive thành công nghĩa version accepted

Xcode archive có thể tạo app với duplicate build number; lỗi có thể xuất hiện khi validate/upload, hoặc provider processing. CI nên **preflight local actual Info.plist + kiểm App Store Connect lịch sử build** trước upload để phát hiện sớm; provider vẫn là nguồn có thẩm quyền cuối cùng.

## 8. Kiểm version/build trong app bundle đã tạo

Sau archive/export, sử dụng plist tools trên macOS để đọc giá trị **actual**. Đây là điểm mạnh hơn việc chỉ xem Xcode Build Settings.

### 8.1. Bản archive

Một xcarchive thường có đường dẫn dạng:

~~~text
FieldNotes.xcarchive/
  Info.plist                         archive metadata
  Products/
    Applications/
      FieldNotes.app/
        Info.plist                   actual main app bundle metadata
        FieldNotes
        PlugIns/
          FieldNotesShare.appex/
            Info.plist               extension metadata
        embedded.mobileprovision     when present/applicable
  dSYMs/
~~~

Không mặc định tên executable/extension/path giống ví dụ; kiểm archive contents thực. Không dùng xcarchive root Info.plist thay **main .app Info.plist** để đọc CFBundleIdentifier.

### 8.2. Lệnh đọc plist bằng PlistBuddy

~~~bash
APP="FieldNotes.xcarchive/Products/Applications/FieldNotes.app"
INFO="$APP/Info.plist"

/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" "$INFO"
/usr/libexec/PlistBuddy -c "Print :CFBundleShortVersionString" "$INFO"
/usr/libexec/PlistBuddy -c "Print :CFBundleVersion" "$INFO"
~~~

Đây là macOS commands, dùng path giả định. Script production phải fail nếu Info.plist không tồn tại, key missing, lệnh trả non-zero, hoặc output không đúng expected; không dùng fallback empty rồi báo pass.

### 8.3. IPA được upload

IPA là một archive, thường có **Payload/FieldNotes.app/**. Giải nén vào **temporary directory an toàn**, xác minh binary path và đọc các Info.plist của main app cùng nested extensions. Không sửa/xuất lại file IPA đã approve chỉ để inspect.

~~~bash
# Illustrative only. Confirm archive and output paths.
mkdir -p ./tmp-ipa-inspect
unzip -q FieldNotes-AppStore.ipa -d ./tmp-ipa-inspect

INFO="./tmp-ipa-inspect/Payload/FieldNotes.app/Info.plist"
/usr/libexec/PlistBuddy -c "Print :CFBundleIdentifier" "$INFO"
/usr/libexec/PlistBuddy -c "Print :CFBundleShortVersionString" "$INFO"
/usr/libexec/PlistBuddy -c "Print :CFBundleVersion" "$INFO"
~~~

**Lưu ý an toàn:** IPA/ZIP có thể chứa paths bất thường khi lấy từ nguồn không đáng tin; dùng validated archive tool, path controls, sandbox và giới hạn size trước extraction. Script minh họa này không xử lý mọi archive threat/edge case.

### 8.4. Thông tin không nên dựa trên directory name

Tệp tên **FieldNotes-AppStore.ipa** có thể chứa Bundle ID staging; artifact name không chứng minh app identity. Ngược lại, Bundle ID đúng nhưng CFBundleVersion bị trùng vẫn không thành upload hợp lệ. **Ba trường cần đọc cùng nhau**, kèm signature/capability checks.

### 8.5. Đối chiếu trước và sau export

Một archive có Bundle ID đúng nhưng ExportOptions/profiles sai có thể làm signed entitlements/profile final IPA lệch. Đọc cả archive và exported IPA; nếu khác ngoài dự kiến, ghi mismatch và chặn. Không mặc định archive hash và IPA hash giống nhau vì formats và signing khác nhau.

### 8.6. Retention và artifact ID

Ghi **IPA SHA-256**, exact byte size, CI run/attempt, source commit, Xcode build, version/build/app ID, certificate metadata và store submission reference. Tên file không là khóa bất biến. Nếu IPA được rebuild, tạo artifact record mới, không ghi đè release history.

## 9. Capability, entitlement, App ID service và runtime permission khác nhau

**Capability** là cấu hình bật khả năng sử dụng dịch vụ Apple cho một target. **Entitlement** là thông tin quyền/capability được ký trong executable. **App ID service allowlist** và **provisioning profile** giới hạn những gì code signing có thể khai báo. **Runtime permission** do người dùng/hệ thống cấp tại thời điểm sử dụng. Không được gộp thành một checkbox.

### 9.1. Bốn góc nhìn cho cùng một tính năng

| Góc nhìn | Câu hỏi | Nguồn |
|---|---|---|
| **Xcode target capability** | Đã yêu cầu dịch vụ chưa? | Signing & Capabilities, build settings/entitlements file |
| **Apple Developer App ID** | App ID được phép dùng dịch vụ chưa? | Certificates, Identifiers & Profiles |
| **Actual signed entitlements** | Binary được ký với giá trị nào? | codesign -d --entitlements |
| **Runtime/backend/site** | Dịch vụ thật sự hoạt động? | APNs server, AASA website, Keychain, cloud, permissions |

Một target bật Push Notifications trong Xcode nhưng signed IPA thiếu aps-environment thì chưa đạt. Ngược lại, đã ký aps-environment production vẫn không chứng minh server APNs credentials/topic/token hoạt động.

### 9.2. Capability không luôn tạo entitlement

Theo Apple, thêm capability có thể khiến Xcode thêm entitlement hoặc chỉnh provisioning/Info.plist/framework settings. **Không phải capability nào cũng có cùng cơ chế**: Background Modes thường thể hiện qua Info.plist và API/system rules; In-App Purchase có thể cần App Store Connect service/product setup; Camera privacy là usage description/runtime permission.

### 9.3. Source entitlements và signed entitlements

Một file **FieldNotes.entitlements** trong source là yêu cầu. Xcode code signing xử lý variable expansion, provisioning context và values. Nguồn xác minh cuối cho phân phối là **actual entitlements trên signed .app/.appex trong exported IPA**. Nếu source file nói production nhưng signed binary là development, không chọn source làm sự thật.

### 9.4. Provisioning profile là allowlist/context

Profile khi applicable liên kết App ID, certificate/team, entitlements được phép, expiration và distribution model. **Entitlement được ký phải tương thích với profile và phân phối được chọn**. Automatic signing có thể tạo/chọn profiles thay vì người dùng quản lý thủ công, nhưng CI vẫn cần ghi observed identity.

### 9.5. Runtime permission khác code signing

FieldNotes muốn chụp ảnh: phải khai **NSCameraUsageDescription** thích hợp và gọi camera API đúng luồng quyền. Đây **không phải mặc định là một signed entitlement**. User có thể từ chối camera dù app ID/certificate đúng; UI cần graceful fallback. Photos Picker có mô hình quyền khác với truy cập thư viện ảnh toàn phần; không mặc định mọi import cần Photos permission.

### 9.6. Capability validation không thay security tests

Bật App Groups đúng vẫn chưa chứng minh không leak nội dung giữa tài khoản khi app switch. Bật Associated Domains đúng vẫn chưa chứng minh backend authorization của deep link. Signed entitlement là prerequisite kỹ thuật, không là permission của user đối với dữ liệu doanh nghiệp.

## 10. Kiểm entitlements thực từ archive và IPA

### 10.1. Lệnh codesign dùng trên .app

~~~bash
APP="FieldNotes.xcarchive/Products/Applications/FieldNotes.app"

# Verify signature. Non-zero means verification failed.
codesign --verify --strict --verbose=2 "$APP"

# Inspect public signing metadata; some output uses stderr.
codesign -dv --verbose=4 "$APP"

# Display signed entitlements; redirect deliberately in CI.
codesign -d --entitlements :- "$APP"
~~~

Các lệnh minh họa dành cho macOS có Apple developer tools. **codesign -d --entitlements :-** là lệnh xem entitlement, không kiểm mọi điều kiện của signing trust; cần kết hợp codesign verify, certificate/profile/binary identity và policy. Với nested code, **verify từng bundle quan trọng**, không chỉ tin --deep là đủ.

### 10.2. Các entitlement keys thường gặp

| Key | Ý nghĩa thực tế | Bẫy thường gặp |
|---|---|---|
| **application-identifier** | App ID prefix + bundle identifier | Trùng target khác hoặc prefix khác |
| **keychain-access-groups** | Nhóm Keychain items cho target | Sai prefix/group, không chia sẻ được |
| **com.apple.security.application-groups** | App Groups shared container | Host và extension không cùng group |
| **aps-environment** | APNs development hoặc production | Release dùng development thay production |
| **com.apple.developer.associated-domains** | Allowed domains theo service | Thiếu domain hoặc AASA không hợp lệ |
| **com.apple.developer.icloud-container-identifiers** | iCloud container access khi áp dụng | Sai container hoặc account setup |
| **com.apple.developer.applesignin** | Sign in with Apple entitlement khi áp dụng | Service/group configuration chưa đủ |

Entitlements có thể thay theo iOS/capability version và không phải app nào cũng có đủ. **Validator phải kiểm các keys kỳ vọng của đúng target**, không hardcode mọi key đều bắt buộc cho tất cả apps.

### 10.3. Không đoán kiểu dữ liệu

Một entitlement có thể là string, array hoặc boolean theo schema; ví dụ **aps-environment** là string trong các giá trị Apple quy định, còn App Groups là tập identifiers. CI validator phải parse property list và so typed values, không grep substring rồi báo match. Nếu entitlement output empty/unparseable, fail hoặc mark BLOCKED với error có ý nghĩa.

### 10.4. Kiểm sau export một lần nữa

Archive signing có thể khác exported App Store IPA do export options/signing management. Dù archive check PASS, **final IPA** vẫn phải được unpack/read Info.plist, verify signature, read entitlements và đối chiếu expected values. Ghi SHA-256 của final exported IPA và log evidence không chứa private keys.

### 10.5. Sai Team, sai prefix, sai App ID

Khi entitlement **application-identifier** có App ID prefix ngoài allowlist hoặc suffix không khớp Bundle ID thực, chặn release. Đừng tự cắt prefix thành 10 ký tự rồi khẳng định đó là Team ID trong mọi trường hợp. Dùng actual provisioning identity và trust policy.

### 10.6. Dùng property list parser có cấu trúc

Có thể trích codesign output vào file tạm restricted, sau đó dùng **plutil**/Foundation PropertyListSerialization đọc typed keys. Không dùng regex trên verbose log để quyết định duy nhất. Sau validation cần xóa temp directory chứa binary/extracted metadata theo CI retention policy.

## 11. Signing: Team, certificate, profile và channel

### 11.1. Development, Ad Hoc, App Store không cùng signing context

Các distribution methods có quy tắc về thiết bị/profiles/entitlements khác nhau. Một bản build được ký Development để debug thành công chưa chứng minh **export App Store** tương ứng sẽ thành công hoặc APNs dùng đúng production environment. Luôn kiểm **signing method và actual exported artifact** cho channel mục tiêu.

### 11.2. Team ID và certificate identity

CI lưu **expected team**, actual signer certificate public fingerprint/identity và verification result. Certificate có expiration và private key được bảo vệ trong Keychain/KMS; release report **không chứa P12/private key/password**. Một certificate đúng có thể ký sai target nếu profile/App ID không khớp, nên không dừng kiểm ở fingerprint.

### 11.3. Provisioning profile fields khi có

Các fields hữu ích: **UUID, TeamIdentifier, ApplicationIdentifierPrefix, Entitlements allowlist, ExpirationDate, Name, profile type, certificates references** khi applicable. App Store/automatic signing behavior có thể khác theo Xcode/account; không được bịa UUID khi không tìm thấy profile. Quan trọng là **biết proof mà distribution pipeline thực sự sử dụng**.

### 11.4. Inspect embedded.mobileprovision khi hiện diện

~~~bash
APP="FieldNotes.xcarchive/Products/Applications/FieldNotes.app"
PROFILE="$APP/embedded.mobileprovision"

# Only when this actual path exists:
security cms -D -i "$PROFILE" > ./profile-decoded.plist
/usr/libexec/PlistBuddy -c "Print :UUID" ./profile-decoded.plist
/usr/libexec/PlistBuddy -c "Print :ExpirationDate" ./profile-decoded.plist
/usr/libexec/PlistBuddy -c "Print :Entitlements" ./profile-decoded.plist
~~~

Ví dụ cần kiểm file exists, lệnh exit status và output chính xác; không mặc định mỗi file IPA hoặc mỗi channel đều có profile ở đường dẫn này. Decoded profile là metadata có thể cần restricted access, còn private signing key không nằm trong artifact này. Đối chiếu **profile entitlement allowlist với signed entitlement actual**.

### 11.5. Khi thay App ID capability

Apple Developer Help nhấn mạnh thay allowed capabilities có thể khiến provisioning profiles liên quan không hợp lệ. Nếu pipeline dùng manual signing, tạo/chọn profile mới và đối chiếu UUID/expiry trước build/export. Nếu automatic signing, xác minh Xcode có permissions tạo/cập nhật đúng profiles cho team. Không dùng cached profile cũ vì trước đây từng ký được.

### 11.6. Expiry và revocation là policy theo channel

Expired/revoked certificate/profile ảnh hưởng signing hoặc installation tùy distribution type và thời điểm. Không khẳng định mọi App Store-installed app lập tức chết khi distribution certificate dùng upload hết hạn. Trong preflight, kiểm validity phù hợp **thời điểm signing/export và kênh phát hành**, và theo dõi rotation lifecycle.

## 12. Push Notifications: aps-environment và APNs configuration

FieldNotes gửi thông báo khi sync hoàn tất. Push phụ thuộc cả signed entitlement và backend APNs configuration.

### 12.1. Entitlement đúng theo channel

Apple mô tả **aps-environment** nhận **development** hoặc **production**. Distribution/TestFlight thường dùng **production APNs environment**; development builds dùng sandbox theo profile. Không hardcode production cho mọi Debug build. **Giá trị thực được Xcode quyết định dựa signing/provisioning context**, nên đọc signed entitlement.

### 12.2. Ma trận bối cảnh

| Build context | Signed aps-environment kỳ vọng | Cần kiểm thêm |
|---|---|---|
| Local development/debug | development nếu profile tương ứng | Sandbox APNs credentials/token |
| TestFlight | production theo Apple rules | Production APNs topic/token/backend |
| App Store release | production | APNs key/topic/team và server routing |
| App không dùng push | Có thể N/A | Không yêu cầu entitlement thừa |

Bảng là phạm vi điển hình, cần xác nhận actual profile/distribution policy của dự án.

### 12.3. Topic và token

APNs device token có scope theo **device và app identity/environment**; token của staging Bundle ID không dùng được như token production app. Server dùng đúng APNs host/environment, topic (thường Bundle ID), team/key credentials và xử lý token refresh. Một IPA ký đúng push entitlement vẫn thất bại nếu backend gửi sai topic hoặc credentials.

### 12.4. Runtime authorization

Ứng dụng còn cần **UserNotifications permission flow**, user có thể tắt hiển thị thông báo, và background delivery không được đảm bảo đúng thời điểm trong mọi trạng thái. Signed capability không có nghĩa người dùng đã cấp permission hoặc mỗi silent push sẽ đánh thức app.

### 12.5. Test thực tế qua TestFlight

Đừng chỉ thử push từ bản Debug rồi suy TestFlight production push đúng. Dùng tester sandbox/approved environment, xác minh entitlement production trong IPA, production APNs backend và nhận token của **chính app Bundle ID**; test data không chứa nội dung phiếu khách thật.

### 12.6. Trường hợp mismatch

Nếu expected production mà actual development, **NO-GO cho TestFlight/App Store build** cho đến khi signer/profile/capability được sửa. Nếu entitlement production đúng mà push không tới, kiểm APNs keys, topic, token, authorization, device connectivity, rate limits và notification payload; không vội sửa Bundle ID để thử ngẫu nhiên.

## 13. App Groups và Keychain Sharing: nhiều target cần cùng quyền

FieldNotes có Share Extension nhận tệp và lưu vào vùng staging để app chính import. Nếu app và extension không thuộc **cùng App Group** trong signed entitlements, chúng thường không truy cập được shared container như dự kiến.

### 13.1. Hai Bundle IDs, một group được phê duyệt

~~~text
Host app:
  Bundle ID: com.example.fieldnotes
  Entitlement com.apple.security.application-groups:
    group.com.example.fieldnotes

Share extension:
  Bundle ID: com.example.fieldnotes.share
  Entitlement com.apple.security.application-groups:
    group.com.example.fieldnotes
~~~

Không sao chép host Bundle ID vào extension. **Những target cần chia sẻ** phải được cấu hình entitlement cùng group và App ID/profiles cho phép group. Nếu host có group nhưng extension không có, import có thể thất bại trong bản đã phân phối dù chạy được trong một test mock.

### 13.2. Source entitlements không đảm bảo production entitlement

Xcode có thể chọn entitlements/profiles khác giữa Debug và Release. CI phải đọc **signed host app** và **signed Share Extension** từ archive và final IPA; kiểm membership thực cho group **group.com.example.fieldnotes** trên cả hai. Không chỉ mở Signing & Capabilities của host.

### 13.3. Keychain Sharing là một quyền khác

**keychain-access-groups** cho biết nhóm Keychain items app/extension có thể truy cập theo provisioning rules. App Groups shared container và Keychain Sharing **khác cơ chế**; có App Group không tự cho extension đọc Keychain token của host. Với FieldNotes, ưu tiên tránh chia sẻ refresh tokens qua extension nếu không cần. Nếu có, kiểm prefix/group và security policy.

### 13.4. Ví dụ Swift kiểm shared container runtime

~~~swift
import Foundation

enum SharedContainerError: Error {
    case unavailable
}

func fieldNotesSharedDirectory() throws -> URL {
    guard let url = FileManager.default
        .containerURL(
            forSecurityApplicationGroupIdentifier:
                "group.com.example.fieldnotes"
        ) else {
        throw SharedContainerError.unavailable
    }
    return url
}
~~~

Code này chỉ chứng minh API trả URL khi runtime entitlement/container hợp lệ; **không chứng minh authorization giữa USER-A và USER-B** trong app. Shared container có thể chứa staging files; phải kiểm owner metadata, valid file type/size, atomic move, cleanup và logout cache isolation.

### 13.5. Isolation trong app extension

Extensions chạy lifecycle/process context riêng với app chính. Chúng không thể giả định app host đang foreground hoặc có current session token sẵn. Khi Share Extension nhận tài liệu, nên ghi queue/staging metadata bảo đảm integrity; app chính xác minh content và account owner trước commit. Các tests cần bao phủ app closed/offline/account switch.

### 13.6. Các lỗi cần block

Nếu signed group list của host/extension lệch, **block phát hành tính năng chia sẻ**. Nếu sai signed Keychain group hoặc unexpectedly broadened group, đánh security blocker vì có nguy cơ rò quyền; sửa App ID/profile/entitlements rồi **archive/export lại**. Không chỉ sửa user defaults khi đã ký sai entitlement.

## 14. Associated Domains và Universal Links: signed entitlement + AASA website

Universal Links không chỉ là URL scheme trong Info.plist. Để mở **https://notes.example.invalid/n/102** vào FieldNotes, thường cần associated domains entitlement cùng một **apple-app-site-association (AASA)** hợp lệ phía website và định danh app được liên kết.

### 14.1. Expected entitlement

~~~text
com.apple.developer.associated-domains:
  applinks:notes.example.invalid
~~~

Đây là giá trị giả định. Domain phải là domain thật được cấu hình theo policy; **example.invalid không thể là production AASA host**. Các dịch vụ Associated Domains khác như webcredentials hoặc appclips dùng prefixes/constraints riêng; không xem chúng tương đương applinks.

### 14.2. AASA cần đúng App ID

Website phải phục vụ AASA theo format, đường dẫn và HTTPS requirements Apple hiện hành, liệt kê application identifier phù hợp (App ID prefix/team context + bundle ID) và paths/components được cho phép. Entitlement có domain đúng nhưng AASA chứa App ID staging thì link production app không hoạt động.

### 14.3. AASA example minh họa

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": [
          "PREFIXPLACEHOLDER.com.example.fieldnotes"
        ],
        "components": [
          {
            "/": "/n/*",
            "comment": "Open note routes"
          }
        ]
      }
    ]
  }
}
~~~

Đây là **cấu trúc minh họa theo dạng AASA hỗ trợ**, cần kiểm schema và platform/version hiện hành. **PREFIXPLACEHOLDER** không phải App ID prefix thật. Không dùng AASA với domain giả để tuyên bố Universal Links đã được verified.

### 14.4. Ba lớp kiểm

1. **Binary:** actual signed entitlement chứa applinks:domain approved.
2. **Portal/profile:** App ID cho Associated Domains, signed entitlement hợp lệ.
3. **Web/runtime:** AASA được serve, TLS, App ID/paths match, iOS device thực xử lý link theo rules/cache.

Thêm domain vào Xcode rồi build thành công chưa đủ; server AASA có thể bị lỗi khi deploy web.

### 14.5. Bảo mật deep link

Ngay cả khi iOS mở app từ Universal Link đã xác minh, note ID trong URL là input **không đáng tin về authorization**. USER-B nhấn /n/102 thuộc USER-A phải bị backend chặn và cache không flash nội dung A. Universal Link association không thay token/session/tenant validation.

### 14.6. Test release candidate

Dùng TestFlight/development distribution phù hợp, một **domain test được kiểm soát**, mở link qua system UI/browser trên thiết bị/simulator có hỗ trợ. Ghi iOS version, app build, AASA response, signed entitlement, expected/observed open behavior. Khi link fail, có thể là iOS cache/user selection/association/domain, không vội quy tất cả là Bundle ID sai.

## 15. iCloud, Sign in with Apple, In-App Purchase và các app services

Không phải mọi dịch vụ Apple có cùng entitlement hoặc setup. Quy tắc thực hành là **xác nhận cả capability được phép trên App ID, signed app config và service-side setup**.

### 15.1. iCloud/CloudKit

Nếu FieldNotes đồng bộ attachment/notes qua iCloud (giả định mở rộng), cần đúng iCloud containers và entitlements/configuration; kiểm container IDs, môi trường development/production khi áp dụng và migration policies. Tài khoản iCloud, privacy/data zones và network conditions ảnh hưởng runtime. Một entitlement iCloud đúng không đảm bảo CloudKit schema đã deploy production.

### 15.2. Sign in with Apple

Nếu ứng dụng dùng Sign in with Apple, kiểm capability/entitlements (khi áp dụng), app/service IDs, redirect/domain nếu có server flow, backend token verification và account linking. Không log identity tokens trong release manifest. Một user logout không được để token/session A mở dữ liệu B.

### 15.3. In-App Purchase

IAP có App Store Connect product IDs, agreements/tax/banking/configuration và entitlement/allowlist semantics theo platform. Theo Apple, một số app services như **In-App Purchase** yêu cầu setup ngoài Xcode; không mặc định có một key entitlement IAP xuất hiện trong mọi signed binary. Phát hành cần kiểm product mapping và backend validation độc lập, không cấp quyền chỉ vì UI callback mua success.

### 15.4. Push Notifications đi cùng backend

Push capability đã được giải thích tại mục 12. Bổ sung: nếu dùng Notification Service Extension để sửa nội dung thông báo, extension có target và Bundle ID riêng; không thể giả nó tự được mọi quyền của host. APNs token/topic và UserNotifications runtime authorization cần tests.

### 15.5. App services có thể có điều kiện membership

Apple Developer Program membership, team roles và capability eligibility khác nhau theo service/region. Một checkbox bị disable trong portal không có nghĩa lỗi Xcode; có thể cần App ID explicit, thêm cấu hình/approval hoặc account role. Không tự bịa certificate/profile để vượt.

### 15.6. Capability không phải feature flag

Bật Apple Pay, iCloud hay Associated Domains trong signing là **quyền nền tảng**, không thay server feature flag hoặc product entitlement. Không dùng release feature flag làm cách né bắt buộc ký đúng. Nếu app không cần một capability, **giảm quyền theo nguyên tắc least privilege** để giảm rủi ro.

## 16. Background Modes, permissions và privacy: phân biệt loại cấu hình

FieldNotes có offline outbox và background upload. iOS có scheduler riêng (BGTaskScheduler, background URLSession, push-related background execution) và **không đảm bảo thời điểm chạy theo ý app**. Cấu hình đúng phải theo API/model thật, không chỉ bật một checkbox “Background Processing”.

### 16.1. Background Modes thường liên quan Info.plist

Xcode Background Modes có thể cấu hình **UIBackgroundModes** trong Info.plist. Khi sử dụng BGTaskScheduler, app có thể cần **BGTaskSchedulerPermittedIdentifiers** và proper registration/scheduling logic; exact requirements tùy loại task/iOS version. Những keys này **không đồng nghĩa một signed entitlement do certificate cấp**, nên kiểm cả Info.plist và actual runtime behavior.

### 16.2. Background fetch/upload không có SLA cố định

iOS có battery, network, user behavior, process lifecycle và platform constraints. Không dùng BGTask scheduler permission như bằng chứng outbox sẽ được upload trong 5 giây sau khi đóng app. Offline-first đảm bảo local commit bền vững; lúc có opportunity, sync worker xử lý retry idempotently. CI cần device/system tests cho process death và restrictions.

### 16.3. Usage description cho camera/photos/location

| API/feature | Configuration thường cần | Điểm quan trọng |
|---|---|---|
| **Camera** | NSCameraUsageDescription | User permission; không chỉ signed entitlement |
| **Microphone** | NSMicrophoneUsageDescription khi ghi âm | Nêu mục đích rõ, tránh request thừa |
| **Location** | NSLocationWhenInUseUsageDescription, các keys khác theo use case | Scope permission/pháp lý phù hợp |
| **Photo library access** | Usage descriptions cho access APIs tương ứng | Photos Picker có mô hình quyền khác |
| **Background tasks** | UIBackgroundModes/BGTask identifiers khi applicable | OS không bảo đảm chạy đúng lúc |

Không liệt kê các keys như danh sách bắt buộc cho mọi app. FieldNotes có thể dùng system photo picker để giảm permission, còn camera capture vẫn cần camera usage description. Info.plist usage text thuộc **privacy disclosure**, không thay capability App ID.

### 16.4. Privacy manifests và required-reason APIs

Apple có các yêu cầu về **PrivacyInfo.xcprivacy, third-party SDK disclosures và required-reason API declarations** theo chính sách App Store hiện hành. Đây là **kiểm tra phát hành bổ sung** chứ không phải Bundle ID/CFBundleVersion entitlement. Nếu app/SDK áp dụng, cần scan actual archive và upload validation; không tự suy capabilities đúng thì privacy manifest đã đúng.

### 16.5. Entitlement chỉ cho phép một API, không cho phép truy cập dữ liệu khác tenant

Ví dụ Share Extension có App Group hợp lệ, nhưng khi USER-A logout và USER-B login, cached attachment của A vẫn có thể bị lộ nếu developer không partition storage. Phát hành cần tests quyền truy cập ở backend/local và review privacy content, không chỉ ký đủ group.

### 16.6. Release gate theo rủi ro

- **Missing required usage description** cho API dùng thật: có thể crash/rejection; block.
- **Unexpected capability ngoài allowlist**: security review/block theo policy.
- **Background Modes không match task design**: functional gate/block nếu critical sync path.
- **Privacy manifest thiếu khi applicable**: compliance gate.
- **P0 tenant leak**: NO-GO dù signing/version đúng.

## 17. App Extensions, Widgets và App Clips: mỗi target có identity riêng

Một IPA có thể chứa **main app** và các nested bundles: Share Extension, Notification Service Extension, Widgets, App Clips hoặc các frameworks. Bài kiểm Release không được xem main target PASS là toàn bộ IPA PASS.

### 17.1. Inventory target minh họa

| Bundle | Bundle ID kỳ vọng | Vai trò | Quyền cần kiểm |
|---|---|---|---|
| FieldNotes.app | com.example.fieldnotes | App chính | APNs, Associated Domains, App Group, background |
| FieldNotesShare.appex | com.example.fieldnotes.share | Import/share file | App Group, signing profile, privacy |
| FieldNotesNotification.appex | com.example.fieldnotes.notification | Xử lý push content khi có | Entitlements và extension-specific policies |
| FieldNotesWidget.appex | com.example.fieldnotes.widget | Widget khi có | App Group nếu đọc shared data |
| FieldNotesClip.app | Theo App Clip identifier được đăng ký | Trải nghiệm nhẹ khi có | App Clip eligibility, associated apps, hạn chế capabilities |

Bảng là giả định inventory của một phiên bản mở rộng; **không có nghĩa mọi target đều được cài trong FieldNotes thật**. Chỉ kiểm những target có mặt và required theo manifest release.

### 17.2. Không dùng wildcard kiểm mọi target như một

Một quy tắc grep chỉ tìm **com.example.fieldnotes** có thể vô tình chấp nhận **com.example.fieldnotes.staging** hoặc **com.example.fieldnotes.share.evil**. Validator cần **exact string match** cho từng target và allowed relationship/prefix, không substring match. Nested Bundle ID phải phù hợp Apple packaging rules và registered App IDs.

### 17.3. Version và build numbers của extensions

Những extension bundle version fields cần tương thích với main app và App Store validation rules áp dụng. Không giả mọi extension có thể mang một marketing/build string hoàn toàn độc lập; trước upload, kiểm **Info.plist main và nested appex** cùng expected release matrix. Khi Apple rules thay đổi, lấy validation messages và official docs làm chuẩn; không ép version bằng string manipulation sau ký.

### 17.4. Thử lỗi Sharing trên release IPA

- Main .app có đúng App Group membership.
- Share Extension cũng có App Group membership và đúng Bundle ID.
- Extension có thể đọc/write shared staging folder từ test environment.
- Content type/size/owner được xác minh trước import vào database.
- Khi USER-A logout, USER-B không nhìn thấy stale staged file.
- App chính chưa mở hoặc đang background không làm extension giả success.

### 17.5. Notification Service Extension và APNs

Extension được tải vào khi push payload/capability đáp ứng điều kiện, không chạy mọi lần có push. Cần kiểm target ID, entitlement/profile phù hợp và sandbox/runtime execution đúng. Không tự cấp cho Notification Service Extension mọi Keychain/App Group permissions của host nếu không cần.

### 17.6. App Clips có policy/capability riêng

Nếu phát hành App Clip, cần App Clip target, app clip association, identifiers và capability eligibility theo Apple. Không tự gán full app entitlements và provisioning profile cho Clip; App Clip có nhiều giới hạn khác và có thể yêu cầu setup trên App Store Connect/web. Release checklist phải có target-specific rule.

## 18. Archive, ExportOptions và chữ ký sau export

Đường điển hình: **Xcode source/settings → archive → export IPA → validate signed IPA → upload → processing**. Archive và exported IPA là hai artifact khác vai trò, có thể khác signatures/profiles/packaging.

### 18.1. Archive đúng scheme/config

~~~bash
# macOS illustrative command; do not execute without real project.
xcodebuild archive \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "./build/FieldNotes.xcarchive"
~~~

Cần chọn Xcode version và SDK phù hợp, code signing permissions và trusted CI credentials. Command archive có thể dùng workspace thay project; không coi ví dụ đầy đủ cho mọi dự án. Ghi **source commit, Xcode build, scheme/config, app ID/version/build và archive artifact hash/identity**.

### 18.2. ExportOptions.plist quyết định distribution method

~~~bash
xcodebuild -exportArchive \
  -archivePath "./build/FieldNotes.xcarchive" \
  -exportPath "./build/export" \
  -exportOptionsPlist "./ci/ExportOptions.plist"
~~~

Các keys/method names của ExportOptions có thể thay theo Xcode version và team eligibility. Phải tạo options theo Xcode Organizer/export guidance đang dùng, không hardcode một method cũ là hợp lệ mọi năm. Lưu **hash của ExportOptions** và actual resulting signature/profile; không lưu private signing passwords.

### 18.3. Automatic signing và manual signing

| Loại | Đặc điểm | Rủi ro cần kiểm |
|---|---|---|
| **Automatic** | Xcode quản lý identity/profiles theo quyền của Team | Chọn nhầm Team, tạo profile sai App ID |
| **Manual** | Developer/CI chọn cert/profile/config cụ thể | Cached expired/invalid profile, wrong mapping |
| **Managed signing service** | Signing assets do CI/Xcode Cloud/service quản lý | Trust boundary, approver, signed output |

Không mặc định automatic kém an toàn hoặc manual luôn an toàn; chọn theo CI key custody và audited signing policy. **Cả hai cần inspect actual IPA**.

### 18.4. Ký lại có thể đổi entitlements

Nếu export sử dụng cấu hình khác archive, entitlement APNs/App Group/Keychain có thể khác. Trước upload, đọc **CFBundleIdentifier/version/build** và **signed entitlements** từ exported IPA. Nếu thay đổi ngoài policy, FAIL; không tự chép entitlement file source vào zip đã ký.

### 18.5. App package có nested signing

Frameworks, app extensions và other embedded executable bundles phải có signing identity hợp lệ. Verify mỗi nested target theo signing policy, không chỉ main app. Vẫn phải đối chiếu provisioning entitlements của target khi profile có áp dụng.

### 18.6. Hash và provenance

Archive, exported IPA và uploaded file có hashes khác nhau khi format/signing khác. **Hash IPA final phải khớp bytes uploader thực gửi**. Record stable artifact ID, file size, SHA-256, CI run, source SHA, Xcode/build settings and signing evidence. Không coi filename FieldNotes.ipa là nguồn bằng chứng.

## 19. App Store Connect: app record, version record, TestFlight và release

App Store Connect là nguồn trạng thái provider, không phải chỉ là nơi nhận IPA. Một build upload dùng Bundle ID/version/build string trong app bundle để liên kết với app/version record. Sau upload có thể cần processing, beta testing/review và App Store release workflow.

### 19.1. Preflight app record

Trước upload, kiểm:
- Developer account/Team đúng.
- App Store Connect **App ID và Bundle ID** đúng production.
- Marketing version phù hợp version record.
- Build number chưa va chạm với provider history theo rules.
- Upload role/permissions hợp lệ.
- Exported IPA metadata match expected.
- Entitlement/service setups đúng target/destination.

### 19.2. Build processing là asynchronous

Theo Apple, build có thể cần xử lý trước khi xuất hiện trong App Store Connect. CLI upload trả success **không** có nghĩa TestFlight testers có thể cài ngay hoặc App Store review đã được duyệt. Record **upload attempt ID, provider build ID, processing status và verified timestamp**, rồi query state theo provider.

### 19.3. TestFlight và App Store khác audience

| Bước | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| IPA uploaded | Provider nhận binary | Processing complete |
| Build processed | Build có thể xuất hiện trong App Store Connect | Tester đã được assign |
| TestFlight available | Tester groups có thể tiếp cận theo rules | Production đã published |
| App Store submitted | Build/version gửi review | Review approved |
| App Store approved | Đáp ứng review requirements | Release đã bật cho mọi region |
| Released/phased | Phân phối theo lịch/cohort | Mọi thiết bị đã cập nhật |

### 19.4. Chọn nhầm build trong App Store Connect

Nếu marketing version 2.4.0 có builds 2407, 2408, 2409, release manager có thể chọn nhầm build 2407 dù team đã test 2409. Approval phải gắn **provider build ID, CFBundleVersion, source/IPA hash**; so selection trong App Store Connect trước submit review.

### 19.5. Không sửa Info.plist sau upload

App Store Connect metadata có thể cập nhật trong phạm vi Apple cho phép, nhưng **Bundle ID/version/build string đã đóng trong uploaded binary** không thể được thay bằng sửa một text field web để thay bytes đã ký. Nếu cần binary mới, tạo build candidate mới với proper build number/approval.

### 19.6. Release action có event journal

Đối với manual/phased release, log actor, time UTC, provider status, version/build, territories, cohort, rollout percentage nếu có, và monitor crash/offline sync. Không dùng một screenshot “Ready for Distribution” để tự kết luận 100% users đã cài build mới.

## 20. Các triệu chứng mismatch và cách điều tra

| Triệu chứng | Khả năng cần kiểm | Hướng xử lý |
|---|---|---|
| Wrong Bundle ID khi upload | Release vs staging target/config | Inspect IPA Info.plist, app record |
| Build number trùng | CI counter race, TestFlight history | Query provider, allocate new build |
| Main app đúng, Share Extension lỗi | Appex ID/profile/entitlement | Inspect nested appex separately |
| aps-environment = development trong App Store candidate | Wrong provisioning/signing | Re-export/re-sign approved way |
| Push signed đúng nhưng không tới | APNs topic/token/backend/permission | End-to-end production push test |
| App Group shared URL nil | Missing signed group on target/profile | Fix App ID+entitlements+profile |
| Universal Link mở web | Missing entitlement/AASA/user choice | Check domain, AASA, device behavior |
| iCloud API permission failure | Container/team/environment mismatch | Profile + CloudKit setup |
| Code signing failure after adding capability | Profile stale/Team mismatch | Refresh profile and actual signing |
| App Store processing PENDING | Asynchronous provider job | Wait/query provider, not infer PASS |
| IPA matches project but wrong TestFlight build selected | Provider build ID mapping wrong | Correct approval/submission |
| Version string appears old in Settings | Actual IPA or selected build old | Inspect bundle metadata and installed version |
| Privacy prompt missing/crash | Usage-description key/API mismatch | Review Info.plist and permission flow |
| Background sync not timely | OS lifecycle/constraints | Validate worker logic, not just capability |
| Signed entitlement unexpectedly broad | Wrong profile/target config | Security review and reduce rights |

### 20.1. Quy trình chẩn đoán ngắn

~~~mermaid
flowchart TD
    START["Release candidate fails preflight"] --> INFO{"Actual IPA Info.plist correct?"}
    INFO -- "No" --> REBUILD["Fix target/config/version and rebuild"]
    INFO -- "Yes" --> SIGN{"Signed entitlements/cert correct?"}
    SIGN -- "No" --> RESIGN["Fix App ID/profile/signing/export"]
    SIGN -- "Yes" --> STORE{"App Store Connect app/build match?"}
    STORE -- "No" --> MATCH["Fix provider mapping/build number"]
    STORE -- "Yes" --> RUNTIME{"Service runtime checks pass?"}
    RUNTIME -- "No" --> SERVICE["Fix APNs/AASA/backend/permission"]
    RUNTIME -- "Yes" --> READY["Eligible for authorized upload/release"]
~~~

### 20.2. Sửa sai ở đúng lớp

Nếu **CFBundleIdentifier sai**, sửa target/build settings rồi archive lại; nếu **signed App Group entitlement thiếu**, sửa App ID/profile/entitlements rồi sign/export đúng; nếu **AASA sai**, sửa website; nếu **APNs server token/topic sai**, sửa backend. Không sửa một thứ ngẫu nhiên vì mọi lỗi đều có thể hiện thành “Universal Links không hoạt động”.

### 20.3. Không tái sử dụng test approval nếu binary thay

Sửa version/build number hoặc signing thường tạo artifact mới với SHA khác. Release policy có thể cho phép một số metadata-only changes được verify nhanh, nhưng phải ghi **new artifact identity và test/approval scope**; không tự nói phiên bản giống nên test cũ áp cho binary mới.

### 20.4. Không xóa lịch sử lỗi

Nếu upload build 2408 fail rồi build 2409 thành công, giữ record 2408 như FAILED/REJECTED/UNKNOWN tùy evidence. Một release timeline sạch giả bằng xóa attempt sẽ gây khó điều tra khi user/beta tester báo lỗi.

### 20.5. Một thành công không phủ hết rủi ro

Xcode archive PASS chưa chứng minh TestFlight processing, signed entitlements hoặc runtime backend service. Ngược lại, TestFlight beta install thành công chưa chứng minh App Store privacy review hoặc P0 tenant isolation. Gate là phép AND của các requirements quan trọng.

### 20.6. Sai lệch Team/app group là security event khi có impact

Nếu app được ký bằng Team khác hoặc entitlements mở rộng ngoài allowlist, cần kiểm quyền truy cập/signer compromise, không chỉ coi lỗi UI config. Ghi security finding, affected binary hash và owner triage.

## 21. CI preflight: xác minh actual metadata thay vì copy expected values

Một preflight hữu ích phải **đọc bản đã export** rồi so với release policy, chứ không chỉ kiểm một file config được người viết build script tạo. Preflight chạy trước upload, có exit status khác 0 khi sai, và xuất evidence gắn exact IPA hash.

### 21.1. Những trường required trong bản Release

~~~text
Main app:
  bundleId == com.example.fieldnotes
  marketingVersion == approvedVersion
  buildString == approvedUniqueBuild
  signedApplicationIdentifier matches allowed App ID
  signerTeam/certificate belongs to approved account
  no unexpected entitlements

Share Extension (when included):
  bundleId == com.example.fieldnotes.share
  marketing/build strings satisfy release rules
  shared App Group membership exactly approved
  signed identity/profile belongs to right team

Service capabilities:
  aps-environment == production if Push enabled
  associated domains contains expected exact applinks domain
  background usage descriptions/Info.plist keys when required
  iCloud/App Groups/Keychain groups from allowlist
~~~

**Required** khác tùy app. App không dùng push không nên bị ép có aps-environment. Validator lấy expected fields từ **protected release policy**, không từ chính bytes đang được kiểm. Nếu cho signed IPA tự khai expected Bundle ID, việc so chính nó với chính nó là vô nghĩa.

### 21.2. Bash preflight cho ba Info.plist keys

~~~bash
#!/usr/bin/env bash
set -euo pipefail

APP="./build/FieldNotes.xcarchive/Products/Applications/FieldNotes.app"
INFO="$APP/Info.plist"

test -f "$INFO"

actual_id=$(/usr/libexec/PlistBuddy -c \
  "Print :CFBundleIdentifier" "$INFO")
actual_version=$(/usr/libexec/PlistBuddy -c \
  "Print :CFBundleShortVersionString" "$INFO")
actual_build=$(/usr/libexec/PlistBuddy -c \
  "Print :CFBundleVersion" "$INFO")

test "$actual_id" = "com.example.fieldnotes"
test "$actual_version" = "2.4.0"
test "$actual_build" = "2408"

codesign --verify --strict --verbose=2 "$APP"
echo "Archive identity and basic signature preflight passed"
~~~

Đây là script cho **archive**, chưa là kiểm IPA sau export, chưa kiểm provider build history và chưa parse entitlements. Với CI production, thay hardcoded expected strings bằng **protected approved manifest**; xuất report về actual values và reasons khi fail, không in credentials.

### 21.3. Kiểm exported IPA cũng phải tách riêng

Có thể giải nén IPA trong temp dir như mục 8, rồi chạy lại parse Info.plist cho host/appex và codesign checks, đo SHA-256. Nếu archive PASS nhưng IPA FAIL, **IPA là artifact phải block**, không dùng archive result để bỏ qua export drift. Cần kiểm file signature, certificate, entitlement policy và source/build lineage.

### 21.4. Typed validator tốt hơn grep

Một validator an toàn có thể:
- đọc Info.plist bằng **plutil/PlistBuddy/Foundation**;
- parse signed entitlements theo property list schema, không chỉ grep;
- xác minh nested targets theo inventory;
- so profile entitlements và Team/certificate;
- query App Store Connect build history nếu có credentials approved;
- kiểm provider app record Bundle ID và expected channel;
- xuất **machine-readable result** PASS/FAIL/BLOCKED và digest evidence.

Không truyền private certificates/credentials vào report hoặc throw errors có raw environment variables.

### 21.5. Mẫu result schema

~~~yaml
preflight:
  platform: ios
  expectedBundleId: "com.example.fieldnotes"
  observedBundleId: "com.example.fieldnotes"
  expectedVersion: "2.4.0"
  observedVersion: "2.4.0"
  expectedBuild: "2408"
  observedBuild: "2408"
  expectedTeam: "APPROVED_TEAM_REF"
  observedTeam: "VERIFIED_SIGNER_TEAM_REF"
  requiredEntitlements:
    aps-environment: "production"
    com.apple.security.application-groups:
      - "group.com.example.fieldnotes"
  actualEntitlementsSha256: "MEASURED_ENTITLEMENT_SNAPSHOT_HASH"
  exportedIpaSha256: "ACTUAL_IPA_DIGEST"
  storeBuildCollisionCheck: "PENDING_PROVIDER_QUERY"
  result: "NOT_VERIFIED"
~~~

Không chỉnh result thành PASS chỉ vì ba trường identity trông đúng. Metadata signing và provider history còn PENDING. Các SHA/Team là placeholders; tuyệt đối không xem schema example là evidence thật.

### 21.6. Fail closed với unknown

Khi không tìm được nested Info.plist, codesign thất bại, App Store Connect API 503 hoặc provider history không thể truy cập, phân loại **MISSING/FAILED/BLOCKED/UNKNOWN** theo nguyên nhân. Đừng tự gán mặc định correctBundleId=true vì script không xuất stdout; output rỗng là signal lỗi cần triage.

## 22. Release manifest: liên kết source, binary, signing và App Store Connect

Một build có thể được upload nhiều lần hoặc export với signing method khác. Mỗi artifact cần identity và digest riêng; manifest phải giúp trả lời **bản nào đã được ký, kiểm và gửi tới App Store Connect**.

### 22.1. Mẫu hồ sơ iOS giả định

~~~yaml
schemaVersion: "1"
releaseId: "FN-IOS-2.4.0-R2"
platform: ios
source:
  repository: "company-mobile/fieldnotes-ios"
  commitSha: "ACTUAL_FULL_COMMIT_SHA"
build:
  ciRunId: "CI-IOS-282"
  runAttempt: 1
  runner: "TRUSTED_MACOS_RUNNER_ID"
  xcodeVersion: "ACTUAL_XCODE_VERSION"
  scheme: "FieldNotes"
  configuration: "Release"
  sdk: "ACTUAL_IOS_SDK_VERSION"
identity:
  bundleId: "com.example.fieldnotes"
  marketingVersion: "2.4.0"
  buildString: "2408"
  appleTeamId: "APPROVED_TEAM_ID"
archive:
  artifactId: "ART-FN-IOS-ARCHIVE-R2"
  verifiedObject: "IMMUTABLE_ARCHIVE_REF"
export:
  artifactId: "ART-FN-IOS-IPA-R2"
  ipaSha256: "ACTUAL_SHA256_64_HEX"
  byteCount: "ACTUAL_INTEGER"
  exportOptionsSha256: "ACTUAL_CONFIG_DIGEST"
signing:
  publicCertificateSha256: "ACTUAL_CERT_FINGERPRINT"
  entitlementsSnapshotRef: "SIGNED_ENTITLEMENTS_OBJECT"
  provisioningProfileRef: "PROFILE_ID_WHEN_APPLICABLE"
testEvidence:
  subjectBuildId: "CI-IOS-282"
  reportIds: ["RESTRICTED_XCRESULT_OBJECT"]
  requiredGate: "NOT_VERIFIED_UNTIL_CHECKED"
appStoreConnect:
  appId: "ACTUAL_PROVIDER_APP_ID"
  expectedBundleId: "com.example.fieldnotes"
  providerBuildId: "PENDING_UPLOAD"
  processingStatus: "NOT_SUBMITTED"
approval:
  policyVersion: "RELEASE_POLICY_REF"
  approverId: "AUTHORIZED_APPROVER_ID"
  verificationStatus: "PENDING"
~~~

Các values in hoa chỉ là placeholders. Không chứa P12, Keychain passwords, App Store API keys hay test account credentials. Đối với nested extension, tạo inventory subrecords có Bundle ID/version/build/signed entitlements/profile riêng.

### 22.2. Coi actual bundle như source of truth cho uploaded binary

Manifest có intended Bundle ID/version/build, nhưng phải liên kết chúng với **observed Info.plist trong final IPA** và verifier result. Nếu sau khi manifest được approve có người thay IPA bytes hoặc export lại, IPA SHA khác; **new artifact/attempt và re-validation** theo release policy.

### 22.3. Store receipt bổ sung sau upload

Upload event chứa **provider app/build IDs, observed version/build, processing state, timestamp UTC, uploader identity và submitted IPA hash**. App Store Connect có thể xử lý/đổi delivered binary representation; upload IPA hash và store-delivered binary hash phải được giữ là hai artifacts khác role khi có.

### 22.4. Approval bind đúng version/build/IPA

Một approval “Phát hành FieldNotes 2.4.0” là không đủ nếu đã có 2407, 2408, 2409. Approval nên chứa **releaseId, Bundle ID, CFBundleVersion, source SHA, IPA SHA, Team identity, target channel, policy và approver**. Khi build number hoặc ký lại làm IPA SHA thay đổi, approval có thể cần cập nhật có audit.

### 22.5. Symbols và crash reports

Lưu **dSYM package ID/hash** gắn actual Mach-O UUID và binary. dSYM không mang version/build string duy nhất đáng tin bằng UUID match. Crash reports cần phiên bản đúng, không chỉ một folder named 2.4.0; mapping và symbol tools là bằng chứng hỗ trợ.

### 22.6. Tách thông tin công khai và bí mật

Cho phép công khai trong team: release ID, marketing/build, source SHA, verified certificate fingerprint theo policy. Giới hạn IPA/dSYM/test screenshots/CI logs và profile details; **không ghi signing private keys, API tokens hoặc customer data**. Bảo vệ manifest khỏi overwrite và có correction event.

## 23. Release gates: kiểm kỹ thuật khác quyết định phát hành

**Bundle ID đúng + version/build string hợp lệ + entitlements đúng** là điều kiện cần, chưa đủ để phát hành. Chất lượng code, backend authorization, data durability, privacy compliance và App Store review vẫn là các gates riêng.

### 23.1. Giai đoạn release đề xuất

~~~mermaid
flowchart TD
    S["Approved source SHA"] --> B["Build settings preflight"]
    B --> A["Xcode Archive + build record"]
    A --> Q["Unit/integration/UI tests"]
    Q --> X["Export IPA + final Info.plist"]
    X --> E["Verify code signing, entitlements, profile"]
    E --> V{"Version/Build/App ID + tests valid?"}
    V -- "NO" --> STOP["NO-GO: fix and new artifact"]
    V -- "YES" --> APP["Approval tied to final IPA digest"]
    APP --> U["Upload exact IPA to App Store Connect"]
    U --> P["Check processing and provider build ID"]
    P --> T["TestFlight / review / release state"]
    T --> M["Monitor and record rollout events"]
~~~

### 23.2. Từng gate có evidence

| Gate | Phải có | Không được thay |
|---|---|---|
| Source | Protected full commit SHA, clean build inputs | Tag name duy nhất |
| Identity | Actual main/nested Bundle IDs/version/build | Xcode General screenshot |
| Signing | Codesign result, actual entitlements, Team/cert/profile | Chỉ checkbox trong Xcode |
| Test | Reports đúng commit/build/IPA scope | CI job tên Tests màu xanh nhưng 0 tests |
| Approval | Authorized role, subject IPA digest/track | Một lời nhắn chat không xác thực |
| Upload | Actual IPA digest và provider receipt | Lệnh upload exit 0 nhưng unknown provider |
| Distribution | TestFlight/Review/Release observed state | Giả published vì uploaded |

### 23.3. Thứ tự trước/sau signing

Test các business rules trên candidate/QA build có thể chạy trước signing cuối. Nhưng **signed IPA** có thể có behaviors khác do provisioning/entitlements. Với rủi ro Push/App Group/Associated Domains, cần ít nhất device/test-channel smoke trên build/signing context phù hợp và **final IPA identity checks** trước upload. Release policy phải ghi đâu là same tested artifact, đâu là equivalence được chấp nhận.

### 23.4. Khóa quyền signing/upload

PR untrusted không được dùng distribution signing keys hay App Store Connect upload tokens. Protected CI workflow dùng role ít quyền, approved source và audit events. Một profile/certificate đúng không chứng minh người ký có authority để phát hành binary này; approval và artifact digest vẫn phải match.

### 23.5. Provider API timeout

Nếu upload API timeout sau khi Apple nhận binary, trạng thái là **UNKNOWN/PENDING**, không tự retry vô hạn tạo duplicate/conflicting builds. Query provider bằng app/build identifiers và operation receipts; khi retry cần new attempt event với time/actor và phân biệt file đã gửi.

### 23.6. NO-GO điều kiện P0

Nếu app host Bundle ID sai, signer/Team không được phép, Share Extension thiếu App Group gây mất dữ liệu, P0 USER-B đọc note USER-A hoặc final IPA hash khác approved, **NO-GO** dù 99% suites PASS. Missing provider receipt có thể chặn release đến khi trạng thái được xác minh; không tự gán published.

## 24. An toàn bảo mật, quyền riêng tư và xử lý sự cố

### 24.1. Lộ signing credentials

Private certificates/P12 và App Store Connect API keys phải được bảo vệ trong Keychain/secret manager, không commit source hoặc upload vào CI artifacts. Nếu nghi bị lộ: khóa protected jobs, đánh giá phạm vi ảnh hưởng, rotate/revoke theo Apple workflow, lưu public fingerprint/incident evidence và bảo vệ users. Không gửi key lên issue để “chứng minh”.

### 24.2. Unauthorized capabilities

Entitlements mở rộng không cần thiết có thể tăng attack surface hoặc vi phạm policy. Validator dùng **allowlist per target** chứ không chỉ check required subset; một unexpected App Group/Keychain group cũng cần review. Tránh chia sẻ credentials giữa host và extension khi không cần.

### 24.3. Deep link không là authorization

Associated Domains chỉ giúp iOS route URL tới app. Mọi note ID hoặc invite token đi từ link phải được validate ở backend, UI cache không flash dữ liệu sai tenant. P0 authorization không được hợp thức hóa chỉ vì AASA hoạt động đúng.

### 24.4. Privacy prompts

Usage description text cần chính xác, minh bạch, phù hợp ngữ cảnh; không yêu cầu camera/location chỉ vì đã bật capability. App Review privacy nutrition labels/PrivacyInfo.xcprivacy/third-party SDK disclosures có requirements riêng và phải được rà theo Apple policy hiện hành.

### 24.5. Release artifacts có thể chứa dữ liệu nhạy cảm

IPA, xcarchive, dSYM, screenshots và xcresult có thể chứa symbols, source paths, tokens, email hoặc test note content. Chỉ dùng synthetic data, redact logs, giới hạn access/retention và không public symbols/test screenshots nếu không cần.

### 24.6. Incident reconstruction

Khi iOS 2.4.0 (2408) bị mất dữ liệu offline, tìm:
- App Store Connect app ID/provider build ID/track;
- IPA digest, Bundle ID, version/build actual;
- Team/cert/profile/entitlements;
- Xcode run/attempt/source commit;
- dSYM UUID và report crash;
- test history của Room/Core Data/SwiftData/offline retry (tùy app);
- affected cohort/timestamp/monitoring;
- mitigation/hotfix ID mới.

Đừng chỉ nói “đã rollback trong Git” khi TestFlight/App Store users vẫn chạy binary cũ.

## 25. Decision matrix cho ba điểm Bundle ID – version – capability

Để tránh release checklist quá trừu tượng, dùng bảng quyết định sau để hiểu trạng thái và hành động.

| Bundle ID actual | Version/build actual | Entitlements/profile actual | Kết luận |
|---|---|---|---|
| Match | Match, eligible | Match | Qua identity gate; còn gates khác |
| **Mismatch** | Match | Match | **NO-GO**, rebuild correct app |
| Match | **Duplicate build** | Match | **NO-GO upload**, allocate new build |
| Match | Match | **Wrong Team/cert** | **NO-GO security** |
| Match | Match | **Missing App Group** | **NO-GO** nếu sharing critical |
| Match | Match | **aps development trong distribution** | **NO-GO** cho push-enabled distribution |
| Match | Match | **Domain missing** | **NO-GO** khi Universal Links required |
| Match | Match | Match nhưng P0 data leak | **NO-GO** dù preflight pass |
| Match | Match | Match nhưng store status pending | Chưa available/released |
| N/A vì không có target extension | Match | N/A capability không dùng | Có thể hợp lệ nếu scope được duyệt |

### 25.1. Kết luận nào được phép sau preflight?

Nếu cả ba nhóm match, có thể ghi **IDENTITY_CONFIGURATION_VERIFIED** trên đúng IPA. Không được ghi **APP_APPROVED** hay **PUBLISHED** vì chúng là trạng thái review/store/rollout khác.

### 25.2. Khi corrected build tạo identity mới

Nếu sửa CFBundleVersion 2408→2409 rồi archive/export, artifact SHA thay và cần **record/test/approve bản mới**. Không lén sửa Info.plist trong IPA đã ký. Nếu chỉ sửa AASA website không thay IPA, binary hash có thể giữ nguyên nhưng cần web deploy evidence và Universal Link re-test.

### 25.3. Không dùng phần trăm PASS để bỏ qua critical checks

Một trong 100 required items sai có thể là wrong Team signing hoặc tenant leak. Đánh giá release bằng **AND của critical requirements**, không average 99% rồi GO. Với các requirements không applicable, ghi N/A có lý do, không tính như pass hoặc omission mơ hồ.

### 25.4. Nguồn điều tra trong thứ tự hợp lý

1. Final IPA Info.plist main và extensions.
2. Final IPA signed entitlements/signature.
3. Apple Developer App ID/team/profile allowed capabilities.
4. App Store Connect app/version/build records.
5. Runtime service-side evidence (APNs/AASA/CloudKit).
6. Test reports, user impact, security/approval/rollout state.

### 25.5. Khi không đọc được bằng chứng

Một CI task parse entitlement thất bại hoặc App Store Connect API bị outage không tự chứng minh cấu hình đúng. Đánh **BLOCKED/UNKNOWN**, retry có backoff và approved exception governance khi thật sự phù hợp; critical identity/security checks mặc định NO-GO.

## 26. Ma trận 60 ca kiểm thử Bundle ID, version và capability

Bảng là **test plan**, không phải báo cáo đã chạy. Mỗi case cần ID cố định, exact source/IPA build, expected/observed values, môi trường, exit status và evidence. Khi thử lỗi, dùng **fake signing identities/test app records/synthetic data**, không cố tình upload binary sai lên tài khoản production hoặc phát hành ảnh phiếu thật.

### 26.1. Bundle ID và App ID — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **B01** | Main IPA Bundle ID đúng policy | Exact string match verified |
| **B02** | Release project Debug ID đúng, Release ID staging | Reject actual IPA staging |
| **B03** | Source Info.plist khác generated IPA Info.plist | Trust actual, flag config drift |
| **B04** | App Store Connect Bundle ID khác main IPA | NO-GO upload |
| **B05** | DisplayName đổi nhưng Bundle ID giữ nguyên | Không đánh ID drift |
| **B06** | App Store Connect numeric ID bị dùng làm Bundle ID | Validation rejects |
| **B07** | SKU được dùng thay CFBundleIdentifier | Validation rejects |
| **B08** | Signed application-identifier suffix lệch main Bundle ID | Security/signing gate fails |
| **B09** | Expected Team khác actual signer/team | Block wrong-team artifact |
| **B10** | Share Extension mang main Bundle ID | Reject nested target identity |
| **B11** | Share Extension mang staging ID trong production | Reject exact nested ID |
| **B12** | Widget có Bundle ID ngoài allowlist | Reject unexpected target |
| **B13** | App Clip capability/identifier không hợp lệ khi included | Target-specific block |
| **B14** | Explicit App ID registered đúng | Capability eligibility check pass |
| **B15** | Wildcard App ID không hỗ trợ required capability | Block/register explicit identity |
| **B16** | Bundle ID changed after first upload | Detect nonmatching App Store record |
| **B17** | Two CI jobs select different Developer teams | Reject unapproved team |
| **B18** | Installed app from different bundle ID | Treat as different app identity |
| **B19** | App prefix similar but not exact | Reject substring match |
| **B20** | All required host/nested Bundle IDs exact and verified | Pass identity scope only |

### 26.2. Version và build string — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **V01** | Actual CFBundleShortVersionString match approved value | Pass marketing version check |
| **V02** | Actual CFBundleVersion match approved build | Pass build check |
| **V03** | Release overrides MARKETING_VERSION unexpectedly | Reject resolved/IPA mismatch |
| **V04** | CURRENT_PROJECT_VERSION changed only in Debug | Reject Release IPA stale build |
| **V05** | Duplicate Bundle ID + version + build string already uploaded | Block new upload/review provider |
| **V06** | Same marketing version, new unique build string | Treat as distinct build |
| **V07** | Marketing version changed, build string invalid | Reject invalid metadata |
| **V08** | Two parallel CI jobs allocate same build string | Detect race/centralize counter |
| **V09** | Main app version differs required extension version | Reject packaging per policy |
| **V10** | Main app build differs required extension build | Reject packaging per policy |
| **V11** | Source config version correct, exported IPA wrong | Trust IPA, block |
| **V12** | App Store upload timeout for build string | Query provider before retry |
| **V13** | TestFlight already contains same build identity | Detect collision |
| **V14** | xcodebuild archive from unapproved commit | Reject stale build |
| **V15** | agvtool mutation after reviewed commit | New source/build identity required |
| **V16** | Version string format incompatible with current Apple rule | Reject |
| **V17** | Archive metadata != exported IPA metadata unexpectedly | Reject export drift |
| **V18** | Two IPA bytes differ but filename/version/build same | Separate artifacts and investigate |
| **V19** | App Store selected build 2407 vs tested 2409 | Prevent wrong build submission |
| **V20** | Main+nested version/build verified and provider unique | Pass version scope only |

### 26.3. Capability, signing, profiles và runtime — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **E01** | Push enabled and signed aps-environment production | Pass push entitlement check |
| **E02** | TestFlight candidate signed aps-environment development | Reject |
| **E03** | Source entitlement file production, IPA actual development | Reject actual drift |
| **E04** | App ID portal lacks required Push capability | Block/fix App ID |
| **E05** | Profile stale after App ID capability changed | Regenerate/reselect profile |
| **E06** | Main App Group present, extension missing | Reject sharing capability |
| **E07** | Both App Group memberships match exact group | Pass group check |
| **E08** | Keychain group prefix outside allowlist | Security block |
| **E09** | Associated Domains entitlement missing applinks domain | Block Universal Link requirement |
| **E10** | Domain entitlement correct, AASA wrong App ID | Runtime association fails |
| **E11** | iCloud container ID outside approved set | Reject |
| **E12** | Sign in with Apple entitlement/service config mismatch | Capability/service gate fails |
| **E13** | In-App Purchase products not configured on App Store Connect | Block product release readiness |
| **E14** | Background Modes expected but Info.plist lacks required entries | Functional configuration failure |
| **E15** | Camera API used, NSCameraUsageDescription missing | Privacy/runtime gate fails |
| **E16** | Photos Picker-only flow without full-library permission | Do not demand unnecessary permission |
| **E17** | Unexpected signed entitlement beyond target allowlist | Security review/block |
| **E18** | Nested Notification Service Extension signing invalid | Reject package |
| **E19** | Profile/certificate expired for selected distribution method | Block signing/export as applicable |
| **E20** | All required entitlements/service/runtime checks satisfied | Pass capability scope only |

**60 ca liên tiếp:** B01–B20, V01–V20 và E01–E20. **Pass scope only** nghĩa chỉ vượt một phần preflight; còn test security/data durability, App Store review, submission và rollout gates độc lập.

### 26.4. Template ghi nhận execution

~~~text
TEST_ID                  : E02
SOURCE_SHA               : [full commit from trusted checkout]
CI_RUN                   : [run ID and attempt]
ARCHIVE_ID               : [immutable artifact ID]
EXPORTED_IPA_SHA256      : [measured actual digest]
MAIN_BUNDLE_ID           : com.example.fieldnotes
MARKETING_VERSION        : 2.4.0
BUILD_STRING             : 2408
EXPECTED_APS_ENVIRONMENT : production
OBSERVED_APS_ENVIRONMENT : [read from signed IPA]
PROVISIONING_PROFILE     : [verified profile reference]
EXPECTED_RESULT          : FAIL_IF_NOT_PRODUCTION
OBSERVED_RESULT          : [only after execution]
STATUS                   : NOT_RUN
EVIDENCE                 : [restricted machine-readable log]
OWNER                    : [release/security/ios team]
~~~

### 26.5. Provider history cần được đo thật

CI script có thể đọc IPA version/build offline, nhưng **không thể kết luận build string unique trên App Store Connect** chỉ dựa local project. Cần query provider record khi có quyền và ghi trạng thái. API không sẵn có → PENDING/BLOCKED, không gán unique=true do chưa thấy lỗi.

### 26.6. Device tests bổ sung static entitlement checks

Một signed group entitlement đúng nên kèm **Share Extension→shared folder integration**, Associated Domains kèm AASA/device test, Push kèm APNs production test và Background Mode kèm process/deferred execution test. Không dùng một static plist comparison làm bằng chứng tính năng runtime đã thành công.

### 26.7. Phân loại lỗi theo release gate

- Wrong Bundle ID/Team, unsigned app, unexpected sensitive entitlement → identity/security blocker.
- Duplicate build string → provider/upload blocker.
- Associated Domains/AASA failure → functional blocker nếu feature critical.
- Missing privacy usage key → potential runtime/compliance blocker.
- Store processing pending → distribution state pending, không suy binary xấu.

### 26.8. Test cases chưa triển khai không được tính đã chạy

Có 60 dòng trong bảng không phải có 60 test methods hoặc 60 PASS. Nếu test script chưa viết, status **NOT_IMPLEMENTED/NOT_RUN**. Nếu provider API fail, status **BLOCKED_INFRA/UNKNOWN**. Không rút missing cases khỏi denominator của mandatory suite để làm tỷ lệ xanh.

## 27. Bài tập FieldNotes: ba quyết định release độc lập

Ba ca **A, B, C hoàn toàn độc lập**. Không cộng mẫu số hoặc dùng App Store records của ca khác. Mã Team/Bundle ID/build, thời điểm và các kết quả đều là **fixtures học tập**, không phải upload/binary thực.

### 27.1. Cách tính và policy

1. **Verified coverage = số unique mandatory obligations VERIFIED / tổng unique mandatory obligations**.
2. MISMATCH, UNKNOWN/BLOCKED và NOT_RUN đều **chưa verified**.
3. Rerun không tạo thêm unique obligations.
4. Bundle ID production sai, signer/entitlement critical sai, build identity không hợp lệ hoặc P0 security thiếu → **NO-GO**.
5. Khi sửa làm IPA bytes thay đổi, phải tạo **new artifact/attempt ID**, reverify các checks đã PASS trên candidate mới. Các bước đề bài sẽ nói rõ việc reverify.
6. Provider status cần truy vấn actual App Store Connect, không tự điền.
7. TestFlight accessible không phải production App Store released.
8. Mẫu số đã loại N/A đúng scope, không coi N/A là PASS.
9. Chỉ các groups đề nói được thay đổi sau mỗi bước.
10. Đạt 100% trong scope chưa chứng minh Apple App Review đã duyệt.

### 27.2. Ca A — sai Bundle ID và build string

Ứng dụng **FN-IOS-2.4.0-A** từ commit **C-A17**, dự kiến: Bundle ID **com.example.fieldnotes**, marketing **2.4.0**, build **2408**, Share Extension **com.example.fieldnotes.share**, channel **TestFlight**. IPA ban đầu có **com.example.fieldnotes.staging**, marketing **2.4.0**, build **2407**. Chưa upload.

Có đúng **18 mandatory obligations**:

| Nhóm | Số | Baseline | Nội dung |
|---|---:|---|---|
| **A-V** | **12** | VERIFIED | Source SHA, toolchain, archive/IPA hash, certificate integrity, marketing version, baseline tests và 12 checks độc lập khác không xung đột |
| **A-X** | **2** | MISMATCH | Main Bundle ID staging; CFBundleVersion 2407 khác approved 2408 |
| **A-U** | **2** | UNKNOWN | Provider app record Bundle ID chưa query; build collision/history chưa query |
| **A-N** | **2** | NOT_RUN | Nested Share Extension Bundle ID và signed App Group entitlement chưa inspect |

Tổng **12+2+2+2=18**, không phải 18 lần upload.

**A1:** sửa Release target, archive/export **IPA mới**, actual Bundle ID production và build 2408; lưu SHA mới, **reverify 12 A-V checks trên artifact mới PASS**, hai A-X thành VERIFIED. A-U và A-N giữ nguyên.

**A2:** query Apple provider app record xác nhận **com.example.fieldnotes**, provider history cho build **(2.4.0, 2408)** không va chạm và hợp lệ; hai A-U thành VERIFIED. A-N vẫn NOT_RUN.

**A3:** inspect exported IPA nested Share Extension, xác minh exact Bundle ID **com.example.fieldnotes.share** và signed App Group **group.com.example.fieldnotes**; hai A-N thành VERIFIED. Không có provider upload/review/rollout trong fixture.

**Câu hỏi Ca A:**

1. Có bao nhiêu mandatory obligations?
2. Baseline có bao nhiêu VERIFIED và unresolved?
3. Verified coverage baseline là bao nhiêu?
4. Vì sao IPA chứa Bundle ID staging phải NO-GO?
5. Sau A1 có bao nhiêu VERIFIED và tỷ lệ bao nhiêu?
6. Sau A2 có bao nhiêu VERIFIED và tỷ lệ bao nhiêu?
7. Sau A3 có bao nhiêu VERIFIED và tỷ lệ bao nhiêu?
8. Vì sao A1 phải có IPA SHA mới và reverify 12 checks trước đó?
9. Nếu App Store Connect Bundle ID không khớp, có nên sửa IPA Info.plist sau khi ký không?
10. Sau A3 có thể tuyên bố App Store production đã released chưa?

### 27.3. Ca B — signed capabilities sai trên TestFlight candidate

Ca B độc lập A, source **C-B22**, production Bundle ID **com.example.fieldnotes**, version **2.4.1**, build **2412**. Kế hoạch dùng TestFlight với Push, App Group Share Extension và Universal Links.

Có **15 mandatory obligations**:

| Nhóm | Số | Baseline | Nội dung |
|---|---:|---|---|
| **B-V** | **9** | VERIFIED | Bundle ID/version/build, source/IPA integrity, cert validity, signed host App Group, Associated Domains và các checks độc lập |
| **B-X** | **2** | MISMATCH | Main signed aps-environment **development** (cần production); Share Extension **thiếu App Group** |
| **B-U** | **1** | UNKNOWN | Profile/App ID capability allowlist chưa verify sau khi capability vừa thay |
| **B-N** | **3** | NOT_RUN | APNs production delivery, Share import qua container và Universal Link AASA runtime tests |

**B1:** sửa capability/profile/team selection, archive/export IPA mới với production APNs entitlement và extension App Group đúng; reverify chín B-V checks trên IPA mới PASS, hai B-X thành VERIFIED. B-U vẫn UNKNOWN.

**B2:** Admin xác minh explicit App ID/provisioning profile đã được cập nhật, kiểm entitlement allowlist và actual Team/profile, B-U thành VERIFIED.

**B3:** chạy đủ ba runtime tests trên TestFlight/test environment phù hợp và PASS: push production, Share Extension→App Group→host import, Universal Link trên **domain thật được kiểm soát với AASA hợp lệ**. B-N thành VERIFIED. Không có production rollout.

**Câu hỏi Ca B:**

1. Có bao nhiêu mandatory obligations?
2. Baseline có bao nhiêu VERIFIED và unresolved?
3. Verified coverage baseline là bao nhiêu?
4. Vì sao Debug APNs sandbox hoạt động không chứng minh TestFlight production push đúng?
5. Vì sao host có App Group mà Share Extension thiếu vẫn có thể fail?
6. Sau B1 verified count/coverage là bao nhiêu, và vì sao phải tạo IPA identity mới?
7. Sau B2 verified count/coverage là bao nhiêu?
8. Sau B3 verified count/coverage là bao nhiêu?
9. Website AASA đúng có thay được signed Associated Domains entitlement không?
10. Sau B3 có thể nói App Store production đã approved/released chưa?

### 27.4. Ca C — chọn sai build trong App Store Connect

Ca C độc lập A/B. CI đã test/approve **FieldNotes 2.5.0 build 2503**, Bundle ID **com.example.fieldnotes**, IPA hash ký hiệu **H-C2503**. App Store Connect có hai processed builds **2502** và **2503**, nhưng release manager đang chọn **2502** để submit; approval chỉ ghi nhãn **2.5.0** chưa gắn provider build ID/IPA hash.

Có **24 mandatory obligations**:

| Nhóm | Số | Baseline | Nội dung |
|---|---:|---|---|
| **C-V** | **17** | VERIFIED | Source/IPA/cert/entitlements, version/build 2503 đã test, privacy preflight và các independent release checks |
| **C-X** | **2** | MISMATCH | Selected provider build **2502** thay 2503; approval thiếu binding tới build 2503/H-C2503 |
| **C-P** | **3** | BLOCKED_PROVIDER | Provider API outage: chưa verify processing eligibility, TestFlight group và current submission state cho 2503 |
| **C-N** | **2** | NOT_RUN | Device test offline process-relaunch và cached image no-flash khi account switch |

**C1:** chọn đúng provider build **2503**, tạo authorized approval gắn **H-C2503 + build 2503 + App Store release channel**. Hai C-X thành VERIFIED; binary không thay nhưng approval/provider selection events phải có audit.

**C2:** provider API hồi phục; query ba states liên quan đúng build 2503, ba C-P thành VERIFIED.

**C3:** chạy hai device/security tests chưa chạy trên build/candidate 2503, cả hai PASS. C-N thành VERIFIED. Giả định các gates khác không phát hiện lỗi mới; không có thông tin production rollout thực.

**Câu hỏi Ca C:**

1. Tổng mandatory obligations là bao nhiêu?
2. Baseline có bao nhiêu VERIFIED và unresolved?
3. Verified coverage baseline là bao nhiêu?
4. Vì sao chọn build 2502 dù version 2.5.0 giống 2503 vẫn NO-GO?
5. Vì sao approval chỉ ghi marketing version 2.5.0 là không đủ?
6. Sau C1 verified count/coverage là bao nhiêu?
7. Sau C2 verified count/coverage là bao nhiêu?
8. Sau C3 verified count/coverage là bao nhiêu?
9. Vì sao provider API outage không được coi PASS và signature verify không thay được device tests?
10. Sau 24/24 còn cần những provider/approval/rollout evidence nào trước khi nói users đã nhận update?

### 27.5. Bài nộp thực hành

Ngoài 30 câu trả lời, nộp:
1. Sơ đồ 5/6 lớp identity Xcode→App Store Connect.
2. Matrix main/nested Bundle IDs và signing.
3. Policy marketing/build string, collision detection.
4. Lệnh đọc xcarchive/IPA Info.plist.
5. Signer/Profile/Team ID verification plan.
6. Entitlement allowlist per target.
7. APNs development/production test plan.
8. App Group/Keychain security review.
9. Associated Domains/AASA web/runtime validation.
10. Usage descriptions/PrivacyInfo.xcprivacy review.
11. CI preflight report với typed failure categories.
12. Release manifest gắn IPA SHA/source/build.
13. App Store Connect provider build selection/receipt.
14. Runtime tests cho Push/Share/Universal Links.
15. Synthetic test account isolation.
16. Risk register P0/P1/P2.
17. Certificate/profile rotation readiness.
18. UNKNOWN/NOT_RUN evidence records đúng.
19. GO/NO-GO decision gắn artifact.
20. Incident reconstruction từ store build ID về commit.

### 27.6. Không cộng dữ kiện các ca

**Ca A:** 18 obligations Bundle ID/version/extension trước upload; **Ca B:** 15 capability/runtime TestFlight obligations; **Ca C:** 24 provider selection/approval/release readiness obligations. Không cộng mẫu số 18+15+24 làm một release pass rate hay dùng một PASS của B để bù blocker của C.

## 28. Đáp án FieldNotes: tính coverage và ra quyết định đúng

### 28.1. Ca A — 12/18 rồi 14/18, 16/18, 18/18

Baseline gồm **18 obligations**, **12 VERIFIED**, 2 MISMATCH, 2 UNKNOWN và 2 NOT_RUN. Tổng unresolved **2+2+2=6**.

\[
\text{Baseline verified coverage}=
\frac{12}{18}\times100\%\approx66{,}67\%.
\]

**NO-GO** vì uploaded candidate đang có **Bundle ID staging** và build string không phải số đã phê duyệt; chưa có App Store Connect app record/history evidence và chưa inspect nested extension. Một Team/Bundle ID production mismatch không được giải bằng cách giả policy cho phép staging.

**A1:** sửa target, tạo IPA mới và reverify đủ 12 A-V checks trên IPA mới; 2 lỗi A-X được khắc phục → **14/18 = 77,78%**. Nếu không reverify A-V trên IPA mới thì con số không hợp lệ; đề đã giả định việc này được thực hiện.

**A2:** App Store Connect app identity và build number collision/history đã được query/verified → **16/18 = 88,89%**.

**A3:** nested Share Extension Bundle ID và signed App Group verified → **18/18 = 100%** ở scope pre-upload identity/extension readiness.

| Mốc | VERIFIED | Unresolved | Coverage | Release state |
|---|---:|---:|---:|---|
| Baseline | **12** | **6** | **66,67%** | NO-GO |
| Sau A1 | **14** | **4** | **77,78%** | Chưa provider/extension |
| Sau A2 | **16** | **2** | **88,89%** | Chưa extension |
| Sau A3 | **18** | **0** | **100%** | Eligible for separate upload approval |

**A3 chưa có upload/review/release**, nên không thể nói production users đã nhận app. Nếu app record Bundle ID khác, **không chỉnh Info.plist của IPA đã ký**: xử lý App Store Connect app identity theo Apple workflow hoặc build candidate đúng, verify chữ ký và approval.

### 28.2. Ca B — 9/15 rồi 11/15, 12/15, 15/15

Có **15 obligations**, baseline **9 VERIFIED**, 2 entitlement MISMATCH, 1 UNKNOWN App ID/profile, 3 NOT_RUN runtime. **Unresolved = 2+1+3=6**.

\[
\frac{9}{15}\times100\%=60\%.
\]

**NO-GO**: app TestFlight ký **aps-environment development** thay production, extension thiếu App Group nên có nguy cơ share import fail. Một Debug app nhận sandbox push không chứng minh TestFlight dùng đúng production APNs topic/token/backend.

**B1:** fix/re-sign IPA, reverify chín B-V checks và khắc phục hai entitlements → **11/15 ≈ 73,33%**. Sign/export thay bytes, phải có IPA SHA/attempt mới; không dùng approval của binary cũ mà không rebind.

**B2:** profile/App ID allowlist verified → **12/15 = 80%**.

**B3:** ba runtime tests PASS trên bối cảnh distribution phù hợp → **15/15 = 100%** trong scope capability/runtime.

| Mốc | VERIFIED | Unresolved | Coverage | Release state |
|---|---:|---:|---:|---|
| Baseline | **9** | **6** | **60%** | NO-GO |
| Sau B1 | **11** | **4** | **73,33%** | Chờ profile/runtime |
| Sau B2 | **12** | **3** | **80%** | Chờ runtime |
| Sau B3 | **15** | **0** | **100%** | Ready for separate store gates |

AASA website đúng **không thay signed associated-domains entitlement**; cần cả hai phía. 15/15 **không có nghĩa App Review approved** vì đề không có review/production rollout event. Tài khoản backend/tenant isolation và App Store Connect review vẫn là những phạm vi kiểm riêng.

### 28.3. Ca C — 17/24 rồi 19/24, 22/24, 24/24

Có **24 obligations**, baseline **17 VERIFIED**, 2 MISMATCH, 3 BLOCKED_PROVIDER, 2 NOT_RUN → unresolved 7**.

\[
\frac{17}{24}\times100\%\approx70{,}83\%.
\]

**NO-GO**: build selected **2502** khác tested/approved **2503**; approval “2.5.0” thiếu hash/ID binding. Hai builds có cùng marketing version nhưng **CFBundleVersion và IPA bytes khác**, không thể tráo.

**C1:** selected build 2503, authorized approval gắn H-C2503 và provider build 2503 → **19/24 ≈ 79,17%**.

**C2:** provider API phục hồi, xác minh ba statuses/receipts cho đúng build 2503 → **22/24 ≈ 91,67%**.

**C3:** hai required device tests (offline relaunch và no-flash cross-account) chạy PASS → **24/24 = 100%** cho readiness scope.

| Mốc | VERIFIED | Unresolved | Coverage | Decision |
|---|---:|---:|---:|---|
| Baseline | **17** | **7** | **70,83%** | NO-GO |
| Sau C1 | **19** | **5** | **79,17%** | Chờ provider + device |
| Sau C2 | **22** | **2** | **91,67%** | Chờ device P0 |
| Sau C3 | **24** | **0** | **100%** | Eligible for authorized store release |

Provider outage không phải PASS. Code signing/entitlements đúng cũng không thay tests về offline data durability/tenant isolation. **24/24 chỉ nói ready trong scope giả định**: còn cần Apple review/release state, approved rollout activation, monitoring và provider evidence trước khi tuyên bố production users đã nhận build.

### 28.4. Tóm tắt ba ca không cộng mẫu số

~~~text
CA A — Identity/version before upload:
  Total=18; baseline=12 PASS + 2 MISMATCH
                      + 2 UNKNOWN + 2 NOT_RUN
  Baseline=12/18=66.67%
  A1=14/18=77.78%
  A2=16/18=88.89%
  A3=18/18=100% (pre-upload readiness only)

CA B — Capabilities/profile/runtime:
  Total=15; baseline=9 PASS + 2 MISMATCH
                      + 1 UNKNOWN + 3 NOT_RUN
  Baseline=9/15=60%
  B1=11/15=73.33%
  B2=12/15=80%
  B3=15/15=100% (capability scope only)

CA C — Provider/approval/release readiness:
  Total=24; baseline=17 PASS + 2 MISMATCH
                      + 3 BLOCKED + 2 NOT_RUN
  Baseline=17/24=70.83%
  C1=19/24=79.17%
  C2=22/24=91.67%
  C3=24/24=100% (not necessarily published)
~~~

### 28.5. Thang đánh giá bài nộp

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ca A: identity/version/extension | **25%** | Đúng 12,14,16,18/18 và reverify new IPA |
| Ca B: APNs/App Group/profile | **25%** | Đúng 9,11,12,15/15, không trộn runtime với entitlement |
| Ca C: provider build/approval | **25%** | Đúng 17,19,22,24/24, approval subject-specific |
| Apple/Xcode terminology và commands | **10%** | Bundle ID/App ID/Team/version/build tách đúng |
| Security/privacy/CI evidence | **10%** | Không lộ secret, policy P0 gate rõ |
| Trung thực về evidence | **5%** | Không gọi NOT_RUN/UNKNOWN là PASS |

Tổng trọng số **100%**. Không đạt nếu A1 chỉ đổi Info.plist sau signing, B1 xem sandbox Push như production validation, hoặc C1 dùng approval cho build 2502 để publish 2503.

## 29. 50 anti-patterns khi kiểm identity và capabilities trước phát hành iOS

1. **Chỉ xem tên FieldNotes trên Home Screen rồi kết luận Bundle ID đúng**, không đọc CFBundleIdentifier.
2. **Lấy PRODUCT_BUNDLE_IDENTIFIER ở Debug thay cho Release**, bỏ qua xcconfig overrides.
3. **Tin source Info.plist mà không xem generated Info.plist trong archive**, sai actual value.
4. **Tin archive PASS mà không inspect IPA sau export**, bỏ drift do signing.
5. **Dùng App Store Connect numeric App ID làm Bundle ID**, lẫn hai identity.
6. **Dùng SKU làm application identifier**, sai loại ID.
7. **Coi App ID Prefix luôn bằng Team ID trong mọi trường hợp**, bỏ legacy profiles.
8. **Sử dụng wildcard App ID cho capability đòi explicit App ID**, signing fail.
9. **Không verify Bundle ID của App Store Connect app record trước upload**, khóa sai identity.
10. **Đổi Bundle ID production để đổi tên marketing**, tạo app identity mới ngoài ý muốn.
11. **Dùng staging Bundle ID cho production IPA**, sai app record/capability.
12. **Kiểm Bundle ID bằng substring**, chấp nhận com.example.fieldnotes.staging.
13. **Dùng chung Bundle ID cho host và Share Extension**, nested target invalid.
14. **Chỉ inspect host app, bỏ qua appex/widgets/App Clips**, missing entitlements.
15. **Không inventory nested bundles**, không biết IPA có thêm target nào.
16. **Coi CFBundleShortVersionString chính là CFBundleVersion**, mất phân biệt build.
17. **Quên tăng CFBundleVersion khi upload binary mới**, collision provider build.
18. **Hai CI jobs cùng cấp build number**, race khó điều tra.
19. **Ghi version trong YAML khác IPA nhưng vẫn PASS**, copy expected→observed.
20. **Coi cùng marketing version nghĩa cùng code/artifact**, bỏ commit/IPA SHA.
21. **Patch CFBundleVersion trong IPA đã ký**, phá signature/provenance.
22. **Dùng agvtool mutation sau source approval mà không ghi new input**, stale review.
23. **Không query App Store Connect build history**, báo unique khi đã trùng.
24. **Upload timeout rồi tự retry vô hạn**, không kiểm provider đã nhận hay chưa.
25. **Chọn build 2407 để review dù QA đã test 2409**, wrong release.
26. **Coi upload CLI exit 0 nghĩa TestFlight processed**, sai provider state.
27. **Coi TestFlight install success là production App Store published**, sai audience.
28. **Bật capability trong Xcode rồi mặc định signed entitlement có mặt**, không verify IPA.
29. **Bật App ID service nhưng dùng cached old provisioning profile**, invalid entitlement allowlist.
30. **Chỉ đọc file FieldNotes.entitlements thay vì actual codesign output**, thiếu expansion/signing context.
31. **Không kiểm certificate/Team ID**, ký bằng wrong membership.
32. **Lưu P12/private key/password trong release manifest**, lộ signing secrets.
33. **Dùng development aps-environment trong TestFlight build**, push production fail.
34. **Debug APNs sandbox chạy được rồi bỏ kiểm production token/topic**, không đủ coverage.
35. **Coi user notification permission đồng nghĩa APNs entitlement**, sai mô hình.
36. **Host có App Group nhưng extension thiếu**, shared container không hoạt động.
37. **Nhầm App Groups với Keychain Sharing**, chia sẻ credentials ngoài ý muốn.
38. **Cho extension đọc shared data mà không kiểm account owner**, leak giữa users.
39. **Associated Domains entitlement có domain nhưng AASA thiếu App ID**, Universal Link fail.
40. **Coi Universal Link hợp lệ là user được quyền xem note ID**, thiếu backend ACL.
41. **Dùng domain example.invalid trong production association rồi báo PASS**, không có AASA thật.
42. **Coi Background Modes checkbox là bảo đảm OS chạy worker đúng giờ**, false SLA.
43. **Nhầm UIBackgroundModes với mọi signed entitlement**, validator sai type.
44. **Không khai usage description cho camera API thực dùng**, runtime/review failure.
45. **Bắt user cấp Photos full access dù system picker đủ**, permission quá mức.
46. **Không rà PrivacyInfo.xcprivacy/SDK disclosures khi applicable**, compliance gap.
47. **Gọi check 99% PASS dù wrong Team hoặc P0 tenant leak**, averaging nguy hiểm.
48. **Xóa upload attempt lỗi sau khi retry thành công**, mất forensic evidence.
49. **Không lưu IPA SHA, source SHA, build ID và provider build ID**, khó truy vết.
50. **Gọi một bài học/test plan là bằng chứng IPA đã upload/published**, báo cáo sai sự thật.

### 29.1. Không phải lỗi nào cũng cùng severity

Sai localized display name có thể là usability bug, nhưng wrong Team/Bundle ID, unexpected Keychain entitlement, data leak giữa tenant hoặc signer compromise có thể là **P0 release blocker**. Severity dựa impact, exploitability, privacy và khả năng khôi phục, không dựa tổng số dòng checklist PASS.

### 29.2. Sửa đúng lớp thay vì chữa triệu chứng

- **Bundle ID/CFBundleVersion sai:** sửa Xcode config rồi archive/export lại.
- **Signed entitlement sai:** sửa Xcode target, App ID/profile và signing, tạo final IPA mới.
- **AASA sai:** sửa website config, test association; IPA có thể không cần rebuild nếu entitlement đúng.
- **APNs server sai:** sửa topic/token/credential routing, không tự đổi app identity.
- **Provider chọn nhầm build:** sửa selection/approval mapping, không đổi CFBundleVersion trong IPA cũ.
- **Usage description thiếu:** sửa Info.plist/project rồi build lại, test runtime permission.
- **P0 cross-account leak:** sửa authorization/cache, thêm regression tests, không bỏ gate.

### 29.3. Không đánh đồng reliability và compliance

Một IPA có thể ký hợp lệ nhưng privacy manifest sai; một IPA privacy hợp lệ vẫn có thể làm mất dữ liệu offline; một app version đúng vẫn có thể mắc security bug. Preflight identity/capability là **một phần** của release assurance, phải kết hợp testing, review và monitoring.

### 29.4. Thực hành an toàn

Mô phỏng sai profile/APNs entitlement/Bundle ID bằng **test project/fixtures**, không sửa production Apple Developer records hoặc revoke certificate thật chỉ để làm bài. Không nhập App Store Connect API key vào code snippet, ticket hay artifacts. Chỉ công bố **public certificate identifiers** theo policy.

## 30. Checklist preflight iOS trước TestFlight và App Store

Checklist này nên trở thành **CI gates có evidence**, không phải các hộp tick thủ công. Một mục chỉ được đánh hoàn tất khi có dữ liệu **observed từ đúng artifact/provider**; các giá trị trong bài là placeholders, **không chứng minh FieldNotes thật đã được kiểm**.

### 30.1. Source, target, scheme và build environment

- [ ] Có full commit SHA của protected source, không chỉ branch latest.
- [ ] Worktree/build inputs sạch hoặc được auditable theo release policy.
- [ ] Xcode version/build number và Apple SDK version được ghi.
- [ ] macOS CI runner identity và toolchain versions được pin/ghi.
- [ ] Build action dùng đúng target/scheme/configuration Release.
- [ ] Không archive nhầm staging/demo target.
- [ ] Đã kiểm xcconfig inheritance, command-line overrides.
- [ ] Build settings actual được lấy từ trusted xcodebuild invocation.
- [ ] Build inputs/Swift Package.resolved/CocoaPods locks có provenance khi dùng.
- [ ] Nếu có shared KMP/Flutter/React Native layer, iOS Xcode signing vẫn được kiểm riêng.
- [ ] CI run/attempt và artifact identity được ghi.
- [ ] Build failure/timeout được báo FAIL/BLOCKED, không PASS giả.

### 30.2. Main Bundle ID và nested targets

- [ ] Actual main .app Info.plist có CFBundleIdentifier đúng.
- [ ] Bundle ID là production explicit identity, không phải staging.
- [ ] App Store Connect app record Bundle ID khớp actual.
- [ ] App Store Connect numeric ID/SKU được lưu riêng Bundle ID.
- [ ] Team ID/signer/account đúng approved membership.
- [ ] Signed application-identifier suffix/prefix phù hợp App ID/profile.
- [ ] Không check Bundle ID bằng substring mơ hồ.
- [ ] Đã inventory mọi nested appex/widgets/App Clip hiện diện.
- [ ] Share Extension có exact Bundle ID theo policy.
- [ ] Notification Service Extension có exact ID và signing nếu tồn tại.
- [ ] Widget/App Clip targets được kiểm policies riêng khi có.
- [ ] Không dùng Bundle ID host cho nested extension.
- [ ] App name/display name được kiểm nhưng không dùng làm identity.

### 30.3. Marketing version, build string và App Store Connect

- [ ] CFBundleShortVersionString của main IPA khớp approved marketing version.
- [ ] CFBundleVersion của main IPA khớp approved build string.
- [ ] Các version/build values tuân current Apple format/policy.
- [ ] MARKETING_VERSION và CURRENT_PROJECT_VERSION actual được ghi.
- [ ] Debug/Release xcconfig overrides đã được kiểm.
- [ ] Version/build consistency của nested bundles được verified.
- [ ] Central build counter tránh hai CI runs cấp trùng.
- [ ] Provider history đã query để kiểm build collision/eligibility.
- [ ] Không reuse same bundle/version/build tuple cho binary mới trái provider rule.
- [ ] Nếu App Store Connect API unreachable, status BLOCKED/UNKNOWN rõ.
- [ ] Approval subject nêu Bundle ID + version + build + IPA SHA.
- [ ] Store selected build ID bằng build ID đã test.
- [ ] Không dùng cùng marketing version để khẳng định same artifact.

### 30.4. Signing identity và provisioning

- [ ] Xcode Signing & Capabilities của đúng target được rà.
- [ ] Actual signed entitlements từ exported IPA đã parse.
- [ ] Actual certificate public fingerprint và Team ID được verify.
- [ ] Development/AdHoc/AppStore channel được chọn đúng.
- [ ] Provisioning profile/App ID context được kiểm khi applicable.
- [ ] UUID/expiry/entitlement allowlist được ghi từ profile, không bịa.
- [ ] Khi App ID capabilities đổi, cached profile được regenerate/reselect.
- [ ] application-identifier khớp App ID prefix + target Bundle ID.
- [ ] keychain-access-groups thuộc allowlist.
- [ ] Không có unexpected sensitive entitlements.
- [ ] Nested code signatures được verify theo policy.
- [ ] Archive entitlements và exported IPA entitlements được so.
- [ ] Signing/export options có hash/provenance riêng.
- [ ] Không lưu P12, private key, password, API token trong report.
- [ ] Access signing credentials chỉ có protected CI workflows.

### 30.5. Push, App Groups, Associated Domains và app services

- [ ] Nếu Push enabled, actual aps-environment đúng distribution profile.
- [ ] TestFlight/AppStore context cần production APNs, không dùng sandbox nhầm.
- [ ] APNs topic/credentials/server routing đúng actual Bundle ID.
- [ ] UserNotifications permission flow và token refresh được kiểm.
- [ ] App Group identifier được allowlist cho host và extension cần chia sẻ.
- [ ] Shared-container runtime test PASS, không chỉ entitlement check.
- [ ] Keychain Sharing được phân quyền và test riêng với App Groups.
- [ ] Associated Domains entitlement có exact approved domain/prefix.
- [ ] AASA từ HTTPS website thật có schema/App ID/path match.
- [ ] Universal Link runtime test thực trên iOS context phù hợp.
- [ ] Universal Links vẫn kiểm backend ACL theo note/user/tenant.
- [ ] iCloud containers/CloudKit production setup verified nếu dùng.
- [ ] Sign in with Apple service/entitlement/backend setup verified nếu dùng.
- [ ] In-App Purchase product IDs/agreements/server validation được rà nếu dùng.
- [ ] App services không dùng được ghi N/A, không ép entitlement thừa.
- [ ] App ID explicit/wildcard compatibility được xác minh.

### 30.6. Background Modes, permissions và privacy

- [ ] UIBackgroundModes entries khớp background execution design nếu áp dụng.
- [ ] BGTaskScheduler permitted IDs được khai đúng nếu API yêu cầu.
- [ ] Không có expectation OS chạy background task đúng thời gian cố định.
- [ ] Offline save luôn có durable local state, retry idempotent.
- [ ] NSCameraUsageDescription có nếu capture camera.
- [ ] NSMicrophoneUsageDescription có nếu thu âm.
- [ ] Location usage descriptions chỉ có theo actual location APIs.
- [ ] Photo picker permission model được chọn đúng và tối thiểu.
- [ ] User từ chối permission không gây crash/data loss.
- [ ] PrivacyInfo.xcprivacy/required-reason APIs/SDK declarations được rà khi applicable.
- [ ] App privacy disclosures/App Review requirements được kiểm.
- [ ] Không log note text/ảnh/token vào CI artifacts/crash logs.

### 30.7. IPA final, test evidence và CI gate

- [ ] xcarchive có source/build identity/Info.plist checked.
- [ ] Exported IPA được inspect lại độc lập, không trust archive alone.
- [ ] IPA file non-empty, expected format, safe extraction/parse.
- [ ] Actual main/nested Info.plist keys đọc đủ.
- [ ] Actual signed entitlements/codesign verify PASS.
- [ ] IPA exact byte count và SHA-256 được đo.
- [ ] Artifact registry copy hash match uploaded IPA bytes.
- [ ] Unit/integration/UI/device tests thuộc correct build/version.
- [ ] Required tests không FAIL, NOT_RUN hoặc BLOCKED ngoài approved governance.
- [ ] Push/Share/Universal Links có runtime test khi critical.
- [ ] P0 offline data loss/tenant leak tests PASS.
- [ ] dSYM UUIDs match binary và symbols được lưu theo release.
- [ ] Test/approval evidence gắn source SHA và IPA hash.
- [ ] CI output có PASS/FAIL/BLOCKED, không set success theo empty outputs.
- [ ] IPA rebuild/sign khác SHA phải reverify/reapprove theo policy.

### 30.8. App Store Connect và rollout evidence

- [ ] App Store Connect đúng app/team/Bundle ID.
- [ ] Marketing version/build record provider mapping đúng.
- [ ] Upload attempt và provider build ID được lưu.
- [ ] IPA SHA actual được đối chiếu với uploader submitted bytes.
- [ ] Processing state queried và recorded theo UTC timestamps.
- [ ] TestFlight group availability không suy từ upload success.
- [ ] App Store version/review status được quan sát độc lập.
- [ ] Phased/manual release approvals có authorized actor.
- [ ] Store selected build bằng approved and tested build.
- [ ] Rollout/territory/cohort/status events có journal.
- [ ] Monitoring crash/offline outbox/backend authorization sẵn sàng.
- [ ] Có stop release/hotfix/runbook theo provider constraints.
- [ ] Không gọi git revert là installed app rollback hoàn tất.

### 30.9. Release preflight evidence record mẫu

~~~text
RELEASE_ID                  : [platform release]
SOURCE_COMMIT               : [full verified SHA]
CI_RUN_ATTEMPT              : [run/attempt IDs]
XCODE_VERSION_BUILD         : [observed Xcode identity]
IOS_SDK                     : [actual SDK]
SCHEME_CONFIGURATION        : [approved Release scheme/config]
APP_STORE_CONNECT_APP_ID    : [provider ID]
EXPECTED_BUNDLE_ID          : com.example.fieldnotes
OBSERVED_BUNDLE_ID          : [from final IPA Info.plist]
EXPECTED_MARKETING_VERSION  : 2.4.0
OBSERVED_MARKETING_VERSION  : [from IPA]
EXPECTED_BUILD_STRING       : 2408
OBSERVED_BUILD_STRING       : [from IPA]
EXPECTED_TEAM               : [approved Team]
OBSERVED_SIGNER_TEAM        : [verified signature/profile]
MAIN_ENTITLEMENTS           : [structured verified object]
NESTED_TARGETS              : [IDs, version/build, entitlement refs]
PROFILE_UUID_EXPIRY         : [when applicable]
IPA_SHA256                  : [measured final IPA digest]
IPASIZE_BYTES               : [actual bytes]
SIGNATURE_VERIFICATION      : [observed pass/fail]
APP_STORE_BUILD_COLLISION   : [provider checked result]
TEST_REPORTS                : [matching build subject]
P0_SECURITY_QUALITY_GATE    : [verified result]
PRIVACY_COMPLIANCE          : [verified status]
APPROVAL                    : [actor, role, subject digest]
PROVIDER_BUILD_ID           : [after upload]
PROCESSING_REVIEW_ROLLOUT   : [current provider status]
DECISION                    : GO / NO-GO / PENDING
~~~

Đây là **record template**, chưa có actual release evidence. Các trường expected có thể hiện ở manifest; trường observed phải điền từ **công cụ/provider thật** và được verify. Nếu build number chưa kiểm được unique, trạng thái upload readiness còn PENDING; không xóa dòng để đạt PASS.

### 30.10. Khi nào được ký quyết định GO?

Chỉ khi identity/version/build/capability của **exact final IPA** khớp approved policy, mandatory tests/security/privacy gates PASS, uploader đúng artifact và approver có thẩm quyền. Sau đó còn **provider processing/review/release state**, nên GO nội bộ để upload khác **PUBLISHED**. Mỗi quyết định có timestamp/actor/evidence, không được sửa lùi sau sự cố.

## 31. Nguồn chính thức và quy trình kiểm lại theo Xcode/Apple policy

Các tài liệu sau là nguồn để xác minh **định nghĩa Bundle ID, version/build string, App ID capability allowlist, signing/provisioning, entitlements và App Store Connect lifecycle**. Chính sách Apple, Xcode versions, APIs và requirement của App Store có thể đổi; hãy kiểm lại khi chạy release thật. Các lệnh trong bài là **ví dụ**, chưa được thi hành trên repo FieldNotes.

### 31.1. Bundle ID, version và build number

- [Apple — Preparing your app for distribution](https://developer.apple.com/documentation/xcode/preparing-your-app-for-distribution)
- [Apple — Bundle ID / app information in App Store Connect](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-compliance-information)
- [Apple — Upload builds to App Store Connect](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds)
- [Apple — Information Property List: CFBundleIdentifier](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleidentifier)
- [Apple — Information Property List: CFBundleShortVersionString](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleshortversionstring)
- [Apple — Information Property List: CFBundleVersion](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleversion)

**Điểm đã xác minh từ Apple:** App Store Connect yêu cầu Bundle ID của app record khớp Bundle ID của build; một build được nhận diện bởi **Bundle ID + version number + build string**. Xcode phân biệt **CFBundleShortVersionString** và **CFBundleVersion**; cả hai cần được đưa vào gói theo quy tắc Apple. Upload có bước processing trước khi build xuất hiện.

### 31.2. App ID, capabilities và provisioning

- [Apple — Register an App ID](https://developer.apple.com/help/account/identifiers/register-an-app-id/)
- [Apple — Enable app capabilities](https://developer.apple.com/help/account/identifiers/enable-app-capabilities)
- [Apple — Capabilities in Xcode](https://developer.apple.com/documentation/xcode/capabilities)
- [Apple — Capabilities overview](https://developer.apple.com/help/account/capabilities/capabilities-overview/)
- [Apple — Provisioning with managed capabilities](https://developer.apple.com/help/account/reference/provisioning-with-managed-capabilities/)
- [Apple — Provisioning profiles](https://developer.apple.com/help/account/provisioning-profiles/)
- [Apple — Add capabilities to your app](https://developer.apple.com/documentation/xcode/adding-capabilities-to-your-app)

**Điểm đã xác minh từ Apple:** App ID có explicit/wildcard types; nhiều capabilities cần explicit identity. App ID capability settings tạo allowlist và phải được cấu hình trong Xcode target. **Thay capabilities có thể làm provisioning profiles dùng App ID đó không còn hợp lệ**, cần regenerate/refresh.

### 31.3. Push Notifications và Associated Domains

- [Apple — APS Environment Entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/aps-environment)
- [Apple — Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns)
- [Apple — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Apple — Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [Apple — App Groups capability](https://developer.apple.com/documentation/xcode/configuring-app-groups)

Theo Apple, **aps-environment** nhận **development/production**, môi trường thực liên quan provisioning profile; TestFlight/production distribution dùng production khi áp dụng. Associated Domains đòi đúng signed entitlement **và** AASA trên website; một app ID hợp lệ không tự chứng minh deep link đã được backend cho quyền truy cập dữ liệu.

### 31.4. Xcode archive, signing, upload và TestFlight

- [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases)
- [Apple — Code signing support](https://developer.apple.com/support/code-signing/)
- [Apple — Xcode build settings](https://developer.apple.com/documentation/xcode/build-settings-reference)
- [Apple — App Store Connect Help](https://developer.apple.com/help/app-store-connect/)
- [Apple — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi)
- [Apple — TestFlight](https://developer.apple.com/testflight/)
- [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files)
- [Apple — XCTest](https://developer.apple.com/documentation/xctest)

**Điểm cần nhớ:** archive/export/IPA có thể khác signing context và packaging. CI nên inspect final exported IPA, lưu hash, certificate/profile identity và actual entitlements, đồng thời tra provider build records/processing status. Một TestFlight test không đồng nghĩa App Store production release.

### 31.5. Quy trình cập nhật bài sau mỗi thay đổi

1. Khi đổi **Xcode/SDK**, chạy lại resolved build settings, IPA plist/entitlements/profile checks.
2. Khi đổi **Bundle ID/App Store app record**, đối chiếu identity trước upload và đánh giá tác động data/keychain/APNs/Universal Links.
3. Khi đổi **marketing/build version scheme**, xác minh App Store provider uniqueness/history và CI counter concurrency.
4. Khi thêm **extension/widget/App Clip**, cập nhật target inventory, Bundle IDs và signed capability allowlist.
5. Khi bật/tắt **App ID capability**, regenerate/revalidate profiles và runtime service tests.
6. Khi đổi **APNs setup**, test production device tokens/topic và signed aps-environment.
7. Khi đổi **Associated Domains/AASA**, test website response, app ID mapping và actual device behavior.
8. Khi đổi **App Group/Keychain Sharing**, rà account switch/data isolation và least privilege.
9. Khi đổi **Background Modes, SDK privacy, usage descriptions**, test system lifecycle/privacy permissions và App Review requirements.
10. Khi đổi **CI signing/upload pipeline**, verify final IPA hash/signing and provider build selection/approval.
11. Khi Apple thay **App Store Connect API/processing/review rules**, cập nhật validator và lưu observed provider state.
12. Khi ship release, lưu **source SHA, IPA SHA, version/build, Team/cert/profile, approvals và store receipt**; nếu thiếu bằng chứng bắt buộc thì báo UNKNOWN/BLOCKED, không tự điền.

## 32. Kết luận: identity và capability phải đúng trong bản IPA cuối

Kiểm tra iOS release đúng nghĩa không phải nhìn Xcode General pane và thấy tên/version hợp lý. Phải xác nhận **Bundle ID của binary**, **marketing version**, **build string**, **signing identity** và **actual capabilities** trên **exported IPA được chuẩn bị upload** — sau đó đối chiếu Apple Developer account, App Store Connect và tests thực tế.

### 32.1. Năm nguyên tắc mang về

1. **Bundle ID là app identity:** main app, extensions và App Store Connect app record cần đúng các giá trị riêng theo policy.
2. **Version không phải build number:** CFBundleShortVersionString và CFBundleVersion khác vai trò; upload history cần kiểm để tránh collision.
3. **Capability checkbox không phải signed entitlement:** kiểm App ID allowlist/profile cùng actual signature; runtime service còn có APNs/AASA/backend/permission.
4. **Archive không đồng nhất exported IPA:** kiểm version/entitlements lần cuối sau export và hash đúng bytes uploaded.
5. **Preflight PASS không phải Published:** Apple processing/review/TestFlight/release và mandatory data/privacy/security gates vẫn có trạng thái độc lập.

### 32.2. Truy vấn tối thiểu cho một lỗi phát hành

~~~text
Given a failed iOS release candidate:
  -> Identify approved source commit and CI run/attempt.
  -> Read actual main and nested IPA Info.plist keys.
  -> Compare Bundle IDs, marketing version and build strings.
  -> Verify signed Team/certificate, profile and entitlements.
  -> Check Apple Developer App ID/capability allowlist.
  -> Query App Store Connect app/version/build records.
  -> Test runtime APNs/App Group/Associated Domains when needed.
  -> Check privacy, mandatory tests and data-isolation gates.
  -> Approve only exact IPA digest; upload it to correct app.
  -> Read processing/review/distribution status from provider.
If a required verification is missing, state UNKNOWN/BLOCKED.
~~~

### 32.3. Áp dụng cho FieldNotes

FieldNotes có thể archive thành công nhưng **Share Extension thiếu App Group**, **TestFlight sử dụng APNs development**, hoặc **App Store Connect đang chọn build 2407 thay 2408 đã được test**. Cả ba đều có thể gây sự cố dù bản build không crash khi launch. Một release đáng tin ghi lại exact app identity/version/build/capability và **bằng chứng từ IPA cuối**, đồng thời kiểm quyền backend không để USER-B đọc note USER-A.

**Mục tiêu của “Kiểm tra bundle ID, version, build number và capability” là phát hiện đúng những sai lệch có thể chặn upload, phá runtime behavior hoặc làm mất tính truy xuất bản phát hành**, trước khi App Store phân phối chúng. Báo cáo **GO** chỉ dành cho đúng artifact, đúng người phê duyệt và đầy đủ evidence; khi chưa upload/review/publish thì phải nói rõ **chưa có phân phối thực tế**, không lấy việc hoàn tất một tài liệu kiến thức làm bằng chứng đã phát hành ứng dụng.
