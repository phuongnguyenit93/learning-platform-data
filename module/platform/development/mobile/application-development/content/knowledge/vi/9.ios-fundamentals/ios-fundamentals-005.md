# Target, entitlement và capability theo nhu cầu ứng dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **Xcode project, target, scheme, build configuration và bundle identifier**, hiểu mỗi khái niệm tác động đến bản build iOS thế nào.
- Giải thích **capability, entitlement, provisioning profile, code signing** và quan hệ giữa chúng với App ID, Team và thiết bị chạy.
- Nhận diện khác biệt giữa **entitlement ký vào ứng dụng**, khóa cấu hình **Info.plist**, **quyền người dùng cấp tại runtime** và nghĩa vụ về dữ liệu riêng tư.
- Chọn capability vừa đủ cho các nhu cầu như **Push Notifications, App Groups, Keychain Sharing, Associated Domains, iCloud** và tác vụ nền.
- Cấu hình một target trong **Signing & Capabilities** theo quy trình kiểm tra được, đồng thời hiểu giới hạn của Simulator so với iPhone/iPad thật.
- Chẩn đoán lỗi thường gặp như provisioning profile thiếu entitlement, bundle ID không khớp, capability chỉ bật ở target chính nhưng chưa bật ở extension, hoặc API từ chối quyền lúc chạy.

## 1. Bối cảnh: cấu hình khả năng hệ thống là một phần của kiến trúc iOS

Trong **MOBILE_APPLICATION_DEVELOPMENT**, nhóm cần thiết kế, kiểm thử và phát hành ứng dụng Android/iOS có truy cập SDK gốc, lưu dữ liệu ngoại tuyến, dùng quyền nhạy cảm và thực hiện những công việc nền được hệ điều hành cho phép. Ở iOS, viết mã gọi API chỉ là một phần. Có các khả năng đặc biệt yêu cầu ứng dụng **được khai báo, nhận diện bằng danh tính ký hợp lệ và được hệ thống cho phép**.

Ví dụ: một ứng dụng ghi phiếu kiểm tra hiện trường có thể cần chụp ảnh, lưu phiếu khi không có mạng, gửi thông báo đẩy từ máy chủ, mở một liên kết website trực tiếp vào phiếu và chia sẻ dữ liệu với một Share Extension. Mỗi nhu cầu liên quan một tập điều kiện khác nhau:

- **Chụp ảnh:** API camera, lời giải thích mục đích trong Info.plist và quyền người dùng khi hệ thống yêu cầu.
- **Lưu phiếu ngoại tuyến trong app:** cơ sở dữ liệu/tệp trong sandbox thông thường; không mặc định cần entitlement riêng.
- **Push notifications:** cấu hình capability liên quan APNs, môi trường ký hợp lệ, đăng ký token với APNs và xử lý cho phép thông báo ở runtime.
- **Universal Links:** Associated Domains và cấu hình website để xác minh quan hệ với ứng dụng.
- **Chia sẻ dữ liệu giữa app và extension:** App Groups hoặc cơ chế phù hợp, được cấp đúng cho các target cần chia sẻ.

**Nguyên tắc:** chỉ bật khả năng có yêu cầu sản phẩm thực, hiểu đầy đủ điều kiện hệ thống và có bài kiểm thử đi kèm. Một công tắc trong Xcode không phải lời bảo đảm API sẽ hoạt động trong mọi môi trường.

## 2. Phân biệt project, target, scheme và configuration

### 2.1. Project là tập hợp cấu hình; target là sản phẩm được build

Một **Xcode project** chứa mã nguồn, resource, các target và cấu hình build. Một **target** mô tả cách xây dựng một sản phẩm cụ thể từ phần mã, resource và các thiết lập tương ứng: ứng dụng iOS, framework, app extension, unit test bundle hoặc UI test bundle tùy loại.

Một workspace có thể chứa nhiều project và nhiều target. Cùng một file Swift đôi khi được sử dụng bởi nhiều target qua cơ chế **Target Membership** hoặc chia sẻ module; nhưng mỗi target vẫn có danh tính, sản phẩm và thiết lập ký riêng phù hợp.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Project** | Có những file và target nào được quản lý cùng nhau? | FieldInspection.xcodeproj |
| **Target** | Sản phẩm nào được biên dịch/đóng gói? | FieldInspectionApp, ShareInspectionExtension |
| **Scheme** | Chạy/build/test/profile/archive target nào và với configuration nào? | FieldInspection-Dev |
| **Build configuration** | Những giá trị build nào áp dụng cho một lần build? | Debug, Release; hoặc cấu hình riêng được nhóm định nghĩa |
| **Bundle identifier** | Danh tính gói ứng dụng/extension trong hệ sinh thái Apple là gì? | com.example.fieldinspection |
| **Team** | Tổ chức/tài khoản phát triển nào quản lý danh tính ký? | Team dự án trong Apple Developer |
| **Deployment target** | Phiên bản iOS tối thiểu app dự định hỗ trợ? | Một mức iOS phù hợp yêu cầu sản phẩm và toolchain |

**Một target có thể được build nhiều lần với các configuration khác nhau**, nhưng không có nghĩa mỗi configuration tự tạo thành một target mới. Scheme cũng không phải bản chất của danh tính App ID: scheme là cách tổ chức thao tác build/run/test/archive.

### 2.2. Ví dụ project gồm ứng dụng và extension

~~~text
FieldInspection.xcodeproj
  Targets:
    FieldInspectionApp
      product: iOS app
      bundle ID: com.example.fieldinspection
      entitlements: quyền của ứng dụng chính

    ShareInspectionExtension
      product: Share Extension
      bundle ID: com.example.fieldinspection.share
      entitlements: quyền của extension

    FieldInspectionTests
      product: Unit Test bundle
      build configuration: theo test scheme

  Schemes:
    FieldInspection-Dev
    FieldInspection-Release

  Configurations:
    Debug
    Release
~~~

Đây là cấu trúc khái niệm, không yêu cầu dự án nào cũng có hai scheme riêng. Để app và extension chia sẻ dữ liệu, phải cấu hình capability/entitlement cho **cả hai target có nhu cầu**, không chỉ chọn target chính rồi coi như mọi phần mở rộng được cấp tự động.

### 2.3. Target Membership và giới hạn mã dùng chung

Trong File Inspector của Xcode, **Target Membership** ảnh hưởng file nào được build vào target. Nếu một file chỉ thuộc target ứng dụng, extension có thể không thấy nó. Nếu thêm nhầm API chỉ dùng trong ứng dụng đầy đủ vào extension, việc build hoặc chạy extension có thể không phù hợp với giới hạn app extension.

Đối với logic như kiểm tra biểu mẫu, tính toán và mã hóa dữ liệu, cân nhắc tách thành **Swift Package/framework** dùng chung khi có lợi ích bảo trì. Đối với code gọi camera, UIApplication, giao diện mở URL hoặc APIs bị giới hạn trong extension, cần kiến trúc/phương án riêng tùy nơi chạy.

## 3. Capability, entitlement, Info.plist và runtime permission: bốn khái niệm khác nhau

