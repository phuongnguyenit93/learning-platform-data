# Phân biệt composition, recomposition và việc vẽ lại

> **Chương:** Nền tảng Compose  
> **Phạm vi:** Xây dựng giao diện Android bằng Kotlin và Jetpack Compose. Bài học giải thích những gì xảy ra khi Compose tạo giao diện lần đầu, chạy lại một phần logic mô tả giao diện và thực hiện vẽ. Kiến thức này giúp tổ chức state trong màn hình dùng ViewModel/Flow, giảm công việc không cần thiết khi hiển thị dữ liệu từ Room và kiểm tra hiệu năng trước khi phát hành ứng dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **composition**, **recomposition**, **layout** và **draw** theo vai trò của từng giai đoạn.
2. Giải thích vì sao thay đổi một state có thể làm một phần composable chạy lại, nhưng không nhất thiết khiến toàn bộ màn hình được đo và vẽ lại.
3. Nhận ra state được đọc trong **composition**, **placement/layout** hay **draw** có thể kích hoạt công việc ở giai đoạn tương ứng.
4. Dùng **Logcat** và **Layout Inspector** để quan sát hành vi thực tế thay vì suy đoán từ số lần một hàm được gọi.
5. Tránh side effect trong thân composable, chuyển logic dữ liệu sang ViewModel/repository và đặt việc đọc state phù hợp.
6. Giải thích tại sao **recomposition không đồng nghĩa với redraw** và **redraw có thể diễn ra mà không có recomposition**.

**Tình huống học tập:** Màn hình sổ tay gồm số lượng ghi chú, một nhãn có thể đổi vị trí và một hình chữ nhật đổi độ đậm màu. Khi nhấn thêm ghi chú, kéo nhãn hoặc đổi màu, những phần nào thực sự cần chạy lại? Bài thực hành sẽ tách ba loại thay đổi để trả lời.

## 2. Bốn thuật ngữ cần phân biệt

Trong Compose, người lập trình mô tả giao diện bằng các hàm **@Composable**. Từ mô tả đó, Compose duy trì một cấu trúc giao diện và thực hiện các công việc cần thiết để hiển thị kết quả. Ba giai đoạn chính của giao diện là **composition**, **layout** và **drawing**. **Recomposition** là việc thực hiện lại phần composition cần cập nhật.

| Khái niệm | Việc thực hiện | Khi nào thường diễn ra? |
| --- | --- | --- |
| **Composition** | Gọi các composable để xây dựng/ghi nhận cấu trúc giao diện và các thành phần cần thiết trong cây Compose. | Lần đầu đưa một nhánh giao diện vào composition. |
| **Recomposition** | Chạy lại các nhóm composable chịu ảnh hưởng để cập nhật mô tả giao diện khi đầu vào/state thay đổi. | Khi Compose nhận thấy những state đã được đọc trong composition đổi giá trị, hoặc đầu vào của một nhánh cần cập nhật. |
| **Layout** | Đo kích thước (**measure**) và xác định vị trí (**place**) các phần tử. | Lần đầu bố trí; khi kích thước, ràng buộc hoặc vị trí cần tính lại. |
| **Draw** | Thực hiện các lệnh vẽ nội dung ra đầu ra đồ họa của UI. | Lần đầu hiển thị và khi phần hình ảnh cần cập nhật, ví dụ màu hoặc hiệu ứng đổi. |

Lưu ý: Trong nhiều tài liệu, **composition** còn là danh từ chỉ cấu trúc/thông tin đang được Compose duy trì. Ở bài này, ta dùng từ này chủ yếu để nói về **giai đoạn tạo/cập nhật cấu trúc UI**.

Sơ đồ đơn giản hóa:

~~~text
Lần hiển thị đầu tiên
        │
        ▼
 Composition ───► Layout ───► Draw
  (UI là gì?)    (ở đâu?)   (trông ra sao?)

Khi state thay đổi:
        │
        ▼
 Compose xác định nơi đã đọc state đó
        │
        ├── đọc trong composition ──► Recomposition
        │                                  │
        │                           Layout/Draw nếu cần
        │
        ├── đọc trong layout ───────► Layout cần thiết
        │                                  │
        │                              Draw nếu cần
        │
        └── đọc trong draw ─────────► Draw cần thiết
~~~

Sơ đồ thể hiện nguyên tắc **giảm công việc thừa**: một thay đổi chỉ ảnh hưởng đến màu vẽ không nhất thiết buộc chạy lại phần mã mô tả cấu trúc hoặc đo kích thước. Tuy nhiên, thực tế có thể có nhiều nguồn làm UI bị vô hiệu hóa cùng lúc; đừng coi các mũi tên là bảo đảm rằng các giai đoạn khác sẽ tuyệt đối không chạy.

### Ví dụ ngắn

~~~kotlin
@Composable
fun NoteCounter(count: Int) {
    Text(text = "Có $count ghi chú")
}
~~~

