# Giảm tính toán thừa bằng derivedStateOf khi có lý do đo được

> **Chương:** Trạng thái Compose  
> **Ngữ cảnh:** Ứng dụng Android bằng Kotlin và Jetpack Compose thường đọc state từ thao tác cuộn, biểu mẫu, ViewModel hoặc Flow. Một số nguồn thay đổi rất thường xuyên, trong khi điều kiện giao diện quan tâm chỉ đổi hiếm khi. **derivedStateOf** có thể giúp giới hạn phạm vi cập nhật trong trường hợp đó, nhưng việc tạo derived state cũng có chi phí. Bài học này tập trung vào **khi nào nên dùng, cách dùng đúng và cách đo trước khi tối ưu**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **state nguồn**, **state dẫn xuất**, *snapshot observation* và tác động của chúng tới recomposition.
2. Viết **remember { derivedStateOf { ... } }** để dẫn xuất một điều kiện thay đổi ít hơn dữ liệu đầu vào.
3. Phân biệt **derivedStateOf**, **remember(key)** và toán tử Flow như **distinctUntilChanged**.
4. Nhận ra các tình huống derivedStateOf là tối ưu hóa thừa hoặc gây khó đọc, đặc biệt với phép tính đơn giản và dữ liệu thay đổi cùng nhịp.
5. Thực hành màn hình sổ tay có nút **Về đầu** dựa trên vị trí cuộn, so sánh mã đọc state trực tiếp và mã dùng derived state.
6. Thiết lập cách đo có thể đối chiếu bằng Logcat, Layout Inspector và công cụ theo dõi thời gian khung hình, rồi quyết định giữ hay bỏ tối ưu.

**Kết quả mong đợi:** bạn không dùng derivedStateOf như “thói quen cho mọi biểu thức”, mà biết chỉ ra **nguồn cập nhật nhanh**, **kết quả cần cập nhật chậm**, **vị trí đang quan sát kết quả** và **bằng chứng cho lợi ích**.

## 2. Bài toán thực tế: cuộn nhiều, nút chỉ đổi hai trạng thái

Giả sử màn hình sổ tay có 100 ghi chú và một nút nổi **Về đầu**. Khi danh sách đang ở đầu, nút ẩn; khi cuộn qua ngưỡng, nút xuất hiện.

Trong quá trình vuốt, **LazyListState.firstVisibleItemScrollOffset** có thể thay đổi rất thường xuyên, đôi khi qua nhiều vị trí pixel. Tuy nhiên, kết quả mà nút cần biết chỉ là:

- **false:** chưa vượt ngưỡng, ẩn nút.
- **true:** đã vượt ngưỡng, hiện nút.

Khi người dùng cuộn sâu hơn từ vị trí 300 px đến 900 px, state nguồn có thể đổi nhiều lần nhưng kết quả Boolean vẫn **true**. Nếu composable liên tục đọc state nguồn trong composition để tính điều kiện, các lần cập nhật có thể khiến phạm vi đó được yêu cầu recompose không cần thiết.

~~~text
Vị trí cuộn (thay đổi thường xuyên)
  0 → 30 → 80 → 150 → 190 → 400 → 900
  │    │    │     │     │     │     │
  ▼    ▼    ▼     ▼     ▼     ▼     ▼
Điều kiện "đã qua ngưỡng 160 px?"
  F    F    F     F     T     T     T
                    ▲
                    └── Chỉ có một lần đổi F → T
~~~

Đây là tình huống điển hình để cân nhắc **derivedStateOf**: dữ liệu nguồn có nhiều thay đổi, còn giá trị giao diện thật sự cần quan tâm thường giữ nguyên.

## 3. derivedStateOf hoạt động theo nguyên tắc nào?

Kotlin Compose cung cấp **derivedStateOf** để tạo một **State<T>** được tính từ những giá trị snapshot state mà lambda đọc. Khi giá trị nguồn thay đổi, kết quả dẫn xuất có thể được tính lại khi cần. Compose theo dõi những phụ thuộc snapshot được đọc, và việc quan sát giá trị dẫn xuất giúp tránh một số cập nhật không cần thiết khi kết quả quan sát không đổi.

~~~kotlin
val showScrollToTop by remember(listState) {
    derivedStateOf {
        listState.firstVisibleItemIndex > 0
    }
}
~~~

Ở đây:

