# Sắp xếp nội dung ghi chú bằng Row, Column và Box theo giới hạn bố cục

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, một thẻ ghi chú có thể chứa biểu tượng, tiêu đề, đoạn trích, thời điểm cập nhật và dấu ghim. Trên điện thoại hẹp, nếu đặt các thành phần cạnh nhau mà không kiểm soát kích thước, tiêu đề dễ đẩy thời gian ra ngoài màn hình. Trên máy tính bảng hoặc cửa sổ rộng, xếp mọi thứ thành một cột lại lãng phí không gian.

Bài học thuộc chương **Nền tảng Compose** này giải thích cách dùng `Row`, `Column`, `Box` cùng **layout constraints** (giới hạn bố cục) để giao diện ghi chú tự thích ứng với vùng chứa. Mặc dù ứng dụng sau này có thể nhận danh sách ghi chú từ ViewModel/StateFlow và Room, phần bố cục cần dựa vào **diện tích thực sự được cha cấp cho từng Composable**, không dựa vào dữ liệu được tải từ đâu.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn sẽ:

1. Phân biệt ba cách bố trí: `Row` theo chiều ngang, `Column` theo chiều dọc và `Box` xếp chồng hoặc căn vị trí phần tử.
2. Hiểu nguyên tắc **cha truyền constraints → con chọn kích thước → cha đặt con** trong Compose.
3. Phân chia chiều rộng trong `Row` bằng `Modifier.weight`, kiểm soát văn bản dài bằng `maxLines` và `TextOverflow.Ellipsis`.
4. Dùng `BoxWithConstraints` để chuyển bố cục thẻ ghi chú khi vùng chứa thay đổi.
5. Nhận biết và xử lý các lỗi thường gặp: phần tử tràn chiều ngang, chồng lên nhau, cuộn lồng nhau và dùng `weight` trong không gian không bị giới hạn.

Để thử mã Kotlin, cần một dự án Android có Jetpack Compose, Compose Foundation và Material 3 được cấu hình phù hợp. Các ví dụ dưới đây dùng `dp` (density-independent pixel) để biểu thị kích thước giao diện; giá trị `320.dp` dùng trong quyết định bố cục **không phải** 320 pixel vật lý.

## 2. `Row`, `Column`, `Box`: mỗi loại giải quyết điều gì?

| Composable | Cách sắp xếp mặc định | Trường hợp dùng trong thẻ ghi chú | Thuộc tính cần nhớ |
| --- | --- | --- | --- |
| `Row` | Các con nối tiếp **trái sang phải** theo trục ngang (có xét hướng bố cục RTL). | Biểu tượng bên trái, nội dung ở giữa, thời gian bên phải. | `horizontalArrangement`, `verticalAlignment`, `Modifier.weight`. |
| `Column` | Các con nối tiếp **trên xuống dưới**. | Tiêu đề ở trên, đoạn trích bên dưới, hàng thông tin phụ cuối cùng. | `verticalArrangement`, `horizontalAlignment`, `Modifier.weight` trong chiều cao hữu hạn. |
| `Box` | Các con được **xếp trong cùng vùng**, có thể chồng nhau. | Biểu tượng chữ ở giữa nền tròn, dấu ghim ở góc trên. | `contentAlignment`, `Modifier.align`, thứ tự vẽ các con. |

Ví dụ sơ đồ một thẻ ghi chú:

```text
Card
└── Column (xếp các khối từ trên xuống)
    ├── Row (một hàng nội dung)
    │   ├── Box (biểu tượng 44.dp, căn giữa chữ N)
    │   ├── Column (tiêu đề + đoạn trích, chiếm phần rộng còn lại)
    │   └── Text (thời gian, chỉ hiện cùng hàng khi đủ rộng)
    └── Row (siêu dữ liệu, dùng khi vùng chứa hẹp hoặc ghi chú được ghim)
```