| Cơ chế | Bản chất | Ví dụ | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Capability trong Xcode** | Tùy chọn tích hợp giúp cấu hình khả năng/feature cho target, có thể cập nhật entitlement, build settings hoặc Info.plist | Push Notifications, App Groups, Background Modes | Không phải capability nào cũng sinh cùng kiểu entitlement |
| **Entitlement** | Cặp khóa/giá trị đặc quyền được gắn với chữ ký ứng dụng khi thích hợp | aps-environment, application-groups | Entitlement phải phù hợp quyền được cấp cho App ID/profile; tự sửa file chưa đủ |
| **Info.plist** | Metadata/cấu hình của bundle cho hệ thống và framework | NSCameraUsageDescription, UIBackgroundModes | Có mục đích riêng, không tự cấp đặc quyền ký |
| **Runtime permission/authorization** | Quyết định cấp quyền tại thời điểm app sử dụng API, có thể do người dùng kiểm soát | Camera, microphone, photo library, notifications, location | Ký đúng vẫn có thể bị người dùng từ chối hoặc quyền bị thu hồi |
| **Phía dịch vụ/website** | Điều kiện bên ngoài app để một tính năng hoạt động | APNs server credentials, apple-app-site-association | Cấu hình app đúng chưa đủ nếu server/website sai |

Nhiều sự cố đến từ việc kiểm tra nhầm tầng. Ví dụ Push Notifications có entitlement hợp lệ nhưng người dùng từ chối thông báo hiển thị. App vẫn có thể cần xử lý đăng ký APNs và remote notification theo ngữ cảnh phù hợp, nhưng không được coi quyền hiển thị banner đã được cấp. Ngược lại, có lời giải thích trong Info.plist cho camera không có nghĩa app đã được cấp quyền mở camera.

### 3.1. Sơ đồ điều kiện để API hoạt động

~~~mermaid
flowchart TD
    NEED["Yêu cầu sản phẩm"] --> T["Chọn target + API"]
    T --> C{"Có yêu cầu capability/entitlement?"}
    C -->|Có| E["Bật capability và cấu hình ký tương ứng"]
    C -->|Không| I["Cấu hình API/Info.plist khi cần"]
    E --> I
    I --> P{"API cần runtime authorization?"}
    P -->|Có| R["Hiển thị lý do và xin quyền đúng thời điểm"]
    P -->|Không| X["Thực hiện chức năng"]
    R -->|Được cấp| X
    R -->|Từ chối/giới hạn| F["UI có phương án xử lý"]
    X --> V["Kiểm thử trên simulator và thiết bị thật"]
~~~

**Không suy ra** mọi capability đều cần hộp thoại runtime. Ví dụ App Groups thường liên quan entitlement/định danh nhóm; việc truy cập container chung không phải một hộp thoại cấp quyền của người dùng giống camera.

## 4. Entitlement được cấp và kiểm tra như thế nào?

### 4.1. Entitlements file không phải nguồn quyền duy nhất

Xcode có thể quản lý một tệp **.entitlements** chứa danh sách khóa/giá trị quyền yêu cầu cho target, ví dụ:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
    "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>com.apple.security.application-groups</key>
    <array>
        <string>group.com.example.fieldinspection.shared</string>
    </array>
</dict>
</plist>
~~~

Đây chỉ là **ví dụ cấu trúc entitlements dạng property list**. Việc có file với khóa trên không tự tạo App Group hợp lệ hoặc cho phép dùng trong bản phát hành. Nhóm cần quản lý App Group trong quyền của Team/App ID, gắn đúng target, profile và kiểm tra chữ ký.

**Một số entitlement được công cụ ký hoặc profile điền vào chữ ký mà không cần xuất hiện dưới cùng hình thức trong tệp nguồn.** Vì vậy, tệp .entitlements và entitlements của **binary đã ký** không nhất thiết giống hệt nhau. Khi chẩn đoán, kiểm tra đúng sản phẩm được build và cấu hình ký.

### 4.2. App ID, Team, certificate và provisioning profile

Để chạy/phân phối trên thiết bị iOS thực, hệ thống ký phải thể hiện:

1. **Bundle identifier/App ID** của ứng dụng hoặc extension, phù hợp với những capability được cấu hình.
2. **Apple Developer Team** có quyền quản lý danh tính và khả năng tương ứng.
3. **Signing certificate/identity** phù hợp với hoạt động phát triển hoặc phân phối, theo quy trình mà Xcode/Apple hỗ trợ.
4. **Provisioning profile** phù hợp với App ID, capability, loại ký/phân phối và những điều kiện thiết bị áp dụng.
5. **Entitlements cuối của ứng dụng đã ký** khớp với những khả năng được cho phép.

**Ví dụ luồng khái niệm:**

~~~mermaid
flowchart LR
    ID["Bundle ID / App ID"] --> PROFILE["Provisioning profile"]
    TEAM["Apple Developer Team + capability được cấp"] --> PROFILE
    CERT["Signing identity hợp lệ"] --> SIGN["Ký sản phẩm"]
    PROFILE --> SIGN
    SRC["Target settings + Entitlements"] --> SIGN
    SIGN --> APP["Ứng dụng/extension đã ký"]
    APP --> DEVICE["Hệ thống xác minh khi cài/chạy"]
~~~

Không nên coi provisioning profile là một “mật khẩu chung” cho cả project. Mỗi target cần bộ dữ liệu ký phù hợp; một app extension có bundle identifier khác có thể cần profile và entitlement khác app chính.

### 4.3. Automatic Signing và Manual Signing

Trong **Xcode → Targets → Signing & Capabilities**, có thể chọn Team và chế độ **Automatically manage signing** khi tài khoản, quyền và workflow cho phép. Xcode sẽ cố quản lý những cấu hình/provisioning tương ứng.

**Manual signing** thường cần khi tổ chức kiểm soát certificate/profile tập trung, có quy trình CI riêng hoặc phải quản lý chặt từng môi trường. Khi đó, nhóm cần tự bảo đảm mọi cấu hình khớp nhau, gồm target, bundle ID, loại profile, môi trường và entitlement.

| Hình thức | Ưu điểm | Rủi ro/điều cần quản lý |
| --- | --- | --- |
| Automatic | Dễ thiết lập ở giai đoạn phát triển, giảm thao tác thủ công khi đủ quyền | Xcode vẫn phụ thuộc Team, tài khoản và quyền capability; không chữa được entitlement không được cấp |
| Manual | Kiểm soát rõ profile, certificate và quy trình phát hành/CI | Dễ mismatch giữa bundle ID, profile, extension và configuration |

**Signing trên Simulator không thay thế kiểm tra signing trên iPhone thật hoặc archive phân phối.** Nhiều lỗi entitlement/provisioning chỉ xuất hiện khi dùng bản build và danh tính ký cho thiết bị.

### 4.4. Điều gì xảy ra nếu quyền không khớp?

Các biểu hiện có thể gặp: Xcode không tạo được profile có entitlement yêu cầu; quá trình ký báo không phù hợp; ứng dụng cài đặt được trong một môi trường nhưng API trả về lỗi; extension không truy cập được App Group; chức năng chỉ hoạt động ở bản debug.

Quy trình xử lý:

1. Chọn đúng target/scheme/configuration.
2. Kiểm tra **Bundle Identifier** và **Team**.
3. Xác nhận capability đã được hỗ trợ và cấp cho App ID liên quan.
4. Kiểm tra loại provisioning và certificate cho môi trường đang chạy.
5. Xem entitlements thực sự có trong **sản phẩm đã ký**.
6. Với extension, lặp lại kiểm tra từng target.

Đừng sửa khóa entitlement tùy tiện hoặc mượn profile của một ứng dụng khác để “thử cho chạy”.

## 5. Cấu hình target trong Xcode theo nhu cầu