1. **listState** là đối tượng chứa trạng thái của danh sách LazyColumn.
2. **firstVisibleItemIndex** là snapshot state được đọc **bên trong** phép tính dẫn xuất.
3. **derivedStateOf { ... }** tạo state có kết quả Boolean.
4. **remember(listState)** giữ đối tượng state dẫn xuất qua những lần recomposition khi cùng một **listState** còn được sử dụng.
5. **showScrollToTop** là giá trị mà composable tiêu thụ để quyết định vẽ nút.

Nếu người dùng cuộn từ phần tử số 2 đến phần tử số 20, **firstVisibleItemIndex** thay đổi nhưng điều kiện **> 0** vẫn là true. Những thay đổi này thường không cần khiến composable chỉ quan sát **showScrollToTop** chạy lại theo từng index.

> **Giới hạn quan trọng:** derivedStateOf không “đóng băng” state nguồn và không làm biến mất công việc cuộn, layout hoặc draw của LazyColumn. Nó cũng không đảm bảo mỗi thay đổi sẽ tính toán đúng một lần, hoặc tuyệt đối không có recomposition do nguyên nhân khác. Tối ưu hóa xảy ra ở **phạm vi đang quan sát giá trị dẫn xuất**, không phải trên toàn Activity.

### Đừng quên remember

Hai cách sau không tương đương về chi phí duy trì đối tượng:

~~~kotlin
// Không nên tạo lại state dẫn xuất trong mỗi lần gọi composable:
val showA by derivedStateOf { listState.firstVisibleItemIndex > 0 }

// Thường phù hợp hơn:
val showB by remember(listState) {
    derivedStateOf { listState.firstVisibleItemIndex > 0 }
}
~~~

**derivedStateOf** có đối tượng và cơ chế theo dõi phụ thuộc riêng. Nếu cứ tạo đối tượng mới, bạn làm giảm lợi ích của việc giữ state dẫn xuất. Ngược lại, **remember** không có nhiệm vụ tự đánh giá kết quả dẫn xuất khi các snapshot state bên trong lambda đổi; chức năng đó thuộc về **derivedStateOf**.

## 4. So sánh ba kỹ thuật dễ nhầm

| Cơ chế | Cập nhật lại khi nào? | Nên dùng khi |
| --- | --- | --- |
| **Biểu thức trực tiếp** | Tính khi đoạn code chứa biểu thức được chạy. | Phép tính rẻ, state và kết quả thay đổi với nhịp gần nhau, không có vấn đề đo được. |
| **remember(key1, key2) { ... }** | Ghi nhớ giá trị qua recomposition, tính lại khi key đổi hoặc trạng thái nhớ bị loại khỏi composition. | Cần tránh lặp phép tính thuần túy khi **đầu vào dạng key** chưa đổi. |
| **remember { derivedStateOf { ... } }** | Theo dõi snapshot state được đọc bên trong calculation; có thể tính lại khi phụ thuộc thay đổi. | State nguồn đổi thường xuyên nhưng giá trị dẫn xuất mà UI quan tâm đổi thưa hơn. |

Ví dụ với thao tác tìm kiếm ghi chú có danh sách **immutable** và từ khóa là tham số:

~~~kotlin
@Composable
fun SearchSummary(notes: List<Note>, keyword: String) {
    val visible = remember(notes, keyword) {
        notes.filter { note ->
            note.text.contains(keyword, ignoreCase = true)
        }
    }

    Text("Tìm thấy: " + visible.size)
}
~~~

Ví dụ giả định **Note** có thuộc tính **text** và các import Compose phù hợp. **remember(notes, keyword)** là lựa chọn hợp lý cho phép biến đổi từ hai đầu vào được truyền vào composable và không thay đổi ngầm. Với danh sách lớn hoặc cần truy vấn nhiều, nên chuyển lọc/tìm kiếm vào repository, Room hoặc ViewModel thay vì tối ưu riêng trong composition.

Trái lại, với điều kiện **“đã cuộn qua phần đầu hay chưa”**, tham số **listState** thường vẫn là cùng một đối tượng trong lúc các trường snapshot bên trong thay đổi. Nếu dùng:

~~~kotlin
val showButton = remember(listState) {
    listState.firstVisibleItemIndex > 0
}
~~~

giá trị có thể bị **cũ** vì key **listState** không đổi dù **firstVisibleItemIndex** đã thay đổi. Đây là một sai lầm thường gặp. Hãy dùng biểu thức trực tiếp hoặc derivedStateOf có cơ chế quan sát state nguồn.

