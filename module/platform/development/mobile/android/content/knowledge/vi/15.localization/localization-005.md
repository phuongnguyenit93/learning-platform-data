# Xử lý văn bản ghi chú trộn nhiều hướng chữ

> **Chương:** Bản địa hóa  
> **Phạm vi:** Ứng dụng Android xây dựng bằng Kotlin và Jetpack Compose, có màn hình tạo/đọc ghi chú, ViewModel và dữ liệu lưu bằng Room. Nội dung do người dùng nhập có thể xen tiếng Việt, tiếng Anh, tiếng Ả Rập, tiếng Do Thái, số, dấu câu, URL và địa chỉ email. Bài này giúp hiển thị, chỉnh sửa và lưu nguyên vẹn nội dung đó trong giao diện trái sang phải (LTR) hoặc phải sang trái (RTL).

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa **thứ tự ký tự trong dữ liệu** và **thứ tự hiển thị theo quy tắc hai chiều** (*bidirectional text*, BiDi).
2. Phân biệt hướng bố cục ứng dụng (**LayoutDirection**) với hướng cơ sở của đoạn văn (**TextDirection**) và căn lề (**TextAlign**).
3. Dùng **TextDirection.Content** trong **Text** và **OutlinedTextField** để nội dung ghi chú có thể tự xác định hướng đọc theo ký tự mạnh đầu tiên.
4. Nhận diện tình huống **văn bản động được chèn vào câu cố định** làm dấu câu hoặc thông tin xung quanh hiển thị khó hiểu; biết khi nào cần bọc ngữ cảnh bằng **BidiFormatter**.
5. Lưu nguyên văn Unicode vào Room, khôi phục qua ViewModel/Flow mà không đảo chuỗi hay chèn ký tự điều khiển để “sửa” dữ liệu.
6. Tạo một ma trận kiểm thử với ghi chú tiếng Việt–Ả Rập–Do Thái, URL, số, dấu ngoặc, ngắt dòng và TalkBack trên thiết bị.

**Tình huống xuyên suốt:** Người dùng tạo một ghi chú:

~~~text
Lịch họp với فريق العمل lúc 14:30.
ملاحظة: gửi tài liệu tới team@example.com
קישור: https://example.com/notes?id=42
~~~

Một màn hình chỉ được thiết kế cho văn bản LTR có thể làm dấu hai chấm, dấu ngoặc hoặc URL trông lệch vị trí khi gặp các đoạn RTL. Nhiệm vụ của ứng dụng không phải đảo ký tự cho “đúng mắt”, mà là cung cấp hướng văn bản, ngữ cảnh hiển thị và khả năng biên tập phù hợp để hệ thống dàn chữ Unicode xử lý.

## 2. Vì sao một ghi chú có thể chứa nhiều hướng chữ?

Các hệ chữ viết như Latin được đọc chủ yếu từ **trái sang phải (LTR)**; chữ Ả Rập và chữ Do Thái chủ yếu từ **phải sang trái (RTL)**. Trong cùng một dòng có thể có cả hai loại, ví dụ một câu tiếng Ả Rập chứa tên thương hiệu tiếng Anh hoặc một câu tiếng Việt chứa địa chỉ viết bằng chữ Ả Rập.

**Unicode Bidirectional Algorithm** (thuật toán hai chiều của Unicode, thường gọi tắt là UBA) quy định cách xác định thứ tự **hiển thị** các ký tự khi chúng có hướng đọc khác nhau. Thuật toán xét những yếu tố như ký tự mạnh LTR/RTL, chữ số, dấu câu, ký tự trung tính và ngữ cảnh đoạn văn.

Điều này dẫn đến một phân biệt nền tảng:

| Khái niệm | Ý nghĩa | Ví dụ trong ghi chú |
| --- | --- | --- |
| **Thứ tự logic** | Trình tự mã Unicode được lưu trong **String**, cơ sở dữ liệu và JSON. | Chuỗi người dùng gõ được giữ nguyên khi lưu vào Room. |
| **Thứ tự trực quan** | Vị trí ký tự xuất hiện khi hệ thống định hình chữ và sắp xếp theo quy tắc BiDi. | Một cụm RTL được hiển thị theo chiều đọc của chính nó trong dòng có tiếng Việt. |
| **Hướng cơ sở của đoạn** | Hướng dùng làm ngữ cảnh để sắp xếp các đoạn và dấu câu trung tính. | Đoạn mở đầu bằng tiếng Ả Rập thường có hướng cơ sở RTL. |
| **Hướng bố cục UI** | Hướng bắt đầu/kết thúc của vùng giao diện, ảnh hưởng các thành phần như Row và padding theo start/end. | Giao diện tiếng Ả Rập có thể bố trí các thành phần từ mép phải. |

### Ví dụ quan trọng: thứ tự dữ liệu không bị đảo

Giả sử người dùng nhập:

~~~text
Gửi báo cáo cho أحمد trước 09:00.
~~~

Khi lưu trữ, ứng dụng phải giữ đúng chuỗi ký tự được nhập. Bộ máy hiển thị của Android/Compose xử lý cách đặt cụm **أحمد** vào dòng. **Không** dùng **reversed()**, tự đảo chữ Ả Rập hoặc tự sắp xếp lại ký tự trước khi ghi vào Room. Làm như vậy sẽ phá hỏng nội dung, khiến sao chép/dán, tìm kiếm và đồng bộ dữ liệu sai.

### Ký tự mạnh và ký tự trung tính