### 5.1. Các bước làm việc có thể lặp lại

1. Mở project/workspace trong Xcode.
2. Chọn project trong Project Navigator, chọn **đúng target ứng dụng** trong danh sách Targets.
3. Trong **General**, kiểm tra bundle identifier, deployment target, version/build number và loại thiết bị hỗ trợ phù hợp với sản phẩm.
4. Trong **Signing & Capabilities**, chọn Team; xác định auto/manual signing theo workflow.
5. Nhấn **+ Capability** và chỉ thêm tính năng mà sản phẩm thực sự cần. Kiểm tra hướng dẫn, điều kiện tài khoản và tên mục trên phiên bản Xcode đang dùng.
6. Nếu capability liên quan App ID, Group hoặc dịch vụ Apple, hoàn thành các bước đăng ký/ủy quyền tương ứng trong hệ thống quản lý tài khoản.
7. Kiểm tra những giá trị mà Xcode đã thêm vào **entitlements file**, **Info.plist** hoặc **build settings**; không suy diễn rằng capability nào cũng chỉ thêm một khóa.
8. Build và chạy trên Simulator **và** thiết bị thật theo mức độ cần thiết; kiểm tra log/lỗi quyền.
9. Lặp lại với **app extension, watch target hoặc target khác** nếu chúng cũng cần khả năng tương tự.
10. Kiểm tra archive/signing/khả năng phân phối trước phát hành.

Tên mục và đường dẫn trong giao diện Xcode có thể thay đổi theo phiên bản. Cốt lõi của quy trình là xác định đúng **target → quyền được cấp → chữ ký → runtime behavior**.

### 5.2. Vì sao không bật mọi capability trước?

Mỗi capability có thể thêm ràng buộc cho Team, App ID, profile, review hoặc dịch vụ bên ngoài. Tính năng không dùng nhưng bật sẵn có thể làm tăng độ phức tạp khi ký, bảo mật và bảo trì. Ngoài ra, sự hiện diện của một entitlement không đồng nghĩa app đã thiết kế quy trình bảo vệ dữ liệu và xử lý lỗi tương ứng.

Nên có bảng quyết định:

| Nhu cầu | Có cần cấu hình capability riêng? | Những điều kiện khác |
| --- | --- | --- |
| Lưu bản nháp bằng SQLite/SwiftData trong sandbox | Thông thường không | Schema, mã hóa/bảo vệ dữ liệu, dung lượng, migration |
| Chụp ảnh trực tiếp | Thông thường không cần entitlement riêng chỉ cho việc dùng camera | Usage description trong Info.plist và runtime authorization khi API yêu cầu |
| Chọn một vài ảnh bằng Photos picker | Thường không cần truy cập toàn bộ thư viện | Trình chọn, bản sao tệp, cách xử lý dữ liệu người dùng chọn |
| Gửi thông báo đẩy APNs | Có, Push Notifications và entitlement/môi trường phù hợp | APNs credentials ở server, token, cho phép hiển thị thông báo khi cần |
| Dùng container chung với Share Extension | Có, App Groups trên các target dùng chung | Nhóm được cấp hợp lệ, bảo vệ dữ liệu và đồng bộ đọc/ghi |
| Chia sẻ một số mục Keychain giữa target | Có, Keychain Sharing/nhóm truy cập phù hợp | Chữ ký tương thích và kiểm soát quyền truy cập bí mật |
| Mở Universal Links từ website | Có, Associated Domains | Website HTTPS, AASA, URL/path matching và xác minh hệ thống |
| Đồng bộ với iCloud | Có, capability/dịch vụ iCloud tương ứng | Container, loại dữ liệu, đăng nhập, lỗi mạng và xung đột |
| Chạy công việc nền | Tùy loại công việc; không phải mọi trường hợp chỉ thêm một entitlement | Background Modes, BackgroundTasks, URLSession, điều kiện OS và Info.plist khi API yêu cầu |
| Dùng HealthKit | Có, capability/entitlement tương ứng theo tài khoản/SDK | Usage descriptions và runtime authorization theo từng loại dữ liệu |

**Bảng là hướng dẫn lựa chọn, không phải danh sách khóa tuyệt đối của mọi phiên bản iOS.** Những capability nâng cao hoặc hạn chế đặc biệt có thể đòi quyền đăng ký/được Apple xét duyệt riêng; không dự đoán rằng Team nào cũng được cấp.

## 6. Push Notifications: capability, APS và quyền thông báo

Thông báo đẩy là ví dụ rõ nhất về nhiều tầng độc lập:

~~~text
Ứng dụng iOS đã ký
  ├── Push Notifications capability và aps-environment hợp lệ
  ├── Đăng ký APNs và nhận device token
  ├── Gửi device token tới backend phù hợp tài khoản/môi trường
  ├── Backend gửi push qua APNs đúng môi trường
  └── UI xin quyền hiển thị alert/badge/sound nếu tính năng cần
~~~

### 6.1. Entitlement aps-environment

Entitlement **aps-environment** phân biệt môi trường APNs theo kiểu bản ký và provisioning phù hợp, thường có các giá trị tương ứng với môi trường phát triển hoặc phân phối. **Không nên đổi chuỗi trong file entitlement theo ý thích** để chuyển môi trường: danh tính ứng dụng, profile và chữ ký phải phù hợp với môi trường APNs thực sự.

Token nhận ở một môi trường không nên được xem như token dùng được cho mọi môi trường hoặc mọi cài đặt. Backend cần quản lý token theo bundle ID, môi trường và trạng thái tài khoản/thiết bị; việc đổi cài đặt hoặc cài lại ứng dụng có thể thay đổi token.

### 6.2. Xin quyền hiển thị thông báo khác với đăng ký APNs

Đối với thông báo cảnh báo/âm thanh/badge, ứng dụng có thể xin quyền qua **UserNotifications**:

~~~swift
import UIKit
import UserNotifications

@MainActor
func requestVisibleNotificationPermission() async {
    do {
        let granted = try await UNUserNotificationCenter.current()
            .requestAuthorization(options: [.alert, .badge, .sound])

        if granted {
            // Chỉ đăng ký khi luồng sản phẩm cần remote notifications.
            UIApplication.shared.registerForRemoteNotifications()
        } else {
            // Phản hồi UI: có thể tiếp tục chức năng không cần banner.
        }
    } catch {
        // Ghi nhận lỗi có kiểm soát, không coi đã được cấp quyền.
    }
}
~~~

Đây là ví dụ về luồng **xin quyền hiển thị rồi đăng ký APNs** trong ứng dụng UIKit. Ứng dụng thực có thể có chính sách đăng ký remote notification khác, và iOS phân biệt các loại notification/authorization. Không suy ra **đã được cấp quyền hiển thị** chỉ từ việc có APNs device token.

Device token được trả về qua callback tương ứng của ứng dụng theo cách tích hợp đã chọn; cần xử lý lỗi đăng ký và cập nhật backend an toàn. Token không phải mật khẩu truy cập API của người dùng và không nên lưu trong log công khai.

### 6.3. Kiểm thử end-to-end

Một ca test đúng cần xác nhận cả:

1. Target được ký bằng entitlement phù hợp.
2. Ứng dụng đăng ký thành công, backend nhận token hợp lệ cho môi trường đúng.
3. Backend có thông tin xác thực APNs và gửi payload đúng chủ đề/bundle ID.
4. Thiết bị nhận và xử lý theo trạng thái foreground/background, quyền người dùng và loại thông báo.
5. Người dùng từ chối quyền, vô hiệu hóa banner hoặc mở app từ notification đều có đường xử lý thích hợp.

