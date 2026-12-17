# Cấu trúc dự án iOS với target, scheme, asset và tệp cấu hình

> **Chương:** Dự án và SDK  
> **Phạm vi:** Thiết kế, kiểm thử và phát hành ứng dụng iOS bằng Xcode/Swift, đồng thời hiểu cách cấu trúc dự án iOS xuất hiện trong Flutter, React Native và các giải pháp đa nền tảng. Những ví dụ dưới đây dùng ứng dụng giả định **FieldNotes** để ghi biên bản kiểm tra thiết bị, chụp ảnh và làm việc ngoại tuyến.

Khi mới học iOS, người phát triển thường nhìn thấy mã Swift, thư mục ảnh và nút Run trong Xcode rồi cho rằng “dự án” chỉ là tập hợp các tệp đó. Thực tế, để biến mã nguồn thành ứng dụng có thể cài trên iPhone, Xcode còn cần biết **đang xây sản phẩm nào, với cấu hình nào, tài nguyên nào được đóng gói, chạy thử bằng cách nào và ký ứng dụng ra sao**.

Ví dụ, cùng một repository có thể tạo ứng dụng chạy thử trỏ tới máy chủ thử nghiệm và bản sản xuất trỏ tới hệ thống thật. Hai bản có thể dùng chung phần lớn mã Swift, nhưng cần **bundle identifier, biểu tượng, cấu hình và quy trình ký** phù hợp. Nếu đặt nhầm một trường cấu hình, bản chạy thử có thể ghi dữ liệu vào môi trường sản xuất; nếu quên target membership, ảnh được thấy trong Xcode nhưng không tồn tại trong ứng dụng đã cài.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **project (.xcodeproj)**, **workspace (.xcworkspace)**, **target**, **scheme**, **build configuration**, **asset catalog** và các tệp cấu hình.
2. Đọc một cấu trúc dự án iOS và xác định mã nguồn/tài nguyên nào thuộc ứng dụng, unit test, UI test hoặc app extension.
3. Phân biệt target và scheme, cũng như cách chọn Debug/Release hoặc môi trường thử nghiệm/sản xuất.
4. Tổ chức **Assets.xcassets**, **Info.plist**, **.xcconfig**, **.entitlements** và dữ liệu bản địa hóa đúng mục đích.
5. Kiểm tra **build settings, signing, quyền truy cập, phần mở rộng và các phụ thuộc SDK** trước khi chạy trên iPhone hoặc phát hành.
6. Vận dụng cách tổ chức dự án để giảm lỗi về kết nối API, lưu trữ ngoại tuyến, tác vụ nền và kiểm thử đa cấu hình.

## 1. Bức tranh tổng thể: từ repository tới ứng dụng trên thiết bị

~~~mermaid
flowchart TD
    A["Repository: Swift, tài nguyên, cấu hình"] --> B["Xcode workspace/project"]
    B --> C["Target ứng dụng và các target kiểm thử/extension"]
    D["Scheme: Build / Run / Test / Archive"] --> C
    E["Build configuration: Debug / Release / ..."] --> C
    F["SDK, packages, signing, assets, Info.plist"] --> C
    C --> G["Build product: ứng dụng, test bundle, extension"]
    G --> H["Chạy trên Simulator/iPhone hoặc phân phối"]
~~~

Các lớp trên giải quyết những câu hỏi khác nhau:

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Project (.xcodeproj)** | Xcode quản lý những tệp, target và thiết lập build nào? | FieldNotes.xcodeproj quản lý app và test targets. |
| **Workspace (.xcworkspace)** | Những project nào được mở và build cùng một không gian làm việc? | Workspace chứa app và project dependency nếu dự án cần. |
| **Target** | Sản phẩm cụ thể nào được build, mã và tài nguyên nào thuộc sản phẩm đó? | App FieldNotes, FieldNotesTests, widget extension. |
| **Build configuration** | Bộ giá trị build settings nào được dùng? | Debug, Release; hoặc tên cấu hình khác được dự án định nghĩa. |
| **Scheme** | Khi bấm Run/Test/Archive, Xcode build target nào và chạy hành động nào? | Scheme FieldNotes chạy app với cấu hình Debug và archive bằng Release. |
| **Asset catalog** | Ảnh, biểu tượng, màu và biến thể giao diện được đóng gói thế nào? | Assets.xcassets chứa AppIcon và biểu tượng trạng thái. |
| **Info.plist** | Hệ thống đọc metadata và khai báo nào của ứng dụng khi cài/chạy? | Tên hiển thị, mô tả sử dụng camera, các cấu hình hệ thống. |
| **Entitlements** | Ứng dụng được ký với những năng lực được hệ thống cấp nào? | App Groups, iCloud, Push Notifications khi có yêu cầu. |
| **.xcconfig** | Nhiều build settings được lưu và tái sử dụng bằng tệp văn bản ra sao? | Bundle ID và tên app theo môi trường Debug/Release. |

**Công thức nhớ:** target xác định **xây cái gì**; build configuration xác định **xây với thiết lập nào**; scheme xác định **chạy quy trình nào với target/cấu hình nào**. Các đối tượng liên quan, nhưng không thay thế được nhau.

## 2. Cấu trúc thư mục minh họa của ứng dụng iOS

Đây là **một cấu trúc tổ chức tham khảo**, không phải cấu trúc Xcode bắt buộc. Tên file, nhóm folder và cách quản lý Info.plist thay đổi theo phiên bản Xcode và dự án.

~~~text
FieldNotes/
├── FieldNotes.xcodeproj/
│   ├── project.pbxproj
│   └── xcshareddata/
│       └── xcschemes/
│           └── FieldNotes.xcscheme
├── FieldNotes/
│   ├── App/
│   │   ├── FieldNotesApp.swift
│   │   └── AppDependencies.swift
│   ├── Features/
│   │   ├── Reports/
│   │   │   ├── ReportListView.swift
│   │   │   ├── ReportEditorView.swift
│   │   │   └── ReportViewModel.swift
│   │   └── Sync/
│   │       ├── SyncStatusView.swift
│   │       └── SyncCoordinator.swift
│   ├── Data/
│   │   ├── ReportRepository.swift
│   │   └── LocalReportStore.swift
│   ├── Resources/
│   │   ├── Assets.xcassets/
│   │   │   ├── AppIcon.appiconset/
│   │   │   ├── AccentColor.colorset/
│   │   │   └── PendingSync.imageset/
│   │   ├── Localizable.xcstrings
│   │   └── Info.plist
│   └── Configuration/
│       ├── Common.xcconfig
│       ├── Debug.xcconfig
│       ├── Release.xcconfig
│       └── FieldNotes.entitlements
├── FieldNotesTests/
│   └── ReportRepositoryTests.swift
└── FieldNotesUITests/
    └── OfflineFlowUITests.swift
~~~

**Lưu ý khi đọc cây tệp:**

- **FieldNotes.xcodeproj** thường là một *gói thư mục*; bên trong có **project.pbxproj**, mô tả targets, build settings và các tham chiếu. Xcode thường hiển thị nó như một project duy nhất.
- **FieldNotes.xcworkspace** là tùy chọn theo kiến trúc. Một project có thể làm việc trực tiếp qua .xcodeproj; một workspace có thể chứa nhiều project, ví dụ khi có thành phần phụ thuộc quản lý theo cơ chế khác.
- **Group trong Project Navigator** có thể là nhóm hiển thị logic, không nhất thiết khớp thư mục thật. Các phiên bản Xcode mới cũng hỗ trợ cơ chế nhóm/thư mục đồng bộ với hệ thống tệp; đừng suy ra target membership chỉ từ vị trí trong cây.
- **Info.plist** đôi khi được Xcode tạo từ build settings thay vì có tệp riêng. Cây trên chọn **Info.plist tường minh** để dễ giải thích, không yêu cầu dự án nào cũng phải có tệp này.
- **Swift Package Manager** có thể được quản lý trong project và thông tin resolve package; không nhất thiết hiện dưới dạng một thư mục mã nguồn đặt cạnh app.

Nguyên tắc đặt cấu trúc theo tính năng (Reports, Sync) hoặc theo tầng (Views, Services, Data) đều được. Điều quan trọng là **tệp thuộc target đúng, phụ thuộc được kiểm soát và người khác tìm được nơi thay đổi**. Không cần tạo quá nhiều folder hoặc target khi dự án mới chỉ có vài màn hình.