Các container này có thể lồng nhau. Không cần cố dùng một container duy nhất để giải quyết mọi vị trí: **`Row` quyết định thứ tự ngang, `Column` quyết định thứ tự dọc, còn `Box` giải quyết căn chỉnh và xếp lớp trong một vùng**.

## 3. Compose đo kích thước theo giới hạn bố cục

Khác với cách nghĩ “đặt chiều rộng rồi vẽ”, Compose sử dụng **constraints** do parent truyền xuống khi đo. Một tập constraints thông thường có bốn giá trị:

```text
Constraints(
    minWidth, maxWidth,
    minHeight, maxHeight
)
```

Theo nguyên tắc bố cục thông thường, con được đo trong khoảng giới hạn được phép, trả về kích thước đã chọn, rồi parent quyết định nơi đặt con. Những modifier như `padding`, `size`, `fillMaxWidth`, `widthIn` và `weight` tác động đến việc đo hoặc phân bổ không gian.

Ví dụ: một `Card` rộng **360.dp**, có padding **16.dp** ở hai cạnh. Vùng dành cho nội dung bên trong còn khoảng **328.dp** (nếu không có modifier/ràng buộc khác). Nếu một `Row` phải dành 44.dp cho biểu tượng và 12.dp khoảng cách, phần còn lại để chia cho chữ và thông tin phụ đã nhỏ hơn 328.dp. Những con số này **chỉ để minh họa**; kết quả thực tế còn phụ thuộc constraints từ tổ tiên và thứ tự modifier.

```text
Card rộng 360.dp
└── padding ngang 16.dp + 16.dp
    └── vùng nội dung tối đa khoảng 328.dp
        └── Row
            ├── Box biểu tượng: 44.dp
            ├── khoảng cách: 12.dp
            └── nội dung còn lại: phụ thuộc các con khác trong Row
```

### 3.1. Các modifier ảnh hưởng đến kích thước

| Modifier | Ý nghĩa thực tế |
| --- | --- |
| `Modifier.fillMaxWidth()` | Yêu cầu chiếm chiều rộng tối đa mà parent **đang cho phép**; không phải toàn bộ chiều rộng màn hình trong mọi ngữ cảnh. |
| `Modifier.size(44.dp)` | Đề nghị kích thước 44.dp theo cả hai trục, **vẫn chịu constraints** phù hợp của parent. |
| `Modifier.widthIn(min = ..., max = ...)` | Đặt khoảng kích thước mong muốn theo chiều ngang, trong tương quan với constraints đang có. |
| `Modifier.padding(16.dp)` | Dành khoảng trống quanh phần nội dung, làm thay đổi không gian còn lại để đo con; thứ tự với `background` có thể đổi vùng được tô nền. |
| `Modifier.weight(1f)` trong `Row` | Phân bổ phần chiều rộng còn lại cho con có trọng số; `weight` chỉ có hiệu lực trong scope phù hợp (`RowScope`). |
| `Modifier.weight(1f)` trong `Column` | Phân bổ phần **chiều cao còn lại** khi parent cung cấp chiều cao hữu hạn. |
| `Modifier.requiredSize(...)` | Ép kích thước yêu cầu theo cơ chế đo đặc biệt, có thể vượt constraints mà container bên ngoài mong đợi; không dùng tùy tiện để xử lý tràn bố cục. |

**Giới hạn quan trọng:** một `Row` không thể cấp thêm chiều rộng vượt quá constraints từ cha chỉ vì nội dung dài. Khi không gian thiếu, cần co giãn phần tử, xuống dòng, cắt bớt chữ hoặc **đổi cấu trúc bố cục**.

## 4. Dùng `Row` để chia chiều rộng có chủ đích

Giả sử một ghi chú có tiêu đề dài và cần đặt thời gian cập nhật ở cuối hàng. Cách viết sau dễ gây lỗi bố cục:

```kotlin
Row(Modifier.fillMaxWidth()) {
    Text(
        text = "Kế hoạch đồng bộ ghi chú khi mất mạng",
        modifier = Modifier.fillMaxWidth()
    )
    Text("18:45")
}
```

