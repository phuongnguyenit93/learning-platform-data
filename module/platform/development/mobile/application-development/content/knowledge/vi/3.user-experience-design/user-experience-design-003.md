# Áp dụng quy ước giao diện của Android và iOS theo bối cảnh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quy ước nền tảng**, **nguyên tắc trải nghiệm chung** và **bản sắc sản phẩm** khi thiết kế ứng dụng di động.
2. Nhận diện điểm giống và khác giữa hệ sinh thái **Material Design/Android** và **Human Interface Guidelines (HIG)/iOS**.
3. Quyết định khi nào nên dùng mẫu giao diện quen thuộc của từng hệ điều hành, khi nào có thể dùng mẫu chung và khi nào cần thiết kế đặc thù theo tác vụ.
4. Thiết kế luồng điều hướng, thao tác quay lại, biểu mẫu, trạng thái hệ thống và quyền truy cập phù hợp trên Android và iOS.
5. Đưa ra tiêu chí nghiệm thu, kiểm thử khả năng truy cập và ghi lại lý do của một quyết định thiết kế.

Thiết kế trải nghiệm cho ứng dụng Android và iOS không chỉ là tạo hai bộ màn hình có cùng màu sắc và bố cục. Người dùng đã quen với cách mở menu, chuyển màn hình, quay lại, nhập dữ liệu và phản hồi của **chính hệ điều hành họ đang dùng**. Thiết kế tốt vừa giữ được mục tiêu, ngôn ngữ thương hiệu và logic nghiệp vụ nhất quán, vừa tôn trọng các kỳ vọng đó.

Ví dụ: cùng một thao tác “xem chi tiết đơn hàng”, Android thường có hành vi quay lại gắn với nút/cử chỉ **Back của hệ thống**, còn iOS thường có nút quay lại trên thanh điều hướng và có thể hỗ trợ cử chỉ vuốt từ cạnh tùy cấu trúc điều hướng. Nếu chỉ sao chép giao diện iOS sang Android mà không xử lý Back, màn hình vẫn có thể đẹp nhưng người dùng dễ bị mắc kẹt.

## 1. Hiểu đúng “quy ước giao diện”

**Quy ước giao diện (platform convention)** là mẫu tương tác, cách trình bày hoặc hành vi người dùng thường gặp trên một nền tảng. Quy ước đến từ hệ điều hành, thư viện giao diện, ứng dụng phổ biến, quy định truy cập hệ thống và thói quen đã hình thành.

Những nguồn tham chiếu quan trọng:

- **Android:** hướng dẫn Material Design, các thành phần Material 3, hướng dẫn điều hướng, quyền và khả năng truy cập của Android; khi triển khai native có thể dùng Jetpack Compose hoặc View truyền thống.
- **iOS:** Apple Human Interface Guidelines, thành phần hệ thống trong SwiftUI/UIKit, quy ước điều hướng, quyền riêng tư và khả năng truy cập của iOS.
- **Bối cảnh thực tế:** người dùng, loại thiết bị, phiên bản hệ điều hành, thói quen tác vụ, yêu cầu trợ năng, ngôn ngữ, dữ liệu, khả năng kết nối và SDK thiết bị.

Không nên xem một ảnh mẫu trên Internet hay một phiên bản giao diện cụ thể là luật bất biến. Thành phần, kích thước, khả năng tùy biến và hành vi của hệ điều hành có thể thay đổi theo phiên bản. Khi triển khai, đối chiếu tài liệu chính thức và thử trên thiết bị, phiên bản OS trong phạm vi hỗ trợ.

### 1.1. Ba lớp cần tách riêng

| Lớp | Điều cần thống nhất/kiểm tra | Ví dụ |
| --- | --- | --- |
| **Nghiệp vụ và trải nghiệm cốt lõi** | Người dùng làm gì, thông tin nào quan trọng, kết quả và lỗi nào cần rõ ràng? | Luồng chọn hàng → xác nhận → lưu phiếu hoạt động trên cả hai OS. |
| **Quy ước tương tác của nền tảng** | Điều hướng, Back, phím hệ thống, hộp chọn, quyền, thông báo, thanh trạng thái và các phản hồi quen thuộc. | Android dùng Back hệ thống; iOS dùng nút quay lại phù hợp với ngăn xếp màn hình. |
| **Nhận diện thương hiệu và nội dung** | Màu nhận diện, giọng văn, biểu tượng riêng, minh họa và thứ bậc nội dung. | Cả hai phiên bản dùng cùng tên tính năng, thuật ngữ, quy tắc màu trạng thái và thông điệp xác nhận. |

Điều cần giữ giống nhau là **ý nghĩa và kết quả của thao tác**. Điều có thể khác nhau là vị trí và cách hiển thị điều khiển, cách chuyển màn hình hoặc phản hồi từ hệ thống.

### 1.2. Quyết định theo bối cảnh, không theo sở thích

Trước khi áp dụng một mẫu giao diện, cần trả lời:

1. **Ai dùng?** Người dùng phổ thông, nhân viên thao tác liên tục, người cao tuổi hay người cần công nghệ hỗ trợ?
2. **Làm gì?** Đọc nội dung, giao dịch nhanh, nhập dữ liệu phức tạp, tương tác với thiết bị ngoại vi hay xử lý công việc khẩn cấp?
3. **Ở đâu và bằng gì?** Điện thoại một tay, máy tính bảng, màn hình gập, bàn phím vật lý, camera, máy quét BLE, mạng không ổn định?
4. **Theo thói quen nào?** Người dùng thường xuyên chuyển giữa các ứng dụng của hệ điều hành hay chỉ sử dụng một ứng dụng nội bộ theo quy trình đào tạo?
5. **Bị ràng buộc bởi điều gì?** Độ an toàn, dữ liệu nhạy cảm, xác nhận giao dịch, quyền thiết bị, khả năng truy cập, chính sách nền tảng?