- Chữ Latin trong **Android**, **Kotlin**, **example.com** thường mang hướng mạnh LTR.
- Chữ Ả Rập trong **مرحبا** hoặc Do Thái trong **שלום** thường mang hướng mạnh RTL.
- Khoảng trắng, dấu ngoặc, dấu gạch nối, dấu hai chấm và nhiều ký tự dấu câu có hướng được giải quyết theo **ngữ cảnh**.
- Chữ số và dấu phân cách trong **14:30**, **2026/12/15**, **+84 90...** chịu các quy tắc BiDi riêng; không nên suy luận rằng cả chuỗi số luôn đổi thứ tự khi nằm trong đoạn RTL.

Vì vậy, một dòng có thể **đúng dữ liệu nhưng khó đọc ở ranh giới hai hướng**, đặc biệt quanh dấu ngoặc, dấu hai chấm, URL hoặc nhãn cố định.

## 3. Ba vấn đề độc lập: bố cục, hướng văn bản và căn lề

Trong Jetpack Compose, ba thuộc tính sau có trách nhiệm khác nhau:

| API | Tầng tác động | Khi sử dụng |
| --- | --- | --- |
| **LocalLayoutDirection / LayoutDirection.Ltr, Rtl** | Bố cục UI: chiều start/end, cách sắp xếp nhiều thành phần, các khoảng cách phụ thuộc hướng. | Dùng theo ngôn ngữ/bố cục ứng dụng; có thể thay trong một vùng Compose để thử nghiệm. |
| **TextStyle(textDirection = TextDirection.Content)** | Xác định hướng cơ sở của nội dung văn bản dựa trên nội dung/thuật toán hướng. | Phù hợp khi ghi chú có thể bắt đầu bằng văn bản LTR hoặc RTL. |
| **TextStyle(textAlign = TextAlign.Start)** | Căn văn bản theo đầu dòng thích hợp, thay vì cố định mép trái/phải. | Phù hợp trường nhập và bản xem trước hỗ trợ nhiều hướng. |

Đặc biệt:

1. **LayoutDirection.Rtl không biến chữ tiếng Việt thành chữ viết RTL**, và cũng không đảo ký tự được lưu. Nó điều chỉnh bố cục phù hợp hướng của giao diện.
2. **TextDirection.Ltr** và **TextDirection.Rtl** áp đặt hướng cơ sở theo lựa chọn cố định; điều này có thể cần ở nội dung đã biết ngôn ngữ, nhưng thường không phù hợp với một ô ghi chú có nội dung người dùng tùy ý.
3. **TextDirection.Content** giúp xác định hướng từ nội dung thay vì áp đặt toàn bộ văn bản về một phía. Với đoạn không có ký tự định hướng mạnh, cách giải quyết còn phụ thuộc ngữ cảnh/bố cục.
4. **TextAlign.Left** cố định căn trái, **TextAlign.Right** cố định căn phải. **TextAlign.Start** thường là lựa chọn linh hoạt hơn khi cần căn theo đầu đoạn.

### So sánh nhanh các lựa chọn TextDirection

Các giá trị thường gặp gồm:

| TextDirection | Ý nghĩa khái quát |
| --- | --- |
| **Ltr** | Chọn hướng cơ sở từ trái sang phải. |
| **Rtl** | Chọn hướng cơ sở từ phải sang trái. |
| **Content** | Xác định hướng theo nội dung; khi chưa có tín hiệu mạnh, xét ngữ cảnh phù hợp. |
| **ContentOrLtr** | Ưu tiên nội dung; dùng LTR khi không xác định được từ nội dung. |
| **ContentOrRtl** | Ưu tiên nội dung; dùng RTL khi không xác định được từ nội dung. |

Với một ứng dụng sổ tay hỗ trợ đa ngôn ngữ, **Content** là điểm bắt đầu hợp lý. Nếu yêu cầu sản phẩm quy định rõ hướng mặc định cho các đoạn chỉ có số hoặc ký hiệu, **ContentOrLtr/ContentOrRtl** có thể diễn đạt quy tắc fallback đó.

## 4. Hiển thị ghi chú với TextDirection.Content

Ví dụ nhỏ:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection

@Composable
fun MixedDirectionNote(
    body: String,
    modifier: Modifier = Modifier
) {
    Text(
        text = body,
        modifier = modifier,
        style = TextStyle(
            textDirection = TextDirection.Content,
            textAlign = TextAlign.Start
        )
    )
}
~~~

Ví dụ đầu vào:

~~~text
Hẹn gặp الفريق الساعة 14:30 tại Hà Nội.
موعد تسليم: báo cáo Android vào 18:00.
שלום, xem lại tài liệu Compose.
~~~

**Phân tích:** Không cần tách mỗi cụm Ả Rập/Do Thái thành một composable độc lập để thay chiều ký tự. Hệ thống xử lý BiDi trong phần văn bản và vẫn giữ thứ tự logic để người dùng sao chép hoặc chỉnh sửa. Khi nhiều đoạn bắt đầu bằng các hệ chữ khác nhau, hãy kiểm thử từng đoạn và những vị trí xuống dòng, vì cách xác định hướng và ngắt đoạn có thể ảnh hưởng cách dấu câu xuất hiện.

### Không ép TextDirection.Rtl cho toàn bộ ghi chú chỉ vì ứng dụng RTL

