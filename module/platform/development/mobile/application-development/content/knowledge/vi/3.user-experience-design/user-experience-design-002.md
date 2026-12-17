# Thiết kế thao tác một tay, vùng chạm và mức độ ưu tiên thông tin

Trong phát triển ứng dụng di động (`MOBILE_APPLICATION_DEVELOPMENT`), thiết kế trải nghiệm không dừng ở màu sắc và bố cục đẹp. Một màn hình còn phải **dễ nhìn, dễ chạm và dễ hoàn thành tác vụ** khi người dùng chỉ rảnh một tay, đang dùng màn hình nhỏ, phóng to chữ hoặc thao tác trong thời gian ngắn. Điều này ảnh hưởng trực tiếp đến cách thiết kế và kiểm thử ứng dụng Android/iOS, kể cả khi ứng dụng được viết bằng SDK gốc hay framework đa nền tảng.

Ba câu hỏi cần giải quyết đồng thời:

1. **Ngón cái có với tới được không?** Vị trí điều khiển có phù hợp với cách cầm máy và tư thế sử dụng không?
2. **Có chạm đúng được không?** Vùng nhận chạm có đủ lớn, tách biệt và phản hồi rõ ràng không?
3. **Có thấy đúng thông tin trước khi hành động không?** Nội dung nào cần được ưu tiên, nội dung nào có thể xem khi cần?

Không có một “vùng ngón cái tối ưu” cho mọi người. Kích thước bàn tay, tay thuận, chiều cao và chiều rộng màn hình, ốp điện thoại, tư thế và công nghệ hỗ trợ đều làm thay đổi khả năng với tới. Vì vậy, **quy tắc bố cục là giả thuyết ban đầu; kiểm thử trên thiết bị thật quyết định tính phù hợp**.

## 1. Mục tiêu học tập và bài toán xuyên suốt

Sau bài này, người học có thể:

- Phân tích hành trình thao tác một tay và xác định các điều khiển được dùng thường xuyên.
- Thiết kế vị trí điều hướng, nút hành động và nội dung theo tần suất, mức độ quan trọng và rủi ro thao tác nhầm.
- Phân biệt **kích thước biểu tượng nhìn thấy** với **vùng nhận chạm thực tế**; áp dụng hướng dẫn của Android và iOS.
- Thiết kế màn hình có thể thích ứng khi thay đổi kích thước chữ, bàn phím, chế độ hiển thị và kích thước màn hình.
- Kiểm tra thiết kế bằng tình huống thực tế, số liệu thao tác và hỗ trợ tiếp cận.

### Tình huống: danh sách công việc trên điện thoại

Giả sử nhóm phát triển ứng dụng **Nhật ký công việc** cho Android và iOS. Người dùng thường chỉ có một tay rảnh để mở danh sách, đánh dấu công việc đã xong hoặc thêm việc mới. Một mục hiển thị tiêu đề, thời hạn (nếu có) và trạng thái; thông tin mô tả dài chỉ cần khi mở chi tiết. Dữ liệu phải tiếp tục xem được khi không có mạng.

**Nhiệm vụ chính:** mở danh sách → xác định việc cần xử lý → đánh dấu hoàn thành hoặc nhấn “Thêm” → lưu thay đổi → nhận phản hồi. Các thao tác xóa, sửa ghi chú dài, chọn ảnh và cấu hình thông báo xảy ra ít hơn. Lấy tình huống này xuyên suốt để tránh việc tối ưu một nút riêng lẻ nhưng làm hỏng toàn bộ luồng sử dụng.

## 2. Hiểu vùng với tới của ngón cái

Khi giữ điện thoại bằng một tay, ngón cái thường tiếp cận một số vùng thuận lợi hơn các vùng khác. Trên điện thoại cỡ lớn, việc chạm nhiều lần vào góc trên cùng phía đối diện tay cầm có thể buộc người dùng đổi cách nắm hoặc dùng tay thứ hai. Điều này làm tăng thời gian, sự bất tiện và nguy cơ chạm nhầm.

Để bắt đầu phác thảo, có thể chia màn hình thành ba **vùng tương đối**:

| Vùng | Đặc điểm thường gặp | Quyết định thiết kế gợi ý |
|---|---|---|
| **Dễ tiếp cận** | Gần vị trí ngón cái trong tư thế cầm đang khảo sát; thường có phần màn hình dưới | Đặt điều khiển quan trọng, dùng thường xuyên nếu không gây xung đột với điều hướng hệ thống |
| **Cần với thêm** | Có thể chạm nhưng cần duỗi ngón cái hoặc điều chỉnh nhẹ tay cầm | Dành cho nội dung và thao tác ít thường xuyên hơn, vẫn phải dễ thấy |
| **Khó tiếp cận** | Xa đầu ngón cái; có thể yêu cầu đổi cách cầm | Tránh đặt **hành động bắt buộc, lặp lại liên tục** chỉ ở đây |

Đây **không phải ba dải ngang cố định**. Với người cầm tay phải, phần dưới bên phải có thể thuận tiện nhưng góc dưới sát cạnh cũng có thể khó chạm khi điện thoại rộng; với người cầm tay trái, hình dạng vùng thuận lợi thường đổi chiều. Khi cầm máy bằng hai tay, đặt máy trên bàn, dùng một tay hỗ trợ hoặc bật chế độ thao tác một tay của hệ điều hành, bản đồ với tới tiếp tục thay đổi.

