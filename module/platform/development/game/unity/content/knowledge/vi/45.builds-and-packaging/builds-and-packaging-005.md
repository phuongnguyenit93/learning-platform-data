# Thiết lập định danh ứng dụng, phiên bản và thông tin ký trong Unity

Một trò chơi Unity đã hoàn thành prototype và chuẩn bị đưa lên Google Play, TestFlight và một kênh phát hành PC. Trong Editor, nút **Build** hoạt động bình thường, nhưng khi tải bản mới lên cửa hàng, đội gặp ba lỗi: ứng dụng bị xem là **sản phẩm khác** vì package name đã đổi, **bản cập nhật bị từ chối** do build number không hợp lệ, và bản Android dùng **khóa debug** thay vì thông tin ký phát hành. Những lỗi này không đến từ scene hay C# gameplay; chúng xuất phát từ cấu hình nhận diện và chuỗi phát hành.

Bài thuộc chương **Build và đóng gói** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp physics, đồ họa, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là xây một **hợp đồng release metadata** gồm tên sản phẩm, **application identifier**, phiên bản, **số build**, tài khoản/khóa ký và bằng chứng kiểm tra để mỗi bản phát hành có thể được nhận diện, cài đặt và cập nhật đúng.

> **Cần đối chiếu phiên bản:** giao diện **Build Settings/Build Profiles**, Player Settings, yêu cầu Google Play, Apple Developer/Xcode, SDK và quy trình ký có thể thay đổi. Ví dụ dùng các khái niệm Unity phổ biến và API Editor dạng `NamedBuildTarget`; khi triển khai, kiểm tra Unity Editor, package/toolchain, store policy và giấy phép tại thời điểm phát hành. Bài không tạo khóa thật hay ghi credential vào project.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Company Name**, **Product Name**, **Application Identifier/Bundle Identifier** và tên hiển thị ngoài cửa hàng.
2. Giải thích vì sao **application ID phải được quản lý như một định danh dài hạn** của ứng dụng, không phải nhãn có thể sửa tùy ý.
3. Thiết lập quy ước **phiên bản người dùng thấy** và **mã build tăng dần** cho Android/iOS.
4. Phân biệt **Android keystore, key alias, upload key, app-signing key** và chữ ký debug.
5. Phân biệt **Apple Team ID, signing certificate, App ID, provisioning profile, entitlement** và file xuất từ Xcode.
6. Tách cấu hình **development, staging, production** để không ghi nhầm dữ liệu dịch vụ.
7. Tạo bước kiểm tra metadata bằng **Unity Editor C#** trước khi xuất bản.
8. Thiết kế pipeline CI với **quản trị secrets và quyền ký**, không lưu mật khẩu/khóa trong Git.
9. Kiểm tra artifact sau build, thử **cài mới và cập nhật trên cùng thiết bị**.
10. Lập bảng phát hành có thể truy vết từ commit → version → artifact → chữ ký → store track.

## 2. Bốn danh tính dễ bị nhầm

| Thuộc tính | Trả lời câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| **Company Name** | Nhà phát triển được ghi trong Unity project | `Orbit Sample Studio` |
| **Product Name** | Tên sản phẩm được cấu hình trong Player Settings | `Lantern Harbor` |
| **Application Identifier** | Hệ điều hành/store nhận diện app nào? | `com.orbitsample.lanternharbor` |
| **Store Listing Name** | Người dùng thấy tên nào trên cửa hàng? | `Lantern Harbor: Adventure` |

**Company Name và Product Name không phải bằng chứng nhận diện ứng dụng duy nhất.** Đổi tên hiển thị có thể là quyết định thương hiệu, nhưng đổi package/bundle identifier thường khiến hệ điều hành hoặc store xem là **ứng dụng khác**, ảnh hưởng đường cập nhật, dữ liệu lưu cục bộ, deep links và tích hợp dịch vụ.

### Luồng từ Unity tới artifact

~~~mermaid
flowchart TD
    A[Project Settings / Player Settings] --> B[Build profile + build target]
    B --> C[Unity build output]
    C --> D{Nền tảng}
    D -- Android --> E[AndroidManifest/applicationId + versionName/versionCode]
    D -- iOS --> F[Xcode project + Info.plist + signing settings]
    D -- Desktop --> G[Executable / app bundle + platform metadata]
    E --> H[Signing / store upload]
    F --> H
    G --> H
    H --> I[Installed update: ID + version + signature/policy]
~~~

**Không mặc định Unity Product Name = tên trong store listing.** Tên listing thường được thiết lập trong portal phát hành riêng; một số nền tảng còn cho bản địa hóa tên hiển thị và mô tả ngoài store.

## 3. Application Identifier: khóa lâu dài, không chỉ là chuỗi

Với Android và hệ sinh thái Apple, ID thường có dạng **reverse-domain**, ví dụ:

~~~text
com.orbitsample.lanternharbor
com.orbitsample.lanternharbor.staging
com.orbitsample.lanternharbor.dev
~~~

Các tên là **dữ liệu giả định**. Khi làm sản phẩm thật, chọn namespace thuộc quyền quản lý của tổ chức và kiểm tra quy tắc đặt tên của từng nền tảng.

### Nguyên tắc

1. Chọn ID production trước khi tạo app record trên store hoặc triển khai deep link/push authentication.
2. Giữ ID **ổn định qua những bản update** của cùng sản phẩm.
3. Không dùng dấu cách, ký tự Unicode hoặc tên hiển thị làm ID; áp quy tắc cú pháp của từng platform.
4. **Development và staging nên có ID riêng** nếu cần cài song song với production trên cùng máy.
5. Không chia sẻ ID của sản phẩm khác, ngay cả khi dùng cùng Unity project/template.
6. Plugin authentication, push notifications, URL schemes, app groups và store services có thể bị ràng buộc với ID; đổi ID đòi cập nhật đồng bộ.
7. Ghi ID trong release manifest; khi chốt production, giới hạn quyền thay đổi.
8. Không xác minh ID chỉ bằng một dòng Inspector — phải đọc **artifact đã build** và cài thử.

### Ranh giới Android và iOS

- **Android:** application ID (thường gọi package name trong UI của Unity) là định danh ứng dụng theo Android/store. Cập nhật phải thỏa điều kiện version và signing identity của kênh phân phối.
- **iOS:** Bundle Identifier được dùng trong `CFBundleIdentifier`, liên kết với App ID, entitlement, provisioning và ứng dụng trên App Store Connect.
- **macOS:** bundle ID của `.app` cũng có ý nghĩa với nhận diện và ký; không mặc định giống hệt quy tắc update trên Android.
- **Windows standalone/WebGL:** vẫn cần định danh build, nhưng cơ chế hệ điều hành và cửa hàng có thể khác; không suy rằng Windows/WebGL đều sử dụng Android package ID.

**Đừng sửa application ID chỉ để thử một bản vá.** Nếu mục tiêu là cùng app được cập nhật, phải **giữ đúng định danh production**.

