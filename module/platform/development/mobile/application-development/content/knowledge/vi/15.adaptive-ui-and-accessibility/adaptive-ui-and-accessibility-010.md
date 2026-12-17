# Kiểm thử giao diện bằng các cấu hình tiếp cận thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểm thử khả năng tiếp cận** với kiểm tra giao diện bằng ảnh chụp, kiểm thử chức năng và phân tích tĩnh.
2. Thiết lập các cấu hình thực tế trên **Android** (TalkBack, Switch Access, Voice Access, cỡ chữ và hiển thị, phóng đại, tương phản) và **iOS** (VoiceOver, Switch Control, Voice Control, Dynamic Type, Zoom, Reduce Motion).
3. Xây dựng ma trận kiểm thử theo thiết bị, phiên bản hệ điều hành, đầu vào, kích thước cửa sổ, ngôn ngữ, trợ năng và trạng thái nghiệp vụ.
4. Kiểm chứng **nhãn, vai trò, giá trị, trạng thái, thứ tự focus, vùng chạm, thao tác thay thế, khả năng đọc lỗi và thông báo kết quả**.
5. Phát hiện layout bị che/cắt dưới cỡ chữ lớn, bàn phím, Display Zoom, RTL, multi-window và thiết bị gập.
6. Dùng công cụ Android Studio, Accessibility Scanner, Xcode Accessibility Inspector và kiểm thử tự động đúng phạm vi.
7. Áp dụng ví dụ **Android Views, Jetpack Compose, SwiftUI/UIKit** nhằm tạo giao diện có ngữ nghĩa và trạng thái có thể kiểm tra.
8. Viết báo cáo lỗi, tiêu chí nghiệm thu và quy trình hồi quy dựa trên **khả năng người dùng hoàn thành tác vụ thật**.

**Bối cảnh module:** Một ứng dụng tạo biên bản trên Android/iOS có biểu mẫu nhập liệu, chụp/chọn ảnh, lưu ngoại tuyến và đồng bộ nền. Người dùng có thể dùng trình đọc màn hình, công tắc, giọng nói, bàn phím vật lý hoặc phóng to chữ. Một giao diện chỉ được coi là dùng được khi người dùng có thể **hoàn thành công việc bằng cách tương tác họ sử dụng**, không phải chỉ khi bản mockup trông đẹp.

## 1. Vì sao cần cấu hình tiếp cận thực tế?

Hãy xét một màn hình **Tạo biên bản** có nút Lưu màu xanh, chấm trạng thái màu vàng và một icon dấu cộng để thêm ảnh.

- Người dùng **TalkBack** có thể nghe icon là “image” thay vì “Thêm ảnh đính kèm”.
- Người dùng **VoiceOver** không biết nút Lưu bị disable vì màn hình không công bố trạng thái.
- Người dùng **Switch Control** không thể xóa ảnh vì ứng dụng chỉ cho phép kéo thả.
- Với **Dynamic Type** lớn, nút Lưu bị đẩy ra dưới cạnh màn hình và không thể cuộn đến.
- Với **Color Filters**, màu xanh/vàng không phân biệt được trạng thái đã lưu và chờ đồng bộ.
- Khi **bàn phím** mở, vùng lỗi validation có thể bị che và không tự cuộn tới.
- Một **notification** có thể mở đúng trang nhưng chuyển sang tài khoản khác khiến dữ liệu riêng tư bị hiển thị sai.

Các lỗi này có thể không xuất hiện trong screenshot test hay bài test click bằng tọa độ.

### 1.1. Ba tầng xác minh

| Tầng | Phương pháp | Phát hiện tốt | Chưa chứng minh |
| --- | --- | --- | --- |
| **Phân tích tự động** | Scanner, accessibility audit, lint, rule checks | Một số nhãn thiếu, vùng chạm nhỏ, tương phản kém | Toàn bộ hành trình dùng được bằng screen reader |
| **UI/integration test** | Semantics tree, assertion, mô phỏng tương tác | Đúng cấu trúc, hành động và state trong test | Trải nghiệm nghe và chuyển focus trên thiết bị thật |
| **Thủ công và người dùng thật** | TalkBack, VoiceOver, Switch/Voice Control, bàn phím | Có thể hoàn thành nhiệm vụ bằng công nghệ hỗ trợ | Mọi cấu hình và nhu cầu người dùng đều giống nhau |

**Không có một công cụ duy nhất đủ để kết luận ứng dụng tiếp cận được.** Công cụ tự động giúp tìm lỗi lặp; thử nghiệm thực tế giúp kiểm chứng hành vi và tính dễ hiểu.

### 1.2. Tập trung vào nhiệm vụ, không chỉ từng điều khiển

Một nhiệm vụ quan trọng:

1. Mở danh sách báo cáo.
2. Chọn tạo báo cáo mới.
3. Nhập tiêu đề và mô tả.
4. Đính kèm một ảnh bằng trình chọn hệ thống.
5. Bấm Lưu ngoại tuyến.
6. Biết rõ **đã lưu trên thiết bị, chờ đồng bộ**.
7. Quay lại danh sách và mở báo cáo vừa lưu.

Nếu phải tắt TalkBack để bấm nút đính kèm, hoặc nhờ người khác đọc thông báo lỗi, ca kiểm thử đã **thất bại** theo điều kiện đề bài.

## 2. Các nhóm nhu cầu và phương thức tương tác

| Nhóm nhu cầu | Cấu hình/công nghệ thường thử | Rủi ro chính |
| --- | --- | --- |
| Không nhìn màn hình | TalkBack / VoiceOver | Nhãn, vai trò, thứ tự đọc, trạng thái, focus |
| Thị lực thấp | Phóng đại, chữ lớn, Display Zoom | Cắt chữ, nội dung không cuộn đến, mất ngữ cảnh |
| Khó phân biệt màu | Color correction/filter, Increase Contrast | Trạng thái chỉ bằng màu, contrast kém |
| Khó dùng cử chỉ tinh | Switch Access / Switch Control | Không focus được, nút nhỏ, gesture độc quyền |
| Điều khiển bằng giọng nói | Voice Access / Voice Control | Điều khiển không có tên rõ hoặc tên trùng |
| Bàn phím ngoài | Full Keyboard Access, Tab/Shift+Tab | Focus trap, thiếu visual focus, thứ tự sai |
| Nhạy cảm chuyển động | Reduce Motion, giảm animation | Tự cuộn/chuyển động mạnh, mất trạng thái nếu tắt animation |
| Khó nghe | Không lệ thuộc vào âm thanh | Lỗi chỉ báo bằng tiếng hoặc rung |
| Cần nhiều thời gian | Tùy chọn timeout phù hợp | Dialog biến mất, phiên hết hạn làm mất input |
| Khó xử lý nội dung phức tạp | Ngôn ngữ đơn giản, cấu trúc rõ | Thông điệp mơ hồ, thao tác không thể dự đoán |

Một người có thể dùng **nhiều cài đặt đồng thời**. Vì vậy thử từng cấu hình riêng lẻ chưa đủ cho tất cả lỗi tương tác.

## 3. Chọn chuẩn tham chiếu đúng

**WCAG** là cơ sở hữu ích khi đánh giá giao diện, nhưng tiêu chí gốc dùng các đơn vị và khái niệm web. Khi kiểm thử ứng dụng native, phải xác định chuẩn áp dụng của tổ chức/pháp luật và hướng dẫn platform, không tự tuyên bố đạt WCAG chỉ từ số dp/pt.

