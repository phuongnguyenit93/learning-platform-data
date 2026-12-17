# Kết nối thiết bị thật và xác minh bản ứng dụng đang chạy

Trong dự án Android đầu tiên, nhìn thấy ứng dụng chạy trên **Android Emulator** mới chỉ chứng minh ứng dụng hoạt động trong môi trường giả lập. Chạy trên một chiếc điện thoại hoặc máy tính bảng Android thật giúp kiểm tra thêm khả năng cài đặt, tương tác chạm, hiển thị, quyền truy cập và hành vi của ứng dụng trên phần cứng thực tế.

Bài học này sử dụng **Android Studio**, **Kotlin**, **Jetpack Compose** và **Android Debug Bridge (ADB)** để kết nối thiết bị, đưa bản debug của ứng dụng lên thiết bị và xác minh đúng bản ứng dụng đang chạy. Quy trình này cũng là nền tảng để kiểm thử các chức năng dùng Room, đồng bộ khi mất mạng và WorkManager trong những phần phát triển Android tiếp theo.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài học, bạn có thể:

1. Bật chế độ nhà phát triển và USB debugging trên thiết bị Android.
2. Kiểm tra máy tính đã nhận đúng thiết bị bằng `adb devices`.
3. Chọn thiết bị thật trong Android Studio, build, cài đặt và khởi chạy ứng dụng Kotlin/Jetpack Compose.
4. Phân biệt **đã kết nối**, **đã cài đặt** và **đang chạy**; xác minh mỗi trạng thái bằng bằng chứng tương ứng.
5. Dùng Logcat để kiểm tra vòng đời Activity và tìm lỗi khi ứng dụng không khởi động.
6. Xử lý các lỗi kết nối và triển khai thường gặp, đồng thời biết cách ngắt quyền gỡ lỗi khi kết thúc.

**Kết quả cần đạt:** thiết bị vật lý xuất hiện với trạng thái `device` trong ADB; Android Studio chạy ứng dụng lên đúng thiết bị đó; màn hình ứng dụng phản hồi thao tác; có thể kiểm chứng tên gói ứng dụng và thông điệp chạy trong Logcat.

## 2. Hiểu luồng chạy ứng dụng trên thiết bị thật

Khi nhấn **Run** trong Android Studio, một chuỗi hoạt động diễn ra:

```mermaid
flowchart LR
    A[Build bản debug] --> B[Kết nối thiết bị qua ADB]
    B --> C[Cài ứng dụng lên thiết bị]
    C --> D[Khởi chạy Activity]
    D --> E[Kiểm tra giao diện và Logcat]
```

Ba trạng thái sau không đồng nghĩa với nhau:

| Trạng thái | Bằng chứng chính | Điều **chưa** được chứng minh |
| --- | --- | --- |
| **Thiết bị đã kết nối** | `adb devices -l` liệt kê thiết bị ở trạng thái `device`. | Ứng dụng đã được cài. |
| **Ứng dụng đã cài** | Lệnh `adb shell pm path <applicationId>` trả về đường dẫn APK của gói. | Tiến trình ứng dụng đang chạy. |
| **Ứng dụng đang chạy** | Giao diện hiện trên màn hình thật, thao tác hoạt động và Logcat có tín hiệu phù hợp; có thể đối chiếu PID. | Mọi tính năng và mọi thiết bị đều hoạt động đúng. |

Trong các lệnh minh họa bên dưới, tên gói `com.example.firstandroidapp` là **ví dụ**. Hãy thay bằng `applicationId` thực tế của module ứng dụng (trong cấu hình Gradle của module `app`). `applicationId` dùng để cài và truy vấn ứng dụng; nó có thể khác tên `package` trong một tệp Kotlin.

## 3. Chuẩn bị trước khi kết nối

### 3.1. Máy tính và dự án

- Có Android Studio với Android SDK và **Android SDK Platform-Tools** đã cài. Platform-Tools chứa chương trình dòng lệnh `adb`.
- Mở được dự án Android dùng Kotlin và Jetpack Compose. Dự án đã có cấu hình chạy cho module ứng dụng, chẳng hạn `app`.
- Kiểm tra phiên bản Android trên thiết bị đáp ứng mức **`minSdk`** mà ứng dụng khai báo. Thiết bị có API thấp hơn `minSdk` không thể cài bản ứng dụng đó.
- Có cáp USB **truyền dữ liệu** và cổng USB hoạt động. Một số cáp chỉ hỗ trợ sạc.
- Có quyền mở khóa thiết bị và thay đổi tùy chọn dành cho nhà phát triển. Điện thoại thuộc tổ chức có thể hạn chế USB debugging hoặc cài ứng dụng qua USB.