Ở lần hiển thị đầu, Compose đưa **NoteCounter** vào composition, thực hiện layout và vẽ văn bản. Khi **count** chuyển từ 3 thành 4, văn bản đầu ra thay đổi, Compose có thể **recompose** phần cần thiết. Chuỗi mới có thể làm công việc đo/vẽ cần cập nhật. Không có quy tắc rằng mọi composable trong Activity phải chạy lại, hoặc mọi điểm ảnh của toàn bộ màn hình đều phải được vẽ lại.

## 3. Composition: mô tả cấu trúc giao diện ban đầu

Xét một màn hình sổ tay:

~~~kotlin
@Composable
fun NotebookScreen(title: String, noteCount: Int) {
    Column {
        Text(text = title)
        Text(text = "Đã lưu: $noteCount")
        Button(onClick = { /* gửi sự kiện tới tầng trên */ }) {
            Text("Thêm ghi chú")
        }
    }
}
~~~

Khi composable được đưa vào cây UI, Compose thực thi các lệnh mô tả **Column**, **Text**, **Button** và ghi nhận cấu trúc cần thiết. Mỗi lần gọi **Text** không có nghĩa Android tạo một đối tượng **TextView** độc lập theo cách dùng Views/XML truyền thống; Compose sử dụng hệ thống runtime và các node/layout/draw của chính nó.

Trong giai đoạn này, composable nên trả lời: **giao diện phụ thuộc những dữ liệu nào, có những phần tử nào và gửi sự kiện nào khi người dùng tương tác?** Việc đọc mạng, ghi Room hay sửa một biến toàn cục chỉ để đếm “đã composition bao nhiêu lần” không nên diễn ra trong thân hàm.

### Composition không chạy đúng một lần

Một composable có thể được gọi trong composition ban đầu, được gọi lại ở các lần recomposition, hoặc được **bỏ qua** trong một lần cập nhật nếu compiler/runtime xác định đầu vào phù hợp để bỏ qua. Vì vậy, code trong thân **@Composable** không có hợp đồng **“chỉ chạy một lần”**.

Ví dụ không nên viết:

~~~kotlin
@Composable
fun IncorrectScreen(repository: NoteRepository) {
    // Sai: mỗi lần thân composable được thực thi có thể ghi thêm một lần.
    repository.addEmptyNote()
    Text("Sổ tay")
}
~~~

Ở đây **NoteRepository** chỉ là kiểu minh họa. Thao tác ghi dữ liệu là side effect và cần thực hiện bởi **sự kiện người dùng**, ViewModel hoặc một effect có vòng đời thích hợp; nó không thuộc logic mô tả UI thuần túy.

## 4. Recomposition: cập nhật phần phụ thuộc state

Compose thường dùng những đối tượng state có khả năng quan sát, chẳng hạn **mutableStateOf** hoặc **mutableIntStateOf**. Khi một giá trị được đọc trong composition và sau đó thay đổi, Compose có thể đánh dấu các phạm vi đã đọc là cần cập nhật.

~~~kotlin
@Composable
fun NoteCountDemo() {
    var count by remember { mutableIntStateOf(0) }

    Column {
        Text("Số ghi chú: $count")
        Button(onClick = { count += 1 }) {
            Text("Thêm")
        }
    }
}
~~~

Diễn biến:

1. Lần đầu, **remember** giữ một state đếm có giá trị 0 trong composition hiện tại.
2. **Text** đọc **count** để tạo nội dung hiển thị.
3. Người dùng nhấn nút, lambda **onClick** thay đổi state.
4. Compose nhận biết rằng state được dùng để mô tả UI đã thay đổi và lập lịch cập nhật các phần liên quan.
5. Khi recomposition xảy ra, văn bản có thể trở thành **“Số ghi chú: 1”**.

**Không suy ra một lần nhấn luôn tương ứng chính xác một lần gọi mỗi composable.** Compose có thể gom nhiều lần thay đổi state, bỏ qua các nhánh không cần thiết hoặc cập nhật thêm do nguyên nhân khác. Mục tiêu là UI phản ánh **giá trị hiện tại**, không phải duy trì một tỷ lệ cố định giữa sự kiện và số lần gọi hàm.

### Recomposition không đồng nghĩa dựng lại toàn bộ màn hình

Giả sử màn hình có phần tiêu đề không đổi, bộ đếm ghi chú và danh sách ghi chú. Khi chỉ bộ đếm đổi, Compose có thể bỏ qua những phần có đầu vào không đổi hoặc không bị vô hiệu hóa. Việc phần nào được bỏ qua phụ thuộc cấu trúc nhóm composable, cách truyền tham số, cơ chế stability và phiên bản/cấu hình compiler.

~~~text
NotebookScreen
├── Header(title = "Sổ tay")        ──► có thể giữ nguyên
├── NoteCounter(count = 3 → 4)      ──► cần cập nhật
└── Footer(version = "1.0")         ──► có thể giữ nguyên
~~~

