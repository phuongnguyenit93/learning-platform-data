# Chuẩn bị Android Studio, Android SDK và công cụ dòng lệnh

Để phát triển ứng dụng Android, chỉ cài một trình soạn thảo mã là chưa đủ. Người học cần biết **IDE dùng để viết và gỡ lỗi**, **SDK cung cấp công cụ và API Android**, **Gradle thực hiện quy trình build**, và **ADB kết nối ứng dụng với thiết bị**. Hiểu rõ vai trò từng thành phần giúp giải quyết lỗi môi trường nhanh hơn, tái tạo thiết lập trên máy khác và kiểm thử ứng dụng đáng tin cậy.

Đây là bài trong chương **Môi trường phát triển** của mô-đun `MOBILE_APPLICATION_DEVELOPMENT`: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Bài này **tập trung chuẩn bị môi trường Android**. Muốn phát triển iOS gốc, người học còn cần macOS, Xcode và các công cụ Apple; Android Studio không thay thế iOS Simulator hoặc quy trình ký/phát hành iOS.

Các phiên bản Android Studio, SDK, Android Gradle Plugin (AGP), Gradle và JDK thay đổi theo thời gian. Các số phiên bản bên dưới, nếu xuất hiện, chỉ là **ví dụ để thực hành**, không hàm ý “phiên bản mới nhất”. Khi cài một dự án đã có, ưu tiên tương thích với cấu hình dự án và yêu cầu chính thức của bộ công cụ đang dùng.

## 1. Mục tiêu và sản phẩm đầu ra

Sau bài học, người học có thể:

1. Phân biệt Android Studio, Android SDK Platform, SDK Build-Tools, Platform-Tools, Command-Line Tools, Android Emulator, JDK và Gradle Wrapper.
2. Cài và xác minh SDK trên Windows, macOS hoặc Linux; xác định chính xác đường dẫn SDK mà dự án sử dụng.
3. Gọi `sdkmanager`, `avdmanager`, `emulator` và `adb` từ dòng lệnh, hiểu mỗi công cụ giải quyết vấn đề gì.
4. Tạo thiết bị Android ảo (AVD), chạy một ứng dụng debug trên emulator, sau đó kết nối và thử trên điện thoại thật.
5. Build ứng dụng bằng Gradle Wrapper và kiểm tra APK, log, lỗi cấu hình thông dụng.
6. Ghi lại môi trường đủ rõ để người khác tái hiện, nhận biết điều kiện ảnh hưởng đến kiểm thử quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền.

**Bài thực hành xuyên suốt:** tạo hoặc mở ứng dụng Android mẫu tên “Nhật ký công việc”. Ứng dụng tối thiểu có một màn hình hiển thị dòng chữ “Môi trường Android hoạt động”, nút “Thêm công việc” và một danh sách giả lập ban đầu. Bài này kiểm tra **môi trường build, cài và chạy**, chưa yêu cầu triển khai cơ sở dữ liệu hay thông báo nền. Sau khi môi trường chạy ổn định, cùng bộ công cụ này sẽ phục vụ các bài sâu hơn về vòng đời, offline và quyền Android.

**Bàn giao cuối:** ảnh chụp ứng dụng chạy trên AVD và điện thoại thật (nếu có), kết quả nhận diện SDK/Gradle/ADB, APK debug, ma trận kiểm tra môi trường và ghi chú giới hạn chưa thử.

## 2. Bản đồ hệ sinh thái công cụ

| Thành phần | Vai trò chính | Ví dụ sử dụng |
|---|---|---|
| **Android Studio** | IDE viết Kotlin/Java, thiết kế UI, quản lý SDK/AVD, chạy và gỡ lỗi | Editor, Logcat, Device Manager, SDK Manager, Profiler |
| **Android SDK Platform** | API Android để biên dịch ứng dụng cho một API level | Gói `platforms;android-<API>`; chứa `android.jar` |
| **SDK Build-Tools** | Công cụ hỗ trợ biên dịch/đóng gói tài nguyên, DEX và APK theo quy trình build | `aapt2`, `d8`, `apksigner` (việc gọi được AGP quản lý phần lớn) |
| **SDK Platform-Tools** | Công cụ làm việc với thiết bị thật/ảo và Android runtime | `adb`, `fastboot` |
| **Android SDK Command-Line Tools** | Quản lý gói SDK và AVD không cần mở IDE | `sdkmanager`, `avdmanager` |
| **Android Emulator** | Chạy một thiết bị Android ảo trên máy tính | `emulator -avd ...` |
| **System image** | Ảnh hệ điều hành được AVD dùng để khởi động | Android API level, CPU ABI, biến thể Google APIs/Google Play phù hợp |
| **JDK / Gradle JDK** | Môi trường Java được Gradle và công cụ build yêu cầu | Kiểm tra bằng `./gradlew --version` |
| **Gradle Wrapper** | Chạy đúng phiên bản Gradle mà dự án quy định | `gradlew.bat` hoặc `./gradlew` |
| **Android Gradle Plugin (AGP)** | Tích hợp quy trình build Android vào Gradle | Tạo APK/AAB, xử lý variant, kết hợp SDK |

**Dòng công việc tổng quát:**

```mermaid
flowchart LR
    DEV["Mã nguồn Kotlin/Java + tài nguyên"] --> GR["Gradle Wrapper + AGP"]
    JDK["JDK phù hợp"] --> GR
    SDK["Android SDK Platform + Build-Tools"] --> GR
    GR --> APK["APK debug"]
    APK --> ADB["ADB / Android Studio"]
    ADB --> AVD["Android Emulator (AVD)"]
    ADB --> DEVICE["Điện thoại Android thật"]
    AVD --> LOG["Logcat / kiểm thử"]
    DEVICE --> LOG
```