## 4. Tách dev, staging và production

Nhiều lỗi không phải “build thất bại”, mà là **build thành công nhưng trỏ nhầm môi trường**.

| Thuộc tính | Development | Staging/Internal QA | Production |
| --- | --- | --- | --- |
| Product name | `Lantern Harbor Dev` | `Lantern Harbor QA` | `Lantern Harbor` |
| Android ID | `com.orbitsample.lanternharbor.dev` | `com.orbitsample.lanternharbor.staging` | `com.orbitsample.lanternharbor` |
| iOS Bundle ID | ID dev riêng | ID staging riêng | ID production |
| Backend/UGS | Development project/environment | Staging | Production |
| Analytics | Test data hoặc disabled | Internal QA | Theo privacy policy |
| Signer | Debug/test signing | Testing/distribution theo kênh | Release signing được phê duyệt |
| Store track | Chưa upload hoặc internal | TestFlight/internal testing | Live/production |
| Save namespace | Cách ly | Cách ly | Trạng thái người dùng thật |

**Ký production không đồng nghĩa trỏ backend production.** Signing identity, app ID, service environment và distribution track là các trục khác nhau, phải được kiểm tra riêng.

### Chính sách thay ID theo môi trường

- Khi muốn cài dev và prod **cùng một điện thoại**, dùng ID riêng.
- Khi muốn kiểm tra **upgrade production** từ bản N sang N+1, phải dùng **cùng production ID** và đúng đường ký/update; bản staging ID khác không kiểm tra được đường cập nhật đó.
- Với TestFlight hoặc internal testing của chính production app, có thể cần **ID production** theo cơ chế phân phối của store; không áp một quy tắc ID riêng cứng nhắc cho mọi track.
- Environment marker cần hiển thị rõ trong internal build để tester không nhập dữ liệu thật nhầm.
- Không biến một flag client thành “production secret”; secrets đặc quyền vẫn ở server/secret manager.

## 5. Phiên bản hiển thị khác mã build

Một nhóm nên phân biệt ba giá trị:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Version (marketing/release)** | Phiên bản mà người chơi/QA thấy | `1.4.2` |
| **Build number/code** | Phân biệt các artifact hoặc bản upload | Android `14201`, iOS `142.1` |
| **Build ID/commit** | Truy vết chính xác mã nguồn và cấu hình | `rc-2026-12-15.1 / git SHA` |

**Phiên bản `1.4.2` không đủ để truy vết bug** nếu QA đã có ba artifact khác nhau đều mang nhãn `1.4.2`. Cần mã build và commit ở log/support report.

### Quy ước phiên bản

Có thể áp dụng kiểu **MAJOR.MINOR.PATCH**:

- **MAJOR:** thay đổi lớn, migration hoặc tương thích mà dự án muốn thông báo rõ.
- **MINOR:** bổ sung chức năng đáng kể, tương thích theo chính sách.
- **PATCH:** sửa lỗi/điều chỉnh nhỏ.

Đây là **quy ước sản phẩm**, không phải toàn bộ spec SemVer bắt buộc. Chẳng hạn Apple yêu cầu `CFBundleShortVersionString` gồm ba phần số nguyên, nên không đưa thẳng suffix `-rc.1` hoặc `+sha` vào trường hiển thị iOS khi chưa có định dạng được nền tảng cho phép. Prerelease/build metadata có thể được giữ trong **build manifest nội bộ**.

### Lỗi thường gặp

~~~text
Build đã phát hành:
Version = 1.4.2
Android versionCode = 14201

Build mới:
Version = 1.4.3
Android versionCode = 14200  ← SAI: số code giảm.
~~~

**Tăng version hiển thị không tự làm tăng Android versionCode.** Pipeline phải kiểm tra cả hai.

## 6. Mapping version của Unity sang Android và iOS

Trong Unity, các trường quen thuộc gồm `PlayerSettings.bundleVersion`, `PlayerSettings.Android.bundleVersionCode` và `PlayerSettings.iOS.buildNumber`. Cần đối chiếu API trên Unity version đang dùng.

| Unity field / nhóm cài đặt | Android artifact | Apple artifact | Luật đáng lưu ý |
| --- | --- | --- | --- |
| `PlayerSettings.bundleVersion` | `versionName` | `CFBundleShortVersionString` | Chuỗi phiên bản hiển thị, format theo platform |
| `PlayerSettings.Android.bundleVersionCode` | `versionCode` | Không áp dụng | Số nguyên phiên bản Android; bản update trên cùng app cần code mới lớn hơn |
| `PlayerSettings.iOS.buildNumber` | Không áp dụng | `CFBundleVersion` | Build string, thường 1–3 phần số; phải đáp ứng quy tắc Apple/App Store |
| Game build/commit ID | Metadata nội bộ tùy pipeline | Metadata nội bộ tùy pipeline | Ghi để truy vết, không thay version store |

### Ví dụ một chuỗi build

| Mục đích | Version | Android versionCode | iOS build number | Ghi chú |
| --- | --- | ---: | --- | --- |
| Release candidate A | `1.4.2` | 14201 | `142.1` | Chưa phát hành |
| Release candidate B | `1.4.2` | 14202 | `142.2` | Sửa lỗi, cùng version hiển thị |
| Hotfix tiếp theo | `1.4.3` | 14301 | `143.1` | Version hiển thị mới |

**Số liệu ví dụ chỉ minh họa.** Chúng không phải công thức đóng gói bắt buộc, và một số cách chia APK theo CPU architecture có yêu cầu riêng với dải versionCode. Cần đọc store/Unity hiện hành trước khi chọn phép mã hóa versionCode.

### Điều kiện tối thiểu khi upload update

1. **Android:** kiểm tra application ID trùng app cần update, versionCode hợp lệ và lớn hơn code đã dùng theo chính sách phân phối, chữ ký/upload key đúng; xem giới hạn số code của đường build hiện tại.
2. **iOS:** kiểm tra Bundle ID thuộc đúng App ID, version hiển thị đúng định dạng, build number hợp lệ/không trùng trong phạm vi bản phát hành, chứng chỉ/provisioning/export hợp lệ.
3. **PC/macOS:** ghi version và build ID; với store installer/updater, áp chính sách riêng về package identity, installer channel và chữ ký.
4. Khi xuất bản nội dung Addressables/DLC/patch, xem thêm **content compatibility**; chỉ đổi app version không tự chứng minh dữ liệu content cũ đọc được.

**Không coi “đổi 1.4.2 thành 1.4.3” là đủ cho mọi cửa hàng.**

## 7. Android signing: keystore, key alias và mật khẩu

Android có cơ chế **ký artifact**. Trong Unity, phần **Publishing Settings** cho phép chọn keystore và key alias khi tạo bản release Android.

### Các khái niệm