**Ví dụ:** một ứng dụng quản lý kho dành cho nhân viên đeo găng tay có thể cần nút lớn, khoảng cách điều khiển rộng và thao tác quét nhanh hơn một ứng dụng đọc tin. Điều đó có thể làm thay đổi bố cục mặc định; nhưng vẫn phải giữ hành vi Back, quyền camera và khôi phục trạng thái đúng với OS.

## 2. Điều hướng: giữ cấu trúc thông tin, thích nghi cách di chuyển

Hãy thiết kế **sơ đồ thông tin (information architecture)** và các đường đi chính trước khi chọn kiểu thanh điều hướng. Người dùng cần biết: “Tôi đang ở đâu?”, “Có thể đi đến đâu?” và “Làm sao trở về trạng thái trước?”.

### 2.1. Điều hướng cấp cao

| Tình huống | Android: mẫu thường gặp | iOS: mẫu thường gặp | Cách quyết định |
| --- | --- | --- | --- |
| Có một số khu vực chính truy cập thường xuyên | Thanh điều hướng dưới trong ứng dụng (navigation bar), tùy số khu vực và diện tích màn hình. | Tab bar cho các khu vực ngang hàng và truy cập thường xuyên. | Các đích chính nên ổn định; tránh biến tab thành các bước của quy trình. |
| Nhiều nhóm chức năng hoặc cấu trúc phân cấp rộng | Navigation drawer, navigation rail hoặc cấu trúc điều hướng khác theo kích thước màn hình. | Tab, sidebar, danh sách phân cấp hoặc hình thức điều hướng thích hợp cho iPhone/iPad. | Không ép một mẫu menu của điện thoại lên màn hình rộng. |
| Đi từ danh sách đến chi tiết | Điều hướng theo ngăn xếp, thanh ứng dụng trên cùng khi phù hợp. | Navigation stack và thanh điều hướng với tiêu đề/nút quay lại. | Giữ rõ ngữ cảnh danh sách, phục hồi vị trí cuộn khi quay lại. |
| Một tác vụ có điểm bắt đầu và kết thúc rõ | Luồng màn hình hoặc sheet/dialog tùy mức độ và tác động. | Luồng màn hình hoặc sheet, có hành động Done/Cancel khi phù hợp. | Không tự động mở modal cho mọi tác vụ nhiều bước. |

**Lưu ý thuật ngữ:** “navigation bar” của ứng dụng Android khác với **vùng điều hướng hệ thống Android** (nút hoặc cử chỉ Back/Home/đa nhiệm). Khi đặc tả, nên ghi rõ “thanh điều hướng dưới của ứng dụng” hay “điều hướng hệ thống” để tránh triển khai sai.

Với ứng dụng có bốn khu vực chính “Công việc”, “Lịch”, “Thông báo”, “Tài khoản”, hai nền tảng có thể cùng hiển thị bốn khu vực ở phía dưới. Tuy nhiên, hình dạng, kích thước, biểu tượng, hiệu ứng chuyển trạng thái và hành vi của thành phần nên bám theo hệ thiết kế phù hợp.

### 2.2. Back, đóng và hủy không phải một hành động

Ba thao tác dễ bị gộp nhầm:

- **Back/Quay lại:** trở về điểm trước đó trong hệ điều hướng; trên Android cần hỗ trợ nút/cử chỉ Back của hệ thống, trên iOS thường dùng affordance quay lại trong thanh điều hướng và cử chỉ hợp lệ của ngăn xếp.
- **Close/Đóng:** rời một sheet, dialog hoặc luồng tạm thời mà không hàm ý đi về màn hình trước trong toàn bộ ứng dụng.
- **Cancel/Hủy:** bỏ thao tác đang thực hiện; cần quy định dữ liệu đang nhập sẽ bị xóa, giữ bản nháp hay hỏi xác nhận.

Ví dụ khi đang sửa địa chỉ giao hàng:

1. Người dùng mở “Chi tiết đơn” → “Sửa địa chỉ”.
2. Nhập thông tin rồi dùng Back/Close khi chưa lưu.
3. Ứng dụng phải áp dụng chính sách đã thống nhất: lưu nháp, hỏi trước khi bỏ thay đổi quan trọng, hoặc hủy an toàn.
4. Nếu hộp thoại xác nhận đang mở, hành động đóng hộp thoại không được vô tình xóa cả đơn hàng.

**Android:** đưa Back vào kiểm thử ở mọi trạng thái quan trọng, kể cả bàn phím đang hiển thị, sheet đang mở và màn hình gốc. Tận dụng cơ chế điều hướng có hỗ trợ cử chỉ Back hiện đại/predictive Back khi khả dụng, tránh tự chặn Back khiến người dùng mất kiểm soát.

**iOS:** dùng hành vi navigation stack nhất quán, không tạo một nút “Back kiểu Android” chỉ để làm hai nền tảng trông giống nhau. Với màn hình mở theo dạng modal, sử dụng cách hoàn tất hoặc đóng phù hợp và làm rõ tác động lên dữ liệu chưa lưu.

## 3. Thành phần giao diện: giống về chức năng, có thể khác về hình thức

Không cần tạo hai thiết kế hoàn toàn độc lập. Hãy ánh xạ từng **vai trò điều khiển** vào thành phần phù hợp với OS, đồng thời giữ nhãn, quy tắc và trạng thái nghiệp vụ nhất quán.

