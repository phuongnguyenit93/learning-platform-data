# App bundle, sandbox, container dữ liệu và resource

> **Chương:** Nền tảng iOS  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **app bundle (.app)**, **gói phân phối (.ipa)**, **sandbox**, **data container** và **resource bundle** trong một ứng dụng iOS.
2. Giải thích vì sao mã, tài nguyên đóng gói thường chỉ được **đọc** khi ứng dụng chạy, còn dữ liệu người dùng phải được ghi vào nơi có quyền thích hợp.
3. Chọn đúng **Documents**, **Library/Application Support**, **Library/Caches**, **tmp** hoặc cơ chế chuyên biệt như **UserDefaults**, **Keychain**, cơ sở dữ liệu và App Groups.
4. Truy cập resource và vị trí lưu bằng **Bundle**, **FileManager** và **URL** thay vì ghi cứng đường dẫn chứa UUID.
5. Thiết kế lưu/đọc một bản nháp ngoại tuyến bằng Swift, xử lý lỗi và phân biệt trạng thái **đã lưu trên thiết bị** với **đã đồng bộ lên máy chủ**.
6. Nhận diện các hạn chế sandbox, quyền truy cập tài liệu ngoài app, File Provider, App Groups, Data Protection và chính sách sao lưu.
7. Kiểm tra cấu trúc bundle/container và các trường hợp nâng cấp, khởi động lại, thiếu dung lượng, xóa cache hoặc cài lại ứng dụng.

## 1. Tại sao iOS tách ứng dụng và dữ liệu?

Khi người dùng cài ứng dụng, iOS cần hai nhóm tài nguyên với vòng đời khác nhau:

- **Chương trình và nội dung đóng gói:** mã thực thi, ảnh, font, giao diện, cấu hình, bản dịch và tài nguyên được đưa vào bản build.
- **Dữ liệu được tạo ra khi chạy:** phiếu bảo trì, tệp nhân viên chọn, cơ sở dữ liệu offline, ảnh vừa chụp, tùy chọn và cache.

Nếu chương trình có thể ghi trực tiếp vào chính gói đã được ký, thao tác này có thể làm mất tính toàn vẹn của ứng dụng. Nếu mọi dữ liệu đều nằm trong gói, người dùng sẽ mất bản nháp mỗi khi cập nhật ứng dụng. Vì thế, iOS áp dụng mô hình **app bundle tách khỏi data container**, đặt dưới các quy tắc sandbox.

**Tình huống xuyên suốt:** Một ứng dụng bảo trì trên iPhone có logo và tài liệu hướng dẫn mẫu đi cùng bản cài đặt. Nhân viên nhập phiếu, có thể đính kèm ảnh và lưu khi không có mạng. Logo/hướng dẫn là **resource trong bundle**; phiếu và ảnh mới là **dữ liệu runtime** cần ghi vào nơi phù hợp trong container. Khi được phép, tác vụ nền có thể đồng bộ bản nháp về server.

### Các thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **App bundle** | Thư mục ứng dụng được đóng gói với cấu trúc mà hệ điều hành nhận diện; chứa phần mềm và resources | **MaintenanceApp.app** |
| **IPA** | Dạng gói phân phối/cài đặt ứng dụng iOS trong một số quy trình; thường chứa app bundle trong **Payload** | **MaintenanceApp.ipa** |
| **Resource** | Dữ liệu tĩnh được đưa vào bản build | Ảnh, JSON mẫu, font, chuỗi bản địa hóa |
| **Sandbox** | Tập quy tắc hệ thống hạn chế nơi app có thể đọc/ghi và năng lực app được dùng | Không được tự ý đọc Documents của app khác |
| **Data container** | Không gian dữ liệu dành cho app, được hệ thống cấp quyền sử dụng | Documents, Library, tmp |
| **App Group container** | Vùng chia sẻ được cấp phép cho các app/extension cùng nhóm | Dữ liệu chung giữa app và widget extension |
| **Keychain** | Dịch vụ bảo mật cho dữ liệu bí mật nhỏ và thông tin xác thực | Token, khóa hoặc credential phù hợp |
| **File Provider / document picker** | Cách truy cập tài liệu do người dùng chọn từ nguồn khác theo quyền được trao | Chọn PDF từ Files |

**Ghi nhớ:** Bundle là **thành phẩm của quá trình build**; data container là **vùng lưu dữ liệu trong lúc chạy**; sandbox là **ranh giới quyền truy cập**. Chúng có quan hệ chặt chẽ nhưng không phải cùng một khái niệm.

## 2. App bundle: cấu trúc của ứng dụng sau khi build

Trong dự án Xcode, một app target có thể tạo ra một sản phẩm dạng **.app**. Trên iOS, bundle này có thư mục gốc chứa executable cùng các file do build system đưa vào.

Ví dụ mang tính **minh họa**:

~~~text
MaintenanceApp.app/
├── MaintenanceApp             # executable
├── Info.plist                 # metadata của bundle
├── Assets.car                 # nội dung đã biên dịch từ asset catalog (nếu có)
├── Base.lproj/                # một số resource giao diện/bản địa hóa (tùy project)
├── vi.lproj/                  # các resource tiếng Việt (nếu build tạo)
├── en.lproj/                  # các resource tiếng Anh (nếu build tạo)
├── guide.txt                  # resource được copy vào app bundle
├── Frameworks/                # framework nhúng nếu có
├── PlugIns/                   # app extension nếu có
└── _CodeSignature/            # thông tin chữ ký trong một số dạng sản phẩm
~~~

Không phải mọi **.app** đều có tất cả các thư mục trên. Cấu trúc thực tế phụ thuộc loại target, phiên bản Xcode, cách liên kết framework, resource, bản địa hóa và phương thức đóng gói. Một số thành phần khác có thể xuất hiện trong bản development, archive hoặc distribution.

### 2.1. Executable và resources có vòng đời khác nhau

- **Executable** chứa phần mã máy được biên dịch cho đích phù hợp.
- **Frameworks** có thể chứa thư viện và code được nhúng theo cấu hình.
- **Resources** chứa dữ liệu phục vụ UI hoặc tính năng: ảnh, font, file âm thanh, dữ liệu mẫu, chuỗi bản địa hóa...
- **Info.plist** mô tả metadata mà hệ điều hành và một số API cần.

Khi cập nhật ứng dụng, hệ thống có thể thay bundle bằng phiên bản mới. **Không viết dữ liệu người dùng vào bundle** với kỳ vọng nó sẽ tồn tại qua cập nhật hoặc được phép sửa.

### 2.2. IPA và .app có gì khác?

IPA thường là một tệp lưu trữ có cấu trúc chứa app bundle, chẳng hạn:

~~~text
MaintenanceApp.ipa
└── Payload/
    └── MaintenanceApp.app/
        ├── MaintenanceApp
        ├── Info.plist
        └── ...
~~~

Tệp **.ipa** không phải nơi chạy trực tiếp trong code Swift. Khi ứng dụng thực thi, **Bundle.main** đại diện cho bundle chính đã cài trong môi trường ứng dụng.

Một **.xcarchive** do Xcode tạo khi Archive là sản phẩm phục vụ quy trình lưu trữ, ký và phân phối; nó không đồng nhất với một tệp IPA, dù có thể được dùng để xuất gói phân phối tùy workflow.

### 2.3. Code signing và tính toàn vẹn

Mã và các nội dung phù hợp trong app bundle thuộc phạm vi kiểm tra chữ ký/cấu trúc tin cậy của nền tảng. Sửa nội dung app bundle đã đóng gói có thể làm mất khả năng xác minh hoặc chạy ứng dụng.

**Quy tắc vận hành:** xem app bundle như **nội dung chỉ đọc khi chạy**. Đây là cách tiếp cận đúng cho iOS app thông thường, ngay cả khi một số môi trường thử nghiệm biểu hiện khác biệt ở cấp hệ thống file.

Việc ký và provisioning có quan hệ với team, certificate, identifier, entitlements và quy trình phát hành. Chúng không biến thư mục bundle thành nơi lưu dữ liệu ghi được.

## 3. Info.plist: metadata, không phải kho cấu hình bí mật

**Info.plist** cung cấp metadata để hệ thống biết ứng dụng là gì và các đặc tính cần thiết. Tùy cách tạo project và phiên bản Xcode, một số key có thể do build settings tạo ra thay vì luôn có file Info.plist nguồn riêng mà developer sửa trực tiếp.

Các key thường gặp:

| Key/nhóm | Mục đích |
|---|---|
| **CFBundleIdentifier** | Bundle identifier dùng nhận diện ứng dụng |
| **CFBundleShortVersionString** | Phiên bản hiển thị cho người dùng |
| **CFBundleVersion** | Build/version number nội bộ theo cách dùng của hệ sinh thái |
| **CFBundleDisplayName** | Tên hiển thị của ứng dụng khi được cấu hình |
| **UIRequiredDeviceCapabilities** | Mô tả yêu cầu năng lực thiết bị nếu sử dụng |
| **NSCameraUsageDescription** | Giải thích lý do truy cập camera khi app dùng API cần quyền tương ứng |
| Các usage-description khác | Giải thích việc dùng quyền/tài nguyên hệ thống theo API áp dụng |