Điều này khác hoàn toàn với việc xóa rồi tạo lại Activity. **Recomposition** chỉ là một phần của cơ chế cập nhật UI Compose.

## 5. Layout: đo và đặt phần tử

Sau composition, Compose phải biết mỗi phần tử có thể rộng/cao bao nhiêu và được đặt tại đâu. Layout gồm hai việc liên quan nhưng khác nhau:

- **Measurement:** nhận constraints từ parent và đo kích thước phần tử, đồng thời có thể đo con.
- **Placement:** quyết định tọa độ đặt phần tử đã đo.

Thay đổi chiều rộng một thành phần có thể làm đo và bố trí lại các phần liên quan. Nhưng nếu chỉ đổi vị trí của một phần tử mà kích thước và ràng buộc không đổi, có thể chỉ cần cập nhật phần placement phù hợp.

Ví dụ dùng dạng lambda của **Modifier.offset** để trì hoãn đọc state sang giai đoạn bố trí:

~~~kotlin
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp

@Composable
fun MovableBadge() {
    val xOffsetPx = remember { mutableIntStateOf(0) }

    Box(
        modifier = Modifier
            .offset { IntOffset(xOffsetPx.intValue, 0) }
            .size(64.dp)
            .background(Color.Magenta)
    )

    // Một sự kiện ở tầng gọi có thể thay xOffsetPx.intValue.
}
~~~

Giá trị **xOffsetPx.intValue** được đọc **bên trong lambda offset**, không phải khi composable thiết lập modifier. Vì vậy một thay đổi của state này có thể yêu cầu **placement** thay vì chạy lại thân composable. Dạng **Modifier.offset(x = 8.dp, y = 0.dp)** nhận giá trị trực tiếp phù hợp với nhiều trường hợp, nhưng nếu giá trị cần thay đổi liên tục, dạng lambda có thể giảm phần công việc của composition.

Đơn vị **IntOffset** là pixel; trong ví dụ, state cố ý dùng pixel để dễ quan sát. Nếu cần dịch theo dp, hãy chuyển đổi bằng **LocalDensity** trong ngữ cảnh thích hợp.

**Quan trọng:** thay đổi placement có thể dẫn tới thay đổi phần được nhìn thấy trên màn hình, nên drawing có thể cần chạy. “Không recompose” không có nghĩa “không phải cập nhật hình ảnh”.

## 6. Drawing: vẽ nội dung mà không cần chạy lại composition

Các thành phần như **Canvas**, **drawBehind** hoặc **drawWithContent** mô tả cách vẽ. Nếu state chỉ được **đọc bên trong khối vẽ**, Compose có thể theo dõi thay đổi đó để yêu cầu chạy lại công việc vẽ tương ứng, không cần thực thi lại composable mô tả node.

~~~kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

@Composable
fun DynamicColorBox() {
    val alphaState = remember { mutableFloatStateOf(0.25f) }

    Box(
        modifier = Modifier
            .size(88.dp)
            .drawBehind {
                // Đọc state khi vẽ, không đọc alphaState.floatValue
                // trong phần mô tả composable.
                drawRect(
                    color = Color.Blue.copy(
                        alpha = alphaState.floatValue
                    )
                )
            }
    )

    // Khi alphaState.floatValue đổi từ một sự kiện/effect,
    // vùng vẽ có thể được cập nhật mà không recompose.
}
~~~

Trong ví dụ, **alphaState** là một đối tượng state được tạo trong composition, nhưng **giá trị floatValue** chỉ được đọc trong **drawBehind**. Chính **giai đoạn đọc giá trị** mới quan trọng đối với cơ chế vô hiệu hóa. Nếu bạn cũng đọc **alphaState.floatValue** để tạo một **Text** trong composition, khi nó đổi, bạn đã tạo thêm một phụ thuộc ở giai đoạn composition và recomposition có thể xảy ra.

**Vẽ lại** trong bài này có nghĩa là công việc drawing của Compose cần được thực hiện lại. Nó không có nghĩa chắc chắn toàn bộ màn hình được gửi lại từng pixel qua GPU, và cũng không có nghĩa một chuỗi lệnh composition được gọi lại. Android có cơ chế phần cứng, các layer, invalidation và bộ lập lịch khung hình nằm ngoài khái niệm gọi một hàm composable.

## 7. Bài thực hành hoàn chỉnh: quan sát ba giai đoạn

Tạo một dự án **Empty Activity** dùng Kotlin và Jetpack Compose Material 3 trong Android Studio. Ví dụ dưới đây dùng **Logcat** để ghi lại thời điểm thực thi thân composable, phần placement và phần drawing. Mã có thể đặt trong **MainActivity.kt**; hãy thay dòng **package** cho đúng với dự án của bạn.

Để đọc hành vi riêng rẽ:

- Nút **Thêm ghi chú** thay state được đọc trong composition.
- Nút **Dịch nhãn** thay state được đọc bên trong lambda **Modifier.offset**.
- Một effect đổi độ đậm màu theo chu kỳ, trong khi giá trị màu chỉ được đọc bên trong **drawBehind**.

