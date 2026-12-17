# Tổ chức thứ tự đọc hợp lý với TalkBack

> **Chương:** Khả năng tiếp cận  
> **Bối cảnh:** Trong ứng dụng Android phát triển bằng Kotlin và Jetpack Compose, người dùng có thể khám phá màn hình bằng dịch vụ đọc màn hình TalkBack thay vì chỉ nhìn và chạm trực tiếp. Một giao diện có đủ nhãn nhưng được đọc sai thứ tự vẫn có thể gây khó hiểu. Bài này hướng dẫn thiết kế thứ tự đọc có ý nghĩa, điều chỉnh cây semantics khi cần và kiểm thử bằng TalkBack trên thiết bị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **thứ tự đọc và duyệt phần tử của TalkBack** khác với thứ tự thực thi composable, thứ tự vẽ và thứ tự focus bàn phím như thế nào.
2. Sắp xếp nội dung màn hình theo cấu trúc dễ hiểu: tiêu đề, mô tả, danh sách, thao tác và phản hồi.
3. Dùng **semantics**, **heading()**, **isTraversalGroup** và **traversalIndex** trong Compose khi thứ tự mặc định chưa phù hợp.
4. Gộp nội dung có liên quan thành một mục đọc, đồng thời không vô tình che giấu nút bấm hay thông tin quan trọng.
5. Viết ví dụ màn hình sổ tay có nhãn nút, thông báo trạng thái và các mục ghi chú được TalkBack tiếp cận rõ ràng.
6. Kiểm tra thứ tự đọc thực tế bằng thao tác vuốt, khám phá bằng chạm và kiểm tra khả năng kích hoạt hành động trên thiết bị.

**Kết quả cần đạt:** Người dùng TalkBack có thể hiểu màn hình ngay cả khi không nhìn thấy bố cục, tìm được những thao tác chính theo thứ tự hợp lý và không nghe lặp hoặc bỏ sót thông tin.

## 2. TalkBack đọc màn hình theo cách nào?

TalkBack là dịch vụ hỗ trợ truy cập của Android. Khi bật TalkBack, người dùng có thể **vuốt sang phải** để chuyển đến mục tiếp theo theo thứ tự điều hướng hỗ trợ truy cập, **vuốt sang trái** để quay lại, **chạm khám phá** để tìm một mục ở vị trí ngón tay, và thường **nhấn đúp** để kích hoạt mục đang có accessibility focus.

Khi giao diện Compose được dựng, những thông tin như văn bản, nhãn, vai trò nút, trạng thái, hành động và quan hệ nhóm được biểu diễn trong **cây semantics**. Dịch vụ hỗ trợ truy cập có thể dựa vào cấu trúc này, thông tin vị trí và quy tắc của hệ thống để xác định mục nào được thông báo, mục nào có thể điều hướng tới.

**Ba thứ tự dễ bị nhầm:**

| Loại thứ tự | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thứ tự trong mã nguồn** | Composable hoặc node được khai báo theo thứ tự nào? | Header được viết trước danh sách trong một Column. |
| **Thứ tự hiển thị** | Người dùng nhìn thấy thành phần ở vị trí nào? | Tiêu đề ở trên, bộ lọc ở dưới, ghi chú nằm trong danh sách cuộn. |
| **Thứ tự điều hướng TalkBack** | Khi vuốt tới mục tiếp theo, dịch vụ truy cập chuyển đến mục nào? | “Sổ tay” → “3 ghi chú” → “Danh sách ghi chú” → ghi chú đầu tiên → thao tác tạo mới. |

Trong bố cục đơn giản, ba thứ tự trên thường gần nhau, nhưng **không phải lúc nào cũng trùng**. Thành phần xếp chồng trong **Box**, các vùng nổi của **Scaffold**, layout tùy chỉnh, nội dung cuộn và semantics được gộp có thể tạo khác biệt.

**Accessibility focus** của TalkBack cũng không giống hoàn toàn **input focus** của bàn phím hoặc TextField. Thứ tự vuốt qua các mục TalkBack không nhất thiết giống thứ tự di chuyển bằng phím Tab; cần kiểm tra riêng cả hai nếu ứng dụng hỗ trợ bàn phím ngoài.

## 3. Nguyên tắc đầu tiên: tổ chức nội dung đúng trước khi điều chỉnh semantics

Trước khi dùng chỉ số traversal, hãy đặt câu hỏi: **Nếu nghe màn hình từ đầu đến cuối, người dùng có hiểu bối cảnh trước khi gặp hành động không?**

Với màn hình danh sách ghi chú, một kịch bản dễ hiểu là:

~~~text
1. Sổ tay của tôi                     (tiêu đề)
2. Có 3 ghi chú                       (thông tin tổng quan)
3. Danh sách ghi chú                  (tiêu đề nhóm)
4. Học Kotlin, chưa ghim              (mục có thể mở)
5. Ôn Jetpack Compose, đã ghim        (mục có thể mở)
6. Ghi chú về Room, chưa ghim         (mục có thể mở)
7. Tạo ghi chú                        (hành động)
~~~

Kịch bản này giúp người nghe biết **đang ở đâu**, **có những gì**, sau đó mới **cần thao tác gì**. Nó không bắt buộc là thứ tự duy nhất phù hợp: ví dụ nút “Tạo ghi chú” có thể cần được đặt sớm hơn nếu đây là hành động nổi bật, nhưng thứ tự cần nhất quán với cách người dùng cảm nhận bố cục.

Hãy ưu tiên các biện pháp ít phức tạp trước:

- Đặt tiêu đề thực sự ở đầu vùng nội dung và đánh dấu là heading.
- Dùng **Column**, **Row**, **LazyColumn** và bố cục trực quan hợp lý thay vì cố sửa thứ tự bằng một loạt chỉ số.
- Giữ các thành phần của cùng một mục ghi chú gần nhau.
- Cho thao tác có thể kích hoạt một tên rõ ràng, ví dụ **“Mở ghi chú Học Kotlin”**, không chỉ **“Nút”** hoặc **“Nhấn vào đây”**.
- Tránh lặp lại cùng một chuỗi trong **Text** và **contentDescription** khi không cần.
- Không để biểu tượng chỉ dùng trang trí trở thành một mục TalkBack vô nghĩa.

> **Quy tắc ưu tiên:** Nếu có thể sửa bố cục hoặc cấu trúc composable để có thứ tự tự nhiên đúng, hãy làm như vậy trước. **traversalIndex** là công cụ hỗ trợ cho tình huống phức tạp, không phải cách thay thế một cấu trúc UI khó hiểu.

## 4. Semantics của Compose và khả năng tiếp cận

Compose dùng **Modifier.semantics { ... }** để gắn thông tin có ý nghĩa hỗ trợ truy cập và kiểm thử. Một số thành phần Material 3 như **Button**, **TextField**, **Checkbox** đã cung cấp semantics phù hợp, nên không cần tự viết lại toàn bộ mô tả.

| Thuộc tính hoặc API | Ý nghĩa | Khi cân nhắc dùng |
| --- | --- | --- |
| **heading()** | Đánh dấu một mục là tiêu đề để người dùng có thể duyệt theo heading. | Tiêu đề màn hình, tiêu đề phần danh sách. |
| **contentDescription** | Mô tả nội dung không có văn bản rõ ràng, đặc biệt là icon thao tác. | IconButton chỉ có biểu tượng, hình truyền tải thông tin. |
| **stateDescription** | Diễn đạt trạng thái của thành phần khi mô tả mặc định chưa đủ. | Trạng thái đặc biệt cần cách đọc dễ hiểu; tránh làm mất mô tả chuẩn của Switch/Checkbox. |
| **mergeDescendants** | Gộp semantics của các thành phần con thành một mục có nghĩa. | Một thẻ ghi chú có một hành động mở, gồm tiêu đề và mô tả. |
| **isTraversalGroup** | Đánh dấu vùng là nhóm trong quá trình xác định thứ tự traversal. | Một cụm nội dung cần được xử lý như nhóm khi sắp xếp thứ tự truy cập. |
| **traversalIndex** | Cung cấp mức ưu tiên tương đối giữa các mục trong ngữ cảnh nhóm phù hợp. | Khi thứ tự mặc định không thể hiện đúng thứ tự hợp lý của bố cục. |
| **liveRegion** | Thông báo thay đổi trong một vùng thông tin cần được đọc khi cập nhật. | Một thông báo ngắn “Đã lưu ghi chú” sau tương tác. |

**Quan trọng:** Gắn semantics không tự bảo đảm TalkBack sẽ đọc chính xác một câu theo định dạng bạn tưởng tượng. Cách diễn đạt có thể phụ thuộc phiên bản Android, TalkBack, ngôn ngữ tổng hợp tiếng nói và vai trò được hệ thống nhận diện. Hãy kiểm tra **thứ tự và ý nghĩa**, không cố phụ thuộc từng từ thông báo cụ thể.

### 4.1. Đánh dấu heading

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteSectionTitle() {
    Text(
        text = "Danh sách ghi chú",
        modifier = Modifier.semantics { heading() }
    )
}
~~~

Đánh dấu heading giúp người dùng sử dụng các lệnh điều hướng theo tiêu đề mà TalkBack hỗ trợ. Đừng đánh dấu mọi **Text** là heading: khi quá nhiều thành phần có cùng vai trò, người dùng khó tìm điểm mốc.

### 4.2. Mô tả nút chỉ có icon

Nếu dùng **IconButton** có icon hình bút chì, icon nên có mô tả ý nghĩa:

~~~kotlin
IconButton(onClick = onEdit) {
    Icon(
        imageVector = Icons.Default.Edit,
        contentDescription = "Chỉnh sửa ghi chú"
    )
}
~~~

Đoạn này giả định đã import **IconButton**, **Icon**, **Icons.Default.Edit** và có callback **onEdit**. Nội dung mô tả là **hành động**, không phải hình dáng của biểu tượng. Khi nút đã có văn bản đủ rõ như **Button { Text("Chỉnh sửa") }**, thường không cần gắn thêm chính chuỗi đó vào contentDescription của nút.

## 5. Thứ tự mặc định: khi nào không phải can thiệp?

Trong một **Column** đơn giản gồm tiêu đề, mô tả và các nút, trình tự traversal do Compose và dịch vụ trợ năng xác định thường đã hợp lý:

~~~kotlin
@Composable
fun SimpleNoteActions(
    onCreate: () -> Unit,
    onFind: () -> Unit
) {
    Column {
        Text(
            "Sổ tay",
            modifier = Modifier.semantics { heading() }
        )
        Text("Chọn một thao tác để bắt đầu.")
        Button(onClick = onCreate) {
            Text("Tạo ghi chú")
        }
        Button(onClick = onFind) {
            Text("Tìm ghi chú")
        }
    }
}
~~~

Đoạn minh họa dùng các import Compose Material 3 và **Column** thích hợp. Người dùng nên nghe tiêu đề, hướng dẫn rồi các nút theo cấu trúc hiển thị.

Khi thử trên thiết bị thấy thứ tự đã đúng, **không cần thêm traversalIndex**. Càng nhiều chỉ số thủ công, bạn càng phải duy trì lại khi có nút mới, khi màn hình đổi kích thước hoặc khi bản dịch khiến nội dung sắp xếp khác.

## 6. Điều chỉnh thứ tự bằng isTraversalGroup và traversalIndex

