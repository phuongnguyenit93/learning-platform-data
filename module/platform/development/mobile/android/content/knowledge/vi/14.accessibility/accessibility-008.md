# Chạy kiểm tra tiếp cận tự động rồi đối chiếu bằng thao tác thật

Trong ứng dụng ghi chú Android xây dựng bằng **Kotlin và Jetpack Compose**, một giao diện có thể trông đẹp và dễ dùng bằng mắt nhưng lại rất khó thao tác qua **TalkBack**, bàn phím, Switch Access hoặc khi cỡ chữ tăng lớn. Chẳng hạn, nút hình thùng rác thiếu nhãn, trạng thái ghim chỉ đổi màu, thông báo lỗi lưu không được đọc hoặc nút Hoàn tác trên Snackbar khó tìm. Kiểm thử đơn thuần rằng màn hình “hiển thị bình thường” không phát hiện hết những lỗi này.

Bài thuộc chương **Khả năng tiếp cận** hướng dẫn một quy trình có thể lặp lại: **chạy kiểm tra tự động để phát hiện vấn đề có thể đo và sau đó đối chiếu bằng thao tác thật**. Ngữ cảnh xuyên suốt là ứng dụng ghi chú Compose dùng ViewModel/StateFlow, Room để lưu cục bộ và WorkManager để đồng bộ khi mất mạng. Tính tiếp cận cần áp dụng không chỉ cho hình thức của nút bấm, mà cả thông điệp phản ánh **trạng thái nghiệp vụ thực tế**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **khả năng** và **giới hạn** của kiểm tra tiếp cận tự động, phân biệt nó với kiểm thử tương tác bằng công nghệ hỗ trợ.
2. Dùng **Accessibility Scanner** trên thiết bị để kiểm tra các trạng thái màn hình và đọc các gợi ý về nhãn, vùng chạm, độ tương phản mà công cụ hỗ trợ.
3. Viết **Compose UI tests** kiểm tra semantics, hành động click và trạng thái toggle của các điều khiển quan trọng.
4. Kiểm tra lại cùng một hành trình người dùng bằng **TalkBack**, bàn phím/D-pad, Switch Access khi có điều kiện, cỡ chữ lớn và chế độ phóng to.
5. Ghi nhận, ưu tiên, sửa và xác minh lại các lỗi tiếp cận với bằng chứng cụ thể.

**Điều kiện:** dự án có AndroidX Compose Material 3, Compose UI Test, một thiết bị/emulator có thể cài ứng dụng và Android Studio/ADB. Việc bật Accessibility Scanner, TalkBack và một số khả năng của công cụ có thể khác theo thiết bị và phiên bản; đối chiếu giao diện thực tế thay vì dựa vào một đường dẫn cài đặt cố định.

## 2. Tự động hóa tìm lỗi gì, con người cần kiểm chứng gì?

Kiểm tra tự động thường có hiệu quả với những quy tắc có thể kiểm tra bằng cấu trúc hoặc phép đo: có nhãn mô tả, node có thể tương tác, vùng chạm quá nhỏ, một số vấn đề tương phản. Nó cũng có thể chạy đi chạy lại sau mỗi thay đổi UI để phát hiện hồi quy. Tuy nhiên, **kết quả kiểm tra tự động đạt không chứng minh ứng dụng đã tiếp cận được với mọi người dùng**.

| Vấn đề | Bằng chứng có thể lấy tự động | Cần đối chiếu bằng thao tác thật |
| --- | --- | --- |
| Nút Xóa | Node có tên, có hành động click. | TalkBack nói rõ xóa **ghi chú nào**, không chỉ “Nút”. |
| Công tắc ghim | Node có trạng thái bật/tắt và thao tác toggle. | Người dùng nghe được tên, vai trò, trạng thái và đổi được giá trị. |
| Vùng chạm | Scanner có thể cảnh báo vùng tương tác quá nhỏ. | Dùng ngón tay, công tắc hoặc bàn phím có kích hoạt nhầm không? |
| Chữ và nền | Scanner có thể gợi ý tương phản kém tại một số vị trí. | Chế độ sáng/tối, dynamic color, chữ lớn có còn đọc được? |
| Thông báo đã lưu | UI test thấy text “Đã lưu trên thiết bị”. | TalkBack có nhận biết **đúng thời điểm** và không bị đọc lặp? |
| Thứ tự focus | Test có thể kiểm tra node tồn tại và có thể click. | Vuốt qua các mục có theo thứ tự hợp lý, không bỏ sót hành động? |
| Hoàn tác xóa | UI test click nút Hoàn tác và kiểm tra callback. | Người dùng công nghệ hỗ trợ có đủ thời gian tìm và nhấn nút? |