~~~kotlin
package com.example.composephases

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive

private const val LOG_TAG = "ComposePhases"

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            MaterialTheme {
                PhaseDemoScreen()
            }
        }
    }
}

@Composable
private fun PhaseDemoScreen() {
    // 1. Giá trị này được đọc trực tiếp ở thân composable.
    var noteCount by rememberSaveable { mutableIntStateOf(0) }

    // 2. Chỉ đọc intValue trong lambda placement của Modifier.offset.
    val xOffset = remember { mutableIntStateOf(0) }

    // 3. Chỉ đọc floatValue trong khối drawBehind.
    val alphaState = remember { mutableFloatStateOf(0.25f) }

    // Effect chỉ cập nhật state; không đọc alphaState.floatValue
    // trong thân composable. Effect bị hủy khi rời composition.
    LaunchedEffect(alphaState) {
        while (isActive) {
            delay(900L)
            alphaState.floatValue =
                if (alphaState.floatValue < 0.5f) 0.9f else 0.25f
        }
    }

    // Log này chỉ xuất hiện khi thân PhaseDemoScreen được thực thi.
    Log.d(LOG_TAG, "COMPOSITION / RECOMPOSITION PhaseDemoScreen")

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Quan sát các phase Compose",
                style = MaterialTheme.typography.headlineSmall
            )

            Text("Số ghi chú: $noteCount")
            Button(onClick = { noteCount += 1 }) {
                Text("Thêm ghi chú")
            }

            Text("Nhấn nút để đổi vị trí nhãn màu tím.")
            Button(
                onClick = {
                    xOffset.intValue =
                        if (xOffset.intValue == 0) 70 else 0
                }
            ) {
                Text("Dịch nhãn")
            }

            Box(
                modifier = Modifier
                    .offset {
                        val x = xOffset.intValue
                        Log.d(LOG_TAG, "LAYOUT / PLACEMENT x=$x")
                        IntOffset(x, 0)
                    }
                    .size(56.dp)
                    .background(Color.Magenta)
            )

            Text("Ô xanh thay độ đậm mỗi 900 ms.")
            Box(
                modifier = Modifier
                    .size(88.dp)
                    .drawBehind {
                        val alpha = alphaState.floatValue
                        Log.d(LOG_TAG, "DRAW alpha=$alpha")
                        drawRect(Color.Blue.copy(alpha = alpha))
                    }
            )
        }
    }
}
~~~

### Giải thích code theo nơi đọc state

| State | Nơi đọc | Sự kiện thay đổi | Công việc trực tiếp cần chú ý |
| --- | --- | --- | --- |
| **noteCount** | Chuỗi **"Số ghi chú: $noteCount"** trong composition | Nhấn **Thêm ghi chú** | Invalidate phạm vi composition liên quan; recomposition có thể tiếp tục làm layout/draw nếu cần. |
| **xOffset.intValue** | Lambda **Modifier.offset { ... }** | Nhấn **Dịch nhãn** | Placement được cập nhật; phần hình ảnh có thể cần vẽ lại vì vị trí đổi. |
| **alphaState.floatValue** | **drawBehind { ... }** | **LaunchedEffect** cập nhật mỗi 900 ms | Draw được cập nhật cho vùng liên quan mà không bắt buộc chạy lại thân composable. |

Trong **onClick** và **LaunchedEffect**, code có đọc giá trị để tính trạng thái tiếp theo. Những lần đọc trong callback/effect không biến bản thân state thành một giá trị được đọc bởi thân composable ở giai đoạn composition. Quan hệ phụ thuộc vào **giai đoạn thực sự đọc state để mô tả/giao diện**.

### Kết quả cần quan sát

1. Chạy ứng dụng trên Emulator hoặc thiết bị Android thật; mở **Logcat** và lọc theo **ComposePhases**.
2. Ở lần hiển thị đầu, bạn sẽ thấy log từ thân composable, từ placement và từ drawing. **Thứ tự/ số lượng log** có thể phụ thuộc việc hệ thống bố trí và vẽ các khung hình.
3. **Không nhấn gì**, chờ vài chu kỳ 900 ms: giá trị **DRAW alpha=...** thay đổi. Trong thí nghiệm đơn giản này, không cần chạy lại thân **PhaseDemoScreen** chỉ để tính độ đậm màu.
4. Nhấn **Thêm ghi chú**: số ghi chú tăng và bạn có thể quan sát log **COMPOSITION / RECOMPOSITION** khi thân composable được thực thi lại. Layout/draw cũng có thể chạy để cập nhật văn bản.
5. Nhấn **Dịch nhãn**: vị trí ô tím chuyển đổi. **LAYOUT / PLACEMENT x=...** phản ánh giá trị mới. Không cần recompose thân **PhaseDemoScreen** chỉ vì state dùng trong placement đổi.
6. Xoay thiết bị để Activity có thể được tạo lại theo cấu hình bình thường: bạn sẽ thấy một chuỗi thực thi ban đầu mới. **rememberSaveable** thường có thể phục hồi **noteCount**, trong khi state giữ bằng **remember** sẽ được tạo lại; đây là hành vi vòng đời, không chỉ là recomposition.