## 3. Project và workspace khác nhau thế nào?

### 3.1. Project: đơn vị mô tả cách build

Một **.xcodeproj** chứa cấu hình phục vụ Xcode quản lý một hoặc nhiều target: build settings, các build phases, tham chiếu mã nguồn và tài nguyên, package dependencies, cấu hình ký và liên kết target. Trong **project.pbxproj**, Xcode lưu quan hệ giữa nhiều thành phần; thường nên chỉnh sửa bằng giao diện Xcode hoặc công cụ hiểu định dạng này.

Khi nhiều người cùng sửa cấu hình Xcode, **project.pbxproj** dễ phát sinh merge conflict. Không nên giải quyết bằng cách xóa nhầm reference hoặc chép đè toàn bộ file từ một nhánh. Sau khi merge, hãy **mở lại project, kiểm tra target membership và build thử**. Việc file còn xuất hiện trên đĩa không bảo đảm nó vẫn nằm trong build.

### 3.2. Workspace: nơi phối hợp nhiều project

**.xcworkspace** có thể chứa một hoặc nhiều project và hỗ trợ phối hợp build phụ thuộc. Khi dự án sử dụng công cụ như **CocoaPods**, workspace do công cụ tạo thường bao gồm app project và các project phụ thuộc. Nếu dự án dùng workspace, hãy mở và build **đúng workspace** để Xcode nhìn thấy các thành phần liên quan.

Workspace không đồng nghĩa với “cấu hình Release”, “một app riêng” hoặc “đã có nhiều target”. Một project có thể chứa nhiều target; ngược lại, một workspace có thể chứa nhiều project mà mỗi project có nhiều target.

| Tình huống | Nên kiểm tra ở đâu? |
| --- | --- |
| Không thấy library hoặc framework khi build | Project/workspace đang mở, package/pod integration và target link settings. |
| File Swift có trong repository nhưng không biên dịch vào app | Target membership, build phases và cách quản lý file reference. |
| Đổi Bundle ID nhưng cài app báo lỗi | Target build settings, provisioning và build configuration đang chọn. |
| Chạy Unit Test sai app | Scheme Test action và test target/host application phù hợp. |

## 4. Target: mỗi sản phẩm có mã, tài nguyên và cấu hình riêng

**Target** là tập hợp quy tắc để Xcode tạo ra **một build product cụ thể**. Một project có thể có các target khác nhau, nhưng mỗi target vẫn cần khai báo các thành phần mà nó sử dụng.

| Loại target | Build product/vai trò | Điều cần chú ý |
| --- | --- | --- |
| **App target** | Ứng dụng iOS chính để cài và mở. | App entry point, bundle ID, signing, capabilities, assets, Info.plist và quyền. |
| **Unit test target** | Test bundle cho logic và các thành phần có thể kiểm thử. | Liên kết hoặc import module cần thử, test host nếu trường hợp kiểm thử yêu cầu. |
| **UI test target** | Test bundle điều khiển UI của ứng dụng theo kịch bản. | Target application đúng, trạng thái dữ liệu thử và simulator/iPhone phù hợp. |
| **App extension target** | Widget, share extension hoặc chức năng mở rộng khác theo loại extension. | Bundle ID riêng, extension point, giới hạn API/vòng đời và signing. |
| **Framework/library target** | Module dùng lại được trong project hoặc được phân phối. | Public API, dependencies, resource bundle, cách link/embed khi tiêu thụ. |

### 4.1. Target membership: file có mặt chưa chắc được dùng

Giả sử nhóm thêm **ReportEditorView.swift** vào Project Navigator. Nếu file đó chưa được đưa vào phần nguồn của app target, app có thể không biên dịch được màn hình này, dù Xcode vẫn hiển thị tên file.

Với cách quản lý file truyền thống, chọn tệp rồi xem **File Inspector → Target Membership**. Ngoài ra, kiểm tra các **Build Phases** của target:

| Build phase | Trách nhiệm thường gặp |
| --- | --- |
| **Target Dependencies** | Thứ tự phụ thuộc giữa các target cần được build. |
| **Compile Sources** | Mã nguồn được biên dịch vào target (với cơ chế quản lý file phù hợp). |
| **Link Binary With Libraries** | Framework/library được liên kết tại thời điểm build. |
| **Embed Frameworks/PlugIns** | Thành phần động hoặc extension cần nhúng theo cách đóng gói phù hợp. |
| **Copy Bundle Resources** | Tài nguyên phải nằm trong bundle đích, theo quy tắc build. |
| **Run Script** | Các bước script được dự án khai báo, như tạo mã hoặc kiểm tra cấu hình. |

Các phase có thể khác nhau theo loại target và phiên bản Xcode. Với các thư mục được Xcode đồng bộ tự động, membership và đồng bộ nguồn có cách quản lý riêng; kiểm tra **kết quả build thực tế** thay vì chỉ tìm một ô checkbox.

**Lỗi phổ biến:** thêm một file JSON cấu hình hoặc ảnh vào repository rồi gọi **Bundle.main.url(forResource:withExtension:)** nhưng nhận nil. Hãy kiểm tra file có được đóng gói vào **đúng bundle** không, có bị đổi tên, hoặc thực tế nằm trong bundle của framework/Swift Package.

### 4.2. App và extension không có cùng tiến trình

Widget hoặc app extension có thể dùng chung một phần mã với app, nhưng có **lifecycle, sandbox, quyền và giới hạn tài nguyên riêng**. Không giả định biến singleton trong app sẽ được chia sẻ trực tiếp với widget. Nếu cần chia sẻ dữ liệu, hãy dùng cơ chế được nền tảng hỗ trợ, chẳng hạn **App Groups** với entitlement và storage phù hợp.

Ví dụ: ứng dụng FieldNotes muốn widget hiển thị **số biên bản chưa đồng bộ**. App chính quản lý database và hàng đợi; widget nên đọc một **bản tóm tắt đã được chia sẻ hợp lệ**, không cố giữ tham chiếu tới ViewModel của app chính. Widget cũng không thể dùng vô hạn tác vụ nền để thực hiện đồng bộ theo lịch tùy ý.

### 4.3. Có cần tạo target riêng cho Development và Production?

Không có quy tắc bắt buộc. Hai hướng tổ chức phổ biến:

| Cách tổ chức | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| **Một app target, nhiều build configurations** | Phần lớn mã, resources và capabilities giống nhau; chỉ đổi endpoint, bundle ID, display name, một số settings. | Cần quản lý mapping cấu hình đúng với scheme, signing và asset. |
| **Hai app targets dùng chung mã** | Môi trường có resources, capabilities, extension, bundle hoặc quy trình đóng gói rất khác. | Target membership, build phases và thiết lập có thể bị lặp, dễ lệch nếu bảo trì thiếu kiểm soát. |

**Scheme không tự tạo app khác**. Nếu chỉ nhân đôi scheme mà cả hai vẫn build cùng một target và cùng cấu hình thì có thể tạo ra **hai hành động trỏ đến cùng một app**. Muốn cài bản Dev song song với Production, cần đảm bảo **bundle identifier khác nhau** trong các build products tương ứng và signing phù hợp.

## 5. Scheme: chọn quy trình Build, Run, Test và Archive

**Scheme** gom các hành động mà nhóm thường thực hiện với một hoặc nhiều target. Trong Xcode, mở danh sách scheme cạnh nút chạy hoặc dùng **Product → Scheme → Edit Scheme** để xem:

| Hành động | Chức năng | Điều cần kiểm tra |
| --- | --- | --- |
| **Build** | Xây các target liên quan theo cài đặt của scheme. | Target nào nằm trong Build action? Có chọn build cho Run/Test/Archive theo nhu cầu không? |
| **Run** | Build và chạy executable được chọn trên Simulator/iPhone. | Executable, build configuration, launch arguments, environment variables và debugger. |
| **Test** | Chạy unit/UI tests theo test plans hoặc danh sách test được chọn. | Test targets, host app, destination, build configuration và các test bị bỏ chọn. |
| **Profile** | Chạy ứng dụng với công cụ đo hiệu năng phù hợp. | Cấu hình có đủ đại diện cho hiệu năng thực tế không? |
| **Analyze** | Chạy static analysis theo khả năng công cụ. | Phạm vi target và configuration đã chọn. |
| **Archive** | Tạo bản archive để phân phối hoặc xử lý sau build. | Cấu hình phát hành, signing, bundle ID, app icon và các extension đi kèm. |