**Hai lớp kiểm tra bổ sung cho nhau:** automated giúp phát hiện nhanh và kiểm soát hồi quy; manual giúp trả lời câu hỏi quan trọng hơn: **người dùng có hiểu và hoàn thành được việc cần làm hay không?**

## 3. Xác định một hành trình dùng để kiểm tra cả hai cách

Thay vì chỉ quét một screenshot, hãy chọn **cùng một tác vụ có điểm đầu, kết quả và trạng thái trung gian rõ ràng**:

> Trong Danh sách ghi chú, tìm “Kế hoạch offline”, mở Chi tiết, bật Ghim, sửa tiêu đề, nhấn Lưu, kiểm tra trạng thái “Đã lưu trên thiết bị”, quay lại Danh sách, xóa ghi chú rồi nhấn Hoàn tác.

Điểm cần quan sát:

1. **Nhận diện:** tiêu đề ghi chú, nhãn Ghim/Xóa và tên trường nhập đủ ngữ cảnh.
2. **Tương tác:** tất cả nút cần dùng đều có thể nhận focus và kích hoạt.
3. **Phản hồi:** trạng thái ghim, đang lưu, đã lưu, lỗi lưu và chờ đồng bộ được diễn đạt bằng text/semantics, không chỉ bằng màu hay hiệu ứng.
4. **Hoàn tác:** thông điệp Snackbar và nút Hoàn tác có thể tìm, đọc, kích hoạt; dữ liệu được khôi phục thực sự.
5. **Đồng bộ:** nếu Room đã lưu nhưng WorkManager còn chờ mạng, UI không nói sai rằng máy chủ đã đồng bộ.

Chuẩn bị cả **bản ghi tên ngắn, tên dài và các trạng thái thành công/lỗi**. Một scan ở trang danh sách mặc định không thể phát hiện vấn đề chỉ xuất hiện khi Snackbar đang mở hoặc khi font scale lớn.

## 4. Bước A: quét màn hình bằng Accessibility Scanner

**Accessibility Scanner** là công cụ hỗ trợ phân tích giao diện Android và đưa ra các gợi ý về khả năng tiếp cận. Công cụ hoạt động trên những màn hình/trạng thái được chọn kiểm tra, thường cần người kiểm thử kích hoạt quét trên thiết bị. Nó **không tự hiểu mọi hành trình nghiệp vụ**.

### 4.1. Quy trình thao tác

1. Trên thiết bị được phép dùng để thử nghiệm, cài công cụ và bật quyền/dịch vụ tiếp cận cần thiết theo hướng dẫn của hệ thống. Tên mục trong Settings có thể khác nhau giữa Android và hãng thiết bị.
2. Mở app tại **Danh sách ghi chú**, với dữ liệu có một ghi chú dài, một ghi chú đã ghim và một ghi chú chưa ghim.
3. Kích hoạt **Scan/Quét** qua giao diện Scanner. Xem danh sách vấn đề/gợi ý và vùng trên màn hình được đánh dấu.
4. Ghi lại ảnh chụp, thông báo của công cụ, màn hình, biến thể UI, cấu hình thiết bị và tình trạng dữ liệu. Không chỉ chép dòng “có 3 lỗi”.
5. Quét tiếp màn hình **Chi tiết**, trạng thái **Đang lưu**, **Lỗi lưu**, và màn có **Snackbar Hoàn tác**. Lặp lại với dark theme hoặc font scale lớn khi cần.
6. Phân loại từng gợi ý thành **lỗi xác nhận**, **cần kiểm tra thêm** hoặc **trường hợp phù hợp có giải thích**; sau đó đối chiếu với thao tác thật.