Compose hỗ trợ điều chỉnh thứ tự thông qua thuộc tính semantics **isTraversalGroup** và **traversalIndex**. Chỉ số là số **Float**: thông thường giá trị **thấp hơn được ưu tiên trước**, các mục có giá trị mặc định thường tương đương **0f** trong phạm vi sắp xếp liên quan. Tuy nhiên, thứ tự cuối cùng còn phụ thuộc **ranh giới nhóm**, **cây semantics**, phần tử có thể nhận accessibility focus và quy tắc của hệ thống.

### 6.1. Ví dụ một nhóm có ba mục

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.isTraversalGroup
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.traversalIndex

@Composable
fun OrderedActions(
    onContinue: () -> Unit,
    onHelp: () -> Unit
) {
    Column(
        modifier = Modifier.semantics {
            isTraversalGroup = true
        }
    ) {
        Text(
            text = "Hoàn tất ghi chú",
            modifier = Modifier.semantics {
                traversalIndex = -1f
            }
        )
        Button(
            modifier = Modifier.semantics {
                traversalIndex = 0f
            },
            onClick = onContinue
        ) {
            Text("Tiếp tục")
        }
        Button(
            modifier = Modifier.semantics {
                traversalIndex = 1f
            },
            onClick = onHelp
        ) {
            Text("Xem trợ giúp")
        }
    }
}
~~~

Ở ví dụ này, cả ba mục được đặt trong cùng một traversal group; chỉ số giúp mô tả mức ưu tiên tương đối. Dù vậy, **bố cục đã có thứ tự đúng** nên những chỉ số này chủ yếu dùng để hiểu API. Trong màn hình thật, bạn có thể **bỏ toàn bộ traversalIndex** nếu kiểm thử cho thấy thứ tự tự nhiên đã hợp lý.

### 6.2. Nhóm lồng nhau

Giả sử màn hình có một nhóm **Tổng quan**, một nhóm **Danh sách** và một nút tạo mới. Bạn muốn TalkBack đọc **tổng quan trước**, sau đó đọc tuần tự từng ghi chú, cuối cùng đến nút tạo.

~~~text
Traversal group: Nội dung màn hình
├── Nhóm Tổng quan
│   ├── Tiêu đề Sổ tay
│   └── Có 3 ghi chú
├── Nhóm Danh sách
│   ├── Ghi chú A
│   ├── Ghi chú B
│   └── Ghi chú C
└── Nút Tạo ghi chú
~~~

Nếu đã có nhóm được đánh dấu **isTraversalGroup**, việc gắn một **traversalIndex** cho nhóm có thể giúp sắp xếp nhóm với những mục anh em trong nhóm cha. Chỉ số bên trong nhóm khác không nhất thiết được so sánh trực tiếp với chỉ số ở ngoài nhóm. Vì vậy, việc đặt **traversalIndex = -100f** lên một mục nằm sâu trong nhóm con **không bảo đảm** nó sẽ được đọc trước mọi thành phần khác của màn hình.

**Hai lưu ý triển khai:**

1. Ưu tiên áp dụng **traversalIndex** lên node có ý nghĩa hỗ trợ truy cập hoặc node là traversal group. Một Box chỉ để trang trí có thể không trở thành mục TalkBack riêng; khi cần sắp xếp các con như một cụm, hãy tạo nhóm rõ ràng.
2. Nếu một phần tử bị **merge semantics** hoặc **clearAndSetSemantics**, semantics của các con có thể không được công bố theo cách bạn dự đoán. Đừng kỳ vọng chỉ số traversal gắn trên một node bị che giấu vẫn được TalkBack sử dụng.

### 6.3. Không thay thứ tự trực quan bằng thứ tự đọc bí mật

Hãy tránh làm TalkBack đọc nút ở cuối màn hình trước một tiêu đề quan trọng ở đầu màn hình chỉ vì bạn đặt một chỉ số âm. Điều đó gây khó khăn khi người dùng chuyển giữa vuốt qua phần tử và khám phá trực tiếp bằng chạm.

Nếu thiết kế chỉ chạy đúng khi lạm dụng nhiều chỉ số, hãy xem lại cấu trúc **Scaffold**, **Box**, nhóm danh sách và thứ tự hiển thị. Trên thiết bị có hỗ trợ **RTL** (ngôn ngữ viết từ phải sang trái) hoặc màn hình lớn, một thứ tự hard-code có thể còn kém phù hợp hơn.

## 7. Gộp một ghi chú thành một mục đọc có nghĩa

Một thẻ ghi chú gồm tiêu đề, thời gian, trạng thái và biểu tượng mở. Nếu mỗi mảnh văn bản và biểu tượng trang trí đều là một điểm dừng TalkBack, người dùng phải vuốt quá nhiều lần để duyệt một danh sách dài.

Khi **cả thẻ chỉ có một hành động chính**, có thể cho TalkBack tiếp cận nó như **một mục có thể kích hoạt**. Compose thường gộp semantics các con của một thành phần **clickable**; nếu dùng node tùy chỉnh, bạn cũng có thể cân nhắc **semantics(mergeDescendants = true)**.

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp

data class NotebookItem(
    val id: Long,
    val title: String,
    val pinned: Boolean
)

@Composable
fun AccessibleNotebookItem(
    item: NotebookItem,
    onOpen: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(
                role = Role.Button,
                onClick = onOpen
            )
            .padding(16.dp)
    ) {
        Text(item.title)
        Text(if (item.pinned) "Đã ghim" else "Chưa ghim")
    }
}
~~~

Ở đây, **clickable** cung cấp hành động và vai trò, còn văn bản của các con đóng góp tên và trạng thái của thẻ theo semantics được Compose gộp. Khi chạy với TalkBack, cần kiểm tra thẻ có được đọc như một mục và có thể nhấn đúp để mở hay không.

