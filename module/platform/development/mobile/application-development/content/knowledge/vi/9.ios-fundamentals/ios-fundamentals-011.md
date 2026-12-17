# Kiểm tra hành vi trên simulator và thiết bị thật

Trong phát triển iOS, việc ứng dụng chạy tốt trên **iOS Simulator** chưa đủ để kết luận nó hoạt động tốt trên iPhone thật. Simulator tái hiện nhiều API và hành vi của iOS trong môi trường macOS, thuận tiện cho lập trình, kiểm thử tự động và khôi phục trạng thái. Tuy nhiên, nó không tái hiện đầy đủ phần cứng, cảm ứng thực, mạng di động, pin, hiệu năng nhiệt, điều kiện nền và quy trình ký/cài đặt trên thiết bị. Ngược lại, chỉ thử trên một chiếc iPhone thật cũng chưa bao phủ đủ kích thước màn hình, phiên bản iOS và tình huống lỗi.

Bài thuộc chương **Nền tảng iOS** của mô-đun `MOBILE_APPLICATION_DEVELOPMENT`. Phạm vi mô-đun là thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá lựa chọn đa nền tảng. Bài này tập trung vào **cách xây dựng, thực thi và diễn giải bằng chứng kiểm thử trên Simulator và thiết bị iOS thật**, đồng thời nêu các điểm khác biệt cần nhớ khi so sánh với Android.

**Nguyên tắc cốt lõi:** kết luận luôn gắn với **bản build, thiết bị, phiên bản iOS, trạng thái hệ thống và thao tác đã thực sự chạy**. Không dùng kết quả Simulator làm bằng chứng thay thế cho các hành vi chỉ thiết bị thật mới kiểm chứng được.

## 1. Mục tiêu học tập và ứng dụng mẫu

Sau bài này, người học có thể:

1. Phân biệt **iOS Simulator**, thiết bị iOS thật, runtime Simulator, build đích Simulator và build đích thiết bị.
2. Tạo/chọn Simulator trong Xcode, chạy ứng dụng, dùng `xcrun simctl` cho các thao tác thường gặp và thu thập log.
3. Cài và gỡ lỗi trên iPhone được cấp phép, hiểu điều kiện về signing, provisioning, Developer Mode, quyền tin cậy máy tính và phiên bản iOS.
4. Thiết kế ma trận kiểm thử bao phủ giao diện, vòng đời, offline, quyền ảnh/thông báo, dữ liệu bền vững, tác vụ nền, hiệu năng và khả năng tiếp cận.
5. Giải thích **điều nào Simulator kiểm tra được, điều nào chỉ có thể xác nhận trên máy thật**.
6. Viết biên bản có expected/actual, điều kiện tái hiện, bằng chứng, mức độ ảnh hưởng và giới hạn chưa kiểm tra.

### Tình huống xuyên suốt: Nhật ký công việc

Nhóm làm ứng dụng iOS “Nhật ký công việc” bằng SwiftUI. Luồng cơ bản:

- Mở danh sách công việc, tạo mục “Gọi khách hàng”, đánh dấu hoàn thành.
- Lưu dữ liệu trên thiết bị để dùng khi không có Internet.
- Khi tính năng được triển khai, chọn ảnh từ thư viện bằng bộ chọn của hệ thống và đặt nhắc việc bằng thông báo cục bộ.
- Mở lại sau khi chuyển nền, xoay thiết bị hoặc hệ thống kết thúc tiến trình.

Ví dụ bài tập **không giả định ứng dụng đã có server đồng bộ, camera trực tiếp hay background sync**. Nếu dự án chưa triển khai một chức năng, ca kiểm thử tương ứng phải đánh dấu `N/A` hoặc `BLOCKED` có lý do, không tạo kết quả PASS giả.

## 2. Simulator và iPhone thật khác nhau ở đâu?

| Khía cạnh | iOS Simulator trên Mac | Thiết bị iPhone thật | Kết luận kiểm thử |
|---|---|---|---|
| **Mã ứng dụng và SDK** | Chạy build đích Simulator, dùng iOS Simulator runtime | Chạy build đích iOS device được ký hợp lệ | Hai đích build khác nhau; cần chạy trên cả hai |
| **Kích thước giao diện** | Chọn nhiều profile màn hình, cỡ chữ và orientation | Kích thước, vùng an toàn và cảm ứng vật lý thực | Simulator rất tốt để quét bố cục; máy thật xác nhận thao tác |
| **Cảm ứng và cử chỉ** | Chuột/bàn phím hoặc thao tác mô phỏng | Ngón tay, độ bám, rung, cảm biến và tư thế cầm | Kiểm tra vùng chạm bằng thiết bị thật |
| **Camera và phần cứng** | Không thay thế hoạt động của camera/sensor thật; khả năng mô phỏng tùy runtime | Camera, cảm biến, phần cứng thật theo model | Tính năng phụ thuộc phần cứng phải thử trên máy thật |
| **Photo picker** | Có thể kiểm tra luồng chọn/cancel bằng dữ liệu thử được cung cấp | Phản ánh thư viện và trải nghiệm quyền/ảnh trên máy thật | Thử cả thao tác chọn/hủy, định dạng ảnh và dung lượng |
| **Mạng** | Dùng hệ thống mạng trên Mac, hỗ trợ một số cách mô phỏng điều kiện | Wi-Fi, mạng di động, chuyển vùng, mất sóng thật | Không suy hiệu năng mạng di động từ Simulator |
| **Pin/nhiệt/bộ nhớ** | Tiêu thụ tài nguyên host, không phản ánh hoàn toàn SoC iPhone | Có giới hạn nhiệt, pin, bộ nhớ và CPU của máy thực | Đo hiệu năng và pin trên thiết bị mục tiêu |
| **Thông báo** | Có thể kiểm tra nhiều luồng thông báo và mô phỏng push trong phạm vi công cụ | Cần để thử APNs thực, quyền và trạng thái thông báo trên máy thật | Push mô phỏng không chứng minh đường truyền APNs thật |
| **Tác vụ nền** | Hữu ích để gỡ lỗi và kích hoạt kịch bản một số API | Chịu chính sách lập lịch, pin và hệ điều hành thật | Không bảo đảm thời gian chạy nền bằng kết quả Simulator |
| **Signing/phân phối** | Run build Simulator thường không cần cùng quy trình provisioning của iPhone | Phụ thuộc signing, provisioning, Developer Mode và cài đặt trên thiết bị | Chỉ máy thật xác nhận một phần luồng cài/run device |
| **Khả năng tiếp cận** | Thử được nhiều cấu hình giao diện và công cụ hỗ trợ | VoiceOver, tương tác thật, phần cứng hỗ trợ | Nên kết hợp cả hai |