Văn bản đầu tiên cố chiếm toàn bộ chiều rộng trong `Row`; văn bản thời gian có thể bị đo không đúng vùng còn lại hoặc không được hiển thị như mong muốn. `fillMaxWidth()` trên một con trong hàng **không có nghĩa chia sẻ công bằng** với con kế tiếp.

Giải pháp thường dùng là cho thành phần chữ dài **chiếm phần còn lại** bằng `weight`:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
fun NoteHeadline() {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(
            text = "Kế hoạch đồng bộ ghi chú khi mất mạng",
            modifier = Modifier.weight(1f),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
        Text(text = "18:45", maxLines = 1)
    }
}
```

Trong `Row`, Compose phân bổ không gian cho các con **không có trọng số** và chia **phần chiều rộng còn lại** cho các con có `weight`. Con mang `weight(1f)` nhận vùng thích hợp để tiêu đề không đẩy thời gian sang ngoài. `maxLines = 1` cùng `Ellipsis` giúp tiêu đề dài được rút gọn bằng dấu ba chấm khi không đủ chỗ. Nếu yêu cầu đọc đầy đủ tiêu đề, có thể cho phép hai dòng hoặc chuyển thời gian xuống dòng riêng ở không gian hẹp.

`Modifier.weight(1f)` mặc định dùng `fill = true` để con chiếm phần kích thước được phân bổ. `weight(2f)` và `weight(1f)` cho hai con có trọng số có thể chia phần không gian tương ứng 2:1, **sau khi** trừ vùng cần cho các con không có trọng số và khoảng cách. Không đặt trọng số để đạt tỉ lệ “toàn màn hình” nếu Row chỉ chiếm một phần màn hình.

`weight` ở ví dụ này là **hàm mở rộng trong `RowScope`**, nên sử dụng được tại vị trí con trực tiếp bên trong khối `Row { ... }`; không cần import một hàm `weight` cấp package riêng. Trong `Column` có `ColumnScope.weight` tương ứng nhưng chia theo **chiều cao**.

## 5. Dùng `Column` để đặt tiêu đề, nội dung và metadata

Trong thẻ ghi chú, phần chữ thường cần xếp theo chiều dọc:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
fun NoteTextBlock(title: String, excerpt: String) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
        Text(
            text = excerpt,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
    }
}
```

`Column` đặt title và excerpt nối tiếp nhau, giữ khoảng cách đều 4.dp. Nếu `Column` này nằm trong một `Row` cạnh biểu tượng và thời gian, hãy gắn **`Modifier.weight(1f)` vào chính `Column` trong Row** để giới hạn chiều rộng nội dung, thay vì để văn bản tự yêu cầu chiều rộng lớn.

Các tham số căn chỉnh thường gặp:

- `Column(horizontalAlignment = Alignment.Start)` căn các con theo cạnh bắt đầu của trục ngang; với văn bản đa ngôn ngữ, `Start` tuân theo hướng bố cục.
- `Column(verticalArrangement = Arrangement.spacedBy(8.dp))` tạo khoảng cách đều giữa các phần tử.
- `Column(Modifier.fillMaxWidth())` dùng khi muốn khối nội dung trải hết chiều ngang mà parent cho phép; bên trong vẫn có thể đặt các phần tử có kích thước riêng.

### 5.1. Không dùng `weight` dọc tùy tiện trong vùng cuộn

`Modifier.weight` trong `Column` có ý nghĩa chia **chiều cao còn lại** khi chiều cao đó hữu hạn. Một `Column` đang `verticalScroll(...)` có thể cấp cho con không gian chiều dọc **không bị giới hạn**, vì nội dung được phép cao hơn viewport. Trong tình huống ấy, `weight` không thể hiểu “phần chiều cao còn lại của màn hình” một cách mặc định.

Với danh sách nhiều ghi chú, ưu tiên **`LazyColumn`** (tạo item khi cần), không đặt một `LazyColumn` cuộn dọc vào một `Column.verticalScroll()` không giới hạn chiều cao. Nếu chỉ có một biểu mẫu ngắn, `Column` kết hợp `verticalScroll` có thể phù hợp; hãy xác định ranh giới cuộn rõ ràng.

