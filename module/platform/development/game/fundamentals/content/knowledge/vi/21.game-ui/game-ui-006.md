# Thiết kế menu tạm dừng, tùy chọn và xác nhận thao tác

> **Trọng tâm bài học:** Thiết kế menu tạm dừng, bản nháp tùy chọn và hộp xác nhận như một hệ trạng thái có chủ sở hữu của thời gian, đầu vào và tác động đang xem thử.
> **Nguyên tắc cốt lõi:** Chỉ tầng hợp lệ nhận lệnh; giá trị đang áp dụng tạm không đồng nghĩa đã lưu, và mọi thay đổi có thể từ chối hoặc hết hạn phải có đường hoàn nguyên được kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dừng mô phỏng chơi đơn với lớp giao diện cục bộ trong phiên chơi chung.
- Mô tả chủ sở hữu của đồng hồ, đầu vào và focus khi menu có nhiều tầng.
- Tách giá trị đã lưu, bản đang sửa và giá trị đang áp dụng tạm.
- Thiết kế Áp dụng, Hủy, Mặc định và xác nhận rời phiên có hệ quả dự đoán được.
- Định nghĩa chính xác biên hết hạn và hoàn nguyên khi xem thử hiển thị.
- Viết kiểm thử trạng thái, rồi lập kế hoạch kiểm tra trên bản dựng thật.

Một menu tạm dừng không chỉ là tấm nền tối phủ lên trò chơi. Nó là một lần chuyển quyền điều khiển: mô phỏng nào được dừng, hệ thống nào còn chạy, ai nhận nút bấm, chỉnh sửa nào chỉ đang xem thử và thao tác nào thật sự đã được chấp nhận.

Trong trò chơi **Vườn Nhỏ** của bài này, người chơi đưa một robot chăm cây qua các luống rau. Mở menu phải ngăn robot đi thêm, nhưng vẫn cho người chơi điều hướng giao diện. Đổi cỡ chữ cần xem được ngay; Hủy phải trả về giá trị phù hợp. Thử toàn màn hình không được làm người chơi mắc kẹt. Chọn về màn hình chính phải nói rõ hệ quả và không bị kích hoạt bởi chính nút vừa mở hộp thoại.

Bài học tập trung vào hợp đồng trạng thái, sau đó kiểm chứng bằng một chương trình JavaScript tự chứa. Chương trình không dựng cửa sổ, phát âm thanh hay ghi tùy chọn ra đĩa. Kết quả kiểm thử số học không phải bằng chứng tích hợp thật đã hoạt động.

## 1. Bối cảnh và điều kiện chuẩn bị

Bạn cần đọc được hàm, lớp, đối tượng và điều kiện trong JavaScript. Không cần một dự án engine hay bài trước làm đầu vào.

| Từ dùng trong bài | Nghĩa cụ thể |
| --- | --- |
| Scene | Một thế hệ của cảnh/phiên; thay cảnh làm yêu cầu cũ hết hiệu lực |
| Route | Ngữ cảnh lớn: đang chơi hoặc màn hình chính |
| Overlay | Giao diện phủ lên cảnh mà không tự thay thế thế giới |
| Modal | Tầng giữ đầu vào giao diện ở bên trong cho tới khi đóng |
| Focus | Điều khiển nhận thao tác chọn bằng bàn phím hoặc tay cầm |
| Draft | Bản tùy chọn đang sửa, chưa mặc nhiên là bản đã lưu |
| Preview | Tác động tạm để đánh giá trước khi quyết định |
| Lease | Quyền giữ dừng có định danh; phải trả lại đúng quyền đó |

Các token trong bài tránh callback và input cũ trong cùng ứng dụng. Chúng không phải cơ chế xác thực hay biên bảo mật đối với mã không đáng tin cậy.

## 2. Dừng cái gì: bắt đầu từ đồng hồ và quyền sở hữu

### 2.1. Màn hình đứng yên chưa đủ

Cảnh có thể trông như đã dừng nhưng đồng hồ nhiệm vụ vẫn giảm. Ngược lại, vài hạt bụi có thể tiếp tục bay trong khi logic nhiệm vụ đã dừng đúng. Tiêu chí cần là dữ liệu nào được phép đổi, không chỉ ảnh có chuyển động hay không.

Thiết kế chơi đơn của Vườn Nhỏ quy định:

- Vị trí robot, tiến độ công việc và đồng hồ nhiệm vụ thuộc mô phỏng.
- Menu, focus, báo lỗi và deadline xem thử thuộc giao diện.
- Kết quả nạp/lưu có thể đến ngoài nhịp mô phỏng nhưng vẫn phải qua bộ điều phối.
- Ẩn menu không tự hủy lý do dừng mà hệ thống khác đang giữ.

Đừng để mọi nút đều có quyền đặt một biến toàn cục thành “không pause”. Nếu đoạn giới thiệu và menu cùng giữ dừng, đóng menu không có nghĩa đoạn giới thiệu đã xong.

Hợp đồng chơi đơn:

**Dừng mô phỏng = cửa sổ mất focus, hoặc còn tầng menu, hoặc còn quyền giữ dừng bên ngoài.**

Hợp đồng nhận lệnh robot:

**Cho điều khiển = đang chơi, cửa sổ có focus, không còn tầng menu và không có chủ khác chặn điều khiển.**

Hai câu này không đồng nghĩa, dù cùng đúng/sai trong nhiều tình huống.

### 2.2. Chơi chung: menu cục bộ không sở hữu thời gian mọi người

Trong nhánh `shared`, mở menu chặn điều khiển cục bộ nhưng đồng hồ mô phỏng minh họa vẫn tiến. Nếu bản dựng thật dựa vào máy chủ, đóng băng node ở máy khách không khiến máy chủ dừng. Giao diện nên nói đúng: “Menu đang mở; phiên chơi vẫn tiếp tục.”

Một sản phẩm có thể hỗ trợ tạm dừng theo thỏa thuận hoặc theo quyền máy chủ. Nó cần giao thức riêng; không suy ra quyền dừng toàn phiên từ một nút trên máy khách.

Ở đây `shared` chỉ là nhánh của mô hình số học. Chương trình không tạo mạng, đồng bộ thời gian hoặc bảo đảm một nhân vật thật được an toàn trong khi menu mở.

### 2.3. Hai đồng hồ

Ta dùng:

- `realMs`: mốc mili giây đơn điệu do adapter cấp, không nhân tốc độ mô phỏng.
- `simMs`: tổng thời gian mà mô phỏng minh họa thật sự được phép chạy.

Mô phỏng chạy 100 ms, dừng 5.000 ms, rồi tiếp tục 16 ms phải cho `simMs = 116`. Khoảng nghỉ không biến thành “nợ cập nhật” của robot.

Deadline hoàn nguyên hiển thị dùng `realMs`. Dùng timer cùng bị pause có thể khiến người chơi chờ mãi trong chế độ không nhìn thấy.

“Không bị pause” không bảo đảm hệ điều hành luôn gọi mã. Nếu ứng dụng ngủ hoặc bị treo, không có vòng lặp nào chắc chắn chạy. Khi hoạt động lại, adapter phải lấy mốc đơn điệu mới và kiểm tra deadline trước khi nhận Giữ. Bài không triển khai phục hồi sau tiến trình bị hủy.

### 2.4. Quyền giữ dừng có định danh

Bộ đếm vô danh tăng/giảm dễ hỏng khi callback giải phóng hai lần. Trong mô hình, mỗi yêu cầu nhận token `{scene, id}` nằm trong một `Map`.

- Hai yêu cầu cùng tên vẫn có hai ID.
- Trả token hai lần chỉ thành công lần đầu.
- Token cảnh cũ không giải phóng quyền của cảnh mới.
- Đóng menu chỉ bỏ tầng menu, không xóa các token khác.

Đây là quản lý vòng đời cục bộ. Chủ sở hữu vẫn phải giải phóng tài nguyên đúng lúc; token không sửa được một callback bị thất lạc hoặc một hệ thống thật bỏ qua hợp đồng.

## 3. Menu lồng nhau: một chủ nhận đầu vào

### 3.1. Định nghĩa đường đi trước khi vẽ nút

Các đường chính:

1. Đang chơi → Tạm dừng.
2. Tạm dừng → Tùy chọn.
3. Tùy chọn sạch → Tạm dừng.
4. Tùy chọn có sửa → hỏi ở lại hay bỏ thay đổi.
5. Tùy chọn → thử hiển thị → Giữ hoặc Hoàn nguyên.
6. Tạm dừng → hỏi về màn hình chính → ở lại hoặc rời phiên.

Mỗi tầng có loại, focus ban đầu và đích focus khi quay lại. Với chuỗi `pause → options → unsaved`, chỉ `unsaved` nhận lệnh có hiệu lực. Nút Tiếp tục phía sau không nhận click xuyên qua dù vẫn thấy trong ảnh.

| Tầng trên cùng | Back có nghĩa gì? | Focus sau khi đóng |
| --- | --- | --- |
| Tạm dừng | Bỏ tầng menu cuối; chưa chắc hết lý do dừng | Trả quyền cho lớp chơi sau khi tái kích hoạt input |
| Tùy chọn chưa sửa | Quay lại tạm dừng | Nút Tùy chọn |
| Tùy chọn có sửa | Mở hỏi bỏ thay đổi | Nút Ở lại trong hộp thoại |
| Hỏi bỏ thay đổi | Hủy câu hỏi, giữ draft | Nút Quay lại của tùy chọn |
| Thử hiển thị | Hoàn nguyên | Điều khiển hiển thị |
| Hỏi về màn hình chính | Hủy rời phiên | Nút Về màn hình chính |

Đừng dùng cùng câu “Bạn có chắc không?” cho mọi thứ. “Bỏ thay đổi tùy chọn chưa áp dụng?” khác với “Rời phiên và bỏ tiến độ từ điểm lưu gần nhất?”.

### 3.2. Focus có vòng đời

Mở hộp thoại thì chuyển focus vào hộp thoại. Đóng thì khôi phục đến điều khiển còn tồn tại và dùng được trong tầng cha; nếu mất đích, dùng dự phòng rõ ràng.