Trên máy tính, mở **Terminal** trong Android Studio hoặc terminal hệ điều hành và thử:

```bash
adb version
```

Nếu lệnh không được nhận diện, kiểm tra nơi cài **Android SDK Platform-Tools** trong phần Android SDK của Android Studio hoặc bổ sung thư mục `platform-tools` vào biến môi trường `PATH`. Trên Windows, với đường dẫn SDK mặc định, có thể gọi trực tiếp từ PowerShell:

```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" version
```

Đường dẫn SDK có thể khác nếu bạn chọn vị trí cài đặt riêng. Khi gọi `adb` thành công, các ví dụ còn lại giả định lệnh này đã có trong `PATH` hoặc bạn đang ở thư mục `platform-tools`.

### 3.2. Bật chế độ nhà phát triển trên điện thoại

Tên và vị trí mục cài đặt có thể thay đổi theo nhà sản xuất:

1. Trên thiết bị, mở **Cài đặt (Settings)**, vào **Giới thiệu điện thoại (About phone)**.
2. Tìm mục **Số bản dựng (Build number)**; với một số máy, mục này nằm trong **Thông tin phần mềm (Software information)**.
3. Chạm **7 lần** vào *Build number* và nhập mã khóa máy nếu được yêu cầu. Thiết bị sẽ thông báo rằng tùy chọn nhà phát triển đã bật.
4. Quay lại Cài đặt, vào **Tùy chọn nhà phát triển (Developer options)** rồi bật **Gỡ lỗi qua USB (USB debugging)**.

Không cần root, mở khóa bootloader hay bật **OEM unlocking** để chạy một ứng dụng debug bằng Android Studio. Chỉ bật các tùy chọn cần cho mục đích kiểm thử.

## 4. Kết nối thiết bị qua USB

### Bước 1 — Cắm cáp và xác nhận quyền truy cập

1. **Mở khóa màn hình** điện thoại, sau đó cắm cáp USB vào máy tính.
2. Nếu máy chỉ sạc và không được nhận, thử chọn chế độ **Truyền tệp (File transfer)** trong thông báo USB; đây là bước xử lý tùy thiết bị, không phải điều kiện bắt buộc của ADB trên mọi máy.
3. Khi điện thoại hiện hộp thoại **Allow USB debugging?** với dấu vân tay khóa RSA của máy tính, chỉ nhấn **Allow** nếu bạn đang dùng máy tính đáng tin cậy. Có thể chọn *Always allow from this computer* trên máy tính cá nhân do bạn quản lý.

Hộp thoại RSA xác nhận bạn cho phép máy tính điều khiển phiên gỡ lỗi. Nếu chưa chấp nhận, ADB có thể thấy thiết bị nhưng chưa được quyền sử dụng.

### Bước 2 — Kiểm tra bằng ADB

Chạy:

```bash
adb devices -l
```

Ví dụ kết quả thành công (số sê-ri và thông tin model của bạn sẽ khác):

```text
List of devices attached
ABC1234567 device product:example model:Example_Phone device:example transport_id:1
```

Ý nghĩa của các kết quả thường gặp:

| Kết quả | Ý nghĩa | Việc cần làm |
| --- | --- | --- |
| `device` | ADB đã kết nối và được cấp quyền. | Có thể chuyển sang Android Studio. |
| `unauthorized` | Chưa chấp nhận quyền USB debugging cho máy tính. | Mở khóa điện thoại, xem và xác nhận hộp thoại RSA. |
| `offline` | ADB thấy thiết bị nhưng phiên kết nối chưa sẵn sàng. | Thử cắm lại cáp, mở khóa hoặc khởi động lại ADB server. |
| Chỉ có dòng `List of devices attached` | Chưa phát hiện thiết bị nào. | Kiểm tra cáp dữ liệu, cổng USB, trình điều khiển và tùy chọn gỡ lỗi. |

Nếu có nhiều thiết bị hoặc emulator đang kết nối, lệnh `adb` không kèm lựa chọn thiết bị có thể báo `more than one device/emulator`. Khi đó, dùng `-s` cùng số sê-ri thực tế hiển thị bởi `adb devices -l`. Ví dụ:

```bash
adb -s ABC1234567 shell getprop ro.product.model
```

Lệnh trên đọc tên model từ thiết bị có sê-ri `ABC1234567`; đây chỉ là sê-ri ví dụ, cần thay bằng giá trị trên máy của bạn.

## 5. Chạy dự án Kotlin/Jetpack Compose trên thiết bị thật

1. Mở dự án Android trong Android Studio và hoàn tất quá trình **Gradle Sync** nếu IDE đang yêu cầu.
2. Ở vùng chọn cấu hình chạy, chọn cấu hình ứng dụng (thường tên là **`app`**). Nếu dự án có nhiều module hoặc build variant, xác định đúng module và variant bạn muốn kiểm tra.
3. Trong danh sách thiết bị đích (*target device*), chọn **điện thoại vật lý** đã được ADB nhận diện. Không chọn nhầm Android Emulator có tên gần giống.
4. Nhấn **Run** (biểu tượng tam giác). Android Studio sẽ build bản debug, cài lên thiết bị và gửi lệnh khởi chạy Activity theo cấu hình ứng dụng.
5. Quan sát cửa sổ **Run/Build**. Nếu Gradle báo lỗi biên dịch, cần sửa lỗi build trước; nếu báo lỗi cài đặt, xem thông điệp trả về từ thiết bị.
6. Mở khóa điện thoại nếu cần. Kiểm tra giao diện Compose hiện lên trên **màn hình thiết bị thật**; thử chạm nút hoặc tương tác đơn giản có trong ứng dụng.

Ví dụ, nếu ứng dụng đầu tiên đang hiển thị dòng chữ `Hello Android!`, hãy xác nhận đúng dòng chữ ấy xuất hiện trên điện thoại. Với giao diện có nút bấm và bộ đếm, bấm nút và kiểm tra nội dung thay đổi. **Màn hình hiện lên nhưng đóng ngay hoặc không phản hồi** chưa được xem là chạy thành công.

> **Mẹo nhận biết đúng bản build:** khi kiểm tra một ứng dụng đã từng cài, có thể tạm thêm một nhãn dễ nhận diện, chẳng hạn `Bản thử trên thiết bị thật: TEST-01`, vào một `Text(...)` của màn hình Compose rồi chạy lại. Nếu nhãn không thay đổi trên điện thoại, hãy kiểm tra thiết bị đích, cấu hình chạy, `applicationId` và kết quả cài đặt. Gỡ nhãn thử nghiệm trước khi hoàn thiện giao diện.

## 6. Xác minh ứng dụng bằng nhiều bằng chứng

Chạy thành công cần được đối chiếu từ **kết nối thiết bị → gói được cài → tiến trình/giao diện đang hoạt động**. Các bước sau giúp xác định lỗi nằm ở tầng nào.

### 6.1. Kiểm tra đúng thiết bị

Chạy lại:

```bash
adb devices -l
```

Đối chiếu số sê-ri/model với máy đã chọn trong Android Studio. Khi có cả emulator và điện thoại, đừng kết luận ứng dụng đang chạy trên điện thoại chỉ vì cửa sổ Run báo `Success`.

### 6.2. Kiểm tra gói đã được cài

Thay `com.example.firstandroidapp` bằng `applicationId` thực tế rồi chạy:

```bash
adb shell pm path com.example.firstandroidapp
```

Ví dụ một kết quả hợp lệ:

```text
package:/data/app/~~.../com.example.firstandroidapp-.../base.apk
```

Đường dẫn thực tế thay đổi theo thiết bị và phiên bản Android; gói dạng split APK có thể trả về nhiều dòng. Nếu không thấy đường dẫn, kiểm tra lại `applicationId`, thiết bị được chọn và thông báo cài đặt. **Gói đã tồn tại không có nghĩa tiến trình đang chạy.**

### 6.3. Kiểm tra tiến trình đang chạy

Khi ứng dụng đang mở ở màn hình trước, chạy:

```bash
adb shell pidof com.example.firstandroidapp
```

Nếu lệnh trả về một hoặc nhiều số PID, hệ thống đang có tiến trình tương ứng. Nếu không có kết quả, tiến trình có thể đã thoát, ứng dụng đã bị hệ thống dừng hoặc bạn đã truy vấn sai `applicationId`. Một số biến thể hệ điều hành có khác biệt về công cụ `pidof`, vì vậy hãy kết hợp kiểm tra giao diện và Logcat, không dựa duy nhất vào lệnh này.