## 6. Dùng `Box` để căn giữa và xếp lớp

`Box` hữu ích khi bạn cần một vùng có nền và một hoặc nhiều phần tử nằm bên trong. Ví dụ, tạo huy hiệu ghi chú bằng chữ cái đầu ở giữa và biểu tượng ghim ở góc trên phải:

```kotlin
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp

@Composable
fun NoteBadge(isPinned: Boolean) {
    Box(
        modifier = Modifier
            .size(52.dp)
            .clip(CircleShape)
            .background(MaterialTheme.colorScheme.secondaryContainer),
        contentAlignment = Alignment.Center
    ) {
        Text("N", style = MaterialTheme.typography.titleLarge)

        if (isPinned) {
            Text(
                text = "★",
                modifier = Modifier.align(Alignment.TopEnd),
                color = MaterialTheme.colorScheme.primary
            )
        }
    }
}
```

`contentAlignment = Alignment.Center` căn các con theo giữa Box trừ khi từng con dùng `Modifier.align(...)` để thay đổi vị trí. `Box` thường cho phép các con **chồng lên nhau**; phần tử khai báo sau thường được vẽ phía trên phần tử trước nếu không có `zIndex` khác.

Điểm cần nhớ: một nhãn đặt `Alignment.TopEnd` **không tự dành khoảng trống** cho nội dung khác. Nếu nhãn dài, nó có thể che chữ phía dưới; phải tăng padding, thay đổi thiết kế hoặc đưa nhãn thành hàng riêng. `Box` rất tiện cho huy hiệu ngắn, ảnh đại diện, overlay trạng thái; dùng `Row`/`Column` khi cần nội dung **đẩy nhau** theo trục để tránh chồng lấp.

## 7. `BoxWithConstraints`: đổi bố cục theo vùng chứa thực tế

Ngay cả trên cùng một điện thoại, một thẻ ghi chú có thể được đặt trong màn hình toàn chiều rộng, một khung ở chế độ chia đôi màn hình hoặc một pane hẹp trên máy tính bảng. Kiểm tra chiều rộng **toàn màn hình** có thể đưa ra quyết định sai cho thẻ nằm trong một vùng hẹp.

`BoxWithConstraints` cung cấp `maxWidth` và `maxHeight` của vùng constraints tại chính nơi nó được đo, tính theo `Dp`. Nhờ vậy, ta có thể bố trí **thời gian ở cùng hàng với tiêu đề khi đủ rộng**, hoặc **đưa xuống hàng phụ khi hẹp**.

```kotlin
BoxWithConstraints(modifier = Modifier.fillMaxWidth()) {
    val compact = maxWidth < 320.dp

    if (compact) {
        // Cách trình bày gọn: ít nội dung trên cùng một hàng.
    } else {
        // Cách trình bày rộng: đủ chỗ cho metadata ở cạnh phải.
    }
}
```

`320.dp` là **ngưỡng minh họa**, không phải quy tắc chính thức của Compose. Ngưỡng tốt phụ thuộc chiều rộng biểu tượng, khoảng cách, kích cỡ font, ngôn ngữ, nội dung và khả năng dùng cỡ chữ lớn trong Accessibility. Khi dùng `BoxWithConstraints(Modifier.fillMaxWidth().padding(16.dp))`, `maxWidth` phản ánh vùng đo dành cho nội dung sau các modifier có ảnh hưởng đến constraints, **không nhất thiết bằng chiều rộng thiết bị**.

Một nhánh adaptive tốt nên thay đổi **cấu trúc sắp xếp** (đưa metadata xuống dưới) thay vì cố giảm font đến mức khó đọc. Đừng tạo vòng lặp thay đổi kích thước dựa vào chính kết quả đo chưa ổn định; chọn vài ngưỡng dựa trên vùng chứa rồi thử với nhiều kích cỡ.

