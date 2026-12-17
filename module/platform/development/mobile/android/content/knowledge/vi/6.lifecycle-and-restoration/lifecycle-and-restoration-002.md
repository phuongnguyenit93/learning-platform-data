# Phân biệt rời màn hình bằng Back với đưa ứng dụng về nền bằng Home

Trong ứng dụng Android phát triển bằng **Kotlin và Jetpack Compose**, người dùng có thể vuốt **Back** để trở về màn hình trước hoặc vuốt **Home** để rời ứng dụng và quay về launcher. Hai thao tác đôi khi làm giao diện ứng dụng biến mất khỏi màn hình, nhưng **ý nghĩa về điều hướng, vòng đời và phục hồi trạng thái không giống nhau**.

Bài học thuộc chương **Vòng đời và phục hồi** này giúp bạn phân biệt: màn hình nào bị lấy khỏi *back stack*, task ứng dụng có còn tồn tại hay không, những callback vòng đời nào có thể xuất hiện, và dữ liệu nào phải được lưu để người dùng tiếp tục công việc. Kiến thức này áp dụng trực tiếp cho màn hình Compose dùng ViewModel/StateFlow, biểu mẫu có bản nháp, dữ liệu lưu bằng Room và tác vụ đồng bộ sử dụng WorkManager.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích đúng vai trò của **Back**, **Home**, **Activity**, **task** và **navigation back stack**.
2. Phân biệt Back từ màn hình con, Back tại màn hình gốc và Home khi ứng dụng đang ở bất kỳ màn hình nào.
3. Dự đoán những chuyển đổi vòng đời *thường gặp* và giải thích vì sao không được dựa riêng vào `onPause()`, `onStop()` hoặc `onDestroy()` để xác định thao tác của người dùng.
4. Chọn `remember`, `rememberSaveable`, ViewModel, `SavedStateHandle`, Room và WorkManager cho từng loại trạng thái.
5. Tự kiểm chứng bằng một ứng dụng Compose nhỏ, Logcat và các thao tác Back/Home trên emulator hoặc thiết bị thật.

## 2. Ba khái niệm cần tách riêng

### 2.1. Activity, màn hình Compose và task không phải một đối tượng

**Activity** là thành phần Android có vòng đời như `onCreate()`, `onStart()`, `onResume()`, `onPause()`, `onStop()` và `onDestroy()`. Một Activity có thể hiển thị **nhiều màn hình Compose** thông qua Navigation Compose mà không tạo Activity mới cho mỗi màn hình.

**Task** là tập các Activity mà hệ thống tổ chức cho một hành trình của người dùng. **Back stack** mô tả các đích điều hướng có thể quay lại. Trong ứng dụng một Activity dùng Navigation Compose, thư viện điều hướng còn duy trì *back stack các destination* bên trong Activity. Vì vậy, lệnh đưa một destination ra khỏi back stack **không nhất thiết** dẫn đến `onPause()` hay `onDestroy()` của Activity.

Ví dụ ứng dụng ghi chú có luồng:

```text
Task của ứng dụng ghi chú
└── MainActivity (đang RESUMED)
    └── Navigation Compose back stack
        ├── Danh sách ghi chú
        └── Chi tiết ghi chú   ← destination đang hiển thị
```

Nhấn Back tại **Chi tiết ghi chú** thường lấy destination này ra khỏi back stack và hiển thị **Danh sách ghi chú**. `MainActivity` có thể vẫn ở trạng thái `RESUMED` suốt quá trình. Nhấn Home khi đang ở Chi tiết ghi chú thường đưa **cả task** về nền; destination Chi tiết vẫn là điểm quay lại nếu task và trạng thái liên quan còn được giữ hoặc phục hồi.

### 2.2. Back thể hiện ý định điều hướng

Back (nút điều hướng hoặc thao tác vuốt cạnh màn hình) có nghĩa người dùng muốn **quay về đích trước trong hành trình điều hướng**. Tùy trạng thái back stack và cơ chế xử lý Back:

- Từ màn hình con: Navigation Compose thường `pop` destination hiện tại để quay về destination trước.
- Từ màn hình gốc không còn destination trước: hệ thống sẽ áp dụng hành vi Back tại root Activity/task; kết quả phụ thuộc phiên bản Android và cấu hình ứng dụng.
- Nếu ứng dụng xử lý Back có chủ đích, chẳng hạn hiển thị hộp thoại xác nhận khi có bản nháp chưa lưu, ứng dụng có thể trì hoãn việc rời màn hình cho đến khi người dùng quyết định.

**Back không đồng nghĩa với “đóng tiến trình ứng dụng”**. Dù một Activity kết thúc, tiến trình có thể vẫn tồn tại; dù Activity chưa kết thúc, hệ thống vẫn có thể hủy tiến trình khi không còn ở foreground.

### 2.3. Home thể hiện ý định chuyển sang ứng dụng khác

Home đưa người dùng đến **launcher** và thường đưa task ứng dụng hiện tại về nền. Nó không có nghĩa người dùng muốn xóa lịch sử điều hướng hoặc hủy bản nháp. Nếu tiến trình còn sống, khi quay lại bằng biểu tượng ứng dụng/Recent apps, người dùng thường trở về màn hình đang xem.

Hệ thống **có quyền thu hồi tiến trình ở nền** để giải phóng tài nguyên. Khi đó, Activity và UI có thể phải được tạo lại từ trạng thái đã lưu. Việc nhấn Home **không phải cam kết** mọi đối tượng trong bộ nhớ sẽ được giữ mãi.

> **Điểm dễ nhầm trên Android 12 trở lên:** với **root launcher Activity** trong tình huống hệ thống áp dụng hành vi mặc định, Back có thể **đưa Activity/task về nền thay vì finish Activity**. Hành vi cụ thể còn tùy phiên bản hệ thống, cấu hình và việc ứng dụng tùy chỉnh xử lý Back. Do đó không thể dùng quy tắc tuyệt đối “Back luôn hủy Activity, Home luôn giữ Activity”. Hãy phân biệt theo **ý định điều hướng và trạng thái back stack thực tế**.

## 3. So sánh Back và Home theo tình huống

Giả sử ứng dụng chỉ có một `MainActivity` và hai destination `list` → `detail` trong Navigation Compose:

| Thao tác | Back stack / màn hình đích | Vòng đời Activity thường thấy | Điều cần chú ý |
| --- | --- | --- | --- |
| Back từ `detail` | `detail` được pop, hiện `list`. | `MainActivity` thường **vẫn `RESUMED`**, không nhất thiết gọi `onPause()`/`onStop()`. | Trạng thái gắn với destination đã bị pop có thể bị hủy. |
| Home từ `detail` | Task chuyển nền; `detail` thường vẫn là destination hiện tại. | Thường `onPause()` rồi `onStop()` khi Activity bị che hoàn toàn. | Tiến trình có thể bị hệ thống hủy sau đó. |
| Mở lại ứng dụng sau Home | Nếu task còn, thường trở về `detail`; nếu Activity bị tạo lại, cần phục hồi trạng thái hợp lệ. | Có thể `onRestart()` → `onStart()` → `onResume()` hoặc bắt đầu từ `onCreate()`. | Không dựa vào việc ViewModel cũ chắc chắn còn sống. |
| Back từ `list` (root) | Không có destination trước để pop. | Tùy Android/cấu hình: task có thể chuyển nền hoặc Activity kết thúc. | Kiểm tra hành vi mặc định trên thiết bị mục tiêu. |
| Xoay màn hình khi đang ở `detail` | Vẫn là cùng hành trình điều hướng nếu state được phục hồi. | Activity thường được tạo lại do thay đổi cấu hình. | Đây không phải Back hay Home, nhưng giúp kiểm tra lưu trạng thái UI. |
| Gạt task khỏi Recent apps | Người dùng loại task khỏi danh sách tác vụ gần đây. | Không có bảo đảm một chuỗi callback kết thúc đầy đủ. | Khác Home; không dùng để suy đoán chắc chắn hành vi process death thông thường. |

Trong ứng dụng **nhiều Activity**, Back có thể kết thúc Activity đang hiển thị và làm lộ Activity phía dưới; Home có thể đưa cả task chứa các Activity đó về nền. Khi đọc bảng trên, cần giữ rõ giả định **một Activity, nhiều destination Compose**; không áp nguyên xi chuỗi callback này cho mọi ứng dụng.