Một số hình thức mô phỏng push có sẵn trên Simulator hỗ trợ kiểm tra UI/handler, nhưng không tương đương kiểm chứng toàn bộ APNs production trên iPhone thật. Tính năng và giới hạn của Simulator cần được đánh giá theo runtime/toolchain đang sử dụng.

## 7. App Groups: chia sẻ dữ liệu giữa app và extension

Mỗi ứng dụng/extension có sandbox riêng; **không thể tự ý truy cập thư mục private của target khác** chỉ vì chúng nằm chung một project. Nếu app chính và Share Extension cần trao đổi dữ liệu, **App Groups** cung cấp cơ chế container chung và những khả năng chia sẻ phù hợp khi các target được cấp đúng quyền.

Ví dụ:

~~~text
Application target: FieldInspectionApp
  Bundle ID: com.example.fieldinspection
  App Group: group.com.example.fieldinspection.shared

Share Extension target: ShareInspectionExtension
  Bundle ID: com.example.fieldinspection.share
  App Group: group.com.example.fieldinspection.shared
~~~

### 7.1. Quy trình thiết lập

1. Tạo/xác nhận App Group được phép quản lý trong Team.
2. Với **app target**, thêm App Groups capability, chọn nhóm phù hợp.
3. Với **extension target**, thêm đúng capability và chọn **cùng nhóm**.
4. Đảm bảo App ID và provisioning/signing của **mỗi target** phản ánh quyền nhóm.
5. Trong code, sử dụng shared container hoặc UserDefaults suite đúng tên; kiểm tra kết quả có thể không khả dụng nếu cấu hình chưa hợp lệ.
6. Thử **app ghi → extension đọc**, **extension ghi → app đọc**, đồng thời thử hủy extension giữa thao tác ghi.

### 7.2. Ví dụ Swift với UserDefaults suite

~~~swift
import Foundation

enum SharedInspectionPreferences {
    static let groupID = "group.com.example.fieldinspection.shared"

    static func savePendingCount(_ count: Int) -> Bool {
        guard let defaults = UserDefaults(suiteName: groupID) else {
            return false
        }
        defaults.set(count, forKey: "pendingInspectionCount")
        return true
    }

    static func readPendingCount() -> Int? {
        guard let defaults = UserDefaults(suiteName: groupID) else {
            return nil
        }
        return defaults.object(forKey: "pendingInspectionCount") as? Int
    }
}
~~~

Đây là ví dụ **metadata nhỏ, không nhạy cảm**. Không nên dùng UserDefaults làm cơ sở dữ liệu lớn cho ảnh/phiếu, coi ghi một giá trị là một giao dịch đồng bộ phức tạp hoặc lưu token nhạy cảm vào nhóm chỉ vì tiện chia sẻ.

Nếu chia sẻ database/tệp giữa hai process, cần kiểm soát **tính nhất quán, file coordination/locking, giao dịch và race condition**. App Groups chỉ cung cấp phạm vi lưu trữ chung hợp lệ, không tự giải quyết các vấn đề cạnh tranh dữ liệu.

### 7.3. Những lỗi dễ gặp

- Chỉ app target có entitlement, extension không có.
- Group identifier gõ sai hoặc không thuộc quyền của Team.
- Cài đặt bản dev và release với profile/Team không tương thích.
- Mặc định dữ liệu đặt trong app sandbox sẽ tự hiện trong shared container.
- Để extension ghi dữ liệu trong lúc app đang sửa mà không có chiến lược phối hợp.

## 8. Keychain Sharing: dùng chung bí mật có kiểm soát

**Keychain** là cơ chế lưu bí mật, thông tin xác thực và vật liệu nhạy cảm của hệ sinh thái Apple. **Keychain Sharing** cho phép một số target/ứng dụng được cấp đúng nhóm truy cập chia sẻ các item Keychain theo quyền của chúng.

| Nhu cầu | Cách cân nhắc |
| --- | --- |
| Lưu token đăng nhập chỉ dùng trong app chính | Keychain thông thường với chính sách truy cập phù hợp; không nhất thiết cần Keychain Sharing |
| App và extension cần đọc cùng một bí mật | Xem Keychain Sharing với access group hợp lệ và phạm vi tối thiểu |
| Chia sẻ tệp/SQLite giữa app và extension | App Groups phù hợp hơn cho container; không coi Keychain là kho file |
| Chia sẻ dữ liệu giữa hai app thuộc nhiều Team | Không giả định quyền chia sẻ Keychain vượt ranh giới Team/nhóm đã được cấp |

Nhóm cần cấu hình Keychain Sharing capability/access group cho những target có quyền sử dụng. Các prefix của access group liên quan danh tính và cơ chế ký; **không tự đặt một chuỗi giống nhau trong hai target rồi kỳ vọng hệ thống sẽ cho phép**.

Để ghi/đọc một Keychain item, ứng dụng còn cần dùng API **Security framework** với thuộc tính truy cập và yêu cầu xác thực phù hợp. Không ghi token hoặc dữ liệu cá nhân vào console debug.

## 9. Associated Domains: Universal Links phải có cả phía website

Ứng dụng muốn người dùng nhấn **https://example.com/inspections/42** và mở đúng phiếu trong app có thể cần **Universal Links**.

Hệ thống cần cả:

- **Associated Domains capability** trên target, khai báo loại domain phù hợp như applinks:example.com.
- Website triển khai tệp **apple-app-site-association (AASA)** qua HTTPS ở vị trí hợp lệ, với khai báo ứng dụng và những đường dẫn/điều kiện được phép mở.
- Danh tính Team/App ID và bundle ID phù hợp, app được cài, cùng cơ chế xử lý Universal Link trong app.
- Kiểm tra cách hệ thống nhận biết domain, đường dẫn được hỗ trợ và các trường hợp người dùng chọn mở trên web.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant WEB as Website HTTPS
    participant OS as iOS
    participant APP as Ứng dụng đã cài
    WEB-->>OS: Công bố AASA hợp lệ
    U->>OS: Nhấn liên kết HTTPS
    OS->>OS: Kiểm tra liên kết domain và ứng dụng
    alt Liên kết được chấp nhận
        OS->>APP: Chuyển URL/NSUserActivity phù hợp
        APP-->>U: Mở đúng phiếu
    else Không khớp hoặc người dùng chọn web
        OS-->>U: Mở trang web
    end
~~~

**Bật Associated Domains trong Xcode không tự khiến Universal Link hoạt động.** Cần website công bố AASA hợp lệ, kiểm tra TLS, cache/hành vi xác minh của hệ thống, định danh App ID và đường dẫn.

Ứng dụng nên xác thực URI, tham số và quyền truy cập phiếu trước khi hiển thị dữ liệu; biết ID phiếu trong URL không có nghĩa người dùng được quyền xem phiếu đó. Khi mất mạng hoặc chưa đăng nhập, ứng dụng phải có trạng thái phù hợp thay vì làm mất luồng điều hướng.

## 10. iCloud và dữ liệu ngoại tuyến: không đồng nhất đồng bộ

Khi sản phẩm cần đồng bộ dữ liệu người dùng giữa thiết bị Apple thông qua hạ tầng phù hợp, có thể cân nhắc **iCloud capability** và các dịch vụ tương ứng như CloudKit/iCloud Containers theo thiết kế. Những khả năng này có yêu cầu tài khoản, container, schema, phân quyền, môi trường và cấu hình ký riêng.

