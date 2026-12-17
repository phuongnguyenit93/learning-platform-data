# Chuẩn bị Xcode, iOS SDK và công cụ phát triển trên macOS

## 1. Mục tiêu và phạm vi

Để phát triển một ứng dụng iPhone/iPad bằng công cụ gốc của Apple, nhóm cần một môi trường **macOS + Xcode + iOS SDK + trình mô phỏng hoặc thiết bị thật** hoạt động nhất quán. Việc cài Xcode chỉ là bước đầu: còn phải hiểu phiên bản SDK, runtime của Simulator, bộ công cụ dòng lệnh, hệ thống ký mã, thư viện phụ thuộc, công cụ kiểm thử và cách chuẩn bị build có thể lặp lại.

Bài học thuộc chủ đề **Môi trường phát triển** của chương trình phát triển ứng dụng di động Android và iOS. Mục tiêu là thiết lập môi trường iOS phục vụ **thiết kế, lập trình, kiểm thử và phát hành**, đồng thời hiểu giới hạn của SDK gốc khi sau này cân nhắc Flutter, React Native hoặc các giải pháp đa nền tảng. Các hệ thống dùng công nghệ đa nền tảng nhưng cần biên dịch, ký và phân phối bản iOS vẫn phụ thuộc vào công cụ, chứng chỉ và quy định của hệ sinh thái Apple.

Sau bài này, người học có thể:

1. Chọn máy Mac, phiên bản macOS/Xcode và iOS SDK phù hợp với mục tiêu sản phẩm.
2. Cài Xcode, các thành phần bổ sung và kiểm tra đường dẫn toolchain bằng Terminal.
3. Tạo, build, chạy ứng dụng Swift/SwiftUI trên iOS Simulator và thiết bị thật.
4. Cấu hình tài khoản phát triển, Team, Bundle Identifier và ký ứng dụng cho từng môi trường.
5. Thiết lập phụ thuộc, kiểm thử, gỡ lỗi, profiling và một quy trình build có thể tái lập.
6. Xử lý lỗi thường gặp mà không xóa dữ liệu hoặc làm hỏng cấu hình phát triển hiện có.

**Lưu ý về phiên bản:** Apple thay đổi yêu cầu macOS tối thiểu, phiên bản Xcode, SDK, runtime mô phỏng và quy tắc phát hành theo thời gian. Bài không khóa vào một cặp phiên bản cố định. Trước khi cài đặt hoặc chuẩn bị nộp ứng dụng, phải kiểm tra **bảng tương thích Xcode–macOS, tài liệu hỗ trợ thiết bị và yêu cầu App Store Connect hiện hành** trên trang chính thức của Apple.

## 2. Hiểu các thành phần của môi trường iOS

| Thành phần | Vai trò | Điều dễ nhầm |
|---|---|---|
| **macOS** | Hệ điều hành máy chủ để chạy Xcode và công cụ phát triển iOS | Dung lượng trống, phiên bản macOS và kiến trúc chip ảnh hưởng việc cài Xcode. |
| **Xcode** | IDE chính thức, quản lý project/workspace, build, chạy, debug, test, archive | Cài đặt Xcode đầy đủ khác với chỉ cài Command Line Tools. |
| **iOS SDK** | API, thư viện và công cụ cho mục tiêu biên dịch iOS | SDK đi cùng Xcode; không phải chính là hệ điều hành trên iPhone. |
| **Swift toolchain** | Trình biên dịch, các công cụ của ngôn ngữ Swift | Phiên bản Swift được dùng có quan hệ với toolchain Xcode được chọn. |
| **iOS Simulator** | Môi trường giả lập thiết bị iOS chạy trên máy Mac | Simulator không thay thế thiết bị thật để kiểm tra pin, phần cứng, quyền và hiệu năng. |
| **Simulator runtime** | Hệ điều hành mô phỏng được cài riêng cho từng phiên bản được hỗ trợ | Có Xcode nhưng chưa có runtime tương ứng vẫn không khởi tạo được thiết bị mô phỏng đó. |
| **Command Line Tools (CLT)** | Git, trình biên dịch và các tiện ích dòng lệnh của Apple | CLT riêng lẻ không cung cấp đầy đủ công cụ xây dựng/chạy ứng dụng iOS như bản Xcode hoàn chỉnh. |
| **Apple Account / Development Team** | Xác thực và quản lý khả năng ký, chạy và phân phối ứng dụng | Đăng nhập IDE chưa đồng nghĩa có mọi quyền phân phối lên App Store. |
| **Certificates, App IDs, provisioning profiles** | Liên kết danh tính ký, ứng dụng, thiết bị/khả năng theo cách phân phối | Phải phân biệt ký bản phát triển, thử nghiệm và phát hành. |
| **Swift Package Manager (SPM)** | Quản lý phần lớn phụ thuộc Swift hiện đại | Phiên bản phụ thuộc phải được khóa/quản lý nhất quán giữa các máy và CI. |
| **Instruments, XCTest/Swift Testing** | Đo hiệu năng, gỡ lỗi, chạy kiểm thử | Có thể phải kết hợp nhiều công cụ; kiểm thử trong Simulator chưa đủ cho mọi tính năng. |

Có thể hình dung đường đi cơ bản:

~~~mermaid
flowchart TD
    A["Máy Mac và macOS tương thích"] --> B["Xcode đầy đủ + Swift toolchain"]
    B --> C["Project, cấu hình build và phụ thuộc"]
    C --> D["iOS SDK + compiler + linker"]
    D --> E{"Mục tiêu chạy"}
    E --> F["iOS Simulator + runtime"]
    E --> G["Thiết bị iPhone/iPad thật"]
    G --> H["Team, signing và quyền thiết bị"]
    F --> I["Debug, test và profiling"]
    H --> I
    I --> J["Archive và kênh phân phối phù hợp"]
