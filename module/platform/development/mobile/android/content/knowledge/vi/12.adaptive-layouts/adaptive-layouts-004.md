# Xử lý system bar, edge-to-edge và vùng bị che bởi bàn phím

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, màn hình nhập ghi chú có thể hiển thị đúng khi bàn phím đóng nhưng phát sinh lỗi khi người dùng bắt đầu gõ: ô nội dung bị bàn phím che, nút **Lưu** nằm sau thanh điều hướng, tiêu đề đè lên thanh trạng thái hoặc nút thao tác quá sát vùng vuốt hệ thống. Trên điện thoại màn hình nhỏ, thiết bị gập hay chế độ đa cửa sổ, những vấn đề này càng dễ xuất hiện.

Đây là bài học thuộc chương **Bố cục thích ứng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Trọng tâm là xử lý **system bars**, chế độ **edge-to-edge**, **WindowInsets** và vùng bàn phím ảo (**IME**) trong Compose. Ví dụ dùng màn hình chỉnh sửa ghi chú; dữ liệu có thể đi qua **ViewModel** và luồng trạng thái, được lưu bằng **Room**, còn đồng bộ ngoại tuyến qua **WorkManager**. Những tầng đó không thay thế việc tổ chức vùng hiển thị đúng cách.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **status bar**, **navigation bar**, **display cutout**, **system gesture area** và **IME**.
2. Giải thích edge-to-edge: ứng dụng có thể **vẽ phía sau** thanh hệ thống nhưng nội dung quan trọng vẫn cần né vùng có thể bị che.
3. Bật edge-to-edge trong Activity bằng `enableEdgeToEdge()` khi dùng AndroidX Activity phù hợp.
4. Áp dụng `WindowInsets.safeDrawing`, `imePadding()`, `navigationBarsPadding()` và `Scaffold.innerPadding` đúng vị trí.
5. Tránh **cộng padding hai lần** khi nhiều thành phần cùng xử lý một vùng inset.
6. Thiết kế biểu mẫu ghi chú cuộn được khi bàn phím mở mà không làm mất trường nhập hoặc nút thao tác.
7. Thử bố cục với điều hướng cử chỉ, điều hướng ba nút, bàn phím, xoay ngang và kích thước cửa sổ thay đổi.

## 2. Những vùng hệ thống nằm quanh ứng dụng

Một màn hình Android không phải lúc nào cũng có một hình chữ nhật trống hoàn toàn cho UI.

| Vùng | Nằm ở đâu và làm gì? | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Status bar** | Phía trên, chứa giờ, tín hiệu, pin hoặc chỉ báo hệ thống | Tiêu đề hoặc nút Quay lại nằm sau biểu tượng trạng thái |
| **Navigation bar** | Phía dưới hoặc cạnh màn hình, tùy chế độ điều hướng | Nút Lưu bị che hoặc quá gần vùng điều hướng |
| **Display cutout** | Vùng camera/khoét màn hình hoặc mép phần cứng không thể vẽ bình thường | Nội dung quan trọng bị cắt |
| **System gestures** | Vùng Android ưu tiên các cử chỉ cạnh màn hình | Nút kéo/thao tác vuốt xung đột với cử chỉ hệ thống |
| **IME** | Bàn phím ảo xuất hiện khi người dùng nhập | Trường đang chỉnh sửa hoặc hành động bị che |

**System bars không phải IME.** Bàn phím có thể chiếm phần lớn chiều cao khả dụng và thay đổi khi người dùng mở, đóng hoặc đổi loại bàn phím. Vì vậy chỉ chừa khoảng trống cho navigation bar là chưa đủ.

### Hình dung hai trạng thái

```text
Bàn phím đóng                  Bàn phím mở

┌──────────────────────┐       ┌──────────────────────┐
│ Status bar           │       │ Status bar           │
├──────────────────────┤       ├──────────────────────┤
│ Thanh công cụ        │       │ Thanh công cụ        │
│ Tiêu đề ghi chú      │       │ Tiêu đề ghi chú      │
│ Nội dung dài         │       │ Ô nội dung ← focus   │
│ ...                  │       ├──────────────────────┤
│ Nút Lưu              │       │ IME / bàn phím ảo    │
├──────────────────────┤       │                      │
│ Navigation bar       │       └──────────────────────┘
└──────────────────────┘

Mục tiêu: vẫn đưa được ô focus và thao tác cần thiết
vào vùng nhìn thấy, không đặt chúng sau hệ thống.
```

Một thiết kế tốt không yêu cầu toàn bộ biểu mẫu phải hiện cùng lúc khi IME mở. Điều quan trọng là **người dùng có thể cuộn đến trường cần sửa và thao tác hoàn thành**, không bị mắc kẹt phía sau bàn phím.

## 3. Edge-to-edge có nghĩa là gì?

Trong giao diện truyền thống, vùng nội dung ứng dụng thường nằm giữa status bar và navigation bar. Với **edge-to-edge**, cửa sổ ứng dụng có thể mở rộng để **vẽ nội dung phía sau các thanh hệ thống**.

Điều này hữu ích cho những bề mặt như ảnh, màu nền, bản đồ hoặc danh sách cuộn liên tục. Tuy nhiên, hệ điều hành không thể tự biết nút nào quan trọng đối với nghiệp vụ của bạn.

Hai trách nhiệm cần tách riêng:

- **Cho bề mặt vẽ tràn mép:** nền màn hình, ảnh hoặc vùng cuộn có thể đi ra sau thanh hệ thống để tạo trải nghiệm liền mạch.
- **Giữ thông tin và điều khiển trong vùng an toàn:** văn bản, nút Quay lại, nút Lưu và trường nhập cần inset phù hợp để không bị che và vẫn tương tác được.