| Hạng mục | Tham chiếu phổ biến | Chú ý khi đánh giá native |
| --- | --- | --- |
| Contrast chữ thường | WCAG AA thường **4,5:1**, có ngoại lệ | Đo màu chữ/nền hiển thị thật |
| Contrast chữ lớn | WCAG AA thường **3:1** | Áp điều kiện large text đúng chuẩn |
| Non-text contrast quan trọng | WCAG 1.4.11 thường **3:1** | Viền input, icon/trạng thái cần nhận biết |
| Không chỉ dựa vào màu | WCAG 1.4.1 | Phải có chữ, dạng biểu tượng hoặc thông tin khác |
| WCAG 2.2 AA Target Size (Minimum) | **24 × 24 CSS px** hoặc các ngoại lệ cụ thể | CSS px không quy đổi trực tiếp bằng Android dp hay iOS pt |
| WCAG Target Size (Enhanced) AAA | **44 × 44 CSS px** kèm ngoại lệ | Không nhầm AAA với AA |
| Android target được khuyên dùng | Khoảng **48dp × 48dp** cho phần tử tương tác | Kiểm tra vùng chạm thật, không chỉ kích thước icon |
| iOS target được khuyên dùng | Khoảng **44 × 44 pt** | Kiểm tra vùng tương tác, spacing và context |

Các mốc **24 CSS px**, **48dp** và **44pt** thuộc ba hệ quy chiếu khác nhau; không phải phép đổi 1:1. Khi làm release gate, ghi rõ chuẩn, phiên bản, ngoại lệ và phạm vi được đánh giá.

**Tiêu chí quan trọng:** người dùng phải **tìm được, hiểu được, kích hoạt được và nhận được phản hồi** của mọi chức năng thiết yếu.

## 4. Xây dựng ma trận nhưng tránh bùng nổ tổ hợp

Các chiều cấu hình cần cân nhắc:

- **Hệ điều hành:** Android phiên bản/target SDK được hỗ trợ; iOS deployment range được công bố.
- **Thiết bị:** điện thoại hẹp, điện thoại phổ biến, máy yếu, tablet/foldable nếu có.
- **Công nghệ hỗ trợ:** trình đọc màn hình, công tắc, giọng nói, bàn phím vật lý.
- **Hiển thị:** cỡ chữ, kích thước hiển thị, tương phản, zoom, bộ lọc màu.
- **Hướng/chế độ cửa sổ:** portrait, landscape, split/multi-window.
- **Nội dung:** chuỗi dài, ngôn ngữ RTL, dữ liệu nhiều ảnh, lỗi validation.
- **Trạng thái ứng dụng:** online/offline, login/logout, bản nháp đang nhập, process recreation.
- **Tác vụ:** tìm, tạo, sửa, lưu, đồng bộ, hủy, truy cập qua notification.

Nếu 8 trục có 4 giá trị, toàn bộ tích là **65.536** tổ hợp. Chạy đầy đủ thường không thực tế. Hãy chọn theo **rủi ro** và kết hợp các điều kiện dễ gây lỗi.

### 4.1. Ba cấp độ kiểm thử

1. **Smoke mỗi bản phát hành:** luồng chính với TalkBack/VoiceOver; chữ lớn; nhãn/lỗi; kiểm tra focus; lưu offline; vùng chạm.
2. **Theo thay đổi:** sửa navigation thì test focus/back stack; sửa camera/picker thì test nút, permission và quay lại; sửa layout thì test IME và Dynamic Type.
3. **Khám phá:** nhiều cấu hình kết hợp và người dùng công nghệ hỗ trợ thật; trường hợp ít gặp nhưng rủi ro cao.

### 4.2. Kết hợp cấu hình có lý do

Một số cặp/triple nên ưu tiên:

- TalkBack + dialog có lỗi.
- VoiceOver + trường nhập nhiều dòng.
- Dynamic Type lớn + màn hình nhỏ + bàn phím.
- Display size lớn + cửa sổ đa nhiệm hẹp.
- Switch Control + gallery có thao tác xóa.
- Reduce Motion + chuyển trạng thái lưu.
- Dark mode + Increase Contrast + disabled button.
- RTL + chuỗi nút dài.
- Offline + announcement về trạng thái đồng bộ.

Pairwise giảm số ca nhưng **không bảo đảm mọi lỗi phụ thuộc ba biến** được phát hiện. Thêm những tổ hợp ba yếu tố khi tính năng rủi ro cao.

## 5. Chuẩn bị thiết bị Android

Tên/vị trí menu có thể khác giữa các phiên bản Android, nhà sản xuất và locale. Các bước sau chỉ mô tả **nhóm cài đặt**; hãy ghi đúng giá trị trên thiết bị thực tế.

1. Chọn ít nhất một **thiết bị Android thật** trong phạm vi sản phẩm, dùng emulator bổ sung.
2. Vào **Settings → Accessibility**, bật **TalkBack**. Học cách chuyển focus và kích hoạt điều khiển theo phiên bản dịch vụ.
3. Đổi **Font size** và **Display size** từ mặc định đến mức lớn nhất được hỗ trợ.
4. Thử **Magnification**, Color correction/inversion hoặc các tùy chọn contrast có trên máy.
5. Tắt TalkBack khi cần để cấu hình **Switch Access**; dùng công tắc hoặc các phím được hỗ trợ.
6. Nếu hệ điều hành/locale hỗ trợ, dùng **Voice Access** để gọi tên điều khiển.
7. Thử bàn phím vật lý, bàn phím ảo, navigation bằng cử chỉ và ba nút.
8. Ghi kích thước cửa sổ; thử resize hoặc multi-window nếu tính năng được hỗ trợ.
9. Dùng tài khoản test và dữ liệu giả có các trường ngắn/dài, ảnh và lỗi validation.

**Quan trọng:** bật TalkBack làm cách thao tác chạm/cuộn thay đổi. Trước khi bắt đầu, biết cách tắt bằng Accessibility Shortcut hoặc Settings để không mất khả năng điều khiển máy test.

### 5.1. Điều cần ghi lại

~~~text
Device: ...
Android OS/API level: ...
App version / targetSdk: ...
TalkBack version và settings: ...
Font size và Display size: ...
Navigation mode: gesture / 3-button
Window size/orientation: ...
Input method / external keyboard: ...
Locale / layout direction: ...
Network / account state: ...
~~~

“Đã bật chữ lớn” **không đủ** để tái hiện: cần ghi mức chính xác hoặc ảnh cấu hình đã được ẩn dữ liệu nhạy cảm.

## 6. Chuẩn bị iOS và công nghệ hỗ trợ

1. Dùng **iPhone/iPad thật** để kiểm thử VoiceOver và thao tác hỗ trợ thực.
2. Vào **Settings → Accessibility → VoiceOver**, bật và luyện thao tác điều hướng; dùng Accessibility Shortcut nếu phù hợp.
3. Trong phần cài đặt chữ/hiển thị, thử **Larger Text** và các mức **Dynamic Type Accessibility Sizes**.
4. Thử **Bold Text, Increase Contrast, Differentiate Without Color, Color Filters** khi có.
5. Thử **Reduce Motion** và khi cần **Reduce Transparency**.
6. Thử **Switch Control, Voice Control, Full Keyboard Access** nếu đó là tính năng trong phạm vi QA.
7. Thử **Zoom/Display Zoom** theo thiết bị.
8. Trên iPad, thử cửa sổ chia đôi hoặc thay đổi kích thước nếu ứng dụng hỗ trợ.
9. Ghi phiên bản iOS, thiết bị, Dynamic Type category, ngôn ngữ, loại cài đặt và trạng thái ứng dụng.