Một người dùng đang ở giao diện tiếng Ả Rập có thể dán một đoạn ghi chú hoàn toàn bằng tiếng Việt hoặc một URL. Ép tất cả phần nội dung về RTL có thể làm dấu câu ở đầu/cuối đoạn khó hiểu. Hãy để nội dung người dùng quyết định hướng cơ sở khi phù hợp, còn **LayoutDirection** phản ánh ngôn ngữ của **giao diện ứng dụng**.

Tình huống ngược lại cũng đúng: ứng dụng giao diện tiếng Việt vẫn phải hiển thị đúng ghi chú mở đầu bằng chữ Ả Rập.

## 5. Nhập liệu: con trỏ, vùng chọn và ngắt dòng

Trong Compose, **OutlinedTextField** và **BasicTextField** xử lý nhập liệu và vùng chọn theo cơ chế văn bản của nền tảng. Khi người dùng trộn LTR và RTL:

- Vị trí **con trỏ trực quan** có thể không trùng với suy đoán “ký tự trước/sau” dựa trên chiều trái/phải thông thường.
- Một thao tác chọn bằng kéo hoặc bằng bàn phím có thể đi qua ranh giới các đoạn khác hướng.
- Dấu ngoặc hay dấu hai chấm có thể xuất hiện ở phía khác khi nội dung gần đó thay đổi.
- Việc xóa một ký tự phải thực hiện trên **chuỗi logic**, không theo thứ tự trực quan tự đảo bằng tay.

Ví dụ trường nhập:

~~~kotlin
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection

@Composable
fun NoteEditorField(
    text: String,
    onTextChange: (String) -> Unit
) {
    OutlinedTextField(
        value = text,
        onValueChange = onTextChange,
        label = { Text("Nội dung ghi chú") },
        textStyle = TextStyle(
            textDirection = TextDirection.Content,
            textAlign = TextAlign.Start
        ),
        minLines = 4,
        modifier = Modifier.fillMaxWidth()
    )
}
~~~

Lời gọi **onTextChange** nhận đúng chuỗi đang được nhập. Không nên đảo ký tự trước khi đưa lại vào **value**. Nếu ứng dụng cần tự quản lý selection hoặc composition của bộ gõ, có thể cân nhắc API field state tương ứng với phiên bản Compose, nhưng hãy kiểm thử kỹ với IME tiếng Ả Rập/Do Thái trước khi can thiệp.

### Nội dung nhiều đoạn

Một ghi chú có thể có các dòng:

~~~text
Kế hoạch sáng nay:
تسليم التقرير الساعة 09:00
Liên kết: https://example.com/docs?id=42
שלום ותודה
~~~

Không giả định rằng hướng của dòng đầu tiên thích hợp cho tất cả các dòng. Trong thực hành, hãy kiểm tra **mỗi đoạn** sau dấu xuống dòng, đặc biệt khi dòng chỉ chứa số hoặc dấu câu và khi text được hiển thị dưới dạng **Text** dài nhiều đoạn. Không giải quyết bằng cách thêm khoảng trắng thủ công ở đầu dòng vì việc đó có thể tạo lỗi khi sao chép, wrap dòng hoặc đổi chiều bố cục.

## 6. Bài thực hành hoàn chỉnh: thử LTR/RTL với một nội dung gốc

Tạo dự án **Empty Activity** bằng Kotlin và Jetpack Compose Material 3 trong Android Studio. Đưa ví dụ dưới đây vào **MainActivity.kt** và thay **package** theo dự án của bạn.

Màn hình cho phép:

1. Nhập/sửa các dòng gồm tiếng Việt, tiếng Ả Rập, tiếng Do Thái và URL.
2. Chuyển đổi **hướng bố cục demo** giữa LTR và RTL mà **không sửa nội dung đã nhập**.
3. So sánh **TextField** với **Text** hiển thị cùng chuỗi nguyên gốc.
4. Khôi phục dữ liệu mẫu để chạy nhiều lượt kiểm thử.

~~~kotlin
package com.example.bidinotes

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

private val sampleNote = listOf(
    "Lịch họp với فريق العمل lúc 14:30.",
    "ملاحظة: gửi báo cáo cho team@example.com",
    "קישור: https://example.com/notes?id=42",
    "(2026/12/15) مرحبا بك - kiểm tra tài liệu.",
    "12345 / 67890"
).joinToString(separator = "\n")

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                BidiNoteDemo()
            }
        }
    }
}

@Composable
private fun BidiNoteDemo() {
    var draft by rememberSaveable { mutableStateOf(sampleNote) }
    var rtlPreview by rememberSaveable { mutableStateOf(false) }

    val layoutDirection = if (rtlPreview) {
        LayoutDirection.Rtl
    } else {
        LayoutDirection.Ltr
    }

    CompositionLocalProvider(
        LocalLayoutDirection provides layoutDirection
    ) {
        Scaffold { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
                    .verticalScroll(rememberScrollState())
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = "Thử ghi chú nhiều hướng chữ",
                    style = MaterialTheme.typography.headlineSmall
                )

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text("Thử bố cục RTL")
                    Switch(
                        checked = rtlPreview,
                        onCheckedChange = { rtlPreview = it }
                    )
                }

                Text(
                    "Bố cục đang dùng: " +
                        if (rtlPreview) "RTL" else "LTR"
                )

                OutlinedTextField(
                    value = draft,
                    onValueChange = { draft = it },
                    label = { Text("Nội dung gốc") },
                    textStyle = TextStyle(
                        textDirection = TextDirection.Content,
                        textAlign = TextAlign.Start
                    ),
                    minLines = 5,
                    modifier = Modifier.fillMaxWidth()
                )

                Button(onClick = { draft = sampleNote }) {
                    Text("Khôi phục văn bản mẫu")
                }

                Text(
                    text = "Xem trước: cùng chuỗi dữ liệu",
                    style = MaterialTheme.typography.titleMedium
                )

                Text(
                    text = draft,
                    style = TextStyle(
                        textDirection = TextDirection.Content,
                        textAlign = TextAlign.Start
                    ),
                    modifier = Modifier.fillMaxWidth()
                )

                Text(
                    text = "Số đơn vị UTF-16: " + draft.length
                )
            }
        }
    }
}
~~~