## 4. Đọc đúng vòng đời: điều gì xảy ra và điều gì không được giả định?

Một lần tạo và hiển thị Activity mới thường đi qua:

```text
onCreate() → onStart() → onResume()
```

Khi nhấn Home và Activity bị che hoàn toàn, chuỗi thường gặp:

```text
onPause() → onStop()
```

Nếu người dùng quay lại trước khi Activity bị hủy, thường có:

```text
onRestart() → onStart() → onResume()
```

Nếu hệ thống đã hủy tiến trình ở nền, ứng dụng có thể khởi tạo Activity mới và phục hồi từ saved state:

```text
onCreate(savedInstanceState) → onStart() → onResume()
```

Các chuỗi trên là **mẫu điển hình**, không phải lời hứa rằng mọi callback sẽ luôn xuất hiện với đúng thứ tự, đặc biệt khi có đa cửa sổ, Picture-in-Picture, màn hình che một phần, hệ thống thiếu tài nguyên hoặc tiến trình bị dừng bất ngờ. Không suy ra người dùng nhấn Home chỉ vì thấy `onPause()`: một hộp thoại hệ thống hoặc Activity khác cũng có thể đưa Activity hiện tại vào trạng thái tạm dừng.

`onDestroy()` **không phải callback lưu dữ liệu đáng tin cậy**. Khi hệ thống hủy tiến trình, callback này có thể không được gọi. Nếu cần giữ dữ liệu người dùng, phải lưu theo thời điểm và cơ chế phù hợp, không chờ `onDestroy()`.

### Activity lifecycle khác với destination lifecycle

Navigation Compose quản lý vòng đời cho từng `NavBackStackEntry`. Khi chuyển `list` → `detail`, Activity có thể vẫn `RESUMED` nhưng destination cũ thay đổi mức vòng đời; khi pop `detail`, ViewModel được scope theo **entry `detail`** sẽ được dọn khi entry bị xóa. Ngược lại, ViewModel scope theo **Activity** có thể sống lâu hơn destination. Vì vậy câu hỏi quan trọng là **state thuộc về Activity, destination hay dữ liệu nghiệp vụ lâu dài**.

Trên Compose, `DisposableEffect` có `onDispose` khi composable rời composition, nhưng đó là **vòng đời composition**, không phải bằng chứng chắc chắn Activity đã `onDestroy()`. Một màn hình bị pop có thể rời composition trong khi Activity vẫn hoạt động.

## 5. Chọn nơi lưu trạng thái khi người dùng Back hoặc Home

Ứng dụng Android không nên chỉ dựa vào một cơ chế lưu cho tất cả thông tin. Chọn theo **phạm vi sống** và **mức độ quan trọng**:

| Cơ chế | Phù hợp với | Khi Back pop destination | Sau Home và process death |
| --- | --- | --- | --- |
| `remember` | Trạng thái UI tạm thời khi composable còn ở composition. | Thường mất khi destination bị xóa. | Không bảo đảm được khôi phục khi composition/tiến trình tạo lại. |
| `rememberSaveable` | Giá trị UI nhỏ, có thể lưu bằng cơ chế saved instance state (hoặc `Saver`). | State của destination đã pop thường bị loại bỏ. | Có thể phục hồi khi Android cấp saved state hợp lệ; không thay thế lưu dữ liệu bền vững. |
| `ViewModel` | UI state và logic của màn hình, tồn tại qua thay đổi cấu hình trong phạm vi owner. | ViewModel scope theo entry bị pop sẽ bị clear. | Khi process bị hủy, ViewModel cũ mất; instance mới cần khởi tạo lại. |
| `SavedStateHandle` | ID, bộ lọc, tham số điều hướng hoặc dữ liệu UI nhỏ cần tạo lại state của ViewModel. | State của entry bị pop không phải kho lưu lâu dài. | Có thể phục hồi qua saved state nếu điều kiện hệ thống cho phép. |
| **Room** | Ghi chú đã lưu, bản nháp quan trọng, hàng đợi dữ liệu nghiệp vụ cục bộ. | Dữ liệu vẫn tồn tại dù màn hình biến mất. | Thường bền qua process death và khởi động lại ứng dụng; tùy thao tác xóa dữ liệu/gỡ cài đặt. |
| **WorkManager** | Yêu cầu công việc nền cần có khả năng được thực thi lại theo điều kiện. | Không phụ thuộc màn hình đang còn trong back stack. | Các yêu cầu công việc bền vững có thể tiếp tục/được lập lịch lại sau khi tiến trình bị hủy; không bảo đảm chạy ngay lập tức. |