Một ứng dụng **không cần iCloud entitlement để dùng Core Data, SwiftData hay SQLite cục bộ thông thường**. Trái lại, bật iCloud capability không tự biến database ngoại tuyến thành hệ thống đồng bộ đa thiết bị.

| Câu hỏi | Cần xác định trước khi bật iCloud |
| --- | --- |
| Dữ liệu nào cần đồng bộ? | Bản nháp, ảnh, lịch sử hay chỉ metadata? |
| Ai có quyền đọc? | Dữ liệu riêng, chia sẻ với nhóm hay dữ liệu công khai? |
| Nguồn sự thật ở đâu? | Máy chủ nghiệp vụ riêng, iCloud hay phối hợp rõ trách nhiệm? |
| Khi offline thì sao? | Hàng đợi, tải trước, phát hiện dữ liệu cũ và lỗi xác thực |
| Khi hai thiết bị cùng sửa? | Versioning, conflict resolution, merge rules |
| Khi người dùng tắt iCloud/đổi Apple Account? | Không làm mất dữ liệu cục bộ đã hứa giữ |

Nếu doanh nghiệp có backend riêng làm nguồn sự thật, không nên bật iCloud chỉ để “giải quyết mất mạng”. Thiết kế lưu bền vững và hàng đợi đồng bộ qua API nghiệp vụ thường là trách nhiệm độc lập.

## 11. Background Modes: không phải một giấy phép chạy mã liên tục

iOS có giới hạn chặt chẽ khi ứng dụng chuyển từ foreground sang background rồi bị suspend hoặc terminated. Việc cần làm nền phải được chia theo loại công việc và sử dụng đúng API được hệ thống hỗ trợ.

### 11.1. Các cơ chế dễ nhầm

| Nhu cầu | Cơ chế nên đánh giá | Chú ý |
| --- | --- | --- |
| Phát âm thanh liên tục có mục đích rõ | Background Modes liên quan audio và API phát media phù hợp | Không bật audio để giữ app sống cho thao tác không liên quan |
| Cập nhật vị trí nền | Core Location và chế độ/quyền nền khi nghiệp vụ hợp lệ | Phải đáp ứng các điều kiện permission, minh bạch và chính sách riêng tư |
| Nhận loại remote notification phù hợp | Cấu hình Background Modes cho remote notifications khi API/thiết kế yêu cầu | Silent push không bảo đảm kích hoạt hoặc chạy ngay mỗi lần |
| Công việc nền có thể trì hoãn | **BackgroundTasks/BGTaskScheduler** khi loại tác vụ và điều kiện tương thích | OS quyết định thời điểm/cơ hội chạy |
| Upload/download tệp dài hạn | **URLSession background configuration** khi đáp ứng loại truyền tải | Có quy tắc riêng về file, callback và đời sống process |
| Tải dữ liệu ngắn khi app đang mở | URLSession/use case với vòng đời phù hợp | Không nhất thiết cần background capability |

Tùy chế độ, bật **Background Modes** trong Signing & Capabilities có thể cập nhật khóa **UIBackgroundModes** trong Info.plist; điều đó **không có nghĩa mọi background mode là một entitlement riêng cùng kiểu với App Groups**. Cần kiểm tra giá trị cuối của target và yêu cầu API cụ thể.

### 11.2. BackgroundTasks cần cấu hình và đăng ký đúng

Khi sử dụng BGTaskScheduler theo loại task, ứng dụng thường cần:

1. Chọn loại task được hệ thống hỗ trợ và xác định có cần bật background mode tương ứng không.
2. Khai báo danh sách **BGTaskSchedulerPermittedIdentifiers** trong Info.plist khi API đó yêu cầu.
3. Đăng ký handler cho identifier tại thời điểm lifecycle thích hợp theo hướng dẫn API.
4. Gửi yêu cầu lập lịch với identifier hợp lệ và những điều kiện phù hợp.
5. Xử lý expiration, hủy, khôi phục/idempotency và trạng thái công việc lưu bền vững.

**Không cam kết tác vụ sẽ chạy đúng phút hoặc chạy mỗi khi mạng trở lại.** Hệ điều hành cân nhắc pin, hoạt động người dùng, tài nguyên và loại nhiệm vụ. Trong UX nên thông báo “Chờ đồng bộ” cho đến khi có xác nhận thực.

### 11.3. Ví dụ khái niệm cho một hàng đợi nền

~~~text
Người dùng hoàn tất phiếu
  -> Ghi bản nháp và ID thao tác vào local database/outbox
  -> UI: "Đã lưu trên thiết bị"
  -> Yêu cầu thử đồng bộ khi hệ thống cho phép
  -> Worker/handler đọc outbox và gửi yêu cầu theo hợp đồng backend
  -> Nếu server xác nhận: chuyển trạng thái "Đã đồng bộ"
  -> Nếu lỗi/timeout: giữ công việc và retry an toàn khi phù hợp
~~~

Một **entitlement hoặc background mode** không thay thế transactional outbox, không xác minh giúp backend đã nhận và không giữ dữ liệu phiếu trong RAM sau khi iOS hủy process.

## 12. Quyền truy cập và Info.plist: camera, Photos, location và microphone

Nhiều API nhạy cảm phải có **usage description** phù hợp trong Info.plist và phải xử lý trạng thái authorization. Điều này **khác với capability được ký**.

| Tính năng | Cấu hình cần cân nhắc | Phản hồi runtime |
| --- | --- | --- |
| Camera | **NSCameraUsageDescription** khi dùng API camera yêu cầu | Cho phép/từ chối, không có camera, app bị gián đoạn |
| Microphone | **NSMicrophoneUsageDescription** khi ghi âm/API yêu cầu | Từ chối ghi âm, bảo vệ dữ liệu ghi |
| Photo Library | Mục đích truy cập theo API, ví dụ **NSPhotoLibraryUsageDescription** cho những trường hợp cần đọc và **NSPhotoLibraryAddUsageDescription** cho phạm vi chỉ thêm khi API yêu cầu | Người dùng có thể cấp phạm vi hạn chế; picker có mô hình quyền riêng |
| Location khi dùng app | Usage description tương ứng với quyền truy cập khi đang sử dụng | Dịch vụ tắt, quyền bị từ chối, độ chính xác giảm |
| Location liên tục/nền | Các usage descriptions và background mode/phạm vi authorization phù hợp | Phải xử lý Always/When In Use theo chính sách từng phiên bản |
| Notifications hiển thị | **UNUserNotificationCenter** xin authorization phù hợp | Cho phép/từ chối; trạng thái có thể bị thay đổi trong Settings |

Ví dụ đoạn Info.plist minh họa cho nhu cầu camera:

~~~xml
<key>NSCameraUsageDescription</key>
<string>Ứng dụng cần máy ảnh để ghi lại tình trạng thiết bị khi kiểm tra.</string>
~~~

**Nội dung phải phản ánh tính năng thật**, không dùng thông điệp chung chung hoặc gây hiểu lầm. Với API cần usage string mà app thiếu cấu hình bắt buộc, iOS có thể từ chối truy cập hoặc kết thúc ứng dụng theo cơ chế bảo vệ riêng tư.

Khi dùng **Photos Picker** theo khả năng của hệ thống, ứng dụng có thể nhận ảnh do người dùng chủ động chọn mà không đòi quyền đọc toàn bộ thư viện. Không tự thêm quyền rộng hơn chỉ vì muốn xây màn hình đính kèm ảnh.