### Giải thích các quyết định trong mã

**LocalLayoutDirection** được thay **chỉ trong màn hình thử nghiệm**. Đây là cách mô phỏng ảnh hưởng của LTR/RTL lên bố cục; **không đồng nghĩa đổi ngôn ngữ hệ thống**, không dịch các nhãn đang viết tiếng Việt và không sửa chuỗi của người dùng.

**TextDirection.Content** được dùng ở cả ô nhập lẫn bản xem trước để tránh áp đặt toàn bộ nội dung người dùng theo một hướng chỉ vì ngôn ngữ của UI. **TextAlign.Start** tránh cố định căn trái cho mọi đoạn.

**draft** chỉ được cập nhật khi người dùng nhập hoặc bấm khôi phục. Khi đổi **rtlPreview**, mã không biến đổi **draft**. Do đó đây là phép thử tốt để kiểm tra liệu một thay đổi bố cục có vô tình làm mất hay đảo nội dung không.

**rememberSaveable** phù hợp để giữ ví dụ nhập liệu khi Activity được tạo lại theo một số điều kiện của Android. Nó **không phải bộ lưu trữ bản nháp lâu dài**; ví dụ không lưu file hoặc Room. Với ghi chú thật, cần ViewModel và cơ chế lưu bền vững ở mục 8.

**draft.length** cho biết số **đơn vị mã UTF-16**, không phải số ký tự người dùng nhìn thấy. Một ký tự có thể gồm nhiều đơn vị mã hoặc nhiều code point kết hợp; số này được đưa vào để nhắc rằng xử lý Unicode không nên dựa vào “mỗi ký tự hiển thị tương ứng một phần tử String”.

### Kết quả cần quan sát

Ở cả hai chế độ LTR và RTL:

- Cụm **فريق العمل**, **ملاحظة** và **קישור** cần hiển thị theo hệ chữ phù hợp.
- Các đoạn Latin như **team@example.com** và **https://example.com/notes?id=42** phải vẫn đọc được và sao chép được.
- Dấu ngoặc quanh ngày và dấu hai chấm cần được kiểm tra tại chỗ, không giả định sẽ nằm cùng một phía trong mọi trường hợp.
- Sửa một ký tự trong ô nhập rồi chuyển bố cục qua lại: nội dung logic và thứ tự sao chép/dán không được thay đổi.
- Có thể thay **TextDirection.Content** bằng **Ltr** hoặc **Rtl** *chỉ trong bản thử* để nhìn sự khác biệt. Không giữ cách ép cố định đó khi người dùng cần nhập nhiều ngôn ngữ.

## 7. Chèn đoạn văn bản RTL vào một câu cố định: vấn đề ranh giới

Một tình huống khác với hiển thị cả ghi chú là **đặt tiêu đề ghi chú do người dùng nhập vào một câu đã có sẵn**:

~~~text
Đang mở: [tiêu đề ghi chú] (bản nháp)
~~~

Nếu tiêu đề bắt đầu bằng chữ Ả Rập, dấu ngoặc hoặc dấu hai chấm ở ranh giới có thể hiển thị theo cách không trực quan trong câu tiếng Việt LTR. Vấn đề không nằm ở toàn bộ ghi chú, mà ở chỗ **hai đoạn có ngữ cảnh hướng khác nhau được ghép vào cùng một câu**.

### Dùng BidiFormatter cho mảnh nội dung được chèn

**AndroidX Core BidiFormatter** hỗ trợ bọc văn bản trong ngữ cảnh hiển thị LTR hoặc RTL để hạn chế ảnh hưởng của hướng mảnh văn bản tới các ký tự xung quanh.

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.core.text.BidiFormatter

@Composable
fun OpenNoteLabel(title: String) {
    val isRtlLayout =
        LocalLayoutDirection.current == LayoutDirection.Rtl

    val wrappedTitle = remember(title, isRtlLayout) {
        BidiFormatter
            .getInstance(isRtlLayout)
            .unicodeWrap(title)
    }

    Text(text = "Đang mở: " + wrappedTitle)
}
~~~

**Chú ý:** Nhãn **“Đang mở:”** trong ví dụ là tiếng Việt LTR để đơn giản hóa tình huống; ứng dụng thật cần đưa nhãn này vào **string resources** và dịch phù hợp ngôn ngữ giao diện. Khi trình bày câu trộn hai hướng, phải kiểm thử **trong ngữ cảnh đúng của câu**, không chỉ nhìn mảnh **title** riêng lẻ.

**BidiFormatter** phục vụ **chuỗi dùng để hiển thị**; nó có thể thêm ký tự định dạng BiDi vào kết quả. Không dùng **wrappedTitle** làm giá trị chỉnh sửa hoặc lưu ngược lại vào Room. Nguồn dữ liệu gốc vẫn phải là **title** chưa bị bọc.