~~~

## 3. Khảo sát máy Mac và lựa chọn phiên bản

### 3.1. Kiểm tra phần cứng, hệ điều hành và tài nguyên

Trước khi tải Xcode, ghi lại:

- **Phiên bản macOS** và phiên bản mới nhất mà máy Mac được hỗ trợ chính thức.
- **Kiến trúc phần cứng**: Apple Silicon hoặc Intel; một số thư viện nhị phân bên thứ ba có thể chỉ có một kiến trúc.
- **Dung lượng trống**: ngoài gói Xcode còn có các runtime Simulator, bộ nhớ đệm build, DerivedData, archive và nhiều phiên bản Xcode.
- **RAM và hiệu năng máy**: chạy nhiều Simulator, debug và bộ phân tích hiệu năng có thể tiêu tốn nhiều bộ nhớ.
- **Quyền cài ứng dụng**: máy thuộc doanh nghiệp/trường học có thể chịu chính sách quản trị hoặc hạn chế cài đặt.
- **Yêu cầu sản phẩm**: iOS tối thiểu cần hỗ trợ, thiết bị thực tế của người dùng và phiên bản SDK cần để truy cập API.

Trên macOS, có thể mở **Apple menu → About This Mac** và **System Settings → General → Storage**. Trong Terminal, kiểm tra cơ bản:

~~~bash
sw_vers
uname -m
df -h /
~~~

Kết quả **arm64** thường cho biết Terminal đang chạy theo kiến trúc Apple Silicon; kết quả **x86_64** có thể là Mac Intel hoặc một tiến trình đang chạy dưới lớp tương thích, nên đối chiếu thêm với thông tin phần cứng. Không quyết định chiến lược kiến trúc chỉ từ một dòng kết quả.

Nếu một máy đang sử dụng ổn định cho dự án cũ, hãy kiểm tra tính tương thích trước khi nâng cấp macOS/Xcode: việc nâng cấp có thể kéo theo thay đổi compiler, SDK, mã ký và simulator. Không nên nâng cấp cả đội vào giữa một bản phát hành quan trọng khi chưa có phương án kiểm thử và rollback phù hợp.

### 3.2. Phân biệt bốn loại phiên bản

| Khái niệm | Ý nghĩa | Ví dụ lựa chọn |
|---|---|---|
| **Phiên bản Xcode** | Bản IDE/toolchain được cài trên Mac | Chọn bản ổn định tương thích với macOS và yêu cầu phát hành. |
| **iOS SDK version** | Bộ API dùng khi biên dịch | Theo bộ SDK được đóng gói cùng bản Xcode đang chọn. |
| **Deployment target** | Phiên bản iOS tối thiểu ứng dụng cam kết hỗ trợ | Chọn theo tập thiết bị và nhu cầu sản phẩm thực tế. |
| **Phiên bản iOS của Simulator/thiết bị** | Hệ điều hành mà ứng dụng thực sự chạy để thử nghiệm | Có thể kiểm tra trên nhiều phiên bản iOS trong phạm vi hỗ trợ. |

Biên dịch với SDK mới **không có nghĩa ứng dụng chỉ chạy được trên phiên bản iOS mới đó**. Nếu API mới chỉ tồn tại từ một phiên bản nhất định, ứng dụng phải kiểm tra tính sẵn có hoặc cung cấp phương án thay thế cho phiên bản cũ. Ngược lại, **deployment target thấp** không tự bảo đảm mọi API và thư viện đều chạy được trên iOS cũ.

Đặc biệt với môi trường phát hành, Apple có thể yêu cầu bản build được tạo bằng phiên bản Xcode/SDK tối thiểu theo mốc thời gian. Tra cứu yêu cầu hiện hành trong Apple Developer và App Store Connect trước khi nộp.

## 4. Cài Xcode và các thành phần cần thiết

### 4.1. Chọn kênh cài đặt

Có hai cách phổ biến:

1. **Mac App Store:** tìm ứng dụng **Xcode** của Apple, kiểm tra macOS tương thích và cài đặt. Phù hợp với nhiều máy làm việc dùng một bản ổn định.
2. **Apple Developer Downloads:** tải bản Xcode phù hợp từ kênh nhà phát triển chính thức. Phù hợp khi dự án cần một phiên bản cụ thể hoặc phải giữ nhiều phiên bản song song.

Với bản tải độc lập, làm theo hướng dẫn đóng gói/cài đặt của Apple và đặt ứng dụng vào thư mục **Applications** trước khi chọn toolchain. Tránh tải Xcode từ website chia sẻ phần mềm không rõ nguồn gốc. Khi có nhiều bản, đặt tên dễ nhận biết và ghi rõ bản nào đang sử dụng cho từng dự án.

Không tự động cài bản beta cho môi trường phát hành ổn định chỉ để có SDK mới. Bản beta hữu ích khi đánh giá khả năng tương thích tương lai nhưng phải được thử riêng.

### 4.2. Mở Xcode lần đầu

Mở Xcode từ Applications, xác nhận thỏa thuận sử dụng và cho phép cài đặt các thành phần bổ sung do Xcode yêu cầu. Tùy phiên bản, ứng dụng có thể đề xuất tải thêm **platform support / Simulator runtime**. Chỉ chọn runtime cần cho phiên bản iOS định kiểm thử để tránh tiêu tốn nhiều dung lượng.

