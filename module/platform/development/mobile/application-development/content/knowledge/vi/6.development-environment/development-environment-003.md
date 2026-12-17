# Thiết lập emulator, simulator và cấu hình thiết bị ảo

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **Android Emulator**, **Android Virtual Device (AVD)** và **iOS Simulator**; giải thích lợi ích và giới hạn của từng công cụ.
- Chuẩn bị máy phát triển, SDK, system image/runtime và cơ chế tăng tốc cần thiết để khởi chạy thiết bị ảo Android hoặc iOS.
- Tạo, cấu hình và khởi động thiết bị ảo từ Android Studio hoặc Xcode; thực hiện các thao tác cơ bản bằng **adb**, **emulator** và **simctl**.
- Kiểm tra ứng dụng với nhiều phiên bản hệ điều hành, kích thước màn hình, ngôn ngữ, quyền truy cập, kết nối mạng và trạng thái vòng đời.
- Nhận biết những phép thử phải chuyển sang **thiết bị thật**, nhất là camera, cảm biến, quyền, tác vụ nền, hiệu năng và phát hành.
- Định nghĩa bộ cấu hình thiết bị có thể tái tạo để các thành viên của nhóm **MOBILE_APPLICATION_DEVELOPMENT** cùng kiểm thử ứng dụng Android/iOS.

## 1. Thiết bị ảo giúp ích gì trong phát triển di động?

Khi thiết kế, kiểm thử và phát hành ứng dụng di động, nhóm thường cần xác minh sản phẩm trên nhiều phiên bản Android/iOS, kích thước màn hình và điều kiện sử dụng. Mua đủ số thiết bị vật lý ngay từ đầu có thể tốn kém; thiết bị ảo cho phép lặp lại nhiều tình huống nhanh hơn trong quá trình phát triển.

**Android Emulator** là chương trình chạy một môi trường Android ảo hóa hoặc mô phỏng trên máy tính. **AVD** là cấu hình xác định phần cứng ảo, phiên bản hệ điều hành, system image và các lựa chọn liên quan để Emulator khởi chạy. Một máy có thể có nhiều AVD, mỗi AVD tương ứng với một kịch bản kiểm thử.

**iOS Simulator** là công cụ đi kèm hệ sinh thái Xcode trên macOS, chạy ứng dụng được xây dựng cho môi trường simulator cùng iOS simulator runtime. Nó tái hiện nhiều API và giao diện iOS nhưng **không phải một chiếc iPhone vật lý được mô phỏng đầy đủ**; việc chạy ứng dụng iOS Simulator cũng khác với chạy binary dành cho iPhone thật.

| Khái niệm | Ý nghĩa | Không nên nhầm với |
| --- | --- | --- |
| Android SDK | API, công cụ build, debug và các gói hỗ trợ phát triển Android | Bản hệ điều hành Android đang chạy trong thiết bị ảo |
| Android Emulator | Chương trình khởi chạy môi trường Android trên máy phát triển | Một AVD cụ thể |
| AVD | Hồ sơ cấu hình thiết bị Android ảo | Một thiết bị Android vật lý |
| Android system image | Tệp hệ thống Android theo API level, kiến trúc CPU và loại dịch vụ đi kèm | Bản APK/AAB của ứng dụng |
| Xcode | IDE và chuỗi công cụ build/debug cho hệ sinh thái Apple | Bản iOS simulator runtime |
| iOS Simulator | Ứng dụng/công cụ chạy môi trường mô phỏng iPhone/iPad trên Mac | iPhone thật hoặc dịch vụ phân phối App Store |
| Simulator runtime | Phiên bản hệ điều hành hỗ trợ chạy thiết bị giả lập trong Simulator | iOS SDK dùng để biên dịch |

Thiết bị ảo phù hợp với việc dựng giao diện, thử điều hướng, kiểm tra lỗi khi thay đổi cấu hình, chạy một số kiểm thử tự động và tái hiện lỗi có điều kiện xác định. Tuy nhiên, các bài đo hiệu năng, pin, camera, Bluetooth, NFC, cảm biến và quy định chạy nền vẫn cần kiểm chứng trên phần cứng thực.

## 2. Chọn môi trường chạy: máy chủ quyết định công cụ nào khả dụng

### 2.1. Điều kiện tối thiểu về máy phát triển

Trước khi cài đặt, hãy kiểm tra:

1. **Hệ điều hành máy phát triển:** Windows, Linux hoặc macOS với bản hỗ trợ của IDE/SDK đã chọn.
2. **CPU và ảo hóa phần cứng:** hỗ trợ cơ chế tăng tốc được Android Emulator chấp nhận; nếu cần, bật tính năng ảo hóa trong BIOS/UEFI và cấu hình hypervisor của hệ điều hành.
3. **RAM, CPU và dung lượng đĩa:** mỗi thiết bị ảo tiêu thụ bộ nhớ và dung lượng riêng; system image, snapshot, log và dữ liệu ứng dụng có thể tăng đáng kể.
4. **Quyền cài đặt:** có quyền tải SDK/system image, cập nhật công cụ và cấu hình thành phần ảo hóa.
5. **Khả năng kết nối:** có thể tải runtime, package và dependency; trong môi trường doanh nghiệp cần kiểm tra proxy, firewall và chứng chỉ.
6. **Phiên bản tương thích:** IDE, bộ công cụ, system image/runtime và kiến trúc máy phải tương thích theo tài liệu chính thức của phiên bản đang sử dụng.

Không áp dụng một con số RAM hay phiên bản SDK cố định cho mọi máy; yêu cầu thay đổi theo thiết bị ảo, system image và đời công cụ. Nếu khởi chạy nhiều máy ảo đồng thời, nhu cầu tài nguyên tăng mạnh.

### 2.2. Khác biệt quan trọng giữa Windows, Linux và macOS

| Máy phát triển | Android Emulator | iOS Simulator |
| --- | --- | --- |
| Windows | Có thể phát triển và chạy với Android Studio/SDK và tăng tốc tương thích | Không chạy iOS Simulator/Xcode gốc |
| Linux | Có thể phát triển và chạy với Android Studio/SDK; thường dùng tăng tốc dựa trên KVM khi tương thích | Không chạy iOS Simulator/Xcode gốc |
| macOS | Có thể phát triển Android và sử dụng Android Emulator với cơ chế ảo hóa được hỗ trợ | Dùng Xcode và Simulator trực tiếp trên Mac tương thích |

**Điểm cần quyết định sớm:** để xây dựng và kiểm thử iOS bằng Xcode/Simulator, nhóm cần môi trường macOS tương thích. Nếu đội chủ yếu dùng Windows, có thể vẫn phát triển Android hoặc phần mã đa nền tảng trên Windows, nhưng cần một máy Mac hoặc môi trường build macOS hợp lệ cho phần việc iOS tương ứng. Một framework đa nền tảng **không làm biến mất yêu cầu về công cụ Apple**.

### 2.3. Kiểm tra tăng tốc Android Emulator

Android Emulator có thể chạy rất chậm hoặc không khởi động nếu không tìm được cơ chế tăng tốc phù hợp. Các cách tăng tốc phụ thuộc hệ điều hành/kiến trúc:

- **Windows:** cơ chế hypervisor được Android Emulator hỗ trợ, thường liên quan Windows Hypervisor Platform trên cấu hình tương thích. Một số máy có xung đột giữa các thành phần ảo hóa.
- **Linux:** thường sử dụng KVM khi phần cứng và quyền truy cập cho phép.
- **macOS:** sử dụng cơ chế ảo hóa/tăng tốc tương ứng do macOS và Android Emulator hỗ trợ.

Không nên bật/tắt hàng loạt tính năng hệ thống một cách tùy tiện. Khi có lỗi, đọc thông báo từ Emulator và kiểm tra hướng dẫn tăng tốc tương ứng với **đúng hệ điều hành, kiến trúc CPU và phiên bản công cụ**. Nếu làm việc trong máy ảo khác, cần xác nhận khả năng nested virtualization thay vì mặc định nó luôn hoạt động.

## 3. Android: cài các thành phần cần thiết

### 3.1. Thành phần cần có

Một môi trường Android cơ bản thường gồm:

| Thành phần | Dùng để làm gì? |
| --- | --- |
| Android Studio | IDE, chỉnh sửa ứng dụng, khởi chạy và theo dõi phiên debug |
| Android SDK Platform | API và tài nguyên để biên dịch với Android API level đã chọn |
| Android SDK Platform-Tools | Công cụ quản lý thiết bị và gỡ lỗi, đặc biệt **adb** |
| Android Emulator | Chương trình khởi chạy Android Virtual Device |
| System image | Phiên bản Android với kiến trúc CPU và tập dịch vụ được lựa chọn cho AVD |
| SDK Build-Tools và thành phần build | Phục vụ biên dịch/đóng gói, thường được hệ thống build quản lý |

Trong Android Studio, mở **SDK Manager** để xem SDK Platforms và SDK Tools. Bảo đảm đã cài Android Emulator, Android SDK Platform-Tools, một Android SDK Platform phù hợp và ít nhất một system image có thể sử dụng.

Thư mục SDK có thể khác nhau giữa máy và có thể được IDE chọn từ cấu hình hiện có. Hãy kiểm tra vị trí SDK trong Settings/Preferences của Android Studio thay vì tự giả định đường dẫn cố định trên mọi hệ điều hành.

### 3.2. Phân biệt các mức API trước khi chọn image

- **compileSdk:** tập API mà dự án dùng khi biên dịch.
- **minSdk:** mức API thấp nhất ứng dụng dự kiến hỗ trợ.
- **targetSdk:** mức API mà ứng dụng công bố hướng tới; có thể ảnh hưởng đến hành vi và yêu cầu tương thích.
- **API level của AVD:** phiên bản Android thực sự chạy trong thiết bị ảo.

Không nhất thiết tạo AVD với cùng mức API của compileSdk. Để phát hiện lỗi tương thích, cần kiểm tra ít nhất một AVD ở **mức API thấp được hỗ trợ** và một AVD ở **mức mới phù hợp mục tiêu phát hành**. Phần nào phụ thuộc API mới phải có kiểm tra khả dụng hoặc cách xử lý khác trên thiết bị cũ.

### 3.3. Chọn loại system image

Trong Device Manager, danh sách image thường thể hiện API level, kiến trúc như x86_64 hoặc arm64 và biến thể image:

| Loại image | Trường hợp thích hợp | Lưu ý |
| --- | --- | --- |
| Android system image/AOSP phù hợp | Kiểm thử API Android nền tảng trong môi trường không phụ thuộc dịch vụ độc quyền | Có thể không có Google Play services |
| Google APIs image | Cần một số Google APIs hoặc thành phần liên quan để thử tích hợp | Tính năng thực tế phụ thuộc biến thể image |
| Google Play image | Muốn kiểm tra môi trường có Play Store/Play services trong phạm vi hỗ trợ | Không thay thế hoàn toàn hành vi mọi thiết bị thương mại |

Chọn kiến trúc image tương thích máy host và khả năng tăng tốc. Ví dụ, máy Intel/AMD thường có image x86_64 phù hợp; trên máy dùng Apple Silicon cần chú ý image ARM được hỗ trợ. Không tự cho rằng mọi tổ hợp API level, kiến trúc và Google Play image đều có sẵn.

## 4. Android: tạo và khởi động AVD bằng Android Studio

### 4.1. Quy trình tạo

1. Mở **Android Studio → Device Manager**. Tên/vị trí menu có thể hơi khác giữa các phiên bản IDE.
2. Chọn **Create Device** hoặc lựa chọn tạo thiết bị ảo tương đương.
3. Chọn **hardware profile**: kiểu điện thoại, tablet, thiết bị gập hoặc cấu hình phù hợp bài toán; ghi nhận kích thước và mật độ màn hình.
4. Chọn **system image**: API level, kiến trúc, biến thể có/không có dịch vụ Google theo nhu cầu. Nếu image chưa tải, thực hiện tải bằng SDK Manager hoặc trình tạo thiết bị.
5. Mở phần **Advanced Settings** nếu cần điều chỉnh RAM, bộ nhớ, camera, đồ họa, hướng màn hình hoặc các cấu hình được phiên bản công cụ hỗ trợ.
6. Đặt **tên AVD có ý nghĩa**, ví dụ: Android_Phone_LowAPI hoặc Android_Tablet_NewAPI, và hoàn tất tạo.
7. Trong Device Manager, chọn **Run/Start** để khởi động. Chờ Android vào trạng thái sẵn sàng.
8. Chọn AVD đó làm thiết bị chạy trong Android Studio, build và chạy bản debug của dự án.

Không nên bắt đầu với hàng chục AVD. Hãy tạo một máy có thể chạy ổn, sau đó bổ sung những profile phục vụ rủi ro tương thích cụ thể.

### 4.2. Cấu hình những thông số nào?

| Nhóm cấu hình | Tác động trong kiểm thử | Gợi ý thực hành |
| --- | --- | --- |
| Kích thước/mật độ màn hình | Layout, font, giới hạn vùng chạm | Một điện thoại nhỏ và một màn hình lớn nếu ứng dụng hỗ trợ |
| API level | API hệ thống, quyền, lifecycle, hành vi tương thích | Kiểm tra mức thấp nhất và các mức mới quan trọng |
| Hướng màn hình | Khôi phục trạng thái, bố cục khi xoay | Xoay trong lúc điền biểu mẫu |
| RAM/bộ nhớ dữ liệu | Khả năng cài đặt, chạy và lưu cache | Không đặt quá cao so với máy host; thử tình huống thiếu dung lượng |
| Camera front/back | Chụp ảnh và cách API nhận nguồn hình | Camera ảo không chứng minh chất lượng camera thật |
| Graphics/acceleration | Khả năng render, tốc độ chạy, tương thích host | Ưu tiên chế độ được khuyến nghị, điều chỉnh khi lỗi đồ họa |
| Google services | Push, bản đồ, đăng nhập hoặc SDK phụ thuộc GMS | Chọn đúng loại image hoặc bổ sung thiết bị thật |
| Snapshot/Quick Boot | Tốc độ mở lại và trạng thái được giữ | Dùng để phát triển nhanh, Cold Boot khi nghi ngờ snapshot lỗi |