## 5. Ví dụ ngắn: nhận biết khi nào không cần derivedStateOf

Một ô nhập ghi chú có nút Lưu chỉ được bật khi có ký tự:

~~~kotlin
@Composable
fun NoteInput() {
    var text by rememberSaveable { mutableStateOf("") }
    val canSave = text.isNotBlank()

    Column {
        OutlinedTextField(
            value = text,
            onValueChange = { text = it },
            label = { Text("Nội dung ghi chú") }
        )
        Button(
            enabled = canSave,
            onClick = { /* gửi sự kiện lưu đến ViewModel */ }
        ) {
            Text("Lưu")
        }
    }
}
~~~

Mỗi lần người dùng nhập ký tự, **OutlinedTextField** phải cập nhật văn bản dù **canSave** thường không đổi sau ký tự đầu. Việc thêm **derivedStateOf** ngay tại đây có thể không giảm đáng kể công việc, vì composable vẫn quan sát **text** để hiển thị và phép **isNotBlank()** rất rẻ.

Hãy ưu tiên cách đơn giản ở ví dụ này. Chỉ xem xét tách riêng phạm vi composable đọc Boolean nếu profiling chỉ ra một nhánh UI lớn bị cập nhật thừa do điều kiện đó.

## 6. Bài thực hành đầy đủ: bật/tắt tối ưu trên cùng màn hình

Ta tạo một ứng dụng có:

- Danh sách **100 ghi chú mô phỏng** bằng LazyColumn.
- Nút nổi **Về đầu** hiện khi cuộn qua phần tử đầu tiên hoặc vượt **160 px** trong phần tử đầu.
- Công tắc **Dùng derivedStateOf** để so sánh hai cách đọc cùng một state.
- Dòng Logcat ghi khi **ScrollTopFab** được áp dụng thành công vào composition.

Tạo dự án Android Studio **Empty Activity**, chọn Kotlin và Jetpack Compose với Material 3. Dán đoạn dưới đây vào **MainActivity.kt**, thay **package** đúng với package name của dự án.

~~~kotlin
package com.example.derivedstatedemo

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

private const val TAG = "DerivedStateDemo"
private const val SHOW_AFTER_PX = 160

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                NotebookScrollDemo()
            }
        }
    }
}

@Composable
private fun NotebookScrollDemo() {
    val listState = rememberLazyListState()
    val scope = rememberCoroutineScope()
    var useDerived by rememberSaveable { mutableStateOf(true) }

    Scaffold(
        floatingActionButton = {
            ScrollTopFab(
                listState = listState,
                useDerived = useDerived,
                onClick = {
                    scope.launch { listState.animateScrollToItem(0) }
                }
            )
        }
    ) { innerPadding ->
        LazyColumn(
            state = listState,
            modifier = Modifier.fillMaxSize(),
            contentPadding = innerPadding
        ) {
            item(key = "mode-switch") {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "So sánh derivedStateOf",
                        style = MaterialTheme.typography.headlineSmall
                    )
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Text("Dùng derivedStateOf")
                        Switch(
                            checked = useDerived,
                            onCheckedChange = { useDerived = it }
                        )
                    }
                    Text(
                        "Cuộn xuống để nút Về đầu xuất hiện, " +
                            "sau đó quan sát Logcat."
                    )
                }
            }

            items(
                items = (1..100).toList(),
                key = { number -> number }
            ) { number ->
                ListItem(
                    headlineContent = {
                        Text("Ghi chú số " + number)
                    },
                    supportingContent = {
                        Text("Nội dung mô phỏng của một ghi chú.")
                    }
                )
            }
        }
    }
}

@Composable
private fun ScrollTopFab(
    listState: LazyListState,
    useDerived: Boolean,
    onClick: () -> Unit
) {
    val shouldShow = if (useDerived) {
        // Theo dõi state nguồn và quan sát kết quả Boolean.
        val show by remember(listState) {
            derivedStateOf {
                listState.firstVisibleItemIndex > 0 ||
                    listState.firstVisibleItemScrollOffset > SHOW_AFTER_PX
            }
        }
        show
    } else {
        // Đọc các snapshot state trực tiếp trong composition.
        listState.firstVisibleItemIndex > 0 ||
            listState.firstVisibleItemScrollOffset > SHOW_AFTER_PX
    }

    // SideEffect chỉ chạy sau khi composition thành công.
    // Đây là dấu vết chẩn đoán, không phải phép đo FPS.
    SideEffect {
        Log.d(
            TAG,
            "ScrollTopFab applied: derived=$useDerived visible=$shouldShow"
        )
    }

    if (shouldShow) {
        FloatingActionButton(onClick = onClick) {
            Text("Về đầu")
        }
    }
}
~~~

