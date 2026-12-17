# Tạo dự án Jetpack Compose và hiển thị trang sổ tay đầu tiên

> **Chương: Dự án đầu tiên**  
> Trong bài này, bạn tạo một ứng dụng Android bằng **Kotlin và Jetpack Compose**, chạy được trên thiết bị hoặc máy ảo, và hiển thị một trang sổ tay có thể nhập, thêm và xem ghi chú. Đây là bước khởi đầu cho việc tổ chức màn hình bằng ViewModel, quản lý luồng dữ liệu, lưu trữ với Room và đồng bộ bằng WorkManager ở các bài tiếp theo.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Tạo dự án Android sử dụng Kotlin và Jetpack Compose từ Android Studio.
- Xác định vai trò của **MainActivity**, hàm **setContent** và các hàm có **@Composable**.
- Dựng màn hình bằng các thành phần Material 3 như **Scaffold**, **Column**, **Text**, **OutlinedTextField**, **Button**, **Card** và **LazyColumn**.
- Dùng state để giao diện cập nhật khi người dùng thêm một ghi chú.
- Chạy ứng dụng, xác minh kết quả và phân biệt dữ liệu tạm trong bộ nhớ với dữ liệu được lưu bền vững.

**Sản phẩm cuối bài:** màn hình có tiêu đề “Sổ tay của tôi”, ô nhập ghi chú, nút “Thêm ghi chú”, số lượng ghi chú và danh sách ghi chú vừa nhập. Chưa cần cơ sở dữ liệu, tài khoản, Internet hay quyền truy cập đặc biệt.

## 2. Chuẩn bị môi trường và tạo dự án

Bạn cần **Android Studio** với Android SDK, một Android Emulator đã cấu hình hoặc điện thoại Android có thể chạy ứng dụng, và kiến thức Kotlin cơ bản về biến, hàm và lớp dữ liệu. Android Studio tự quản lý cấu hình Gradle và bộ công cụ biên dịch của dự án mẫu.

1. Mở Android Studio, chọn **New Project**. Với một dự án mới, chọn mẫu **Empty Activity** dành cho Jetpack Compose. Tên và vị trí mẫu có thể thay đổi đôi chút giữa các phiên bản Android Studio; hãy kiểm tra dự án được cấu hình dùng **Kotlin + Compose**, thay vì một giao diện XML truyền thống.
2. Nhập các giá trị gợi ý:

   | Thiết lập | Giá trị minh họa |
   | --- | --- |
   | Name | SoTayDauTien |
   | Package name | com.example.sotaydautien |
   | Language | Kotlin |
   | Minimum SDK | Chọn mức SDK phù hợp với thiết bị dùng thử |
   | Build configuration | Giữ cấu hình Gradle Kotlin DSL do mẫu cung cấp nếu có |

3. Chọn **Finish**, chờ Android Studio hoàn tất khởi tạo và đồng bộ Gradle. Nếu được hỏi tin cậy dự án do chính bạn vừa tạo, hãy xác nhận.
4. Mở tệp **MainActivity.kt**. Ở chế độ xem *Project*, đường dẫn ví dụ là:

~~~text
app/
  src/
    main/
      java/
        com/example/sotaydautien/
          MainActivity.kt
      AndroidManifest.xml
  build.gradle.kts
~~~

Tùy cấu trúc dự án, Android Studio cũng có thể hiển thị mã nguồn Kotlin dưới thư mục **kotlin** thay vì **java**. Dự án mẫu Compose thường có thêm thư mục **ui/theme** chứa màu sắc, kiểu chữ và theme mặc định. Bạn có thể giữ các tệp đó để sử dụng sau.

### Kiểm tra dự án có hỗ trợ Compose

Mở tệp cấu hình Gradle của module ứng dụng, thường là **app/build.gradle.kts**. Với mẫu Compose hiện đại, bạn sẽ thấy cấu hình bật Compose thông qua plugin hoặc build features, cùng các thư viện Compose, Activity Compose và Material 3. Phiên bản phụ thuộc do Android Studio tạo phụ thuộc vào mẫu được cài đặt; không cần tự chép số phiên bản từ một hướng dẫn cũ.

Nếu vừa tạo nhầm dự án sử dụng Views/XML và không thấy Compose trong cấu hình, cách dễ nhất cho bài đầu tiên là tạo lại dự án bằng mẫu Compose.

