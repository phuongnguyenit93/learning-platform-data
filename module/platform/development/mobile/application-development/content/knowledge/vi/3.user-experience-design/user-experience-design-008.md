# Thiết kế phản hồi, haptic và animation có mục đích

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt phản hồi trạng thái, phản hồi xúc giác (**haptic**) và **animation** trong giao diện ứng dụng di động.
2. Thiết kế phản hồi thể hiện chính xác tiến trình và kết quả của thao tác, kể cả lúc mất mạng hoặc ứng dụng bị gián đoạn.
3. Chọn haptic và chuyển động có lý do rõ ràng, tương thích với quy ước Android/iOS và không gây nhiễu.
4. Viết đặc tả tương tác gồm trạng thái, thông điệp, thời điểm, thời lượng, khả năng hủy và phương án tiếp cận.
5. Đánh giá thiết kế bằng thử nghiệm trên thiết bị thật, tình huống lỗi và công cụ trợ năng.

Trong phát triển ứng dụng di động, một nút được chạm, một biểu mẫu đang lưu hay một phiếu đã đồng bộ đều cần **phản hồi giúp người dùng hiểu điều vừa xảy ra và nên làm gì tiếp theo**. Phản hồi có thể là văn bản, biểu tượng, chuyển động, âm thanh hoặc rung. Chuyển động đẹp và rung mạnh không đồng nghĩa với trải nghiệm tốt: một hiệu ứng chỉ có ích khi truyền tải đúng ý nghĩa với mức chú ý phù hợp.

## 1. Đặt phản hồi vào vòng lặp tương tác

Một thao tác có thể đi qua nhiều trạng thái kỹ thuật: giao diện nhận chạm, dữ liệu được kiểm tra, ghi xuống bộ nhớ cục bộ, gửi tới máy chủ và nhận xác nhận. Người dùng không cần hiểu tất cả chi tiết triển khai, nhưng cần biết rõ **điều gì đã hoàn tất**.

Một vòng lặp phản hồi hữu ích gồm:

1. **Nhận biết hành động:** hệ thống đã nhận thao tác chưa?
2. **Tiến trình:** công việc đang thực hiện, đang chờ hay đã tạm dừng?
3. **Kết quả:** thao tác thành công ở mức nào, thất bại hay bị hủy?
4. **Bước tiếp theo:** người dùng có thể tiếp tục, thử lại, hoàn tác hoặc cần cấp quyền?

Ví dụ, khi người dùng bấm **Lưu phiếu** mà không có mạng, câu “Đã đồng bộ thành công” là sai nếu phiếu mới chỉ được ghi vào cơ sở dữ liệu trên máy. Giao diện nên phân biệt **“Đã lưu trên thiết bị · Chờ đồng bộ”** với **“Đã đồng bộ”** sau khi máy chủ xác nhận. Haptic xác nhận chỉ nên biểu thị đúng mốc mà ứng dụng đã đạt được.

### 1.1. Các kênh phản hồi và vai trò

| Kênh | Phù hợp để truyền đạt | Giới hạn cần tính đến |
| --- | --- | --- |
| **Văn bản trạng thái** | Thành công, lỗi, nguyên nhân, thời điểm và hành động tiếp theo. | Phải ngắn, cụ thể, đặt gần ngữ cảnh; tránh lời chung chung như “Có lỗi”. |
| **Biểu tượng, màu, hình dạng** | Phân biệt chờ, hoàn tất, cảnh báo và lỗi trong danh sách hoặc biểu mẫu. | Không chỉ dùng màu; người dùng có thể không phân biệt màu hoặc đang nhìn màn hình kém sáng. |
| **Animation / chuyển động** | Thể hiện quan hệ giữa màn hình, hướng di chuyển, thay đổi trạng thái và tiến trình. | Có thể gây phân tán, khó chịu do chuyển động hoặc tốn tài nguyên. |
| **Haptic / rung xúc giác** | Xác nhận nhanh sự kiện tương tác, chọn mục, đạt ngưỡng hoặc cảnh báo đáng chú ý. | Có thiết bị không hỗ trợ; người dùng có thể tắt; cảm giác khác nhau giữa Android và iOS. |
| **Âm thanh** | Hỗ trợ tín hiệu trong trường hợp không nhìn màn hình hoặc khi môi trường sử dụng phù hợp. | Có thể bị tắt tiếng, gây phiền hoặc làm lộ thông tin trong không gian chung. |
| **Thông báo trợ năng** | Cập nhật trạng thái cho người dùng trình đọc màn hình và công nghệ hỗ trợ. | Phải có ngữ nghĩa phù hợp, tránh đọc lặp hoặc giành mất tiêu điểm. |

**Nguyên tắc đa kênh:** haptic, âm thanh và chuyển động bổ trợ cho thông tin trạng thái; không phải cách duy nhất để biết thao tác thành công hoặc thất bại.

### 1.2. Đúng thời điểm và đúng mức độ