## 8. Ví dụ hoàn chỉnh: danh sách thẻ ghi chú thích ứng

Ví dụ sau sử dụng `LazyColumn` cho nhiều ghi chú, `Row` đặt biểu tượng và khối chữ, `Column` cho các dòng nội dung, `Box` căn biểu tượng và `BoxWithConstraints` để chọn vị trí thời gian. Đoạn mã dùng model `NoteUi` có sẵn, vì vậy có thể xem kết quả bố cục mà không cần cấu hình Room hoặc backend.

```kotlin
package com.example.notes.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

data class NoteUi(
    val id: Long,
    val title: String,
    val excerpt: String,
    val updatedAt: String,
    val isPinned: Boolean
)

@Composable
fun NotesScreen(
    notes: List<NoteUi>,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        items(items = notes, key = { it.id }) { note ->
            NoteCard(note = note)
        }
    }
}

@Composable
fun NoteCard(note: NoteUi, modifier: Modifier = Modifier) {
    Card(modifier = modifier.fillMaxWidth()) {
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
        ) {
            // Đây là chiều rộng CỦA vùng chứa nội dung, không phải màn hình.
            val compact = maxWidth < 320.dp

            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.Top
                ) {
                    Box(
                        modifier = Modifier
                            .size(44.dp)
                            .clip(CircleShape)
                            .background(MaterialTheme.colorScheme.secondaryContainer),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = note.title.take(1).uppercase().ifEmpty { "N" },
                            style = MaterialTheme.typography.titleMedium
                        )
                    }

                    // Trọng số phải đặt vào Column bên trong Row này.
                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = note.title,
                            style = MaterialTheme.typography.titleMedium,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            text = note.excerpt,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    if (!compact) {
                        Text(
                            text = note.updatedAt,
                            style = MaterialTheme.typography.labelSmall,
                            maxLines = 1
                        )
                    }
                }

                if (compact || note.isPinned) {
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        if (compact) {
                            Text(
                                text = "Sửa: ${note.updatedAt}",
                                style = MaterialTheme.typography.labelSmall
                            )
                        }
                        if (note.isPinned) {
                            Text(
                                text = "Đã ghim",
                                color = MaterialTheme.colorScheme.primary,
                                style = MaterialTheme.typography.labelSmall
                            )
                        }
                    }
                }
            }
        }
    }
}
```

Bạn có thể gọi `NotesScreen` với dữ liệu giả để quan sát:

```kotlin
val sampleNotes = listOf(
    NoteUi(
        id = 1,
        title = "Kế hoạch đồng bộ khi thiết bị mất mạng",
        excerpt = "Lưu ghi chú vào Room, rồi đồng bộ bằng WorkManager khi có mạng.",
        updatedAt = "18:45",
        isPinned = true
    ),
    NoteUi(
        id = 2,
        title = "Họp nhóm",
        excerpt = "Chuẩn bị câu hỏi về luồng dữ liệu qua ViewModel.",
        updatedAt = "09:20",
        isPinned = false
    )
)

// Trong setContent { MaterialTheme { ... } } của Activity:
NotesScreen(notes = sampleNotes)
```

**Lưu ý về đoạn gọi:** `NotesScreen(...)` phải được gọi trong ngữ cảnh `@Composable`, chẳng hạn nội dung `setContent { MaterialTheme { NotesScreen(sampleNotes) } }`. Phần tạo `sampleNotes` có thể đặt trước lời gọi `setContent` hoặc trong một nguồn dữ liệu phù hợp. Nếu dự án lấy dữ liệu từ `ViewModel` (`StateFlow`) và Room, hãy chuyển sang `NoteUi` trước khi truyền vào UI; không để việc đo `Row`/`Column` tự khởi chạy truy vấn database.

### 8.1. Vì sao bố cục này chịu được tiêu đề dài?