`rememberSaveable` và `SavedStateHandle` phù hợp với **trạng thái nhỏ** để xây dựng lại UI, chẳng hạn chuỗi tìm kiếm hoặc ID ghi chú. Không đặt ảnh bitmap lớn, danh sách khổng lồ hoặc toàn bộ nội dung cần được lưu chắc chắn vào `Bundle`/saved state. Khi người dùng đang chỉnh sửa ghi chú quan trọng, dùng Room để lưu bản nháp theo chiến lược sản phẩm (nhấn Lưu, tự lưu hoặc khi tạm dừng phù hợp), thay vì chỉ trông chờ cơ chế saved state.

Các cơ chế saved instance state có giới hạn: không được coi là kho lưu chắc chắn sau **force-stop**, người dùng chủ động kết thúc/loại task hoặc các tình huống hệ thống không lưu/không cung cấp lại state. Back làm mất một destination theo chủ đích có thể loại luôn state của destination đó. Nếu nghiệp vụ yêu cầu “mở lại vẫn có bản nháp”, cần thiết kế **lưu bền vững** ngay cả khi người dùng Back.

### Ví dụ quyết định cho ứng dụng ghi chú

- **Đang mở ghi chú nào?** Lưu `noteId` trong route/điều hướng; ViewModel lấy dữ liệu ghi chú từ repository/Room. Nếu cần phục hồi tham số sau tái tạo, dùng tham số điều hướng và/hoặc `SavedStateHandle`.
- **Nội dung ghi chú đã được người dùng xác nhận lưu?** Lưu trong Room qua repository; Back hay Home không làm mất nội dung.
- **Bản nháp chưa lưu?** `rememberSaveable` cho giá trị UI nhỏ có thể giúp qua tái tạo; nếu yêu cầu giữ cả khi Back hoặc process death bất ngờ, cần cơ chế ghi bản nháp vào Room.
- **Đồng bộ khi mất mạng?** Lưu dữ liệu/ý định đồng bộ cục bộ, để WorkManager chạy khi điều kiện phù hợp. Không bắt Worker giữ reference tới Composable hoặc `ViewModel`.

## 6. Thử nghiệm trên ứng dụng Compose hai màn hình

Ví dụ dưới đây dùng **một Activity** và hai destination `list`, `detail`, đủ để quan sát sự khác nhau giữa Back và Home. Cần có các dependency AndroidX Activity Compose, Compose Material 3 và Navigation Compose phù hợp với phiên bản dự án. `applicationId` và tên package bên dưới chỉ để minh họa; bạn thay theo dự án thật.

Tạo `MainActivity.kt` trong dự án thử nghiệm:

```kotlin
package com.example.backhomelab

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

private const val TAG = "BackHomeLab"

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Log.d(TAG, "Activity onCreate; hasSavedState=${savedInstanceState != null}")
        setContent { BackHomeApp() }
    }

    override fun onStart() {
        super.onStart()
        Log.d(TAG, "Activity onStart")
    }

    override fun onResume() {
        super.onResume()
        Log.d(TAG, "Activity onResume")
    }

    override fun onPause() {
        Log.d(TAG, "Activity onPause")
        super.onPause()
    }

    override fun onStop() {
        Log.d(TAG, "Activity onStop")
        super.onStop()
    }

    override fun onRestart() {
        super.onRestart()
        Log.d(TAG, "Activity onRestart")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        Log.d(TAG, "Activity onSaveInstanceState")
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        Log.d(TAG, "Activity onDestroy; isFinishing=$isFinishing")
        super.onDestroy()
    }
}

@Composable
private fun BackHomeApp() {
    val navController = rememberNavController()

    NavHost(navController = navController, startDestination = "list") {
        composable("list") {
            Column {
                Text("Danh sách ghi chú")
                Button(onClick = { navController.navigate("detail") }) {
                    Text("Mở chi tiết")
                }
            }
        }

        composable("detail") {
            var draft by rememberSaveable { mutableStateOf("") }

            Column {
                Text("Chi tiết ghi chú")
                OutlinedTextField(
                    value = draft,
                    onValueChange = { draft = it },
                    label = { Text("Bản nháp ngắn") }
                )
                Button(onClick = { navController.popBackStack() }) {
                    Text("Back về danh sách")
                }
            }
        }
    }
}
```