**Quick Boot/snapshot** giữ một phần trạng thái thiết bị để mở lại nhanh. **Cold Boot** khởi động mới thay vì nạp snapshot. **Wipe Data** xóa dữ liệu người dùng của AVD và làm lại môi trường theo cấu hình hiện có; chỉ dùng khi đã chấp nhận mất ứng dụng, dữ liệu và cấu hình đang nằm trong thiết bị ảo.

Không coi snapshot là hình thức sao lưu dữ liệu ứng dụng đáng tin cậy. Nếu cần kiểm thử migration, backup/restore hoặc bản nháp ngoại tuyến, phải thiết kế kịch bản kiểm thử riêng.

## 5. Android: kiểm tra và điều khiển AVD bằng dòng lệnh

Android SDK cung cấp chương trình **emulator** và **adb**. Có thể gọi chúng từ terminal nếu thư mục tương ứng nằm trên PATH, hoặc dùng đường dẫn tới bộ công cụ trong SDK. Ví dụ:

~~~bash
# Liệt kê AVD đã tạo
emulator -list-avds

# Khởi động AVD theo tên thực tế lấy ở lệnh phía trên
emulator -avd Android_Phone_LowAPI

# Liệt kê thiết bị đang kết nối và trạng thái
adb devices -l

# Khi chỉ có một thiết bị thích hợp:
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk

# Xem kích thước hiển thị và mật độ thiết bị
adb shell wm size
adb shell wm density
~~~

Đây là ví dụ lệnh; **Android_Phone_LowAPI** chỉ là tên giả định. Khi dùng nhiều máy ảo hoặc thiết bị thật đồng thời, cần xác định serial bằng adb devices và thêm tùy chọn **-s** cho từng lệnh để tránh điều khiển nhầm thiết bị.

Ví dụ với serial **emulator-5554** (chỉ dùng nếu chính lệnh adb devices đã hiển thị serial này):

~~~bash
adb -s emulator-5554 shell getprop ro.build.version.sdk
adb -s emulator-5554 logcat
~~~

Để cài APK debug đã được build:

~~~bash
# Thay đường dẫn bằng APK thực tế do dự án tạo ra
adb install -r path/to/app-debug.apk

# Xem log khi cần chẩn đoán; dùng Ctrl+C để kết thúc lệnh theo dõi
adb logcat
~~~

Tùy ứng dụng, lệnh cài đặt có thể thất bại vì APK không tương thích API level, kiến trúc, chữ ký hoặc dung lượng lưu trữ. Không nên suy ra lỗi SDK chỉ vì ứng dụng chưa cài được; hãy đọc thông báo cụ thể của adb.

### 5.1. Một số thao tác cần phân biệt

- **Đóng màn hình ứng dụng:** UI mất foreground, chưa chắc tiến trình bị hủy.
- **Force stop ứng dụng:** trạng thái bị dừng theo cơ chế Android; không tương đương mọi tình huống hệ điều hành thu hồi tiến trình. Các công việc nền có thể không được phép chạy như trạng thái bình thường cho tới khi người dùng mở lại.
- **Tắt AVD:** dừng toàn bộ hệ điều hành ảo; dữ liệu đã ghi đúng nơi có thể tồn tại qua lần khởi động lại tùy chế độ reset.
- **Wipe Data:** xóa dữ liệu AVD; chỉ nên dùng như thao tác reset có chủ đích.

Khi thử khả năng khôi phục bản nháp, hãy ghi rõ đã **tắt màn hình, chuyển ứng dụng, force stop, restart hay wipe data**. Những thao tác này không cho cùng một kết quả mong đợi.

## 6. iOS: chuẩn bị Xcode và Simulator trên macOS

### 6.1. Cài đặt và chọn runtime

1. Sử dụng **máy Mac và phiên bản macOS** tương thích với Xcode cần dùng.
2. Cài Xcode qua kênh phân phối được Apple hỗ trợ và hoàn tất các bước thiết lập ban đầu.
3. Mở **Xcode → Settings** rồi tìm khu vực quản lý **Platforms/Components** tùy phiên bản, kiểm tra iOS Simulator runtime.
4. Tải runtime phù hợp với phiên bản iOS cần kiểm thử nếu chưa có. Không phải mọi phiên bản runtime cũ đều có sẵn trong mọi bản Xcode.
5. Mở **Simulator** từ Xcode (thường qua Open Developer Tool → Simulator) hoặc chọn một simulator làm run destination trong project.
6. Mở cửa sổ **Devices and Simulators** để xem, tạo hoặc quản lý danh sách thiết bị iOS mô phỏng.

**Phân biệt:** iOS SDK được Xcode dùng khi build; iOS simulator runtime là môi trường thiết bị mô phỏng; deployment target chỉ là phiên bản iOS tối thiểu mà ứng dụng công bố hỗ trợ. Ba thành phần liên quan nhưng không thay thế cho nhau.

Nếu một phiên bản iOS cũ không còn runtime phù hợp với bản Xcode và macOS đang dùng, không cố lấy kết quả trên runtime khác rồi khẳng định đã kiểm thử bản cũ. Cần điều chỉnh ma trận test và bổ sung thiết bị vật lý hoặc môi trường hợp lệ để kiểm chứng.

### 6.2. Tạo thiết bị iOS mô phỏng

1. Trong Xcode, mở **Window → Devices and Simulators** và chọn tab **Simulators**.
2. Chọn thêm một simulator mới bằng điều khiển tương ứng.
3. Đặt tên profile dễ nhận diện, chọn **Device Type** (ví dụ iPhone thuộc nhóm màn hình nhỏ hoặc lớn) và **OS Version/runtime** đã được cài.
4. Tạo thiết bị và chọn nó trong danh sách run destination hoặc mở từ ứng dụng Simulator.
5. Build ứng dụng cho đích **iOS Simulator**, chạy và kiểm tra hiển thị ban đầu.
6. Nếu cần thử từ trạng thái sạch, xóa dữ liệu của simulator cụ thể sau khi bảo đảm không cần giữ nội dung đang có.

Simulator iOS có thể cung cấp nhiều kiểu thiết bị nhưng không hỗ trợ đầy đủ phần cứng, radio và giới hạn năng lượng như iPhone. Tên mẫu máy, phiên bản runtime và vị trí menu có thể thay đổi sau khi nâng Xcode.

### 6.3. Một số khác biệt về binary

Ứng dụng build cho **iOS Simulator** và bản build chạy trên **iPhone vật lý** có đích build khác nhau. Không lấy một app bundle dành cho Simulator làm bằng chứng rằng binary iOS device đã sẵn sàng đưa lên App Store.

Trong dự án đa nền tảng hoặc dùng thư viện native đóng gói sẵn, cần bảo đảm dependency chứa biến thể phù hợp với **simulator architecture và device architecture** đang dùng. Lỗi liên kết một framework chỉ có binary dành cho thiết bị thật là một lỗi cấu hình phụ thuộc, không phải bằng chứng rằng toàn bộ chức năng của app bị hỏng.

