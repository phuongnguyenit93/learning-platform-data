# Chạy luồng trên thiết bị thật, máy ảo và nhiều API level

Một ứng dụng ghi chú Android có thể vượt toàn bộ unit test nhưng vẫn gặp lỗi trên thiết bị người dùng: nút **Lưu** bị che bởi bàn phím trên điện thoại nhỏ, dialog quyền thông báo khác nhau giữa các phiên Android, ghi chú mới tạo offline không xuất hiện sau khi hệ thống hủy tiến trình, hoặc màn hình tablet hiển thị hai pane nhưng nút Back lại xóa bản nháp. **Chạy một UI test xanh trên một emulator không chứng minh toàn bộ luồng đã hoạt động trên các thiết bị mà ứng dụng hỗ trợ.**

Bài thuộc chương **Kiểm thử giao diện** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel/StateFlow**, lưu **Room**, xử lý offline-first và đồng bộ bằng **WorkManager**, kiểm thử thiết bị, đo hiệu năng và phát hành qua **Google Play**. Chúng ta sẽ thiết kế, triển khai và vận hành một **ma trận kiểm thử luồng** trên **emulator, thiết bị Android thật và nhiều API level** — không chỉ viết assertion cho một Composable.

Tình huống xuyên suốt: người dùng đăng nhập tài khoản A, tạo ghi chú **“Cà phê sáng”** khi offline, thoát khỏi ứng dụng, quay lại xem và sửa, kết nối mạng để đồng bộ, lưu trữ ghi chú, thử Back với bản nháp chưa lưu và chuyển sang tài khoản B mà **không thấy dữ liệu A**.

**Bất biến trọng tâm:** dù thiết bị là máy ảo hay máy thật, chạy ở API thấp hoặc cao trong phạm vi hỗ trợ, người dùng phải **lưu đúng dữ liệu vào Room, nhìn thấy đúng trạng thái UI, giữ được thay đổi qua lifecycle và không đồng bộ sai account**. Những khác biệt hợp lệ giữa API levels được kiểm bằng **nhánh kỳ vọng rõ ràng**, không dùng một assertion thiếu ngữ cảnh cho mọi máy.

> **Phạm vi phiên bản:** Nội dung minh họa Compose UI testing và AndroidX Test trên các bản API mà ứng dụng chọn hỗ trợ. Theo tài liệu Android Developers được đối chiếu ngày **15/12/2026**, API môi trường kiểm thử Compose **v2** đã được giới thiệu và các API môi trường v1 được khuyến nghị chuyển dần; Gradle **build-managed devices** hỗ trợ các máy ảo được khai báo từ **API 27 trở lên**. Khi áp dụng, kiểm BOM/AndroidX Compose, Android Gradle Plugin (AGP), `minSdk`, `targetSdk` và system images thực tế, không sao chép nguyên cấu hình cho một dự án chưa xác định phiên bản.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **unit test**, **Compose component test**, **Activity/navigation integration test** và **end-to-end journey trên máy thật**.
2. Chọn ma trận kết hợp **API level, loại thiết bị, kích thước cửa sổ, density, ngôn ngữ, Google Play services và trạng thái mạng**.
3. Giải thích emulator kiểm tốt điều gì và những lỗi chỉ thiết bị vật lý/OEM mới bộc lộ.
4. Dùng **AndroidX Test / AndroidJUnit4**, **Compose semantics**, test tags và các thao tác tìm–chạm–gõ–assert.
5. Chạy test Compose bằng API môi trường **v2** và hiểu khác biệt đồng bộ coroutine so với v1.
6. Phân biệt test composable độc lập với test khởi chạy **MainActivity** thật.
7. Dùng fixture và dependency injection để khởi động test trên trạng thái đã biết.
8. Không dùng `Thread.sleep` hoặc đợi HTTP ngẫu nhiên để chữa UI test flaky.
9. Kiểm luồng tạo, sửa, tìm, archive ghi chú với **Room state** và **outbox**.
10. Thử offline, network recovery, WorkManager retry và xác nhận ACK server.
11. Phân biệt Activity recreation, process death, force-stop và reinstall/clear-data.
12. Kiểm dialog quyền, Photo Picker/SAF, notification, bàn phím, Back, edge-to-edge và vùng insets theo API.
13. Kiểm màn hình nhỏ, tablet, foldable, rotation, font scale, dark mode và TalkBack.
14. Chạy instrumentation tests bằng Android Studio, ADB/Gradle và **Gradle Managed Devices**.
15. Tổ chức ma trận CI gồm smoke tests trên PR và kiểm thử rộng trên nightly/release.
16. Thu thập logcat, screenshots, test reports, video và thông số thiết bị để tái hiện failure.
17. Thiết kế triage giúp phân biệt lỗi ứng dụng, test harness, mạng/backend và giới hạn emulator.
18. Đưa ra quyết định phát hành dựa trên **độ phủ rủi ro và bằng chứng**, không chỉ một tỷ lệ “100% pass” thiếu ma trận.

## 2. “Luồng” khác với một lần chạm nút

Một UI test đơn giản:

```text
Nhấn "Lưu" → thấy snackbar "Đã lưu"
```

Có giá trị nhưng chưa chứng minh dữ liệu đã được ghi và còn nguyên sau khi Activity/process bị hủy.

Một **luồng xuyên tầng** của sổ tay:

```mermaid
flowchart TD
    A["Mở app / đăng nhập A"] --> B["Tắt mạng, mở Editor"]
    B --> C["Gõ Cà phê sáng"]
    C --> D["Nhấn Lưu"]
    D --> E["Room transaction: note + outbox"]
    E --> F["Danh sách thấy note offline"]
    F --> G["Đưa app ra nền / process restart"]
    G --> H["Mở lại, note vẫn tồn tại"]
    H --> I["Có mạng, WorkManager sync"]
    I --> J["Server ACK đúng account/revision"]
    J --> K["Archive note"]
    K --> L["Ẩn khỏi ACTIVE, hiện trong Archived"]
    L --> M["Logout A, login B"]
    M --> N["Không thấy note A"]
```

### Điểm cần assert theo từng lớp

| Bước | UI test nhìn thấy | Nguồn dữ liệu cần đối soát |
| --- | --- | --- |
| Gõ title | Text field có “Cà phê sáng” | State Editor/semantics |
| Nhấn Lưu | Quay về danh sách hoặc hiện trạng thái local saved | Room note tồn tại |
| Offline | Nhãn “Chờ đồng bộ” | Room outbox `PENDING` |
| Mở lại | Note vẫn xuất hiện | Room file-backed không mất |
| Online | Nhãn chuyển synced khi có ACK | Worker/backend/idempotency |
| Archive | Note biến mất khỏi danh sách thường | Room `ARCHIVED`, outbox |
| Màn Archived | Note có thể khôi phục | ID/owner không đổi |
| B login | Không nhìn thấy note A | Account-scoped query/credentials |

**Một snackbar “Đã lưu” không đủ chứng minh Room đã commit.** Kết hợp quan sát UI với repository/DB hoặc fake backend ở tầng kiểm thử thích hợp.

## 3. Bốn cấp kiểm thử phải phối hợp

| Cấp | Môi trường | Chứng minh | Ví dụ |
| --- | --- | --- | --- |
| Unit test | JVM, không cần Android UI | Reducer, normalize, retry classification | `SaveResult`, conflict rule |
| Compose component test | Instrumented Compose test trên thiết bị/emulator | Render và tương tác của composable với fake state | Editor nhập title Việt |
| Activity/integration test | Test runner mở app Activity, có navigation/DI | UI + ViewModel + Room + test backend | Save → list → detail |
| Device end-to-end journey | Thiết bị/OS và các tích hợp thực phù hợp | Inset, lifecycle, permission, network, OEM | Offline → restart → sync |

### Tránh hai thái cực

- **Chỉ unit test:** không phát hiện nút Lưu bị che hoặc IME Back xử lý sai.
- **Chỉ E2E thật:** test chậm, khó tái lập, lỗi khó định vị, không kiểm đủ nhánh race.

Hướng tốt: **nhiều unit/component tests nhanh**, một số integration tests trung bình, và **ít nhưng quan trọng** các journey chạy trên ma trận thiết bị.

## 4. Xác định “thiết bị hỗ trợ” trước khi chọn máy test

Ma trận không nên bắt đầu bằng việc chọn vài tên điện thoại quen thuộc. Trước tiên xem:

- `minSdk` của app và API level thấp nhất người dùng thực được hỗ trợ.
- `targetSdk`/`compileSdk` vì thay đổi hành vi có thể phụ thuộc cả OS lẫn target.
- ABI/CPU đang phát hành (`arm64-v8a`, `x86_64`, v.v.).
- Kích thước màn hình, density, font scale, navigation mode, orientation.
- Có cần Play Store/Google Play services hay app chạy trên AOSP không?
- Có dùng camera, Bluetooth, fingerprint, notifications, location, Photo Picker, SAF không?
- Có cần WorkManager/Room hoạt động khi offline trong thời gian dài không?
- Người dùng chủ yếu là smartphone, tablet, thiết bị màn gập hay thiết bị rugged của OEM?
- Có yêu cầu thiết bị RAM thấp hoặc hiệu năng yếu không?

### Công thức lựa chọn

```text
Test matrix = supported OS × high-risk features
              × device classes × environment states
```

Không cần chạy **mọi** tổ hợp 8×8×8 nếu chi phí vượt khả năng. Cần chọn các **giao điểm rủi ro cao** và luôn có độ phủ tối thiểu.

## 5. API level, Android version và targetSdk khác nhau

| Khái niệm | Ý nghĩa | Điểm test |
| --- | --- | --- |
| `minSdk` | API thấp nhất app cho phép cài | Có chạy và hiển thị đúng trên máy thấp nhất không? |
| `compileSdk` | Bộ API dùng để biên dịch | Code có tương thích khai báo SDK và thư viện? |
| `targetSdk` | App chủ động áp các quy tắc tương thích mới | OS có bật hành vi mới theo target không? |
| **Device API level** | API thực đang chạy trên máy/emulator | Quyền, system bars, IME, services có khác không? |
| **Manufacturer/OEM** | Bản Android tùy biến trên thiết bị | Background restrictions, launcher, camera/provider |
| **Play services/Store** | Thành phần Google tùy system image | Login, Billing, Play services, cập nhật theo Play |

Hai thiết bị **cùng API 34** có thể khác về WebView, OEM battery settings, navigation/IME và Play services. Một máy API 35 nhưng app target 34 cũng có thể khác về tương thích so với app target 35. Vì vậy bug report phải ghi **cả device API và targetSdk**.

## 6. Ma trận API level mẫu cho ứng dụng sổ tay

Giả sử dự án minh họa hỗ trợ API 26 trở lên, có Compose/Room/WorkManager phù hợp với minSdk thực tế.

| Nhóm | Máy đề xuất | Rủi ro/chủ đề nên test |
| --- | --- | --- |
| API **26/27** | Máy cũ hoặc emulator tương ứng | Start/background constraints đời cũ, UI density thấp, compatibility |
| API **29** | Emulator Android 10 | Scoped storage, content URI, file picker, app lifecycle |
| API **30** | Emulator Android 11 | Storage/package visibility thay đổi, Back/IME, multi-window |
| API **31/32** | Emulator Android 12/12L | SplashScreen/insets, large-screen behavior, notification/worker interactions |
| API **33** | Emulator Android 13 | Quyền `POST_NOTIFICATIONS`, Photo Picker, per-app language |
| API **34** | Emulator Android 14 | Chỉ cấp một số media, background/FGS restrictions, permission UX |
| API **35** | Emulator Android 15 | Edge-to-edge khi target phù hợp, IME/nav bar/cutout |
| API **36** | Emulator Android 16 | Các thay đổi hành vi mới tương ứng target, adaptive/large screen, regression |
| Latest supported | Máy ảo/thiết bị cập nhật hơn nếu có | Bắt sớm những thay đổi OS mới chưa được test |

Bảng này là **kế hoạch gợi ý**, không là yêu cầu chạy mọi API trên mọi PR. Hành vi cụ thể còn phụ thuộc `targetSdk`, phiên thư viện và thiết bị. Với cấu hình hỗ trợ `minSdk` khác, thay dòng thấp nhất tương ứng.

**Lưu ý:** build-managed devices của AGP trong hướng dẫn chính thức dùng API **27+**; nếu `minSdk=26` và cần coverage API 26, chạy emulator/thiết bị ngoài managed-devices hoặc giải pháp device farm phù hợp. Không suy rằng cấu hình managed device API 26 luôn được hỗ trợ.