### 12.1. Privacy Manifest và dữ liệu người dùng

Ngoài Info.plist, các dự án và SDK có thể chịu yêu cầu về **privacy manifest**, những API yêu cầu nêu lý do, thông tin thu thập, quyền riêng tư của thư viện và công bố dữ liệu trên kênh phân phối. Những yêu cầu này không được thay thế bằng việc bật capability và có thể thay đổi theo chính sách hiện hành.

Việc có entitlement cho App Groups hay quyền camera không cho phép app thu thập và chia sẻ dữ liệu ngoài mục đích đã thông báo. Cần thực hiện **data minimization**, lưu an toàn và chính sách xóa/dữ liệu cục bộ khi tài khoản đăng xuất.

## 13. Signing cho nhiều môi trường phát triển, thử nghiệm và phát hành

Một ứng dụng thường cần môi trường **development**, **staging** và **production**. Có thể tổ chức bằng build configuration/scheme hoặc các target riêng khi cần; không có một cách bắt buộc cho mọi sản phẩm.

### 13.1. Ví dụ hai bản app cài song song

~~~text
App thử nghiệm:
  bundle ID = com.example.fieldinspection.dev
  backend    = dịch vụ test
  App Group  = group.com.example.fieldinspection.dev.shared
  APNs       = môi trường phù hợp bản ký

App chính thức:
  bundle ID = com.example.fieldinspection
  backend    = dịch vụ production
  App Group  = group.com.example.fieldinspection.shared
  APNs       = môi trường phù hợp bản ký
~~~

Đây là hai danh tính app giả định. Nếu muốn cài song song phải có bundle ID khác nhau. Mỗi ID cần được cấp capability, group và profile đúng với Team. Không sao chép token hay dữ liệu nội bộ từ bản dev sang production một cách vô điều kiện.

**Build configuration không tự quyết định APNs environment**; môi trường APNs đến từ cơ chế entitlement và ký tương ứng. Cũng không được giả định archive bằng một scheme tên “Production” là đã dùng đúng certificate, provisioning và endpoint.

### 13.2. App extension có danh tính riêng

Extension nằm trong app bundle nhưng có **bundle ID, executable, Info.plist và quyền ứng với target extension**. Ví dụ Share Extension cần App Groups để chia sẻ dữ liệu, nhưng chưa chắc cần Push Notifications; không bật quyền không sử dụng chỉ vì app chính đã bật.

Đối với từng target nên kiểm tra:

| Thông số | App chính | Share Extension |
| --- | --- | --- |
| Bundle ID | ID app | ID extension riêng |
| Team | Team phù hợp | Team tương thích cho quyền cần chia sẻ |
| Provisioning | Profile ứng dụng | Profile phù hợp extension |
| App Groups | Nhóm được phép nếu cần | Cùng nhóm nếu dùng container chung |
| Push Notifications | Chỉ khi app cần | Không mặc định yêu cầu |
| API và lifecycle | App/scene lifecycle | Giới hạn riêng của extension |
| Quyền dữ liệu | Theo sandbox app | Phạm vi extension và group được cấp |

## 14. Chẩn đoán bằng Xcode và công cụ dòng lệnh

### 14.1. Kiểm tra target, scheme và build settings

Trong Xcode, chọn target/scheme/configuration và kiểm tra các mục liên quan đến **Signing & Capabilities**, **Build Settings**, **Info** và **General**.

Lệnh dòng lệnh trên macOS có Xcode và project đã chọn:

~~~bash
# Liệt kê schemes/targets của project mẫu (thay đường dẫn thực).
xcodebuild -list -project FieldInspection.xcodeproj

# Xem build settings ứng với scheme/configuration cụ thể.
xcodebuild \
  -project FieldInspection.xcodeproj \
  -scheme FieldInspection-Dev \
  -configuration Debug \
  -showBuildSettings
~~~

Tên project/scheme trong ví dụ phải được thay bằng giá trị thật. Trong output, các khóa hữu ích gồm **PRODUCT_BUNDLE_IDENTIFIER**, **CODE_SIGN_ENTITLEMENTS**, **DEVELOPMENT_TEAM**, **CODE_SIGN_STYLE**, **SDKROOT** và **IPHONEOS_DEPLOYMENT_TARGET** khi có mặt.

Không tự kết luận sai chỉ vì một khóa không xuất hiện: cách cấu hình có thể khác giữa Xcode project, Swift Package và các loại target.

### 14.2. Kiểm tra tệp entitlements nguồn

Tệp **.entitlements** là plist. Có thể xem bằng property list editor của Xcode hoặc kiểm tra từ terminal:

~~~bash
# Đường dẫn là ví dụ; thay bằng file entitlements thật của target.
plutil -lint FieldInspectionApp.entitlements
plutil -p FieldInspectionApp.entitlements
~~~

Những lệnh này kiểm tra **cú pháp và nội dung file nguồn**, không chứng minh entitlement đã được cấp trong chữ ký cuối.

### 14.3. Kiểm tra sản phẩm đã ký

Đối với bản app được ký trên macOS, có thể sử dụng công cụ code signing:

~~~bash
# Thay bằng đường dẫn .app thật được build cho mục tiêu ký phù hợp.
codesign -d --entitlements :- path/to/FieldInspection.app

# Xem thông tin chữ ký ở mức chẩn đoán:
codesign -dv --verbose=4 path/to/FieldInspection.app
~~~

Các tham số, cách biểu diễn output hoặc cách lưu entitlements có thể thay đổi theo phiên bản công cụ. Nếu bản build chứa app extension, cần kiểm tra **chính extension bundle** khi chẩn đoán capability của extension.

Một số gói build cho thiết bị có **embedded.mobileprovision**; khi tệp thực sự tồn tại và phù hợp, công cụ sau có thể giúp kiểm tra nội dung:

~~~bash
security cms -D -i path/to/FieldInspection.app/embedded.mobileprovision
~~~

**Không giả định mọi app chạy Simulator hoặc mọi kiểu phân phối đều chứa file provisioning ở đường dẫn này.** Không nên đăng công khai toàn bộ profile, danh tính và dữ liệu ký lấy từ máy của tổ chức.

### 14.4. Phân biệt cấu hình, ký và lỗi runtime

| Triệu chứng | Kiểm tra đầu tiên |
| --- | --- |
| Provisioning profile không hỗ trợ capability | App ID/Team được cấp, đúng capability, profile đã cập nhật |
| Entitlement trên bản ký thiếu | Chọn đúng target, cấu hình CODE_SIGN_ENTITLEMENTS, quá trình ký và build variant |
| App Groups dùng được trong app nhưng extension không đọc được | Entitlement + provisioning + group name của **cả hai** target |
| APNs đăng ký thất bại | Entitlement/môi trường ký, thiết bị, cấu hình APNs và callback lỗi |
| Push có token nhưng không thấy banner | Quyền notification lúc chạy, trạng thái thiết bị, payload và xử lý foreground |
| Universal Link mở Safari | Associated Domains, AASA, đường dẫn, xác minh domain và trạng thái cài app |
| Camera không mở được | Usage description, authorization và thiết bị có camera |
| Background task không chạy như kỳ vọng | Loại task, cấu hình BGTaskScheduler/Info.plist, điều kiện hệ thống và log |
| Build chạy Simulator nhưng bản thiết bị lỗi | Signing/provisioning của device, kiến trúc/thư viện native, capability thực |
| Release khác Debug | Scheme, configuration, entitlements, profile, bundle ID và API environment |