### Từ vùng với tới đến bố cục cụ thể

- Đưa **đường đi đến tác vụ chính** về vùng dễ chạm: ví dụ điều hướng đáy, nút “Thêm” ở khu vực gần đáy hoặc một nút hành động nổi có vị trí được kiểm chứng.
- Giữ tiêu đề, nhãn ngữ cảnh và thông tin tham khảo ở phía trên nếu cần, nhưng không buộc người dùng thường xuyên chạm góc trên để hoàn thành việc cơ bản.
- Với các tác vụ gồm nhiều lựa chọn, **bottom sheet** có thể đưa tùy chọn về gần ngón cái hơn; phải bảo đảm sheet không bị che khi bàn phím mở và có cách đóng rõ ràng.
- Không mặc định đặt nút ở **góc dưới bên phải** là tốt cho tất cả người dùng. Kiểm tra cả tay trái, thiết bị rộng và trường hợp bàn phím hoặc thanh hệ thống đang hiện.
- Không che vùng dành cho cử chỉ hệ thống (vuốt về Home, Back, chuyển ứng dụng). Dùng cơ chế xử lý **safe area/insets** của nền tảng; tránh đặt nút sát mép dưới khi không có khoảng an toàn.

**Nguyên tắc:** ưu tiên khả năng với tới cho *hành động dùng nhiều và cần phản hồi nhanh*, nhưng vẫn phải bảo toàn chỗ đọc nội dung, tránh chạm nhầm và hỗ trợ cách thao tác khác.

## 3. Thiết kế vùng chạm: nhìn thấy nhỏ vẫn có thể chạm dễ

**Vùng chạm (touch target/hit area)** là phần giao diện thực sự nhận sự kiện nhấn. Nó không nhất thiết trùng kích thước biểu tượng nhìn thấy. Ví dụ, biểu tượng dấu cộng có thể rộng 24 đơn vị giao diện nhưng được đặt ở giữa một nút nhận chạm rộng 48 đơn vị.

| Nền tảng | Hướng dẫn kích thước cần cân nhắc | Cách hiểu đúng |
|---|---|---|
| **Android** | Tối thiểu khoảng **48 × 48 dp** cho vùng chạm của phần tử tương tác, theo hướng dẫn trợ năng Android | `dp` là đơn vị bố cục theo mật độ; biểu tượng trực quan có thể nhỏ hơn vùng bấm |
| **iOS** | Tối thiểu khoảng **44 × 44 pt** cho mục tiêu chạm, theo hướng dẫn thiết kế giao diện Apple | `pt` là point của hệ thống iOS; cần chừa khoảng hợp lý giữa các điều khiển |

Đây là **mốc thiết kế nền tảng để bắt đầu kiểm tra**, không phải phép đo đủ để khẳng định mọi người đều thao tác được. `dp`, `pt` và pixel vật lý là các hệ đơn vị khác nhau; không lấy số điểm ảnh trong ảnh chụp màn hình để kết luận trực tiếp. Với giao diện web trên điện thoại, tiêu chí kích thước mục tiêu của WCAG dùng **CSS pixel** và có các ngoại lệ riêng; không thay thế máy móc tiêu chí Android/iOS bằng số liệu web.

### Ví dụ: biểu tượng “Hoàn thành”

Thiết kế ban đầu có ô dấu tích `24 × 24 dp`, vùng chạm cũng chỉ `24 × 24 dp`. Khi người dùng bấm nhanh, họ dễ trượt sang tên công việc hoặc nút xóa bên cạnh.

Thiết kế sửa lại:

1. Giữ hình dấu tích đủ rõ về thị giác, chẳng hạn `24 × 24 dp`.
2. Bao hình trong vùng nhận chạm **ít nhất `48 × 48 dp` trên Android**; trên iOS dùng vùng nhận chạm **ít nhất `44 × 44 pt`**.
3. Bảo đảm các vùng nhận chạm **không đè nhau**; bố trí khoảng đệm hoặc tổ chức lại hàng nếu nút ở gần nhau.
4. Cho người dùng thấy phản hồi sau chạm (trạng thái dấu tích, nhãn “Đã hoàn thành”, thông báo có thể hoàn tác nếu phù hợp).
5. Đặt tên trợ năng rõ hành động và trạng thái, ví dụ “Đánh dấu hoàn thành: Chuẩn bị báo cáo” rồi “Đã hoàn thành: Chuẩn bị báo cáo”.

```text
Trước:  [✓] [Tên công việc................] [⋮]
         ^ vùng nhấn rất nhỏ

Sau:   [   ✓   ] [Tên công việc..........] [   ⋮   ]
         vùng chạm                 vùng chạm
         đủ lớn                    riêng biệt
```

Trong thiết kế “Sau”, hàng có thể cần cao hơn. Điều đó thường tốt hơn việc cố nhồi nhiều nút nhỏ vào cùng một hàng. Nếu cả hàng là một nút mở chi tiết, phải xác định **ranh giới giữa vùng chạm của hàng và nút dấu tích/menu**; tránh hai phần tử nhận cùng một thao tác ngoài ý muốn.