## 7. Ba tầng ma trận để không bùng nổ số máy

### Tier 1 — mỗi Pull Request

- Emulator API cận đại diện, phone nhỏ.
- Unit/repository tests.
- Compose component tests về Editor, lỗi form và Back.
- Một journey ngắn `Create → Save → List` với fake backend/Room.
- Mục tiêu: phản hồi nhanh, phát hiện regressions phổ biến.

### Tier 2 — nightly hoặc trước khi merge lớn

- Emulator API cũ nhất có thể, API có permission transition (như 33/34), API mới nhất hỗ trợ.
- Phone nhỏ + tablet/large-screen.
- Offline→online, IME/insets, locale, rotation, process recreation.
- Mục tiêu: thay đổi theo phiên bản, màn hình và lifecycle.

### Tier 3 — trước release / canary

- Ít nhất một hoặc vài **thiết bị thật** từ phân khúc mục tiêu: RAM thấp, máy Android gần hiện hành, và máy OEM có background restrictions đáng chú ý.
- Luồng cảm biến/ảnh/camera, notification tap, keyboard thực, battery/network switching.
- Tăng font scale, accessibility, bàn phím khác.
- Mục tiêu: bắt lỗi môi trường mà emulator không mô phỏng trung thực.

### Vì sao ít máy thật nhưng phải có?

Emulator thường có môi trường kiểm soát tốt; còn thiết bị thật kiểm tra được những thứ như camera/provider, thermal throttling, OEM task killer, phần cứng và bàn phím. Một bộ test chỉ chạy trên 10 emulator vẫn có thể bỏ các lỗi đó.

## 8. Emulator kiểm được gì và không thay được gì?

| Có thể kiểm rất tốt | Cần thận trọng khi suy sang máy thật |
| --- | --- |
| API-specific UI dialogs | OEM tùy biến giao diện/permission dialogs |
| Navigation, Back, IME cơ bản | Bàn phím/IME bên thứ ba và hardware keyboard |
| Storage/Room, Room migrations | Disk pressure/flash IO của máy đời thấp |
| Rotation, kích thước cửa sổ | Gập/mở bản lề thật, posture/cutout thực |
| Network disable, latency simulation | Roaming, captive portal, tín hiệu radio thực |
| Dark mode, locale, density, font scale | Font pack/launcher/locale thực của người dùng |
| Compose semantics/accessibility cơ bản | TalkBack gesture với tay, switch access |
| Backgrounding/process restart | OEM battery manager và hệ điều hành tối ưu mạnh |
| Screenshots và pixel assertions | GPU driver/color calibration đặc thù |

### Emulator không tự động “giả” được Google Play Store

- AOSP system image có thể **không có Google Play services hoặc Play Store**.
- Google APIs image có dịch vụ Google nhưng không nhất thiết là Google Play Store image phù hợp mọi tích hợp.
- Test Billing thật phải dùng thiết bị/system image có Play Store và điều kiện license tester/test track hợp lệ.
- Không phụ thuộc Play Store cho unit/DAO/Compose logic tests; fake tại boundary.

## 9. Thiết bị thật cũng không phải phép đo tuyệt đối

Test trên thiết bị vật lý có thêm biến động:

- Mức pin và chế độ tiết kiệm pin.
- Nhiệt độ, throttling CPU/GPU.
- Dung lượng lưu trữ, tuổi đời thiết bị.
- OS patch level, launcher, IME mặc định.
- OEM restrictions cho WorkManager/notification.
- Ứng dụng khác chạy nền, RAM và network thực.
- Quyền đã được user cấp từ lần chạy trước.
- Nhiều account, hồ sơ công việc (work profile).
- Màn hình có notch/hole-punch hoặc system navigation modes khác.

### Ghi thông tin môi trường

Một báo cáo “lỗi trên Samsung” chưa đủ. Ghi **model, OS/API, targetSdk, build SHA, locale, window size/density/font scale, network và trạng thái cài mới hay nâng cấp**; ẩn serial/device identifiers nhạy cảm nếu lưu telemetry.

## 10. Chọn các luồng cần chạy trên nhiều môi trường

Ứng dụng ghi chú có thể ưu tiên:

| Luồng | Tại sao ưu tiên | Tầng kiểm chứng |
| --- | --- | --- |
| App launch và login | Cold start, token/account scope | Integration + real device |
| Tạo note có dấu tiếng Việt | IME, Unicode, Room | Component + Room + E2E |
| Save offline | Đường local-first quan trọng | Room/outbox + UI |
| Back khi đang sửa | Draft loss, predictive Back | UI trên nhiều API |
| Edit note qua rotation | Saved state/ViewModel | Activity recreation |
| Process death giữa lưu và sync | Dữ liệu bền vững | Device + DB file-backed |
| Network restore | WorkManager constraints/retry | Fake server + device |
| Archive/unarchive | Filter state, ID/owner | DAO + UI |
| Permission photo picker | System dialogs, URI grants | API/real device |
| Gửi notification và tap | Permission + PendingIntent | API 33+ và máy thật |
| Mở UI trên tablet | Adaptive navigation/panes | Tablet emulator/real |
| Switch A→B | Không rò dữ liệu riêng tư | Repository + E2E |
| Xóa dữ liệu/cài lại app | Restoration/migration/backup | Device release test |
| Publish/release-like build | Minify, manifest merge, signing | Release pipeline |

Không cần tạo một test 20 phút để kiểm tất cả. Tách journey thành các **checkpoint** nhưng vẫn có một hai hành trình khép kín chạy được trên môi trường đích.

## 11. Xác định dữ liệu test và môi trường backend

Trước khi mở emulator/thiết bị, chuẩn bị:

1. Test account A và B riêng, không dùng tài khoản khách hàng thật.
2. Note IDs và dữ liệu cố định (ví dụ `A/n-42`, `B/n-42`).
3. Fake backend có thể trả ACK, 401/403, 409/412, timeout và mạng lỗi theo kịch bản.
4. Room database sạch hoặc fixture được seed có kiểm soát.
5. `WorkManager` test scheduler cho integration nhanh; OS scheduler thật cho E2E khi cần.
6. Đồng hồ giả hoặc timestamp cố định ở repository tests; tránh kỳ vọng thời gian mạng chính xác.
7. Cleanup note/outbox/permission grant/test session sau mỗi ca.
8. Test build/flavor tách khỏi production backend, không gửi thông tin nhạy cảm.

### Không dùng dữ liệu ngẫu nhiên mà không ghi seed

Nếu cần random hóa, ghi seed của test run để tái hiện; điều kiện tiên quyết của một test đáng tin là **có thể tạo lại trạng thái ban đầu**.

## 12. Một ma trận test là tập hợp các cấu hình có tên

Ví dụ định danh case:

```text
FLOW_NOTE_SAVE_OFFLINE
platform = Android API 33
formFactor = compact phone
network = offline
locale = vi-VN
fontScale = 1.0
installState = clean install
account = A
buildVariant = debugAndroidTest
```

Khi test fail, ghi toàn bộ tuple trên. Không chỉ ghi `test_name = "saveNote"`.

### Input/Output của một case

- **Given:** thiết bị sạch, phiên A, Room không có note, mạng offline.
- **When:** mở Editor, gõ title, chạm Save.
- **Then:** UI list hiện title, Room có row đúng ID/account, outbox có một `PENDING`, không HTTP call khi offline.
- **Re-run:** khởi động lại Activity/process theo kịch bản và kiểm dữ liệu vẫn còn.

Phần Then phải nói rõ **“saved locally”** khác **“synced server”**.

## 13. Đặt test tags để tìm UI ổn định

`ComposeTestRule` tương tác với **semantics tree**, không phải đi quét pixel theo tọa độ màn hình.

### TestTag trong Compose

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun MiniNoteEditor(
    onSave: (String) -> Unit
) {
    var title by remember { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            modifier = Modifier.testTag("note.editor.title"),
            label = { Text("Tiêu đề") }
        )

        Button(
            onClick = { onSave(title) },
            modifier = Modifier.testTag("note.editor.save")
        ) {
            Text("Lưu ghi chú")
        }
    }
}
```

### Tại sao không chỉ tìm theo text?

- Text có thể đổi theo locale hoặc thiết kế.
- Có nhiều button cùng nhãn “Lưu”.
- Text có thể đang nằm ngoài viewport.
- Một icon-only action có thể không có text.
- Dynamic title “Cà phê sáng” có thể trùng ở hai note khác nhau.

### Nhưng testTag không thay thế accessibility

Tag phục vụ test, trong khi người dùng TalkBack cần **label/contentDescription/role/stateDescription và focus order đúng**. Không gắn tag rồi bỏ các semantics cần thiết cho người dùng.

## 14. Test Compose component bằng API v2

Các bản Compose UI Test v2 sử dụng package `androidx.compose.ui.test.v2` cho `runComposeUiTest`; hãy xác nhận phiên Compose BOM thực tế có API này.

```kotlin
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.v2.runComposeUiTest
import org.junit.Assert.assertEquals
import org.junit.Test

class MiniNoteEditorTest {
    @Test
    fun savesVietnameseTitle() = runComposeUiTest {
        var savedTitle: String? = null

        setContent {
            MiniNoteEditor(
                onSave = { savedTitle = it }
            )
        }

        onNodeWithTag("note.editor.title")
            .performTextInput("Cà phê sáng")

        onNodeWithTag("note.editor.save")
            .performClick()

        runOnIdle {
            assertEquals("Cà phê sáng", savedTitle)
        }
    }
}
```

### Test chứng minh gì?

- Composable nhận được input tiếng Việt.
- Button gọi callback với giá trị đang hiển thị.
- Semantics tags hoạt động trong môi trường Compose test.
- Test chạy được trên thiết bị/emulator có runner tương ứng.

### Test **không** chứng minh gì?

- Callback có thực sự ghi Room hay không.
- App đã dùng đúng `ViewModel`/repository/WorkManager hay không.
- Note còn tồn tại sau process death hay không.
- IME thực của hãng điện thoại có chèn tiếng Việt theo mọi phương thức gõ hay không.
- Backend đã sync hay chưa.

Đó là lý do cần integration/E2E tests ở các mục tiếp theo.

## 15. Nếu dự án đang dùng Compose testing v1

Nhiều codebase còn có:

```kotlin
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule

@get:Rule
val rule = createComposeRule()
```

Theo tài liệu cập nhật về Compose UI testing, các API **tạo môi trường v1** đang được deprecated; v2 có các import tương ứng:

```kotlin
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.v2.runComposeUiTest
```

Đừng “replace import” trong dự án đang dùng BOM chưa hỗ trợ v2. Chọn một đường API phù hợp với dependency đã khóa và nâng cấp có kiểm thử; khác biệt đáng chú ý là **v2 dùng StandardTestDispatcher** theo mặc định, thay vì hành vi coroutine chạy ngay của v1.

### Tác động tới test cũ

Một test viết:

```kotlin
viewModel.loadNotes()
assertEquals(UiState.Ready, viewModel.state.value)
```

có thể fail sau migration vì coroutine vừa được xếp lịch, chưa chạy. Dùng cơ chế đồng bộ của Compose test (`waitForIdle`, `runOnIdle`, test scheduler phù hợp) thay vì `Thread.sleep(500)` để hy vọng task hoàn tất.

Tham khảo: [Migrate to Compose UI test v2](https://developer.android.com/develop/ui/compose/testing/migrate-v2).

## 16. Test Activity thật khác setContent trong test

Để kiểm navigation, permission launcher, ViewModel/DI và hệ thống, test cần khởi động Activity:

```kotlin
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import org.junit.Rule