Danh sách điều khiển trong fixture cố định, nên dự phòng là phần tử đầu. Bản dựng thật phải xét phần tử ẩn, bị vô hiệu hóa, nằm ngoài vùng cuộn hoặc vừa bị xóa.

Dấu focus cần rõ ràng, không chỉ đổi màu chữ rất nhẹ. Focus không trôi xuống nền bị che. Hướng dẫn Xbox về focus bàn việc giữ dấu chỉ nhìn thấy và giới hạn điều hướng trong hộp thoại. [Xbox: UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling).

Mô hình chỉ kiểm tra tên điều khiển, chưa đo tương phản, kích thước, thứ tự đọc hay công nghệ hỗ trợ.

### 3.3. Một lần nhấn không được làm hai việc

Một lỗi thường gặp: người chơi giữ Menu, menu vừa mở nhận lại nút như Back rồi đóng ngay. Tệ hơn, Accept mở hỏi rời phiên rồi trạng thái đang giữ Accept chọn luôn Rời phiên.

Bài dùng hai lớp:

- `EdgeGate` chỉ phát cạnh nhấn. Khi chủ nhận đổi trong lúc vẫn giữ nút, nó đợi thả tập nút minh họa.
- Stamp `{scene, epoch}` đi cùng lệnh. Thay tầng hoặc ngữ cảnh tăng epoch, khiến lệnh tạo trước đó hết hiệu lực.

Stamp không thay thế gate: adapter vẫn có thể tạo stamp mới cho phím đang giữ. Gate không thay thế stamp: cạnh đã xếp hàng có thể tới sau khi scene đổi.

Gate chờ thả toàn bộ tập nút nhỏ nên khá bảo thủ. Sản phẩm có thể tái kích hoạt theo từng action để không buộc người chơi thả một trục không liên quan. Dù chọn gì, phải thử được và không âm thầm nhân đôi hành động.

## 4. Tùy chọn là một giao dịch nhỏ

### 4.1. Ba bản không được đánh đồng

| Bản | Vai trò | Khi đổi |
| --- | --- | --- |
| `base` | Mốc để xác định lượt sửa bẩn hay sạch | Mở lượt sửa hoặc áp dụng thành công |
| `draft` | Giá trị các điều khiển đang sửa | Chỉnh giá trị hoặc đặt mặc định nhóm |
| `runtime` | Giá trị đang dùng để xem thử | Preview, hoàn nguyên hoặc chấp nhận |

Ngoài ra có store chứa bản được chấp nhận theo hợp đồng adapter. Store của fixture chỉ ở bộ nhớ.

Draft khác base theo giá trị là “bẩn”. Không so sánh địa chỉ hai đối tượng: hai bản sao cùng bốn giá trị vẫn sạch.

Ví dụ âm lượng:

- Store là 70%.
- Kéo xuống 25% làm draft/runtime thành 25%, store vẫn 70%.
- Áp dụng thành công làm base/store thành 25%.
- Back khi chưa áp dụng phải hỏi.
- Bỏ thay đổi lấy lại bản store, không ghi draft ra store.

Thay đổi tức thời giúp người chơi nghe/nhìn kết quả. Nó chỉ có thể đảo ngược đúng khi chủ sở hữu và đường hoàn nguyên đã được xác định.

### 4.2. Áp dụng không phải “đóng menu cho xong”

Nếu lưu thất bại:

- Store và base không đổi.
- Draft không được đánh dấu sạch.
- Tùy chọn không tự đóng.
- Preview còn có thể hoàn nguyên.
- Lý do thất bại được hiển thị, không giả thành thành công.

Áp dụng lại có thể thành công sau lỗi tạm thời. Áp dụng khi sạch không tạo revision mới.

Nếu adapter thật mới xếp một lần ghi vào hàng đợi, chưa được hiện “Đã lưu” như thể ghi bền đã hoàn tất. Phải phân biệt đang lưu, đã lưu và chưa xác định kết quả. Hủy chờ không được giả vờ hủy một lần ghi có thể đã xảy ra.

Để giữ ví dụ tự chứa, `MemoryStore.tryWrite` trả kết quả đồng bộ. Phần lưu đĩa bất đồng bộ chỉ được thiết kế ở mục tích hợp, không được triển khai trong mã.

### 4.3. Phiên bản ngăn ghi đè bản khác

Lượt sửa giữ revision đọc lúc mở. Áp dụng chỉ thành công nếu revision ấy còn khớp store.

Nếu một nguồn được phép khác cập nhật store, draft cũ không tự ghi đè. Fixture trả `save-conflict` và giữ draft. Chọn bỏ thay đổi có chủ ý sẽ lấy bản store mới nhất, không bản base đã lỗi thời.

Không tự trộn từng trường khi chưa có quy tắc. Trộn cỡ chữ từ một lượt sửa với chế độ hiển thị từ nguồn khác có thể tạo tổ hợp chưa được xem thử. Bài không triển khai đồng bộ đám mây; xung đột là phép thử hợp đồng phiên bản.

### 4.4. Mặc định phải có phạm vi

Nút Mặc định trong mã chỉ đặt lại **nhạc, chữ và phụ đề** của draft/runtime, không tự lưu. Hiển thị vẫn có đường thử riêng.

Giao diện nên ghi rõ “Đặt mặc định âm thanh và chữ”, hoặc nhóm điều khiển phải làm rõ phạm vi. Không lặng lẽ đổi toàn màn hình hay xóa ánh xạ người chơi đang cần để thoát menu.

Các giá trị mặc định là dữ kiện bài tập, không phải cấu hình tối ưu cho mọi người.

## 5. Thử hiển thị và xác nhận hành động có hệ quả

### 5.1. Giữ khác với lưu

Hai lần chấp nhận khác nhau:

1. **Giữ**: chấp nhận chế độ thử vào draft.
2. **Áp dụng**: yêu cầu store chấp nhận draft theo revision.

Người chơi có thể giữ toàn màn hình để đánh giá tiếp rồi vẫn bỏ lượt sửa. Nếu sản phẩm chọn “Giữ là tự lưu”, nó cần nói và kiểm tra đúng hành vi đó.

Fixture chỉ có `windowed` và `fullscreen`. Tham số `accepted` giả lập adapter báo nhận chế độ, không chứng minh màn hình thật chuyển được.

### 5.2. Biên thời gian nửa mở

Lượt thử có hạn 10.000 ms. Giữ chỉ hợp lệ trong **[lúc bắt đầu, deadline)**. Tại đúng deadline, hoàn nguyên xảy ra trước Giữ. Kết quả không phụ thuộc callback nút và timer tới theo thứ tự nào.

Ba biên cần thử: 9.999, 10.000 và 10.001 ms sau lúc bắt đầu. Chỉ biên đầu còn giữ được. Mô phỏng chơi đơn không tiến trong menu.

Mười giây là dữ kiện kiểm thử, không là khuyến nghị phổ quát. Bản thật nên cho đọc trước, chọn thời hạn phù hợp khi còn nhìn thấy màn hình, giữ đường hoàn nguyên dễ dùng và bỏ deadline không cần thiết cho các xác nhận thông thường. [Xbox: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits).

Hết hạn ở đây chỉ trả chế độ cũ, không bỏ tiến độ hay rời phiên. Mã chưa có kéo dài thời hạn, đọc màn hình hay khôi phục khi tiến trình bị hủy; không phải chứng nhận tiếp cận.

### 5.3. Mất focus là nhánh sản phẩm

Bài chọn hoàn nguyên ngay nếu mất focus trong lúc thử. Khi trở lại:

- Vẫn ở tùy chọn, không tự chơi tiếp.
- Sửa đổi an toàn khác trong draft vẫn giữ.
- Gói input trước mất focus hết hiệu lực.
- Adapter input phải tái kích hoạt theo chính sách thả nút.

Sản phẩm có thể chọn khác nhưng không nên để lượt thử treo vô thời hạn. Mất focus cũng cần được thử trên nền tảng đích thay vì giả định mọi nơi giống nhau.

### 5.4. Xác nhận rời phiên phải cụ thể

Hộp thoại cần cho biết đích đến, phần tiến độ đã/chưa lưu và lựa chọn ở lại. Trong mô hình, focus ban đầu là `stay`, không có đếm ngược, chỉ tầng `quit` nhận `quitNow`.

Chấp nhận rời làm thay thế hệ scene nên phát lại gói cũ không tăng `quitCount`. Biến này chỉ đếm yêu cầu mà bộ điều phối chấp nhận, không chứng minh engine đã chuyển cảnh hay lưu nhiệm vụ thành công.

## 6. Ví dụ hoàn chỉnh: lưu âm lượng, thử hiển thị hết hạn

### 6.1. Dữ kiện và đầu ra

Ban đầu: chơi đơn, route đang chơi, có focus, không có quyền giữ dừng ngoài. Nhạc 70%, chữ 100%, phụ đề bật, cửa sổ; store revision 1. Đồng hồ bắt đầu ở 0 ms.

| Mốc thực | Thao tác | Quan sát bắt buộc |
| --- | --- | --- |
| 120 | Đã chạy 120 ms; mở Tạm dừng rồi Tùy chọn | Mô phỏng dừng ở 120; robot không nhận lệnh |
| 120 | Đổi nhạc 25% | Draft/runtime đổi, store chưa đổi |
| 120 | Áp dụng thành công | Revision 2; lượt sửa sạch |
| 120 | Thử toàn màn hình, adapter giả chấp nhận | Focus ở Hoàn nguyên |
| 10.120 | Kiểm tra đồng hồ | Đúng deadline nên về cửa sổ |
| 10.120 | Back từ tùy chọn | Không hỏi bỏ vì draft khớp store |
| 10.120 | Tiếp tục | Bỏ tầng menu cuối |
| 10.136 | Chạy thêm 16 ms | `simMs = 136`, không cộng 10 giây nghỉ |

Chương trình phải kết thúc ở route đang chơi, không overlay, cho điều khiển, nhạc 25%, cửa sổ và revision 2.

### 6.2. Quyết định thiết kế