| Nhu cầu | Android (ví dụ) | iOS (ví dụ) | Điều quan trọng hơn hình dạng |
| --- | --- | --- | --- |
| Hành động chính của màn hình | Filled button, vị trí hành động nổi (FAB) khi đúng ngữ cảnh. | Nút nổi bật, nút trong toolbar hoặc hành động rõ ràng trong nội dung. | Người dùng thấy được hành động chính, không che nội dung. |
| Bật/tắt một thiết lập có hiệu lực ngay | Switch theo kiểu Material. | Toggle/Switch của iOS. | Trạng thái bật/tắt hiện rõ, có nhãn và phản hồi. |
| Chọn một giá trị trong danh sách | Dropdown menu, radio, dialog, sheet tùy độ dài danh sách. | Menu, picker, danh sách chọn hoặc sheet tùy ngữ cảnh. | Số lựa chọn, khả năng tìm kiếm, cách xác nhận và huỷ. |
| Chọn ngày/giờ | Bộ chọn ngày/giờ phù hợp Android, có thể dùng thành phần Material hoặc hệ thống. | DatePicker hoặc thành phần ngày/giờ hệ thống theo ngữ cảnh. | Múi giờ, định dạng địa phương, giới hạn ngày và lỗi nhập. |
| Tìm kiếm | Search bar/search view và bộ lọc nếu cần. | Search field theo quy ước iOS, có thể tích hợp thanh điều hướng. | Dễ truy cập, hỗ trợ bàn phím, trạng thái không kết quả. |
| Cảnh báo buộc ra quyết định | AlertDialog khi thực sự cần chặn thao tác. | Alert/confirmation dialog cho quyết định quan trọng. | Nguy cơ, hệ quả, tùy chọn hủy, nhãn hành động chính xác. |
| Tác vụ phụ hoặc lựa chọn theo ngữ cảnh | Bottom sheet/menu, menu ở thanh công cụ. | Menu, confirmation dialog/sheet hoặc toolbar action. | Không che luồng chính khi không cần thiết. |
| Phản hồi hành động vừa hoàn tất | Snackbar, thay đổi trạng thái trong màn hình hoặc thông báo thích hợp. | Phản hồi trong màn hình, banner/toast do ứng dụng thiết kế hợp lý, hệ thống thông báo khi phù hợp. | Người dùng biết điều gì vừa xảy ra và cách khôi phục nếu cần. |
| Đang tải hoặc đang xử lý | Progress indicator với trạng thái rõ. | ProgressView/spinner hoặc tiến trình theo ngữ cảnh. | Phân biệt “đang xử lý”, “đã xong”, “thất bại”, “đang chờ mạng”. |

Tên thành phần trong bảng là **gợi ý ánh xạ**, không phải chỉ thị phải dùng mọi thành phần đó. Một chức năng như “chọn khu vực kho” có thể dùng danh sách tìm kiếm toàn màn hình trên cả hai hệ điều hành nếu có hàng trăm lựa chọn; dùng menu nhỏ chỉ vì framework hỗ trợ sẽ làm thao tác khó hơn.

### 3.1. Hành động chính, thứ cấp và phá hủy

- **Chính:** “Lưu phiếu”, “Xác nhận đặt lịch” cần nổi bật trong ngữ cảnh đang làm việc.
- **Thứ cấp:** “Xem hướng dẫn”, “Chia sẻ” có độ nhấn thấp hơn và không cạnh tranh với hành động chính.
- **Phá hủy:** “Xóa phiếu”, “Hủy đơn” cần nhãn cụ thể, thể hiện hậu quả, bố trí tránh nhấn nhầm; xác nhận khi hậu quả lớn hoặc không thể hoàn tác.

Không chỉ dùng **màu đỏ** để thể hiện nguy hiểm vì người dùng có thể phân biệt màu kém, đang bật chế độ tương phản khác hoặc sử dụng trình đọc màn hình. Kết hợp từ ngữ, biểu tượng và thứ tự thao tác phù hợp.

### 3.2. Cử chỉ và khả năng khám phá

Vuốt, kéo, nhấn giữ, nhấn hai lần hoặc swipe action có thể làm thao tác nhanh hơn. Tuy nhiên, nếu một tính năng quan trọng chỉ hiện qua cử chỉ bí mật, người dùng mới sẽ khó tìm thấy và người có hạn chế vận động có thể không dùng được.

Ví dụ, thao tác vuốt một hàng để “Lưu trữ” có thể đi kèm hành động trong menu hoặc nút rõ ràng ở màn hình chi tiết. Kiểm thử cả trường hợp cử chỉ của ứng dụng xung đột với **cử chỉ quay lại của hệ điều hành**.

## 4. Bố cục thích ứng: điện thoại không phải kích thước duy nhất

Quy ước Android/iOS không chỉ khác về màu hay nút. Cùng một OS có thể chạy trên điện thoại nhỏ, điện thoại lớn, máy tính bảng hoặc màn hình có thay đổi diện tích hiển thị.

### 4.1. Vùng an toàn và nội dung dưới thanh hệ thống

- **Android:** xác định vùng nội dung, insets do thanh trạng thái/điều hướng, bàn phím ảo và cắt khuyết màn hình tạo ra. Khi hỗ trợ bố cục edge-to-edge, chủ động áp dụng insets để nội dung và nút quan trọng không bị che.
- **iOS:** sử dụng safe area và cơ chế thích ứng bàn phím phù hợp; không đặt nút quan trọng dưới Home indicator, thanh hệ thống hoặc vùng bị che.
- **Cả hai:** kiểm tra màn hình dọc/ngang nếu ứng dụng hỗ trợ, thay đổi cỡ chữ, màn hình nhỏ, điều hướng bằng cử chỉ và bàn phím đang mở.