**Cần phân biệt:**

- **Simulator app** là ứng dụng trên macOS điều khiển một hoặc nhiều thiết bị mô phỏng.
- **Simulator runtime** là gói phần mềm iOS tương ứng phiên bản mà Xcode đã cài.
- **Simulated device** có tên/UDID và trạng thái dữ liệu riêng, ví dụ profile iPhone với runtime iOS được chọn.
- **iPhone thật** có phần cứng, hệ điều hành, trạng thái quyền, tài khoản và điều kiện mạng riêng.

Một bài test PASS trên “iPhone Simulator” mà không ghi **runtime version và simulated device ID** có thể khó tái hiện sau khi Xcode được cập nhật.

## 3. Chuẩn bị môi trường kiểm thử iOS

### 3.1. Điều kiện tiên quyết

Để build và chạy ứng dụng iOS gốc bằng Xcode, cần **máy Mac với macOS/Xcode tương thích**. Có thể cài Xcode qua kênh phân phối chính thức được Apple hỗ trợ; tải đúng phiên bản và xem yêu cầu macOS của phiên bản đó. Xcode cung cấp compiler Swift, công cụ ký, debugger, Simulator và công cụ dòng lệnh.

Kiểm tra những thông tin sau:

| Nhóm thông tin | Cần ghi | Vì sao quan trọng |
|---|---|---|
| **Mac** | Model/kiến trúc, macOS | Xác định khả năng hỗ trợ Xcode/Simulator |
| **Xcode** | Phiên bản và build số | Compiler, công cụ SDK và tính năng kiểm thử thay đổi theo phiên bản |
| **iOS Simulator runtime** | Phiên bản iOS cài trong Xcode | Chọn môi trường mô phỏng phù hợp deployment target |
| **Ứng dụng** | Scheme, configuration, bundle identifier, version/build | Bảo đảm đang test đúng artifact |
| **iPhone thật** | Model, iOS version, mức pin, tình trạng mạng | Dùng để giải thích khác biệt kết quả |
| **Đội phát triển** | Signing team, entitlement và quyền phân phối | Xác định thiết bị nào có thể nhận bản build |

Khi sử dụng máy công ty hay iPhone do tổ chức quản lý, việc kết nối debugger và cài ứng dụng có thể bị chính sách quản trị hạn chế. Không tự tắt quản lý thiết bị hay yêu cầu chia sẻ tài khoản Apple ID để vượt chính sách.

### 3.2. Chọn Xcode Command Line Tools

Trên Mac, mở Terminal và kiểm tra:

```bash
xcode-select -p
xcodebuild -version
xcrun simctl list devices available
```

`xcode-select -p` cho biết developer directory đang được chọn; `xcodebuild -version` cho biết Xcode dùng bởi lệnh; `xcrun simctl list devices available` liệt kê các thiết bị mô phỏng khả dụng. Nếu máy có nhiều Xcode, **đường dẫn developer directory** có thể đang trỏ sang bản khác với ứng dụng IDE được mở. Chỉ thay lựa chọn sau khi xác định đúng phiên bản cần dùng và có quyền thao tác phù hợp.

Nếu lệnh báo thiếu runtime Simulator, mở **Xcode Settings → Platforms** (tên mục có thể thay đổi theo phiên bản) để cài runtime được hỗ trợ. Kiểm tra dung lượng ổ đĩa trước: mỗi runtime và thiết bị mô phỏng có thể chiếm đáng kể bộ nhớ lưu trữ.

### 3.3. Chọn project và scheme

Mở đúng `.xcodeproj` hoặc `.xcworkspace` tùy dự án (ví dụ dự án dùng CocoaPods thường mở workspace). Chọn **scheme** của ứng dụng và **run destination** là một Simulator khả dụng. Kiểm tra `iOS Deployment Target` của target; runtime máy ảo được chọn phải phù hợp.

Chưa thêm cấu hình thông báo từ xa, camera, kết nối backend hoặc quyền nhạy cảm nếu mục tiêu đầu tiên chỉ là chứng minh màn hình mẫu có thể chạy. **Tách lỗi toolchain/signing khỏi lỗi nghiệp vụ** giúp giảm thời gian chẩn đoán.

## 4. Tạo và chạy thiết bị mô phỏng với Xcode

### 4.1. Qua giao diện

1. Trong Xcode, mở phần quản lý **Devices and Simulators** hoặc danh sách run destinations.
2. Tạo Simulator mới nếu chưa có profile phù hợp; chọn **device type** và **iOS runtime** đã cài.
3. Đặt tên có nghĩa (ví dụ theo model và runtime), khởi động thiết bị mô phỏng.
4. Chọn đúng scheme/configuration rồi nhấn **Run**; chờ Xcode build và cài app trên Simulator.
5. Xác nhận ứng dụng hiển thị, thao tác nút, nhập liệu và lưu dữ liệu; không kết luận chỉ dựa vào `Build Succeeded`.

Khi lần đầu khởi chạy, Simulator có thể cần khởi tạo dữ liệu. Nếu ứng dụng không mở hoặc crash, đọc debugger console/crash report thay vì reset toàn bộ simulator ngay lập tức.

### 4.2. Qua `xcrun simctl`

`simctl` là giao diện dòng lệnh quản lý các thiết bị Simulator. Những lệnh sau **chỉ tác động đến môi trường Simulator** và cần runtime/profile đã cài:

```bash
# Liệt kê profile và trạng thái các máy ảo đã có.
xcrun simctl list devices available

# Ví dụ: thay <SIMULATOR_UDID> bằng UDID thực từ lệnh trên.
xcrun simctl boot <SIMULATOR_UDID>
xcrun simctl bootstatus <SIMULATOR_UDID> -b

# Mở giao diện Simulator trên macOS.
open -a Simulator
```

Khi Simulator được boot sẵn, `simctl boot` có thể báo máy đã khởi động; lúc đó không cần boot lại. Nếu nhiều máy cùng chạy, **không dùng từ `booted` một cách mơ hồ**: truyền UDID cụ thể giúp thao tác đúng thiết bị.