**Một bộ điều phối sở hữu ngăn xếp.** Từng panel tự sửa pause dễ làm mô phỏng chạy sớm. Ngăn xếp giữ đường quay lại và top nhận lệnh rõ ràng.

**Live không phải đã lưu.** Có thể xem cỡ chữ mới ngay mà Hủy vẫn đúng. Nhãn lưu chỉ xuất hiện sau hợp đồng store.

**Hiển thị có đường riêng.** Thay chế độ có thể làm mất đường nhìn, nên cần hoàn nguyên và biên thời gian nhất quán.

**Token không dùng tên hệ thống làm khóa duy nhất.** Hai chủ cùng tên vẫn có thể giữ dừng đồng thời; trả đúng ID quan trọng hơn đoán còn ai không.

**Bỏ draft dùng store mới nhất.** Khi xung đột, lấy lại base cũ sẽ che mất bản khác đã được chấp nhận.

**Scene/epoch chặn input cũ.** Cùng nút Accept không rơi từ hộp thoại sang cảnh mới. Đây là rào chắn logic, không là khóa bảo mật.

### 6.3. Nhánh ngoại lệ

Lưu thất bại không tạo revision 2 và draft còn bẩn. Adapter từ chối hiển thị không mở lượt thử. Giữ ở 9.999 ms làm draft còn sửa nên Back phải hỏi. Còn quyền giữ dừng ngoài thì Tiếp tục chỉ ẩn menu, chưa chạy mô phỏng.

Mỗi phép thử bên dưới tạo ca độc lập. Không cộng thời gian/revision của ca này sang ca khác.

```mermaid
flowchart TD
    A["Input cùng scene và epoch"] --> B{"Top nhận được lệnh?"}
    B -- "Không" --> C["Bỏ lệnh cũ hoặc sai tầng"]
    B -- "Có" --> D["Chuyển trạng thái menu"]
    D --> E{"Có draft thay đổi?"}
    E -- "Có" --> F["Preview hoặc hỏi bỏ"]
    E -- "Không" --> G["Quay lại tầng cha"]
    F --> H{"Store chấp nhận áp dụng?"}
    H -- "Không" --> I["Giữ draft; hiện lý do"]
    H -- "Có" --> J["Cập nhật base và revision"]
    D --> K{"Đang thử hiển thị?"}
    K -- "Có" --> L["Đồng hồ không pause"]
    L --> M{"Hết hạn hoặc mất focus?"}
    M -- "Có" --> N["Hoàn nguyên; không tự lưu"]
    M -- "Không" --> O["Cho Giữ vào draft"]
    G --> P["Tính lại quyền chạy và input"]
    J --> P
    N --> P
    O --> P
```

## 7. Chương trình tự chứa

Chạy với Node.js hỗ trợ `Array.prototype.at`, chẳng hạn Node.js 18 trở lên. Lưu nguyên khối vào file `.cjs` do bạn chọn, rồi chạy `node tên-file.cjs`. Không cần thư viện ngoài.

Đơn vị nằm trong tên biến. Thời gian là số nguyên an toàn, không đi lùi. Bộ đếm ID trong fixture giả định vẫn ở miền nguyên an toàn suốt lượt chạy; hệ thống sống lâu cần chiến lược miền số và thế hệ riêng.

Ranh giới quan trọng:

- Store là bộ nhớ đồng bộ, có thể tiêm lỗi/xung đột, không phải ổ đĩa.
- Model nhận lệnh ngữ nghĩa, không tự ánh xạ nút vật lý.
- Gate minh họa cạnh nhấn và đổi chủ input.
- Đồng hồ là cộng số, không phải vật lý hay mạng.
- `accepted: true` là dữ kiện thử, không là lời gọi hệ điều hành.
- Các kiểm tra không đo độ dễ đọc hoặc hành vi thiết bị thật.