- Phản hồi **nhận chạm** nên xuất hiện ngay khi hệ thống nhận tương tác, ví dụ trạng thái nhấn của nút. Điều này khác với xác nhận công việc đã hoàn tất.
- Việc rất ngắn có thể chỉ cần thay đổi trạng thái tại chỗ; nếu tác vụ kéo dài, hiển thị tiến trình sau khoảng chờ ngắn hợp lý để tránh nhấp nháy spinner. Ngưỡng chờ là quyết định thiết kế cần thử với tác vụ cụ thể.
- Với tác vụ dài, dùng tiến trình có phần trăm khi hệ thống đo được thực sự; nếu không đo được, dùng trạng thái đang xử lý và thông tin hữu ích về khả năng tiếp tục hoặc hủy.
- Một thông báo thành công thoáng qua không nên là nơi duy nhất chứa thông tin quan trọng. Với dữ liệu chờ đồng bộ, trạng thái phải còn có thể xem lại khi toast hoặc snackbar biến mất.
- Tác vụ đã rời màn hình hoặc hoàn thành trong nền thường chỉ cần cập nhật trạng thái thụ động; tránh rung bất ngờ hoặc phát âm thanh cho những thay đổi không cần chú ý ngay.

Không có một quy tắc thời gian cố định dùng đúng cho mọi thiết bị và thao tác. Mục tiêu là tránh cả **khoảng trống khiến người dùng nghi ngờ đã chạm hay chưa** và **phản hồi quá dày gây nhiễu**.

## 2. Thiết kế phản hồi từ máy trạng thái thay vì từ từng nút

Nếu chỉ thiết kế hiệu ứng “khi bấm nút”, nhóm dễ bỏ quên các trạng thái lỗi, hủy, chạy lại hoặc hoàn tất chậm. Hãy bắt đầu bằng máy trạng thái cho tác vụ nghiệp vụ.

Ví dụ thao tác **Lưu phiếu kiểm kê**:

| Trạng thái | Thông tin người dùng cần thấy | Hành động và lưu ý |
| --- | --- | --- |
| Chưa lưu / đang chỉnh sửa | “Thay đổi chưa được lưu”, nếu có dữ liệu mới chưa bền vững. | Cho phép chỉnh sửa, bấm Lưu. |
| Đang ghi cục bộ | “Đang lưu trên thiết bị…” | Nhận diện thao tác, ngăn gửi lặp khi cần, không xác nhận thành công sớm. |
| Đã ghi cục bộ, chờ mạng | “Đã lưu trên thiết bị · Chờ đồng bộ” | Người dùng có thể rời màn hình mà không mất dữ liệu; cung cấp cách xem hàng đợi. |
| Đang đồng bộ | “Đang đồng bộ…” | Nếu không có tiến trình chính xác, không bịa phần trăm. |
| Máy chủ đã xác nhận | “Đã đồng bộ” | Cập nhật dấu thời gian/định danh khi phù hợp; chỉ gọi là hoàn tất khi có xác nhận. |
| Ghi cục bộ thất bại | “Chưa lưu được · Thử lại” | Giữ dữ liệu người dùng nhập, nêu cách khắc phục; không làm người dùng tin đã lưu. |
| Đồng bộ thất bại | “Đã lưu trên thiết bị · Đồng bộ chưa thành công” | Có cơ chế thử lại an toàn và không tạo bản ghi trùng; vẫn bảo toàn bản cục bộ. |

```mermaid
flowchart TD
    A["Chỉnh sửa phiếu"] -->|Nhấn Lưu| B["Đang ghi cục bộ"]
    B -->|Ghi thất bại| C["Chưa lưu · Thử lại"]
    C -->|Thử lại| B
    B -->|Ghi thành công| D["Đã lưu trên thiết bị · Chờ đồng bộ"]
    D -->|Có kết nối phù hợp| E["Đang đồng bộ"]
    E -->|Máy chủ xác nhận| F["Đã đồng bộ"]
    E -->|Lỗi mạng / máy chủ| G["Đã lưu · Đồng bộ thất bại"]
    G -->|Thử lại an toàn| E
```

Chỉ phát haptic “xác nhận đã lưu” sau sự kiện **ghi cục bộ thành công**; không chờ máy chủ nếu người dùng chỉ vừa yêu cầu lưu offline. Nếu sản phẩm phân biệt “Lưu nháp” và “Gửi chính thức”, thiết kế phải xác định rõ haptic của từng hành động và nội dung trạng thái tương ứng. Haptic khi phiếu đã đồng bộ sau nhiều phút trong nền thường không cần thiết.

### 2.1. Các tình huống phải được đặc tả

