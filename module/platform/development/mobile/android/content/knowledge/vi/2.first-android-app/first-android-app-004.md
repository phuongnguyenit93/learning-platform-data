# Chạy ứng dụng trên máy ảo với cấu hình thiết bị khác nhau

Khi xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, việc ứng dụng chạy được trên một màn hình trong Android Studio mới là bước đầu. Người dùng có thể sử dụng điện thoại nhỏ, điện thoại màn hình lớn, máy tính bảng và nhiều phiên bản Android khác nhau. **Android Emulator** giúp kiểm tra ứng dụng trên các cấu hình đó ngay trong máy phát triển, kể cả khi chưa có đủ thiết bị thật.

Bài học này hướng dẫn tạo, chạy và quản lý nhiều **Android Virtual Device (AVD)**; cài và mở ứng dụng; quan sát giao diện Compose khi kích thước màn hình hoặc phiên bản hệ điều hành thay đổi; nhận biết lỗi thường gặp. Đây là bước thực hành phù hợp trong dự án Android đầu tiên, đồng thời tạo nền tảng để kiểm thử luồng dữ liệu với ViewModel, Room hay WorkManager ở các bài nâng cao.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt Android Emulator, cấu hình thiết bị ảo (AVD), hồ sơ phần cứng và system image.
2. Tạo tối thiểu ba thiết bị ảo đại diện cho điện thoại nhỏ, điện thoại lớn và máy tính bảng.
3. Chạy ứng dụng từ Android Studio trên từng AVD, quan sát kết quả bằng giao diện, Logcat và các lệnh ADB cơ bản.
4. Kiểm tra giao diện Compose khi chuyển dọc/ngang, thay kích thước màn hình và mức phóng to chữ.
5. Xử lý những lỗi khởi động, cài đặt, cấu hình hoặc hiệu năng thường gặp của máy ảo.

**Điều kiện đầu vào:** Máy tính đã cài Android Studio; dự án Android dùng Kotlin và Jetpack Compose đã có cấu hình build hợp lệ. Bạn không cần có điện thoại Android thật để làm các bước chính.

## 2. Hiểu đúng về thiết bị ảo

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Android Emulator** | Phần mềm mô phỏng môi trường thực thi Android trên máy tính. | Cửa sổ Android có màn hình, nút nguồn, công cụ xoay và bộ điều khiển. |
| **Hardware profile** | Mô tả đặc điểm phần cứng và hình dạng thiết bị. | Điện thoại màn hình nhỏ, điện thoại lớn, máy tính bảng, máy gập. |
| **System image** | Hệ điều hành Android chạy bên trong máy ảo. | Một bản Android với API level và kiến trúc CPU tương ứng. |
| **AVD (Android Virtual Device)** | Một cấu hình máy ảo hoàn chỉnh kết hợp hardware profile, system image và các thiết lập khác. | `Phone_Small_API_X`, `Tablet_API_Y` (tên do bạn đặt). |
| **API level** | Mức API nền tảng Android, ảnh hưởng đến tính năng, quyền và hành vi hệ điều hành. | Mức API thấp nhất ứng dụng hỗ trợ hoặc mức mới hơn. |
| **ADB (Android Debug Bridge)** | Công cụ kết nối, kiểm tra và điều khiển thiết bị Android trong lúc phát triển. | `adb devices` để liệt kê thiết bị đang kết nối. |

**Một AVD là một môi trường có dữ liệu riêng.** Nếu bạn cài ứng dụng trên ba AVD thì mỗi máy ảo giữ trạng thái, dữ liệu ứng dụng và cấu hình hệ thống của nó. Cùng một hardware profile cũng có thể tạo nhiều AVD với các system image khác nhau.

Không nên nhầm ba thông số của dự án:

- `minSdk`: API level thấp nhất mà phiên bản ứng dụng được cấu hình hỗ trợ. AVD dùng để chạy app phải có API level **không thấp hơn** mức này.
- `targetSdk`: API level mà ứng dụng nhắm đến về hành vi và khả năng tương thích; không phải yêu cầu rằng máy ảo phải chạy đúng mức đó.
- `compileSdk`: API được dùng để biên dịch mã nguồn; không phải phiên bản hệ điều hành của AVD đang chạy.