class NoteJourneyActivityTest {
    @get:Rule
    val rule =
        createAndroidComposeRule<MainActivity>()
}
```

> **Lưu ý:** `MainActivity` là Activity của dự án, chưa được khai báo trong bài. Đây là skeleton tích hợp. Với API Compose test cũ, import từ `androidx.compose.ui.test.junit4`.

### Hai cách thiết lập environment

- `createComposeRule` / `runComposeUiTest`: composable độc lập, `setContent` do test cung cấp.
- `createAndroidComposeRule<MainActivity>()`: Activity thật tự khởi và thiết lập content theo app.

Nếu Activity đã gọi `setContent`, **đừng gọi tiếp `rule.setContent` tùy tiện**; sẽ conflict với chính Activity. Thay vào đó seed state bằng test DI/repository rồi tương tác với UI đã mở.

## 17. UI tags cho một hành trình có nhiều màn hình

Đề xuất một contract semantics ổn định:

| Màn | Tag | Ý nghĩa |
| --- | --- | --- |
| Login | `login.account` | Chọn/tên account đang nhập |
| Notes list | `notes.list` | Danh sách ACTIVE |
| Notes list | `notes.add` | Tạo ghi chú |
| Note row | `note.row:A:n-42` | Row theo identity ổn định |
| Editor | `note.editor.title` | Nhập title |
| Editor | `note.editor.body` | Nhập nội dung |
| Editor | `note.editor.save` | Lưu local |
| Editor | `note.editor.discard` | Hủy thay đổi theo policy |
| Detail | `note.sync.status` | Pending/Synced/Failed |
| Detail | `note.archive` | Archive |
| Archived | `notes.archived` | Danh sách archived |
| Navigation | `nav.back` | Back nếu có nút trong UI |
| Account | `account.switch` | Chuyển account |

### Tag là contract của test, không là quyền

Dù tag chứa `A:n-42`, app vẫn phải kiểm account ở Room DAO/backend; **testTag không phải cơ chế bảo mật**. Với dữ liệu nhạy cảm trong screenshots/report, cân nhắc ID giả thay vì định danh thật của người dùng.

## 18. Viết test theo hành vi, không theo vị trí pixel

Sai:

```kotlin
// Không ổn định trên tablet, font lớn, hệ điều hành khác.
// tap(x = 350f, y = 900f)
```

Đúng:

```kotlin
rule.onNodeWithTag("notes.add")
    .performClick()

rule.onNodeWithTag("note.editor.title")
    .performTextInput("Cà phê sáng")

rule.onNodeWithTag("note.editor.save")
    .performClick()
```

### Khi nào tọa độ có thể cần?

Gesture phức tạp như drag-and-drop, kéo sheet, crop ảnh hoặc custom canvas có thể cần touch input theo node-relative coordinates. Nhưng đó là kiểm thử **gesture**, không phải giải pháp mặc định cho mọi nút.

### Stable selectors

Ưu tiên semantics role/tag/contentDescription được thiết kế rõ. Với nội dung lặp, match theo parent/child hoặc note ID; không tìm “Cà phê sáng” rồi `onFirst()` khi nhiều note trùng title.

## 19. Xác minh kết quả sau khi chạm

Một test yếu chỉ bảo đảm callback đã gọi:

```kotlin
rule.onNodeWithTag("note.editor.save").performClick()
rule.onNodeWithText("Đã lưu").assertExists()
```

Để kiểm luồng thực, cần thêm:

- UI list hiển thị row đúng note.
- Room có note đúng title/body/account.
- Room outbox có đúng command.
- Không có request server khi offline.
- Sau relaunch, note còn.
- Server ACK đúng revision làm đổi sync status.

### Đừng dùng assertion dễ pass giả

Nếu UI luôn hiển thị “Đã lưu” dù repository lỗi, test trên vẫn xanh. Một test mạnh phải **inject repository fail** và assert UI chuyển sang trạng thái lỗi, không hiện thành công giả.

## 20. Khi title trùng, không assert bằng text duy nhất

Nếu A có hai note tên `“Cà phê sáng”`:

```text
A/n-42  "Cà phê sáng"   body="Mua hạt"
A/n-43  "Cà phê sáng"   body="Gặp bạn"
```

Tìm `onNodeWithText("Cà phê sáng")` có thể thất bại vì có nhiều node. Dùng tag row theo identity hoặc chọn qua semantics parent phù hợp.

```kotlin
rule.onNodeWithTag("note.row:A:n-42")
    .assertExists()

rule.onNodeWithTag("note.row:A:n-43")
    .assertExists()
```

**Không chữa UI test bằng cách gộp hai note ở Room.** Tiêu đề trùng là dữ liệu hợp lệ; test phải bảo toàn cả hai identity.

## 21. Dùng fake backend để kiểm luồng mà không phụ thuộc Internet thật

Test khép kín có thể thay API layer bằng fake:

```kotlin
interface NotesSyncApi {
    suspend fun push(
        accountId: String,
        command: NoteCommand
    ): SyncResult
}

sealed interface SyncResult {
    data object Accepted : SyncResult
    data object Offline : SyncResult
    data object NeedsAuth : SyncResult
    data object Conflict : SyncResult
}

class FakeNotesSyncApi : NotesSyncApi {
    val calls = mutableListOf<Pair<String, NoteCommand>>()
    var result: SyncResult = SyncResult.Offline

    override suspend fun push(
        accountId: String,
        command: NoteCommand
    ): SyncResult {
        calls += accountId to command
        return result
    }
}
```

`NoteCommand` là model domain do dự án định nghĩa, không phải Android framework class. Fake trên minh họa contract; trong test concurrent cần quản lý truy cập `calls` an toàn (mutex/queue) nếu nhiều coroutine cùng ghi.

### Fake có tác dụng gì?

- Đảm bảo phản hồi server có thể đặt trước.
- Chạy offline/401/409/timeout theo kịch bản mà không tắt Wi-Fi.
- Đếm command của đúng account.
- Không có token/dữ liệu người dùng thật vào môi trường test.
- Không phụ thuộc service bên ngoài khi chạy PR.

### Fake không thay thế hoàn toàn mạng thật

Vẫn cần test thực tế về DNS/TLS/proxy/HTTP timeout và network switching ở một số thiết bị. Chia hai lớp: **deterministic contract tests** với fake và **device network tests** có kiểm soát.

## 22. Tiêm dependency: luồng UI phải bắt đầu từ trạng thái có kiểm soát

Một UI test không ổn định thường phụ thuộc vào dữ liệu mà lần chạy trước để lại:

```text
Test 1 tạo "Cà phê sáng".
Test 2 giả định danh sách trống.
Test 3 logout A rồi login B.
Test 2 chỉ pass khi chạy đầu tiên.
```

### Thiết kế test seam

- Repository cung cấp interface cho Room và API.
- Test app dùng **test application/DI module** có thể thay API bằng fake.
- Mỗi test có tài khoản, ghi chú, thời gian và network state được thiết lập rõ.
- Room có thể in-memory với component tests, nhưng cần file-backed với process death.
- Không thay code production bằng `if (BuildConfig.DEBUG) allowAllPermissions()` làm sai quyền.
- Không để fake backend bỏ qua account authorization nếu test đang kiểm isolation.

### Pseudocode cấu hình

```kotlin
interface NotesAppGraph {
    val notesRepository: NotesRepository
    val syncApi: NotesSyncApi
    val clock: AppClock
}

interface NotesRepository {
    suspend fun createNote(
        accountId: String,
        title: String,
        body: String
    ): String

    suspend fun findNote(
        accountId: String,
        noteId: String
    ): NoteSnapshot?
}

interface AppClock {
    fun nowMillis(): Long
}
```

`NoteSnapshot` là model domain của app. Các interface minh họa **điểm tiêm phụ thuộc**; không phải API AndroidX tự tồn tại.

## 23. Test dữ liệu thật: Room in-memory khác Room file-backed

| Kiểu Room | Phù hợp | Không phù hợp |
| --- | --- | --- |
| `Room.inMemoryDatabaseBuilder` | Test DAO/repository nhanh, không giữ dữ liệu sau close | Process death/restore/migration file thực |
| Room file-backed test DB | Restart app, persistence, WAL/migration | Test nhanh không cần storage |
| DB production nhưng dưới test app | Journey sát thực tế, nhiều DAO/outbox | Chạy chung với dữ liệu cá nhân của người dùng |
| Fake repository | UI states, navigation, validation | Chứng minh SQLite query/transaction |

### Đề xuất

- Test composable Editor: fake `onSave` để kiểm input và click.
- Test Save/ViewModel/Room: dùng database thật có fixture.
- Test process death: dùng **file-backed** DB trong sandbox/test package, không giả định in-memory DB sẽ sống qua restart.
- Test migration: dùng schema export và `MigrationTestHelper`.

### Room cleanup

Không dùng `fallbackToDestructiveMigration` để test chạy qua hoặc reset một DB production có ghi chú offline chưa đồng bộ. Chỉ xóa dữ liệu thuộc **test package/test database** khi được định nghĩa.

## 24. Đồng bộ UI test: chờ điều kiện, không chờ số giây tùy ý

Sai:

```kotlin
rule.onNodeWithTag("note.editor.save").performClick()
Thread.sleep(2000)
rule.onNodeWithTag("note.row:A:n-42").assertExists()
```

Lỗi của cách này:

- Trên máy nhanh, test mất 2 giây vô ích.
- Trên máy chậm, 2 giây chưa đủ.
- Khi Worker/network không hoàn tất, test sẽ fail mơ hồ.
- `sleep` trên thread test không làm một số test scheduler ảo tiến thời gian đúng cách.

### Compose auto-synchronization

Các action/assertion Compose thông thường đồng bộ với UI/recomposition. Nhưng các tác vụ bên ngoài Compose như network, Room ở executor riêng hoặc WorkManager không tự trở thành idle resources của Compose.

Với cập nhật bất đồng bộ nhưng có một **điều kiện cuối rõ**:

```kotlin
rule.waitUntil(
    timeoutMillis = 5_000L
) {
    rule.onAllNodesWithTag(
        "note.row:A:n-42"
    ).fetchSemanticsNodes()
        .isNotEmpty()
}

rule.onNodeWithTag(
    "note.row:A:n-42"
).assertExists()
```

### Điều kiện mạnh hơn timeout

Nếu có thể điều khiển fake repository/backend, cho test **phát sự kiện ACK** rồi chờ đúng UI status. Không điều khiển được mạng thật thì cần thời hạn hợp lý và log trạng thái nguồn khi timeout.

### IdlingResource

Nếu app có tác vụ bất đồng bộ không được Compose test nhận diện, có thể đăng ký `IdlingResource` phù hợp. Nhưng **không giữ idling resource bận vô hạn** trong lúc WorkManager chờ mạng; test đó nên tách bước hoặc dùng WorkManager test driver.

## 25. Compose test clock không phải đồng hồ thực của hệ điều hành

Trong UI test, Compose có thể tiến animation/recomposition bằng một **test clock**. Điều đó khác với:

- Đồng hồ server.
- Thời gian WorkManager lên lịch.
- Thời gian sleep của Android process.
- Timer của một SDK bên ngoài.
- Hẹn giờ permission/system dialogs.

### Khi cần kiểm animation hoặc debounce

```kotlin
// Trong runComposeUiTest hoặc Compose test rule:
// Tắt autoAdvance nếu muốn quan sát trạng thái trung gian.
mainClock.autoAdvance = false

// Phát triển thời gian ảo có chủ đích.
mainClock.advanceTimeBy(300L)
mainClock.advanceTimeByFrame()
```

Đây là **đoạn code trong scope của test**, không phải Kotlin top-level. Với v2, coroutine dùng `StandardTestDispatcher` nên test cần biết khi nào `waitForIdle`/scheduler sẽ chạy pending tasks. Không ghép tùy tiện `runTest` độc lập với `createComposeRule` rồi cho rằng hai scheduler có chung clock.

### Nguồn đáng tin

[Android Developers — Compose test synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization) và [migration to v2 test APIs](https://developer.android.com/develop/ui/compose/testing/migrate-v2).

## 26. Luồng Create → Save phải kiểm local commit

Một test tích hợp tốt:

```text
Given
  Account A authenticated trong test.
  Room không có note nào.
  Fake server = offline.

When
  Mở Notes list.
  Bấm Add.
  Nhập title "Cà phê sáng".
  Nhập body "Mua hạt".
  Bấm Save.

Then
  UI thấy note tương ứng.
  Room có một row (A, noteId), đúng raw title/body.
  Outbox có một CREATE/PENDING.
  Không có server ACK.
  UI thể hiện "Đã lưu trên thiết bị, chờ đồng bộ".
```

### Vì sao không dùng chỉ một toast?

Toast/snackbar có thể được tạo trước khi transaction hoàn tất. Khi Room insert lỗi, bài test phải xác minh **không báo saved giả**.

### Khi account B có cùng title

Row A và B khác nhau theo account; UI có thể hiện title giống nhưng không được lẫn dữ liệu. Test identity bằng noteId + accountId, không chỉ `onNodeWithText("Cà phê sáng")`.

## 27. Luồng Update/Archive phải kiểm trạng thái sau từng bước

Thử một hành trình:

```text
A/n-42 ACTIVE, title="Cà phê sáng"
    ↓ Edit title