Ví dụ, nút “Lưu” cố định sát mép dưới có thể bị bàn phím che trên một số thiết bị. Hãy thiết kế rõ nó sẽ di chuyển lên, cuộn vào vùng nhìn thấy hay nằm trên thanh công cụ phù hợp; đừng giải quyết bằng cách cộng một khoảng đệm cố định cho mọi máy.

### 4.2. Màn hình lớn và thiết bị ngoại vi

Trên điện thoại, luồng danh sách → chi tiết thường dùng hai màn hình. Trên máy tính bảng, có thể sử dụng bố cục **danh sách và chi tiết song song** khi không làm nội dung chật chội; có thể cần sidebar/navigation rail hoặc cửa sổ nhiều cột. Nếu người dùng dùng bàn phím, chuột, bút cảm ứng hoặc đầu đọc mã, cần hỗ trợ focus, phím tắt, thao tác chuột và thứ tự điều hướng hợp lý.

Không lấy nhãn “Android” hay “iOS” làm đại diện cho mọi kích thước màn hình. Nên quyết định theo **kích thước khả dụng và tác vụ**, sau đó áp dụng thành phần và hành vi nền tảng phù hợp.

## 5. Văn bản, biểu tượng, màu sắc và nhận diện

### 5.1. Chữ và cỡ chữ hệ thống

Material trên Android và thành phần hệ thống iOS có kiểu chữ, cấp độ kích thước và mật độ trình bày riêng. Thông thường nên bắt đầu bằng **thang chữ và kiểu chữ theo nền tảng**, rồi ánh xạ chúng với vai trò thiết kế như tiêu đề trang, tiêu đề nhóm, nội dung, nhãn và chú thích.

- Hỗ trợ cài đặt chữ lớn của người dùng; trên iOS lưu ý Dynamic Type, trên Android lưu ý font scaling và các cơ chế hỗ trợ tương ứng.
- Cho phép văn bản nhiều dòng khi có thể; tránh cố định chiều cao hàng/nút đến mức làm chữ bị cắt.
- Kiểm thử tiếng Việt có dấu, các chuỗi dài, định dạng số/ngày tháng, màn hình nhỏ và chế độ chữ lớn.
- Không dùng chữ quá mảnh, màu xám quá nhạt hoặc kích thước rất nhỏ chỉ để “giống bản thiết kế”.

### 5.2. Icon và nhãn

Android thường dùng họ biểu tượng nhất quán với Material; iOS có hệ biểu tượng SF Symbols và các biểu tượng hệ thống. Có thể dùng bộ icon thương hiệu cho nội dung riêng, nhưng các hành động quen thuộc như tìm kiếm, chia sẻ, đóng, quay lại nên giữ **ngữ nghĩa nhận biết được**.

Một icon có thể có nghĩa khác nhau trong các ngữ cảnh hoặc hệ sinh thái. Với hành động khó đoán, hãy dùng **icon kèm nhãn** thay vì đoán người dùng sẽ hiểu chỉ từ hình ảnh. Đồng thời cung cấp nhãn trợ năng cho điều khiển chỉ có biểu tượng.

### 5.3. Màu chủ đề và chế độ hiển thị

Thiết kế màu nên dựa trên **vai trò ngữ nghĩa**: nền, chữ chính/phụ, viền, hành động, thành công, lỗi, cảnh báo, vùng được chọn. Android có hệ thống màu theo Material 3, có thể hỗ trợ màu động theo cài đặt thiết bị; iOS có hệ màu và màu tương thích chế độ sáng/tối. Mức độ áp dụng tùy yêu cầu nhận diện của sản phẩm.

Một bản thiết kế chỉ đẹp ở chế độ sáng chưa đủ: phải thử **dark mode**, tương phản, trạng thái được chọn, điều khiển bị vô hiệu hóa và cảnh báo. Không dùng một mã màu cứng cho mọi bề mặt nếu nó làm mất độ tương phản khi theme đổi.

## 6. Quyền hệ thống và phản hồi trạng thái: nơi quy ước OS tác động trực tiếp

Ứng dụng di động phải làm việc với camera, vị trí, ảnh, micro, Bluetooth, thông báo và nhiều quyền khác. Giao diện do ứng dụng thiết kế chỉ là **một phần luồng**; hộp thoại xin quyền thực tế do hệ điều hành kiểm soát.

### 6.1. Quy trình xin quyền đúng ngữ cảnh

Ví dụ ứng dụng cần camera để chụp bằng chứng giao hàng:

1. Người dùng chọn “Chụp ảnh bằng chứng”.
2. Nếu chưa có quyền, ứng dụng giải thích ngắn gọn **vì sao cần camera** tại thời điểm người dùng muốn sử dụng, rồi gọi API xin quyền phù hợp của OS.
3. Nếu người dùng cấp quyền, mở trải nghiệm chụp ảnh; nếu không, hiển thị lựa chọn khả thi như “Thử lại”, “Chọn ảnh sẵn có” (nếu luồng cho phép) hoặc cách thao tác không cần ảnh.
4. Khi người dùng đổi quyền trong Settings, ứng dụng cập nhật trạng thái khi quay lại; không giả định rằng quyền được cấp mãi mãi.
5. Nếu hệ điều hành cho phép truy cập giới hạn hoặc chỉ một phần dữ liệu, giao diện phải phản ánh đúng phạm vi đang được cấp.