Trong **Xcode → Settings**, xem các mục liên quan đến **Platforms/Components**, **Accounts** và **Locations** tùy phiên bản Xcode. Tên tab có thể thay đổi, nên dựa vào mô tả của giao diện đang có.

### 4.3. Chọn Xcode đang được dùng bởi Terminal

Trong Terminal:

~~~bash
xcode-select -p
xcodebuild -version
xcrun --find swift
swift --version
xcodebuild -showsdks
~~~

Kết quả cần kiểm tra: đường dẫn developer trỏ tới bản Xcode mong muốn; **xcodebuild -version** trả về bản Xcode; danh sách SDK có mục tiêu iOS phù hợp. Nếu đường dẫn chỉ tới Command Line Tools, một số lệnh build iOS có thể không chạy đúng dù trình biên dịch Swift vẫn khả dụng.

Ví dụ khi bản Xcode mong muốn nằm ở đường dẫn mặc định:

~~~bash
sudo xcode-select --switch /Applications/Xcode.app/Contents/Developer
xcode-select -p
xcodebuild -version
~~~

Đổi đường dẫn ở lệnh trên nếu ứng dụng Xcode có tên khác. **sudo** yêu cầu quyền quản trị và thay đổi lựa chọn developer directory ở mức máy; không chạy tùy tiện trên máy dùng chung. Trong phiên Terminal cần dùng riêng một bản Xcode, có thể đặt biến môi trường **DEVELOPER_DIR** trỏ đến thư mục Developer tương ứng, không cần đổi lựa chọn toàn hệ thống.

Nếu Xcode yêu cầu hoàn tất bước cài đặt công cụ sau khi mở, hãy thực hiện lời nhắc chính thức. Trong một số tình huống cài đặt tự động, quản trị viên có thể cần:

~~~bash
sudo xcodebuild -runFirstLaunch
~~~

Chỉ chạy khi môi trường thực sự cần và đã chọn đúng Xcode. Không xem việc lặp lệnh với quyền quản trị như cách chữa mọi lỗi build.

### 4.4. Command Line Tools có đủ không?

Lệnh sau cài **Command Line Tools** nếu máy chưa có:

~~~bash
xcode-select --install
~~~

CLT hữu ích cho Git và nhiều tác vụ dòng lệnh, nhưng **không thay thế Xcode đầy đủ** khi cần iOS SDK, Simulator, giao diện quản lý project, thiết bị hoặc archive ứng dụng iOS. Nếu đã cài Xcode đầy đủ và **xcode-select -p** trỏ đúng vào Xcode, không cần cài lại CLT chỉ để build iOS.

## 5. Cài và kiểm tra iOS Simulator

### 5.1. Simulator là gì và cần tải gì?

**Simulator** cho phép chạy một môi trường iPhone/iPad mô phỏng trên macOS. Để dùng, thường cần cả:

- **Simulator app**, nằm trong bộ công cụ Xcode.
- **iOS Simulator runtime** cho phiên bản iOS cần thử, có thể tải qua Xcode theo danh sách nền tảng hỗ trợ.
- **Thiết bị mô phỏng** (*simulated device*) với kiểu máy, runtime và cấu hình cụ thể.

Sau khi chọn/tải runtime phù hợp, mở **Xcode → Window → Devices and Simulators → Simulators** để xem hoặc tạo thiết bị mô phỏng. Có thể khởi chạy **Simulator** từ Xcode hoặc Terminal:

~~~bash
open -a Simulator
xcrun simctl list runtimes
xcrun simctl list devices available
~~~

Nếu chưa có thiết bị ở phiên bản iOS mong muốn, xem lại danh sách runtime và tình trạng tải trong Xcode. Không suy ra “SDK hỏng” chỉ từ việc không thấy một kiểu iPhone trong danh sách.

### 5.2. Lựa chọn thiết bị mô phỏng cho kiểm thử

Không chỉ chọn chiếc iPhone mới nhất. Một bộ kiểm thử cân bằng thường cần:

- Màn hình nhỏ và màn hình lớn để kiểm tra bố cục, bàn phím và vùng an toàn.
- Phiên bản iOS tối thiểu mà sản phẩm cam kết hỗ trợ, nếu runtime và Xcode cho phép.
- Phiên bản iOS mới đang được người dùng mục tiêu sử dụng.
- Chế độ sáng/tối, Dynamic Type, ngôn ngữ, quyền truy cập và trạng thái không có kết nối.
- iPad hoặc chế độ nhiều cửa sổ nếu sản phẩm hỗ trợ.

Simulator hữu ích để kiểm tra nhanh UI, điều hướng, khôi phục trạng thái và nhiều bài UI test. Tuy nhiên, camera, cảm biến, hiệu năng, quản lý pin, nhiệt độ, kết nối ngoại vi, push notification và các quyền/hành vi hệ thống có thể khác thiết bị thật. **Không lấy tốc độ Simulator làm số đo hiệu năng đại diện cho iPhone thực tế**.

## 6. Tạo ứng dụng iOS đầu tiên bằng Xcode

### 6.1. Khởi tạo project

Trong Xcode chọn **File → New → Project**, chọn mẫu **iOS App** phù hợp. Ở màn hình cấu hình:

| Trường | Ý nghĩa và gợi ý |
|---|---|
| **Product Name** | Tên ứng dụng trong project, ví dụ FieldNotes. |
| **Team** | Nhóm phát triển dùng để ký; có thể chưa cần cho một số tác vụ Simulator. |
| **Organization Identifier** | Định danh tổ chức theo quy ước tên miền đảo ngược, ví dụ com.example. |
| **Bundle Identifier** | Định danh ứng dụng riêng, thường kết hợp organization identifier và product name. |
| **Interface** | SwiftUI hoặc UIKit tùy template và mục tiêu bài học. |
| **Language** | Swift. |
| **Tests / Storage** | Chọn thành phần theo khả năng và mục tiêu project, không tạo cấu hình ngoài nhu cầu. |