Ví dụ, nếu ứng dụng có `minSdk = 26` thì AVD API 25 không phải môi trường hợp lệ để cài phiên bản ứng dụng đó, trong khi AVD API 26 hoặc các mức API cao hơn có thể được lựa chọn.

## 3. Chuẩn bị Android Studio và máy tính

Trước khi tạo AVD:

1. Mở dự án trong **Android Studio** và bảo đảm quá trình **Gradle Sync** hoàn tất.
2. Vào **Tools → SDK Manager**, kiểm tra SDK Platform và system image phù hợp đã được tải về. Nếu chưa có, chọn tải image cần dùng; bước này cần kết nối mạng.
3. Kiểm tra thành phần **Android Emulator** trong nhóm SDK Tools. Tên hoặc vị trí tùy chọn có thể thay đổi nhẹ giữa các phiên bản Android Studio.
4. Bảo đảm máy tính còn đủ bộ nhớ RAM, dung lượng đĩa và hỗ trợ tăng tốc ảo hóa. Trên Windows, cần bật tính năng ảo hóa CPU trong BIOS/UEFI và sử dụng cơ chế hypervisor tương thích với phiên bản Emulator đang cài.
5. Xem lại `minSdk` của module ứng dụng để lựa chọn system image có API level phù hợp.

Khi tải system image, chú ý kiến trúc CPU. Trên máy tính Intel/AMD, image `x86_64` thường phù hợp; với máy sử dụng CPU ARM64, nên chọn image tương thích với hệ thống đang dùng nếu Android Studio cung cấp. Khả năng chạy và tốc độ phụ thuộc vào hệ điều hành, hypervisor và image được chọn.

**Các loại image thường gặp:**

| System image | Khi nào chọn |
| --- | --- |
| Android/AOSP | Kiểm thử tính năng Android cơ bản, không giả định có dịch vụ Google. |
| Google APIs | Kiểm thử môi trường có các API/dịch vụ Google được cung cấp trong image; không đồng nghĩa chắc chắn có ứng dụng Play Store. |
| Google Play | Khi cần thử luồng sử dụng Play Store hoặc môi trường có Play Store; chọn hardware profile hỗ trợ Play Store. |

Nếu ứng dụng của bạn không dùng dịch vụ Google, một image Android phù hợp API có thể đủ. Nếu ứng dụng dựa vào Google Play services, hãy chọn loại image đáp ứng yêu cầu đó. Không suy ra rằng mọi AVD đều có Play Store chỉ vì chạy Android Emulator.

## 4. Tạo thiết bị ảo thứ nhất

Thao tác trong Android Studio:

1. Mở **Tools → Device Manager** (hoặc cửa sổ **Device Manager** trên thanh công cụ, tùy phiên bản).
2. Chọn **Create Virtual Device** hoặc nút thêm thiết bị.
3. Trong danh sách hardware profile, chọn một điện thoại cỡ nhỏ hoặc trung bình. Xem kích thước màn hình, độ phân giải và mật độ điểm ảnh hiển thị trong cửa sổ cấu hình.
4. Chọn system image có API level **từ `minSdk` trở lên**. Nếu có biểu tượng tải xuống, tải image trước.
5. Đặt tên dễ nhận biết, ví dụ `Phone_Compact_API_<level>`, trong đó `<level>` là API level bạn thực sự chọn.
6. Kiểm tra các tùy chọn về hướng màn hình ban đầu, bộ nhớ và đồ họa; có thể giữ mặc định nếu chưa có nhu cầu cụ thể.
7. Hoàn tất bằng **Finish**. Thiết bị mới xuất hiện trong Device Manager; nhấn nút chạy để khởi động.

Lần khởi động đầu tiên có thể cần nhiều tài nguyên hơn các lần sau vì Android phải tạo và khởi tạo dữ liệu. Khi xuất hiện màn hình chính của Android, máy ảo đã sẵn sàng nhận ứng dụng.

### 4.1. Mở rộng thành bộ thiết bị kiểm thử

Tạo thêm hai AVD với mục tiêu kiểm thử khác nhau. Ma trận dưới đây là **đề xuất**, kích thước thực tế phụ thuộc hardware profile:

| AVD | Cấu hình gợi ý | Mục tiêu kiểm thử |
| --- | --- | --- |
| **A — Điện thoại nhỏ** | Điện thoại có vùng hiển thị hẹp, hệ thống Android tại API level thấp được dự án hỗ trợ. | Kiểm tra chữ, nút, danh sách và quyền tương thích với API cũ. |
| **B — Điện thoại lớn** | Điện thoại màn hình lớn, system image Android mới hơn đang có trong SDK. | Kiểm tra giao diện dọc/ngang, thanh trạng thái, thanh điều hướng và hành vi Android mới. |
| **C — Máy tính bảng** | Hardware profile Tablet, system image được hỗ trợ, thử cả chế độ ngang. | Kiểm tra khoảng trống, khả năng hiển thị nhiều cột và bố cục màn hình rộng. |

Nếu cần thử máy gập, có thể tạo AVD thứ tư từ profile Foldable khi bộ SDK của bạn cung cấp. Không cần chạy tất cả máy ảo đồng thời: mở lần lượt sẽ giúp giảm tải RAM.

**Đừng chọn ba AVD chỉ khác tên.** Mỗi AVD nên thay đổi ít nhất một yếu tố có ý nghĩa: kích thước màn hình, mật độ điểm ảnh, API level, hình dạng thiết bị hoặc hệ điều hướng.

### 4.2. Độ phân giải px khác kích thước dp

Giao diện Compose thường dùng đơn vị **dp** để diễn đạt kích thước, trong khi thông số phần cứng có thể hiển thị bằng **px**. Cùng độ phân giải pixel nhưng mật độ khác nhau có thể cho vùng hiển thị tính bằng dp khác nhau.

Công thức gần đúng:

```text
dp = px / (densityDpi / 160)
```

Ví dụ, chiều ngang 1080 px ở mật độ 480 dpi tương đương khoảng 360 dp. Đây chỉ là phép quy đổi kích thước; vùng nội dung thực tế còn chịu ảnh hưởng của thanh trạng thái, thanh điều hướng, phần cắt màn hình và các vùng đệm mà ứng dụng áp dụng.

Vì vậy, để kiểm tra bố cục, cần quan sát **độ rộng dp hữu dụng** của màn hình đang chạy, không chỉ nhìn con số pixel ghi trên tên thiết bị.

## 5. Chạy ứng dụng trên từng AVD

Khi dự án đã build được:

1. Trong Device Manager, khởi động AVD **A** và đợi Android vào màn hình chính.
2. Ở thanh công cụ Android Studio, chọn **run configuration** của module ứng dụng (thường là `app`).
3. Chọn AVD **A** trong danh sách thiết bị đích.
4. Nhấn **Run** (biểu tượng tam giác) hoặc dùng lệnh **Run 'app'**. Android Studio build, cài APK và mở Activity khởi chạy trên AVD.
5. Xác nhận màn hình ứng dụng hiển thị, nội dung đọc được và có thể chạm vào các thành phần tương tác.
6. Quan sát **Logcat** theo đúng thiết bị và tiến trình của ứng dụng. Nếu app thoát đột ngột, đọc thông tin exception và stack trace thay vì chỉ kết luận “máy ảo bị lỗi”.
7. Dừng phiên chạy nếu cần, khởi động AVD **B** rồi chọn lại thiết bị đích và chạy. Lặp lại với **C**.

Có thể xem toàn bộ các AVD đã tạo trong Device Manager. Một AVD đang được chọn trong danh sách chưa chắc là thiết bị đích của lần Run tiếp theo; luôn kiểm tra **device selector** trước khi nhấn Run.

### 5.1. Kiểm tra bằng ADB

Mở **Terminal** trong Android Studio. Các lệnh sau chỉ đọc trạng thái thiết bị:

```bash
adb devices -l
adb -s emulator-5554 shell getprop ro.build.version.sdk
adb -s emulator-5554 shell wm size
adb -s emulator-5554 shell wm density
```

- `adb devices -l` liệt kê thiết bị đang kết nối và mã nhận diện của chúng.
- `ro.build.version.sdk` trả về API level đang chạy.
- `wm size` trả về kích thước màn hình mà hệ thống báo cáo.
- `wm density` trả về mật độ màn hình đang dùng.

**Lưu ý:** `emulator-5554` chỉ là mã minh họa. Hãy thay bằng serial thực sự xuất hiện từ `adb devices -l`. Nếu chỉ có một thiết bị kết nối, có thể bỏ `-s <serial>`; khi có nhiều thiết bị, nên chỉ định rõ để tránh thao tác sai máy.