### Phân biệt bọc đoạn với sửa nội dung gốc

~~~text
Room lưu:             "مراجعة Kotlin"
                          │
                          ├── TextField(value = dữ liệu gốc)
                          │
                          └── Nhãn "Đang mở: ..."
                                  │
                                  ▼
                             BidiFormatter
                                  │
                                  ▼
                          Text hiển thị câu ghép
~~~

Trong các trường hợp nội dung dài, cách rõ ràng hơn có thể là **tách nhãn và giá trị thành hai Text riêng** với semantics phù hợp, thay vì buộc ghép cả hai thành một chuỗi. Đặc biệt với URL, số điện thoại và trường mã định danh, tách vùng hiển thị cũng giúp kiểm soát khả năng bấm/sao chép và giảm nhầm lẫn.

## 8. Lưu ghi chú Unicode vào Room, khôi phục qua ViewModel và Flow

Thứ tự trực quan là trách nhiệm của tầng hiển thị. Kho lưu trữ cần giữ **chuỗi logic** theo đúng nội dung được nhập.

Trong Kotlin, **String** chứa văn bản Unicode; Room/SQLite có thể lưu các chuỗi này dưới dạng cột **TEXT**. Không cần tạo hai cột kiểu “nội dung đảo chiều” và “nội dung bình thường”; cũng không cần thêm ký tự điều khiển BiDi vào nội dung người dùng chỉ để màn hình hiển thị dễ đọc hơn.

Ví dụ tầng dữ liệu:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String
)

@Dao
interface NoteDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun save(note: NoteEntity)

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun find(id: Long): NoteEntity?

    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeAll(): Flow<List<NoteEntity>>
}
~~~

Đây là mô hình Room tối giản; để chạy cần khai báo **RoomDatabase**, dependencies và phần sinh mã phù hợp trong dự án. Dữ liệu từ **OutlinedTextField** nên đi theo đường:

~~~text
Người dùng nhập văn bản gốc
            │
            ▼
Compose TextField (value / onValueChange)
            │
            ▼
ViewModel nhận sự kiện cập nhật ghi chú
            │
            ▼
Repository / Room ghi String gốc
            │
            ▼
Room Flow phát dữ liệu mới
            │
            ▼
ViewModel tạo UI state
            │
            ▼
Text / TextField hiển thị bằng TextDirection.Content
~~~

**Điểm cần kiểm tra:** Ghi một chuỗi trộn tiếng Việt, Ả Rập, Do Thái rồi đọc lại từ DAO phải nhận được chuỗi **bằng nhau về nội dung logic**; không đánh giá dựa trên cách dấu câu nằm ở bên trái hay bên phải trong ảnh chụp.

### Khi đồng bộ với API và WorkManager

Ứng dụng offline-first có thể lưu ghi chú trong Room rồi đồng bộ nền bằng **WorkManager**. Trong luồng này:

- **Room** là nguồn dữ liệu cục bộ bền vững.
- **ViewModel/Flow** cung cấp dữ liệu để UI hiển thị.
- **WorkManager** chỉ điều phối công việc nền theo điều kiện; nó không tự quyết định hướng chữ.
- API cần truyền/nhận Unicode đúng mã hóa và giữ nội dung logic qua JSON hoặc định dạng truyền phù hợp.
- Không đồng bộ một phiên bản đã được đảo ký tự hoặc đã thêm mã điều khiển hiển thị không cần thiết.

Nên kiểm thử vòng khứ hồi: **nhập → lưu Room → đồng bộ → nhận lại → hiển thị** với cùng một ghi chú đa hướng. Nếu bản nhận lại khác dữ liệu gốc, cần tìm lỗi mã hóa/chuyển đổi ở tầng lưu trữ hoặc API thay vì “sửa” bằng TextDirection.

## 9. Văn bản chỉ gồm số, dấu câu, URL hoặc ký hiệu

Một đoạn mở đầu bằng chữ rõ ràng thường có tín hiệu mạnh cho thuật toán BiDi. Nhưng nếu đoạn chỉ gồm:

~~~text
(14:30)
2026/12/15
--- / 12345 ---
~~~

thì hướng cơ sở không thể suy ra đơn giản như một câu mở đầu bằng chữ Latin hoặc Ả Rập. Đây là lý do có các lựa chọn fallback **ContentOrLtr** và **ContentOrRtl**.

Hãy quyết định dựa trên **yêu cầu sản phẩm**:

- Với một ghi chú tự do, có thể dùng **TextDirection.Content** và chấp nhận fallback từ ngữ cảnh bố cục.
- Với trường mã số hoặc URL cần hiển thị nhất quán, có thể trình bày **trường đó riêng biệt** và chọn hướng cơ sở LTR phù hợp cho trường.
- Với câu được dịch sang ngôn ngữ RTL có kèm một mã động, dùng **BidiFormatter** hoặc cấu trúc giao diện tách biệt để cô lập ranh giới.

### Ngày giờ và số không nên định dạng thủ công bằng cách đảo

Định dạng ngày, giờ, số và tiền tệ còn chịu quy tắc **locale**. Hướng chữ chỉ là một khía cạnh của bản địa hóa. Khi cần hiển thị dữ liệu có cấu trúc, hãy dùng bộ định dạng theo locale và thời gian phù hợp, rồi kiểm thử kết quả trong cả giao diện LTR và RTL.