```javascript
"use strict";
const assert = require("node:assert/strict");

const DEFAULTS = Object.freeze({
  musicPct: 70, textPct: 100, subtitles: true, display: "windowed"
});
const FOCUS = Object.freeze({
  pause: ["resume", "options", "quit"],
  options: ["music", "text", "subtitles", "display", "apply", "back"],
  unsaved: ["stay", "discard"],
  quit: ["stay", "quitNow"],
  display: ["revert", "keep"]
});
function copy(p) { return { ...p }; }
function equal(a, b) {
  return Object.keys(DEFAULTS).every(k => a[k] === b[k]);
}
function validatePrefs(p) {
  if (!p || Object.getPrototypeOf(p) !== Object.prototype)
    throw new TypeError("preferences must be a plain object");
  const keys = Object.keys(p).sort().join(",");
  if (keys !== Object.keys(DEFAULTS).sort().join(","))
    throw new TypeError("unexpected preference keys");
  if (!Number.isInteger(p.musicPct) || p.musicPct < 0 || p.musicPct > 100)
    throw new RangeError("musicPct: integer 0..100");
  if (!Number.isInteger(p.textPct) || p.textPct < 100 || p.textPct > 200)
    throw new RangeError("textPct: integer 100..200");
  if (typeof p.subtitles !== "boolean")
    throw new TypeError("subtitles: boolean");
  if (!["windowed", "fullscreen"].includes(p.display))
    throw new RangeError("unsupported display mode");
}

// This is an in-memory adapter, NOT durable filesystem storage.
class MemoryStore {
  constructor(initial = DEFAULTS) {
    validatePrefs(initial);
    this.prefs = copy(initial);
    this.revision = 1;
    this.failNext = false;
  }
  read() { return { prefs: copy(this.prefs), revision: this.revision }; }
  tryWrite(candidate, expectedRevision) {
    validatePrefs(candidate);
    if (expectedRevision !== this.revision)
      return { ok: false, reason: "conflict" };
    if (this.failNext) {
      this.failNext = false;
      return { ok: false, reason: "storage" };
    }
    if (!Number.isSafeInteger(this.revision + 1))
      throw new RangeError("revision overflow");
    this.prefs = copy(candidate);
    this.revision++;
    return { ok: true, revision: this.revision };
  }
}

// A deliberately conservative release-to-rearm input gate.
class EdgeGate {
  constructor() {
    this.owner = null;
    this.previous = new Set();
    this.waitRelease = false;
  }
  sample(down, owner) {
    if (!Array.isArray(down) || new Set(down).size !== down.length ||
        down.some(x => !["menu", "accept", "back", "left", "right"].includes(x)))
      throw new TypeError("invalid input sample");
    if (typeof owner !== "string") throw new TypeError("owner key");
    const now = new Set(down);
    if (owner !== this.owner) {
      this.owner = owner;
      this.previous = now;
      this.waitRelease = now.size > 0;
      return [];
    }
    if (this.waitRelease) {
      this.previous = now;
      if (now.size === 0) this.waitRelease = false;
      return [];
    }
    const rising = down.filter(x => !this.previous.has(x));
    this.previous = now;
    return rising;
  }
}

class PauseModel {
  constructor(store, mode = "solo") {
    if (!(store instanceof MemoryStore)) throw new TypeError("store");
    if (!["solo", "shared"].includes(mode)) throw new RangeError("mode");
    this.store = store;
    this.mode = mode;
    this.route = "playing";
    this.scene = 1;
    this.epoch = 1;
    this.serial = 0;
    this.focused = true;
    this.frames = [];
    this.leases = new Map();
    this.settings = null;
    this.preview = null;
    this.runtime = store.read().prefs;
    this.realMs = 0;
    this.simMs = 0;
    this.quitCount = 0;
    this.notice = "";
  }
  top() { return this.frames.at(-1) ?? null; }
  stamp() { return Object.freeze({ scene: this.scene, epoch: this.epoch }); }
  ownerKey() { return this.scene + ":" + this.epoch; }
  paused() {
    return this.route === "playing" && this.mode === "solo" &&
      (!this.focused || this.frames.length > 0 || this.leases.size > 0);
  }
  canPlay() {
    return this.route === "playing" && this.focused &&
      this.frames.length === 0 && this.leases.size === 0;
  }
  dirty() {
    return this.settings !== null &&
      !equal(this.settings.draft, this.settings.base);
  }
  push(kind, focus, returnFocus) {
    if (!FOCUS[kind]?.includes(focus)) throw new Error("invalid focus");
    this.frames.push({ kind, focus, returnFocus });
    this.epoch++;
  }
  pop() {
    const old = this.frames.pop();
    if (!old) throw new Error("empty frame stack");
    const parent = this.top();
    if (parent) {
      const requested = old.returnFocus;
      parent.focus = FOCUS[parent.kind].includes(requested)
        ? requested : FOCUS[parent.kind][0];
    }
    this.epoch++;
  }
  acquirePause(owner) {
    if (this.route !== "playing" || typeof owner !== "string" || !owner)
      throw new TypeError("pause owner");
    const token = Object.freeze({ scene: this.scene, id: ++this.serial });
    this.leases.set(token.id, owner);
    this.epoch++; // local gameplay input also changes owner
    return token;
  }
  releasePause(token) {
    if (!token || token.scene !== this.scene || !this.leases.has(token.id))
      return false;
    this.leases.delete(token.id);
    this.epoch++;
    return true;
  }
  advanceTo(nowMs) {
    if (!Number.isSafeInteger(nowMs) || nowMs < this.realMs ||
        !Number.isSafeInteger(this.simMs + nowMs - this.realMs))
      throw new RangeError("monotonic safe-integer milliseconds required");
    const dt = nowMs - this.realMs;
    if (this.route === "playing" && !this.paused()) this.simMs += dt;
    this.realMs = nowMs;
    this.expirePreview();
  }
  expirePreview() {
    if (this.preview && this.realMs >= this.preview.deadline) {
      this.revertPreview();
      this.notice = "display-reverted-timeout";
    }
  }
  revertPreview() {
    if (!this.preview) return false;
    this.runtime.display = this.preview.before;
    this.preview = null;
    if (this.top()?.kind !== "display") throw new Error("preview stack mismatch");
    this.pop();
    return true;
  }
  setApplicationFocus(value) {
    if (typeof value !== "boolean") throw new TypeError("focus flag");
    if (value === this.focused) return;
    if (!value && this.preview) {
      this.revertPreview();
      this.notice = "display-reverted-focus-loss";
    }
    this.focused = value;
    this.epoch++; // old UI input packets must not run on return
  }
  leaveOptions() {
    // The user has either no edits or explicitly confirmed discard.
    this.runtime = this.store.read().prefs;
    this.settings = null;
    if (this.top()?.kind !== "options") throw new Error("options stack mismatch");
    this.pop();
  }
  newScene(route) {
    if (!["playing", "main"].includes(route)) throw new RangeError("route");
    this.scene++;
    this.epoch++;
    this.route = route;
    this.frames = [];
    this.leases.clear();
    this.preview = null;
    this.settings = null;
    this.runtime = this.store.read().prefs;
    this.notice = "";
    // realMs remains monotonic; simulated time belongs to the old scene.
    this.simMs = 0;
  }
  command(type, payload = {}, stamp = this.stamp()) {
    this.expirePreview(); // a click at the exact deadline cannot keep the mode
    if (!stamp || stamp.scene !== this.scene || stamp.epoch !== this.epoch)
      return false;
    if (!this.focused || this.route !== "playing") return false;
    const k = this.top()?.kind ?? "game";
    this.notice = "";
    if (type === "focus") {
      if (!FOCUS[k]?.includes(payload.id)) return false;
      this.top().focus = payload.id;
      return true;
    }
    if (type === "pause" && k === "game") {
      this.push("pause", "resume", null);
      return true;
    }
    if ((type === "resume" || type === "back" || type === "pause") &&
        k === "pause") {
      this.pop();
      return true;
    }
    if (type === "options" && k === "pause") {
      const saved = this.store.read();
      this.settings = {
        base: copy(saved.prefs), draft: copy(saved.prefs),
        revision: saved.revision
      };
      this.runtime = copy(saved.prefs);
      this.push("options", "music", "options");
      return true;
    }
    if (type === "edit" && k === "options") {
      if (!["musicPct", "textPct", "subtitles"].includes(payload.key))
        throw new TypeError("only reversible controls may use edit");
      const next = { ...this.settings.draft, [payload.key]: payload.value };
      validatePrefs(next); // validate before mutating any live state
      this.settings.draft = next;
      this.runtime = copy(next);
      return true;
    }
    if (type === "defaults" && k === "options") {
      const next = { ...this.settings.draft };
      for (const key of ["musicPct", "textPct", "subtitles"])
        next[key] = DEFAULTS[key];
      this.settings.draft = next;
      this.runtime = copy(next);
      return true; // display has its own guarded preview
    }
    if (type === "apply" && k === "options") {
      if (!this.dirty()) { this.notice = "nothing-to-save"; return false; }
      const result = this.store.tryWrite(
        this.settings.draft, this.settings.revision
      );
      if (!result.ok) {
        this.notice = "save-" + result.reason;
        return false;
      }
      this.settings.base = copy(this.settings.draft);
      this.settings.revision = result.revision;
      this.notice = "saved-in-model";
      return true;
    }
    if (type === "previewDisplay" && k === "options") {
      const mode = payload.mode;
      if (!["windowed", "fullscreen"].includes(mode) ||
          typeof payload.accepted !== "boolean")
        throw new TypeError("preview mode/acknowledgement");
      if (mode === this.runtime.display) return false;
      if (!payload.accepted) { this.notice = "display-refused"; return false; }
      if (!Number.isSafeInteger(this.realMs + 10000))
        throw new RangeError("deadline overflow");
      this.preview = {
        before: this.runtime.display, mode, deadline: this.realMs + 10000
      };
      this.runtime.display = mode;
      this.push("display", "revert", "display");
      return true;
    }
    if (type === "keep" && k === "display") {
      this.settings.draft.display = this.preview.mode;
      this.preview = null;
      this.pop();
      return true; // accepted preview is still not a saved preference
    }
    if ((type === "revert" || type === "back") && k === "display")
      return this.revertPreview();
    if (type === "back" && k === "options") {
      if (this.dirty()) this.push("unsaved", "stay", "back");
      else this.leaveOptions();
      return true;
    }
    if ((type === "stay" || type === "back") &&
        (k === "unsaved" || k === "quit")) {
      this.pop();
      return true;
    }
    if (type === "discard" && k === "unsaved") {
      this.pop();
      this.leaveOptions();
      return true;
    }
    if (type === "quit" && k === "pause") {
      this.push("quit", "stay", "quit");
      return true;
    }
    if (type === "quitNow" && k === "quit") {
      this.quitCount++;
      this.newScene("main");
      return true;
    }
    return false;
  }
  snapshot() {
    return {
      route: this.route, top: this.top()?.kind ?? null,
      focus: this.top()?.focus ?? null, focused: this.focused,
      paused: this.paused(), canPlay: this.canPlay(),
      realMs: this.realMs, simMs: this.simMs,
      dirty: this.dirty(), leaseCount: this.leases.size,
      revision: this.store.read().revision,
      saved: this.store.read().prefs, runtime: copy(this.runtime),
      notice: this.notice
    };
  }
}

// Tests and the reproducible worked trace.
let checks = 0;
function check(value) { assert.ok(value); checks++; }
function eq(actual, expected) { assert.deepEqual(actual, expected); checks++; }
function throws(fn) { assert.throws(fn); checks++; }
function fresh(mode = "solo") {
  const store = new MemoryStore();
  return { store, ui: new PauseModel(store, mode) };
}
function options(ui) {
  check(ui.command("pause"));
  check(ui.command("options"));
}
function invariants(ui) {
  const s = ui.snapshot();
  validatePrefs(s.saved);
  validatePrefs(s.runtime);
  check(!s.canPlay || (s.top === null && s.focused && s.leaseCount === 0));
  check(!s.paused || (ui.mode === "solo" && s.route === "playing"));
  if (ui.top()) check(FOCUS[ui.top().kind].includes(ui.top().focus));
  eq(Boolean(ui.preview), ui.top()?.kind === "display");
  eq(Boolean(ui.settings), ui.frames.some(f => f.kind === "options"));
}

{
  const { ui } = fresh();
  ui.advanceTo(100);
  eq(ui.simMs, 100);
  const old = ui.stamp();
  check(ui.command("pause"));
  check(!ui.command("quitNow", {}, old));
  eq(ui.snapshot().focus, "resume");
  ui.advanceTo(5100);
  eq(ui.simMs, 100);
  check(ui.command("resume"));
  ui.advanceTo(5116);
  eq(ui.simMs, 116); // never catch up the five paused seconds
}
{
  const { ui } = fresh("shared");
  options(ui);
  ui.advanceTo(5000);
  eq(ui.simMs, 5000);
  check(!ui.paused());
  check(!ui.canPlay());
  ui.setApplicationFocus(false);
  ui.advanceTo(6000);
  eq(ui.simMs, 6000);
  check(!ui.command("back"));
}
{
  const { ui } = fresh();
  const a = ui.acquirePause("cutscene");
  const b = ui.acquirePause("cutscene");
  check(ui.command("pause"));
  check(ui.command("resume"));
  check(ui.paused());
  check(!ui.canPlay());
  check(ui.releasePause(a));
  check(!ui.releasePause(a));
  check(ui.paused());
  ui.setApplicationFocus(false);
  check(ui.releasePause(b));
  check(ui.paused());
  ui.setApplicationFocus(true);
  check(!ui.paused());
  check(ui.canPlay());
  const stale = ui.acquirePause("old-scene");
  ui.newScene("playing");
  check(!ui.releasePause(stale));
  eq(ui.leases.size, 0);
}
{
  const { store, ui } = fresh();
  options(ui);
  check(ui.command("edit", { key: "musicPct", value: 25 }));
  eq(store.read().prefs.musicPct, 70);
  eq(ui.runtime.musicPct, 25);
  check(ui.dirty());
  check(ui.command("back"));
  eq(ui.top().kind, "unsaved");
  eq(ui.top().focus, "stay");
  check(!ui.command("resume"));
  check(ui.command("stay"));
  eq(ui.top().focus, "back");
  eq(ui.runtime.musicPct, 25);
  check(ui.command("back"));
  check(ui.command("discard"));
  eq(ui.top().kind, "pause");
  eq(ui.top().focus, "options");
  eq(ui.runtime.musicPct, 70);
  eq(store.read().revision, 1);
}
{
  const { store, ui } = fresh();
  options(ui);
  ui.command("edit", { key: "textPct", value: 150 });
  store.failNext = true;
  check(!ui.command("apply"));
  eq(ui.notice, "save-storage");
  eq(store.read().prefs.textPct, 100);
  check(ui.dirty());
  eq(ui.runtime.textPct, 150);
  check(ui.command("apply"));
  eq(store.read().revision, 2);
  eq(store.read().prefs.textPct, 150);
  check(!ui.dirty());
  check(!ui.command("apply"));
  eq(store.read().revision, 2);
  check(ui.command("back"));
  eq(ui.runtime.textPct, 150);
}
{
  const { store, ui } = fresh();
  options(ui);
  ui.command("edit", { key: "musicPct", value: 25 });
  check(store.tryWrite({ ...DEFAULTS, textPct: 175 }, 1).ok);
  check(!ui.command("apply"));
  eq(ui.notice, "save-conflict");
  eq(store.read().prefs.musicPct, 70);
  ui.command("back");
  ui.command("discard");
  eq(ui.runtime.textPct, 175); // discard uses latest saved snapshot
}
for (const end of [0, 1, 9999, 10000, 10001, 60000]) {
  const { store, ui } = fresh();
  options(ui);
  check(ui.command("previewDisplay", { mode: "fullscreen", accepted: true }));
  eq(ui.top().focus, "revert");
  const old = ui.stamp();
  ui.advanceTo(end);
  if (end < 10000) {
    check(ui.command("keep", {}, old));
    eq(ui.runtime.display, "fullscreen");
    eq(store.read().prefs.display, "windowed");
    check(ui.dirty());
    ui.command("back");
    ui.command("discard");
  } else {
    check(!ui.command("keep", {}, old));
    eq(ui.top().kind, "options");
    check(!ui.dirty());
  }
  eq(ui.runtime.display, "windowed");
  eq(ui.simMs, 0);
  invariants(ui);
}
{
  const { ui, store } = fresh();
  options(ui);
  check(!ui.command("previewDisplay", { mode: "fullscreen", accepted: false }));
  eq(ui.top().kind, "options");
  check(ui.command("previewDisplay", { mode: "fullscreen", accepted: true }));
  const stale = ui.stamp();
  ui.setApplicationFocus(false);
  eq(ui.runtime.display, "windowed");
  eq(ui.top().kind, "options");
  ui.setApplicationFocus(true);
  check(!ui.command("keep", {}, stale));
  check(ui.paused());
  check(!ui.dirty());
  ui.command("previewDisplay", { mode: "fullscreen", accepted: true });
  ui.command("keep");
  ui.command("apply");
  eq(store.read().prefs.display, "fullscreen");
  ui.command("back");
  eq(ui.runtime.display, "fullscreen");
}
{
  const { store, ui } = fresh();
  options(ui);
  ui.command("edit", { key: "musicPct", value: 10 });
  ui.command("defaults");
  eq(ui.runtime, DEFAULTS);
  eq(store.read().revision, 1);
  check(!ui.dirty());
  for (const payload of [
    { key: "musicPct", value: -1 },
    { key: "musicPct", value: 1.5 },
    { key: "textPct", value: 99 },
    { key: "subtitles", value: "false" },
    { key: "display", value: "fullscreen" }
  ]) {
    const before = ui.snapshot();
    throws(() => ui.command("edit", payload));
    eq(ui.snapshot(), before);
  }
  const before = ui.snapshot();
  throws(() => ui.advanceTo(-1));
  eq(ui.snapshot(), before);
}
{
  const { ui } = fresh();
  ui.command("pause");
  ui.command("quit");
  eq(ui.top().focus, "stay");
  const cancelStamp = ui.stamp();
  check(ui.command("stay"));
  eq(ui.top().focus, "quit");
  check(!ui.command("quitNow", {}, cancelStamp));
  ui.command("quit");
  const quitStamp = ui.stamp();
  check(ui.command("quitNow", {}, quitStamp));
  eq(ui.route, "main");
  eq(ui.quitCount, 1);
  check(!ui.command("quitNow", {}, quitStamp));
  eq(ui.quitCount, 1);
}
{
  const gate = new EdgeGate();
  eq(gate.sample([], "game"), []);
  eq(gate.sample(["menu"], "game"), ["menu"]);
  eq(gate.sample(["menu"], "pause"), []);
  eq(gate.sample(["menu", "accept"], "pause"), []);
  eq(gate.sample(["accept"], "pause"), []);
  eq(gate.sample([], "pause"), []);
  eq(gate.sample(["accept"], "pause"), ["accept"]);
  eq(gate.sample(["accept"], "pause"), []);
  eq(gate.sample([], "pause"), []);
  eq(gate.sample(["back"], "pause"), ["back"]);
  throws(() => gate.sample(["back", "back"], "pause"));
}
for (let i = 0; i < 120; i++) {
  const { ui, store } = fresh(i % 2 ? "shared" : "solo");
  options(ui);
  for (const id of FOCUS.options) {
    check(ui.command("focus", { id }));
    eq(ui.top().focus, id);
    invariants(ui);
  }
  ui.command("edit", { key: "musicPct", value: i % 101 });
  if (i % 3 === 0) ui.command("apply");
  ui.command("back");
  if (ui.top().kind === "unsaved") ui.command("discard");
  invariants(ui);
  ui.command("resume");
  invariants(ui);
  validatePrefs(store.read().prefs);
}
const demo = fresh();
demo.ui.advanceTo(120);
options(demo.ui);
demo.ui.command("edit", { key: "musicPct", value: 25 });
demo.ui.command("apply");
demo.ui.command("previewDisplay", { mode: "fullscreen", accepted: true });
demo.ui.advanceTo(10120); // exactly ten seconds; safe reversion
demo.ui.command("back"); // no dirty changes remain
demo.ui.command("resume");
demo.ui.advanceTo(10136);
const report = {
  checks,
  route: demo.ui.route,
  overlay: demo.ui.top()?.kind ?? null,
  simMs: demo.ui.simMs,
  realMs: demo.ui.realMs,
  savedRevision: demo.store.read().revision,
  musicPct: demo.ui.runtime.musicPct,
  display: demo.ui.runtime.display,
  canPlay: demo.ui.canPlay()
};
console.log(JSON.stringify(report, null, 2));

```