| Thuật ngữ | Chức năng |
| --- | --- |
| **Keystore** (`.keystore`/`.jks`) | Kho chứa một hoặc nhiều private keys/certificates |
| **Key alias** | Tên một key nằm trong keystore |
| **Keystore password** | Bảo vệ keystore |
| **Key password** | Bảo vệ private key được chọn |
| **Debug signing** | Dùng cho phát triển; không phải identity phát hành cần duy trì |
| **Release signing** | Ký artifact theo chính sách phân phối |
| **Certificate fingerprint** | Hash của certificate công khai để đối chiếu bên thứ ba; không phải private key |

### Quy trình thiết lập trong Unity

1. Chọn **Android build target** trong Build Profiles/Build Settings tùy Unity version.
2. Mở **Player Settings → Publishing Settings** của Android.
3. Chuẩn bị keystore/key alias theo quy trình cấp phát được team phê duyệt; **không tạo khóa tùy tiện trên laptop cá nhân làm khóa duy nhất**.
4. Chọn **Use Custom Keystore** hoặc tùy chọn tương đương trong phiên bản đang dùng.
5. Cấu hình keystore path, alias và secrets **qua kênh được phép**, không commit password vào source.
6. Cấu hình application ID, versionName, versionCode, Target/Minimum API Level và architecture theo product requirements.
7. Tạo artifact release tương ứng, thường **AAB** cho đường Google Play; APK có thể dùng để kiểm tra cài đặt/sideload theo nhu cầu.
8. Xác minh artifact, certificate fingerprint và khả năng update **trên thiết bị thật**.
9. Ghi lại SHA-256 của artifact, build ID, versionCode và certificate identity trong release record.

**Unity không tự lưu bền vững tất cả mật khẩu keystore trong project vì lý do bảo mật.** Pipeline phải có cơ chế cấp secrets ở thời điểm ký, không dựa vào việc một tester từng nhập mật khẩu trong Editor.

### Những lỗi thường gặp

- Build dùng **debug keystore** rồi kỳ vọng upload như bản production.
- Key alias nằm trong keystore khác với khóa đã đăng ký trên store.
- Store yêu cầu upload signing identity nhưng artifact được ký bằng khóa khác.
- Keystore bị mất hoặc bị commit public; cần quy trình backup/rotation theo store.
- Mật khẩu xuất hiện trong console log, biến lệnh hiển thị hoặc CI artifact.
- Cùng application ID nhưng ký bằng chứng chỉ không được hệ phân phối chấp nhận, dẫn tới update lỗi.

## 8. Google Play App Signing: upload key khác app-signing key

Khi dùng **Google Play App Signing**, cần phân biệt hai khóa quan trọng:

~~~mermaid
flowchart LR
    A[Unity/CI build AAB] --> B[Upload key ký AAB]
    B --> C[Google Play nhận và xác minh upload]
    C --> D[Google Play App Signing]
    D --> E[APK được ký bằng app-signing key]
    E --> F[Thiết bị người chơi cập nhật app]
~~~

| Khóa | Đơn vị sở hữu/quản lý trong mô hình thông thường | Mục đích |
| --- | --- | --- |
| **Upload key** | Nhóm phát triển/CI | Chứng minh artifact upload từ người phát hành hợp lệ |
| **App-signing key** | Google Play quản lý trong Play App Signing, hoặc được cung cấp theo quy trình tương ứng | Ký APK được phân phối cho thiết bị |
| **Debug key** | SDK/debug environment | Cài bản phát triển, không đại diện release |

**Hai khóa có thể khác nhau.** Với app mới sử dụng Play App Signing, hãy làm rõ Google Play tạo app-signing key hay nhóm cung cấp key, và upload key nào được đăng ký. Nếu mất upload key, có quy trình **yêu cầu reset upload key**; việc đó không đồng nghĩa tùy ý thay app-signing key trên mọi thiết bị.

### Tại sao certificate fingerprint quan trọng?

Những dịch vụ như **Google Play Games, OAuth, Firebase hoặc các nhà cung cấp xác thực Android** có thể ràng buộc package name với SHA fingerprint của signing certificate. Khi chạy APK sideload ký bằng upload key hoặc debug key, fingerprint **có thể khác** APK phân phối bởi Google Play. Cần đăng ký/kiểm tra **đúng certificate cho mỗi đường phân phối** theo hướng dẫn dịch vụ, nếu không đăng nhập có thể hoạt động trên máy phát triển nhưng hỏng sau phát hành.

### Lưu ý phát hành ngoài Google Play

Nếu đưa cùng app lên nhiều store, chiến lược signing key và update phải được thiết kế riêng: store khác có thể yêu cầu artifact được ký bằng một key mà team quản lý. **Không mặc định certificate do Google Play giữ sẽ sẵn dùng để ký bản phân phối ở store khác**.

## 9. iOS/iPadOS: Bundle ID, team, certificate và provisioning

Unity thường xuất **Xcode project** cho iOS; việc ký và tạo artifact phân phối được thực hiện theo **Apple toolchain và profile**.

| Thành phần | Vai trò | Sai cấu hình sẽ ra sao? |
| --- | --- | --- |
| **Apple Developer Team ID** | Tổ chức/tài khoản sở hữu quyền ký | App không khớp team hoặc capability |
| **Bundle Identifier** | Danh tính app, viết vào `CFBundleIdentifier` | App record/entitlement không khớp |
| **App ID** | Đăng ký danh tính/capabilities trên hệ Apple Developer | Provisioning không bao gồm quyền cần thiết |
| **Signing Certificate** | Xác nhận identity ký theo loại phân phối | Xcode không thể ký hoặc không hợp lệ khi upload |
| **Private key** | Bí mật đi cùng certificate của identity ký | Không ký được nếu thiếu; không được commit |
| **Provisioning Profile** | Ràng buộc App ID/team/cert/capabilities/devices theo loại profile | App không cài được hoặc không đáp ứng phân phối |
| **Entitlements** | Quyền như Game Center, push hoặc iCloud khi cần | Service hỏng dù app mở được |
| **Xcode export/archive** | Đường tạo `.ipa` hoặc artifact phù hợp | Không thể gửi TestFlight/App Store |

### Quy trình khái quát

1. Chọn **iOS target** của Unity và xác định Bundle Identifier production hay internal test.
2. Đặt `PlayerSettings.bundleVersion` theo chuẩn ba phần số, ví dụ `1.4.2`, và `PlayerSettings.iOS.buildNumber` như `142.2` theo policy.
3. Cấu hình minimum iOS, architecture, scripting backend, capability yêu cầu và plugin native.
4. Build ra Xcode project; kiểm tra **target, bundle ID, signing team và capabilities** trong Xcode.
5. Chọn **Automatic Signing** nếu phù hợp team/pipeline hoặc **Manual Signing** với certificate/profile được quản lý chặt.
6. Tạo archive/export theo phương thức phân phối: Development/Ad Hoc/TestFlight/App Store tùy yêu cầu và quyền truy cập.
7. Kiểm tra app được cài và chạy trên thiết bị, sau đó kiểm tra TestFlight/upload bằng tài khoản thử nghiệm khi cần.
8. Ghi kết quả: bundle ID, version/build, signing team/cert identity, archive ID, commit và track phân phối.