Đừng xử lý chuỗi ngày như **"15/12/2026"** bằng **reversed()** hoặc đảo vị trí các phần tử chỉ vì giao diện đang RTL. Một thay đổi định dạng nghiệp vụ phải xuất phát từ quy tắc locale, không phải mẹo sắp xếp ký tự.

## 10. Ký tự điều khiển BiDi và nội dung không đáng tin cậy

Unicode có những ký tự định dạng vô hình có thể ảnh hưởng tới cách trình bày các đoạn văn bản hai chiều. Một số ký hiệu khái niệm thường gặp:

| Mã Unicode | Tên viết tắt | Vai trò khái quát |
| --- | --- | --- |
| **U+200E** | LRM, Left-to-Right Mark | Dấu định hướng LTR. |
| **U+200F** | RLM, Right-to-Left Mark | Dấu định hướng RTL. |
| **U+2066** | LRI, Left-to-Right Isolate | Bắt đầu vùng cô lập hướng LTR. |
| **U+2067** | RLI, Right-to-Left Isolate | Bắt đầu vùng cô lập hướng RTL. |
| **U+2068** | FSI, First Strong Isolate | Bắt đầu vùng cô lập với hướng theo ký tự mạnh đầu tiên. |
| **U+2069** | PDI, Pop Directional Isolate | Kết thúc vùng cô lập tương ứng. |
| **U+202E** | RLO, Right-to-Left Override | Điều khiển hướng có thể tạo cách trình bày gây hiểu sai nếu bị lạm dụng. |

Các ký tự này **không phải chữ cái có hình dạng**; chúng có thể có mặt khi sao chép nội dung từ ứng dụng khác. Không nên tự chèn hàng loạt mã định hướng vào nội dung người dùng và coi đó là bản sửa lâu dài.

**Lưu ý an toàn:** Trong một số tình huống, ký tự điều khiển hướng có thể làm tên tệp, URL, mã đơn hàng hoặc văn bản cảnh báo **trông khác thứ tự logic thật**. Với trường có tác động quan trọng như đích liên kết hay tên tệp tải xuống, nên hiển thị riêng, cung cấp bản sao/chi tiết không mơ hồ khi cần, và có chính sách xử lý ký tự định dạng không mong đợi. Tuy nhiên, đừng xóa mọi ký tự định dạng khỏi tất cả ghi chú một cách mù quáng vì nội dung đa ngôn ngữ hợp lệ có thể cần chúng.

**Quy tắc triển khai:** giữ bản gốc; chỉ định dạng ranh giới khi hiển thị. Khi nhận nội dung từ nguồn ngoài, kiểm tra hành vi về bảo mật và tính toàn vẹn tại những trường quan trọng, không coi một chuỗi nhìn “bình thường” là đủ để xác thực.

## 11. TalkBack, khả năng tiếp cận và giao diện RTL

Người dùng TalkBack có thể nghe ghi chú chứa nhiều ngôn ngữ. Nhưng việc **hiển thị đúng chiều chữ không đồng nghĩa công cụ đọc màn hình sẽ phát âm đúng mọi ngôn ngữ**. Điều đó phụ thuộc ngôn ngữ được đánh dấu, bộ tổng hợp giọng nói và cấu hình thiết bị.

Hãy thiết kế và kiểm thử:

1. **TextField có nhãn rõ ràng** như “Nội dung ghi chú”, không dùng chỉ dấu mơ hồ.
2. Không sử dụng một bản chuỗi đảo ký tự để tạo **contentDescription** cho TalkBack.
3. Nếu ứng dụng biết chắc ngôn ngữ của một đoạn, có thể cân nhắc đánh dấu locale phù hợp cho đoạn văn bản theo API rich text được Compose hỗ trợ; không gán nhãn “tiếng Ả Rập” cho toàn ghi chú chỉ vì có một từ Ả Rập.
4. Khi thay đổi chế độ LTR/RTL của UI, kiểm tra cả **thứ tự focus trợ năng** và nút điều hướng; hướng chữ đúng không tự đảm bảo thứ tự đọc tốt.
5. Với URL hoặc địa chỉ email, kiểm tra thao tác đọc, chọn, sao chép và nhấn liên kết không bị nhầm đích.

Trong Compose, thuộc tính **LocalLayoutDirection** tác động đến bố cục; nó **không** thay thế việc kiểm thử TalkBack hoặc tự động chỉ định ngôn ngữ phát âm cho mọi đoạn văn.

## 12. Ma trận kiểm thử trên Emulator và thiết bị thật

Thực hiện các ca kiểm thử ít nhất ở giao diện LTR và RTL. Trên Android, có thể đổi ngôn ngữ thiết bị hoặc sử dụng tùy chọn thử nghiệm bố cục RTL (nếu hệ thống cung cấp). **Force RTL layout direction** trong Developer options chỉ hữu ích để thử bố cục, không mô phỏng toàn bộ hành vi ngôn ngữ và dịch thuật của một locale RTL thực.