Để cài một bản `.app` **đã build cho iOS Simulator**, rồi mở và chụp ảnh:

```bash
# Chỉ là mẫu cú pháp; thay đường dẫn .app và bundle ID thực tế.
xcrun simctl install <SIMULATOR_UDID> /absolute/path/FieldNotes.app
xcrun simctl launch <SIMULATOR_UDID> com.example.fieldnotes
xcrun simctl io <SIMULATOR_UDID> screenshot ./fieldnotes-simulator.png
```

Tệp `.app` cho **iOS Simulator** không được tự động coi là cùng artifact với `.app` hoặc `.ipa` dành cho **iPhone thật**: mỗi đích build có SDK, kiến trúc và signing khác nhau. Ảnh màn hình vừa tạo ghi lại UI tại thời điểm đó, nhưng không chứng minh đã kiểm thử vòng đời hay ngoại tuyến.

Nếu muốn gỡ app khỏi Simulator để thử trạng thái cài mới, dùng `xcrun simctl uninstall <SIMULATOR_UDID> com.example.fieldnotes` **chỉ sau khi đã lưu bằng chứng cần thiết**. Gỡ app có thể làm mất dữ liệu sandbox cần cho ca kiểm thử lưu trữ, nên không reset hoặc xóa máy ảo như bước khắc phục mặc định.

### 4.3. Build/Test chọn đúng simulator destination

Với một dự án có scheme dùng được, có thể kiểm tra danh sách trước khi chạy:

```bash
# Ví dụ dự án Xcode, thay tên .xcodeproj và scheme thực.
xcodebuild -list -project FieldNotes.xcodeproj

# Thay UDID bằng một simulator khả dụng được Xcode nhận diện.
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,id=<SIMULATOR_UDID>'
```

Lệnh `test` chỉ hợp lệ khi scheme có action Test và test target được cấu hình. Với dự án dùng workspace, dùng `-workspace` thay `-project`. Không được xem ví dụ là một lệnh chạy trực tiếp nếu chưa thay tên dự án, scheme và destination. Có thể thu thập kết quả test bằng Xcode Test navigator và report của lần chạy.

## 5. Chuẩn bị và chạy trên iPhone thật

### 5.1. Điều kiện khác với Simulator

Một iPhone thật cần:

- Phiên bản iOS và phần cứng phù hợp **deployment target**, Xcode và tính năng cần thử.
- Cáp dữ liệu phù hợp hoặc kết nối thiết bị qua mạng đã được Xcode thiết lập theo khả năng phiên bản công cụ.
- Thiết bị được **mở khóa** và chấp thuận quan hệ tin cậy với Mac khi hệ thống yêu cầu.
- **Developer Mode** được bật khi iOS/Xcode yêu cầu cho mục đích phát triển; thường có bước xác nhận/khởi động lại trên máy.
- Cấu hình **Signing & Capabilities** phù hợp với bundle identifier, team, entitlements và cơ chế phân phối. Một số tính năng yêu cầu entitlement/capability và tư cách tài khoản tương ứng.

Xcode có thể hỗ trợ **Automatically manage signing** trong dự án thích hợp. Tuy vậy, signing/provisioning cho thiết bị, TestFlight và App Store **không giống nhau**; build debug chạy được trên một iPhone không có nghĩa archive/phát hành đã đúng. Hạn chế của tài khoản, nhóm và tổ chức phải được xử lý trong quy trình hợp lệ.

### 5.2. Các bước chạy và gỡ lỗi trên máy thật

1. Kết nối iPhone với Mac; mở khóa thiết bị và xem lời nhắc **Trust This Computer** nếu có.
2. Trong Xcode, mở **Devices and Simulators** để xác nhận thiết bị được nhận diện; giải quyết lỗi phiên bản hoặc kết nối trước khi build.
3. Bật **Developer Mode** trên iPhone theo lời nhắc của hệ điều hành/Xcode nếu chưa bật; hoàn thành bước xác nhận cần thiết.
4. Chọn đúng iPhone ở run destination, kiểm tra **Signing & Capabilities** và bundle identifier của app.
5. Nhấn **Run**, chờ Xcode build **cho iOS device**, ký và cài app. Nếu không thể cài, đọc thông báo cụ thể về signing, provisioning, developer mode, thiết bị hoặc iOS SDK.
6. Thao tác luồng tạo công việc và đóng/mở app. Thử thay đổi kết nối mạng, nền/foreground và quyền theo từng ca kiểm thử đã lên kế hoạch.
7. Ghi lại model, iOS version, build ID và trạng thái môi trường. Chụp ảnh/video khi được phép và loại bỏ dữ liệu cá nhân khỏi bằng chứng.

Nếu app có quyền truy cập ảnh, thông báo hoặc tác vụ nền, **không tự chấp nhận tất cả permission rồi kết luận đã thử đầy đủ**. Cần chạy cả trạng thái từ chối/hủy, quyền thay đổi trong Settings và app được mở lại sau thay đổi.

### 5.3. Những điều không nên làm khi chẩn đoán

- Không sử dụng iPhone của người khác hoặc thiết bị công ty để bật debugger khi chưa được cho phép.
- Không gỡ app/xóa dữ liệu khi đang xác minh một lỗi nâng cấp hoặc lỗi lưu offline; cần bảo toàn hiện trạng để tái hiện.
- Không chia sẻ certificate riêng, provisioning profile nhạy cảm, mã đăng nhập, token hoặc log chứa dữ liệu người dùng.
- Không kết luận rằng việc debug chạy được đồng nghĩa App Store review, push notification production, in-app purchase hoặc background processing đã sẵn sàng.

## 6. Ví dụ SwiftUI tối thiểu cho kiểm thử lưu cục bộ

Để tách yếu tố môi trường khỏi các thư viện phức tạp, có thể tạo màn hình SwiftUI có một công việc mẫu, cho phép sửa tên và đánh dấu hoàn thành. Ví dụ sau sử dụng `@AppStorage` để lưu **một vài giá trị thử nghiệm đơn giản** qua `UserDefaults`; nó **không phải giải pháp dữ liệu offline đầy đủ** cho nhiều công việc hoặc dữ liệu nhạy cảm.