### 7.1. Kết quả chạy và ý nghĩa

Với nguyên khối trên, kết quả là:

```json
{
  "checks": 6566,
  "route": "playing",
  "overlay": null,
  "simMs": 136,
  "realMs": 10136,
  "savedRevision": 2,
  "musicPct": 25,
  "display": "windowed",
  "canPlay": true
}
```

Số `checks` là số lần gọi trợ giúp kiểm tra trong lượt chạy, gồm các ca liệt kê lặp. Nó không phải số tình huống sản phẩm khác nhau, phần trăm bao phủ hay kết quả đo hiệu năng.

Ba chi tiết dễ đọc sai:

- `simMs = 136` là 120 ms trước menu cộng 16 ms sau menu; 10.000 ms ở trong menu bị loại khỏi mô phỏng.
- Revision 2 chỉ chứng minh store giả chấp nhận âm lượng. Chế độ toàn màn hình bị hoàn nguyên nên không được lưu.
- `canPlay = true` là quyền phát lệnh theo model. Muốn robot nhận lệnh thật, adapter còn phải tuân thủ gate, trạng thái cửa sổ và quyền của engine.

### 7.2. Những lớp bảo vệ đã được thử

Chương trình có ca riêng cho:

1. Không chạy bù thời gian nghỉ.
2. Shared overlay không dừng đồng hồ mô phỏng giả.
3. Hai quyền giữ dừng trùng tên và giải phóng lặp.
4. Input cũ sau thay tầng/cảnh.
5. Draft xem thử, ở lại và bỏ thay đổi.
6. Lỗi lưu, áp dụng lại và áp dụng khi sạch.
7. Xung đột revision và lấy lại bản store mới.
8. Giữ trước, tại và sau deadline.
9. Mất focus khi thử hiển thị.
10. Chế độ bị adapter từ chối.
11. Giá trị tùy chọn sai kiểu/miền.
12. Hủy xác nhận rời và chấp nhận rời đúng một lần.
13. Tái kích hoạt đầu vào sau khi đổi chủ.
14. Tên focus thuộc tầng đang hiển thị qua các lượt sửa lặp.

Kiểm thử sai miền bảo vệ dữ liệu tùy chọn trước khi ghi live; nó không phải phép fuzz mọi đối tượng JavaScript thù địch. Các phương thức nội bộ như `push`, `pop` giả định chỉ bộ điều phối gọi đúng. Một API công khai cho plugin không đáng tin cần biên khác.

### 7.3. Những thứ mã không chứng minh

Không có renderer nên “focus là options” không chứng minh vòng viền thật được vẽ. Không có mixer nên nhạc 25% không chứng minh âm thanh giảm đúng. Không có hệ điều hành nên accepted không chứng minh đổi màn hình hoặc hoàn nguyên thành công. Không có lưu đĩa nên revision không chứng minh sống sót sau mất điện.

Tương tự, nhánh shared không chứng minh nội dung một máy chủ vẫn nhất quán khi người chơi mở menu. Không có thử người dùng nên không biết nhãn có dễ hiểu, thời gian có đủ và trình đọc có thông báo đúng không.

Tách rõ giới hạn giúp bạn chọn bước kiểm tra tiếp theo, không làm giá trị của kiểm thử đơn vị thấp đi.

## 8. Đọc thiết kế qua các bất biến

Một bất biến là điều phải đúng sau mọi thao tác hợp lệ, không phải chỉ trong đường đi “đẹp”.

### 8.1. Bất biến về điều khiển

Nếu `canPlay` đúng thì route đang chơi, cửa sổ có focus, không còn overlay và không có lease. Chiều ngược lại còn phụ thuộc adapter engine: model không tự bật lại bộ điều khiển vật lý.

Nếu model đang pause mô phỏng thì mode phải là solo và route vẫn chơi. Ở màn hình chính, mô phỏng dừng vì route, không vì một menu pause treo.

Đầu vào UI phải được gửi theo top. Hàm `command` không tự ánh xạ Accept sang “nút nguy hiểm”. Khi Accept tới, adapter tìm điều khiển đang focus rồi phát hành động của chính điều khiển đó. Click một nút cụ thể cũng phải đi qua kiểm tra top/stamp, không đi thẳng vào phương thức chuyển cảnh.

### 8.2. Bất biến về tùy chọn

- Ngoài tầng tùy chọn, runtime lấy lại bản store được chấp nhận.
- Có display preview thì tầng trên cùng phải là display.
- Có settings session khi và chỉ khi ngăn xếp còn options.
- Một draft chưa được áp dụng không làm revision đổi.
- Một lần lưu thất bại hoặc xung đột không làm base tiến lên.
- Giữ display chỉ sửa draft; bỏ lượt sửa vẫn có thể trả về chế độ lưu trước đó.

Bản sao được dùng để tránh sửa store thông qua một tham chiếu trả về. Điều này không làm toàn bộ lớp thành bất biến: `MemoryStore` và model vẫn là đối tượng có thể bị mã cùng tiến trình sửa trực tiếp. Bài giả định ứng dụng chỉ dùng API theo hợp đồng.

### 8.3. Chi phí và tăng trưởng bộ nhớ

Bốn trường tùy chọn và năm action input là miền nhỏ cố định. Kiểm tra/chép chúng không tăng theo số vật thể trong cảnh. Các lệnh hợp lệ chỉ tạo độ sâu tối đa ba tầng, ví dụ pause/options/unsaved; không đẩy thêm một modal y hệt cho mỗi frame.

Lease có thể tăng nếu chủ sở hữu cứ acquire mà không release. Một registry có token chỉ ngăn giải phóng nhầm; nó không tự chữa rò rỉ vòng đời. Bản thật nên có tên chủ, thời điểm tạo, cảnh sở hữu và cảnh báo trong debug khi số quyền còn giữ bất thường.