Sai lầm phổ biến là bật edge-to-edge rồi thêm `padding(24.dp)` cố định ở đầu/cuối. Chiều cao thanh hệ thống **không cố định trên mọi thiết bị, chế độ điều hướng hoặc tư thế màn hình**; cần đọc hệ thống inset thay vì đoán bằng dp.

### Android phiên bản mới

Trên các phiên bản Android hiện đại, đặc biệt với ứng dụng **target Android 15 (API 35) trở lên**, edge-to-edge trở thành một phần quan trọng của hành vi cửa sổ. Với ứng dụng hiện đại, nên chủ động thiết kế và kiểm thử theo edge-to-edge thay vì phụ thuộc vào khoảng đệm tự phát do hệ thống tạo ở thiết bị cũ.

Hành vi chi tiết còn phụ thuộc target SDK, phiên bản Android, AndroidX và cấu hình cửa sổ. Không nên kết luận “đã xử lý xong edge-to-edge” chỉ vì app hiển thị ổn trên một máy ảo.

## 4. Bật edge-to-edge ở Activity

Với dự án dùng `ComponentActivity` và AndroidX Activity hỗ trợ API này, có thể gọi `enableEdgeToEdge()` trước khi dựng giao diện Compose:

```kotlin
package com.example.notes

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)

        setContent {
            NotesApp()
        }
    }
}
```

`NotesApp()` là composable gốc của ứng dụng do bạn định nghĩa, chẳng hạn nơi gắn `MaterialTheme` và màn hình chỉnh sửa ghi chú. Đoạn ví dụ giả định dự án có dependency AndroidX Activity phù hợp và đã bật Compose.

**Điểm quan trọng:** `enableEdgeToEdge()` là bước cấu hình cửa sổ. Nó **không tự chừa khoảng trống** cho mọi nút hoặc trường nhập. Compose vẫn phải xử lý insets trong cây giao diện.

### Thanh hệ thống và độ tương phản

Khi nội dung vẽ phía sau thanh trạng thái, icon giờ/pin/mạng phải tương phản với nền. AndroidX `enableEdgeToEdge()` hỗ trợ thiết lập kiểu hiển thị của icon và các phần nền/scrim theo chế độ sáng/tối. Nếu ứng dụng tùy biến thanh hệ thống sâu hơn, cần kiểm tra:

- Nền thực tế phía sau status bar và navigation bar.
- Icon hệ thống màu sáng/tối có đủ dễ nhìn.
- Chế độ điều hướng bằng **cử chỉ** và **ba nút** (có thể có vùng scrim khác nhau).
- Thay đổi theme sáng/tối hoặc dynamic color của Material 3.

Đừng giả định navigation bar **luôn trong suốt** ở mọi chế độ. Cũng không nên dùng việc tô một màu cứng lên status bar như cách duy nhất để giải quyết sự cố bố cục.

## 5. Hiểu `WindowInsets` và chọn đúng loại

Trong Compose Foundation, `WindowInsets` cho biết phần không gian cần quan tâm ở các cạnh của cửa sổ. Một vài loại thường dùng:

| API | Ý nghĩa thực hành | Dùng khi |
| --- | --- | --- |
| `WindowInsets.statusBars` | Inset của thanh trạng thái | Tùy biến màn hình cần xử lý riêng cạnh trên |
| `WindowInsets.navigationBars` | Inset của thanh điều hướng | Giữ thao tác khỏi cạnh có thanh điều hướng |
| `WindowInsets.systemBars` | Tổng hợp các thanh hệ thống liên quan | Muốn tính toán theo thanh hệ thống |
| `WindowInsets.displayCutout` | Vùng khoét/camera cần tránh | Màn hình toàn màn hình, phần tử gần mép |
| `WindowInsets.safeDrawing` | Vùng inset để vẽ nội dung quan trọng an toàn | Giao diện toàn màn hình không có scaffold tự xử lý |
| `WindowInsets.safeGestures` | Vùng an toàn hơn đối với cử chỉ hệ thống | Điều khiển vuốt/chạm sát cạnh |
| `WindowInsets.ime` | Vùng bị bàn phím ảo chiếm | Form nhập liệu, thanh thao tác khi IME hiện |

Các padding modifier Compose thường dùng là:

```kotlin
Modifier.statusBarsPadding()
Modifier.navigationBarsPadding()
Modifier.safeDrawingPadding()
Modifier.imePadding()
Modifier.windowInsetsPadding(WindowInsets.safeDrawing)
```

Không phải tất cả cần xuất hiện cùng nhau. Chọn **một chiến lược rõ ràng** dựa trên phần tử nào đang chịu trách nhiệm chừa vùng an toàn.

### Ví dụ đơn giản khi không dùng `Scaffold`

```kotlin
@Composable
fun SimpleSafeScreen() {
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .safeDrawingPadding()
                .padding(16.dp)
        ) {
            Text("Nội dung không nằm dưới system bars")
        }
    }
}
```

Ở đây, nền của `Box` vẫn phủ toàn màn hình, còn `Column` được đặt vào vùng an toàn nhờ `safeDrawingPadding()`.

Nếu toàn bộ màn hình đã dùng `Scaffold` với insets mặc định phù hợp, không tự động thêm `safeDrawingPadding()` lần nữa trên cùng nội dung mà không xét padding của Scaffold.

### Khi nào cần `safeGestures`?

`safeDrawing` hướng đến **vùng không bị che khi vẽ nội dung**. Với vùng kéo ngang từ mép hoặc các thao tác chạm sát cạnh, cần xét thêm cử chỉ quay lại của Android. Có thể dùng `WindowInsets.safeGestures` hoặc điều chỉnh vị trí nút/gesture target.