Thông thường **Run** dùng cấu hình **Debug**, còn **Archive** dùng **Release**. Đây là **thiết lập thường gặp**, không phải định nghĩa cố định: scheme có thể chọn cấu hình khác cho từng hành động.

### 5.1. Ví dụ hai scheme

Ứng dụng FieldNotes có thể cần hai luồng làm việc:

| Scheme | Run | Test | Archive | Mục đích |
| --- | --- | --- | --- | --- |
| **FieldNotes Development** | App target, cấu hình Development-Debug | Các test target phù hợp, cấu hình Development-Debug | Development-Release nếu cần phân phối thử | Chạy với API thử nghiệm, có thể cài cạnh bản Production nếu bundle ID khác. |
| **FieldNotes Production** | App target, cấu hình Production-Debug khi cần debug sản phẩm | Test target phù hợp, môi trường dữ liệu thử an toàn | Production-Release | Tạo bản phân phối với tên, bundle ID và signing sản xuất. |

**Cảnh báo về dữ liệu:** cấu hình **Production-Debug** trong ví dụ chỉ giúp hiểu hai trục “môi trường” và “kiểu build”; không đồng nghĩa nhóm được phép debug trực tiếp trên dữ liệu khách hàng. Các phép thử phải dùng tài khoản, môi trường hoặc bộ dữ liệu được kiểm soát phù hợp.

Khi cần chia sẻ scheme trong nhóm hoặc chạy CI, dùng **Product → Scheme → Manage Schemes** và đảm bảo scheme cần thiết được đánh dấu **Shared**. Scheme chia sẻ thường nằm trong đường dẫn **xcshareddata/xcschemes** và cần được đưa vào hệ thống quản lý phiên bản. Scheme cá nhân của Xcode có thể nằm trong vùng **xcuserdata** và không nên là điều kiện duy nhất để CI build được.

### 5.2. Scheme và target không có quan hệ một-một

Một **target** có thể xuất hiện trong nhiều scheme (ví dụ Development và Production cùng build app target), và một **scheme** có thể build nhiều target (app, test dependencies, extension hoặc framework).

~~~mermaid
flowchart TD
    A["Scheme FieldNotes Development"] --> C["App target FieldNotes"]
    B["Scheme FieldNotes Production"] --> C
    C --> D["App bundle + tài nguyên"]
    E["FieldNotesTests target"] --> F["Test bundle"]
    A --> E
    B --> E
    G["Build configuration cho từng hành động"] --> C
    G --> E
~~~

Khi bấm Run nhưng ứng dụng mở sai API, hãy kiểm tra theo thứ tự **scheme → Run configuration → resolved build settings → Info.plist thực tế → mã đọc cấu hình**, thay vì chỉ tìm chuỗi API trong mã Swift.

## 6. Build configuration và tệp .xcconfig

Build configuration là **bộ giá trị build settings** được dùng cho một lần build. Xcode project thường khởi tạo với **Debug** và **Release**, nhưng có thể thêm **Development-Debug**, **Development-Release**, **Production-Debug**, **Production-Release** hoặc tên riêng của dự án.

**Môi trường** (development/staging/production) và **chế độ tối ưu hóa** (debug/release) là **hai chiều độc lập**. Đừng mặc định mọi build Debug luôn trỏ tới server phát triển hoặc mọi build Release đều được phép kết nối tới server sản xuất. Cách nhóm ánh xạ chúng phải được khai báo rõ.

### 6.1. Ma trận cấu hình minh họa

| Configuration | Môi trường API | Bundle identifier ví dụ | Đặc điểm build |
| --- | --- | --- | --- |
| **Development-Debug** | API phát triển | com.example.fieldnotes.dev | Dễ đặt breakpoint, symbol/debug settings phù hợp. |
| **Development-Release** | API phát triển | com.example.fieldnotes.dev | Thử hành vi gần bản phát hành nhưng không đụng dữ liệu Production. |
| **Production-Debug** | API sản xuất *chỉ khi được kiểm soát và cho phép* | com.example.fieldnotes | Phục vụ điều tra trong điều kiện được quản lý, hạn chế dữ liệu thật. |
| **Production-Release** | API sản xuất | com.example.fieldnotes | Cấu hình phân phối chính thức. |

Các **bundle identifier** trong bảng chỉ để minh họa; namespace **com.example** không phải định danh được nhóm sở hữu. Khi triển khai thật, cần sử dụng định danh do tổ chức kiểm soát, đăng ký và ký theo yêu cầu Apple. Nếu hai build có cùng bundle ID, hệ điều hành có thể coi chúng là hai phiên bản của **cùng ứng dụng**, không phải hai ứng dụng cài song song.

### 6.2. Tại sao dùng .xcconfig?

Build settings có thể được nhập trực tiếp trong giao diện Xcode, nhưng khi số môi trường và target tăng, việc đó khó xem xét qua pull request. Tệp **.xcconfig** lưu các cặp **TÊN_SETTING = GIÁ_TRỊ** dạng văn bản, có thể sử dụng câu lệnh **#include** để chia sẻ cấu hình chung.

Ví dụ cấu trúc:

~~~text
Configuration/
├── Common.xcconfig
├── Development.xcconfig
├── Production.xcconfig
├── Development-Debug.xcconfig
├── Development-Release.xcconfig
├── Production-Debug.xcconfig
└── Production-Release.xcconfig
~~~

**Common.xcconfig** chỉ chứa những giá trị dùng chung, không chứa bí mật:

~~~ini
APP_DISPLAY_NAME = FieldNotes
APP_ICON_NAME = AppIcon
~~~

**Development.xcconfig**:

~~~ini
#include "Common.xcconfig"
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.dev
APP_DISPLAY_NAME = FieldNotes DEV
API_HOST = api-dev.example.invalid
~~~

**Production.xcconfig**:

~~~ini
#include "Common.xcconfig"
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
APP_DISPLAY_NAME = FieldNotes
API_HOST = api.example.invalid
~~~

**Development-Debug.xcconfig**:

~~~ini
#include "Development.xcconfig"
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG
~~~

**Production-Release.xcconfig**:

~~~ini
#include "Production.xcconfig"
~~~

Cấu hình **Development-Release** có thể include **Development.xcconfig**, và **Production-Debug** có thể include **Production.xcconfig** cùng điều kiện debug. Các file này chỉ minh họa **giá trị môi trường**; các cài đặt liên quan tối ưu hóa, symbol, compiler, runtime và ký phải được kế thừa/thiết lập đúng thông qua **build configuration được tạo từ mẫu Debug/Release và các build settings của target**. Chỉ đặt tên file “Release” không tự bật mọi tối ưu hóa cần thiết.

Tên miền **example.invalid** là địa chỉ minh họa, không phải API thật. Ở dự án thật, chọn endpoint, chứng chỉ và môi trường thử được quản lý phù hợp. Không đưa mật khẩu, token hoặc private key vào .xcconfig rồi nghĩ rằng chúng được ẩn khỏi người dùng; những giá trị dùng khi build app có thể xuất hiện trong sản phẩm hoặc log.

### 6.3. Gắn .xcconfig vào build configuration

Đặt file trong repository **chưa có nghĩa Xcode sẽ tự áp dụng nó**. Trong Xcode:

1. Chọn project và mở tab **Info** để xem danh sách **Configurations**.
2. Tạo các cấu hình cần thiết bằng cách **duplicate** cấu hình Debug hoặc Release phù hợp để kế thừa settings ban đầu.
3. Chỉ định **Base Configuration** cho **project/target ở từng configuration** theo cấu trúc đã thiết kế.
4. Kiểm tra những giá trị được nhập riêng ở **Build Settings** cấp project và target; một giá trị trực tiếp hoặc cấu hình ở mức ưu tiên cao hơn có thể ghi đè nội dung trong .xcconfig.
5. Xem giá trị **resolved** cho đúng target và configuration trước khi khẳng định cấu hình đã được áp dụng.