| Gợi ý từ công cụ | Ví dụ trong ứng dụng ghi chú | Hướng điều tra |
| --- | --- | --- |
| Thiếu nhãn điều khiển | Nút thùng rác chỉ có icon, không có tên hành động. | Thêm text hoặc content description có nghĩa cho **nút**. |
| Vùng tương tác nhỏ | Icon Xóa có hình 24.dp nhưng hit target cũng quá nhỏ. | Dùng component Material thích hợp hoặc mở rộng vùng chạm; kiểm tra mục tiêu chạm thực. |
| Tương phản không đủ | Thời gian cập nhật quá nhạt trên nền thẻ. | Kiểm tra màu thực tế, kích cỡ chữ, theme và trạng thái. |
| Hai target quá gần | Ghim và Xóa đặt sát nhau gây chạm nhầm. | Tăng khoảng cách hoặc điều chỉnh bố cục. |
| Ảnh thiếu mô tả | Hình minh họa được quét như nội dung nhưng không có nhãn. | Xác định ảnh mang ý nghĩa hay chỉ trang trí; tránh nhãn vô ích cho trang trí. |

Một số mốc tham khảo: Android thường khuyến nghị **vùng mục tiêu chạm khoảng 48.dp hoặc lớn hơn**; với tiêu chí tương phản chữ theo WCAG AA trong điều kiện áp dụng, tỷ lệ thường dùng là **4,5:1** cho chữ thông thường và **3:1** cho chữ lớn. Đây là các tiêu chí thuộc **những ngữ cảnh khác nhau**, không phải một bộ quy tắc Scanner có thể áp lên mọi pixel. Một icon 24.dp vẫn có thể có hit target 48.dp; hãy đo **vùng tương tác**, không chỉ kích thước hình vẽ.

**Giới hạn quan trọng:** scanner có thể bỏ sót thứ tự đọc không hợp lý, nội dung được thông báo sai thời điểm, hành vi điều hướng khó hiểu hoặc lỗi xuất hiện sau nhiều bước. Không có cảnh báo **không đồng nghĩa** mọi công nghệ hỗ trợ đều dùng được.

## 5. Bước B: kiểm tra Compose semantics bằng UI test

Trong Jetpack Compose, **semantics tree** chứa thông tin để công nghệ hỗ trợ và test truy cập tới nội dung UI: văn bản, content description, trạng thái, vai trò và hành động. Semantics có thể được **gộp** giữa cha và con nên số node có thể khác số Composable. Một nút icon-only được vẽ trên màn hình nhưng không có nhãn có nghĩa là dấu hiệu cần xem xét.

### 5.1. Một component có nhãn và trạng thái

Ví dụ sau tạo thẻ ghi chú dùng `TextButton` có nhãn “Xóa ghi chú [tên]” và một `Switch` có tên “Ghim ghi chú”. Đây là component UI thuần túy, không trực tiếp gọi Room hay WorkManager:

```kotlin
// AccessibleNoteCard.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun AccessibleNoteCard(
    title: String,
    isPinned: Boolean,
    onPinnedChange: (Boolean) -> Unit,
    onDeleteRequested: () -> Unit,
    modifier: Modifier = Modifier
) {
    Card(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = title,
                modifier = Modifier.semantics { heading() }
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("Ghim ghi chú", modifier = Modifier.weight(1f))
                Switch(
                    checked = isPinned,
                    onCheckedChange = onPinnedChange,
                    modifier = Modifier.semantics {
                        contentDescription = "Ghim ghi chú"
                    }
                )
            }
            TextButton(onClick = onDeleteRequested) {
                Text("Xóa ghi chú $title")
            }
        }
    }
}
```

`heading()` mô tả một điểm cấu trúc có thể được công nghệ hỗ trợ dùng để duyệt theo heading. Không đánh dấu mọi nhãn in đậm là heading. `Switch` của Material đã có semantics về trạng thái bật/tắt; `contentDescription` ở đây là **tên chức năng**, không phải chữ “Đã ghim” cố định.

Trong giao diện thật, Text đứng cạnh Switch và content description có thể khiến TalkBack đọc lặp hoặc tạo thêm điểm focus. Nếu gặp vấn đề, có thể thiết kế **cả hàng thành một target toggleable** và không để Switch con có vùng kích hoạt riêng; nhưng phải **kiểm tra lại** semantics và cách TalkBack đọc sau thay đổi.

### 5.2. Test chạy tự động trên Android

Ví dụ Compose UI Test dưới đây kiểm tra nhãn nút Xóa, khả năng kích hoạt và trạng thái công tắc trước/sau khi bật:

```kotlin
// AccessibleNoteCardTest.kt - src/androidTest
package com.example.notes.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class AccessibleNoteCardTest {
    @get:Rule val composeRule = createComposeRule()

    @Test fun deleteButtonIsNamedAndClickable() {
        var wasRequested = false
        composeRule.setContent {
            MaterialTheme {
                AccessibleNoteCard(
                    title = "Kế hoạch offline",
                    isPinned = false,
                    onPinnedChange = {},
                    onDeleteRequested = { wasRequested = true }
                )
            }
        }
        composeRule.onNodeWithText("Xóa ghi chú Kế hoạch offline")
            .assertIsDisplayed()
            .assertHasClickAction()
            .performClick()
        composeRule.runOnIdle { assertTrue(wasRequested) }
    }

    @Test fun switchExposesCheckedState() {
        composeRule.setContent {
            var pinned by remember { mutableStateOf(false) }
            MaterialTheme {
                AccessibleNoteCard(
                    title = "Kế hoạch offline",
                    isPinned = pinned,
                    onPinnedChange = { pinned = it },
                    onDeleteRequested = {}
                )
            }
        }
        composeRule.onNodeWithContentDescription("Ghim ghi chú")
            .assertIsOff()
            .performClick()
        composeRule.onNodeWithContentDescription("Ghim ghi chú")
            .assertIsOn()
    }
}
```

Khi test không tìm được node do semantics đã gộp, kiểm tra cây bằng:

```kotlin
composeRule.onRoot().printToLog("A11ySemantics")
```

Với một số matcher có tham số `useUnmergedTree = true`, bạn có thể quan sát cây chưa gộp, nhưng đừng đổi tham số chỉ để làm test qua mà bỏ qua việc công nghệ hỗ trợ **thực sự nhìn thấy node nào**.

**Test chứng minh điều gì?** Nút có tên, có action và Switch công khai trạng thái; **test chưa chứng minh** vùng chạm đủ lớn, contrast tốt, thứ tự đọc tự nhiên hay Snackbar được đọc đúng lúc. Đây là lý do phải có bước Scanner và TalkBack.

### 5.3. Đưa kiểm tra vào quy trình phát triển

- Chạy Compose UI tests ở những màn hình có thao tác quan trọng mỗi khi sửa semantics hoặc giao diện.
- Dùng fake dữ liệu/ViewModel để tái hiện trạng thái ghim, lưu lỗi, đang đồng bộ và Snackbar.
- Quét Scanner trên những trạng thái nhìn thấy được, không chỉ khi vừa mở ứng dụng.
- Có những thư viện tích hợp kiểm tra accessibility tự động với Espresso/Android Accessibility Test Framework; khi dùng với Compose phải xác minh **khả năng hỗ trợ của phiên bản bộ công cụ**, không giả định cấu hình cho Android View tự động kiểm tra toàn bộ Compose semantics.
- Ghi rõ **phạm vi** test trong báo cáo: một test `assertHasClickAction` không đồng nghĩa kiểm tra mọi tiêu chí tiếp cận.

Ví dụ lệnh tham khảo trên Windows (không thực thi ở bài viết này):

```powershell
# Tại thư mục gốc, với AndroidTest và thiết bị đã được cấu hình.
.\gradlew.bat :app:connectedDebugAndroidTest
```

Thay `:app` hoặc variant khi dự án khác cấu hình mẫu. Chạy instrumentation tests cần thiết bị/emulator và các dependency test phù hợp.

## 6. Bước C: đối chiếu cùng luồng bằng TalkBack

Bật TalkBack trong **Cài đặt → Khả năng tiếp cận** theo giao diện của thiết bị. Trên nhiều cấu hình, **vuốt phải/trái** để duyệt phần tử tiếp theo/trước đó và **chạm đúp** để kích hoạt phần tử có focus. Thao tác cụ thể có thể thay đổi theo thiết lập và phiên bản.

### 6.1. Kịch bản kiểm thử thủ công

