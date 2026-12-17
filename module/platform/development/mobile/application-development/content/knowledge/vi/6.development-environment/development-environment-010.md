# Kiểm tra một ứng dụng mẫu chạy được trên cả thiết bị ảo và thật

> **Chương:** Môi trường phát triển  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá thời điểm nên chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Android Emulator**, **iOS Simulator** và thiết bị Android/iPhone thật; giải thích những gì mỗi môi trường có thể và không thể chứng minh.
2. Chuẩn bị công cụ và kết nối thiết bị, chạy một ứng dụng mẫu có thể tương tác trên máy ảo và thiết bị thật của từng hệ điều hành.
3. Kiểm tra riêng các bước **build → cài đặt → khởi chạy → thao tác → theo dõi log → ghi nhận kết quả**.
4. Sử dụng Android Studio, **ADB**, Xcode và các công cụ tương ứng để xử lý lỗi kết nối, cấu hình SDK, signing, cấp quyền và vấn đề mạng.
5. Lập checklist kiểm tra ứng dụng trên nhiều cấu hình, đặc biệt là vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và trải nghiệm cảm ứng.
6. Viết bằng chứng kiểm thử có thể tái lập thay vì chỉ báo cáo “chạy trên máy em”.

## 1. “Chạy được” là một tiêu chí có thể kiểm chứng

Trong giai đoạn dựng môi trường phát triển, nhóm thường cần một **smoke test**: kiểm tra rằng công cụ, SDK, bản build, trình giả lập và thiết bị vật lý đã kết nối đúng để ứng dụng cơ bản hoạt động.

Một ứng dụng “chạy được” trong phạm vi bài này phải vượt qua chuỗi kiểm tra:

1. **Build thành công:** công cụ tạo được gói ứng dụng phù hợp với nền tảng và cấu hình đã chọn.
2. **Cài đặt thành công:** ứng dụng xuất hiện trên thiết bị hoặc simulator/emulator mục tiêu.
3. **Khởi chạy thành công:** màn hình mẫu hiển thị, không crash ngay khi mở.
4. **Tương tác thành công:** nhập chữ, chạm nút và quan sát trạng thái thay đổi đúng.
5. **Quay lại ứng dụng:** thử chuyển sang ứng dụng khác rồi mở lại, theo dõi hành vi phù hợp với cách lưu state của mẫu.
6. **Có bằng chứng:** lưu thiết bị/OS, cấu hình build, kết quả thực tế và log khi phát sinh lỗi.

**Build thành công không đồng nghĩa chạy thành công.** Cũng không thể kết luận một app sẵn sàng phát hành chỉ vì đã mở được trên emulator.

### Phạm vi tối thiểu và phạm vi mở rộng

| Cấp kiểm tra | Cần chứng minh | Ví dụ |
|---|---|---|
| **Môi trường** | SDK, công cụ build và thiết bị đích sử dụng được | Android Studio nhận emulator; Xcode nhận simulator |
| **Smoke test** | Cài, mở, nhìn thấy UI, nhập liệu, nhấn nút | Màn hình “Device Check” hoạt động |
| **Khả năng thích ứng** | Bố cục và thao tác không hỏng khi điều kiện đổi | Xoay màn hình, bàn phím xuất hiện, phóng to chữ |
| **Tích hợp thiết bị** | Quyền và phần cứng làm việc đúng theo API | Camera, vị trí, thông báo |
| **Ứng dụng thực tế** | Dữ liệu, trạng thái và tác vụ nền đúng | Lưu phiếu offline, retry đồng bộ, khôi phục tiến trình |
| **Trước phát hành** | Bản release/signing/khả năng nâng cấp phù hợp | Thử build phát hành, kiểm thử trên nhóm máy mục tiêu |

Bài này thực hiện **smoke test có hướng dẫn**, sau đó cung cấp một ma trận để mở rộng sang ứng dụng nghiệp vụ. Không nên gán mức đạt của smoke test cho những cấp chưa kiểm tra.

## 2. Hiểu bốn môi trường kiểm tra

| Môi trường | Phần mềm/hạ tầng cần có | Giá trị lớn nhất | Giới hạn chính |
|---|---|---|---|
| **Android Emulator** | Android SDK, Android Studio, AVD, system image, máy tính đủ tài nguyên | Kiểm thử nhanh nhiều phiên bản Android, cỡ màn hình, điều kiện mô phỏng | Phần cứng, nhiệt, camera/cảm biến và hiệu năng không hoàn toàn giống máy thật |
| **Android thật** | Điện thoại/tablet Android, kết nối USB hoặc wireless debugging phù hợp | Xác nhận thao tác cảm ứng, quyền, mạng thực, pin và đặc thù nhà sản xuất | Số máy có hạn; một máy không đại diện mọi Android |
| **iOS Simulator** | macOS, Xcode, simulator runtime tương thích | Kiểm tra nhanh luồng SwiftUI/UIKit, nhiều cỡ màn hình và trạng thái giao diện | Không thay thế kiểm tra phần cứng, tiêu thụ pin và hành vi cấp quyền/tác vụ nền thực tế |
| **iPhone/iPad thật** | Thiết bị iOS/iPadOS tương thích, macOS/Xcode, quyền ký development thích hợp | Xác nhận triển khai thật, touch, camera, kết nối, quyền và vòng đời | Cần cấu hình signing/provisioning; số thiết bị kiểm tra bị giới hạn |

**Simulator** và **emulator** thường được gọi chung là “máy ảo” trong giao tiếp hằng ngày, nhưng cơ chế kỹ thuật khác nhau. Android Emulator chạy môi trường Android qua mô phỏng/ảo hóa; iOS Simulator chạy các ứng dụng được build cho môi trường simulator trên macOS. Không thể mặc định lấy cùng một tệp nhị phân chạy trên simulator và thiết bị thật.

Ngoài ra, “một ứng dụng mẫu cho cả Android và iOS” có thể nghĩa là **một chức năng được hiện thực trong hai project native** hoặc **một codebase đa nền tảng**. Trong bài này dùng **hai mẫu native có cùng tiêu chí kiểm chứng**, để người học hiểu riêng quy trình của hai SDK. Với Flutter/React Native hoặc giải pháp khác, có thể áp dụng cùng checklist sau khi build theo công cụ của framework.

## 3. Chuẩn bị trước khi tạo ứng dụng mẫu

### 3.1. Android

Chuẩn bị:

- Android Studio và Android SDK tương thích với dự án.
- Android SDK Platform, Build Tools, Platform Tools và Emulator nếu cần chạy máy ảo.
- **System image** phù hợp AVD và kiến trúc máy chủ; công cụ tạo thiết bị ảo của Android Studio.
- Java/JDK theo cấu hình Gradle/Android Gradle Plugin của dự án (thường có JDK được IDE quản lý).
- Ít nhất một máy Android vật lý tương thích với phiên bản Android tối thiểu của ứng dụng.
- Cáp USB truyền dữ liệu hoạt động hoặc phương thức wireless debugging được hệ điều hành hỗ trợ.

**Không tự chọn phiên bản SDK mới nhất bằng mọi giá** nếu dự án đang dùng cấu hình build khác. Hãy lấy cấu hình từ project và kiểm tra tương thích của Android Gradle Plugin, Gradle, JDK, SDK.

### 3.2. iOS

Chuẩn bị:

- **Máy macOS** chạy được phiên bản Xcode được dự án yêu cầu.
- Xcode, iOS Simulator runtime tương thích và công cụ command line của Xcode.
- Ít nhất một iPhone/iPad có phiên bản iOS/iPadOS và kết nối được với Xcode.
- Apple Account, team/signing configuration phù hợp để chạy lên thiết bị thật; chương trình/tư cách tài khoản phụ thuộc cách sử dụng và điều kiện hiện hành.
- Cáp kết nối hoặc cơ chế kết nối thiết bị được Xcode hỗ trợ; quyền cho phép thiết bị tin cậy máy Mac và **Developer Mode** khi phiên bản iOS yêu cầu.

Xcode có thể chạy ứng dụng trên simulator mà không cần cấu hình ký cho thiết bị vật lý theo cùng cách. Với **iPhone thật**, signing và provisioning phải hợp lệ. Việc dùng **Personal Team** cho một số tình huống thử trên thiết bị riêng có thể đi kèm giới hạn; phát hành qua TestFlight/App Store có điều kiện chương trình khác.

**Không thể hoàn tất build và chạy ứng dụng iOS native trên iOS Simulator chỉ bằng Android Studio trên Windows**. Nhóm dùng Windows có thể học/viết mã đa nền tảng ở một số phần, nhưng cần Mac/Xcode hoặc hạ tầng build macOS phù hợp để thực hiện phần iOS.

### 3.3. Chốt mục tiêu kiểm thử

Trước khi chạy, ghi một bộ thông tin tối thiểu:

~~~text
Tên mẫu: Device Check
Chức năng: hiển thị tiêu đề, nhập tên, tăng bộ đếm sau mỗi lần chạm
Android: thiết bị ảo + điện thoại thật
iOS: simulator + iPhone thật
Build mục tiêu: Debug cho smoke test phát triển
Đầu ra: ảnh màn hình, log lỗi (nếu có), ma trận PASS/FAIL
Người thực hiện: [người kiểm thử]
Ngày kiểm thử: [ngày thực tế]
~~~

Đây là mẫu ghi nhận, không phải một bộ kết quả được đo sẵn.

## 4. Mẫu Android: Kotlin + Jetpack Compose

Mục tiêu là một giao diện đơn giản **không cần quyền đặc biệt hoặc kết nối mạng**. Nhờ vậy, nếu ứng dụng không build/cài/mở được, nhóm có thể tập trung chẩn đoán môi trường trước khi xử lý camera, API server hoặc cấp quyền.

### 4.1. Tạo project

Trong Android Studio:

1. Chọn tạo project Android mới.
2. Chọn mẫu **Empty Activity** hỗ trợ Jetpack Compose theo phiên bản Android Studio đang dùng.
3. Đặt tên project ví dụ **DeviceCheck**; chọn package/application ID phù hợp, chẳng hạn **com.example.devicecheck** trong môi trường học tập.
4. Chọn phiên bản Android tối thiểu phù hợp nhóm máy mục tiêu.
5. Đợi IDE đồng bộ Gradle và tải các thành phần SDK cần thiết.
6. Mở file **MainActivity.kt** trong module ứng dụng của project.

Trong đoạn code dưới đây, **package phải khớp với namespace/cấu trúc project đã tạo**. Mẫu giả định project đã bật Compose và có dependency **Material 3** theo template. Nếu template khác, cần thêm đúng dependency/import hoặc chọn mẫu Compose tương ứng.

### 4.2. Code màn hình mẫu

~~~kotlin
package com.example.devicecheck

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                DeviceCheckScreen()
            }
        }
    }
}

@Composable
fun DeviceCheckScreen() {
    var name by rememberSaveable { mutableStateOf("") }
    var taps by rememberSaveable { mutableIntStateOf(0) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = "Device Check - Android",
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = name,
            onValueChange = { name = it },
            label = { Text("Tên người thử") },
            singleLine = true
        )

        Text(
            text = if (name.isBlank()) {
                "Chưa nhập tên"
            } else {
                "Xin chào, " + name.trim()
            }
        )

        Text(text = "Số lần nhấn: " + taps)

        Button(onClick = { taps += 1 }) {
            Text("Nhấn thử")
        }
    }
}
~~~

**Kỳ vọng:** khi mở app có tiêu đề, ô nhập tên, thông báo mặc định, bộ đếm bằng 0 và nút **“Nhấn thử”**. Nhập “Lan” sẽ thấy **“Xin chào, Lan”**; chạm nút hai lần sẽ thấy **“Số lần nhấn: 2”**.

**Lưu ý về state:** **rememberSaveable** hỗ trợ lưu/khôi phục state giao diện trong những lần tái tạo được hệ thống hỗ trợ (ví dụ thay đổi cấu hình hoặc tái tạo với saved instance state). Nó **không phải lưu trữ bền vững cho mọi trường hợp**, đặc biệt không cam kết giữ giá trị sau khi người dùng force-stop, gỡ cài đặt hoặc một lần mở mới không có saved state. Dữ liệu phiếu thực tế phải được lưu qua cơ chế phù hợp như Room/DataStore tùy loại dữ liệu.

### 4.3. Build thử

Trong Android Studio, đồng bộ project rồi dùng chức năng **Build** tương ứng và kiểm tra tab Build Output. Nếu cần thử từ terminal của project:

~~~powershell
# Chạy tại thư mục gốc Android project trên Windows
.\gradlew.bat assembleDebug
~~~

Trên macOS/Linux:

~~~bash
./gradlew assembleDebug
~~~

Ví dụ trên chỉ đúng khi project có **Gradle Wrapper** và task **assembleDebug** cho module/cấu hình mặc định phù hợp. Với dự án nhiều variant/flavor hoặc module khác, chọn task thực tế từ project.

Một bản APK debug điển hình có thể nằm tại:

~~~text
app/build/outputs/apk/debug/app-debug.apk
~~~

Đường dẫn có thể khác khi project đổi tên module, sử dụng product flavor hoặc thay cấu hình xuất file. **Không đoán tên APK rồi kết luận build lỗi** nếu dự án có cấu trúc khác.