Thứ tự áp dụng build settings có nhiều lớp: thiết lập mặc định công cụ, project, target, tệp cấu hình, phần kế thừa **$(inherited)** và giá trị truyền từ lệnh build. Không nên dựa vào việc nhìn thấy một dòng trong .xcconfig để khẳng định giá trị cuối; **Xcode Build Settings** và lệnh kiểm tra build settings là nguồn quan sát thực tế.

### 6.4. Đừng trộn thông tin công khai và bí mật

**Có thể đưa vào cấu hình client:** tên hiển thị, cờ bật/tắt tính năng không nhạy cảm, tên miền backend công khai và định danh ứng dụng.

**Không nên đóng gói làm bí mật trong client:** mật khẩu backend, khóa riêng ký, thông tin quản trị, token dịch vụ có đặc quyền hoặc bí mật cho phép người khác mạo danh máy chủ. Bất kỳ giá trị nào nằm trong app cài trên điện thoại đều có nguy cơ bị trích xuất.

Nếu hệ thống cần xác thực, app nên nhận token theo quy trình đăng nhập hợp lệ, lưu trữ bí mật phía thiết bị bằng cơ chế phù hợp và thực thi kiểm tra quyền ở **server**. Bí mật ký/phát hành nên được quản lý riêng trong môi trường CI hoặc hệ thống quản lý bí mật, không đưa vào file cấu hình client được commit.

## 7. Info.plist: metadata và khai báo với hệ điều hành

**Info.plist** là property list chứa những thông tin iOS và hệ thống cần biết về app hoặc extension. Nó có thể là **tệp nguồn rõ ràng** hoặc được **Xcode tạo từ build settings** (tùy template và cấu hình). Những gì quan trọng đối với runtime là **Info.plist nằm trong bundle cuối cùng**, không nhất thiết là sự tồn tại của một tệp nguồn mang tên đó.

Các mục thường gặp:

| Khóa/nhóm thông tin | Chức năng | Ví dụ và lưu ý |
| --- | --- | --- |
| **CFBundleIdentifier** | Định danh bundle sau khi build. | Thường liên quan build setting **PRODUCT_BUNDLE_IDENTIFIER**; phải phù hợp signing. |
| **CFBundleDisplayName** | Tên hiển thị trên thiết bị khi được áp dụng. | FieldNotes hoặc FieldNotes DEV; có thể bản địa hóa. |
| **CFBundleShortVersionString** | Phiên bản người dùng nhìn thấy. | Ví dụ 1.2.0, thường đến từ **MARKETING_VERSION**. |
| **CFBundleVersion** | Số build để quản lý phiên bản. | Ví dụ 42, thường đến từ **CURRENT_PROJECT_VERSION**. |
| **NSCameraUsageDescription** | Giải thích cho người dùng tại sao app yêu cầu camera. | Cần nếu sử dụng API yêu cầu khóa này; viết đúng mục đích thật. |
| **NSLocationWhenInUseUsageDescription** | Mô tả mục đích sử dụng vị trí khi app hoạt động. | Chỉ khai báo và xin quyền khi tính năng cần. |
| **UIBackgroundModes** | Khai báo một số chế độ nền được hệ thống hỗ trợ. | Không phải giấy phép để chạy mã vô thời hạn; chỉ bật mode thực sự được dùng. |
| **BGTaskSchedulerPermittedIdentifiers** | Khai báo ID một số tác vụ đăng ký với BackgroundTasks theo yêu cầu API. | ID và cơ chế lập lịch phải khớp mã và phiên bản nền tảng. |

Với cách dùng **Info.plist tường minh**, dự án có thể đưa một số build setting qua thay thế biến. Ví dụ phần **bên trong thẻ dict** của tệp plist (đây là đoạn trích, không phải tệp XML hoàn chỉnh):

~~~xml
<key>CFBundleDisplayName</key>
<string>$(APP_DISPLAY_NAME)</string>
<key>APIHost</key>
<string>$(API_HOST)</string>
<key>NSCameraUsageDescription</key>
<string>Dùng camera để đính kèm ảnh khi kiểm tra thiết bị.</string>
~~~

Trong Xcode, kiểm tra **Info.plist File (INFOPLIST_FILE)** và cấu hình **Generate Info.plist File (GENERATE_INFOPLIST_FILE)** của target. Nếu dùng file tường minh, cần cấu hình thống nhất để không sinh/đóng gói sai plist; nếu dùng Info.plist do Xcode tạo, đặt các giá trị qua **Build Settings/target Info** theo cơ chế Xcode hỗ trợ. Không tùy tiện sao chép tệp Info.plist mẫu vào **Copy Bundle Resources** nếu build phase đã xử lý nó.

Ứng dụng đọc một khóa tùy biến như **APIHost** bằng Swift:

~~~swift
enum AppEnvironment {
    static var apiHost: String {
        guard let host = Bundle.main.object(
            forInfoDictionaryKey: "APIHost"
        ) as? String, !host.isEmpty else {
            preconditionFailure("Thiếu APIHost trong Info.plist của app")
        }
        return host
    }
}
~~~

Đoạn mã này minh họa **kiểm tra cấu hình bắt buộc**; trong ứng dụng thật, phải chọn cách báo lỗi hoặc chặn release không hợp lệ phù hợp quy trình. **Bundle.main** trả thông tin của bundle chính đang chạy; mã ở framework/package hoặc extension có thể cần đọc bundle tương ứng. Đừng cho rằng extension tự đọc toàn bộ Info.plist của app chính.

Nếu dùng **Swift Package** có resources, cần tham chiếu đúng resource bundle của package (ví dụ **Bundle.module** trong ngữ cảnh code package hỗ trợ), thay vì dựa vào Bundle.main.

## 8. Asset catalog: ảnh, biểu tượng, màu và tài nguyên hiển thị

**Asset catalog (.xcassets)** là nơi Xcode quản lý nhiều loại tài nguyên như **app icon, image set, color set**, các biến thể theo thiết bị và giao diện sáng/tối. Xcode biên dịch asset catalog thành tài nguyên cho bundle phù hợp; cách biên dịch/đóng gói có thể khác với việc sao chép một tệp hình ảnh thô vào thư mục.

### 8.1. Asset catalog tổ chức thế nào?

~~~text
Assets.xcassets/
├── AppIcon.appiconset/
│   ├── Contents.json
│   └── [hình/icon theo cấu hình dự án]
├── AppIconDev.appiconset/
│   ├── Contents.json
│   └── [hình/icon thử nghiệm]
├── AccentColor.colorset/
│   └── Contents.json
├── PendingSync.imageset/
│   ├── Contents.json
│   └── pending-sync.pdf
└── StatusWarning.colorset/
    └── Contents.json
~~~

Xcode cung cấp giao diện quản lý asset; thông thường nhóm **tạo set và kéo ảnh vào giao diện Asset Catalog** để IDE sinh đúng metadata. Không cần tự viết Contents.json cho mọi asset. Trong một imageset ví dụ, file Contents.json có thể trông như sau:

~~~json
{
  "images": [
    {
      "filename": "pending-sync.pdf",
      "idiom": "universal"
    }
  ],
  "info": {
    "author": "xcode",
    "version": 1
  }
}
~~~

Ví dụ này chỉ mô tả **một imageset đơn giản**; file pending-sync.pdf phải tồn tại trong imageset và là tài nguyên hình ảnh được công cụ chấp nhận. App icon và các loại asset khác có cấu trúc metadata/quy định riêng. Khi làm việc thật, dùng Xcode để tạo tài nguyên đúng cho cấu hình và SDK mục tiêu.

Trong **SwiftUI**, gọi asset bằng tên logic thay vì đường dẫn tương đối của tệp:

~~~swift
import SwiftUI

struct SyncBadge: View {
    var body: some View {
        HStack {
            Image("PendingSync")
                .accessibilityHidden(true)
            Text("Biên bản chờ đồng bộ")
                .foregroundStyle(Color("StatusWarning"))
        }
    }
}
~~~

Trong **UIKit**, ví dụ **UIImage(named: "PendingSync")** cũng tìm tài nguyên tên tương ứng trong bundle mặc định. Nếu asset nằm trong framework, Swift Package hoặc extension riêng, có thể cần chỉ định **bundle** thích hợp.

### 8.2. App icon và tên hiển thị giữa hai môi trường