### Các quy tắc cần kiểm tra

- **Kích thước nhận chạm** đủ lớn theo nền tảng, kể cả với biểu tượng không có nhãn chữ.
- **Khoảng cách giữa các vùng chạm** đủ để thao tác chính xác; số lượng nút không quan trọng bằng việc không chồng lấn, không khó phân biệt.
- **Phản hồi ngay sau nhấn:** thay đổi trực quan, trạng thái, thông báo hoặc rung nhẹ khi thích hợp; không dựa duy nhất vào màu sắc hay rung.
- **Nhãn và vai trò trợ năng:** màn hình đọc được nút này làm gì; trạng thái bật/tắt được trình bày bằng ngữ nghĩa phù hợp.
- **Không giấu tính năng thiết yếu sau cử chỉ duy nhất:** vuốt ngang, nhấn giữ hay chạm hai lần phải có lựa chọn tương đương có thể khám phá.
- **Hành động nguy hiểm** như xóa dữ liệu hàng loạt cần phòng chống nhầm (hoàn tác hoặc xác nhận hợp lý), dù nút đã đủ lớn.

## 4. Mức độ ưu tiên thông tin: cho thấy điều người dùng cần quyết định

Vị trí dễ chạm không có nghĩa mọi thứ phải dồn xuống đáy màn hình. Một trải nghiệm tốt cần phân biệt **điều người dùng cần đọc** và **điều họ cần thao tác**. Mục tiêu là người dùng nhanh chóng trả lời được: “Tôi đang ở đâu?”, “Việc nào cần chú ý?”, “Tôi có thể làm gì tiếp?”.

### Ba tầng thông tin trong danh sách công việc

| Tầng | Người dùng cần biết | Ví dụ cách thể hiện |
|---|---|---|
| **Ưu tiên 1 — Ra quyết định ngay** | Công việc nào, trạng thái nào, hành động chính là gì | Tiêu đề rõ, trạng thái hoàn thành, thời hạn gần (nếu có), nút đánh dấu hoàn thành |
| **Ưu tiên 2 — Hiểu ngữ cảnh** | Vì sao cần làm, thông tin bổ trợ nào giúp chọn đúng | Nhãn dự án, dòng ghi chú ngắn, mức ưu tiên đã có nghĩa với người dùng |
| **Ưu tiên 3 — Chi tiết và cấu hình** | Nội dung dài, lịch sử, trường ít dùng, thao tác quản trị | Màn hình chi tiết, mục “Xem thêm”, menu ngữ cảnh có nhãn rõ |

Ưu tiên không đơn thuần là kích thước chữ. Nó hình thành từ **thứ tự hiển thị, khoảng trắng, vị trí, mức tương phản, nhãn, cách nhóm** và tính dễ truy cập của hành động. Cần kiểm tra cả trạng thái rỗng, lỗi, ngoại tuyến và lúc dữ liệu dài hơn dự kiến.

### Ví dụ sắp xếp một mục công việc

**Trước khi cải tiến:** hàng có bảy biểu tượng ngang nhau (xem, sửa, nhắc, chia sẻ, xóa, ghim, hoàn thành), tiêu đề bị cắt còn một vài ký tự, thời hạn nằm cuối danh sách và không phân biệt được với thông tin phụ.

**Sau khi cải tiến:** mỗi hàng có tiêu đề đủ dễ đọc, dấu trạng thái, hạn xử lý khi có; một nút hoàn thành rõ ràng và một nút mở chi tiết/menu cho thao tác hiếm. Người dùng chọn mục để xem ghi chú đầy đủ, chỉnh sửa hoặc xóa. Nếu danh sách lọc theo “Hôm nay”, tên màn hình và bộ lọc đang áp dụng phải được hiển thị rõ.

```text
┌─────────────────────────────────────────┐
│ Công việc hôm nay          [Tìm kiếm]    │  Ngữ cảnh, ít thao tác
│ [Tất cả]  [Chưa xong]  [Đã xong]        │  Bộ lọc có trạng thái rõ
├─────────────────────────────────────────┤
│ [ ✓ ]  Gửi báo cáo tuần                 │
│        Hạn: 16:00            [Chi tiết]  │  Tên và hạn là trọng tâm
├─────────────────────────────────────────┤
│ [ ○ ]  Kiểm tra bản dựng Android        │
│        Hạn: Ngày mai         [Chi tiết]  │
├─────────────────────────────────────────┤
│                                         │
│             Nội dung cuộn              │
│                                         │
├─────────────────────────────────────────┤
│ [Danh sách]          [ + Thêm công việc] │  Điều khiển thường dùng
└─────────────────────────────────────────┘
     ↑ chừa safe area và vùng cử chỉ hệ thống
```

Đây là **sơ đồ thông tin**, không phải kích thước cố định hay chỉ dẫn sao chép nguyên bố cục. Các nút cuối màn hình cần được bố trí trong thanh điều hướng/hành động thích hợp, được kiểm tra với insets và tránh chặn nội dung cuối danh sách khi cuộn. Với ứng dụng chỉ có một điểm đến chính, có thể dùng một nút thêm rõ ràng thay vì tạo thanh điều hướng không cần thiết.

### Lập thứ tự ưu tiên cho hành động

