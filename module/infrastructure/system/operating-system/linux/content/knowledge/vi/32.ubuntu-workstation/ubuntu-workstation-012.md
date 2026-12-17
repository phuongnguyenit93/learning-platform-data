# Điều hướng GNOME bằng bàn phím và kiểm tra thứ tự focus khi mở ứng dụng, hộp thoại và cài đặt

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Mở ứng dụng và chuyển giữa các vùng giao diện mà không cần chuột.
- Xác định thành phần đang nhận bàn phím, phân biệt nó với mục được chọn và nút mặc định.
- Kiểm tra đường đi của focus khi mở, dùng rồi đóng hộp thoại.
- Ghi lại lỗi điều hướng đủ rõ để người khác tái hiện.

Bài thuộc chương **Máy trạm Ubuntu** trong module quản trị hệ điều hành Linux. Môi trường thực hành là **Ubuntu Desktop dùng GNOME**, không phải Ubuntu Server chỉ có dòng lệnh. Kỹ năng này hữu ích khi hỗ trợ người dùng, tiếp nhận máy trạm mới hoặc kiểm tra giao diện sau một lần nâng cấp LTS. Không cần quyền quản trị, cài gói hay thay đổi cấu hình mạng, nhân Linux hoặc hệ thống.

Tên mục, bố cục và phím tắt có thể khác theo phiên bản Ubuntu/GNOME, ngôn ngữ, phần mở rộng và cấu hình cá nhân. Vì thế, bài yêu cầu ghi **đường đi quan sát được**, không học thuộc số lần bấm Tab. Không coi ảnh chụp hay thứ tự của một máy là chuẩn cố định cho mọi máy.

## 1. Focus là gì?