**Unity project xuất Xcode thành công chưa nghĩa là iOS app đã được ký và upload thành công.** Stage ký có toolchain và policy riêng, phải đo/kiểm tra sau Unity build.

### Khi thay certificate hoặc provisioning

Certificate có thể gia hạn/đổi theo quy trình Apple; **Bundle ID production vẫn phải được giữ** nếu muốn cập nhật cùng ứng dụng. Đừng đồng nhất thay certificate với việc tạo app mới, cũng đừng giả định mọi profile đều dùng được cho TestFlight/App Store hoặc cho app đã bật capability khác nhau.

## 10. Các nền tảng khác: điều gì dùng chung, điều gì khác?

| Nền tảng | Nhận diện/phân phối | Signing/release chú ý |
| --- | --- | --- |
| **Windows Standalone** | Product version, executable, app/installer identity tùy kênh | Authenticode/code signing nếu chính sách phân phối yêu cầu; installer/update flow |
| **macOS** | `.app` bundle ID, Info.plist, version/build | Developer ID hoặc phương thức ký phù hợp, Hardened Runtime/notarization khi kênh phát hành yêu cầu |
| **Linux Standalone** | Executable/package identity theo hệ phân phối | Package repository/signing tùy distro/store; permissions và dependencies |
| **WebGL** | URL, hosting/deployment path, build manifest nội bộ | Không dùng native app keystore; HTTPS/TLS/CDN, caching/versioned assets |
| **Console** | Package/product identity theo SDK của platform holder | Devkit, chứng chỉ, entitlement, certification và quyền SDK chuyên biệt |

### macOS: ký không đồng nghĩa notarization

Một `.app` đã code-signed có thể vẫn cần **notarization** theo cách phát hành mong muốn. Cần xác nhận Developer ID, entitlements, Hardened Runtime, archive, notarization và stapling theo hướng dẫn Apple. Không lấy quy trình iOS provisioning rồi áp nguyên cho macOS ngoài App Store.

### WebGL: không có “Unity keystore” giống Android

WebGL xuất web assets, yêu cầu build ID, upload atomically, cache busting, hosting HTTPS và chính sách CDN. Nếu WebGL có login, API keys công khai và private tokens phải được phân biệt: **mọi secret đóng trong client build đều có thể bị trích xuất**.

### Console và phần cứng hạn chế

Không tự suy rằng cấu hình Android/iOS/PC áp dụng được trên console. Chỉ kiểm tra qua **SDK/devkit được cấp phép** và tuân theo quy trình certification của platform holder.

## 11. Build Profiles/Player Settings và nguồn cấu hình chuẩn

Unity hỗ trợ cấu hình theo nền tảng và trong các phiên bản mới có **Build Profiles**. Tuy nhiên, không phải trường nào cũng được tách độc lập theo profile: một số `PlayerSettings` là project-level/shared, còn các trường khác gắn với **NamedBuildTarget**.

### Mô hình nên dùng

~~~text
Release Manifest (được review)
  |
  +-- Project metadata: company, product, release version
  +-- Platform identity: Android app ID, iOS bundle ID
  +-- Platform build number: Android code, iOS build string
  +-- Build target/profile: Android, iOS, Windows, ...
  +-- SDK, backend, architecture, min target OS
  +-- Signing profile reference (không chứa bí mật)
  +-- Store track/environment
  +-- Git commit + build pipeline ID
  ↓
Editor preflight validation
  ↓
Build/export
  ↓
Sign/package
  ↓
Artifact verification + install/update smoke
  ↓
Approved upload
~~~

### Tránh cấu hình ẩn trong máy người build

- Người A build ở Editor sau khi đã nhập bundle ID dev; người B build production nhưng quên đổi.
- Android buildCode từ lần trước bị giữ lại vì Git branch không cập nhật PlayerSettings.
- Build iOS xuất Xcode có Team ID của tester khác, nhưng release pipeline tưởng đúng.
- Một keystore path local chỉ tồn tại trên laptop A; CI không thể ký.
- Cùng một tên file `game-release.aab` được ghi đè nhưng không lưu hash, khiến QA không biết artifact nào đã test.

**Nguồn cấu hình chuẩn** nên là bản release manifest được review, với pipeline kiểm tra và áp dụng nhất quán. Không cần nhất thiết là một tệp mới trong mỗi bài học; đây là **thiết kế quy trình**, không phải yêu cầu thay đổi tệp trong module đang được giao.

## 12. Unity Editor C#: kiểm tra trước build mà không đụng tới mật khẩu

Ví dụ dưới đây là **Editor-only validator**, không tự sửa cấu hình, không đọc keystore passwords, và không upload sản phẩm. Giả định Unity phiên bản hỗ trợ `UnityEditor.Build.NamedBuildTarget`.

### ReleaseMetadataPreflight.cs

~~~csharp
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;

public static class ReleaseMetadataPreflight
{
    // Thay bằng IDs đã phê duyệt của sản phẩm thực.
    private const string ExpectedAndroidId =
        "com.orbitsample.lanternharbor";
    private const string ExpectedIosId =
        "com.orbitsample.lanternharbor";

    private static readonly Regex VersionPattern =
        new Regex(@"^[0-9]+\.[0-9]+\.[0-9]+$");

    private static readonly Regex IosBuildPattern =
        new Regex(@"^[0-9]+(\.[0-9]+){0,2}$");

    [MenuItem("Tools/Release/Validate Metadata")]
    public static void Validate()
    {
        List<string> errors = CollectErrors();

        if (errors.Count > 0)
        {
            foreach (string error in errors)
                Debug.LogError("[ReleasePreflight] " + error);

            throw new InvalidOperationException(
                "Release metadata invalid: " +
                string.Join("; ", errors));
        }

        Debug.Log(
            "[ReleasePreflight] Metadata PASS " +
            "version=" + PlayerSettings.bundleVersion +
            " androidCode=" +
            PlayerSettings.Android.bundleVersionCode +
            " iosBuild=" + PlayerSettings.iOS.buildNumber);

        // Không log passwords, private key hay tokens.
    }

    public static List<string> CollectErrors()
    {
        var errors = new List<string>();

        if (string.IsNullOrWhiteSpace(PlayerSettings.companyName))
            errors.Add("Company Name rỗng.");

        if (string.IsNullOrWhiteSpace(PlayerSettings.productName))
            errors.Add("Product Name rỗng.");

        string version = PlayerSettings.bundleVersion ?? "";

        if (!VersionPattern.IsMatch(version))
            errors.Add(
                "Version cần 3 phần số như 1.4.2.");

        string androidId = PlayerSettings
            .GetApplicationIdentifier(NamedBuildTarget.Android);

        string iosId = PlayerSettings
            .GetApplicationIdentifier(NamedBuildTarget.iOS);

        if (!string.Equals(
            androidId, ExpectedAndroidId,
            StringComparison.Ordinal))
            errors.Add("Android application ID không khớp.");

        if (!string.Equals(
            iosId, ExpectedIosId,
            StringComparison.Ordinal))
            errors.Add("iOS Bundle ID không khớp.");

        int androidCode =
            PlayerSettings.Android.bundleVersionCode;

        if (androidCode <= 0)
            errors.Add("Android versionCode phải dương.");

        string iosBuild =
            PlayerSettings.iOS.buildNumber ?? "";

        if (!IosBuildPattern.IsMatch(iosBuild))
            errors.Add(
                "iOS buildNumber phải gồm 1-3 phần số.");

        return errors;
    }
}
#endif
~~~