## 7. iOS: dùng xcrun simctl để tự động hóa thao tác cơ bản

Xcode cung cấp công cụ **simctl**, thường gọi qua **xcrun**. Các lệnh dưới đây chạy trong Terminal macOS đã cấu hình Xcode command-line tools:

~~~bash
# Liệt kê các runtime đã cài
xcrun simctl list runtimes

# Liệt kê simulator có thể sử dụng
xcrun simctl list devices available

# Mở giao diện Simulator
open -a Simulator

# Khởi động thiết bị theo UDID thực tế của kết quả list
xcrun simctl boot UDID_DA_CHON

# Chờ thiết bị đó khởi động tới trạng thái sẵn sàng
xcrun simctl bootstatus UDID_DA_CHON -b

# Chụp ảnh màn hình simulator đang boot
xcrun simctl io booted screenshot screenshot-simulator.png

# Dừng simulator theo UDID
xcrun simctl shutdown UDID_DA_CHON
~~~

**UDID_DA_CHON** là chỗ giữ chỗ: khi thao tác thật phải thay bằng UDID được lệnh list trả về. Nếu thiết bị đã boot, lệnh boot một lần nữa có thể báo lỗi trạng thái; hãy kiểm tra trước. Nếu có nhiều simulator cùng bật, từ **booted** có thể không xác định duy nhất thiết bị bạn cần; sử dụng UDID cụ thể để điều khiển rõ ràng.

Một số thao tác khác có ích khi có bản ứng dụng simulator đã build:

~~~bash
# Cài .app đã build cho simulator vào thiết bị đang boot
xcrun simctl install booted path/to/App.app

# Mở app bằng bundle identifier đã khai báo trong project
xcrun simctl launch booted com.example.mobileapp

# Kết thúc tiến trình ứng dụng theo bundle identifier
xcrun simctl terminate booted com.example.mobileapp
~~~

Trong ví dụ, **path/to/App.app** và **com.example.mobileapp** phải được thay bằng đường dẫn và bundle identifier của dự án. Không dùng câu lệnh cho thiết bị thật nếu lệnh đang nhắm vào Simulator.

Khi thật sự muốn reset dữ liệu của một simulator:

~~~bash
# Thao tác phá hủy dữ liệu trên simulator cụ thể; kiểm tra UDID trước
xcrun simctl erase UDID_DA_CHON
~~~

Lệnh erase có thể xóa ứng dụng, bản nháp, dữ liệu và cấu hình của simulator đó. Chỉ sử dụng như một phần của kịch bản kiểm thử môi trường sạch, sau khi đã lưu những dữ liệu cần giữ.

## 8. Thiết kế ma trận cấu hình thiết bị ảo có mục tiêu

Một thiết bị ảo duy nhất không đại diện cho tất cả người dùng. Tuy nhiên, tạo quá nhiều thiết bị làm tốn tài nguyên và kéo dài vòng kiểm thử. Nên chọn theo **mức độ rủi ro sản phẩm**.

Một ma trận khởi đầu minh họa cho ứng dụng quản lý phiếu kỹ thuật trên Android và iOS:

| Profile | Nền tảng | Cấu hình cần đại diện | Mục tiêu kiểm thử |
| --- | --- | --- | --- |
| A1 — Android hỗ trợ tối thiểu | Android | Điện thoại màn hình nhỏ, API level bằng minSdk đã công bố | API tương thích, màn hình hẹp, lưu ngoại tuyến |
| A2 — Android mới | Android | Điện thoại phổ biến, API level mới được dự án hỗ trợ | Quyền truy cập, thay đổi hành vi OS, build mới |
| A3 — Android màn hình lớn | Android | Tablet hoặc thiết bị gập nếu sản phẩm hỗ trợ | Responsive layout, xoay màn hình, khôi phục UI |
| I1 — iOS hỗ trợ tối thiểu | iOS | iPhone nhỏ và runtime tối thiểu có thể kiểm thử hợp lệ | Deployment target, layout, tính khả dụng API |
| I2 — iOS mới | iOS | iPhone gần thế hệ mục tiêu, runtime mới | Quyền, navigation, xử lý scene lifecycle |
| I3 — iPad | iOS | iPad nếu sản phẩm hỗ trợ | Bố cục lớn, chuyển đổi kích cỡ cửa sổ |

Đây là **vai trò của profile**, không phải danh sách model hoặc phiên bản bắt buộc. Nhóm cần điền các mức API/iOS thực tế từ cấu hình dự án, thống kê thiết bị mục tiêu và các bản SDK còn được hỗ trợ. Nếu app chỉ phục vụ điện thoại, không cần kiểm thử iPad chỉ để đủ số hàng.

Ngoài cấu hình thiết bị, mỗi profile có thể chạy với các biến thể:

- **Ngôn ngữ:** tiếng Việt, tiếng Anh hoặc những ngôn ngữ chính sản phẩm hỗ trợ.
- **Cỡ chữ:** mặc định và cỡ chữ lớn; kiểm tra nút, biểu mẫu và accessibility.
- **Giao diện:** sáng/tối nếu ứng dụng hỗ trợ.
- **Hướng màn hình:** dọc/ngang, thử đổi khi đang nhập.
- **Quyền:** chưa yêu cầu, được cấp, bị từ chối, bị thu hồi sau khi dùng.
- **Mạng:** bình thường, ngắt kết nối, độ trễ cao, kết nối trở lại.
- **Dữ liệu:** cài mới, dữ liệu sẵn có, hàng đợi đồng bộ, database cần migration.

Tránh tính tích Descartes của mọi biến thể nếu không cần thiết. Chọn các tổ hợp có khả năng phát hiện lỗi rủi ro cao và duy trì thêm một số ca hồi quy.

## 9. Cấu hình ngôn ngữ, màn hình, quyền và thiết bị

### 9.1. Kích thước và khả năng hiển thị

Trên Android Emulator, kiểm tra device profile, mật độ màn hình và các tùy chọn hiển thị/thiết lập của Android. Trên iOS Simulator, chọn model iPhone/iPad phù hợp và thay đổi cỡ chữ/hướng theo những khả năng mà công cụ cung cấp.

Các bài thử quan trọng:

1. Màn hình đăng nhập không bị cắt nút xác nhận ở kích thước nhỏ.
2. Bàn phím bật lên không che trường đang nhập hoặc hành động chính.
3. Khi đổi dọc/ngang, dữ liệu biểu mẫu không mất.
4. Cỡ chữ lớn không làm thông báo hoặc nút quan trọng biến mất.
5. Vùng chạm, màu sắc và nhãn trạng thái vẫn dễ sử dụng khi bật công cụ trợ năng.

Thiết bị ảo giúp kiểm tra phần lớn bố cục, nhưng còn cần quan sát trên điện thoại thật để đánh giá độ sáng, khả năng chạm, notch/cutout và hiệu năng vẽ.

### 9.2. Thử quyền truy cập

Thiết kế một chuỗi thử thay vì chỉ chấp nhận quyền ngay lần đầu:

1. Cài mới và chưa có quyền.
2. Yêu cầu quyền tại thời điểm người dùng thực sự cần tính năng.
3. Từ chối quyền; ứng dụng phải phản hồi rõ và không mất dữ liệu.
4. Cấp quyền nếu nền tảng cho phép và thử lại.
5. Thu hồi quyền qua phần Settings của hệ điều hành, quay lại ứng dụng.
6. Kiểm tra app xử lý đúng quyền giới hạn hoặc một phần theo API phiên bản đang chạy.

Một số bộ chọn ảnh của hệ thống không yêu cầu truy cập toàn bộ thư viện. Vì vậy, cần thử **đúng API mà ứng dụng sử dụng** và tránh đặt giả định mọi thao tác chọn ảnh phải được cấp cùng một quyền.

### 9.3. Giả lập vị trí, camera và cảm biến

Android Emulator thường cung cấp **Extended Controls**, bao gồm các tùy chọn như Location và mô phỏng một số loại sự kiện phần cứng. iOS Simulator cũng có các lựa chọn mô phỏng vị trí và một số điều kiện môi trường. Vị trí menu, cảm biến hỗ trợ và mức độ chính xác phụ thuộc phiên bản công cụ.

Với ứng dụng có chức năng ghi vị trí:

- Thử tọa độ hợp lệ trong phạm vi hoạt động và vị trí nằm ngoài phạm vi.
- Thử người dùng từ chối quyền vị trí.
- Thử ứng dụng mất quyền trong khi biểu mẫu đang mở.
- Kiểm tra nhãn vị trí do người dùng chọn/mô phỏng được đánh dấu hợp lý trong log kiểm thử.

Với camera, ảnh test chỉ xác nhận **luồng chọn/chụp và xử lý tệp** trong điều kiện simulator/emulator có hỗ trợ. Không thể dùng hình camera ảo để kết luận autofocus, thiếu sáng, chất lượng ảnh hoặc tác động pin trên thiết bị thật.

## 10. Kết nối từ thiết bị ảo tới máy chủ phát triển

Một lỗi rất thường gặp: backend đang chạy trên máy tính ở địa chỉ localhost, nhưng ứng dụng trong thiết bị ảo không truy cập được.

### 10.1. Hiểu đúng localhost

**localhost/127.0.0.1** luôn chỉ môi trường mạng đang thực hiện yêu cầu. Trên Android Emulator tiêu chuẩn, đây thường là **chính thiết bị Android ảo**, không phải máy tính host. Android Emulator cung cấp địa chỉ đặc biệt **10.0.2.2** để truy cập loopback của máy phát triển trong cấu hình mạng emulator thông dụng.

Ví dụ nếu backend phát triển đang nghe cổng 8080 trên máy host:

~~~text
Android Emulator:
  http://10.0.2.2:8080

iOS Simulator trên cùng Mac:
  http://localhost:8080

Android/iPhone thật trên cùng LAN:
  http://DIA_CHI_LAN_CUA_MAY_CHU:8080
~~~

Địa chỉ trên là **ví dụ cho môi trường phát triển cụ thể**, không phải cấu hình production. iOS Simulator thường dùng mạng của Mac nên có thể truy cập dịch vụ localhost trên máy Mac; Android Emulator dùng địa chỉ 10.0.2.2 như đã nêu. Thiết bị thật thường cần địa chỉ LAN, firewall phù hợp và dịch vụ lắng nghe trên giao diện mạng có thể truy cập.

Nếu ứng dụng đã cấu hình bảo mật mạng không cho giao tiếp HTTP, lỗi có thể đến từ chính sách cleartext của Android hoặc App Transport Security trên iOS, không phải backend tắt. Nên ưu tiên HTTPS với chứng chỉ đáng tin và chỉ dùng ngoại lệ phát triển khi thật sự cần, không mang ngoại lệ thiếu an toàn vào bản phát hành.

### 10.2. Quy trình chẩn đoán kết nối

Khi một API không hoạt động trên thiết bị ảo:

1. Kiểm tra backend còn chạy và có trả kết quả khi gọi từ chính host hay không.
2. Kiểm tra URL/port dành cho Android Emulator hoặc iOS Simulator; đừng gán cùng một địa chỉ localhost cho cả hai một cách máy móc.
3. Xem các giới hạn kết nối của mạng hiện tại: proxy, VPN, DNS, firewall và chứng chỉ.
4. Phân biệt lỗi socket, timeout, HTTP lỗi máy chủ, lỗi xác thực và lỗi parsing JSON.
5. Ghi lại URL thử nghiệm, thiết bị ảo, API level/runtime và thời điểm thất bại để tái hiện.

Một máy ảo “có Wi-Fi” hoặc chỉ báo kết nối không bảo đảm backend thực sự truy cập được. Kết luận dựa trên **kết quả yêu cầu thực**.

### 10.3. Mô phỏng mạng yếu

Tùy phiên bản công cụ, Android Emulator có điều khiển cấu hình mạng hoặc có thể dùng proxy/công cụ kiểm thử. Trên macOS, có thể sử dụng công cụ giả lập chất lượng đường truyền tương thích hoặc proxy ở môi trường phát triển để tạo độ trễ, mất gói và ngắt kết nối.

Không khẳng định bật chế độ máy bay trong simulator luôn mô phỏng chính xác modem di động thật. Khi mục tiêu là thử thuật toán retry, cách đáng tin hơn là **chủ động điều khiển phía máy chủ hoặc proxy thử nghiệm**: chậm trả lời, cắt kết nối, trả lỗi HTTP phù hợp hoặc nhận yêu cầu rồi cố tình không gửi phản hồi.

## 11. Kiểm tra vòng đời, lưu offline và chạy nền trên thiết bị ảo

Thiết lập thiết bị ảo chỉ có giá trị khi kiểm thử được những hành vi ứng dụng cần hỗ trợ. Với sản phẩm có bản nháp ngoại tuyến và tác vụ nền, cần làm rõ kết quả quan sát:

| Ca thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Chuyển ứng dụng | Đang nhập phiếu, chuyển sang app khác rồi trở lại | Trạng thái cần giữ vẫn còn |
| Xoay màn hình | Đang điền biểu mẫu, đổi hướng | Không mất dữ liệu; layout tái tạo hợp lý |
| Đóng tiến trình và mở lại | Lưu nháp bền vững rồi khởi động lại ứng dụng theo kịch bản | Bản nháp và hàng đợi tồn tại |
| Mất mạng khi gửi | Gửi phiếu, ngắt kết nối trước phản hồi | Không báo đã đồng bộ nếu chưa có xác nhận |
| Máy chủ nhận nhưng mất phản hồi | Server ghi thành công, phản hồi không đến client | Retry cùng ID thao tác, không tạo trùng |
| Quay lại foreground | Mạng trở lại và người dùng mở app | Kiểm tra/cập nhật trạng thái chờ theo chính sách |
| Quyền bị thu hồi | Mở Settings, thu hồi quyền camera | UI có nhánh xử lý, không crash |
| Scheduler trì hoãn | Đặt công việc nền, để OS điều phối | Không khẳng định lịch được chạy đúng thời điểm cố định |