- **Chạm nhiều lần:** có tạo yêu cầu trùng không? Nút và nội dung trạng thái cần giải thích được có đang xử lý yêu cầu hiện tại hay không.
- **Rời màn hình / xoay thiết bị / khóa màn hình:** thông tin và tác vụ nào còn tồn tại, dữ liệu đã bền vững đến đâu?
- **Ứng dụng bị hệ điều hành dừng:** khi mở lại, giao diện đọc trạng thái đã lưu thay vì phát lại hiệu ứng “đã thành công” từ đầu.
- **Mất mạng giữa chừng:** xác nhận cho dữ liệu cục bộ phải tách khỏi xác nhận của máy chủ.
- **Hủy thao tác / hoàn tác:** trạng thái phục hồi cần rõ ràng; không dùng hiệu ứng thành công khi thao tác thực ra đã bị hủy.
- **Quyền truy cập bị từ chối hoặc thu hồi:** phản hồi phải nêu quyền liên quan và đường xử lý, không chỉ rung báo lỗi chung.

## 3. Haptic: một dấu nhấn ngắn, có ý nghĩa

**Haptic feedback** là phản hồi xúc giác phát ra từ phần cứng thiết bị. Thiết kế tốt dùng nó để củng cố một sự kiện mà người dùng đang chủ động thao tác, chẳng hạn một lựa chọn đã được chấp nhận hoặc một giới hạn đã chạm tới.

### 3.1. Phân loại theo mục đích

| Loại sự kiện | Ví dụ trong ứng dụng | Gợi ý áp dụng |
| --- | --- | --- |
| **Thay đổi lựa chọn** | Cuộn bộ chọn ngày qua một mốc, chọn một giá trị quan trọng. | Phản hồi nhẹ, có thể bỏ qua khi người dùng lướt liên tục; tránh một rung cho mọi pixel. |
| **Xác nhận thao tác trực tiếp** | Lưu nháp thành công, thêm mục vào danh sách sau khi ghi bền vững. | Ngắn và tinh tế, đi cùng phản hồi hình ảnh/văn bản. |
| **Đạt giới hạn / chốt vị trí** | Kéo đến điểm dừng, điều khiển về một vị trí hợp lệ. | Chỉ rung khi thực sự chạm ngưỡng có ý nghĩa. |
| **Cảnh báo cần chú ý** | Xác nhận hành động có tác động cao, nhập sai theo quy tắc quan trọng. | Dùng tiết chế; kèm giải thích và cách xử lý bằng chữ. |
| **Sự kiện nền / cập nhật dữ liệu thụ động** | Danh sách tự làm mới, một phiếu đồng bộ khi ứng dụng ở nền. | Thường không cần haptic, đặc biệt khi có nhiều sự kiện nối tiếp. |

Không nên đồng nhất “càng mạnh/càng nhiều rung thì càng rõ”. Nếu mỗi lần đổi tab, cuộn danh sách, nhận thông báo và tải dữ liệu đều rung, người dùng khó nhận ra tín hiệu thực sự quan trọng.

### 3.2. Các nguyên tắc chọn haptic

1. **Có nguyên nhân rõ ràng:** sự kiện nào kích hoạt, người dùng đang làm gì và phản hồi xác nhận điều gì?
2. **Đúng thời điểm hoàn tất:** phân biệt chạm nút, xử lý được chấp nhận và nghiệp vụ thành công; không phát tín hiệu thành công trước khi đủ điều kiện.
3. **Tiết chế và nhất quán:** cùng một loại sự kiện dùng cùng ý nghĩa cảm nhận trong phạm vi ứng dụng, nhưng có thể ánh xạ sang mẫu riêng phù hợp Android/iOS.
4. **Không phụ thuộc haptic:** trạng thái phải đọc được khi thiết bị không rung hoặc người dùng không cảm nhận được rung.
5. **Tôn trọng người dùng và thiết bị:** không ép rung dài, rung lặp dày, bỏ qua sở thích/hạn chế hệ thống hoặc phát rung không mong đợi.

### 3.3. Đặc thù Android và iOS

| Android | iOS |
| --- | --- |
| Có thể dùng **View.performHapticFeedback** với hằng số **HapticFeedbackConstants** phù hợp sự kiện; hệ thống quyết định mẫu rung và có thể không phát trên một số thiết bị/cấu hình. | **UISelectionFeedbackGenerator**, **UIImpactFeedbackGenerator** và **UINotificationFeedbackGenerator** hỗ trợ các loại cảm nhận hệ thống trong UIKit; khả năng thực tế phụ thuộc phần cứng và cài đặt. |
| Khi cần thiết kế rung riêng, các API điều khiển rung như **Vibrator/VibrationEffect** đòi hỏi xem xét phiên bản OS, phần cứng, quyền và chính sách sử dụng. | Có thể sử dụng API haptic thích hợp của nền tảng; nếu thiết kế mẫu riêng hoặc chức năng chuyên sâu, phải kiểm chứng thiết bị và tính năng được hỗ trợ. |
| Thư viện giao diện hoặc framework đa nền tảng có thể cung cấp lớp gọi haptic, nhưng cần kiểm thử khả năng ánh xạ sang hành vi Android thực tế. | Tương tự, plugin/framework có thể dùng cầu nối gọi haptic native; không giả định haptic Android sẽ cho cảm giác giống hoàn toàn iOS. |