1. Từ Danh sách, duyệt từng ghi chú. **Ghi lại nguyên văn phần được đọc**, xem tiêu đề nào là heading, điều khiển nào có nhãn chung chung hoặc bị lặp.
2. Tìm “Kế hoạch offline”, mở màn Chi tiết. Xác nhận focus không mắc vào node đã bị loại khỏi màn hình.
3. Tìm điều khiển **Ghim ghi chú**: nghe vai trò, trạng thái, đổi trạng thái rồi kiểm tra công nghệ hỗ trợ thông báo hoặc cho phép đọc lại giá trị mới.
4. Sửa tiêu đề trong ô nhập. Nhãn “Tiêu đề” phải được liên kết với trường; dùng được bàn phím phần mềm cùng TalkBack.
5. Bấm **Lưu** và nghe trạng thái. Nếu lưu cục bộ thành công, thông điệp phải tương ứng “Đã lưu trên thiết bị”; nếu đồng bộ WorkManager chưa xong thì không được nói “Đã đồng bộ trên mọi thiết bị”.
6. Trở về Danh sách, tìm nút **Xóa ghi chú Kế hoạch offline**, kích hoạt và tìm Snackbar có nút **Hoàn tác**. Xác nhận người dùng đủ khả năng truy cập hành động trước khi cơ hội kết thúc.
7. Lặp lại khi mất mạng hoặc khi ViewModel phát lỗi lưu. Người dùng công nghệ hỗ trợ phải phân biệt được lỗi và cách xử lý tiếp theo.

Đừng báo “TalkBack PASS” chỉ từ việc nghe một số nhãn. Hãy ghi **nội dung được đọc, vị trí focus, thao tác cần thực hiện và kết quả nghiệp vụ**. Một nút có content description vẫn có thể gây lỗi sử dụng nếu mô tả quá chung hoặc thứ tự focus khiến người dùng bỏ qua nó.

### 6.2. Các lỗi chỉ lộ rõ khi thao tác thật

| Điều người dùng nghe/gặp | Vấn đề tiềm ẩn | Cách xử lý |
| --- | --- | --- |
| Mọi nút đều được đọc “Xóa”. | Thiếu đối tượng cần xóa. | Dùng nhãn có ngữ cảnh hoặc nhóm semantics đủ rõ. |
| Thẻ ghi chú phải vuốt qua nhiều điểm focus trang trí. | Cây semantics phân mảnh, lặp vô ích. | Xem xét nhóm/merge semantics hợp lý nhưng giữ action độc lập. |
| “Ghim” đọc hai lần, hai điểm focus cùng thao tác. | Text và Switch bị cấu hình trùng. | Điều chỉnh cấu trúc thành một target toggleable khi thích hợp. |
| Màu đổi thành công nhưng TalkBack không thông báo. | Trạng thái chỉ thể hiện qua màu/animation. | Cung cấp text hoặc semantics trạng thái cập nhật. |
| Snackbar hiện nhưng khó tìm Hoàn tác. | Thời gian ngắn, thứ tự focus bất lợi hoặc action quá nhỏ. | Kiểm tra thời lượng, hỗ trợ truy cập và cân nhắc Thùng rác dài hạn. |
| Mở/đóng Chi tiết khiến focus nhảy vô lý. | Điều hướng chưa xử lý vị trí focus có ý nghĩa. | Kiểm tra focus sau điều hướng và thiết kế điểm quay lại hợp lý. |

Các API `Modifier.semantics`, `clearAndSetSemantics`, `mergeDescendants` có thể giúp điều chỉnh cấu trúc đọc. Tuy nhiên, **`clearAndSetSemantics` có thể ẩn semantics của con**; không dùng nó để “dọn” toàn bộ thẻ chứa nhiều hành động rồi vô tình làm TalkBack mất nút Xóa hoặc Ghim.

## 7. Bước D: bàn phím, Switch Access và cỡ chữ lớn

**TalkBack không đại diện cho mọi phương thức truy cập.** Người dùng có thể dùng bàn phím ngoài, D-pad, công tắc hoặc thiết lập phóng to.

### 7.1. Bàn phím vật lý hoặc D-pad

1. Kết nối bàn phím hoặc dùng tính năng nhập phím của emulator; thử **Tab/Shift+Tab** và phím mũi tên theo hành vi thiết bị.
2. Kiểm tra thứ tự focus từ danh sách đến các nút Xóa/Ghim rồi đến thanh công cụ, form và Snackbar.
3. Dùng Enter/Space theo thành phần để kích hoạt thao tác; không nên bắt người dùng phải dùng một cử chỉ vuốt chính xác nếu còn đường thay thế.
4. Quan sát focus có **nhìn rõ** không và có bị che bởi bàn phím ảo, Snackbar, dialog hoặc một overlay khác không.
5. Mở/đóng hộp thoại hoặc chuyển màn hình để xác minh focus không mắc ở thành phần đã rời composition.