```swift
import SwiftUI

struct ContentView: View {
    @AppStorage("sample.taskTitle")
    private var taskTitle = "Gọi khách hàng"

    @AppStorage("sample.taskCompleted")
    private var taskCompleted = false

    var body: some View {
        NavigationStack {
            Form {
                Section("Công việc ngoại tuyến") {
                    TextField("Tên công việc", text: $taskTitle)
                        .accessibilityIdentifier("taskTitleField")

                    Toggle("Đã hoàn thành", isOn: $taskCompleted)
                        .accessibilityIdentifier("taskCompletedToggle")

                    Text(
                        taskCompleted
                            ? "Trạng thái: Hoàn thành"
                            : "Trạng thái: Chưa hoàn thành"
                    )
                }
                Section {
                    Text("Thay đổi được lưu cục bộ để kiểm thử đóng/mở app.")
                        .font(.footnote)
                }
            }
            .navigationTitle("Nhật ký công việc")
        }
    }
}
```

Gắn `ContentView()` vào app entry point của dự án. Nếu đã có ứng dụng, có thể đặt view này trong luồng debug riêng thay vì thay đổi màn hình production. Code dùng API SwiftUI phù hợp với phiên bản iOS deployment target đã chọn; đối chiếu khả năng hỗ trợ của `NavigationStack`.

**Ca thử gợi ý:**

1. Mở app, thay tiêu đề thành “Gửi báo cáo tuần”, bật `Đã hoàn thành`.
2. Chuyển app về Home, mở lại, kiểm tra tên và trạng thái.
3. Kết thúc tiến trình app theo phương pháp thử phù hợp rồi khởi chạy lại, quan sát dữ liệu.
4. Tắt Wi-Fi/mạng di động khi thử trên iPhone thật, mở app và lặp lại thao tác; xác nhận luồng này không cần server.
5. Đổi cỡ chữ/Dynamic Type, xoay máy theo khả năng app hỗ trợ và thử với VoiceOver.

**Giới hạn quan trọng:** `@AppStorage` tiện cho cài đặt hoặc dữ liệu demo ít phức tạp, không thay thế quản lý quan hệ dữ liệu, transaction, migration, đồng bộ và backup cần thiết của sản phẩm thật. Không lưu token, mật khẩu hoặc ảnh riêng tư bằng cơ chế demo này. Khi sản phẩm dùng SwiftData/Core Data/SQLite, cần test lưu bền vững trên implementation thực thay vì chỉ dựa vào ví dụ.

## 7. Thiết kế ma trận thiết bị thay vì chỉ chọn một máy

Không có một thiết bị nào đại diện cho mọi iPhone. Chọn máy theo **nhóm rủi ro**, không chỉ theo model mới nhất. Khi nhóm thiết bị cần hỗ trợ đã được xác định, tạo ma trận tối thiểu:

| Nhóm kiểm thử | Mục tiêu | Đề xuất cách thực hiện |
|---|---|---|
| **Màn hình nhỏ nhất được hỗ trợ** | Phát hiện nút bị che, tiêu đề cắt, bàn phím che hành động | Simulator profile nhỏ và một máy thật nếu có |
| **Màn hình rộng/lớn** | Kiểm tra thứ bậc thông tin, khoảng trống, layout | Simulator profile lớn |
| **Phiên bản iOS thấp nhất hỗ trợ** | Phát hiện API không khả dụng, khác biệt quyền/giao diện | Runtime Simulator tương ứng nếu có; thiết bị thật nếu có |
| **Phiên bản iOS mới trong phạm vi hỗ trợ** | Phát hiện thay đổi hành vi hệ điều hành | Simulator runtime và máy thật có hệ điều hành tương ứng |
| **Thiết bị thật cấu hình trung bình/thấp** | Hiệu năng, bộ nhớ, thời gian mở ứng dụng | iPhone thật có thông số đại diện |
| **Thiết bị có tính năng phần cứng liên quan** | Camera, cảm biến, network, biometrics | Thiết bị thật đáp ứng API cần thử |
| **Người dùng cần hỗ trợ tiếp cận** | Dynamic Type, VoiceOver, reduced motion, tương phản | Kết hợp Simulator và máy thật |

Không cần tuyên bố kiểm thử mọi model iPhone. Ghi rõ **phạm vi thật sự**, điều kiện chưa thể kiểm chứng và lý do chọn mẫu. Nếu hỗ trợ iPad, phải thêm ma trận iPad/multitasking phù hợp; không suy kết quả iPhone sang tablet.

### Bảng hồ sơ thiết bị mẫu

```text
Test build: 0.1.0 (build 12) — Debug — bundle ID thực tế
Simulator A: [profile], [iOS runtime], [UDID hoặc mã định danh nội bộ]
Simulator B: [profile], [iOS runtime]
iPhone thật: [model], [iOS version], [mạng Wi-Fi/di động], [pin nếu liên quan]
Ngày thử: [ngày]
Người kiểm tra: [mã nội bộ]
Trạng thái app ban đầu: cài mới / đã có dữ liệu / sau nâng cấp
```

Đây là **mẫu ghi chép**, không phải kết quả đã thử. Không đăng công khai serial, UDID thực, nội dung công việc cá nhân hay thông tin đăng nhập.

## 8. Kiểm tra vòng đời, dữ liệu và trạng thái ứng dụng

Một app iOS có thể chuyển từ **foreground** sang **inactive**, rồi **background**; hệ điều hành có thể tạm dừng hoặc kết thúc tiến trình khi cần tài nguyên. Không giả định một tác vụ đang chạy trong bộ nhớ sẽ tiếp tục vô hạn khi người dùng đóng màn hình.

### 8.1. Các kịch bản quan trọng

| Kịch bản | Thử trên Simulator | Bổ sung trên iPhone thật |
|---|---|---|
| Home → mở lại | Có | Có; quan sát thời gian quay về và trạng thái |
| Chuyển ứng dụng khác rồi quay về | Có | Có; kiểm tra input đang dở |
| Xoay máy / thay đổi kích thước hiển thị | Có, theo profile và thiết lập app | Có; tư thế, safe area và bàn phím thật |
| Kết thúc tiến trình rồi mở lại | Có, phục vụ test cold start | Có; không nhầm với xử lý nền tự nhiên |
| Thiếu bộ nhớ / bị hệ thống thu hồi | Có thể thử một số điều kiện bằng công cụ, không đại diện hoàn toàn | Thử trên thiết bị mục tiêu dưới tải phù hợp |
| Cập nhật phiên bản app có dữ liệu cũ | Có thể tạo luồng nâng cấp trên Simulator | Bắt buộc thử quy trình nâng cấp trên thiết bị đại diện |
| App offline sau khi đã tạo dữ liệu | Có thể ngắt kết nối ở mức môi trường thử | Cần thử Wi-Fi/mạng di động và chuyển trạng thái thực |

