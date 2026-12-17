# Dựng lại dự án bằng Wrapper và đối chiếu tệp đầu ra

> **Chương:** Cấu hình bản dựng  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển Android bằng Kotlin/Jetpack Compose, ViewModel và luồng dữ liệu, Room, WorkManager; kiểm thử trên thiết bị và chuẩn bị phát hành Google Play.

Bạn nhận dự án Android từ đồng đội. Android Studio của họ tạo APK thành công, nhưng trên máy bạn cài một phiên bản Gradle khác. Khi chạy lại, làm sao biết Gradle đã dùng đúng phiên bản, đã tạo tệp mới và tệp APK đó đúng với mã nguồn hiện tại? Câu trả lời cần cả **Gradle Wrapper**, **lệnh build đúng biến thể** và **bằng chứng đối chiếu artifact**.

Bài này dùng ví dụ ứng dụng Kotlin/Compose có module `app`. Quy trình vẫn phù hợp khi ứng dụng lớn hơn sử dụng ViewModel, Room để lưu dữ liệu hoặc WorkManager để đồng bộ offline. Mục tiêu là dựng và kiểm tra đầu ra local, chưa bao gồm toàn bộ quy trình ký và đăng lên Google Play.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Gradle Wrapper và xác định các tệp cần có trong repository.
2. Chạy `clean`, `assembleDebug` và `bundleRelease` bằng Wrapper trên Windows và macOS/Linux.
3. Tìm đúng APK/AAB tương ứng với module, build variant và task.
4. Đối chiếu tên tệp, kích thước, SHA-256, metadata, manifest và nội dung đóng gói.
5. Phân biệt sự giống nhau ở mức byte với việc ứng dụng hoạt động đúng, đồng thời phân tích các nguyên nhân làm bản dựng khác nhau.
6. Ghi lại quy trình đủ để đồng đội hoặc CI tái hiện.

## 1. Wrapper giải quyết vấn đề gì?

Gradle Wrapper là bộ script và cấu hình kèm dự án để gọi **phiên bản Gradle đã chọn**. Nếu máy chưa có distribution phù hợp, Wrapper có thể tải phiên bản được khai báo và chạy nó. Cách này hạn chế khác biệt do mỗi thành viên tự cài một phiên bản Gradle toàn hệ thống.

Cấu trúc dự án Android phổ biến:

```text
MyAndroidApp/
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── libs.versions.toml
├── settings.gradle.kts
├── build.gradle.kts
└── app/
    ├── build.gradle.kts
    └── src/main/
```

| Thành phần | Chức năng |
| --- | --- |
| `gradlew` | Chạy Wrapper trên macOS/Linux. |
| `gradlew.bat` | Chạy Wrapper trên Windows. |
| `gradle-wrapper.jar` | Khởi chạy Wrapper, tải Gradle distribution khi cần. |
| `gradle-wrapper.properties` | Khai báo URL và phiên bản Gradle; có thể có checksum của distribution. |
| `libs.versions.toml`, `build.gradle.kts` | Quản lý plugin, dependency và logic build; không được thay thế bằng Wrapper. |
| JDK, Android SDK/Build Tools | Công cụ khác vẫn cần cài đặt/tương thích với cấu hình dự án. |