PID chứng minh tiến trình tồn tại tại thời điểm truy vấn, nhưng **không đủ để chứng minh màn hình mong muốn đang ở phía trước**. Hãy kiểm tra trực tiếp điện thoại: đúng màn hình, đúng nội dung và thao tác có tác dụng.

### 6.4. Kiểm tra dấu vết trong Logcat

Trong `MainActivity` của dự án, có thể tạm thêm thông điệp kiểm thử để xác nhận ứng dụng đã đi qua phương thức `onCreate`. Nếu `MainActivity` đã có `onCreate`, hãy chèn dòng `Log.i(...)` vào phương thức đó, **không tạo một `onCreate` thứ hai**:

```kotlin
import android.os.Build
import android.util.Log

// Đặt bên trong MainActivity.onCreate(), sau super.onCreate(...):
Log.i(
    "FirstAppCheck",
    "MainActivity.onCreate trên ${Build.MANUFACTURER} ${Build.MODEL}"
)
```

Đây là **đoạn code chèn vào Activity đang có**, không phải tệp Kotlin hoàn chỉnh. Sau khi chỉnh code, nhấn **Run** lại để đưa bản build mới lên điện thoại. Mở cửa sổ **Logcat** trong Android Studio, chọn đúng thiết bị/tiến trình và tìm `FirstAppCheck` (với Logcat mới, có thể lọc bằng `tag:FirstAppCheck`). Thông điệp dự kiến có dạng:

```text
I/FirstAppCheck: MainActivity.onCreate trên ExampleBrand ExamplePhone
```

Nếu dùng ADB trong terminal, có thể lọc theo tag:

```bash
adb logcat -s FirstAppCheck:I "*:S"
```

Mở bộ lọc trước rồi chạy lại ứng dụng để thấy log mới; nhấn **Ctrl+C** để kết thúc lệnh. `onCreate` chỉ được gọi khi Activity được tạo, nên việc chỉ chuyển qua lại giữa các ứng dụng có thể không tạo thêm log `onCreate`. Khi cần quan sát trở lại màn hình, hãy theo dõi `onResume` hoặc khởi chạy lại ứng dụng.

Logcat còn giúp tìm lỗi làm ứng dụng thoát ngay, chẳng hạn `FATAL EXCEPTION` hoặc `AndroidRuntime` cùng stack trace Kotlin/Java. Khi đọc lỗi, ưu tiên dòng exception đầu tiên và các dòng gọi tới code của ứng dụng, rồi xác minh lại sau khi sửa.

**Không ghi mật khẩu, access token, dữ liệu cá nhân hay thông tin nhạy cảm vào log**. Xóa thông điệp kiểm thử tạm thời nếu không còn cần đến.

### 6.5. Bảng đối chiếu kết quả

| Câu hỏi kiểm tra | Cách kiểm tra | Kết quả đạt |
| --- | --- | --- |
| Máy tính nhận đúng điện thoại chưa? | `adb devices -l` và tên máy trong Android Studio. | Thiết bị vật lý có trạng thái `device`, không có `unauthorized`/`offline`. |
| Đúng bản ứng dụng đã được cài chưa? | Chọn cấu hình chạy, kiểm tra bản build và nhãn thử nghiệm trên UI; `pm path` để xác nhận gói. | Ứng dụng đúng `applicationId`, thấy nội dung mới đã sửa. |
| Ứng dụng đang hoạt động chứ? | Quan sát màn hình thật, tương tác và xem PID/Logcat. | Màn hình đúng, tương tác được, không có crash khi khởi chạy. |
| Có đủ bằng chứng để báo hoàn thành không? | Ghi lại model, kết quả ADB, ảnh màn hình (nếu cần) và log/tag kiểm thử. | Các bằng chứng cùng thuộc một lần chạy trên cùng thiết bị. |

## 7. Kết nối không dây khi không tiện dùng cáp

Với **Android 11 (API 30) trở lên** và Platform-Tools tương thích, có thể dùng chức năng **Wireless debugging**. Cách đơn giản nhất là mở tính năng này trong **Developer options**, bảo đảm điện thoại và máy tính ở cùng mạng Wi-Fi đáng tin cậy, sau đó trong Android Studio chọn **Pair Devices Using Wi-Fi** và thực hiện ghép đôi bằng mã hoặc QR theo hướng dẫn của IDE. Tên vị trí menu có thể thay đổi giữa các phiên bản Android Studio.