### Giới hạn và cách chạy

1. Đặt code trong **Editor assembly** hoặc thư mục `Editor` của Unity project; không đưa UnityEditor API vào runtime build.
2. Tại menu **Tools → Release → Validate Metadata**, chạy trên configuration production trước khi build.
3. Nếu chạy CI, có thể gọi bằng Unity batchmode với `-executeMethod ReleaseMetadataPreflight.Validate` và giám sát **exit code/log** của Unity version đang dùng.
4. Vì mẫu dùng **ID production hard-coded**, nó sẽ chủ ý FAIL cho bản dev/staging. Trong dự án thật, đọc expected IDs từ **release profile/manifest được kiểm soát**, truyền profile mà pipeline phê duyệt và từ chối build sai môi trường.
5. `Android versionCode > 0` chỉ kiểm tra giá trị hiện tại; **không chứng minh số mới lớn hơn bản đã upload**. CI phải so với release registry/store history.
6. Format ba phần của version là **quy ước mẫu** tương thích thông dụng; nếu sản phẩm cần quy ước khác, sửa policy và test.
7. Code **không kiểm tra certificate/private key/provisioning profile** vì thông tin ký cần hệ ký và artifact verification riêng, không nên khẳng định metadata preflight bằng chứng đã ký đúng.

### Không tự ý tăng build number mỗi khi mở Editor

Một nút “Increment versionCode” chạy khi import assets hoặc domain reload rất dễ tạo thay đổi cấu hình không kiểm soát. Tốt hơn:

- Chọn **build number một lần** theo release manifest.
- Preflight kiểm tra số code chưa dùng.
- Chỉ sau khi build/upload thành công mới cập nhật registry theo chính sách pipeline.
- Nếu build thất bại, định nghĩa có tái sử dụng số code chưa upload không; phải tránh đụng số đã phát hành hoặc đã có trên store.

## 13. C# kiểm tra quy tắc version độc lập Unity

NUnit EditMode tests có thể kiểm tra những luật đơn giản mà không cần build Android/iOS. Ví dụ **policy nội bộ** sau chỉ xét Android code và version dạng ba phần số, không suy ra versionCode từ chuỗi bằng phép nhân tùy tiện.

### ReleaseVersionPolicy.cs

~~~csharp
using System;
using System.Text.RegularExpressions;

public static class ReleaseVersionPolicy
{
    private static readonly Regex VersionPattern =
        new Regex(@"^[0-9]+\.[0-9]+\.[0-9]+$");

    public static bool HasThreeNumericParts(
        string version)
    {
        return !string.IsNullOrWhiteSpace(version) &&
            VersionPattern.IsMatch(version);
    }

    public static bool IsValidAndroidUpdate(
        int lastUploadedCode,
        int candidateCode)
    {
        // Phép thử minh họa cho một app/track được quản lý.
        return candidateCode > 0 &&
            candidateCode > lastUploadedCode;
    }

    public static bool IsSameAppIdentity(
        string installedId,
        string candidateId)
    {
        return !string.IsNullOrWhiteSpace(installedId) &&
            string.Equals(installedId, candidateId,
                StringComparison.Ordinal);
    }
}
~~~

### ReleaseVersionPolicyTests.cs

~~~csharp
using NUnit.Framework;

public sealed class ReleaseVersionPolicyTests
{
    [Test]
    public void VersionWithThreeNumbers_IsValid()
    {
        Assert.IsTrue(
            ReleaseVersionPolicy.HasThreeNumericParts("1.4.2"));

        Assert.IsFalse(
            ReleaseVersionPolicy.HasThreeNumericParts("1.4.2-rc1"));
    }

    [Test]
    public void SameOrLowerAndroidCode_IsRejected()
    {
        Assert.IsFalse(
            ReleaseVersionPolicy.IsValidAndroidUpdate(
                14201, 14201));

        Assert.IsFalse(
            ReleaseVersionPolicy.IsValidAndroidUpdate(
                14201, 14200));

        Assert.IsTrue(
            ReleaseVersionPolicy.IsValidAndroidUpdate(
                14201, 14202));
    }

    [Test]
    public void DifferentApplicationIdentifier_IsNewIdentity()
    {
        Assert.IsFalse(
            ReleaseVersionPolicy.IsSameAppIdentity(
                "com.orbitsample.lanternharbor",
                "com.orbitsample.lanternharbor.staging"));
    }
}
~~~

**Cẩn thận với test này:** Android code phải so với **lịch sử đã dùng của ứng dụng/đường phân phối thực**, không phải một con số trong Unit Test. Bài thực hành phải có registry/portal evidence. Tương tự, iOS build numbering có quy định theo App Store version và toolchain; không ép cùng hàm `IsValidAndroidUpdate` áp cho iOS.

## 14. CI/CD và ký: quản lý secrets như tài sản phát hành

Signing key và certificates quyết định ai có thể phát hành bản cập nhật. Đây là tài sản bảo mật, không phải file cấu hình thông thường.

### Pipeline khuyến nghị

~~~mermaid
flowchart TD
    A[Release tag / commit đã phê duyệt] --> B[Metadata & dependency preflight]
    B --> C[Unity build theo target/profile]
    C --> D[Secret manager cấp quyền ký theo job]
    D --> E[Android signing hoặc Xcode signing/export]
    E --> F[Kiểm tra artifact ID, version và certificate]
    F --> G[QA cài mới + upgrade smoke]
    G --> H{Release gates PASS?}
    H -- Không --> I[Block + issue/rebuild]
    H -- Có --> J[Upload internal track / TestFlight]
    J --> K[Release approval / staged rollout]
~~~

### Bảo mật CI tối thiểu

1. Private keys, keystore passwords, signing identities, store API credentials phải ở **secret manager/certificate store được phân quyền**.
2. Không commit `.jks` chứa private key, `.p12`/private key hoặc provisioning secrets vào Git công khai; nếu tổ chức có kho bí mật mã hóa, phải theo quy trình riêng.
3. Hạn chế người và job có quyền **release signing**; development build không được dùng signing credentials production nếu không cần.
4. Không in secrets ra CI log, build manifest, crash log hoặc artifact metadata.
5. Không nhét passwords vào command-line arguments được log; dùng **cơ chế secret injection an toàn của runner/toolchain** và scrub logs theo policy.
6. Artifact đã ký cần hash, provenance, build ID, signer identity và quyền truy cập được kiểm soát.
7. Có kế hoạch **backup, rotation, expiry, revocation và incident recovery** cho keys/certificates.
8. Store service account/API credentials chỉ có quyền tối thiểu, tách internal testing với production rollout.
9. Không cho một pull request từ nguồn chưa tin cậy tự chạy job có quyền production signing.
10. Với mobile, kiểm tra **signing certificate fingerprints dùng cho authentication providers** theo đúng distribution path.