Ví dụ đọc metadata:

~~~swift
import Foundation

let bundleID = Bundle.main.bundleIdentifier ?? "Không có Bundle ID"
let shortVersion = Bundle.main.object(
    forInfoDictionaryKey: "CFBundleShortVersionString"
) as? String ?? "Chưa xác định"
let buildNumber = Bundle.main.object(
    forInfoDictionaryKey: "CFBundleVersion"
) as? String ?? "Chưa xác định"

print("Bundle: \(bundleID)")
print("Version: \(shortVersion) (\(buildNumber))")
~~~

Đây là đoạn mã Swift minh họa truy cập bundle của app đang chạy; giá trị cụ thể phụ thuộc bản build.

### 3.1. Không bỏ token hoặc mật khẩu bí mật vào Info.plist

Dữ liệu đi cùng ứng dụng có thể bị đọc/trích xuất từ gói phát hành. Vì vậy:

- **Không nhúng** mật khẩu admin, private key hoặc token đặc quyền dài hạn vào Info.plist.
- Không coi file JSON nằm trong bundle là bí mật chỉ vì không hiển thị trong UI.
- Các giá trị như tên miền API hoặc public identifier có thể là cấu hình phân phối, nhưng backend vẫn phải xác thực và phân quyền.
- Credential thật cần được cấp và lưu bằng cơ chế phù hợp, ví dụ Keychain cho dữ liệu bí mật trên thiết bị, hệ thống bí mật riêng ở CI và phía server.

### 3.2. Privacy usage descriptions và entitlements là các tầng khác nhau

**Usage description** mô tả lý do ứng dụng yêu cầu quyền; **entitlement** mô tả năng lực/đặc quyền do hệ thống signing và provisioning cho phép. Có usage-description trong Info.plist không đồng nghĩa app đã được cấp một capability đặc biệt, và có entitlement không có nghĩa người dùng đã đồng ý cho sử dụng camera/vị trí.

Trên những phiên bản iOS và quy định phát hành tương ứng, dự án còn có thể cần **privacy manifest (PrivacyInfo.xcprivacy)** hoặc khai báo bổ sung từ thư viện/SDK. Cần kiểm tra chính sách hiện hành đối với loại API và bản phát hành thực tế; không đoán rằng mọi app đều có cùng bộ khai báo.

## 4. Resource: đưa dữ liệu tĩnh vào bản cài đặt

**Resource** là tài nguyên ứng dụng cần có sẵn mà không phải tải về mạng, chẳng hạn:

- Logo, biểu tượng trạng thái, ảnh minh họa.
- Font đã được cấp phép sử dụng và cấu hình phù hợp.
- Chuỗi giao diện, bản dịch, thông tin trợ năng.
- File JSON mẫu không chứa thông tin nhạy cảm.
- Tệp âm thanh, video hướng dẫn ngắn hoặc tài liệu tĩnh nếu hợp lý.
- Resource trong framework, Swift package hoặc extension.

### 4.1. File resource và asset catalog khác nhau

| Loại | Ví dụ | Cách truy cập điển hình |
|---|---|---|
| File được copy vào bundle | **guide.txt**, **sample.json**, **manual.pdf** | **Bundle.main.url(forResource:withExtension:)** |
| Ảnh trong **Assets.xcassets** | **StatusIllustration**, **AppIcon** | **Image("StatusIllustration")**, **UIImage(named:)** |
| Màu trong asset catalog | **AccentColor**, **StatusPending** | **Color("StatusPending")**, UIColor tương ứng |
| Chuỗi bản địa hóa | String Catalog, Localizable strings | **String(localized:)**, SwiftUI Text với key phù hợp |
| Resource của Swift package | File trong target package đã khai báo resources | **Bundle.module** (trong mã target Swift package) |
| Resource của framework riêng | Ảnh/file đi với framework hoặc bundle được phát hành kèm | Bundle của framework/resource theo cấu hình đóng gói |

**Không mặc định file ảnh trong asset catalog sẽ nằm dưới dạng nguyên bản dễ truy cập bằng đường dẫn trực tiếp.** Nhiều tài nguyên asset catalog được biên dịch, ví dụ vào **Assets.car**; hãy dùng API tải ảnh/màu theo tên asset thay vì đoán đường dẫn ảnh trong .app.

### 4.2. Thêm file vào Xcode đúng cách

Đối với tệp **guide.txt**:

1. Chuẩn bị một file UTF-8 chứa hướng dẫn hoặc nội dung mẫu, không chứa bí mật.
2. Thêm file vào project Xcode và đảm bảo **target membership** của app đúng.
3. Xác minh build phase **Copy Bundle Resources** (hoặc cấu hình build tương ứng) bao gồm resource.
4. Build app, kiểm tra bằng **Bundle.main**.
5. Nếu cần giữ cấu trúc thư mục thực tế, phân biệt **group trong Xcode** (tổ chức project) với **folder reference/resource directory** được copy khi build.

Một file có mặt trong Project Navigator **chưa chắc** được đóng gói vào app target. Lỗi “resource not found” thường bắt nguồn từ target membership, tên file, chữ hoa/thường hoặc cách thư mục được đưa vào bundle.

### 4.3. Không thay resource đóng gói để lưu thay đổi người dùng

Ví dụ app có **settings-default.json** trong bundle. Khi người dùng chọn ngôn ngữ hoặc thay quy tắc thông báo:

- Dùng bundle để **đọc giá trị khởi tạo**.
- Ghi lựa chọn mới vào **UserDefaults** hoặc kho dữ liệu thích hợp.
- Khi khởi chạy, lấy giá trị đã lưu nếu tồn tại, rồi dùng mặc định từ bundle nếu cần.

Không gọi **write(to:)** lên URL của file JSON nằm trong bundle rồi kỳ vọng thành công trên thiết bị iOS.

### 4.4. Resource được bản địa hóa

Ứng dụng có thể đưa nhiều bản dịch/ảnh tương ứng locale vào resource. Xcode hỗ trợ String Catalog và những cách tổ chức localization khác. Khi truy cập bằng API localization, hệ thống chọn bản dịch phù hợp theo cấu hình/khả năng.

Một ví dụ khi ứng dụng đã khai báo key **save_local_draft** trong tài nguyên bản địa hóa:

~~~swift
import Foundation

let title = String(localized: "save_local_draft")
~~~

Nếu key chưa được cung cấp bản dịch, có thể rơi về giá trị mặc định hoặc chính key tùy cách tổ chức resource. Việc chỉ tạo code trên không tự sinh bản dịch tiếng Việt/tiếng Anh.

Hãy kiểm thử **dấu tiếng Việt**, chuỗi dài và cỡ chữ lớn; bản dịch là resource nhưng chất lượng hiển thị là trách nhiệm của giao diện.

## 5. Sandbox iOS: ranh giới quyền truy cập

**Sandbox** giới hạn khả năng ứng dụng truy cập file và một số tài nguyên hệ thống. Mỗi ứng dụng thông thường có **vùng dữ liệu riêng**, không thể tự do đọc/ghi data container của ứng dụng khác chỉ vì biết đường dẫn.

Sơ đồ khái niệm:

~~~mermaid
flowchart TB
    OS["iOS và các dịch vụ hệ thống"]
    subgraph AppA["Ứng dụng A: app sandbox"]
        AB["App bundle A: tài nguyên chỉ đọc"]
        AD["Data container A: Documents / Library / tmp"]
    end
    subgraph AppB["Ứng dụng B: app sandbox"]
        BB["App bundle B"]
        BD["Data container B"]
    end
    OS --> AppA
    OS --> AppB
    AD -. "Không truy cập tùy ý" .-> BD
    AD --> SHARE["Tài liệu do người dùng chọn / App Group được cấp quyền"]
    BD --> SHARE
~~~

**Điểm mấu chốt:** có API được hệ điều hành cho phép để chuyển/chia sẻ dữ liệu; không vì thế mà sandbox biến mất.

### 5.1. Những vùng có thể truy cập theo quyền được cấp

- **Bundle chính** và resource bundle của ứng dụng: đọc nội dung đóng gói.
- **Data container của app**: đọc/ghi trong phạm vi chính sách và quyền của process.
- **App Group container**: khi app và extension có entitlement phù hợp cùng nhóm.
- **Tài liệu người dùng chọn** qua file/document picker hoặc File Provider: truy cập theo phạm vi và thời hạn quyền do API trao.
- **Thư viện ảnh/camera/contacts/vị trí**: qua API hệ thống và quyền riêng tư tương ứng, không phải đường tắt vào file của app khác.
- **Keychain**: qua API Keychain Services, với phạm vi truy cập/entitlement thích hợp.