Không dùng số vòng kiểm thử để kết luận menu “nhẹ”. Bộ dựng, layout khi đổi cỡ chữ, nạp font, ghi lưu và đổi chế độ hiển thị thường có chi phí khác mô hình. Đo trên thiết bị mục tiêu và tách chi phí khung hình khỏi thời gian thao tác bên ngoài.

## 9. Tích hợp vào engine mà không phá hợp đồng

### 9.1. Tách model, adapter và phần trình bày

Một phân chia thực dụng:

| Lớp | Nhận | Trả/đảm nhiệm |
| --- | --- | --- |
| Input adapter | Sự kiện thiết bị, action map, focus ứng dụng | Cạnh nhấn, stamp và lệnh ngữ nghĩa |
| Model menu | Lệnh hợp lệ, kết quả adapter | Trạng thái tầng, draft, yêu cầu tác động |
| View | Snapshot model | Panel, nhãn, focus thật, thông báo |
| Simulation adapter | Quyền chạy của model và các chủ khác | Dừng/tiếp tục đúng hệ mô phỏng |
| Settings adapter | Candidate, revision, operation identity | Kết quả lưu có nghĩa đã được định nghĩa |
| Display adapter | Chế độ yêu cầu, token lượt thử | Kết quả quan sát được, hoàn nguyên hoặc lỗi |

Không cho view giữ một bản “paused” độc lập rồi đồng bộ ngược. View có thể giữ dữ liệu thuần trình bày như trạng thái animation chuyển panel, nhưng nguồn quyết định mô phỏng chạy hay không phải rõ ràng.

Pseudocode bridge sau chỉ diễn tả thứ tự, không phải API engine có thể chạy trực tiếp:

```text
lấy mốc đơn điệu hiện tại
model.advanceTo(mốc đó)                  # hết hạn trước input
lấy scene/epoch và ownerKey hiện tại
gate.sample(các action đang giữ, ownerKey)
chọn một lệnh hợp lệ theo ưu tiên đã định # không phát hàng loạt Accept
model.command(lệnh, payload, stamp)
cập nhật quyền chạy mô phỏng và quyền input
dựng top, nhãn, giá trị preview
đặt focus thật sau khi control mục tiêu tồn tại
```

Nếu cùng frame có Back và Accept, chọn một thứ tự được công bố và kiểm thử. Không để thứ tự mảng do driver quyết định. Sau lệnh đổi tầng, các lệnh tạo với stamp cũ phải bị bỏ, không được “sửa stamp cho mới” rồi chạy lại.

### 9.2. Ví dụ ánh xạ sang Godot

Godot 4.5 có `SceneTree.paused` và process mode cho node. `Pausable`, `WhenPaused` và `Always` phục vụ các nhóm cập nhật khác nhau; pause mặc định còn ảnh hưởng tới physics. Tín hiệu vẫn có thể gọi hàm trên script đang không xử lý, nên callback vẫn cần kiểm tra trạng thái. Không coi bật node UI là đồng nghĩa physics đã được bật riêng. [Godot: Pausing games](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html).

Một cách triển khai là có coordinator sống cùng phiên, bộ phận mô phỏng nhận chính sách pause, và cây UI xử lý theo process mode phù hợp. Không đặt root toàn bộ menu lẫn đồng hồ khôi phục vào một nhánh vô tình cũng dừng. Nếu dùng màn hình options cả trong và ngoài gameplay, process mode phải hoạt động ở cả hai ngữ cảnh, không chỉ khi scene đang pause.