1. `Card` lấy chiều rộng mà `LazyColumn` cấp, đã trừ padding của danh sách.
2. `BoxWithConstraints` đọc chiều rộng **sau padding của chính thẻ**.
3. `Row` dành 44.dp cho biểu tượng, khoảng cách và nếu đủ rộng thì thêm chỗ cho thời gian.
4. `Column(Modifier.weight(1f))` nhận phần chiều rộng còn lại để tiêu đề/đoạn trích có giới hạn đo phù hợp.
5. `Text(maxLines = 2, overflow = Ellipsis)` không buộc thẻ rộng theo chuỗi văn bản rất dài.
6. Ở vùng hẹp (`maxWidth < 320.dp`), thời gian không chiếm ngang trong `Row` chính mà chuyển xuống `Row` metadata phía dưới.

Ở vùng rất hẹp hoặc khi người dùng tăng cỡ chữ hệ thống, ngay cả dòng metadata cũng có thể không đủ chỗ. Lúc đó bạn có thể để metadata trong `Column`, cho phép xuống dòng hoặc thiết kế ngắn gọn hơn. **Responsive layout cần kiểm tra bằng giao diện thật**, không thể chỉ dựa vào ngưỡng `320.dp`.

### 8.2. Phân biệt dữ liệu và trách nhiệm bố cục

Trong kiến trúc Android rộng hơn, ViewModel thường tạo `UiState` từ repository hoặc luồng dữ liệu Room rồi màn hình Compose nhận danh sách `NoteUi`. Khi `StateFlow` phát giá trị mới, Compose có thể recompose và đo lại khi kích thước/nội dung cần thay đổi. Điều này **không làm thay đổi trách nhiệm**: ViewModel quản lý trạng thái, còn `Row`/`Column`/`Box` và constraints quyết định cách trình bày. Với danh sách lớn, cung cấp key ổn định như `note.id` cho `LazyColumn` giúp Compose gắn item với đúng danh tính khi dữ liệu cập nhật.

## 9. Những lỗi bố cục thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Thời gian biến mất khi tiêu đề dài. | `Text` đầu tiên trong `Row` dùng `fillMaxWidth()` hoặc không có giới hạn hợp lý. | Đặt `weight(1f)` cho khối chữ, giới hạn số dòng hoặc đưa thời gian xuống dưới. |
| Các dòng của thẻ không căn nhau. | `Row`/`Column` chưa có khoảng cách và alignment thống nhất. | Dùng `Arrangement.spacedBy(...)`, `Alignment.Top`, `Alignment.Start` theo nhu cầu. |
| Nội dung ghi đè lên dấu ghim. | Con trong `Box` xếp chồng nhưng không dự trù chỗ trống. | Dùng overlay ngắn hoặc đặt nhãn vào một `Row` riêng. |
| Dùng `fillMaxWidth()` nhưng không trải hết màn hình. | Parent chỉ cấp một phần chiều rộng, ví dụ trong pane hoặc sau padding. | Đọc constraints của container, không giả định kích thước màn hình. |
| Ghi chú bị bóp nhỏ quá mức khi cỡ chữ lớn. | Cố giữ mọi metadata trên một hàng hoặc dùng chiều rộng cố định cho văn bản. | Cho văn bản nhiều dòng, chuyển metadata xuống dưới, thử font scale lớn. |
| `weight` dọc không đẩy nội dung về cuối màn hình khi ở vùng cuộn. | Chiều cao bên trong scroll container có thể không bị giới hạn. | Chỉ dùng `weight` theo chiều cao trong parent hữu hạn; với danh sách dùng `LazyColumn`. |
| Lỗi liên quan đến chiều cao vô hạn khi cuộn. | Lồng một container cuộn dọc trong container cuộn dọc không cấp giới hạn chiều cao. | Chỉ giữ một vùng cuộn chính; đưa header/footer thành item của `LazyColumn` nếu phù hợp. |
| UI khác nhau giữa emulator và thiết bị. | Kích cỡ cửa sổ, mật độ, font scale, RTL hoặc vùng chứa khác nhau. | Kiểm tra bằng các cấu hình thật; dùng dp và constraints, tránh tính theo pixel cứng. |