**Cảnh báo:** thao tác người dùng vuốt bỏ app khỏi app switcher để kết thúc có thể ảnh hưởng chính sách chạy nền khác với việc hệ thống tự thu hồi tiến trình. Đừng dùng một lần force quit để chứng minh mọi kịch bản process death/BackgroundTasks. Ghi rõ **cách** tiến trình bị kết thúc.

### 8.2. SwiftUI `scenePhase` và bảo toàn dữ liệu

Trong SwiftUI, có thể quan sát `scenePhase` để phản hồi thay đổi trạng thái cảnh (scene):

```swift
import SwiftUI

struct LifecycleDebugView: View {
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        Text("Theo dõi scene phase trong lúc kiểm thử")
            .onChange(of: scenePhase) { _, newPhase in
                print("Scene phase:", newPhase)
            }
    }
}
```

Đoạn trên minh họa API `onChange` hai tham số của các SDK SwiftUI hiện đại; nếu dự án nhắm iOS cũ hơn, dùng overload được deployment target hỗ trợ. **Không dùng `print` chứa dữ liệu cá nhân trong sản phẩm**. `scenePhase` có ích cho quan sát nhưng không phải lời hứa rằng app luôn nhận callback trước khi tiến trình bị kết thúc. Dữ liệu quan trọng phải được lưu **khi có thay đổi hợp lệ**, không chỉ đợi `background` rồi mới ghi.

Trong ứng dụng có nhiều scene/window hoặc sử dụng UIKit, cần hiểu sự khác biệt giữa vòng đời scene và vòng đời app. Nếu dùng `UIApplicationDelegate` hoặc `UISceneDelegate`, đừng nhầm mỗi callback đại diện cho toàn bộ hệ thống trên mọi phiên bản iOS.

### 8.3. Kết luận đúng về lưu trữ offline

Kiểm thử `@AppStorage` giúp học cách quan sát trạng thái; dự án thật cần thêm:

- **Persistence test:** thêm/sửa/xóa, đóng mở, nâng cấp app, schema migration, lỗi ghi.
- **Network test:** mất mạng trước khi tạo dữ liệu, mất mạng giữa lúc đồng bộ, hồi phục kết nối.
- **Conflict test:** nếu có backend, hai bản ghi cùng thay đổi từ nhiều thiết bị xử lý thế nào.
- **Privacy test:** dữ liệu nào nằm trong cache, Keychain, vùng file riêng, bản sao lưu; app có bảo vệ dữ liệu nhạy cảm đúng chính sách không.
- **Status test:** “Đã lưu trên thiết bị” khác “Đã gửi lên máy chủ”. Không dùng kết quả lưu local để kết luận sync đã xong.

## 9. Quyền truy cập ảnh và thông báo

### 9.1. Photo picker và camera

Với nhu cầu **chọn ảnh do người dùng chủ động chọn**, API như SwiftUI `PhotosPicker` hoặc bộ chọn ảnh của hệ thống có thể cho app nhận các mục được chọn mà không cần quyền truy cập toàn bộ thư viện ảnh như khi đọc thư viện rộng. Nếu cần camera trực tiếp hoặc thư viện ảnh có quyền truy cập rộng, kiểm tra API và các khóa mô tả mục đích (usage descriptions) tương ứng trong `Info.plist`.

Thử ít nhất bốn trạng thái: **người dùng chọn ảnh**, **hủy picker**, **chọn tệp không hỗ trợ/ảnh rất lớn**, **không còn quyền hoặc dữ liệu truy cập sau một thay đổi hệ thống** khi trường hợp đó có ý nghĩa đối với API đang dùng. Không giả định Simulator có camera thật; nếu app dùng camera, bài test lấy ảnh trực tiếp phải chạy trên iPhone có camera phù hợp.

Những ảnh để thử nên là **dữ liệu mẫu không nhạy cảm**. Không lấy ảnh cá nhân của người dùng thật làm dữ liệu kiểm thử công khai.

### 9.2. Quyền thông báo

Với **thông báo cục bộ**, ứng dụng sử dụng `UNUserNotificationCenter` để yêu cầu quyền và đặt request theo API được hỗ trợ. Có thể kiểm tra nhiều trạng thái UI/luồng lập lịch trên Simulator. Tuy nhiên, kết quả hiển thị và hành vi còn phụ thuộc trạng thái cho phép thông báo, Focus, lịch do hệ thống quản lý và lựa chọn của người dùng; **không bảo đảm mọi thông báo hiển thị đúng giây trong mọi điều kiện**.

```swift
import UserNotifications

func requestNotificationPermission(
    completion: @escaping (Bool) -> Void
) {
    UNUserNotificationCenter.current().requestAuthorization(
        options: [.alert, .sound, .badge]
    ) { granted, error in
        // Một ứng dụng thật phải xử lý/log lỗi theo chính sách riêng tư.
        // Callback có thể không chạy trên main queue.
        DispatchQueue.main.async {
            completion(error == nil && granted)
        }
    }
}
```

Đây là hàm xin quyền minh họa, **chưa đặt lịch hoặc bảo đảm gửi thông báo**. Với ứng dụng thật, nên giải thích lợi ích tại ngữ cảnh người dùng kích hoạt nhắc việc và phải xử lý trạng thái đã từ chối quyền, thay đổi quyền trong Settings hoặc bật Focus.

### 9.3. APNs và push mô phỏng

Xcode/Simulator hỗ trợ các cách **mô phỏng một payload push** để kiểm tra phần xử lý thông báo trong app, chẳng hạn thông qua công cụ `simctl push` trên runtime hỗ trợ. Ví dụ:

```bash
# Chỉ dùng với app/Simulator và tệp payload.json của môi trường thử.
# Payload phải đúng định dạng mà công cụ/runtime yêu cầu.
xcrun simctl push <SIMULATOR_UDID> com.example.fieldnotes ./payload.json
```