Ví dụ minh họa một phần `gradle/wrapper/gradle-wrapper.properties`:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.13-bin.zip
```

Số `8.13` chỉ minh họa cách ghim phiên bản có tên cụ thể; **không đổi Wrapper của dự án sang bản này khi chưa kiểm tra tương thích** với Android Gradle Plugin (AGP) và JDK. Các tệp Wrapper, kể cả JAR, thường được commit cùng mã nguồn để máy đồng đội/CI sử dụng. Với mã nguồn chưa tin cậy, phải kiểm tra script, JAR và URL trước khi chạy vì build script có thể thực thi mã.

Thuộc tính `distributionSha256Sum` trong `gradle-wrapper.properties` (nếu được cấu hình bằng checksum chính thức) giúp kiểm tra bản phân phối Gradle khi tải xuống. **Đó không phải checksum của APK/AAB ứng dụng.**

> **Giới hạn:** Wrapper chỉ chọn phiên bản Gradle, không tự ghim AGP, Kotlin, các dependency, JDK, SDK, khóa ký hay mọi đầu vào sinh động. Hai máy dùng cùng Wrapper chưa chắc tạo được APK giống nhau từng byte.

## 2. Ghi nhận đầu vào trước khi dựng lại

Đầu tiên, mở Terminal tại **thư mục gốc chứa `gradlew`**, không ở `app/src`. Ghi lại bối cảnh có thể ảnh hưởng đến bản dựng:

| Đầu vào | Cần ghi hoặc kiểm tra |
| --- | --- |
| Mã nguồn | Commit/nhánh và thay đổi chưa commit nếu sử dụng Git. |
| Gradle | Phiên bản do Wrapper chạy, không đoán từ bản `gradle` cài toàn máy. |
| JDK | Phiên bản Java Gradle thực sự sử dụng; JDK terminal có thể khác Gradle JDK trong IDE. |
| AGP/Kotlin/Compose | Plugin, phiên bản và tương thích công cụ. |
| Android SDK | SDK platform cho `compileSdk`, Build Tools và license cần thiết. |
| Dependency | Repository, phiên bản được giải quyết và trạng thái mạng/cache. |
| Variant | `debug` hay `release`; có product flavor hay không. |

**Windows PowerShell:**

```powershell
git status --short
git rev-parse --short HEAD
java -version
.\gradlew.bat --version
.\gradlew.bat :app:tasks --all
```

**macOS/Linux:**

```bash
git status --short
git rev-parse --short HEAD
java -version
./gradlew --version
./gradlew :app:tasks --all
```

Các lệnh `git` chỉ áp dụng khi có repository Git. `:app` là đường dẫn module Gradle trong ví dụ; dự án khác có thể dùng tên module khác. `tasks --all` giúp tìm task chính xác trong dự án có build flavors, chẳng hạn `assembleDemoDebug`.

Nếu `./gradlew` trên Unix báo `Permission denied`, kiểm tra quyền chạy script; khi được phép chỉnh trạng thái file trong Git, có thể dùng `chmod +x gradlew`. Với Windows, chạy `.\gradlew.bat`. Lần đầu sử dụng Wrapper cần mạng nếu distribution chưa có trong cache; build cũng có thể cần tải dependency.

## 3. Dựng lại APK Debug

### 3.1. Phân biệt build, clean và cài đặt

- `:app:assembleDebug` dựng APK cho biến thể `debug` của module `app`, có thể tận dụng kết quả build gia tăng và cache.
- `:app:clean` xóa các đầu ra của module `app`. Nó **không xóa mã nguồn hoặc toàn bộ Gradle cache**.
- `:app:installDebug` dựng/cài APK Debug lên thiết bị hoặc emulator được kết nối, khi cấu hình cho phép.

Khi mục tiêu là kiểm tra artifact tạo mới, hãy ghi lại artifact cũ làm mốc (nếu cần) **trước** khi chạy clean, vì clean xóa thư mục đầu ra của module.

**Windows PowerShell:**

```powershell
.\gradlew.bat :app:clean :app:assembleDebug --console=plain --stacktrace
```

**macOS/Linux:**

```bash
./gradlew :app:clean :app:assembleDebug --console=plain --stacktrace
```

`--console=plain` giúp log dễ đọc. `--stacktrace` cung cấp stack trace khi **task Gradle** gặp lỗi; đây là chẩn đoán lỗi build, khác Logcat stack trace khi ứng dụng crash trên thiết bị.

Kết quả `BUILD SUCCESSFUL` chứng minh nhóm task được yêu cầu đã hoàn tất, **chưa chứng minh** bạn đang cầm đúng tệp đầu ra hoặc giao diện Compose/Room/WorkManager hoạt động đúng. Nếu chỉ thay đổi mã và không cần loại bỏ sản phẩm cũ, chạy `assembleDebug` bình thường thường là đủ. Dùng clean khi cần kiểm tra bản dựng lại có chủ đích.

Nếu cần điều tra việc dùng build cache, có thể dùng `--no-build-cache` và ghi rõ tùy chọn này trong biên bản. Nó không có nghĩa mọi đầu vào hoặc mọi khả năng không xác định đã được loại bỏ.

## 4. Tìm đúng sản phẩm sau khi build

Với module tên `app` và không có product flavor, cấu trúc đầu ra thường là:

```text
app/
└── build/
    └── outputs/
        ├── apk/
        │   └── debug/
        │       ├── app-debug.apk
        │       └── output-metadata.json  # Có thể có, tùy AGP
        └── bundle/
            └── release/
                └── app-release.aab       # Sau bundleRelease