A/n-42 ACTIVE, title="Cà phê chiều"
    ↓ Archive
A/n-42 ARCHIVED
    ↓ Open Archived tab
Row A/n-42 visible
    ↓ Unarchive
A/n-42 ACTIVE
```

Bất biến:

- Note ID không đổi do rename.
- Search key cập nhật nếu app có tìm không dấu.
- Archive loại note khỏi ACTIVE list nhưng không xóa nội dung.
- Unarchive đưa note trở lại.
- Không tạo outbox lặp vô ích nếu user bấm archive nhiều lần.
- Sau sync, server nhận đúng command/revision và Room ACK.
- Mỗi bước có assertion ở tầng phù hợp.

### Một lỗi khó bắt

Nếu màn danh sách vẫn còn cache của ViewModel sau archive, Room đã đúng nhưng UI còn hiện note. Do đó cần cả DAO/repository test **và** UI instrumentation.

## 28. WorkManager: test worker khác test scheduler thật

Để kiểm logic Worker, dùng `androidx.work:work-testing` với `WorkManagerTestInitHelper`/`TestDriver` hoặc worker test builder phù hợp với version. Nó giúp kiểm:

- Constraint/trigger theo điều kiện đã điều khiển.
- Retry/success/failure do Worker trả.
- Data input là ID nhỏ, không phải token.
- Outbox được đọc/ACK đúng account.

### Test trên OS scheduler thật

Với E2E trên emulator/thiết bị:

- Worker có thể chạy **trễ** do quota, network constraints, battery optimization và trạng thái process.
- Không assert “sau đúng 1 giây Worker phải chạy”.
- Có thể tách test ngắn với fake worker driver, rồi có test thiết bị chạy theo thời hạn hữu ích và log `WorkInfo` khi không hoàn tất.
- Kiểm `ExistingWorkPolicy.KEEP` race và reconciliation của outbox nếu worker bị dừng.

### Khoảng hở enqueue

`Room commit CREATE + outbox` xong nhưng process chết trước enqueue WorkManager: outbox vẫn phải tồn tại và có **reconciliation trigger** khi app mở lại hoặc đường scheduler đã thiết kế. Một test chỉ thấy `enqueue()` được gọi không chứng minh sync cuối cùng.

## 29. Offline có hai loại test không được nhầm

### A. Fake network trong test

`FakeNotesSyncApi.result = Offline` cho phép kiểm transaction/UI ổn định:

- Không cần sửa Wi-Fi trên máy.
- Không phụ thuộc điều kiện mạng của CI.
- Có thể kiểm 401, conflict, slow ACK.
- Không chứng minh Android network callbacks thực.

### B. Mất mạng thật của thiết bị

Dùng emulator UI network controls hoặc ADB phù hợp thiết bị/test environment để tắt network. Kiểm:

- `ConnectivityManager`/WorkManager constraints phản ứng.
- App không bị ANR khi request timeout.
- Content URI từ cloud provider có thể không mở được offline.
- Offline Room CRUD vẫn hoạt động.
- Sau có mạng, sync tiếp tục mà không tạo command trùng.

### Tránh giả định

`NetworkType.CONNECTED` không có nghĩa endpoint server luôn tới được; captive portal, DNS/TLS failure và proxy vẫn có thể ngăn request. Worker phải xử lý timeout và retry đúng.

## 30. ADB kiểm môi trường — ví dụ, không phải bước đã chạy

Các lệnh sau là **minh họa cho máy/test package**. Không chạy chúng trên thiết bị chứa dữ liệu cá nhân chưa backup.

```bash
# Danh sách thiết bị và emulator:
adb devices -l

# Phiên Android:
adb shell getprop ro.build.version.sdk

# Tên model:
adb shell getprop ro.product.model

# Kiểm package của ứng dụng test:
adb shell pm list packages com.example.notebook

# Đưa về Home trước khi thử background:
adb shell input keyevent KEYCODE_HOME

# Xem process của ứng dụng:
adb shell pidof com.example.notebook
```

`com.example.notebook` là package **giả định**, phải thay bằng `applicationId` của build đang kiểm thử. Khi có nhiều thiết bị, dùng `adb -s <serial>` hoặc cấu hình chọn thiết bị cụ thể; không để ADB gửi lệnh ngẫu nhiên tới máy khác.

### Về tắt mạng

Có thể dùng emulator Extended Controls > Cellular/Network hoặc cấu hình network simulation được test harness cho phép. Các lệnh `svc wifi disable`/`svc data disable` không hoạt động đồng nhất trên mọi phiên Android/OEM/permission; nếu dùng phải xác minh trạng thái mạng thực và hoàn nguyên khi test kết thúc.

## 31. Activity recreation không phải process death

Một test UI dùng:

```kotlin
val scenario = ActivityScenario.launch(
    MainActivity::class.java
)

scenario.recreate()
```

kiểm **Activity được tạo lại**. ViewModel có thể vẫn sống qua configuration change, app process vẫn tồn tại. Vì vậy nó **không chứng minh**:

- Application graph được tạo lại sau kill.
- Room file tồn tại qua process restart.
- WorkManager recover từ process mới.
- In-memory singleton không bị phụ thuộc.

### Kỳ vọng khi rotate

- Draft đang sửa có thể sống qua rotation theo chính sách ViewModel/SavedStateHandle.
- Text field không tự rỗng nếu app cam kết giữ.
- Nút Save không bị bấm hai lần do lifecycle event.
- Không tạo hai note với cùng ý định khi Activity recreation.
- Nếu một permission picker đang mở, app xử lý result sau recreation đúng lifecycle.

**Thiết kế riêng test cho recreation và test cho process death.**

## 32. Kiểm thử process death bình thường

Một quy trình **thủ công/instrumentation điều phối bên ngoài**:

1. Mở app test, login account A, tạo note/nháp theo kịch bản.
2. Đưa app xuống background (Home).
3. Để hệ thống loại process hoặc dùng phương pháp kill process phù hợp mà **không đặt package vào stopped state**.
4. Mở lại app từ launcher/intent.
5. Xác nhận app tạo graph lại, Room dữ liệu bền vững còn, UI hồi phục phù hợp.
6. Với note đã Save, không mất note/outbox.
7. Với draft chưa Save, kỳ vọng tùy policy: `SavedStateHandle`/`rememberSaveable` chỉ giữ dữ liệu đúng giới hạn và không thay thế lưu trữ bền vững.
8. Đồng bộ sau restart đúng account và không nhân command.

### ADB có thể hỗ trợ quan sát

```bash
adb shell input keyevent KEYCODE_HOME
adb shell pidof com.example.notebook

# Chỉ khi app đang background, một số phiên Android
# cho phép am kill process background theo package:
adb shell am kill com.example.notebook
```

`am kill` có thể **không giết** process nếu OS không coi package là background/killable hoặc có thành phần foreground; hãy quan sát PID trước/sau. Cần kiểm app không vào **force-stopped state** và xác nhận process đã được tạo lại.

### Không kỳ vọng UI test tự sống qua kill của chính nó

Nếu runner/test process cũng bị chấm dứt, case có thể không tiếp tục assert như một hàm JUnit thông thường. Một harness điều phối **từ bên ngoài** hoặc test nhiều pha có lưu checkpoint là cách hợp lý; không nhầm với `ActivityScenario.recreate()`.

## 33. Force-stop là một case riêng, không phải cách giả process death

```bash
adb shell am force-stop com.example.notebook
```

`force-stop` đặt package vào trạng thái stopped, tác động tới lịch giao broadcast/jobs/alarms theo quy tắc hệ thống. Không được dùng nó làm bằng chứng duy nhất rằng `WorkManager` hay widget “không hoạt động khi app bị hệ thống kill bình thường”.

### Phân biệt

| Điều kiện | Ý nghĩa | Kỳ vọng |
| --- | --- | --- |
| Activity rotation | Activity recreation | Giữ state theo policy |
| OS kill process background | Process mới có thể chạy khi event hợp lệ | Room/outbox/DI phục hồi |
| User Force stop | Package bị stopped với hạn chế OS | Không hứa Worker chạy ngay sau force-stop |
| Reboot | OS khởi động lại, user chưa unlock | Credential-protected storage có thể chưa sẵn |
| `pm clear` | Xóa dữ liệu ứng dụng | Room/credentials/fixtures của app test bị xóa |
| Uninstall/reinstall | Mất dữ liệu local theo policy, backup/restore tùy cấu hình | Không tự coi là process death |

### Test force-stop cần báo rõ

Nếu user Force stop rồi WorkManager chưa chạy, phải đánh giá theo **hợp đồng Android**; không cố khởi foreground service không hợp lệ để đánh bại hành vi nền tảng.

## 34. Reboot và Direct Boot

Với một ứng dụng ghi chú lưu DB trong credential-protected storage:

- Trước khi người dùng mở khóa profile lần đầu sau reboot, dữ liệu có thể chưa sẵn sàng.
- WorkManager và receiver có cơ chế khôi phục khi đủ điều kiện nhưng không hứa tức thì.
- Không chuyển note riêng tư sang device-protected storage chỉ để test widget sớm.
- Khi user unlock, app refresh từ Room và kiểm quyền account.
- Notification/Widget có thể chứa snapshot cũ ở launcher; chính sách riêng tư cần xét khi đang khóa màn hình.
- Test yêu cầu device reboot phải chạy trong test lab/harness chủ động; đừng làm một test PR đơn giản reboot nhiều máy ảo cùng lúc.

## 35. Nút Back, gesture Back và nháp chưa lưu

Luồng:

```text
Editor title="Cà phê"
Body đã sửa nhưng chưa Save.
User nhấn Back hoặc vuốt quay lại.
App hiện hộp thoại "Lưu nháp?"
User chọn:
  [Tiếp tục sửa] [Bỏ thay đổi] [Lưu]
