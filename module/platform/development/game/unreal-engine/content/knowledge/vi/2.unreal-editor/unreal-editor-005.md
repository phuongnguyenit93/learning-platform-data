# Tổ chức bố cục Editor, phím tắt và thiết lập cá nhân

> **Trọng tâm bài học:** Tổ chức bố cục, phím tắt và preference theo tác vụ có thể kiểm chứng, không sao chép hồ sơ cá nhân như một chuẩn bắt buộc cho cả nhóm. **Nguyên tắc cốt lõi:** ghi mốc trước khi đổi, chỉ thay một yếu tố mỗi lượt, rồi đọc lại giá trị và thực hiện lại tác vụ để chứng minh khôi phục; lưu nội dung dự án không thay cho quản lý layout hoặc bộ phím.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Bố trí công cụ theo một chuỗi công việc thay vì chép ảnh giao diện.
- Phân biệt lưu nội dung dự án, lưu layout và lưu bộ phím.
- Tìm một lệnh theo tên và đọc ngữ cảnh trước khi đổi binding.
- Kiểm tra vì sao cùng phím nhưng vùng nhận input khác có thể cho kết quả khác.
- Thử một preference, ghi giá trị gốc và trả lại đúng phần đã đổi.
- Bàn giao một quy trình vẫn dùng được khi đồng đội không nhập hồ sơ cá nhân.

Một bố cục tốt giúp bạn nhìn đúng dữ liệu khi cần. Nó không nhất thiết có nhiều panel, nhiều màn hình hoặc nhiều phím tắt. Với người đang dựng màn chơi, việc nhìn đồng thời Viewport, Outliner và Details có thể hữu ích hơn mở tất cả công cụ. Khi kiểm tra asset, nhu cầu lại khác.

Bài này xây dựng một không gian làm việc có thể giải thích, kiểm tra và khôi phục. Sản phẩm cuối là hai bố cục theo công việc, một quyết định về phím tắt có kiểm soát và một phiếu thử thiết lập cá nhân. Không thay gameplay, cấu hình đóng gói hoặc chính sách chung của nhóm chỉ để làm giao diện thuận mắt hơn.

Tên menu dùng tiếng Anh để dễ tra cứu. Vị trí, nhãn và khả năng xuất/nhập có thể khác giữa phiên bản, hệ điều hành và loại editor. Khi không thấy một mục, xác định đúng phiên bản và cửa sổ trước; không tự xóa thư mục cấu hình để ép giao diện về mặc định.

Các dữ kiện và báo cáo dưới đây là bài thực hành mẫu. Không có khẳng định đã chạy Unreal Editor hoặc đo hiệu quả của bố cục trên máy người học.

## 1. Bối cảnh và chuẩn bị

Dùng một dự án thực hành UE5 và một level riêng đã lưu. Không thử trên dự án sản xuất đang có thay đổi chưa xác định. Chuẩn bị chuột, bàn phím và một nơi lưu ảnh/phiếu thực hành ngoài vùng asset game.

Trong level thử, cần hai khối Cube để chọn và quan sát. Đổi nhãn thành Workspace_A và Workspace_B, đặt tách nhau đủ để nhìn rõ. Không cần vật liệu đặc biệt. Nếu đã có hai Actor thích hợp, dùng chúng và ghi nhãn thật vào phiếu, không tạo thêm đối tượng vô ích.

Nếu máy dùng chung hoặc phiên từ xa thuộc người khác, xác nhận được phép đổi thiết lập phiên đó. Bài không yêu cầu nhập bộ phím cá nhân vào môi trường đang do người khác sử dụng.

## 2. Tách loại thay đổi trước khi bắt đầu

Hỏi: “Tôi đang đổi cách làm việc, hay đang đổi sản phẩm?”

| Loại | Ví dụ | Bằng chứng cần giữ |
| --- | --- | --- |
| Bố cục | Đưa Outliner lên trên Details | Ảnh, tên layout, khả năng nạp lại |
| Phím và hành vi Editor | Thêm binding phụ; thử hover highlight | Tên lệnh/setting, giá trị gốc, phạm vi |
| Nội dung | Di chuyển Actor, sửa material, đổi graph | Asset/level nào đổi, cách lưu và đối chiếu |
| Cấu hình dự án hoặc trò chơi | Đổi map chạy, input người chơi, nền tảng | Quy tắc nhóm và ảnh hưởng tới bản chạy |

Đổi vị trí panel không thay cho lưu level. Lưu level cũng không tạo ra một bản xuất keybindings.

**Editor Preferences** là nơi điều chỉnh hành vi làm việc như điều khiển, Viewport và tự lưu; mở từ **Edit > Editor Preferences**. Đọc tên nhóm và tooltip của đúng mục, không suy phạm vi chỉ từ cảm giác “đây là tùy chỉnh cá nhân”. [Editor Preferences](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-preferences?application_version=5.6)

**Edit > Project Settings** là cửa sổ khác, dùng cho cấu hình dự án và hệ thống liên quan. Không tìm ở đó để sửa phím của Level Editor. Một danh mục tên “Editor” trong cấu hình dự án cũng không tự bảo đảm mọi giá trị chỉ ảnh hưởng một người. [Project Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-settings-in-unreal-engine)

Unreal có nhiều nhóm cấu hình và nhiều lớp ghi đè. Các nhóm editor-only có cả layout, keybindings và user settings. Vị trí hiệu lực còn tùy loại setting, nền tảng và phiên bản; bài này không cung cấp một đường dẫn .ini duy nhất để chép đè mọi máy. [Configuration Files](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6)

Quy tắc thực hành: chỉ sửa một biến mỗi lần và có cách quay lại đã ghi trước. Chưa biết thay đổi có thuộc cấu hình chung hay không thì không đưa nó vào bộ “tối ưu cá nhân” để yêu cầu cả nhóm áp dụng.

## 3. Thiết kế bố cục bằng câu hỏi công việc

### 3.1. Chọn thứ phải nhìn cùng lúc

Khi căn một bệ trưng bày, bạn cần:

1. Nhìn hình học trong Viewport.
2. Xác nhận danh tính bằng Outliner.
3. Đọc giá trị và phạm vi selection trong Details.
4. Tìm asset nguồn khi thật sự cần.

Đây là chuỗi đề xuất cho bài học, không phải bố cục bắt buộc của engine.

```text
Chọn đúng Actor
    -> nhìn vị trí trong cảnh
    -> đọc giá trị
    -> chỉnh một thuộc tính
    -> đối chiếu kết quả
```

Các editor có thể có panel khác nhau. Dùng menu **Window** của cửa sổ phù hợp để tìm công cụ; Content Drawer là vùng duyệt nội dung tạm thời và có chức năng dock khi cần giữ mở. [Unreal Editor Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-interface?application_version=5.6)

### 3.2. Mẫu A: dựng và căn cảnh