Đảm bảo `MainActivity` được khai báo làm launcher Activity trong manifest của ứng dụng thử nghiệm. Mục đích đoạn code là quan sát **vòng đời Activity** và **trạng thái UI nhỏ** (`draft`): nút `Back về danh sách` chủ động pop destination, còn Back hệ thống cũng thường pop destination `detail` vì Navigation Compose tích hợp với cơ chế Back của Activity. Nút này không nhằm mô phỏng Home.

Trong ví dụ, `draft` chỉ được giữ bằng `rememberSaveable`, **chưa được lưu vào Room**; nếu Back rời `detail` rồi mở `detail` mới, giá trị nháp thường về rỗng. Đó là hành vi thích hợp để minh họa sự khác nhau giữa **pop destination** và **đưa task về nền**, nhưng không phải chính sách giữ bản nháp của ứng dụng thực tế.

## 7. Các bước kiểm tra bằng thiết bị và Logcat

Mở Logcat trong Android Studio, lọc tag `BackHomeLab`, hoặc tại terminal có `adb` chạy:

```powershell
adb devices -l
adb logcat -s BackHomeLab:D '*:S'
```

Nếu có nhiều thiết bị kết nối, dùng `adb -s <serial> ...` để chọn thiết bị. Lệnh `logcat` theo dõi liên tục; dừng bằng `Ctrl+C`. Tùy môi trường shell, cú pháp trích dẫn filter có thể khác; mục tiêu là chỉ hiện log tag `BackHomeLab`.

### Thử nghiệm A — Back từ `detail`

1. Khởi chạy ứng dụng, nhấn **Mở chi tiết**, nhập một chuỗi vào **Bản nháp ngắn**.
2. Dùng nút Back hệ thống/gesture Back hoặc nút **Back về danh sách**.
3. Xác nhận giao diện trở về **Danh sách ghi chú**. Kiểm tra Logcat: trong ứng dụng một Activity này, thông thường **không xuất hiện cặp `MainActivity onPause()`/`onStop()` chỉ vì pop `detail`**.
4. Mở lại Chi tiết: bản nháp trước đó thường không còn, do destination cũ đã bị lấy khỏi back stack.

**Kết luận của A:** Back đã thay đổi *navigation destination*. Sự biến mất của Composable không chứng minh Activity bị hủy.

### Thử nghiệm B — Home từ `detail`

1. Mở Chi tiết, nhập `Home test` vào trường nháp.
2. Nhấn Home hoặc vuốt Home theo kiểu điều hướng của thiết bị. Bạn cũng có thể gửi lệnh:

   ```powershell
   adb shell input keyevent KEYCODE_HOME
   ```

3. Theo dõi Logcat. Khi Activity bị che hoàn toàn, thông thường thấy `onPause()` rồi `onStop()`.
4. Mở lại ứng dụng từ launcher hoặc Recent apps khi task còn tồn tại. Nếu tiến trình và composition vẫn còn, bạn thường thấy `detail` với chuỗi `Home test`; khi tiến trình bị tái tạo, việc giữ giá trị phụ thuộc vào saved state do hệ thống cung cấp.

**Kết luận của B:** Home đưa task về nền, thường giữ hành trình điều hướng để người dùng tiếp tục; nó không biểu thị yêu cầu pop `detail`.

### Thử nghiệm C — Back từ màn hình gốc

1. Quay về `list` bằng Back khi đang ở `detail`.
2. Nhấn Back hệ thống từ `list` rồi kiểm tra task trong Recent apps và Logcat.
3. Ghi nhận kết quả thực tế: task được chuyển nền hay Activity kết thúc? So sánh trên các phiên bản Android/cấu hình ứng dụng nếu có thiết bị.