Không loại trừ toàn bộ cử chỉ hệ thống chỉ để ứng dụng dễ xử lý hơn. Hãy tránh đặt thao tác quan trọng vào mép dành cho hệ thống và giữ điều hướng Android hoạt động theo mong đợi.

## 6. `Scaffold`, `innerPadding` và vùng hiển thị thực tế

Ứng dụng ghi chú thường có thanh trên, vùng nội dung và có thể thêm thanh thao tác ở dưới. Material 3 `Scaffold` cung cấp cấu trúc cho các vùng này.

```kotlin
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotesListScreen(onAdd: () -> Unit) {
    Scaffold(
        topBar = {
            TopAppBar(title = { Text("Ghi chú") })
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onAdd) {
                Text("+")
            }
        }
    ) { innerPadding ->
        Text(
            text = "Danh sách ghi chú",
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        )
    }
}
```

`innerPadding` mô tả phần không gian mà nội dung cần nhường cho các vùng liên quan do Scaffold quản lý. Với các thành phần chuẩn như `TopAppBar`, việc xử lý status bar còn được phối hợp thông qua inset của thanh trên.

**Nếu bỏ `.padding(innerPadding)`**, nội dung có thể nằm phía sau TopAppBar hoặc các vùng đã được Scaffold dành chỗ.

### `contentWindowInsets` là gì?

`Scaffold` hỗ trợ tham số `contentWindowInsets`. Trong một bố cục thông thường, có thể chỉ định:

```kotlin
Scaffold(
    contentWindowInsets = WindowInsets.safeDrawing,
    topBar = { TopAppBar(title = { Text("Ghi chú") }) }
) { innerPadding ->
    // Vùng nội dung sẽ áp dụng innerPadding.
}
```

Ý nghĩa là chọn vùng inset do Scaffold tính khi phân bố nội dung. Tuy nhiên, các vùng thanh trên/thanh dưới đã cung cấp kích thước và xử lý inset riêng; không phải mọi cạnh đều được cộng lại như một công thức `topBarHeight + statusBarHeight`. Vì vậy, nên nhìn kết quả trên thiết bị và tránh thêm một lần `statusBarsPadding()` trên nội dung đã được thanh trên bảo vệ.

### Vì sao cần `consumeWindowInsets(innerPadding)`?

Với nội dung phức tạp, các thành phần con có thể áp dụng thêm `imePadding()`, `windowInsetsPadding(...)` hoặc các thư viện tự xử lý inset.

```kotlin
Column(
    modifier = Modifier
        .padding(innerPadding)
        .consumeWindowInsets(innerPadding)
) {
    // Thành phần con biết phần padding tương ứng
    // đã được xử lý ở tầng cha.
}
```

`consumeWindowInsets(innerPadding)` **đánh dấu vùng inset đã được xử lý** cho cây con, giúp các inset-padding modifier bên trong không tự cộng lại phần không gian tương đương.

Một nguyên tắc hữu ích: **chỉ một tầng chịu trách nhiệm cho mỗi phần inset được chừa ra**. Nếu nhiều tầng đều thêm `navigationBarsPadding()` mà không phối hợp, cuối màn hình có thể xuất hiện khoảng trắng lớn bất thường.

## 7. IME khác system bars như thế nào?

**IME (Input Method Editor)** là bàn phím ảo. Khi được mở, chiều cao khả dụng có thể giảm mạnh, nhất là khi xoay ngang. Chỉ chừa `navigationBarsPadding()` sẽ không đủ để hiển thị trường nhập ở dưới.

Trong Compose, `Modifier.imePadding()` bổ sung padding theo vùng bàn phím, để phần tử có thể được bố trí tránh IME.

```kotlin
Column(
    modifier = Modifier
        .fillMaxSize()
        .imePadding()
) {
    // Nội dung bên trong được chừa vùng IME.
}
```

Nhưng đó mới là một phần. Nếu tổng chiều cao các trường nhập **vẫn lớn hơn** chiều cao còn lại, cần một vùng **cuộn được**. Nếu không, việc né bàn phím chỉ làm phần tử cuối bị đẩy ra ngoài vùng nhìn thấy theo cách khác.

### Cấu hình Activity liên quan đến việc đổi kích thước khi IME mở

Với các cấu hình Android truyền thống hoặc khi tích hợp cửa sổ đặc thù, có thể cần khai báo:

```xml
<activity
    android:name=".MainActivity"
    android:exported="true"
    android:windowSoftInputMode="adjustResize">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
```

`adjustResize` là lựa chọn thường dùng để Android cập nhật vùng khả dụng/inset khi bàn phím mở. Trong một dự án edge-to-edge dùng AndroidX mới, hành vi thực tế còn phụ thuộc hệ điều hành và cấu hình cửa sổ. Đoạn manifest này là **minh họa**, không phải lý do thêm trùng Activity hoặc tự đổi toàn bộ manifest.

Đừng mặc định `adjustPan` giải quyết tốt biểu mẫu dài: hệ thống có thể dịch cửa sổ theo focus nhưng những nút khác vẫn khó truy cập. Với Compose, ưu tiên **xử lý IME insets và cuộn có chủ đích**.

## 8. Ví dụ đầy đủ: màn hình sửa ghi chú không bị bàn phím che

### 8.1. Ý đồ bố cục

Màn hình có:

- `TopAppBar` với tên màn hình và nút Quay lại.
- Ô tiêu đề và ô nội dung nhiều dòng.
- Nút **Lưu ghi chú** trong vùng cuộn.
- Nội dung dùng `innerPadding` của Scaffold và `imePadding()` để tránh IME.
- Trạng thái biểu mẫu minh họa bằng `rememberSaveable`; khi tích hợp ứng dụng thật, ViewModel/repository quản lý nghiệp vụ lưu.