**Không gộp bừa những hành động độc lập.** Nếu thẻ có cả nút **Mở**, **Ghim** và **Xóa**, người dùng phải tiếp cận được từng thao tác. Chuyển tất cả chúng vào một vùng **mergeDescendants** hoặc **clearAndSetSemantics** có thể làm một số nút không còn là mục riêng có thể duyệt. Hãy cân nhắc đặt nút độc lập ra ngoài nhóm gộp, hoặc thiết kế các **custom accessibility actions** thật sự phù hợp và kiểm thử bằng TalkBack.

### Vì sao không đặt contentDescription cho cả thẻ một cách tùy tiện?

Nếu bạn gắn **contentDescription = "Ghi chú"** cho cả một thẻ rồi để nguyên các văn bản bên trong, dịch vụ trợ năng có thể đọc tên không đủ thông tin hoặc lặp nội dung tùy cây semantics. Nếu buộc phải mô tả cả thẻ bằng một chuỗi, cần đảm bảo chuỗi đó có **tiêu đề và trạng thái thực tế**, được cập nhật theo state, và kiểm tra liệu văn bản con có còn được truy cập hay không.

Ưu tiên **văn bản có nghĩa kết hợp với semantics mặc định** trước khi tự thay toàn bộ lời mô tả.

## 8. Bài thực hành hoàn chỉnh: màn hình sổ tay thân thiện TalkBack

Tạo một dự án Android Studio **Empty Activity**, sử dụng Kotlin, Jetpack Compose và Material 3. Ví dụ dưới đây không cần Room hay kết nối mạng; dữ liệu là danh sách tạm trong bộ nhớ để tập trung vào thứ tự đọc. Hãy thay dòng **package** theo package thực tế của dự án.

Chương trình có:

- Tiêu đề và tiêu đề nhóm được đánh dấu heading.
- Một **traversal group** cho vùng nội dung chính.
- Một **traversal group** riêng cho danh sách ghi chú.
- Chỉ số ưu tiên minh họa cho tiêu đề, thống kê, danh sách và nút tạo.
- Mỗi ghi chú là một vùng có thể kích hoạt với văn bản và trạng thái dễ hiểu.
- Thông báo ngắn sau khi chọn một ghi chú; không giả định rằng nội dung được lưu bền vững.

~~~kotlin
package com.example.talkbacknotes

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.isTraversalGroup
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.traversalIndex
import androidx.compose.ui.unit.dp

data class NotebookItem(
    val id: Long,
    val title: String,
    val pinned: Boolean
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                AccessibleNotebookScreen()
            }
        }
    }
}

@Composable
private fun AccessibleNotebookScreen() {
    val notes = remember {
        mutableStateListOf(
            NotebookItem(1L, "Học Kotlin", pinned = false),
            NotebookItem(2L, "Ôn Jetpack Compose", pinned = true),
            NotebookItem(3L, "Ghi chú về Room", pinned = false)
        )
    }
    var lastAction by remember { mutableStateOf<String?>(null) }

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .semantics { isTraversalGroup = true }
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Sổ tay của tôi",
                style = MaterialTheme.typography.headlineMedium,
                modifier = Modifier.semantics {
                    heading()
                    traversalIndex = -1f
                }
            )

            Text(
                text = "Có ${notes.size} ghi chú",
                modifier = Modifier.semantics {
                    traversalIndex = 0f
                }
            )

            Text(
                text = "Danh sách ghi chú",
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.semantics {
                    heading()
                    traversalIndex = 1f
                }
            )

            Column(
                modifier = Modifier.semantics {
                    isTraversalGroup = true
                    traversalIndex = 2f
                },
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                notes.forEach { note ->
                    AccessibleNoteRow(
                        note = note,
                        onOpen = {
                            lastAction = "Đã chọn ${note.title}"
                        }
                    )
                }
            }

            Button(
                modifier = Modifier.semantics {
                    traversalIndex = 3f
                },
                onClick = {
                    val nextId = (notes.maxOfOrNull { it.id } ?: 0L) + 1L
                    notes.add(
                        NotebookItem(
                            id = nextId,
                            title = "Ghi chú mới $nextId",
                            pinned = false
                        )
                    )
                    lastAction = "Đã thêm ghi chú mới"
                }
            ) {
                Text("Tạo ghi chú")
            }

            val message = lastAction
            if (message != null) {
                Text(
                    text = message,
                    modifier = Modifier.semantics {
                        liveRegion = LiveRegionMode.Polite
                        traversalIndex = 4f
                    }
                )
            }
        }
    }
}

@Composable
private fun AccessibleNoteRow(
    note: NotebookItem,
    onOpen: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(
                role = Role.Button,
                onClick = onOpen
            )
            .padding(12.dp)
    ) {
        Text(
            text = note.title,
            style = MaterialTheme.typography.titleMedium
        )
        Text(if (note.pinned) "Đã ghim" else "Chưa ghim")
    }
}
~~~

### 8.1. Giải thích code

**Column ngoài** được đánh dấu **isTraversalGroup = true**. Đây là ranh giới giúp xác định thứ tự các phần tử con trong nhóm nội dung; ví dụ dùng traversalIndex để minh họa ưu tiên **tiêu đề → số ghi chú → tiêu đề danh sách → danh sách → tạo ghi chú**.

**Column danh sách** là một nhóm con. Các thẻ **AccessibleNoteRow** có hành động **clickable**, nên TalkBack có thể điều hướng qua từng thẻ; trong cùng một thẻ, văn bản tiêu đề và trạng thái được thể hiện như nội dung của hành động. Khi danh sách dài, cần thay **Column + forEach** bằng **LazyColumn** thích hợp và kiểm tra thứ tự trên các mục đang được đưa vào cây giao diện.

**heading()** trên hai dòng tiêu đề tạo điểm mốc điều hướng. Nó không làm Text trở thành nút và không thay đổi giao diện thị giác.