### Một ví dụ thao tác batchmode có chú giải

~~~text
Unity -batchmode -quit -projectPath "<PROJECT_PATH>" \
  -executeMethod ReleaseMetadataPreflight.Validate \
  -logFile "<PRECHECK_LOG_PATH>"
~~~

Lệnh trên là **mẫu minh họa** (dấu gạch nối dòng tùy shell). Nó **chỉ gọi validator** ở mục 12 nếu mã đã nằm trong project, **không build, không ký và không upload**. Với dự án thật, script build riêng phải chọn target/profile, set output và kiểm tra `BuildReport`, sau đó chuyển artifact qua ký và validation. Đừng coi exit code thành công của validator là release đã an toàn.

## 15. Kiểm tra artifact sau build, không chỉ Player Settings

Một Unity project cấu hình đúng có thể tạo artifact sai nếu post-process scripts, Xcode changes, manifest merging hoặc pipeline dùng profile khác dự định.

| Nền tảng | Cần xác minh từ artifact/kênh phân phối |
| --- | --- |
| **Android APK/AAB** | Application ID, versionName, versionCode, signature/upload certificate và target architecture |
| **iOS/Xcode archive/IPA** | `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion`, Team ID, entitlements và signing/export result |
| **Windows** | Executable/package identity, product version, digital signature nếu áp dụng, installer/update metadata |
| **macOS** | Bundle ID, version/build, code signature, entitlements, notarization nếu kênh yêu cầu |
| **WebGL** | Build version/commit, CDN paths, cache policy, TLS/hosting và content deployment |
| **Console** | Identifiers/signature/entitlements theo official SDK/certification |

### Android: phân biệt tệp upload và tệp cài

Với **AAB**, Google Play có thể tạo các APK phù hợp thiết bị và ký để phân phối. Kiểm tra AAB upload không thay thế thử **bản thực được nhận từ internal testing track**. Khi cần xác minh APK cục bộ, có thể sử dụng công cụ Android như `apksigner` để xem certificate và `aapt`/`apkanalyzer` để xem manifest theo phiên bản Android SDK; với AAB dùng công cụ tương thích App Bundle thay vì giả định APK tools đọc trực tiếp AAB.

### iOS: kiểm tra file sau Xcode export

Với iOS, dữ liệu Unity xuất sang Xcode chưa phải artifact cuối. Kiểm tra version/bundle identifier, signing team, entitlements **trên archive/export thực** và TestFlight. Nên test sign-in hoặc push/Game Center nếu game dùng, bởi app có thể cài thành công nhưng capability bị cấu hình sai.

### Runtime cũng có thể báo metadata không nhạy cảm

~~~csharp
using UnityEngine;

public sealed class BuildIdentityLabel : MonoBehaviour
{
    private void Start()
    {
        Debug.Log(
            "Build identity: " +
            "appId=" + Application.identifier +
            " version=" + Application.version +
            " platform=" + Application.platform);
    }
}
~~~

`Application.identifier` và `Application.version` giúp đối chiếu một phần cấu hình runtime. Chúng **không chứng minh APK được ký bằng certificate nào** hoặc provisioning profile có hợp lệ không. Không log signing secrets/tokens vào Player.

## 16. Kiểm thử cập nhật: cài mới khác nâng cấp

Một artifact “cài được” chưa chứng minh nó cập nhật được app đã phát hành.

### Hai đường test bắt buộc

| Đường | Quy trình | Điều kiện PASS |
| --- | --- | --- |
| **Fresh install** | Gỡ app cũ/thiết bị sạch → cài release candidate → mở game | Cài/chạy được, identity/version đúng, không crash |
| **Upgrade** | Cài build đã phát hành N → tạo save/settings → cài build N+1 **không gỡ app** | Update thành công, dữ liệu hợp lệ, service login và permissions đúng |

### Các trường hợp dễ làm test sai

- Cài staging ID lên production ID cũ là **hai app khác nhau**, không phải update.
- Uninstall trước khi cài version mới có thể **xóa dữ liệu local**, làm test mất khả năng chứng minh save migration.
- Cùng Android application ID nhưng certificate bị đổi không đúng chính sách có thể khiến install/update fail.
- VersionCode mới nhỏ hơn hoặc bằng build đã phân phối có thể làm đường upload/update không hợp lệ.
- iOS build number không đúng hoặc Bundle ID/App ID không khớp có thể bị Xcode/TestFlight/App Store từ chối.
- Đăng nhập được ở bản cũ không chứng minh bản mới giữ đúng OAuth/signing fingerprint/entitlements.

**Đối với save/load:** ghi schema version trước/sau, số checkpoint, inventory và cài đặt; thử migration đúng dữ liệu cũ. Đổi Product Name hoặc application ID có thể ảnh hưởng đường lưu, nên cần kiểm tra thực tế, không dự đoán file path chỉ từ tên dự án.

## 17. Build manifest và truy vết release

Một bản ghi release đủ dùng nên có:

~~~yaml
# Ví dụ dữ liệu release, không phải file được tạo trong module.
product: Lantern Harbor
environment: production
unity_version: "<actual-editor-version>"
build_profile: AndroidRelease
application_id: com.orbitsample.lanternharbor
release_version: 1.4.2
android_version_code: 14202
ios_build_number: "142.2"
git_commit: "<actual-commit-sha>"
pipeline_run: "<ci-run-id>"
artifact_name: "<signed-artifact-filename>"
artifact_sha256: "<sha256-from-file>"
signing_certificate_sha256: "<public-cert-fingerprint>"
distribution_track: internal-testing
qa_result: NOT_TESTED
owner: "<release-approver>"
~~~

Đây là **mẫu nội dung**, không có thông tin ký bí mật. Certificate fingerprint là metadata công khai hữu ích để kiểm tra identity; **private key/password không xuất hiện**.

### Các trường bất biến và trường được phép thay

- **Production application ID:** giữ ổn định cho cùng app.
- **Provider/project IDs của production:** chỉ sửa theo migration đã phê duyệt.
- **Release version:** thay khi quyết định phiên bản người dùng.
- **Android versionCode/iOS build number:** thay ở mỗi artifact upload theo policy.
- **Artifact hash:** khác nếu byte nội dung khác, không được gán lại hash cũ.
- **Signing certificate fingerprint:** phải khớp chính sách store và đường phân phối, không đổi tùy tiện.
- **QA result:** chỉ PASS sau khi kiểm tra artifact thực.
- **Store track:** ghi tên track đã upload, không tự coi internal-testing = production.