| Ca kiểm thử | Dữ liệu nhập | Điều cần xác minh |
| --- | --- | --- |
| 1. Tiếng Việt thuần | “Ghi chú họp nhóm vào 14:30.” | Đọc thuận, dấu câu đúng, con trỏ dễ dùng. |
| 2. Ả Rập thuần | “مرحبا بكم في التطبيق” | Hướng chữ và dấu câu hợp lý; không tự đảo ký tự. |
| 3. Do Thái thuần | “שלום לכולם” | Hiển thị và chỉnh sửa đúng; copy/paste giữ dữ liệu. |
| 4. Việt + Ả Rập trong một câu | “Gặp أحمد lúc 09:00.” | Tên được đọc theo hướng riêng; dấu câu và khoảng trắng ở ranh giới không gây nhầm. |
| 5. Ả Rập + URL | “الرابط: https://example.com/help?id=42” | URL giữ thứ tự có thể đọc, sao chép và mở đúng đích. |
| 6. Nhiều đoạn khác hướng | Dòng tiếng Việt, dòng tiếng Ả Rập, dòng Do Thái. | Mỗi đoạn/điểm xuống dòng phù hợp, không ép toàn bộ theo dòng đầu. |
| 7. Đoạn bắt đầu bằng số | “(2026/12/15) موعد الاجتماع” | Dấu ngoặc và ngày được giải thích đúng trong ngữ cảnh hướng. |
| 8. Dấu trung tính | “ABC: (مرحبا) - XYZ” | Dấu hai chấm, ngoặc và gạch nối được kiểm tra ở ranh giới hai hướng. |
| 9. Chèn tiêu đề động | “Đang mở: [مرحبا] (bản nháp)” | Nhãn cố định và tiêu đề động không làm dấu câu đổi vị trí khó hiểu; thử BidiFormatter. |
| 10. Chỉnh sửa & lưu | Nhập hỗn hợp, lưu Room, đóng ứng dụng, mở lại. | Chuỗi logic đọc lại bằng chuỗi gốc; không mất dữ liệu. |
| 11. Đồng bộ | Lưu offline, đồng bộ qua API, tải lại. | Không bị đảo, cắt hoặc thêm dấu định dạng ngoài ý muốn. |
| 12. Trợ năng | TalkBack đọc nội dung hỗn hợp. | Người dùng tìm được trường, hiểu nội dung chính và thao tác được. |

### Quy trình kiểm tra chi tiết

1. **Nhập** một chuỗi nhiều hướng vào TextField.
2. **Chụp ảnh màn hình** để ghi nhận cách trình bày, nhưng không dùng ảnh làm bằng chứng duy nhất về thứ tự dữ liệu.
3. **Sao chép toàn bộ nội dung** sang một công cụ kiểm tra văn bản và so sánh chuỗi logic với đầu vào.
4. **Chuyển con trỏ** qua ranh giới LTR/RTL, chọn một đoạn và dán vào vị trí khác; xác nhận không mất dấu câu hoặc ký tự.
5. **Chuyển giao diện LTR ↔ RTL** rồi kiểm tra lại cùng một dữ liệu gốc.
6. **Lưu và khôi phục** bằng repository/Room trong ứng dụng thật, so sánh chuỗi trước và sau.
7. **Bật TalkBack**, duyệt và đọc các dòng để đánh giá trải nghiệm trợ năng.
8. **Kiểm tra font scale lớn** và màn hình hẹp: văn bản xuống dòng có thể thay cách nhìn các cụm BiDi.

Không ghi toàn bộ nội dung ghi chú cá nhân vào Logcat ở bản phát hành. Với bộ dữ liệu kiểm thử, dùng chuỗi mô phỏng không chứa thông tin nhạy cảm.

## 13. Các sai lầm thường gặp

### Sai lầm A — Đảo chuỗi để hỗ trợ RTL

~~~kotlin
// Sai: phá thứ tự logic và thường phá cấu trúc chữ.
val displayText = originalText.reversed()
~~~

**Khắc phục:** giữ nguyên chuỗi, để engine Unicode BiDi xử lý cách hiển thị, dùng **TextDirection.Content** hoặc fallback phù hợp.

### Sai lầm B — Ép toàn bộ nội dung theo hướng ngôn ngữ giao diện

Giao diện RTL không có nghĩa mọi ghi chú phải là RTL. Khi một ghi chú mở đầu bằng tiếng Việt, ép **TextDirection.Rtl** có thể làm dấu câu và ranh giới không tự nhiên. **Khắc phục:** tách hướng UI khỏi hướng nội dung.

### Sai lầm C — Dùng TextAlign.Left cho tất cả ghi chú

Căn trái cố định có thể không phù hợp đoạn RTL. **Khắc phục:** cân nhắc **TextAlign.Start** và kiểm tra hành vi với các đoạn bắt đầu khác hướng.

### Sai lầm D — Sửa lỗi hiển thị bằng cách thay dữ liệu Room

Thêm vô số khoảng trắng, dấu định hướng hoặc ký tự xuống dòng vào bản lưu chỉ để dấu ngoặc xuất hiện ở một vị trí mong muốn có thể gây lỗi sau khi người dùng đổi locale hoặc đồng bộ. **Khắc phục:** kiểm soát cách hiển thị và ranh giới nhãn động tại UI.

### Sai lầm E — Chèn tiêu đề động trực tiếp vào câu cố định rồi bỏ qua kiểm thử

Một tên tài liệu bắt đầu bằng RTL có thể làm dấu câu của câu bao quanh khó hiểu. **Khắc phục:** dùng **BidiFormatter** ở mảnh nội dung động hoặc bố cục tách nhãn/giá trị.

### Sai lầm F — Nhầm hướng chữ với ngôn ngữ phát âm

Text hiển thị theo hướng RTL không chứng minh TalkBack phát âm đúng tiếng Ả Rập. **Khắc phục:** kiểm tra hỗ trợ locale và khả năng đọc màn hình thực tế.