**Giới hạn của phép thử:** Log bên trong composable cho thấy lần thực thi của **hàm đó**, không phải tổng số lần Compose recomposition ở mọi node. Log trong callback vẽ cũng không phải một bộ đếm GPU frame chuẩn. Android Studio có thể chạy thêm các hoạt động debug/inspection; nếu log khác kỳ vọng, hãy kiểm tra nhánh thực sự đọc state và dùng công cụ đo chuyên dụng trước khi kết luận.

## 8. Sử dụng Layout Inspector để tìm recomposition thừa

Android Studio hỗ trợ **Layout Inspector** để quan sát cấu trúc giao diện trên thiết bị đang chạy; tùy phiên bản, bạn có thể bật thông tin về số lần recomposition và phần bị bỏ qua (*skip counts*) cho các composable.

Cách thực hành:

1. Chạy ứng dụng ở chế độ debug, mở công cụ **Layout Inspector** trong Android Studio và chọn process của ứng dụng.
2. Chọn màn hình đang hiển thị; kiểm tra cây Compose nếu công cụ và phiên bản hỗ trợ.
3. Tìm tùy chọn hiển thị **recomposition counts** và **skip counts** (tên/vị trí có thể khác nhau theo phiên bản Android Studio).
4. Nhấn **Thêm ghi chú** vài lần và quan sát các composable bị cập nhật.
5. Chờ ô xanh đổi màu; so sánh dấu vết drawing với kết quả recomposition. Nếu giao diện đã được tách đúng như ví dụ, sự kiện đổi độ đậm màu không cần làm toàn bộ thân màn hình recompose.
6. Đo lại trong điều kiện tương tự sau khi bạn tối ưu vị trí đọc state; tránh kết luận chỉ từ một ảnh chụp duy nhất.

**Lưu ý:** Công cụ đếm có thể bị ảnh hưởng bởi phiên bản Compose compiler/runtime, cách cấu hình debug và công cụ quan sát. Đếm nhiều lần recomposition **không tự động đồng nghĩa** với UI chậm; cần kiểm tra thời gian khung hình, bố cục, lượng công việc ở Main thread và dấu hiệu giật thực tế.

Đối với vấn đề hiệu năng nghiêm trọng, có thể dùng **System Trace**, công cụ profiler hoặc các bài đo **Macrobenchmark** phù hợp để đánh giá thời gian khung hình. Logcat trong bài là công cụ học khái niệm, không phải bộ đo hiệu năng chính xác của ứng dụng phát hành.

## 9. Tại sao read-state ở giai đoạn nào lại quan trọng?

Compose quan sát các thay đổi của **snapshot state** và theo dõi nơi các giá trị được đọc. Đây là cơ sở để vô hiệu hóa công việc theo từng giai đoạn. Một state chỉ đọc ở draw không nhất thiết làm composition vô hiệu, trong khi cùng state nếu được đọc trong composable để tạo tham số khác có thể dẫn tới recomposition.

### Cùng một state, hai kiểu đọc

Ví dụ **A: đọc giá trị trong composition rồi truyền vào modifier**:

~~~kotlin
@Composable
fun AlphaReadDuringComposition(alphaState: State<Float>) {
    val alpha = alphaState.value
    Box(
        Modifier
            .size(80.dp)
            .background(Color.Blue.copy(alpha = alpha))
    )
}
~~~

Giá trị **alphaState.value** được đọc trong thân composable. Khi nó đổi, Compose có thể recompose phạm vi liên quan để tính lại modifier và phần giao diện.

Ví dụ **B: trì hoãn đọc giá trị đến giai đoạn draw**:

~~~kotlin
@Composable
fun AlphaReadDuringDraw(alphaState: State<Float>) {
    Box(
        Modifier
            .size(80.dp)
            .drawBehind {
                drawRect(Color.Blue.copy(alpha = alphaState.value))
            }
    )
}
~~~

Ở B, tham chiếu tới **alphaState** được truyền qua hàm, nhưng **value** chỉ được đọc khi vẽ. Nếu không có nơi đọc khác ở composition, việc đổi **value** có thể chỉ yêu cầu draw. Để chạy hai đoạn mã riêng, cần import **State**, **Box**, **Modifier**, **size**, **background**, **drawBehind**, **Color** và **dp** từ Compose tương ứng; đây là ví dụ minh họa khác với chương trình hoàn chỉnh ở mục 7.

### Đừng tối ưu quá sớm bằng cách đẩy mọi thứ sang draw

Không phải dữ liệu nào cũng có thể chuyển sang giai đoạn draw:

- Nếu đổi **nội dung Text**, Compose cần cập nhật mô tả văn bản và có thể phải đo lại kích thước.
- Nếu đổi **số phần tử LazyColumn**, Compose cần cập nhật nội dung danh sách và có thể thay đổi layout.
- Nếu chỉ đổi **màu/hiệu ứng đồ họa**, có thể dùng modifier drawing để tránh tính lại cấu trúc nếu phù hợp.
- Nếu chỉ đổi **vị trí** mà không đổi kích thước, dạng lambda của modifier placement có thể hữu ích.

Ưu tiên code dễ hiểu và đúng hành vi; chỉ tối ưu những vị trí gây chi phí thực sự khi có bằng chứng.

## 10. State, ViewModel và Flow trong màn hình dữ liệu

Trong ứng dụng Android thực tế, composable có thể quan sát UI state do ViewModel phát qua **StateFlow**. Khi Room thay đổi dữ liệu, **Flow** phát danh sách mới; ViewModel ánh xạ thành UI state và composable đọc state đó để hiển thị.

~~~text
Room / nguồn dữ liệu
       │
       ▼
Repository Flow
       │
       ▼
ViewModel tạo UI state
       │
       ▼
Composable quan sát state
       │
       ▼
Composition / Recomposition khi phần UI liên quan cần cập nhật
       │
       ▼
Layout và drawing khi có thay đổi cần bố trí/vẽ
~~~

Ví dụ sử dụng lifecycle-aware collection, giả định ViewModel có thuộc tính **uiState: StateFlow<NotebookUiState>**:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue

@Composable
fun NotebookRoute(viewModel: NotebookViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotebookContent(
        title = state.title,
        notes = state.notes,
        onAddClick = viewModel::addNote
    )
}
~~~

Đoạn này minh họa cách truyền state và sự kiện; các kiểu **NotebookUiState**, **NotebookViewModel**, **NotebookContent** và phương thức **addNote** phải được định nghĩa ở dự án thật. **collectAsStateWithLifecycle** cần phụ thuộc AndroidX Lifecycle Compose phù hợp.

**Điểm cần phân biệt:** Flow phát dữ liệu mới không trực tiếp đồng nghĩa với “vẽ lại toàn màn hình”. State được cập nhật và Compose xác định những nơi sử dụng nó; sau đó thực hiện các giai đoạn cần thiết. Ngay cả khi Room có cập nhật, UI có thể không đổi nếu dữ liệu đầu ra tương đương và không có phụ thuộc cần cập nhật.

### State nên đặt ở đâu?

| Dữ liệu | Vị trí thường phù hợp | Liên hệ với các giai đoạn |
| --- | --- | --- |
| Độ mở của menu, hiệu ứng nhỏ chỉ thuộc UI | **remember** hoặc state UI ở composable | Tùy nơi đọc, có thể gây recomposition/layout/draw. |
| Bản nháp nhỏ cần phục hồi khi cấu hình thay đổi | **rememberSaveable** hoặc **SavedStateHandle** | Cách khôi phục state không thay đổi quy tắc đọc state theo giai đoạn. |
| Danh sách ghi chú đang quản lý | **ViewModel** quan sát **Room Flow** | Khi UI đọc giá trị mới, Compose cập nhật phạm vi liên quan. |
| Dữ liệu ghi chú phải tồn tại sau khi process kết thúc | **Room** | Lưu bền vững; khi mở lại, Flow có thể cấp dữ liệu để composition mới hiển thị. |
| Tác vụ đồng bộ lâu dài | **WorkManager** | Hoạt động theo ràng buộc nền; cập nhật dữ liệu qua repository/Room, không trực tiếp vẽ UI. |

**Không lưu ghi chú quan trọng chỉ trong remember hoặc ViewModel.** Recomposition là cơ chế cập nhật UI, không phải cơ chế lưu trữ bền vững.

## 11. Những yếu tố thường gây recomposition không cần thiết

### 11.1. Đọc state ở phạm vi quá rộng

Nếu composable cha đọc một giá trị liên tục đổi rồi truyền nhiều thông tin đã tính cho toàn bộ cây con, phạm vi công việc có thể lớn hơn cần thiết. Tách một composable nhận đúng dữ liệu nó hiển thị và đưa việc đọc state vào nơi dùng thật sự có thể giúp runtime bỏ qua các nhánh khác.

Ví dụ về cách tổ chức:

~~~kotlin
@Composable
fun NotebookHeader(title: String) {
    Text(title)
}

@Composable
fun NotebookCount(count: Int) {
    Text("Số ghi chú: $count")
}
~~~

Hai phần có trách nhiệm khác nhau. Khi chỉ số lượng đổi, tiêu đề có thể giữ nguyên đầu vào và được bỏ qua tùy cấu trúc gọi/composer. Không cần tách mỗi **Text** thành một hàm mới nếu việc đó không cải thiện độ rõ ràng hoặc hiệu năng thực tế.

### 11.2. Tạo đối tượng và làm việc nặng trong composition