**liveRegion = LiveRegionMode.Polite** dùng cho thông báo sau khi nhấn một thẻ hoặc thêm ghi chú. Cơ chế này giúp dịch vụ hỗ trợ truy cập có thể thông báo cập nhật mà không cần người dùng tự tìm tới vùng trạng thái. Không nên áp dụng live region lên toàn danh sách vì điều đó có thể gây đọc lặp, đặc biệt khi dữ liệu được đồng bộ liên tục.

**Dữ liệu trong bài là tạm thời**. Sau khi Activity/process biến mất, danh sách được khởi tạo lại; ứng dụng thực tế nên lấy dữ liệu bền vững từ **Room** qua **ViewModel/Flow**. Điều này không thay đổi nguyên tắc tổ chức semantics và thứ tự đọc của màn hình.

### 8.2. Thứ tự kỳ vọng để kiểm thử

Khi chưa tương tác, một chuỗi điều hướng hợp lý là:

~~~text
Sổ tay của tôi                         [heading]
Có 3 ghi chú
Danh sách ghi chú                      [heading]
Học Kotlin, Chưa ghim                  [có hành động mở]
Ôn Jetpack Compose, Đã ghim            [có hành động mở]
Ghi chú về Room, Chưa ghim             [có hành động mở]
Tạo ghi chú                            [button]
~~~

Các dấu ngoặc trong phần mô tả chỉ nhằm giải thích vai trò; TalkBack có thể đọc thêm thông tin như “nút”, “nhấn đúp để kích hoạt” hoặc dùng cách diễn đạt khác. Kết quả đúng là người dùng **nghe đúng nội dung, đúng quan hệ và truy cập được hành động**, không nhất thiết trùng từng từ.

### 8.3. Nếu bỏ traversalIndex thì sao?

Thử xóa những dòng **traversalIndex = ...** trong ví dụ nhưng vẫn giữ cấu trúc nhóm phù hợp. Trên nhiều bố cục tuyến tính, thứ tự tự nhiên có thể **vẫn đúng**. Đó là một kết quả tốt: nếu thứ tự mặc định hợp lý, phiên bản ít cấu hình thủ công hơn thường dễ duy trì.

Điều nên giữ là **cấu trúc thông tin**, **heading**, nội dung rõ nghĩa và việc các thẻ ghi chú có thể thao tác. Chỉ thêm lại traversalIndex khi bạn có vấn đề thứ tự thực tế được tái hiện trên thiết bị.

## 9. Kiểm thử thứ tự đọc bằng TalkBack trên thiết bị

### Bước 1 — Bật dịch vụ hỗ trợ truy cập

Trên thiết bị Android, mở **Cài đặt → Khả năng tiếp cận → TalkBack** (tên mục có thể khác nhau tùy phiên bản và nhà sản xuất), sau đó bật theo hướng dẫn hệ thống. Với emulator, TalkBack phải có sẵn hoặc được cài đặt; không mặc định mọi cấu hình emulator đều đã có dịch vụ.

Khi TalkBack được bật, cách thao tác màn hình thay đổi. Làm theo hướng dẫn điều hướng của dịch vụ để không nhầm thao tác vuốt của TalkBack với cử chỉ cuộn thông thường.

### Bước 2 — Duyệt tuyến tính từ đầu màn hình

1. Chạy ứng dụng mẫu.
2. Đưa accessibility focus đến mục đầu, rồi **vuốt phải** lần lượt.
3. Ghi chính xác tên hoặc ý nghĩa mục TalkBack đọc, thứ tự và vai trò được công bố.
4. Xác nhận không có mục trang trí vô nghĩa xen vào giữa tiêu đề và danh sách.
5. **Vuốt trái** để kiểm tra thứ tự ngược lại.

Nếu thứ tự khác với dự kiến, trước tiên kiểm tra **cây semantics**, bố cục và vị trí **traversal group** trước khi thêm chỉ số vào mọi node.

### Bước 3 — Khám phá bằng chạm và kích hoạt

1. Chạm khám phá vùng ghi chú thứ hai. TalkBack nên cung cấp tên ghi chú và trạng thái được ghim, không chỉ một nhãn chung như “Mục”.
2. Khi mục có accessibility focus, **nhấn đúp**. Với ví dụ này, thông báo **Đã chọn Ôn Jetpack Compose** xuất hiện.
3. Chuyển đến nút **Tạo ghi chú** và nhấn đúp; danh sách tăng thêm một mục.
4. Xác nhận thẻ mới có thể được tìm thấy bằng thao tác duyệt tuyến tính hoặc cuộn đến phần đó.
5. Lắng nghe thông báo từ live region; kiểm tra thông báo không được lặp nhiều lần không cần thiết.

### Bước 4 — Kiểm tra với nội dung thực tế

Sau khi nắm rõ ví dụ, thử với màn hình có dữ liệu thật:

- Một ghi chú có tiêu đề rất dài, nhiều dòng.
- Tên ghi chú trùng nhau nhưng trạng thái khác nhau.
- Ghi chú có nhiều nút thao tác như Mở, Ghim, Xóa.
- Danh sách đủ dài để phải cuộn.
- Dữ liệu cập nhật khi người dùng đang duyệt bằng TalkBack.
- Giao diện chữ lớn, màn hình ngang, màn hình nhỏ và những ngôn ngữ ứng dụng hỗ trợ.

**Không chỉ kiểm tra thứ tự một lần**: khi danh sách cập nhật từ Room/Flow, cần đảm bảo accessibility focus không chuyển đến một mục hoàn toàn khác không có lý do. Với danh sách động, dùng **key ổn định** trong LazyColumn giúp Compose duy trì định danh phần tử tốt hơn, dù không tự bảo đảm focus của TalkBack sẽ luôn được giữ trong mọi thay đổi dữ liệu.

## 10. LazyColumn, danh sách động và thứ tự đọc