Tên trường và các lựa chọn trong wizard có thể thay đổi theo bản Xcode. Đặt Bundle Identifier ổn định, rõ phạm vi môi trường; không dùng identifier của tổ chức khác. Nếu dự án có app phát triển, staging và production, cân nhắc tách identifier/cấu hình theo chiến lược ký và dịch vụ backend.

### 6.2. Hiểu cấu trúc project cơ bản

Trong project SwiftUI mới, các thành phần thường gồm:

- **App entry point:** điểm khởi tạo ứng dụng, thường dùng khai báo SwiftUI App.
- **Views:** màn hình và các thành phần hiển thị.
- **Assets:** biểu tượng, màu, ảnh và tài nguyên.
- **Configuration / Info:** metadata ứng dụng, deployment target và mô tả quyền theo nhu cầu.
- **Targets:** app, unit test, UI test hoặc các extension nếu có.
- **Schemes:** tập hợp cấu hình để build/run/test/archive.

Ví dụ ứng dụng SwiftUI tối thiểu, tự chứa:

~~~swift
import SwiftUI

@main
struct FieldNotesApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct ContentView: View {
    var body: some View {
        VStack(spacing: 12) {
            Text("Xin chào, iOS!")
                .font(.title)
            Text("Môi trường Xcode đã sẵn sàng.")
        }
        .padding()
    }
}
~~~

Đây là mẫu minh họa; nếu Xcode đã tạo một entry point và ContentView sẵn, hãy chỉnh sửa các tệp hiện có phù hợp. **Không khai báo hai entry point có @main** trong cùng một target ứng dụng.

### 6.3. Build và Run trên Simulator

Chọn scheme của ứng dụng ở thanh công cụ Xcode, chọn một **iOS Simulator** có runtime sẵn, sau đó **Product → Run** hoặc phím tắt tương ứng trên macOS.

Đánh giá ít nhất bốn kết quả:

1. Build hoàn tất mà không có lỗi compiler hoặc linker.
2. Simulator mở và cài ứng dụng.
3. Ứng dụng hiển thị màn hình dự kiến, phản hồi được thao tác.
4. Xcode gắn debugger và có thể quan sát log/breakpoint trong lúc chạy.

Nếu build thất bại, phân biệt lỗi cú pháp Swift, dependency, cấu hình target, SDK không có, xung đột kiến trúc hoặc vấn đề ký mã. Với mục tiêu Simulator, không nên mặc định cho rằng mọi lỗi build đều do chứng chỉ phân phối.

## 7. Dùng công cụ dòng lệnh của Xcode

Làm việc trong Terminal giúp kiểm tra môi trường, xác định đúng scheme và tái hiện lỗi trên CI. Các lệnh sau giả định Terminal được chạy trên **máy Mac đã cài Xcode**, ở thư mục chứa project minh họa **FieldNotes.xcodeproj**; thay tên theo project thực tế.

~~~bash
# Xác minh bộ công cụ
xcodebuild -version
xcodebuild -showsdks

# Xem project, target và scheme
xcodebuild -list -project FieldNotes.xcodeproj

# Build cho một thiết bị Simulator chung; không phụ thuộc tên iPhone cụ thể
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath ./build/DerivedData \
  build
~~~

Muốn chạy test trên một simulator cụ thể, phải chọn **destination hợp lệ** có runtime đã được cài, đồng thời scheme có test target phù hợp. Có thể liệt kê môi trường:

~~~bash
xcrun simctl list devices available
xcrun simctl list runtimes
~~~

Ví dụ cú pháp test với thiết bị có sẵn, thay **DEVICE_NAME** bằng đúng tên hiển thị:

~~~bash
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,name=DEVICE_NAME' \
  test
~~~

Nếu project quản lý qua workspace, dùng lựa chọn **-workspace** cùng tên workspace thay cho **-project**. Scheme phải được cấu hình và chia sẻ phù hợp nếu chạy trên máy khác hoặc CI. Không phải mọi project đều có test target khi mới tạo; lệnh test chỉ chạy được khi đã cấu hình.

**Lưu ý về đường dẫn build:** tùy chọn **-derivedDataPath ./build/DerivedData** chỉ dùng để minh họa nơi lưu sản phẩm build; thư mục này có thể rất lớn và không nên commit vào Git. Build qua IDE có thể dùng DerivedData mặc định ở vị trí khác.

## 8. Tài khoản Apple, Team và ký ứng dụng

### 8.1. Vì sao Simulator và iPhone thật khác nhau?

Khi chạy trên Simulator, Xcode thường không cần cùng chuỗi ký và cấp quyền như chạy trên iPhone thật. Để cài trên **thiết bị thật**, ứng dụng phải đáp ứng yêu cầu ký, định danh bundle và provisioning tương ứng.

Các khái niệm cần phân biệt:

- **Apple Account:** tài khoản đăng nhập dịch vụ Apple/Xcode.
- **Development Team:** cá nhân hoặc tổ chức có quyền phát triển, ký hay phân phối trong một phạm vi nhất định.
- **Bundle Identifier / App ID:** định danh ứng dụng và các khả năng được cấu hình.
- **Signing certificate:** danh tính ký mã.
- **Provisioning profile:** thông tin liên kết ứng dụng, loại phân phối, chứng chỉ, quyền và trong một số trường hợp thiết bị.
- **Entitlements / Capabilities:** các khả năng hệ thống mà app được cấp quyền dùng theo điều kiện của Apple.