Với FieldNotes, nhóm có thể dùng biểu tượng thử nghiệm có dấu **DEV** để tránh nhầm với app sản xuất. Nếu dùng cùng một app target, có thể đặt:

~~~text
Development:
  PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.dev
  APP_DISPLAY_NAME = FieldNotes DEV
  APP_ICON_NAME = AppIconDev

Production:
  PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
  APP_DISPLAY_NAME = FieldNotes
  APP_ICON_NAME = AppIcon
~~~

Đây là bảng giá trị ví dụ, **chưa phải cấu hình tự hoạt động**. Cần nối **APP_ICON_NAME** với build setting chọn app icon, chẳng hạn **ASSETCATALOG_COMPILER_APPICON_NAME = $(APP_ICON_NAME)** ở nơi phù hợp, sau đó kiểm tra giá trị resolved và build app thực tế. Cũng cần đảm bảo cả hai app icon sets thỏa yêu cầu cho nền tảng và cấu hình phân phối đang sử dụng.

Đừng để tên hiển thị hoặc app icon là cách **duy nhất** phân biệt môi trường. Bundle identifier, endpoint và quyền đều phải khớp cấu hình dự định.

### 8.3. Ảnh sáng/tối, kích thước và đa ngôn ngữ

- **Color set** có thể chứa biến thể theo giao diện sáng/tối. Tên semantic như **StatusWarning** giúp thay màu mà không sửa mọi màn hình.
- **Image set** có thể chứa biến thể theo thiết bị/tỷ lệ phân giải hoặc tài nguyên vector được hệ sinh thái hỗ trợ. Kiểm tra chất lượng trên thiết bị thật và với Dynamic Type khi văn bản đi kèm.
- **Localizable.xcstrings** (String Catalog) hoặc hệ thống **.strings/.stringsdict** tùy dự án dùng để bản địa hóa nội dung. Những chuỗi cố định trong mã, Info.plist và thông báo quyền cần chiến lược bản địa hóa phù hợp.
- **Tài nguyên riêng tư** như ảnh biên bản của khách hàng không thuộc Assets.xcassets. Chúng là **dữ liệu tạo lúc runtime**, cần lưu trong vùng dữ liệu của ứng dụng, kiểm soát truy cập, chính sách xóa và đồng bộ.

**Lỗi thường gặp:** ảnh xem được trong Preview của Xcode nhưng không xuất hiện khi chạy. Kiểm tra tên asset, target membership, asset catalog có được compile vào bundle đúng không, tên có bị đổi/khác chữ hoa chữ thường, hoặc framework đang tìm sai bundle.

## 9. Entitlements, quyền truy cập và signing: ba lớp khác nhau

Trong iOS, **khai báo mục đích sử dụng**, **năng lực được ký** và **quyền được người dùng cấp** là ba lớp khác nhau:

| Lớp | Quản lý ở đâu? | Ví dụ |
| --- | --- | --- |
| **Mô tả quyền trong Info.plist** | Target Info, build settings hoặc plist tường minh. | NSCameraUsageDescription giải thích lý do cần camera. |
| **Entitlement/capability** | Signing & Capabilities và .entitlements của target. | App Groups, Push Notifications, Associated Domains. |
| **Ủy quyền lúc chạy** | API hệ điều hành và lựa chọn người dùng. | Người dùng cho phép hoặc từ chối camera/vị trí/thông báo. |

Bật capability trong Xcode **không tự cấp quyền camera**. Viết NSCameraUsageDescription **không tự cho phép chạy nền**. Entitlements cũng phải tương thích với định danh app, Team, provisioning và các điều kiện hệ điều hành.

### 9.1. Tệp .entitlements có vai trò gì?

**.entitlements** là property list mô tả một số quyền đặc biệt được đưa vào quá trình ký. Xcode thường giúp tạo và chỉnh nó từ **Signing & Capabilities**. Với App Groups, phần minh họa có thể như sau:

~~~xml
<key>com.apple.security.application-groups</key>
<array>
    <string>group.com.example.fieldnotes.shared</string>
</array>
~~~

Đây chỉ là **đoạn bên trong tệp plist**, chưa phải một tệp XML hoàn chỉnh. Group identifier trên là ví dụ; khi dùng thật, nhóm phải đăng ký/cấu hình group phù hợp và cấp capability tương ứng cho **từng target cần truy cập**. Không dùng một group chung giữa Dev và Production nếu điều đó gây vô tình chia sẻ dữ liệu nghiệp vụ.

Build setting **CODE_SIGN_ENTITLEMENTS** có thể chỉ tới tệp entitlements của target. Khi có nhiều target hoặc configurations, kiểm tra **tệp nào thực sự được dùng khi ký**, và xác minh signing/provisioning tương thích. App extension có thể cần entitlement của chính nó.

### 9.2. Quyền camera, ảnh và vị trí

Với ví dụ biên bản kiểm tra:

- Nếu dùng API camera yêu cầu quyền, chuẩn bị chuỗi **NSCameraUsageDescription** giải thích mục đích và triển khai luồng xin quyền tại thời điểm hợp lý.
- Việc **chọn ảnh qua trình chọn ảnh hiện đại do hệ điều hành cung cấp** có thể không yêu cầu quyền truy cập toàn bộ thư viện ảnh. Nếu app muốn truy cập thư viện ảnh rộng hơn hoặc ghi ảnh vào thư viện hệ thống, phải kiểm tra API đang dùng và khai báo mục đích tương ứng (ví dụ **NSPhotoLibraryUsageDescription** hoặc **NSPhotoLibraryAddUsageDescription** khi áp dụng).
- Nếu gắn vị trí vào biên bản, xem xét **NSLocationWhenInUseUsageDescription** và xin quyền theo phạm vi thực tế. Quyền vị trí nền, nếu bắt buộc, có những yêu cầu riêng và không nên bật chỉ để “dự phòng”.
- Nếu từ chối quyền, ứng dụng phải xử lý mà không crash, có thông báo rõ và lối tiếp tục nếu nghiệp vụ cho phép.

Không thể kết luận một plugin Flutter/React Native tự xử lý đầy đủ khai báo iOS. Plugin có thể cung cấp hướng dẫn, nhưng **app target** vẫn cần cấu hình phù hợp và thử trên iPhone thật.

### 9.3. Background Modes không bảo đảm tác vụ nền chạy liên tục

Trong **Signing & Capabilities**, Xcode có thể cung cấp **Background Modes** cho một số kiểu hoạt động được iOS hỗ trợ. Tùy API, các khai báo liên quan có thể xuất hiện trong Info.plist hoặc yêu cầu cấu hình khác. Tuy nhiên:

1. Chỉ bật chế độ thật sự được sản phẩm sử dụng và phù hợp chính sách nền tảng.
2. Với công việc cần được hệ thống lập lịch, sử dụng API được hỗ trợ, chẳng hạn **BackgroundTasks**, với định danh và đăng ký đúng.
3. Thiết kế hàng đợi lưu ngoại tuyến có khả năng tiếp tục khi app mở lại; **không cam kết chạy chính xác một thời điểm tùy ý khi app bị đóng**.
4. Kiểm tra trên iPhone thật với các trạng thái app khác nhau, mức pin và điều kiện mạng; phiên debug gắn vào app có thể ảnh hưởng hành vi quan sát.

Ví dụ FieldNotes: khi người dùng bấm Lưu, dữ liệu phải được ghi vào database/tệp bền vững trước khi UI nói **“Đã lưu trên thiết bị”**. Sau đó hệ thống mới có thể lên lịch đồng bộ nếu điều kiện cho phép. **Target, scheme hoặc entitlement đúng không thay thế logic lưu, retry và xử lý xung đột**.

### 9.4. Signing và Bundle Identifier

Khi chạy app trên iPhone hoặc phân phối, Xcode dùng **Team, certificate, provisioning profile, bundle identifier và entitlements** theo quy trình ký của Apple. Tùy chế độ, có thể dùng **Automatically manage signing** hoặc cấu hình thủ công.

