# Dùng adb để cài ứng dụng, mở màn hình và đọc trạng thái thiết bị

Khi phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, Android Studio giúp chạy ứng dụng bằng nút **Run**. Tuy nhiên, biết dùng **Android Debug Bridge (adb)** giúp bạn chủ động kiểm tra việc cài đặt, khởi chạy và trạng thái thiết bị mà không phụ thuộc vào giao diện IDE. Đây là kỹ năng đặc biệt hữu ích khi gỡ lỗi trên máy thật, thiết bị giả lập (emulator) hoặc khi cần lặp lại một quy trình kiểm thử.

Trong bài này, bạn sẽ dùng **một tệp APK đã được tạo sẵn** để thực hiện trọn quy trình: kết nối thiết bị → cài APK → bật màn hình → mở ứng dụng → xác minh ứng dụng hoạt động → xem thông tin thiết bị. Ví dụ minh họa dùng Windows PowerShell; các lệnh `adb` cốt lõi cũng dùng được trên macOS và Linux.

## 1. Mục tiêu và chuẩn bị

Sau bài học, bạn có thể:

- Xác nhận máy tính giao tiếp được với thiết bị Android và chọn đúng thiết bị đích.
- Cài hoặc cập nhật một APK bằng `adb install`, sau đó kiểm tra package đã tồn tại.
- Đánh thức màn hình, mở Activity của ứng dụng và xem Activity đang hiển thị.
- Đọc trạng thái kết nối, phiên bản Android, pin, trạng thái màn hình và thông tin lỗi cơ bản.

**Điều kiện cần:**

1. Cài **Android SDK Platform-Tools** (chứa `adb`). Có thể dùng bộ công cụ đi kèm Android Studio hoặc tải Platform-Tools từ trang Android Developers. Nếu thư mục chứa `adb` chưa nằm trong `PATH`, chạy lệnh từ thư mục `platform-tools` với `./adb` trên macOS/Linux hoặc `.\adb.exe` trong PowerShell.
2. Có ít nhất một Android emulator đang chạy **hoặc** một điện thoại Android đã bật **Developer options → USB debugging**, kết nối với máy tính qua USB và chấp nhận yêu cầu cho phép gỡ lỗi xuất hiện trên điện thoại. Với điện thoại thật, cần mở khóa màn hình khi xác nhận quyền.
3. Có tệp APK đã build, chẳng hạn `app/build/outputs/apk/debug/app-debug.apk` của dự án Android. `adb install` nhận tệp **APK**, không nhận trực tiếp tệp `.aab` (Android App Bundle).
4. Biết `applicationId` của ứng dụng, ví dụ `com.example.firstandroidapp`. Giá trị này định danh ứng dụng khi cài trên thiết bị; nó có thể khác tên package của mã Kotlin hoặc `namespace` trong Gradle.

Trong các lệnh bên dưới, hãy thay `com.example.firstandroidapp` và đường dẫn APK bằng giá trị thực của dự án.

## 2. Kiểm tra kết nối với thiết bị

Mở PowerShell ở thư mục dự án (hoặc thư mục thuận tiện) rồi chạy:

```powershell
adb version
adb devices -l
```

Ví dụ đầu ra từ lệnh thứ hai:

```text
List of devices attached
emulator-5554          device product:sdk_gphone64_x86_64 model:sdk_gphone64_x86_64 ...
R58N123ABC            device product:... model:... transport_id:...
```

Mỗi dòng sau tiêu đề thể hiện **mã thiết bị (serial)** và trạng thái kết nối. Ý nghĩa các trạng thái phổ biến:

| Kết quả | Ý nghĩa và bước tiếp theo |
| --- | --- |
| `device` | adb đã kết nối; thông thường có thể gửi lệnh đến thiết bị. |
| `unauthorized` | Điện thoại chưa chấp nhận khóa xác thực của máy tính; mở khóa điện thoại và chọn **Allow USB debugging**. |
| `offline` | adb nhận ra thiết bị nhưng phiên kết nối chưa sẵn sàng; thử kết nối lại hoặc khởi động lại adb server. |
| Không có dòng thiết bị | Chưa có emulator hoạt động hoặc kết nối USB/driver/cấu hình gỡ lỗi chưa phù hợp. |

Nếu chỉ có **một** thiết bị, có thể dùng lệnh dạng `adb shell ...` trong các bước tiếp theo. Nếu có **nhiều** thiết bị, thêm `-s <serial>` cho **mọi lệnh** tác động đến một thiết bị, ví dụ:

```powershell
adb -s emulator-5554 get-state
adb -s emulator-5554 shell getprop ro.product.model
```

Nếu bỏ `-s` khi nhiều thiết bị cùng kết nối, adb có thể báo `more than one device/emulator`. Mã `emulator-5554` chỉ là ví dụ; lấy mã thực từ `adb devices -l`.

## 3. Cài APK và xác minh ứng dụng đã được cài

Giả sử bạn đã tạo APK debug của ứng dụng Compose:

```powershell
adb install -r "app/build/outputs/apk/debug/app-debug.apk"
```

- `install` yêu cầu Package Manager cài APK lên thiết bị được chọn.
- `-r` cho phép **cài lại ứng dụng cùng `applicationId`** và thường giữ dữ liệu ứng dụng khi bản mới tương thích (chẳng hạn chữ ký và quy tắc phiên bản hợp lệ). Nó không bảo đảm vượt qua mọi lỗi nâng cấp.
- Dấu ngoặc kép giúp xử lý đường dẫn có khoảng trắng. Nếu máy đang kết nối nhiều thiết bị, dùng `adb -s <serial> install -r "..."`.

Khi cài thành công, adb thường in:

```text
Performing Streamed Install
Success
```

Để kiểm tra package đã được Package Manager nhận diện, chạy:

```powershell
adb shell pm path com.example.firstandroidapp
```

Ví dụ kết quả:

```text
package:/data/app/~~.../com.example.firstandroidapp-.../base.apk
```

Đường dẫn thực tế do Android quản lý và có thể khác giữa các phiên bản. Nếu không có đường dẫn package, hãy kiểm tra lại `applicationId`, thiết bị được chọn và kết quả cài đặt.

> **Lưu ý:** `adb uninstall com.example.firstandroidapp` gỡ ứng dụng và thông thường xóa cả dữ liệu ứng dụng. Không dùng lệnh này để sửa lỗi cài đặt khi bạn còn cần giữ dữ liệu thử nghiệm.

## 4. Bật màn hình và mở ứng dụng

Trước khi kiểm tra giao diện Compose, bạn có thể đánh thức màn hình thiết bị:

```powershell
adb shell input keyevent KEYCODE_WAKEUP
```

Lệnh này **đánh thức màn hình**, nhưng không vượt qua mã PIN, mật khẩu hoặc xác thực sinh trắc học. Nếu thiết bị đang khóa, mở khóa bằng thao tác hợp lệ trên chính thiết bị. Khi cần quay về màn hình chính:

```powershell
adb shell input keyevent KEYCODE_HOME
```

Để khởi chạy trực tiếp `MainActivity` của ứng dụng mẫu:

```powershell
adb shell am start -n com.example.firstandroidapp/.MainActivity
```

`am` (Activity Manager) gửi yêu cầu mở Activity. Cú pháp `-n` nhận **tên component** gồm `package/activity`. Dạng `.MainActivity` chỉ đúng nếu tên lớp Activity đầy đủ tương ứng với package ở phần đầu. Ví dụ, khi `applicationId` là `com.example.firstandroidapp` nhưng lớp nằm trong `com.example.ui.MainActivity`, cần truyền component thực tế, chẳng hạn:

```powershell
adb shell am start -n com.example.firstandroidapp/com.example.ui.MainActivity
```

Activity cần tồn tại, được khai báo phù hợp trong manifest và cho phép khởi chạy từ bên ngoài (ví dụ Activity launcher có `android:exported="true"`). Nếu chưa rõ tên lớp Activity nhưng biết ứng dụng có launcher, có thể dùng:

```powershell
adb shell monkey -p com.example.firstandroidapp -c android.intent.category.LAUNCHER 1
```

Lệnh này yêu cầu công cụ `monkey` khởi chạy qua launcher của package; con số `1` giới hạn số sự kiện thử nghiệm. Với kiểm thử lặp lại chính xác, ưu tiên `am start -n` khi đã biết component.

**Dấu hiệu thành công:** màn hình ứng dụng xuất hiện trên emulator/điện thoại, không bị đóng ngay hoặc hiển thị hộp thoại lỗi. Dòng `Starting: Intent { ... }` từ `am start` cho biết yêu cầu đã được gửi; bạn vẫn cần quan sát giao diện hoặc kiểm tra trạng thái Activity để xác nhận ứng dụng thực sự hiển thị.

## 5. Đọc trạng thái thiết bị và Activity đang chạy