Trong Xcode, mở **Settings → Accounts** để thêm tài khoản khi cần. Trong target ứng dụng, xem **Signing & Capabilities**, chọn Team phù hợp và cân nhắc **Automatically manage signing** để Xcode quản lý các thành phần hỗ trợ. Tên menu có thể thay đổi theo phiên bản.

Tài khoản Apple cá nhân có thể đủ cho một số thử nghiệm phát triển giới hạn trên thiết bị của chính mình, nhưng điều kiện ký, thời hạn provisioning và các capability bị giới hạn. **Phát hành lên App Store, dùng TestFlight và một số dịch vụ/capability yêu cầu tư cách thành viên, vai trò hoặc quyền tương ứng trong Apple Developer Program.** Không suy ra đã có quyền phân phối chỉ vì đăng nhập Xcode thành công.

### 8.2. Chạy trên iPhone/iPad thật

Quy trình khái quát:

1. Cập nhật Xcode/OS theo bảng tương thích; kiểm tra cáp hoặc kết nối phát triển được hỗ trợ.
2. Mở khóa iPhone/iPad và kết nối với Mac; xác nhận **Trust This Computer** nếu hệ thống yêu cầu.
3. Bật **Developer Mode** trên thiết bị iOS khi hệ điều hành yêu cầu và làm theo hướng dẫn khởi động lại/xác nhận.
4. Trong Xcode, mở **Window → Devices and Simulators** để kiểm tra thiết bị có được nhận diện và hỗ trợ không.
5. Chọn Team, Bundle Identifier và cấu hình signing cho target.
6. Chọn thiết bị thật làm run destination rồi chạy bằng Xcode.
7. Kiểm tra màn hình thật, quyền, dữ liệu, log, ứng dụng vào nền/ra nền và trải nghiệm mạng.

Nếu Xcode báo đang chuẩn bị thiết bị hoặc chưa hỗ trợ phiên bản iOS trên máy, hãy kiểm tra phiên bản Xcode và tính tương thích với iOS thực tế, thay vì tùy tiện tải gói hỗ trợ không rõ nguồn.

### 8.3. Những gì tuyệt đối không đưa vào kho mã nguồn

Không commit khóa riêng, mật khẩu tài khoản, access token, API key bí mật, chứng chỉ có private key, provisioning nhạy cảm hoặc tệp chứa mật khẩu vào Git. Khi xây CI, dùng cơ chế quản lý bí mật an toàn của hệ thống và cấp quyền tối thiểu. Chứng chỉ ký bản phát hành cần quy trình cấp, thu hồi và luân chuyển rõ ràng.

Có thể commit các cấu hình project cần để nhóm build lặp lại, nhưng tách thông tin **không bí mật** và **bí mật** đúng cách. Không “sửa lỗi signing” bằng việc chia sẻ mật khẩu Apple Account của một thành viên cho cả đội.

## 9. Cài thư viện và quản lý phụ thuộc

### 9.1. Ưu tiên Swift Package Manager khi phù hợp

**Swift Package Manager (SPM)** được tích hợp với hệ sinh thái Swift/Xcode. Trong Xcode, dùng chức năng **Add Package Dependencies** để thêm package từ nguồn tin cậy, đặt quy tắc phiên bản phù hợp và chỉ liên kết các product cần dùng.

Sau khi thêm package:

- Xem tính tương thích với deployment target, phiên bản Swift/Xcode và các kiến trúc simulator/thiết bị.
- Phân biệt package thuần Swift với package kèm binary framework hoặc phụ thuộc native.
- Giữ nhất quán cấu hình phiên bản/lockfile do dự án dùng để hỗ trợ build lặp lại giữa máy và CI.
- Đọc quyền truy cập, giấy phép và rủi ro chuỗi cung ứng của thư viện.
- Tránh tự động nâng cấp tất cả dependencies trong khi chuẩn bị phát hành quan trọng mà chưa chạy test.

Ví dụ giải quyết phụ thuộc dự án từ Terminal:

~~~bash
xcodebuild \
  -resolvePackageDependencies \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes
~~~

Một số dự án cũ hoặc framework đặc thù vẫn dùng **CocoaPods** hay hệ thống tích hợp khác. Chỉ cài công cụ đó khi phụ thuộc/dự án thực sự yêu cầu. Nếu dùng file workspace được công cụ quản lý phụ thuộc tạo ra, cần build đúng workspace và tuân thủ quy ước của dự án.

### 9.2. Tránh lỗi nhị phân theo kiến trúc

Mac Apple Silicon và thiết bị iOS có các kiến trúc thực thi khác môi trường simulator trên Mac Intel. Một binary framework phải chứa các lát kiến trúc phù hợp với **destination**; nếu thiếu slice cho Simulator, build có thể thất bại dù chạy trên thiết bị thật.

Khi thấy lỗi kiểu **building for iOS Simulator, but linking in object file built for iOS**, trước tiên kiểm tra thư viện binary có hỗ trợ đúng môi trường không. Không nên chọn giải pháp tắt hỗ trợ một kiến trúc trên toàn dự án hoặc ép mọi máy chạy chế độ tương thích mà chưa xác minh nguyên nhân và hậu quả.

## 10. Công cụ gỡ lỗi, kiểm thử và quan sát chất lượng