**Đặc biệt về tác vụ nền:** Android WorkManager và iOS BackgroundTasks chịu điều kiện riêng của hệ điều hành. Emulator/Simulator có thể giúp thử luồng giao việc và một số callback, nhưng không tái hiện đầy đủ chính sách pin, quản lý tiến trình, trạng thái radio và thời điểm chạy trên thiết bị thực.

Vì vậy, không dùng việc “chạy ngay được trong Simulator” làm bằng chứng tác vụ nền sẽ hoàn tất đúng hạn trên điện thoại. Kết hợp thiết bị ảo, fake backend, kiểm thử tích hợp và thiết bị thật trước phát hành.

## 12. Debug và thu thập bằng chứng trong môi trường ảo

### 12.1. Android

Các công cụ hữu ích:

- **Logcat:** xem log, stack trace và vòng đời tiến trình. Có thể đọc trong Android Studio hoặc qua adb logcat.
- **Debugger:** dừng tại breakpoint, quan sát trạng thái biến và luồng thực thi.
- **Layout Inspector / công cụ phân tích UI:** tìm lỗi bố cục, thành phần ngoài vùng hiển thị hoặc lỗi hierarchy.
- **Device Explorer:** kiểm tra dữ liệu ứng dụng trong phạm vi truy cập của cấu hình debug, với giới hạn do nền tảng áp đặt.
- **Profiler:** xem tín hiệu hiệu năng để điều tra; phép đo trên emulator không đại diện chính xác cho máy thật.

Ví dụ ghi lại bằng chứng:

~~~bash
# Chụp màn hình từ thiết bị Android đang kết nối
adb exec-out screencap -p > android-screen.png

# Xem thiết bị để xác nhận đúng AVD
adb devices -l
~~~

Lưu ý shell và cách chuyển hướng dữ liệu ảnh nhị phân có thể ảnh hưởng kết quả; trong môi trường không xử lý được stdout nhị phân an toàn, dùng chức năng chụp ảnh của Android Studio/Emulator hoặc cách lưu ảnh trên thiết bị rồi kéo về bằng adb.

### 12.2. iOS

Với iOS Simulator, thường sử dụng:

- **Xcode debugger và console** để theo dõi lỗi trong phiên chạy.
- **View hierarchy/debug view** để kiểm tra layout khi có sẵn trong phiên bản Xcode.
- **Instruments** cho phân tích bộ nhớ và hiệu năng, kết hợp kiểm chứng trên thiết bị thật khi cần kết luận về hiệu năng thực.
- **simctl** để chọn thiết bị, cài app, khởi chạy và chụp màn hình trong kiểm thử.

Ví dụ:

~~~bash
xcrun simctl io booted screenshot ios-screen.png
~~~

Khi ghi bug, ưu tiên dữ liệu sau: **mã build hoặc commit, OS version/API level, tên profile/UDID, các bước tái hiện, kết quả mong đợi, kết quả thực tế, ảnh/log**. Không đính kèm token hoặc thông tin cá nhân vào log chia sẻ.

## 13. Khắc phục sự cố thiết lập thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Android Emulator không khởi động | Chưa bật ảo hóa hoặc hypervisor không tương thích | Kiểm tra khả năng tăng tốc và thông báo lỗi từ Emulator theo OS host |
| Emulator chạy quá chậm | Host thiếu RAM, CPU quá tải, image/đồ họa không phù hợp | Giảm số AVD đang chạy, kiểm tra tăng tốc, dùng profile nhẹ |
| AVD báo system image không phù hợp | Image sai kiến trúc hoặc phiên bản SDK/công cụ không hỗ trợ | Chọn image tương thích host, cập nhật những thành phần cần thiết |
| Màn hình AVD lỗi sau lần khởi động trước | Snapshot lỗi hoặc trạng thái ảo bất thường | Thử Cold Boot; chỉ Wipe Data khi chấp nhận xóa nội dung |
| adb không thấy thiết bị | Emulator chưa boot, PATH/adb không đúng hoặc kết nối lỗi | Chờ thiết bị sẵn sàng, kiểm tra adb devices và SDK path |
| adb thấy nhiều thiết bị | Có AVD/thiết bị thật cùng kết nối | Chọn đúng serial với tham số -s |
| iOS Simulator không có runtime mong muốn | Runtime chưa cài hoặc không còn được Xcode hỗ trợ | Kiểm tra Platforms/Components và tương thích macOS/Xcode |
| Không chạy được app iOS lên Simulator | Build target/architecture hoặc framework không phù hợp | Chọn đích iOS Simulator và kiểm tra thư viện native |
| Simulator khởi động nhưng UI app đen/trắng | Lỗi app, render hoặc launch chưa thành công | Kiểm tra console, debugger, tình trạng build và runtime |
| App không gọi được API localhost | Nhầm địa chỉ host, firewall hoặc chính sách mạng | Dùng địa chỉ phù hợp từng simulator/emulator, kiểm tra HTTPS |
| Test camera/vị trí không giống máy thật | Giới hạn mô phỏng phần cứng/sensor | Chỉ dùng kết quả để kiểm tra luồng; bổ sung thiết bị thật |
| Background task không chạy như mong đợi | OS tự quyết định lịch, điều kiện chưa đáp ứng | Kiểm tra cấu hình, log và hợp đồng scheduler; test trên máy thật |

**Không chữa lỗi bằng việc xóa AVD/simulator ngay từ đầu.** Việc reset có thể làm mất dữ liệu cần tái hiện bug, đặc biệt lỗi migration và dữ liệu ngoại tuyến. Trước hết cần ghi lại cấu hình và log.

## 14. Tái tạo môi trường giữa các thành viên và trong CI

Một môi trường cá nhân có thể chạy ổn nhưng máy của thành viên khác gặp lỗi vì image, SDK hoặc cách cấp quyền khác nhau. Để kiểm thử có thể tái tạo:

1. Ghi **phiên bản IDE, Android SDK Platform/Emulator, Xcode và iOS runtime** phù hợp (không chỉ ghi “bản mới nhất”).
2. Đặt tên AVD/simulator theo **vai trò kiểm thử**, ghi API level/runtime, device profile, image type và cấu hình quan trọng.
3. Quản lý phiên bản công cụ build, dependency và plugin của dự án theo cơ chế tương ứng.
4. Định nghĩa các dữ liệu test có thể tạo lại: tài khoản thử, danh mục, phiếu kiểm tra, ảnh giả định và trạng thái đồng bộ.
5. Tách cấu hình backend phát triển/test khỏi production; không đưa bí mật thật vào image hoặc repository.
6. Xác định phép thử nào chạy trong CI trên emulator/simulator và phép thử nào cần lab thiết bị thật.
7. Kiểm tra tính tương thích và khả năng tải runtime/system image của runner trước khi cam kết dùng lâu dài.

Ví dụ một bảng cấu hình kiểm thử có thể lưu trong tài liệu dự án:

| Mã profile | Thiết bị | OS/runtime | Image/dịch vụ | Ngôn ngữ | Kịch bản chính |
| --- | --- | --- | --- | --- | --- |
| AND-MIN | Điện thoại Android nhỏ | API bằng minSdk đã chọn | Image phù hợp yêu cầu app | vi-VN | Cài mới, giao diện nhỏ, quyền |
| AND-NEW | Android màn hình lớn hơn | API mới được hỗ trợ | Image có dịch vụ cần cho tích hợp | en-US | Đổi quyền, offline, đồng bộ |
| IOS-MIN | iPhone nhỏ | Runtime tối thiểu khả dụng và được hỗ trợ | Xcode iOS Simulator | vi-VN | UI, navigation, dữ liệu cục bộ |
| IOS-NEW | iPhone gần mục tiêu | Runtime mới được hỗ trợ | Xcode iOS Simulator | en-US | Quyền, lifecycle, dark mode |

Giá trị thực tế của cột OS/runtime phải được điền theo dự án và môi trường, không sao chép mù quáng từ bài học.

### 14.1. Thiết bị ảo trên CI

Một pipeline kiểm thử có thể theo luồng:

~~~mermaid
flowchart TD
    A["Checkout mã + cấu hình build cố định"] --> B["Chuẩn bị SDK / runtime tương thích"]
    B --> C["Tạo hoặc chọn thiết bị ảo"]
    C --> D["Boot và chờ hệ điều hành sẵn sàng"]
    D --> E["Cài bản build kiểm thử"]
    E --> F["Nạp dữ liệu thử, chạy bài kiểm tra"]
    F --> G["Thu log, screenshot và kết quả"]
    G --> H["Shutdown / dọn môi trường test"]
~~~

CI Android và iOS có yêu cầu máy chủ khác nhau. Đặc biệt, các bài kiểm thử iOS Simulator cần **macOS runner** hỗ trợ Xcode/runtime tương ứng. Không nên lập kế hoạch CI iOS dựa trên một máy Windows/Linux không có môi trường macOS thực thi hợp lệ.

**Đợi thiết bị sẵn sàng trước khi cài app:** việc emulator hoặc simulator được tạo và tiến trình bắt đầu không có nghĩa hệ điều hành đã hoàn tất boot. Trong script, kiểm tra trạng thái boot và thêm cơ chế báo lỗi rõ ràng thay vì dùng một khoảng sleep cố định cho mọi máy.

## 15. Tình huống thực hành: kiểm thử ứng dụng ghi phiếu khi mất mạng

### 15.1. Bối cảnh

Nhóm xây dựng ứng dụng kỹ thuật viên chạy trên Android và iOS. Người dùng có thể:

- Mở danh sách thiết bị đã tải trước.
- Nhập phiếu bảo trì và chụp ảnh minh chứng.
- Lưu phiếu cục bộ khi không có kết nối.
- Đặt phiếu vào hàng đợi đồng bộ và nhận xác nhận sau khi máy chủ lưu thành công.

Nhóm muốn dùng thiết bị ảo để phát hiện sớm lỗi layout, quyền, lưu dữ liệu và kết nối tới API thử nghiệm trước khi đem bản build lên thiết bị thật.

### 15.2. Thiết lập tối thiểu

**Android:** tạo một AVD điện thoại ở API level thấp nhất ứng dụng hỗ trợ và một AVD ở API level mới hơn, kiểm tra adb đã nhận thiết bị. Nếu sản phẩm dùng Google Play services, chọn thêm image phù hợp để thử đúng phụ thuộc.

**iOS:** trên Mac tương thích, cài iOS Simulator runtime phù hợp, tạo một iPhone nhỏ và một iPhone thuộc runtime mới hơn mà Xcode cung cấp; xác nhận simctl nhìn thấy các thiết bị.

**Backend:** chạy server thử nghiệm có hỗ trợ mã thao tác tránh tạo trùng; dùng địa chỉ truy cập thích hợp cho từng thiết bị ảo. Sử dụng tài khoản và dữ liệu thử, không dùng phiếu thật.

### 15.3. Chuỗi kiểm thử

| Bước | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Mở danh sách khi mạng bình thường | Tải dữ liệu, lưu bản cần xem ngoại tuyến |
| 2 | Chuyển sang chế độ không có kết nối | Danh sách đã lưu vẫn hiển thị, dữ liệu ghi rõ có thể cũ |
| 3 | Nhập phiếu và đính kèm ảnh theo API hỗ trợ | Phiếu và ảnh được lưu cục bộ, không có thông báo đồng bộ giả |
| 4 | Xoay màn hình/chuyển app rồi quay lại | Bản nháp và trạng thái hiển thị được bảo toàn |
| 5 | Chọn hoàn tất khi đang offline | Phiếu chuyển sang “Chờ đồng bộ” và outbox giữ yêu cầu |
| 6 | Kết nối trở lại, mở app | Ứng dụng có cơ hội thử gửi theo chính sách; trạng thái được cập nhật đúng |
| 7 | Cho server nhận yêu cầu nhưng không trả phản hồi | Client không tự đánh dấu Synced; lần thử lại giữ cùng ID thao tác |
| 8 | Server xác nhận đúng thao tác | Phiếu chuyển sang “Đã đồng bộ”; không xuất hiện bản ghi trùng |
| 9 | Thu hồi quyền camera | App hiển thị nhánh từ chối và giữ bản nháp |
| 10 | Khởi động lại ứng dụng trong lúc còn phiếu chờ | Hàng đợi và dữ liệu tồn tại trong kho bền vững |

Kết quả kiểm thử cần quan sát ở **giao diện, kho dữ liệu cục bộ và máy chủ thử nghiệm**. Không kết luận tính năng thành công chỉ vì app không crash.

### 15.4. Biểu mẫu ghi nhận kết quả

~~~text
Test ID: OFFLINE-AVD-01
Thiết bị: AND-MIN / điền model và API level thực tế
Build: phiên bản hoặc commit
Mạng: mất kết nối trước khi nhấn Hoàn tất
Dữ liệu đầu vào: phiếu test và ảnh test
Thao tác: nhập -> lưu -> chuyển app -> mở lại
Kỳ vọng: phiếu còn, trạng thái Chờ đồng bộ
Thực tế: ....................................
Kết quả: PASS / FAIL
Bằng chứng: ảnh màn hình, log đã ẩn dữ liệu nhạy cảm
~~~

Khi đổi sang iOS Simulator, giữ cùng **ý nghĩa nghiệp vụ và kịch bản**, nhưng ghi riêng runtime, model, điều kiện quyền và giới hạn mô phỏng.

## 16. Những việc thiết bị ảo không thể xác nhận thay thiết bị thật

Để tránh kết luận sai, cần đánh giá những hạn chế:

| Loại kiểm thử | Thiết bị ảo giúp được gì? | Vì sao vẫn cần thiết bị thật? |
| --- | --- | --- |
| Bố cục/UI | Nhiều độ phân giải, font, giao diện, điều hướng | Cảm giác thao tác và đặc điểm màn hình thực |
| Camera và media | Luồng quyền, picker, metadata, lưu ảnh test | Chất lượng ảnh, autofocus, ánh sáng, phần cứng |
| Vị trí/cảm biến | Tạo một số vị trí/sự kiện giả | Độ chính xác GPS, chuyển động, khả năng phần cứng |
| Bluetooth/NFC | Có thể thử logic bằng fake hoặc giới hạn API hỗ trợ | Radio và thiết bị ngoại vi thực |
| Pin/hiệu năng | Phát hiện sơ bộ memory leak, lỗi logic | Tiêu thụ pin, nhiệt, CPU/GPU và RAM thật |
| Push notification | Thử những nhánh mô phỏng được theo công cụ | Token, dịch vụ đẩy và điều kiện mạng thực |
| Tác vụ nền | Kiểm tra API và một số callback | Scheduler bị điều tiết bởi pin, trạng thái thiết bị, quy định OS |
| Phát hành | Chạy bản debug/test, kiểm tra chức năng | Ký, phân phối và hành vi bản release trên thiết bị |

Trong dự án thực tế, thiết bị ảo nên là **lớp kiểm tra nhanh và tái tạo**, còn thiết bị thật là **lớp xác nhận hành vi cần phần cứng và điều kiện vận hành thực**. Hai lớp bổ sung nhau.

## 17. Sai lầm thường gặp khi thiết lập

**Nhầm Android Emulator với AVD.** AVD là cấu hình; Emulator là chương trình thực thi cấu hình ấy. Tạo image mà chưa tạo AVD chưa có nghĩa đã có thiết bị chạy.

**Cho rằng simulator là iPhone thật.** iOS Simulator chạy môi trường simulator trên Mac, có những khác biệt về kiến trúc và phần cứng.

**Dùng cùng localhost cho mọi môi trường.** Android Emulator cần cơ chế truy cập host phù hợp (thường là 10.0.2.2), còn iOS Simulator chạy trên Mac thường có thể truy cập localhost của Mac.

**Kiểm thử chỉ ở API level mới nhất.** Điều này có thể bỏ sót lỗi trên phiên bản tối thiểu mà sản phẩm vẫn cam kết hỗ trợ.

**Dùng Wipe Data để sửa mọi lỗi.** Reset xóa dấu vết lỗi và dữ liệu cần kiểm thử migration/offline. Hãy xem log và thử Cold Boot trước khi xóa.

**Coi thiết bị ảo chạy nhanh nghĩa là hiệu năng thực tốt.** Máy host có CPU/GPU, bộ nhớ và cách điều tiết pin khác điện thoại.

**Hứa thời gian chạy nền dựa vào kết quả simulator.** Android/iOS có chính sách chạy nền riêng, không có đảm bảo một tác vụ sẽ chạy đúng giây đã đặt.

**Không ghi phiên bản công cụ và image.** Lỗi sẽ khó tái hiện giữa các máy hoặc sau khi Xcode/Android Emulator được cập nhật.

**Đưa thông tin production vào môi trường thử.** AVD và Simulator có thể được reset, chụp màn hình và trích xuất log; nên dùng dữ liệu giả hoặc đã được xử lý an toàn.

## 18. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Chọn cấu hình

Một ứng dụng Android/iOS hỗ trợ điện thoại cỡ nhỏ, giao diện tiếng Việt/Anh, chức năng chụp ảnh và lưu phiếu ngoại tuyến. Hãy đề xuất **hai AVD** và **hai iOS Simulator** dựa theo API level/runtime mà dự án thật hỗ trợ. Với mỗi profile, ghi lý do chọn kích thước, hệ điều hành, image và kịch bản kiểm thử chính.

### Bài tập 2 — Chẩn đoán kết nối

Backend chạy trên máy phát triển tại cổng 8080. Android Emulator gọi http://localhost:8080 và không nhận phản hồi. iOS Simulator trên Mac có thể gọi được cùng địa chỉ. Hãy giải thích hiện tượng và đề xuất các bước kiểm tra trước khi kết luận server bị lỗi.

### Bài tập 3 — Khôi phục dữ liệu

Người dùng nhập phiếu khi offline, chuyển sang ứng dụng khác và mở lại sau khi máy ảo được khởi động lại. Cần kiểm tra những thành phần nào để xác nhận phiếu không bị mất? **Force stop**, **Cold Boot** và **Wipe Data** có cùng kỳ vọng không?

### Bài tập 4 — Lệnh dòng lệnh

Hãy viết một chuỗi lệnh Android để liệt kê AVD, khởi chạy một AVD đã tạo, kiểm tra adb đã thấy thiết bị và đọc API level. Trên macOS, viết chuỗi tương ứng dùng simctl để liệt kê simulator, khởi chạy theo UDID, chờ boot và chụp ảnh màn hình.

### Bài tập 5 — Giới hạn của thiết bị ảo

Ứng dụng phải chụp ảnh chất lượng cao, đồng bộ khi rời màn hình và sử dụng Bluetooth với cảm biến công nghiệp. Hãy phân chia các bài test có thể làm trước trên thiết bị ảo, các bài test buộc cần thiết bị thật và giải thích tại sao.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Chọn mức Android thấp nhất và mức mới có thay đổi hành vi quan trọng; chọn iPhone nhỏ và iPhone có runtime mới. Dùng profile có/không có Google services phù hợp phụ thuộc thật. Không chọn phiên bản iOS không còn runtime tương thích với Xcode đang dùng rồi ghi là đã kiểm thử.
2. Trên Android Emulator, localhost chỉ chính Android ảo; môi trường emulator tiêu chuẩn thường dùng 10.0.2.2 để truy cập loopback của host. Kiểm tra port, server, firewall, proxy và chính sách HTTP/HTTPS. iOS Simulator trên cùng Mac thường truy cập localhost của Mac trực tiếp.
3. Kiểm tra bản ghi trong DB, tệp ảnh, metadata, outbox và trạng thái UI sau khi mở lại. Force stop, Cold Boot và Wipe Data là những thao tác khác nhau; Wipe Data có thể xóa dữ liệu test.
4. Android: emulator -list-avds, emulator -avd TEN_AVD, adb devices -l, adb shell getprop ro.build.version.sdk. iOS: xcrun simctl list devices available, xcrun simctl boot UDID, xcrun simctl bootstatus UDID -b, xcrun simctl io booted screenshot screenshot.png.
5. Thiết bị ảo phù hợp kiểm tra layout, luồng quyền, xử lý logic, lưu dữ liệu và backend giả lập. Thiết bị thật cần cho chất lượng camera, Bluetooth, hành vi năng lượng, hiệu năng và việc chạy nền trong điều kiện thực.

</details>

## Tổng kết

Thiết lập Android Emulator/AVD và iOS Simulator là bước nền tảng để phát triển và kiểm thử ứng dụng di động có hệ thống. Bắt đầu bằng việc chọn **máy host và SDK/runtime tương thích**, tạo **thiết bị ảo theo rủi ro sản phẩm**, xác nhận khả năng điều khiển bằng **adb/simctl**, rồi thử những điều kiện thực tế như quyền, thay đổi màn hình, kết nối yếu, lưu ngoại tuyến và gián đoạn ứng dụng. Luôn ghi lại cấu hình để tái hiện lỗi, phân biệt khả năng của thiết bị ảo với thiết bị thật và sử dụng hai môi trường như những lớp kiểm chứng bổ sung trong quy trình phát triển, kiểm thử và phát hành Android/iOS.