## 5. Chạy Android trên thiết bị ảo

### 5.1. Tạo Android Virtual Device (AVD)

Trong Android Studio, mở **Device Manager** và:

1. Tạo virtual device mới.
2. Chọn loại thiết bị (ví dụ điện thoại phổ biến) và độ phân giải phù hợp.
3. Chọn **system image** tương thích, đồng thời cân nhắc phiên bản Android tối thiểu và phiên bản cần kiểm thử.
4. Chọn kiến trúc image phù hợp máy chủ và phương án tăng tốc phần cứng đang được hỗ trợ.
5. Khởi động AVD, đợi hoàn tất quá trình boot để màn hình chính xuất hiện.
6. Trong Android Studio, chọn AVD này ở **Run target** và chạy ứng dụng.

Không cần tạo nhiều máy ảo ngay. Một AVD khởi động ổn định là đủ xác nhận môi trường; sau đó mới mở rộng phiên bản OS, kích thước màn hình và cấu hình bộ nhớ.

### 5.2. Xác nhận emulator qua ADB

**ADB (Android Debug Bridge)** giao tiếp với thiết bị Android đang kết nối, gồm emulator và điện thoại thật. Terminal chạy các lệnh sau khi Android SDK Platform Tools đã sẵn sàng:

~~~bash
adb version
adb devices -l
~~~

Kết quả ví dụ, **chỉ để minh họa**:

~~~text
List of devices attached
emulator-5554  device product:sdk_gphone64 model:sdk_gphone64 ...
~~~

Cột trạng thái **device** nghĩa là ADB đang giao tiếp được. Nếu trạng thái là **offline**, **unauthorized** hoặc không có dòng thiết bị, cần xử lý kết nối trước khi quy lỗi cho code.

Khi nhiều thiết bị cùng kết nối, chỉ rõ serial:

~~~bash
adb -s emulator-5554 install -r app/build/outputs/apk/debug/app-debug.apk
~~~

- **-s emulator-5554**: chọn đích cụ thể; serial thực tế lấy từ **adb devices -l**.
- **install -r**: cài đè ứng dụng có cùng application ID trong điều kiện được phép, không phải lệnh xóa sạch dữ liệu.
- Nếu không sử dụng APK ở đường dẫn trên, thay bằng đường dẫn build thực tế.

Thao tác qua nút **Run** của Android Studio thường tự build, cài và mở ứng dụng, nên không cần chạy lệnh **adb install** thủ công nếu mọi thứ đã hoạt động.

### 5.3. Thực hiện smoke test

1. Thấy tiêu đề **Device Check - Android** và nút **Nhấn thử**.
2. Chạm nút ba lần; bộ đếm hiển thị **3**.
3. Chạm vào ô tên; bàn phím ảo xuất hiện, nhập **Minh**; màn hình hiện **Xin chào, Minh**.
4. Ẩn bàn phím; kiểm tra nội dung và nút vẫn có thể tiếp cận.
5. Chuyển sang app khác rồi quay lại; quan sát giá trị đang hiển thị.
6. Xoay thiết bị ảo nếu cấu hình cho phép; kiểm tra bố cục không tràn và state được khôi phục trong trường hợp saved-state mà mẫu hỗ trợ.
7. Đóng ứng dụng rồi mở lại như một phiên mới; **ghi trạng thái thực tế**, không yêu cầu bộ đếm tồn tại sau mọi loại đóng app.

Nếu app mở được nhưng nút không tăng số, lỗi thuộc **tương tác/UI/state**, không phải lỗi cài đặt thiết bị.

## 6. Chạy Android trên điện thoại thật

### 6.1. Bật chế độ phát triển một cách có kiểm soát

1. Trên điện thoại, mở phần cài đặt và bật **Developer options** theo hướng dẫn của dòng máy/phiên bản Android.
2. Bật **USB debugging** hoặc chế độ debugging không dây được OS hỗ trợ khi sử dụng phương án tương ứng.
3. Kết nối bằng cáp có khả năng **truyền dữ liệu**, không chỉ sạc.
4. Chấp nhận thông báo **cho phép USB debugging** trên chính điện thoại đối với máy tính phát triển đáng tin cậy.
5. Trong terminal, chạy **adb devices -l** để kiểm tra trạng thái **device**.
6. Trong Android Studio, chọn đúng thiết bị vật lý ở Run target rồi bấm Run.

Một số máy Windows cần driver USB thích hợp của nhà sản xuất. Trên các phiên bản Android tương ứng, **wireless debugging** có cơ chế ghép đôi qua cùng mạng; không cần mở quyền quản trị thiết bị hoặc tắt cơ chế bảo mật toàn hệ thống để giải quyết lỗi đơn giản.

### 6.2. Khi có cả emulator và điện thoại

Ví dụ:

~~~text
List of devices attached
emulator-5554          device ...
R58XXXXXXXX            device ...
~~~

Để tránh cài nhầm thiết bị, hãy chọn tên thiết bị trong Android Studio hoặc dùng **adb -s [serial]** với serial thực tế.

~~~bash
adb -s R58XXXXXXXX install -r app/build/outputs/apk/debug/app-debug.apk
~~~

Trong lệnh ví dụ, **R58XXXXXXXX** là mã giả; không được dùng nguyên văn nếu thiết bị có serial khác. Không đưa serial của thiết bị thật vào báo cáo công khai nếu không cần.

### 6.3. Kiểm tra thao tác vật lý

Lặp lại cùng chuỗi test trên máy ảo: mở app, nhập tên, bấm nút, chuyển nền, xoay và quan sát bố cục. Đồng thời kiểm tra:

- Chạm bằng ngón tay có dễ trúng nút và trường nhập không?
- Bàn phím của điện thoại thật có che thành phần quan trọng không?
- Màn hình có vùng khoét camera, thanh trạng thái hoặc thanh điều hướng gây che nội dung không?
- Khi bật chế độ chữ lớn, nội dung có còn đọc được không?
- Ứng dụng có phản ứng khác biệt khi hệ thống đang tiết kiệm pin hoặc bộ nhớ ít không?

Với mẫu này, **không cần quyền camera, vị trí hoặc mạng**. Chỉ khi mở rộng sang tính năng thật mới có cơ sở để kiểm thử riêng quyền và thiết bị.

## 7. Mẫu iOS: Swift + SwiftUI

Để so sánh đúng mục đích, ta tạo giao diện tương đương Android: tiêu đề, trường nhập, dòng chào và bộ đếm thao tác.

### 7.1. Tạo project trong Xcode