**Giới hạn Simulator:** Có thể dùng iOS Simulator để xem nhiều layout/trạng thái và chạy UI test, nhưng không được coi đó là bằng chứng tương đương kiểm thử **VoiceOver thực trên thiết bị vật lý**. Apple hướng dẫn thực hiện accessibility testing bằng công nghệ hỗ trợ trực tiếp trên thiết bị.

## 7. Kiểm thử TalkBack theo quy trình đầu-cuối

### 7.1. Bốn câu hỏi cho mỗi điều khiển

1. **Có tìm được?** Phần tử có trong accessibility tree và đi tới bằng thao tác TalkBack?
2. **Có hiểu được?** Nhãn, vai trò, trạng thái, giá trị, gợi ý có đúng?
3. **Có kích hoạt được?** Có thể chọn, nhập hoặc thực hiện hành động?
4. **Có nhận phản hồi?** Sau hành động, screen reader có cho biết kết quả?

Một nút dấu cộng có thể được đọc như sau:

| Lời đọc | Nhận xét |
| --- | --- |
| “Button” | Không biết hành động |
| “Plus button” | Còn mơ hồ về đối tượng |
| “Thêm ảnh đính kèm, nút” | Có ý nghĩa |
| “Thêm ảnh đính kèm, nút, không khả dụng” | Có cả trạng thái không thể sử dụng |

Cách TalkBack phát âm và thứ tự cụm từ có thể khác theo phiên bản/locale. Kiểm tra **ý nghĩa và khả năng thao tác**, không ép một chuỗi phiên âm cứng cho mọi máy.

### 7.2. Thứ tự focus

Ví dụ một trình tự hợp lý:

~~~text
Tiêu đề màn hình
→ Nhãn Tiêu đề
→ Ô nhập tiêu đề
→ Nhãn Mô tả
→ Ô nhập mô tả
→ Thêm ảnh đính kèm
→ Danh sách ảnh đã thêm
→ Trạng thái lưu
→ Hủy
→ Lưu biên bản
~~~

Đây là trình tự minh họa. Có thể nhóm nhãn và ô nhập thành một node có ngữ nghĩa đầy đủ nếu API làm được và không che điều khiển cần thao tác.

**Lỗi cần tìm:** focus nhảy vào nội dung phía sau một modal, lặp lại cùng một node nhiều lần hoặc bỏ qua nút quan trọng.

### 7.3. Sau khi mở picker/dialog

Kiểm tra:

- Focus bắt đầu ở nội dung/modal phù hợp.
- Nút hủy/đóng có tên rõ.
- Trở lại màn hình trước, focus có vị trí hợp lý.
- Khi chọn ảnh, người dùng biết ảnh đã được thêm.
- Hủy picker không làm form mất dữ liệu hoặc xóa trạng thái.
- Không phải tắt TalkBack để hoàn thành thao tác.

## 8. Kiểm thử VoiceOver trên iOS

VoiceOver sử dụng ngữ nghĩa được cung cấp bởi UIKit/SwiftUI. Điều cần kiểm tra gồm **label, value, traits, hints, actions** và trật tự điều hướng.

| Thuộc tính | Ví dụ |
| --- | --- |
| Label | “Lưu biên bản” |
| Trait/role | Button |
| Value | “Bật” hay “Tắt” với Toggle khi thích hợp |
| Hint | “Lưu bản nháp trên thiết bị” nếu có ích |
| State | Không khả dụng, được chọn, đang xử lý theo API |
| Custom action | “Xóa ảnh”, “Xem chi tiết” nếu thao tác riêng cần thiết |

Không đặt toàn bộ thông tin vào một **label quá dài**; VoiceOver có thể cung cấp vai trò/trạng thái nếu semantic đúng.

### 8.1. Bài thử bắt buộc

- Đi qua mọi control với VoiceOver.
- Dùng Rotor theo những khả năng được ứng dụng/OS hỗ trợ để tìm cấu trúc hoặc điều khiển.
- Nhập text và nghe tên trường đã nhập.
- Bấm Lưu với form thiếu trường; biết **trường nào lỗi và cách sửa**.
- Mở sheet, đóng, kiểm tra focus trở về đúng chỗ.
- Xem ảnh: ảnh chức năng có mô tả, ảnh trang trí không gây tiếng ồn.
- Đọc nhãn trạng thái PENDING/FAILED/SYNCED mà không nhìn màu.
- Chuyển tài khoản, nhận thông báo cũ và xác minh nội dung không bị lộ.

### 8.2. Focus khi modal xuất hiện

Với một dialog có nhiều nút, focus không nên tiếp tục lướt vào View phía sau nếu modal chặn tương tác. Sau dismiss, focus nên quay lại nút đã mở dialog hoặc vị trí có ý nghĩa.

**Không chứng minh được vấn đề này bằng screenshot tĩnh.** Cần theo dõi thứ tự VoiceOver thực, đôi khi kết hợp Accessibility Inspector.

## 9. Font scale và Dynamic Type

### 9.1. Những mức cần thử

| Mức | Lý do |
| --- | --- |
| Mặc định | Baseline |
| Tăng vừa | Phát hiện constraint quá chặt |
| Cao | Kiểm tra wrap, scroll và footer |
| Tối đa OS hỗ trợ | Phát hiện nút không thể chạm, text bị cắt |
| Accessibility Sizes iOS | Đánh giá Dynamic Type đặc biệt lớn |
| Font lớn + Display Zoom + cửa sổ hẹp | Kiểm tra tương tác phức tạp |
| Font lớn + IME đang mở | Kiểm tra field focus, lỗi và nút Lưu |

Android ở các phiên bản hiện đại có thể dùng **font scaling phi tuyến**; không tính rằng mỗi thành phần sẽ lớn chính xác theo tỷ lệ tuyến tính. iOS dùng text styles và Dynamic Type categories.

### 9.2. Điều kiện PASS

- Văn bản cần đọc không mất ý nghĩa do ellipsize/cắt.
- Nút hành động vẫn trong vùng có thể cuộn tới.
- Hai nút Hủy/Lưu không đè nhau.
- Ô nhập cuối vẫn thấy khi bàn phím mở.
- Dialog có đường đóng ngay cả khi nội dung tăng chiều cao.
- Lỗi validation vẫn đọc và sửa được.
- Không bị crash hoặc mất bản nháp sau layout recreation.

### 9.3. Giải pháp kiến trúc

- Android Views: dùng **sp**, wrap_content, ScrollView, ràng buộc và WindowInsets phù hợp.
- Compose: dùng text styles theo hệ thống, cho phép wrap, layout thích ứng theo không gian.
- SwiftUI: dùng **Dynamic Type**, stack linh hoạt và môi trường kích thước chữ.
- UIKit: dùng **UIFont.preferredFont**, **adjustsFontForContentSizeCategory**, Auto Layout.
- Tránh chiều cao cứng nhỏ hơn text và **không khóa fontScale về 1** để giữ mockup.
- Khi không đủ ngang, đổi một hàng nút thành cột dọc hoặc bố trí hai tầng.

## 10. Display size, phóng đại và kích thước cửa sổ

**Font size** chủ yếu ảnh hưởng chữ; **Display size/Display Zoom** có thể tác động kích thước UI và diện tích nhìn thấy. Người dùng có thể dùng cả hai.

Khi bật Magnification/Zoom:

- Chỉ một vùng màn hình được nhìn thấy.
- Focus/nội dung nhập cần nằm ở khu vực có thể truy cập.
- Thông báo không nên xuất hiện chớp nhoáng ở vị trí không liên quan.
- Hành động chính có thể được tìm và thực hiện dù người dùng không nhìn thấy toàn màn hình cùng lúc.
- Không dùng tooltip chỉ hiện ngắn làm phương tiện duy nhất báo lỗi.

### 10.1. Multi-window và foldable

Một tablet có thể chạy ứng dụng trong cửa sổ rất hẹp. Một điện thoại gập có thể resize khi màn hình mở/đóng.

Kiểm tra:

1. Cửa sổ thu hẹp trong lúc nhập liệu.
2. Nút Lưu/Hủy còn truy cập.
3. Nội dung tự cuộn, không bị khuất bởi system bars/IME.
4. Thứ tự focus từ cột trái sang cột phải hợp lý trên layout rộng.
5. Khi quay từ layout hai cột về một cột, bản nháp không mất.
6. VoiceOver/TalkBack không nhảy focus sang cửa sổ khác ngoài ý muốn.

## 11. Tương phản và trạng thái không phụ thuộc màu

Thử **light/dark mode**, bộ lọc màu, Increase Contrast, Differentiate Without Color hoặc tùy chọn tương đương có sẵn.

Một giao diện sai:

~~~text
● Xanh  → Đã đồng bộ
● Vàng → Chờ đồng bộ
● Đỏ   → Lỗi
~~~

Một giao diện có ý nghĩa hơn:

~~~text
✓ Đã lưu trên thiết bị
⏳ Chờ đồng bộ
! Chưa lưu được; hãy thử lại
✓ Đã đồng bộ với máy chủ
~~~

Các ký hiệu không thay **accessible text**. Trình đọc màn hình phải nhận được một thông báo thực, và cả người không phân biệt màu vẫn hiểu được state.

**Đo contrast của giao diện được render thực**, không chỉ lấy mã màu từ design token. Disabled state, opacity, ảnh nền hoặc overlay có thể làm contrast giảm.

### 11.1. Biểu đồ và bản đồ

- Không chỉ dùng màu để phân biệt đường hoặc khu vực.
- Có dữ liệu dạng bảng/tóm tắt hoặc thông tin semantic phù hợp.
- Nếu bản đồ là cách duy nhất chọn công trình, cung cấp **danh sách công trình có thể chọn**.
- Với ảnh đính kèm cần nhận biết, dùng mô tả có ý nghĩa; không đọc mỗi tên file kỹ thuật.
- Phóng đại và VoiceOver/TalkBack đều cần đường hoàn thành tác vụ.

## 12. Thao tác thay thế: công tắc, giọng nói và bàn phím

### 12.1. Switch Access (Android) và Switch Control (iOS)

Một ca kiểm thử công tắc:

1. Bật công nghệ công tắc.
2. Mở danh sách báo cáo.
3. Quét đến mục tạo mới.
4. Nhập dữ liệu với cơ chế OS hỗ trợ.
5. Mở trình chọn ảnh.
6. Xóa một ảnh.
7. Bấm Lưu.
8. Nhận thông báo trạng thái.

**Fail nếu** nút không thuộc vòng focus/quét, chỉ có cử chỉ vuốt để xóa ảnh, hoặc người dùng phải chạm đúng pixel để mở menu.

### 12.2. Voice Access/Voice Control

Kiểm tra điều khiển có **tên gọi rõ và không mơ hồ**:

- Tên “Thêm ảnh đính kèm” tốt hơn “Plus”.
- Trong một danh sách có nhiều nút “Mở”, nên cung cấp ngữ cảnh tương ứng với điều khiển/entry.
- Nút không thể gọi hoặc menu không có nhãn là lỗi.
- Khả năng nhận diện lời nói phụ thuộc **ngôn ngữ, OS và tính năng hỗ trợ thực tế**; không tự giả định tiếng Việt được hỗ trợ hoàn toàn.

### 12.3. Bàn phím vật lý

Thử Tab, Shift+Tab, Enter/Space, Escape/Back theo platform:

- Thứ tự focus rõ ràng, không bị bẫy trong modal.
- Focus có chỉ báo thị giác.
- Có thể nhập, sửa, lưu và quay lại mà không chạm màn hình.
- Không có thao tác bắt buộc kéo thả hoặc giữ chạm.
- Trong multi-window, không nhảy focus khó hiểu giữa cửa sổ.

## 13. Vùng chạm và gesture

Một icon 20dp không tự động có vùng chạm 48dp; tương tự một icon 20pt không tự có vùng tương tác 44pt.

**Phải đo vùng nhấn thực**, bao gồm:

- Container mở rộng vùng chạm;
- Các nút bên cạnh có chồng lấn không;
- Overlay trong suốt có chặn chạm không;
- IME/navigation bar có che vùng nhấn không;
- Focus highlight có đúng phạm vi hành động không.

Một nút Xóa ảnh chỉ hiện khi **swipe thumbnail** cần đường thay thế như nút menu “Xóa ảnh” hoặc custom accessibility action. Nếu dùng **long press**, người sử dụng Switch Control hoặc Voice Control phải có phương án tương đương.

WCAG 2.2 có tiêu chí cho các **dragging movements** đối với nội dung web. Trong app native, dùng tinh thần tương tự: không ép thao tác kéo chính xác nếu có thể thay bằng một mục chọn hoặc nút điều khiển đơn giản.

## 14. Chuyển động, rung, âm thanh và timeout

### 14.1. Reduce Motion

Trên iOS có Reduce Motion; Android có các cài đặt giảm/tắt animation tùy phiên bản.

Kiểm tra:

- Animation không phải tín hiệu duy nhất báo hoàn thành.
- Có thể tắt/giảm chuyển động mà không mất thông tin.
- Carousel tự chuyển không giành focus liên tục.
- Loader vẫn có trạng thái đọc được.
- Lỗi không biến mất trước khi người dùng kịp hiểu.
- Không có hiệu ứng nhấp nháy hoặc parallax gây khó chịu không cần thiết.

### 14.2. Âm thanh và phản hồi xúc giác

Không chỉ rung hoặc phát âm báo khi Lưu thất bại. Cần **text và semantic status**. Nếu tắt âm, người dùng vẫn phải hiểu kết quả.

### 14.3. Timeout

Với session hoặc form có thời hạn:

- Phân biệt timeout do yêu cầu bảo mật với timeout tùy tiện.
- Cho cảnh báo và cơ chế gia hạn khi được phép.
- Không tự làm mất bản nháp đã commit.
- Dialog timeout phải dùng được bằng screen reader và công tắc.
- Sau đăng nhập lại, kiểm tra account và quyền trước khi hiển thị bản nháp.

## 15. Form, validation và trạng thái offline

Một biểu mẫu đúng cần:

- Nhãn không biến mất khi người dùng nhập.
- Hướng dẫn định dạng rõ nếu bắt buộc.
- Trạng thái disabled/required/read-only theo ngữ nghĩa.
- Thông báo lỗi có thể tìm theo focus và hiểu trường cần sửa.
- Nút Lưu luôn truy cập được ở kích thước chữ trong phạm vi hỗ trợ.
- Có phản hồi chính xác sau commit.

### 15.1. Lỗi phải gắn với trường

Ví dụ:

~~~text
Tiêu đề biên bản
[                              ]
Lỗi: Tiêu đề không được để trống.
~~~

Một thông báo “Form invalid” ở cuối màn hình **không đủ** nếu người dùng không biết ô nào bị lỗi và không thể di chuyển tới đó.