**Không bao giờ ghi lại tệp đã ký dưới cùng tên rồi giữ metadata SHA-256 cũ.** Artifact mới cần hash mới và build record mới, ngay cả khi version người dùng giống nhau.

## 18. Ma trận lỗi và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần xem | Cách kiểm tra |
| --- | --- | --- |
| Store nhận app là sản phẩm mới | Android/iOS application ID khác | So artifact ID với production registry |
| Android upload báo version thấp/trùng | `versionCode` đã dùng hoặc không tăng | So code với lịch sử Play Console |
| Android không update trên máy | ID/signing certificate không tương thích | So installed app, certificate và artifact |
| Android auth chạy local nhưng lỗi sau Play | Certificate fingerprint khác giữa debug/upload/app signing | Đối chiếu OAuth/Play Games signing cert |
| Unity báo không có keystore/key alias | Path/alias/permissions/secrets không đúng | Kiểm tra CI secret injection và keystore metadata |
| iOS không ký được | Team/certificate/profile không phù hợp | Xcode signing logs và provisioning |
| iOS TestFlight từ chối build | Bundle/version/build/export không hợp lệ | Kiểm tra archive metadata và App Store Connect |
| Game Center hoặc push không hoạt động | Entitlements/App ID/capability mismatch | Kiểm tra signed entitlements và portal |
| CI ký bản release nhưng app trỏ staging | Service environment cấu hình sai | Xác minh backend/environment từ artifact |
| iOS build thành công, .ipa lỗi | Unity export và Xcode archive/export là các stage khác | Chạy đúng toolchain và xem export logs |
| macOS app bị Gatekeeper cảnh báo | Signing/notarization hoặc quarantine | Kiểm tra Developer ID, notarization, stapling |
| Save biến mất sau update | Đổi ID, uninstall hoặc migration lỗi | Thử upgrade giữ dữ liệu, kiểm tra save schema |
| QA không biết artifact nào đã test | Không có build ID/hash | Ghi manifest và kiểm tra SHA-256 |
| Key bị commit vào repo | Quy trình quản trị secrets sai | Dừng phát hành, xử lý incident/rotation theo policy |
| CI fail trên máy khác | Cấu hình local, SDK/Xcode path hoặc secrets chưa cấp | Pin toolchain và kiểm tra runner |

**Đừng bắt đầu bằng việc “xóa build cache, đổi package name rồi build lại” khi artifact không cài được.** Đổi ID có thể che lỗi tạm thời nhưng làm mất đường cập nhật sản phẩm.

## 19. Bài thực hành: chuẩn bị metadata và ký cho bản 1.4.2

**Bối cảnh:** game Unity giả định có tên **Lantern Harbor**, gồm MainMenu, Level01, scene boss, checkpoint và save/load. Nhóm dự kiến phát hành **Android qua Google Play** và **iOS qua TestFlight/App Store**, đồng thời tạo PC QA build để đo hiệu năng. Chỉ những Android/iOS artifacts được ký theo quy trình phát hành mới được phép upload vào track tương ứng.

### Dữ kiện ban đầu

| Trường | Giá trị |
| --- | --- |
| Company Name | `Orbit Sample Studio` |
| Product Name | `Lantern Harbor` |
| Production application ID Android | `com.orbitsample.lanternharbor` |
| Production Bundle ID iOS | `com.orbitsample.lanternharbor` |
| Staging ID | `com.orbitsample.lanternharbor.staging` |
| Release version | `1.4.2` |
| Android code đã dùng gần nhất | **14201** |
| Android candidate code | **14202** |
| iOS build của bản 1.4.2 trước đó | `142.1` |
| iOS candidate build number | `142.2` |
| Android distribution | Google Play internal testing track |
| iOS distribution | TestFlight |
| Save data | Level01 checkpoint + inventory cần giữ qua update |
| Signing | Upload key Android và Apple signing identity do release owner cấp |
| Bằng chứng | Build ID, artifact SHA-256, certificate fingerprint, logs và test result |

Các IDs, số version và tên đều là **dữ kiện giả định** để học, không phải khóa/tài khoản thật. **Không tạo, tải lên hoặc chia sẻ private key thật khi làm bài học lý thuyết**; việc ký phải được thực hiện trên môi trường dự án được ủy quyền.

### Phần A — Cấu hình và xác minh

1. Mở Unity Player Settings/Build Profiles theo Editor đang dùng, tìm **Company Name, Product Name, Application Identifier, Version**.
2. Cấu hình Android/iOS production ID đúng dữ kiện; không dùng staging ID cho artifact cần test đường upgrade production.
3. Đặt `bundleVersion = 1.4.2`, Android `bundleVersionCode = 14202` và iOS `buildNumber = 142.2`.
4. Đối chiếu Android candidate code với code đã dùng **14201**: phải lớn hơn.
5. Với iOS, xác minh build number hợp lệ cho version `1.4.2` trong App Store Connect/Xcode theo phiên bản hiện hành.
6. Chạy `ReleaseMetadataPreflight.Validate` với expected production IDs; nếu cần staging build, dùng profile/manifest tương ứng, không tự sửa constants rồi quên hoàn nguyên.
7. Chọn Android AAB, signing theo upload key được cấp quyền; kiểm tra alias/certificate fingerprint mà **không log mật khẩu**.
8. Xuất Unity iOS Xcode project, chọn Team ID và signing/profile phù hợp TestFlight; tạo archive/export đúng quy trình.
9. Tạo PC QA build để kiểm thử gameplay/performance; vẫn ghi `Application.version` và commit, không giả định PC artifact có cùng cơ chế ký mobile.

### Phần B — Kiểm tra artifact và upgrade

10. Từ Android artifact, đọc **application ID, versionName, versionCode và signing certificate metadata** bằng công cụ phù hợp.
11. Từ iOS archive/export, đọc **CFBundleIdentifier, CFBundleShortVersionString, CFBundleVersion, signing/entitlements**.
12. Ghi artifact SHA-256, Unity version, build profile, commit và pipeline run.
13. Cài bản Android đã phát hành N (code 14201), tạo checkpoint và inventory, sau đó **update** lên bản 14202 theo đường distribution được phép.
14. Xác minh save/load còn đúng, auth nếu game có, không mất permissions; **không uninstall giữa hai bước**.
15. Thử iOS TestFlight upgrade theo track và account test được cấp, kiểm tra App ID/profile và dữ liệu cũ.
16. Tạo một bản staging với **application ID staging** và xác minh nó cài song song thay vì update app production.
17. Thử tình huống có chủ đích sai: Android code = 14200, iOS build trùng, ID staging đưa vào release preflight, alias ký sai. **Ghi FAIL đúng nguyên nhân**, không upload cấu hình sai vào store.
18. Sau khi sửa, chạy lại các gates và lưu báo cáo theo đúng artifact hash.

### Phần C — Bảng kết quả để điền