**Keyboard focus**, gọi ngắn là **focus**, là vị trí nhận thao tác bàn phím trong ngữ cảnh đang hoạt động. Trong một cửa sổ, đó có thể là ô tìm kiếm, nút, danh sách hoặc công tắc. GTK, bộ công cụ giao diện được nhiều ứng dụng GNOME sử dụng, có khái niệm kiểm tra thành phần đang có input focus. [Tài liệu GTK về focus](https://docs.gtk.org/gtk4/method.Widget.has_focus.html).

Hãy phân biệt bốn điều sau:

| Khái niệm | Câu hỏi để nhận biết | Ví dụ cần chú ý |
|---|---|---|
| Cửa sổ đang hoạt động | Bạn đang tương tác với cửa sổ nào? | Settings ở trước Files |
| Focus của thành phần | Phím tiếp theo sẽ tác động ở đâu? | Ô tìm kiếm có con trỏ nhập |
| Mục được chọn | Dữ liệu nào đang được đánh dấu? | Một hàng trong danh sách vẫn được tô nền |
| Nút mặc định | Enter có thể được gán cho hành động nào? | Một hộp thoại có nút xác nhận |

Màu nền của một hàng hoặc vị trí con trỏ chuột chưa đủ để kết luận hàng đó đang nhận bàn phím. Khi lập biên bản kiểm tra, hãy ghi cả **tên thành phần**, **vai trò** và **dấu hiệu nhìn thấy**, chẳng hạn: “ô Search, có vạch nhập đang nhấp nháy”.

Đặc biệt, đừng dùng Enter như phép thử mù để tìm focus. HIG của GNOME cho phép hộp thoại gán Return cho nút khẳng định trong những trường hợp phù hợp; nút đó không nhất thiết là nơi bạn tưởng mình đang đứng. [Hướng dẫn thiết kế hộp thoại GNOME](https://developer.gnome.org/hig/patterns/feedback/dialogs.html).

## 2. Chọn đúng tầng điều hướng

Có thể nghĩ giao diện theo ba tầng:

```text
GNOME Shell: tổng quan, ứng dụng, thanh trên cùng
    ↓
Cửa sổ hoặc hộp thoại của ứng dụng
    ↓
Thành phần: ô nhập, nút, danh sách, thanh công cụ
```

Nếu muốn đổi ứng dụng mà cứ bấm Tab bên trong ô nhập, bạn đang dùng phím ở sai tầng. Trước mỗi thao tác, tự hỏi: “Tôi cần đổi ứng dụng, đổi nhóm điều khiển hay đổi mục trong một nhóm?”

### 2.1. Tầng desktop và ứng dụng

| Phím thường dùng trong GNOME | Mục đích |
|---|---|
| Super | Mở/đóng Activities overview |
| Super+Tab | Chuyển ứng dụng/cửa sổ theo bộ chuyển của Shell |
| Shift+Super+Tab | Chuyển ngược |
| Super và phím ngay phía trên Tab | Chuyển cửa sổ cùng ứng dụng; trên bàn phím US thường là phím dấu huyền |
| Ctrl+Alt+Tab | Chuyển focus đến các vùng hệ thống; dùng mũi tên để chọn |
| Super+A | Hiện danh sách ứng dụng |

Các phím này là điểm xuất phát theo tài liệu GNOME, không phải cam kết về cấu hình đã tùy chỉnh trên máy bạn. [Các phím tắt desktop của GNOME](https://help.gnome.org/gnome-help/shell-keyboard-shortcuts).

Để mở ứng dụng, nhấn Super rồi nhập tên ứng dụng. Khi đúng kết quả được làm nổi bật, dùng Enter; nếu cần, dùng mũi tên để chọn kết quả trước. Tìm theo tên hiển thị trong ngôn ngữ đang dùng, ví dụ Settings/Cài đặt. GNOME hỗ trợ tìm ứng dụng ngay trong overview. [Khởi động ứng dụng](https://help.gnome.org/gnome-help/shell-apps-open.html).

**Điểm kiểm tra sau khi mở:** đợi cửa sổ xuất hiện, xác nhận đúng ứng dụng, rồi ghi nơi nhận focus ban đầu. Nếu cửa sổ đã tồn tại, thao tác mở có thể đưa bạn về trạng thái cũ. Phân biệt “mở mới” với “đưa cửa sổ có sẵn lên trước” trong ghi chép.

### 2.2. Tầng thành phần và nhóm

| Phím | Công dụng chính |
|---|---|
| Tab / Shift+Tab | Đi tới / lùi giữa các thành phần |
| Ctrl+Tab / Ctrl+Shift+Tab | Chuyển nhóm hoặc thoát thành phần sử dụng Tab cho chức năng riêng |
| Phím mũi tên | Di chuyển trong danh sách, lưới hoặc nhóm điều khiển liên quan |
| Ctrl+mũi tên | Trong danh sách/lưới có hỗ trợ: đổi focus mà không đổi lựa chọn |
| Shift+F10 hoặc phím Menu | Mở menu ngữ cảnh của vị trí hiện tại |

Một thanh công cụ hoặc danh sách có thể là một điểm dừng Tab, còn mũi tên đi giữa các mục bên trong. Không mặc định mọi mục đều phải xuất hiện trong chuỗi Tab. [Điều hướng giao diện bằng bàn phím của GNOME](https://help.gnome.org/gnome-help/keyboard-nav.html).

Để kích hoạt, GNOME dùng Return cho thành phần phù hợp, Space để đổi trạng thái điều khiển; Esc đóng thành phần tạm thời như menu hoặc hộp thoại. Ứng dụng tùy biến cần được kiểm tra thực tế, không chỉ suy từ quy ước. [Quy tắc bàn phím trong GNOME HIG](https://developer.gnome.org/hig/guidelines/keyboard.html).

Trong bài này, **chỉ điều hướng qua công tắc**, không nhấn Space trên nó. Tương tự, khi focus tới thanh trượt hoặc nhóm lựa chọn, đừng dùng mũi tên một cách vô thức: thao tác có thể đổi giá trị.

## 3. Thế nào là thứ tự focus hợp lý?

Thứ tự focus không nhất thiết đi từ trái sang phải theo từng điểm ảnh. GNOME HIG lưu ý chuỗi này dựa trên cây thành phần giao diện và cần được thử để bảo đảm hợp lý. [Hướng dẫn kiểm tra thứ tự bàn phím](https://developer.gnome.org/hig/guidelines/keyboard.html).

Để đánh giá, dùng các câu hỏi sau:

1. **Tìm được vị trí hiện tại không?** Người dùng có biết họ đang ở nút hay ô nhập nào?
2. **Đến được mục tiêu không?** Có đường đi bằng bàn phím tới thao tác cần dùng?
3. **Thứ tự có dễ hiểu không?** Có nhảy sang vùng xa không liên quan mà không có lý do?
4. **Đi ngược được không?** Shift+Tab có giúp quay lại vùng vừa đi qua?
5. **Thoát được không?** Menu, trang phụ hoặc hộp thoại có cách rời đi rõ ràng?
6. **Sau khi đóng thì ở đâu?** Người dùng có tiếp tục được công việc mà không phải đoán lại từ đầu?

Không đánh lỗi chỉ vì nhãn văn bản tĩnh hoặc nút bị vô hiệu hóa không có điểm dừng Tab. Mục tiêu là thao tác được trên giao diện, không phải bắt mọi đối tượng nhìn thấy đều nhận focus.

Một phép kiểm tra có ích là đi một lượt xuôi, ghi các điểm dừng chính, rồi đi ngược trên cùng trạng thái. Nếu có danh sách, kiểm tra thêm mũi tên trong danh sách đó. Không giữ Tab liên tục: bạn sẽ bỏ qua các dấu hiệu ngắn và khó biết focus mất ở bước nào.

## 4. Hộp thoại: kiểm tra lúc vào, bên trong và lúc ra

Theo HIG, hộp thoại GNOME nên có cửa sổ cha, hoạt động modal đối với cửa sổ cha và đặt focus ban đầu ở thành phần người dùng cần thao tác trước. Modal ở đây nghĩa là phải xử lý hoặc đóng hộp thoại trước khi tiếp tục làm việc trong cửa sổ cha. [Quy tắc hộp thoại của GNOME](https://developer.gnome.org/hig/patterns/feedback/dialogs.html).

Bộ kiểm tra đề xuất của bài gồm:

| Thời điểm | Cần ghi lại |
|---|---|
| Trước khi mở | Thành phần đã kích hoạt hộp thoại |
| Vừa mở | Tên hộp thoại, vị trí focus đầu tiên |
| Trong hộp thoại | Các vùng đến được, cách đi xuôi/ngược |
| Khi hủy/đóng | Phím hoặc nút dùng để thoát |
| Sau khi đóng | Focus trở về đâu, có thấy dấu hiệu không |

Chuỗi Tab quay vòng bên trong một hộp thoại modal có thể là hành vi đúng. Chỉ gọi là **kẹt bàn phím** khi bạn không thể tiếp tục hoặc thoát bằng cách thích hợp. Đừng yêu cầu Tab đi xuyên xuống cửa sổ cha trong lúc hộp thoại còn mở.

Focus trở lại nút đã mở hộp thoại thường là một kết quả dễ tiếp tục công việc, nhưng hãy ghi kết quả thực tế. Nếu nút cũ không còn tồn tại sau khi giao diện đổi trạng thái, hãy đánh giá vị trí mới có hợp lý không thay vì đòi quay về một đối tượng đã mất.

**Trường hợp đặc biệt:** hộp thoại **ghi nhận tổ hợp phím** không phải biểu mẫu thông thường. Một phím Tab có thể trở thành tổ hợp muốn gán. Không dùng chuỗi Tab để kiểm tra tại màn hình đang chờ ghi phím; dùng cách hủy được tài liệu chỉ rõ.

## 5. Thực hành an toàn: khảo sát Settings mà không đổi cấu hình

### 5.1. Chuẩn bị

Thời lượng gợi ý: 15–20 phút. Dùng tài khoản thường trên máy trạm được phép kiểm tra. Lưu công việc đang mở trước khi bắt đầu.

Ghi vào biên bản:

- Phiên bản Ubuntu và GNOME nếu biết; không đoán khi chưa có thông tin.
- Ngôn ngữ giao diện, bố cục bàn phím và các tùy chỉnh phím tắt đã biết.
- Thực hành trực tiếp hay qua máy ảo/phiên điều khiển từ xa.
- Settings chưa mở hay đã có cửa sổ từ trước.

**Giới hạn:** chỉ xem danh mục, không gán phím, không reset, không bật/tắt công tắc. Không cần Terminal hay sudo. Nếu xuất hiện yêu cầu xác thực quản trị, hủy và ghi nhận thay vì nhập mật khẩu.

### 5.2. Chặng A: mở ứng dụng và tìm đường đi

1. Đặt chuột sang một bên. Nhấn Super, tìm **Settings/Cài đặt**, chọn đúng kết quả rồi nhấn Enter.
2. Đợi giao diện ổn định. Ghi focus đầu tiên; nếu chưa thấy, bấm Tab một lần rồi quan sát, không nhấn Enter để đoán.
3. Dùng Tab/Shift+Tab để xác định các vùng chính. Nếu focus tới danh sách bên, thử mũi tên để đi trong danh sách.
4. Tìm **Keyboard/Bàn phím**. Chỉ kích hoạt khi đã đọc đúng nhãn.
5. Ghi đường đi đến vùng nội dung. Nếu có hỗ trợ, thử Ctrl+Tab để đổi nhóm và ghi kết quả.

Không đặt yêu cầu “Tab đúng 5 lần”. Bản ghi tốt phải chứa nhãn thành phần thực tế. Nếu bố cục hẹp đưa danh sách bên thành trang riêng với nút quay lại, hãy ghi nhận bố cục đó.

### 5.3. Chặng B: xem danh mục phím tắt

Đường dẫn được GNOME mô tả là **Settings → Keyboard → Keyboard Shortcuts → View and Customize Shortcuts**. Sau đó có thể chọn nhóm hoặc tìm kiếm hành động. [Tài liệu cấu hình phím tắt](https://help.gnome.org/gnome-help/keyboard-shortcuts-set.html).

1. Điều hướng tới **View and Customize Shortcuts/Xem và tùy chỉnh phím tắt**, đọc nhãn rồi kích hoạt.
2. Xác định giao diện mới là hộp thoại hay trang phụ trên phiên bản đang dùng. Ghi focus ban đầu.
3. Đi qua vùng tìm kiếm, danh mục và các nút có mặt. Với danh sách, kiểm tra riêng cách dùng mũi tên.
4. Chọn nhóm **Navigation/Điều hướng** hoặc nhóm tương đương. Chỉ xem các hành động, chưa đổi phím.
5. Dùng Shift+Tab quay lại một vùng trước đó và ghi xem vị trí có dự đoán được không.
6. Rời danh mục bằng nút đóng/quay lại rõ nhãn, hoặc Esc nếu giao diện hỗ trợ. Ghi focus sau khi trở về.

Không mở nhiều lớp liên tiếp trước khi ghi chép. Mỗi lần mở rồi đóng một lớp là một lần kiểm tra độc lập.

### 5.4. Chặng C: mở rồi hủy hộp thoại ghi phím

GNOME hướng dẫn rằng chọn một hàng hành động sẽ mở màn hình đặt phím; **Esc hủy**, còn **Backspace có thể reset phím tắt**. Vì vậy, bài này không dùng Backspace. [Cách đặt và hủy phím tắt](https://help.gnome.org/gnome-help/keyboard-shortcuts-set.html).

1. Mở lại danh mục, tới một hành động có tên rõ ràng, chẳng hạn **Switch applications/Chuyển ứng dụng**. Ghi hàng đang đứng.
2. Kích hoạt hàng để mở màn hình đặt phím. Đọc tên hành động và chỉ dẫn trên màn hình.
3. **Không bấm Tab, mũi tên hay tổ hợp phím thử nghiệm trong chế độ ghi phím.**
4. Nhấn Esc để hủy. Ghi focus trở lại hàng nào.
5. Kiểm tra phím hiển thị vẫn giống trước khi mở. Nếu khác, dừng bài và ghi tình trạng; không dùng chức năng reset toàn bộ để “sửa nhanh”.

Chặng này kiểm tra sự chuyển focus và đường hủy, không kiểm tra khả năng gán phím. Nếu phiên bản máy có cách ghi phím khác tài liệu, không thử mò: hủy bằng điều khiển có nhãn rõ rồi ghi khác biệt.

### 5.5. Chặng D: phân biệt Shell với cửa sổ

Khi không còn hộp thoại ghi phím, mở thêm một ứng dụng không có dữ liệu cần sửa, chẳng hạn Calculator/Máy tính. Chuyển về Settings bằng bộ chuyển của Shell, rồi kiểm tra bạn có tiếp tục được từ vùng trước đó không.

Mục tiêu là trả lời hai câu: “Tôi đã quay lại đúng cửa sổ chưa?” và “Bên trong cửa sổ, tôi đang đứng ở đâu?”. Không cần đóng ứng dụng bằng phím tắt nếu chưa chắc có công việc chưa lưu.

## 6. Biên bản kiểm tra và tiêu chí hoàn thành

Mẫu trống dưới đây là dụng cụ ghi chép của bài, không phải kết quả khẳng định về một phiên bản GNOME:

| Bước | Trạng thái trước | Phím | Focus sau | Dấu hiệu quan sát | Nhận xét |
|---|---|---|---|---|---|
| 1 | Overview, đúng kết quả Settings | Enter | … | … | … |
| 2 | Settings, vùng ban đầu | Tab | … | … | … |
| 3 | Danh sách điều khiển | Mũi tên | … | … | … |
| 4 | Nút xem phím tắt | Enter | … | … | … |
| 5 | Hàng hành động đã chọn | Enter | … | … | Không thử phím khi đang ghi |
| 6 | Màn hình đặt phím | Esc | … | … | So sánh phím trước/sau |

Dùng ba nhãn kết quả:

- **Đạt:** hoàn thành mục tiêu và quan sát được đường đi/đường thoát.
- **Chưa đạt:** có bước cụ thể không thực hiện được bằng bàn phím.
- **Chưa kết luận:** chưa rõ focus hoặc có yếu tố máy ảo, phiên từ xa, phần mở rộng làm nhiễu.

Một lượt thực hành hoàn thành khi bạn đã ghi được focus lúc mở Settings, đường đến Keyboard, trạng thái vào/ra ít nhất một lớp giao diện, và xác nhận **không đổi phím tắt**.

Khi báo lỗi, cung cấp các bước ngắn có thể lặp lại. Ví dụ cách viết:

> Trong Settings, mở Keyboard rồi danh mục phím tắt. Từ ô tìm kiếm, bấm Tab một lần. Không thấy dấu hiệu focus; Shift+Tab quay lại ô tìm kiếm. Kỳ vọng: nhận biết được điều khiển kế tiếp. Thực tế: chưa xác định được điều khiển đó. Đính kèm phiên bản, ngôn ngữ và bố cục cửa sổ.

Đây là mẫu cách mô tả, không phải lỗi đã được xác nhận trên Ubuntu.

## 7. Khi điều hướng không như mong đợi

| Hiện tượng | Kiểm tra tiếp theo |
|---|---|
| Tab không chuyển focus | Có đang ở vùng nhập nhiều dòng hoặc thành phần giữ Tab không? Thử cách chuyển nhóm thích hợp, trừ khi đang ghi phím |
| Mũi tên đổi hàng nhưng Tab không đi từng hàng | Có thể danh sách là một điểm dừng; thử đến/rời danh sách thay vì đánh lỗi ngay |
| Không thấy vị trí hiện tại | Ghi lại điểm mất dấu; so sánh một bước Tab và Shift+Tab, tránh kích hoạt mù |
| Super tác động lên máy chủ thay vì máy ảo | Xác định bên nào nhận phím trước; chưa kết luận lỗi GNOME khách |
| Tab chỉ quay trong hộp thoại | Kiểm tra đường hủy/đóng; quay vòng modal tự nó không chứng minh bị kẹt |
| Phím tắt không giống tài liệu | Xem giá trị thực trong Settings; không reset mọi tùy chỉnh để ép khớp |
| Nhãn hoặc vị trí khác ví dụ | Đối chiếu vai trò và tên mục tương đương; ghi phiên bản và trạng thái cửa sổ |

Nếu khó nhìn dấu hiệu focus, có thể tổ chức một lượt kiểm tra riêng với tương phản cao hoặc trình đọc màn hình, ghi rõ điều kiện kiểm tra và hoàn tác những tùy chọn tự thay đổi. GNOME khuyến nghị kiểm tra ứng dụng chỉ bằng bàn phím và với các tính năng hỗ trợ tiếp cận. Lượt thực hành chính ở trên không yêu cầu bật các tính năng đó. [Kiểm tra khả năng tiếp cận theo GNOME HIG](https://developer.gnome.org/hig/guidelines/accessibility.html).

## 8. Tự đối chiếu

1. **Một hàng được tô nền có chắc đang nhận bàn phím không?** Không đủ căn cứ. Cần xác định thành phần có focus và ngữ cảnh cửa sổ hiện tại.
2. **Vì sao không học thuộc số lần Tab?** Trạng thái, bố cục và phiên bản có thể khác; nhãn và vai trò là mốc tái hiện tốt hơn.
3. **Hộp thoại modal quay vòng Tab có phải lỗi?** Chưa thể kết luận. Phải kiểm tra đường đến điều khiển cần thiết và đường hủy.
4. **Vì sao không bấm Tab để dò hộp thoại đặt phím?** Giao diện có thể đang ghi nhận chính phím đó. Trong bài này chỉ mở, đọc và hủy bằng Esc.
5. **Báo cáo “không dùng được bàn phím” còn thiếu gì?** Thiếu môi trường, điểm xuất phát, phím đã bấm, kết quả quan sát và kết quả mong muốn.

## Tóm tắt

Chọn đúng tầng điều hướng trước khi chọn phím. Theo dõi focus bằng nhãn và dấu hiệu thực tế, tách việc di chuyển khỏi kích hoạt. Khi kiểm tra hộp thoại, luôn xét đủ lúc vào, bên trong và lúc ra. Với Settings, ưu tiên khảo sát chỉ đọc và hủy rõ ràng, đặc biệt không thử phím trong chế độ ghi tổ hợp.