Nếu cần điều chỉnh, Compose có các API về focus như `focusRequester` và `focusProperties`, nhưng hãy ưu tiên cấu trúc layout/semantics hợp lý trước; thay đổi focus có thể ảnh hưởng tới bàn phím và công nghệ hỗ trợ theo những cách khác nhau.

### 7.2. Switch Access

Nếu thiết bị có Switch Access hoặc phương thức điều khiển tương tự, thử chọn và kích hoạt các mục trong hành trình. Mục tiêu là không đòi hỏi **chạm chính xác**, long press hoặc thao tác kéo thả không có phương án thay thế. Kiểm thử bàn phím hữu ích nhưng **không thay thế hoàn toàn** kiểm thử Switch Access vì cách hệ thống xác định target có thể khác nhau.

### 7.3. Font scale lớn, magnification, theme và cửa sổ hẹp

Thử cỡ chữ lớn (chẳng hạn 150–200% nếu thiết bị hỗ trợ), chế độ tối/sáng, xoay ngang và chia đôi màn hình:

- Tiêu đề dài được xuống dòng hoặc trình bày có chủ đích, không che nút Xóa/Lưu.
- Thông báo xác thực form vẫn đọc được khi bàn phím mở.
- Khi phóng to, có thể tìm lại vị trí nút và focus.
- Text không bị chặn bởi chiều cao cố định; dùng typography phù hợp, layout theo constraints thay vì pixel cứng.
- Màu ghim, thành công và lỗi luôn có **nhãn hoặc trạng thái bổ sung**, không chỉ dấu hiệu màu.

Vùng chạm có thể đủ lớn mà chữ vẫn bị cắt; ngược lại icon nhìn nhỏ có thể nằm trong target lớn. Kiểm tra **toàn bộ tương tác**, không đo một thuộc tính rồi kết luận tất cả đã đúng.

## 8. Sửa Compose UI/semantics dựa trên lỗi được xác nhận

### 8.1. Icon-only button phải có tên chức năng

Với nút chỉ có hình thùng rác, đặt label cho **điều khiển** và xem icon bên trong như trang trí:

```kotlin
@Composable
fun DeleteNoteIconButton(
    title: String,
    onDeleteRequested: () -> Unit
) {
    IconButton(
        onClick = onDeleteRequested,
        modifier = Modifier.semantics {
            contentDescription = "Xóa ghi chú $title"
        }
    ) {
        Icon(
            imageVector = Icons.Default.Delete,
            contentDescription = null
        )
    }
}
```

Đoạn trên cần import `Icon`/`IconButton` từ Material 3, `Modifier`, semantics và Material Icons tương ứng; một số icon yêu cầu thêm dependency icon. Khi nút đã có tên đầy đủ, đặt `contentDescription = null` cho icon **thuần trang trí** giúp tránh đọc lặp. Nhưng với ảnh chứa thông tin độc lập, không ẩn ý nghĩa chỉ để công cụ quét ngừng cảnh báo.

### 8.2. Trạng thái mới phải được thông báo