Ví dụ **Android/Kotlin**: xác nhận trên thiết bị chạy Android 11 (API 30) trở lên khi một thao tác thực sự thành công. Đây chỉ là ví dụ kích hoạt; vẫn cần phản hồi bằng văn bản và xử lý mức API thấp hơn theo thiết kế.

```kotlin
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
    saveButton.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
}
```

Ví dụ **iOS/Swift (UIKit)**: sử dụng kiểu thông báo thành công sau khi thao tác đã được xác nhận.

```swift
let feedback = UINotificationFeedbackGenerator()
feedback.prepare()
// Gọi sau khi thao tác thành công, tại ngữ cảnh tương tác phù hợp.
feedback.notificationOccurred(.success)
```

Hai ví dụ chỉ mô tả **cách gửi yêu cầu phát haptic**; không có bảo đảm mọi thiết bị đều tạo cảm giác giống nhau hoặc luôn phát haptic. Khi tích hợp Flutter, React Native hay một lớp mã dùng chung, vẫn phải xác minh plugin/bridge trên thiết bị Android và iOS thực tế và theo phiên bản OS được hỗ trợ.

## 4. Animation: giúp hiểu trạng thái, quan hệ và hướng chú ý

Animation nên giải đáp ít nhất một câu hỏi: **Điều gì đổi? Vì sao đổi? Nó đi đâu? Tôi nên nhìn vào đâu?** Nếu bỏ hiệu ứng mà nội dung rõ hơn hoặc thao tác nhanh hơn, hiệu ứng đó có thể không cần.

### 4.1. Bốn mục đích thường gặp

**Phản hồi trực tiếp (feedback).** Khi chạm nút, trạng thái nhấn hoặc thay đổi hình dạng nhỏ cho biết thao tác được nhận. Hiệu ứng này không được nhầm với thông báo hoàn thành việc lưu hoặc gửi dữ liệu.

**Duy trì tính liên tục (continuity).** Khi mở một thẻ thành trang chi tiết, chuyển động có thể cho thấy nội dung mới đến từ thẻ nào. Điều này giúp giữ định hướng, nhất là trong điều hướng sâu.

**Thể hiện thứ bậc và quan hệ không gian (hierarchy).** Sheet trượt từ mép phù hợp cho biết nó là lớp tạm thời trên nội dung hiện tại. Khi đóng, chuyển động nên nhất quán với cách mở để người dùng hiểu mình đang quay lại đâu.

**Biểu thị tiến trình hoặc thay đổi trạng thái (status).** Spinner có thể cho biết đang chờ, thanh tiến trình có thể biểu thị tiến độ đã đo được, và dấu xác nhận nhẹ có thể nhấn mạnh sự kiện hoàn tất. Không dùng animation chạy mãi khi công việc đã kết thúc hoặc thất bại.

### 4.2. Các thông số cần quyết định

| Thông số | Câu hỏi thiết kế | Gợi ý |
| --- | --- | --- |
| **Đích ý nghĩa** | Thành phần nào đổi trạng thái hoặc đi đến đâu? | Gắn chuyển động với thay đổi thực tế, giữ quan hệ không gian dễ hiểu. |
| **Thời lượng** | Thao tác nào cần phản hồi gần như ngay, thao tác nào cần người dùng theo dõi? | Chuyển động nhỏ thường ngắn hơn chuyển màn hình; kiểm thử thay vì coi số liệu gợi ý là quy tắc tuyệt đối. |
| **Easing** | Chuyển động bắt đầu và kết thúc như thế nào? | Chọn đường cong giúp cảm giác tự nhiên; tránh nảy mạnh hoặc tăng tốc bất ngờ khi không có ý nghĩa. |
| **Biên độ** | Vật thể dịch chuyển, phóng to hoặc xoay bao nhiêu? | Biên độ nhỏ khi chỉ xác nhận; biên độ lớn chỉ khi cần giải thích quan hệ giữa các lớp. |
| **Khả năng ngắt** | Người dùng có thể quay lại, thao tác tiếp hoặc bị đổi trạng thái giữa chừng không? | Không khóa luồng thao tác để đợi một animation trang trí chạy hết. |
| **Phương án giảm chuyển động** | Khi người dùng muốn ít chuyển động, giao diện sẽ thay thế bằng gì? | Dùng chuyển trạng thái tức thời hoặc hòa trộn nhẹ, vẫn giữ ý nghĩa và thứ tự tập trung. |

Ví dụ **khoảng thời lượng khởi đầu để thử nghiệm**, không phải ngưỡng bắt buộc của nền tảng: phản hồi vi mô khoảng 100–200 ms, thay đổi thành phần khoảng 150–300 ms, chuyển màn hình phức tạp khoảng 200–400 ms. Thời lượng phù hợp còn tùy tốc độ thiết bị, cách điều hướng, khả năng tiếp cận và quy ước thiết kế hệ thống. Với người dùng có tùy chọn giảm chuyển động, cần rút gọn hoặc loại bỏ chuyển động không thiết yếu.