1. Mở Xcode trên macOS.
2. Tạo một iOS **App** project mới sử dụng **SwiftUI** và **Swift**.
3. Đặt Product Name ví dụ **DeviceCheck** và định danh bundle phù hợp.
4. Chọn minimum deployment target tương thích với simulator và iPhone dùng để test.
5. Mở **ContentView.swift** do Xcode tạo, thay nội dung mẫu bằng đoạn sau.
6. Giữ nguyên app entry được template tạo (thường có **@main** và **WindowGroup** hiển thị **ContentView**).

### 7.2. Code màn hình iOS

~~~swift
import SwiftUI

struct ContentView: View {
    @State private var name = ""
    @State private var taps = 0

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                Text("Device Check - iOS")
                    .font(.title2)

                TextField("Tên người thử", text: $name)
                    .textFieldStyle(.roundedBorder)

                Text(
                    name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                    ? "Chưa nhập tên"
                    : "Xin chào, " +
                      name.trimmingCharacters(in: .whitespacesAndNewlines)
                )

                Text("Số lần nhấn: \(taps)")

                Button("Nhấn thử") {
                    taps += 1
                }
                .buttonStyle(.borderedProminent)
            }
            .padding(24)
        }
    }
}
~~~

Đây là mã **ContentView.swift**, không phải toàn bộ project Xcode. Nó dựa vào app entry SwiftUI đã được template tạo sẵn. Nếu tự viết thêm một cấu trúc **@main** khác trong cùng target, có thể gây lỗi trùng entry point.

**Kỳ vọng:** nhập **Lan** và bấm hai lần sẽ hiển thị lời chào cùng **Số lần nhấn: 2**. **@State** ở đây giữ trạng thái trong vòng đời view, **không phải** một cơ chế lưu bền vững sau khi ứng dụng bị hệ điều hành kết thúc. Nếu nghiệp vụ phải giữ dữ liệu qua các phiên, cần cơ chế lưu như AppStorage/UserDefaults cho cấu hình nhỏ hoặc một kho dữ liệu thích hợp cho nghiệp vụ.

### 7.3. Điều kiện tương đương hai mẫu

| Tiêu chí | Mẫu Android Compose | Mẫu iOS SwiftUI |
|---|---|---|
| Khởi động vào màn hình chính | MainActivity + setContent | App entry + ContentView |
| Hiển thị thông tin | Text | Text |
| Nhập tên | OutlinedTextField | TextField |
| Đếm lượt nhấn | State bằng rememberSaveable | State bằng @State |
| Lưu dữ liệu nghiệp vụ bền vững | **Chưa thực hiện** | **Chưa thực hiện** |
| Quyền hệ thống | **Không yêu cầu** trong mẫu | **Không yêu cầu** trong mẫu |
| Mục tiêu | Kiểm tra SDK, build, chạy, UI, touch | Kiểm tra Xcode, build, chạy, UI, touch |

Hai triển khai có thể khác hình thức nút và bàn phím theo quy ước hệ điều hành. **Cùng hành vi kiểm thử** quan trọng hơn việc bắt buộc giống từng pixel.

## 8. Chạy ứng dụng trên iOS Simulator

### 8.1. Chọn runtime và thiết bị

Trong Xcode:

1. Xác định simulator runtime iOS đã được cài. Nếu thiếu, tải thành phần tương thích thông qua phần cấu hình của Xcode.
2. Chọn một thiết bị simulator (ví dụ model iPhone phù hợp) trong danh sách đích của scheme.
3. Chọn scheme ứng dụng mẫu.
4. Bấm **Run** để build cho kiến trúc simulator, cài và khởi chạy.
5. Chờ simulator boot hoàn tất trước khi đánh giá kết quả.

Một lệnh chẩn đoán trong Terminal macOS:

~~~bash
xcrun simctl list devices available
~~~

Lệnh liệt kê các simulator khả dụng theo cấu hình Xcode được chọn. Nếu danh sách không có thiết bị phù hợp, kiểm tra runtime đã cài và **Xcode Command Line Tools** hiện được trỏ đến đúng bản Xcode.

### 8.2. Thực hiện test

- Xác nhận màn hình **Device Check - iOS** xuất hiện.
- Nhập tên **Minh** và thấy **Xin chào, Minh**.
- Chạm **Nhấn thử** ba lần, thấy **Số lần nhấn: 3**.
- Thử mở bàn phím, đóng bàn phím, chuyển app rồi quay lại.
- Xoay simulator (nếu app/device hỗ trợ) và kiểm tra bố cục.
- Thay đổi kích thước chữ trong môi trường kiểm thử, quan sát cách nội dung xuống dòng.
- Đóng và mở lại như một lần chạy mới; ghi rõ state có giữ hay không, không coi **@State** là dữ liệu đã lưu.

Khi lỗi, xem **Issue Navigator** và **debug console** của Xcode. Nếu ứng dụng chưa được build, đừng bắt đầu khắc phục bằng cách thay quyền thiết bị hoặc provisioning profile.

## 9. Chạy ứng dụng trên iPhone thật

### 9.1. Kết nối và xác minh thiết bị

1. Sử dụng iPhone có phiên bản iOS được phiên bản Xcode/mục tiêu triển khai hỗ trợ.
2. Kết nối iPhone với máy Mac bằng phương án được Xcode hỗ trợ.
3. Khi điện thoại hỏi **Trust This Computer**, chỉ chấp nhận máy phát triển đáng tin cậy.
4. Theo yêu cầu của phiên bản iOS, bật **Developer Mode**, khởi động lại/xác nhận nếu hệ thống yêu cầu.
5. Mở danh sách thiết bị/đích chạy trong Xcode và xác nhận iPhone xuất hiện.
6. Đợi Xcode hoàn tất quá trình chuẩn bị hoặc tải thành phần hỗ trợ thiết bị nếu cần.

### 9.2. Cấu hình signing cho bản chạy local

Trong project Xcode, chọn target ứng dụng và phần **Signing & Capabilities**:

- Chọn đúng **Team** được phép dùng để phát triển ứng dụng.
- Chọn **Bundle Identifier** phù hợp, không trùng xung đột với ứng dụng khác trong team.
- Bật **Automatically manage signing** nếu quy trình nhóm dùng signing tự động và quyền hiện tại đáp ứng điều kiện.
- Với signing thủ công, cần hiểu rõ chứng chỉ, private key, provisioning profile và thiết bị được phép chạy.
- Không chuyển giao mật khẩu Apple Account hoặc private key tùy tiện cho thành viên khác chỉ để vượt qua lỗi provisioning.

Quyền **build simulator** và **chạy trên iPhone** khác nhau. Nếu simulator hoạt động nhưng iPhone báo signing/provisioning error, hãy kiểm tra team, bundle ID, chứng chỉ, profile và điều kiện thiết bị **trước khi sửa UI code**.