### 15.2. Trạng thái lưu không đồng nghĩa đồng bộ

| Trạng thái | Thông điệp gợi ý | Bằng chứng |
| --- | --- | --- |
| **EDITING** | “Chưa lưu” | Input đang được sửa |
| **SAVING** | “Đang lưu trên thiết bị” | Đã bắt đầu thao tác, chưa có commit |
| **SAVED_LOCALLY** | “Đã lưu trên thiết bị” | Local transaction thành công |
| **PENDING_SYNC** | “Chờ đồng bộ khi có kết nối” | Chưa có xác nhận backend |
| **SYNCED** | “Đã đồng bộ” | Server xác nhận hợp lệ |
| **FAILED** | “Chưa lưu được; hãy thử lại” | Lỗi đã được phân loại |

**Không** phát announcement “Đã đồng bộ” chỉ vì background job vừa được xếp lịch. Trạng thái nghiệp vụ phải được tính ở repository/use case, không phải đoán từ màu spinner.

### 15.3. Picker, quyền và thông báo

Thử thêm/hủy ảnh bằng screen reader hoặc Switch Control. Khi quay lại từ picker, form không được mất. Nếu quyền bị từ chối, thông báo phải nói lý do và có đường tiếp tục phù hợp.

Notification/widget cũng cần có nhãn và không lộ dữ liệu nhạy cảm. Khi tài khoản A đăng xuất, một notification cũ không được mở cache của A dưới phiên B.

## 16. Android Views: nhãn trường và live region

Ví dụ một đoạn XML minh họa nhãn hiển thị, input có kích thước tối thiểu và trạng thái lưu đọc được.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/reportTitleLabel"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:labelFor="@id/reportTitleInput"
        android:text="@string/report_title_label"
        android:textSize="16sp" />

    <EditText
        android:id="@+id/reportTitleInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:minHeight="48dp"
        android:hint="@string/report_title_hint"
        android:inputType="textCapSentences" />

    <TextView
        android:id="@+id/saveStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="12dp"
        android:accessibilityLiveRegion="polite"
        android:text="@string/report_not_saved"
        android:textSize="14sp" />

    <Button
        android:id="@+id/saveButton"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:minHeight="48dp"
        android:text="@string/save_report" />
</LinearLayout>
~~~

Chuỗi cần được định nghĩa trong **strings.xml**; ví dụ:

~~~xml
<resources>
    <string name="report_title_label">Tiêu đề biên bản</string>
    <string name="report_title_hint">Nhập tiêu đề</string>
    <string name="report_not_saved">Chưa lưu</string>
    <string name="save_report">Lưu biên bản</string>
    <string name="report_saved_locally">Đã lưu trên thiết bị, chờ đồng bộ</string>
    <string name="report_failed">Chưa lưu được; hãy thử lại</string>
</resources>
~~~

**Điểm cần hiểu:**

- **labelFor** gắn nhãn với trường theo Android Views API; vẫn cần nghe thử bằng TalkBack.
- **sp** giúp chữ theo hệ thống.
- **minHeight** không tự chứng minh mọi vùng chạm đủ lớn hoặc không bị overlay.
- **accessibilityLiveRegion="polite"** cung cấp gợi ý thông báo thay đổi theo hướng không khẩn cấp; phải kiểm tra TalkBack thực.
- Không đặt contentDescription trùng text trên tất cả TextView: có thể tạo lời đọc lặp.
- Layout ví dụ chưa chứa ScrollView/WindowInsets cho toàn form; trong màn hình thật phải xử lý bàn phím và cửa sổ.

### 16.1. Render từ state nghiệp vụ

~~~kotlin
sealed interface SaveUiState {
    data object Editing : SaveUiState
    data object Saving : SaveUiState
    data object SavedLocally : SaveUiState
    data object Failed : SaveUiState
}

fun renderSaveStatus(
    status: TextView,
    button: Button,
    state: SaveUiState
) {
    when (state) {
        SaveUiState.Editing -> {
            status.setText(R.string.report_not_saved)
            button.isEnabled = true
        }
        SaveUiState.Saving -> {
            status.text = "Đang lưu trên thiết bị"
            button.isEnabled = false
        }
        SaveUiState.SavedLocally -> {
            status.setText(R.string.report_saved_locally)
            button.isEnabled = true
        }
        SaveUiState.Failed -> {
            status.setText(R.string.report_failed)
            button.isEnabled = true
        }
    }
}
~~~

Đây là đoạn render trong Activity/Fragment sau khi View đã được tìm/binding và có imports. **State SavedLocally chỉ được phát sau repository commit**. Không chạy I/O nặng ở main thread.

**Tránh spam:** Không cập nhật status text mỗi giây với cùng một giá trị chỉ vì worker còn retry; điều đó có thể làm TalkBack ngắt lời người dùng liên tục.

## 17. Jetpack Compose: semantics và kiểm thử

Compose xây dựng **semantics tree** để accessibility services và test APIs sử dụng. Component Material thường có ngữ nghĩa sẵn, nhưng custom component cần kiểm tra.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun SaveReportSection(
    isSaving: Boolean,
    statusText: String,
    onSave: () -> Unit
) {
    Column(modifier = Modifier.padding(16.dp)) {
        Button(
            onClick = onSave,
            enabled = !isSaving
        ) {
            Text("Lưu biên bản")
        }

        Text(
            text = statusText,
            modifier = Modifier.semantics {
                liveRegion = LiveRegionMode.Polite
            }
        )
    }
}
~~~

**Lưu ý:** Đây là component UI; onSave chỉ phát hành động. Dữ liệu cần qua ViewModel/repository, và UI chỉ nói SavedLocally sau local commit.

### 17.1. Icon và card

- Icon trang trí cạnh text đầy đủ không cần bị đọc hai lần.
- Icon là control riêng phải có tên hành động rõ.
- Nếu toàn card clickable, có thể gộp semantics để thành phần tử rõ nghĩa.
- Nếu card có nhiều nút độc lập, không gộp đến mức mất các hành động con.
- **clearAndSetSemantics** có thể ẩn semantics của các con; chỉ dùng khi hiểu rõ hậu quả.
- RecyclerView/LazyColumn cần giữ item identity ổn định để không làm focus nhảy sai khi danh sách cập nhật.

### 17.2. Test assertion

~~~kotlin
// Đoạn minh họa trong Compose UI test, có composeTestRule.

composeTestRule
    .onNodeWithText("Lưu biên bản")
    .assertExists()
    .assertHasClickAction()

composeTestRule
    .onNodeWithText("Đã lưu trên thiết bị, chờ đồng bộ")
    .assertExists()
~~~

Các imports và quy trình dựng màn hình phụ thuộc setup Compose UI Test. Test tìm được node **không chứng minh** Focus/TalkBack đã đọc hợp lý hoặc toàn bộ luồng có thể hoàn thành. Bổ sung device test.

## 18. SwiftUI: Dynamic Type và nhãn rõ ràng

~~~swift
import SwiftUI

struct SaveReportSection: View {
    @Environment(\.dynamicTypeSize) private var typeSize

    let isSaving: Bool
    let statusText: String
    let onSave: () -> Void

    var body: some View {
        Group {
            if typeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 12) {
                    controls
                }
            } else {
                HStack(alignment: .center, spacing: 12) {
                    controls
                }
            }
        }
        .padding()
    }

    @ViewBuilder
    private var controls: some View {
        Text(statusText)
            .font(.body)

        Button("Lưu biên bản", action: onSave)
            .disabled(isSaving)
            .frame(minHeight: 44)
    }
}
~~~