**Kết luận của C:** Back ở root không còn là thao tác pop một destination. Trên các hệ thống Android mới, root launcher Activity có thể được đưa ra nền; vì vậy bài kiểm thử phải ghi **hành vi thực tế**, không suy luận chỉ từ từ “Back”.

### Thử nghiệm D — Tái tạo Activity và process death

1. Mở `detail`, nhập một bản nháp ngắn; **xoay màn hình** nếu Activity cho phép tái tạo khi đổi cấu hình. Quan sát Activity được tạo lại và kiểm tra liệu `rememberSaveable` có phục hồi giá trị hay không.
2. Thử Home, rồi để hệ thống thu hồi tiến trình nền trong môi trường kiểm thử kiểm soát. Có thể dùng công cụ phù hợp để **mô phỏng việc hệ thống hủy tiến trình khi app ở nền**, sau đó mở lại task. Không coi **Force stop** hoặc gạt task khỏi Recent apps là mô phỏng hoàn toàn tương đương.
3. Kiểm tra `onCreate(savedInstanceState != null)` và giao diện sau khôi phục; nếu không có saved state thì không tự kết luận `rememberSaveable` bị lỗi.

**Kết luận của D:** ViewModel/bộ nhớ tiến trình không sống qua process death. Dữ liệu chỉ được đảm bảo sau các tình huống đó nếu ứng dụng đã ghi vào kho bền vững phù hợp.

### Bảng ghi nhận kết quả

| Lượt thử | Destination trước → sau | Callback Activity quan sát được | Bản nháp sau thao tác | Nhận xét |
| --- | --- | --- | --- | --- |
| A — Back từ detail | `detail` → `list` | Điền từ Logcat | Mở detail mới: … | Có/không thay đổi Activity lifecycle? |
| B — Home, quay lại | `detail` → launcher → `detail` (nếu task được giữ) | Điền từ Logcat | … | Có tái tạo Activity không? |
| C — Back ở root | `list` → … | Điền từ Logcat | Không áp dụng | Task chuyển nền hay Activity kết thúc? |
| D — Tái tạo/phục hồi | `detail` → `detail` hoặc … | Điền từ Logcat | … | Saved state có được cấp lại không? |

## 8. Các lỗi triển khai phổ biến và cách tránh

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Xem Back và Home như hai cách luôn luôn gọi `onDestroy()`. | Back từ destination trong một Activity không cần hủy Activity; Home thường chỉ đưa task về nền. | Phân biệt back stack của Navigation Compose, task và vòng đời Activity. |
| Lưu dữ liệu quan trọng chỉ trong `onDestroy()`. | Process có thể bị hủy không gọi callback này. | Lưu dữ liệu ở thời điểm thay đổi phù hợp qua repository/Room. |
| Cho rằng `remember` sẽ giữ nháp khi quay lại sau mọi lần Home. | Trạng thái composition không tồn tại qua mọi lần tái tạo tiến trình. | Dùng `rememberSaveable` cho UI state nhỏ; Room cho bản nháp cần giữ bền. |
| Cho rằng `rememberSaveable` luôn giữ dữ liệu khi Back khỏi màn hình. | Destination bị pop có thể làm mất cả trạng thái được lưu theo entry đó. | Quyết định chính sách lưu bản nháp khi Back; dùng lưu bền vững nếu cần. |
| Gọi tác vụ đồng bộ lâu dài trực tiếp trong Composable và trông chờ chạy tiếp sau Home. | Composable có thể rời composition, tiến trình có thể bị hủy. | Giao công việc bền vững cho WorkManager, kết hợp repository/Room. |
| Lấy `onPause()` làm dấu hiệu chắc chắn người dùng nhấn Home. | Nhiều sự kiện khác cũng khiến Activity tạm dừng. | Theo dõi điều hướng và lifecycle theo đúng mục đích; không suy đoán thao tác từ một callback. |
| Ép chặn mọi thao tác Back để giữ người dùng trong ứng dụng. | Phá vỡ kỳ vọng điều hướng hệ thống, có thể ảnh hưởng predictive back. | Chỉ dùng `BackHandler`/API Back phù hợp khi có yêu cầu UX rõ, ví dụ xác nhận bản nháp chưa lưu. |
| Cố bắt phím Home bằng cách override phím/Back callback. | Home là hành vi do hệ thống điều khiển; callback Back không đại diện cho Home. | Dùng callback vòng đời để giải phóng tài nguyên và lưu state theo nhu cầu, không chặn Home. |