**Cách mã hoạt động:**

1. **rememberLazyListState()** giữ trạng thái cuộn trong phiên giao diện và cung cấp những thuộc tính đang thay đổi khi cuộn.
2. Khi **useDerived = false**, **ScrollTopFab** đọc **firstVisibleItemIndex** và **firstVisibleItemScrollOffset** trực tiếp trong composition.
3. Khi **useDerived = true**, cùng phép tính được đưa vào **derivedStateOf**, và composable chỉ đọc kết quả Boolean của state dẫn xuất.
4. **SideEffect** ghi log sau khi một lần composition liên quan được áp dụng thành công. Nó không ghi một dòng cho mỗi lần pixel thay đổi hay mỗi frame được trình bày.
5. **FloatingActionButton** xuất hiện khi **shouldShow** là true. Khi nhấn, coroutine animateScrollToItem(0) cuộn về đầu.

Trong ví dụ, **SHOW_AFTER_PX** là **pixel**, không phải **dp**. Đặt một ngưỡng cố định giúp phép thử đơn giản; khi thiết kế giao diện thật, có thể dùng **LocalDensity** để chuyển ngưỡng dp sang pixel theo mật độ màn hình.

### Bố trí phạm vi quan sát

~~~text
NotebookScrollDemo
│
├── LazyColumn (tự quản lý các cập nhật layout/draw khi cuộn)
│   ├── công tắc chọn chế độ
│   └── 100 ghi chú
│
└── ScrollTopFab
    ├── trực tiếp đọc firstVisibleItem... trong composition
    │       hoặc
    ├── đọc kết quả derivedStateOf
    │
    └── hiển thị/ẩn nút Về đầu
~~~

Việc tách **ScrollTopFab** ra một composable riêng giúp xác định phạm vi quan sát có ý nghĩa: các trạng thái cuộn chỉ dùng để hiện/ẩn nút không cần khiến toàn bộ mô tả danh sách chạy lại theo từng thay đổi. Các phần khác của LazyColumn vẫn phải thực hiện công việc cuộn bình thường.

## 7. Thực hành đo trước và sau

### 7.1. Kiểm tra hành vi chức năng trước

1. Chạy ứng dụng trên cùng một Android Emulator hoặc thiết bị thật.
2. Ở đầu danh sách, nút **Về đầu** phải ẩn.
3. Cuộn xuống qua ngưỡng, nút xuất hiện. Cuộn sâu hơn, nút vẫn hiển thị.
4. Nhấn **Về đầu**, nút biến mất khi cuộn trở lại vùng đầu.
5. Thử cả hai chế độ **Dùng derivedStateOf** bật và tắt. Hai chế độ phải tạo **cùng hành vi người dùng**.

Nếu hai chế độ cho hành vi khác nhau, đó là lỗi chức năng cần giải quyết trước khi xem xét tốc độ hoặc số lần recomposition.

### 7.2. Quan sát bằng Logcat

Mở **Logcat**, lọc bằng tag **DerivedStateDemo**. Làm một lượt cuộn từ đầu đến khoảng giữa danh sách và quay về đầu khi công tắc tắt, sau đó lặp lại khi công tắc bật.

Trong một lượt thử điển hình, cách đọc trực tiếp có thể tạo nhiều lần cập nhật **ScrollTopFab** khi vị trí cuộn thay đổi. Cách dùng derivedStateOf có thể tránh các lần cập nhật chỉ vì scroll offset thay đổi nhưng **shouldShow** vẫn giữ true. Tuy nhiên, sự khác nhau còn phụ thuộc nhịp cuộn, chính sách gom cập nhật, Compose runtime/compiler và những yếu tố giao diện khác.

**Không tự bịa số liệu:** không có con số cố định kiểu “derivedStateOf giảm 80% recomposition” cho mọi thiết bị. Hãy ghi kết quả thật từ cùng một phép thử. Các dòng log lúc mới mở màn hình hoặc khi gạt công tắc cũng thuộc composition, nên cần loại khỏi phần so sánh các lượt cuộn nếu bạn chỉ đo tác động của cuộn.