Lệnh này **không có nghĩa request đã đi qua máy chủ APNs thật**. Muốn kiểm chứng toàn bộ đường push production/sandbox, cần cấu hình entitlements, ký, token, backend gửi push, mạng, trạng thái permission và thiết bị iOS thật theo quy trình phù hợp. Cần phân biệt rõ **push mô phỏng** và **push đã nhận qua APNs** trong báo cáo.

## 10. Tác vụ nền, hiệu năng và giới hạn mô phỏng

### 10.1. BackgroundTasks không phải bộ hẹn giờ chính xác

API BackgroundTasks và những cơ chế tác vụ nền iOS có giới hạn về lịch thực thi, năng lượng, trạng thái ứng dụng và quyền hệ thống. Xcode có thể hỗ trợ **mô phỏng/kích hoạt kịch bản debug** cho một số loại tác vụ để quan sát logic callback; điều đó **không chứng minh tác vụ sẽ được gọi vào đúng thời điểm trên thiết bị thật**.

Nếu ứng dụng có tính năng sync:

1. Ghi điều kiện app muốn thực hiện tác vụ: cần mạng, thời hạn, idempotency.
2. Đặt công việc vào cơ chế được iOS hỗ trợ; xử lý cancellation, timeout và lỗi.
3. Kiểm tra dữ liệu offline trong trường hợp tác vụ bị trì hoãn hoặc không chạy.
4. Thử trên iPhone thật qua nhiều điều kiện có thể kiểm soát, không hứa tác vụ luôn được hệ thống gọi.
5. Với thông báo cục bộ, tách luồng lập lịch thông báo khỏi giả định app sẽ thức dậy để chạy mã lúc đúng giờ.

Không dùng vòng lặp timer vô hạn ở foreground hoặc một tiến trình tự giữ sống để thay thế chính sách chạy nền iOS.

### 10.2. Đo hiệu năng đúng thiết bị

Một animation mượt trên Mac không chứng minh mượt trên iPhone thấp hơn. Với bài thực hành, tập trung vào:

- **Thời gian khởi động:** phân biệt cold start sau khi process kết thúc và mở lại từ background.
- **Độ trễ thao tác:** thời gian nhấn “Lưu” đến khi UI xác nhận, phân biệt ghi local và đồng bộ mạng.
- **Bộ nhớ:** danh sách dài, ảnh kích thước lớn, chuyển màn hình nhiều lần, lỗi tăng bộ nhớ.
- **Pin/nhiệt:** tác vụ lặp, xử lý ảnh và network trên thiết bị thật dưới điều kiện có ghi nhận.
- **Mạng:** offline, mạng chậm, chuyển Wi-Fi sang di động khi có điều kiện được phép thử.

Dùng **Instruments**, Xcode Debug navigator/Profiler và các công cụ đo đạc phù hợp; ghi rõ bản build debug/release vì debug overhead có thể làm sai so sánh. Kết quả Instruments cũng cần bối cảnh về thiết bị, nguồn điện, trạng thái nền và dữ liệu thử. Không đưa ra kết luận tuyệt đối khi chỉ có một lần đo hoặc không kiểm soát biến số.

### 10.3. Khả năng tiếp cận và thao tác vật lý

Kiểm tra Dynamic Type, VoiceOver, giảm chuyển động, độ tương phản, màn hình nhỏ và thao tác một tay. Simulator giúp kiểm tra nhiều cấu hình giao diện; **thiết bị thật** giúp quan sát ngón cái với tới nút, vùng nhận chạm và cảm giác điều hướng. Tránh nút rất nhỏ hoặc chỉ diễn đạt trạng thái bằng màu sắc. Một màn hình PASS về bố cục trên Simulator nhưng thao tác nhầm trên iPhone thật vẫn là lỗi UX cần xử lý.

## 11. Thu thập log và bằng chứng có thể tái hiện

### 11.1. Công cụ thường dùng

| Công cụ | Dùng để làm gì | Lưu ý |
|---|---|---|
| **Xcode console/debugger** | Theo dõi log, breakpoint, stack trace lúc app chạy | Có thể dùng cho cả Simulator và thiết bị thật trong phiên debug |
| **Devices and Simulators** | Quản lý thiết bị, cài/xem app, thu thập crash logs tùy phiên bản | Xác định đúng đích và quyền truy cập thiết bị |
| **Console/Instruments** | Xem log hệ thống được phép và đo hiệu năng trên thiết bị | Lọc dữ liệu nhạy cảm, theo dõi điều kiện đo |
| **`simctl`** | Boot, cài app, launch, chụp màn hình, quản lý Simulator | Chỉ dùng cho Simulator, không thay thế lệnh cài iPhone thật |
| **XCTest/XCUITest** | Unit/UI automation và kết quả test | Cần test target, scheme/destination được cấu hình |
| **Ảnh/video và biên bản** | Cho thấy expected/actual và bước tái hiện | Ẩn dữ liệu cá nhân, tài khoản, thông báo riêng tư |

### 11.2. Mẫu biên bản lỗi

```text
Bug ID: IOS-UX-04
Ứng dụng: Nhật ký công việc
Phiên bản/build: [thực tế]
Kiểu chạy: Simulator / iPhone thật
Model/runtime/iOS: [thực tế]
Scheme/configuration: [thực tế]
Trạng thái app: cài mới / có dữ liệu / sau nâng cấp
Mạng: Wi-Fi / di động / offline
Permission: ảnh, thông báo [trạng thái thực tế]

Steps:
  1. Mở ứng dụng và tạo công việc "Gửi báo cáo".
  2. Chuyển app về background, sau đó quay lại.
  3. Mở lại danh sách và kiểm tra công việc.
Expected: Công việc và trạng thái đã lưu còn nguyên.
Actual: [điền kết quả quan sát]
Evidence: [ảnh/video/log đã loại dữ liệu nhạy cảm]
Result: PASS / FAIL / BLOCKED / N/A
```

Mẫu này **không phải lỗi đã được phát hiện**. Nó cho thấy cách ghi điều kiện để một người khác tái hiện. Không mặc định rằng một lỗi ở Simulator cũng xảy ra trên iPhone thật, hoặc ngược lại.

## 12. Ma trận kiểm thử iOS Simulator và thiết bị thật