Ngoài giao diện Android Studio, ADB cũng hỗ trợ ghép đôi bằng mã:

```bash
adb pair 192.168.1.42:37123
# Nhập mã ghép đôi hiển thị trên điện thoại khi được hỏi.
adb connect 192.168.1.42:38761
adb devices -l
```

Địa chỉ IP và hai cổng ở trên **chỉ là ví dụ**: cổng ghép đôi trong mục *Pair device with pairing code* có thể khác cổng dùng để kết nối trong màn hình *Wireless debugging*. Lấy đúng địa chỉ và cổng từ thiết bị; không dùng số ví dụ nguyên xi. Sau khi ghép đôi và kết nối, chọn thiết bị không dây trong Android Studio rồi thực hiện các bước xác minh như khi dùng USB.

Nếu mạng chặn giao tiếp nội bộ hoặc thiết bị ngắt kết nối khi đổi mạng, quay lại cáp USB để có kết nối ổn định hơn. Không bật Wireless debugging trên mạng công cộng hoặc mạng không tin cậy.

## 8. Chẩn đoán các sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý theo thứ tự |
| --- | --- | --- |
| `adb` không được nhận diện | Platform-Tools chưa cài hoặc không nằm trong `PATH`. | Kiểm tra Android SDK Platform-Tools; dùng đường dẫn đầy đủ tới `adb`, sau đó cấu hình `PATH` nếu cần. |
| `adb devices` không liệt kê điện thoại | Cáp chỉ sạc, cổng USB lỗi, USB debugging chưa bật hoặc thiếu driver. | Mở khóa máy; kiểm tra tùy chọn USB debugging; đổi cáp/cổng; trên Windows cài USB driver chính thức phù hợp nhà sản xuất nếu cần. |
| Thiết bị báo `unauthorized` | Hộp thoại cấp quyền RSA chưa được xác nhận. | Mở khóa và chấp nhận trên điện thoại; rút/cắm lại cáp. Nếu vẫn lỗi, có thể thu hồi ủy quyền gỡ lỗi USB trong Developer options rồi kết nối và cấp quyền lại. |
| Thiết bị báo `offline` | Phiên ADB bị gián đoạn. | Thử rút/cắm cáp, đổi cổng, sau đó chạy `adb kill-server` và `adb start-server`; kiểm tra lại `adb devices -l`. |
| Android Studio không cho chọn thiết bị hoặc báo không tương thích | Chọn sai cấu hình, thiết bị chưa sẵn sàng hoặc API thiết bị thấp hơn `minSdk`. | Kiểm tra ADB, cấu hình `app`, thông tin Android API của máy và giá trị `minSdk`; chờ Gradle Sync hoàn tất. |
| Build thành công nhưng cài đặt thất bại | Thiếu dung lượng, phiên bản/gói xung đột, hoặc chính sách thiết bị chặn cài đặt qua USB. | Đọc lỗi `INSTALL_FAILED_...` trong Run; kiểm tra bộ nhớ, thông tin gói và xác nhận trên máy. Với thiết bị do tổ chức quản lý, tuân theo chính sách của tổ chức. |
| Điện thoại mở ứng dụng cũ hoặc ứng dụng khác | Chọn nhầm thiết bị, module, build variant hoặc nhầm `applicationId`; bản mới chưa cài thành công. | Kiểm tra target, cấu hình chạy và nhãn thử nghiệm; đối chiếu `pm path`, sau đó Run lại đúng cấu hình. |
| Ứng dụng mở rồi thoát | Lỗi runtime, quyền chưa được cấp hoặc hành vi riêng của thiết bị. | Mở Logcat, tìm `AndroidRuntime`/`FATAL EXCEPTION`, đọc stack trace, sửa nguyên nhân và chạy lại. |
| Không thấy `FirstAppCheck` | Chọn nhầm thiết bị/quá trình, lọc log sai hoặc `onCreate` chưa được gọi lại. | Chọn đúng thiết bị, bỏ bộ lọc không liên quan, build/Run lại và quan sát log. |

Đặc biệt trên Windows, nếu điện thoại vẫn không xuất hiện sau khi đã đổi cáp và bật USB debugging, hãy kiểm tra driver USB của hãng điện thoại. Không cần gỡ cài đặt toàn bộ Android Studio hoặc xóa dữ liệu ứng dụng để giải quyết lỗi ADB thông thường.