### 4.3. Chọn chuyển động theo loại tương tác

| Tình huống | Chuyển động giúp gì? | Tránh điều gì? |
| --- | --- | --- |
| Bấm **Thêm vào danh sách** | Thành phần phản hồi nhấn; số lượng hoặc mục mới đổi rõ ràng. | Làm biểu tượng bay dài quanh màn hình khi không cần giải thích vị trí. |
| Mở chi tiết từ danh sách | Duy trì cảm giác nội dung mở từ mục đã chọn. | Hiệu ứng lạ hoặc quá lâu khiến người dùng mất định hướng. |
| Nạp dữ liệu | Skeleton hoặc chỉ báo chờ thể hiện vùng sắp có nội dung, nếu đúng loại dữ liệu. | Skeleton không khớp bố cục hoặc spinner kéo dài không giải thích. |
| Hiển thị lỗi biểu mẫu | Làm nổi bật trường sai và thông điệp gần trường. | Rung màn hình hoặc lắc biểu mẫu mạnh chỉ để nói “có lỗi”. |
| Hoàn tất lưu cục bộ | Đổi trạng thái “Đang lưu” thành “Đã lưu trên thiết bị”. | Hoạt ảnh thành công gây hiểu nhầm rằng dữ liệu đã lên máy chủ. |

### 4.4. Hiệu năng và pin

Trên màn hình 60 Hz, một khung hình mới có khoảng **16,7 ms**; trên màn hình 120 Hz là khoảng **8,3 ms**. Đây là chu kỳ hiển thị tham khảo, không phải toàn bộ thời gian CPU mà ứng dụng được sử dụng cho từng khung. Animation cần hạn chế công việc nặng trên luồng giao diện, tránh gây đo lại bố cục/biên dịch hình ảnh tốn kém liên tục và được kiểm tra bằng công cụ đo khung hình của nền tảng.

Trong ứng dụng thật, animation xuất hiện cùng tải ảnh, mạng, ghi dữ liệu, kéo danh sách và chuyển vòng đời. Hãy kiểm thử khi máy cấu hình trung bình, pin yếu, dữ liệu dài hoặc nhiều sự kiện diễn ra liên tiếp. Nếu hiệu ứng làm chậm tác vụ quan trọng, giảm độ phức tạp hoặc bỏ hiệu ứng.

## 5. Tổ hợp phản hồi, haptic và animation trong một luồng cụ thể

Giả sử nhân viên kho dùng ứng dụng Android/iOS để lưu phiếu kiểm kê. Mạng không ổn định, dữ liệu phải được ghi cục bộ trước rồi mới đồng bộ. Bảng sau là **đặc tả UX minh họa**; các thông số được chọn để thảo luận và thử nghiệm, không phải chuẩn áp dụng tự động.

| Sự kiện | Phản hồi nhìn thấy | Animation | Haptic | Thông tin trợ năng |
| --- | --- | --- | --- | --- |
| Người dùng bấm **Lưu** | Nút biểu thị đã nhận thao tác; trạng thái “Đang lưu trên thiết bị…”. | Thay đổi trạng thái nút ngắn, tránh nhấp nháy. | Có thể bỏ qua nếu trạng thái nhấn đã rõ. | Tên và trạng thái nút vẫn đọc được; không thông báo lặp mỗi lần vẽ lại. |
| Ghi dữ liệu cục bộ hoàn tất | “Đã lưu trên thiết bị · Chờ đồng bộ”, có thể xem lại trong phiếu. | Chuyển từ chỉ báo đang lưu sang trạng thái chờ. | Một xác nhận nhẹ nếu tương tác còn ở tiền cảnh và người dùng cho phép. | Thông báo ngắn “Đã lưu trên thiết bị, chờ đồng bộ”. |
| Mạng trở lại, bắt đầu đồng bộ | Nhãn “Đang đồng bộ…”, danh sách vẫn có thể dùng. | Chỉ báo nhỏ tại vị trí trạng thái. | Không rung cho mỗi lần gửi lại. | Không đọc liên tục mỗi lần cập nhật tiến trình. |
| Máy chủ xác nhận | “Đã đồng bộ” và thời điểm phù hợp. | Đổi nhãn/icon nhẹ hoặc tức thời. | Thường không rung nếu kết quả đến thụ động hoặc khi ở nền. | Cho phép xem trạng thái mới; thông báo nếu thay đổi đó liên quan trực tiếp đến tác vụ người dùng đang theo dõi. |
| Mạng lỗi khi đồng bộ | “Đã lưu trên thiết bị · Chưa đồng bộ. Thử lại”. | Không animation giật/lắc. | Không rung lặp mỗi lần thử nền thất bại. | Nêu rõ dữ liệu vẫn còn trên thiết bị và có hành động “Thử lại”. |
| Ghi cục bộ thất bại | “Chưa lưu được · Thử lại”; dữ liệu nhập không bị xóa. | Nêu lỗi ngay gần khu vực lưu. | Cân nhắc cảnh báo nhẹ nếu người dùng vừa thực hiện thao tác chủ động. | Lỗi phải được đọc và liên kết với hành động khắc phục. |