**Giải thích:**

- Text theo style **body** thay vì một font pixel cố định.
- Ở Accessibility Sizes, dùng stack dọc để chữ không ép nút ra khỏi màn hình.
- **minHeight: 44** chỉ là một phần của kiểm tra vùng chạm, không bảo đảm đủ chiều ngang/spacing.
- Cần SDK SwiftUI hỗ trợ **dynamicTypeSize.isAccessibilitySize**.
- Không dùng code này làm bằng chứng đã đủ VoiceOver/Voice Control; phải thử bằng công nghệ hỗ trợ.

### 18.1. Field có label thực

~~~swift
import SwiftUI

struct TitleInput: View {
    @Binding var title: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Tiêu đề biên bản")
                .font(.headline)

            TextField("Nhập tiêu đề", text: $title)
                .textFieldStyle(.roundedBorder)
                .accessibilityLabel("Tiêu đề biên bản")
        }
        .padding()
    }
}
~~~

Trong dự án thực tế, dùng localization và hiển thị validation error gắn ngữ cảnh. Đừng chỉ có placeholder vì nó không thay thế hoàn toàn nhãn trường.

### 18.2. UIKit với Dynamic Type

~~~swift
import UIKit

final class ReportTitleLabel: UILabel {
    override init(frame: CGRect) {
        super.init(frame: frame)
        numberOfLines = 0
        font = UIFont.preferredFont(forTextStyle: .headline)
        adjustsFontForContentSizeCategory = true
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        numberOfLines = 0
        font = UIFont.preferredFont(forTextStyle: .headline)
        adjustsFontForContentSizeCategory = true
    }
}
~~~

Không đặt constraint chiều cao quá nhỏ cho label này. UIKit Auto Layout cần cho phép nội dung lớn lên, và màn hình phải có cách cuộn thích hợp.

### 18.3. Announcement sau kết quả thật

~~~swift
import UIKit

func announceSavedLocally() {
    UIAccessibility.post(
        notification: .announcement,
        argument: "Đã lưu trên thiết bị, chờ đồng bộ"
    )
}
~~~

Chỉ phát sau commit thực, ở execution context phù hợp với UI. Không phát thông báo liên tục khi background sync lặp lại; chọn những **thay đổi state có ý nghĩa**.

## 19. Công cụ tự động và giới hạn

### 19.1. Android

| Công cụ | Hữu ích để | Không thay thế |
| --- | --- | --- |
| **Accessibility Scanner** | Gợi ý thiếu nhãn, vùng chạm, contrast | TalkBack/Switch Access trên luồng thật |
| **Compose UI Check** trong Android Studio nếu được hỗ trợ | Phát hiện vấn đề preview về layout/contrast | Runtime IME, permissions, data động |
| **Espresso AccessibilityChecks** cho Views | Một số vấn đề trong instrumented tests | Trải nghiệm nghe và focus |
| **Robolectric checks** nếu được tích hợp | Một số quy tắc test không cần device | Thiết bị và service trợ năng thật |
| **Compose UI Test** | Semantics, text, click, state | Voice Access, TalkBack thực |
| **UI Automator** | Chạy luồng qua app/system UI, quan sát node | Đánh giá nội dung lời đọc theo người dùng |
| **Layout Inspector** | Cây View, bounds, overlap | Mọi nhu cầu tiếp cận |
| **Play pre-launch accessibility report** nếu dùng Play Console | Bổ sung cảnh báo trong kênh phát hành | Release gate và manual QA |

### 19.2. Apple

| Công cụ | Hữu ích để | Không thay thế |
| --- | --- | --- |
| **Accessibility Inspector** | Khảo sát nhãn, traits và cây accessibility | VoiceOver thực trên iPhone/iPad |
| **Xcode accessibility audits** | Kiểm tra nhãn, hit region, contrast, text clipping/Dynamic Type trong phạm vi tool | Toàn bộ journey |
| **XCTest/XCUITest** | Tìm control và test tương tác | Cảm giác/đường đọc của VoiceOver |
| **SwiftUI Previews** | Kiểm tra một số Dynamic Type variants | Multi-scene, IME, hỗ trợ vật lý |
| **Instruments** | Hiệu năng và resource issues | Tiêu chí accessibility |
| **VoiceOver, Switch/Voice Control** | Kiểm chứng thao tác thực | Phép chứng nhận bao phủ mọi người dùng |

### 19.3. Tự động hóa không là chứng nhận

Một ảnh chụp pass nhưng:

- VoiceOver không tới được nút Đóng.
- Nút “+” không có nhãn.
- TalkBack đọc lỗi lặp lại 10 lần.
- Switch Control không có hành động Xóa ảnh.
- Bàn phím ngoài bị kẹt focus.
- Sau local commit lỗi, UI vẫn báo “Đã lưu”.

Do đó, **scanner xanh** không phải tiêu chí duy nhất để phát hành. Ngược lại, cảnh báo của scanner cũng cần triage đúng thực tế, không tắt bừa để làm sạch báo cáo.

## 20. Quy trình kiểm thử, báo lỗi và release gate

### 20.1. Sáu bước triển khai

~~~mermaid
flowchart TD
    A["Chọn tác vụ theo rủi ro"] --> B["Thiết lập thiết bị và trợ năng"]
    B --> C["Thực hiện chỉ bằng phương thức đã chọn"]
    C --> D["Ghi focus, lời đọc, tương tác, state"]
    D --> E["Phân loại và sửa đúng tầng"]
    E --> F["Chạy lại ca gốc và ca tương tác"]
    F --> G["Đánh giá release gate"]
~~~

**Không “cứu” test bằng cách tắt công nghệ hỗ trợ giữa chừng.** Nếu phải tắt TalkBack/VoiceOver hoặc dùng một phương thức không thuộc kịch bản mới bấm được Lưu, đó là lỗi.

### 20.2. Báo cáo lỗi tái hiện

~~~text
Mã lỗi: A11Y-MOB-###
App/build: ...
OS version, target SDK/deployment: ...
Thiết bị và cỡ cửa sổ: ...
Công nghệ hỗ trợ: TalkBack / VoiceOver / Switch / Voice...
Phiên bản/config công nghệ hỗ trợ: ...
Cỡ chữ/hiển thị/zoom: ...
Tương phản, bộ lọc màu, Reduce Motion: ...
Bàn phím, IME, RTL/locale: ...
Điều kiện dữ liệu: login/offline/permission/reportId giả...
Bước thực hiện bằng đúng phương thức: ...
Kết quả mong đợi: ...
Kết quả thực tế: lời đọc, focus, không thể chọn...
Video/ảnh/log đã lọc dữ liệu nhạy cảm: ...
Mức ảnh hưởng, khả năng tái hiện: ...
~~~

**Lời được đọc và thứ tự focus** thường quan trọng hơn screenshot khi báo lỗi screen reader.

### 20.3. Triage theo mức ảnh hưởng

| Mức | Ví dụ |
| --- | --- |
| **Chặn phát hành** | Không thể đăng nhập hoặc lưu dữ liệu qua screen reader ở luồng chính; lộ dữ liệu khác tài khoản |
| **Cao** | Nút Lưu biến mất ở chữ lớn; validation error không được trình đọc màn hình biết |
| **Trung bình** | Focus order vòng vèo nhưng vẫn hoàn thành; nhãn phụ thiếu ngữ cảnh |
| **Thấp** | Chi tiết spacing/wording ít ảnh hưởng và có đường thao tác rõ |