| Vùng | Công cụ | Lý do |
| --- | --- | --- |
| Trung tâm, rộng nhất | Level Viewport | Quan sát và thao tác |
| Cột phải phía trên | Outliner | Chọn và xác nhận Actor |
| Cột phải phía dưới | Details | Đọc số mà không chuyển cửa sổ |
| Theo yêu cầu hoặc vùng dưới | Content Browser/Drawer | Tìm asset khi cần |

Không cố đo đúng một tỷ lệ pixel. Điều kiện hữu ích hơn: đọc được nhãn hai Actor, nhìn đủ các trường Transform và phân biệt hai khối trong Viewport.

Trên màn hình nhỏ, Content Drawer theo yêu cầu có thể phù hợp hơn một vùng dock lớn. Khi làm việc chủ yếu với asset, lựa chọn ngược lại có thể tốt hơn.

### 3.3. Mẫu B: rà soát nội dung

Tăng vùng trình duyệt nội dung để đọc tên và đường dẫn; giữ đường quay lại Outliner/Details. Dùng khi cần xác định tài nguyên trước khi quay về cảnh.

Hai bố cục không có nghĩa hai project khác nhau. Mục tiêu là giảm việc kéo cửa sổ trong một chuỗi thao tác cụ thể, không phải tạo thêm trạng thái khó nhớ.

### 3.4. Đóng panel không làm mất dữ liệu

Nếu đóng Details, Actor không vì vậy biến mất. Đóng trình duyệt nội dung cũng không xóa asset. Khi thiếu thông tin, kiểm tra panel, selection và trạng thái hiển thị trước.

Details trông “sai” có thể do chọn sai Actor, chọn Component thay vì Actor hoặc đang xem một Details bị khóa. Đọc phần đầu panel. Không lập tức reset toàn bộ hoặc tạo lại đối tượng.

## 4. Thay bố cục theo từng bước có thể quay lại

### 4.1. Ghi mốc trước khi kéo tab

Chụp ảnh toàn cửa sổ và ghi:

- Phiên bản UE.
- Hệ điều hành, số màn hình và scale hiển thị nếu biết.
- Level Editor hay asset editor đang hoạt động.
- Level đang mở.
- Panel bắt buộc cho công việc.
- Tên layout hiện tại nếu xác định được.
- Công việc chưa lưu cần xử lý trước lượt thử.

Nếu có bố cục cá nhân cần giữ, dùng chức năng lưu/xuất của bản cài trước. Ảnh và mô tả là bằng chứng tham khảo, không tự trở thành bản sao có thể nhập lại.

### 4.2. Kéo đúng tab

Thử trên một panel không chứa dữ liệu đang nhập dở:

1. Đọc tên tab.
2. Kéo tab tới vùng dự định.
3. Quan sát gợi ý dock trước khi thả.
4. Thả, kiểm tra nó còn thuộc đúng editor.
5. Điều chỉnh đường phân chia cho đủ chỗ đọc.
6. Chọn Workspace_A, kiểm tra Details.
7. Chọn Workspace_B, xác nhận Details theo selection.
8. Nếu bất tiện hơn, trả panel về vị trí trước.

Nếu lần kéo đầu khác dự định, dừng ở đó để hiểu cơ chế dock. Không kéo tiếp năm panel rồi mới tìm xem sai từ đâu.

### 4.3. Lưu layout theo tên công việc

Trong **Window**, tìm nhóm quản lý layout của editor hiện tại. Có các chức năng lưu, nạp và có thể xuất/nhập; tên và khả năng hiện diện phải đọc trên đúng bản cài. Tài liệu layout cũ mô tả các khái niệm này, không phải cam kết ảnh menu trùng mọi bản UE5. [Layout Customization, UE 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/layout-customization?application_version=4.27)

Nếu bản cài có **Window > Save Layout > Save Layout As**, lưu mẫu A thành **LP_Level_Blockout**. Tên này do bài học đặt. Không ghi đè bố cục đã tồn tại của người khác.

Đổi sang mẫu B và lưu **LP_Content_Review**. Ghi đường dẫn menu thật vào phiếu nếu khác ví dụ. Nếu chức năng quản lý layout bị tắt, kiểm tra tùy chọn quản lý layout trong Preferences của bản cài; không tự sửa tệp để ép hiện menu.

Nếu chưa xác định được chức năng, ghi BLOCKED cho bước lưu tên. Có thể tiếp tục thiết kế và kiểm tra thủ công, nhưng không báo đã tạo layout lưu được.

### 4.4. Kiểm tra nạp lại

Thu hẹp riêng cột Details, rồi nạp lại bố cục A đã lưu. Kiểm tra:

- Outliner ở vùng dự kiến.
- Details đọc được số cần dùng.
- Viewport còn vùng quan sát đủ lớn.
- Hai Actor vẫn chọn được.
- Không có cửa sổ quan trọng nằm ngoài màn hình hiện hữu.

Nạp lại B và thực hiện công việc tìm asset. Bằng chứng là hai trạng thái dùng được, không phải mọi đường phân chia phải trùng tuyệt đối từng pixel trên máy khác.

## 5. Phím tắt: lệnh trước, tổ hợp phím sau

### 5.1. Viết hướng dẫn bằng ý định

Một hướng dẫn rõ nên nói:

> Chọn Actor rồi dùng lệnh tập trung Viewport vào selection; trong cấu hình mặc định của bài, phím là F.

Nếu chỉ nói “bấm F”, người dùng bộ phím khác hoặc đang nhập vào ô tìm kiếm sẽ khó phân biệt mình sai thao tác hay phím đã đổi. Epic liệt kê F cho việc tập trung vào selection trong Viewport. [Viewport Controls](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6)

### 5.2. Tìm đúng lệnh và ghi baseline