Đối với app mẫu, tạo một lần chạy trên **Simulator S** và một lần chạy trên **iPhone D** nếu có. Dùng cùng phiên bản mã nguồn, xác định artifact build đích tương ứng; các mục tiêu kiểm thử có thể khác nhau tùy chức năng. Dữ liệu kiểm thử giả định: `CV-101` “Gọi khách hàng” (chưa xong), `CV-102` “Gửi báo cáo” (đã xong).

| Mã | Tình huống | Simulator S | iPhone D | Kết quả mong đợi |
|---|---|---|---|---|
| **IOS-01** | Cài, mở app và xác nhận phiên bản | **Cần thử** | **Cần thử** | App mở không crash, đúng màn hình và build |
| **IOS-02** | Tạo `CV-103`, sửa tiêu đề, đánh dấu xong | **Cần thử** | **Cần thử** | UI đúng, trạng thái cập nhật và lưu cục bộ |
| **IOS-03** | Home → mở lại khi có dữ liệu | **Cần thử** | **Cần thử** | Không mất dữ liệu, không hiện trạng thái sai |
| **IOS-04** | Kết thúc tiến trình rồi khởi động lại | **Cần thử** | **Cần thử** | Dữ liệu đã được lưu bền vững còn nguyên |
| **IOS-05** | Chuyển sang offline trước khi tạo và sửa việc | Có thể thử điều kiện mô phỏng | **Bắt buộc để xác nhận mạng thật** | Tạo/sửa local hoạt động; không báo đồng bộ giả |
| **IOS-06** | Mở bàn phím, chữ lớn, màn hình nhỏ | **Cần thử** | **Nên thử** | Trường nhập/nút Lưu còn tiếp cận được |
| **IOS-07** | VoiceOver, nhãn và thứ tự focus | **Có thể thử** | **Nên thử** | Nút/trạng thái đọc rõ, kích hoạt được |
| **IOS-08** | Chọn/hủy ảnh qua photo picker (nếu có) | **Cần thử logic picker** | **Cần thử quyền và ảnh thật** | Không mất công việc, hủy an toàn |
| **IOS-09** | Chụp ảnh bằng camera (nếu có) | Không dùng để kết luận phần cứng | **Bắt buộc** | Ảnh, quyền và luồng lưu hoạt động trên camera thực |
| **IOS-10** | Xin/từ chối/thay quyền thông báo (nếu có) | **Có thể thử nhiều trạng thái** | **Cần thử** | Hành vi đúng khi được cấp hoặc bị từ chối |
| **IOS-11** | Push mô phỏng hoặc APNs thật (nếu có) | Mô phỏng **không** chứng minh APNs | **Cần thử APNs thật** nếu phạm vi có push | Báo cáo phân biệt hai nguồn push |
| **IOS-12** | Sync/background task (nếu có) | Kiểm tra logic/debug | **Cần thử chính sách thực** | Không giả định chạy đúng giờ, dữ liệu vẫn đúng |
| **IOS-13** | Danh sách dài, ảnh lớn, đo bộ nhớ/độ trễ | Thử phát hiện lỗi logic | **Cần đo để kết luận thiết bị** | Không crash, đáp ứng ngưỡng sản phẩm đã chọn |
| **IOS-14** | Nâng cấp từ phiên bản có dữ liệu cũ | Có thể dựng trạng thái nâng cấp | **Cần thử** trên model/OS đại diện | Schema/migration giữ dữ liệu chính xác |
| **IOS-15** | Đổi foreground/background, xoay/chuyển hướng hỗ trợ | **Cần thử** | **Cần thử** | Không tạo dữ liệu trùng hoặc kẹt trạng thái |
| **IOS-16** | Bản debug device cài qua Xcode | Không áp dụng cho Simulator | **Bắt buộc** | Signing/provisioning cho phép cài/run hợp lệ |

Các chữ **“Cần thử”** là yêu cầu của kịch bản, **không phải PASS**. Tùy phạm vi sản phẩm, những ca liên quan ảnh, APNs hoặc nền có thể là `N/A` khi chức năng chưa tồn tại; nếu có chức năng nhưng không có thiết bị để thử, ghi `BLOCKED`.

### Một ca chi tiết: lưu ngoại tuyến và khôi phục

**IOS-05 — Offline write/read trên iPhone thật**

**Tiền điều kiện:** có bản build và kho lưu cục bộ thật, ghi nhận kết nối trước test; dữ liệu test không chứa thông tin cá nhân. Đảm bảo thao tác tắt mạng được thực hiện hợp lệ, kiểm tra rằng app thực sự không còn kết nối Internet (không chỉ một biểu tượng Wi-Fi thay đổi).

1. Mở app khi có mạng, tạo `CV-101` “Gọi khách hàng”, xác nhận lưu cục bộ.
2. Chuyển thiết bị sang trạng thái offline, kiểm tra app không truy cập được backend nếu có backend.
3. Tạo `CV-103` “Kiểm tra thiết bị”; đánh dấu `CV-101` hoàn thành.
4. Chuyển app về nền, rồi khởi động lại theo kịch bản đã ghi; giữ thiết bị offline.
5. Mở danh sách: `CV-101` vẫn hoàn thành và `CV-103` còn tồn tại. Không có banner “Đã đồng bộ máy chủ” nếu chưa đồng bộ.
6. Nếu app có sync, bật mạng trở lại, quan sát trạng thái sync và kiểm tra không tạo mục trùng. Nếu không có sync, dừng ở bước xác minh local.

**Expected:** thao tác cơ bản vẫn có thể thực hiện, dữ liệu local bền vững và phản hồi trạng thái không gây hiểu nhầm. **Actual:** phải ghi kết quả đo được. Lặp lại trên Simulator có thể giúp tái hiện logic, nhưng kết quả Simulator không thay cho bước kiểm tra trên mạng thực của iPhone.

### Cách phân loại kết quả

- `PASS`: đã chạy với điều kiện và artifact đã ghi, kết quả phù hợp expected.
- `FAIL`: đã chạy và quan sát hành vi sai; cần có bước tái hiện.
- `BLOCKED`: chưa thể chạy do thiết bị, tài khoản, capability hoặc môi trường chưa đủ.
- `N/A`: chức năng không nằm trong phạm vi app/bản build; có giải thích rõ.