```

### Matrix

| Đường Back | Điều cần kiểm |
| --- | --- |
| Toolbar navigation icon | Đúng dialog/route |
| System Back button | Cùng nghiệp vụ |
| Gesture Back | Không mất bản nháp |
| IME đang mở | Back lần đầu có thể đóng bàn phím trước tùy môi trường; không vô tình bỏ draft |
| Predictive Back trên API hỗ trợ | Callback và animation không làm commit nháp hai lần |
| Tablet 2-pane | Back đóng đúng detail/editor pane thay vì thoát toàn app |
| Dialog đã mở | Back dismiss theo policy, không tự chạy action “Bỏ thay đổi” |

### Không chỉ test click nút trong TopAppBar

System Back là đường riêng; trên thiết bị mới, gesture navigation/phần predictive Back có thể khác toolbar Back. Cần cả test hệ thống và test logic `BackHandler`/navigation.

## 36. IME và vùng bị bàn phím che

Một test có thể pass trên emulator màn lớn nhưng fail trên điện thoại nhỏ:

- Form có nút Lưu ở đáy màn hình.
- IME tiếng Việt mở, chiếm vùng lớn.
- App chưa xử lý `imePadding`/insets, nút Lưu không thấy hoặc không chạm được.
- Khi font scale lớn, trường nhập và keyboard cùng làm nội dung vượt chiều cao.

### Checklist khi nhập note

1. Focus vào title; IME bật.
2. Gõ tiếng Việt bằng keyboard thật/fake text input.
3. Nhập title dài nhiều dòng.
4. Scroll tới nút Save và tương tác được.
5. Ẩn IME bằng Back; không đóng editor do nhầm event.
6. Đổi orientation, text vẫn còn theo policy.
7. Bấm Save, không bị duplicate note.
8. Test Gboard và ít nhất một IME khác trên thiết bị thật nếu phân khúc người dùng cần.

### Compose test input khác IME thật

`performTextInput` tương tác qua test semantics và không chứng minh tất cả quy tắc bộ gõ TELEX/VNI hoặc prediction/composition của một IME cụ thể. Test nhập liệu thực trên máy thật nếu chức năng phụ thuộc keyboard/IME.

## 37. Permission dialogs cần test theo phiên Android

Không viết test “mọi API luôn hiện cùng một dialog”. Permission runtime có thay đổi theo OS, `targetSdk`, trạng thái đã cấp/từ chối và quyền cụ thể.

### Ví dụ ma trận quyền

| Vùng | Khác biệt cần quan tâm | Test |
| --- | --- | --- |
| Notifications | Android 13+ có `POST_NOTIFICATIONS` runtime cho app thuộc trường hợp áp dụng | Denied/granted/đã bật notification |
| Media picking | Photo Picker/SAF khác quyền đọc toàn thư viện | User chọn một ảnh, app có URI |
| Selected photos | Android 14+ có lựa chọn ảnh/video đã chọn trong các luồng permission tương ứng | Giới hạn ảnh theo grant |
| Location | Approximate/precise có thể khác nhau theo OS | Không tự suy quyền chính xác |
| Camera | Permission chỉ khi dùng camera trực tiếp theo cách app triển khai | Denied → app không crash |
| Bluetooth/nearby | Nhóm permission thay đổi theo API/target | Không gọi API khi thiếu quyền |

### Lỗi phổ biến

Dùng `if (SDK_INT >= 33) assertPermissionDialog()` mà bỏ qua permission đã được cấp trước đó. Test phải biết trạng thái runtime permission và `targetSdk`/manifest thực.

### Không dùng tự động cấp quyền cho test đang kiểm permission UX

`GrantPermissionRule` có thể hữu ích trong test mà permission **không phải** đối tượng kiểm thử, nhưng nếu test chính là hành vi khi user bấm Deny, rule tự grant làm test sai mục tiêu. Dùng test app package, reset grant theo test policy và tránh permission state leak giữa các case.

## 38. Photo Picker / SAF trên emulator và thiết bị thật

Luồng:

```text
Tap "Đính kèm ảnh"
→ hệ thống mở Photo Picker hoặc SAF
→ user chọn ảnh
→ app nhận content:// URI
→ hiển thị thumbnail bounded
→ lưu metadata vào Room
→ WorkManager upload source khi có mạng.
```

### Kiểm những gì?

- Picker mở được trên phiên OS/system image đã chọn.
- Có item ảnh test thật để người dùng chọn.
- Ảnh không bị yêu cầu quyền đọc toàn bộ gallery vô cớ.
- URI được đọc bằng `ContentResolver`, không `File(uri.path!!)`.
- Thumbnail không decode ảnh gốc toàn kích thước vào RAM.
- Khi cancel picker, app trở lại editor mà không mất draft.
- Nếu URI grant hết hạn trước WorkManager upload, app có đường reselect/persist/copy tùy contract.
- Trên máy thật, kiểm provider cloud hoặc photo apps khác nhau nếu có trong sản phẩm.

**Test picker trên AOSP emulator không có provider như máy Play Store có thể cho kết quả khác.** Ghi rõ loại system image và nguồn ảnh trong bug report.

## 39. Notifications: permission và tap-to-open

Một chức năng ghi chú có thể gửi notification “Đồng bộ đã hoàn tất”. Kiểm:

1. API có runtime permission thông báo thì user đã cấp hay từ chối?
2. Nếu từ chối, app không crash hoặc tự hiện một thông báo giả.
3. Nếu được phép, notification đúng channel/importance theo cấu hình.
4. Tap notification mở đúng note và account, không dùng global `lastOpenedNoteId`.
5. Deep link/`PendingIntent` không lộ note A sau khi B đăng nhập.
6. Khi app process bị kill bình thường, notification click vẫn mở graph mới.
7. Force-stop là case khác với process death.
8. Thông báo không tự tiết lộ body ghi chú nhạy cảm trên lock screen trái policy.

### Test trên máy thật

OEM/launcher/notification shade có thể khác emulator; ít nhất một lần test manual trước phát hành nên đi đủ đường notification→app→note.

## 40. Adaptive UI: phone nhỏ và tablet phải cùng đúng nghiệp vụ

Một thiết kế adaptive có thể dùng:

```text
Phone compact:
  Notes list → Note detail → Editor

Tablet expanded:
  Notes list | Note detail / Editor
```

Khi cùng chạy `Create/Save/Archive`:

- Note được tạo **một lần** trong Room.
- Khi mở editor ở pane phải, tài khoản và noteId đúng.
- Sau archive, list/pane cập nhật không hiển thị snapshot sai.
- Rotation/window resize không nhân đôi event.
- Back từ detail xử lý khác nhau theo layout nhưng vẫn giữ draft.
- Text field không bị cắt khi bàn phím mở.
- Với font scale lớn, nút quan trọng còn chạm được hoặc scroll tới được.

### Đừng đồng nhất screenshot

Phone 1-pane và tablet 2-pane **không nên có cùng pixel screenshot**. Assert semantics/nghiệp vụ chung và có golden snapshots riêng theo device class.

## 41. Foldable và thay đổi kích thước cửa sổ khi đang sửa

Kịch bản:

1. Đang edit ghi chú trong 1-pane.
2. Thiết bị gập/mở làm đổi chiều rộng hoặc posture.
3. UI chuyển sang 2-pane.
4. Draft vẫn gắn noteId/account cũ.
5. Không tự lưu hai lần do composition chạy lại.
6. Dùng Back/navigation chuyển về pane đúng.

### Cần kiểm trên emulator và máy thật

Foldable emulator cho phép thay đổi state/window size nhưng không thay thế bản lề/cảm biến/thermal thực. Với sản phẩm hướng thiết bị gập, cần ít nhất một thiết bị thật hoặc lab dịch vụ đáng tin.

## 42. Locale, font scale và text dài

Tình huống đặc biệt quan trọng với tiếng Việt:

- Tiêu đề dài và chứa dấu: `“Bản ghi chú kế hoạch triển khai tính năng ngoại tuyến tại nhiều thiết bị”`.
- Tên hành động bản địa hóa khác độ dài: `“Lưu”, “Lưu thay đổi”, “Save changes”`.
- Font scale 1.3/1.5/2.0 tùy phạm vi hỗ trợ.
- Cần đọc được lỗi form và chạm được nút.
- Date/time/currency trong UI dùng locale; **ID/timestamp trong Room không được đổi theo locale**.
- App chuyển language khi Activity đang mở, UI cập nhật nhưng draft không mất.

### Assertions đúng

- Component tồn tại và có semantics.
- Nội dung quan trọng không bị che/clipped hoặc có scroll path.
- Không dùng string so khớp cứng chỉ tiếng Việt khi test chạy locale khác; ưu tiên resource IDs/test tags.
- Search `ca phe` có thể tìm `Cà phê` nếu app đã định nghĩa normalization; test DAO ở tầng riêng.

## 43. Accessibility trên thiết bị thật

Compose semantics tests giúp bắt một phần lỗi nhưng không thay trải nghiệm TalkBack thật.

### Các case

- Nút icon-only có `contentDescription` đúng.
- Checkbox/archive trạng thái được đọc (“Đã lưu trữ”).
- Focus order hợp lý khi chuyển từ list vào editor.
- Vùng chạm đủ lớn theo thiết kế, không bị overlap trên máy nhỏ.
- Với TalkBack, điều khiển bằng swipe/focus hoạt động; không chỉ một tọa độ tap.
- Tại font scale cao, labels không cắt/mất hoàn toàn.
- Khi snackbar báo “Đã lưu trên thiết bị”, người dùng screen reader biết kết quả theo semantics/live region phù hợp.
- Ở màn có hai note trùng tiêu đề, có cách phân biệt bằng phụ đề/ngữ cảnh nếu cần.

### Không nhầm

`testTag` là selector cho test; nó không tự tạo tên truy cập cho TalkBack. Ngược lại, `contentDescription` có thể là text bản địa hóa, nên không dùng nó làm selector duy nhất nếu test chạy đa ngôn ngữ.

## 44. Screenshots: dùng để phát hiện layout nhưng không thay assertion nghiệp vụ

Screenshot/golden test hữu ích khi:

- So sánh edge-to-edge, insets, cutout.
- UI font scale lớn.
- Dark mode/light mode.
- Phần nội dung bị che bởi IME.
- Card/row quá dài hoặc layout 2-pane.

### Nguồn gây flaky pixel diff

- Font rendering khác theo OS.
- Density và subpixel anti-aliasing.
- Android/system bars khác API.
- Dynamic color, wallpaper.
- GPU driver và emulator rendering.
- Animations chưa ở cùng khung hình.
- IME trạng thái khác.

### Hướng thực hành

Giữ **baseline theo cấu hình cụ thể**, khóa theme/font/locale khi test screenshot, cố định animation clock nếu phù hợp và chỉ dùng threshold/region ignore có giải thích. Nếu screenshot pass nhưng Back vẫn xóa nháp, UI vẫn có bug; kết hợp behavioral tests.

## 45. Hiệu năng UI trên thiết bị yếu

Ngoài đúng/sai nghiệp vụ, cần quan sát:

| Metric | Ý nghĩa |
| --- | --- |
| Cold startup latency | App khởi động sau process mới |
| Time to first note list | Thời gian dữ liệu local hiện |
| Save-to-visible latency | Từ Save tới UI xác nhận local |
| Frame timing/jank | Cuộn danh sách và animation |
| Main-thread blocked time | Room/network có chạy nhầm UI thread? |
| Memory footprint | Java, native, graphics; ảnh đính kèm lớn |
| ANR/crash rate | Trải nghiệm trên máy RAM thấp |
| Sync ACK latency | Từ local commit tới backend ACK |
| WorkManager pending age | Command còn chờ quá lâu |
| Battery/background behavior | Doze, hạn chế nền thực |
| IME interaction latency | Gõ tiếng Việt và hiển thị suggestions |

### Không lấy một screenshot thành benchmark

Dùng Android Studio Profiler/Perfetto/Macrobenchmark theo cấu hình phát hành phù hợp. Debug build/instrumentation có overhead khác release-like. Đo nhiều lần, ghi thiết bị/API và chặn lỗi nghiệp vụ trước khi tối ưu.

## 46. Cấu hình dependencies cho Android instrumentation

Thông thường các bài test UI nằm trong `app/src/androidTest`, còn unit tests thuần Kotlin ở `app/src/test`.

### Ví dụ module Gradle Kotlin DSL

```kotlin
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
}

dependencies {
    // Chọn phiên bản theo BOM / version catalog thực tế.
    androidTestImplementation(
        "androidx.test.ext:junit:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test:runner:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.compose.ui:ui-test-junit4"
    )
    debugImplementation(
        "androidx.compose.ui:ui-test-manifest"
    )
    androidTestImplementation(
        "androidx.work:work-testing:<compatible-version>"
    )
}
```

### Lưu ý quan trọng về ví dụ

- `<compatible-version>` là **placeholder để thay bằng phiên bản thật trong version catalog**, không phải chuỗi copy nguyên sẽ build được.
- `ui-test-junit4` và `ui-test-manifest` có thể lấy version từ Compose BOM nếu project đã khai báo platform/BOM đúng cấu hình; nếu không dùng BOM, cần version tương ứng.
- Một dự án có thể còn cần `androidx.test:core`, Espresso, Hilt test, MockWebServer hoặc các artifact cụ thể khác.
- Test Activity thực có thể cần `createAndroidComposeRule`; test composable độc lập có thể dùng `runComposeUiTest`.
- Với Compose test v2, xác minh thư viện đã có package `androidx.compose.ui.test.v2`; nếu chưa thì dùng API tương thích và lên kế hoạch migration.

### Đừng để test dependencies vào production APK

Các thư viện UI testing thường thuộc `androidTestImplementation`; không đưa runner/fake network/debug-only hooks vào release dependency một cách vô tình.

## 47. Gradle Managed Devices: tạo emulator bằng cấu hình

Android Gradle Plugin có thể tạo và quản lý thiết bị kiểm thử ảo từ Gradle. Mô hình này giúp CI dùng cùng API/device profile đã khai báo thay vì phụ thuộc một emulator thủ công được để sẵn.

### Ví dụ hai máy ảo

```kotlin
android {
    testOptions {
        managedDevices {
            localDevices {
                create("pixel2api30") {
                    device = "Pixel 2"
                    apiLevel = 30
                    systemImageSource = "aosp"
                }

                create("pixel5api33") {
                    device = "Pixel 5"
                    apiLevel = 33
                    systemImageSource = "google"
                }
            }

            groups {
                create("uiRegression") {
                    targetDevices.add(
                        devices["pixel2api30"]
                    )
                    targetDevices.add(
                        devices["pixel5api33"]
                    )
                }
            }
        }
    }
}
```

### Vì sao hai system images khác nhau?

- `aosp` giúp test app không phụ thuộc vào Play services, phát hiện assumption “luôn có Google”.
- `google` có các Google APIs/services theo image đã chọn; không tự khẳng định có đầy đủ Play Store/Billing như image Google Play.
- Profile `Pixel 2`/`Pixel 5` chỉ là ví dụ, phải kiểm system image đã cài/khả dụng cho API trên máy build.
- Với chức năng bắt buộc Play Store, chọn image chứa Play Store phù hợp hoặc thiết bị thật được cấu hình license tester.

### Giới hạn

Theo tài liệu Android Developers, **build-managed devices hỗ trợ API 27+**. Nếu app minSdk thấp hơn, test API cũ qua emulator/thiết bị không phải managed-devices, hoặc device farm hỗ trợ.

Nguồn: [Build-managed devices](https://developer.android.com/studio/test/managed-devices).

## 48. Managed device group và độ phủ API

Một group chạy cùng suite trên nhiều thiết bị:

```text
uiRegression
  ├─ pixel2api30 (AOSP)
  └─ pixel5api33 (Google APIs)