Đừng tự cho rằng lỗi ở một cấu hình “ít người dùng” có thể bỏ qua; căn cứ vào **mức độ chặn nhiệm vụ, dữ liệu, bảo mật và đối tượng sản phẩm**.

## 21. Ma trận kiểm thử FieldReports

| ID | Cấu hình | Nhiệm vụ | PASS khi |
| --- | --- | --- | --- |
| **ACC01** | Android + TalkBack | Mở danh sách và biên bản | Focus, nhãn, Back hợp lý |
| **ACC02** | Android + TalkBack | Lưu form thiếu title | Nghe tên trường/lỗi và sửa được |
| **ACC03** | Android + TalkBack | Thêm/hủy picker | Có thông báo, không mất form |
| **ACC04** | Android + Switch Access | Tạo và lưu | Tất cả hành động chính chọn được |
| **ACC05** | Android + Voice Access | Gọi nút theo tên | Không mơ hồ trong locale hỗ trợ |
| **ACC06** | Android font size cực đại | Form + IME | Không che nút hay lỗi |
| **ACC07** | Android Display size lớn | Cửa sổ hẹp | Cuộn/focus hoạt động |
| **ACC08** | Android color correction | Xem trạng thái sync | Không chỉ dựa vào màu |
| **ACC09** | Android magnification | Đóng dialog | Tìm được hành động |
| **ACC10** | Android bàn phím ngoài | Điền form | Không focus trap |
| **ACC11** | Android RTL | Duyệt danh sách | Thứ tự và icon có nghĩa |
| **ACC12** | Android multi-window | Resize khi nhập | Không mất dữ liệu |
| **ACC13** | iOS + VoiceOver | Mở chi tiết | Label, trait, focus rõ |
| **ACC14** | iOS + VoiceOver | Lỗi validation | Biết lỗi và sửa được |
| **ACC15** | iOS + VoiceOver | Lưu offline | Nghe đúng SavedLocally/Pending |
| **ACC16** | iOS + Switch Control | Chọn và xóa ảnh | Không bắt buộc vuốt |
| **ACC17** | iOS + Voice Control | Gọi nút | Tên điều khiển rõ |
| **ACC18** | iOS + Full Keyboard Access | Modal và form | Focus và Escape đúng |
| **ACC19** | iOS + Dynamic Type lớn | Form và footer | Không cắt hoặc mất nút |
| **ACC20** | iOS + Reduce Motion | Loading/navigation | Vẫn hiểu trạng thái |
| **ACC21** | iOS + Increase Contrast | Lỗi và disabled button | Tương phản đủ theo tiêu chí |
| **ACC22** | iOS + Zoom | Nút Lưu | Có thể tìm và kích hoạt |
| **ACC23** | iPad đa cửa sổ | Hai scene/resize | Focus đúng scene |
| **ACC24** | Cả hai OS offline | Lưu report | Chỉ báo SavedLocally sau commit |
| **ACC25** | Cả hai OS timeout/login | Đăng nhập lại | Không mất bản nháp đã lưu |
| **ACC26** | Cả hai OS tài khoản A/B | Chạm notification cũ | Không lộ dữ liệu A cho B |
| **ACC27** | Cả hai OS process recreation | Mở draft đã lưu | Đọc từ repository |
| **ACC28** | Cả hai OS dark mode | Kiểm tra contrast/state | Chức năng không chỉ bằng màu |
| **ACC29** | Cả hai OS nhiều ảnh | Chọn/xóa | Đúng nhãn, không lỗi focus |
| **ACC30** | Chữ lớn + screen reader + IME | Lưu form dài | Hoàn thành đầu-cuối |

### 21.1. Ưu tiên smoke nếu nguồn lực hạn chế

Với ứng dụng nhập dữ liệu hiện trường, thường ưu tiên **ACC02, ACC04, ACC06, ACC14, ACC16, ACC19, ACC24, ACC26, ACC30**. Đây là gợi ý, không thay thế phân tích rủi ro riêng.

### 21.2. Không chỉ test happy path

Thử:

- Trường rỗng hoặc sai định dạng.
- Hết quyền camera/ảnh.
- Hủy picker.
- Không có mạng.
- Lưu local thất bại.
- Đồng bộ đang chờ.
- Session hết hạn.
- Biên bản bị xóa/thu hồi quyền.
- Callback đến muộn sau khi user đổi tài khoản.
- App được tạo lại khi đang nhập.

Các trường hợp lỗi thường là nơi trạng thái semantic và announcement bị bỏ quên.

## 22. Case study: màn hình đẹp nhưng không thể hoàn thành

Sau redesign, FieldReports gặp các phản hồi:

1. Dynamic Type lớn trên iPhone làm nút Lưu ra khỏi vùng nhìn.
2. TalkBack chỉ đọc nút đính kèm là “image”.
3. Lỗi validation bị bàn phím Android che.
4. VoiceOver liên tục đọc “Đang đồng bộ” vì state cập nhật mỗi giây.
5. Switch Control không thể xóa ảnh vì chỉ có cử chỉ vuốt.
6. UI hiện check xanh ngay khi người dùng bấm Lưu, dù local DB có thể lỗi.
7. iPad hai cột đọc focus sang footer trước khi đọc hết form.

### 22.1. Phân tích nguyên nhân

| Vấn đề | Tầng cần sửa |
| --- | --- |
| Lưu ngoài màn hình | Dynamic Type/layout/scroll/safe area |
| Nhãn “image” | Accessibility semantics |
| Validation bị che | IME insets/focus và vùng cuộn |
| Announcement dồn dập | Điều phối thông báo state |
| Không xóa được bằng switch | Cung cấp hành động thay thế |
| Check xanh sớm | Repository/UI state hợp đồng lưu |
| Focus sai cột | Traversal order, layout semantics |

### 22.2. Trình tự sửa và nghiệm thu

1. Tái hiện với thiết bị/cấu hình thực.
2. Ghi video hoặc chuỗi focus/lời đọc an toàn.
3. Xác định lỗi là semantics, layout, lifecycle hay business logic.
4. Sửa ở đúng tầng, không che lỗi bằng cách tắt kiểm tra.
5. Chạy lại ca lỗi gốc.
6. Thử thêm chữ lớn + IME, screen reader + dialog, Switch Control + picker.
7. Cập nhật kiểm thử tự động và release gate.

**Nghiệm thu:** Người dùng có thể nhập/sửa/lưu, biết rõ local commit và đồng bộ; không có rò dữ liệu; các điều khiển thiết yếu không bị cắt hoặc thiếu hành động.

## 23. Bài tập thực hành

### 23.1. Đề bài

Ứng dụng FieldReports hiện có:

- Header và footer đặt chiều cao cố định.
- Nút Hủy/Lưu ngang, chữ luôn một dòng.
- Placeholder là tên trường duy nhất.
- Xóa ảnh chỉ bằng vuốt.
- Màu xanh/vàng/đỏ đại diện trạng thái đồng bộ.
- Lỗi lưu chỉ phát rung, không hiển thị text.
- Icon đóng hình X rất nhỏ.
- Chưa có test bằng TalkBack, VoiceOver hay Switch Control.
- Một screenshot test ở cỡ chữ mặc định luôn pass.

**Yêu cầu:**