## 3. Viết màn hình sổ tay bằng Jetpack Compose

Mở **MainActivity.kt**, thay nội dung mẫu bằng mã sau. **Giữ hoặc đổi dòng package đầu tiên** cho đúng với package name mà bạn đã chọn trong bước tạo dự án.

~~~kotlin
package com.example.sotaydautien

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import java.util.UUID

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                NotebookScreen()
            }
        }
    }
}

private data class NotebookNote(
    val id: String,
    val content: String
)

@Composable
private fun NotebookScreen() {
    var draft by rememberSaveable { mutableStateOf("") }
    val notes = remember { mutableStateListOf<NotebookNote>() }

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Sổ tay của tôi",
                style = MaterialTheme.typography.headlineMedium
            )

            Text(
                text = "Viết một ý tưởng hoặc việc cần nhớ.",
                style = MaterialTheme.typography.bodyMedium
            )

            OutlinedTextField(
                value = draft,
                onValueChange = { draft = it },
                label = { Text("Nội dung ghi chú") },
                placeholder = { Text("Ví dụ: Ôn Kotlin lúc 19:00") },
                minLines = 2,
                modifier = Modifier.fillMaxWidth()
            )

            Button(
                onClick = {
                    val content = draft.trim()
                    if (content.isNotEmpty()) {
                        notes.add(
                            0,
                            NotebookNote(
                                id = UUID.randomUUID().toString(),
                                content = content
                            )
                        )
                        draft = ""
                    }
                },
                enabled = draft.isNotBlank()
            ) {
                Text("Thêm ghi chú")
            }

            Text(
                text = "Danh sách (" + notes.size + ")",
                style = MaterialTheme.typography.titleMedium
            )

            if (notes.isEmpty()) {
                Text("Chưa có ghi chú. Hãy nhập nội dung ở trên.")
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                    contentPadding = PaddingValues(bottom = 16.dp)
                ) {
                    items(
                        items = notes,
                        key = { note -> note.id }
                    ) { note ->
                        Card(modifier = Modifier.fillMaxWidth()) {
                            Text(
                                text = note.content,
                                modifier = Modifier.padding(16.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

@Preview(showBackground = true)
@Composable
private fun NotebookScreenPreview() {
    MaterialTheme {
        NotebookScreen()
    }
}
~~~

**Vì sao ví dụ chỉ nằm trong một tệp?** Đây là một bài thực hành khởi đầu, giúp bạn nhìn thấy toàn bộ đường đi từ Activity đến giao diện và thao tác. Khi ứng dụng phát triển, dữ liệu và xử lý nghiệp vụ sẽ được đưa ra khỏi composable; phần tiếp theo của lộ trình sẽ hướng tới ViewModel, Room, luồng dữ liệu và WorkManager.

### Màn hình cần hiển thị

Khi mở ứng dụng lần đầu, bạn sẽ thấy bố cục gần như sau (diện mạo cụ thể tùy theme và thiết bị):

~~~text
┌─────────────────────────────────────┐
│ Sổ tay của tôi                      │
│ Viết một ý tưởng hoặc việc cần nhớ. │
│ ┌─────────────────────────────────┐ │
│ │ Nội dung ghi chú                │ │
│ │ Ví dụ: Ôn Kotlin lúc 19:00      │ │
│ └─────────────────────────────────┘ │
│ [ Thêm ghi chú ]                    │
│                                     │
│ Danh sách (0)                       │
│ Chưa có ghi chú. Hãy nhập nội dung  │
│ ở trên.                             │
└─────────────────────────────────────┘
~~~

Sau khi nhập “Đọc tài liệu Jetpack Compose” và chọn **Thêm ghi chú**, số lượng thành 1 và một thẻ ghi chú mới xuất hiện. Ghi chú mới nhất được thêm vào đầu danh sách.

## 4. Hiểu luồng hiển thị và cập nhật dữ liệu

### Activity mở đầu giao diện Compose

**MainActivity** là điểm vào của màn hình ứng dụng. Trong **onCreate**, **setContent** khai báo cây giao diện Compose. **MaterialTheme** cung cấp màu sắc và kiểu chữ của Material 3; **NotebookScreen** tạo nội dung chính. Khác với cách dựng màn hình bằng XML và tìm từng View theo ID, Compose mô tả giao diện bằng các hàm Kotlin có **@Composable**.

### Tổ chức bố cục

**Scaffold** là khung màn hình Material 3. Giá trị **innerPadding** được truyền vào nội dung để tránh vùng giao diện hệ thống hoặc vùng được Scaffold dành riêng. **Column** xếp các thành phần theo chiều dọc; **Modifier** quy định kích thước, khoảng đệm và cách bố trí.

**OutlinedTextField** nhận chuỗi **draft** làm giá trị hiện tại. **Button** chỉ bật khi người dùng đã nhập ký tự không phải khoảng trắng. **LazyColumn** hiển thị danh sách theo yêu cầu, phù hợp khi số ghi chú tăng lên; mỗi phần tử có khóa **id** ổn định để Compose phân biệt các mục. **Card** tạo khối hiển thị cho từng ghi chú.

### State làm giao diện tự cập nhật

Trong Compose, khi giá trị state đang được giao diện quan sát thay đổi, các phần cần thiết sẽ được vẽ lại qua *recomposition*:

~~~text
Người dùng nhập văn bản
          │
          ▼
onValueChange cập nhật draft
          │
          ▼
TextField hiển thị chuỗi mới
          │
          ▼
Nhấn "Thêm ghi chú"
          │
          ▼
Thêm NotebookNote vào notes
          │
          ├──► Danh sách (n) đổi số lượng
          └──► LazyColumn hiển thị Card mới
~~~

Hai kiểu state trong ví dụ có vòng đời khác nhau:

| State | Cách khai báo | Điều cần hiểu |
| --- | --- | --- |
| Nội dung đang nhập (**draft**) | **rememberSaveable + mutableStateOf** | Compose có thể khôi phục chuỗi đơn giản sau một số trường hợp tái tạo Activity, chẳng hạn xoay màn hình, nhờ cơ chế saved instance state. Không phải cách lưu dữ liệu lâu dài. |
| Danh sách ghi chú (**notes**) | **remember + mutableStateListOf** | Danh sách có thể quan sát thay đổi để cập nhật giao diện, nhưng được giữ **trong bộ nhớ của phiên Activity hiện tại**. Xoay màn hình, tạo lại Activity hoặc mở lại ứng dụng có thể làm danh sách trở về rỗng. |

Lệnh **draft.trim()** bỏ khoảng trắng thừa ở đầu và cuối; điều kiện **isNotEmpty()** ngăn lưu một ghi chú rỗng. Mỗi ghi chú được gán ID riêng bằng **UUID.randomUUID()** để khóa trong danh sách không trùng nhau. ID này chỉ phục vụ ví dụ hiện tại và chưa thay thế mã khóa chính trong cơ sở dữ liệu sau này.

> **Giới hạn có chủ đích:** Nút “Thêm ghi chú” ở bài này chỉ đưa nội dung vào state trong bộ nhớ. Ứng dụng **chưa lưu ghi chú bằng Room**, chưa đồng bộ khi mất mạng và chưa chạy công việc nền. Không gọi đây là chức năng lưu ghi chú vĩnh viễn.

## 5. Chạy ứng dụng và tự kiểm tra

1. Trên thanh công cụ Android Studio, chọn một thiết bị ảo đang hoạt động hoặc điện thoại Android đã bật tùy chọn nhà phát triển và USB debugging, rồi chọn **Run app**.
2. Đợi Android Studio cài và mở ứng dụng. Xác minh tiêu đề **Sổ tay của tôi**, ô nhập, nút và thông báo danh sách rỗng.
3. Nhập **Học Jetpack Compose**, nhấn **Thêm ghi chú**. Kết quả mong đợi: ô nhập trống trở lại, tiêu đề danh sách hiển thị **Danh sách (1)**, và một Card chứa nội dung vừa nhập xuất hiện.
4. Thêm ghi chú **Thử nghiệm trên Android Emulator**. Kết quả mong đợi: **Danh sách (2)** và ghi chú mới nằm phía trên.
5. Nhập chỉ các khoảng trắng. Nút thêm ghi chú phải ở trạng thái không thể nhấn.
6. Thử xoay màn hình hoặc tạo lại Activity. Quan sát rằng danh sách có thể bị khởi tạo lại: đây là dấu hiệu đúng với cách dùng **remember** của bài hiện tại, không phải bằng chứng Room đã lưu dữ liệu.

Bạn cũng có thể mở tệp **MainActivity.kt** ở chế độ **Split/Design** và dùng **@Preview** để xem trạng thái ban đầu mà không cần chạy toàn bộ ứng dụng. Preview chỉ minh họa giao diện; hãy thử tương tác nhập và thêm ghi chú trên ứng dụng chạy thực tế.

### Khi gặp lỗi thường thấy

| Hiện tượng | Điều cần kiểm tra |
| --- | --- |
| Không tìm thấy **androidx.compose...** hoặc thành phần Material 3 | Có chọn đúng mẫu Compose không, Gradle đã sync thành công chưa, module ứng dụng có phụ thuộc Compose/Material 3 không? |
| Không biên dịch được **MainActivity** | Dòng **package** đã khớp với package của dự án chưa; có dán thừa đoạn mã template cũ khiến trùng lớp hoặc hàm không? |
| Preview không hiển thị | Chờ Gradle đồng bộ, xây dựng dự án thành công, và kiểm tra import của **Preview**; nếu cần hãy xác minh bằng Emulator trước. |
| Không thấy ứng dụng trên thiết bị | Chọn đúng cấu hình **app** và thiết bị, bảo đảm thiết bị hoạt động và có phiên bản Android phù hợp với Minimum SDK. |
| Ghi chú biến mất sau khi xoay hoặc khởi động lại | Đây là hành vi đã dự kiến với danh sách **remember**; muốn lưu bền vững cần một lớp dữ liệu như Room. |

## 6. Bài tập củng cố

Thực hiện lần lượt các thay đổi nhỏ ngay trong **NotebookScreen**:

1. Đổi tiêu đề thành **Sổ tay học Android** và sửa dòng mô tả để phù hợp mục đích học tập.
2. Đổi khoảng đệm **16.dp** thành **20.dp**, chạy lại ứng dụng và quan sát bố cục.
3. Thêm một nút **Xóa tất cả** dùng **notes.clear()**. Chỉ bật nút khi danh sách không rỗng và tự kiểm tra rằng số lượng trở về 0.
4. Giải thích bằng lời: vì sao thay đổi **draft** làm TextField cập nhật; vì sao thay đổi **notes** làm danh sách cập nhật; vì sao ghi chú chưa tồn tại bền vững sau khi đóng và khởi tạo lại ứng dụng?

**Tự đánh giá:** Bạn hoàn thành bài khi tạo được dự án Kotlin/Compose, chạy được giao diện trên Emulator hoặc điện thoại, thêm được ít nhất hai ghi chú và giải thích đúng vai trò của **setContent**, **@Composable**, **remember**, **rememberSaveable** và **LazyColumn**.

## 7. Từ màn hình đầu tiên đến ứng dụng Android hoàn chỉnh

Màn hình đầu tiên đã có tương tác và phản hồi theo state, nhưng vẫn để dữ liệu ngay trong composable. Khi phát triển ứng dụng thật, một hướng tiến hóa hợp lý là:

~~~text
Composable (vẽ giao diện, gửi sự kiện)
              │
              ▼
ViewModel (quản lý UI state và xử lý sự kiện)
              │
              ▼
Repository (nguồn dữ liệu thống nhất)
          ┌───┴────┐
          ▼        ▼
       Room     Nguồn từ xa
          └───┬────┘
              ▼
      Đồng bộ có kiểm soát
      qua WorkManager khi cần
~~~

Ở các bước sau, **Room** giúp ghi chú tồn tại sau khi đóng ứng dụng; **Flow/StateFlow** chuyển thay đổi dữ liệu đến giao diện; **ViewModel** giữ logic và UI state ngoài thành phần hiển thị; **WorkManager** phù hợp với công việc nền có thể trì hoãn, chẳng hạn đồng bộ khi mạng khả dụng. Những thành phần đó cần được thiết kế và kiểm thử riêng. Trong bài này, điều quan trọng nhất là bạn đã biết cách tạo, hiển thị và cập nhật một màn hình Android đầu tiên bằng Kotlin và Jetpack Compose.