### Sai lầm G — Kiểm tra bằng mắt, không kiểm tra round-trip

Một chuỗi nhìn đúng có thể đã bị đảo hoặc thêm ký tự định hướng lúc lưu. **Khắc phục:** kiểm tra dữ liệu gốc và dữ liệu đọc lại từ Room/API, ngoài ảnh hiển thị.

## 14. Bài tập thực hành

### Bài 1 — Phân loại hướng

Cho bốn chuỗi:

~~~text
A. "Nhắc أحمد lúc 17:00."
B. "שלום Android"
C. "https://example.com/hello?id=42"
D. "(14:30) - 2026/12/15"
~~~

Hãy xác định trường hợp nào có ký tự mạnh LTR hoặc RTL ở đầu nội dung, trường hợp nào cần quan tâm đến fallback của ngữ cảnh. Giải thích tại sao không được đảo chuỗi khi lưu.

### Bài 2 — Sửa một màn hình Compose

Một lập trình viên viết:

~~~kotlin
@Composable
fun NoteBodyWrong(text: String) {
    Text(
        text = text.reversed(),
        style = TextStyle(
            textDirection = TextDirection.Rtl,
            textAlign = TextAlign.Right
        )
    )
}
~~~

Hãy sửa thành một composable hiển thị **text gốc**, hỗ trợ nội dung tự xác định hướng và không ép căn phải cho mọi đoạn. Giải thích tác động của từng thay đổi.

### Bài 3 — Nhãn có tiêu đề động

Trong một màn hình tiếng Việt, cần hiển thị **“Đang sửa: [tiêu đề] (chưa lưu)”**, trong đó tiêu đề do người dùng nhập có thể là **“مراجعة Kotlin”**.

Đề xuất một cách hiển thị an toàn hơn: bọc phần tiêu đề khi ghép vào câu bằng AndroidX BidiFormatter hoặc đặt nhãn và tiêu đề thành hai vùng Text. Nêu vì sao không lưu chuỗi đã được bọc trở lại Room.

### Bài 4 — Dữ liệu ngoại tuyến

Một ghi chú hỗn hợp tiếng Việt và Ả Rập được nhập khi ngoại tuyến, lưu Room, sau đó đồng bộ nền qua WorkManager và API. Hãy mô tả các bước đối chiếu để phát hiện nếu một tầng vô tình sửa thứ tự logic hoặc thêm ký tự định hướng ngoài ý muốn.

### Bài 5 — Kiểm thử ứng dụng

Tạo một bảng thử với ba dạng: **LTR + RTL trong một câu**, **RTL + URL**, **nhiều đoạn khác hướng**. Thực hiện lần lượt với **LocalLayoutDirection.Ltr** và **Rtl** (thông qua CompositionLocalProvider như ví dụ), sau đó thử trên một thiết bị có locale RTL thật. Ghi những điểm khác nhau giữa **bố cục**, **hướng đoạn văn** và **khả năng chỉnh sửa**.

### Gợi ý tự đối chiếu

- **Bài 1:** A có ký tự Latin mạnh đầu tiên, B có ký tự Do Thái mạnh đầu tiên, C có chữ Latin đầu tiên; D bắt đầu bằng ký tự trung tính/chữ số nên phải xét quy tắc xử lý số và fallback hướng. Không có trường hợp nào cần đảo dữ liệu để hiển thị.
- **Bài 2:** bỏ **reversed()**, dùng **TextDirection.Content** và **TextAlign.Start** trong TextStyle để hiển thị chuỗi nguyên bản.
- **Bài 3:** bọc đoạn **title** trong ngữ cảnh câu hoặc tách nội dung thành các Text độc lập; chỉ dùng kết quả bọc ở tầng hiển thị. Room giữ **title** gốc.
- **Bài 4:** so sánh chuỗi trước ghi, sau đọc Room, trước gửi API, sau server trả về và sau lưu lại; bổ sung ảnh giao diện LTR/RTL để phát hiện lỗi hiển thị nhưng không thay cho kiểm chứng nội dung logic.
- **Bài 5:** chuyển LayoutDirection có thể đổi cách sắp xếp UI và ngữ cảnh fallback, nhưng không được làm thay đổi **String**. Chỉ dùng thử nghiệm ép RTL để quan sát; locale thật còn ảnh hưởng dịch thuật, định dạng số/ngày và trải nghiệm trợ năng.

## 15. Ghi nhớ

Một ghi chú trộn nhiều hướng chữ **không có một hướng duy nhất cho mọi ký tự**. Android và Jetpack Compose có cơ chế xử lý Unicode BiDi; công việc của ứng dụng là **giữ dữ liệu gốc**, chọn **TextDirection** phù hợp cho nội dung, sử dụng **LayoutDirection** cho bố cục và kiểm soát ranh giới khi chèn văn bản động vào nhãn cố định.

Trong ứng dụng Kotlin/Jetpack Compose, hãy để **TextField** giữ chuỗi người dùng nhập, **ViewModel/Flow** chuyển trạng thái, **Room** lưu nguyên văn, và **WorkManager** đồng bộ dữ liệu đã lưu theo điều kiện mạng. Kiểm tra cả hiển thị, con trỏ, chọn/sao chép, TalkBack và vòng khứ hồi qua nguồn dữ liệu trên thiết bị. Đó là nền tảng để sản phẩm bản địa hóa đúng, hoạt động ngoại tuyến ổn định, đo hiệu năng có ý nghĩa và phát hành ứng dụng chất lượng qua Google Play.