Đánh giá mỗi hành động theo ba chiều: **tần suất**, **mức quan trọng với tác vụ**, **hậu quả nếu chạm nhầm**.

| Hành động | Tần suất ví dụ | Hậu quả khi chạm nhầm | Thiết kế phù hợp |
|---|---|---|---|
| Đánh dấu hoàn thành | Cao | Thấp–trung bình nếu hoàn tác được | Vùng chạm rõ trên từng hàng, phản hồi tức thì, có thể hoàn tác |
| Thêm công việc | Cao | Thấp | Một nút chính dễ tìm, ở vùng dễ với tới |
| Lọc công việc | Trung bình | Thấp | Nhóm filter chip/tab rõ trạng thái lựa chọn; đủ vùng chạm |
| Xem mô tả dài | Trung bình | Thấp | Chạm vào hàng hoặc điều khiển mở chi tiết có nhãn |
| Đổi quyền thông báo | Thấp | Trung bình | Đặt trong luồng liên quan, giải thích ngữ cảnh; không yêu cầu trước khi cần |
| Xóa vĩnh viễn nhiều mục | Thấp | **Cao** | Tách khỏi thao tác thường dùng; có xác nhận/khôi phục theo khả năng |

Không để một nút phá hủy dữ liệu nằm cạnh nút hoàn thành cùng kích thước, hình thức và khoảng cách quá sát. Điều khiển “Xóa” vẫn cần đủ lớn, nhưng có thể xuất hiện ở màn hình chi tiết hoặc menu có ngữ cảnh để giảm khả năng kích hoạt nhầm.

## 5. Thiết kế toàn bộ hành trình một tay

Giả sử người dùng muốn thêm công việc “Gọi khách hàng”:

1. Mở danh sách và nhận ra nút **“Thêm công việc”** mà không phải tìm trong nhiều menu.
2. Chạm nút bằng ngón cái; mở biểu mẫu theo cơ chế phù hợp nền tảng (màn hình mới hoặc sheet).
3. Con trỏ vào ô tiêu đề; bàn phím xuất hiện. Người dùng nhìn thấy trường đang nhập và nút lưu, có cách cuộn nếu không đủ chỗ.
4. Nhập tiêu đề, bỏ qua trường tùy chọn; nhấn **Lưu** bằng vùng chạm đủ lớn.
5. Ứng dụng hiển thị phản hồi “Đã lưu”, quay về danh sách và hiển thị mục mới. Khi không có mạng, việc lưu cục bộ vẫn hoạt động.

### Những điểm dễ đứt gãy

- Nút “Thêm” ở góc trên xa tầm ngón cái, khiến người dùng phải chuyển tay cầm.
- Nút lưu bị bàn phím che, còn nút đóng lại ở góc đối diện; người dùng không thấy cách kết thúc.
- Biểu mẫu có quá nhiều trường bắt buộc ngay từ đầu; người dùng phải cuộn lâu để tìm nội dung chính.
- Ứng dụng báo “Đã lưu” khi dữ liệu thực tế chưa được ghi bền vững.
- Nhấn “Hoàn thành” rồi danh sách tự sắp xếp lại quá nhanh, khiến người dùng vô tình bấm nhầm mục kế tiếp.

### Cách xử lý

Giữ số trường tối thiểu để hoàn thành tác vụ; chuyển cấu hình ít dùng thành phần mở rộng. Thiết kế **nút Lưu có vị trí rõ khi bàn phím mở** và hoạt động phù hợp với cuộn nội dung, không cố định cứng tại tọa độ màn hình. Khi thay đổi vị trí mục sau thao tác hoàn thành, cân nhắc thông báo trạng thái, chuyển động có kiểm soát và cơ chế hoàn tác; đừng làm danh sách nhảy bất ngờ giữa lúc người dùng chuẩn bị chạm tiếp.

Một trải nghiệm dùng được bằng một tay không nhất thiết **chỉ dùng ngón cái**. Người dùng vẫn có thể chuyển tay, nói lệnh, dùng bàn phím ngoài hoặc trình đọc màn hình. Mục tiêu là giảm thao tác bắt buộc khó với tới mà không loại trừ các cách tương tác khác.

## 6. Nguyên tắc thích ứng Android và iOS

Các nền tảng có ngôn ngữ giao diện riêng. Dùng chung cấu trúc thông tin không có nghĩa sao chép vị trí từng pixel hoặc thay thế các thành phần hệ thống bằng bản giả lập.

### 6.1 Android

- Sử dụng các thành phần theo Material/Jetpack Compose hoặc View phù hợp, bảo đảm vùng chạm đủ lớn và vai trò trợ năng chính xác.
- Điều hướng đáy có thể phù hợp khi có một số ít điểm đến chính; không thêm thanh điều hướng chỉ để lấp chỗ trống.
- Tôn trọng **WindowInsets**, vùng thanh trạng thái, thanh điều hướng và chế độ edge-to-edge. Kiểm tra cả điều hướng cử chỉ và, nếu nằm trong phạm vi thiết bị hỗ trợ, điều hướng ba nút.
- Thử **font scaling**, bàn phím phần mềm, chế độ ngang, màn hình nhỏ và thiết bị gập/multi-window nếu thuộc nhóm máy cần hỗ trợ.
- Khi dùng hành động vuốt hoặc kéo, cung cấp đường thay thế có thể nhận biết được; kiểm tra với **TalkBack** và công cụ trợ năng.