Trong ứng dụng ghi chú thực tế, danh sách có thể chứa hàng trăm mục. **LazyColumn** chỉ tạo hoặc duy trì những phần tử cần thiết quanh vùng hiển thị; khi vuốt đọc tiếp, TalkBack có thể phải cuộn để truy cập những mục tiếp theo.

~~~kotlin
@Composable
fun LargeNoteList(
    notes: List<NotebookItem>,
    onOpen: (NotebookItem) -> Unit
) {
    LazyColumn {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            AccessibleNoteRow(
                note = note,
                onOpen = { onOpen(note) }
            )
        }
    }
}
~~~

Đoạn này dùng các import **LazyColumn**, **items** và **@Composable** phù hợp, đồng thời tái sử dụng kiểu **NotebookItem** và **AccessibleNoteRow** trong mục 8. **Key ổn định** giúp tránh nhầm danh tính khi danh sách thay đổi vị trí hoặc dữ liệu được cập nhật; nó không phải công cụ trực tiếp áp đặt thứ tự TalkBack.

Hãy tránh tự cấp các chỉ số traversal liên tiếp từ 1 đến 10.000 cho mọi bản ghi nếu không cần. Khi danh sách lọc, sắp xếp hoặc thêm phần tử ở đầu, chỉ số thủ công dễ lệch với thứ tự thực. Với danh sách tuyến tính, **thứ tự phần tử trong nguồn và bố cục LazyColumn** thường là cơ sở tốt hơn.

### Một ví dụ thay đổi danh sách

Ứng dụng sổ tay được đồng bộ bằng **WorkManager**; repository cập nhật **Room** khi có dữ liệu mới, ViewModel phát danh sách mới qua **Flow**, Compose vẽ lại những mục cần thiết. Lúc đó:

1. Danh sách hiển thị và thứ tự đọc phải phản ánh **thứ tự nghiệp vụ đang áp dụng**, ví dụ mới nhất trước.
2. Mỗi phần tử có ID ổn định và tên hành động rõ ràng.
3. Thông báo đồng bộ không nên chen vào liên tục làm gián đoạn người đang dùng TalkBack.
4. Nếu một ghi chú bị xóa khi nó đang có focus, hãy kiểm tra người dùng có được đưa đến một mục lân cận hợp lý hay không.

**WorkManager không trực tiếp quyết định thứ tự đọc của TalkBack**. Trách nhiệm sắp xếp và semantics nằm ở tầng UI; việc lưu dữ liệu và đồng bộ nằm ở repository/Room/worker.

## 11. Khi màn hình có dialog, thanh nổi hoặc nội dung điều kiện

Một màn hình Material 3 thường có **Scaffold**, **TopAppBar**, **FloatingActionButton**, **Snackbar**, **AlertDialog** hoặc bottom sheet. Những thành phần này có thể nằm trong những nhánh semantics khác nhau. Một thứ tự được đặt bên trong một nhóm **không nhất thiết** áp dụng cho mọi vùng nổi ở cấp ngoài.

### AlertDialog

Khi người dùng yêu cầu xóa ghi chú, một hộp thoại có thể hỏi xác nhận. Trong luồng hỗ trợ truy cập, người dùng cần nghe **tiêu đề hộp thoại → nội dung giải thích → các lựa chọn** và có thể đóng hộp thoại mà không kích hoạt hành động nguy hiểm ngoài ý muốn.

Với **AlertDialog** của Material 3, nên ưu tiên hành vi và semantics sẵn có, rồi kiểm tra trên TalkBack. Đừng tự đặt traversalIndex cực âm cho nút Xóa để đưa nó lên trước phần mô tả hoặc nút Hủy.

Khi hộp thoại đóng, kiểm tra focus trở về vị trí hợp lý, thường là mục đã mở hộp thoại hoặc một mục có liên quan. Nếu cần quản lý focus, phải xác định rõ **accessibility focus** và **input focus** trước khi dùng API yêu cầu focus.

### Snackbar và thông báo lưu

Một thông báo như **“Đã lưu ghi chú”** giúp người dùng biết sự kiện đã thành công. Có thể dùng Snackbar của Material 3 hoặc một vùng **liveRegion** phù hợp. Không đặt mọi phần tử thay đổi liên tục thành live region vì điều đó khiến TalkBack đọc chen vào quá nhiều.

### Giao diện điều kiện

Khi có lỗi mạng, màn hình có thể chuyển từ danh sách ghi chú sang vùng **“Không tải được dữ liệu”**. Sau khi UI đổi cấu trúc, hãy duyệt lại từ đầu để kiểm tra thứ tự mới. Với những thay đổi lớn, có thể cần quản lý thông báo hoặc nơi tập trung sự chú ý theo thiết kế, nhưng đừng áp đặt một hành vi focus mới chỉ dựa trên giả định.

## 12. Phân biệt isTraversalGroup, focusGroup và clearAndSetSemantics

Ba công cụ này giải quyết **ba vấn đề khác nhau**:

| API | Mục tiêu chính | Cẩn trọng |
| --- | --- | --- |
| **isTraversalGroup** | Nhóm các semantics node khi xác định thứ tự truy cập. | Không biến nhóm thành một hành động duy nhất và không phải cơ chế focus bàn phím. |
| **focusGroup()** | Hỗ trợ thứ tự/nhóm focus cho tương tác bằng bàn phím hoặc D-pad trong hệ thống focus Compose. | Không nên coi là cách trực tiếp thay thế traversal group của TalkBack. |
| **clearAndSetSemantics { ... }** | Thay thế hoặc xóa semantics được công bố bởi một nhánh theo cách có chủ đích. | Có thể làm biến mất nội dung và hành động của con khỏi dịch vụ hỗ trợ truy cập; cần kiểm thử thật kỹ. |

### Gộp semantics với mergeDescendants

