# Cài Android Studio, SDK và công cụ cần cho dự án

**Chương:** Dự án đầu tiên  
**Học phần:** Phát triển ứng dụng Android (`ANDROID_APPLICATION_DEVELOPMENT`)  
**Trọng tâm:** Chuẩn bị môi trường để viết ứng dụng bằng **Kotlin** và **Jetpack Compose**, biên dịch, chạy, gỡ lỗi trên máy ảo hoặc thiết bị thật.

## 1. Sau bài học, bạn làm được gì?

Khi hoàn thành bài này, bạn có thể:

1. Phân biệt Android Studio, Android SDK, JDK, Gradle, Android Gradle Plugin (AGP), Android Emulator và ADB; biết thành phần nào thực sự cần cài.
2. Cài Android Studio, xác định vị trí Android SDK, tải SDK Platform và các công cụ phục vụ biên dịch, chạy ứng dụng.
3. Chuẩn bị **ít nhất một môi trường chạy**: Android Virtual Device (AVD) hoặc điện thoại Android thật.
4. Tạo một dự án **Empty Activity** dùng Kotlin và Jetpack Compose, đồng bộ Gradle, chạy thành công màn hình đầu tiên.
5. Tự kiểm tra cài đặt bằng giao diện Android Studio và một số lệnh cơ bản; tìm nguyên nhân của các lỗi thiết lập phổ biến.

Đây là điểm khởi đầu cho lộ trình xây dựng ứng dụng Android: tổ chức màn hình bằng Compose và ViewModel, quản lý luồng dữ liệu, lưu trữ với Room, đồng bộ khi mất mạng, xử lý tác vụ nền bằng WorkManager, kiểm thử, đo hiệu năng và phát hành qua Google Play. **Bài này chỉ thiết lập môi trường và chạy ứng dụng đầu tiên**; các thành phần kiến trúc và chức năng chuyên sâu sẽ được học ở những bước tiếp theo.

## 2. Hiểu bộ công cụ trước khi cài

Một ứng dụng Kotlin không thể chạy trực tiếp trên điện thoại chỉ vì tệp `.kt` đã được lưu. Mã nguồn phải được biên dịch, đóng gói, cài lên thiết bị rồi khởi chạy. Mỗi công cụ tham gia một phần của chuỗi đó.

| Thành phần | Vai trò | Khi nào cần? |
| --- | --- | --- |
| **Android Studio** | Môi trường phát triển tích hợp (IDE): soạn Kotlin/Compose, gợi ý mã, đồng bộ dự án, chạy và gỡ lỗi. | Công cụ chính trong bài. |
| **Android SDK Platform** | Bộ API và thư viện nền tảng Android cho một cấp API; dùng khi biên dịch với `compileSdk`. | Bắt buộc có ít nhất một phiên bản tương thích với dự án. |
| **SDK Build Tools** | Các công cụ xử lý tài nguyên, đóng gói và hỗ trợ ký sản phẩm. | Bắt buộc khi build; thường được Gradle/SDK Manager quản lý. |
| **SDK Platform Tools** | Chứa `adb` (Android Debug Bridge) để kết nối, cài ứng dụng, đọc log từ thiết bị. | Cần cho quy trình chạy và gỡ lỗi trên thiết bị. |
| **SDK Command-line Tools** | Chứa `sdkmanager`, `avdmanager` và các tiện ích quản lý SDK từ dòng lệnh. | Nên cài; hữu ích khi cần tự động hóa/khắc phục lỗi. |
| **Android Emulator + system image** | Giả lập một thiết bị Android có phiên bản hệ điều hành và cấu hình phần cứng xác định. | Cần nếu bạn chọn chạy trên máy ảo; không bắt buộc khi dùng điện thoại thật. |
| **JDK / JetBrains Runtime (JBR)** | Cung cấp môi trường Java để Android Studio và Gradle hoạt động; mã ứng dụng vẫn viết bằng Kotlin. | Android Studio đã cung cấp JBR phù hợp; thông thường không cần tự cài JDK riêng. |
| **Gradle + AGP** | Gradle điều phối build; AGP bổ sung nhiệm vụ biên dịch và đóng gói Android. Dự án thường có **Gradle Wrapper** để dùng đúng phiên bản Gradle. | Được cấu hình trong dự án do Android Studio tạo. |
| **Kotlin + Jetpack Compose** | Kotlin là ngôn ngữ chính; Compose là bộ công cụ xây dựng giao diện khai báo bằng các hàm `@Composable`. | Được thiết lập qua mẫu dự án Compose và cấu hình Gradle. |

Luồng thực hiện có thể hình dung như sau:

~~~text
Mã Kotlin + giao diện Compose + tài nguyên
                    |
                    v
      Gradle Wrapper + Android Gradle Plugin
                    |
             Android SDK / Build Tools
                    |
                    v
         Ứng dụng debug (APK)
                    |
            ADB: cài và khởi chạy
                    |
          +---------+----------+
          |                    |
      Android Emulator     Điện thoại thật