Ví dụ Compose minh họa cách khai báo vùng tối thiểu và nhãn cho nút chỉ có biểu tượng; đây là đoạn trong thành phần Compose, cần các import Compose/Material tương ứng:

```kotlin
@Composable
fun AddTaskAction(onAddTask: () -> Unit) {
    IconButton(
        onClick = onAddTask,
        modifier = Modifier.sizeIn(
            minWidth = 48.dp,
            minHeight = 48.dp
        )
    ) {
        Icon(
            imageVector = Icons.Default.Add,
            contentDescription = "Thêm công việc"
        )
    }
}
```

`sizeIn` giúp thể hiện ràng buộc kích thước thành phần; vẫn phải kiểm tra vùng chạm cuối cùng trong bố cục thực, nhất là khi đặt bên trong hàng có nhiều phần tử tương tác. Nếu nút thực sự là nút “Thêm công việc” có chữ, ưu tiên nhãn hiển thị rõ thay vì chỉ dấu cộng mơ hồ.

### 6.2 iOS

- Dùng các thành phần SwiftUI/UIKit và mô hình điều hướng quen thuộc với iOS; xét **safe area** quanh home indicator, thanh trạng thái và thiết bị có vùng khuyết.
- Kích thước mục tiêu chạm nên đạt ít nhất khoảng **44 × 44 pt**, đồng thời kiểm tra khoảng cách và vùng bấm thực.
- Thử **Dynamic Type**, chế độ chữ đậm/tăng tương phản, VoiceOver và thay đổi cỡ màn hình; nội dung phải có khả năng tái bố cục.
- Khi dùng sheet, navigation stack và thao tác vuốt quay lại, vẫn phải cho người dùng nhận biết điểm hành động chính và đường trở về.

Ví dụ SwiftUI với nhãn văn bản và biểu tượng:

```swift
import SwiftUI

struct AddTaskAction: View {
    let onAddTask: () -> Void

    var body: some View {
        Button(action: onAddTask) {
            Label("Thêm công việc", systemImage: "plus")
                .frame(minWidth: 44, minHeight: 44)
                .padding(.horizontal, 12)
        }
        .buttonStyle(.borderedProminent)
    }
}
```

Kích thước tối thiểu trong ví dụ chỉ xử lý **một phần** yêu cầu. Các nút xung quanh, safe area, văn bản được phóng to, nội dung bị che và thứ tự VoiceOver vẫn phải kiểm tra trên màn hình hoàn chỉnh.

### 6.3 Nếu dùng Flutter hoặc React Native

Framework đa nền tảng có thể chia sẻ nhiều mã giao diện và logic, nhưng cần **đối chiếu tiêu chuẩn hai hệ điều hành**. Dùng vùng chạm đủ lớn theo nền tảng, lấy safe area/insets đúng cách, hỗ trợ scaling/accessibility và kiểm tra điều hướng cử chỉ riêng. Không giả định một khoảng `48` trong framework luôn tương đương `48 dp` Android hay `44 pt` iOS nếu chưa hiểu đơn vị và cơ chế layout mà framework dùng. Kiểm tra plugin thanh điều hướng, bàn phím, quyền truy cập, thông báo và sheet trên cả máy Android/iPhone thực.

## 7. Những trường hợp dễ bị bỏ qua

| Trạng thái hoặc bối cảnh | Rủi ro UX | Cách kiểm tra/thiết kế |
|---|---|---|
| **Bàn phím mở** | Nút Lưu bị che, nội dung không cuộn được | Kiểm tra thay đổi chiều cao vùng nhìn, tự cuộn đến trường đang nhập, nút xác nhận còn tiếp cận được |
| **Chữ được phóng lớn** | Nhãn vỡ, nút lấn nhau, mất văn bản quan trọng | Cho phép nhiều dòng; thử font scaling/Dynamic Type; tránh ép chiều cao cố định làm cắt nội dung |
| **Điện thoại rộng hoặc người dùng tay trái** | Nút góc dưới đối diện khó với | Thử cầm cả hai tay thuận; xem có cần thay vị trí hoặc mở đường thao tác tương đương |
| **Điều hướng bằng cử chỉ** | Nút sát đáy/cạnh xung đột vùng vuốt hệ thống | Kiểm tra insets, vị trí bấm và thao tác vuốt từ các mép |
| **Mục tiêu đặt sát nhau** | Chạm nhầm “Xóa” thay vì “Hoàn thành” | Tăng hit area và khoảng cách, tách hành động nguy hiểm, thêm hoàn tác/xác nhận |
| **Mất mạng** | Người dùng không biết mục có được lưu chưa | Hiển thị trạng thái cục bộ chính xác; không nhầm “đã lưu trên máy” với “đã đồng bộ” |
| **Quyền bị từ chối** | Không có đường tiếp tục tác vụ chính | Giải thích quyền chỉ khi cần, cho phép dùng các chức năng độc lập, có đường đến cài đặt nếu phù hợp |
| **Thông báo/tác vụ nền** | Người dùng hiểu nhầm một nhắc việc đang được đảm bảo đúng giờ | Hiển thị trạng thái nhắc việc, quyền thông báo và giới hạn hệ điều hành khi cần |
| **VoiceOver/TalkBack** | Thứ tự đọc sai, nút biểu tượng thiếu nhãn | Đặt role, label và state; kiểm tra thứ tự focus, thao tác kích hoạt và thông báo trạng thái |
| **Danh sách rất dài** | Nút nổi che mục cuối hoặc nhảy vị trí sau cập nhật | Chừa padding cuộn cuối, thử cuộn nhanh, dùng phản hồi tránh thay đổi vị trí bất ngờ |