```

| Tệp | Task thường dùng | Cách sử dụng |
| --- | --- | --- |
| `app-debug.apk` | `:app:assembleDebug` | Cài và debug trên máy thật/emulator; APK Debug thông thường được ký bằng khóa debug. |
| APK Release | `:app:assembleRelease` | Gói bản Release; có thể chưa được ký nếu chưa cấu hình signing. |
| `app-release.aab` | `:app:bundleRelease` | Android App Bundle để chuẩn bị phân phối, thường qua Google Play. |
| Báo cáo test/lint | `:app:testDebugUnitTest`, `:app:lintDebug` | Bằng chứng kiểm thử/tĩnh, không phải file cài đặt. |

**Đường dẫn là ví dụ**, không phải bất biến: product flavors có thể tạo thư mục `apk/demo/debug/`; APK chia theo ABI/density, tên tệp tùy chỉnh hoặc phiên bản AGP khác cũng có thể thay đổi cách lưu.

Dò toàn bộ tệp APK/AAB trong `app/build/outputs` thay vì đoán tên:

**Windows PowerShell:**

```powershell
Get-ChildItem .\app\build\outputs -Recurse -File |
    Where-Object { $_.Extension -in '.apk', '.aab' } |
    Select-Object FullName, Length, LastWriteTime
```

**macOS/Linux:**

```bash
find app/build/outputs -type f \( -name '*.apk' -o -name '*.aab' \) -print
```

Nếu `outputs` không tồn tại, kiểm tra log task, module, tên biến thể và trạng thái build trước; không lấy APK cũ từ thư mục tải xuống rồi tuyên bố đó là kết quả của task vừa chạy.

### Metadata và thông tin phiên bản

Thư mục đầu ra APK trong nhiều phiên bản AGP chứa `output-metadata.json`. Một số trường có thể mô tả tên file, loại đầu ra, `applicationId`, `versionCode` hoặc variant. Hãy kiểm tra **các trường thực sự có trong tệp** vì nội dung và vị trí metadata có thể thay đổi.

```powershell
Get-Content .\app\build\outputs\apk\debug\output-metadata.json
```

Nếu thiếu metadata này, vẫn có thể kiểm tra trong log build hoặc Android Studio APK Analyzer. Điều quan trọng là xác minh **đúng application ID và version** của tệp vừa tạo, thay vì chỉ căn cứ vào tên file.

## 5. Đối chiếu APK bằng dung lượng và SHA-256

Để chứng minh một tệp vừa dựng là cùng nội dung byte với bản mốc đã lưu, dùng ít nhất **đường dẫn, kích thước byte và SHA-256**. SHA-256 là dấu vân tay của nội dung; hai file có cùng SHA-256 thường được xem là trùng byte với độ tin cậy cực cao, còn hai hash khác cho biết nội dung không trùng.

### 5.1. Ghi bằng chứng của một tệp

**Windows PowerShell:**

```powershell
$apk = '.\app\build\outputs\apk\debug\app-debug.apk'
Get-Item $apk | Select-Object FullName, Length, LastWriteTimeUtc
Get-FileHash -Path $apk -Algorithm SHA256
```

**macOS:**

```bash
ls -lh app/build/outputs/apk/debug/app-debug.apk
shasum -a 256 app/build/outputs/apk/debug/app-debug.apk
```

**Linux:**

```bash
ls -lh app/build/outputs/apk/debug/app-debug.apk
sha256sum app/build/outputs/apk/debug/app-debug.apk
```

Số byte và hash giúp đối chiếu tệp do CI xuất bản với bản tải về, hoặc phát hiện file bị thay đổi trong khi sao chép. Thời gian sửa đổi có thể giúp nhận diện file cũ nhưng **không đủ để chứng minh** nội dung được tạo từ commit mới.

### 5.2. So sánh hai lần build trên cùng máy

**Lưu file làm mốc ở ngoài `app/build` trước khi clean**. Trong PowerShell:

```powershell
New-Item -ItemType Directory -Force .\artifacts\baseline | Out-Null
Copy-Item .\app\build\outputs\apk\debug\app-debug.apk -Destination .\artifacts\baseline\app-debug.apk