```mermaid
flowchart TD
    A["Activity: enableEdgeToEdge()"] --> B["MaterialTheme"]
    B --> C["Scaffold + TopAppBar"]
    C --> D["Áp dụng innerPadding<br/>consumeWindowInsets"]
    D --> E["imePadding + verticalScroll"]
    E --> F["Tiêu đề và nội dung ghi chú"]
    E --> G["Nút Lưu"]
    H["IME xuất hiện"] --> E
    I["ViewModel / StateFlow"] --> F
    G --> J["Repository / Room"]
```

### 8.2. Code Compose

Đoạn sau được thiết kế như một composable riêng; gọi trong `setContent { NotesTheme { ... } }` sau khi đã bật edge-to-edge ở Activity.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NoteEditorScreen(
    initialTitle: String,
    initialBody: String,
    onBack: () -> Unit,
    onSave: (title: String, body: String) -> Unit
) {
    var title by rememberSaveable {
        mutableStateOf(initialTitle)
    }
    var body by rememberSaveable {
        mutableStateOf(initialBody)
    }

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        contentWindowInsets = WindowInsets.safeDrawing,
        topBar = {
            TopAppBar(
                title = { Text("Chỉnh sửa ghi chú") },
                navigationIcon = {
                    TextButton(onClick = onBack) {
                        Text("Quay lại")
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Nội dung của bạn",
                style = MaterialTheme.typography.titleLarge
            )

            OutlinedTextField(
                value = title,
                onValueChange = { title = it },
                label = { Text("Tiêu đề") },
                modifier = Modifier.fillMaxWidth(),
                maxLines = 3
            )

            OutlinedTextField(
                value = body,
                onValueChange = { body = it },
                label = { Text("Nội dung") },
                modifier = Modifier.fillMaxWidth(),
                minLines = 6,
                maxLines = 12
            )

            Button(
                onClick = {
                    onSave(title.trim(), body)
                },
                modifier = Modifier.fillMaxWidth(),
                enabled = title.isNotBlank()
            ) {
                Text("Lưu ghi chú")
            }
        }
    }
}
```

### 8.3. Phân tích từng lớp modifier

Thứ tự các modifier quan trọng vì Compose đo, bố trí và xử lý padding theo vị trí trong chuỗi:

| Modifier | Vai trò trong ví dụ |
| --- | --- |
| `fillMaxSize()` | Dùng vùng bố cục có sẵn của Scaffold |
| `padding(innerPadding)` | Không đặt nội dung dưới TopAppBar hoặc vùng Scaffold đã dành chỗ |
| `consumeWindowInsets(innerPadding)` | Báo với phần tử con rằng phần inset tương ứng đã được xử lý |
| `imePadding()` | Chừa phần không gian IME chiếm khi bàn phím mở |
| `verticalScroll(rememberScrollState())` | Cho phép đưa trường nhập/nút Lưu vào vùng nhìn thấy khi chiều cao bị thu hẹp |
| `padding(16.dp)` | Tạo khoảng cách thiết kế bên trong vùng cuộn, không thay thế system insets |

**Đừng sao chép thêm `safeDrawingPadding()` vào `Column` này** nếu chưa xác định nhu cầu: phần `safeDrawing` đã được đưa vào `Scaffold` và xử lý qua `innerPadding`.

Trong bản này, nút Lưu **có thể được cuộn tới**, chứ không luôn cố định trên bàn phím. Đây là lựa chọn phù hợp khi người dùng chấp nhận cuộn đến cuối biểu mẫu. Nếu sản phẩm bắt buộc nút luôn nhìn thấy, cần thiết kế một **bottom action bar** có cách xử lý IME riêng, xem mục tiếp theo.

### 8.4. Một lưu ý về ô nhập rất dài

`OutlinedTextField` có `maxLines = 12` giới hạn **chiều cao hiển thị** của ô nhập, không cắt dữ liệu `body`. Khi nội dung lớn, chính ô nhập có thể có vùng cuộn bên trong và `Column` có vùng cuộn bên ngoài. Điều này có thể tạo trải nghiệm cuộn lồng nhau cần thử thực tế.

Nếu ứng dụng là trình soạn thảo tài liệu nhiều trang, một ô text lớn trong một Column có thể không phải cấu trúc UX tốt nhất; hãy chọn điều khiển và chính sách cuộn phù hợp với yêu cầu biên tập.

## 9. Khi muốn nút Lưu luôn hiện ngay phía trên bàn phím

Một số ứng dụng cần nút thao tác cố định, không đặt cuối vùng cuộn. Có thể đưa nút vào `Scaffold.bottomBar`, đồng thời xử lý **navigation bar và IME** ở chính thanh dưới.

Ví dụ ý tưởng:

```kotlin
@Composable
fun SaveActionBar(
    enabled: Boolean,
    onSave: () -> Unit
) {
    Surface(
        modifier = Modifier
            .navigationBarsPadding()
            .imePadding()
    ) {
        Button(
            onClick = onSave,
            enabled = enabled,
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 8.dp)
        ) {
            Text("Lưu ghi chú")
        }
    }
}
```

Đây là một **thành phần thay thế** cho nút Lưu nằm trong vùng cuộn ở mục 8; không giữ cùng lúc hai nút nếu giao diện không có lý do. Khi đặt nó vào `bottomBar` của Scaffold, cần:

1. Cho phần thân áp dụng `innerPadding` của Scaffold để không bị thanh dưới đè lên.
2. Chỉ áp dụng IME/navigation padding **ở nơi quản lý thanh dưới**; tránh để Scaffold và những lớp bao bên ngoài cùng cộng một khoảng giống nhau.
3. Thử khi chuyển đổi giữa bàn phím mở và đóng; một số thiết bị có hiệu ứng di chuyển/resizing khác nhau.
4. Kiểm tra nút ở font scale lớn và màn hình ngang có chiều cao rất hạn chế; có thể cần chính sách ẩn hoặc đưa nút vào vùng cuộn thay vì ép một thanh cố định quá lớn.

Các modifier inset-aware của Compose có cơ chế phối hợp phần inset đã tiêu thụ. Ví dụ `navigationBarsPadding()` và `imePadding()` không phải phép cộng cơ học bắt buộc của hai chiều cao đầy đủ; việc tiêu thụ inset giúp tránh chừa hai lần cùng vùng bị che khi sắp xếp đúng trong cây.

**Lựa chọn UX:** thanh cố định giúp hành động dễ tìm, nhưng trên màn hình ngang rất thấp, phần thân có thể còn quá ít không gian khi IME mở. Khi đó, **nút trong vùng cuộn** đôi khi là giải pháp thực tế hơn.

## 10. Vì sao vẫn có trường bị bàn phím che dù đã dùng `imePadding()`?

Có nhiều nguyên nhân khác nhau:

### 10.1. Padding đặt sai phần tử

Nếu chỉ thêm `imePadding()` vào một `Text` trong form, vùng chứa và những phần tử khác không tự thay đổi chính sách cuộn. Cần xác định **bố cục nào chịu trách nhiệm tránh IME** rồi áp dụng modifier ở tầng đó.

### 10.2. Không có không gian để cuộn

`imePadding()` có thể làm vùng nội dung khả dụng nhỏ đi. Nếu toàn bộ form vẫn là `Column` không cuộn được, phần tử cuối còn có thể vượt khỏi màn hình.

Giải pháp: dùng `verticalScroll` cho biểu mẫu vừa phải hoặc `LazyColumn` cho danh sách nhiều mục; tránh lồng các vùng cuộn cùng hướng với chiều cao không giới hạn.

### 10.3. Ô nhập đã focus nhưng chưa được đưa vào vùng nhìn thấy

Tùy cách bố trí và thành phần custom, khi IME xuất hiện, trường có focus có thể cần được **cuộn đến vị trí phù hợp**. Các TextField Compose hiện đại có cơ chế hỗ trợ đưa vùng nhập vào tầm nhìn trong những cấu hình phổ biến, nhưng không nên giả định một bố cục custom luôn xử lý hoàn hảo.

Với trường hợp cần điều khiển rõ ràng, có thể dùng `BringIntoViewRequester`:

```kotlin
@Composable
fun FocusableNoteField(
    value: String,
    onValueChange: (String) -> Unit
) {
    val requester = remember { BringIntoViewRequester() }
    val scope = rememberCoroutineScope()

    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Nội dung ghi chú") },
        modifier = Modifier
            .fillMaxWidth()
            .bringIntoViewRequester(requester)
            .onFocusChanged { focusState ->
                if (focusState.isFocused) {
                    scope.launch {
                        requester.bringIntoView()
                    }
                }
            }
    )
}
```

Cần import `BringIntoViewRequester`, `bringIntoViewRequester`, `onFocusChanged`, `rememberCoroutineScope`, `remember` và `launch` tương ứng. Chỉ thêm giải pháp này khi bạn thực sự thấy focus/scroll không hoạt động đúng; gọi `bringIntoView()` quá thường xuyên có thể khiến trang nhảy khi người dùng đang cuộn. Đối với IME có animation, cần quan sát thời điểm focus và inset cập nhật trên thiết bị cụ thể.

### 10.4. Window soft input mode hoặc cấu hình cửa sổ không phù hợp

Nếu ứng dụng dùng cấu hình `adjustPan` hoặc hệ thống không phát IME insets như mong đợi, `imePadding()` có thể không cho kết quả dự kiến. Hãy kiểm tra manifest và cấu hình cửa sổ của Activity thực tế thay vì tự thêm một chiều cao bàn phím cố định.

### 10.5. Giao diện tự cộng nhiều loại padding

Khi `Scaffold.innerPadding` đã bao gồm một vùng an toàn, thêm `safeDrawingPadding()` ở phần thân có thể tạo khoảng trắng lớn. Khoảng trắng đó tiếp tục làm ít không gian dành cho ô nhập hơn khi IME xuất hiện.

Giải pháp là kiểm tra **ai đang xử lý inset** tại từng cấp. Thường chỉ một tầng phụ trách system bars, một tầng phù hợp phụ trách IME và các thành phần con chỉ dùng padding thiết kế.

## 11. Tránh dùng phép tính chiều cao bàn phím cố định

Một cách làm mong manh:

```kotlin
// Tránh coi đây là chiều cao IME trên mọi thiết bị.
Modifier.padding(bottom = 280.dp)
```

Bàn phím có thể thay đổi chiều cao theo ngôn ngữ nhập, kiểu nhập, cấu hình thiết bị, bàn phím nổi, chế độ ngang hoặc thanh gợi ý. Vì vậy, một con số cố định sẽ hoặc **không đủ chỗ** hoặc **lãng phí diện tích**.

Hãy ưu tiên `WindowInsets.ime` / `imePadding()`. Nếu cần đọc inset để xử lý một hành vi UI đặc thù, hãy lấy thông tin từ Compose thay vì tự suy đoán bằng chiều cao màn hình.

```kotlin
@Composable
fun ImeInsetInfo() {
    val density = LocalDensity.current
    val imeBottomPx = WindowInsets.ime.getBottom(density)

    Text(
        text = "IME bottom inset: $imeBottomPx px"
    )
}
```

Đây chỉ là ví dụ để **quan sát** inset, không phải lý do tính lại padding một cách thủ công. `imeBottomPx > 0` thường cho biết vùng IME đang chiếm không gian, nhưng trạng thái bàn phím phần cứng/bàn phím nổi có thể khác; đừng dùng phép so sánh đó làm quy tắc nghiệp vụ tuyệt đối.

## 12. Insets được tiêu thụ như thế nào?

Giả sử bên ngoài đã chừa khoảng cho navigation bar. Một lớp bên trong cũng áp dụng `navigationBarsPadding()`.

Nếu hai lớp không chia sẻ thông tin vùng đã tiêu thụ, khoảng trống cuối màn hình có thể bị cộng hai lần. Các modifier inset-aware của Compose có cơ chế **consumption** để padding ở tầng con chỉ chừa phần chưa được xử lý.

```kotlin
Column(
    modifier = Modifier
        .navigationBarsPadding()
) {
    Box(
        modifier = Modifier
            .navigationBarsPadding()
    ) {
        Text("Nội dung")
    }
}
```

Trong chuỗi bố cục inset-aware thông thường, lớp bên trong nhận thông tin phần inset đã được xử lý từ lớp ngoài, nên không nhất thiết cộng nguyên vẹn hai lần. Nhưng `Modifier.padding(24.dp)` hoặc `padding(innerPadding)` là padding thông thường; Compose không tự biết nó tương ứng system inset nào. Đó là lý do `consumeWindowInsets(innerPadding)` quan trọng khi kết hợp `Scaffold` với các thành phần dùng insets.

**Thực hành tốt:** thay vì cố học thuộc “thứ tự modifier duy nhất đúng”, hãy vẽ sơ đồ tầng nào chịu trách nhiệm:

```text
Activity        → bật edge-to-edge
Scaffold        → xác định topBar/bottomBar, safe drawing
Content         → áp dụng innerPadding, consumeWindowInsets
Form container  → xử lý IME + vùng cuộn
Control         → padding thiết kế, focus và kích thước tương tác
```

Nếu một phần tử có `navigationBarsPadding` ở ba tầng, hãy tìm xem hai tầng còn lại có thực sự cần không.

## 13. Quan hệ giữa edge-to-edge và bố cục thích ứng

Edge-to-edge không chỉ dành cho điện thoại kích thước cố định. Trong các trường hợp sau, ranh giới vùng an toàn có thể thay đổi:

- **Điện thoại xoay ngang:** status bar/navigation bar có cách xuất hiện khác, chiều cao cho IME ít hơn.
- **Máy tính bảng, thiết bị gập:** kích thước cửa sổ thay đổi, có thể có display cutout, bản lề hoặc vùng hệ thống khác.
- **Chế độ đa cửa sổ:** chiều cao/chiều rộng app giảm mà không cần xoay vật lý thiết bị.
- **Đổi chế độ điều hướng:** gesture navigation và three-button navigation có vùng tương tác khác nhau.
- **Chữ hệ thống lớn:** TopAppBar, TextField và nút có thể cần nhiều chiều cao hơn dù kích thước insets không đổi.
- **Bàn phím bên thứ ba:** chiều cao IME hoặc cách gợi ý từ có thể khác bàn phím thử nghiệm ban đầu.

Đừng khóa bố cục vào `LocalConfiguration.screenHeightDp` rồi trừ một số dp cho status bar hoặc IME. Hệ thống window insets và constraints của Compose đã được thiết kế để cung cấp thông tin liên quan đến không gian thực tế.

### Với layout hai cột

Khi màn hình đủ rộng, ứng dụng ghi chú có thể hiển thị danh sách bên trái và chi tiết bên phải. Cả hai vùng vẫn phải tuân thủ safe insets của cửa sổ; riêng **cột đang nhập** cần quản lý IME/focus.

Một giải pháp thích ứng tốt thường:

1. Dùng kích thước cửa sổ hiện tại để chọn cấu trúc một hoặc hai cột.
2. Dùng `WindowInsets` để tránh system bars/cutout, không suy chúng từ kích thước lớp cột.
3. Đảm bảo vùng nhập đang focus có thể cuộn nếu IME làm hẹp chiều cao.
4. Không vô tình khiến cả hai cột cùng nhảy hoặc cuộn khi chỉ một cột đang nhập.

## 14. Checklist kiểm thử trên thiết bị thật

Kiểm tra **sau khi bật edge-to-edge**, không chỉ xem Preview với bàn phím đóng.

| Thiết lập | Trường hợp thử | Điều cần xác nhận |
| --- | --- | --- |
| Gesture navigation | Mở màn hình, cuộn tới cuối | Nút Lưu và dòng cuối không bị che bởi vùng điều hướng |
| Three-button navigation | Cùng nội dung | Màu/scrim thanh dưới hợp lý, nút không đè lên ba nút hệ thống |
| Chế độ sáng và tối | Mở, đổi theme | Icon system bar dễ đọc trên nền thực tế |
| IME đóng | Màn hình hẹp 320 dp | Nội dung và nút truy cập được |
| IME mở | Focus ô Tiêu đề | Trường nhập nằm trong vùng nhìn thấy |
| IME mở | Focus ô Nội dung ở cuối | Có thể đưa caret và ô nhập vào vùng nhìn thấy |
| IME mở | Cuộn đến nút Lưu | Vẫn nhấn được hoặc có thanh thao tác phù hợp |
| Xoay ngang | Mở IME khi đang nhập | Không mất nút Quay lại hoặc mắc kẹt trong form |
| Font scale lớn | 150–200% nếu thiết bị hỗ trợ | TextField, nhãn, nút không bị cắt do chiều cao cứng |
| Đa cửa sổ / thiết bị gập | Thay kích thước cửa sổ | Cột nội dung và thao tác phản ứng theo không gian thực |
| Display cutout | Màn hình có khoét | Nội dung quan trọng không nằm dưới vùng khoét |
| Bàn phím khác | Thay ngôn ngữ/kiểu nhập | Không phụ thuộc chiều cao IME cố định |

### Quy trình tái hiện một lỗi bị che

1. Chuẩn bị một ghi chú với tiêu đề dài và khoảng 20–30 dòng nội dung.
2. Chạy bản app đã bật edge-to-edge trong Activity.
3. Mở màn hình chỉnh sửa, cuộn xuống cuối rồi focus ô nhập.
4. Ghi nhận **chế độ điều hướng**, kích thước màn hình, orientation, font scale và loại bàn phím.
5. Quan sát dòng cuối, vùng caret, nút Lưu và thanh điều hướng.
6. Thử đóng/mở IME nhiều lần; kiểm tra xem có khoảng trắng tăng dần do xử lý inset sai không.
7. Đổi sang chiều ngang hoặc chia đôi cửa sổ; xác minh vẫn có đường thao tác hoàn thành.
8. Chụp ảnh màn hình và ghi lại bước tái hiện để phân biệt lỗi đo layout với lỗi nghiệp vụ.

**Preview không hiển thị đầy đủ hành vi IME của thiết bị thật.** Có thể dùng Preview để kiểm tra chiều rộng/typography, nhưng kết luận về bàn phím nên được xác minh trên emulator hoặc thiết bị.

## 15. Kiểm thử Compose và giới hạn của kết quả

Compose UI Test giúp xác nhận nút tồn tại, nhấn được và nội dung có thể cuộn đến một vị trí. Ví dụ một kiểm thử đơn giản cho màn hình ở mục 8:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performScrollTo
import org.junit.Rule
import org.junit.Test

class NoteEditorScreenTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun saveButtonCanBeScrolledIntoView() {
        composeRule.setContent {
            MaterialTheme {
                NoteEditorScreen(
                    initialTitle = "Ghi chú kiểm thử",
                    initialBody = "Nội dung dài. ".repeat(100),
                    onBack = {},
                    onSave = { _, _ -> }
                )
            }
        }

        composeRule
            .onNodeWithText("Lưu ghi chú")
            .performScrollTo()
            .assertIsDisplayed()
    }
}
```