Không mô phỏng hộp thoại quyền của OS thành cửa sổ giả để gây nhầm lẫn. Không xin tất cả quyền khi mở ứng dụng nếu chưa có ngữ cảnh sử dụng rõ ràng. Một số quyền và lựa chọn hệ thống khác nhau giữa Android/iOS và giữa các phiên bản: luôn thử trên OS thuộc phạm vi phát hành.

### 6.2. Tính năng hệ thống nên dùng cơ chế hệ thống

Chia sẻ nội dung, đăng nhập bằng cơ chế có sẵn, chọn ảnh/tệp, thanh toán qua nền tảng khi áp dụng, nhập mật khẩu tự động hoặc điều hướng tới Settings đều có thể hưởng lợi từ các API và giao diện hệ thống thích hợp. Điều này giảm gánh nặng học cách dùng một bộ điều khiển “tự chế”, đồng thời giúp phù hợp với quyền và khả năng truy cập.

Tuy nhiên, dùng API hệ thống không có nghĩa hai OS sẽ có trải nghiệm giống hệt nhau. Ví dụ, **sheet chia sẻ** Android và iOS có bố cục và tùy chọn khác nhau; nên thống nhất ý nghĩa của nút “Chia sẻ”, định dạng dữ liệu và kết quả mong muốn thay vì cố ép chúng có cùng hình thức.

### 6.3. Trạng thái khi mất mạng, chờ đồng bộ hoặc chạy nền

Với sản phẩm có lưu trữ ngoại tuyến, màn hình cần phân biệt ít nhất:

| Trạng thái | Thông điệp người dùng cần hiểu | Hành động phù hợp |
| --- | --- | --- |
| Đã lưu trên máy, chưa gửi máy chủ | “Đã lưu trên thiết bị · Chờ đồng bộ” | Cho xem nội dung, tiếp tục làm việc nếu an toàn. |
| Đang đồng bộ | “Đang gửi 3 thay đổi” hoặc chỉ báo tiến trình có nhãn | Tránh tạo tác vụ gửi trùng do người dùng nhấn liên tục. |
| Đồng bộ thành công | “Đã đồng bộ” kèm thông tin thời điểm nếu hữu ích | Không cần yêu cầu xác nhận dư thừa. |
| Đồng bộ thất bại | “Chưa gửi được. Phiếu vẫn được lưu trên thiết bị.” | Thử lại, xem lý do và hướng dẫn khi cần. |
| Xung đột dữ liệu | “Phiếu đã thay đổi trên thiết bị khác.” | Mở luồng xem/giải quyết xung đột. |

Không hứa “sẽ tự đồng bộ ngay khi có mạng” nếu cơ chế tác vụ nền của Android/iOS không bảo đảm điều đó. Giao diện phải phản ánh **trạng thái dữ liệu thật** và khôi phục được sau khi ứng dụng bị tạm dừng hoặc hệ thống đóng tiến trình.

## 7. Khả năng truy cập là yêu cầu của cả hai nền tảng

Người dùng có thể thao tác bằng trình đọc màn hình, cỡ chữ lớn, thiết bị điều khiển ngoài hoặc khi khả năng nhìn/nghe/vận động bị hạn chế. Một thiết kế đạt quy ước thị giác nhưng khó dùng với công nghệ hỗ trợ vẫn chưa hoàn chỉnh.

| Khía cạnh | Android | iOS | Cách kiểm thử |
| --- | --- | --- | --- |
| Trình đọc màn hình | TalkBack | VoiceOver | Đi qua toàn bộ luồng chính, nghe nhãn và trạng thái. |
| Cỡ chữ | Font scaling, thiết lập trợ năng | Dynamic Type và các thiết lập trợ năng | Chỉnh chữ lớn và cực lớn; kiểm tra tràn chữ, cuộn, nút bị che. |
| Vùng chạm | Mốc tham khảo thường dùng khoảng **48 dp** cho đích chạm theo Material | Mốc tham khảo thường dùng khoảng **44 pt** theo hướng dẫn Apple | Thử thao tác một tay, vùng chạm thực tế, khoảng cách giữa hai hành động. |
| Tương phản | Màu chữ/icon trong các theme và chế độ trợ năng | Màu chữ/icon trong các appearance và chế độ trợ năng | Kiểm tra tương phản theo tiêu chuẩn áp dụng và trên thiết bị thật. |
| Trật tự focus | Ngữ nghĩa, focus và hành động trong Compose/View | Accessibility labels, traits, focus trong SwiftUI/UIKit | Đảm bảo trình tự đọc khớp thứ tự tác vụ, không đọc trùng. |
| Giảm chuyển động | Tôn trọng thiết lập giảm chuyển động và nhu cầu người dùng | Tôn trọng Reduce Motion | Đảm bảo ý nghĩa không phụ thuộc hoạt ảnh. |

Các giá trị **48 dp/44 pt** là mốc hướng dẫn thiết kế thường gặp, không phải kích thước pixel vật lý tương đương hay điều kiện duy nhất để một điều khiển dễ sử dụng. Với người đeo găng, đi ngoài trời hoặc thao tác nhanh, mục tiêu chạm có thể cần lớn hơn.

Một nút icon không có nhãn nhìn thấy vẫn phải có **tên trợ năng rõ nghĩa** (“Đính kèm ảnh”), trạng thái (“Đã chọn”) và phản hồi khi kích hoạt. Tránh đặt tên chung chung “Nút 1” hoặc dùng nhiều biểu tượng giống hệt nhau mà không có ngữ cảnh.

## 8. Tình huống thực hành: ứng dụng công việc hiện trường