Ví dụ kết quả quan sát:

```text
$ adb devices -l
List of devices attached
emulator-5554 device product:... model:... device:...

$ adb -s emulator-5554 shell getprop ro.build.version.sdk
<API level của image đang chạy>
```

Các dấu `...` và dòng trong ngoặc nhọn trên chỉ minh họa cấu trúc đầu ra, không phải dữ liệu cố định để so với mọi AVD.

## 6. Ví dụ Compose: kiểm tra bố cục theo độ rộng

Để thấy rõ giá trị của việc thử nhiều máy ảo, bạn có thể dùng một màn hình Compose đơn giản. Màn hình này đặt nội dung **theo chiều dọc** khi chiều rộng nhỏ hơn 600 dp và chuyển sang **hai vùng ngang** khi đủ rộng. Đây là ngưỡng minh họa cho bài thực hành; khi làm sản phẩm thật, cần chọn ngưỡng phù hợp nội dung, cấu trúc UI và hướng dẫn adaptive layout đang áp dụng.

Trong dự án Compose có Material 3, thêm một file Kotlin vào gói giao diện hoặc đặt các hàm dưới đây trong tệp màn hình hiện có:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AdaptiveDemoScreen() {
    var taps by rememberSaveable { mutableIntStateOf(0) }

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        if (maxWidth >= 600.dp) {
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                IntroPanel(modifier = Modifier.weight(1f))
                CounterPanel(
                    taps = taps,
                    onTap = { taps++ },
                    modifier = Modifier.weight(1f)
                )
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                IntroPanel(modifier = Modifier.fillMaxWidth())
                CounterPanel(
                    taps = taps,
                    onTap = { taps++ },
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}

@Composable
private fun IntroPanel(modifier: Modifier) {
    Column(modifier = modifier) {
        Text(
            text = "Ứng dụng Android đầu tiên",
            style = MaterialTheme.typography.headlineSmall
        )
        Text(text = "Kiểm tra màn hình trên nhiều thiết bị ảo.")
    }
}

@Composable
private fun CounterPanel(
    taps: Int,
    onTap: () -> Unit,
    modifier: Modifier
) {
    Column(modifier = modifier) {
        Text(text = "Số lần nhấn: $taps")
        Button(onClick = onTap) {
            Text("Tăng bộ đếm")
        }
    }
}
```

Trong phần `setContent` của Activity, hiển thị `AdaptiveDemoScreen()` bên trong theme Compose đang dùng:

```kotlin
setContent {
    MaterialTheme {
        AdaptiveDemoScreen()
    }
}
```

Nếu dự án đã có ứng dụng và theme riêng, giữ lại theme đó và chỉ thay composable màn hình dùng để thực hành; đoạn ví dụ không yêu cầu đổi cấu trúc dự án.

**Các điểm cần quan sát:**

- Trên AVD điện thoại nhỏ, tiêu đề và bộ đếm nằm lần lượt **trên/dưới**.
- Trên AVD có chiều rộng nội dung đủ lớn (thường là tablet ở chế độ ngang), hai vùng được đặt **cạnh nhau**.
- Nhấn nút vài lần rồi xoay màn hình. `rememberSaveable` giúp lưu giá trị bộ đếm qua những lần tái tạo Activity thông thường do thay đổi cấu hình. Việc xóa dữ liệu hoặc gỡ ứng dụng vẫn làm mất trạng thái này.
- Khi xoay, điều kiện `maxWidth >= 600.dp` được đánh giá theo độ rộng hiện tại; một điện thoại ở chế độ ngang cũng có thể đủ rộng để chuyển bố cục.

**Vì sao dùng `BoxWithConstraints`?** Nó cung cấp giới hạn không gian thực tế của vùng mà composable được cấp, thay vì suy đoán loại thiết bị chỉ dựa vào tên model. Cách này thích hợp để minh họa rằng bố cục nên thích ứng với không gian hiển thị. Với ứng dụng lớn, kiến trúc UI thích ứng có thể kết hợp window size classes và những thành phần adaptive chuyên dụng.

### 6.1. Kiểm thử thay đổi hướng màn hình

Trong cửa sổ Emulator, dùng các nút **Rotate Left/Right** trên thanh công cụ. Thực hiện:

1. Ở chế độ dọc, chụp hoặc ghi nhận vị trí của hai vùng nội dung.
2. Nhấn nút tăng bộ đếm ba lần.
3. Xoay ngang; kiểm tra bố cục thay đổi khi đủ rộng và bộ đếm vẫn là 3.
4. Xoay về dọc; xác nhận chữ không bị cắt, nút vẫn thao tác được.
5. Lặp lại với tablet. Với một số hardware profile, công cụ hoặc cách máy ảo chuyển tư thế có thể khác; hãy quan sát trạng thái thực sự sau khi xoay.

Trên màn hình nhỏ, cần kiểm tra cả nội dung sát mép trên/dưới để phát hiện việc bị che bởi thanh trạng thái, thanh điều hướng hoặc bàn phím. Bài demo ngắn nên chưa có dữ liệu dài; trong ứng dụng thực, màn hình nhiều nội dung còn cần khả năng cuộn phù hợp.

## 7. Ma trận kiểm thử và cách ghi kết quả

Không chỉ ghi “app mở được”. Hãy chạy một tập thao tác giống nhau trên từng AVD để tìm khác biệt một cách có hệ thống.

| Tình huống | A — Điện thoại nhỏ | B — Điện thoại lớn | C — Tablet |
| --- | --- | --- | --- |
| Cài và mở ứng dụng thành công | Kiểm tra | Kiểm tra | Kiểm tra |
| Tiêu đề, nút không bị cắt hoặc tràn | Kiểm tra | Kiểm tra | Kiểm tra |
| Nhấn nút làm giá trị tăng chính xác | Kiểm tra | Kiểm tra | Kiểm tra |
| Xoay màn hình, kiểm tra trạng thái bộ đếm | Kiểm tra | Kiểm tra | Kiểm tra |
| Quan sát bố cục thích ứng theo độ rộng | Một cột dự kiến | Theo độ rộng thực tế | Hai vùng nếu đủ rộng |
| Tăng cỡ chữ trong Settings để kiểm tra khả năng đọc | Kiểm tra | Kiểm tra | Kiểm tra |
| Ghi API level và mật độ hiển thị từ ADB | Ghi lại | Ghi lại | Ghi lại |

**Cách thực hiện:** Với từng AVD, ghi phiên bản Android, API level, hướng màn hình, kết quả mong đợi, kết quả quan sát và ảnh chụp nếu có lỗi. Có thể dùng bảng nhật ký:

| AVD / API | Bước tái hiện | Mong đợi | Thực tế | Kết luận |
| --- | --- | --- | --- | --- |
| A / [API đã chọn] | Mở app ở chế độ dọc | Một cột, nút đủ rộng | [Điền sau khi chạy] | PASS/FAIL |
| C / [API đã chọn] | Xoay ngang sau 3 lần nhấn | Hai vùng nếu đủ rộng, bộ đếm bằng 3 | [Điền sau khi chạy] | PASS/FAIL |

Để kiểm tra cỡ chữ, mở **Settings → Display** hoặc mục cài đặt kích thước hiển thị/phông chữ tương ứng trên phiên bản Android đang dùng, tăng cỡ chữ rồi quay lại ứng dụng. Không dựa vào tên mục tuyệt đối vì giao diện Settings thay đổi giữa các system image.

Để kiểm tra kết nối mạng, bạn có thể mở một trang web trong trình duyệt của máy ảo trước khi kết luận lỗi API đến từ mã ứng dụng. Với tính năng lưu trữ hoặc đồng bộ sau này, có thể sử dụng các điều khiển mạng của Emulator để tái hiện tình huống mất mạng, sau đó kiểm tra trạng thái trong Room và công việc nền của WorkManager. Phần đó thuộc phạm vi kiểm thử chức năng sâu hơn, không phải điều kiện hoàn thành bài chạy app đầu tiên.

## 8. Quản lý dữ liệu, khởi động và tài nguyên AVD

Trong Device Manager hoặc menu mở rộng của từng AVD, bạn thường gặp các thao tác:

| Tác vụ | Tác dụng | Khi dùng |
| --- | --- | --- |
| **Stop/Close** | Tắt phiên Emulator. | Sau khi đã kiểm thử xong thiết bị. |
| **Cold Boot** | Khởi động lại hệ điều hành ảo từ trạng thái tắt thay vì tiếp tục snapshot khởi động nhanh. | Khi màn hình khởi động hoặc trạng thái hệ thống không ổn định. |
| **Quick Boot / Snapshot** | Lưu và khôi phục trạng thái máy ảo để khởi động nhanh. | Trong vòng lặp phát triển hằng ngày nếu trạng thái ổn định. |
| **Wipe Data** | Xóa dữ liệu người dùng của AVD và đưa về trạng thái ban đầu. | Khi cần môi trường sạch hoặc dữ liệu của máy ảo bị hỏng. |
| **Edit** | Điều chỉnh cấu hình hỗ trợ bởi AVD. | Khi thay đổi các tùy chọn phần cứng hoặc đồ họa. |
| **Duplicate** (nếu có) | Tạo cấu hình AVD mới dựa trên cấu hình cũ. | Khi muốn so sánh thêm một biến cấu hình. |

**Wipe Data là thao tác làm mất dữ liệu bên trong AVD**, bao gồm ứng dụng cài thêm, dữ liệu ứng dụng và thiết lập cá nhân của máy ảo. Chỉ dùng khi thật sự cần môi trường sạch và đã lưu kết quả kiểm thử cần giữ.

Tốc độ của máy ảo phụ thuộc RAM, CPU, ảo hóa phần cứng và cấu hình đồ họa máy tính. Nếu máy chậm, ưu tiên đóng AVD không dùng, giảm số thiết bị chạy cùng lúc và chọn image phù hợp. Không nên đánh giá tốc độ thực tế của sản phẩm chỉ từ Emulator: để đo hiệu năng chính xác và kiểm tra các đặc tính phần cứng, cần bổ sung kiểm thử trên thiết bị thật.

## 9. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Không tạo được AVD, không thấy system image | Chưa tải SDK/image hoặc bộ lọc thiết bị không phù hợp. | Mở SDK Manager để tải image; chọn image có API và kiến trúc tương thích. |
| Emulator không khởi động, báo lỗi tăng tốc/ảo hóa | Chưa bật virtualization, thiếu hypervisor phù hợp hoặc xung đột cấu hình hệ thống. | Kiểm tra virtualization trong BIOS/UEFI, hướng dẫn tăng tốc Emulator của Android Studio cho hệ điều hành đang dùng; khởi động lại máy nếu vừa đổi cấu hình. |
| Máy ảo khởi động rất chậm | Thiếu RAM/CPU, image nặng hoặc tăng tốc chưa hoạt động. | Đóng bớt AVD và ứng dụng nặng; kiểm tra tăng tốc phần cứng và cấu hình đồ họa. |
| Android Studio không thấy thiết bị | AVD chưa boot xong, ADB chưa nhận hoặc phiên kết nối lỗi. | Xem Device Manager và `adb devices -l`; đợi máy ảo vào màn hình chính, thử kết nối lại. |
| Build thành công nhưng không cài được APK | API level AVD thấp hơn `minSdk` hoặc khác biệt cấu hình bản build. | So sánh thông báo lỗi cài đặt, API level của image và `minSdk`. |
| Ứng dụng mở rồi đóng ngay | Lỗi runtime của app, quyền, tài nguyên hoặc dữ liệu. | Chọn đúng tiến trình trong Logcat; đọc exception/stack trace và sửa lỗi ứng dụng. |
| Ứng dụng hiển thị sai bố cục | Vùng dp hữu dụng hẹp, font lớn, hướng màn hình khác hoặc UI có kích thước cố định. | So sánh các AVD, quan sát `maxWidth` và kiểm tra thành phần có bị cắt/tràn. |
| Emulator bị màn hình đen hoặc trạng thái kỳ lạ sau khi mở lại | Snapshot lỗi hoặc cấu hình đồ họa không phù hợp. | Thử Cold Boot; kiểm tra chế độ graphics. Chỉ cân nhắc Wipe Data khi cần và đã chấp nhận mất dữ liệu AVD. |

Với lỗi do ứng dụng, ưu tiên tìm nguyên nhân trong **Build Output** và **Logcat**. Với lỗi của chính Emulator, xem thông báo trong Device Manager, SDK Manager và cấu hình hypervisor. Hai nhóm lỗi này cần cách xử lý khác nhau.

## 10. Bài thực hành tự làm

**Nhiệm vụ:** Chạy một ứng dụng Kotlin/Compose trên ba AVD có cấu hình khác nhau và lập nhật ký kết quả.

**Đầu vào:** Dự án Android đầu tiên đang build được; Android Studio và SDK; mã giao diện `AdaptiveDemoScreen` ở mục 6 hoặc một màn hình Compose sẵn có có thành phần tương tác.

**Các bước:**

1. Xác định `minSdk` của dự án; tạo AVD **A** là điện thoại hẹp có API level hợp lệ.
2. Tạo AVD **B** là điện thoại lớn dùng một API level khác hoặc mới hơn; tạo AVD **C** là tablet.
3. Chạy cùng một bản ứng dụng trên **A**, **B** và **C**. Ghi lại API level, kích thước màn hình và mật độ qua ADB.
4. Trên mỗi AVD, thực hiện cùng chuỗi thao tác: mở app → nhấn bộ đếm ba lần → xoay ngang → xoay dọc → tăng cỡ chữ → kiểm tra lại.
5. Điền bảng nhật ký ở mục 7. Nếu phát hiện lỗi, chụp màn hình và ghi rõ thiết bị, hướng màn hình, thao tác tái hiện và hành vi thực tế.
6. Đóng các AVD sau khi hoàn thành; tránh Wipe Data chỉ để kết thúc buổi thực hành.

**Tiêu chí hoàn thành:**

- Có ba AVD hợp lệ, khác nhau theo kích thước hoặc API level và mở được vào màn hình Android.
- Cùng một ứng dụng được cài và khởi chạy thành công trên cả ba AVD.
- Nhật ký thể hiện đủ cấu hình, thao tác, kết quả mong đợi và kết quả thực tế.
- Giải thích được vì sao một màn hình có thể hiển thị một cột trên điện thoại nhưng hai vùng trên tablet.
- Nếu gặp lỗi, phân loại được lỗi **build/cài đặt**, **ứng dụng** hay **emulator** dựa trên bằng chứng.

### Câu hỏi tự kiểm tra

1. Chỉ đổi tên AVD mà giữ nguyên hardware profile và system image có giúp kiểm thử thêm điều kiện màn hình mới không?
2. Vì sao API level của system image phải phù hợp với `minSdk`?
3. Khi màn hình có cùng 1080 px chiều rộng, hai thiết bị có thể cho bố cục Compose khác nhau không?
4. Trong lúc chạy trên hai AVD, làm thế nào để bảo đảm lệnh ADB gửi đúng máy?
5. Cold Boot khác Wipe Data như thế nào?
6. Nếu app thoát ngay sau khi mở nhưng Android Emulator vẫn hoạt động bình thường, nên xem thông tin ở đâu trước?

**Gợi ý đối chiếu:** (1) Không, nếu không đổi điều kiện kiểm thử đáng kể. (2) Hệ điều hành phải hỗ trợ mức API tối thiểu của app. (3) Có, do mật độ, phần không gian hệ thống chiếm dụng và giới hạn bố cục. (4) Kiểm tra `adb devices` rồi dùng `-s` với serial cụ thể. (5) Cold Boot khởi động lại hệ điều hành ảo, còn Wipe Data xóa dữ liệu người dùng trên AVD. (6) Xem Logcat, exception và stack trace của ứng dụng.

## 11. Ghi nhớ

- **Một lần chạy trên một AVD chưa đại diện cho toàn bộ thiết bị Android.** Ít nhất hãy thử màn hình hẹp, màn hình rộng và hơn một phiên bản Android phù hợp.
- Luôn phân biệt **kích thước px**, **độ rộng dp** và **API level**. Mỗi yếu tố kiểm tra một khía cạnh khác nhau.
- Chạy và ghi nhận cùng một chuỗi thao tác trên mỗi AVD để so sánh có căn cứ.
- Android Emulator phù hợp cho phát triển, gỡ lỗi và kiểm tra giao diện sớm; thiết bị thật vẫn cần thiết cho các bước đánh giá cuối, đặc biệt với hiệu năng, cảm biến và hành vi phần cứng.

**Tài liệu tham khảo chính thức:** [Manage AVDs](https://developer.android.com/studio/run/managing-avds) và [Run apps on the Android Emulator](https://developer.android.com/studio/run/emulator) trên Android Developers.