Mở **Edit > Editor Preferences > Keyboard Shortcuts**. Lệnh được nhóm theo chức năng, có tối đa hai binding. Khu vực này có xuất/nhập bộ phím dạng .ini. Khi nhập tổ hợp đã dùng, Editor cảnh báo; Override chuyển binding, không phải một nút “tiếp tục vô hại”. [Customizing Keyboard Shortcuts](https://dev.epicgames.com/documentation/en-us/unreal-engine/customizing-keyboard-shortcuts-in-unreal-engine?application_version=5.6)

Tìm lệnh tập trung Viewport vào selection bằng tên/nhóm trong bản cài. Tên có thể diễn đạt là Focus Selected hoặc tương đương; không chọn một mục của graph chỉ vì cũng có từ Focus.

| Mục cần ghi | Giá trị tại máy |
| --- | --- |
| Nhóm | Tên nhóm đúng trên UI |
| Lệnh | Tên đầy đủ |
| Tác dụng | Tập trung Viewport vào Actor chọn |
| Binding 1 gốc | Giá trị nhìn thấy, kể cả rỗng |
| Binding 2 gốc | Giá trị nhìn thấy, kể cả rỗng |
| Cách khôi phục | Trả riêng giá trị đã đổi hoặc bản xuất đã kiểm tra |
| Bản xuất gốc | Tệp do mình tạo, ngoài vùng asset |

Xuất bộ phím hiện tại nếu có thể và ghi vị trí. Bản xuất không phải lý do để thử ghi đè mọi thứ; nó là phương án dự phòng.

### 5.3. Thử một binding phụ, không lấy mất lệnh khác

Bài không buộc phải đổi phím. Nếu bộ hiện tại phù hợp, giữ nguyên và giải thích quyết định.

Nếu thử:

1. Giữ binding gốc làm đường dự phòng.
2. Chỉ dùng ô binding phụ thích hợp, nếu có.
3. Chọn tổ hợp thuận tay tại máy mình.
4. Đọc cảnh báo xung đột, nếu có thì hủy tổ hợp đó.
5. Không Override để “cho xong bài”.
6. Kết thúc nhập rồi kiểm tra bằng cùng selection.
7. Nếu không tìm đúng lệnh hoặc không có tổ hợp phù hợp, ghi BLOCKED cho phép thử; vẫn dùng menu/binding gốc để làm việc.
8. Khi kết thúc, khôi phục đúng phần mình thử.

Không có tổ hợp mới nào được đảm bảo trống trên mọi máy. Hệ điều hành, công cụ từ xa và bộ phím cá nhân đều có thể tham gia.

### 5.4. Thử focus mà không trộn biến

Ca A:

- Thả RMB và kết thúc chế độ điều hướng trước khi thử lệnh focus; F khi đang giữ RMB có thể là điều khiển di chuyển camera, không phải cùng thao tác.
- Chọn Workspace_A trong Outliner.
- Đưa focus về Viewport.
- Thực hiện lệnh bằng binding đang kiểm tra.
- Quan sát camera, rồi đọc Transform Actor để chắc chắn không sửa nhầm.

Ca B:

- Đặt con trỏ trong ô tìm kiếm Outliner hoặc Content Browser.
- Thử nhập ký tự thông thường, quan sát ô text nhận input rồi xóa chuỗi thử.
- Trả focus về Viewport.
- Lặp lại ca A bằng cùng Actor và binding.

Không dùng ca B để tuyên bố mọi shortcut đều bị chặn trong mọi ô text. Mục tiêu là nhận ra báo cáo lỗi cần mô tả vùng nhận input, không chỉ “cùng máy, cùng project”.

## 6. Thử một preference và trả lại đúng giá trị gốc

### 6.1. Một thay đổi thật: hover highlight

Epic có tùy chọn **Highlight Objects Under Mouse Cursor** trong nhóm Viewport của Editor Preferences để hiển thị phản hồi khi rê chuột lên đối tượng. Đây là setting thử trong bài; nếu bản cài không có mục hoặc nhãn tương đương chưa xác định, ghi BLOCKED thay vì thay một setting khác một cách tùy tiện.

Không nhầm phản hồi hover với selection. Bài thử giữ Workspace_A được chọn và rê qua Workspace_B mà không bấm chuột.

Thực hiện:

1. Mở Editor Preferences, tìm đúng tên setting.
2. Ghi nguyên giá trị gốc G là bật hoặc tắt.
3. Chụp màn hình mục đó và đọc tooltip.
4. Trở về Viewport, chọn A.
5. Rê qua B, ghi phản hồi quan sát được và Actor vẫn đang chọn.
6. Đổi riêng tùy chọn sang trạng thái đối lập T.
7. Làm lại đúng thao tác, không click B.
8. Ghi kết quả, không quy mọi kiểu viền/overlay cho một setting này.
9. Trả setting về G, đọc lại trên UI.
10. Kiểm tra lại selection và Transform hai Actor.

Nếu tùy chọn yêu cầu khởi động lại trên bản cài, thực hiện đúng yêu cầu sau khi lưu việc cần giữ hoặc đánh dấu chưa đủ điều kiện. Không mặc định mọi setting đều áp dụng tức thì.

### 6.2. Phiếu thay đổi

```text
Mã: PREF-01
Setting: Highlight Objects Under Mouse Cursor
Nhóm/cửa sổ thực tế: _______________________
Giá trị gốc G: ____________________________
Giá trị thử T: ____________________________
Selection giữ cố định: Workspace_A
Thao tác: rê qua Workspace_B, không click
Quan sát ở G: _____________________________
Quan sát ở T: _____________________________
Actor chọn sau từng lượt: _________________
Giá trị đọc lại sau phục hồi: ______________
Kết quả: NOT RUN / PASS / FAIL / BLOCKED
```

Không có đáp án bắt buộc “nên bật” hoặc “nên tắt”. Một người có thể thích phản hồi hover; người khác thấy nó làm rối cảnh. Yêu cầu là hiểu thứ đang thay đổi và phục hồi được, không biến sở thích thành quy tắc engine.

### 6.3. Kích thước chữ và màn hình

Ghi chú phát hành UE 5.4 giới thiệu **Application Scale** ở mức Experimental trong nhóm Appearance của Editor Preferences để đổi kích thước giao diện. Nếu muốn tìm hiểu sau bài, ghi giá trị trước khi thử và đổi một bước nhỏ. Không có một scale tối ưu cho mọi DPI hoặc màn hình. [UE 5.4 Release Notes](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5.4-release-notes?application_version=5.4)

Trong lượt nghiệm thu này chỉ thử PREF-01. Không đồng thời đổi scale, độ nhạy, tốc độ camera và độ phân giải rồi kết luận riêng hover highlight giúp thao tác tốt hơn.

### 6.4. Những thứ không đổi để chữa bố cục

Bài không yêu cầu tắt AutoSave, source control hoặc cảnh báo. Đó là quyết định khác với sắp tab. Nếu chúng làm gián đoạn, ghi vấn đề và tìm hiểu phạm vi, không vô hiệu hóa cơ chế bảo vệ dữ liệu chỉ để có ảnh giao diện sạch.

Trên dự án nhóm, một thay đổi đi vào cấu hình chung phải theo quy trình của nhóm. Cá nhân thích ít popup không tự có quyền áp dụng cho mọi người.

## 7. Sản phẩm mẫu: hai chế độ cho một bàn làm việc

### 7.1. Đề bài và giới hạn

Bạn đang chuẩn bị màn trưng bày nhỏ. Trong một buổi làm việc, hai tác vụ lặp lại:

- **Tác vụ A:** chọn Actor, tập trung Viewport, đọc Transform.
- **Tác vụ B:** tìm asset mà Actor tham chiếu, đọc tên/đường dẫn rồi quay lại level.

Máy dùng một màn hình trong lượt nghiệm thu. Hai Actor thử là Workspace_A và Workspace_B. Không cài plugin, đổi GameMode, sửa input người chơi, đổi vật liệu hoặc dọn thư mục dự án.

Đầu ra:

1. Bố cục **LP_Level_Blockout** ưu tiên tác vụ A.
2. Bố cục **LP_Content_Review** ưu tiên tác vụ B.
3. Phiếu tên lệnh và binding trước/sau, kể cả quyết định giữ nguyên.
4. Phiếu PREF-01 có giá trị thử và readback phục hồi.
5. Báo cáo đủ bằng chứng làm lại hai tác vụ.

Nếu phiên bản không hỗ trợ lưu layout theo tên ở cửa sổ đang dùng, ghi ngoại lệ; hoàn thành phần kiểm tra thủ công được nhưng không nhận là đã có hai layout lưu được. Điểm quan trọng là không che điều chưa xác minh bằng một tên file.

### 7.2. Mốc thử ban đầu

| Mốc | Cần ghi |
| --- | --- |
| Dự án và level | Tên thật, level thực hành |
| Engine/môi trường | Phiên bản, hệ điều hành, số màn hình |
| Selection | Nhãn hai Actor và Transform ban đầu |
| Giao diện | Ảnh toàn cửa sổ, các panel đang có |
| Phím | Tên/nhóm lệnh, hai binding gốc |
| Preference | Giá trị G của PREF-01 |
| Bản xuất | Vị trí tệp xuất keybindings/layout nếu có |
| Việc chưa lưu | Đã xử lý hay ghi rõ trước thử |

Không cần chép toàn bộ cấu hình máy. Chỉ giữ thông tin giúp tái hiện và khôi phục phần bài thực sự tác động.

Giá trị Transform do bạn đọc từ UI, không dùng một bảng số tự đoán. Nếu hai Actor ban đầu khác hướng hoặc kích thước cũng được, miễn không đổi chúng giữa các phép thử workspace.

### 7.3. Quy trình kiểm soát thay đổi

```mermaid
flowchart TD
    A["Ghi môi trường và baseline"] --> B["Xác định tác vụ A và B"]
    B --> C["Sắp bố cục A rồi kiểm tra tác vụ A"]
    C --> D["Lưu tên riêng nếu hỗ trợ"]
    D --> E["Sắp bố cục B rồi kiểm tra tác vụ B"]
    E --> F["Nạp lại từng bố cục"]
    F --> G["Ghi binding và thử có kiểm soát"]
    G --> H["Thử một preference PREF-01"]
    H --> I["Khôi phục binding và preference"]
    I --> J["Đối chiếu dữ liệu và báo kết quả"]
    F --> K["Nếu thiếu công cụ: ghi ngoại lệ"]
    K --> J
```

Sơ đồ không yêu cầu đổi tất cả thiết lập. Ghi quyết định giữ nguyên binding là một kết quả hợp lệ. Nhưng “đã khôi phục” cần có readback giá trị thật, không chỉ ý định sẽ làm sau.

### 7.4. Làm tác vụ A trong bố cục A

1. Mở lại Outliner và Details nếu thiếu.
2. Sắp chúng theo mẫu A, chừa đủ Viewport.
3. Lưu LP_Level_Blockout bằng tên riêng nếu có chức năng.
4. Chọn Workspace_A trong Outliner.
5. Xác nhận phần đầu Details mô tả A, không phải Component khác hoặc một panel khóa.
6. Thực hiện lệnh tập trung selection trong Viewport.
7. Đọc Location, Rotation và Scale; chỉ ghi, không nhập.
8. Chọn B, lặp lại việc xác nhận và đọc.
9. Quay lại A, kiểm tra giá trị gốc vẫn giữ.
10. Chụp ảnh có selection, vùng số cần đọc và phần cảnh.

Nếu trường bị cắt, điều chỉnh đường phân chia trước. Không đổi kích thước khối hoặc camera Actor của trò chơi chỉ để ảnh đẹp hơn.

### 7.5. Làm tác vụ B trong bố cục B

1. Mở vùng duyệt nội dung đủ rộng để đọc tên.
2. Giữ Outliner/Details còn truy cập được.
3. Lưu LP_Content_Review theo tên riêng.
4. Chọn Actor A trong level.
5. Đọc tham chiếu mesh trong Details.
6. Dùng chức năng duyệt đến asset của bản cài để tới tài nguyên đó.
7. Ghi tên và đường dẫn.
8. Lặp lại với B.
9. Kết luận hai Actor dùng cùng hay khác mesh dựa trên tham chiếu thực, không dựa trên vị trí thumbnail.
10. Quay lại level, xác nhận đang chọn đúng Actor.

Không đổi tên, chuyển folder hay xóa asset trong phép thử. Đó là thao tác nội dung khác, có rủi ro và tiêu chí riêng.

Nếu chưa biết nút duyệt asset nào, đọc tooltip cạnh tham chiếu hoặc menu phù hợp. Không bấm nút thay asset chỉ vì biểu tượng ở gần.

### 7.6. Thử nạp lại bằng một sai khác nhỏ

Lần lượt:

- Thu hẹp Details, nạp lại A, làm lại tác vụ A.
- Chuyển B, làm lại tác vụ B.
- Đóng riêng một panel không có dữ liệu nhập dở, mở lại bằng menu.
- Đọc và khôi phục binding đã thử.
- Trả PREF-01 về G, đọc lại ô setting.
- Lưu công việc cần giữ, đóng/mở lại Editor một lần nếu được phép.
- Kiểm tra phiên mới còn đường truy cập hai bố cục.
- Đối chiếu Transform A/B với baseline.
- Nếu có theo dõi thay đổi tệp, xem có nội dung/cấu hình chung nào đổi ngoài ý muốn.

Không gây lỗi bằng tháo ổ đĩa, làm hỏng file layout hoặc xóa cấu hình. Sai khác thu hẹp panel đủ để kiểm tra khả năng nạp lại mà không tác động dữ liệu.

Nếu xuất hiện yêu cầu lưu package bất ngờ, đọc tên package. Đừng Save All để giấu việc chưa biết vì sao nó bị sửa. Xác định thay đổi rồi quyết định giữ/bỏ đúng phần đó.

### 7.7. Tiêu chí chấp nhận

| Mã | Điều kiện | Bằng chứng |
| --- | --- | --- |
| WS-01 | Có mốc đầu và phạm vi | Phiếu baseline |
| WS-02 | Tác vụ A làm được trong A | Selection và Transform đọc đúng |
| WS-03 | Tác vụ B làm được trong B | Tên/đường dẫn asset ghi lại |
| WS-04 | Nạp layout trả trạng thái dùng được | Ghi sai khác đã tạo và sau nạp |
| WS-05 | Binding thử không lấy mất lệnh khác | Hai binding trước/sau, cảnh báo nếu có |
| WS-06 | Hiểu ảnh hưởng của vùng nhận input | Hai ca cùng selection/binding |
| WS-07 | PREF-01 phục hồi đúng | G và readback sau thử |
| WS-08 | Scene không đổi ngoài phạm vi | Transform trước/sau |
| WS-09 | Có đường làm việc không cần nhập profile | Tên lệnh, menu, ảnh tham khảo |
| WS-10 | Kết quả báo đúng mức | PASS/FAIL/BLOCKED/NOT RUN có lý do |

Layout nạp được nhưng Details ở ngoài màn hình chưa đạt WS-02. File phím có tên nhưng chưa thử lại tác dụng chưa đủ bằng chứng WS-05.

### 7.8. Lý do chọn thiết kế

**Hai bố cục theo hai tác vụ:** A cần cảnh và số, B cần vùng nội dung. Đây là lý do chức năng, không phải thứ hạng bố cục “chuyên nghiệp”.

**Giữ binding gốc:** Tổ hợp mới có thể thuận một bàn phím nhưng vướng công cụ từ xa hoặc máy khác. Tên lệnh và đường menu là lối dự phòng.

**Chỉ thử một preference:** Khi có tác dụng ngoài dự định, biết chính xác biến để hoàn tác. Một gói tùy chỉnh lớn làm mất khả năng giải thích nguyên nhân.

**Không yêu cầu người nhận nhập profile:** Người nhận có thể dùng số màn hình, độ phân giải và nhu cầu khác. Thỏa thuận nên là tác vụ và bằng chứng, không phải mọi người phải dùng cùng một sở thích.

**Không dùng thời gian một lượt để kết luận hiệu quả:** Bố cục mới có thể chậm ở lần đầu vì chưa quen. Mục tiêu chính của bài là làm đúng và khôi phục được; nếu muốn đánh giá tốc độ, cần một phép so sánh riêng giữ cùng tác vụ và báo giới hạn.

### 7.9. Biên của ca thực hành

Nếu khởi động lại chưa được phép vì còn công việc khác, đánh dấu phần kiểm tra qua phiên mới NOT RUN. Những tiêu chí đã kiểm tra trong phiên hiện tại vẫn được ghi riêng; không suy sang persistence.

Nếu màn hình thứ hai đang chứa cửa sổ quan trọng, không tháo màn hình để cố nghiệm thu. Có thể ghi giới hạn và thực hiện lượt một màn hình sau khi có điều kiện.

Nếu lệnh tương ứng không tìm được trong Keyboard Shortcuts, dùng menu để hoàn thành tác vụ. Thử đổi phím được báo BLOCKED chứ không đổi nhầm một lệnh khác để có kết quả hình thức.

### 7.10. Bản ghi mẫu chưa chạy

```text
Bài thử: Workspace-Lab
UE / OS / màn hình: [điền thực tế]
Level: [điền tên thật]
A: LP_Level_Blockout
B: LP_Content_Review
Tác vụ A: chọn -> tập trung Viewport -> đọc Transform
Tác vụ B: đọc mesh reference -> duyệt asset -> ghi đường dẫn
Lệnh và nhóm: [điền tên quan sát]
Binding gốc: [ô 1] / [ô 2]
Quyết định: giữ nguyên / thử một binding phụ
PREF-01: G [___] -> T [___] -> phục hồi [___]
WS-01..WS-10: NOT RUN trước thực hành
Ngoại lệ: [điền lý do]
Tệp ngoài ý muốn: chưa kiểm / không có / cần xử lý
```

Khi đã chạy, thay từng trạng thái bằng kết quả thực tế và bằng chứng. Không đổi toàn bộ thành PASS chỉ vì hai layout đã được đặt tên.

### 7.11. Bộ bàn giao tham chiếu và cách đọc kết quả

Phiếu ở trên để điền dữ kiện khi thực hành. Dưới đây là **đặc tả đầu ra đã điền ở mức thiết kế**, không phải tệp cấu hình để import vào Unreal và không phải biên bản đã chạy. Người nhận có thể dùng nó để tự dựng không gian làm việc, kể cả khi không nhận bất kỳ profile cá nhân nào.

```json
{
  "spec_id": "WS-REF-01",
  "exercise": "Workspace-Lab",
  "scope": "Level Editor, một màn hình, không sửa nội dung trò chơi",
  "actors": ["Workspace_A", "Workspace_B"],
  "layouts": [
    {
      "name": "LP_Level_Blockout",
      "task": "Chọn A rồi B, tập trung Viewport và đọc Location/Rotation/Scale",
      "required_tools": ["Level Viewport", "Outliner", "Details"]
    },
    {
      "name": "LP_Content_Review",
      "task": "Chọn A rồi B, đọc mesh reference, duyệt tới asset và ghi đường dẫn",
      "required_tools": ["Content Browser hoặc Content Drawer", "Outliner", "Details"]
    }
  ],
  "binding_decision": "Giữ nguyên binding gốc; không cần thêm phím để đạt tác vụ",
  "preference_test": "PREF-01: G -> T đối lập -> G; selection luôn là Workspace_A",
  "content_invariant": "Transform và mesh reference của từng Actor sau thử bằng baseline của chính Actor đó",
  "recovery_order": "Mở lại panel -> nạp layout riêng -> mặc định đúng editor; trả riêng ô setting đã đổi",
  "cross_session_check": "Chỉ chạy sau khi được phép đóng/mở lại Editor và đã xử lý việc chưa lưu",
  "evidence_required": ["baseline", "ảnh tác vụ A/B", "phiếu binding", "phiếu PREF-01", "kết quả WS-01 tới WS-10"],
  "execution_status": "NOT RUN"
}
```

Không nhập manifest này vào Preferences. Các tên layout và mã phiếu là quy ước của bài, không phải cú pháp cấu hình do engine định nghĩa. Giữ binding gốc là một quyết định hoàn chỉnh: vẫn cần ghi tên/nhóm lệnh và giá trị đang có, kiểm tra tác dụng rồi đối chiếu lại sau thử, chứ không tự ghi một tổ hợp “chắc là mặc định”.

Bộ bàn giao được kiểm bằng các quan hệ đầu-cuối sau. Cột kết quả là **điều kiện cần quan sát**, chưa phải lời xác nhận đã đạt:

| Đầu vào / Given | Thao tác / When | Kết quả yêu cầu / Then |
| --- | --- | --- |
| Đã ghi baseline A/B và đã tạo được layout A | Thu hẹp Details rồi nạp lại A | Chọn đúng từng Actor, đọc đủ ba nhóm Transform; dữ liệu vẫn bằng baseline |
| Đã tạo được layout B và xác định tham chiếu mesh | Thực hiện tác vụ B rồi quay về cảnh | Đường dẫn ghi từ tham chiếu thực, chọn lại đúng Actor; không đổi asset hoặc reference để làm báo cáo đẹp hơn |
| Đã ghi binding gốc, chưa chấp nhận xung đột | Dùng lệnh tập trung selection với focus ở Viewport | Camera đáp ứng đúng lệnh, Actor không đổi Transform; giữ đường phím/lệnh cũ |
| Đã ghi G, giữ selection A và chỉ rê B | Thử T rồi phục hồi G | Readback là G và selection vẫn A ở cả ba lượt; ghi phản hồi hover quan sát được, không suy từ màu selection |
| Bản cài không cho lưu tên layout hoặc chưa được khởi động lại | Tiếp tục phần tác vụ kiểm được trong phiên | Ghi riêng BLOCKED hoặc NOT RUN cho phần thiếu; không đánh dấu cả WS-01 tới WS-10 là PASS |

Một kết quả đầy đủ có thể là **tác vụ trong phiên đạt nhưng kiểm qua phiên mới chưa chạy**. Khi đó bàn giao ảnh/phiếu của phần đã chạy, giữ NOT RUN ở phần còn thiếu và ghi điều kiện cần để chạy tiếp. Không đổi điều chưa biết thành FAIL của engine, cũng không coi một số tiêu chí đạt là bằng chứng toàn bộ đã đạt.

## 8. Khôi phục theo phạm vi nhỏ nhất

### 8.1. Một panel biến mất

Kiểm tra đúng editor, tab cùng nhóm, vùng dock và cửa sổ nổi. Dùng menu của cửa sổ đó để mở lại panel.

Nếu chưa đủ, nạp layout đã lưu. Nạp bố cục mặc định của đúng editor là bước rộng hơn nhưng vẫn khác việc reset mọi preference. Không xóa asset hoặc tạo project mới để chữa một panel đóng.

### 8.2. Cửa sổ nằm ngoài màn hình

Sau khi đổi màn hình, một cửa sổ nổi có thể không nằm ở vị trí thuận tiện. Kiểm tra các cửa sổ ứng dụng bằng chức năng quản lý cửa sổ của hệ điều hành. Dùng bố cục phù hợp số màn hình hiện có hoặc nạp mặc định nếu menu truy cập được.

Ghi môi trường thay đổi trước khi kết luận engine hỏng. Không xóa nội dung game để chữa vị trí cửa sổ.

### 8.3. Một binding hoạt động khác

Đọc tên/nhóm lệnh, hai giá trị trước/sau, cửa sổ hoạt động, focus và selection. Trả riêng ô đã đổi rồi thử lại cùng điều kiện.

Nhập bộ phím gốc có thể tác động nhiều binding khác. Chỉ dùng khi hiểu phạm vi và không có thay đổi mới cần giữ kể từ lúc xuất. Với một ô đã ghi baseline, trả lại ô đó thường dễ kiểm soát hơn.

### 8.4. Không tìm thấy mục trong tài liệu

Ghi phiên bản, editor, ngôn ngữ UI và điều cần làm. Đối chiếu tài liệu phù hợp. Một menu của asset editor không chứng minh Level Editor có mọi mục cùng vị trí.

Chưa xác định được chức năng thì ghi BLOCKED cho bước đó và giữ phần đã xác minh. Không đặt tên menu tưởng tượng để báo cáo trông hoàn chỉnh.

### 8.5. Khi nào mới điều tra tệp cấu hình?

Sau khi cách khôi phục trong UI không giải quyết được, một người có trách nhiệm bảo trì có thể cần xác định đúng lớp cấu hình. Đó là một công việc riêng, bắt đầu bằng sao lưu, đường dẫn thật và phạm vi rõ ràng.

Bài này không yêu cầu sửa tay hoặc xóa hàng loạt Config, Saved hay hồ sơ người dùng. “Là file cấu hình” không có nghĩa có thể xóa mà không mất dữ liệu cần giữ.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện | Sai lầm | Hệ quả | Cách xử lý có giới hạn |
| --- | --- | --- | --- |
| Đóng Details rồi nghĩ Actor mất | Nhầm giao diện với dữ liệu | Tạo bản sao không cần thiết | Mở panel, chọn theo nhãn, đọc selection |
| Phím không chạy khi đang tìm kiếm | Bỏ qua focus | Đổi thêm nhiều binding không đúng nguyên nhân | Trả focus về Viewport, giữ cùng selection |
| Phím cũ mất sau đổi | Override không đọc | Đứt thao tác quen thuộc | Trả binding gốc, hủy tổ hợp xung đột |
| Layout nhiều panel nhưng không đọc được số | Ưu tiên số lượng công cụ | Nhầm trường/giá trị | Sắp theo tác vụ, bớt vùng ít dùng |
| Cửa sổ không thấy sau đổi màn hình | Giữ giả định hai màn hình | Công cụ nằm ngoài vùng hiện hữu | Kiểm tra cửa sổ/monitor, nạp bố cục phù hợp |
| Hover thay nhưng selection cũng đổi | Click trong phép thử | Không biết phản hồi nào do preference | Chọn A trước, chỉ rê B, không click |
| Profile người khác làm bất tiện | Xem sở thích là chuẩn | Ghi đè nhu cầu người nhận | Dùng ảnh và tên lệnh làm hướng dẫn |
| Có diff cấu hình chung bất ngờ | Chỉnh Project Settings cho việc cá nhân | Dự án nhóm đổi hành vi | Dừng, xác định tệp/giá trị, không commit gộp |
| Reset bằng xóa cả thư mục | Dùng biện pháp rộng cho lỗi nhỏ | Mất thiết lập và dấu vết | Khôi phục đúng panel, ô hoặc giá trị |
| Báo “nhanh hơn” từ một lượt | So hai tác vụ khác nhau | Không biết layout giúp gì | Giữ tác vụ, ghi dữ kiện và giới hạn |
| Lưu scene nhưng không giữ bộ phím | Nhầm loại lưu | Không có đường phục hồi khi đổi máy | Ghi riêng nội dung, layout, binding, preference |

Khi nhờ hỗ trợ, cung cấp lệnh, binding, focus, phiên bản và thay đổi vừa thực hiện. “Editor của tôi lạ” chưa đủ khoanh vùng.

## 10. Bài thực hành

### Bài 1. Phân loại yêu cầu

Phân loại sáu yêu cầu sau:

1. Đưa Details cạnh Viewport.
2. Đổi một binding phụ của lệnh tập trung selection.
3. Đổi map trò chơi mở khi chạy.
4. Sửa màu material dùng bởi nhiều Actor.
5. Tăng cỡ giao diện trên máy cá nhân.
6. Tạo hành động input của người chơi cho nút nhảy.

Với mỗi yêu cầu, ghi loại thay đổi, bằng chứng nên giữ và có thuộc lượt workspace này không.

### Bài 2. Một layout, hai môi trường

Minh dùng 1920 × 1080; Lan dùng 2560 × 1440. Minh không đọc đủ Transform trong bố cục Lan gửi. Cả hai chỉ cần chọn Actor và đọc ba nhóm giá trị, không sửa asset.

Đề xuất cách tạo lại không gian làm việc của Minh mà không nhập toàn bộ cấu hình Lan. Viết ba tiêu chí theo chức năng, không theo pixel. Giải thích vì sao nhập lại cùng file nhiều lần chưa chứng minh đã khắc phục.

### Bài 3. Cảnh báo xung đột

Khi thử binding phụ, Editor báo tổ hợp đã dùng. Bạn chưa biết lệnh cũ có cần cho việc khác không.

Viết tối đa sáu bước giữ nguyên khả năng làm việc. Phải nói rõ có bấm Override không và vì sao. Bài không bắt buộc tạo một phím mới bằng mọi giá.

### Bài 4. Chẩn đoán từ bản ghi thiếu

Báo cáo:

> Đổi phím xong bấm không chạy. Đã thử ba tổ hợp khác và reset layout.

Liệt kê ít nhất sáu dữ kiện cần ghi trước khi sửa thêm. Phân biệt phần thuộc binding với phần thuộc layout. Đề xuất một phép thử giữ nguyên selection để kiểm tra giả thuyết focus.

### Bài 5. Phép thử hover

Người thử chọn A ở baseline, rê qua B. Sau khi đổi PREF-01, họ bấm chọn B rồi kết luận “tùy chọn không tác dụng vì B vẫn sáng”.

Chỉ ra biến bị trộn. Viết lại phép thử ba lượt G, T, G sao cho selection giữ nguyên, ghi rõ điều quan sát và điều chưa thể kết luận.

### Bài 6. Bàn giao không áp đặt sở thích

Nhóm có người dùng một màn hình, hai màn hình và phiên từ xa. Bạn có một bộ layout/phím rất thích và muốn giúp người mới.

Viết bản bàn giao ngắn gồm tác vụ chung, tên lệnh, cách tự tạo bố cục và đường phục hồi. Nêu ít nhất hai điều không nên yêu cầu mọi người làm.

## 11. Đáp án gợi ý cho Bài thực hành

<details>
<summary>Đáp án Bài thực hành 1–6 — mở sau khi tự làm</summary>

Mỗi bài có thể có nhiều cách trình bày; đối chiếu phạm vi, bằng chứng và lý do, không chỉ kết luận.

### Bài 1

| Yêu cầu | Loại và phạm vi lượt workspace | Bằng chứng phù hợp và lý do |
| --- | --- | --- |
| 1 | Layout, trong phạm vi | Ảnh trước/sau và cách nạp lại; vị trí panel đổi nhưng Actor không cần đổi |
| 2 | Keybindings Editor, chỉ thử khi có baseline và không lấy mất phím khác | Tên/nhóm lệnh, hai binding, cảnh báo, tác dụng và readback phục hồi; một tổ hợp thuận tay chưa chứng minh không xung đột |
| 3 | Cấu hình chạy của dự án, ngoài phạm vi | Đúng setting/map và phạm vi ảnh hưởng được xác nhận theo quy trình nhóm; không sửa để chữa giao diện |
| 4 | Nội dung asset dùng chung, ngoài phạm vi | Asset/đường dẫn, nơi sử dụng, thay đổi màu và cách đối chiếu sau lưu; sửa nguồn có thể đổi nhiều Actor |
| 5 | Preference giao diện nếu đúng setting cá nhân | Giá trị trước/sau và độ đọc được trên máy đích; có thể khảo sát riêng, không thử cùng PREF-01 rồi quy kết hiệu quả cho một biến |
| 6 | Input gameplay, ngoài Keyboard Shortcuts của Editor | Cấu hình/mapping gameplay và hành vi nút nhảy trong lượt kiểm riêng; cùng bàn phím không làm hai hệ lệnh trở thành một |

Cùng dùng một bàn phím không làm input người chơi và lệnh Editor trở thành một hệ thống duy nhất.

### Bài 2

Dùng ảnh Lan làm gợi ý. Minh mở đúng panel, tự điều chỉnh vùng đọc, lưu tên riêng và làm lại tác vụ.

Ba tiêu chí có thể là: chọn đúng Actor bằng nhãn; đọc đủ Location/Rotation/Scale mà không nhập nhầm; phân biệt được hai đối tượng trong Viewport. Cùng file nhập có thể mang cùng giả định màn hình không phù hợp, nên cần kiểm tra trên môi trường đích.

### Bài 3

1. Hủy tổ hợp đang xung đột.
2. Ghi lệnh và binding gốc.
3. Giữ đường dùng menu hoặc phím gốc.
4. Làm tác vụ theo đường hiện có.
5. Nếu tiếp tục thử, chọn phương án khác sau kiểm tra.
6. Thử tác dụng rồi phục hồi phần đã đổi.

Không Override khi chưa biết hệ quả với lệnh cũ. Kết quả giữ nguyên có lý do vẫn là một quyết định hợp lệ.

### Bài 4

Cần phiên bản UE, loại editor, tên/nhóm lệnh, hai binding trước/sau, cảnh báo, cửa sổ hoạt động, vùng focus, selection và tác dụng thực tế. Nếu có phần mềm từ xa hoặc OS giữ tổ hợp, ghi bằng chứng liên quan.

Giữ cùng Actor và binding, thử ở Viewport rồi ở ô nhập, sau đó trả focus. Reset layout trước đó chưa nói gì chắc chắn về binding. Tên/nhóm lệnh, các ô binding và cảnh báo thuộc phần phím; vị trí panel, vùng dock và khả năng đọc trường thuộc layout. Vùng nhận input là điều kiện phép thử cần ghi riêng, không được suy từ hình bố cục.

### Bài 5

Click B đã thay selection, tạo nguồn phản hồi khác với hover. Không thể dùng kết quả đó để suy preference không tác dụng.

Ở cả G, T và G phục hồi, chọn A trước rồi chỉ rê B. Ghi phản hồi B khi hover, Actor đang chọn và giá trị setting. Nếu còn lớp hiển thị khác, ghi giới hạn, không gán mọi biểu hiện cho PREF-01.

### Bài 6

Bàn giao gồm hai tác vụ A/B, tên lệnh tập trung selection, danh sách panel cần có và cách kiểm tra/khôi phục. Ảnh là tham khảo, không phải yêu cầu khớp từng pixel.

Một bản bàn giao mẫu: “Tác vụ A dùng Outliner để chọn đúng Actor, Viewport để tập trung selection và Details để đọc Transform. Tác vụ B dùng Content Browser/Drawer để duyệt mesh reference và ghi đường dẫn. Tự bố trí các panel cho màn hình của bạn, ghi tên lệnh tập trung selection và binding đang có; có thể giữ nguyên phím. Nếu thiếu panel, mở lại từ Window của đúng editor; nếu một ô setting đã đổi gây bất tiện, trả đúng giá trị baseline rồi thử lại tác vụ.”

Không buộc nhập toàn bộ keybindings; không buộc dùng bố cục hai màn hình; không xóa cấu hình của người nhận; không Override lệnh họ đang cần chỉ để đồng nhất phím.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao Save All không thay cho bản xuất keybindings?
2. Có một vị trí .ini duy nhất đúng cho mọi preference và nền tảng không?
3. Khi nào bố cục đổi mà sản phẩm không cần đổi?
4. Vì sao hướng dẫn nên có tên lệnh bên cạnh phím?
5. Layout nạp được nhưng Details ngoài màn hình đã đủ đạt chưa?
6. Khi nào trả riêng ô binding tốt hơn nhập toàn bộ bản xuất cũ?
7. Trong phép thử hover, vì sao không bấm B?
8. Kết quả giữ nguyên binding gốc có thể là quyết định hợp lệ không?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–8</summary>

1. **Không thay thế được.** Save All lưu nội dung dự án cần lưu; xuất keybindings tạo hồ sơ của một loại thiết lập khác. Có một level đã lưu không chứng minh đã có tệp phím để nhập lại.
2. **Không có một vị trí duy nhất.** Phải xét đúng setting, nhóm/lớp cấu hình, nền tảng, phiên bản và phạm vi. Chép một tệp tìm thấy trên máy khác chưa chứng minh đó là nơi điều khiển giá trị đang có.
3. **Khi chỉ đổi cách bố trí công cụ.** Sắp Viewport, Outliner và Details để nhìn/đọc thuận hơn không cần sửa Actor, asset hoặc cấu hình chạy. Vẫn nên đối chiếu dữ liệu để phát hiện thao tác ngoài ý muốn.
4. **Tên lệnh giữ được ý định khi phím khác nhau.** Người dùng có thể đổi binding, dùng bàn phím khác hoặc đang focus sai vùng. Tên và ngữ cảnh giúp họ tìm đúng chức năng thay vì đoán từ một ký tự.
5. **Chưa đủ.** Cần chọn đúng Actor và đọc được trường cần dùng trên màn hình hiện tại. Việc nạp một layout thành công không tự bảo đảm cửa sổ nằm trong vùng nhìn thấy.
6. **Khi chỉ một ô đã đổi còn các binding khác có thay đổi mới cần giữ.** Trả riêng ô đó khôi phục đúng phạm vi thử; nhập cả bản xuất cũ có thể ghi đè những lựa chọn mới không liên quan.
7. **Để không trộn selection với hover.** Click B đổi Actor đang chọn và có thể tạo phản hồi hiển thị riêng. Giữ A rồi chỉ rê B mới so được G, T và G phục hồi với cùng điều kiện.
8. **Có.** Giữ nguyên là hợp lệ nếu binding đáp ứng tác vụ và tránh xung đột không cần thiết. Quyết định vẫn phải có tên lệnh, baseline và kiểm tra tác dụng; “không đổi” không có nghĩa bỏ qua bằng chứng.

</details>

## 13. Checklist nghiệm thu

- [ ] Ghi phiên bản UE, hệ điều hành, số màn hình và ảnh toàn cửa sổ trước thử.
- [ ] Phân loại từng thay đổi dự định thành layout, binding, preference, nội dung hoặc cấu hình dự án; loại nội dung/cấu hình chung ra khỏi lượt workspace.
- [ ] Lưu hai tên layout riêng nếu bản cài hỗ trợ; nếu không, ghi chức năng thiếu và trạng thái BLOCKED thay vì nhận đã lưu.
- [ ] Trong A, chọn từng Actor và đối chiếu Location/Rotation/Scale với baseline; không nhập lại số để che sai khác.
- [ ] Trong B, ghi mesh reference và đường dẫn thật của A/B rồi chọn lại đúng Actor khi quay về level.
- [ ] Tạo một sai khác nhỏ ở Details, nạp lại A/B và kiểm tra các vùng bắt buộc vẫn đọc được trên số màn hình hiện có.
- [ ] Ghi tên/nhóm lệnh và cả hai ô binding gốc, kể cả ô rỗng; đọc lại chúng sau phục hồi.
- [ ] Khi gặp cảnh báo tổ hợp đã dùng, hủy phép gán chưa đánh giá và xác nhận đường thao tác cũ vẫn hoạt động.
- [ ] Ghi hai ca focus ở Viewport và ô nhập với cùng selection; không quy kết lỗi chỉ từ việc “bấm cùng một phím”.
- [ ] PREF-01 có G, T và giá trị đọc lại bằng G sau phục hồi; nếu chưa khôi phục được, ghi phần còn lệch.
- [ ] Ở ba lượt hover, chọn A rồi chỉ rê B, ghi selection và phản hồi; không click B để tạo thêm biến.
- [ ] Đối chiếu Transform, mesh reference và thay đổi tệp liên quan; dừng để xác định mọi package/cấu hình chung bị sửa bất ngờ.
- [ ] Gắn PASS/FAIL/BLOCKED/NOT RUN với từng WS-01 tới WS-10 và bằng chứng; kiểm qua phiên mới chưa chạy phải giữ NOT RUN.
- [ ] Bàn giao tên công cụ/lệnh, chuỗi tác vụ và đường khôi phục để người nhận tự bố trí mà không phải nhập profile.
- [ ] Phục hồi đúng panel, ô binding hoặc preference đã đổi; không xóa hàng loạt Config/Saved để chữa một lỗi UI nhỏ.

Bộ thiết lập đáng giữ là bộ giải thích được và phục hồi được. Khi nâng phiên bản, đổi màn hình hoặc đổi công việc, chạy lại chuỗi kiểm tra ngắn thay vì mặc định hồ sơ cũ luôn phù hợp.

## Tài liệu tham khảo

- [Customizing Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/customizing-unreal-engine): các nhóm khả năng tùy chỉnh.
- [Unreal Editor Interface, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-interface?application_version=5.6): vùng giao diện và Content Drawer.
- [Customizing Keyboard Shortcuts, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/customizing-keyboard-shortcuts-in-unreal-engine?application_version=5.6): binding, cảnh báo và xuất/nhập.
- [Editor Preferences, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-preferences?application_version=5.6): tùy chọn điều khiển và phản hồi Viewport.
- [Viewport Controls, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6): điều hướng và tập trung selection.
- [Configuration Files, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6): nhóm và lớp cấu hình.
- [Project Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-settings-in-unreal-engine): phân biệt cấu hình dự án.
- [UE 5.4 Release Notes](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5.4-release-notes?application_version=5.4): Application Scale.
- [Layout Customization, UE 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/layout-customization?application_version=4.27): khái niệm dock/quản lý layout của UI cũ; không xem ảnh/menu cũ là cam kết cho mọi UE5.