Trong test, nút Lưu nằm bên trong một container cuộn theo chiều dọc, nên `performScrollTo()` có thể đưa nó vào viewport. Nếu bạn chuyển nút sang bottomBar cố định, cần đổi tiêu chí test cho cấu trúc mới.

Test trên **không mô phỏng chắc chắn** sự xuất hiện của IME, trạng thái ba nút hệ thống hoặc cách hệ điều hành vẽ system bars. Đây chỉ là bằng chứng rằng một hành động có thể được cuộn đến trong cấu trúc Compose đang kiểm thử. Cần kết hợp kiểm thử trên thiết bị thật, đặc biệt cho các lỗi keyboard overlap.

### Kiểm tra sau khi dữ liệu thay đổi

Trong kiến trúc có `ViewModel + StateFlow`, nội dung từ Room có thể phát lại với tiêu đề hoặc body dài hơn. Khi WorkManager đồng bộ xong, dữ liệu cũng có thể đổi ngay khi người dùng đang xem. Hãy thử **trạng thái loaded với dữ liệu thật**, không chỉ trạng thái loading ngắn.

Không dùng `rememberSaveable` để giữ toàn bộ nội dung ghi chú dài như kho lưu bền vững. Với ứng dụng thực tế, Room nên lưu dữ liệu nghiệp vụ; `SavedStateHandle` có thể giữ ID ghi chú hoặc trạng thái màn hình nhỏ theo yêu cầu phục hồi.