### 7.3. Dùng Layout Inspector và công cụ đo thời gian khung hình

Tùy phiên bản Android Studio, **Layout Inspector** cho phép xem cây Compose, thông tin recomposition và số lần bỏ qua (*skip count*) ở những phần được công cụ hỗ trợ. Hãy quan sát **ScrollTopFab** trong cả hai chế độ. Nếu công cụ không có bộ đếm phù hợp trên phiên bản đang dùng, hãy ghi rõ giới hạn và dùng log làm dấu vết bổ trợ.

Để xác định ứng dụng có **thật sự mượt hơn** hay không, so sánh thêm thời gian khung hình và số khung hình chậm bằng công cụ phù hợp, chẳng hạn System Trace/Perfetto hoặc Macrobenchmark. Số lần recomposition thấp hơn chưa đủ để kết luận người dùng cảm nhận được cải thiện.

| Chỉ số cần ghi | Đọc trực tiếp | Dùng derivedStateOf | Cách diễn giải |
| --- | --- | --- | --- |
| Số lần **ScrollTopFab** được áp dụng trong cùng lượt cuộn | Tự đo | Tự đo | Dấu vết hoạt động của phạm vi đang kiểm tra; chịu ảnh hưởng môi trường debug. |
| Số recomposition/skip được công cụ báo | Tự đo hoặc N/A | Tự đo hoặc N/A | Hữu ích để đối chiếu, nhưng phạm vi đo phải giống nhau. |
| Thời gian khung hình hoặc tỷ lệ khung chậm | Tự đo | Tự đo | Cho biết tác động đến hiệu năng hiển thị, nếu độ chênh có ý nghĩa. |
| Kết quả chức năng hiện/ẩn nút | Đạt/Không đạt | Đạt/Không đạt | Hai cách phải tương đương về hành vi. |

### 7.4. Điều kiện để so sánh công bằng

- Giữ nguyên thiết bị, phiên bản Android, số ghi chú, thao tác cuộn và chế độ chạy.
- Chạy nhiều lượt, tránh lấy một lượt ngẫu nhiên làm kết luận.
- Không so sánh số đếm debug với số đo release như thể đó là cùng điều kiện.
- Tách rõ chi phí của **LazyColumn đang cuộn** với chi phí của **ScrollTopFab**.
- Nếu không thấy cải thiện đáng kể hoặc màn hình đã rất mượt, ưu tiên mã rõ ràng và ghi nhận rằng tối ưu chưa chứng minh được lợi ích.

## 8. Khi nào derivedStateOf hợp lý?

Hãy trả lời đủ bốn câu hỏi trước khi thêm derivedStateOf:

1. **Đầu vào thay đổi thường xuyên?** Ví dụ scroll offset thay đổi qua nhiều pixel trong mỗi lần vuốt.
2. **Đầu ra thay đổi thưa hơn?** Ví dụ điều kiện hiện/ẩn chỉ đổi khi vượt ngưỡng.
3. **Phạm vi quan sát có gây chi phí không cần thiết?** Ví dụ một composable chứa logic hoặc cây con lớn đang recompose nhiều lần chỉ vì đọc điều kiện trực tiếp.
4. **Có thể đo và chứng minh cải thiện?** So sánh cùng điều kiện bằng Logcat/Inspector và nếu cần bằng công cụ đo frame.

| Trường hợp | Có nên dùng? | Vì sao |
| --- | --- | --- |
| Đọc **scroll offset** liên tục, UI chỉ cần biết “đã qua ngưỡng” | **Đáng cân nhắc** | Nguồn đổi nhanh; Boolean đổi thưa. |
| UI chỉ cần biết danh sách đã cuộn khỏi phần tử đầu | **Đáng cân nhắc** | **firstVisibleItemIndex** có nhiều giá trị, nhưng **index > 0** chỉ hai trạng thái. |
| Hiển thị tổng tiền **price * quantity** từ hai giá trị thay đổi theo thao tác người dùng | **Thường không cần** | Phép nhân rẻ và kết quả thay đổi khi đầu vào đổi; dùng biểu thức trực tiếp. |
| Kiểm tra chuỗi ngắn có rỗng không ngay trong composable đang hiển thị chuỗi đó | **Thường không cần** | Việc hiển thị chuỗi vẫn yêu cầu cập nhật; điều kiện rất rẻ. |
| Lọc 10.000 ghi chú từ Room theo từ khóa | **Không phải công cụ ưu tiên** | Nên thiết kế truy vấn Room/repository, Flow hoặc tầng dữ liệu; derivedStateOf không thay thuật toán/tầng dữ liệu. |
| Cần gửi analytics khi người dùng cuộn qua phần tử đầu | **Không dùng một mình** | Đây là side effect theo sự kiện; cân nhắc **snapshotFlow** trong effect. |