~~~

**Phân biệt hai khái niệm dễ nhầm:**

- **SDK** là bộ công cụ và API phục vụ phát triển **Android**; **JDK** là bộ công cụ Java cần cho tiến trình build. Cài JDK không thay thế được Android SDK.
- **Android Studio** là trình biên tập và điều phối công việc; **Gradle** thực hiện quá trình build. Một lần nhấn **Run** thường bao gồm đồng bộ nếu cần, biên dịch, cài ứng dụng và khởi chạy.

## 3. Chuẩn bị máy tính và kết nối

### 3.1. Kiểm tra phần cứng và hệ điều hành

Trước khi tải bộ cài, hãy kiểm tra [yêu cầu hệ thống chính thức](https://developer.android.com/studio/install) cho phiên bản Android Studio đang cung cấp. Theo hướng dẫn của Android Developers được tham khảo vào tháng 12/2026, yêu cầu phổ biến cho **Windows, macOS và Linux** gồm:

| Tài nguyên | Chỉ chạy Android Studio | Dùng Android Studio cùng Emulator |
| --- | --- | --- |
| RAM tối thiểu | **8 GB** | **16 GB** |
| Dung lượng đĩa trống tối thiểu | **8 GB** | **16 GB** |
| Mức khuyến nghị để làm việc thoải mái | \- | Khoảng **32 GB RAM** và SSD có **32 GB trống trở lên** |

Đây là ngưỡng tham khảo của phiên bản tài liệu tại thời điểm viết, không phải cấu hình cố định cho mọi bản phát hành. Dự án lớn hoặc nhiều máy ảo cần thêm RAM và dung lượng. Máy 8 GB RAM vẫn có thể học bằng **thiết bị Android thật**, giảm tải so với mở Emulator.

Yêu cầu hệ điều hành đáng chú ý:

- **Windows:** Windows 10 64-bit trở lên theo yêu cầu được công bố; dùng bộ cài phù hợp với kiến trúc máy. Tại thời điểm tham khảo, Windows dùng CPU ARM chưa được Android Studio hỗ trợ chính thức.
- **macOS:** macOS 12 trở lên theo tài liệu được tham khảo; kiểm tra đúng bản dành cho Apple Silicon hoặc Intel khi tải.
- **Linux:** bản phân phối 64-bit có thư viện hệ thống phù hợp; một số hệ thống cần cài thêm gói phụ thuộc theo hướng dẫn chính thức.
- Nếu muốn chạy **Emulator**, CPU và hệ điều hành phải hỗ trợ tăng tốc ảo hóa. Trên Windows thường là **Windows Hypervisor Platform (WHPX)**; trên macOS là **Hypervisor.Framework**; trên Linux là **KVM**.

Bạn cũng cần quyền cài ứng dụng vào máy, mạng Internet đủ ổn định để tải SDK/Gradle và dung lượng đĩa còn trống. Chuẩn bị sẵn một **thư mục dự án dễ tìm**, ví dụ `AndroidProjects/HelloAndroidLab`; tránh để bài tập trong thư mục hệ thống bị giới hạn quyền ghi.

### 3.2. Chọn cách chạy ứng dụng

| Cách thử nghiệm | Ưu điểm | Giới hạn và lưu ý |
| --- | --- | --- |
| **Emulator** | Thử nhiều phiên bản Android, kích thước màn hình, cấu hình và tình huống mạng; dễ tạo lại máy ảo. | Tiêu tốn RAM, CPU, dung lượng; cần ảo hóa hoạt động tốt. |
| **Thiết bị Android thật** | Cảm nhận tốc độ, cảm ứng, mạng và hành vi phần cứng thực tế; phù hợp máy tính cấu hình thấp. | Cần kết nối và cho phép gỡ lỗi; không dễ thay đổi phiên bản Android. |

Chỉ cần **một trong hai** cách để hoàn thành bài, nhưng khi phát triển sản phẩm thật nên kiểm thử cả hai. Tài khoản Google Play Console và khóa ký bản phát hành **chưa cần** ở bước này.

## 4. Cài đặt Android Studio

### Bước 1: Tải bộ cài chính thức

Mở **https://developer.android.com/studio**, chọn **bản Stable** được trang giới thiệu và tải đúng bộ cài cho hệ điều hành. Không cần cài bản Preview/Canary để học dự án đầu tiên; những bản này chủ yếu phục vụ thử tính năng mới và có thể thay đổi cách thiết lập.

### Bước 2: Cài theo hệ điều hành

**Windows**

1. Mở tệp cài đặt `.exe` đã tải.
2. Làm theo trình cài đặt và giữ các thành phần Android Studio/SDK được đề xuất.
3. Khởi động Android Studio từ Start Menu.

**macOS**

1. Mở tệp `.dmg` của Android Studio.
2. Kéo ứng dụng vào **Applications**, sau đó mở Android Studio.
3. Xác nhận các quyền do macOS yêu cầu đối với ứng dụng tải từ Internet theo cơ chế thông thường.

**Linux**

1. Giải nén gói `.tar.gz` vào một thư mục cài ứng dụng thích hợp.
2. Khởi chạy `studio` trong thư mục `android-studio/bin`.
3. Nếu máy báo thiếu thư viện hệ thống, dùng đúng hướng dẫn của bản phân phối và [trang cài đặt chính thức](https://developer.android.com/studio/install) trước khi mở lại.

### Bước 3: Hoàn thành Setup Wizard

Lần khởi động đầu, Android Studio có thể hỏi có nhập cấu hình cũ hay không. Với máy mới cài, hãy chọn thiết lập mặc định; sau đó:

1. Chọn **Standard** nếu không có yêu cầu SDK đặc biệt, hoặc **Custom** nếu cần tự chọn vị trí/cấu hình.
2. Xem danh sách SDK, công cụ và dung lượng cần tải.
3. Chấp nhận các điều khoản giấy phép phù hợp, nhấn tải/cài đặt, đợi đến khi trình cài đặt báo hoàn tất.
4. Ở màn hình chào mừng, mở **More Actions > SDK Manager**, hoặc khi đã mở dự án dùng **Tools > SDK Manager**.
5. Ghi lại giá trị **Android SDK Location** để dùng khi khắc phục sự cố. Đây là **đường dẫn SDK thực tế trên máy bạn**, không phải vị trí thư mục chứa dự án.

Ví dụ vị trí mặc định thường gặp (chỉ để tham khảo, máy bạn có thể khác):

~~~text
Windows: C:\Users\<ten-nguoi-dung>\AppData\Local\Android\Sdk
macOS:   ~/Library/Android/sdk
Linux:   ~/Android/Sdk
~~~

Nếu Setup Wizard đã cài SDK, **không cần tải lại** các gói giống nhau; hãy dùng SDK Manager để kiểm tra và bổ sung thành phần còn thiếu.

## 5. Thiết lập Android SDK bằng SDK Manager

Trong Android Studio, mở **Tools > SDK Manager**. Hai thẻ cần chú ý là **SDK Platforms** (nền tảng để biên dịch và system image) và **SDK Tools** (công cụ build, kết nối, mô phỏng).

### 5.1. Thẻ SDK Platforms

1. Chọn **một phiên bản Android SDK Platform ổn định** mà mẫu dự án sẽ sử dụng. Với dự án mới, ưu tiên nền tảng ổn định gần nhất được Android Studio đề xuất.
2. Nếu định dùng máy ảo, cài **system image** phù hợp trong lúc tạo AVD hoặc từ danh sách chi tiết nền tảng. Máy dùng Intel/AMD thường dùng ảnh `x86_64`; máy Apple Silicon thường dùng ảnh `arm64` có hỗ trợ.
3. Nhấn **Apply** rồi xác nhận tải và giấy phép.

Không cần tải **tất cả** phiên bản Android hay mọi system image. Một SDK Platform đủ để bắt đầu biên dịch; các phiên bản khác chỉ thêm khi bài tập hoặc thiết bị kiểm thử yêu cầu.

Ba mức phiên bản Android trong dự án thường được nhìn thấy ở cấu hình Gradle:

| Trường | Ý nghĩa | Ví dụ diễn giải |
| --- | --- | --- |
| `compileSdk` | Phiên bản API Android dùng để **biên dịch** mã. | Có thể dùng API mới lúc biên dịch, nhưng vẫn cần kiểm tra khả năng chạy trên máy cũ. |
| `minSdk` | Cấp API **thấp nhất** ứng dụng cho phép cài đặt. | Nếu máy có API thấp hơn `minSdk`, hệ thống từ chối cài. |
| `targetSdk` | Cấp API ứng dụng **nhắm tới** để nhận các chính sách và hành vi tương ứng của hệ điều hành. | Không đồng nghĩa với `minSdk` hoặc bản SDK phải cài trên điện thoại. |

Ví dụ, đặt `minSdk = 26` cho bài thực hành nghĩa là ứng dụng yêu cầu Android 8.0 (API 26) trở lên; đây là **lựa chọn của dự án mẫu**, không phải mức tối thiểu bắt buộc của Jetpack Compose. Compose hỗ trợ từ API 21 theo hướng dẫn tạo dự án chính thức. Với dự án thực tế, chọn `minSdk` từ nhu cầu người dùng và các thư viện liên quan.

### 5.2. Thẻ SDK Tools

Đánh dấu hoặc xác nhận đã cài các gói sau:

- **Android SDK Build-Tools:** bộ công cụ build.
- **Android SDK Platform-Tools:** trong đó có `adb`.
- **Android SDK Command-line Tools (latest):** trong đó có `sdkmanager`.
- **Android Emulator:** khi dự định dùng máy ảo.

Trên Windows, **Google USB Driver** chỉ hữu ích với những thiết bị Google cần trình điều khiển này; thiết bị hãng khác có thể cần **OEM USB driver** tương ứng. Không phải máy nào cũng cần cài thêm driver.

Nhấn **Apply > OK**, theo dõi quá trình cài và chấp nhận giấy phép. Về sau bạn có thể quay lại SDK Manager để bổ sung SDK hoặc cập nhật công cụ, không cần cài lại toàn bộ Android Studio.

### 5.3. Kiểm tra SDK đã sẵn sàng

Kết quả cần nhìn thấy:

- Mục **Android SDK Location** trỏ đến thư mục có tồn tại.
- Thẻ **SDK Platforms** có ít nhất một Android SDK Platform được đánh dấu **Installed**.
- Thẻ **SDK Tools** có Build-Tools, Platform-Tools, Command-line Tools; có thêm Emulator nếu bạn dùng AVD.
- Android Studio không còn thông báo thiếu giấy phép hoặc thành phần SDK cần thiết cho mẫu dự án.

Người mới **không bắt buộc đặt biến môi trường** để dùng nút **Run** trong Android Studio. Chỉ cần cấu hình thêm `ANDROID_HOME` hoặc `PATH` nếu muốn dùng `adb`, `sdkmanager` từ terminal độc lập.

## 6. Chuẩn bị máy Android để chạy ứng dụng

### Phương án A: Tạo Android Virtual Device (AVD)

**AVD** là cấu hình của một máy Android ảo; **Emulator** là phần mềm thực thi cấu hình đó. Để tạo:

1. Mở **Tools > Device Manager** (ở một số bố cục, có thể mở từ **View > Tool Windows > Device Manager**).
2. Chọn **Create Device** trong thẻ thiết bị ảo.
3. Chọn một mẫu điện thoại phổ biến, chẳng hạn thiết bị dòng Pixel với cấu hình mặc định; nhấn **Next**.
4. Chọn **system image ổn định** có kiến trúc tương thích máy tính. Nếu chưa tải, nhấn biểu tượng tải về và chấp nhận giấy phép.
5. Xem tên AVD, phiên bản Android, cấu hình bộ nhớ/đồ họa; giữ thiết lập mặc định khi chưa có lý do điều chỉnh; chọn **Finish**.
6. Nhấn nút **Launch** cạnh AVD. Chờ Android khởi động đến màn hình chính; chọn AVD đó trong danh sách thiết bị chạy của Android Studio.

Nếu máy ảo rất chậm hoặc không khởi động:

- Trên **Windows**, kiểm tra tùy chọn ảo hóa Intel VT-x/AMD-V trong BIOS/UEFI và tính năng **Windows Hypervisor Platform** trong Windows Features.
- Trên **Linux**, kiểm tra KVM đã được cài và tài khoản có quyền sử dụng.
- Trên **macOS**, kiểm tra system image phù hợp kiến trúc bộ xử lý và khả năng tăng tốc hệ thống.
- Tránh mở nhiều AVD cùng lúc trên máy ít RAM; cân nhắc một điện thoại thật để thực hành.

Cách kiểm tra khả năng tăng tốc ở terminal, khi đã biết chính xác thư mục SDK:

~~~text
<thu-muc-SDK>/emulator/emulator -accel-check
~~~

Trên Windows, tệp thực thi tương ứng là `emulator.exe`. Kết quả phải cho biết bộ tăng tốc khả dụng; nếu báo không khả dụng, xem [hướng dẫn cấu hình tăng tốc Emulator](https://developer.android.com/studio/run/emulator-acceleration). Không nên cài theo các hướng dẫn cũ yêu cầu **Intel HAXM** khi tài liệu mới của Android Studio đã khuyến nghị cơ chế tăng tốc theo hệ điều hành.

### Phương án B: Dùng điện thoại Android thật

1. Trên điện thoại, vào **Settings > About phone**, chạm nhiều lần vào **Build number** đến khi hệ thống bật **Developer options** (đường dẫn có thể khác theo hãng).
2. Vào **Developer options**, bật **USB debugging**.
3. Kết nối điện thoại với máy tính qua cáp **có hỗ trợ truyền dữ liệu**; chọn chế độ truyền dữ liệu nếu thiết bị yêu cầu.
4. Khi điện thoại hỏi **Allow USB debugging?**, chỉ cho phép đối với máy tính bạn tin cậy.
5. Trong Android Studio, kiểm tra điện thoại xuất hiện trong danh sách thiết bị chạy. Trên Windows, cài driver OEM nếu hệ điều hành chưa nhận kết nối ADB.

Bạn cũng có thể dùng **Wireless debugging** với thiết bị Android 11 trở lên: máy tính và điện thoại kết nối cùng mạng, bật Wireless debugging và thực hiện ghép đôi từ Android Studio. Với lần đầu học, USB thường đơn giản hơn.

**Lưu ý bảo mật:** Chỉ bật debugging khi thực sự cần; không chấp nhận yêu cầu tin cậy từ máy tính lạ. Khi không sử dụng, có thể tắt debugging hoặc thu hồi quyền đã cấp.

## 7. Tạo dự án Kotlin và Jetpack Compose đầu tiên

### 7.1. Tạo dự án từ mẫu

1. Ở màn hình chào mừng Android Studio, chọn **New Project**; nếu đang mở một dự án, chọn **File > New > New Project**.
2. Trong nhóm **Phone and Tablet**, chọn mẫu **Empty Activity** dành cho **Jetpack Compose** (không chọn mẫu giao diện Views/XML nếu mục tiêu là Compose).
3. Điền thông tin ví dụ:

   | Trường | Giá trị đề xuất |
   | --- | --- |
   | Name | `HelloAndroidLab` |
   | Package name | `com.example.helloandroidlab` |
   | Save location | Thư mục cá nhân `AndroidProjects/HelloAndroidLab` |
   | Language | **Kotlin** |
   | Minimum SDK | **API 26** để thực hành minh họa; điều chỉnh theo yêu cầu dự án |
   | Build configuration language | **Kotlin DSL**, nếu trình tạo dự án có tùy chọn này |

4. Nhấn **Finish**. Đợi Android Studio tạo cấu trúc dự án, tải phụ thuộc (nếu thiếu) và chạy **Gradle Sync** thành công.

Tên màn hình và một số tùy chọn có thể thay đổi theo phiên bản IDE; điều kiện quan trọng là **dự án Kotlin với Compose đã được cấu hình sẵn**. Compose không yêu cầu chuyển sang Java hoặc tự viết một giao diện XML.

### 7.2. Nhận diện các tệp nền tảng

Trong chế độ xem **Project**, cấu trúc thường tương tự:

~~~text
HelloAndroidLab/
├── app/
│   ├── src/main/
│   │   ├── AndroidManifest.xml       # Khai báo ứng dụng và Activity
│   │   └── java/com/example/helloandroidlab/
│   │       └── MainActivity.kt       # Điểm vào giao diện Compose
│   └── build.gradle.kts              # Cấu hình build của module app
├── gradle/
│   └── wrapper/                      # Cấu hình Gradle Wrapper
├── gradlew                           # Lệnh build cho macOS/Linux
├── gradlew.bat                       # Lệnh build cho Windows
├── settings.gradle.kts               # Các module và kho phụ thuộc
└── build.gradle.kts                  # Cấu hình build cấp dự án
~~~

Ở các phiên bản plugin khác nhau, cách tổ chức tệp hoặc tên package có thể khác. Thư mục `.gradle/`, `build/`, đường dẫn SDK trong `local.properties` và cache là những phần **do công cụ tạo ra**; không cần chép thủ công giữa các máy. Đặc biệt, không đưa `local.properties`, mật khẩu hoặc khóa ký ứng dụng lên kho mã nguồn.

**Gradle Sync** là bước Gradle đọc cấu hình, xác định plugin, thư viện và SDK cần thiết. Nó khác với **Build**, là bước thực sự biên dịch và đóng gói chương trình.

### 7.3. Hiển thị giao diện đầu tiên

Mẫu **Empty Activity** đã có một `MainActivity.kt` dùng Compose. Bạn có thể giữ mẫu mặc định và chạy ngay; để quan sát rõ hơn, thay nội dung của `MainActivity.kt` bằng ví dụ sau (nếu chọn package khác, hãy sửa dòng `package` cho trùng với dự án):

```kotlin
package com.example.helloandroidlab

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    WelcomeMessage()
                }
            }
        }
    }
}

@Composable
private fun WelcomeMessage() {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.Center
    ) {
        Text(
            text = "Xin chào Android!",
            style = MaterialTheme.typography.headlineMedium
        )
        Text(text = "Ứng dụng Kotlin và Jetpack Compose đã sẵn sàng.")
    }
}

@Preview(showBackground = true)
@Composable
private fun WelcomePreview() {
    MaterialTheme {
        WelcomeMessage()
    }
}
```

Điểm cần hiểu ở ví dụ:

- **`ComponentActivity`** là Activity Android chứa màn hình.
- **`setContent { ... }`** đưa giao diện Compose vào Activity; thay thế thao tác nạp layout XML theo cách truyền thống.
- **`@Composable`** đánh dấu một hàm mô tả giao diện.
- **`Column`** xếp nội dung theo chiều dọc; **`Modifier`** kiểm soát kích thước và khoảng cách.
- **`@Preview`** hỗ trợ xem trước giao diện ngay trong Android Studio. Preview có thể cần đồng bộ Gradle và render sau lần build đầu.

Ví dụ sử dụng **Material 3** và thư viện Compose do mẫu dự án Compose hiện hành thiết lập. Nếu dự án của bạn không có các dependency này, hãy kiểm tra lại mẫu tạo dự án và trạng thái Gradle Sync trước khi tự thêm phiên bản thư viện.

### 7.4. Chạy ứng dụng

1. Chọn AVD đang chạy hoặc điện thoại thật trong danh sách thiết bị.
2. Chọn cấu hình chạy **app**.
3. Nhấn nút **Run** (biểu tượng tam giác) hoặc dùng menu **Run > Run 'app'**.
4. Theo dõi cửa sổ **Build** đến khi build thành công, sau đó kiểm tra màn hình thiết bị.

**Kết quả mong đợi:** ứng dụng mở ra và hiển thị hai dòng:

> **Xin chào Android!**  
> Ứng dụng Kotlin và Jetpack Compose đã sẵn sàng.

Thử đổi nội dung `Text` thứ hai, nhấn **Run** lại và quan sát thay đổi. Đây là dấu hiệu dễ kiểm tra nhất rằng môi trường soạn thảo, build, cài đặt và thực thi đã nối với nhau.

## 8. Kiểm tra bằng terminal (không bắt buộc nhưng nên biết)

Android Studio có terminal tích hợp. Các lệnh bên dưới giúp xác minh lỗi thuộc SDK/ADB hay thuộc mã nguồn.

### 8.1. Xem thiết bị đang kết nối

Nếu đã khai báo `ANDROID_HOME` và thêm `platform-tools` vào `PATH`, chạy:

```sh
adb devices
```

Nếu chưa thiết lập biến môi trường, hãy chạy **đúng tệp `adb` trong Android SDK Location**. Ví dụ PowerShell trên Windows với SDK mặc định:

```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" devices
```

Ví dụ macOS khi dùng SDK mặc định:

```sh
"$HOME/Library/Android/sdk/platform-tools/adb" devices
```

Ví dụ Linux khi dùng SDK mặc định:

```sh
"$HOME/Android/Sdk/platform-tools/adb" devices
```

Một kết quả hợp lệ có dạng:

```text
List of devices attached
emulator-5554    device
```

Tên và số hiệu thiết bị thay đổi theo môi trường. Trạng thái **`device`** cho biết ADB đã nhận và được cấp quyền. **`unauthorized`** thường do điện thoại chưa xác nhận hộp thoại cấp quyền; danh sách trống cho biết chưa thấy thiết bị.

### 8.2. Build bằng Gradle Wrapper

Tại thư mục **gốc dự án**, có thể chạy:

**Windows (PowerShell):**

```powershell
.\gradlew.bat assembleDebug
```

**macOS / Linux:**

```sh
./gradlew assembleDebug
```

Lệnh biên dịch bản debug và thường tạo APK trong thư mục tương tự `app/build/outputs/apk/debug/`. Nếu nhận **`BUILD SUCCESSFUL`**, các bước biên dịch/đóng gói đã thành công; nó **chưa chứng minh** ứng dụng chạy được trên mọi thiết bị. Muốn kiểm tra giao diện, vẫn phải chạy trên AVD hoặc máy thật.

Không bắt buộc cài Gradle toàn cục: sử dụng **Gradle Wrapper** có trong dự án sẽ nhất quán hơn giữa máy phát triển và môi trường CI.

### 8.3. Khi nào cần thiết lập JDK?

Android Studio mang theo **JetBrains Runtime (JBR)** và thường dùng cấu hình JDK phù hợp. **Không nên tải ngẫu nhiên nhiều JDK** hoặc sửa `JAVA_HOME` ngay khi gặp lỗi Sync.

Nếu xuất hiện thông báo kiểu **Android Gradle plugin requires Java ...**, hãy:

1. Xem phiên bản AGP thực tế trong dự án và yêu cầu JDK của phiên bản đó.
2. Kiểm tra **Settings > Build, Execution, Deployment > Build Tools > Gradle** và mục cấu hình Gradle JDK / Gradle Daemon JVM.
3. Khi chạy Gradle trong terminal, kiểm tra thêm JDK mà `JAVA_HOME` hoặc `PATH` đang trỏ đến.
4. Chọn JDK tương thích với AGP và Gradle, sau đó Sync/Build lại.

JDK chạy Gradle và mức hỗ trợ Java trên thiết bị Android là **hai vấn đề khác nhau**. Cấu hình ngôn ngữ Java/Kotlin trong dự án không đồng nghĩa điện thoại phải cài JDK.

## 9. Cách xử lý lỗi khi thiết lập

Khi gặp lỗi, đọc **thông báo đầu tiên có nguyên nhân cụ thể** trong **Build Output**, **Sync** hoặc **Logcat**; tránh chỉ dựa vào dòng cuối “Build failed”. Bảng dưới đây là các tình huống thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| **SDK location not found** | Chưa có SDK, sai vị trí hoặc cấu hình đường dẫn bị lệch. | Mở SDK Manager, kiểm tra **Android SDK Location**; để Android Studio nhận đúng thư mục SDK. |
| **Failed to find Platform SDK / missing Build Tools** | Dự án đòi gói SDK chưa được tải. | Xác định `compileSdk` hoặc gói được báo thiếu, cài đúng SDK Platform / Build Tools trong SDK Manager; Sync lại. |
| **License for package ... not accepted** | Chưa chấp nhận giấy phép của SDK package. | Mở SDK Manager để xác nhận license; với môi trường dòng lệnh có thể dùng `sdkmanager --licenses` từ Command-line Tools. |
| **Gradle Sync failed / Could not resolve dependency** | Mạng, proxy, kho phụ thuộc hoặc cấu hình Gradle. | Kiểm tra Internet/proxy, Google Maven/Maven Central, trạng thái **Gradle Offline** và lỗi chi tiết; thử Sync sau khi xử lý kết nối. |
| **Android Gradle plugin requires Java ...** | JDK chạy Gradle không đáp ứng AGP. | Kiểm tra Gradle JDK / Daemon JVM và `JAVA_HOME` như mục 8.3; chọn bản phù hợp. |
| **Không có thiết bị để Run** | AVD chưa khởi động, cáp không truyền dữ liệu, thiếu driver hoặc chưa cấp quyền ADB. | Khởi động AVD; với máy thật kiểm tra USB debugging, driver và `adb devices`. |
| **`adb devices` hiển thị `unauthorized`** | Chưa cấp quyền debug từ điện thoại. | Mở khóa điện thoại, chấp nhận hộp thoại RSA; nếu cần rút cáp cắm lại và thu hồi/cấp lại quyền debug. |
| **AVD đen màn hình, quá chậm hoặc không boot** | Thiếu hỗ trợ ảo hóa, image không hợp kiến trúc, thiếu RAM/đĩa hoặc vấn đề đồ họa. | Kiểm tra WHPX/KVM/Hypervisor.Framework, chọn image đúng CPU; cân nhắc **Cold Boot**, **Wipe Data** (làm mất dữ liệu AVD) hoặc dùng máy thật. |
| **Unresolved reference: compose / material3** | Mẫu dự án hoặc phụ thuộc Compose thiếu, Sync chưa hoàn tất. | Xác nhận đã chọn Empty Activity hỗ trợ Compose; đợi Sync và kiểm tra lỗi dependency trước khi chỉnh mã. |
| **INSTALL_FAILED_OLDER_SDK** | Thiết bị có API thấp hơn `minSdk`. | Chọn AVD/điện thoại có phiên bản Android phù hợp hoặc đánh giá lại mức `minSdk` cần hỗ trợ. |
| **Build thành công nhưng không thấy màn hình mới** | Chạy nhầm cấu hình/device, Activity không được mở hoặc app cũ còn tồn tại. | Kiểm tra Run configuration **app**, tên ứng dụng trên thiết bị và lỗi trong **Run/Logcat**; chạy lại đúng thiết bị. |

**Hai lưu ý giúp tiết kiệm thời gian:**

1. Lần Sync/Build đầu thường lâu hơn các lần sau vì phải tải plugin, dependency và tạo cache. Không nên kết luận cấu hình hỏng chỉ vì quá trình tải đang diễn ra; hãy chờ trạng thái hoàn thành hoặc đọc thông báo lỗi cụ thể.
2. **Chạy `./gradlew --offline`** chỉ thích hợp khi các dependency cần thiết **đã được lưu trong cache**. Nó không tự cung cấp SDK hay dependency chưa tải và cũng không liên quan đến chức năng đồng bộ dữ liệu offline của ứng dụng Android (chủ đề học sau).

## 10. Bài thực hành: Xác nhận môi trường sẵn sàng

**Tình huống:** Bạn chuẩn bị máy phát triển để bắt đầu một ứng dụng Android bằng Kotlin và Jetpack Compose. Bạn cần chứng minh rằng các công cụ cốt lõi đã hoạt động trước khi triển khai ViewModel, Room hoặc WorkManager.

**Yêu cầu thực hiện:**

1. Xác định hệ điều hành, dung lượng RAM và dung lượng đĩa trống; quyết định dùng AVD hay điện thoại thật.
2. Cài Android Studio bản Stable, kiểm tra có ít nhất một SDK Platform cùng các SDK Tools cơ bản.
3. Tạo dự án **HelloAndroidLab** bằng mẫu **Empty Activity** hỗ trợ Compose.
4. Đưa màn hình ví dụ ở mục 7.3 vào ứng dụng, Sync và chạy trên thiết bị đã chọn.
5. Thay dòng chữ thứ hai thành **"Môi trường Android của tôi hoạt động tốt."**, build và chạy lại.
6. Ghi lại bằng chứng: ảnh chụp màn hình ứng dụng, phiên bản API của thiết bị thử nghiệm, kết quả Build và trạng thái thiết bị trong `adb devices` nếu đã kiểm tra bằng terminal.

**Tiêu chí hoàn thành (tự đối chiếu):**

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Android Studio và SDK | Mở được IDE, SDK Manager nhận các thành phần đã cài. |
| Dự án Kotlin/Compose | Dự án tạo thành công; mở `MainActivity.kt` có cấu trúc `setContent` và `@Composable`. |
| Gradle | Sync không có lỗi; build debug hoàn tất thành công. |
| Thiết bị | Có ít nhất một AVD hoặc điện thoại thật được Android Studio nhận. |
| Kết quả chạy | Màn hình hiển thị chữ do bạn thay đổi, không bị thoát bất thường. |
| Khả năng giải thích | Bạn nói được khác biệt giữa SDK, JDK, Gradle và Emulator/ADB. |

Nếu một tiêu chí chưa đạt, hãy dùng bảng xử lý lỗi ở mục 9 để tìm đúng bước cần khắc phục. **Không cần** tạo ViewModel, cơ sở dữ liệu Room, worker nền hay tệp ký Google Play cho bài thực hành này.

## 11. Câu hỏi tự kiểm tra

**1. Đã cài Android Studio, vì sao vẫn cần Android SDK?**  
Vì IDE chỉ cung cấp môi trường làm việc; SDK mang API, công cụ build và công cụ thiết bị để tạo/chạy ứng dụng Android.

**2. Có nhất thiết phải cài JDK riêng và Gradle toàn cục không?**  
Thông thường không. Android Studio cung cấp JBR; dự án có Gradle Wrapper. Chỉ thay cấu hình JDK khi phiên bản AGP/Gradle yêu cầu.

**3. Máy tính yếu không chạy được Emulator thì có học Compose được không?**  
Có. Kết nối điện thoại Android thật, bật USB debugging và chạy ứng dụng trực tiếp trên thiết bị tương thích.

**4. `compileSdk` khác `minSdk` ở điểm nào?**  
`compileSdk` xác định bộ API khi biên dịch; `minSdk` xác định mức API thấp nhất ứng dụng cho phép cài. Chúng không bắt buộc bằng nhau.

**5. Gradle Sync thành công đã đủ để khẳng định ứng dụng chạy đúng chưa?**  
Chưa. Cần Build, cài và mở ứng dụng trên thiết bị hoặc Emulator, sau đó kiểm tra giao diện và lỗi thực thi.

**6. Vì sao lần đầu cần Internet nhưng không phải lần build nào cũng phải tải lại toàn bộ?**  
Gradle và SDK Manager tải các gói còn thiếu, lưu cache và dùng lại về sau. Khi dependency, plugin hoặc SDK thay đổi, hệ thống có thể cần kết nối để lấy các gói mới.

## 12. Tài liệu chính thức để tra cứu

Các giao diện cài đặt, tên phiên bản và yêu cầu hệ thống có thể thay đổi. Khi khác biệt với ảnh minh họa hoặc thao tác trong bài, ưu tiên tài liệu Android Developers tại thời điểm bạn cài:

- [Install Android Studio](https://developer.android.com/studio/install) — yêu cầu hệ thống và cài đặt trên Windows, macOS, Linux.
- [Update the IDE and SDK tools](https://developer.android.com/studio/intro/update) — SDK Manager, SDK Platforms, SDK Tools, giấy phép và cập nhật.
- [Quick start: Jetpack Compose](https://developer.android.com/develop/ui/compose/setup) — tạo mẫu Empty Activity với Kotlin/Compose.
- [Create and manage virtual devices](https://developer.android.com/studio/run/managing-avds) — tạo và quản lý AVD.
- [Configure hardware acceleration for the Android Emulator](https://developer.android.com/studio/run/emulator-acceleration) — tăng tốc theo hệ điều hành.
- [Run apps on a hardware device](https://developer.android.com/studio/run/device) — USB debugging, driver và kết nối Wi-Fi.
- [Java versions in Android builds](https://developer.android.com/build/jdks) — chọn JDK/JBR tương thích với Gradle và AGP.
- [Android SDK command-line tools](https://developer.android.com/tools) — vai trò của `adb`, `sdkmanager` và các gói SDK.

**Hoàn thành bài:** Bạn có một dự án Compose chạy được, một thiết bị kiểm thử hoạt động và biết nơi kiểm tra SDK/Gradle khi gặp lỗi. Đó là môi trường nền để bắt đầu phát triển những màn hình và luồng dữ liệu Android ở các bài tiếp theo.