Điểm quan trọng của luồng trên là **phân biệt xác nhận ở ba tầng**: (1) đã nhận chạm, (2) đã lưu bền vững cục bộ, (3) máy chủ đã xác nhận. Animation và haptic không được biến một tầng thành tầng khác.

Ví dụ mã giả cho điều khiển trạng thái:

```text
onSavePressed:
    showStatus("savingLocal")
    result = localStore.persist(draft)
    if result.success:
        showStatus("savedLocallyWaitingSync")
        if userIsActivelyViewing and hapticsAreAppropriate:
            playHaptic("subtleConfirmation")
        scheduleSyncWhenAllowedByPlatform()
    else:
        showStatus("localSaveFailed")
        preserveDraftForRetry()

onServerAcknowledgement:
    markRecordSynced()
    showStatus("synced")

onSyncFailure:
    keepLocalRecord()
    showStatus("savedLocallySyncFailed")
```

Trong mã thực, cần xử lý luồng thực thi, lỗi bất đồng bộ, gửi lại không trùng, ghi dữ liệu an toàn, trạng thái bị gián đoạn và vòng đời Android/iOS. **scheduleSyncWhenAllowedByPlatform** chỉ diễn đạt ý định: hệ điều hành có thể trì hoãn hoặc không chạy công việc nền theo đúng thời điểm mong muốn. UX phải cho phép người dùng xem và đồng bộ lại khi mở ứng dụng.

### 5.1. Bộ quy tắc thiết kế dùng lại

Đội có thể lập bảng quy ước cho các thành phần giao diện:

| Tên quy ước minh họa | Ý nghĩa | Hành vi mặc định |
| --- | --- | --- |
| **Feedback/Pressed** | Đã nhận thao tác chạm. | Đổi trạng thái trực quan ngay, không báo thành công nghiệp vụ. |
| **Feedback/Pending** | Tác vụ chưa hoàn tất. | Hiển thị thông báo đang xử lý hoặc chờ, có lối thoát khi cần. |
| **Feedback/Confirmed** | Hoàn tất ở tầng đã định nghĩa. | Nhãn kết quả rõ ràng; haptic nhẹ tùy ngữ cảnh chủ động. |
| **Feedback/RecoverableError** | Có lỗi nhưng người dùng có thể thử lại. | Giữ dữ liệu, chỉ rõ vấn đề và hành động thử lại. |
| **Motion/Reduce** | Thiết bị/người dùng muốn giảm chuyển động. | Giảm hoặc bỏ dịch chuyển/phóng to, vẫn chuyển trạng thái dễ nhận biết. |

Các tên trên là **quy ước ví dụ do đội tự đặt**, không phải tên API hoặc design token chính thức của Android/iOS. Đối với bộ thiết kế dùng chung, nên định nghĩa thêm vị trí, kích thước, thời lượng, kiểu easing, quy tắc thông báo trợ năng và cách đo.

## 6. Trợ năng: phản hồi phải hiểu được khi không có rung hoặc chuyển động

Người dùng có thể tắt rung, không nghe âm thanh, khó phân biệt màu, dùng TalkBack/VoiceOver, có nhạy cảm với chuyển động hoặc đang sử dụng thiết bị trong điều kiện ánh sáng xấu. Vì vậy:

1. **Không chỉ dựa vào một kênh.** Lỗi có văn bản và dấu hiệu rõ ràng; trạng thái hoàn tất có nhãn đọc được, không chỉ đổi màu xanh hoặc phát haptic.
2. **Hỗ trợ giảm chuyển động.** Trên iOS có cài đặt **Reduce Motion**; trên Android các hành vi và tùy chọn hệ thống phụ thuộc phiên bản OS, cài đặt và nhà sản xuất. Ứng dụng nên tôn trọng các tín hiệu giảm/tắt animation có sẵn và có thể cung cấp tùy chọn trong ứng dụng khi cần.
3. **Giữ trạng thái trong ngữ nghĩa trợ năng.** Khi một tiến trình hoàn thành hoặc thất bại, cung cấp thông báo phù hợp cho trình đọc màn hình, nhưng không phát đi phát lại theo mỗi lần UI render.
4. **Kiểm soát tiêu điểm.** Sau khi đóng một hộp thoại, đưa tiêu điểm về phần tử hợp lý; khi mở hộp thoại, tiêu đề và hành động phải có thứ tự đọc rõ ràng.
5. **Đảm bảo thao tác không phụ thuộc animation.** Người dùng có thể bấm tiếp, quay lại, hoàn tác hoặc đọc kết quả mà không phải đợi hiệu ứng trang trí.
6. **Tránh chuyển động gây khó chịu.** Hạn chế parallax mạnh, phóng to đột ngột, nhấp nháy lặp lại và chuyển động toàn màn hình không thiết yếu.