### 9.3. Chạy và quan sát

Chọn iPhone làm đích Run trong Xcode, build và cài ứng dụng. Nếu iPhone yêu cầu cho phép chạy ứng dụng phát triển theo cơ chế hệ điều hành, làm theo thông báo hệ thống hợp lệ.

Lặp lại các thao tác: nhập tên, nhấn nút, chuyển app, mở lại, thay cỡ chữ, kiểm tra vùng an toàn và bàn phím. Ghi chú những khác biệt giữa simulator và điện thoại thật.

Nếu mẫu không chạy được trên iPhone nhưng chạy được trên simulator, hãy kiểm tra theo thứ tự: **thiết bị tương thích → kết nối → Developer Mode → team/signing → cài đặt → crash runtime**.

## 10. Phương pháp kiểm thử nhất quán giữa bốn môi trường

Để so sánh có ý nghĩa, cần giữ **cùng một bộ hành động** và ghi kết quả độc lập trên mỗi môi trường.

### 10.1. Bộ test cho ứng dụng Device Check

| ID | Hành động | Kỳ vọng có thể quan sát |
|---|---|---|
| DC-01 | Build debug và cài | Build hoàn tất; app xuất hiện trên thiết bị đích |
| DC-02 | Mở app lần đầu | Có tiêu đề, trường nhập và bộ đếm bằng 0 |
| DC-03 | Nhập “Lan” | Có dòng **Xin chào, Lan** |
| DC-04 | Nhấn nút **3 lần** | Bộ đếm hiển thị **3** |
| DC-05 | Ẩn/hiện bàn phím | Nút và trường nhập còn tiếp cận được |
| DC-06 | Chuyển sang ứng dụng khác rồi quay lại | Không crash; có thể tiếp tục thao tác |
| DC-07 | Xoay màn hình nếu được phép | UI không bị che/cắt bất hợp lý; trạng thái theo thiết kế của từng mẫu |
| DC-08 | Tăng cỡ chữ hệ thống | Nội dung chính vẫn đọc và thao tác được |
| DC-09 | Xem log sau các thao tác | Không có crash hoặc lỗi bất thường liên quan ứng dụng |

**DC-01 đến DC-06** là phần cốt lõi để xác nhận app mẫu chạy và tương tác. **DC-07 đến DC-09** kiểm tra khả năng thích ứng và dấu hiệu lỗi runtime.

### 10.2. Ma trận thực thi

| Kịch bản | Android Emulator | Android thật | iOS Simulator | iPhone thật |
|---|:---:|:---:|:---:|:---:|
| DC-01: Build, cài | ☐ | ☐ | ☐ | ☐ |
| DC-02: Mở màn hình | ☐ | ☐ | ☐ | ☐ |
| DC-03: Nhập tên | ☐ | ☐ | ☐ | ☐ |
| DC-04: Nhấn nút | ☐ | ☐ | ☐ | ☐ |
| DC-05: Bàn phím | ☐ | ☐ | ☐ | ☐ |
| DC-06: Chuyển nền | ☐ | ☐ | ☐ | ☐ |
| DC-07: Bố cục khi xoay | ☐ | ☐ | ☐ | ☐ |
| DC-08: Chữ lớn | ☐ | ☐ | ☐ | ☐ |
| DC-09: Theo dõi log | ☐ | ☐ | ☐ | ☐ |

Dấu **☐** chỉ là ô cần thực hiện, không phải kết quả PASS đã có. Nếu người học chưa có Mac/iPhone thật, phải ghi **NOT RUN** đối với các cột iOS, không đánh dấu PASS dựa trên một bản build Android.

### 10.3. Cách báo cáo kết quả

~~~text
Test case: DC-04
Nền tảng: Android
Thiết bị: [mẫu máy hoặc tên AVD]
OS: [phiên bản]
Build: [mã commit + Debug/Release + version]
Các bước: mở app, nhấn "Nhấn thử" 3 lần
Kỳ vọng: "Số lần nhấn: 3"
Thực tế: [kết quả quan sát]
Trạng thái: PASS / FAIL / BLOCKED / NOT RUN
Bằng chứng: [ảnh/log/video nếu cần]
Người thực hiện / ngày: [thông tin thực tế]
~~~

Với lỗi **FAIL**, ghi chính xác thao tác trước khi lỗi, điều kiện máy, tần suất tái hiện và log liên quan; với **BLOCKED**, nêu điều kiện môi trường chưa đáp ứng. Một ảnh màn hình đơn lẻ cho thấy UI đã mở **không đủ chứng minh nút và bàn phím hoạt động**.

## 11. Thu thập log và tìm đúng tầng lỗi

Ứng dụng không chạy có thể do **môi trường build**, **thiết bị không kết nối**, **ký ứng dụng**, **cài đặt** hoặc **crash runtime**. Mỗi nhóm lỗi có cách chẩn đoán khác nhau.

### 11.1. Android Studio và ADB

Trong Android Studio, xem **Build Output** để biết lỗi biên dịch/dependency và **Logcat** để biết thông điệp runtime.

Các lệnh ví dụ:

~~~bash
adb devices -l

# Lấy log gần đây của một emulator cụ thể (số dòng chỉ để ví dụ)
adb -s emulator-5554 logcat -d -t 200
~~~

- **-d** đọc log buffer rồi thoát.
- **-t 200** yêu cầu giới hạn phần log gần đây theo cơ chế của công cụ.
- **emulator-5554** phải được thay bằng serial thực tế.

Nên lọc Logcat theo process/package của app và thời điểm lỗi thay vì gửi toàn bộ log hệ thống. Trước khi chia sẻ log hoặc ảnh, loại bỏ token, URI chứa thông tin nhạy cảm, dữ liệu người dùng và định danh thiết bị không cần thiết.

### 11.2. Xcode

Phân biệt:

- **Build issue:** Swift syntax, dependency, target/platform version, missing symbol.
- **Signing issue:** team, certificate, provisioning profile, bundle ID.
- **Deployment issue:** iPhone không kết nối, chưa trust, Developer Mode/chế độ bảo mật chưa đúng.
- **Runtime issue:** crash, exception, logic UI hoặc quyền của app.

Xem **Issue Navigator**, **debug console** và thông tin chẩn đoán thiết bị mà Xcode cung cấp. Khi lỗi chỉ xảy ra trên máy thật, giữ log từ **đúng thiết bị và đúng lần chạy**, không thay bằng log simulator.

### 11.3. Sơ đồ chẩn đoán