## 16. Những lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Text nằm dưới status bar | Edge-to-edge đã bật nhưng chưa chừa safe inset phù hợp | Dùng TopAppBar/Scaffold đúng cách hoặc `safeDrawingPadding()` trên vùng nội dung |
| Nút Lưu nằm sau navigation bar | Thiếu bottom inset ở vùng chứa thao tác | Xem `Scaffold.innerPadding`, `navigationBarsPadding()` và vị trí bottomBar |
| Khoảng trắng dưới nội dung quá lớn | Inset bị cộng lặp ở nhiều tầng | Xem `padding(innerPadding)` và `consumeWindowInsets(innerPadding)`, bỏ padding trùng |
| IME che ô nhập cuối form | Không có `imePadding()` ở bố cục thích hợp hoặc không có cuộn | Chừa IME và bổ sung `verticalScroll`/`LazyColumn` |
| Bàn phím làm mất hoàn toàn vùng đọc | Form quá cao, bottomBar cố định chiếm nhiều chỗ | Cân nhắc đưa nút vào vùng cuộn, giảm cấu trúc cố định |
| Focus ô nhập nhưng caret không thấy | Vùng focus chưa được đưa vào viewport | Kiểm tra scroll/IME; dùng `BringIntoViewRequester` khi cần |
| Test pass nhưng trên máy vẫn bị che | UI Test không tái hiện system bars/IME thực | Chạy thử trên emulator/thiết bị với bàn phím thật |
| Status bar icons khó đọc | Nền đằng sau icon có tương phản kém | Xem cấu hình edge-to-edge và chế độ sáng/tối |
| Vuốt cạnh màn hình xung đột Back gesture | Điều khiển đặt trong vùng system gestures | Điều chỉnh vị trí/`safeGestures`, tránh lạm dụng gesture exclusion |
| Hành vi khác trên máy Samsung/Pixel hoặc IME khác | Kích thước/phương thức IME và chính sách OEM khác nhau | Ghi rõ thiết bị, phiên bản OS, loại bàn phím và kiểm thử lại |
| Tắt edge-to-edge để “sửa nhanh” | Vấn đề gốc là chưa áp dụng insets đúng | Thiết kế lại bố cục theo insets, kiểm tra target SDK hiện hành |
| Lưu ghi chú bị mất sau đóng app | Nhầm UI state với dữ liệu bền vững, không trực tiếp liên quan insets | Lưu Room tại thời điểm nghiệp vụ phù hợp; kiểm thử riêng trạng thái |