Không nên đọc Room trực tiếp, gọi API hoặc lọc/sắp xếp danh sách lớn ở mọi lần thân composable chạy. Thay vào đó:

- Di chuyển nghiệp vụ/nguồn dữ liệu vào repository và ViewModel.
- Chuyển đổi dữ liệu ở tầng phù hợp, có thể sử dụng Flow khi hữu ích.
- Nếu phép tính thuần túy nhỏ phụ thuộc tham số trong UI, dùng **remember(key)** khi việc giữ kết quả thực sự có lợi.
- Khi xử lý hiệu ứng phụ hoặc đăng ký callback, dùng API effect theo vòng đời thay vì trực tiếp chạy thao tác trong thân composable.

Ví dụ về phép tính UI có thể ghi nhớ:

~~~kotlin
@Composable
fun FilteredNotes(notes: List<Note>, keyword: String) {
    val visible = remember(notes, keyword) {
        notes.filter {
            it.text.contains(keyword, ignoreCase = true)
        }
    }
    Text("Tìm thấy: ${visible.size}")
}
~~~

Đoạn này giả định **Note** có thuộc tính **text**. Khi đầu vào thực sự thay đổi mà không làm Compose nhận ra (chẳng hạn sửa ngầm một danh sách mutable thông thường tại chỗ), **remember** có thể giữ kết quả cũ. Với dữ liệu Room, ưu tiên mô hình **immutable list** được phát qua Flow hoặc state quan sát được, và lựa chọn vị trí lọc theo quy mô dữ liệu.

### 11.3. Lẫn state có tốc độ cập nhật cao với UI ít đổi

Ví dụ, trạng thái cuộn của **LazyListState** có thể đổi thường xuyên. Nếu chỉ muốn hiển thị nút “Lên đầu” khi người dùng đã vượt qua phần tử đầu, dùng **derivedStateOf** để thu được một giá trị Boolean thay đổi ít hơn:

~~~kotlin
val listState = rememberLazyListState()
val showScrollToTop by remember {
    derivedStateOf { listState.firstVisibleItemIndex > 0 }
}
~~~

Để chạy đoạn này, cần import **rememberLazyListState**, **derivedStateOf**, **remember** và các delegate **getValue** tương ứng. **derivedStateOf** phù hợp khi đầu vào biến đổi thường xuyên nhưng kết quả dẫn đến cập nhật UI chỉ đổi khi vượt ngưỡng. Không cần dùng nó cho mọi phép nối chuỗi hay phép tính đơn giản.

### 11.4. Nhầm “skip” với “không thay đổi”

Tính ổn định (*stability*) của tham số và chính sách bỏ qua (*skipping*) giúp Compose hạn chế thực thi lại những nhóm không cần thiết. Tuy nhiên, khả năng bỏ qua phụ thuộc compiler/runtime, kiểu tham số và cấu hình dự án; không nên khẳng định “hàm có tham số String thì luôn không recompose” hoặc “List luôn buộc toàn màn hình recompose”.

Khi danh sách cần thay đổi, dùng mô hình state rõ ràng, các khóa ổn định trong **LazyColumn** và tránh mutate dữ liệu lén lút. Đánh giá hiệu năng thực sự bằng công cụ, không dựa duy nhất vào việc thêm annotation hay chia nhỏ composable.

## 12. Một số hiểu nhầm cần tránh

| Hiểu nhầm | Giải thích đúng |
| --- | --- |
| “Recomposition là vẽ lại toàn bộ Activity.” | Recomposition cập nhật các nhóm composition cần thiết; layout/draw chạy theo nhu cầu thực tế. |
| “Một thay đổi state chắc chắn làm mọi composable chạy lại.” | Compose theo dõi phụ thuộc state và có thể bỏ qua những phạm vi không cần cập nhật. |
| “Có draw thì phải có recomposition trước đó.” | State đọc trong draw hoặc một thay đổi đồ họa có thể làm draw cần chạy mà không gọi lại thân composable. |
| “Đọc state ở đâu cũng giống nhau.” | Đọc trong composition, layout hay draw tạo quan hệ phụ thuộc tới giai đoạn tương ứng. |
| “Log trong composable là số frame/giây.” | Log chỉ cho biết code được thực thi; nó không phải số FPS hoặc số lần GPU xuất khung hình. |
| “remember ngăn recomposition.” | **remember** giữ giá trị giữa những lần thực thi phù hợp; state được đọc thay đổi vẫn có thể gây recomposition. |
| “Không có recomposition nghĩa là màn hình không đổi.” | Placement và draw vẫn có thể thay đổi kết quả hiển thị khi state đọc ở các phase đó thay đổi. |
| “Không có lỗi recomposition thì dữ liệu được lưu.” | Vòng đời UI và việc lưu Room/DataStore là các trách nhiệm khác nhau. |

## 13. Bài tập tự luyện

### Bài 1 — Dự đoán giai đoạn cần cập nhật

Xét ba thao tác độc lập trên ứng dụng mẫu mục 7:

1. Nhấn **Thêm ghi chú** để thay đổi **noteCount**.
2. Nhấn **Dịch nhãn** để thay đổi **xOffset.intValue**.
3. Chờ **alphaState.floatValue** thay đổi theo chu kỳ.

Hãy ghi vào bảng: state được đọc ở giai đoạn nào, có cần gọi lại thân **PhaseDemoScreen** chỉ vì thay đổi đó không và phần nào của hình ảnh sẽ cập nhật. Sau đó kiểm tra lại bằng Logcat.

### Bài 2 — Phát hiện side effect sai chỗ

Một lập trình viên viết:

~~~kotlin
@Composable
fun SaveOnDisplay(repository: NoteRepository, text: String) {
    repository.save(text)
    Text("Đã lưu")
}
~~~

Giả sử **save** là thao tác ghi vào nguồn dữ liệu. Hãy giải thích vì sao chức năng này có thể thực thi nhiều lần ngoài dự kiến. Đề xuất chuyển việc lưu sang callback sự kiện và ViewModel/repository; chỉ hiển thị “Đã lưu” sau khi thao tác lưu thành công.

### Bài 3 — Chọn nơi đọc state

Một ô màu di chuyển ngang mỗi khung hình và đổi độ đậm màu; nội dung Text phía trên không đổi. Bạn sẽ cân nhắc dùng những API nào để:

- Đọc tọa độ ở giai đoạn placement.
- Đọc độ đậm màu ở giai đoạn drawing.
- Không khiến toàn bộ phần Text phải recomposition ở mỗi lần đổi tọa độ/màu nếu không cần.

### Bài 4 — Tổ chức màn hình Room/Flow

Màn hình ghi chú quan sát **StateFlow<List<Note>>** từ ViewModel. Khi người dùng thêm một ghi chú, Room phát danh sách mới. Hãy trình bày đường đi của dữ liệu đến Compose và giải thích vì sao “Flow phát dữ liệu” không có nghĩa toàn màn hình chắc chắn vẽ lại mọi pixel.

### Bài 5 — Kiểm tra cách đo

Người A dùng **Log.d** trong một composable và thấy dòng log xuất hiện 10 lần; người B mở **Layout Inspector** thấy một số đếm khác. Hãy nêu ít nhất ba nguyên nhân khiến hai con số khác nhau và một cách kiểm tra hiện tượng giật khung hình.

### Gợi ý tự đối chiếu

- **Bài 1:** **noteCount** đọc ở composition nên có thể gây recomposition; **xOffset.intValue** đọc trong placement nên có thể chỉ cần cập nhật layout và drawing; **alphaState.floatValue** đọc trong draw nên có thể cập nhật draw mà không cần recompose thân màn hình. Nguồn invalidation khác có thể khiến một số phase cũng chạy.
- **Bài 2:** thân composable không có cam kết chạy một lần; gửi sự kiện lưu đến ViewModel rồi cập nhật UI state sau khi repository xác nhận thành công. Không chạy tác dụng phụ trực tiếp khi mô tả giao diện.
- **Bài 3:** cân nhắc **Modifier.offset { IntOffset(...) }** cho vị trí và **drawBehind { ... }** cho độ đậm; chỉ đọc state cần thiết trong các lambda giai đoạn phù hợp.
- **Bài 4:** Room → Flow → ViewModel/UI state → composable đọc state → Compose quyết định nhóm cần cập nhật → layout/draw nếu cần. Các nhánh đầu vào không đổi có thể được bỏ qua; kết quả còn phụ thuộc runtime và cách tổ chức UI.
- **Bài 5:** log một hàm khác phạm vi node inspector đo, compiler có thể skip nhánh, nhiều thay đổi state có thể được gom, công cụ debug/phiên bản khác nhau và draw/layout là các giai đoạn riêng. Dùng profiling, System Trace hoặc Macrobenchmark thích hợp để đánh giá thời gian khung hình thực tế.

## 14. Tổng kết kiến thức cần nhớ

**Composition** xây dựng cấu trúc giao diện; **recomposition** cập nhật những phần composition chịu tác động; **layout** đo và đặt phần tử; **draw** tạo kết quả đồ họa. Một thay đổi state được quan sát tại giai đoạn nào thì công việc liên quan đến giai đoạn đó có thể cần thực hiện lại. Recomposition và việc vẽ lại liên quan với nhau nhưng không phải một thao tác duy nhất.

Trong ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức thành phần theo trách nhiệm rõ ràng, đọc state tại nơi thật sự cần, để ViewModel/Flow quản lý UI state và Room giữ dữ liệu lâu dài. Khi có đồng bộ nền bằng WorkManager, dữ liệu thay đổi được phản ánh vào nguồn dữ liệu rồi đến giao diện, chứ Worker không trực tiếp vẽ UI. Những nguyên tắc này giúp bạn quan sát và tối ưu UI có căn cứ trong quá trình kiểm thử thiết bị, đo hiệu năng và chuẩn bị phát hành qua Google Play.