Giả sử doanh nghiệp xây ứng dụng cho kỹ thuật viên đi bảo trì thiết bị. Người dùng kiểm tra danh sách công việc, xem chi tiết, ghi nhận lỗi, chụp ảnh bằng chứng và lưu kết quả kể cả khi mất mạng. Ứng dụng chạy trên **Android và iOS**; màn hình điện thoại là ưu tiên ở phiên bản đầu.

### 8.1. Đặc tả trải nghiệm chung

Luồng nghiệp vụ:

```mermaid
flowchart TD
    A["Danh sách công việc"] --> B["Chi tiết công việc"]
    B --> C["Ghi nhận kết quả"]
    C --> D{"Cần ảnh?"}
    D -->|Có| E["Chụp hoặc chọn ảnh"]
    D -->|Không| F["Kiểm tra và lưu"]
    E --> F
    F --> G{"Có kết nối?"}
    G -->|Có| H["Gửi/đồng bộ, hiển thị kết quả"]
    G -->|Không| I["Lưu cục bộ, hiển thị Chờ đồng bộ"]
    I --> J["Đồng bộ khi điều kiện phù hợp"]
    J --> H
```

Luồng này không phụ thuộc framework hoặc hệ điều hành. Quy tắc nghiệp vụ phải giống nhau: cùng dữ liệu đầu vào, cùng trạng thái phiếu, cùng chính sách xung đột và cùng ý nghĩa của “Đã lưu”.

### 8.2. Áp dụng quy ước vào từng màn hình

| Nơi người dùng thao tác | Android | iOS | Phần phải nhất quán |
| --- | --- | --- | --- |
| Danh sách công việc | Thanh ứng dụng, danh sách/các thẻ theo thiết kế, điều hướng dưới nếu có các khu vực ngang hàng. | Thanh điều hướng, danh sách theo mẫu thích hợp, tab bar nếu có các khu vực ngang hàng. | Cách sắp xếp việc ưu tiên, nhãn trạng thái và bộ lọc. |
| Xem chi tiết | Vào màn hình chi tiết, Back hệ thống trở lại danh sách; giữ vị trí cuộn nếu hợp lý. | Navigation stack, nút Back và cử chỉ quay lại hợp lệ; giữ vị trí cuộn. | Nội dung, thông tin cần thấy trước khi thao tác, điều kiện chuyển trạng thái. |
| Ghi nhận kết quả | Text field, chọn trạng thái, hành động lưu rõ ràng và xử lý Back khi có sửa đổi chưa lưu. | Text field, picker/controls phù hợp và hành động hoàn tất rõ ràng; xử lý đóng/Back khi có sửa đổi chưa lưu. | Các trường bắt buộc, lỗi xác thực, lưu nháp. |
| Chụp ảnh | Luồng xin quyền camera của Android, dùng API camera hoặc thành phần phù hợp. | Luồng xin quyền camera của iOS, dùng API camera hoặc thành phần phù hợp. | Chất lượng ảnh cần thiết, hướng dẫn và lựa chọn khi quyền bị từ chối. |
| Mất mạng khi lưu | Lưu tại máy và thông báo không mơ hồ; Back/đóng không làm mất dữ liệu đã lưu. | Lưu tại máy và thông báo cùng ý nghĩa; đóng không làm mất dữ liệu đã lưu. | Thời điểm lưu, trạng thái đồng bộ, xử lý gửi lại. |

### 8.3. Bốn quyết định thiết kế cần được ghi rõ

**Quyết định A — Điều hướng chính:** có ba khu vực “Công việc”, “Lịch”, “Tài khoản” với tần suất tương đương. Android dùng thành phần điều hướng dưới phù hợp Material, iOS dùng tab bar tương ứng. Khi chuyển khu vực, trạng thái đang làm được quản lý để không mất dữ liệu.

**Quyết định B — Quay lại từ biểu mẫu:** nếu người dùng thay đổi trường mà chưa lưu, đưa ra phương án lưu nháp/tiếp tục sửa/bỏ thay đổi theo mức hậu quả; trên Android cần kiểm thử Back hệ thống, trên iOS cần kiểm thử nút Back và các cách đóng màn hình đang áp dụng. Không được để một đường đi làm mất dữ liệu trong khi đường đi khác giữ lại.

**Quyết định C — Camera:** chỉ xin quyền khi người dùng chọn chụp ảnh. Nếu quyền bị từ chối, thông báo dễ hiểu và có đường xử lý tiếp. Luồng giải thích dùng ngôn ngữ sản phẩm; hộp thoại quyền do OS hiển thị.

**Quyết định D — Lưu ngoại tuyến:** nút “Lưu phiếu” luôn có nghĩa rõ ràng. Khi chưa gửi máy chủ, giao diện hiển thị “Đã lưu trên thiết bị · Chờ đồng bộ”; không dùng “Hoàn tất đồng bộ” cho trạng thái chưa thực sự hoàn tất.

### 8.4. Tiêu chí nghiệm thu mẫu

Đặt tên và tiêu chí kiểm tra được cho các hành vi quan trọng:

| ID | Điều kiện kiểm tra | Kết quả phải đạt |
| --- | --- | --- |
| NAV-01 | Từ danh sách mở chi tiết rồi quay lại bằng cách phù hợp từng OS. | Trở về đúng danh sách và giữ vị trí/ngữ cảnh trước đó theo thiết kế. |
| FORM-01 | Nhập dữ liệu, chưa lưu, kích hoạt mọi cách quay lại/đóng có sẵn. | Luồng xử lý thay đổi chưa lưu nhất quán; không mất dữ liệu ngoài chính sách đã công bố. |
| PERM-01 | Từ chối quyền camera và thử thao tác thêm ảnh. | Không crash; hiển thị lý do và phương án tiếp tục hợp lệ. |
| OFF-01 | Mất mạng, lưu phiếu, đóng ứng dụng rồi mở lại. | Phiếu còn nguyên, trạng thái “Chờ đồng bộ” đúng. |
| ACC-01 | Bật TalkBack/VoiceOver và cỡ chữ lớn, hoàn thành luồng lưu phiếu. | Thành phần có nhãn, thứ tự focus hợp lý, nội dung không bị che khiến không thao tác được. |
| DISP-01 | Chạy trên các kích thước/OS đã cam kết, mở bàn phím ở trường cuối. | Có thể nhìn và kích hoạt hành động lưu; không bị thanh hệ thống/bàn phím che. |

Đây là yêu cầu đầu ra của thiết kế. Đội phát triển phải bổ sung phiên bản OS, thiết bị mục tiêu, dữ liệu kiểm thử và người nghiệm thu trước khi coi kiểm thử đã đạt.

## 9. Thiết kế thích nghi khi dùng công nghệ đa nền tảng

Trong phát triển mobile, có thể chọn SDK native (chẳng hạn Jetpack Compose trên Android, SwiftUI trên iOS) hoặc một phương án chia sẻ mã như Flutter/React Native. Việc dùng chung mã giao diện không buộc sản phẩm phải sử dụng **cùng một thành phần hình ảnh** ở mọi nơi.

### 9.1. Chia sẻ ý nghĩa, tùy biến cách trình bày

Một cách tổ chức hữu ích:

```text
Lớp chung:
  - nghiệp vụ và trạng thái: đang tải, lỗi, lưu cục bộ, đã đồng bộ
  - cấu trúc thông tin, nhãn và yêu cầu nội dung
  - vai trò thiết kế: primaryAction, secondaryAction, destructiveAction
  - nguyên tắc validation, định dạng dữ liệu và tiêu chí nghiệm thu

Lớp thích ứng:
  - navigation, Back/Close, sheet/dialog
  - các thành phần chọn giá trị, thanh công cụ và menu
  - typography, system colors, iconography
  - quyền, camera, ảnh, chia sẻ và hành vi hệ thống
  - insets, bàn phím, kích thước màn hình và trợ năng
```

Các tên lớp trên chỉ là **mô hình tư duy**, không phải tên API bắt buộc. Với Flutter có thể ánh xạ vai trò thiết kế sang component Material hoặc Cupertino hoặc thành phần riêng theo ngữ cảnh; với React Native có thể dùng thành phần phù hợp từng OS, thư viện điều hướng và cầu nối native. Mỗi phương án đều cần đánh giá quyền, khả năng truy cập, cập nhật SDK và hành vi trên thiết bị thật.

Ví dụ ánh xạ một hành động mà không gắn nghiệp vụ với hình thức:

```text
Nghiệp vụ: onSaveDraft()
Vai trò giao diện: primaryAction
Nhãn: "Lưu nháp"

Android: hiển thị trong thành phần hành động chính theo bố cục Material
iOS:     hiển thị nút hành động phù hợp vùng nội dung/toolbar

Cả hai:
  - vô hiệu hóa có giải thích khi dữ liệu không hợp lệ
  - báo trạng thái lưu thành công/thất bại
  - hoạt động với trình đọc màn hình và chữ lớn
```

Đừng dùng quy tắc “nếu Android thì màu xanh, nếu iOS thì màu xám” để thay thế phân tích. **Vai trò điều khiển, dữ liệu và tác vụ** quyết định hành vi; hệ điều hành và đặc điểm thiết bị quyết định cách thể hiện phù hợp.

### 9.2. Tránh hai cực đoan

- **Sao chép 100% một OS sang OS kia:** dễ mâu thuẫn Back, tab, picker, keyboard, quyền, modal và thói quen thao tác.
- **Làm hai sản phẩm hoàn toàn khác nhau:** dễ trôi thuật ngữ, lỗi nghiệp vụ, khó đào tạo người dùng đa thiết bị và tăng chi phí kiểm thử.

Giải pháp là **một mô hình nghiệp vụ và hệ ngữ nghĩa nhất quán**, cùng các biến thể giao diện có chủ đích. Mỗi biến thể phải được biện minh bằng thói quen OS, yêu cầu thiết bị hoặc dữ liệu thử nghiệm.

## 10. Quy trình áp dụng vào dự án

### Bước 1 — Ghi nhận bối cảnh và tác vụ

Xác định chân dung người dùng, tần suất thao tác, khu vực sử dụng, mức độ gấp, thiết bị/OS, hỗ trợ ngoại tuyến và các yêu cầu trợ năng. Thu thập dữ liệu từ phỏng vấn, quan sát hoặc mô tả nghiệp vụ; đánh dấu đâu là giả định.

### Bước 2 — Vẽ sơ đồ thông tin và luồng trạng thái

Vẽ danh sách khu vực, quan hệ danh sách–chi tiết, tình huống hủy/Back, quyền bị từ chối, lỗi mạng, trạng thái lưu và đồng bộ. Thiết kế cả **trường hợp không thuận lợi**, không chỉ đường đi lý tưởng.

### Bước 3 — Chọn quy ước cho từng OS

Với mỗi màn hình, điền quyết định về thanh điều hướng, nút chính, menu, picker, modal, bàn phím, vùng an toàn, quyền và phản hồi. Ghi lý do những phần khác nhau; dùng hướng dẫn chính thức và phiên bản SDK thực tế của dự án làm điểm đối chiếu.