| Công cụ / tính năng | Mục đích | Thực hành nên làm |
|---|---|---|
| **Breakpoints, LLDB, Debug Navigator** | Theo dõi biến, stack và đường đi khi chạy | Đặt breakpoint tại đường nhập dữ liệu, permission và callback lỗi. |
| **Console / unified logging** | Đọc thông tin chẩn đoán | Không in token, dữ liệu cá nhân hoặc ảnh nhạy cảm vào log. |
| **SwiftUI Previews** | Xem nhanh trạng thái UI | Chuẩn bị nhiều trạng thái loading, empty, offline, error; không thay thế kiểm thử trên thiết bị. |
| **XCTest / Swift Testing** | Viết và chạy kiểm thử phù hợp với toolchain | Kiểm tra quy tắc nghiệp vụ, mapping và async code bằng framework được dự án hỗ trợ. |
| **UI Testing** | Kiểm tra hành trình qua giao diện | Tạo kịch bản đăng nhập, lưu nháp, quyền bị từ chối, khôi phục gián đoạn. |
| **Instruments** | Phân tích CPU, bộ nhớ, thời gian và vấn đề hiệu năng | Đo tác vụ cụ thể trên thiết bị thích hợp, lặp lại dưới điều kiện kiểm soát. |
| **Organizer / Archives** | Quản lý archive và bước phân phối | Xác minh scheme, cấu hình Release, signing và bản build muốn phát hành. |
| **Devices and Simulators** | Quản lý thiết bị, runtime và công cụ chẩn đoán | Đối chiếu phiên bản iOS thực, tình trạng kết nối và runtime đã cài. |

### 10.1. Kiểm thử không chỉ là bấm Run

Ít nhất nên có ba lớp kiểm chứng:

1. **Biên dịch được**: cấu hình, dependency và toolchain nhất quán.
2. **Đúng chức năng**: bài test nghiệp vụ và luồng UI qua các trạng thái quan trọng.
3. **Đúng trên thiết bị mục tiêu**: không mất dữ liệu khi tiến trình bị kết thúc, quyền được xử lý đúng, offline/retry không gửi trùng, hiệu năng và khả năng tiếp cận phù hợp.

Với ứng dụng cần lưu dữ liệu ngoại tuyến, kiểm thử trên Simulator có thể giúp phát hiện nhiều lỗi nhưng cần kiểm tra thêm trên thiết bị thật. Giả lập chuyển app hoặc xoay màn hình **không tương đương** với việc hệ điều hành kết thúc tiến trình. Một bài kiểm tra khôi phục phải đọc lại dữ liệu đã được ghi bền vững.

### 10.2. Cấu hình Debug và Release

Xcode cho phép cấu hình build/scheme khác nhau cho **Debug** và **Release**. Phân biệt cấu hình dùng để phát triển với cấu hình phân phối:

- Debug thường bật công cụ gỡ lỗi và có thể có cấu hình dịch vụ thử nghiệm.
- Release sử dụng tối ưu hóa và thiết lập phân phối phù hợp.
- Cả hai phải tuân thủ quyền riêng tư; không chứa bí mật cố định trong mã ứng dụng.
- Build thành công ở Debug không chứng minh archive Release và signing phân phối sẽ thành công.

Trước khi phát hành, chạy thử đúng cấu hình Release hoặc build gần tương đương, kiểm tra kết nối backend, tính năng SDK, quyền và kết quả archive.

## 11. Chuẩn bị môi trường nhóm và CI

Một người build được trên máy cá nhân là bước đầu; dự án chuyên nghiệp cần quy trình **có thể lặp lại**:

| Nội dung cần thống nhất | Quy tắc gợi ý |
|---|---|
| Phiên bản Xcode/macOS | Ghi rõ phiên bản đã kiểm thử và cách nâng cấp; CI dùng phiên bản tương thích. |
| Deployment target và SDK | Thống nhất theo yêu cầu sản phẩm và chính sách phát hành hiện hành. |
| Scheme và cấu hình | Chia sẻ scheme cần cho build/test; tách Debug, Release, môi trường backend đúng cách. |
| Phụ thuộc | Quản lý bản phát hành thư viện, package resolution và nguồn tải tin cậy. |
| Ký mã | Team, quyền và cách cấp chứng chỉ/provisioning được quản trị; bí mật dùng secret manager. |
| Máy chạy CI | macOS runner có Xcode và runtime phù hợp; không giả định runner Linux biên dịch được bản iOS bằng Xcode. |
| Chất lượng | Chạy build, unit/integration test, UI test chọn lọc và kiểm tra archive theo mục tiêu release. |
| Kiểm thử thiết bị | Duy trì ma trận thiết bị/OS và quy trình thử thật cho tính năng rủi ro. |

Không đưa **DerivedData, sản phẩm build, log chứa dữ liệu riêng tư hoặc thông tin signing bí mật** vào Git. Kiểm tra quy tắc ignore phù hợp với project; giữ các tệp cấu hình nguồn thực sự cần để nhóm có thể mở và build project. Không xóa bừa tệp project hoặc tệp khóa phụ thuộc với lý do “làm sạch”.

### 11.1. CI và vấn đề SDK phiên bản

Trong CI, bước đầu tiên nên kiểm tra Xcode được chọn, SDK có sẵn và destination:

~~~bash
xcode-select -p
xcodebuild -version
xcodebuild -showsdks
xcrun simctl list devices available
~~~

CI chạy build trên Simulator có thể không cần khóa ký phân phối. Ngược lại, pipeline archive/upload ứng dụng cần quyền ký và tài khoản phù hợp; phải tách khỏi pipeline kiểm thử pull request nếu không cần. Nếu có nhiều bản Xcode, ghi rõ lựa chọn trong môi trường CI để tránh kết quả thay đổi khi máy runner được cập nhật.

### 11.2. Nếu đang phát triển trên Windows hoặc Linux