## 17. Bài thực hành

### Bài 1 — Phân biệt vùng hệ thống

Một màn hình Compose có một nút Quay lại ở cạnh trên và một nút Lưu ở cạnh dưới. Sau khi bật edge-to-edge, nút Quay lại bị status bar che; khi mở bàn phím, nút Lưu không còn nhìn thấy.

Hãy xác định **hai loại inset khác nhau** cần quan tâm và giải thích vì sao thêm cùng một `padding(bottom = 100.dp)` không giải quyết được cả hai.

### Bài 2 — Sửa cấu trúc Scaffold

Đoạn sau có lỗi tiềm ẩn:

```kotlin
Scaffold(
    topBar = { TopAppBar(title = { Text("Sửa ghi chú") }) }
) { innerPadding ->
    Column(
        Modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .imePadding()
    ) {
        // Các ô nhập và nút Lưu.
    }
}
```

Hãy chỉ ra phần `innerPadding` chưa được sử dụng, nguy cơ padding trùng và vấn đề còn lại nếu nội dung quá cao. Viết lại chuỗi modifier phù hợp cho vùng nội dung.

### Bài 3 — Lựa chọn UX khi IME mở

Trên điện thoại nằm ngang, IME chiếm phần lớn chiều cao. Một thiết kế giữ cả TopAppBar lớn và nút Lưu cố định ở bottomBar khiến phần thân chỉ còn một dải rất nhỏ.