### Bước 4 — Tạo prototype và kiểm thử với người dùng

Cho người dùng thực hiện tác vụ thật trên prototype hoặc bản chạy thử Android/iOS. Quan sát họ có tìm thấy chức năng, hiểu trạng thái, hoàn thành công việc, quay lại đúng chỗ và xử lý lỗi hay không. Đánh giá khả năng truy cập từ sớm với TalkBack, VoiceOver, font lớn và các chế độ hiển thị liên quan.

### Bước 5 — Triển khai và thử trên thiết bị thật

Kiểm tra đủ các đường điều hướng, quyền, bàn phím, vòng đời, mất mạng, thông báo, kích thước màn hình và các mức phiên bản OS cần hỗ trợ. Đặc biệt kiểm thử vùng cảm ứng, tình huống quay lại khi có dữ liệu chưa lưu và khác biệt do bàn phím/gesture system.

### Bước 6 — Ghi quyết định và theo dõi sau phát hành

Với thay đổi có tác động lớn, lưu ngắn gọn: vấn đề, các phương án, quyết định theo từng nền tảng, bằng chứng, rủi ro, người xác nhận và điều kiện xem xét lại. Sau phát hành, xem tỷ lệ hoàn thành tác vụ, lỗi điều hướng, phản hồi người dùng, lỗi ứng dụng và báo cáo khả năng truy cập để điều chỉnh.

## 11. Bài tập tự thực hành

**Bối cảnh giả định:** Một ứng dụng đặt lịch hỗ trợ cả Android/iOS. Người dùng có bốn khu vực chính: “Khám phá”, “Lịch của tôi”, “Thông báo”, “Tài khoản”. Từ danh sách bác sĩ, người dùng xem chi tiết, chọn ngày/giờ và xác nhận đặt lịch. Ứng dụng đôi khi gửi thông báo nhắc lịch; người dùng có thể từ chối quyền thông báo. Bản đầu dành cho điện thoại, hỗ trợ tiếng Việt và cỡ chữ lớn.

Hãy chuẩn bị bản đặc tả thiết kế gồm:

1. **Sơ đồ điều hướng** cho bốn khu vực và luồng đặt lịch; nêu hành vi quay lại trên Android và iOS.
2. **Bảng ánh xạ UI** cho chọn ngày/giờ, xác nhận lịch, hủy lịch, hiển thị lỗi mạng và trạng thái chưa nhận được quyền thông báo.
3. **Ba tiêu chí nghiệm thu có thể kiểm thử**, trong đó có một tiêu chí dành cho TalkBack/VoiceOver và một tiêu chí liên quan đến quyền thông báo bị từ chối.
4. **Một khác biệt có chủ đích** giữa hai nền tảng và bằng chứng bạn cần để xác nhận khác biệt đó hữu ích.

**Gợi ý tự đối chiếu:** bốn khu vực ngang hàng có thể dùng navigation bar dưới trong ứng dụng Android và tab bar trên iOS; chọn ngày/giờ bằng thành phần hoặc luồng phù hợp với từng OS; phải có cách quay lại mà không vô tình xác nhận lịch; khi người dùng từ chối thông báo, chức năng đặt lịch vẫn nên tiếp tục nếu thông báo không phải điều kiện bắt buộc. Cần kiểm tra lịch đã đặt còn xem được trong ứng dụng, nhãn ngày/giờ đúng ngôn ngữ và múi giờ, điều khiển không bị cắt khi bật chữ lớn và thao tác quan trọng đọc được bằng trình đọc màn hình.

## 12. Checklist trước khi duyệt thiết kế Android/iOS

- [ ] Đã xác định người dùng, tác vụ chính, loại thiết bị và phạm vi OS hỗ trợ.
- [ ] Hai nền tảng có chung ngữ nghĩa nghiệp vụ, nội dung và trạng thái dữ liệu.
- [ ] Điều hướng cấp cao phù hợp từng OS và kích thước màn hình.
- [ ] Hành vi Back, Close, Cancel và dữ liệu chưa lưu đã được định nghĩa và kiểm thử.
- [ ] Vai trò nút, bộ chọn, menu, dialog và thao tác phá hủy nhất quán về ý nghĩa.
- [ ] Không có tác vụ bắt buộc chỉ thực hiện được qua cử chỉ khó khám phá.
- [ ] Nội dung không bị che bởi status bar, vùng điều hướng, Home indicator hay bàn phím.
- [ ] Có thiết kế cho theme sáng/tối, chữ lớn, tiếng Việt và cỡ màn hình khác nhau.
- [ ] Có nhãn, vai trò, thứ tự focus và kích thước đích chạm thích hợp cho khả năng truy cập.
- [ ] Xin quyền đúng ngữ cảnh, xử lý từ chối/thu hồi quyền và dùng giao diện hệ thống khi phù hợp.
- [ ] Luồng offline, lỗi mạng, chờ đồng bộ và khôi phục ứng dụng có phản hồi rõ ràng.
- [ ] Đã thử prototype/bản chạy thật trên Android/iOS; mọi ngoại lệ quy ước đều có lý do.

**Ghi nhớ:** Áp dụng quy ước Android và iOS không có nghĩa mỗi nền tảng phải có một trải nghiệm hoàn toàn khác. Thiết kế hiệu quả giữ nguyên **mục tiêu, ý nghĩa hành động và kết quả nghiệp vụ**, đồng thời điều chỉnh **cách điều hướng, điều khiển và tương tác với hệ thống** theo bối cảnh người dùng, thiết bị và từng hệ điều hành.