Khi dùng **predictive back** trên thiết bị hỗ trợ, nên để Navigation Compose và hệ thống quản lý hành vi Back chuẩn. Nếu cần xác nhận mất bản nháp, có thể dùng `BackHandler` từ `androidx.activity.compose` với điều kiện thích hợp; kiểm thử cả nút Back lẫn gesture Back trên các phiên bản Android mục tiêu. Tránh override Back chỉ để gọi `finish()` vô điều kiện, vì có thể bỏ qua destination trong back stack.

## 9. Bài thực hành và tự đối chiếu

**Đề bài.** Bạn đang xây dựng màn hình **Sửa ghi chú** với Compose. Người dùng mở từ **Danh sách**, thay đổi tiêu đề, và chưa nhấn **Lưu**. Ứng dụng dùng `NotesViewModel` để cung cấp `StateFlow<EditUiState>`, Room để lưu ghi chú và WorkManager cho việc đồng bộ khi có mạng.

1. Với mỗi thao tác **Back từ Sửa ghi chú**, **Home từ Sửa ghi chú**, **Back từ Danh sách**, hãy mô tả điều gì xảy ra với destination/task và Activity trong tình huống điển hình.
2. Chỉ rõ trạng thái nào nên nằm trong `rememberSaveable` hoặc `SavedStateHandle`, trạng thái nào phải nằm trong Room nếu yêu cầu người dùng không mất bản nháp khi rời màn hình.
3. Giả sử `NotesViewModel` được scope theo destination Sửa ghi chú. Điều gì xảy ra với ViewModel khi Back pop destination? Nó có thể được dùng lại sau khi hệ thống giết tiến trình nền không?
4. Nếu người dùng nhấn Home ngay sau khi ghi chú được lưu cục bộ nhưng chưa đồng bộ với máy chủ, hãy nêu vai trò của Room và WorkManager.
5. Viết kế hoạch kiểm thử gồm thao tác, log cần xem và điều kiện xác nhận việc phục hồi UI cũng như dữ liệu thực sự được lưu.

### Gợi ý tự đối chiếu

| Câu hỏi | Hướng trả lời phù hợp |
| --- | --- |
| Back từ Sửa ghi chú | Pop destination Sửa và trở về Danh sách; trong app một Activity, Activity có thể vẫn `RESUMED`. Cần chính sách giữ hoặc bỏ bản nháp. |
| Home từ Sửa ghi chú | Đưa task về nền; task và destination có thể được giữ/khôi phục nếu hệ thống còn thông tin phù hợp. Không được bảo đảm RAM sống mãi. |
| Back từ Danh sách | Ở root, không còn destination trước; hành vi Activity/task tùy hệ thống và tùy chỉnh Back. |
| Trạng thái UI nhỏ | Trường tìm kiếm, ID, bộ lọc, giá trị nháp nhỏ có thể dùng `rememberSaveable`/`SavedStateHandle` khi phục hồi theo saved state. |
| Dữ liệu cần bền vững | Ghi chú đã lưu hoặc bản nháp buộc phải giữ sau Back/process death cần được ghi vào Room (hoặc kho bền vững phù hợp). |
| ViewModel theo destination | Bị clear khi entry bị pop; sau process death luôn cần instance mới. |
| Đồng bộ sau Home | Room lưu dữ liệu/đơn hàng đồng bộ cục bộ; WorkManager thực hiện công việc nền theo ràng buộc và retry thích hợp. |

**Điều cần nhớ:** Back tác động trước hết đến **điều hướng**, còn Home đưa **task** về nền. Vòng đời Activity là hệ quả có thể quan sát chứ không phải định nghĩa của hai nút. Thiết kế phục hồi tốt dựa trên **phạm vi sống của trạng thái**: UI tạm thời ở Compose, state màn hình ở ViewModel/saved state, dữ liệu quan trọng ở Room, công việc nền bền vững ở WorkManager. Cách phân chia đó giúp ứng dụng Android tiếp tục đúng hành trình của người dùng ngay cả khi cấu hình thay đổi hoặc tiến trình phải được tạo lại.