### Một ví dụ gây hiểu nhầm

~~~kotlin
// Đối tượng bất biến thông thường, tính toán rẻ:
val total = price * quantity

// Thêm derivedStateOf ở đây thường chỉ tạo thêm chi phí:
val totalDerived by remember {
    derivedStateOf { price * quantity }
}
~~~

Ngoài việc không cần thiết, ví dụ thứ hai còn có nguy cơ **giữ các giá trị price/quantity của lần composition đầu** nếu chúng là tham số bình thường và không phải state được đọc trong lambda. Một derivedStateOf được ghi nhớ không tự nhận diện thay đổi của mọi biến Kotlin được capture.

Khi đầu vào là các tham số bất biến cần cache một phép tính đủ tốn kém, hãy cân nhắc **remember(price, quantity)**, sau khi xác định phép tính nên nằm trong UI. Nếu đầu vào là các giá trị snapshot state, và kết quả thực sự đổi chậm hơn nguồn, derivedStateOf mới có lý do rõ ràng.

## 9. derivedStateOf không thay thế Flow hoặc lưu trữ dữ liệu

Trong ứng dụng sổ tay, luồng dữ liệu thường như sau:

~~~text
Room / Repository
       │ Flow<List<Note>>
       ▼
ViewModel (đổi thành UI state)
       │ StateFlow<NotebookUiState>
       ▼
Compose thu thập theo vòng đời
       │
       ├── Danh sách ghi chú / số lượng
       │
       └── State cuộn của LazyColumn
                │
                └── derivedStateOf (ngưỡng hiện/ẩn nút)
~~~

**Room** lưu bền vững các ghi chú, **Flow** phát giá trị khi dữ liệu thay đổi, **ViewModel** quản lý trạng thái và sự kiện màn hình, còn **derivedStateOf** điều tiết việc quan sát **kết quả dẫn xuất cục bộ của snapshot state** trong Compose.

Đối với một luồng dữ liệu, **distinctUntilChanged()** có thể loại những giá trị liên tiếp được xem là bằng nhau theo toán tử Flow. Ví dụ chỉ phát trạng thái có ghi chú hay không:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

fun observeHasNotes(notesFlow: Flow<List<Note>>): Flow<Boolean> =
    notesFlow
        .map { notes -> notes.isNotEmpty() }
        .distinctUntilChanged()
~~~

Đây là phép biến đổi **Flow**, diễn ra ở tầng luồng dữ liệu trước khi UI đọc giá trị; ví dụ giả định kiểu **Note** đã được khai báo. Nó phù hợp khi nhu cầu là chỉ phát Boolean thay đổi và nguồn dữ liệu nằm trong Flow. **derivedStateOf** làm việc với snapshot state mà Compose theo dõi trong phạm vi của nó. Hai công cụ khác tầng và không thay thế nhau hoàn toàn.

### Khi cần phản ứng bằng side effect: snapshotFlow

Nếu mục tiêu là phát sự kiện analytics **một lần khi cuộn rời phần tử đầu**, không nên gọi analytics trực tiếp trong thân composable hay trong calculation của derivedStateOf. Dùng effect với **snapshotFlow**:

~~~kotlin
LaunchedEffect(listState) {
    snapshotFlow { listState.firstVisibleItemIndex > 0 }
        .distinctUntilChanged()
        .filter { it }
        .collect {
            // Gửi sự kiện analytics qua một thành phần có trách nhiệm.
        }
}
~~~

Ví dụ cần import **LaunchedEffect**, **snapshotFlow** và các toán tử Flow **distinctUntilChanged**, **filter**, **collect** phù hợp. **snapshotFlow** chuyển việc đọc snapshot state thành một Flow phục vụ công việc bất đồng bộ; tránh trộn side effect vào phép tính dẫn xuất hoặc composition. Với analytics thật, còn cần chính sách chống lặp giữa các lần tạo màn hình, bảo vệ dữ liệu người dùng và quản lý vòng đời.