1. Chỉ ra ít nhất **10 rủi ro**.
2. Đề xuất ma trận Android với TalkBack, font size, Display size, Switch Access, IME, color correction.
3. Đề xuất ma trận iOS với VoiceOver, Dynamic Type Accessibility Sizes, Reduce Motion, Switch Control, Voice Control.
4. Viết kịch bản **Given/When/Then** tạo và lưu biên bản chỉ dùng screen reader.
5. Thiết kế layout nút khi chữ lớn và cửa sổ hẹp.
6. Đặt semantic label/state cho Thêm ảnh, Xóa ảnh, Lưu và trạng thái đồng bộ.
7. Thiết kế đường thay thế cho cử chỉ vuốt.
8. Tách rõ SavedLocally, PendingSync, Synced, Failed; nêu thời điểm công bố từng trạng thái.
9. Chọn **tám test tự động** và **tám test thủ công**; giải thích giới hạn của mỗi loại.
10. Viết một bug report có build, OS, cấu hình, lời đọc/focus và bước tái hiện.
11. Phân tích trường hợp notification tài khoản A mở khi phiên hiện tại là B.
12. Đặt tiêu chí chặn phát hành cho lỗi không thể Lưu hoặc lỗi lộ dữ liệu.

### 23.2. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự hoàn thành</summary>

**Rủi ro:** Chữ bị cắt, nút ngoài màn hình, nhãn field mất khi nhập, thiếu semantics, thao tác độc quyền bằng vuốt, chấm màu khó phân biệt, lỗi chỉ bằng rung, vùng chạm nhỏ, IME che nội dung, focus sai, thông báo lưu giả, thiếu kiểm thử công nghệ hỗ trợ.

**Phương án:** Nhãn field tồn tại độc lập hint; cho phép wrap/scroll và đổi hàng nút ngang thành dọc; thêm action “Xóa ảnh”; trạng thái có text rõ; Save outcome từ repository; announcement chỉ phát khi state quan trọng đổi.

**Test:** Scanner/audit và UI semantics giúp giữ nhãn, click action và bounds; TalkBack/VoiceOver/Switch Control trên thiết bị thật kiểm tra điều hướng, lời đọc, focus, khả năng hoàn thành.

**Release gate:** Chặn khi người dùng không thể đăng nhập/lưu trong tác vụ thiết yếu, khi trạng thái đã lưu sai, hoặc khi dữ liệu của tài khoản khác bị lộ. Những lỗi còn lại được triage theo tác động và tiêu chí cam kết.

</details>

## 24. Checklist phát hành

- [ ] Chọn tác vụ chính và dữ liệu thử phù hợp trước khi bật công nghệ hỗ trợ.
- [ ] Có ma trận Android/iOS theo OS, thiết bị, font, display, contrast, input và cửa sổ.
- [ ] Test TalkBack trên thiết bị Android thật, ghi thứ tự focus, nhãn, role/state và kết quả thao tác.
- [ ] Test VoiceOver trên thiết bị iOS thật, kiểm tra focus, sheet, form và announcement.
- [ ] Thử Switch Access/Switch Control, không chỉ kiểm tra phần tử có thể click.
- [ ] Thử Voice Access/Voice Control trong ngôn ngữ và thiết bị được hỗ trợ.
- [ ] Có phương án thay thế cho thao tác kéo/vuốt/long press khó thực hiện.
- [ ] Thử bàn phím ngoài, focus ring, tab order và cách thoát modal.
- [ ] Test font size/Dynamic Type tối đa trong phạm vi OS, kể cả accessibility sizes.
- [ ] Test chữ lớn + bàn phím + cửa sổ hẹp.
- [ ] Test Display size/Display Zoom và Magnification/Zoom theo nhu cầu.
- [ ] Kiểm tra light/dark mode, tương phản, bộ lọc màu và trạng thái không chỉ bằng màu.
- [ ] Đo vùng chạm **thực**, phân biệt hướng dẫn Android, Apple và WCAG.
- [ ] Tôn trọng Reduce Motion; không dùng âm thanh/rung/animation làm tín hiệu duy nhất.
- [ ] Form có nhãn, lỗi và đường sửa lỗi có thể truy cập.
- [ ] Picker/permission có thể hủy hoặc quay về mà không mất bản nháp.
- [ ] SavedLocally chỉ sau local commit, Synced chỉ sau xác nhận backend.
- [ ] Announcement đủ nhưng không lặp liên tục khi worker hoạt động nền.
- [ ] Test logout/đổi tài khoản và notification/widget cũ.
- [ ] Có kiểm tra tự động nhãn, semantics, hit target và contrast theo công cụ tương ứng.
- [ ] Không xem scanner xanh là bằng chứng duy nhất.
- [ ] Có test trên thiết bị thật với các công nghệ hỗ trợ đã cam kết.
- [ ] Bug report có bước, cấu hình, lời đọc/focus, bằng chứng đã lọc và mức ảnh hưởng.
- [ ] Chạy hồi quy cùng cấu hình gốc và một số tổ hợp tương tác sau khi sửa.
- [ ] Release gate dựa trên **khả năng hoàn thành tác vụ, dữ liệu, bảo mật**, không chỉ số cảnh báo.
- [ ] Không lưu token, thông tin khách hàng hay ảnh riêng tư trong báo cáo kiểm thử.

## Tài liệu tham khảo

1. [Android Developers — Test your app's accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing).
2. [Android Developers — Test accessibility for Views](https://developer.android.com/guide/topics/ui/accessibility/views/testing-views).
3. [Android Developers — Accessibility principles](https://developer.android.com/guide/topics/ui/accessibility/principles).
4. [Android Developers — Accessibility in Jetpack Compose](https://developer.android.com/develop/ui/compose/accessibility).
5. [Android Developers — Compose semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics).
6. [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing).
7. [Android Developers — Support different screen sizes](https://developer.android.com/develop/ui/views/layout/support-different-screen-sizes).
8. [Android Developers — Edge-to-edge and WindowInsets](https://developer.android.com/develop/ui/views/layout/edge-to-edge).
9. [Apple Developer — Performing accessibility testing for your app](https://developer.apple.com/documentation/accessibility/performing-accessibility-testing-for-your-app).
10. [Apple Developer — Performing accessibility audits](https://developer.apple.com/documentation/accessibility/performing-accessibility-audits-for-your-app).
11. [Apple Developer — Accessibility](https://developer.apple.com/documentation/accessibility).
12. [Apple Developer — Accessibility in SwiftUI](https://developer.apple.com/documentation/swiftui/accessibility).
13. [Apple Developer — Dynamic Type](https://developer.apple.com/documentation/uikit/uifont/scaling-fonts-automatically).
14. [Apple Developer — UIAccessibility](https://developer.apple.com/documentation/uikit/uiaccessibility).
15. [Apple Human Interface Guidelines — Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility).
16. [Apple Developer — DynamicTypeSize](https://developer.apple.com/documentation/swiftui/dynamictypesize).
17. [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/).
18. [W3C — Understanding Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum).
19. [W3C — Understanding Contrast (Minimum)](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html).
20. [W3C — Mobile Accessibility](https://www.w3.org/WAI/standards-guidelines/mobile/).

**Ghi nhớ:** Kiểm thử tiếp cận bằng cấu hình thực tế là **bật công nghệ hỗ trợ và hoàn thành toàn bộ công việc với cách tương tác của người dùng**. Nhãn đúng nhưng không thao tác được vẫn là lỗi; giao diện đẹp nhưng mất nút Lưu ở chữ lớn vẫn là lỗi; scanner không báo lỗi nhưng trạng thái lưu sai cũng là lỗi. Muốn phát hành đáng tin cậy cần **semantics đúng, layout thích ứng, nghiệp vụ trung thực và bằng chứng trên thiết bị thật**.