**Chú ý:** Android Studio là một cách điều khiển quy trình trên; IDE có thể mở cả một dự án không build được nếu SDK, JDK, plugin hoặc dependency chưa tương thích. Ngược lại, dự án Android cấu hình đúng có thể build qua Gradle Wrapper trong terminal mà không cần mở giao diện IDE, sau khi môi trường và dependency đã được chuẩn bị đầy đủ.

## 3. Kiểm tra điều kiện máy phát triển

### 3.1. Hệ điều hành và phần cứng

Android Studio hỗ trợ các hệ điều hành desktop được công bố trong yêu cầu hệ thống của phiên bản cài đặt. Trước khi tải, kiểm tra **hệ điều hành được hỗ trợ**, kiến trúc CPU, RAM, dung lượng trống cho SDK/system images, và khả năng tăng tốc ảo hóa của máy.

| Môi trường | Những điểm phải xác minh trước | Ghi chú thực hành |
|---|---|---|
| **Windows** | Phiên bản Windows được Android Studio hỗ trợ; CPU/ảo hóa, quyền cài đặt, dung lượng trống | Có thể cần bật Windows Hypervisor Platform hoặc cơ chế tăng tốc phù hợp; driver USB có thể cần cho máy thật |
| **macOS** | Bản macOS được hỗ trợ, kiến trúc Intel/Apple Silicon, dung lượng cho system image | Chọn gói cài và ảnh hệ điều hành ảo tương thích kiến trúc máy; Xcode chỉ cần cho nhánh iOS hoặc tích hợp liên quan |
| **Linux** | Bản phân phối/desktop được hỗ trợ, thư viện hệ thống, quyền truy cập KVM và thiết bị USB | KVM và quyền thiết bị ảnh hưởng khả năng chạy AVD; có thể phải cấu hình udev tùy môi trường |

Emulator có thể tiêu tốn tài nguyên đáng kể. Nếu máy yếu hoặc công nghệ ảo hóa không tương thích, vẫn có thể **build và kiểm thử trên một điện thoại Android thật**, nhưng phải ghi rõ AVD chưa hoạt động; không coi đó là bằng chứng rằng emulator đã được kiểm chứng. Máy ảo lồng nhau hoặc máy tính do tổ chức quản lý có thể hạn chế khả năng tăng tốc; xác minh trước khi quy lỗi cho mã ứng dụng.

### 3.2. Tài khoản, kết nối và quyền truy cập

Việc tải Android Studio, SDK packages và dependency Gradle thường cần Internet trong lần thiết lập đầu tiên. Một số môi trường doanh nghiệp dùng proxy, chứng chỉ HTTPS hoặc máy chủ mirror; khi kết nối lỗi cần phân biệt **lỗi mạng/cấu hình proxy** với **lỗi mã nguồn**.

Tài khoản Google không phải điều kiện chung để viết và chạy ứng dụng Android debug trên thiết bị ảo/thật. Các dịch vụ tùy chọn như Google Play, Firebase hoặc phát hành lên Play Console có điều kiện riêng. Khi thử trên điện thoại cá nhân, chỉ bật chế độ gỡ lỗi trên thiết bị được phép truy cập, và tắt khi không cần.

## 4. Cài Android Studio và Android SDK qua giao diện