| Thành phần | Vai trò |
| --- | --- |
| **Team** | Đội/tài khoản nhà phát triển gắn với danh tính ký. |
| **Bundle identifier** | Định danh duy nhất của app/extension theo cấu hình. |
| **Signing certificate** | Chứng chỉ dùng trong quy trình ký theo loại build phù hợp. |
| **Provisioning profile** | Liên kết định danh, khả năng và điều kiện phân phối/thiết bị theo loại profile. |
| **Entitlements** | Những capability được đưa vào ứng dụng đã ký và phải tương thích với signing. |

Một bản chạy bằng Xcode trên iPhone cá nhân **không đồng nghĩa** đã đủ điều kiện phát hành qua App Store/TestFlight. Cần kiểm tra loại tài khoản, profile, quyền và điều kiện phân phối tại thời điểm đưa app ra kênh tương ứng.

### 9.5. Privacy manifest và SDK bên thứ ba

Ngoài Info.plist và entitlements, ứng dụng hoặc SDK có thể cần **PrivacyInfo.xcprivacy** để công bố các thông tin liên quan đến quyền riêng tư theo yêu cầu hiện hành của Apple. Một số SDK và cách sử dụng API còn thuộc phạm vi khai báo bổ sung. Không nên tự tạo một privacy manifest rỗng rồi coi là đã đáp ứng; cần kiểm tra:

- Dữ liệu nào được app/SDK thu thập, liên kết với người dùng hay dùng cho mục đích theo dõi.
- Những SDK trong build và trách nhiệm khai báo của nhà cung cấp.
- Các API yêu cầu giải thích mục đích sử dụng theo chính sách của Apple khi áp dụng.
- Tính khớp giữa manifest, hành vi thực, cấu hình app và thông tin quyền riêng tư khi phân phối.

Quy định phân phối và danh mục SDK có thể thay đổi theo thời gian, nên cần đối chiếu **tài liệu chính thức tại phiên bản SDK và thời điểm nộp ứng dụng**, không coi danh sách cố định trong bài là toàn bộ quy định.

## 10. SDK, Swift Package và phụ thuộc bên thứ ba trong project iOS

Xcode build ứng dụng dựa trên **iOS SDK** và các framework hệ thống. Dự án cũng có thể dùng thư viện riêng hoặc SDK của bên thứ ba. Phụ thuộc có thể được tích hợp qua **Swift Package Manager**, framework nhúng, CocoaPods hoặc cơ chế riêng theo dự án.

### 10.1. Tích hợp package đúng target

Ví dụ FieldNotes thêm package xử lý HTTP hoặc database. Các bước cần kiểm tra không dừng ở việc package xuất hiện trong Project Navigator:

1. Chọn đúng **repository/package identity**, phiên bản và nguồn phát hành có thể tin cậy.
2. Đọc điều kiện tương thích phiên bản iOS/Swift/Xcode, kiến trúc thiết bị và license.
3. Kiểm tra **package product** được thêm vào app target, test target hay framework target thực sự cần nó.
4. Kiểm tra mã **import** đúng module và build theo **configuration/scheme** dự kiến.
5. Xem package có kéo thêm **dependency bắc cầu**, resource bundles, scripts, entitlements hoặc thiết lập riêng tư hay không.
6. Thử build và chạy trên Simulator **và iPhone thật** nếu package liên quan camera, quyền, phần cứng hoặc hệ điều hành.

Swift Package thường có thông tin về phiên bản đã resolve để tái lập build (ví dụ **Package.resolved** trong vùng cấu hình Xcode/workspace theo cách dự án quản lý). Vị trí cụ thể có thể thay đổi; đội ngũ cần xác định cách kiểm soát phiên bản nhất quán trên máy phát triển và CI.

**Target Dependencies** không phải lúc nào cũng tương đương với **link/embed framework**. Một target có thể phụ thuộc vào target khác để biết thứ tự build nhưng vẫn cần khai báo module, framework hoặc resource đúng cách để sản phẩm hoạt động. Đối với framework động và extension, cần kiểm tra **đường nhúng và ký** tương ứng; đừng dùng thao tác “embed everything” như một giải pháp chung.

### 10.2. Tài nguyên của package khác tài nguyên app

Một package Swift có thể cung cấp ảnh, file JSON hoặc các tệp mô hình. Chúng có thể nằm trong **bundle của package**, không nằm trong **Bundle.main** của app. Khi muốn hiển thị asset của package, thư viện cần gọi API bundle đúng thay vì giả định tài nguyên đã được gộp vào Assets.xcassets của app.

Điều này cũng áp dụng với **unit test bundles** và **app extensions**. Một file được build vào test target không nhất thiết có mặt ở app đã phân phối; ngược lại, test đọc tài nguyên ứng dụng có thể cần cấu hình host/bundle phù hợp.

### 10.3. Dự án Flutter, React Native, Kotlin Multiplatform và hybrid

Dù UI được viết bằng Dart, JavaScript/TypeScript hay Kotlin chia sẻ, phần chạy iOS vẫn tương tác với **target, scheme, SDK, signing, Info.plist và entitlements** của dự án iOS.

| Công nghệ | Dự án iOS thường có gì? | Những điểm phải chú ý |
| --- | --- | --- |
| **Flutter** | iOS host project/workspace, thường có **Runner** và các tệp cấu hình/plugin do công cụ tạo hoặc quản lý. | Build configurations/flavors phải khớp Flutter toolchain, Pods/SPM nếu có, Info.plist, plugin camera và signing. |
| **React Native** | Native iOS app target, Xcode project/workspace và native modules/packages. | Bundle ID, schemes, integration của Pods/SPM tùy dự án, script phases, môi trường JS và quyền native. |
| **Kotlin Multiplatform** | iOS app target cùng module/framework chia sẻ từ Kotlin, tùy chiến lược tích hợp. | Module iOS phải link đúng framework, hỗ trợ kiến trúc/phiên bản OS và giữ cách quản lý resources/signing ở app target. |
| **Capacitor/hybrid** | iOS host app chứa WKWebView và bridge/plugin native. | Assets, plist/entitlements của native shell, build phases và native plugin dù giao diện được viết bằng web. |

**Không tùy tiện chỉnh file do framework tự sinh** mà chưa biết vòng đời của file. Một lần chạy lệnh regenerate/sync có thể ghi đè thay đổi; nên đặt cấu hình ở nơi framework khuyến nghị và xác minh các bước build tái tạo được trên CI. Khi thêm plugin đòi hỏi quyền camera hoặc chạy nền, cần kiểm tra cấu hình của **app iOS đích**, không chỉ mã Dart/TypeScript.

## 11. Kiểm tra project, scheme và build settings bằng Xcode

Để chẩn đoán nhanh khi cấu hình sai, nên thực hiện theo một chuỗi xác minh nhất quán.

### 11.1. Kiểm tra trong giao diện Xcode

1. Mở **đúng .xcodeproj hoặc .xcworkspace** của dự án.
2. Chọn project trong Project Navigator và xem danh sách **Targets** ở phần quản lý project.
3. Chọn **app target**; kiểm tra **General**, **Signing & Capabilities**, **Build Settings**, **Build Phases** và phần thông tin app theo cấu trúc Xcode đang dùng.
4. Xem **Build Configuration** đang được chọn khi Run/Test/Archive trong **Edit Scheme**.
5. Kiểm tra **PRODUCT_BUNDLE_IDENTIFIER**, đường dẫn **Info.plist**, **CODE_SIGN_ENTITLEMENTS**, app icon, deployment target và các build settings khác **sau khi các giá trị được kế thừa/ghi đè**.
6. Xác minh test targets thuộc Test action; asset và source files thực sự được build vào đúng bundle.
7. Chạy thử trên Simulator để phát hiện lỗi build, sau đó trên **iPhone thật** cho quyền, camera, thông báo, phần cứng và vòng đời.

Thay vì chỉ đọc giá trị ở cấp project, luôn chọn **đúng app target và build configuration**. Cấu hình ở cấp target có thể khác cấu hình project; một scheme có thể chọn target đúng nhưng cấu hình môi trường sai.

### 11.2. Dùng xcodebuild trên macOS

Trong thư mục chứa Xcode project, **các lệnh sau là ví dụ để người học thực hành trên Mac đã có Xcode**, không phải kết quả build được chạy trong bài:

~~~bash
# Liệt kê targets, build configurations và schemes mà project công bố.
xcodebuild -list -project FieldNotes.xcodeproj