| Hạng mục | Android | iOS | PC QA |
| --- | --- | --- | --- |
| Build ID/commit | … | … | … |
| Platform identity đúng | PASS/FAIL/? | PASS/FAIL/? | Theo kênh |
| Version hiển thị đúng | … | … | … |
| Build code/number hợp lệ | … | … | N/A |
| Certificate/profile đúng | … | … | Theo kênh |
| Artifact hash ghi nhận | … | … | … |
| Fresh install | … | … | … |
| Upgrade giữ save | … | … | Theo installer |
| Authentication/entitlements | … | … | Theo yêu cầu |
| Track/upload testing | … | … | N/A |
| Release gate | … | … | … |

Dấu “…” và “?” là **chưa có dữ liệu**, không phải PASS. Không đánh dấu ký hợp lệ chỉ vì build thành công: ký phải được xác minh từ artifact/portal. Nếu chưa có quyền store, ghi **BLOCKED** và giữ chứng cứ, không bịa kết quả.

### Tự đối chiếu bài thực hành

- **14202 > 14201**, nên mã Android candidate thỏa quy tắc tăng của tình huống mẫu; còn phải thỏa store/architecture restrictions thực tế.
- `142.2` khác `142.1` và phù hợp **quy ước build string của bài tập**, nhưng tính hợp lệ upload cuối cùng còn cần xác nhận Apple toolchain/App Store Connect.
- ID production giữ nguyên là điều kiện quan trọng để test update; ID staging khác sẽ tạo identity riêng.
- Một Android AAB ký bằng **upload key** không chứng minh APK được Play phân phối sử dụng cùng certificate; kiểm tra theo đường Play App Signing.
- Unity iOS export thành công không chứng minh Xcode signing/TestFlight đã PASS.
- Dữ liệu save cũ chỉ được xác nhận qua **bài test upgrade không uninstall**.

### Tiêu chí nghiệm thu

1. Có release manifest đúng Android/iOS IDs, version, build numbers và environment.
2. Không build production với application ID dev/staging.
3. Android code mới không trùng/giảm so với registry đã dùng.
4. iOS version/build string và Xcode export đáp ứng profile/toolchain được cấp phép.
5. Signing identities và certificate fingerprints được xác minh **không lộ private secrets**.
6. Có signed artifact hash, build ID, Unity/toolchain version và commit để truy vết.
7. Đã thử fresh install và upgrade giữ dữ liệu trên thiết bị đích.
8. Mọi trường “unknown/blocked” được ghi rõ, không tự đổi thành PASS.
9. Có người phê duyệt release và quy trình xử lý key thất lạc/hết hạn.
10. Không thực hiện bước phát hành production chỉ dựa trên một nút Build thành công.

## 20. Câu hỏi ôn tập

1. Company Name, Product Name và Application Identifier khác nhau ở điểm nào?
2. Vì sao Product Name có thể đổi mà Bundle Identifier không nên đổi tùy tiện?
3. Nếu Android app cũ có code 14201, bản mới code 14200 sẽ gặp rủi ro gì?
4. `PlayerSettings.bundleVersion` và `Android.bundleVersionCode` đóng vai trò gì khác nhau?
5. Vì sao cần build ID/commit khi hai artifact cùng hiện version 1.4.2?
6. `CFBundleShortVersionString` và `CFBundleVersion` khác nhau ở Apple?
7. Android debug key có nên dùng làm khóa phát hành lâu dài không?
8. Keystore, alias và private key khác nhau như thế nào?
9. Play App Signing phân biệt upload key với app-signing key như thế nào?
10. Vì sao Play Games/OAuth có thể hỏng sau khi tải bản từ Google Play dù sideload debug hoạt động?
11. Bundle ID, App ID, Team ID và provisioning profile liên quan thế nào trên iOS?
12. Tại sao Unity xuất Xcode project thành công chưa đủ chứng minh iOS release hợp lệ?
13. Vì sao không được commit signing passwords hoặc private keys vào Git?
14. Một build đã ký nhưng trỏ nhầm backend staging có được phát hành không?
15. Tại sao không nên dùng staging ID để thử nâng cấp production app?
16. Hai bước kiểm tra nào chứng minh artifact thực có đúng ID và version đã định?
17. Vì sao fresh install PASS không thay thế upgrade PASS?
18. Khi nào cần code signing và notarization trên macOS?
19. WebGL có cần Android keystore không, và bảo đảm nào thay thế?
20. Nếu đã đổi application ID ngoài ý muốn, cần kiểm tra các ảnh hưởng gì tới save, login và deep link?
21. Vì sao CI preflight không nên tự nâng version mỗi lần Editor mở?
22. Một release record cần những metadata nào để tái hiện và điều tra lỗi?

## 21. Nguồn tài liệu chính thức để kiểm tra bản phát hành

- [Unity Scripting API: PlayerSettings.GetApplicationIdentifier](https://docs.unity3d.com/ScriptReference/PlayerSettings.GetApplicationIdentifier.html) — đọc ID theo `NamedBuildTarget` thay vì phụ thuộc platform đang active.
- [Unity Scripting API: PlayerSettings.SetApplicationIdentifier](https://docs.unity3d.com/ScriptReference/PlayerSettings.SetApplicationIdentifier.html) — đặt ID của build target; cần tránh vô tình thay production.
- [Unity Scripting API: PlayerSettings.Android.bundleVersionCode](https://docs.unity3d.com/ScriptReference/PlayerSettings.Android-bundleVersionCode.html) — mã version Android và lưu ý cách chia APK.
- [Unity Manual: Android Player Settings](https://docs.unity3d.com/Manual/class-PlayerSettingsAndroid.html) — application ID, version, keystore và publishing.
- [Android Developers: Sign your app](https://developer.android.com/studio/publish/app-signing) — upload key, Play App Signing, app-signing key và certificate fingerprints.
- [Apple: CFBundleShortVersionString](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleshortversionstring) — phiên bản ứng dụng hiển thị.
- [Apple: CFBundleVersion](https://developer.apple.com/documentation/BundleResources/Information-Property-List/CFBundleVersion) — build version và định dạng.
- [Apple: Preparing your app for distribution](https://developer.apple.com/documentation/Xcode/preparing-your-app-for-distribution) — archive, version và ký/phân phối.
- [Apple: Bundle configuration](https://developer.apple.com/documentation/bundleresources/bundle-configuration) — Info.plist và Bundle Identifier.

**Kết luận:** Build phát hành Unity không chỉ là một thư mục có file chạy. **Application Identifier** giữ danh tính sản phẩm xuyên các bản cập nhật; **release version và build number** cho phép hệ phân phối nhận biết phiên bản mới; **signing identity** chứng minh nguồn và tính toàn vẹn artifact theo yêu cầu nền tảng. Thiết lập những giá trị này qua cấu hình được phê duyệt, tách dev/staging/production, quản lý private keys bằng quy trình an toàn, kiểm tra artifact sau build và xác nhận **cài mới lẫn nâng cấp giữ dữ liệu trên thiết bị đích** trước khi phát hành.