Với Control, dùng xử lý GUI, chấp nhận sự kiện khi thuộc UI và đặt focus sau khi điều khiển sẵn sàng. Node bị ẩn có thể mất focus, nên sau khi pop modal cần khôi phục rõ ràng. Đây là trách nhiệm adapter, không được suy ra từ việc đổi trường focus trong model. [Godot: Control](https://docs.godotengine.org/en/4.5/classes/class_control.html).

### 9.3. Chặn propagation chưa chặn mọi lần đọc input

Trong Godot, các phương thức singleton Input phản ánh trạng thái toàn cục, không bị thay đổi chỉ vì UI đã chấp nhận sự kiện. Vì vậy một controller dùng polling vẫn phải kiểm tra quyền chơi trước khi đọc/thực thi action. [Godot: Input](https://docs.godotengine.org/en/4.5/classes/class_input.html).

Bản thật cần thử riêng trường hợp kéo slider trong menu đồng thời đang giữ nút di chuyển. “UI xử lý sự kiện rồi” không phải bằng chứng controller đã ngừng. Cũng cần giải phóng hoặc khôi phục mouse capture theo ngữ cảnh, không khôi phục mù khi cửa sổ còn mất focus.

### 9.4. Thay store giả bằng lưu trữ thật

Trong Godot, thay giá trị bằng ConfigFile chỉ đổi dữ liệu trong bộ nhớ; muốn ghi ra file phải gọi hàm save và kiểm tra kết quả. Kiểu section/key và giá trị cũng cần được schema ứng dụng kiểm tra khi nạp. [Godot: ConfigFile](https://docs.godotengine.org/en/4.5/classes/class_configfile.html).

Adapter thật cần trả lời ít nhất:

1. Kết quả “thành công” nghĩa là đã chấp nhận vào bộ nhớ, đã ghi file hay đã hoàn thành mức bền cụ thể?
2. Ghi thất bại trước/sau điểm nào có thể để lại trạng thái chưa rõ?
3. Request thuộc hồ sơ nào, scene nào, operation nào?
4. Khi view bị đóng, ai tiếp tục đối soát kết quả ghi?
5. Khởi động lại nạp và kiểm tra schema/phiên bản ra sao?
6. Một file hỏng có đường dự phòng đã xác minh hay không?

Không đặt tác vụ lưu vào vòng đời một nút rồi xóa nút ngay sau bấm. Một coordinator tồn tại lâu hơn view có thể nhận kết quả và cập nhật trạng thái hồ sơ. Callback stale chỉ nên ngăn view cũ bị cập nhật; nó không được làm một lần ghi đã xảy ra biến mất khỏi sổ theo dõi.

Nếu lưu bất đồng bộ, hãy chụp candidate và expected revision khi bắt đầu, khóa hoặc định nghĩa rõ việc sửa thêm, và chỉ đánh dấu đúng candidate đó đã được chấp nhận. Đánh dấu draft hiện tại là sạch sau callback cũ có thể “lưu” trên giao diện những giá trị chưa hề được gửi.

Không có đoạn mã nào trong bài đã thử mất điện, lỗi ổ đĩa hoặc cơ chế thay file nguyên tử. Đó là những phép thử tích hợp riêng.

### 9.5. Hiển thị thật có thể từ chối cả hoàn nguyên

Không phải mọi tổ hợp màn hình, độ phân giải và cửa sổ đều hợp lệ. Adapter nên quan sát chế độ thật sau yêu cầu, có last-known-good thích hợp và trả lỗi rõ ràng nếu không thực hiện được.

Nếu hoàn nguyên thất bại, không hiển thị “Đã trở lại” chỉ vì timer đã chạy. Cần đường dự phòng được nền tảng hỗ trợ và đã kiểm tra. Nếu thay đổi cần khởi động lại, nút phải ghi đúng điều đó thay vì giả lập preview tức thời.

Chỉ lưu chế độ “đã giữ” ở thời điểm được chính sách cho phép. Không tự ghi giá trị đang thử rồi trông chờ một timer trong cùng tiến trình chắc chắn cứu được lần chạy sau.

## 10. Kiểm tra bản dựng thật theo hành trình

Bộ kiểm thử code là tầng đầu, không phải điểm cuối. Tạo một phiếu kiểm tra có phiên bản build, hệ điều hành, thiết bị input, độ phân giải, tỷ lệ chữ và kết quả quan sát.

### 10.1. Luồng chỉ dùng bàn phím hoặc tay cầm

- Mở menu bằng thiết bị đó, thấy ngay focus ở Tiếp tục.
- Đi vào Tùy chọn, đổi cỡ chữ, Back, thấy hỏi bỏ.
- Hủy câu hỏi, kiểm tra focus ở lại điều khiển đã quy định.
- Bỏ sửa và trở về Tạm dừng, không bị kẹt ngoài màn hình.
- Mở hỏi rời phiên và giữ Accept: không tự rời.
- Thả rồi chọn Ở lại hoặc chọn Rời phiên bằng thao tác rõ ràng.

Thử lại khi các điều khiển bị vô hiệu hóa, khi controller ngắt kết nối và khi người chơi chuyển qua chuột. Không suy ra focus có thể thấy chỉ vì phím điều hướng vẫn chạy.

### 10.2. Đồng hồ, âm thanh và trạng thái cảnh

Dùng một đối tượng game dễ quan sát và một đồng hồ nhiệm vụ debug. Trong solo, kiểm tra cả hai không tiến khi menu mở, không chạy bù khi đóng. Kiểm tra loại âm thanh nào cần dừng/tiếp tục theo thiết kế, không giả định mọi âm thanh phải giống mô phỏng.

Trong shared, hiển thị đúng trạng thái phiên vẫn chạy; kiểm tra bộ nhận snapshot và tác vụ mạng có còn hoạt động theo hợp đồng. Phần này cần hạ tầng thật, không được ghi PASS chỉ vì nhánh shared của mã đơn vị qua.

### 10.3. Văn bản và tùy chọn tiếp cận

Dùng tiếng Việt thật, không chỉ chuỗi “Lorem ipsum”. Thử cỡ chữ 100%, 150%, 200% của sản phẩm trên cửa sổ hẹp. Kiểm tra dấu, xuống dòng, tên nút dài và đường Back/Hoàn nguyên không biến mất.

Mô hình dùng số phần trăm để kiểm tra miền giá trị, chưa triển khai layout. Chữ tăng 200% mà nút vẫn có chiều cao cố định có thể mất nội dung. Tương tự, đổi phụ đề bật/tắt trong bộ nhớ chưa chứng minh phụ đề đã xuất hiện đúng trong cảnh.

Thông báo lỗi lưu và countdown không chỉ dùng âm thanh hoặc màu. Nếu cần hỗ trợ sử dụng không nhìn màn hình, phải có và thử kênh phi thị giác thích hợp; thêm một biểu tượng không tự giải quyết trường hợp đó.

### 10.4. Tiêm lỗi thay vì chỉ thử đường thành công

Trong môi trường phát triển được kiểm soát, làm adapter trả lỗi lưu, từ chối hiển thị hoặc trả callback sau đổi scene. Quan sát:

- Nhãn có nói thật về việc đã/chưa lưu không.
- Có đường ở lại, sửa lại hoặc bỏ thay đổi không.
- Chế độ thử có được hoàn nguyên đúng mốc không.
- Focus có trôi xuống nền sau lỗi không.
- Callback cũ có làm cửa sổ mới đổi trạng thái không.

Dùng cơ chế tiêm lỗi của adapter thử, không làm hỏng dữ liệu cá nhân hay cấu hình máy người chơi để “kiểm tra”.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý và phép thử lại |
| --- | --- | --- |
| Menu mở rồi đóng tức thì | Giữ cùng action qua hai chủ nhận | Kiểm tra cạnh và release-to-rearm; giữ Menu qua hai frame |
| Hộp hỏi vừa hiện đã rời phiên | Accept cũ đi xuyên hoặc default sai | Giữ focus ở Ở lại; stamp theo tầng; giữ Accept khi mở |
| Robot vẫn di chuyển khi chỉnh slider | Controller polling bỏ qua quyền input | Chặn ở cổng lệnh gameplay, không chỉ propagation GUI |
| UI đứng luôn cùng cảnh | UI nằm trong process mode bị pause | Tách chính sách cập nhật UI; thử Back khi mô phỏng đã ngừng |
| Đóng menu làm đoạn giới thiệu chạy sớm | Một bool bị nhiều chủ ghi | Dùng quyền sở hữu có ID; giữ hai lease rồi đóng menu |
| Tiếp tục tạo bước nhảy thời gian | Cộng lại delta của khoảng nghỉ | Tách đồng hồ; kiểm tra 100 + nghỉ 5.000 + 16 cho 116 |
| Back âm thầm lưu slider | Draft là tham chiếu store hoặc handler dùng sai | Sao chép và tách commit; kiểm tra revision chưa đổi khi kéo |
| Hiện Đã lưu dù backend lỗi | Gắn thành công vào click thay vì kết quả | Báo theo hợp đồng adapter, giữ draft và ở lại |
| Mất bản cấu hình mới từ nguồn khác | Không kiểm revision | Từ chối xung đột; thử ghi ngoài rồi áp dụng draft cũ |
| Hủy lại về cấu hình quá cũ | Lấy base thay vì snapshot store hợp lệ mới | Quy định rõ reload/discard; thử xung đột rồi bỏ |
| Giữ fullscreen xong không thể Hủy | Nhầm giữ preview với lưu | Tách draft và store; Giữ rồi Back/Bỏ phải hoàn nguyên |
| Đếm ngược hiển thị không hết | Timer dùng đồng hồ mô phỏng | Dùng mốc không pause; thử khi solo đang dừng |
| Giữ ở deadline có kết quả lúc được lúc không | Hai callback tranh thứ tự | Hết hạn trước input, quy định khoảng nửa mở |
| Focus biến mất khi đóng câu hỏi | Đích cũ ẩn/xóa hoặc view chưa sẵn sàng | Kiểm tra control thật, đặt dự phòng sau dựng view |
| Scene mới bị callback cũ đổi | Không kiểm scene/operation identity | Hủy liên kết view cũ và đối soát tác vụ bằng ID |
| Mở shared menu nhưng tưởng cả phiên dừng | Nhãn và quyền mô phỏng không khớp | Hiển thị rõ local overlay, thử với phiên thật |

Đừng sửa bằng một độ trễ cố định như “đợi 0,2 giây rồi cho Accept”. Nó có thể che lỗi ở máy này và vẫn sai khi tốc độ khung hình, thiết bị hoặc nhu cầu thao tác đổi. Quyền sở hữu và cạnh input diễn tả nguyên nhân tốt hơn một khoảng ngủ tùy ý.

## 12. Bài thực hành

Mỗi bài bắt đầu bằng một store/model mới, trừ khi đề nói giữ cùng instance. Không mang revision hoặc đồng hồ từ bài khác sang.

### Bài 1 — Ai thật sự còn giữ dừng?

Tạo model solo. Thực hiện đúng thứ tự:

1. Tiến tới 80 ms.
2. Acquire một lease tên cutscene, rồi mở pause.
3. Tiến tới 2.080 ms.
4. Resume để đóng menu, chưa trả lease.
5. Trả lease, rồi tiến tới 2.100 ms.
6. Mất focus, tiến tới 3.100 ms.
7. Có focus lại, tiến tới 3.116 ms.

Ghi simMs, paused và canPlay ở sau bước 3, 4, 5, 6, 7. Sau đó làm cùng chuỗi trên model shared. Đầu ra là hai bảng, không chỉ câu “shared khác solo”.

### Bài 2 — Áp dụng thất bại, thử lại và Mặc định

Mở options mới. Đổi nhạc thành 20%, chữ thành 150%; cho lần ghi kế tiếp thất bại. Áp dụng một lần rồi thử lại. Tiếp đó đổi nhạc thành 40% và bấm defaults.

Ghi store, runtime, dirty và revision sau từng lần áp dụng và sau defaults. Cuối cùng Back, Stay, Back, Discard. Kết quả cuối cùng của runtime và focus là gì? Giải thích vì sao Mặc định không nhất thiết làm draft sạch.

### Bài 3 — Đúng một mili giây

Mỗi dòng là một model solo mới, đã tiến tới 250 ms rồi mở options và thử fullscreen thành công:

- A: tiến tới 10.249 ms, bấm Keep bằng stamp của tầng thử.
- B: tiến tới 10.250 ms, bấm Keep bằng stamp đó.
- C: tiến tới 10.251 ms, bấm Keep bằng stamp đó.
- D: gọi advanceTo(251), mất focus, sau đó có focus, bấm Keep bằng stamp trước mất focus.

Với từng ca, ghi kết quả Keep, top, runtime.display, dirty và simMs. Ở A, tiếp tục Back rồi Discard: cuối cùng display nào còn lại và revision bao nhiêu?

### Bài 4 — Draft gặp cấu hình mới

Mở options ở revision 1. Đổi nhạc thành 30%. Một nguồn được phép ghi trực tiếp qua store bản mặc định nhưng chữ 175%, expected revision 1.

Áp dụng draft trong UI; ghi lý do, revision và cả hai bộ giá trị. Chọn Back/Discard, mở options lại, sửa nhạc 30% và áp dụng. Đầu ra cuối phải có nhạc 30%, chữ bao nhiêu và revision bao nhiêu? Không được “sửa bài” bằng cách bỏ kiểm revision.

### Bài 5 — Một lần giữ Accept qua hai ngữ cảnh

Dùng EdgeGate mới. Mỗi dòng gọi sample theo thứ tự:

| Lần | Danh sách down | Owner |
| --- | --- | --- |
| 1 | rỗng | game |
| 2 | accept | game |
| 3 | accept | dialog |
| 4 | accept, back | dialog |
| 5 | back | dialog |
| 6 | rỗng | dialog |
| 7 | accept | dialog |
| 8 | accept | dialog |

Ghi mảng cạnh trả về từng lần. Sau đó chứng minh trên model: mở pause/quit, giữ stamp Q của hộp hỏi, Stay, rồi gửi quitNow với Q. Yêu cầu route vẫn chơi và quitCount vẫn 0. Nêu trách nhiệm còn thiếu nếu adapter ánh xạ mọi Accept thành quitNow.

### Bài 6 — Rời phiên và kiểm tra ngoài mô hình

Model mới: mở pause, mở quit, ghi stamp R. Chấp nhận quitNow bằng R rồi phát lại cùng lệnh bằng R. Tiếp theo lớp cảnh gọi newScene("playing"), phát lại R lần nữa.

Viết kiểm thử cho route, quitCount và việc lệnh cũ bị bỏ ở ba mốc. Sau đó lập phiếu kiểm tra bản dựng gồm ít nhất sáu hàng: UI còn xử lý khi pause, chỉ điều khiển top, input giữ, lưu lỗi, thử hiển thị hết hạn và chữ tiếng Việt phóng lớn. Mỗi hàng phải có dữ kiện, quan sát, tiêu chí đạt và giới hạn; không điền PASS cho phần bạn chưa chạy thật.

### Gợi ý tự đối chiếu

<details>
<summary>Mở kết quả và lập luận của sáu bài</summary>

**Bài 1.** Solo:

| Sau bước | simMs | paused | canPlay |
| --- | --- | --- | --- |
| 3 | 80 | true | false |
| 4 | 80 | true | false |
| 5 | 100 | false | true |
| 6 | 100 | true | false |
| 7 | 116 | false | true |

Ở bước 4 menu đã đóng nhưng cutscene còn giữ lease. Bước 6 không còn lease nhưng mất focus. Hai nguyên nhân khác nhau, không nên cùng giải bằng đặt bool về false.

Shared có simMs lần lượt 2.080, 2.080, 2.100, 3.100, 3.116; paused luôn false theo định nghĩa của fixture. canPlay ở năm mốc vẫn false, false, true, false, true. Đây là đồng hồ số của ví dụ, không là kết quả một máy chủ mạng.

**Bài 2.** Sau lần áp dụng lỗi: store còn nhạc 70/chữ 100, revision 1; runtime nhạc 20/chữ 150; dirty true. Sau thử lại: store/runtime cùng 20/150, revision 2, dirty false. Sau sửa 40 rồi defaults: runtime 70/100, phụ đề true, display windowed; store vẫn 20/150 ở revision 2, nên dirty true.

Stay chỉ hủy câu hỏi, không bỏ draft. Back lần nữa rồi Discard đưa runtime về 20/150, top pause, focus options. Mặc định là so với cấu hình mặc định sản phẩm, còn “sạch” là so với base của lượt sửa; chúng không cùng khái niệm.

**Bài 3.** Deadline là 10.250 ms:

| Ca | Keep | Top sau lệnh | Display live | Dirty | simMs |
| --- | --- | --- | --- | --- | --- |
| A | true | options | fullscreen | true | 250 |
| B | false | options | windowed | false | 250 |
| C | false | options | windowed | false | 250 |
| D | false | options | windowed | false | 250 |

D cần gọi advanceTo(251) trước mất focus. Thời gian ở menu không cộng vào simMs. Ở A, Back mở unsaved; Discard trả windowed, revision vẫn 1 vì chưa Apply.

**Bài 4.** Ghi ngoài tạo revision 2, store nhạc 70/chữ 175. UI còn draft nhạc 30/chữ 100 dựa trên revision 1. Apply trả false với save-conflict, không ghi đè và không xóa draft. Discard lấy lại store 70/175. Mở lượt sửa mới rồi áp dụng nhạc 30 tạo revision 3, chữ vẫn 175. Không cần tự trộn xung đột vì người chơi đã chủ ý bỏ lượt cũ rồi sửa lại trên baseline mới.

**Bài 5.** Mảng cạnh theo tám lần là rỗng, [accept], rỗng, rỗng, rỗng, rỗng, [accept], rỗng. Chuyển owner ở lần 3 khóa gate cho tới khi thả hoàn toàn ở lần 6; việc back còn giữ ở lần 5 không tái kích hoạt.

Sau Stay, epoch đã đổi; quitNow với Q bị bỏ, route playing và quitCount 0. Gate không biết nhãn nút. Adapter phải ánh xạ Accept theo control focus hiện tại, chấp nhận sự kiện đúng top và không tự gọi lệnh nguy hiểm cho mọi Accept. Default stay chỉ có ích nếu ánh xạ đó được giữ.

**Bài 6.** Lần chấp nhận đầu đưa route main, quitCount 1. Phát lại R không đổi hai giá trị. Sau newScene("playing"), route playing, quitCount vẫn 1; R còn sai scene nên bị bỏ. Callback của scene cũ không được cấp stamp mới để “thử lại”.

Một phiếu mẫu có thể đặt điều kiện: solo đang ở menu, chỉ dùng controller, giữ Accept qua lúc hiện hộp thoại, giả backend save lỗi, thử fullscreen ở deadline, textPct 200 với nhãn Việt dài. Quan sát tương ứng là đồng hồ nhiệm vụ, focus thật, số yêu cầu rời phiên, nhãn lỗi/base còn bẩn, chế độ hiển thị quan sát được và đường Back không bị che. Mỗi hàng ghi build/thiết bị và “chưa thử” cho phần chưa chạy. Các assertion trong model không thay cho những quan sát này.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao scene trông đứng yên chưa chứng minh nhiệm vụ đã pause?
2. Khi shared overlay mở, thông điệp nào giúp người chơi không hiểu nhầm?
3. Vì sao chỉ chống key repeat mà không kiểm scene/epoch vẫn có lỗi?
4. Khác biệt giữa Giữ chế độ hiển thị và Áp dụng tùy chọn trong bài là gì?
5. Hủy sau xung đột nên lấy base cũ hay snapshot store mới, và vì sao?
6. Khi callback lưu cũ tới sau đổi scene, việc bỏ cập nhật view có tự hủy lần ghi không?
7. Vì sao timer unscaled vẫn cần được kiểm tra lại sau khi ứng dụng hoạt động trở lại?
8. Kết quả 6.566 checks có chứng minh focus dễ thấy và màn hình đã hoàn nguyên thật không?

Một câu trả lời tốt phải chỉ rõ chủ sở hữu, dữ liệu hay phép quan sát liên quan, không chỉ lặp lại tên một pattern.

<details>
<summary>Mở đáp án và giải thích tám câu tự kiểm tra</summary>

1. Ảnh đứng yên chỉ là một quan sát của renderer. Kiểm tra quyền chạy và dữ liệu mô phỏng như đồng hồ nhiệm vụ, tiến độ và vị trí; nếu chúng còn đổi thì pause chưa giữ đúng hợp đồng dù không có animation.
2. Nêu rõ “Menu đang mở; phiên chơi vẫn tiếp tục.” Lớp giao diện chỉ giữ quyền điều khiển cục bộ, không sở hữu đồng hồ hay quyết định tạm dừng của cả phiên; không hứa bảo vệ tiến độ chỉ vì menu đang hiện.
3. Chống repeat chỉ xử lý cạnh của nút đang giữ. Một cạnh đã xếp hàng có thể tới sau khi đổi tầng hoặc scene, nên còn cần kiểm scene/epoch; ngược lại adapter không được cấp stamp mới cho một nút cũ đang giữ để vượt gate.
4. Giữ chấp nhận chế độ hiển thị vào draft, chưa ghi store. Áp dụng mới đề nghị store chấp nhận toàn bộ draft với expected revision; vì thế Giữ rồi Bỏ thay đổi vẫn trở lại chế độ store đã chấp nhận trước lượt sửa.
5. Sau thao tác Bỏ có chủ ý, lấy snapshot store mới nhất. Base cũ chỉ giúp nhận biết lượt sửa bẩn, không có quyền ghi đè bản khác; fixture từ chối xung đột và yêu cầu mở lượt sửa mới thay vì tự trộn giá trị chưa được xem thử.
6. Không. Bỏ cập nhật một view hết hạn chỉ ngăn cửa sổ cũ đổi nội dung, không đảo ngược lần ghi có thể đã xảy ra. Coordinator sống lâu hơn view phải đối soát đúng operation/candidate và trạng thái đã ghi, thất bại hay chưa xác định.
7. Unscaled nghĩa là không nhân hệ số mô phỏng, không bảo đảm mã được gọi khi ứng dụng ngủ hay treo. Sau khi hoạt động lại, lấy thời gian mới, gọi advanceTo và xử lý hết hạn trước input; không chấp nhận Giữ muộn bằng đồng hồ cũ và không hứa phục hồi nếu tiến trình đã chết.
8. Không. Các checks xác nhận trạng thái số học và hợp đồng trong model, không có renderer, thiết bị hiển thị hay bộ lưu đĩa. Cần quan sát focus, chữ Việt, lỗi lưu, chuyển và hoàn nguyên hiển thị trên bản dựng đích; phần chưa chạy phải ghi “chưa thử”, không suy ra đạt tiếp cận hay ghi bền.

</details>

## 14. Checklist nghiệm thu

- [ ] Lập ma trận solo/shared chỉ rõ mô phỏng, UI, tác vụ lưu và âm thanh nào dừng hoặc tiếp tục; đo đúng đồng hồ ở cả hai nhánh.
- [ ] Dùng thiết bị chính đi hết từng nhánh Back, thấy đường thoát và focus quay về điều khiển còn dùng được.
- [ ] Mở modal rồi gửi lệnh vào tầng nền: model từ chối và bản dựng không để focus/click xuyên qua.
- [ ] Giữ Menu hoặc Accept qua lúc đổi tầng: không mở rồi đóng ngay và không tự xác nhận rời phiên; thả nút mới tái kích hoạt.
- [ ] Kéo nhạc/chữ để preview, kiểm tra store chưa đổi; nhãn đang thử, đã áp dụng và chưa lưu không đánh đồng.
- [ ] Tiêm lỗi lưu và xung đột revision: base không tiến, draft còn bẩn và thông báo không nói đã lưu thành công.
- [ ] Bấm Mặc định chỉ đổi đúng nhóm công bố, không tự ghi store hoặc âm thầm đổi display/đường nhập cần để thoát menu.
- [ ] Thử Giữ ở trước, tại và sau deadline: chỉ trước deadline được chấp nhận; timeout xử lý trước input bằng đồng hồ không pause.
- [ ] Thử mất focus, thiết bị ngắt và đổi scene: có fallback rõ ràng, stamp/callback cũ không đổi tầng mới.
- [ ] Giữ hai lease bên ngoài rồi đóng menu: mô phỏng chỉ tiếp tục sau khi mọi chủ hợp lệ trả quyền và cửa sổ có focus.
- [ ] Trên build đích, kiểm tra chữ Việt thật ở 100/150/200%, cửa sổ hẹp, focus nhìn thấy và đường Back/Hoàn nguyên không bị che; ghi “chưa thử” nếu chưa chạy.
- [ ] Báo cáo tách checks của model khỏi engine, ghi bền, hiển thị, âm thanh và thử người dùng; không ghi đạt cho tác động ngoài chưa được quan sát.

Menu tốt cho người chơi cảm giác có thể dừng, thử và đổi ý mà không bị bất ngờ. Để đạt điều đó, điều quan trọng không phải số nút hay hiệu ứng chuyển cảnh mà là giữ đúng các ranh giới: thời gian, quyền nhận đầu vào, bản nháp, bản được chấp nhận và tác động bên ngoài.

## 15. Tài liệu tham khảo

Các nguồn sau đã được mở để kiểm tra khi soạn bài. Chọn đúng phiên bản engine/nền tảng của dự án. Tên Vườn Nhỏ, giá trị mặc định, deadline 10.000 ms, model và bộ kiểm thử là dữ kiện tự xây dựng của bài, không phải ví dụ hay bảo đảm từ các tài liệu nguồn.

1. [Godot 4.5 — Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html): pause, process mode và lưu ý về tín hiệu.
2. [Godot 4.5 — Control](https://docs.godotengine.org/en/4.5/classes/class_control.html): GUI input, chấp nhận sự kiện và focus.
3. [Godot 4.5 — Input](https://docs.godotengine.org/en/4.5/classes/class_input.html): trạng thái input toàn cục và khác biệt với propagation.
4. [Godot 4.5 — ConfigFile](https://docs.godotengine.org/en/4.5/classes/class_configfile.html): dữ liệu trong bộ nhớ, save/load và kết quả thao tác.
5. [Xbox — XAG 113: UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling): focus nhìn thấy và hành vi trong hộp thoại.
6. [Xbox — XAG 116: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits): thời gian đủ dùng cho tương tác giao diện và các lựa chọn điều chỉnh.