## 9. Bài thực hành: chứng minh ứng dụng đầu tiên chạy trên điện thoại

**Tình huống:** bạn đã có một dự án Kotlin/Jetpack Compose chạy được trong Android Studio. Nhiệm vụ là xác nhận cùng dự án đó chạy đúng trên một điện thoại Android vật lý.

**Thực hiện:**

1. Bật USB debugging, nối cáp và ghi lại **model thiết bị** cùng trạng thái của `adb devices -l`.
2. Trong giao diện Compose, tạm hiển thị nhãn `TEST-01` tại một vị trí dễ nhận biết. Build và Run lên **điện thoại thật**.
3. Chụp lại hoặc mô tả màn hình có nhãn `TEST-01`; thực hiện ít nhất một thao tác chạm và ghi nhận ứng dụng phản hồi.
4. Tìm `applicationId` thực tế; dùng `adb shell pm path ...` để kiểm tra gói đã cài và `adb shell pidof ...` khi ứng dụng đang mở. Ghi rõ kết quả của từng lệnh.
5. Thêm log `FirstAppCheck` theo hướng dẫn, chạy lại ứng dụng và xác minh Logcat xuất hiện thông điệp tương ứng.
6. Ngắt kết nối USB sau khi đã xác minh. Nếu không tiếp tục phát triển trên máy này, tắt USB debugging hoặc thu hồi quyền ủy quyền cho máy tính không còn sử dụng.

**Mẫu ghi nhận kết quả:**

| Mục | Ghi nhận của bạn |
| --- | --- |
| Model và phiên bản Android | … |
| Sê-ri nhận diện thiết bị trong ADB | … (chỉ lưu trong phạm vi kiểm thử nội bộ nếu cần) |
| `applicationId` đang chạy | … |
| Trạng thái kết nối ADB | `device` / trạng thái khác: … |
| Đã thấy nhãn `TEST-01` trên thiết bị | Có / Chưa |
| Thao tác chạm phản hồi | Có / Chưa; thao tác: … |
| `pm path` trả về đường dẫn gói | Có / Chưa |
| `pidof` trả về PID khi ứng dụng mở | Có / Chưa; kết hợp kết quả Logcat: … |
| Có log `FirstAppCheck` | Có / Chưa |

### Tự kiểm tra kiến thức

1. `adb devices -l` báo `device` có đủ để kết luận ứng dụng đang chạy không? Vì sao?
2. Khi `adb devices` báo `unauthorized`, cần tương tác ở đâu và làm gì?
3. `pm path` trả về đường dẫn APK nhưng màn hình không có ứng dụng. Điều gì đã được xác minh và điều gì chưa?
4. Android Studio báo Run thành công nhưng không thấy nhãn `TEST-01` trên điện thoại. Bạn cần kiểm tra những yếu tố nào trước tiên?
5. Vì sao chỉ dùng PID mà không quan sát UI và Logcat có thể dẫn đến kết luận sai?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Chưa đủ: `device` chỉ xác nhận kết nối ADB với thiết bị. Còn cần xác nhận gói cài, tiến trình và hành vi giao diện.
2. Mở khóa điện thoại, tìm hộp thoại RSA *Allow USB debugging?* và chỉ cấp quyền cho máy tính đáng tin cậy.
3. Đã xác nhận gói tồn tại trên thiết bị, nhưng chưa biết gói có được khởi chạy hay có đang chạy thành công không.
4. Kiểm tra đã chọn đúng điện thoại, đúng module/build variant, đúng `applicationId`, build/cài đặt có thành công hay chưa và màn hình đang mở có phải màn hình mới không.
5. PID có thể tồn tại khi ứng dụng không hiển thị Activity mong đợi; ngược lại tiến trình có thể đã dừng. Cần kết hợp bằng chứng từ UI và Logcat tại cùng thời điểm.

</details>

**Hoàn thành bài thực hành** khi bạn chứng minh được cả bốn điều: thiết bị thật được ADB nhận diện, bản ứng dụng mới đã cài lên đúng thiết bị, màn hình tương tác được và Logcat xác nhận code của ứng dụng đã chạy. Đây là quy trình kiểm chứng cơ bản cần lặp lại khi bạn bổ sung trạng thái qua ViewModel, lưu dữ liệu với Room hoặc thử các tác vụ WorkManager trong những bài sau.