Không dùng `PASS` thay cho `BLOCKED` chỉ vì không có iPhone thật hoặc APNs sandbox phù hợp.

## 13. Từ kết quả kiểm thử đến quyết định phát hành

Một báo cáo “đã chạy được trên Simulator” là điều kiện tốt cho phát triển, **không phải bằng chứng phát hành đầy đủ**. Trước khi phân phối bản thử hoặc phát hành, nhóm nên trả lời:

1. Bản build nào đã được test? `bundleIdentifier`, version/build number, scheme, configuration, entitlement có đúng artifact sẽ phân phối không?
2. Đã chạy trên **iPhone thật** nào? Có tương ứng nhóm OS, kích cỡ màn hình và khả năng phần cứng mà sản phẩm tuyên bố hỗ trợ không?
3. Những hành vi quan trọng nào chưa thử: quyền thông báo, photo picker, camera, dữ liệu offline, nâng cấp schema, background, accessibility?
4. Các lỗi nghiêm trọng đã có bằng chứng sửa lại trên đúng thiết bị chưa?
5. Khả năng phát hành bằng TestFlight/App Store, signing và các chính sách nền tảng đã được xem xét riêng chưa?

Nếu dùng giải pháp **Flutter/React Native**, code UI chia sẻ nhiều hơn nhưng vẫn có **bản build iOS Simulator** và **bản build iOS device**, phụ thuộc vào plugin native, signing và quyền theo iOS. Không kết luận một tính năng đã chạy trên Android Emulator thì tương đương đã kiểm chứng trên iPhone, cũng không coi JavaScript/Dart debug trên Simulator là đủ để đánh giá hiệu năng release trên máy thật.

## 14. Bài tập thực hành và tự đối chiếu

### Đề bài

Bạn được giao kiểm thử ứng dụng iOS “Nhật ký công việc” vừa có bản SwiftUI chạy trong Xcode. App tối thiểu có màn hình tạo/đánh dấu công việc và lưu cục bộ. Thiết bị mục tiêu: **một profile iOS Simulator có runtime phù hợp và một iPhone thật khi được cấp phép**. Nếu không có iPhone hoặc không đủ signing, hãy thực hiện phần Simulator và ghi rõ phần thiết bị thật bị chặn; không suy đoán kết quả.

**Hãy nộp:**

1. Bảng môi trường gồm macOS, Xcode version, runtime Simulator, iOS deployment target, scheme, bundle ID, build và iPhone/OS (nếu có).
2. Kết quả `xcrun simctl list devices available`, ít nhất một lần khởi động Simulator, cài/chạy app và một ảnh màn hình không chứa dữ liệu cá nhân.
3. Kết quả chạy ít nhất các ca `IOS-01`, `IOS-02`, `IOS-03`, `IOS-04`, `IOS-06`, `IOS-15` trên Simulator; các ca khác theo khả năng chức năng và môi trường.
4. Nếu có iPhone thật, thực hiện `IOS-01`, `IOS-02`, `IOS-04`, `IOS-05`, `IOS-16` trên máy, kèm kiểm tra đổi cỡ chữ và trạng thái mạng.
5. Một biên bản bug hoặc quan sát cụ thể từ test, kể cả khi không có bug thì ghi rõ dữ kiện đã thử và những giới hạn còn lại.
6. Bảng so sánh **kết quả Simulator và iPhone thật** cho các ca đã chạy, chỉ ra vì sao có/không có khác biệt.

### Checklist tự đánh giá

- [ ] Không nhầm **Simulator app**, iOS Simulator runtime, simulated device và iPhone thật.
- [ ] Xác định được phiên bản Xcode, SDK, deployment target và scheme của build đang kiểm tra.
- [ ] Dùng `simctl` hoặc Xcode để khởi động/cài/run/chụp ảnh đúng thiết bị mô phỏng.
- [ ] Hiểu rằng bản build Simulator và bản build thiết bị có đích khác nhau.
- [ ] Nếu chạy máy thật, xác minh signing, Developer Mode và quyền tin cậy của thiết bị hợp lệ.
- [ ] Tác vụ tạo/sửa công việc không mất dữ liệu sau mở lại; kiểm tra offline không lẫn với đồng bộ backend.
- [ ] Đã xét trạng thái từ chối quyền và các giới hạn background/notification nếu feature tồn tại.
- [ ] Có kiểm tra cỡ chữ, bàn phím, VoiceOver và thao tác thực trên thiết bị khi có điều kiện.
- [ ] Mỗi PASS có expected, actual, build và thiết bị; không suy kết quả của một môi trường sang môi trường kia.
- [ ] Không làm lộ token, thông tin signing hoặc dữ liệu riêng tư trong log và ảnh.

### Câu hỏi tự đối chiếu

1. Vì sao một app chạy trên iOS Simulator nhưng chưa thể cài lên iPhone thật? Điều gì khác giữa SDK/build destination, provisioning và Developer Mode?
2. Khi cần kiểm thử camera và tính năng đính kèm ảnh, phần nào có thể kiểm tra trên Simulator, phần nào cần thiết bị thật?
3. Tại sao `simctl push` không đủ để kết luận APNs từ backend sản xuất đến iPhone hoạt động chính xác?
4. Khi app đã ghi dữ liệu local, vì sao việc chuyển nền, force quit và hệ thống tự thu hồi tiến trình cần được ghi thành các kịch bản khác nhau?
5. Nếu màn hình chạy mượt trên Simulator nhưng lag khi kéo danh sách nhiều ảnh trên iPhone cũ, cần thu thập dữ liệu hiệu năng nào trước khi sửa?
6. Vì sao phiên bản React Native hoặc Flutter vẫn phải kiểm thử trên thiết bị iOS thật, dù phần lớn UI có thể dùng chung với Android?

**Kết luận:** Simulator và iPhone thật **bổ sung chứ không thay thế nhau**. Simulator giúp lặp nhanh, thử nhiều runtime/profile, tự động hóa và cô lập lỗi; thiết bị thật xác nhận cách hệ điều hành, phần cứng, signing, quyền, mạng, năng lượng và người dùng tương tác trong điều kiện thực. Kiểm thử tốt là kiểm thử **có phạm vi, có bằng chứng, có giới hạn được ghi rõ**, đặc biệt với dữ liệu ngoại tuyến, quyền truy cập và tác vụ nền trên iOS.