Nếu WorkManager đang đồng bộ dữ liệu nền, nó không trực tiếp gọi **derivedStateOf** để cập nhật UI; Worker ghi trạng thái qua repository/Room, rồi ViewModel/Flow đưa dữ liệu đến màn hình. Dù coroutine hoặc WorkManager có đang chạy, phép tính derivedStateOf vẫn chỉ là một phần của quản lý UI state.

## 10. Các sai lầm nên tránh

### 10.1. Dùng derivedStateOf cho mọi phép tính

Không phải phép cộng, nối chuỗi hay điều kiện Boolean nào cũng đáng tạo một đối tượng state dẫn xuất. Với biểu thức rẻ và kết quả đổi cùng nhịp với nguồn, derivedStateOf thường thêm chi phí theo dõi mà chưa có lợi ích.

### 10.2. Ghi logic có side effect trong calculation

~~~kotlin
// Sai về trách nhiệm:
val canShow by remember {
    derivedStateOf {
        analytics.sendEvent("checked")
        listState.firstVisibleItemIndex > 0
    }
}
~~~

Lambda của **derivedStateOf** là phép tính dẫn xuất, có thể được chạy lại theo nhu cầu runtime. Không dùng nó làm điểm phát sự kiện, ghi Room hoặc gọi mạng. Giữ calculation thuần túy; chuyển side effect vào callback, ViewModel, LaunchedEffect hoặc tầng dữ liệu phù hợp.

### 10.3. Đọc state nguồn ở phạm vi quá rộng

Nếu composable cha vẫn đọc **listState.firstVisibleItemScrollOffset** trực tiếp để hiển thị một chuỗi debug, việc con dùng derivedStateOf không ngăn cha bị ảnh hưởng bởi cập nhật scroll offset. Tối ưu cần đặt ở **nơi state được đọc** và phải tính đến các nơi đọc khác.

### 10.4. Nhớ state dẫn xuất nhưng capture tham số cũ

~~~kotlin
@Composable
fun Example(count: Int) {
    // Nếu count là tham số Int thông thường, không phải snapshot state
    // được đọc trong lambda, remember không biết count đã đổi.
    val outdated by remember {
        derivedStateOf { count >= 10 }
    }
    Text("Đã đạt ngưỡng: " + outdated)
}
~~~

Ở đây nên tính trực tiếp **count >= 10**. Nếu mục tiêu là cache phép tính thuần túy thực sự tốn kém, dùng **remember(count) { ... }**. Nếu giá trị có nguồn là snapshot state thay đổi liên tục, calculation cần đọc trực tiếp nguồn snapshot phù hợp để derivedStateOf theo dõi.

### 10.5. Đọc kết quả đo sai ý nghĩa

Một dòng log từ **SideEffect** chỉ cho thấy scope đã có một composition được áp dụng thành công; nó không đo chính xác phần trăm CPU, số lần layout/draw, thời gian frame hay điện năng. Một tối ưu giảm log chưa chắc cải thiện trải nghiệm; cần kiểm tra cả hành vi và số liệu hiệu năng phù hợp.

### 10.6. Dùng derivedStateOf để che mô hình dữ liệu không quan sát được

Nếu bạn thay đổi nội dung của **MutableList** thông thường mà không cập nhật một snapshot state/Flow quan sát được, Compose không nhất thiết biết danh sách đã đổi. **derivedStateOf** không tự biến mọi collection thành observable. Đối với dữ liệu phòng ban hay ghi chú, hãy dùng dữ liệu bất biến được phát qua Flow, snapshot state collection khi phù hợp, hoặc Room là nguồn dữ liệu bền vững.

## 11. Bài tập thực hành

### Bài 1 — Quyết định có cần tối ưu

Cho các trường hợp độc lập sau. Hãy chọn **biểu thức trực tiếp**, **remember(key)**, **derivedStateOf** hoặc **xử lý ở Flow/Room** và giải thích:

1. Một đoạn văn bản nhập vào có độ dài 12, cần hiển thị độ dài ngay bên dưới.
2. Danh sách cuộn 50 lần thay đổi index; nút chỉ cần hiện khi index lớn hơn 0.
3. Lọc 5.000 bản ghi theo từ khóa từ cơ sở dữ liệu Room.
4. Tính tổng tiền từ hai tham số immutable trong một composable, phép tính là phép nhân đơn giản.
5. Một biểu đồ nhỏ chỉ cần đổi nhãn khi tiến độ hoàn tất vượt 90%, còn tỷ lệ tiến độ đổi nhiều lần mỗi giây.