```

Cùng test `Create → Save` giúp phát hiện khác biệt API/IME/system UI. Tuy nhiên:

- Không nên gắn mọi test vào mọi thiết bị nếu một test chỉ hợp lệ trên API có feature tương ứng.
- Phải đặt **precondition** theo API/target.
- Nếu behavior khác, viết assert/flow riêng cho nhánh đó.
- Nếu cần screenshot golden, baseline theo device profile/API/density.
- Nhóm lớn có thể chạy song song nhưng dùng nhiều RAM/CPU của CI host.
- Nếu quá ít tài nguyên, giảm số device/shards hoặc phân chia workflow.

### Phân biệt group và shard

- **Group**: nhiều cấu hình thiết bị, kiểm tính tương thích.
- **Shard**: phân suite ra các bản sao cùng cấu hình để rút ngắn thời gian test.
- Shard không có nghĩa đã tăng độ phủ thiết bị: 4 shard API 33 vẫn là test trên API 33.

## 49. Chạy test từ Android Studio, Gradle và ADB

### A. Android Studio

1. Chọn test nằm trong `src/androidTest`.
2. Chọn emulator/thiết bị thật đang kết nối.
3. Chạy test class hoặc method.
4. Mở kết quả JUnit, logcat, screenshots/traces khi fail.
5. Ghi API/locale/orientation và trạng thái dữ liệu.

### B. Gradle cho thiết bị đang kết nối

```bash
# Linux/macOS:
./gradlew connectedDebugAndroidTest

# Windows PowerShell / CMD:
gradlew.bat connectedDebugAndroidTest
```

Tên `Debug` phụ thuộc variant/flavor. Với nhiều flavors, task sẽ có tên khác (`connectedStagingDebugAndroidTest`, v.v.).

### C. Managed device

```bash
# Linux/macOS:
./gradlew pixel2api30DebugAndroidTest
./gradlew uiRegressionGroupDebugAndroidTest

# Windows:
gradlew.bat pixel2api30DebugAndroidTest
gradlew.bat uiRegressionGroupDebugAndroidTest
```

Các task chỉ tồn tại **sau khi Gradle khai báo managed device/group** và AGP đang dùng hỗ trợ cú pháp đó.

### D. ADB instrumentation thủ công

```bash
adb shell am instrument -w \
  com.example.notebook.test/androidx.test.runner.AndroidJUnitRunner
```

Trên Windows PowerShell, viết thành **một dòng** thay vì dùng dấu `\` nối dòng của Bash. `com.example.notebook.test` phải thay bằng **test application ID** thật, không mặc định app package và test package giống nhau.

### Không mặc định mọi máy đã có Android Test Orchestrator

Nếu dự án cấu hình Orchestrator, cách khởi chạy và lập report có thể qua Gradle/Test Runner khác; kiểm tài liệu AGP/AndroidX Test hiện hành.

## 50. Test isolation và Android Test Orchestrator

Test suite dễ flaky nếu case sau thừa hưởng permission, Room data hoặc Activity state từ case trước.

### Một số chiến lược

- `@Before` seed database/app session; `@After` cleanup.
- Mỗi test có ID/note fixture riêng.
- Test app tách production backend.
- Đặt instrumentation arguments rõ.
- Android Test Orchestrator có thể chạy các test trong tiến trình instrumentation tách biệt để giảm shared state.
- Với tùy chọn xóa dữ liệu package giữa test, phải cân nhắc nó cũng xóa fixture cần dùng cho test nhiều pha; không bật mà không thiết kế lại test.

### Không gộp nhiều journey phụ thuộc nhau

Sai:

```text
test01_loginCreatesAccount()
test02_usesAccountFromTest01()
test03_archivesNoteFromTest02()
```

JUnit không nên yêu cầu thứ tự method và CI shard có thể phân test ra máy khác. Mỗi test phải tự có **Given**; nếu cần test nhiều bước liên tục, giữ chúng **trong một journey** có checkpoint phù hợp.

## 51. Tổ chức CI pipeline theo rủi ro

Một ví dụ thiết kế (không phải pipeline đã được tạo/chạy):

```mermaid
flowchart TD
    PR["Commit / Pull Request"] --> UNIT["Unit + DAO tests"]
    UNIT --> COMPOSE["Compose component tests"]
    COMPOSE --> API33["Managed emulator API 33 smoke"]
    API33 --> GATE{"Critical tests pass?"}
    GATE -- "Không" --> FIX["Triage + sửa lỗi"]
    GATE -- "Có" --> MERGE["Có thể review/merge theo policy"]
    NIGHT["Nightly / release candidate"] --> MATRIX["API thấp + mới, phone + tablet"]
    MATRIX --> PHYSICAL["Device farm / máy thật"]
    PHYSICAL --> REPORT["Reports + log + screenshots + metrics"]
    REPORT --> RELEASE{"Release gate"}
```

### Cần làm rõ trách nhiệm

- PR smoke tests phát hiện regressions nhanh.
- Nightly/release tests bao phủ API/device classes rộng hơn.
- Thiết bị thật kiểm hành vi OEM/IME/network/permission.
- Kết quả và artifacts được lưu để triage.
- Failure quan trọng làm chặn phát hành; không ghi “passed” nếu test không được thực thi do máy unavailable.

### Đừng biến 100% pass thành mục tiêu độc lập

Nếu tất cả test chỉ chạy trên API 33 emulator và toàn bộ file permissions dùng fake, 100% xanh vẫn chưa chứng minh ảnh/camera/permission thật hoặc API 35.

## 52. Thiết bị thật trong lab: chuẩn bị trước khi chạy

### Checklist setup

1. Kiểm model, API, OS patch, RAM/storage.
2. Sạc và ổn định nhiệt độ, ghi battery saver mode.
3. Dùng build test đúng applicationId/signature.
4. Bật developer options/USB debugging trên máy được phép.
5. Có test account và file ảnh không nhạy cảm.
6. Chọn ngôn ngữ, font scale, navigation mode.
7. Kiểm connectivity (Wi-Fi, mobile data nếu cần).
8. Bảo đảm Play Store/Play services theo test tương ứng.
9. Không dùng dữ liệu người dùng thật trên thiết bị lab.
10. Ghi trạng thái permission trước mỗi case.
11. Có cách hoàn nguyên Wi-Fi, locale và app settings sau khi test.
12. Lưu thông số thiết bị trong report nhưng tránh công khai serial/IMEI.

### Test thực tế nên ưu tiên

- Nhập tiếng Việt qua IME thật.
- Gửi notification và mở từ notification shade.
- Photo Picker/SAF từ provider thực.
- Background sync trong điều kiện OEM restrictions.
- Màn hình có notch/cutout và system navigation.
- Tắt mạng đột ngột trong upload.
- Back gesture/IME Back với draft.
- Scroll danh sách nhiều ảnh và memory/jank.

## 53. Báo cáo lỗi có thể tái hiện

Một bug report tốt cần:

```text
Test case: FLOW_NOTE_SAVE_OFFLINE
Build: app 1.2.0-test (SHA abcd1234)
Device: Pixel-class emulator / API 33 / x86_64
targetSdk: 35
Locale: vi-VN
Font scale: 1.3
Orientation: portrait
Network: offline (simulated)
Account: A-test
Initial Room: empty
Steps: Add → type "Cà phê sáng" → Save → Home → reopen
Expected: A/n-42 exists, outbox CREATE/PENDING.
Actual: UI shows title but Room has no note row.
Artifacts: JUnit result, scrubbed logcat, screenshot, Room audit snapshot.
```

Tất cả dữ liệu trong ví dụ là giả định. Build/test IDs phải được thay bằng thông tin thực của run; không dùng sample `abcd1234` làm evidence khi báo sự cố thật.

### Thêm timeline

Nếu lỗi liên quan WorkManager, ghi:

```text
t0: UI Save tapped
t1: Room transaction started
t2: Room commit success/fail
t3: WorkManager enqueue
t4: worker started
t5: request/ACK
t6: UI updated
```

Không cần log note body hoặc token; log event IDs/hashed IDs và trạng thái đã redact đủ để debug.

## 54. Thu thập evidence an toàn khi test fail

| Artifact | Có ích cho | Cần lưu ý |
| --- | --- | --- |
| JUnit XML/report | Tên test, stack trace, thời gian | Không tin skipped như passed |
| Screenshot | UI bị che, dialog sai | Dữ liệu ghi chú có thể riêng tư |
| Video screen recording | Gesture/IME/animation race | Chứa nội dung test account, cần redaction |
| Logcat | Exception, lifecycle, WorkManager state | Tránh token, URI, email, body |
| Semantics tree | Thiếu node/tag/role | Có text nội dung user nếu dùng real data |
| Perfetto trace | Main thread, jank, scheduler | Có thể chứa metadata nhạy cảm |
| Room diagnostic snapshot | Note/outbox state, revision | Chỉ dùng dữ liệu fixture, tránh dump production DB |
| Backend fake request log | Account/revision/API behavior | Xóa Authorization và payload nhạy cảm |
| Device profile | API/ABI/locale/OS patch | Không công khai device IDs |

### Khi test fail trên CI nhưng pass local

So sánh **system image, CPU/virtualization, animation scale, locale, API, targetSdk, clock, test account, scheduler và network** trước khi kết luận là ngẫu nhiên.

## 55. Flaky tests: tìm nguyên nhân trước khi thêm retry

Một test chạy 10 lần, fail 2 lần không phải “hầu như ổn” nếu nó kiểm lưu note.

### Nhóm nguyên nhân

| Nhóm | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Data leak giữa tests | Thứ tự suite ảnh hưởng | Isolate fixture/DB |
| Race coroutine | Assert trước state update | Đồng bộ test clock/idle/condition |
| External network | Timeout không ổn định | Fake backend và test network riêng |
| Animations | Node chưa ở trạng thái chạm được | Semantics idle/test clock |
| IME | Bàn phím chưa mở/đang đóng | Chờ UI/focus state |
| API variability | Permission dialog khác | Branch theo OS/target |
| UI selector yếu | Nhiều node cùng text | Stable tags/identity |
| Device resource pressure | Emulator overload | Bớt shard/profile, đo CPU/RAM |
| Dirty permission state | Case phụ thuộc test trước | Reset permission/test package |
| WorkManager scheduling | Lịch OS không deterministic | Test driver cho logic; E2E riêng |
| OEM background management | Chỉ fail trên một hãng | Reproduce trên máy thật, policy phù hợp |

### Tại sao không dùng mọi test retry 3 lần?

Retry có thể che race/data loss thực. Có thể cấu hình rerun để **thu thêm evidence**, nhưng trạng thái release gate phải phân biệt “pass ngay lần đầu” và “chỉ pass khi retry”.

## 56. Không skip một API level chỉ vì case thường fail

Ví dụ một test permission:

```kotlin
if (Build.VERSION.SDK_INT < 33) {
    return
}
```

Nếu test chỉ có ý nghĩa với `POST_NOTIFICATIONS` runtime, cách này có thể hợp lý khi test được đánh dấu rõ **not applicable** trên API thấp. Nhưng đừng áp dụng để bỏ qua toàn bộ chức năng notification trên API 32 — thông báo vẫn có cơ chế/cấu hình khác phải test.

### Phân biệt

- **Not applicable:** tính năng nền tảng không tồn tại trên API đó.
- **Unsupported:** sản phẩm chủ đích không hỗ trợ vì minSdk/feature policy.
- **Skipped:** test chưa chạy vì hạ tầng/cấu hình.
- **Failed:** test chạy, expected không đạt.
- **Flaky:** test chạy cho kết quả không nhất quán.

Báo cáo thống kê phải phân loại đúng; không tính mọi skip là pass.

## 57. API branch tests phải xác minh cả hai phía thay đổi

Một ví dụ notification permission:

```text
API 32:
  Không có runtime POST_NOTIFICATIONS theo mô hình API 33.
  Kiểm chức năng notification trong cơ chế phù hợp API 32.