Đừng suy rằng **UIDocumentPicker** cho phép quét cả filesystem hoặc mọi tệp của app khác. Nó cho phép truy cập **tài liệu cụ thể** trong bối cảnh người dùng và API xác thực.

### 5.2. Container không có đường dẫn cố định

Trên thiết bị/simulator, đường dẫn có thể chứa UUID và thay đổi khi cài, cập nhật hoặc bố trí lại dữ liệu. Cấu trúc đường dẫn kiểu:

~~~text
.../Containers/Bundle/Application/<UUID>/MaintenanceApp.app
.../Containers/Data/Application/<UUID>/Documents/
.../Containers/Data/Application/<UUID>/Library/
.../Containers/Data/Application/<UUID>/tmp/
~~~

chỉ dùng để **hiểu cấu trúc**, không phải một API hay đường dẫn phải tự tạo. Giá trị UUID và prefix tùy môi trường, phiên bản OS và thiết bị. **Không lưu đường dẫn tuyệt đối này vào database như một định danh file bền vững.** Hãy sử dụng FileManager để tìm đúng thư mục và lưu **tên file hoặc đường dẫn tương đối** cho dữ liệu nội bộ.

## 6. Data container: chọn đúng nơi lưu

Dưới data container thông thường, ứng dụng có thể làm việc với những thư mục tiêu chuẩn.