Ví dụ khi Room xác nhận lưu thành công, một vùng trạng thái có thể dùng semantics **live region** để hỗ trợ công nghệ đọc màn hình:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun SaveStatusText(message: String) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
```

`LiveRegionMode.Polite` cho biết thông điệp nên được hệ thống công nghệ hỗ trợ xử lý một cách ít ngắt quãng hơn. **Không có bảo đảm** mọi phiên bản TalkBack đều đọc đúng cùng lúc; phải thử. Đừng dùng live region cho văn bản cập nhật mỗi frame, đếm ngược liên tục hoặc mỗi thao tác gõ phím, vì có thể làm quá tải thông báo.

### 8.3. Trạng thái ghim cần có tên và giá trị

Một `Switch` có semantics checked/unchecked; hãy cấp nhãn thể hiện *đối tượng điều khiển* (ví dụ “Ghim ghi chú”) và tránh nhãn tĩnh “Đã ghim” khi nó có thể trở thành “Chưa ghim”. Nếu toàn bộ hàng có thể click để bật ghim, đừng vô tình tạo hai vùng click có semantics cạnh tranh. Dùng một target toggleable rõ ràng và kiểm tra lại bằng cả semantics test và TalkBack.

## 9. Viết báo cáo phát hiện và xác minh lại

Một lỗi tiếp cận cần được mô tả bằng **kết quả thực tế và cách tái hiện**, không chỉ là một cảnh báo trích từ công cụ:

| Trường | Ví dụ ghi nhận |
| --- | --- |
| Mã lỗi | `A11Y-NOTE-001` |
| Môi trường | Android/emulator phiên bản đã ghi cụ thể, theme sáng, font scale mặc định |
| Màn hình và dữ liệu | Danh sách, ghi chú “Kế hoạch offline” |
| Nguồn phát hiện | Scanner gợi ý nhãn thiếu; manual TalkBack xác nhận |
| Bước tái hiện | Mở Danh sách → bật TalkBack → vuốt tới nút thùng rác |
| Kết quả thực tế | TalkBack chỉ đọc “Nút”, không xác định hành động và đối tượng |
| Kết quả mong đợi | Nút được đọc có nghĩa, chẳng hạn “Xóa ghi chú Kế hoạch offline”, kích hoạt được |
| Mức ảnh hưởng | Cao: người dùng khó nhận biết thao tác phá hủy |
| Cách sửa | Thêm semantics cho control, tránh nhãn trùng của icon con |
| Bằng chứng kiểm tra lại | Compose UI test pass, quét lại cảnh, TalkBack đọc đúng sau sửa |

Khi ghi thông tin môi trường, **ghi phiên bản Android, app build, thiết bị thật**, không để nguyên nhãn ví dụ. Chỉ lưu ảnh/log có nội dung phù hợp chính sách dữ liệu; tránh xuất các ghi chú cá nhân hoặc token xác thực lên hệ thống theo dõi lỗi.

### 9.1. Ưu tiên sửa

- **Chặn hoàn thành tác vụ:** không thể kích hoạt Lưu/Xóa/Hoàn tác, không thể focus trường nhập. Cần ưu tiên cao.
- **Sai ý nghĩa nghiệp vụ:** lưu lỗi nhưng đọc thành công; đồng bộ đang chờ nhưng nghe “đã đồng bộ”; nút Xóa không rõ đối tượng. Ưu tiên cao.
- **Gây khó khăn nhưng có đường thay thế:** thứ tự focus vòng vèo, label lặp, vùng chạm khó chọn; ưu tiên theo mức ảnh hưởng.
- **Cảnh báo cần xác minh:** ảnh trang trí không có nhãn vì được ẩn có chủ đích; ghi bằng chứng quyết định thay vì tự động “sửa” sai.

Sau khi sửa phải chạy lại **cùng hành trình, cùng trạng thái UI**, rồi kiểm tra thêm theme và font scale liên quan. “CI xanh” nhưng thao tác thật còn thất bại chưa phải đóng lỗi.

## 10. Quy trình tích hợp kiểm tra tiếp cận

```text
Chọn hành trình nghiệp vụ và trạng thái UI cần kiểm tra
    ↓
Chuẩn bị dữ liệu (ghi chú dài, ghim, lưu lỗi, Snackbar)
    ↓
Chạy Compose UI tests: semantics + hành động + trạng thái
    ↓
Quét Accessibility Scanner ở từng trạng thái quan trọng
    ↓
Phân loại và lưu bằng chứng cảnh báo
    ↓
Làm lại cùng tác vụ bằng TalkBack / bàn phím / font lớn
    ↓
Sửa đúng nguyên nhân (semantics, layout, thông điệp, focus)
    ↓
Test tự động + quét + thao tác lại
    ↓