Ví dụ khi người dùng chọn chế độ giảm chuyển động, một thẻ mở trang chi tiết có thể chuyển tức thời hoặc hòa trộn nhẹ thay vì phóng to từ thẻ. Người dùng vẫn phải biết trang mới là gì và cách quay lại danh sách. Với trường hợp hiển thị lỗi, văn bản và tiêu điểm thích hợp quan trọng hơn hiệu ứng lắc trường nhập.

### 6.1. Khác biệt cần kiểm thử giữa các nền tảng

- **Android:** kiểm tra TalkBack, thứ tự focus, trạng thái thành phần, các cài đặt animation và khả năng rung của từng dòng máy. Với Jetpack Compose hoặc Views, cần xác định rõ nơi cung cấp ngữ nghĩa trợ năng và nơi phát haptic.
- **iOS:** kiểm tra VoiceOver, Reduce Motion, cách thông báo thay đổi trạng thái và các mẫu feedback của UIKit/SwiftUI trên thiết bị thật.
- **Đa nền tảng:** lớp dùng chung có thể che đi khác biệt API nhưng không tự bảo đảm trải nghiệm trợ năng tương đương. Kiểm tra đầu ra thực tế trên cả hai OS, gồm bridge native, plugin và các thay đổi khi nâng cấp framework.

## 7. Đặc tả và kiểm thử để tránh hiệu ứng sai nghĩa

Một đặc tả tương tác đủ dùng nên nối được **sự kiện → điều kiện → trạng thái → kênh phản hồi → phương án lỗi → phép kiểm thử**. Có thể ghi theo mẫu:

```text
ID: UX-FEEDBACK-01
Tác vụ: Lưu phiếu kiểm kê khi offline
Điều kiện trước: có nội dung hợp lệ, thiết bị không có kết nối
Sự kiện: người dùng nhấn "Lưu"
Phản hồi tức thời: nút cho biết đã nhận chạm
Điều kiện xác nhận: dữ liệu được ghi bền vững xuống bộ nhớ cục bộ
Kết quả: "Đã lưu trên thiết bị · Chờ đồng bộ"
Animation: trạng thái tiến trình chuyển sang trạng thái chờ, ngắn và không gây giật
Haptic: một xác nhận nhẹ nếu phù hợp, không bắt buộc
Thay thế trợ năng: thông báo kết quả bằng chữ/trình đọc màn hình
Lỗi: giữ bản nháp, "Chưa lưu được · Thử lại"
Hoàn tất mạng: chỉ hiển thị "Đã đồng bộ" sau xác nhận của máy chủ
Kiểm thử: offline, ghi thất bại, chạm lặp, khởi động lại, giảm chuyển động
```

### 7.1. Ma trận kiểm thử cốt lõi

| Điều kiện kiểm thử | Cần xác minh |
| --- | --- |
| Chạm nhanh nhiều lần | Không phát hàng loạt haptic, không lặp giao dịch hoặc hiển thị nhiều thông báo giống nhau. |
| Mạng chập chờn / offline | Nhãn lưu cục bộ và đồng bộ phản ánh đúng dữ liệu; trạng thái không tự chuyển thành “thành công” sai sự thật. |
| Quyền bị từ chối/thu hồi | Thông báo có ngữ nghĩa, chỉ rõ cách xử lý; không dùng rung hoặc chuyển động thay lời giải thích. |
| Quay lại, chuyển nền, mở lại ứng dụng | Không phát lại hiệu ứng gây hiểu nhầm; hiển thị trạng thái bền vững từ dữ liệu thật. |
| Thiết bị thiếu haptic hoặc người dùng tắt rung | Chức năng vẫn hoạt động, kết quả vẫn nhận biết qua màn hình/trợ năng. |
| Reduce Motion, TalkBack, VoiceOver, chữ lớn | Trạng thái và thứ tự tập trung rõ ràng; không mất thông tin khi bỏ animation. |
| Thiết bị tầm trung, màn hình tần số quét khác nhau | Chuyển động không gây khựng rõ, không làm chậm thao tác và không hao pin bất hợp lý. |
| Lỗi ghi dữ liệu hoặc gửi máy chủ | Phản hồi khớp tầng bị lỗi, có hành động khắc phục và không mất bản nháp. |

### 7.2. Đo lường và quan sát

Đánh giá phản hồi bằng **khả năng người dùng hiểu trạng thái** cùng với hiệu năng kỹ thuật:

- **Độ chính xác nhận biết:** sau khi bấm Lưu, người dùng có phân biệt được “đã lưu trên máy” và “đã đồng bộ” không?
- **Số lần thao tác lặp:** có nhiều lần bấm do giao diện không xác nhận đã nhận lệnh không?
- **Tỷ lệ phục hồi:** khi lỗi xảy ra, người dùng có nhận biết cách thử lại và giữ được dữ liệu không?
- **Thời gian đến phản hồi đầu tiên:** theo dõi mức chậm từ lúc nhận chạm đến lúc UI phản ánh thao tác, đo trên thiết bị và điều kiện xác định.
- **Độ ổn định khung hình:** đo khung hình bị bỏ, độ giật khi cuộn hoặc chuyển màn hình bằng công cụ profiler phù hợp với Android/iOS.
- **Mức độ gây phiền:** hỏi người dùng khi nào haptic, âm thanh hoặc animation khiến họ mất tập trung; thử cả khi thao tác lặp lại trong thời gian dài.

Một bài đo chỉ có ý nghĩa khi mô tả **thiết bị, phiên bản hệ điều hành, bản ứng dụng, dữ liệu, điều kiện mạng, cài đặt trợ năng và cách lặp phép thử**. Không suy luận từ một máy cao cấp rằng mọi thiết bị sẽ cho trải nghiệm tương đương.

## 8. Bài tập thực hành

Một nhóm đang thiết kế ứng dụng giao hàng trên Android/iOS. Tài xế có thể **Đánh dấu đã giao**, gửi ảnh xác nhận và ghi chú; nhiều địa điểm có mạng yếu. Ứng dụng cần lưu hành động trên thiết bị và đồng bộ khi có mạng. Đội phát triển muốn dùng animation checkmark và rung mỗi khi chạm **Đã giao**.

Hãy:

1. Lập máy trạng thái từ lúc tài xế chạm nút đến lúc máy chủ xác nhận; tách rõ lỗi lưu cục bộ và lỗi đồng bộ.
2. Viết nội dung thông báo cho ít nhất năm trạng thái; nêu trường hợp có thể thử lại hoặc hoàn tác.
3. Xác định **chính xác thời điểm** được hiển thị checkmark và phát haptic; giải thích ý nghĩa của mỗi tín hiệu.
4. Thiết kế phương án cho người dùng tắt rung, bật Reduce Motion hoặc dùng TalkBack/VoiceOver.
5. Đề xuất ít nhất sáu trường hợp kiểm thử trên thiết bị thật, gồm mất mạng, chạm lặp và ứng dụng bị chuyển về nền.

**Gợi ý tự đối chiếu:** nếu hệ thống ghi hành động “Đã giao” vào hàng đợi cục bộ nhưng máy chủ chưa nhận, cần trạng thái “Đã ghi nhận trên thiết bị · Chờ đồng bộ” thay vì xác nhận đồng bộ. Checkmark có thể dùng cho việc **đã ghi nhận cục bộ** nếu nhãn làm rõ ngữ nghĩa; không nên dùng cùng một hiệu ứng mơ hồ cho mọi tầng thành công. Thông báo trợ năng và văn bản phải giữ nguyên ý nghĩa khi bỏ haptic và animation. Việc gửi nền phụ thuộc khả năng hệ điều hành; người dùng cần xem được trạng thái gửi lại khi mở ứng dụng.

## 9. Checklist cho nhóm thiết kế và phát triển

- [ ] Mỗi phản hồi trả lời được người dùng vừa làm gì, hệ thống đã làm gì và bước tiếp theo là gì.
- [ ] Đã phân biệt phản hồi nhận chạm, xử lý, lưu cục bộ và xác nhận từ máy chủ.
- [ ] Haptic chỉ dùng cho sự kiện có ý nghĩa, không lặp vô ích hoặc thay cho thông báo quan trọng.
- [ ] Animation làm rõ quan hệ, trạng thái hoặc hướng chú ý; có thời lượng và biên độ được kiểm thử.
- [ ] Thông điệp không hứa thành công khi dữ liệu chưa thật sự được lưu hoặc đồng bộ.
- [ ] Lỗi, hủy, mất mạng, quyền bị từ chối và thay đổi vòng đời đều có trạng thái phản hồi.
- [ ] UI vẫn rõ ràng khi không có rung, không nghe âm thanh hoặc khi giảm chuyển động.
- [ ] Đã thử TalkBack/VoiceOver, chữ lớn, thứ tự focus và thông báo trạng thái.
- [ ] Đã đo hiệu năng, thử trên thiết bị Android/iOS thật và đánh giá ảnh hưởng khi thao tác lặp nhiều.
- [ ] Với Flutter, React Native hay hướng đa nền tảng khác, đã xác minh plugin/bridge và khả năng phản hồi của từng OS.

**Ghi nhớ:** phản hồi tốt là phản hồi **đúng sự thật, đúng thời điểm và đủ để người dùng tiếp tục công việc**. Haptic và animation có giá trị khi củng cố ý nghĩa của tương tác; chúng không thể bù cho việc trạng thái thiếu rõ ràng hoặc lỗi nghiệp vụ chưa được xử lý.