API 33:
  Test denied → app không crash, UI nói đúng.
  Test granted → notification được đưa ra đúng chính sách.
  Test tapping → mở note/account đúng.
```

Tương tự:

- Photo Picker không được suy là có cùng trải nghiệm trên mọi system image.
- IME Back/predictive Back có behavior OS/target khác.
- Edge-to-edge trên API 35 với target phù hợp cần kiểm system bars.
- API 26 nếu là minSdk thì phải chạy ít nhất một test cài đặt/khởi động/chức năng trọng tâm.
- Máy thiếu camera/Play Store không có nghĩa app phải crash; test fallback hoặc mark unsupported đúng điều kiện.

### Không hardcode UI text của hệ thống

Dialog từ Google Play/Android permission có thể được bản địa hóa, OEM thay wording, và system images khác nhau. Tránh assert exact English strings của system dialog khi không cần; dùng UiAutomator/permission state/API contract và kiểm kết quả của app.

## 58. UI Automator và Espresso với system UI

Compose UI tests làm việc tốt với **semantics tree của Compose**, nhưng permission dialog, notification shade, Settings và một số picker là UI **của hệ thống** nằm ngoài Compose tree.

### Chọn công cụ phù hợp

- **Compose test:** composable, navigation/render state trong app.
- **Espresso:** Views/interop, app UI theo cơ chế Espresso.
- **UI Automator:** system UI, app khác, notification shade, permission dialogs và các luồng liên ứng dụng.

### Ví dụ khái niệm với UI Automator

```kotlin
// Pseudocode: API và selector cụ thể phải chọn
// theo phiên androidx.test.uiautomator của dự án.
val device = UiDevice.getInstance(
    InstrumentationRegistry.getInstrumentation()
)

// Tìm permission dialog của hệ thống hoặc picker bằng
// resource ID / text / selector theo OS đã xác minh.
// Tránh dựa vào tọa độ cứng hoặc chuỗi tiếng Anh duy nhất.
```

### Cảnh báo

- UI Automator còn phụ thuộc bản OS/locale/permission dialogs và thuộc app khác.
- Không mặc định mở được mọi màn Settings bằng cùng intent/selector trên mọi OEM.
- Với test permission denied, không dùng rule tự cấp quyền trước test.
- Có thể điều phối bằng cách đặt permission test state từ harness khi hợp lệ, nhưng vẫn phải test UX denial/grant thực với thiết bị.

## 59. Kiểm bảo mật khi đổi A→B trong cùng device session

Một journey trọng tâm cần chạy trên ít nhất một API cũ/hiện hành:

```text
Given:
  A/n-42 = "Ghi chú riêng A", ACTIVE.
  B/n-42 = "Ghi chú riêng B", ACTIVE.
  A đang login, đã xem detail A/n-42.

When:
  A logout.
  B login.
  Mở Notes list và detail n-42.

Then:
  Không thấy title/body của A.
  ViewModel/StateFlow B không replay snapshot A.
  Query Room phải scope account B.
  WorkManager không dùng token B gửi outbox A.
  Notification/deep link A không tự mở dữ liệu A dưới B.