~~~mermaid
flowchart TD
    A["Không thấy ứng dụng chạy"] --> B{"Build thành công?"}
    B -->|"Không"| C["Kiểm tra SDK, dependency, mã nguồn và build output"]
    B -->|"Có"| D{"Thiết bị được nhận?"}
    D -->|"Không"| E["Kiểm tra USB/ADB hoặc kết nối Xcode, OS và runtime"]
    D -->|"Có"| F{"Cài được ứng dụng?"}
    F -->|"Không"| G["Kiểm tra package/bundle ID, signing, dung lượng và tương thích"]
    F -->|"Có"| H{"Mở được UI?"}
    H -->|"Không"| I["Xem crash và log khởi động"]
    H -->|"Có"| J{"Tương tác đúng?"}
    J -->|"Không"| K["Kiểm tra state, điều hướng, input và UI thread"]
    J -->|"Có"| L["Smoke test đạt; ghi nhận và mở rộng kiểm thử"]
~~~

Trình tự này giúp tránh đổi code ngẫu nhiên khi nguyên nhân chỉ là cáp USB hoặc quyền ký ứng dụng chưa hợp lệ.

## 12. Các lỗi thường gặp trên Android

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra phù hợp |
|---|---|---|
| AVD không khởi động | Thiếu runtime/image phù hợp, ảo hóa chưa sẵn sàng, thiếu tài nguyên | Device Manager, thông báo Emulator, hỗ trợ virtualization trên host |
| **adb devices** rỗng | Chưa boot xong, sai cáp, USB debug tắt, driver/ADB lỗi | Kiểm tra kết nối, Device Manager và thông báo trên điện thoại |
| Thiết bị **unauthorized** | Chưa phê duyệt khóa ADB trên điện thoại | Kiểm tra thông báo cấp phép USB debugging trên điện thoại |
| Thiết bị **offline** | ADB/chương trình giả lập mất kết nối hoặc đang chuyển trạng thái | Xác nhận thiết bị boot ổn định; kết nối lại theo công cụ |
| Gradle sync thất bại | Thiếu SDK/dependency, sai JDK, mạng tải dependency lỗi | Đọc lỗi đầu tiên trong Build Output và cấu hình project |
| **INSTALL_FAILED...** | Trùng chữ ký, thiếu dung lượng, khác SDK/ABI hoặc cài đặt bị từ chối | Đọc mã lỗi cụ thể trước khi quyết định gỡ bản cũ |
| App mở rồi crash | Lỗi runtime, thiếu dependency/resource hoặc logic khởi tạo | Lọc Logcat theo package/process và stack trace |
| UI bị che khi mở bàn phím | Chưa tính window insets/khả năng cuộn | Kiểm tra layout và xử lý keyboard theo framework |
| App chỉ lỗi trên điện thoại thật | Khác OS, nhà sản xuất, quyền, kiến trúc hoặc phần cứng | Ghi model/OS và log từ thiết bị thật |

**Lưu ý khi cài đè:** ứng dụng đã cài với **chữ ký khác** có thể không cập nhật bằng APK debug mới. Việc gỡ bản cũ có thể làm mất dữ liệu ứng dụng; với dữ liệu thật hoặc môi trường chung, cần đánh giá hậu quả trước khi gỡ.

## 13. Các lỗi thường gặp trên iOS

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra phù hợp |
|---|---|---|
| Không có simulator thích hợp | Runtime chưa được tải hoặc Xcode không tương thích | Cài runtime trong Xcode, kiểm tra scheme và deployment target |
| Build trên simulator được, iPhone không được | Signing/provisioning hoặc device support khác | Kiểm tra Team, bundle ID, signing và phiên bản OS |
| iPhone không hiện ở Run target | Chưa trust, kết nối lỗi, Developer Mode chưa sẵn sàng | Kiểm tra trên thiết bị và danh sách thiết bị Xcode |
| Lỗi signing certificate/profile | Chưa cấu hình team hợp lệ hoặc capability/profile không phù hợp | Kiểm tra Signing & Capabilities và quyền tài khoản |
| App cài xong không mở | Chính sách thiết bị, signing hoặc runtime crash | Xem thông báo hệ thống và log Xcode |
| TextField bị che/bố cục tràn | Layout không đáp ứng bàn phím hoặc Dynamic Type | Kiểm thử trên model/OS thật, sửa SwiftUI layout |
| Tính năng camera/GPS chỉ lỗi trên iPhone | Phần cứng, quyền hoặc cấu hình capability khác simulator | Kiểm tra quyền và API thật, log và điều kiện thiết bị |
| Không truy cập backend HTTP local | Địa chỉ mạng/ATS/chứng chỉ khác giữa môi trường | Xác minh đường truyền, DNS, TLS và cấu hình được phép |

Không nên giải quyết lỗi signing bằng cách tắt các cơ chế xác thực hoặc chia sẻ khóa riêng của người khác. Hãy cấu hình quyền nhóm và bản development hợp lệ.

## 14. Mạng, địa chỉ localhost và API thử nghiệm

Mẫu **Device Check** không gọi mạng. Nhưng ứng dụng nghiệp vụ Android/iOS thường gọi backend trong quá trình đăng nhập, lưu phiếu và đồng bộ.

### 14.1. Vì sao localhost dễ gây hiểu nhầm?

**localhost/127.0.0.1** trỏ về chính môi trường đang thực hiện yêu cầu, không mặc định là máy tính lập trình viên.

- **Android Emulator tiêu chuẩn:** trong nhiều cấu hình của Android Emulator, địa chỉ đặc biệt **10.0.2.2** trỏ tới loopback của máy host. Đây là quy tắc của môi trường emulator tương ứng, **không phải địa chỉ mặc định của điện thoại Android thật**.
- **Android thật:** khi gọi backend trên laptop cùng mạng, có thể cần địa chỉ LAN có thể truy cập của laptop, cấu hình firewall và server lắng nghe trên interface thích hợp.
- **iOS Simulator:** đường truy cập đến dịch vụ trên Mac phụ thuộc địa chỉ và thiết lập mạng; hãy kiểm tra thay vì giả định mọi simulator, proxy và cấu hình đều giống nhau.
- **iPhone thật:** cần endpoint mà iPhone có thể truy cập qua mạng, DNS và chứng chỉ hợp lệ.

**Không nhúng cứng IP của laptop vào bản phát hành production.** Cấu hình endpoint theo môi trường (dev/test/prod) và tránh để server nội bộ lộ ra Internet không có kiểm soát.

### 14.2. HTTPS, chính sách hệ điều hành và chứng chỉ