Trong một cụm chỉ mang **một ý nghĩa**, có thể dùng:

~~~kotlin
Row(
    modifier = Modifier.semantics(mergeDescendants = true) {}
) {
    Text("Tiến độ")
    Text("80 phần trăm")
}
~~~

Mục tiêu là để người nghe có được một thông tin liên quan trong cùng điểm dừng. Đoạn này giả định đã import **Row**, **Text**, **Modifier** và **semantics**. Nếu bên trong Row có các nút con cần bấm riêng, gộp như vậy có thể không phù hợp.

### Dùng clearAndSetSemantics có chủ đích

Một biểu tượng hoàn toàn trang trí thường chỉ cần **contentDescription = null** ở Icon, thay vì xóa semantics của cả một phần lớn giao diện. Chỉ dùng **clearAndSetSemantics** khi thật sự muốn **thay thế semantics của nhánh**, đã hiểu những nội dung/hành động nào sẽ bị ẩn.

**Lỗi nghiêm trọng cần tránh:** xóa semantics của một vùng có TextField hay Button mà người dùng phải tiếp cận, rồi cho rằng TalkBack có thể hiểu chức năng chỉ từ hình ảnh.

## 13. Những lỗi thường gặp khi tổ chức thứ tự đọc

### Lỗi A — Dùng chỉ số traversal để “sửa tất cả”

Một màn hình có nhiều nhóm độc lập và thứ tự trực quan chưa rõ. Việc gắn các chỉ số âm/dương cho hàng chục node có thể tạm làm đúng một trường hợp nhưng sai trên màn hình khác. **Khắc phục:** thiết kế lại cấu trúc bố cục và grouping, chỉ dùng chỉ số cho điểm thực sự cần thiết.

### Lỗi B — Không đánh dấu tiêu đề

Người dùng phải vuốt qua từng mục để tìm phần “Danh sách ghi chú”, dù đó là tiêu đề rõ ràng trên màn hình. **Khắc phục:** dùng **heading()** với những tiêu đề có ý nghĩa, kiểm tra chế độ điều hướng theo heading.

### Lỗi C — Một thẻ ghi chú có quá nhiều điểm dừng

TalkBack lần lượt đọc tiêu đề, trạng thái, biểu tượng mũi tên rồi nút mở, dù tất cả chỉ phục vụ cùng một hành động. **Khắc phục:** biến toàn thẻ thành một mục có hành động mở và giữ văn bản hỗ trợ làm tên/trạng thái, chỉ giữ các hành động phụ độc lập khi cần.

### Lỗi D — Gộp cả ba nút Mở, Ghim, Xóa thành một

Người dùng chỉ có thể kích hoạt hành động chính hoặc không thể truy cập hành động phụ. **Khắc phục:** không gộp các control độc lập; thiết kế nhóm/điểm dừng rõ ràng hoặc custom actions với phương án kiểm thử thực tế.

### Lỗi E — Content description lặp hoặc thay thế nhãn không phù hợp

Một nút có Text “Tạo ghi chú” lại có contentDescription “Nút tạo ghi chú” hoặc icon trang trí cũng được đọc thành “Dấu cộng”. **Khắc phục:** ưu tiên semantics mặc định của Button có Text; chỉ thêm mô tả cho icon có ý nghĩa mà không có nhãn văn bản.

### Lỗi F — Điều hướng TalkBack khác thứ tự bàn phím

Chỉ kiểm tra vuốt phải với TalkBack và cho rằng điều hướng Tab/D-pad cũng đúng. **Khắc phục:** kiểm thử focus bàn phím riêng và dùng API focus phù hợp khi cần.

### Lỗi G — Chỉ kiểm tra trên bản thiết kế tĩnh

Danh sách từ Room được lọc, nhóm sắp xếp lại hoặc Snackbar xuất hiện khiến thứ tự thay đổi. **Khắc phục:** kiểm tra cả trạng thái loading, dữ liệu rỗng, lỗi, danh sách có nhiều phần tử và cập nhật động.

## 14. Bảng kiểm kiểm thử khả năng tiếp cận

Hãy dùng bảng sau khi phát triển một màn hình ghi chú:

| Điểm kiểm tra | Cách xác minh | Đạt khi |
| --- | --- | --- |
| Có bối cảnh rõ ràng | Vuốt từ đầu màn hình. | Nghe tên màn hình/tiêu đề trước nội dung chi tiết. |
| Thứ tự nhóm hợp lý | Vuốt phải qua từng nhóm. | Các mục cùng ngữ cảnh nằm gần nhau, không có bước nhảy khó hiểu. |
| Heading có ý nghĩa | Dùng cách duyệt theo heading của TalkBack. | Có thể tìm tiêu đề màn hình và các phần chính. |
| Nút có nhãn rõ | Đưa focus đến từng nút và nhấn đúp. | Biết hành động trước khi kích hoạt và hành động hoạt động đúng. |
| Thẻ ghi chú vừa đủ thông tin | Duyệt một ghi chú. | Nghe tên và trạng thái; không nghe nội dung trang trí vô ích. |
| Hành động phụ không bị ẩn | Duyệt nút Ghim, Xóa nếu có. | Mỗi thao tác cần thiết đều truy cập được. |
| Danh sách dài sử dụng được | Duyệt qua nhiều phần tử, cuộn tới cuối. | Không bị mắc kẹt; thứ tự theo danh sách đang hiển thị. |
| Thông báo trạng thái phù hợp | Lưu hoặc tạo ghi chú. | Có phản hồi vừa đủ, không bị đọc chen liên tục. |
| Dialog có thứ tự dễ hiểu | Mở và đóng dialog. | Có thể hiểu tiêu đề, lời nhắc, các lựa chọn và quay lại. |
| Tương tác bàn phím phù hợp | Dùng Tab/D-pad nếu ứng dụng hỗ trợ. | Focus bàn phím hoạt động độc lập với kết quả TalkBack. |
| Chữ lớn và màn hình khác kích thước | Tăng font scale, xoay màn hình. | Nội dung không bị che khuất và vẫn đọc đúng thứ tự. |