### Khả năng tiếp cận không chỉ là vùng chạm

Ngoài kích thước và vị trí, cần kiểm tra độ tương phản giữa chữ/nền, trạng thái không chỉ dựa vào màu, hỗ trợ trình đọc màn hình, thứ tự focus, thay đổi cỡ chữ, hướng màn hình và các cách thao tác thay cho cử chỉ phức tạp. Người dùng có hạn chế vận động có thể cần mục tiêu lớn hơn mốc tối thiểu hoặc cần ít thao tác liên tiếp hơn.

Khi một nội dung bị cắt trên một dòng, phải có cách xem đủ nội dung. Chỉ hiện thông tin quan trọng khi **hover** là không phù hợp với trải nghiệm chạm. Nếu dùng animation để xác nhận hành động, cần vẫn hiểu được trạng thái khi người dùng bật tùy chọn giảm chuyển động.

## 8. Quy trình thiết kế và kiểm thử thực hành

### Bước 1 — Ghi nhiệm vụ theo người dùng

Viết ba nhiệm vụ thật sự quan trọng với ứng dụng, ví dụ: xem việc đến hạn, đánh dấu hoàn thành, tạo một công việc mới. Với mỗi nhiệm vụ, ghi số bước, điểm cần chạm, thông tin cần đọc và điều kiện dùng một tay. Không tự khẳng định mọi người dùng giống nhau; nếu có điều kiện, quan sát người dùng mục tiêu trước khi chốt ưu tiên.

### Bước 2 — Tạo bản phân cấp thông tin

Phân loại dữ liệu theo “cần biết ngay”, “hỗ trợ quyết định” và “chỉ xem khi cần”. Với danh sách công việc, ưu tiên tiêu đề, trạng thái và hạn; chuyển mô tả dài, lịch sử thao tác hay tùy chọn ít dùng sang màn hình chi tiết. Kiểm tra nhãn có ý nghĩa khi đọc riêng rẽ.

### Bước 3 — Vẽ khung ở các trạng thái

Tạo wireframe tối thiểu cho: danh sách có dữ liệu, danh sách rỗng, biểu mẫu thêm mục, bàn phím đang mở, mục sau khi được đánh dấu hoàn thành. Vẽ thêm tình huống chữ lớn và màn hình nhỏ; đừng chỉ phác thảo “màn hình đẹp nhất” khi đủ chỗ.

### Bước 4 — Đặt vùng chạm và ghi kích thước

Đánh dấu từng vùng nhận chạm thực tế. So với hướng dẫn Android `48 × 48 dp` và iOS `44 × 44 pt`, kiểm tra chồng lấn và khoảng cách. Đối với thanh ở đáy, xác minh khoảng tránh home indicator/navigation bar. Nếu nhiều nút cạnh nhau không thể đáp ứng, hãy giảm số thao tác trực tiếp hoặc chuyển bớt vào chi tiết.

### Bước 5 — Làm prototype và thử bằng một tay

Chạy prototype trên **điện thoại thật**, nhờ người tham gia làm nhiệm vụ không được chỉ dẫn vị trí nút. Có thể dùng khoảng 5–8 người cho vòng kiểm thử khám phá ban đầu, với kích thước bàn tay, tay thuận và kinh nghiệm khác nhau; đây là **quy mô thử nghiệm gợi ý**, không bảo đảm đại diện thống kê. Thử ít nhất hai kích thước màn hình nếu có. Quan sát cả lúc người dùng đứng yên, ngồi, thao tác chữ lớn và dùng một tay.

### Bước 6 — Ghi số liệu và sửa theo nguyên nhân

Ghi các kết quả có thể kiểm chứng:

- **Tỷ lệ hoàn thành nhiệm vụ:** số lượt hoàn tất đúng / tổng lượt thử hợp lệ.
- **Thời gian hoàn thành:** từ khi bắt đầu nhiệm vụ đến khi xuất hiện kết quả xác nhận.
- **Số lần chạm nhầm và đổi tay cầm:** dấu hiệu vị trí/vùng chạm chưa phù hợp.
- **Số bước thao tác bắt buộc:** kể cả việc mở menu, cuộn đến nút hoặc đóng bàn phím.
- **Sự cố trợ năng:** nhãn thiếu, thứ tự đọc không hợp lý, nội dung bị cắt, không kích hoạt được bằng công cụ hỗ trợ.

Đặt mục tiêu trước khi thử, ví dụ “phần lớn người tham gia tạo công việc thành công mà không cần trợ giúp và không gặp chạm nhầm nghiêm trọng”. Nếu muốn lượng hóa, nhóm có thể chọn ngưỡng thử nghiệm như **ít nhất 90% số lượt hợp lệ hoàn thành tác vụ chính** và **không có lỗi xóa nhầm dữ liệu**. Đây là **ngưỡng đề xuất của bài tập**, không phải tiêu chuẩn phổ quát hay bằng chứng về mức độ đáp ứng của toàn bộ người dùng.