Android/iOS có những chính sách liên quan đến lưu lượng mạng không mã hóa và độ tin cậy TLS. Nếu backend local chỉ hỗ trợ HTTP, khả năng kết nối còn phụ thuộc chính sách ứng dụng và OS; không nên tắt kiểm tra TLS hoặc cho phép cleartext trên toàn ứng dụng production chỉ để vượt qua lỗi dev.

Nên ưu tiên một dịch vụ thử nghiệm dùng **HTTPS hợp lệ**, endpoint được kiểm soát và các cấu hình môi trường rõ ràng. Nếu dùng chứng chỉ nội bộ trong môi trường phát triển, việc cài tin cậy cần theo quy trình quản lý thiết bị/phát triển của nhóm.

### 14.3. Các trường hợp mạng cần thử sau smoke test

1. Wi-Fi hoạt động bình thường.
2. Chuyển Wi-Fi sang dữ liệu di động trên thiết bị thật nếu có.
3. Mất mạng giữa lúc gửi phiếu.
4. Backend trả lỗi 4xx/5xx theo kịch bản test.
5. Mạng chậm, timeout, thử lại có giới hạn.
6. Khôi phục mạng; xác nhận bản ghi không bị gửi trùng.

**Không tuyên bố “đồng bộ chạy tốt” chỉ từ việc mở được ứng dụng khi có Wi-Fi.**

## 15. Kiểm thử mở rộng: quyền, ngoại tuyến, vòng đời và tác vụ nền

Trong MOBILE_APPLICATION_DEVELOPMENT, việc chạy được mẫu là bước đầu để kiểm thử thiết kế thật. Khi chuyển sang tính năng lưu ảnh, GPS, offline và thông báo, cần bổ sung các kịch bản riêng.

| Nhóm | Trên máy ảo/simulator | Bắt buộc kiểm tra thêm trên thiết bị thật |
|---|---|---|
| **Camera/ảnh** | Có thể mô phỏng nguồn camera/ảnh tùy công cụ | Chụp thật, xoay, cấp/thu hồi quyền, ảnh lớn, URI/tệp |
| **Vị trí** | Chỉ định vị trí giả theo công cụ | Vị trí thực, độ chính xác, tín hiệu yếu, quyền gần đúng/chính xác |
| **Sinh trắc** | Mô phỏng một số trạng thái nếu công cụ hỗ trợ | Hành vi phần cứng và quyền thực tế |
| **Thông báo** | Có thể kiểm tra một số luồng giả lập | Push từ dịch vụ thực tế, thiết lập quyền, màn hình khóa, hành vi hệ điều hành |
| **Lưu offline** | Tắt mạng, tạo phiếu, mở lại app | Mạng mất chập chờn, dung lượng thấp, cài đặt ứng dụng nâng cấp |
| **Vòng đời** | Chuyển nền, xoay, tái tạo môi trường thử | Khóa máy, nhận cuộc gọi, OS thu hồi tiến trình, máy thiếu RAM |
| **Tác vụ nền** | Kiểm tra logic và lịch chạy trong điều kiện mô phỏng | Doze/giới hạn pin Android, chính sách nền iOS, thời gian chạy không bảo đảm |
| **Hiệu năng/pin** | Phát hiện một số vấn đề chức năng | Đo khởi động, frame time, pin, nhiệt, bộ nhớ trên nhóm máy mục tiêu |

### 15.1. Mất mạng và tính bền vững của dữ liệu

Một app lưu phiếu bảo trì cần thử chuỗi:

1. Nhập phiếu khi có mạng.
2. Ngắt kết nối.
3. Bấm **Lưu trên thiết bị**.
4. Xác nhận UI chỉ báo **đã lưu cục bộ/chờ đồng bộ**, không báo máy chủ đã nhận.
5. Khởi động lại app theo kịch bản mô tả; dữ liệu đã cam kết lưu bền vững vẫn phải đọc được.
6. Khôi phục mạng và cho cơ chế đồng bộ hoạt động đúng điều kiện nền tảng.
7. Xác nhận máy chủ chỉ ghi một bản cho cùng thao tác khi có retry.

**Ứng dụng Device Check của bài không triển khai tính năng lưu dữ liệu**, vì vậy kịch bản này là hướng dẫn **kiểm thử mở rộng**, chưa phải điều kiện PASS của mẫu.

### 15.2. Tiến trình bị hệ điều hành thu hồi

Cần phân biệt:

- **Xoay màn hình/tái tạo view:** có thể khôi phục state bằng cơ chế UI phù hợp.
- **Chuyển app rồi quay lại:** tiến trình có thể còn sống; đây chưa chứng minh khôi phục sau process death.
- **Process death/force-stop:** có cơ chế và hệ quả khác nhau; không phải mọi saved instance state đều tồn tại sau mọi dạng kết thúc.
- **Gỡ cài đặt/xóa dữ liệu:** thường làm mất dữ liệu cục bộ; không dùng làm phép thử “khôi phục state UI” đơn giản.

Với dữ liệu quan trọng, cần **lưu bền vững** và kiểm tra khôi phục dựa trên kho lưu trữ, thay vì chỉ quan sát biến giao diện còn giữ được sau khi chuyển nền.

### 15.3. Tác vụ nền không chạy đúng giờ theo giả định

Android có WorkManager và các cơ chế nền phù hợp từng loại công việc; iOS có BGTaskScheduler và những cơ chế do hệ điều hành kiểm soát. Việc lịch chạy hoạt động trên emulator/simulator không bảo đảm ứng dụng luôn được đánh thức đúng phút trên thiết bị thật.

Cần ghi rõ điều kiện pin, mạng, quyền, thời gian quan sát và **trạng thái được máy chủ xác nhận**. Nếu người dùng phải thao tác ngay, thiết kế đường thao tác foreground/manual sync phù hợp.

## 16. Kiểm thử phù hợp với lựa chọn native hay đa nền tảng

Cùng một checklist môi trường và hành vi áp dụng cho Kotlin/Jetpack Compose, SwiftUI, Flutter, React Native hoặc hệ thống khác. Nhưng phương pháp build và một phần API khác nhau.

| Lựa chọn | Đường kiểm tra Android | Đường kiểm tra iOS | Lưu ý |
|---|---|---|---|
| **Native** | Android Studio/Gradle/ADB | Xcode/Simulator/iPhone | Hai project có thể khác code nhưng cùng tiêu chí hành vi |
| **Flutter** | Flutter toolchain + Android SDK và emulator/điện thoại | Flutter toolchain + Xcode trên Mac và simulator/iPhone | Cần kiểm tra plugin gốc, permission, iOS signing |
| **React Native** | Node/tooling dự án + Android SDK + Android Studio | Node/tooling dự án + Xcode và signing | Chú ý module native, phiên bản runtime và luồng build |
| **Kotlin Multiplatform** | Kotlin/Android project với Android toolchain | Mã chung + phần iOS build qua Xcode/macOS | Phạm vi chia sẻ có giới hạn; thử từng phần tích hợp OS |