### Bài 2 — Thử nghiệm cùng một màn hình

Chạy chương trình ở mục 6 và đo bằng Logcat/Inspector. Ghi nhận số lần **ScrollTopFab** được áp dụng trong một lượt cuộn khi **useDerived** tắt và bật. Nêu cách giữ điều kiện thử giống nhau và vì sao số đếm có thể dao động giữa các lượt.

### Bài 3 — Phát hiện bug stale state

Đoạn nào có nguy cơ không cập nhật khi listState thay đổi? Vì sao?

~~~kotlin
val a = remember(listState) {
    listState.firstVisibleItemIndex > 0
}

val b by remember(listState) {
    derivedStateOf { listState.firstVisibleItemIndex > 0 }
}
~~~

### Bài 4 — Tổ chức state cho màn hình ghi chú

Màn hình có **ViewModel.uiState: StateFlow<NotebookUiState>**, chứa danh sách ghi chú tải từ Room. Nút “Về đầu” phụ thuộc **LazyListState**. Hãy nêu state nào đặt ở ViewModel, state nào giữ ở composable và nhiệm vụ của derivedStateOf trong tình huống này.

### Bài 5 — Khi đo không thấy lợi ích

Giả sử hai cách ở mục 6 có kết quả chức năng giống nhau, số log của nhánh dùng derivedStateOf ít hơn nhưng thời gian khung hình không khác biệt có ý nghĩa. Bạn có giữ tối ưu không? Nêu tiêu chí chọn dựa trên khả năng đọc mã, phạm vi cập nhật và chi phí bảo trì.

### Gợi ý tự đối chiếu

- **Bài 1:** (1) biểu thức trực tiếp; (2) derivedStateOf đáng cân nhắc nếu phạm vi UI đang bị cập nhật thừa; (3) ưu tiên Room/repository và Flow; (4) biểu thức trực tiếp; (5) derivedStateOf có thể phù hợp nếu nguồn là snapshot state và giao diện chỉ cần ngưỡng ít đổi.
- **Bài 2:** so sánh cùng thiết bị, cấu hình, số phần tử và thao tác cuộn; ghi dữ liệu thật. Số log phụ thuộc lịch cập nhật state, compiler/runtime, phạm vi composition và môi trường debug.
- **Bài 3:** **a** có thể giữ kết quả cũ vì **listState** là cùng một đối tượng; **b** theo dõi thuộc tính snapshot được đọc bên trong lambda.
- **Bài 4:** ViewModel quản lý danh sách ghi chú và trạng thái nghiệp vụ, Room/Flow lưu và phát dữ liệu; composable quản lý **LazyListState**, dùng derivedStateOf để tính Boolean hiện/ẩn nút khi có căn cứ đo.
- **Bài 5:** giữ tối ưu nếu nó vẫn giúp giảm công việc đáng kể hoặc chuẩn bị cho thành phần UI có chi phí rõ ràng mà không làm mã khó hiểu; nếu lợi ích chưa đo được và logic đơn giản, có thể dùng cách đọc trực tiếp. Không biến “ít log hơn” thành lời hứa “mượt hơn”.

## 12. Ghi nhớ

**derivedStateOf** phù hợp nhất khi snapshot state nguồn đổi thường xuyên nhưng **giá trị UI cần quan sát đổi ít hơn**, chẳng hạn từ vị trí cuộn liên tục suy ra điều kiện hiện/ẩn một nút. Bọc phép tính bằng **remember** để giữ state dẫn xuất; đọc snapshot state cần theo dõi **trong lambda** và giữ phép tính thuần túy.

Đừng coi derivedStateOf là công cụ tăng tốc chung cho mọi calculation. Hãy chọn đúng tầng xử lý: **remember(key)** cho cache phụ thuộc key, **Room/Flow/ViewModel** cho dữ liệu và nghiệp vụ, **snapshotFlow** cho tác vụ bất đồng bộ theo quan sát snapshot, còn **derivedStateOf** cho state dẫn xuất phục vụ UI Compose. Khi ứng dụng cần hoạt động ngoại tuyến và đồng bộ bằng WorkManager, các trách nhiệm vẫn tách biệt. Quyết định tối ưu cần dựa trên hành vi đúng, phạm vi recomposition và số liệu đo thời gian khung hình trên thiết bị, trước khi đánh giá hiệu năng và phát hành qua Google Play.