Xcode là công cụ cho macOS. Có thể viết phần mã dùng chung trên hệ điều hành khác tùy framework, nhưng **quá trình build, ký và kiểm thử iOS bằng Xcode cần môi trường macOS tương thích**, có thể là máy Mac do nhóm quản lý hoặc dịch vụ CI macOS phù hợp. Với giải pháp đa nền tảng, vẫn cần xác minh bước iOS cuối cùng trên công cụ và thiết bị Apple được hỗ trợ.

## 12. Chẩn đoán lỗi môi trường theo triệu chứng

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách xử lý theo thứ tự an toàn |
|---|---|---|
| Xcode không cài/mở được | macOS không tương thích, thiếu dung lượng, bản cài lỗi | Kiểm tra bảng tương thích chính thức, dung lượng trống và nguồn cài đặt. |
| Terminal báo thiếu xcodebuild hoặc tool không hợp lệ | Đang chọn CLT hoặc Xcode khác | Kiểm tra **xcode-select -p**, **xcodebuild -version**; chọn đúng bản Xcode khi được phép. |
| Không thấy iOS Simulator mong muốn | Chưa tải runtime, runtime không hỗ trợ bản Xcode | Xem Xcode Platforms/Components và **simctl list runtimes**. |
| Simulator khởi động nhưng app không cài/chạy | Runtime, kiến trúc, build product hoặc trạng thái simulator | Đọc lỗi cụ thể trong Xcode, kiểm tra destination và build log trước khi reset simulator. |
| Xcode không nhận iPhone | Cáp/kết nối, Trust, Developer Mode, iOS/Xcode không tương thích | Kiểm tra thiết bị trong Devices and Simulators và hướng dẫn hệ thống. |
| “No signing certificate” hoặc lỗi provisioning | Team, Bundle ID, capability, profile/chứng chỉ không khớp | Kiểm tra Signing & Capabilities, trạng thái tài khoản và quyền; không chia sẻ private key bừa bãi. |
| Lỗi package resolution | Mạng, repository, version rule hoặc quyền truy cập | Kiểm tra URL, version rule, xác thực và lockfile; tránh xóa toàn bộ cache ngay. |
| Lỗi framework thiếu kiến trúc cho simulator | Binary chỉ có slice thiết bị hoặc platform khác | Kiểm tra hỗ trợ của package và liên hệ nhà cung cấp/bản cập nhật thích hợp. |
| Build Debug được nhưng Archive lỗi | Release config, signing, entitlement, framework hoặc script build | Kiểm tra log archive với cấu hình Release và các capability thực sử dụng. |
| Simulator chạy nhanh nhưng máy thật giật/chậm | Khác biệt CPU/GPU, bộ nhớ, nhiệt độ, mạng, OS | Đo trên thiết bị mục tiêu bằng Instruments và dữ liệu kiểm thử nhất quán. |
| Quyền camera/vị trí bị từ chối | Thiếu mô tả mục đích, người dùng không cấp quyền, cấu hình capability | Kiểm tra Info metadata và luồng xin quyền; hỗ trợ trạng thái từ chối/thu hồi. |

**Nguyên tắc xử lý:** xác định lỗi thuộc **máy/OS**, **Xcode/toolchain**, **Simulator**, **project/dependency**, **signing** hay **logic ứng dụng** trước khi thao tác. Nên lưu log lỗi, phiên bản công cụ và bước tái hiện để so sánh.

### 12.1. Có nên xóa DerivedData?

DerivedData chứa sản phẩm build, index và dữ liệu trung gian; một số lỗi cache có thể được giải quyết khi xóa đúng vùng dữ liệu của project. Tuy nhiên, **không nên coi xóa cache là bước đầu tiên cho mọi lỗi**. Trước hết xem build log, xác minh toolchain và sự thay đổi gần nhất. Nếu cần làm sạch, dùng thao tác quản lý build của Xcode hoặc chỉ xóa vị trí DerivedData đã xác nhận của project đó, tránh xóa file nguồn hay dữ liệu người khác.

### 12.2. Có nên chạy mọi lệnh bằng sudo?

Không. Hầu hết thao tác build, Swift Package Manager, Simulator và Git của lập trình viên không cần quyền quản trị. **sudo** chỉ phù hợp với các bước quản trị cụ thể được hiểu rõ như chọn developer directory toàn máy hoặc cài thành phần được Apple yêu cầu. Không dùng quyền quản trị để che lỗi quyền file do thiết lập môi trường sai.

## 13. Bài thực hành: dựng môi trường iOS và ghi nhận bằng chứng

**Bối cảnh:** một nhóm chuẩn bị ứng dụng quản lý công việc hiện trường chạy iOS, dự kiến sau này có camera, offline và đồng bộ nền. Hiện tại mục tiêu chỉ là thiết lập môi trường có thể build, chạy, debug và kiểm thử trước khi triển khai chức năng phức tạp.

### Phần A — Kiểm tra điều kiện máy

1. Ghi phiên bản macOS và kiến trúc máy Mac.
2. Tra cứu cặp macOS/Xcode tương thích theo tài liệu chính thức tại thời điểm thực hiện.
3. Ghi nhu cầu deployment target của sản phẩm và thiết bị cần thử.
4. Ước lượng dung lượng cần cho Xcode, runtime Simulator và DerivedData.

### Phần B — Cài và xác minh công cụ

1. Cài bản Xcode phù hợp từ kênh chính thức; hoàn tất các thành phần lần đầu.
2. Mở Terminal, chạy **xcode-select -p**, **xcodebuild -version**, **xcodebuild -showsdks**.
3. Cài một runtime Simulator thích hợp; dùng **xcrun simctl list devices available** xác nhận có thiết bị mô phỏng.
4. Ghi lại đường dẫn toolchain và phiên bản dùng để các thành viên khác tái tạo.