Lệnh `adb` làm việc với **máy tính điều khiển**; phần sau `adb shell` chạy trong môi trường shell của thiết bị Android. Một nhóm lệnh kiểm tra nhanh:

| Lệnh | Thông tin thu được |
| --- | --- |
| `adb get-state` | Trạng thái kết nối adb, thường là `device` khi sẵn sàng. |
| `adb shell getprop ro.product.model` | Tên model do thiết bị báo về. |
| `adb shell getprop ro.build.version.release` | Phiên bản Android, ví dụ `15`. |
| `adb shell getprop ro.build.version.sdk` | Mức Android API, dùng để đối chiếu với yêu cầu SDK của dự án. |
| `adb shell dumpsys battery` | Trạng thái pin, mức sạc (`level`), nguồn cấp và thông tin liên quan. |
| `adb shell dumpsys power` | Dữ liệu quản lý nguồn, có thể gồm trạng thái thức/ngủ (`mWakefulness`). |
| `adb shell dumpsys activity activities` | Thông tin Activity và task; hữu ích để kiểm tra màn hình đang được tiếp tục (`resumed`). |

Ví dụ chạy trên PowerShell:

```powershell
adb get-state
adb shell getprop ro.product.model
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk
adb shell dumpsys battery
adb shell dumpsys power
```

Giả sử `get-state` in `device`, `getprop ro.build.version.sdk` in `35` và `dumpsys battery` chứa `level: 82`. Bạn có thể kết luận adb đang kết nối, thiết bị báo API level 35 và hệ thống đang ghi nhận pin 82%. Đây là **dữ liệu tại thời điểm truy vấn**, không phải thông số cố định của mọi thiết bị.

Để tìm dấu hiệu Activity đang ở phía trước, dùng:

```powershell
adb shell dumpsys activity activities | Select-String "ResumedActivity|topResumedActivity|mResumedActivity"
```

Ví dụ một dòng có thể chứa `com.example.firstandroidapp/.MainActivity`. Tên trường và cách hiển thị của `dumpsys` **thay đổi theo phiên bản Android**; nếu bộ lọc không có kết quả, đọc toàn bộ `adb shell dumpsys activity activities` rồi tìm Activity/task tương ứng. Bạn có thể tham khảo thêm:

```powershell
adb shell dumpsys window | Select-String "mCurrentFocus|mFocusedApp"
```

Hai truy vấn `dumpsys` là bằng chứng bổ trợ. Chúng không thay thế việc nhìn màn hình, vì trạng thái có thể thay đổi nhanh khi hệ thống chuyển ứng dụng hoặc hiện một hộp thoại.

Khi Activity mở rồi đóng ngay, xem log lỗi gần đây:

```powershell
adb logcat -d -t 200 | Select-String "AndroidRuntime|FATAL EXCEPTION|com.example.firstandroidapp"
```

`-d` lấy log hiện có rồi thoát; `-t 200` giới hạn số dòng gần đây để dễ đọc. Nếu không thấy lỗi, thử tăng số dòng hoặc theo dõi `adb logcat` trong lúc mở ứng dụng; sự vắng mặt của một chuỗi lỗi trong 200 dòng không chứng minh ứng dụng không gặp lỗi.

## 6. Quy trình kiểm thử nhanh cho ứng dụng đầu tiên

Với **một thiết bị** đã ở trạng thái `device`, thực hiện các lệnh theo thứ tự sau trong PowerShell:

```powershell
# 1. Xác định thiết bị và phiên bản Android
adb devices -l
adb shell getprop ro.build.version.release

# 2. Cài APK debug có sẵn
adb install -r "app/build/outputs/apk/debug/app-debug.apk"

# 3. Xác minh package đã cài
adb shell pm path com.example.firstandroidapp

# 4. Đánh thức màn hình, mở khóa thủ công nếu thiết bị yêu cầu
adb shell input keyevent KEYCODE_WAKEUP

# 5. Mở MainActivity (thay component theo manifest dự án)
adb shell am start -n com.example.firstandroidapp/.MainActivity

# 6. Đọc trạng thái Activity và pin
adb shell dumpsys activity activities | Select-String "ResumedActivity|topResumedActivity|mResumedActivity"
adb shell dumpsys battery
```

Nếu dùng macOS/Linux, phần lệnh `adb` vẫn tương tự; thay bộ lọc `Select-String` của PowerShell bằng `grep -E` hoặc đọc trực tiếp toàn bộ đầu ra. Nếu có nhiều thiết bị, thêm `-s <serial>` vào từng lệnh `adb` của quy trình.