## 15. Tình huống thực hành: ứng dụng ghi phiếu hiện trường

### 15.1. Đề bài hệ thống

Giả sử nhóm làm ứng dụng iOS cho kỹ thuật viên. Yêu cầu:

1. Chụp ảnh thiết bị và lưu phiếu ngoại tuyến.
2. Gửi dữ liệu về backend khi có kết nối và cơ hội thực thi.
3. Nhận thông báo đẩy khi quản lý duyệt phiếu.
4. Mở phiếu từ một liên kết HTTPS trong email.
5. Share Extension có thể nhận tệp ảnh do người dùng chia sẻ và chuyển metadata cho app chính.

Không có yêu cầu dùng iCloud, HealthKit hay Bluetooth nền.

### 15.2. Bảng quyết định theo nhu cầu

| Nhu cầu | Target | Capability/entitlement | Info.plist/runtime/ngoại vi |
| --- | --- | --- | --- |
| Chụp ảnh | App chính | Không nhất thiết có entitlement riêng | NSCameraUsageDescription, yêu cầu quyền đúng API |
| Bản nháp offline | App chính | Thường không cần capability đặc biệt | SwiftData/Core Data/SQLite/tệp và chính sách bảo mật |
| Đồng bộ khi app vào nền | App chính | Đánh giá Background Modes/BackgroundTasks theo loại công việc | UIBackgroundModes hoặc BGTaskSchedulerPermittedIdentifiers khi API yêu cầu; OS quyết định lịch |
| Push duyệt phiếu | App chính | Push Notifications / aps-environment phù hợp | APNs backend, đăng ký token, notification authorization |
| Universal Link HTTPS | App chính | Associated Domains | AASA trên website, xử lý URL, kiểm tra quyền xem phiếu |
| Chia sẻ dữ liệu với extension | App và Share Extension | App Groups cho **cả hai** | Shared container, đồng bộ truy cập, giới hạn extension |
| Tính năng không dùng | Không target nào | Không bật | Không thêm quyền/metadata dư thừa |

### 15.3. Thiết kế luồng dữ liệu

~~~mermaid
flowchart TD
    UI["Màn hình SwiftUI/UIViewController"] --> USE["Use case: lưu phiếu"]
    USE --> STORE["Database và tệp riêng app"]
    USE --> QUEUE["Outbox ID thao tác"]
    QUEUE --> BG["Lịch nền / thực thi khi có cơ hội"]
    BG --> SVC["Backend xác nhận"]
    SVC --> STORE
    SVC --> PUSH["APNs"]
    PUSH --> UI
    WEB["Liên kết HTTPS + AASA"] --> UI
    SHARE["Share Extension"] --> GROUP["App Group container"]
    GROUP --> USE
~~~

**Vấn đề về an toàn dữ liệu:** entitlement không bảo đảm việc ghi phiếu và outbox thành công. Chỉ thông báo “Đã lưu trên thiết bị” sau khi kho bền vững ghi thành công; chỉ thông báo “Đã đồng bộ” khi backend xác nhận. Cần mã idempotency cho thao tác gửi để tránh trùng khi phản hồi mạng bị mất.

**Vấn đề extension:** App Group không tự khóa file hoặc giải quyết hai tiến trình cùng sửa database. Cần chọn cơ chế ghi/đọc nhất quán và xử lý extension bị hệ điều hành kết thúc giữa chừng.

### 15.4. Tiêu chí nghiệm thu mẫu

| Mã | Điều kiện | Tiêu chí PASS |
| --- | --- | --- |
| TC-01 | Lần đầu vào màn hình chụp ảnh | Giải thích mục đích đúng; cấp/từ chối quyền đều có luồng UI |
| TC-02 | Chụp ảnh khi không có Internet | Ảnh và phiếu được lưu bền vững, không báo đã sync |
| TC-03 | App bị hệ điều hành kết thúc sau khi lưu | Mở lại thấy bản nháp và hàng đợi |
| TC-04 | APNs token hợp lệ nhưng người dùng tắt hiển thị alert | Không giả định banner chắc chắn xuất hiện; chức năng nghiệp vụ vẫn nhất quán |
| TC-05 | Nhấn Universal Link phiếu không có quyền xem | App không để lộ dữ liệu và có phản hồi phù hợp |
| TC-06 | Share Extension gửi ảnh vào nhóm | App đọc được dữ liệu được phép; không phải truy cập trực tiếp sandbox extension |
| TC-07 | Extension thiếu App Group entitlement | Test phát hiện và báo lỗi đúng thay vì im lặng mất dữ liệu |
| TC-08 | Scheduler trì hoãn việc đồng bộ | Outbox còn nguyên; UI không cam kết gửi đúng thời điểm |
| TC-09 | Server đã lưu nhưng client mất phản hồi | Thử lại với cùng mã thao tác, không tạo phiếu trùng |
| TC-10 | Bản build phân phối cho thiết bị | Signing/profile/entitlements của từng target khớp và tính năng hoạt động phù hợp |

## 16. Kiểm thử trên Simulator, thiết bị thật và bản phân phối

### 16.1. Không dùng một loại môi trường thay toàn bộ

| Môi trường | Có ích để kiểm tra | Giới hạn |
| --- | --- | --- |
| **Unit test/Xcode previews** | Quy tắc nghiệp vụ, trạng thái UI, logic mô phỏng capability/lỗi | Không kiểm tra đầy đủ chữ ký và API thiết bị |
| **iOS Simulator** | Điều hướng, layout, một số permission, Universal Link theo điều kiện mô phỏng, một số API được hỗ trợ | Không đại diện đầy đủ phần cứng, APNs production, scheduler/pin trên điện thoại thật |
| **iPhone/iPad development** | Khả năng ký thực, quyền, camera, thông báo, một số background behaviors | Môi trường development chưa đại diện toàn bộ kênh phân phối |
| **TestFlight/bản phân phối hợp lệ** | Signing theo quy trình phân phối, APNs/environment và hồi quy build | Cần dữ liệu kiểm thử phù hợp, không dùng tài khoản người dùng thật ngoài chính sách |

Một entitlement chạy được trên Simulator không phải bằng chứng profile phân phối đã đúng. Khi dùng camera, microphone, xử lý nền hoặc APNs, nên có thiết bị thật trong kế hoạch test.

### 16.2. Bộ ca chẩn đoán ranh giới quyền

- Đã bật capability nhưng đổi sang Team không có quyền: build/signing phải báo lỗi có thể hiểu được.
- App có App Group nhưng extension thiếu entitlement: phải phát hiện trường hợp không truy cập shared container.
- Bật Push Notifications nhưng chưa có backend APNs: app không thể tự gửi push end-to-end chỉ từ checkbox trong Xcode.
- Người dùng từ chối notification authorization: không hiện thành công “đã bật thông báo”.
- Universal Link trùng domain nhưng không khớp path/AASA: hệ thống có thể mở website.
- Camera usage string đúng nhưng quyền bị thu hồi: UI phải xử lý, không crash.
- App chuyển nền rồi bị suspend: hàng đợi vẫn ở nơi lưu bền vững; không giả định worker chạy ngay.
- Chuyển từ bản development sang bản phân phối: kiểm tra lại bundle ID, profile, APNs environment, entitlements của extension.

## 17. Sai lầm thường gặp