# Xem các điểm chạy/test khả dụng của scheme.
xcodebuild -showdestinations \
  -project FieldNotes.xcodeproj \
  -scheme "FieldNotes Development"

# Xem các build settings đã được phân giải.
xcodebuild -showBuildSettings \
  -project FieldNotes.xcodeproj \
  -scheme "FieldNotes Development" \
  -configuration "Development-Debug"
~~~

Đọc kết quả **showBuildSettings** và đối chiếu chính xác:

~~~text
PRODUCT_BUNDLE_IDENTIFIER       -> app Dev hay Production?
INFOPLIST_FILE                  -> plist nguồn nào được dùng (nếu có)?
GENERATE_INFOPLIST_FILE         -> plist có được sinh tự động không?
CODE_SIGN_ENTITLEMENTS          -> tệp entitlement nào được áp dụng?
ASSETCATALOG_COMPILER_APPICON_NAME -> app icon nào?
IPHONEOS_DEPLOYMENT_TARGET      -> phiên bản iOS tối thiểu nào?
SWIFT_ACTIVE_COMPILATION_CONDITIONS -> điều kiện biên dịch gì?
~~~

Giá trị trên là **danh sách cần đối chiếu**, không phải bản output thật của Xcode. Một số settings có thể không có hoặc mang ý nghĩa khác tùy target và công cụ.

Ví dụ build cho **iOS Simulator** mà không cần ký để chạy trên thiết bị vật lý:

~~~bash
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme "FieldNotes Development" \
  -configuration "Development-Debug" \
  -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO \
  build
~~~

**Điều kiện:** tên scheme/configuration phải tồn tại và project phải hỗ trợ build cho Simulator. Một số dự án cần dùng **-workspace FieldNotes.xcworkspace** thay cho **-project FieldNotes.xcodeproj**; không ghép cả hai tùy tiện. Lệnh tắt signing ở trên **chỉ minh họa build Simulator**, không cho phép cài bản đó lên iPhone thật hoặc bỏ qua yêu cầu ký khi phân phối.

Để chạy test với Simulator đã tạo và có sẵn:

~~~bash
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme "FieldNotes Development" \
  -configuration "Development-Debug" \
  -destination 'platform=iOS Simulator,id=THAY_BANG_UDID_THAT' \
  test
~~~

Thay **THAY_BANG_UDID_THAT** bằng ID thiết bị Simulator do Xcode liệt kê; test targets phải được cấu hình trong **Test action** của scheme. Với test trên iPhone thật, cần chọn destination là iPhone đang được Xcode nhận và hoàn tất các yêu cầu signing/device trust.

### 11.3. Xác minh bản phát hành, không chỉ Debug

Khi chuẩn bị phát hành, cần chạy **Archive** bằng scheme/configuration sản xuất đã chủ định; kiểm tra:

- Bundle identifier và display name của app đúng môi trường.
- App icon và asset được đóng gói đúng.
- Phiên bản sản phẩm và số build phù hợp quy trình phát hành.
- Signing, provisioning và entitlements của **app và extension** khớp.
- Thông tin quyền truy cập, privacy manifest và các điều khoản phân phối phù hợp tính năng thực tế.
- Ứng dụng sử dụng **endpoint** dự kiến; không còn phụ thuộc máy phát triển, API thử hoặc cờ debug vô tình bật.
- Dữ liệu ngoại tuyến có quy trình **migration** và phục hồi khi nâng cấp phiên bản.

Không coi “bản Debug chạy trên Simulator” là bằng chứng sẵn sàng phát hành. Build phân phối có cấu hình tối ưu hóa, ký, runtime và tài nguyên có thể khác; những đường đi liên quan camera, mạng, lưu trữ hoặc app extension phải được kiểm tra với loại build phù hợp.

## 12. Những lỗi cấu trúc dự án thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| **Use of unresolved identifier / Cannot find type** sau khi thêm file Swift | File chưa thuộc app target hoặc module chưa được import/link. | Target Membership, Compile Sources, module import và dependencies. |
| **No such module** với package/framework | Package product chưa được link đúng target, workspace thiếu thành phần hoặc cấu hình không tương thích. | Đúng project/workspace, package version, target dependencies và link settings. |
| **Ảnh không xuất hiện khi chạy** | Asset bị sai tên, catalog không thuộc bundle, hoặc code tìm sai bundle. | Asset catalog, target/build phases, **Image(...)** và bundle thực tế. |
| **Icon Dev lại xuất hiện ở bản Production** | Scheme chọn sai configuration hoặc app icon build setting chưa gắn với biến môi trường. | Edit Scheme, resolved **ASSETCATALOG_COMPILER_APPICON_NAME**, archive thực tế. |
| **Ứng dụng Dev thay thế ứng dụng Production** | Hai bản dùng cùng bundle identifier. | **PRODUCT_BUNDLE_IDENTIFIER** của đúng configuration, signing và package cài trên iPhone. |
| **App gửi API sang môi trường sai** | Run scheme/configuration chưa đổi, biến trong plist không expand, hoặc mã dùng giá trị mặc định. | Scheme → resolved setting → Info.plist đã build → runtime configuration. |
| **App crash khi xin camera/vị trí** | Thiếu chuỗi mô tả quyền, sai API hoặc trạng thái quyền không được xử lý. | Info.plist của app đã build, log trên thiết bị và luồng xin quyền. |
| **Provisioning profile không khớp** | Bundle ID, Team, certificate hoặc entitlement không tương thích. | Signing & Capabilities của target/configuration và thông báo lỗi Xcode. |
| **Test không xuất hiện trong menu Test** | Test target không thuộc Test action của scheme hoặc sai test host. | Edit Scheme → Test, target membership và test settings. |
| **Widget không đọc được dữ liệu app** | App và extension không chia sẻ container/capability đúng hoặc chỉ truyền state trong bộ nhớ. | App Groups entitlement của từng target, storage và lifecycle extension. |
| **Bản Release gặp lỗi khác Debug** | Optimization, build flags, link/embed, quyền, signing hoặc đường mạng khác. | Build bằng đúng Production-Release và chẩn đoán artifact/runtime. |
| **CI không tìm thấy scheme** | Scheme chỉ lưu ở vùng cá nhân, chưa Shared hoặc pipeline mở sai workspace. | **xcshareddata/xcschemes**, repository, lệnh xcodebuild -list. |

### 12.1. Một quy trình truy lỗi cấu hình

~~~mermaid
flowchart TD
    A["Triệu chứng: app hoặc môi trường sai"] --> B{"Scheme đang chọn đúng?"}
    B -->|Chưa| C["Chọn/kiểm tra Scheme"]
    B -->|Đúng| D{"Target và configuration đúng?"}
    C --> D
    D -->|Chưa| E["Sửa Build/Test/Archive action"]
    D -->|Đúng| F["Xem build settings đã resolve"]
    E --> F
    F --> G{"Bundle ID, asset, plist, entitlement đúng?"}
    G -->|Chưa| H["Sửa target/.xcconfig/asset/capabilities"]
    G -->|Đúng| I["Build và kiểm tra app thật"]
    H --> I
    I --> J["Ghi kết quả, chạy test hồi quy"]
~~~

Không nên xóa DerivedData, đổi mọi setting hoặc tạo project mới như phản ứng đầu tiên. Những thao tác đó đôi khi làm triệu chứng biến mất tạm thời nhưng không xác định được nguyên nhân. Hãy kiểm tra **giá trị resolved và sản phẩm build cụ thể**, rồi chỉ sửa thành phần có bằng chứng sai.

## 13. Tình huống thực hành: tổ chức dự án FieldNotes Dev/Production

Giả sử nhóm phát triển **FieldNotes**, ứng dụng iOS cho kỹ thuật viên ghi biên bản kiểm tra thiết bị. Ứng dụng có thể **chụp tối đa 3 ảnh thử nghiệm**, ghi dữ liệu vào bộ nhớ cục bộ khi mất mạng, đồng bộ lại khi kết nối phục hồi và hiển thị **“Chờ đồng bộ”** cho các bản ghi chưa được máy chủ xác nhận.

Yêu cầu dự án:

- Dùng **Swift/SwiftUI** để viết app chính. Có unit test cho logic trạng thái và UI test cho luồng nhập biên bản.
- Môi trường **Development** sử dụng host thử nghiệm **api-dev.example.invalid**; **Production** sử dụng **api.example.invalid**. Đây là địa chỉ minh họa, không có backend thật.
- Bản Development có tên **FieldNotes DEV** và icon DEV, có thể cài song song với bản Production trong cấu hình signing hợp lệ.
- Cả hai môi trường phải xin quyền camera theo đúng nhu cầu. Không giả định app được phép chạy tác vụ đồng bộ nền mọi thời điểm.
- Nhóm muốn giữ được cấu hình để người khác build lại bằng Xcode hoặc CI, và có thể kiểm tra môi trường nào thực sự được đóng gói.

### 13.1. Nhiệm vụ 1 — Lập sơ đồ target và scheme

Hãy đề xuất danh sách target cần có; với từng target, ghi **build product**, mã nguồn, tài nguyên, bundle ID và các dependencies quan trọng. Thiết kế scheme để thực hiện **Run, Test và Archive** mà không trộn Dev với Production.

Nêu rõ vì sao không thể chỉ tạo hai scheme trùng target/configuration rồi kết luận đã có hai ứng dụng độc lập.

### 13.2. Nhiệm vụ 2 — Cấu hình môi trường

Tạo bản thiết kế các build configurations theo hai chiều **Development/Production** và **Debug/Release**. Liệt kê:

| Thuộc tính cần thiết kế | Development | Production |
| --- | --- | --- |
| Bundle Identifier | ? | ? |
| Display Name | ? | ? |
| App Icon Set | ? | ? |
| API Host | ? | ? |
| Scheme dùng khi Run/Archive | ? | ? |
| Phương án Signing | ? | ? |

Đề xuất cách phân tách **Common.xcconfig**, các file môi trường và các configuration files. Giải thích vì sao không thể lưu khóa bí mật backend như một giá trị trong Info.plist.

### 13.3. Nhiệm vụ 3 — Chọn tài nguyên và quyền đúng

Xác định nơi lưu:

1. App icon và hình minh họa trạng thái **Chờ đồng bộ**.
2. Các chuỗi giao diện cần bản địa hóa.
3. Chuỗi giải thích quyền camera.
4. Ảnh kỹ thuật viên mới chụp và biên bản chưa gửi.
5. Thông tin về App Group nếu trong tương lai có widget hiển thị số biên bản chờ gửi.

Phân biệt **resource được đóng gói sẵn** với **dữ liệu runtime cần lưu bền vững**. Nếu chọn thêm widget extension, hãy xác định quyền và storage của extension thay vì giả định dùng chung trực tiếp đối tượng trong app.

### 13.4. Nhiệm vụ 4 — Kiểm chứng trên công cụ

Viết một kế hoạch kiểm thử gồm ít nhất:

- Một phép kiểm chứng **scheme và build configuration** được chọn đúng.
- Một phép kiểm chứng **resolved bundle ID, Info.plist và app icon** cho mỗi môi trường.
- Một phép kiểm chứng **app được build và cài trên iPhone thật** với signing/Developer Mode hợp lệ.
- Một kiểm thử khi **từ chối quyền camera**.
- Một kiểm thử **lưu biên bản khi offline, đóng/mở app rồi đồng bộ lại**.
- Một phép kiểm tra **test targets thực sự được chạy** từ Test action hoặc CI.

Đối với mỗi phép kiểm, nêu **điều kiện đầu vào, công cụ, kết quả kỳ vọng và bằng chứng cần lưu**. Nếu chưa có Mac/Xcode hoặc iPhone thật, mô tả phần chưa thể thực hiện; không đánh dấu PASS cho thao tác chưa chạy.

### 13.5. Gợi ý tự đối chiếu

Một phương án hợp lý có thể dùng **một app target**, hai **test targets**, hai scheme chia sẻ và bốn build configurations. Các giá trị Development/Production cần được xác định thông qua **build settings đã resolve** và **bundle thực tế**, với bundle ID khác nhau nếu muốn cài song song. **Assets.xcassets** dành cho tài nguyên giao diện đóng gói; **ảnh biên bản** và hàng đợi đồng bộ phải được lưu vào storage/runtime phù hợp. **Info.plist** mô tả quyền; việc xin quyền vẫn diễn ra lúc chạy. Nếu có widget, cần extension target và cơ chế chia sẻ dữ liệu được hệ điều hành hỗ trợ. Một bản build thành công trên Simulator chưa chứng minh hành vi camera/permission/offline trên iPhone thật.

## 14. Checklist trước khi bàn giao hoặc phát hành

- [ ] Project/workspace đang mở đúng và các schemes cần cho nhóm/CI đã được chia sẻ.
- [ ] Mỗi target có loại sản phẩm, bundle ID, build phases và dependencies rõ ràng.
- [ ] Mã nguồn, resources và test files thuộc đúng target; không có tài nguyên thiếu hoặc bị nhúng trùng ngoài ý muốn.
- [ ] Run/Test/Archive actions của mỗi scheme dùng đúng target và build configuration.
- [ ] Development và Production được phân biệt bằng cấu hình có thể kiểm tra, không chỉ bằng tên scheme.
- [ ] Giá trị .xcconfig đã được liên kết với configurations và kiểm tra ở mức **resolved build settings**.
- [ ] Info.plist cuối cùng có metadata và mô tả quyền phù hợp; không chứa bí mật có đặc quyền.
- [ ] App icon, màu, hình ảnh và chuỗi bản địa hóa hiển thị chính xác trên thiết bị mục tiêu.
- [ ] Signing, Team, provisioning và entitlements khớp với app/extensions và kiểu phân phối.
- [ ] Các package/SDK đã được kiểm tra phiên bản, target integration, license và yêu cầu riêng tư.
- [ ] Thử nghiệm camera, trạng thái quyền, dữ liệu ngoại tuyến và vòng đời đã được thực hiện trên iPhone thật khi sản phẩm cần chúng.
- [ ] Test targets chạy được theo scheme và kết quả kiểm thử có thể tái hiện trên CI.
- [ ] Release/Archive không trỏ nhầm endpoint thử nghiệm, không còn phụ thuộc máy phát triển và có version/build number phù hợp.
- [ ] Có phương án nâng cấp dữ liệu cục bộ và xử lý lỗi khi ứng dụng chuyển nền hoặc mất mạng.

## 15. Tài liệu tham khảo

Khi thiết lập project thật, nên đối chiếu tài liệu theo phiên bản **Xcode, iOS SDK và framework** đang dùng:

- [Apple Developer – Xcode](https://developer.apple.com/xcode/) và [Xcode Documentation](https://developer.apple.com/documentation/xcode/) — cấu trúc Xcode project, build settings, schemes, test, signing và archive.
- [Apple – Information Property List](https://developer.apple.com/documentation/bundleresources/information-property-list) — metadata trong Info.plist và khai báo hệ thống.
- [Apple – Asset Catalogs](https://developer.apple.com/documentation/xcode/asset-catalogs) — quản lý tài nguyên giao diện, màu và app icon.
- [Apple – Signing and Capabilities](https://developer.apple.com/documentation/xcode/configuring-app-capabilities) — capabilities và các thiết lập signing liên quan.
- [Apple – Swift Package Manager](https://www.swift.org/package-manager/) — quản lý packages và dependencies.
- [Android Developers – App Architecture](https://developer.android.com/topic/architecture) — tham khảo khi tổ chức phần dùng chung giữa Android và iOS trong sản phẩm đa nền tảng.
- [Flutter – Build and release an iOS app](https://docs.flutter.dev/deployment/ios), [React Native – Publishing to Apple App Store](https://reactnative.dev/docs/publishing-to-app-store) — cấu hình và đóng gói phần iOS của ứng dụng đa nền tảng.

**Ghi nhớ:** một dự án iOS có nhiều lớp quyết định sản phẩm cuối: **project/workspace** tổ chức build; **target** xác định những gì được đóng gói; **scheme** chọn hành động; **build configuration/.xcconfig** xác định thiết lập; **asset catalog và Info.plist** cung cấp tài nguyên/metadata; **entitlements và signing** quyết định khả năng cài đặt và truy cập tính năng. Chỉ khi kiểm tra được mối liên hệ giữa các lớp đó, nhóm mới có thể tự tin chạy, kiểm thử và phát hành đúng phiên bản ứng dụng trên iPhone.