| Vị trí | Nên chứa | Đặc tính cần nhớ |
|---|---|---|
| **Documents/** | Tài liệu người dùng tạo hoặc có ý nghĩa rõ với người dùng, cần giữ lâu | Dữ liệu quan trọng; thường thuộc phạm vi backup theo chính sách |
| **Library/Application Support/** | Dữ liệu hỗ trợ hoạt động của app, bản nháp nội bộ, file database, nội dung offline không hiển thị như tài liệu người dùng | Dữ liệu cần bền vững; không nên bị xóa như cache |
| **Library/Caches/** | Ảnh tải về có thể lấy lại, phản hồi mạng đã cache, thumbnail có thể tái tạo | Có thể bị hệ thống xóa khi cần dung lượng; không dùng làm nguồn duy nhất |
| **tmp/** | File trung gian ngắn hạn, ảnh xuất tạm trước khi upload, dữ liệu có thể tạo lại | Có thể bị dọn dẹp; không đảm bảo còn sau khi app không hoạt động |
| **Library/Preferences/** | Vùng dùng bởi cơ chế cấu hình sở thích, ví dụ UserDefaults | Không nên tự coi đây là thư mục để tùy tiện thay file preferences do framework quản lý |

### 6.1. Quy tắc lựa chọn theo dữ liệu

~~~mermaid
flowchart TD
    A["Có dữ liệu muốn lưu?"] --> B{"Có phải credential/bí mật nhạy cảm?"}
    B -->|"Có"| K["Cân nhắc Keychain"]
    B -->|"Không"| C{"Chỉ là tuỳ chọn nhỏ?"}
    C -->|"Có"| U["UserDefaults"]
    C -->|"Không"| D{"Người dùng cần quản lý tài liệu này?"}
    D -->|"Có"| DOC["Documents / API Documents phù hợp"]
    D -->|"Không"| E{"Có thể tái tạo hoặc tải lại an toàn?"}
    E -->|"Có"| F{"Chỉ tồn tại rất ngắn?"}
    F -->|"Có"| TMP["tmp"]
    F -->|"Không"| CACHE["Library/Caches"]
    E -->|"Không"| APP["Application Support / database"]
~~~

Đây là **cây quyết định hướng dẫn**, không thay thế việc xem kích thước dữ liệu, quyền riêng tư, chính sách backup, khả năng đồng bộ và mô hình truy cập đồng thời.

### 6.2. Documents hay Application Support?

**Documents** phù hợp cho những tài liệu mang ý nghĩa người dùng cần quản lý/xuất/chia sẻ. **Application Support** phù hợp cho dữ liệu vận hành app mà người dùng không cần thấy dưới dạng file riêng, ví dụ database, hàng đợi offline và file cấu hình nội bộ.

Một bản nháp phiếu bảo trì dùng riêng trong app thường nên nằm trong **Application Support/database**. Nếu app có chức năng xuất **biên bản PDF** để người dùng lưu, chỉnh sửa hoặc chia sẻ như tài liệu, **Documents** hoặc luồng chọn vị trí lưu qua document picker có thể hợp lý hơn.

Việc đặt file vào Documents **không tự làm file hiển thị trong ứng dụng Files**. Khả năng chia sẻ/quản lý qua Files phụ thuộc cấu hình quyền, các key liên quan đến file sharing/document browser và API được sử dụng.

### 6.3. Caches và tmp là dữ liệu có thể mất

Nếu bản nháp chỉ đặt vào **Caches** hoặc **tmp**, hệ điều hành có thể dọn dữ liệu mà ứng dụng không điều khiển được. Đây là lỗi nguy hiểm cho ứng dụng ngoại tuyến: khi người dùng chưa đồng bộ phiếu, họ không thể chấp nhận việc cache bị dọn làm mất công việc.

Thay vì vậy:

- Bản nháp chưa đồng bộ → **Application Support/database**.
- Ảnh chụp **duy nhất** cần gửi sau → kho bền vững và quản lý dung lượng thích hợp.
- Thumbnail có thể dựng lại từ ảnh gốc → **Caches**.
- File tạm để nén ảnh trước khi gửi → **tmp**, xóa sau khi không dùng.
- Dữ liệu tải về có thể lấy lại nhưng người dùng chọn lưu offline lâu dài → cần cân nhắc lưu bền vững và cơ chế đồng bộ/xóa chủ động, **không** mặc định chọn Caches.

## 7. Dùng FileManager và URL: không hard-code đường dẫn

Các API nền tảng trả **URL** phù hợp với môi trường và sandbox hiện tại. Hãy làm việc bằng URL/file APIs thay vì ghép chuỗi bắt đầu bằng đường dẫn cố định.

### 7.1. Truy cập các thư mục tiêu chuẩn

~~~swift
import Foundation

let fileManager = FileManager.default

// URL thư mục Documents trong data container:
let documents = fileManager.urls(
    for: .documentDirectory,
    in: .userDomainMask
).first

// Application Support; yêu cầu tạo vị trí nếu phù hợp:
let appSupport = try fileManager.url(
    for: .applicationSupportDirectory,
    in: .userDomainMask,
    appropriateFor: nil,
    create: true
)

// Cache cho dữ liệu có thể tái tạo:
let caches = fileManager.urls(
    for: .cachesDirectory,
    in: .userDomainMask
).first

// File tạm:
let temporary = fileManager.temporaryDirectory
~~~

Đoạn trên minh họa API; các lời gọi trả optional nên khi dùng thực tế cần xử lý thiếu URL. Phần **try** đòi hỏi chạy trong hàm có **throws** hoặc **do/catch**; đây không phải toàn bộ một project độc lập.

Một cách an toàn là đóng gói đường dẫn vào repository hoặc một service:

~~~swift
import Foundation

struct AppPaths {
    private let fileManager = FileManager.default

    func draftDirectory() throws -> URL {
        let support = try fileManager.url(
            for: .applicationSupportDirectory,
            in: .userDomainMask,
            appropriateFor: nil,
            create: true
        )
        let directory = support.appendingPathComponent(
            "Drafts",
            isDirectory: true
        )
        try fileManager.createDirectory(
            at: directory,
            withIntermediateDirectories: true
        )
        return directory
    }
}
~~~

Không lưu **support.path** hoặc full **file://.../UUID** như giá trị cố định trong cấu hình app. Lưu **relative path/filename** và lấy base URL mới trong mỗi phiên khi cần.

### 7.2. Tại sao ưu tiên URL hơn String path?

- Các API file của Foundation nhận URL và cung cấp thao tác ghép thành phần chính xác hơn tự nối dấu slash.
- URL thể hiện rõ file URL và có thể mở rộng cho các cơ chế chọn tệp/tài liệu khác.
- Các API resource value hỗ trợ thuộc tính như trạng thái sao lưu, dung lượng, ngày sửa đổi.
- Không nên tự chuyển URL tài liệu bên ngoài thành một đường dẫn trong container app và cho rằng có quyền đọc vĩnh viễn.

## 8. Đọc resource từ main bundle

Giả sử project có file **guide.txt** được sao chép vào app bundle. Có thể đọc như sau:

~~~swift
import Foundation

enum GuideReadError: Error {
    case resourceMissing
}

func loadGuideText() throws -> String {
    guard let url = Bundle.main.url(
        forResource: "guide",
        withExtension: "txt"
    ) else {
        throw GuideReadError.resourceMissing
    }

    return try String(contentsOf: url, encoding: .utf8)
}
~~~

Sử dụng:

~~~swift
do {
    let text = try loadGuideText()
    print("Đọc được \(text.count) ký tự từ resource")
} catch {
    print("Không đọc được hướng dẫn đóng gói")
}
~~~

Hàm **loadGuideText()** ném lỗi nếu file không ở đúng bundle hoặc nội dung không đọc được bằng UTF-8. Nó không tải dữ liệu từ mạng và không tạo file mới.

**Chẩn đoán resourceMissing:**

1. Kiểm tra spelling và chữ hoa/thường của **guide.txt**.
2. Kiểm tra target membership và build phase sao chép resource.
3. Kiểm tra file có thực sự nằm ở gốc bundle hay trong subdirectory đã được copy.
4. Kiểm tra có nhiều bundle khác nhau trong app (framework/package/extension) hay không.
5. Không sửa bằng cách ghi tệp vào bundle khi app đang chạy.

### 8.1. Bundle.main, Bundle.module và bundle của framework

- **Bundle.main**: bundle của ứng dụng chứa executable chính đang chạy.
- **Bundle.module**: accessor được Swift Package Manager sinh cho target package có resources; **chỉ dùng trong phạm vi package/target thích hợp**.
- **Bundle(for: SomeClass.self)**: có thể dùng để tìm bundle liên quan một class trong những cấu trúc framework phù hợp; không được giả định mọi resource đều nằm ngay đó.
- **Resource bundle riêng**: có thể được tạo và truy cập qua bundle URL hoặc identifier theo cách build đã bố trí.

Một thư viện dùng chung cho Android/iOS hoặc một SDK nhúng không nên mặc định tài nguyên của nó luôn có mặt trong **Bundle.main**. Nếu project có extension, tài nguyên của extension cũng cần được đóng gói đúng target.

### 8.2. Đọc ảnh asset theo tên

Trong SwiftUI:

~~~swift
import SwiftUI

struct ResourceIllustration: View {
    var body: some View {
        Image("StatusIllustration")
            .resizable()
            .scaledToFit()
            .accessibilityLabel("Hình minh họa trạng thái phiếu")
    }
}
~~~

Để đoạn này hiển thị ảnh, cần có image set tên **StatusIllustration** thuộc target. Đối với ảnh chỉ trang trí, nên đặt accessibility phù hợp thay vì phát nhãn dư thừa.

**Không** dùng đường dẫn kiểu **Bundle.main.bundlePath + "/StatusIllustration.png"** để truy cập asset catalog; cách đóng gói ảnh không bảo đảm như vậy.

## 9. Ví dụ thực hành: lưu bản nháp bảo trì bằng Codable

Ta tạo ứng dụng mẫu giữ một bản nháp phiếu bảo trì trên thiết bị, hoàn toàn **không cần mạng**. Ví dụ sử dụng một file JSON trong **Library/Application Support**; ứng dụng lớn có nhiều bản ghi/tìm kiếm/giao dịch nên cân nhắc **SwiftData, Core Data hoặc SQLite** thay vì một file JSON duy nhất.

### 9.1. Data model

~~~swift
import Foundation

struct MaintenanceDraft: Codable {
    let deviceCode: String
    let note: String?
    let updatedAt: Date
    let schemaVersion: Int
}
~~~

**Codable** giúp mã hóa/giải mã dữ liệu theo định dạng JSON bằng **JSONEncoder/JSONDecoder**. Nó không tự lưu file, không tự thực hiện migration khi schema đổi và không xác nhận dữ liệu hợp lệ với nghiệp vụ.

### 9.2. Repository lưu local

~~~swift
import Foundation

struct DraftFileStore {
    private let fileManager = FileManager.default

    private func fileURL() throws -> URL {
        let support = try fileManager.url(
            for: .applicationSupportDirectory,
            in: .userDomainMask,
            appropriateFor: nil,
            create: true
        )

        try fileManager.createDirectory(
            at: support,
            withIntermediateDirectories: true
        )

        return support.appendingPathComponent(
            "maintenance-draft.json",
            isDirectory: false
        )
    }

    func save(_ draft: MaintenanceDraft) throws {
        let bytes = try JSONEncoder().encode(draft)
        let location = try fileURL()

        try bytes.write(to: location, options: .atomic)
    }

    func load() throws -> MaintenanceDraft? {
        let location = try fileURL()

        guard fileManager.fileExists(atPath: location.path) else {
            return nil
        }

        let bytes = try Data(contentsOf: location)
        return try JSONDecoder().decode(
            MaintenanceDraft.self,
            from: bytes
        )
    }
}
~~~

Các điểm cần hiểu:

1. **fileURL()** tìm thư mục Application Support trong **data container hiện tại**.
2. **createDirectory** bảo đảm thư mục hỗ trợ tồn tại khi thích hợp.
3. JSONEncoder tạo dữ liệu của model, **Data.write(.atomic)** ghi file qua cơ chế thay thế nguyên tử được hệ thống hỗ trợ cho tệp nhỏ.
4. **load()** phân biệt **chưa có file** (trả nil) với **có file nhưng không đọc/giải mã được** (ném lỗi).
5. **Một file JSON** chỉ phù hợp bài tập nhỏ; không tự giải quyết ghi đồng thời, migration phức tạp, giao dịch đa bản ghi hay xung đột đồng bộ.

**Giới hạn ví dụ:** bản nháp chưa được mã hóa ở tầng ứng dụng hoặc đồng bộ; bảo vệ file trên iOS có các cơ chế riêng cần chọn theo mô hình rủi ro. **.atomic** không thay cho cơ chế giao dịch nhiều file và cũng không bảo đảm mọi rủi ro mất điện, hỏng thiết bị hoặc thiếu dung lượng đều biến mất.

### 9.3. SwiftUI giao diện lưu và đọc

Giả sử project SwiftUI đã có app entry tạo bởi Xcode, ví dụ **WindowGroup { ContentView() }**. Có thể dùng:

~~~swift
import SwiftUI

struct ContentView: View {
    @State private var deviceCode = ""
    @State private var note = ""
    @State private var message = "Chưa lưu bản nháp"

    private let store = DraftFileStore()

    var body: some View {
        NavigationStack {
            Form {
                Section("Phiếu bảo trì") {
                    TextField("Mã thiết bị", text: $deviceCode)
                        .textInputAutocapitalization(.characters)

                    TextField("Ghi chú (tùy chọn)", text: $note)
                }

                Section("Lưu trữ") {
                    Button("Lưu trên thiết bị") {
                        saveDraft()
                    }

                    Button("Đọc bản nháp đã lưu") {
                        loadDraft()
                    }

                    Text(message)
                        .font(.footnote)
                }
            }
            .navigationTitle("Sandbox Lab")
        }
    }

    private func saveDraft() {
        let code = deviceCode.trimmingCharacters(
            in: .whitespacesAndNewlines
        )
        guard !code.isEmpty else {
            message = "Vui lòng nhập mã thiết bị"
            return
        }

        let cleanedNote = note.trimmingCharacters(
            in: .whitespacesAndNewlines
        )
        let draft = MaintenanceDraft(
            deviceCode: code,
            note: cleanedNote.isEmpty ? nil : cleanedNote,
            updatedAt: Date(),
            schemaVersion: 1
        )

        do {
            try store.save(draft)
            message = "Đã lưu trên thiết bị; chưa đồng bộ"
        } catch {
            message = "Không thể lưu bản nháp trên thiết bị"
        }
    }

    private func loadDraft() {
        do {
            guard let draft = try store.load() else {
                message = "Chưa có bản nháp"
                return
            }

            deviceCode = draft.deviceCode
            note = draft.note ?? ""
            message = "Đã đọc bản nháp từ bộ nhớ thiết bị"
        } catch {
            message = "Không thể đọc bản nháp đã lưu"
        }
    }
}
~~~

Mã sử dụng **DraftFileStore** và **MaintenanceDraft** ở cùng module. Project phải có cấu hình SwiftUI/iOS hỗ trợ NavigationStack và các API dùng trong ví dụ. Các hàm file I/O chạy trực tiếp từ event UI ở đây chỉ để minh họa **file rất nhỏ**; với ảnh, video, database lớn hoặc thao tác chậm cần chuyển công việc tốn thời gian ra khỏi luồng UI bằng kiến trúc concurrency thích hợp.

**Phân biệt trạng thái quan trọng:** sau khi **store.save** hoàn thành, app chỉ có thể thông báo **“Đã lưu trên thiết bị”**. Ví dụ không gửi server nên **không** được thông báo “Đã đồng bộ”.

### 9.4. Quy trình kiểm tra ví dụ

1. Chạy app trên **iOS Simulator**, nhập **EQ-001** và ghi chú **Đã kiểm tra nguồn**.
2. Bấm **Lưu trên thiết bị** và xác nhận thông điệp lưu local.
3. Thay nội dung trên màn hình thành giá trị khác mà **không lưu**.
4. Bấm **Đọc bản nháp đã lưu**; xác nhận **EQ-001** và ghi chú đã trở lại.
5. Đưa app ra nền rồi mở lại; thử đọc lại.
6. Dừng app, chạy lại trên cùng simulator mà **không gỡ app**, thử đọc lại file.
7. Chạy tương tự trên **iPhone thật**, kiểm tra lại sau khi khởi động lại app.
8. Thử mã rỗng: UI phải yêu cầu nhập, không báo lưu thành công.
9. Nếu có cách mô phỏng lỗi ghi/đọc trong môi trường test, xác nhận app hiển thị thông điệp lỗi thay vì im lặng.

**Không dùng** việc xóa app để kiểm tra “file phải còn”: dữ liệu container thường bị xóa khi gỡ ứng dụng, ngoại trừ những dịch vụ/nguồn dữ liệu có vòng đời riêng.

## 10. Lưu nhiều bản ghi: lúc nào cần database?

Một file JSON dễ hiểu nhưng không phù hợp khi có hàng nghìn phiếu hoặc nhiều tác vụ ghi cùng lúc.

| Nhu cầu | File JSON trong Application Support | Cơ sở dữ liệu cục bộ |
|---|---|---|
| Một bản nháp nhỏ | Hợp lý cho prototype | Có thể quá mức |
| Nhiều phiếu có lọc/tìm kiếm | Phải tự duyệt/ghi lại file | Có công cụ query và index thích hợp |
| Cập nhật nhiều trường/bảng có tính nguyên tử | Phải tự xử lý consistency | Có transaction theo hệ quản trị |
| Nhiều luồng/tác vụ truy cập | Dễ gặp race hoặc ghi đè | Có mô hình concurrency/transaction phù hợp |
| Đồng bộ và retry | Phải tự quản lý hàng đợi và trạng thái | Dễ biểu diễn operation queue bằng record có trạng thái |
| Migration schema | Tự xây cơ chế chuyển đổi | Có cơ chế migration tùy công nghệ |

**SwiftData**, **Core Data** hoặc SQLite (trực tiếp/qua thư viện) là các lựa chọn thường gặp; cần chọn dựa trên version iOS mục tiêu, kiến trúc, mô hình dữ liệu và mức kiểm soát cần có.

**Vị trí vật lý** của database vẫn cần tuân thủ sandbox và chính sách backup. Không vì dùng Core Data/SwiftData mà mặc định không phải quan tâm dữ liệu offline, tệp đính kèm, migration hoặc vòng đời ứng dụng.

## 11. Lưu tùy chọn bằng UserDefaults và bí mật bằng Keychain

### 11.1. UserDefaults cho thiết lập nhỏ

Ví dụ lưu tùy chọn **chỉ dùng Wi-Fi để đồng bộ**:

~~~swift
import Foundation

UserDefaults.standard.set(
    true,
    forKey: "syncOnWifiOnly"
)

let wifiOnly = UserDefaults.standard.bool(
    forKey: "syncOnWifiOnly"
)
~~~

**UserDefaults** thích hợp cho cấu hình nhỏ, ít quan hệ phức tạp. Không dùng nó như một cơ sở dữ liệu nhiều phiếu hay nơi chứa ảnh. Khi đọc Boolean bằng **bool(forKey:)**, kết quả **false** có thể đồng nghĩa chưa có key hoặc giá trị false; nếu cần phân biệt, hãy kiểm tra sự tồn tại bằng API thích hợp.

### 11.2. Keychain cho credential

Ví dụ dữ liệu như access token, refresh token hoặc mật khẩu được phép giữ trên thiết bị cần xem xét **Keychain Services**, với cấu hình khả năng truy cập phù hợp.

**Không đặt token bí mật dưới dạng chuỗi cố định trong .app hoặc UserDefaults** chỉ vì dễ thao tác. Keychain là một dịch vụ với API, access control và chính sách tồn tại riêng; **không** đồng nghĩa token tự động an toàn trước mọi mô hình tấn công hoặc không thể lộ qua log/network.

Việc dữ liệu Keychain còn hay không sau khi app được gỡ và cài lại có thể phụ thuộc môi trường/chính sách; **không xây nghiệp vụ dựa trên giả định “gỡ app chắc chắn xóa toàn bộ Keychain”**. Nếu người dùng đăng xuất, ứng dụng phải xử lý thu hồi session phía server và xóa hoặc vô hiệu credential cục bộ theo chính sách của sản phẩm.

### 11.3. Không trộn dữ liệu khác trách nhiệm

- Thiết lập **fontScale** hoặc **onboardingCompleted** → UserDefaults nếu thích hợp.
- Danh sách phiếu chưa đồng bộ → Application Support/database.
- Ảnh tạm có thể tái tạo → Caches/tmp.
- Ảnh gốc cần gửi khi offline → kho dữ liệu bền vững.
- Refresh token → Keychain với lựa chọn bảo vệ phù hợp.
- Hướng dẫn mẫu đi cùng ứng dụng → app bundle/resource.

## 12. Sao lưu, khôi phục và dọn dung lượng

Lưu được một file chưa có nghĩa file đó được sao lưu/khôi phục đúng ý định. Hệ thống backup có quy tắc theo thư mục, chính sách người dùng và dịch vụ.

### 12.1. Quy tắc thực hành

- Dữ liệu trong **Documents** và **Library/Application Support** thường thuộc diện **có thể được sao lưu** theo cơ chế backup áp dụng, trừ trường hợp bị loại trừ hoặc có cấu hình/loại dữ liệu đặc biệt.
- **Caches** và **tmp** không phải nơi nên dựa vào khả năng backup hay lưu lâu.
- Không chủ động đưa những tệp tải lại được hoặc có thể tái tạo đầy đủ vào khu vực backup lớn nếu không cần.
- **Dữ liệu người dùng quan trọng và chưa đồng bộ** phải được bảo toàn theo chiến lược sản phẩm; không loại trừ backup tùy tiện khi điều đó khiến người dùng dễ mất dữ liệu.
- iCloud/backup không đồng nghĩa dữ liệu đã được **đồng bộ nghiệp vụ** lên máy chủ app. Đó là hai quy trình khác nhau.

### 12.2. Exclude from backup cho dữ liệu tái tạo được

Ví dụ khi một file lớn là dữ liệu có thể tải về lại **an toàn và không mất công việc người dùng**, có thể dùng resource value để đề xuất hệ thống không backup file đó:

~~~swift
import Foundation

func excludeRegenerableFileFromBackup(
    at originalURL: URL
) throws {
    var fileURL = originalURL
    var values = URLResourceValues()
    values.isExcludedFromBackup = true
    try fileURL.setResourceValues(values)
}
~~~

API này tác động đến thuộc tính backup của URL trong những điều kiện được hệ thống hỗ trợ. **Không áp dụng mặc định cho phiếu chưa đồng bộ hoặc ảnh gốc duy nhất.**

Với cache đúng nghĩa, cách tốt thường là đặt file vào **Library/Caches** ngay từ đầu thay vì tạo dữ liệu tái tạo được ở Application Support rồi quản lý thuộc tính exclude tùy tiện.

### 12.3. Dung lượng và lifecycle của file

Ứng dụng cần xử lý:

- Thiếu dung lượng khi ghi.
- File bị hỏng hoặc JSON không còn khớp schema.
- Dữ liệu bị xóa theo thao tác người dùng.
- Nâng cấp app làm thay đổi cấu trúc dữ liệu.
- Cache bị dọn trong lúc app không chạy.
- Nhiều thao tác cùng ghi đè một file.
- App bị hệ thống thu hồi process trước khi hoàn tất commit.

Trong ví dụ **save() throws**, khi ghi thất bại, app **không được báo đã lưu**. Với tác vụ đồng bộ nền, cần lưu một **operation queue bền vững** thay vì giữ toàn bộ công việc trong biến của View.

## 13. Bảo vệ file và riêng tư dữ liệu

### 13.1. Data Protection

iOS có cơ chế **Data Protection** để bảo vệ dữ liệu trên thiết bị dựa trên loại file và trạng thái khóa thiết bị. Một số lớp bảo vệ cho phép đọc file sau khi người dùng mở khóa lần đầu hoặc hạn chế đọc khi thiết bị đang khóa, tùy chính sách và API được dùng.

Khi thiết kế:

1. Xác định dữ liệu nào nhạy cảm: phiếu nội bộ, ảnh thiết bị, tọa độ, hồ sơ người dùng.
2. Chọn mức bảo vệ file thích hợp và điều kiện truy cập khi thiết bị bị khóa.
3. Kiểm tra tác vụ nền có cần đọc file trong lúc thiết bị khóa hay không.
4. Không nới lỏng bảo vệ chỉ vì background sync gặp lỗi; cân nhắc hoãn công việc hoặc điều chỉnh mô hình theo nhu cầu thật.
5. Thử trên **iPhone thật** vì mô phỏng không thể thay thế hoàn toàn trạng thái khóa và phần cứng bảo mật.

Ví dụ thiết lập một lớp bảo vệ cho file theo API Foundation:

~~~swift
import Foundation

func protectFileWhenLocked(fileURL: URL) throws {
    try FileManager.default.setAttributes(
        [.protectionKey: FileProtectionType.complete],
        ofItemAtPath: fileURL.path
    )
}
~~~

Đây là một ví dụ của **FileProtectionType.complete**; lựa chọn lớp bảo vệ phải phù hợp với dữ liệu và nhu cầu truy cập nền. Thao tác có thể thất bại và phải xử lý lỗi. Không giả định file luôn đọc được khi thiết bị bị khóa sau khi bật chế độ này.

### 13.2. Không log nội dung nhạy cảm

Tránh in ra:

- Toàn bộ đường dẫn chứa định danh riêng tư nếu không cần.
- Token/credential hoặc nội dung file nhạy cảm.
- Ảnh/tọa độ khách hàng và dữ liệu nhận diện không được phép.
- Raw JSON chứa thông tin nghiệp vụ không cần cho debug.

Có thể log **tên thao tác, mã lỗi, thời điểm, trạng thái thành công/thất bại** và dùng cơ chế kiểm soát quyền truy cập log của nhóm.

### 13.3. Dữ liệu trên thiết bị không tự thành dữ liệu được phép chia sẻ

App Group, File Provider hay iCloud có quy tắc quyền truy cập riêng. Việc file nằm trong data container **không** tự cấp quyền cho widget, extension hoặc app khác. Tránh suy “cùng công ty phát triển thì hai app đọc được file của nhau”.

## 14. App Groups, extensions và tài liệu ngoài sandbox

### 14.1. App Group cho dữ liệu dùng chung có kiểm soát

Một app chính và widget extension có thể cần chia sẻ trạng thái như “còn bao nhiêu phiếu chờ đồng bộ”. Khi đã có **App Groups capability/entitlement** hợp lệ trên các target, có thể lấy group container:

~~~swift
import Foundation

func sharedGroupDirectory() -> URL? {
    FileManager.default.containerURL(
        forSecurityApplicationGroupIdentifier:
            "group.com.example.maintenance"
    )
}
~~~

Chuỗi group identifier chỉ là ví dụ; phải dùng đúng giá trị đã cấu hình. **containerURL** có thể trả nil nếu app không được cấp quyền hoặc nhóm không hợp lệ; không force-unwrap.

Với nhiều process (app và widget), việc ghi cùng một file còn cần cơ chế phối hợp hoặc kho dữ liệu thích hợp để tránh race. Có container chung **không tự tạo transaction**.

### 14.2. Keychain Access Groups khác App Groups

App Groups tập trung vào chia sẻ một số vùng dữ liệu/khả năng giữa app và extensions phù hợp. **Keychain access groups** điều khiển khả năng chia sẻ mục Keychain theo entitlement tương ứng.

Không coi hai loại group là thay thế nhau, cũng không dựa vào một trường group ID tự đặt trong mã để cấp quyền; năng lực thực tế phải được cấu hình và ký hợp lệ.

### 14.3. Chọn tài liệu từ Files/File Provider

Khi người dùng dùng document picker để chọn PDF từ Files hoặc nhà cung cấp khác:

- App nhận URL hoặc đối tượng theo hợp đồng của API.
- Một số URL yêu cầu **security-scoped access** trong phạm vi phiên truy cập.
- File có thể nằm ở cloud, chưa tải đủ hoặc có trạng thái chưa sẵn sàng.
- Cần dùng file coordination hoặc cơ chế tương ứng trong tình huống cần phối hợp đọc/ghi.
- Nếu cần sử dụng lâu dài, xem cơ chế bookmark/security-scoped bookmark hoặc **sao chép nội dung được phép** vào data container của ứng dụng.

Ví dụ xử lý một URL được người dùng trao quyền trong tình huống API yêu cầu security scope:

~~~swift
import Foundation

func readSelectedDocument(at url: URL) throws -> Data {
    let acquired = url.startAccessingSecurityScopedResource()
    defer {
        if acquired {
            url.stopAccessingSecurityScopedResource()
        }
    }

    return try Data(contentsOf: url)
}
~~~

Đây là **mảnh mã minh họa**: điều kiện cần gọi security-scoped API và cách diễn giải kết quả **acquired** phụ thuộc nguồn URL và hợp đồng API. **false không tự động có nghĩa mọi URL đều không đọc được** (URL nội bộ chẳng hạn). Với file provider có phối hợp và dữ liệu lớn, không nên dùng **Data(contentsOf:)** đồng bộ trên main thread; cần kiến trúc I/O thích hợp.

Không dùng đoạn này để “đọc lén” file của app khác; nó chỉ áp dụng khi đã nhận URL qua đường cấp quyền hợp lệ.

### 14.4. iCloud và dữ liệu ngoài container mặc định

iCloud Drive, CloudKit và những cơ chế lưu trữ cloud khác có quyền, dịch vụ và vòng đời riêng. App không tự đồng bộ dữ liệu Application Support lên backend nghiệp vụ chỉ vì người dùng bật iCloud. Cần xác định:

- Dữ liệu nào đồng bộ qua máy chủ của sản phẩm?
- Dữ liệu nào được sao lưu/đồng bộ theo dịch vụ Apple?
- Kết quả server xác nhận hay chỉ một thao tác ghi local?
- Khi hai thiết bị thay đổi cùng bản ghi, xử lý xung đột thế nào?

**Bundle** không phải nơi lưu file cloud và không thay thế những cơ chế này.

## 15. Nâng cấp, gỡ cài đặt và thay đổi resource

### 15.1. Khi cập nhật ứng dụng

Trong trường hợp nâng cấp thông thường của **cùng ứng dụng/định danh** và hệ điều hành giữ dữ liệu, app bundle được thay bằng phiên bản mới nhưng **data container có thể tiếp tục chứa dữ liệu cũ**. Đây là lý do ứng dụng cần migration schema.

Ví dụ:

~~~text
Bản 1:
  Bundle v1: guide.txt, Assets.car
  Data: Library/Application Support/draft.json (schemaVersion = 1)

Nâng cấp lên bản 2:
  Bundle v2: guide.txt mới, Assets.car mới
  Data vẫn có thể còn draft.json (schemaVersion = 1)

Ứng dụng v2:
  Phải đọc đúng dữ liệu v1 hoặc chạy migration có kiểm soát
~~~

Không lưu URL **Bundle.main.bundleURL** hoặc đường dẫn **Application Support** tuyệt đối từ bản cũ để dùng lại. Khi mở lại, lấy URL mới từ API hiện hành.

### 15.2. Khi gỡ rồi cài lại

Thao tác **gỡ cài đặt** thường làm mất dữ liệu nằm trong data container ứng dụng. Nếu sản phẩm cần giữ dữ liệu qua cài lại, phải có cơ chế phục hồi như tài khoản/server/sao lưu phù hợp và giải thích rõ cho người dùng.

Không suy rằng mọi dịch vụ liên quan (Keychain, iCloud, App Group) luôn có cùng quy tắc xóa; từng nguồn dữ liệu có vòng đời riêng. Đặc biệt, nếu một Group container còn được app/extension khác sử dụng, việc quản lý lifecycle có thể không giống dữ liệu của app đơn lẻ.

### 15.3. Resource cũ và mới

Resource đi theo **bundle version**:

- **guide.txt** trong bản build v2 có thể thay nội dung so với v1.
- Dữ liệu runtime người dùng sửa **không** tự cập nhật theo bản guide mới trừ khi code có cơ chế merge/migration.
- Nếu app chép resource mặc định vào Application Support lần đầu, phải xác định điều kiện **copy lần đầu**, **ghi đè** hay **migration**. Ghi đè vô điều kiện mỗi lần khởi động có thể xóa thay đổi người dùng.

### Một pattern khởi tạo từ resource

~~~mermaid
flowchart TD
    A["App khởi chạy"] --> B{"Đã có dữ liệu runtime hợp lệ?"}
    B -->|"Có"| C["Đọc từ data container"]
    B -->|"Chưa"| D["Đọc dữ liệu mặc định từ bundle"]
    D --> E["Kiểm tra và tạo bản ban đầu trong data container nếu cần"]
    C --> F["Hiển thị theo dữ liệu hiện hành"]
    E --> F
    F --> G["Thao tác người dùng ghi vào data container, không sửa bundle"]
~~~

Đừng coi **file không tồn tại** và **file bị hỏng** là một trường hợp. Nếu đã có file nhưng decode thất bại, cần báo lỗi hoặc phục hồi có kiểm soát; không tự động ghi đè bằng mặc định rồi làm mất dữ liệu nghiệp vụ.

## 16. Quan sát bundle và data container trong môi trường kiểm thử

### 16.1. iOS Simulator bằng Xcode và simctl

Trong Terminal macOS, khi đã cài ứng dụng và có simulator phù hợp đang boot:

~~~bash
# Liệt kê simulator đang khởi chạy:
xcrun simctl list devices booted

# Lấy đường dẫn data container của app trên simulator:
xcrun simctl get_app_container booted com.example.MaintenanceApp data

# Lấy đường dẫn app bundle trên simulator:
xcrun simctl get_app_container booted com.example.MaintenanceApp app
~~~

**com.example.MaintenanceApp** là bundle identifier minh họa, phải thay bằng giá trị thật. Tham số **booted** yêu cầu simulator đúng đang chạy; khi nhiều simulator đang boot hoặc công cụ báo không xác định được đích, dùng **device identifier thực tế**.

Sau khi có đường dẫn do công cụ trả về, kiểm tra nội dung các vị trí **Documents**, **Library/Application Support** và **tmp** của chính app thử nghiệm. Không lấy đường dẫn in ra từ simulator làm giá trị lưu cứng trong code.

Ví dụ đối chiếu:

- Trong app bundle: thấy **Info.plist** và resource đã đóng gói.
- Trong data container: sau khi bấm **Lưu trên thiết bị**, thấy **Library/Application Support/maintenance-draft.json** nếu app chạy theo ví dụ.
- Khi sửa bản nháp rồi lưu lần nữa: nội dung trong data container thay đổi, **guide.txt trong app bundle không đổi**.

Lưu ý: cấu trúc hiển thị còn tùy target, phiên bản hệ điều hành và quyền của công cụ. Không nên sửa trực tiếp dữ liệu trong container của một thiết bị người dùng như cách bảo trì chính thức; thao tác này chỉ dành cho môi trường test có kiểm soát.

### 16.2. Trên iPhone thật

Xcode có công cụ **Devices and Simulators** để xem thiết bị, thông tin ứng dụng và trong những trường hợp được hỗ trợ có thể tải app container phục vụ debug. Tên mục trong Xcode có thể thay đổi theo phiên bản và cách ký/cài ứng dụng.

Điểm cần ghi nhớ:

- iPhone thật thực thi sandbox và cơ chế bảo vệ dữ liệu của thiết bị.
- Không thể duyệt mọi data container của hệ thống như một thư mục thông thường trên máy tính.
- Log/diagnostics phải được lấy theo con đường hợp lệ của Xcode hoặc công cụ kiểm thử được phép.
- Nếu export container từ máy thật để debug, cần đánh giá quyền riêng tư và loại bỏ dữ liệu nhạy cảm.

### 16.3. Quan sát file bằng code mà không lộ đường dẫn

Ở chế độ debug có thể ghi:

~~~swift
import Foundation

func draftFileExists() -> Bool {
    guard let base = try? FileManager.default.url(
        for: .applicationSupportDirectory,
        in: .userDomainMask,
        appropriateFor: nil,
        create: false
    ) else {
        return false
    }

    let file = base.appendingPathComponent(
        "maintenance-draft.json"
    )
    return FileManager.default.fileExists(
        atPath: file.path
    )
}
~~~

Chỉ in trạng thái **có/không có file** giúp xác minh nguyên lý mà không phải phát tán đường dẫn, nội dung bản nháp hoặc dữ liệu cá nhân.

## 17. Ma trận kiểm thử bộ nhớ, bundle và sandbox

| ID | Bối cảnh | Thao tác | Kỳ vọng |
|---|---|---|---|
| IOS-RES-01 | App vừa cài | Đọc guide.txt từ Bundle.main | Đọc đúng resource khi đã copy vào target |
| IOS-RES-02 | Resource bị thiếu khỏi target thử nghiệm | Gọi loadGuideText() | Có lỗi rõ; không crash vì force unwrap |
| IOS-DATA-01 | Chưa lưu | Gọi DraftFileStore.load() | Trả nil, không xem là file hỏng |
| IOS-DATA-02 | Nhập mã hợp lệ | Lưu bản nháp | Tệp được tạo trong Application Support; thông báo đã lưu local |
| IOS-DATA-03 | Đã lưu | Đổi nội dung trên UI rồi tải lại | Nhận lại giá trị đã lưu trước đó |
| IOS-DATA-04 | App ra nền/được mở lại | Tải bản nháp | Dữ liệu đã cam kết lưu vẫn còn nếu container còn và file hợp lệ |
| IOS-DATA-05 | Nâng cấp bản app cùng định danh | Đọc dữ liệu cũ | App đọc được hoặc migration rõ ràng, không tự xóa dữ liệu |
| IOS-DATA-06 | Không đủ dung lượng hoặc lỗi ghi giả lập | Lưu phiếu | Hiển thị lỗi, không báo thành công |
| IOS-DATA-07 | File JSON hỏng trong môi trường test | Tải bản nháp | Ném/hiển thị lỗi decode, không tự xóa bản gốc |
| IOS-CACHE-01 | Dữ liệu có thể tải lại ở Caches | Xóa cache trong môi trường test | App có cơ chế tái tạo, không mất bản nháp |
| IOS-SEC-01 | File cần Data Protection | Khóa/mở khóa máy thật và đọc theo kịch bản | Hành vi theo lớp bảo vệ đã chọn |
| IOS-SEC-02 | Chọn tệp từ Files | Mở qua document picker | Chỉ truy cập được tài liệu được phép |
| IOS-GRP-01 | App/extension có App Group hợp lệ | Đọc dữ liệu chia sẻ | Có quyền đúng, không giả định container luôn có |
| IOS-APP-01 | Thử ghi vào URL resource trong bundle | Kiểm tra lỗi | Không sử dụng bundle làm kho ghi runtime |
| IOS-OFF-01 | Mất mạng sau khi lưu local | Khởi động lại rồi thử đồng bộ | Bản nháp còn; không báo “đã đồng bộ” trước xác nhận server |

**Không đánh dấu PASS nếu chưa chạy.** Ví dụ mục kiểm tra **Data Protection** cần điều kiện trên iPhone thật phù hợp; kết quả trên Simulator không được coi là tương đương tuyệt đối.

### Bộ thông tin cần ghi cho một ca test

~~~text
ID: IOS-DATA-05
Thiết bị: [iPhone/Simulator model]
iOS version: [phiên bản]
Build trước / sau: [version và build]
Bundle identifier: [định danh]
Trạng thái dữ liệu trước test: [mô tả]
Hành động: [các bước tái hiện]
Kỳ vọng: [kết quả chính xác]
Thực tế: [giá trị quan sát, không chứa dữ liệu nhạy cảm]
PASS / FAIL / BLOCKED / NOT RUN: [trạng thái]
Bằng chứng: [log/ảnh/video nếu cần]
~~~

## 18. Những lỗi phổ biến và hướng chẩn đoán

| Sai lầm | Tác hại | Hướng sửa |
|---|---|---|
| Ghi phiếu vào file JSON trong **Bundle.main** | Thường lỗi ghi; sai ranh giới code/data | Dùng Application Support hoặc database |
| Hard-code đường dẫn UUID của data container | Hỏng sau thay đổi vị trí container/cài lại | Lấy URL qua FileManager mỗi lần |
| Tìm ảnh Asset Catalog bằng đường dẫn file PNG | Không thấy asset đã biên dịch | Dùng Image/UIImage/Color theo tên asset |
| Thấy file trong Xcode nhưng Bundle.main không tìm ra | Resource chưa thuộc target hoặc bị đặt khác vị trí | Kiểm tra target membership/Copy Bundle Resources |
| Dùng Caches cho nháp chưa đồng bộ | Có thể bị hệ thống dọn và mất dữ liệu | Lưu vào kho bền vững |
| Dùng Documents cho mọi file tạm | Tăng backup và làm lộn xộn tài liệu người dùng | Phân loại Application Support/Caches/tmp |
| Dùng UserDefaults chứa hàng nghìn phiếu | Khó truy vấn/giao dịch, ảnh hưởng thiết kế dữ liệu | Chuyển sang database hoặc file store thích hợp |
| Lưu access token trong plist đóng gói | Bị trích xuất từ app | Dùng cơ chế cấp quyền an toàn và Keychain |
| Cho rằng ứng dụng cùng nhà phát triển có thể đọc container của nhau | Vi phạm ranh giới sandbox | Dùng App Group/Share APIs đúng quyền |
| Không cấu hình App Group entitlement nhưng gọi containerURL | Nhận nil, luồng chia sẻ thất bại | Cấu hình capability cho các target phù hợp |
| Cho rằng URL chọn từ Files luôn dùng được mãi mãi | Lỗi sau phiên/restart hoặc mất quyền | Quản lý security scope/bookmark hoặc copy được phép |
| Ghi trên main thread tệp lớn | UI giật/đơ | Dùng background I/O và concurrency thích hợp |
| Không xử lý file bị hỏng | Crash hoặc mất dữ liệu khi update | Phân biệt missing/corrupt, migration và phục hồi |
| Nghĩ UserDefaults hay file local đã đồng bộ cloud | Báo trạng thái sai | Chỉ báo server-synced sau xác nhận thật |
| Cố dùng bundle để giữ thay đổi qua app update | Bundle mới thay nội dung | Tách dữ liệu runtime ra container |
| Loại toàn bộ file khỏi backup | Dễ mất phiếu người dùng | Chỉ loại dữ liệu tái tạo được khi thích hợp |
| Chỉ test trên Simulator | Bỏ sót file protection/quyền/hardware | Kiểm tra trên iPhone thật |
| Bật file protection không phù hợp sync nền | File có thể chưa truy cập được khi máy khóa | Chọn chính sách bảo vệ và thời điểm công việc hợp lý |

## 19. Bài tập thực hành: ứng dụng phiếu bảo trì ngoại tuyến

**Tình huống giả định:** Một nhóm phát triển ứng dụng iOS cho nhân viên bảo trì. App được đóng gói với **logo**, **guide.txt** và **sample-form.json**. Khi nhân viên tạo phiếu, app cần giữ **mã thiết bị**, **ghi chú**, **ảnh bằng chứng** và trạng thái **chờ đồng bộ**; khi online mới gửi về server. Nhóm muốn có widget hiển thị số phiếu đang chờ đồng bộ. Tính năng xuất PDF cho phép người dùng chia sẻ báo cáo.

### Yêu cầu

1. Lập bảng phân loại vị trí lưu cho: logo, guide.txt, sample-form.json, bản nháp chưa đồng bộ, ảnh gốc chưa gửi, thumbnail, file nén ảnh tạm, tùy chọn “chỉ dùng Wi-Fi”, refresh token và PDF người dùng xuất.
2. Giải thích **vì sao bản nháp không được lưu vào Caches hoặc app bundle**.
3. Viết một hàm Swift đọc **sample-form.json** từ app bundle và trả lỗi rõ nếu thiếu. File này phải được cấu hình ở đâu trong Xcode?
4. Viết một data model Codable cho phiếu, có **schemaVersion** và trường note tùy chọn. Đề xuất cách lưu vào Application Support.
5. Mô tả thao tác người dùng cần làm khi app **đã lưu local** nhưng máy không có mạng. Nhãn UI nên là gì? Khi nào được chuyển thành “Đã đồng bộ”?
6. Nếu widget cần đọc số phiếu chờ đồng bộ, ứng dụng và extension cần khả năng gì? Có phải widget được phép tự đọc Documents của app không?
7. Một nhân viên chọn PDF từ Files để đính kèm. Vì sao không thể lưu đường dẫn tuyệt đối của URL đó và giả định lần mở sau vẫn đọc được?
8. Khi cập nhật app từ bản 1 sang bản 2, **sample-form.json** thay đổi cấu trúc. Vì sao cần phân biệt việc cập nhật resource mặc định với migration của các bản nháp người dùng?
9. Lập năm ca test bắt buộc có cả Simulator và iPhone thật, gồm ít nhất một ca không đủ dung lượng hoặc lỗi ghi, một ca cập nhật ứng dụng và một ca quyền truy cập tệp.

### Gợi ý tự đối chiếu

<details>
<summary>Mở hướng dẫn sau khi tự giải</summary>

**Phân loại ví dụ:**

- Logo/guide/sample-form: **resource trong app bundle**.
- Bản nháp, trạng thái queue và ảnh gốc chưa gửi: **Application Support hoặc database và vùng tệp bền vững**.
- Thumbnail tái tạo được: **Caches**.
- File nén trung gian có thể tái tạo: **tmp**.
- Cài đặt chỉ dùng Wi-Fi: **UserDefaults**.
- Refresh token: **Keychain**, không hard-code vào bundle.
- Báo cáo PDF người dùng muốn quản lý/chia sẻ: **Documents** hoặc document export flow phù hợp.

**Vì sao:** bundle chỉ đọc, Caches/tmp có thể bị dọn; chưa đồng bộ nghĩa server chưa có bản dự phòng đáng tin cậy.

**Đọc JSON:** dùng **Bundle.main.url(forResource:"sample-form",withExtension:"json")**; kiểm tra target membership/Copy Bundle Resources, rồi đọc/giải mã bằng Foundation. Phân biệt resource thiếu với dữ liệu JSON không hợp lệ.

**Mô hình:** các trường như **id, deviceCode, note, attachmentReference, syncStatus, schemaVersion**; để tránh dữ liệu mâu thuẫn, có thể dùng enum/sealed-like model Swift phù hợp cho syncStatus. File/DB của bản nháp ở Application Support; khi đổi schema cần migration cụ thể.

**Đồng bộ:** sau ghi local, UI ghi **“Đã lưu trên thiết bị — chờ đồng bộ”**. Chỉ khi backend xác nhận mới chuyển **“Đã đồng bộ”**. Bấm Back hoặc Home không tự thay đổi kết quả server.

**Widget:** cần App Groups entitlement được cấu hình trên các target tương ứng, group container và cơ chế cập nhật dữ liệu dùng chung nhất quán. Widget không tự đọc Documents riêng của app.

**PDF từ Files:** có thể cần security-scoped URL, file provider/đường dẫn thay đổi; dùng cơ chế quyền/bookmark hoặc sao chép tài liệu khi được phép.

**Nâng cấp:** resource bản 2 có thể thay đổi nhưng data container vẫn chứa bản nháp schema cũ. Không ghi đè nháp bằng file mẫu mới; thực hiện kiểm tra/migration có kiểm soát.

**Kiểm thử:** resource tồn tại, bản nháp local qua restart, lỗi ghi, nâng cấp schema, quyền PDF, Data Protection trên iPhone thật và không gắn cờ synced trước server confirmation.

</details>

## 20. Checklist trước khi đưa cơ chế lưu trữ vào sản phẩm

- [ ] Phân biệt đúng **IPA**, **.app**, **Bundle.main**, resource bundle và data container.
- [ ] Mọi file đóng gói thuộc đúng target, có thể đọc bằng API resource phù hợp.
- [ ] Không ghi dữ liệu người dùng vào app bundle hoặc đổi file resources khi runtime.
- [ ] Dùng URL và FileManager để tìm thư mục; không hard-code đường dẫn UUID.
- [ ] Bản nháp chưa đồng bộ, ảnh gốc và operation queue nằm trong kho bền vững.
- [ ] Cache/thumbnails/file tmp có thể mất và có cách tái tạo.
- [ ] Chỉ dùng UserDefaults cho sở thích nhỏ, dùng Keychain cho secret phù hợp.
- [ ] Có chính sách backup/exclusion dựa trên khả năng tái tạo và giá trị dữ liệu.
- [ ] Có kiểm tra thiếu file, lỗi đọc/ghi, file hỏng và thiếu dung lượng.
- [ ] Có chiến lược nâng cấp và migration dữ liệu runtime độc lập với resource version.
- [ ] File nhạy cảm có mức Data Protection phù hợp, kể cả khi thiết bị bị khóa.
- [ ] App Group và quyền truy cập tài liệu ngoài app được cấu hình theo entitlement/API hợp lệ.
- [ ] UI phân biệt **đã lưu local**, **chờ đồng bộ**, **đang đồng bộ**, **lỗi** và **đã được server xác nhận**.
- [ ] Đã thử mở lại app, chuyển nền, process death theo kịch bản thích hợp và nâng cấp ứng dụng.
- [ ] Đã kiểm tra trên **iOS Simulator** và **iPhone thật** với quyền/dữ liệu thử nghiệm.
- [ ] Log, ảnh debug và bản export container không làm lộ dữ liệu khách hàng hoặc credential.

## 21. Kết luận

**App bundle** là phần ứng dụng được đóng gói và ký, chứa mã cùng các resource tĩnh. **Sandbox** quy định ranh giới truy cập. **Data container** là không gian lưu dữ liệu runtime, được phân chia thành Documents, Application Support, Caches và tmp theo mục đích; Keychain, App Groups và file từ Files có cơ chế quyền riêng.

Với ứng dụng iOS cần làm việc offline, điểm quyết định không nằm ở việc “ghi được một file” mà ở **ghi đúng nơi, giữ được dữ liệu người dùng, xử lý lỗi, bảo vệ dữ liệu, có chiến lược backup/migration và thông báo chính xác tiến độ đồng bộ**. Những nguyên tắc này vẫn cần được áp dụng khi đội phát triển dùng SwiftUI/UIKit hoặc chia sẻ một phần logic với Android qua giải pháp đa nền tảng.