Hãy đề xuất **hai phương án** bố trí khác nhau. Đưa ra tiêu chí chọn giữa nút cố định và nút trong vùng cuộn.

### Bài 4 — Viết ma trận kiểm thử

Hãy chọn ít nhất **sáu** tổ hợp từ: điều hướng cử chỉ/ba nút, màn hình dọc/ngang, IME mở/đóng, cỡ chữ thường/lớn. Với mỗi tổ hợp, ghi một điều kiện pass/fail có thể kiểm chứng (ví dụ “đưa được nút Lưu vào vùng nhìn thấy và nhấn được”).

### Bài 5 — Liên hệ trạng thái nghiệp vụ

Người dùng đã nhập một ghi chú dài. Giao diện cuộn đúng, nhưng khi hệ thống hủy tiến trình, nội dung chưa lưu bị mất. Hãy giải thích vì sao `imePadding()` hoặc `rememberScrollState()` không xử lý được lỗi này, và cần chọn công cụ nào ở tầng dữ liệu.

### Tự đối chiếu

- **Bài 1:** Nút Quay lại liên quan status bar/safe drawing top; nút Lưu khi IME mở liên quan `WindowInsets.ime` và vùng cuộn hoặc bottomBar. Chiều cao inset thay đổi theo thiết bị/trạng thái nên không dùng padding cố định để thay thế.
- **Bài 2:** Áp dụng `.padding(innerPadding).consumeWindowInsets(innerPadding)` trên vùng nội dung, sau đó `.imePadding().verticalScroll(rememberScrollState())` và padding thiết kế nếu cần. Không đồng thời thêm `safeDrawingPadding()` chỉ theo thói quen.
- **Bài 3:** Phương án A đặt Lưu trong vùng cuộn, tối đa hóa diện tích nhập; phương án B giữ bottomBar cạnh IME để nút luôn thấy, chấp nhận diện tích nội dung nhỏ hơn. Chọn theo mức độ quan trọng của thao tác và thử trên màn hình thật.
- **Bài 4:** Bộ test nên bao gồm ít nhất một trường hợp IME mở + màn hình ngang, một trường hợp three-button navigation, một trường hợp font scale lớn và một trường hợp nội dung dài cuộn đến cuối. Pass/fail phải kiểm chứng bằng khả năng đọc/chạm, không chỉ “trông đẹp”.
- **Bài 5:** Đây là bài toán **lưu và phục hồi dữ liệu**, không phải system insets. Với dữ liệu phải tồn tại sau process death hoặc Force stop, lưu bằng Room/autosave theo yêu cầu; `SavedStateHandle` hay `rememberSaveable` chỉ phù hợp trạng thái UI nhỏ và phục hồi có điều kiện.

## 18. Ghi nhớ

**Edge-to-edge mở rộng vùng vẽ; WindowInsets xác định vùng nên tránh đối với nội dung và thao tác.** Trong Android dùng Jetpack Compose, hãy bật edge-to-edge ở Activity, dùng `Scaffold.innerPadding` và `consumeWindowInsets` để phối hợp bố cục, chọn `safeDrawing`/`navigationBars` theo loại vùng hệ thống, và dùng `imePadding` cùng vùng cuộn để giữ biểu mẫu có thể sử dụng khi bàn phím mở.

Đừng coi một lần Preview hoặc một cấu hình bàn phím là đủ: phải thử **cử chỉ/ba nút điều hướng, màn hình ngang, cỡ chữ lớn, bàn phím thật và kích thước cửa sổ thay đổi**. Khi tích hợp **ViewModel, Room và WorkManager**, vẫn cần kiểm thử luồng dữ liệu độc lập; xử lý system bars tốt là điều kiện để màn hình thao tác đúng, còn dữ liệu bền vững và đồng bộ là trách nhiệm của tầng nghiệp vụ.