Đóng lỗi bằng evidence, thêm regression test
```

Ranh giới trách nhiệm trong kiến trúc ứng dụng ghi chú:

- **Compose**: nhãn, role/state semantics, hành động, focus, layout, hiển thị loading/lỗi và thông điệp tiếp cận.
- **ViewModel/StateFlow**: state có nghĩa như `isPinned`, `saveStatus`, `syncStatus`; UI nhận giá trị và gửi callback yêu cầu.
- **Room/repository**: kết quả đã lưu cục bộ, trạng thái xóa/khôi phục thực tế.
- **WorkManager**: công việc đồng bộ bền vững khi offline/nền; UI mô tả chờ, thất bại hoặc thành công theo kết quả xác nhận.
- **Kiểm thử tự động**: đảm bảo các hợp đồng dễ assert không hồi quy.
- **Kiểm thử thao tác thật**: đảm bảo người dùng công nghệ hỗ trợ **hiểu và làm được** toàn bộ nhiệm vụ.

Đặc biệt, khi người dùng bấm Lưu, `StateFlow` có thể chuyển `Saving → SavedLocally` trong khi WorkManager vẫn `QueuedForSync`. Đối với TalkBack, thông báo “Đã lưu trên thiết bị, chờ đồng bộ” hữu ích và chính xác hơn một animation đổi màu không có lời giải thích.

## 11. Bài thực hành và gợi ý tự đối chiếu

**Bối cảnh:** `NotesScreen` hiển thị ba ghi chú từ ViewModel/`StateFlow`. Một ghi chú có tiêu đề dài; mỗi item có nút icon Xóa và công tắc Ghim. Xóa sẽ hiện Snackbar “Đã xóa ghi chú” cùng hành động Hoàn tác. Room giữ trạng thái bản ghi, WorkManager xử lý đồng bộ nền.

**Yêu cầu:**

1. Chọn **hai trạng thái màn hình** cần Accessibility Scanner quét; liệt kê **ít nhất bốn** loại thông tin/cảnh báo cần ghi lại. Nêu giới hạn nếu scanner không phát hiện vấn đề.
2. Viết Compose UI test tìm nút Xóa bằng nhãn có ngữ cảnh, assert click rồi kiểm tra callback; kiểm tra công tắc Ghim công khai trạng thái trước/sau khi nhấn.
3. Dùng TalkBack thực hiện **tìm ghi chú → ghim → xóa → hoàn tác**. Ghi lời được đọc cho từng bước; tìm ít nhất một vấn đề mà UI test có thể bỏ sót.
4. Lặp lại bằng bàn phím/D-pad, font scale lớn và dark theme. Xác định thứ tự focus, vùng chạm, chữ và hành động có còn sử dụng được không.
5. Giả sử scanner báo nút Xóa có vùng chạm quá nhỏ nhưng Compose UI test vẫn pass. Giải thích tại sao hai kết quả này **không mâu thuẫn** và nêu biện pháp sửa.
6. Viết báo cáo lỗi đầy đủ gồm môi trường, trạng thái, bước tái hiện, kết quả thực tế/kỳ vọng, chứng cứ tự động, chứng cứ manual và tiêu chí đóng lỗi.

### Gợi ý tự đối chiếu

| Nội dung | Hướng trả lời đúng |
| --- | --- |
| Scanner | Kiểm tra một số quy tắc về nhãn/vùng chạm/tương phản trên **cảnh đã quét**, không chứng minh toàn app accessible. |
| Compose UI test | Kiểm tra semantics, action và checked state; không tự kiểm tra thứ tự đọc TalkBack hay mọi thuộc tính hình học. |
| TalkBack | Nghe tên/role/state rõ, focus hợp lý, thực hiện được Ghim/Xóa/Hoàn tác và biết kết quả cuối. |
| Kết quả scan khác test | Test click pass vì control có hành động nhưng **vùng chạm** vẫn nhỏ; cần sửa hit target và quét lại. |
| Font lớn và bàn phím | Nội dung quan trọng không bị cắt, thứ tự focus dùng được, hành động không phụ thuộc chạm chính xác. |
| WorkManager chưa đồng bộ | UI thông báo “Đã lưu trên thiết bị”/“Chờ đồng bộ”, không tự công bố thành công ở server. |
| Tiêu chí hoàn thành | Sửa nguyên nhân, UI test pass, scanner được chạy lại **và** người kiểm thử hoàn thành cùng hành trình bằng công nghệ hỗ trợ. |

**Kết luận:** chạy kiểm tra tự động là bước tốt để phát hiện sớm những lỗi có quy tắc và ngăn hồi quy; **đối chiếu bằng thao tác thật** là bước quyết định xem người dùng có thể hiểu và hoàn thành tác vụ không. Với Android/Jetpack Compose, kết hợp **Accessibility Scanner, Compose semantics tests, TalkBack, bàn phím và cỡ chữ lớn**; đồng thời mô tả trung thực trạng thái từ ViewModel, Room và WorkManager để cả nội dung lẫn hành động của ứng dụng đều tiếp cận được.