```

### Vì sao chạy trên nhiều API?

Dữ liệu Room/account logic có thể đúng trên mọi API, nhưng notification PendingIntent, lifecycle/process recreation và background restrictions có đường hệ thống khác nhau. Kết hợp test repository mạnh với một số E2E theo API/thiết bị.

## 60. Release gate mẫu

Một chính sách phát hành có thể yêu cầu:

- 100% **critical-path behavioral tests** pass trên ma trận bắt buộc đã chọn.
- Không có regression dữ liệu khi create/edit/archive/unarchive.
- Không rò dữ liệu giữa account A/B.
- Không crash/ANR nghiêm trọng trên thiết bị RAM thấp trong journey cốt lõi.
- App launch/IME/Back/edge-to-edge/permissions hoạt động trên API thấp nhất và bản mới nhất hỗ trợ.
- Có bằng chứng test ít nhất một thiết bị thật cho các tích hợp hardware/OEM quan trọng.
- Mỗi failure/skip có triage, risk owner và quyết định rõ.
- Kết quả report truy vết được tới **build SHA + device profile + variant**.

### Không cần một ma trận tối đa vô hạn

Thêm 100 cấu hình emulator chưa chắc hiệu quả bằng test đúng **quy tắc khác biệt và đường rủi ro cao**. Release gate nên có căn cứ từ usage distribution, tính năng và lỗi production, không chạy máy chỉ để đủ số lượng.

## 61. Quy trình thực tế chạy một hành trình trên ba môi trường

Chọn một hành trình ngắn **“Tạo note offline, mở lại và đồng bộ”**:

| Checkpoint | Emulator API thấp | Emulator API mới | Thiết bị thật |
| --- | --- | --- | --- |
| Install/launch | Pass/Fail | Pass/Fail | Pass/Fail |
| Login A test | Pass/Fail | Pass/Fail | Pass/Fail |
| Offline create note | Room + outbox | Room + outbox | Room + outbox |
| IME tiếng Việt | Semantics/keyboard | Semantics/keyboard | IME thực |
| Background/restore | Process test | Process test | OEM restrictions |
| Online sync | Fake/controlled network | Fake/controlled network | Wi-Fi/mobile |
| Archive/unarchive | SQL + UI | SQL + UI | UI + latency |
| Account A→B | No leak | No leak | No leak |
| Logs/screenshots | Attach artifacts | Attach artifacts | Privacy-reviewed artifacts |

### Sau mỗi lần chạy

1. Ghi ngày, build SHA, test case ID, môi trường.
2. Đánh dấu **PASS / FAIL / NOT APPLICABLE / NOT RUN**.
3. Nếu fail, lưu evidence và tạo issue liên kết đến case.
4. Nếu pass trên emulator nhưng fail máy thật, điều tra khác biệt thay vì xóa test.
5. Hoàn nguyên device state cho người kiểm tiếp theo.
6. Không ghi “đã chạy máy thật” nếu mới chỉ chạy emulator.

## 62. Bài thực hành

Các bài dùng ứng dụng ghi chú giả định có **Compose + ViewModel/StateFlow + Room + WorkManager**. Khi cần số liệu, dùng đúng các dữ kiện trong từng bài; không cộng dồn các trường hợp độc lập. Hãy viết **Given – When – Then**, chọn môi trường chạy và mô tả bằng chứng cần lưu trước khi mở phần đáp án.

### Bài 1 — Ma trận theo minSdk

Ứng dụng có `minSdk=26`, `targetSdk=35`. Nhóm QA chỉ chạy **build-managed emulator API 30 và 33** trên mọi PR.

**Yêu cầu:** Vì sao chưa đủ? Tối thiểu cần thêm những cấu hình nào và vì sao API 26 cần cách chạy khác managed devices?

### Bài 2 — Một emulator xanh

Một UI test trên emulator API 33 chạm Add, nhập “Cà phê sáng” rồi thấy snackbar “Đã lưu”. Người phát triển kết luận chức năng Save hoạt động trên mọi Android.

**Yêu cầu:** Kết luận thiếu những bằng chứng nào? Đề xuất hai test bổ sung có giá trị cao.

### Bài 3 — Compose semantics

Composable có TextField tag `note.editor.title`, Button tag `note.editor.save`. Test cần gõ `“Cà phê sáng”` và xác minh callback nhận đúng chuỗi.

**Yêu cầu:** Viết pseudocode dùng `runComposeUiTest` v2 và giải thích không cần tap theo tọa độ.

### Bài 4 — Migration Compose UI testing v1→v2

Sau khi chuyển test environment sang v2, test gọi `viewModel.loadNotes()` rồi assert state ngay lập tức, đôi lúc fail vì vẫn đang Loading.

**Yêu cầu:** Giải thích sự khác nhau của dispatcher; phương án đồng bộ nào phù hợp hơn `Thread.sleep(500)`?

### Bài 5 — Offline-first tạo note

Cho:

```text
A đăng nhập; Room ban đầu trống.
Mạng offline; server request expected = 0.
Người dùng tạo title="Cà phê sáng", body="Mua hạt".
Sau Save, noteId=n-42.
```

**Yêu cầu:** Assert nào ở UI, Room và outbox? Có được báo “Đã đồng bộ” ngay không?

### Bài 6 — Hai phương pháp offline

Test A dùng `FakeNotesSyncApi.result=Offline`. Test B tắt network trên emulator. Cả hai chạy Save.

**Yêu cầu:** Test nào kiểm logic deterministic tốt hơn và test nào kiểm điều kiện OS/network thật? Có cần cả hai không?

### Bài 7 — Killed sau Room commit

`notes(A,n-42)` và outbox `CREATE/PENDING` đã commit, nhưng process bị hệ thống kill trước khi app enqueue WorkManager.

**Yêu cầu:** Dữ liệu nào còn sau mở lại? Có thể đảm bảo Worker tự thức dậy chỉ từ một row SQLite chưa có WorkRequest không?

### Bài 8 — Rotation và process death

Test gọi `ActivityScenario.recreate()`, text draft vẫn còn. Người phát triển nói đã kiểm process death.

**Yêu cầu:** Giải thích vì sao sai; đề xuất test process restart thực và cách quan sát PID/Room.

### Bài 9 — Force-stop

QA chạy `adb shell am force-stop com.example.notebook` rồi chờ WorkManager tiếp tục sync ngay. Không có network job xuất hiện. QA báo bug “WorkManager mất lệnh khi app chết”.

**Yêu cầu:** Cần phân biệt điều gì? Test lại thế nào để kết luận chính xác?

### Bài 10 — Notification API 32/33

App dùng notification “Đồng bộ hoàn tất”. Một test yêu cầu permission dialog `POST_NOTIFICATIONS` trên **mọi** API.

**Yêu cầu:** Sửa nhánh test trên API 32 và API 33; cần kiểm gì ở trạng thái denied và granted?

### Bài 11 — Photo Picker

App gọi Photo Picker, user chọn ảnh, WorkManager sẽ upload file gốc sau vài giờ. Trên một emulator AOSP, picker khác trải nghiệm máy thật có Google Photos.

**Yêu cầu:** Cần ghi những thông số môi trường nào, và vì sao lưu `Uri.toString()` vào Room chưa đủ đảm bảo upload về sau?

### Bài 12 — Bàn phím che Save

Trên máy nhỏ, IME tiếng Việt mở thì nút Save bị che. Trên tablet emulator, test pass.

**Yêu cầu:** Thiết kế test nào giúp phát hiện lỗi, bao gồm keyboard/Back/insets và font scale?

### Bài 13 — Hành vi Back với nháp

Editor có draft chưa lưu. Nhấn toolbar Back thấy dialog đúng nhưng vuốt system Back làm mất draft.

**Yêu cầu:** Lỗi ở tầng nào? Cần chạy những con đường Back nào và ở các loại thiết bị/API nào?

### Bài 14 — Tablet hai pane

Phone có luồng `List→Detail→Editor`, tablet hiển thị `List|Detail/Editor`. Khi archive, tablet vẫn hiện note vừa archived trong pane phải.

**Yêu cầu:** Có nên dùng cùng golden screenshot phone/tablet? Assert nghiệp vụ nào phải giống nhau?

### Bài 15 — Hai note cùng tiêu đề

A/n-42 và A/n-43 đều có title “Cà phê sáng”. Test gọi `onNodeWithText("Cà phê sáng")` và có nhiều match.

**Yêu cầu:** Nên sửa DAO hay selector UI test? Dùng identity nào?

### Bài 16 — Account A/B leakage

A/n-42 và B/n-42 có cùng noteId nhưng khác title. A logout, B login; ViewModel B tạm hiện title A do cache replay.

**Yêu cầu:** Đây là lỗi gì? Test phải assert dữ liệu nào và cần kiểm trên tầng nào?

### Bài 17 — Flaky do sleep

Một test đợi `Thread.sleep(250)` sau Save và fail 1/10 lần trên CI. Developer tăng thành `sleep(2000)`.

**Yêu cầu:** Vì sao chưa đúng? Thay bằng assertion/synchronization nào?

### Bài 18 — Group và shard

CI có group **2 API/device profiles**, cấu hình **3 shards** cho mỗi profile.

**Yêu cầu:** Có bao nhiêu test device instances nếu mọi shard được provision? Có bao nhiêu **loại môi trường API** được bao phủ? Tác động tài nguyên là gì?

### Bài 19 — Bug report tái hiện

QA gửi: “Lưu note không được trên điện thoại Android. Có lúc được.”

**Yêu cầu:** Hãy viết tối thiểu 10 trường thông tin phải thêm để debug, nhất là liên quan process/network/IME.

### Bài 20 — Release gate

Một bản build vượt 100% tests trên một emulator API 33. **Chưa chạy máy thật**, chưa chạy API thấp nhất, chưa test permission denied, chưa kiểm A/B, và chưa test offline process death.

**Yêu cầu:** Có đủ bằng chứng phát hành không? Đề xuất thứ tự ưu tiên test còn thiếu và cách báo cáo trạng thái không được chạy.

## 63. Tự đối chiếu và hướng giải

**Bài 1:** Thiếu coverage API thấp nhất `26`, API gần mới như `35` và ít nhất một đường thiết bị thật theo sản phẩm. Build-managed devices yêu cầu **API 27+**, nên API 26 cần emulator chạy ngoài cơ chế đó hoặc device farm phù hợp. `targetSdk=35` còn tăng rủi ro edge-to-edge/system behavior trên API phù hợp; phải kiểm cả máy và target.

**Bài 2:** Snackbar không chứng minh Room commit, outbox, process restart, permission, tablet hoặc OS khác. Thêm integration test đọc Room/outbox sau Save và test process death/file-backed restore; sau đó mở rộng API/device matrix.

**Bài 3:** `runComposeUiTest { setContent { MiniNoteEditor(onSave={...}) }; onNodeWithTag("note.editor.title").performTextInput("Cà phê sáng"); onNodeWithTag("note.editor.save").performClick(); runOnIdle { assertEquals("Cà phê sáng", saved) } }`. Semantics dùng identity của node, không phụ thuộc tọa độ/density.

**Bài 4:** API test v2 dùng `StandardTestDispatcher`, coroutine có thể đang queued thay vì chạy ngay như kiểu v1. Dùng `waitForIdle`/`runOnIdle`, scheduler v2 hoặc `runComposeUiTest` cho coroutine tests; tránh sleep và hai test clocks tách biệt.

**Bài 5:** UI phải hiện note và “Đã lưu trên thiết bị/chờ đồng bộ”. Room có đúng `(A,n-42)` và raw title/body, outbox có một `CREATE/PENDING`. Expected server ACK=0 khi offline. Không được nói “Đã đồng bộ” trước server ACK.

**Bài 6:** Fake API cho kết quả deterministic, phù hợp test nhanh và error branches. Mất mạng emulator/thiết bị kiểm network callbacks, WorkManager constraints, timeout và OS behavior. Nên có cả hai ở các tầng khác nhau.

**Bài 7:** Room note + outbox còn nếu transaction đã commit vào database file-backed. Không thể bảo đảm tự thức dậy chỉ vì row SQLite; cần WorkRequest đã có, backend/OS trigger, app-start reconciliation hoặc lịch recovery đã thiết kế.

**Bài 8:** `ActivityScenario.recreate()` không tiêu diệt process/ViewModel graph như OS kill. Dùng harness đưa app background, xác minh PID biến mất rồi relaunch, kiểm database và DI được tạo lại. Không dùng force-stop như test process death duy nhất.

**Bài 9:** `force-stop` đưa package vào stopped state với hạn chế giao job/broadcast. Test OS kill bình thường riêng; theo dõi PID và sau relaunch/recovery. Nếu lệnh outbox biến mất, đó có thể là bug persistence; nếu Worker chưa chạy khi force-stopped, không tự kết luận WorkManager hỏng.

**Bài 10:** API 32 không dùng runtime `POST_NOTIFICATIONS` như API 33+; vẫn kiểm hành vi notification theo cơ chế của API 32. API 33 test denied (không crash, UX phù hợp) và granted (notification/post/tap đúng account). Trạng thái permission phải được reset/kiểm.

**Bài 11:** Ghi API, system image AOSP/Google/Play, provider, loại URI, grant, network/locale và app target. URI không phải quyền vĩnh viễn; cần persist permission nếu contract hỗ trợ hoặc copy original vào app-private storage trước upload nền dài.

**Bài 12:** Trên phone nhỏ + font scale lớn, focus text field, mở IME, cuộn tới Save và chạm; thử system Back đóng IME mà không mất draft; kiểm orientation/insets; thử ít nhất một keyboard thực nếu hỗ trợ TELEX/VNI quan trọng.

**Bài 13:** System Back/gesture đi qua handling khác toolbar; cần test toolbar button, system Back button, gesture/predictive Back ở API phù hợp và cả trường hợp IME đang mở. Assert dialog/giữ draft theo policy trên phone và tablet.

**Bài 14:** Không nên dùng cùng screenshot vàng cho bố cục khác nhau. Assert note được archive đúng một lần, biến mất khỏi ACTIVE, hiện trong Archived và pane detail cập nhật theo state/identity, bất kể 1-pane hay 2-pane.

**Bài 15:** Không sửa DAO để gộp title. Dùng tag row `note.row:A:n-42`/`note.row:A:n-43` hoặc semantics parent/ID. Assert hai note vẫn độc lập, không dùng `onFirst()` che ambiguous selection.

**Bài 16:** Đây là rò dữ liệu cross-account. Assert sau login B không thấy title/body A ở UI, Room queries scope account, cache/StateFlow không replay A, Worker không gửi command A bằng token B và notifications/deep links không mở nội dung A.

**Bài 17:** Sleep phụ thuộc tốc độ CI và không buộc backend/Room/Compose hoàn tất. Dùng `waitUntil` với điều kiện node xuất hiện, `runOnIdle`/`waitForIdle` cho UI, fake backend trigger/IdlingResource cho async; log nguồn state khi timeout.

**Bài 18:** Có thể có **2 × 3 = 6** test device instances nếu tất cả shard được provision. Nhưng chỉ có **2 loại môi trường profile/API**, không phải 6 API khác nhau. Tăng RAM/CPU/disk/time orchestration; giảm shards nếu CI host quá tải.

**Bài 19:** Bổ sung ít nhất: test case ID, build SHA/variant, manufacturer/model, device API, targetSdk, locale/IME, orientation/window size, font scale, trạng thái mạng, dữ liệu test/Room trước test, tài khoản, các bước tái hiện, expected/actual, process/force-stop state và logcat/screenshot có redaction.

**Bài 20:** Chưa đủ. Ưu tiên: (1) Room/outbox/offline save không mất; (2) A/B isolation; (3) OS/API thấp nhất và API mới liên quan; (4) process death; (5) permission denied/granted; (6) máy thật với IME/notification/OEM; (7) tablet/accessibility/performance theo sản phẩm. Ghi các case thiếu là **NOT RUN** hoặc **NOT APPLICABLE** nếu thật sự không áp dụng; không tính là PASS.

## 64. Checklist trước khi kết luận “UI flow chạy được”

| Mục | Kỳ vọng |
| --- | --- |
| Device coverage | Có API thấp nhất, API chuyển đổi quan trọng và bản mới được hỗ trợ |
| Hardware | Có test thiết bị thật cho các rủi ro phần cứng/OEM |
| Environment | Ghi API, targetSdk, ABI, locale, font, form factor, image type |
| Install state | Phân biệt clean install, upgrade, restore |
| Compose testing | Dùng semantics/tags, kiểm đúng version v1/v2 |
| Test state | Fixture, fake server và account độc lập giữa tests |
| Save | UI phản ánh **Room commit**, không chỉ click |
| Offline | Note + outbox tồn tại, không báo server ACK giả |
| Online | WorkManager sync đúng account/revision và idempotent |
| Account A/B | Không rò UI/Room/notification/cache/outbox |
| Lifecycle | Rotation, process death, force-stop được test tách biệt |
| Input | IME tiếng Việt, bàn phím che nút, focus, Back |
| Navigation | Toolbar Back, system Back, gesture/predictive khi áp dụng |
| Permission | Denied/granted và các nhánh API/target |
| Media | Photo Picker/SAF, content URI, grant/copy policy |
| Notification | Channel, runtime permission, tap-to-open |
| Adaptive | Compact phone, tablet, foldable/window resize |
| Accessibility | Labels, focus order, touch target, font scale |
| Screenshots | Có baseline đúng device profile; không thay behavior test |
| Sync timing | Không dùng sleep cố định; chờ condition/driver đúng |
| WorkManager | Không kỳ vọng job chạy tức thì hoặc khi force-stopped |
| CI | Smoke trên PR, matrix rộng nightly/release |
| Failures | Evidence, root cause, retries/skip được phân loại |
| Security | Không dùng dữ liệu thật, không log token/body nhạy cảm |
| Reports | Trace tới commit SHA, test case và device configuration |
| Release | Critical paths pass và các rủi ro còn lại được review rõ |

## 65. Tài liệu Android chính thức và giới hạn ví dụ

1. [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): semantics, UI actions/assertions.
2. [Android Developers — Migrate to Compose testing v2 APIs](https://developer.android.com/develop/ui/compose/testing/migrate-v2): package v2, scheduler và các API test mới.
3. [Android Developers — Compose test synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization): mainClock, idling resources và các giới hạn async.
4. [Android Developers — Common Compose testing patterns](https://developer.android.com/develop/ui/compose/testing/common-patterns): component vs Activity test.
5. [Android Developers — Build-managed devices](https://developer.android.com/studio/test/managed-devices): tạo emulator, device groups, sharding và CI.
6. [Android Developers — Test your app](https://developer.android.com/studio/test): test classes, instrumentation, Android Studio runner.
7. [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): test scheduler, worker behavior và work-testing.
8. [Android Developers — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator): tương tác system UI, permission dialogs.
9. [Android Developers — App architecture](https://developer.android.com/topic/architecture): UI state, repository và testability.
10. [Android Developers — Android version changes](https://developer.android.com/about/versions): hành vi thay đổi theo API level/targetSdk.
11. [Android Developers — Adaptive UI](https://developer.android.com/develop/ui/compose/layouts/adaptive): window size và form factors.
12. [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): performance, startup, jank trên thiết bị.

> **Giới hạn học tập:** Một số type như `NotesRepository`, `NoteSnapshot`, `NoteCommand`, `NotesSyncApi` và `MainActivity` là **mẫu kiến trúc**, không phải class Android tạo sẵn. Các đoạn Gradle phụ thuộc Android Gradle Plugin, BOM và system images đã cài. Những lệnh ADB/Gradle trong bài là hướng dẫn tự thực hiện trên môi trường thử nghiệm — **không có lệnh nào đã được chạy trên máy người dùng trong bước biên soạn**. Việc biên dịch và QA API theo dependency cụ thể của dự án là bước riêng.

## 66. Ghi nhớ

**“Chạy luồng trên thiết bị thật, máy ảo và nhiều API level” nghĩa là có bằng chứng rằng một hành trình người dùng quan trọng giữ đúng nghiệp vụ ở các điều kiện phần mềm/phần cứng đại diện — không phải chạy cùng một test trên nhiều tên máy rồi đếm số lần xanh.**

Hãy định nghĩa trước **Given–When–Then**: từ thao tác Compose qua ViewModel/StateFlow tới **Room commit**, outbox và WorkManager khi online; đối chiếu **đúng account, đúng note ID, đúng trạng thái**. Dùng Compose semantics/tests v2 khi thư viện hỗ trợ, fake backend cho test ổn định, và test thiết bị thật cho IME, permission/system UI, network, OEM background restrictions. Đặc biệt phải tách **Activity recreation**, **process death bình thường** và **force-stop**, vì chúng không có cùng quy tắc khôi phục.

Ma trận nên gồm **API thấp nhất được hỗ trợ, API gắn với thay đổi nền tảng quan trọng, API mới, compact phone/tablet và ít nhất một thiết bị thật phù hợp sản phẩm**. Gradle Managed Devices giúp tự động hóa emulator từ API 27+, còn API cũ/thiết bị vật lý cần giải pháp chạy riêng. Test phải có dữ liệu độc lập, đồng bộ qua condition thay vì `Thread.sleep`, report đủ cấu hình và không biến skipped/flaky thành “passed”.

**Bất biến cuối cùng:** sau khi người dùng tạo và lưu một ghi chú offline, dữ liệu còn nguyên khi app được tạo lại; khi mạng trở lại, đồng bộ không nhân đôi hoặc gửi sai account; khi Archive, Back, IME, permission, orientation hay chuyển A→B, UI luôn phản ánh đúng dữ liệu bền vững. Đó mới là tiêu chuẩn “luồng chạy được” có ý nghĩa trước khi phát hành qua Google Play.