### Bước 7 — Kiểm tra sau khi triển khai thật

Prototype có thể bỏ qua khác biệt về keyboard, focus, insets và hệ điều hành. Sau khi lập trình, lặp lại ca quan trọng trên **Android Emulator/iOS Simulator** để thử nhiều cấu hình, rồi trên **thiết bị Android/iPhone thực** để xác nhận tầm với, phản hồi chạm, bàn phím và thay đổi tư thế. Nếu chỉ triển khai một hệ điều hành, kết luận trong phạm vi hệ điều hành đó; không suy thiết kế đã đạt cả hai nền tảng.

## 9. Bộ ca kiểm thử UX cho màn hình mẫu

Tạo sẵn ba mục: `CV-101` “Gửi báo cáo tuần” (chưa xong, hạn hôm nay), `CV-102` “Kiểm tra bản dựng” (chưa xong), `CV-103` “Lưu biên bản họp” (đã xong). Bắt đầu bằng danh sách chưa lọc, người thử chỉ dùng một tay theo tư thế thoải mái và có thể đổi tư thế nếu cần. Ghi rõ dòng máy, kích thước màn hình, hệ điều hành, phiên bản build, tay cầm và cỡ chữ.

| Mã | Tình huống | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| UX-01 | Mở danh sách và tìm việc đến hạn hôm nay | Nhìn thấy tên việc và hạn mà không phải mở từng mục; không nhầm với việc đã hoàn tất | Số bước, thời gian tìm, ghi chú quan sát |
| UX-02 | Chỉ dùng một tay, đánh dấu `CV-101` hoàn thành | Vùng chạm dễ tiếp cận, không chạm nhầm mục khác; trạng thái cập nhật rõ ràng | Tỷ lệ thành công, số lần chạm nhầm, video nếu được đồng ý |
| UX-03 | Tạo mục “Gọi khách hàng” khi bàn phím mở | Nhìn thấy trường nhập và thao tác Lưu, không mất nội dung, không bị bàn phím che | Ảnh trạng thái mở bàn phím và kết quả đã lưu |
| UX-04 | Mở chi tiết `CV-102`, tìm chức năng xóa nhưng hủy bỏ | Tìm được chức năng mà không xóa nhầm; việc hủy giữ nguyên dữ liệu | Các bước thực tế, trạng thái mục sau thử |
| UX-05 | Phóng to chữ theo cài đặt hệ thống rồi thử UX-01 và UX-03 | Không cắt nhãn hành động và tiêu đề quan trọng; nội dung cuộn được | Ảnh chữ lớn, ghi nhận lỗi bố cục |
| UX-06 | Dùng VoiceOver/TalkBack đọc và kích hoạt nút hoàn thành | Nút có nhãn và trạng thái rõ, thứ tự focus hợp lý, kích hoạt đúng chức năng | Ghi chú focus, thông báo đọc, kết quả |
| UX-07 | Tắt mạng, thêm mục rồi mở lại ứng dụng | Biết dữ liệu đã lưu cục bộ, không xuất hiện báo thành công sai | Trạng thái mạng, ảnh mục còn tồn tại |
| UX-08 | Dùng điện thoại rộng bằng tay trái và tay phải | Nhận ra hành động chính; ghi nhận điểm khó với và lỗi chạm theo từng tay | Số lượt đổi cách nắm, vị trí chạm nhầm và đề xuất sửa |

Với mỗi ca, ghi `PASS`, `FAIL`, `BLOCKED` hoặc `N/A`, kèm bước tái hiện và quan sát cụ thể. **Chỉ báo PASS sau khi đã thử**; không đánh dấu đạt chỉ vì bản thiết kế có vẻ hợp lý trên màn hình máy tính.

### Mẫu ghi một vấn đề UX

```text
Mã vấn đề: UX-BUG-03
Bản build: 0.1.0
Thiết bị / OS: [ghi thực tế]
Bối cảnh: Cầm máy tay trái, phóng to chữ, bàn phím đang mở
Nhiệm vụ: Thêm công việc mới
Quan sát: Nút Lưu bị bàn phím che; phải đóng bàn phím mới chạm được
Tác động: Không hoàn tất được luồng thao tác như dự kiến
Đề xuất: Điều chỉnh insets/khả năng cuộn để nút Lưu còn tiếp cận được
Xác minh sau sửa: [ngày, build, PASS/FAIL, bằng chứng]
```

Đây là ví dụ về **mẫu biên bản**, không phải số liệu thử nghiệm đã diễn ra. Khi thử thật, thay tất cả trường trong ngoặc bằng dữ kiện quan sát được.

## 10. Cân bằng giữa tính dễ với, thứ bậc thông tin và an toàn

Một số lựa chọn tạo ra đánh đổi:

| Đề xuất | Lợi ích | Đánh đổi | Cách xử lý |
|---|---|---|---|
| Đưa mọi nút xuống dưới | Ngón cái dễ chạm hơn trong vài tư thế | Chật đáy màn hình, dễ chạm nhầm, che nội dung | Chỉ đưa tác vụ thường dùng xuống gần đáy; gom thao tác hiếm vào menu/chi tiết |
| Biến cả hàng thành vùng chạm | Dễ mở mục, giảm yêu cầu chạm chính xác | Dễ xung đột với nút hoàn thành hoặc menu trong hàng | Tách vùng hành động, bảo đảm hit area riêng và ngữ nghĩa rõ |
| Giấu tùy chọn vào biểu tượng `⋮` | Gọn danh sách, ưu tiên nội dung | Chức năng quan trọng có thể khó tìm | Để tác vụ chính hiển thị; menu chỉ cho hành động phụ có nhãn rõ |
| Dùng cử chỉ vuốt để hoàn thành | Nhanh cho người quen | Khó khám phá, khó dùng với một số khả năng vận động | Luôn có nút/đường thay thế và phản hồi rõ |
| Hiển thị nhiều chi tiết trên một hàng | Ít phải mở màn hình khác | Chữ nhỏ, quá tải và cắt tiêu đề | Chỉ hiển thị thông tin phục vụ quyết định; chi tiết mở khi cần |

Mục tiêu không phải tối thiểu hóa số lần chạm bằng mọi giá. Một bước xác nhận hợp lý trước thao tác xóa vĩnh viễn có thể tốt hơn thao tác “một chạm” nhưng dễ mất dữ liệu. Ngược lại, yêu cầu xác nhận mỗi khi đánh dấu hoàn thành một việc đơn giản có thể làm chậm luồng không cần thiết, đặc biệt khi đã có hoàn tác.

## 11. Bài tập thực hành và tiêu chí tự đánh giá

**Đề bài:** thiết kế lại màn hình danh sách và biểu mẫu thêm việc của ứng dụng Nhật ký công việc theo hướng thao tác một tay. Có thể dùng giấy, Figma hoặc công cụ prototype khác; nếu đã có dự án Android/iOS thì triển khai trực tiếp.

**Sản phẩm cần nộp:**

1. Bản phân tích ba nhiệm vụ chính, gồm tần suất, thông tin cần đọc và hậu quả khi chạm nhầm.
2. Hai wireframe **trước/sau** cho danh sách; một wireframe biểu mẫu khi bàn phím mở; bản phóng to chữ để kiểm tra khả năng thích ứng.
3. Bảng thành phần tương tác với vùng chạm dự kiến, nhãn trợ năng, khoảng cách và cách xử lý safe area.
4. Prototype/bản build có thể thử trên điện thoại; kết quả của ít nhất các ca `UX-01`, `UX-02`, `UX-03`, `UX-05` và `UX-08`.
5. Danh sách vấn đề đã phát hiện, sửa đổi đã thực hiện và giới hạn kiểm thử còn lại.

**Tự đánh giá trước khi nộp:**

- [ ] Hành động thường dùng xuất hiện đúng chỗ và có thể tiếp cận bằng một tay trong nhóm thiết bị đã thử.
- [ ] Không có vùng chạm quan trọng quá nhỏ hoặc chồng lấn; kích thước đã xét theo đúng đơn vị Android/iOS.
- [ ] Tiêu đề và trạng thái quan trọng dễ nhận ra; thông tin phụ không lấn át tác vụ chính.
- [ ] Nút xóa hoặc hành động có rủi ro được phân biệt rõ và có cách tránh mất dữ liệu do nhầm lẫn.
- [ ] Biểu mẫu vẫn thao tác được khi bàn phím mở; không mất hành động Lưu.
- [ ] Font scaling/Dynamic Type và vùng safe area đã được thử.
- [ ] Nút biểu tượng có nhãn trợ năng; tác vụ không chỉ phụ thuộc cử chỉ vuốt hoặc màu sắc.
- [ ] Kết quả đánh giá dựa trên quan sát thực và có ghi rõ thiết bị, tay cầm, trạng thái mạng, bản build.

### Câu hỏi tự đối chiếu

1. Vì sao đặt nút quan trọng ở góc dưới bên phải chưa chắc tối ưu cho người cầm tay trái hoặc dùng màn hình rất rộng?
2. Biểu tượng dấu cộng rộng `24 dp` có nhất thiết sai chuẩn vùng chạm Android không? Cần đo phần nào để trả lời?
3. Khi buộc phải chọn giữa hiển thị thêm ba biểu tượng trong một hàng và giữ tiêu đề công việc dễ đọc, nên ưu tiên theo dữ kiện nào?
4. Nếu nút “Lưu” bị bàn phím che ở thiết bị thật nhưng không bị che trong thiết bị ảo, báo cáo và sửa lỗi như thế nào?
5. Làm sao kiểm chứng rằng thao tác “vuốt để hoàn thành” vẫn có thể sử dụng với người bật TalkBack/VoiceOver hoặc người không thực hiện tốt cử chỉ vuốt?

**Kết luận áp dụng:** thiết kế một tay tốt được tạo ra bằng việc **chọn đúng thông tin**, **đặt đúng thao tác** và **xây dựng vùng chạm có thể dùng thực tế**. Cần xem ba quyết định này trong cùng một luồng và kiểm chứng trên thiết bị thật, có tính đến khác biệt Android/iOS, cỡ chữ, bàn phím, quyền truy cập và khả năng tiếp cận.