**Nguồn tải chính thức:** [Android Studio](https://developer.android.com/studio) và tài liệu [Android SDK Command-Line Tools](https://developer.android.com/tools). Tránh dùng bộ cài không rõ nguồn gốc.

1. Tải bản Android Studio phù hợp hệ điều hành/kiến trúc máy và cài theo hướng dẫn cho phiên bản đó.
2. Mở IDE, chạy **Setup Wizard**. Chọn cài SDK, Android SDK Platform, Platform-Tools và Android Emulator khi wizard cung cấp.
3. Mở **SDK Manager** bằng mục tương ứng trong Android Studio (có thể ở `Tools > SDK Manager` hoặc màn hình chào tùy phiên bản). Ghi lại **Android SDK Location** thực tế.
4. Ở phần **SDK Platforms**, chọn ít nhất một API level phù hợp với `compileSdk` của dự án. Nếu chuẩn bị thử trên AVD, chọn thêm system image phù hợp.
5. Ở phần **SDK Tools**, xác nhận có `Android SDK Platform-Tools`, `Android SDK Build-Tools`, `Android SDK Command-line Tools (latest)` và `Android Emulator` nếu dùng AVD.
6. Cài các gói đã chọn; đọc và chấp thuận các thỏa thuận cấp phép khi thực sự đồng ý. Đợi SDK Manager báo hoàn tất và kiểm tra danh sách gói đã cài.
7. Mở **Device Manager**, tạo một Android Virtual Device theo cấu hình vừa cài. Ở bước đầu, chọn cấu hình thiết bị phổ biến có system image tương thích máy.

Tên menu và hình dạng giao diện có thể đổi qua các bản Android Studio. Điều cần xác minh là **SDK Manager đã cài đúng gói, Device Manager nhận được system image và Gradle dùng đúng SDK/JDK**; không phụ thuộc tuyệt đối vào vị trí một nút trong ảnh hướng dẫn.

### Phân biệt các phiên bản Android

Ba tham số trong build script Android thường dễ bị nhầm:

| Tham số | Ý nghĩa | Điều gì không được suy ra |
|---|---|---|
| `compileSdk` | API Android mà app sử dụng để **biên dịch** | Không có nghĩa ứng dụng chỉ chạy trên phiên bản Android đó |
| `minSdk` | API thấp nhất mà ứng dụng **công bố hỗ trợ cài/chạy** | Không bảo đảm mọi API mới đều an toàn nếu không kiểm tra phiên bản hoặc dùng thư viện tương thích |
| `targetSdk` | Mức API mà ứng dụng **nhắm tới**, ảnh hưởng hành vi tương thích và quy định nền tảng | Không thay thế việc kiểm thử trên các phiên bản hệ điều hành thực tế |

Ví dụ dự án có `compileSdk = 35`, `minSdk = 26`, `targetSdk = 35` thì SDK Platform cho API 35 cần có để biên dịch; ứng dụng vẫn cần kiểm tra API và hành vi trên các phiên bản Android trong phạm vi hỗ trợ từ `minSdk`. **Các số 35/26 là ví dụ minh họa**, không phải mức bắt buộc cho bài này hoặc yêu cầu phát hành hiện hành. Khi phát hành qua cửa hàng ứng dụng, kiểm tra riêng yêu cầu target API tại thời điểm phát hành.

## 5. Xác định SDK Location, JDK và môi trường dòng lệnh

Sau khi cài IDE, cần biết chính xác các chương trình dòng lệnh ở đâu. Đường dẫn SDK có thể do người dùng chọn và **không nhất thiết giống đường dẫn mặc định**.

### 5.1. Vị trí SDK thường gặp

| Hệ điều hành | Ví dụ vị trí mặc định thường gặp | Cách xác nhận đáng tin cậy |
|---|---|---|
| Windows | `%LOCALAPPDATA%\Android\Sdk` | Đọc **Android SDK Location** trong SDK Manager |
| macOS | `~/Library/Android/sdk` | Đọc SDK Manager, xem SDK thực sự được dự án sử dụng |
| Linux | `~/Android/Sdk` | Đọc SDK Manager; không giả định chữ hoa/thường trong đường dẫn |

Trong một dự án Android, `local.properties` có thể chứa `sdk.dir` trỏ đến SDK trên máy hiện tại. Đây là cấu hình cục bộ theo thiết bị, **không nên commit đường dẫn máy cá nhân vào repo**. Khi dự án có nhiều nơi chỉ định SDK, kiểm tra giá trị thực Gradle sử dụng; chỉ thay cấu hình khi hiểu rõ nơi nào đang được ưu tiên.

Biến môi trường `ANDROID_HOME` có thể chỉ ra nơi cài Android SDK cho nhiều công cụ CLI. `ANDROID_SDK_ROOT` từng được sử dụng nhưng hiện được xem là tên cũ/không còn khuyến nghị trong nhiều quy trình; nếu cả hai cùng tồn tại, hãy tránh để chúng mâu thuẫn. `PATH` dùng để gọi các executable như `adb`, `sdkmanager`, `emulator` mà không gõ đầy đủ đường dẫn.

### 5.2. Windows PowerShell: kiểm tra trong **phiên terminal hiện tại**

Ví dụ dưới đây dùng đường dẫn SDK mặc định Windows. Nếu **SDK Manager cho đường dẫn khác**, thay giá trị `$SdkPath` trước khi chạy:

```powershell
# Chỉnh lại nếu Android SDK Location của máy khác đường dẫn mặc định.
$SdkPath = Join-Path $env:LOCALAPPDATA 'Android\Sdk'

# Chỉ thiết lập cho cửa sổ PowerShell hiện tại.
$env:ANDROID_HOME = $SdkPath
$env:Path = "$SdkPath\platform-tools;$SdkPath\emulator;$SdkPath\cmdline-tools\latest\bin;$env:Path"

# Kiểm tra các công cụ đã có thật trên đĩa.
Test-Path "$SdkPath\platform-tools\adb.exe"
Test-Path "$SdkPath\cmdline-tools\latest\bin\sdkmanager.bat"

# Hiển thị phiên bản hoặc danh sách gói có thể quản lý.
adb version
& "$SdkPath\cmdline-tools\latest\bin\sdkmanager.bat" --list
```

Nếu `Test-Path` trả `False`, quay lại SDK Manager để cài gói còn thiếu hoặc sửa đường dẫn. Dấu `&` là cú pháp PowerShell gọi chương trình tại đường dẫn có thể chứa khoảng trắng. Thay đổi `$env:Path` trong ví dụ **không thiết lập PATH vĩnh viễn** cho toàn máy; nếu cần chạy từ terminal mới, hãy cấu hình biến môi trường theo chính sách máy và kiểm tra lại.

### 5.3. macOS hoặc Linux: thiết lập trong phiên shell hiện tại

Ví dụ cho **macOS** nếu SDK nằm ở đường dẫn mặc định:

```bash
export ANDROID_HOME="$HOME/Library/Android/sdk"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"

test -x "$ANDROID_HOME/platform-tools/adb"
test -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"

adb version
sdkmanager --list
```

Trên **Linux**, thường cần thay dòng đầu thành `export ANDROID_HOME="$HOME/Android/Sdk"` hoặc đường dẫn SDK thực tế. Mẫu này chạy với shell kiểu Bash/Zsh. Việc gõ `export` chỉ có hiệu lực trong phiên shell đang dùng; nếu thiết lập lâu dài, thêm vào file cấu hình shell thích hợp của người dùng và kiểm tra xung đột với các biến đã có. Không sửa file cấu hình hệ thống khi không cần.

### 5.4. JDK dùng cho Gradle

Android Studio thường cung cấp một môi trường JDK/JBR được IDE dùng cho quy trình build. Dự án có thể yêu cầu phiên bản JDK khác, tùy cặp **AGP–Gradle–JDK**. Trong Android Studio, xem lựa chọn **Gradle JDK** của dự án và thông báo sync; trong terminal của dự án có Gradle Wrapper:

```powershell
# Windows — chạy tại thư mục gốc dự án có gradlew.bat.
.\gradlew.bat --version
```

```bash
# macOS/Linux — chạy tại thư mục gốc dự án có gradlew.
./gradlew --version
```

Lệnh thường hiển thị phiên bản Gradle, JVM được dùng và hệ điều hành. `java -version` trong terminal có thể là **JDK khác** với Gradle JDK trong Android Studio; nếu hai nơi build cho kết quả khác nhau, xác nhận cả cấu hình IDE lẫn `JAVA_HOME` và Java trên `PATH` của terminal. Không vội nâng tất cả plugin/JDK chỉ để hết thông báo một lần; đối chiếu bảng tương thích của công cụ dự án trước.

## 6. Dùng Android SDK Command-Line Tools

Android SDK Command-Line Tools thường nằm dưới `cmdline-tools/latest/bin` khi được cài bằng SDK Manager. Nếu tải gói độc lập, phải đặt đúng cấu trúc thư mục mà `sdkmanager` yêu cầu; một thư mục lồng dư có thể khiến đường dẫn `.../latest/bin/sdkmanager` không tồn tại.

### 6.1. `sdkmanager`: xem, cài và cập nhật gói SDK

Các lệnh sau giả định `sdkmanager` đã có trong `PATH`:

```bash
# Liệt kê gói SDK đã cài và các gói có thể cài.
sdkmanager --list

# Ví dụ cài các nhóm công cụ cơ bản (không khóa API của dự án).
sdkmanager "platform-tools" "emulator"

# Ví dụ cài Android SDK Platform API 35.
# Hãy thay 35 bằng API level mà dự án thực sự dùng.
sdkmanager "platforms;android-35"

# Hiển thị các thỏa thuận cấp phép cần xem/chấp thuận.
sdkmanager --licenses
```

Cú pháp package SDK dùng dấu chấm phẩy, ví dụ `platforms;android-35` hoặc `build-tools;35.0.0`. **Đặt package name trong dấu nháy** vì shell có thể xem dấu chấm phẩy là ký tự điều khiển. Gói API 35 ở đây chỉ là ví dụ, không khẳng định đây là API mới nhất. Khi `--list` không hiển thị một gói nào đó, xem lại kết nối, SDK root và phiên bản Command-Line Tools thay vì cố đoán tên gói.

Không dùng `sdkmanager --update` một cách vô điều kiện trên máy đang duy trì dự án cũ. Một thay đổi SDK/toolchain có thể làm thay đổi môi trường build; cập nhật cần có lý do, ghi nhận và kiểm tra tương thích. Android Studio có thể quản lý nhiều bản SDK Platform/Build-Tools đồng thời để phục vụ các dự án khác nhau.

### 6.2. `avdmanager`: tạo cấu hình thiết bị ảo

AVD (**Android Virtual Device**) mô tả profile phần cứng và system image mà Android Emulator sẽ chạy. Hai phần cần có:

1. System image đã cài, đúng **API level** và kiến trúc CPU phù hợp.
2. Cấu hình AVD trỏ đến system image đó, có tên duy nhất và profile phần cứng thích hợp.

Ví dụ trên máy **x86_64** có khả năng chạy system image tương ứng (Android API 35 chỉ để minh họa):

```bash
# Cài system image phù hợp; kiểm tra trước bằng sdkmanager --list.
sdkmanager "system-images;android-35;google_apis;x86_64"

# Xem system image và thiết bị đã biết.
avdmanager list target
avdmanager list device

# Tạo AVD; lệnh có thể hỏi thêm về cấu hình phần cứng.
avdmanager create avd -n Demo_API35 -k "system-images;android-35;google_apis;x86_64"
```

Trên máy **ARM64/Apple Silicon**, cần chọn system image có ABI tương thích và được công cụ hỗ trợ, chẳng hạn `arm64-v8a` khi có sẵn. Không sao chép nguyên lựa chọn `x86_64` sang máy ARM chỉ vì ví dụ đang dùng nó. Để giảm lỗi cấu hình, người mới có thể tạo AVD bằng **Device Manager** trước rồi mới học `avdmanager`.

### 6.3. `emulator`: khởi động AVD

```bash
# Xem các AVD đã tồn tại.
emulator -list-avds

# Khởi động AVD đã tạo theo tên.
emulator -avd Demo_API35
```

Khi AVD mở, đợi màn hình Android khởi động xong. Nếu không có tăng tốc ảo hóa, emulator có thể rất chậm hoặc không khởi chạy được. Kiểm tra log lỗi, tài nguyên máy, hypervisor/KVM, ABI system image và cấu hình đồ họa. **AVD khởi động thành công chưa chứng minh được ứng dụng đã build và chạy đúng**; cần cài và thử một APK thật.

### 6.4. `adb`: giao tiếp với máy thật và máy ảo

`adb` gồm thành phần client trên máy phát triển, server quản lý kết nối và `adbd` trên thiết bị Android. Các lệnh cơ bản:

```bash
# Xem thiết bị đang được ADB nhận.
adb devices -l

# Xác nhận kết nối và phiên bản Android từ thiết bị được chọn.
adb shell getprop ro.build.version.release

# Xem log ứng dụng/Android khi tái hiện lỗi.
adb logcat
```

Khi chỉ có **một** thiết bị, lệnh `adb shell` thường chọn được đích. Khi có cả AVD và điện thoại, ADB có thể báo “more than one device/emulator”; lúc đó dùng `-s` với **serial thực từ `adb devices -l`**:

```bash
adb -s SERIAL_THUC_TE shell getprop ro.build.version.sdk
```

`SERIAL_THUC_TE` là chỗ giữ chỗ cần thay; **không nhập nguyên văn**. Các trạng thái thường thấy gồm `device` (đã sẵn sàng), `unauthorized` (chưa cấp quyền gỡ lỗi) và `offline` (kết nối chưa hoạt động). Đừng lấy serial thực hoặc log chứa dữ liệu riêng tư đưa vào báo cáo công khai.

Trong lúc xử lý lỗi, có thể dùng `adb logcat -d -t 200` để in phần log gần đây. Logcat có thể chứa thông tin thiết bị và dữ liệu nhạy cảm; chỉ giữ những dòng liên quan và xóa dữ liệu riêng tư khi chia sẻ. Không cần chạy lệnh xóa dữ liệu ứng dụng hay factory reset để kiểm tra môi trường.

## 7. Build và cài ứng dụng debug qua Gradle Wrapper

### 7.1. Tạo hoặc mở dự án nhỏ

Trong Android Studio, tạo dự án Android đơn giản với Kotlin, ví dụ mẫu **Empty Activity**/Compose hoặc mẫu Activity tương ứng ở phiên bản IDE. Nếu đã có dự án của khóa học, mở đúng thư mục chứa Gradle Wrapper. Để tránh nhầm môi trường với lỗi ứng dụng, **chưa thêm thư viện bên thứ ba, camera, vị trí hay quyền nền phức tạp** ở bước đầu.

Khi mở dự án, chờ Gradle sync và ghi lại các lỗi thực tế. Một dự án thường có:

```text
demo-android/
  settings.gradle.kts            # danh sách module và cấu hình build
  build.gradle.kts                # cấu hình cấp root, tùy dự án
  gradle/
    wrapper/
      gradle-wrapper.properties   # phiên bản Gradle của dự án
  gradlew                        # launcher cho macOS/Linux
  gradlew.bat                    # launcher cho Windows
  app/
    build.gradle.kts              # Android plugin, compileSdk, app config
    src/main/                    # mã và tài nguyên Android
```

Đây là sơ đồ minh họa cho dự án Gradle dùng Kotlin DSL; dự án dùng Groovy có file `.gradle` tương ứng. Nếu wrapper không tồn tại, **không tự phỏng đoán lệnh build**: xác định đây có phải project Android/Gradle đầy đủ hay một mẫu mã nguồn riêng lẻ.

### 7.2. Chạy build bằng terminal

Từ **thư mục gốc dự án** có wrapper:

```powershell
# Windows PowerShell
.\gradlew.bat :app:assembleDebug
```

```bash
# macOS/Linux
./gradlew :app:assembleDebug
```

Nếu thành công, cấu hình phổ biến tạo APK tại:

```text
app/build/outputs/apk/debug/app-debug.apk
```

Vị trí và tên đầu ra có thể khác khi dự án dùng flavor, nhiều module, custom variant hoặc Android Gradle Plugin khác. `assembleDebug` tạo gói debug để chạy thử; không đồng nghĩa đã tạo **bản phát hành ký đúng quy trình** hoặc AAB sẵn sàng đưa lên cửa hàng ứng dụng.

Để kiểm tra một đích build mà không đoán mọi task, dùng `./gradlew tasks` (hoặc `.\gradlew.bat tasks` trên Windows) và xem tên variant/module tương ứng. Luôn ưu tiên Gradle Wrapper của dự án thay cho Gradle toàn cục chưa chắc đúng phiên bản.

### 7.3. Cài APK bằng ADB

Khi có đường dẫn APK thực và thiết bị ở trạng thái `device`:

```powershell
# Windows PowerShell, chạy ở thư mục root dự án mẫu.
adb install -r .\app\build\outputs\apk\debug\app-debug.apk
```

```bash
# macOS/Linux, chạy ở thư mục root dự án mẫu.
adb install -r ./app/build/outputs/apk/debug/app-debug.apk
```

`-r` yêu cầu cài đè/cập nhật khi gói phù hợp. Nó không bảo đảm thành công nếu chữ ký khác, `applicationId` xung đột, app yêu cầu API cao hơn hoặc thiết bị không đủ dung lượng. **Không gỡ ứng dụng để sửa mọi lỗi cài đặt**, bởi thao tác gỡ có thể xóa dữ liệu cục bộ đang cần kiểm thử và che giấu lỗi nâng cấp/migration.

Sau khi cài, mở ứng dụng từ launcher hoặc dùng nút Run trong Android Studio. Chụp lại màn hình hiển thị đúng tên ứng dụng và ghi rõ AVD/điện thoại, API level, build variant và thời điểm chạy.

## 8. Kết nối điện thoại Android thật

Emulator hữu ích để lặp lại các tình huống nhanh, nhưng kết quả trên máy ảo không đại diện đầy đủ cho cảm ứng, cảm biến, pin, quyền truy cập, mạng di động hoặc giới hạn chạy nền của thiết bị thật.

1. Chuẩn bị điện thoại Android mà bạn được phép dùng cho phát triển. Trên thiết bị, bật **Developer options** và **USB debugging** theo cách phiên bản Android/nhà sản xuất cho phép.
2. Dùng cáp USB **có hỗ trợ truyền dữ liệu**, kết nối điện thoại với máy tính. Chấp thuận hộp thoại cấp quyền gỡ lỗi trên điện thoại sau khi xác nhận máy tính là máy tin cậy.
3. Trong terminal chạy `adb devices -l`. Thiết bị cần xuất hiện ở trạng thái `device`. Nếu `unauthorized`, xem hộp thoại trên điện thoại; nếu không xuất hiện, kiểm tra cáp, chế độ USB, driver Windows hoặc quyền udev Linux.
4. Chọn điện thoại làm run target trong Android Studio hoặc dùng `adb -s SERIAL_THUC_TE install -r <DUONG_DAN_APK>` với đường dẫn và serial đúng thực tế.
5. Mở ứng dụng, thử đóng/mở lại và quan sát thao tác chạm, bàn phím, kích cỡ màn hình, quyền, độ mượt. Ghi lại model và phiên bản Android.

Một số thiết bị/công cụ hỗ trợ **Wireless debugging**, nhưng cách ghép đôi, cổng và kết nối phụ thuộc phiên bản Android và mạng hiện tại; với người mới, USB thường đơn giản hơn để tách lỗi mạng khỏi lỗi gỡ lỗi. Không tắt cơ chế bảo vệ hệ thống hoặc cài driver từ nguồn không rõ chỉ để kết nối ADB.

## 9. Khôi phục khi môi trường gặp lỗi

Ưu tiên tìm **thành phần lỗi** trước khi nâng cấp hoặc cài lại toàn bộ:

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra có thứ tự |
|---|---|---|
| Android Studio mở được nhưng Gradle sync thất bại | Plugin/Gradle/JDK không tương thích, thiếu SDK hoặc dependency không tải được | Đọc lỗi đầu tiên có ý nghĩa; kiểm tra Gradle JDK, wrapper, AGP, SDK Location và mạng |
| `sdkmanager` không được nhận diện | Command-Line Tools chưa cài hoặc `PATH` sai | Kiểm tra `cmdline-tools/latest/bin`; gọi bằng đường dẫn đầy đủ và xem SDK Manager |
| `adb` không được nhận diện | Thiếu Platform-Tools hoặc `PATH` chưa cập nhật | Xác nhận file `adb.exe`/`adb` tồn tại; gọi bằng đường dẫn tuyệt đối |
| `sdkmanager` không tìm thấy package | Tên package không có/không tương thích hoặc dùng sai SDK root | Dùng `sdkmanager --list`, đối chiếu API/ABI thật; kiểm tra kết nối |
| Lỗi giấy phép SDK | Chưa chấp nhận đúng gói SDK cần dùng | Kiểm tra `sdkmanager --licenses` hoặc SDK Manager, đọc và xử lý giấy phép |
| Emulator không khởi động, rất chậm | Ảo hóa, hypervisor, KVM, RAM, ABI hoặc cấu hình đồ họa | Kiểm tra điều kiện phần cứng, system image, log emulator và Device Manager |
| `adb devices` báo `unauthorized` | Điện thoại chưa chấp thuận khóa gỡ lỗi | Mở khóa màn hình, xem yêu cầu tin cậy USB, kết nối lại khi cần |
| Thiết bị không xuất hiện trong ADB | Cáp chỉ sạc, chế độ USB/driver/quyền thiết bị | Đổi cáp dữ liệu, kiểm tra driver Windows hoặc udev Linux |
| `adb` báo “more than one device/emulator” | Có nhiều run targets | Chỉ rõ serial với `-s`; không chạy lệnh tùy tiện lên thiết bị khác |
| `INSTALL_FAILED_OLDER_SDK` | `minSdk` của APK cao hơn API trên điện thoại/AVD | Chọn máy được hỗ trợ hoặc cân nhắc yêu cầu minSdk của sản phẩm |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Bản APK đang cài và bản mới cùng package nhưng chữ ký không phù hợp | Xác định đúng applicationId/variant và chiến lược nâng cấp; bảo vệ dữ liệu trước khi quyết định gỡ |
| Build thành công nhưng ứng dụng crash khi mở | Lỗi runtime, tài nguyên, API theo phiên bản, cấu hình ứng dụng | Đọc Logcat/stack trace, xác nhận thiết bị, API và dữ liệu tái hiện |
| CLI build được nhưng IDE build lỗi (hoặc ngược lại) | JDK/SDK/Gradle/environment của hai đường chạy khác nhau | So sánh `./gradlew --version`, Gradle JDK trong IDE và SDK Location |
| Lần đầu chạy Gradle offline không thành công | Wrapper/plugin/dependency chưa có trong cache | Thử kết nối mạng để tải thành phần cần thiết; chỉ dùng offline khi phụ thuộc đã sẵn sàng |

**Phương pháp phân tích nhanh:** ghi lại lệnh hoặc thao tác chính xác → ghi dòng lỗi đầu tiên kèm bối cảnh → xác định lỗi thuộc SDK, build, AVD, ADB hay ứng dụng → sửa một nguyên nhân → chạy lại đúng ca thử. Hạn chế xóa toàn bộ cache và cài lại IDE nếu chưa biết thành phần nào gây ra lỗi; làm vậy có thể tốn thời gian và khiến việc tái hiện lỗi khó hơn.

## 10. Môi trường có thể tái hiện trong nhóm và CI

Một thành viên khác có thể dùng cùng mã nguồn nhưng gặp kết quả khác vì khác API level, Build-Tools, JDK, Gradle, AGP hoặc system image. Tài liệu môi trường cần chỉ rõ các phần **bị ràng buộc bởi dự án** và các phần **cục bộ theo máy**.

| Nhóm thông tin | Nơi ghi nhận khuyến nghị | Ghi chú |
|---|---|---|
| Gradle version | `gradle/wrapper/gradle-wrapper.properties` trong repo | Chạy wrapper, không phụ thuộc Gradle cài toàn cục |
| AGP, Kotlin plugin, dependency | Build scripts/version catalog của dự án | Cập nhật có kiểm thử tương thích |
| `compileSdk`, `minSdk`, `targetSdk` | Module build script | Kiểm tra package SDK phù hợp với compileSdk |
| JDK dùng để build | Hướng dẫn môi trường và cấu hình CI | Phải tương thích với AGP/Gradle |
| SDK Location | SDK Manager, biến môi trường, `local.properties` của máy | Không commit đường dẫn cá nhân |
| AVD/system image | Tài liệu kiểm thử: API, ABI, profile, tên AVD | AVD tên giống nhau không bảo đảm image giống nhau |
| Thiết bị thật | Bảng kiểm thử: model, Android version, build, ngày thử | Ghi hạn chế phần cứng và quyền truy cập |
| Biến bí mật, keystore | Kho bí mật an toàn theo quy trình tổ chức | Không commit mật khẩu, token hay khóa ký phát hành |

**Khi đưa quy trình vào CI:** máy build cần JDK và Android SDK đúng yêu cầu, chấp nhận giấy phép trong môi trường được quản lý, tải dependency theo chính sách mạng và chạy Gradle Wrapper. Chỉ thêm AVD vào pipeline khi CI thực sự có khả năng tăng tốc ảo hóa và thời gian tài nguyên phù hợp; test UI/emulator có điều kiện riêng so với kiểm tra biên dịch/unit test.

Bản **debug** và bản **release** dùng cho mục đích khác nhau. Tạo được APK debug chỉ là một cột mốc môi trường, chưa chứng minh quy trình ký, tối ưu, kiểm thử hồi quy, quyền riêng tư và phát hành đã sẵn sàng. Với ứng dụng có tính năng ngoại tuyến, quyền truy cập hoặc công việc nền, môi trường test cần giữ điều kiện thật để không tạo “PASS” sai.

## 11. Lộ trình thực hành theo mốc

| Mốc | Thao tác | Tiêu chí chuyển tiếp |
|---|---|---|
| **M1 — Nhận diện công cụ** | Cài Android Studio, xác nhận SDK Manager và SDK Location | Biết chính xác nơi có SDK, API level cần dùng |
| **M2 — Chạy CLI** | Kiểm tra `adb version`, `sdkmanager --list`, Gradle JDK | Lệnh được gọi từ đúng đường dẫn; biết phiên bản/cấu hình đang hoạt động |
| **M3 — Chạy AVD** | Cài system image tương thích, tạo AVD và boot | `emulator -list-avds` thấy tên, `adb devices -l` thấy thiết bị ảo ở trạng thái `device` |
| **M4 — Build debug** | Tạo/mở dự án mẫu, chạy `:app:assembleDebug` | Có APK và kết quả build thành công |
| **M5 — Cài và mở app** | Cài APK trên AVD, chạy giao diện mẫu | App mở không crash, Logcat không xuất hiện lỗi nghiêm trọng liên quan luồng kiểm tra |
| **M6 — Thử máy thật** | Kết nối điện thoại, xác nhận ADB, cài và chạy cùng bản build phù hợp | App chạy được trên máy thật; ghi thông số thiết bị và giới hạn còn lại |
| **M7 — Lập biên bản** | Đối chiếu cấu hình, lưu bằng chứng, mô tả lỗi chưa giải quyết | Người khác biết cách lặp lại quy trình trên máy khác |

Không nhất thiết hoàn thành tất cả trong một buổi, nhưng nên xác minh **M2 trước khi M3** và **M4 trước khi tìm lỗi cài APK**. Nếu không có thiết bị thật, dừng ở M5 và ghi M6 là **BLOCKED do thiếu thiết bị**, thay vì đánh dấu “đạt trên thiết bị thật” dựa vào AVD.

## 12. Ma trận kiểm thử môi trường

Ký hiệu trạng thái: `PASS` (đã chạy, đúng kỳ vọng), `FAIL` (đã chạy, sai kỳ vọng), `BLOCKED` (không thể chạy vì điều kiện thiếu), `N/A` (ngoài phạm vi được giải thích rõ).

| Mã | Điều kiện đầu vào và thao tác | Kết quả mong đợi | Bằng chứng cần ghi |
|---|---|---|---|
| **ENV-01** | Mở SDK Manager và ghi SDK Location | Vị trí tồn tại, có Platform-Tools và API level phù hợp | SDK Location, tên các package |
| **ENV-02** | Từ terminal gọi `adb version` | Công cụ chạy và hiển thị phiên bản | Phiên bản, đường dẫn `adb` đang dùng |
| **ENV-03** | Gọi `sdkmanager --list` | Có danh sách gói SDK và đúng SDK root | Các package quan trọng đang có |
| **ENV-04** | Trong root dự án chạy Gradle Wrapper `--version` | Xác định Gradle/JVM đang dùng | Phiên bản Gradle và JVM |
| **ENV-05** | Dùng Device Manager tạo AVD phù hợp và boot | Android khởi động; ADB thấy emulator `device` | Tên AVD, API, ABI, ảnh trạng thái |
| **ENV-06** | Chạy `:app:assembleDebug` | Build thành công và tạo APK debug | Log kết quả, đường dẫn APK |
| **ENV-07** | Dùng ADB cài APK lên AVD và mở | App không crash, hiển thị màn hình mẫu | Ảnh ứng dụng, Logcat khi cần |
| **ENV-08** | Kết nối điện thoại thật qua ADB | Thiết bị xuất hiện `device` sau khi cấp phép | Model, Android version, trạng thái |
| **ENV-09** | Cài cùng bản debug phù hợp lên điện thoại | App khởi động và thao tác chạm được | Ảnh máy thật, build ID |
| **ENV-10** | Có cả AVD và điện thoại, chỉ định `-s` | Lệnh tác động đúng đích đã chọn | Serial đã ẩn bớt, loại thiết bị |
| **ENV-11** | Đóng/mở app, xoay/chuyển nền rồi quay lại | Luồng mẫu giữ trạng thái đúng thiết kế; không có crash | Kết quả hành vi và thiết bị |
| **ENV-12** | Chạy lại lệnh build trong terminal mới theo hướng dẫn môi trường | Nhận đúng SDK/JDK và build nhất quán | Cấu hình phiên terminal, kết quả |

**Mẫu ghi nhận một ca:**

```text
Case: ENV-06
Ngày kiểm tra: [ngày thực tế]
Hệ điều hành máy: [Windows/macOS/Linux và phiên bản]
Android Studio: [phiên bản thực tế]
Gradle / JVM: [kết quả gradlew --version]
SDK Platform: [compileSdk và package tương ứng]
Lệnh: [gradlew.bat hoặc ./gradlew] :app:assembleDebug
Expected: BUILD SUCCESSFUL và có APK debug
Actual: [kết quả thực tế / dòng lỗi quan trọng nếu FAIL]
Result: PASS | FAIL | BLOCKED
Evidence: [đường dẫn artifact, ảnh hoặc log đã làm sạch dữ liệu]
```

Đây là **mẫu dữ liệu**, không phải kết quả kiểm tra đã diễn ra. Điền giá trị thực trước khi kết luận. Không chia sẻ đường dẫn home cá nhân, serial thiết bị đầy đủ, token, proxy password hoặc thông tin tài khoản trong bằng chứng công khai.

## 13. Bài thực hành và tự đối chiếu

### Đề bài

Bạn nhận một máy phát triển mới và dự án Android “Nhật ký công việc”. Dự án được giả định có `:app` và Gradle Wrapper; cần `compileSdk` trùng với Android SDK Platform sẽ cài. Máy có kết nối Internet trong lần đầu chuẩn bị, và có thể dùng AVD hoặc điện thoại Android thật. **Không có mã nguồn hay phiên bản toolchain cố định được cung cấp trong bài**, vì vậy người học phải ghi rõ phiên bản thực tế mình chọn từ yêu cầu của dự án và tài liệu tương thích.

Hãy thực hiện theo trình tự:

1. Cài Android Studio từ nguồn chính thức; ghi phiên bản IDE, SDK Location và hệ điều hành.
2. Dùng SDK Manager cài đúng gói API cần cho `compileSdk`, Platform-Tools, Command-Line Tools và Emulator nếu máy hỗ trợ.
3. Chạy `adb version`, `sdkmanager --list` và Gradle Wrapper `--version` trên terminal đúng thư mục; lưu kết quả đã loại thông tin riêng tư.
4. Tạo AVD phù hợp kiến trúc CPU; boot và xác nhận ADB nhận thiết bị.
5. Chạy `:app:assembleDebug`, chỉ ra APK thực; cài và mở ứng dụng trên AVD.
6. Nếu có điện thoại Android, bật gỡ lỗi có kiểm soát, cài và chạy cùng bản debug; thử xoay màn hình, chuyển ứng dụng xuống nền rồi quay lại. Nếu không có, ghi rõ điều kiện chặn.
7. Điền tối thiểu các ca `ENV-01` đến `ENV-09` và một biên bản lỗi nếu từng có bước thất bại; phân biệt lỗi SDK, Gradle, AVD, ADB và lỗi runtime app.

### Câu hỏi tự kiểm tra

1. Vì sao cài Android Studio thành công chưa đủ chứng minh dự án Android sẽ build được? Vai trò riêng của SDK Platform, JDK và Gradle Wrapper là gì?
2. Dự án có `compileSdk = 35`, `minSdk = 26`. Nếu AVD chạy API 30, có thể cài app không? Những API nào cần kiểm tra điều kiện ở runtime?
3. Khi `adb devices -l` thấy một emulator và một điện thoại, vì sao lệnh `adb install` không chỉ định đích có thể thất bại? Cách chọn đúng thiết bị?
4. Vì sao bản debug đã chạy trên emulator vẫn cần thử trên máy thật nếu ứng dụng sử dụng quyền ảnh, cảm biến, lưu trữ ngoại tuyến hoặc tác vụ nền?
5. Tại sao không nên commit `local.properties`, key ký release và thông tin xác thực vào kho mã? Phần cấu hình nào phải được tái hiện qua wrapper và build script?
6. Nếu build trong Android Studio thành công nhưng `./gradlew` trên terminal báo sai JDK, cần so sánh những nguồn cấu hình nào trước?

### Tiêu chí hoàn thành

- [ ] Xác định chính xác SDK Location, phiên bản IDE, JDK/Gradle và Android SDK Platform được dùng.
- [ ] Có kết quả `adb version` và `sdkmanager --list` hợp lệ; biết vị trí công cụ khi `PATH` chưa được đặt.
- [ ] Có AVD boot được, kết nối ADB ở trạng thái `device`, hoặc nêu rõ lý do không thể dùng emulator.
- [ ] Chạy được Gradle Wrapper và tạo APK debug ở một đường dẫn đã kiểm tra.
- [ ] Có bằng chứng app mở trên AVD và, nếu có thiết bị, trên Android thật; ghi phạm vi môi trường đã thử.
- [ ] Không để lỗi SDK/Gradle bị ghi nhầm thành lỗi nghiệp vụ; có biên bản tái hiện tối thiểu cho lỗi còn tồn tại.
- [ ] Không lộ serial, token, khóa ký, mật khẩu hoặc dữ liệu riêng tư trong báo cáo.

**Kết luận:** một môi trường Android tốt là môi trường mà người khác **biết SDK nằm ở đâu, build bằng phiên bản nào, đã thử trên loại thiết bị nào và có thể lặp lại kết quả**. Android Studio giúp lập trình và gỡ lỗi; SDK, Gradle Wrapper và công cụ dòng lệnh giúp biến mã thành ứng dụng chạy được; emulator và thiết bị thật giúp kiểm chứng hành vi. Đây là nền tảng cho các bước thiết kế, kiểm thử quyền truy cập, ngoại tuyến, tác vụ nền và phát hành Android tiếp theo.