Không nên chỉ đánh dấu “Pass” khi một công cụ kiểm tra tự động không báo lỗi. Công cụ như Accessibility Scanner có thể giúp tìm một số vấn đề phổ biến, nhưng **thứ tự đọc và ý nghĩa lời thông báo phải được trải nghiệm trực tiếp bằng TalkBack**.

## 15. Bài tập thực hành

### Bài 1 — Xây dựng thứ tự đọc

Một màn hình có **tiêu đề Sổ tay**, **ô tìm kiếm**, **bộ lọc Đã ghim**, **danh sách 20 ghi chú** và **nút Tạo ghi chú**.

Hãy đề xuất thứ tự nghe theo từng nhóm. Giải thích vị trí hợp lý của ô tìm kiếm và bộ lọc, chọn những tiêu đề cần đánh dấu **heading()**, đồng thời nêu khi nào cần hoặc không cần **traversalIndex**.

### Bài 2 — Phân tích một thẻ ghi chú

Thẻ ghi chú có tiêu đề “Đặt lịch khám”, trạng thái “Chưa đồng bộ”, nút **Ghim** và nút **Xóa**. Hãy xác định phần nào nên được gộp để đọc một lần và phần nào phải giữ là hành động độc lập. Phân tích rủi ro nếu dùng **clearAndSetSemantics { contentDescription = "Ghi chú" }** cho cả thẻ.

### Bài 3 — Phân biệt nhóm traversal và focus bàn phím

Một lập trình viên thêm **focusGroup()** vào vùng nút nhưng TalkBack vẫn đọc sai thứ tự. Hãy giải thích vì sao thay đổi này có thể không giải quyết vấn đề và hai bước kiểm tra semantics nào nên thực hiện trước khi dùng **isTraversalGroup** và **traversalIndex**.

### Bài 4 — Kiểm thử trên thiết bị

Chạy ví dụ ở mục 8 với TalkBack. Ghi bảng thứ tự thực tế khi (a) giữ nguyên chỉ số, (b) xóa toàn bộ traversalIndex nhưng vẫn giữ bố cục, (c) thêm một ghi chú mới. Nêu rõ trường hợp nào cần chỉnh thủ công và lý do.

### Bài 5 — Dữ liệu cập nhật từ Room

Ứng dụng hiển thị danh sách mới nhất trước; khi WorkManager đồng bộ xong, Room phát danh sách mới với một ghi chú được thêm vào đầu. Bạn sẽ dùng **key** của LazyColumn, cập nhật UI state từ ViewModel/Flow và kiểm tra TalkBack ra sao để tránh nhầm tên ghi chú hoặc mất vị trí đang duyệt?

### Gợi ý tự đối chiếu

- **Bài 1:** ưu tiên tiêu đề, vùng tìm kiếm/bộ lọc, tiêu đề danh sách, các mục ghi chú và hành động tạo phù hợp với bố cục. Dùng heading cho phần có vai trò tiêu đề; nếu thứ tự tự nhiên đúng, không cần traversalIndex.
- **Bài 2:** có thể gộp tiêu đề và trạng thái thành nội dung của thẻ có hành động mở. Giữ nút Ghim và Xóa có thể truy cập độc lập; clearAndSetSemantics cả thẻ có thể xóa thông tin và hành động cần thiết khỏi cây semantics.
- **Bài 3:** focusGroup phục vụ hệ thống focus bàn phím/D-pad, không thay thế thứ tự TalkBack. Trước tiên kiểm tra node nào thật sự có trong cây semantics và các nhóm đã được đánh dấu ở đâu, sau đó mới kiểm tra chỉ số trong cùng ngữ cảnh nhóm.
- **Bài 4:** không có bộ chỉ số hay số lượng lần vuốt cố định cho mọi phiên bản TalkBack. Nếu bỏ chỉ số mà thứ tự vẫn đúng, ưu tiên mã ít cấu hình hơn; chỉ giữ chỉ số khi có sai lệch được tái hiện và giải thích được.
- **Bài 5:** dùng ID ghi chú ổn định làm key, giữ danh sách sắp xếp rõ ràng tại tầng dữ liệu/ViewModel, rồi thử với TalkBack đang focus ở một mục trước khi dữ liệu thay đổi. Nếu focus nhảy khó hiểu, cần xem lại cách cập nhật danh sách và trải nghiệm thông báo.

## 16. Ghi nhớ

**Thứ tự đọc tốt là thứ tự giúp người dùng hiểu nội dung và thao tác, không đơn thuần là thứ tự số trong một thuộc tính.** Trong Jetpack Compose, hãy bắt đầu bằng bố cục và nội dung có nghĩa, dùng **heading()**, nhãn hành động và semantics mặc định của Material 3. Chỉ dùng **isTraversalGroup/traversalIndex** khi có vấn đề thực sự với thứ tự mặc định và đã kiểm thử trên thiết bị.

Khi ứng dụng Android tổ chức dữ liệu qua **ViewModel/Flow**, lưu bền vững bằng **Room**, đồng bộ ngoại tuyến bằng **WorkManager**, màn hình có thể thay đổi liên tục. Kiểm thử TalkBack cần bao phủ cả trạng thái tĩnh, nội dung cuộn, các thao tác độc lập và cập nhật dữ liệu. Trước khi đo hiệu năng và phát hành qua Google Play, hãy coi việc **nghe được đúng thứ tự, hiểu đúng ý nghĩa và kích hoạt được hành động** là một tiêu chí chất lượng quan trọng ngang với việc giao diện hiển thị chính xác.