**“Bật capability trong Xcode là có quyền ở mọi máy.”** Sai. Có thể cần App ID/Team được cấp, provisioning, chữ ký, dịch vụ backend, thiết bị phù hợp và quyền người dùng.

**“Capability nào cũng là một entitlement.”** Sai. Ví dụ Background Modes có thể cập nhật UIBackgroundModes trong Info.plist; phải xem yêu cầu thực của từng API.

**“Thêm khóa vào .entitlements là xong.”** Sai. Entitlement yêu cầu phải tương thích với quyền được cấp trong hệ thống ký và profile.

**“Target giống scheme.”** Sai. Target tạo sản phẩm; scheme lựa chọn hành động build/run/test/archive và configuration.

**“Một profile cho app chính sẽ tự bao phủ extension.”** Sai. Extension có bundle ID và các yêu cầu ký riêng; phải kiểm tra từng target.

**“Có entitlement Push Notifications là iOS chắc chắn hiển thị banner.”** Sai. Authorization, payload, trạng thái ứng dụng và thiết bị đều ảnh hưởng.

**“Associated Domains mở mọi URL của website ngay lập tức.”** Sai. AASA, loại liên kết, path, xác minh domain và hành vi hệ thống/người dùng quyết định kết quả.

**“App Groups tự đồng bộ dữ liệu và giải quyết xung đột.”** Sai. Nó cung cấp phạm vi lưu trữ dùng chung; code phải bảo đảm tính nhất quán.

**“Bật iCloud sẽ tự đồng bộ database offline.”** Sai. CloudKit và các tích hợp đồng bộ yêu cầu thiết kế dữ liệu, tài khoản và xung đột riêng.

**“Có Background Modes nghĩa là chạy task lúc nào cũng được.”** Sai. iOS quản lý điều kiện nền, thời điểm chạy và giới hạn tài nguyên.

**“Usage description trong Info.plist bằng việc người dùng đã đồng ý.”** Sai. Người dùng vẫn có thể từ chối quyền runtime và cần được tôn trọng.

**“Chạy được trên Simulator thì phát hành sẽ được.”** Sai. Signing, provisioning, camera và hành vi thiết bị thật cần kiểm chứng riêng.

## 18. Bài tập tự kiểm tra

### Bài tập 1 — Chọn capability đúng nhu cầu

Ứng dụng có biểu mẫu offline, chụp ảnh, nhận push, Universal Links và Share Extension để lưu ảnh. Xác định từng target cần capability nào, cấu hình Info.plist/runtime nào và dịch vụ bên ngoài nào. Hãy chỉ ra ít nhất hai chức năng **không cần bật entitlement đặc biệt** chỉ để chạy ở mức cơ bản.

### Bài tập 2 — Tìm lỗi ký

App chính dùng Bundle ID com.example.fieldinspection, Share Extension dùng com.example.fieldinspection.share. App chính có App Group nhưng extension bị lỗi đọc shared container. Nêu quy trình kiểm tra signing/capability, App ID, group identifier, profile và dữ liệu đã được ghi ở đâu.

### Bài tập 3 — APNs và notification authorization

Ứng dụng có Push Notifications capability, lấy được token và backend đã gửi qua APNs đúng môi trường, nhưng người dùng không thấy banner. Liệt kê các điều kiện cần kiểm tra trước khi kết luận entitlement sai. Tại sao token và quyền hiển thị cảnh báo là hai khái niệm khác nhau?

### Bài tập 4 — Universal Links

Website có URL cho phiếu kiểm tra, app đã bật Associated Domains nhưng khi nhấn liên kết chỉ mở website. Phác thảo cách kiểm tra entitlement, tên miền, HTTPS, AASA, đường dẫn, bản cài và xử lý URL. Khi app mở được phiếu, cần kiểm tra quyền truy cập thế nào?

### Bài tập 5 — Đồng bộ nền và dữ liệu

Nhân viên lưu phiếu ngoại tuyến; iOS không thực hiện BGTaskScheduler vào thời điểm dự kiến, sau đó app được mở lại. Hãy mô tả trạng thái UI hợp lệ, cách outbox lưu dữ liệu và khi nào mới được coi là đã đồng bộ. Bật Background Modes có bảo đảm scheduler chạy ngay không?

### Bài tập 6 — Phân biệt target và configuration

Một nhóm muốn cài bản thử nghiệm và production song song, đồng thời phát hành Share Extension. Hãy đề xuất số bundle ID, cách tổ chức scheme/build configuration hoặc target, và những mục cần kiểm tra riêng cho từng sản phẩm. Việc chỉ đổi endpoint trong Debug/Release có đủ để cài hai app cùng lúc không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Phiếu offline thường chỉ cần database/tệp trong sandbox, camera cần API + usage description và xin quyền khi cần. Push cần capability/APS, APNs backend, token và quyền thông báo tương ứng. Universal Links cần Associated Domains + AASA. App chính và extension cùng cần App Group khi dùng shared container.

**Bài 2:** Kiểm tra bundle ID và Team của cả hai target, capability App Groups và tên nhóm giống nhau, App ID/profile/signature chứa entitlement đúng. Sau đó kiểm tra code có thật sự ghi vào shared container hay vẫn nằm trong sandbox riêng.

**Bài 3:** Kiểm tra notification authorization, cài đặt người dùng, Focus và trạng thái foreground, cách xử lý UNUserNotificationCenterDelegate, loại payload, môi trường/nhận token và kết quả APNs. Token không phải bằng chứng quyền hiển thị alert đã được cấp.

**Bài 4:** Kiểm tra entitlement applinks đúng domain, website HTTPS và AASA, Team/App ID, đường dẫn được cho phép, trạng thái xác minh/cài app và cách app nhận liên kết. Backend phải xác thực người dùng có quyền xem phiếu; ID trong URL không phải quyền truy cập.

**Bài 5:** UI hiển thị Đã lưu trên thiết bị/Chờ đồng bộ; outbox và tệp được ghi bền vững trước khi thông báo lưu. Chờ cơ hội chạy, retry với cùng mã thao tác; chỉ chuyển Đã đồng bộ sau server xác nhận. Background Modes không bảo đảm thời điểm thực hiện.

**Bài 6:** Hai app cài song song cần hai bundle ID; extension có bundle ID riêng (thường là thành phần con theo thiết kế bundle), và cần cấu hình profile/capability tương ứng. Có thể dùng nhiều target hoặc cấu hình để tạo bundle ID khác nhau, nhưng chỉ đổi endpoint mà giữ cùng bundle ID thì hệ thống không xem là hai app riêng.

</details>

## Tổng kết

Trong iOS, **target** quy định sản phẩm nào được build; **scheme/build configuration** quyết định cách xây dựng và kiểm thử; **capability** hỗ trợ khai báo những khả năng cần tích hợp; **entitlement** thể hiện quyền đặc biệt trong chữ ký khi áp dụng; còn **Info.plist, runtime authorization, App ID và provisioning profile** giữ những vai trò độc lập. Bắt đầu từ nhu cầu sản phẩm, chọn đúng target, chỉ cấp quyền tối thiểu, kiểm tra chữ ký và điều kiện bên ngoài, rồi thử trên Simulator lẫn thiết bị thật. Nhờ phân biệt rõ các tầng, ứng dụng di động có thể sử dụng APNs, App Groups, Universal Links, dữ liệu ngoại tuyến và công việc nền an toàn mà không nhầm **cấu hình đã bật** với **khả năng đã được hệ thống và người dùng cho phép trong thực tế**.