Ví dụ, với một project Flutter **đã được tạo và thiết lập sẵn**, có thể dùng các lệnh tham khảo:

~~~bash
flutter doctor
flutter devices
flutter run -d DEVICE_ID
~~~

**DEVICE_ID** phải được thay bằng ID thực tế từ **flutter devices**; và lệnh Flutter chỉ phù hợp khi máy đã có Flutter SDK, project tương ứng và toolchain của hệ điều hành mục tiêu.

**Một codebase không có nghĩa một lần test đủ cho hai OS.** Trên cả Android lẫn iOS, phần mềm vẫn có vòng đời, quyền, bàn phím, thông báo, safe area và quy trình phát hành riêng.

## 17. Tình huống thực hành có tiêu chí chấm

**Đề bài:** Nhóm phát triển ứng dụng ghi nhận kiểm tra thiết bị tại hiện trường. Trước khi xây chức năng camera và lưu phiếu offline, nhóm phải chứng minh thiết lập môi trường chạy được một màn hình mẫu trên **Android Emulator**, **điện thoại Android**, **iOS Simulator** và **iPhone thật**. Màn hình có trường nhập tên và nút tăng bộ đếm theo code của bài.

Nhóm có: một laptop Windows chạy Android Studio, một máy Mac chạy Xcode, một điện thoại Android và một iPhone. Các công cụ đã được cài nhưng **chưa có kết quả kiểm tra nào**.

### Nhiệm vụ

1. Lập danh sách kiểm tra cần hoàn thành **trước lần Run đầu tiên** cho Android và iOS.
2. Mô tả các bước để Android Studio nhận AVD và điện thoại Android. Làm gì nếu **adb devices -l** hiện **unauthorized**?
3. Mô tả các bước chọn simulator và chạy trên iPhone thật trong Xcode. Làm gì khi simulator chạy được nhưng thiết bị thật báo signing error?
4. Lập ma trận 4 môi trường × 5 hành động: build/cài, mở màn hình, nhập tên, bấm nút và chuyển nền. Ghi **PASS/FAIL/BLOCKED/NOT RUN** sau khi thực hiện thực tế.
5. Một thành viên đưa ảnh chụp màn hình app trên emulator và kết luận “đã tương thích cả Android và iOS”. Hãy giải thích thiếu bằng chứng gì.
6. Sau smoke test, ứng dụng được thêm chức năng camera và lưu phiếu ngoại tuyến. Hãy nêu **ba kiểm thử mới** phải bổ sung trên thiết bị thật.
7. Đề xuất cách lưu bằng chứng để người khác có thể tái hiện lỗi **“app không mở trên iPhone”**.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự trả lời</summary>

- **Trước Run:** xác nhận phiên bản IDE/SDK/runtime tương thích; project build được; AVD và thiết bị Android xuất hiện ở Run target/ADB; Mac có Xcode + iOS runtime; iPhone được trust và có Developer Mode/signing theo yêu cầu.
- **Android unauthorized:** kiểm tra điện thoại có hiển thị hộp thoại cho phép USB debugging từ đúng máy tính hay không; xác thực lại kết nối và trạng thái ADB trước khi cài app.
- **iOS signing error:** kiểm tra Team, Bundle Identifier, certificate/provisioning/automatic signing và quyền tài khoản; không thay đổi UI chỉ vì simulator chạy được.
- **Ma trận:** 4 môi trường phải được thực thi độc lập; nếu chưa chạy thì ghi **NOT RUN**, không đánh dấu PASS.
- **Ảnh emulator:** chỉ chứng minh tại thời điểm chụp có UI Android trên một môi trường. Chưa chứng minh tương tác, runtime không crash, điện thoại thật hoặc iOS chạy.
- **Chức năng mới:** từ chối/thu hồi camera; chụp ảnh thật và xử lý URI/tệp; mất mạng lúc lưu rồi khởi động lại; retry đồng bộ không tạo bản ghi trùng; chạy nền/bị thu hồi tiến trình.
- **Bằng chứng lỗi iPhone:** lưu Xcode version, iOS version, model, project target, Team và Bundle ID (không lộ secret), build mode, bước tái hiện, thông báo signing/runtime, log liên quan và ảnh nếu cần.

Một báo cáo có **BLOCKED** kèm lý do cụ thể (ví dụ thiếu signing hợp lệ) đáng tin cậy hơn báo cáo **PASS** khi chưa kiểm tra thật.

</details>

## 18. Checklist kết thúc bài

- [ ] Android Studio mở project, Gradle sync và build debug thành công.
- [ ] Android Emulator được tạo, khởi động và xuất hiện trong danh sách thiết bị.
- [ ] Mẫu Compose cài được và tương tác đúng trên Android Emulator.
- [ ] Điện thoại Android thật được ADB nhận ở trạng thái **device**.
- [ ] Mẫu Compose cài được và tương tác đúng trên điện thoại Android.
- [ ] Xcode có simulator runtime phù hợp và build được mẫu SwiftUI.
- [ ] Mẫu SwiftUI mở và tương tác đúng trên iOS Simulator.
- [ ] iPhone thật được Xcode nhận, signing/provisioning hợp lệ và app chạy được.
- [ ] Mẫu SwiftUI mở và tương tác đúng trên iPhone thật.
- [ ] Có ma trận DC-01 đến DC-09, thể hiện kết quả theo từng môi trường.
- [ ] Có log hoặc thông điệp lỗi cụ thể đối với các trường hợp FAIL/BLOCKED.
- [ ] Các kiểm thử về quyền, ngoại tuyến, vòng đời, tác vụ nền và release được ghi là **chưa kiểm tra** nếu mới thực hiện smoke test.
- [ ] Các thông tin đăng nhập, private key, token và định danh nhạy cảm không được đưa vào ảnh/log chia sẻ.

**Ghi nhớ:** Kiểm tra ứng dụng chạy được trên thiết bị ảo và thật là bước xác minh **toàn bộ đường đi từ mã nguồn đến thiết bị sử dụng**. Android Emulator và iOS Simulator giúp thử nhanh và lặp lại; điện thoại thật cho bằng chứng về phần cứng, cảm ứng, quyền, mạng, hiệu năng và hành vi hệ điều hành trong điều kiện gần người dùng. Muốn kết luận có cơ sở, phải ghi rõ **bản build, thiết bị, thao tác và kết quả**, đồng thời phân biệt smoke test với kiểm thử sâu về dữ liệu ngoại tuyến, tác vụ nền và phát hành sản phẩm.