Get-FileHash .\artifacts\baseline\app-debug.apk -Algorithm SHA256
.\gradlew.bat :app:clean :app:assembleDebug --console=plain
Get-FileHash .\app\build\outputs\apk\debug\app-debug.apk -Algorithm SHA256
```

`artifacts/baseline` là ví dụ nơi giữ bản mốc ngoài đường dẫn bị `:app:clean` xóa. Trong quy trình thực tế, nên dùng khu vực artifact do nhóm/CI quản lý và tránh vô tình commit gói chứa dữ liệu nội bộ.

| Kết quả đối chiếu | Điều có thể kết luận |
| --- | --- |
| SHA-256 trùng nhau | Hai tệp đang so sánh có nội dung byte tương đương (bỏ qua nguy cơ va chạm hash cực thấp). |
| SHA-256 khác nhau | Có khác biệt byte; **chưa biết nguyên nhân**, cần so đầu vào, công cụ, signing và nội dung gói. |
| Kích thước trùng, hash khác | Hai tệp có cùng kích thước nhưng nội dung khác nhau. |
| Hash trùng nhưng app chạy sai | File đã được xác nhận giống bản mốc; hành vi ứng dụng vẫn cần kiểm thử. |
| Không tìm thấy một tệp | Chưa đủ bằng chứng để kết luận build tạo đúng artifact; tìm lại module và variant. |

**Dựng lại từ cùng nguồn không luôn tạo file byte giống nhau.** Các yếu tố như timestamp/metadata trong gói nén, dependency thực tế, đầu vào sinh tự động, JDK/SDK/Build Tools, resource processing và ký số có thể ảnh hưởng byte đầu ra. Chỉ dùng tiêu chí “hai hash phải giống nhau” khi dự án đã chứng minh quy trình build xác định ở mức byte. Nếu mục tiêu chỉ là kiểm tra file tải về có trùng artifact CI đã công bố, so sánh hash của **cùng một file** là phù hợp.

### 5.3. Mở APK Analyzer để kiểm tra nội dung

Trong Android Studio, chọn **Build → Analyze APK** rồi mở đúng APK. Công cụ này giúp:

- Xem `AndroidManifest.xml` cuối cùng sau khi merge, gồm thành phần ứng dụng và các quyền được khai báo.
- Xem DEX, tài nguyên và các file đóng gói; đối chiếu khi flavor hoặc build type thay đổi nội dung.
- So kích thước thành phần; chức năng **Compare with previous APK** hữu ích khi đối chiếu hai bản APK/AAB.
- Khi phân tích bản release được rút gọn bằng R8, dùng mapping tương ứng nếu cần đọc tên lớp/phương thức đã đổi.

APK Analyzer kiểm tra gói thực tế, nhưng **không chứng minh** ViewModel quản lý đúng trạng thái, Room ghi dữ liệu đúng hoặc WorkManager đồng bộ offline đúng. Những điều đó cần kiểm thử hành vi trên thiết bị.

## 6. Dựng AAB Release và phân biệt với APK

Android App Bundle (`.aab`) và APK là hai hiện vật có **định dạng và mục đích khác nhau**. AAB thường được dùng cho quy trình phát hành qua Google Play; APK phù hợp để cài trực tiếp lên thiết bị khi được ký và tương thích.

**Windows PowerShell:**

```powershell
.\gradlew.bat :app:bundleRelease --console=plain --stacktrace
Get-ChildItem .\app\build\outputs\bundle\release -File
```

**macOS/Linux:**

```bash
./gradlew :app:bundleRelease --console=plain --stacktrace
find app/build/outputs/bundle/release -maxdepth 1 -type f -print
```

Vị trí thường gặp là `app/build/outputs/bundle/release/app-release.aab`. Nếu có flavor hoặc cấu hình tên đầu ra riêng, cần tìm artifact được tạo thực tế. Việc task hoàn tất chưa tự chứng minh AAB đã được ký đúng khóa, đủ điều kiện tải lên Play Console hoặc đáp ứng mọi yêu cầu phân phối.

| APK | AAB |
| --- | --- |
| Có thể cài trực tiếp lên thiết bị khi tương thích và được ký hợp lệ. | Đầu vào để tạo APK phù hợp thiết bị, thường dùng khi phân phối qua Play. |
| APK Debug thường do `assembleDebug` sinh ra. | AAB Release thường do `bundleRelease` sinh ra. |
| Dùng `adb install` hoặc IDE để thử trên thiết bị. | Dùng `bundletool` hoặc quy trình của Android Studio/Google Play để tạo/cài APK từ bundle. |
| Đối chiếu hash với bản **APK cùng loại** nếu muốn xác nhận byte. | Không so hash trực tiếp với APK Debug để suy luận hai gói tương đương. |

Trước khi phát hành, ngoài artifact và SHA-256, cần đối chiếu `applicationId`, `versionCode`/`versionName`, manifest, minSdk/targetSdk, cấu hình ký, kết quả kiểm thử và các điều kiện upload theo yêu cầu nhóm.

## 7. Build thành công khác với kiểm thử thành công

Tạo được APK là bước kiểm tra **biên dịch và đóng gói**, không thay thế kiểm thử tính năng. Trong dự án Android có Kotlin, Compose, ViewModel, Room và WorkManager, có thể chạy thêm những task sau nếu đã cấu hình bài test tương ứng.

**Windows PowerShell:**

```powershell
.\gradlew.bat :app:testDebugUnitTest --console=plain
.\gradlew.bat :app:lintDebug --console=plain
.\gradlew.bat :app:connectedDebugAndroidTest --console=plain
```

| Task | Điều kiểm tra | Kết quả cần xem |
| --- | --- | --- |
| `testDebugUnitTest` | Unit test của biến thể Debug, khi dự án có test phù hợp. | Kết quả task và báo cáo thường ở `app/build/test-results/testDebugUnitTest/` hoặc `app/build/reports/tests/testDebugUnitTest/`. |
| `lintDebug` | Phân tích tĩnh cho biến thể Debug. | Số cảnh báo/lỗi và đường dẫn báo cáo thực tế được Gradle xuất. |
| `connectedDebugAndroidTest` | Instrumentation test trên emulator/thiết bị đã kết nối và có môi trường test. | Số test pass/fail, thiết bị và báo cáo Gradle. |
| Kiểm thử thủ công | Luồng giao diện, database, tác vụ nền và trường hợp lỗi. | Kịch bản đã chạy, kết quả và Logcat nếu phát sinh crash. |

Trên macOS/Linux, thay `.\gradlew.bat` bằng `./gradlew`. Khi dùng flavors, task có thể mang tên như `testDemoDebugUnitTest`. **Task thành công nhưng không có test được thực thi không thể xem là đã kiểm thử đầy đủ**; cần đọc báo cáo số test thực tế.

Ví dụ kiểm thử sau khi có APK mới:

1. Cài bản Debug lên thiết bị/emulator tương thích và mở màn hình Jetpack Compose.
2. Thêm một mục dữ liệu, thoát ứng dụng rồi mở lại để kiểm tra dữ liệu qua Room.
3. Xoay màn hình hoặc đưa ứng dụng vào nền để kiểm tra trạng thái ViewModel và vòng đời.
4. Ngắt mạng, tạo yêu cầu đồng bộ; kết nối lại để quan sát WorkManager thực thi theo ràng buộc đã cấu hình.
5. Theo dõi Logcat nếu app đóng bất ngờ. Stack trace runtime trong Logcat **không giống** `--stacktrace` của Gradle khi build lỗi.

## 8. Khi không tìm thấy hoặc không đối chiếu được đầu ra

| Hiện tượng | Hướng kiểm tra | Cách xử lý |
| --- | --- | --- |
| `gradlew.bat`/`./gradlew` không chạy | Đường dẫn hiện tại có `gradlew`, `gradlew.bat`, JAR và properties không? | Mở đúng root; kiểm tra và lấy lại Wrapper đáng tin cậy qua quy trình nhóm. |
| Không tải được Gradle distribution | `distributionUrl`, mạng/proxy, checksum phân phối, cache. | Kiểm tra URL/nguồn tải và thông báo lỗi; đừng tắt checksum chỉ để vượt lỗi. |
| JVM/AGP báo không tương thích | JDK thực tế của Gradle, phiên bản AGP, Gradle và Kotlin. | Đối chiếu yêu cầu công cụ và đổi cấu hình đúng nhóm phiên bản tương thích. |
| Android SDK/Build Tools chưa có | SDK path, `compileSdk`, license SDK. | Bổ sung SDK được yêu cầu, kiểm tra cấu hình SDK; không sửa phiên bản tùy tiện để tránh lỗi. |
| Không có task `:app:assembleDebug` | Tên module, plugin Android, flavor/variant. | Dùng `:app:tasks --all` hoặc xem module thực tế để chọn đúng task. |
| `BUILD SUCCESSFUL` nhưng không thấy APK | Sai module/thư mục/flavor hoặc task khác đã chạy. | Liệt kê `app/build/outputs` và xem log thay vì lấy artifact cũ từ nơi khác. |
| Có APK nhưng thời điểm quá cũ | Có thể bạn xem sai file hoặc Gradle cho rằng task `UP-TO-DATE`. | Ghi artifact làm mốc, chạy clean + assemble đúng variant và xem hash/metadata mới. |
| Hash khác dù cùng commit | Dependency giải quyết khác, môi trường build, timestamp, signing hoặc đầu vào sinh tự động. | So công cụ/variant rồi dùng APK Analyzer, tránh kết luận vội về mã Kotlin. |
| APK Debug chạy nhưng Release lỗi | R8, cấu hình build type, quyền, shrink resources, signing hoặc flavor. | Kiểm thử đúng bản Release và kiểm tra mapping/config liên quan. |
| Build thành công nhưng app crash | Lỗi lúc chạy chưa được build task phát hiện. | Dùng Logcat để điều tra exception và frame thuộc mã ứng dụng. |

Khi debug lỗi Gradle, `--stacktrace` tăng khả năng tìm nguyên nhân task thất bại, `--info` cung cấp log chi tiết hơn. Chế độ `--offline` chỉ nên dùng khi các dependency cần thiết đã có trong cache và Gradle distribution sẵn sàng; chế độ này không tự tạo những phụ thuộc còn thiếu.

## 9. Biên bản đối chiếu có thể gửi cho người khác

Một báo cáo ngắn nhưng đủ bằng chứng nên có:

| Nội dung | Ví dụ thông tin cần ghi |
| --- | --- |
| Mã nguồn | Commit hash, nhánh, trạng thái thay đổi chưa commit. |
| Môi trường | Hệ điều hành, JDK, Gradle Wrapper, AGP, SDK/Build Tools. |
| Lệnh | Chuỗi task và tùy chọn chính xác, ví dụ `:app:clean :app:assembleDebug`. |
| Kết quả build | `BUILD SUCCESSFUL` hoặc lỗi có stack trace liên quan. |
| Module/variant | `:app`/`debug` hoặc flavor đang dùng. |
| Hiện vật | Đường dẫn thật của APK/AAB, kích thước byte, SHA-256. |
| Metadata | `applicationId`, `versionCode`, `versionName`, manifest và signing khi cần. |
| So sánh | Hash của artifact mốc; khác biệt file/manifest nếu có. |
| Kiểm thử | Unit/instrumentation/lint hoặc kiểm thử thực tế đã chạy và kết quả. |
| Giới hạn | Điều chưa kiểm chứng, ví dụ chưa có thiết bị hoặc chưa kiểm thử offline. |

Không đưa thông tin bí mật, keystore, mật khẩu ký, token hay dữ liệu người dùng vào log và artifact được chia sẻ. Với bản phát hành, biên bản không thay thế quy trình phê duyệt ký và xuất bản.

## 10. Thực hành: dựng lại ứng dụng Android có Compose và Room

**Tình huống:** Bạn nhận dự án có `:app`, chưa dùng product flavor và đã có Wrapper. Nhóm muốn biết máy mới có build được APK Debug từ mã hiện tại, rồi dựng AAB Release để chuẩn bị kiểm thử phát hành. Không có hash hoặc kết quả Gradle cho trước; bạn phải tự thu được bằng chứng trên môi trường build thật.

**Yêu cầu:**

1. Viết lệnh kiểm tra phiên bản Gradle và clean build Debug bằng Wrapper trên Windows; ghi lệnh tương đương trên macOS/Linux.
2. Nêu đường dẫn **dự kiến** của APK Debug. Nếu tệp không có ở đó, phải làm gì trước khi kết luận build thất bại?
3. Ghi tối thiểu ba dữ kiện để đối chiếu APK vừa tạo với bản sao APK từ CI. Nếu hai hash trùng nhau, có thể kết luận gì? Nếu khác nhau thì sao?
4. Viết lệnh build AAB Release và giải thích vì sao không nên so trực tiếp SHA-256 của AAB với APK Debug.
5. Đề xuất hai bước kiểm tra artifact và hai bước kiểm thử tính năng, trong đó ít nhất một bước liên quan Compose, Room hoặc WorkManager.

### Tự đối chiếu sau khi làm

**Bước 1 — dùng đúng Wrapper:**

```powershell
.\gradlew.bat --version
.\gradlew.bat :app:clean :app:assembleDebug --console=plain --stacktrace
```

```bash
./gradlew --version
./gradlew :app:clean :app:assembleDebug --console=plain --stacktrace
```

**Bước 2 — tìm đúng APK:** thông thường là `app/build/outputs/apk/debug/app-debug.apk`. Nếu không thấy, xem log task, tên module/variant rồi liệt kê thư mục `app/build/outputs`. Không đoán rằng build thất bại hoặc tùy tiện sử dụng file cũ.

**Bước 3 — ghi bằng chứng:** đường dẫn, kích thước, SHA-256, commit và variant. Hash trùng nghĩa hai file đang so có cùng nội dung byte với độ tin cậy cực cao; hash khác có nghĩa nội dung byte khác, nhưng cần tìm nguyên nhân từ đầu vào/môi trường/build trước khi đánh giá hành vi ứng dụng.

**Bước 4 — build AAB:**

```powershell
.\gradlew.bat :app:bundleRelease --console=plain --stacktrace
```

```bash
./gradlew :app:bundleRelease --console=plain --stacktrace
```

AAB và APK Debug khác định dạng và variant nên phép so hash chéo không chứng minh sự tương đương.

**Bước 5 — xác minh:** mở APK Analyzer, đối chiếu manifest, application ID và thành phần đóng gói; xem metadata đầu ra nếu có. Cài APK Debug lên emulator, kiểm tra điều hướng Compose, thao tác lưu/đọc qua Room và/hoặc đồng bộ lại WorkManager khi có mạng. Nếu có bộ test, chạy task test phù hợp và đọc số test pass/fail.

## Ghi nhớ

Để **dựng lại và đối chiếu tệp đầu ra**, hãy thực hiện chuỗi:

**Xác định nguồn và môi trường → chạy Wrapper → chọn đúng task/variant → xác định APK/AAB → ghi kích thước/SHA-256/metadata → kiểm tra gói bằng APK Analyzer → kiểm thử trên thiết bị.**

Wrapper chuẩn hóa phiên bản Gradle. `clean` giúp loại bỏ đầu ra build cũ của module. SHA-256 đối chiếu nội dung byte của file cụ thể. Không bước nào tự đảm bảo cả bản dựng tái lập byte-for-byte, cấu hình phát hành hợp lệ và tính đúng đắn của ứng dụng.

### Tài liệu chính thức

- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): cách dùng Wrapper, các tệp kèm theo và xác thực checksum distribution.
- [Android Developers — Build your app from the command line](https://developer.android.com/build/building-cmdline): lệnh assemble, install, tìm variant và APK.
- [Android Developers — Build your app for release](https://developer.android.com/build/build-for-release): APK/AAB, ký và chuẩn bị phát hành.
- [Android Developers — Analyze your build with APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): manifest, DEX, tài nguyên và so sánh gói.
- [Android Developers — Build and test your Android App Bundle](https://developer.android.com/guide/app-bundle/test): tạo và thử APK từ bundle.