Để quan sát việc đo và vị trí thực tế, dùng **Layout Inspector** của Android Studio khi cần tìm phần tử nào đang chiếm chỗ. Thử cả hướng dọc/ngang, chia đôi màn hình, văn bản dài, ngôn ngữ dài và tăng font scale. Việc đổi kích thước cửa sổ có thể làm `BoxWithConstraints` chọn nhánh khác mà không cần dùng kích thước màn hình toàn cục.

## 10. Thực hành và tự đối chiếu

**Bối cảnh:** Bạn đang xây dựng màn hình **Danh sách ghi chú** bằng Compose. Mỗi thẻ có một biểu tượng tròn 44.dp, tiêu đề có thể dài, đoạn trích tối đa hai dòng, thời điểm cập nhật và dấu ghim nếu được ghim. Giao diện phải dùng được trong một pane hẹp lẫn màn hình rộng. Dữ liệu có thể đến từ ViewModel/StateFlow, còn Room/WorkManager xử lý lưu và đồng bộ ở lớp khác.

**Yêu cầu:**

1. Vẽ cây Composable dùng `Card`, `Row`, `Column`, `Box` để hiển thị các thành phần. Chỉ ra phần tử nào cần `Modifier.weight(1f)` và vì sao.
2. Giả sử vùng nội dung của `Row` có chiều rộng tối đa **328.dp**, biểu tượng 44.dp và khoảng cách 12.dp. Nếu chưa có phần tử khác, còn tối đa bao nhiêu dp để phân bổ cho văn bản? Nêu vì sao kết quả thực tế có thể ít hơn khi thêm thời gian ở cùng hàng.
3. Sửa layout để tiêu đề dài không đẩy thời gian ra ngoài. Giới hạn tiêu đề hai dòng nhưng vẫn cho phép người dùng mở ghi chú để đọc đầy đủ.
4. Dùng `BoxWithConstraints` để chuyển thời gian xuống dưới khi chiều rộng nội dung **nhỏ hơn 320.dp**. Giải thích vì sao dùng `maxWidth` của thẻ thay vì kích cỡ toàn màn hình.
5. Kiểm thử ở ít nhất hai độ rộng vùng chứa, cỡ chữ lớn và một ghi chú có tiêu đề dài. Ghi nhận trường hợp nào bị cắt chữ/chồng lấp và đề xuất cách điều chỉnh.

### Gợi ý tự đối chiếu

| Câu hỏi | Hướng trả lời |
| --- | --- |
| Container chính | Một `Column` chứa `Row` chính và hàng metadata; `Box` có thể căn giữa biểu tượng hoặc xếp dấu ghim. |
| Thành phần nhận chiều rộng còn lại | `Column(Modifier.weight(1f))` đặt **trực tiếp trong `Row`**, chứa tiêu đề và đoạn trích. |
| Phép tính ban đầu | **328 − 44 − 12 = 272.dp** trước khi trừ các nội dung/khoảng cách khác. |
| Tiêu đề dài | `maxLines = 2`, `TextOverflow.Ellipsis`, cho phép mở ghi chú xem toàn văn. |
| Rẽ nhánh layout | `compact = maxWidth < 320.dp`; nhánh compact đưa thời gian xuống dưới, nhánh rộng giữ thời gian bên phải. |
| Kiểm tra thực tế | Không tràn/chồng lấp, nội dung chính vẫn đọc được, layout đổi theo **vùng chứa** và hỗ trợ cỡ chữ lớn. |

**Điều cần nhớ:** `Row` chia không gian ngang, `Column` xếp nội dung dọc, `Box` căn chỉnh hoặc xếp lớp. Mọi lựa chọn đều chịu **constraints do parent truyền xuống**. Khi kết hợp `weight`, giới hạn số dòng và `BoxWithConstraints`, bạn có thể sắp xếp ghi chú thích ứng với vùng chứa mà vẫn giữ UI tách biệt với luồng dữ liệu ViewModel, Room và các tác vụ WorkManager.