## 7. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `adb: command not found` hoặc `adb is not recognized` | Chưa cài Platform-Tools hoặc chưa thiết lập `PATH`. | Xác nhận vị trí `adb`; dùng đường dẫn đầy đủ, `.\adb.exe` trong PowerShell tại thư mục chứa tệp, hoặc thêm `platform-tools` vào `PATH`. |
| `unauthorized` | Chưa cấp quyền gỡ lỗi cho máy tính. | Mở khóa điện thoại, xác nhận hộp thoại USB debugging rồi chạy lại `adb devices -l`. |
| `offline` | Kết nối adb bị gián đoạn. | Kết nối lại thiết bị; nếu cần chạy `adb kill-server` rồi `adb start-server` và kiểm tra lại. |
| `more than one device/emulator` | Có nhiều thiết bị nhưng chưa chỉ định đích. | Lấy serial từ `adb devices -l`, thêm `-s <serial>`. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | APK có `versionCode` thấp hơn bản đang cài. | Tạo APK với `versionCode` phù hợp; cân nhắc dữ liệu ứng dụng trước khi đổi hoặc gỡ bản hiện tại. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Bản đã cài có cùng `applicationId` nhưng chữ ký không tương thích. | Dùng APK ký bằng khóa phù hợp; chỉ gỡ bản cũ nếu có thể chấp nhận mất dữ liệu. |
| `Error type 3` / `Activity class ... does not exist` | Tên component sai, Activity không tồn tại hoặc không thể mở bằng lệnh đó. | Kiểm tra `applicationId`, tên đầy đủ lớp Activity và khai báo manifest; thử mở bằng launcher. |
| Có `Starting: Intent` nhưng ứng dụng không hiển thị | Ứng dụng thoát, bị crash, bị che bởi màn hình khóa hoặc Activity khác. | Mở khóa thiết bị, xem `dumpsys activity activities` và `adb logcat` để tìm dấu hiệu lỗi. |

**Nguyên tắc gỡ lỗi:** đọc chính xác dòng lỗi trước khi thử cách sửa. Đặc biệt, việc gỡ ứng dụng hoặc xóa dữ liệu để “cài lại từ đầu” có thể làm mất trạng thái mà bạn đang muốn kiểm tra.

## 8. Thực hành và tự đối chiếu

**Bài thực hành.** Với APK của ứng dụng Android/Kotlin/Jetpack Compose đầu tiên của bạn:

1. Dùng `adb devices -l` ghi lại serial và trạng thái của thiết bị. Nếu có nhiều thiết bị, chọn một serial cụ thể cho toàn bộ thao tác tiếp theo.
2. Cài APK; lưu lại kết quả `Success` hoặc thông báo lỗi nguyên văn. Kiểm tra package bằng `pm path`.
3. Đánh thức màn hình, mở khóa hợp lệ nếu được yêu cầu, khởi chạy Activity chính và quan sát giao diện ứng dụng.
4. Ghi lại phiên bản Android, API level, model, mức pin và thông tin Activity đang hoạt động.
5. Mô tả ngắn cách bạn phân biệt **adb kết nối thành công**, **APK đã được cài** và **ứng dụng đang hiển thị**.

**Gợi ý tự đối chiếu:**

| Mục cần xác nhận | Bằng chứng phù hợp |
| --- | --- |
| Kết nối adb sẵn sàng | `adb devices -l` hiện serial với trạng thái `device` hoặc `adb get-state` trả `device`. |
| APK đã cài | `adb install` trả `Success` và `adb shell pm path <applicationId>` trả đường dẫn APK đã cài. |
| Ứng dụng được mở | Thấy giao diện trên thiết bị; `dumpsys activity activities` có thể cung cấp dấu hiệu Activity của package đang `resumed`. |
| Trạng thái thiết bị được ghi nhận | Các giá trị đọc trực tiếp từ `getprop`, `dumpsys battery` và khi cần `dumpsys power`. |

Ba trạng thái này cần xác minh **riêng biệt**: adb có thể kết nối tốt dù APK chưa được cài; APK có thể đã cài dù ứng dụng chưa chạy; và lệnh mở Activity có thể được gửi đi nhưng Activity vẫn gặp lỗi khi hiển thị. Khi biết cách quan sát từng bước bằng adb, bạn sẽ chẩn đoán các vấn đề của ứng dụng Android đầu tiên chính xác hơn và có thể áp dụng lại quy trình này cho các màn hình Compose phức tạp sau này.