### Phần C — Tạo, chạy và debug

1. Tạo project **FieldNotes** bằng mẫu iOS App, Swift và SwiftUI.
2. Hiển thị màn hình “Xin chào, iOS!” và một nút thay đổi một dòng trạng thái để kiểm tra tương tác.
3. Chạy trên Simulator màn hình nhỏ, sau đó màn hình lớn.
4. Đặt breakpoint vào hành động nút và dùng debugger quan sát biến.
5. Viết một unit test nhỏ cho hàm thuần Swift, chạy bằng công cụ test được project hỗ trợ.

### Phần D — Thiết bị thật và tính năng rủi ro

1. Nếu có iPhone và quyền phù hợp, cấu hình Team/signing, Developer Mode rồi chạy ứng dụng.
2. Ghi những khác biệt quan sát được giữa Simulator và máy thật (bàn phím, quyền, kích thước chữ, hiệu năng).
3. Phác thảo cách kiểm thử khi **camera bị từ chối**, ứng dụng vào nền và mạng bị ngắt.
4. Nêu vì sao ứng dụng có yêu cầu lưu biên bản ngoại tuyến phải dùng lưu trữ bền vững, thay vì chỉ giữ bản nháp trong UI state.
5. Nêu các điều kiện bổ sung cần kiểm tra trước khi archive và gửi bản dựng qua kênh phân phối thích hợp.

**Bằng chứng đầu ra mong đợi:** bảng phiên bản môi trường, kết quả các lệnh kiểm tra, ảnh chụp màn hình app đang chạy, kết quả test, danh sách thiết bị/OS đã thử và mô tả lỗi nếu chưa chạy được thiết bị thật. Nếu không có thiết bị thật, ghi rõ phần kiểm thử đó **chưa thực hiện**, không suy ra kết quả từ Simulator.

### Gợi ý tự đối chiếu

- Phân biệt đúng **Xcode**, **SDK**, **Simulator runtime**, **deployment target** và **iOS thực tế**.
- Xác định được khi nào phải chọn lại developer directory và khi nào chỉ cần tải runtime.
- Build thành công trên Simulator, đồng thời hiểu rằng chạy trên iPhone thật cần signing và điều kiện thiết bị khác.
- Dùng phiên bản công cụ có căn cứ, không sao chép mù quáng số phiên bản từ tài liệu cũ.
- Biết công cụ kiểm tra lỗi compile, test, log, performance và archive.
- Không đưa bí mật tài khoản ký mã vào repo; không phá dữ liệu môi trường khi xử lý lỗi.
- Có kế hoạch kiểm thử trên **thiết bị thật** cho quyền, vòng đời, offline và hiệu năng khi phát triển tính năng.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Chọn Xcode chỉ vì “mới nhất” mà không kiểm tra macOS và yêu cầu dự án | Không cài được hoặc build khác môi trường CI | Kiểm tra bảng tương thích và chốt phiên bản đã kiểm thử. |
| Tưởng Command Line Tools là bộ Xcode đầy đủ | Không tìm được iOS SDK/Simulator hoặc công cụ archive | Cài Xcode đầy đủ cho phát triển iOS. |
| Đồng nhất iOS SDK với Simulator runtime | Không tìm thấy thiết bị mô phỏng mong muốn | Cài runtime riêng theo phiên bản cần thử. |
| Chỉ kiểm thử trên Simulator | Bỏ qua lỗi thiết bị thật, quyền, tài nguyên, SDK phần cứng | Duy trì ma trận thiết bị và kiểm tra trên iPhone/iPad thật. |
| Không ghi version toolchain trong dự án/CI | Hai máy build khác nhau, khó tái hiện lỗi | Chốt phiên bản và ghi lệnh kiểm tra. |
| Dùng cấu hình Debug để suy ra Release sẽ phát hành được | Archive/signing hoặc entitlement thất bại | Kiểm tra Release và kênh phân phối đúng. |
| Đưa mật khẩu, private key, token vào source | Nguy cơ lộ quyền phát triển/phân phối | Dùng secret manager và quản lý quyền Team. |
| Xóa toàn bộ cache hoặc chạy sudo khi chưa hiểu lỗi | Mất thời gian, thay đổi môi trường ngoài ý muốn | Chẩn đoán theo log và xử lý đúng phạm vi. |
| Dùng đa nền tảng rồi bỏ qua cấu hình iOS | Không thể ký, archive, kiểm thử tích hợp native | Chuẩn bị macOS/Xcode và kế hoạch kiểm thử iOS từ đầu. |
| Cho rằng Simulator chạy là đã hoàn thiện tính năng offline | Chưa kiểm tra process death, hệ điều hành trì hoãn tác vụ nền | Thiết kế thêm bài thử vòng đời và khôi phục dữ liệu bền vững. |

## 15. Ghi nhớ

Một môi trường phát triển iOS đáng tin cậy là **bộ phiên bản tương thích và quy trình có thể tái tạo**, gồm macOS, Xcode, iOS SDK, Simulator runtime, cấu hình project, dependency, thiết bị thật và signing phù hợp. Hãy bắt đầu bằng việc kiểm tra tương thích, xây một project đơn giản có thể build/test, sau đó mới tích hợp camera, lưu trữ ngoại tuyến, tác vụ nền và công cụ phân phối. Hiểu rõ ranh giới giữa SDK, Simulator và thiết bị thật giúp nhóm Android/iOS, kể cả nhóm dùng framework đa nền tảng, phát hiện lỗi sớm và duy trì chất lượng khi ứng dụng phát triển.
