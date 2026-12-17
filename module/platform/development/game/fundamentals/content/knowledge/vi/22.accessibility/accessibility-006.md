# Tùy chọn rung, rung camera và hiệu ứng nhấp nháy

> **Trọng tâm bài học:** Thiết kế tùy chọn rung, chuyển động camera phụ và dấu nhấn hình ảnh theo từng kênh, có hiệu lực cả khi hiệu ứng cũ đang chờ hoặc còn hoạt động. **Nguyên tắc cốt lõi:** Hiệu ứng phụ có thể bị hủy hoặc bỏ qua, nhưng dữ kiện gameplay và đường phản hồi phù hợp phải còn; kiểm thử chính sách số không thay thế đánh giá đầu ra thực hay chứng nhận sức khỏe, khả năng tiếp cận.

## Mục tiêu học tập

- Phân biệt rung xúc giác, chuyển động camera phụ và thay đổi sáng tối; không dùng một thanh “giảm hiệu ứng” để che ba hợp đồng khác nhau.
- Giữ nguyên ý nghĩa của sự kiện khi bỏ một hoặc nhiều hiệu ứng phụ.
- Xác định rõ nguồn tùy chọn, giá trị mặc định và cách xử lý khi không biết khả năng của thiết bị.
- Hủy hiệu ứng đang chạy khi người chơi tắt nó, đổi cảnh, tạm dừng, mất tiêu điểm hoặc đổi tay cầm.
- Kiểm thử chính sách bằng số liệu mà không phát hiệu ứng thực.
- Phân biệt kiểm thử mã với đo đầu ra trên thiết bị, đánh giá nội dung hình ảnh và nghiên cứu có người tham gia.

Trong một trò chơi làm vườn, giỏ hạt vừa sẵn sàng có thể được báo bằng chữ, biểu tượng, âm thanh, rung tay cầm và chuyển động trang trí. Nhưng việc bật tất cả các kênh cùng lúc không tự động làm thông báo rõ hơn. Một kênh có thể không tồn tại trên thiết bị, bị người chơi tắt, hoặc che mất thông tin họ đang đọc.

Bài học này xây dựng **chính sách giảm hiệu ứng**, không xây dựng bộ tạo ánh sáng chớp hay một bài kiểm tra sức chịu đựng. Ví dụ chỉ tính các con số và nhãn trong bộ nhớ; không rung thiết bị, không chuyển động màn hình và không tạo hình ảnh nhấp nháy. Những giới hạn số trong ví dụ là quyết định của mô hình giảng dạy, không phải ngưỡng sức khỏe hay chứng nhận tiếp cận.

## 1. Bối cảnh, kiến thức đầu vào và phạm vi

Cần biết sự kiện gameplay đã xác nhận, thời gian đơn điệu, trạng thái giao diện và phép nội suy tuyến tính. Không cần có tay cầm hay engine để chạy chương trình Node.js trong bài.

Phạm vi bài là trò chơi có vòng lặp cập nhật, đồ họa, âm thanh và điều khiển đa nền tảng. Ta chỉ xử lý **trình bày**: một tùy chọn camera không được thay đổi điểm số; việc không có motor rung không được khiến nhiệm vụ mất dấu hiệu hoàn tất.

## 2. Ba kênh, ba câu hỏi khác nhau

### 2.1. Rung là đầu ra tùy chọn, không phải dữ kiện

Haptic feedback là phản hồi xúc giác, chẳng hạn motor của tay cầm. “Đã gửi lệnh rung” không đồng nghĩa thiết bị đã phát đúng cường độ, và càng không đồng nghĩa người chơi đã cảm nhận hay hiểu nó.

Một sự kiện “đã tưới cây” phải tồn tại trong trạng thái trò chơi trước khi được chuyển thành các gợi ý đầu ra. Nếu motor không hỗ trợ, adapter từ chối hoặc người chơi tắt rung, chữ “Cây đã được tưới” cùng trạng thái cây vẫn đúng.

XAG 110 của Xbox khuyến nghị có cách tắt và điều chỉnh cường độ rung, đồng thời không để rung là kênh duy nhất cho thông tin quan trọng. Đây là lý do thiết kế thêm kênh, không phải lý do buộc người chơi dùng rung. [XAG 110](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-110-haptic-feedback).

### 2.2. Camera điều khiển và camera trang trí không cùng quyền sở hữu

Hãy tách:

1. **Tư thế camera nền:** do điều khiển góc nhìn, giới hạn màn, trạng thái bám nhân vật hoặc chuyển cảnh thiết yếu xác định.
2. **Offset trang trí:** rung, nhún bước, nghiêng hoặc thay đổi FOV để nhấn mạnh một sự kiện.

Tắt offset trang trí không có nghĩa khóa chức năng nhìn. Ngược lại, một nút “tắt rung camera” mà vẫn để camera tự nhún vì một component khác tiếp tục ghi transform là tùy chọn không có hiệu lực.

Một cấu trúc khả thi là camera nền ghi vào node cha, hiệu ứng phụ dùng node con. Cuối mỗi frame, offset được lấy từ trạng thái hiện tại chứ không cộng dồn vào transform của frame trước. Khi bị tắt, offset trở về trung tính. Không sửa vị trí nhân vật để giả lập rung.

XAG 117 đề cập khả năng dừng nội dung chuyển động không cần thiết và tùy chọn cho các hành vi camera phụ. Trong bài, ta chỉ áp dụng phần liên quan: hiệu ứng phụ phải có đường vô hiệu hóa; không hứa rằng một cách cài đặt camera phù hợp với mọi người. [XAG 117](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-117-visual-distractions-motion).

### 2.3. Nhấp nháy không chỉ là một tham số tần số

Một hình ảnh có thể thay đổi sáng tối do sprite, hậu kỳ, video, phản xạ, overlay và nhiều hiệu ứng chồng lên nhau. Không thể suy ra đặc tính đầu ra cuối bằng việc đếm riêng callback `onFlash()`.

Vì vậy mô hình của bài **không cung cấp chế độ nhấp nháy**. Dấu xác nhận là nhãn và biểu tượng tĩnh. Cách này tránh việc biến bài học thành trình tạo kích thích; nó cũng cho phép kiểm tra dữ kiện mà không cần nhìn vào một hiệu ứng chuyển động.

Đối với sản phẩm thật, loại bỏ nội dung chớp chủ ý là một quyết định thiết kế hữu ích, nhưng không chứng minh toàn bộ trò chơi không có vấn đề từ tổ hợp nội dung khác. XAG 118 yêu cầu quan tâm cả nội dung hình ảnh không cố ý nhấp nháy và ưu tiên loại bỏ nội dung gây vấn đề hơn một màn cảnh báo. [XAG 118](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-118-photosensitivity).

## 3. Bắt đầu từ thông tin, rồi mới chọn biểu hiện

Xét ba loại dữ liệu:

| Lớp | Ví dụ | Nguồn đúng |
|---|---|---|
| Sự kiện đã xác nhận | Luống số 4 đã nhận nước | Mô phỏng có thẩm quyền |
| Trạng thái có thể đọc lại | Độ ẩm hiện là 65% | Snapshot hiện hành |
| Hiệu ứng nhất thời | Một gợi ý rung hoặc offset camera | Lớp trình bày có thể bỏ qua |

Một biểu tượng tròn đổi sang hình dấu kiểm và dòng chữ “Đã tưới luống số 4” có thể thay thế một chớp sáng trang trí. Màu chỉ bổ sung; trạng thái không biến mất khi dùng ảnh thang xám. Nếu sản phẩm cần truyền thông tin cho người không dùng được kênh thị giác, phải thiết kế và kiểm thử kênh thích hợp riêng, chẳng hạn lời đọc giao diện. Một nhãn nhìn thấy không tự trở thành phản hồi phi thị giác.

Thiết kế một bảng cue theo ý nghĩa thay vì để mỗi script tùy ý gọi thiết bị:

| Mã cue | Dữ kiện | Kênh cơ sở | Kênh thêm có thể tắt |
|---|---|---|---|
| `watered` | Lệnh tưới đã được xác nhận | Trạng thái luống + chữ | Rung ngắn, offset trang trí |
| `basket-ready` | Giỏ đã sẵn sàng nhận | Biểu tượng + nhãn | Âm báo và rung nếu được phép |
| `settings-saved` | Cấu hình đã lưu thành công | Chữ xác nhận lưu | Không cần phát rung thử |

Không gửi dữ kiện game vào hàm rung như tác dụng phụ của thay đổi slider. Kéo cường độ từ 50% về 0 phải chỉ thay chính sách. Nếu muốn có chức năng thử thiết bị, đó là thao tác riêng, không tự chạy khi mở trang, có mô tả và cách hủy ngay; ví dụ trong bài không triển khai chức năng đó.

### Một nghĩa, nhiều cách trình bày

“Giảm hiệu ứng” không được biến thành “giảm thông tin”:

- Bỏ camera shake nhưng giữ rõ đối tượng nào vừa hoàn tất.
- Bỏ rung nhưng không giảm thời gian để đọc lời nhắc.
- Bỏ chớp overlay nhưng vẫn có trạng thái lỗi hoặc kết quả bền vững.
- Không bắt người chơi bật âm thanh để bù cho việc tắt một kênh khác.
- Không lấy rung làm điều kiện để xác nhận người chơi đã đọc thông báo.

Nội dung trang trí được bỏ; thông tin quyết định cách chơi phải còn trong trạng thái hoặc một đường truy cập phù hợp.

## 4. Định nghĩa tùy chọn có thể giải thích và kiểm thử

### 4.1. Không gộp tất cả thành “chất lượng thấp”

Tùy chọn tiếp cận không phải preset đồ họa. Hạ chất lượng bóng đổ không nhất thiết bỏ camera shake; bật máy mạnh cũng không được tự bật lại hiệu ứng người chơi đã tắt.

Bộ tùy chọn tối thiểu trong mô hình:

| Trường | Giá trị | Ý nghĩa trong ví dụ |
|---|---|---|
| `haptics` | `false/true` | Có cho phép đề xuất đầu ra rung hay không |
| `strength` | Số hữu hạn từ 0 đến 1 | Hệ số nội bộ, không phải mức cảm nhận vật lý |
| `camera` | `system/off/reduced/full` | Chính sách cho ngân sách offset phụ |
| `emphasis` | `none/static` | Chữ thuần hoặc chữ có dấu nhấn tĩnh |
| `version` | `1` | Phiên bản schema, không phải revision cập nhật |

`none` không xóa nhãn cơ sở. Nó chỉ không thêm trang trí tĩnh. Không có giá trị `flash`: cấu hình chứa giá trị đó bị từ chối chứ không âm thầm chạy một nhánh chưa đánh giá.

Mặc định của bài là rung tắt, camera theo nguồn hệ thống và dấu nhấn tĩnh. Với trạng thái hệ thống chưa biết, camera phụ tắt. Khi hệ thống không yêu cầu giảm chuyển động, chế độ `system` vẫn chỉ chọn ngân sách giảm, không tự lên `full`. Đây là lựa chọn sản phẩm bảo thủ của ví dụ, không phải định nghĩa bắt buộc của hệ điều hành.

### 4.2. Giảm chuyển động không đồng nghĩa tắt rung

Một tín hiệu giảm chuyển động ở hệ điều hành nói về chuyển động của nội dung; không suy ra người chơi muốn motor tắt. Trong mô hình, tùy chọn camera và rung độc lập. Chuyển tùy chọn có thể hủy hiệu ứng nhất thời để tránh đuôi cũ, nhưng sự kiện tương lai vẫn dùng lựa chọn rung của chính người chơi.

Với Web, `prefers-reduced-motion` phân biệt `reduce` và `no-preference`. “Không có yêu cầu giảm” không phải lời mời tự bật mọi hiệu ứng. Giá trị chưa đọc được cũng không được coi như đồng ý. [Media Queries Level 5](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion).

Với engine native, không giả định rằng media query của trang chứa trò chơi tự điều khiển camera trong canvas hoặc export native. Cần một adapter chuyển giá trị đã quan sát vào service tùy chọn của trò chơi. Hướng dẫn SCR40 minh họa cách JavaScript dùng truy vấn giảm chuyển động cho animation Web, không tự áp dụng vào mọi engine. [W3C SCR40](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR40).

### 4.3. Hai tầng giới hạn

Tách **lựa chọn của người chơi** khỏi **giới hạn của nội dung**:

- Lựa chọn quyết định một kênh có được dùng hay không, và mức đề xuất.
- Giới hạn nội dung là rào ở authoring/runtime để không phát sinh giá trị ngoài hợp đồng của sản phẩm.
- Một tùy chọn `full` không được vượt rào nội dung.
- Một rào nội dung nhỏ không thay quyền tắt hoàn toàn.
- Không biến giá trị cường độ chuẩn hóa thành khẳng định “an toàn” hoặc “cảm nhận như nhau” giữa hai thiết bị.

Trong chương trình, `strength × 0.4`, ngân sách camera 2/6 pixel logic và độ dài slot 180 ms đều là con số mô phỏng. Chúng chỉ tạo bài toán có đáp án lặp lại được. Không sao chép chúng thành ngưỡng sức khỏe, cấu hình chuẩn cho camera thật hoặc tiêu chí xuất bản.

## 5. Nội dung nhấp nháy: tách chính sách sản phẩm khỏi kiểm tra đầu ra

### 5.1. Không dùng ngưỡng đơn giản để tự cấp chứng nhận

Một câu “ít hơn N lần một giây nên đạt” bỏ qua nhiều phần của phép đánh giá. WCAG 2.2 SC 2.3.1 là tiêu chí cho nội dung Web; tài liệu diễn giải phân biệt ngưỡng chớp chung, đỏ và phạm vi hình ảnh, đồng thời yêu cầu xét nội dung kết hợp. Không chuyển một con số rút gọn thành bảo đảm cho game native, HDR hay mọi khoảng cách nhìn. [W3C: Understanding SC 2.3.1](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html).

Bài này không cài detector chớp sáng. Một hàm xem metadata `flash:false` chỉ chứng minh nhánh chủ ý không được yêu cầu; nó không thấy hình ảnh composited cuối. Nội dung cần đánh giá còn gồm video, màn tải, nền menu, cảnh chuyển, vật liệu, sự thay đổi exposure và nhiều nguồn độc lập xuất hiện cùng lúc.

### 5.2. Đường làm việc không cần đưa người học vào hiệu ứng

Quy trình phát triển phù hợp với ví dụ:

1. Dùng chữ, khung hoặc biểu tượng tĩnh từ đầu.
2. Ghi lại các nguồn có thể gây biến thiên hình ảnh trong sổ nội dung.
3. Kiểm tra asset và capture đầu ra bằng quy trình chuyên môn, công cụ và tiêu chí áp dụng cho nền tảng.
4. Chặn bản build chưa có bằng chứng đánh giá cần thiết.
5. Không yêu cầu người tham gia chủ động nhìn nội dung đáng ngờ để “xem có chịu được không”.

Màn cảnh báo hoặc nút tắt nằm sau cảnh mở đầu không sửa được việc cảnh mở đầu đã phát trước đó. Tùy chọn phải có hiệu lực trước nội dung liên quan, kể cả menu đầu và video. Một overlay giảm hiệu ứng của gameplay không có quyền phủ nhận lỗi trong video nhúng.

Nếu cần mô tả quy trình thử với người chơi, chỉ dùng nội dung đã qua các bước đánh giá nội bộ thích hợp, mô tả rõ hoạt động, có quyền bỏ qua/dừng và không gây áp lực tiếp tục. Bài học không đưa ra chẩn đoán hoặc lời khuyên sức khỏe.

## 6. Vòng đời tùy chọn quan trọng hơn chiếc checkbox

### 6.1. Chuỗi dữ liệu

Một kiến trúc nhỏ có thể tách năm trạng thái:

`giá trị mặc định → cấu hình đã đọc → bản nháp menu → chính sách runtime → xác nhận lưu`.

Năm trạng thái không nhất thiết khác nhau về giá trị nhưng khác nhau về trách nhiệm. Người chơi vừa tắt rung thì runtime phải dừng rung trước; nếu lưu thất bại, hiển thị “đã áp dụng trong phiên, chưa lưu” thay vì bật lại bất ngờ.

Trong ví dụ mã, chỉ có bộ nhớ và chức năng parse cấu hình. Không có ghi đĩa hoặc cloud save. Revision dùng để từ chối cửa sổ chỉnh cũ; nó không chứng minh dữ liệu đã bền vững.

### 6.2. Quy tắc áp dụng

- **Tắt phải có hiệu lực ngay trong luồng đầu ra kế tiếp.** Không chờ cue tiếp theo mới kiểm tra checkbox.
- **Hủy lệnh đang chờ.** Callback được tạo trước khi tắt không được khởi động hiệu ứng sau đó.
- **Không phát bù.** Mở lại cửa sổ, reconnect hoặc resume không chơi lại cue đã bị bỏ.
- **Đổi thiết bị phải tạo vòng đời đầu ra mới.** Đừng giữ lệnh dựa trên ID motor cũ.
- **Reset về mặc định không được tự thử hiệu ứng.**
- **Menu có thể truy cập trước cảnh đầu.** Không yêu cầu hoàn thành một màn có hiệu ứng rồi mới được tắt.
- **Preset chỉ điền các trường liên quan.** Đổi đồ họa hoặc độ khó không sửa ngầm tùy chọn tiếp cận.
- **Không đồng bộ cảm giác giữa nhiều người.** Trong nhiều người chơi, tùy chọn đầu ra mang tính cá nhân; sự kiện game có thể chung nhưng rung/camera của mỗi người riêng.

### 6.3. Vì sao cần generation token?

Giả sử tại thời điểm 100, một cue tạo công việc bất đồng bộ. Tại 110, người chơi tắt rung. Tại 115, tác vụ nạp asset hoàn tất và gọi backend.

Nếu chỉ đọc giá trị đã chụp ở 100, backend vẫn có thể chạy. Generation token cho biết kế hoạch thuộc vòng đời nào. Đổi tùy chọn hoặc môi trường làm generation tăng; adapter so token với giá trị hiện tại trước khi gửi và khi xử lý callback.

Token không phải cơ chế bảo mật. Nó chỉ chống kết quả cũ trong nội bộ ứng dụng. Adapter vẫn phải dừng yêu cầu đã gửi xuống thiết bị; hủy callback không tự hủy motor vật lý.

## 7. Ví dụ hoàn chỉnh: phản hồi của nhà kính nhỏ

### 7.1. Đầu vào, đầu ra và giả định

Một robot tưới cây trong nhà kính. Gameplay phát hai cue không chứa hành vi bạo lực:

- `watered`: một luống đã được tưới.
- `basket-ready`: giỏ hạt đã sẵn sàng.

Mỗi cảnh có ID vòng đời riêng, mỗi sự kiện có sequence tăng dần trong cảnh. Thời gian tính bằng mili giây nguyên không âm trên một đồng hồ đơn điệu. Điểm số, trạng thái luống và nội dung nhãn bền vững do hệ thống khác quản lý.

Đầu ra của bài chỉ là kế hoạch:

- Biên độ rung chuẩn hóa đề xuất.
- Ngân sách offset camera bằng pixel logic.
- Loại nhãn tĩnh.
- Token cảnh/generation/revision/thiết bị và hạn dùng.

Chương trình không chứa renderer, oscillator, API rung hay shader chớp. `cameraBudgetPx` là trần cho adapter tương lai, không phải một quỹ đạo camera.

### 7.2. Các lựa chọn thiết kế

**Một slot thay vì cộng dồn.** Cue mới thay cue phụ cũ. Một nghìn sự kiện không tạo một nghìn timer hoặc tổng biên độ. Đây là chính sách cho trang trí, không phải hàng đợi thông báo quan trọng.

**Bao suy giảm đơn điệu.** Slot giảm tuyến tính từ 1 về 0 trong 180 ms. Không tạo waveform dao động trong bài.

**Cửa sổ mới 250 ms.** Cue quá cũ bị bỏ nhưng sequence vẫn được tiêu thụ. Con số là hạn trễ trang trí của bài, không phải thời gian phản ứng của người chơi.

**Không có catch-up sau tạm dừng.** Sự kiện bị bỏ khi ẩn/tạm dừng không được phát lại. Trạng thái game vẫn đọc từ snapshot.

**Token tại mọi ranh giới.** Đổi cấu hình, thiết bị, trạng thái cửa sổ hoặc cảnh làm kế hoạch cũ hết quyền dùng.

**Hỏng cấu hình trở về mặc định có thông báo.** Hàm `load` báo `recovered:true`; UI cần giải thích, không giả vờ tải thành công. Cấu hình không được hợp lệ từng mảnh bằng cách lờ trường lạ.

### 7.3. Luồng xử lý

```mermaid
flowchart TD
    A["Sự kiện gameplay đã xác nhận"] --> B["Kiểm tra schema và đồng hồ"]
    B -->|Không hợp lệ| C["Từ chối không đổi trạng thái"]
    B -->|Hợp lệ| D["Kiểm tra cảnh và sequence"]
    D -->|Cũ hoặc khác cảnh| E["Bỏ cue phụ"]
    D -->|Mới trong cảnh| F["Tiêu thụ sequence"]
    F --> G{"Đang hiện và không tạm dừng?"}
    G -->|Không| E
    G -->|Có| H{"Còn trong hạn mới?"}
    H -->|Không| E
    H -->|Có| I["Thay một slot có hạn"]
    J["Đổi tùy chọn hoặc vòng đời"] --> K["Xóa slot và tăng generation"]
    K --> L["Đầu ra trung tính"]
    I --> M["Giải chính sách từng kênh"]
    M --> N["Kế hoạch số và nhãn tĩnh"]
    N --> O["Adapter kiểm tra token trước khi dùng"]
```

Mũi tên “bỏ cue phụ” không xóa điểm hoặc trạng thái luống. Đó là ranh giới cần giữ khi tích hợp mô phỏng với đồ họa và âm thanh.

## 8. Ví dụ tự chứa: bộ chính sách không phát hiệu ứng

Lưu nội dung code sau thành một file JavaScript của bài thực hành rồi chạy bằng Node.js. Không cần package ngoài. Các lệnh cuối là kiểm thử; chúng chỉ in JSON. Tự chạy bằng Node không mở browser, không rung tay cầm và không tạo nội dung hình ảnh.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function check(value) { checks++; assert.ok(value); }
function equal(actual, expected) { checks++; assert.deepEqual(actual, expected); }
function throws(fn) { checks++; assert.throws(fn); }

const DEFAULTS = Object.freeze({
  version: 1,
  haptics: false,
  strength: 0.5,
  camera: "system",
  emphasis: "static"
});
const CAMERAS = new Set(["system", "off", "reduced", "full"]);
const KINDS = new Set(["watered", "basket-ready"]);
const SYSTEMS = new Set(["unknown", "reduce", "no-preference"]);

function exactKeys(o, keys) {
  return o !== null && typeof o === "object" && !Array.isArray(o) &&
    Object.keys(o).length === keys.length &&
    keys.every(k => Object.hasOwn(o, k));
}
function preferences(raw) {
  if (!exactKeys(raw, Object.keys(DEFAULTS)) ||
      raw.version !== 1 ||
      typeof raw.haptics !== "boolean" ||
      !Number.isFinite(raw.strength) ||
      raw.strength < 0 || raw.strength > 1 ||
      !CAMERAS.has(raw.camera) ||
      !["none", "static"].includes(raw.emphasis)) {
    throw new TypeError("Invalid preferences");
  }
  return Object.freeze({ ...raw });
}
function load(serialized) {
  try {
    if (typeof serialized !== "string" || serialized.length > 2048)
      throw new TypeError("Invalid saved value");
    return { value: preferences(JSON.parse(serialized)), recovered: false };
  } catch {
    return { value: DEFAULTS, recovered: true };
  }
}
function limits(p, system) {
  if (!SYSTEMS.has(system)) throw new TypeError("Invalid system value");
  let camera = p.camera;
  if (camera === "system")
    camera = system === "no-preference" ? "reduced" : "off";
  return Object.freeze({
    haptic: p.haptics ? p.strength * 0.4 : 0,
    cameraPx: ({ off: 0, reduced: 2, full: 6 })[camera],
    // Product decision: this example NEVER requests a flashing renderer.
    visual: p.emphasis === "static" ? "static-label" : "plain-label"
  });
}
function safeMs(n) {
  return Number.isSafeInteger(n) && n >= 0 &&
    n <= Number.MAX_SAFE_INTEGER - 1000;
}

class FeedbackPolicy {
  #prefs; #revision = 0; #generation = 0; #now = 0;
  #system; #scene; #sequence = 0; #active = null;
  #visible = true; #paused = false; #device = null;
  constructor(scene, p = DEFAULTS, system = "unknown") {
    if (typeof scene !== "string" || scene.length === 0 || scene.length > 64)
      throw new TypeError("Invalid scene");
    this.#prefs = preferences(p);
    limits(this.#prefs, system);
    this.#system = system;
    this.#scene = scene;
  }
  #advance(now) {
    if (!safeMs(now) || now < this.#now) throw new RangeError("Invalid clock");
    this.#now = now;
    if (this.#active && now >= this.#active.until) this.#active = null;
  }
  #clear() {
    this.#active = null;
    this.#generation++;
  }
  snapshot() {
    return Object.freeze({
      prefs: { ...this.#prefs }, revision: this.#revision,
      generation: this.#generation, scene: this.#scene,
      sequence: this.#sequence
    });
  }
  edit(raw, expectedRevision, now) {
    // Validate EVERYTHING before changing the clock or any live state.
    const next = preferences(raw);
    if (!Number.isSafeInteger(expectedRevision) || expectedRevision < 0)
      throw new TypeError("Invalid revision");
    if (!safeMs(now) || now < this.#now) throw new RangeError("Invalid clock");
    if (expectedRevision !== this.#revision) return false;
    this.#advance(now);
    this.#prefs = next;
    this.#revision++;
    this.#clear();
    return true;
  }
  system(value, now) {
    if (!SYSTEMS.has(value)) throw new TypeError("Invalid system value");
    this.#advance(now);
    if (value !== this.#system) {
      this.#system = value;
      this.#clear();
    }
  }
  environment({ visible, paused, device }, now) {
    if (typeof visible !== "boolean" || typeof paused !== "boolean" ||
        !(device === null ||
          (Number.isSafeInteger(device) && device >= 0 && device < 16)))
      throw new TypeError("Invalid environment");
    this.#advance(now);
    if (visible !== this.#visible || paused !== this.#paused ||
        device !== this.#device) this.#clear();
    this.#visible = visible;
    this.#paused = paused;
    this.#device = device;
  }
  scene(value, now) {
    if (typeof value !== "string" || value.length === 0 || value.length > 64)
      throw new TypeError("Invalid scene");
    this.#advance(now);
    if (value !== this.#scene) {
      this.#scene = value;
      this.#sequence = 0;
      this.#clear();
    }
  }
  receive(event, now) {
    if (!exactKeys(event, ["scene", "sequence", "kind", "at"]) ||
        typeof event.scene !== "string" ||
        !Number.isSafeInteger(event.sequence) || event.sequence < 1 ||
        !KINDS.has(event.kind) || !safeMs(event.at) ||
        !safeMs(now) || now < this.#now || event.at > now)
      throw new TypeError("Invalid event");
    this.#advance(now);
    if (event.scene !== this.#scene) return "wrong-scene";
    if (event.sequence <= this.#sequence) return "duplicate-or-old";
    // Cosmetic stream only: a newer sequence may supersede skipped effects.
    this.#sequence = event.sequence;
    if (!this.#visible || this.#paused) return "suppressed";
    if (now - event.at > 250) return "late";
    this.#generation++;
    // Replace, never sum, the one bounded effect slot.
    this.#active = Object.freeze({
      start: now, until: now + 180, kind: event.kind
    });
    return "accepted";
  }
  plan(now) {
    this.#advance(now);
    const cap = limits(this.#prefs, this.#system);
    const enabled = this.#visible && !this.#paused && this.#active !== null;
    const envelope = enabled
      ? Math.max(0, 1 - (now - this.#active.start) / 180) : 0;
    return Object.freeze({
      scene: this.#scene, generation: this.#generation,
      revision: this.#revision, device: this.#device,
      validUntil: enabled ? this.#active.until : now,
      haptic: this.#device === null ? 0 : cap.haptic * envelope,
      cameraBudgetPx: cap.cameraPx * envelope,
      visual: cap.visual,
      active: enabled
    });
  }
  usable(plan, now) {
    this.#advance(now);
    return plan.scene === this.#scene &&
      plan.generation === this.#generation &&
      plan.revision === this.#revision &&
      plan.device === this.#device &&
      now < plan.validUntil &&
      this.#visible && !this.#paused;
  }
}
const on = { ...DEFAULTS, haptics: true, strength: 0.5, camera: "full" };
const event = (sequence, at, scene = "garden-a") => ({
  scene, sequence, kind: "watered", at
});
function connected(p = on) {
  const m = new FeedbackPolicy("garden-a", p);
  m.environment({ visible: true, paused: false, device: 1 }, 0);
  return m;
}

const m = connected();
equal(m.receive(event(1, 100), 100), "accepted");
const first = m.plan(100);
equal([first.haptic, first.cameraBudgetPx, first.visual], [0.2, 6, "static-label"]);
const half = m.plan(190);
equal([half.haptic, half.cameraBudgetPx], [0.1, 3]);
equal(m.receive(event(1, 100), 190), "duplicate-or-old");
equal(m.plan(280).active, false);
equal(m.plan(280).haptic, 0);

const old = connected();
old.receive(event(1, 0), 0);
const token = old.plan(0);
equal(old.edit({ ...DEFAULTS }, 0, 10), true);
equal(old.usable(token, 11), false);
equal([old.plan(11).haptic, old.plan(11).cameraBudgetPx], [0, 0]);
equal(old.edit(on, 0, 12), false); // Old editor cannot overwrite revision 1.
equal(old.snapshot().prefs.haptics, false);

const hidden = connected();
hidden.environment({ visible: false, paused: false, device: 1 }, 0);
equal(hidden.receive(event(1, 0), 0), "suppressed");
hidden.environment({ visible: true, paused: false, device: 1 }, 100);
equal(hidden.plan(100).active, false);
equal(hidden.receive(event(1, 0), 100), "duplicate-or-old");
equal(hidden.receive(event(2, 100), 100), "accepted");
hidden.environment({ visible: true, paused: true, device: 1 }, 110);
equal(hidden.plan(110).active, false);
hidden.environment({ visible: true, paused: false, device: 1 }, 120);
equal(hidden.plan(120).active, false);

const dev = connected();
dev.receive(event(1, 0), 0);
const deviceToken = dev.plan(0);
dev.environment({ visible: true, paused: false, device: null }, 5);
equal(dev.usable(deviceToken, 5), false);
dev.environment({ visible: true, paused: false, device: 2 }, 10);
equal(dev.plan(10).haptic, 0);
dev.receive(event(2, 10), 10);
equal(dev.plan(10).device, 2);
dev.scene("garden-b", 20);
equal(dev.plan(20).active, false);
equal(dev.receive(event(3, 20), 20), "wrong-scene");
equal(dev.receive(event(1, 20, "garden-b"), 20), "accepted");

const clocks = connected();
equal(clocks.receive(event(1, 0), 250), "accepted");
equal(clocks.receive(event(2, 0), 251), "late");
equal(clocks.receive(event(2, 0), 251), "duplicate-or-old");
const clockSnapshot = clocks.snapshot();
throws(() => clocks.receive(event(3, 500), 252));
equal(clocks.snapshot(), clockSnapshot);
throws(() => clocks.plan(249));
throws(() => clocks.edit({ ...on, strength: NaN }, 0, 260));
equal(clocks.snapshot(), clockSnapshot);

const sys = connected({ ...on, camera: "system" });
equal(sys.plan(0).cameraBudgetPx, 0);
sys.system("no-preference", 0);
sys.receive(event(1, 0), 0);
equal(sys.plan(0).cameraBudgetPx, 2);
sys.system("reduce", 1);
equal(sys.plan(1).cameraBudgetPx, 0);
equal(sys.plan(1).haptic, 0); // Change cancelled whole transient slot.
sys.receive(event(2, 1), 1);
equal(sys.plan(1).haptic, 0.2); // Reduced motion != a haptic preference.
equal(sys.plan(1).cameraBudgetPx, 0);

for (const camera of CAMERAS) for (const system of SYSTEMS)
for (const haptics of [false, true]) for (const strength of [0, 0.25, 1]) {
  const p = preferences({ ...DEFAULTS, camera, haptics, strength });
  const a = new FeedbackPolicy("garden-a", p, system);
  a.environment({ visible: true, paused: false, device: 1 }, 0);
  a.receive(event(1, 0), 0);
  for (const t of [0, 1, 90, 179, 180, 500]) {
    const out = a.plan(t);
    check(Number.isFinite(out.haptic) && out.haptic >= 0 && out.haptic <= 0.4);
    check(out.cameraBudgetPx >= 0 && out.cameraBudgetPx <= 6);
    check(["plain-label", "static-label"].includes(out.visual));
    if (!haptics || strength === 0 || t >= 180) equal(out.haptic, 0);
    if (camera === "off" || t >= 180) equal(out.cameraBudgetPx, 0);
  }
}
const many = connected();
for (let i = 1; i <= 1000; i++) {
  equal(many.receive(event(i, i), i), "accepted");
  check(many.plan(i).haptic <= 0.4);
}
equal(many.plan(1180).active, false);

for (const invalid of ["{", "null", "[]", '{"version":2}', "x".repeat(2049)]) {
  const parsed = load(invalid);
  equal(parsed.recovered, true);
  equal(parsed.value, DEFAULTS);
}
equal(load(JSON.stringify(on)).recovered, false);
throws(() => preferences({ ...on, unknown: true }));
throws(() => preferences({ ...on, emphasis: "flash" }));
throws(() => connected().environment({ visible: true, paused: false, device: -1 }, 0));
console.log(JSON.stringify({
  checks,
  start: [first.haptic, first.cameraBudgetPx],
  halfway: [half.haptic, half.cameraBudgetPx],
  afterDisable: [old.plan(12).haptic, old.plan(12).cameraBudgetPx],
  flashesGenerated: 0
}, null, 2));

```

### Đọc kết quả

Chương trình in:

```json
{
  "checks": 3900,
  "start": [0.2, 6],
  "halfway": [0.1, 3],
  "afterDisable": [0, 0],
  "flashesGenerated": 0
}
```

Với strength 0,5 và haptics bật, trần rung của mô hình là 0,5 × 0,4 = 0,2. Sau 90 ms, bao còn một nửa: đề xuất rung 0,1 và ngân sách camera từ 6 còn 3. Tại đúng 180 ms kể từ khi nhận, slot hết hạn: khoảng hoạt động là nửa mở `[start, until)`.

`flashesGenerated:0` là mô tả hành vi chương trình không có renderer nhấp nháy, **không** là kết quả phân tích video hoặc kiểm tra toàn bộ game. Tương tự, 3.900 checks kiểm chứng các hợp đồng số đã viết, không đo đầu ra vật lý.

### Những chỗ nên đọc kỹ

1. `preferences()` tạo bản sao bất biến sau khi kiểm tra toàn bộ schema. Đầu vào không hợp lệ không làm nửa cấu hình được áp dụng.
2. `edit()` kiểm tra trước khi đổi đồng hồ; một form với revision cũ trả `false`.
3. `#clear()` xóa slot và tăng generation. Giá trị tăng không có nghĩa backend vật lý đã dừng.
4. `receive()` tiêu thụ sequence của cue mới ngay cả khi bị suppress hoặc late. Đây là stream trang trí cho phép mất cue, không phải log giao dịch game.
5. `plan()` trả đầu ra hiện tại, không sửa transform và không cộng thêm vị trí. Có thể gọi lại cùng thời điểm mà không tạo lệnh mới.
6. `usable()` dành cho token do chính instance vừa phát. Nó không xác thực một plan tùy ý đến từ mạng.
7. `environment()` hủy slot khi đổi thiết bị hoặc trạng thái. Kết nối lại chỉ tạo điều kiện cho sự kiện mới, không hồi sinh slot cũ.

ID cảnh phải thực sự thay đổi giữa các lần sống của một scene. Không tái sử dụng chuỗi `garden-a` cho một lần nạp mới còn callback cũ mà không có epoch bổ sung. Trong demo, bên gọi chịu trách nhiệm tạo ID vòng đời duy nhất. Sequence tăng trong từng vòng đời; với nhiều nguồn, hãy gom vào một dispatcher có thứ tự hoặc tách sequence theo nguồn, không trộn số đếm độc lập.

## 9. Nối vào engine mà không đánh tráo bằng chứng

### 9.1. Adapter đầu ra có trạng thái riêng

Bộ chính sách không nên biết motor cụ thể hay cấu trúc scene graph. Adapter giữ “đầu ra nào mình đang sở hữu” và thực hiện so sánh giữa kế hoạch cũ và mới:

- Kế hoạch mới bằng 0 hoặc hết hạn: dừng phần đầu ra thuộc service.
- Generation/revision/scene khác: hủy request còn chờ và dừng request đang sở hữu.
- Device khác: gửi stop cho thiết bị cũ khi có thể, không gửi start với ID cũ.
- Kế hoạch còn hợp lệ: cập nhật theo khả năng backend, không khởi động lại hiệu ứng vô hạn mỗi frame.

Không dùng `active:true` làm bằng chứng có lệnh rung: slot có thể còn tồn tại nhưng haptics tắt hoặc không có device. Cũng không dùng motor active để suy ngược lại trạng thái gameplay.

Đầu ra trung tính cần quy định chính xác theo kênh:

| Kênh | Trung tính logic | Công việc adapter |
|---|---|---|
| Rung | Đề xuất bằng 0 | Dừng haptic mình sở hữu theo API |
| Camera phụ | Offset bằng 0 | Xóa offset phụ, không reset camera nền |
| Nhãn trang trí | Chữ thuần hoặc dấu nhấn tĩnh | Không nhấp nháy để thu hút lại |
| Request chờ | Token hết hiệu lực | Bỏ callback, giải phóng tài nguyên |
| Thông tin bền vững | Vẫn còn trạng thái đã xác nhận | HUD tiếp tục đọc snapshot |

Dừng rung tốt nhất là một lệnh có chủ sở hữu. Nếu nhiều module trực tiếp dùng chung motor, một lệnh stop của tùy chọn có thể làm mất cue của module khác hoặc bị module khác ghi đè ngay. Cần một service điều phối chung trước khi hứa rằng nút tắt có hiệu lực toàn cục.

### 9.2. Ví dụ hợp đồng Godot, không phải đoạn chạy trong bài

Godot 4.5 có `Input.start_joy_vibration()` và `Input.stop_joy_vibration()`. Tài liệu của bản này cho cường độ hai motor trong khoảng 0–1 và thời lượng tính bằng giây; thời lượng 0 có nghĩa cố phát không giới hạn, **không** phải “không rung”. Tích hợp phải chuyển ms sang giây, truyền thời lượng hữu hạn và có đường dừng. Khả năng hỗ trợ khác theo phần cứng/nền tảng. [Godot 4.5 Input](https://docs.godotengine.org/en/4.5/classes/class_input.html#class-input-method-start-joy-vibration).

Bài không chạy Godot hay gửi các lệnh đó. Khi triển khai, cần kiểm tra đúng version, thiết bị và export target. Không dùng một API cho handheld rồi mặc định nó hoạt động như motor tay cầm.

Với camera, tạo một nhánh offset trang trí mà service duy nhất được ghi. Adapter phải xác định “pixel logic” được đổi sang thế giới như thế nào khi zoom/viewport đổi. Không lấy 6 pixel của demo làm 6 đơn vị thế giới. Với UI, mô phỏng camera thường không được làm HUD hoặc focus ring dịch theo.

### 9.3. Hệ thống Web

Đọc `prefers-reduced-motion` khi khởi động và xử lý thay đổi nếu nền tảng hỗ trợ. Một lớp engine có thể nhận giá trị qua cầu nối JS; toàn bộ hiệu ứng trong canvas vẫn cần hỏi service của game.

Không thử tự đọc một thông tin chẩn đoán từ tùy chọn này. Chỉ cần biết yêu cầu hiển thị nào được chọn; không cần lưu lý do cá nhân. Nếu có lựa chọn trong game, mô tả rõ “Theo hệ thống”, “Tắt”, “Giảm” và “Đầy đủ”, không dùng một checkbox không thể phân biệt nguồn.

Cần đặt chính sách trước khi phát nội dung mở đầu. Khởi động với mặc định giảm rồi cập nhật có kiểm soát tốt hơn việc phát preset đầy đủ và chờ cấu hình tải xong mới tắt.

### 9.4. Preview và lưu

Preview là một đường truy cập riêng với token, thời lượng và cách hủy. Không dùng preview để chứng minh cường độ phù hợp với mọi người. Không tự kích hoạt preview khi focus vào slider, khi đọc nhãn hoặc khi dùng nút Reset.

Khi người chơi giảm một giá trị, runtime có thể áp dụng ngay để phục vụ ý định giảm. Nếu họ hủy form sau đó, giao diện cần giải thích cơ chế của sản phẩm: hủy chỉ bỏ thay đổi chưa áp dụng hay khôi phục snapshot trước. Không âm thầm khôi phục hiệu ứng mạnh hơn mà không cho thấy điều đó.

Một thiết kế đơn giản là mọi thay đổi giảm được áp dụng ngay trong phiên; lưu vẫn là bước riêng. Nếu cho phép hoàn tác toàn bộ, có lựa chọn rõ, không tự phát cue kiểm thử và luôn giữ nút tắt dễ tới. Mô hình `edit()` của bài chỉ là một commit bộ nhớ tức thời, không triển khai chính sách form đó.

## 10. Kiểm thử từ chính sách đến bản build

### 10.1. Bốn lớp bằng chứng

| Lớp | Điều có thể kết luận | Điều chưa được kết luận |
|---|---|---|
| Unit test số | Schema, thứ tự, token, trần và hạn dùng đúng với mô hình | Thiết bị đã phản hồi |
| Adapter test có backend giả | Lệnh stop/start và hủy request được gọi đúng | Motor thật, transform thật hoặc font đã đúng |
| Kiểm tra bản build/đầu ra | Cài đặt có tác động trong các cảnh và target đã kiểm tra | Mọi tổ hợp nội dung hoặc mọi người chơi đều được bao phủ |
| Đánh giá có người tham gia phù hợp | Quan sát nhiệm vụ trong phạm vi, thiết bị và cấu hình ghi lại | Chẩn đoán sức khỏe hay chứng nhận toàn bộ sản phẩm |

Không đổi nhãn của một test số thành “đã kiểm tra rung”. Tên test tốt là “thay preferences làm token cũ không còn usable”. Tên sai là “bảo đảm không gây khó chịu”.

### 10.2. Ma trận hợp đồng

Chạy các trường hợp sau trước khi nối phần cứng:

- Bật/tắt từng kênh độc lập.
- strength 0, giữa khoảng, 1; NaN, âm, quá 1, kiểu chuỗi.
- Hệ thống unknown, reduce và no-preference.
- Không có device, rút device trong cue, reconnect sang device khác.
- Tạm dừng rồi resume; ẩn cửa sổ rồi hiện lại.
- Đổi scene khi cue còn hạn; sự kiện hoặc callback cảnh cũ đến muộn.
- Duplicate, sequence cũ, sequence nhảy và cue quá trễ.
- Tắt ở giữa cue rồi nhận callback cũ.
- Hai form cùng mở: form thứ hai commit bằng revision cũ.
- Nhiều sự kiện liên tục: bộ nhớ slot không tăng theo số cue.
- Khôi phục file hỏng, schema lạ và giá trị `flash` chưa được hỗ trợ.
- Gọi plan tại đúng hạn kết thúc, cùng thời điểm hai lần và đồng hồ lùi.

Trong tất cả trường hợp, so snapshot gameplay riêng nếu có. Không test chính sách giảm bằng việc sửa điểm để xem hiệu ứng có đổi hay không.

### 10.3. Kịch bản tích hợp chưa chạy trong bài

Trong một bản build có adapter thật, có thể lập biên bản theo cấu trúc:

`build + target + scene/lifecycle + preference revision + device + hành động + kết quả quan sát + giới hạn`.

Ví dụ: “Tắt rung trong menu khi một cue đang chạy; adapter nhận stop, request cũ bị hủy; reconnect không tự chạy lại; chưa đánh giá cảm nhận cường độ.” Với camera: ghi hình transform nền và offset riêng; kiểm tra offset về trung tính mà điều khiển nhìn vẫn hoạt động.

Không phát nội dung chớp để tạo mẫu dữ liệu cho bài. Việc rà soát đặc tính hình ảnh của sản phẩm phải theo quy trình nội dung phù hợp và không dùng người xem làm detector. Kiểm tra các nguồn khác như clip mở đầu và cảnh chuyển không được bỏ qua chỉ vì demo đã trả `flashesGenerated:0`.

## 11. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Checkbox tắt nhưng rung tiếp tục | Chỉ chặn cue mới | Gửi stop cho request đang sở hữu và vô hiệu token cũ |
| Tắt camera shake nhưng HUD vẫn lắc | HUD nằm dưới node hiệu ứng | Tách cây UI khỏi offset camera trang trí |
| Một số component vẫn nhấp nháy | Chỉ một shader đọc setting | Quản lý danh mục nguồn và áp chính sách ở các adapter liên quan |
| Chuyển cài đặt đồ họa bật lại rung | Preset ghi cả preferences | Tách schema và chỉ ghi các trường thuộc preset |
| Không có controller thì không biết đã tưới | Rung là kênh duy nhất | Giữ trạng thái/nhãn và kênh bổ sung phù hợp |
| Reconnect phát một loạt cue cũ | Giữ queue khi không có đầu ra | Cue trang trí có hạn, bỏ khi bị suppress, không catch-up |
| Mở menu tự rung | Focus slider tự phát preview | Tách thao tác thử có chủ ý, mặc định không phát |
| Hệ thống unknown được coi như đồng ý | Gộp unknown với no-preference | Có trạng thái unknown riêng và fallback được mô tả |
| Motor chạy rất lâu khi duration bằng 0 | Nhầm 0 là thời lượng rỗng | Kiểm tra semantics API, truyền thời lượng hữu hạn và đường stop |
| Cường độ khác giữa hai controller | Nhầm hệ số chuẩn hóa là cảm nhận | Không hứa tương đương vật lý; kiểm tra target, cho quyền tắt |
| Camera lệch dần | Cộng offset vào pose cũ | Tính pose nền + offset hiện tại; trung tính là zero offset |
| Form cũ bật lại lựa chọn vừa tắt | Không kiểm tra revision | Từ chối commit cũ, hiển thị xung đột và tải bản mới |
| Test báo đạt nhưng video đầu vẫn có vấn đề | Unit test không thấy output cuối | Rà soát nội dung/capture theo quy trình nền tảng |
| Nhãn biến mất khi bỏ emphasis | Gộp dữ kiện vào trang trí | Duy trì nhãn cơ sở và trạng thái đọc lại được |
| Giảm motion làm tắt cả kênh người chơi vẫn dùng | Suy tùy chọn rung từ hệ thống | Tách lựa chọn theo kênh, chỉ chia sẻ quyền hủy slot cũ |
| Chỉ có cảnh báo rồi vẫn phát toàn bộ nội dung | Dùng cảnh báo thay việc sửa nội dung | Loại bỏ/thiết kế lại nội dung và đánh giá bản build phù hợp |

Bắt đầu bằng việc xác định quyền sở hữu: ai ghi motor, ai ghi offset, ai phát clip. Nếu không chỉ được đường ghi duy nhất hoặc bộ điều phối chung, một tùy chọn toàn cục rất khó bảo vệ bằng kiểm thử.

## 12. Bài thực hành

Các ca độc lập, dùng lại cùng công thức nhưng không cộng dồn trạng thái giữa bài. Không phát hiệu ứng thực để làm bài; chỉ tính và kiểm thử dữ liệu. Các đáp án ẩn bên dưới.

### Bài 1: Đọc đúng bao và đơn vị

Một instance mới có haptics bật, strength = 0,75, camera = reduced, emphasis = static; device 1 đã kết nối. Sự kiện mới được nhận tại 1.000 ms. Không có thay đổi môi trường.

Tính haptic và cameraBudgetPx tại 1.000, 1.090 và 1.180 ms. Ghi rõ khoảng thời gian active và loại bằng chứng mà các con số cung cấp.

### Bài 2: Cắt hiệu ứng và form cũ

Một instance mới dùng cấu hình `on` trong code. Nhận cue tại 100 ms, đọc plan ngay. Tại 130 ms, form revision 0 commit `haptics:false, camera:"off"` và các trường khác giữ nguyên. Tại 140 ms, một form khác vẫn mang revision 0 muốn bật `on`.

Nêu kết quả hai edit, revision cuối, plan tại 140 và quyền dùng token phát tại 100. Liệt kê việc adapter thật còn phải làm mà token số không tự thực hiện.

### Bài 3: Không phát bù sau khi hiện cửa sổ

Instance mới ở garden-a, thiết bị 1. Tại 0 ms, cửa sổ ẩn rồi nhận event sequence 1 với at 0. Tại 100 ms, cửa sổ hiện lại. Gửi lại event 1; sau đó gửi event 2 với at 100. Tại 101 ms, đổi sang garden-b và nhận một event garden-a sequence 3, rồi event garden-b sequence 1.

Viết bảng kết quả receive và sequence đang giữ sau mỗi bước. Cue nào có thể active ở cuối? Đừng tính score vì stream này không có quyền sửa score.

### Bài 4: Dồn sự kiện không đồng nghĩa dồn biên độ

Instance mới có haptics bật, strength = 1, camera = full. Gửi các event sequence 1–1.000, event i có at = now = i ms. Đọc plan tại 1.000 ms và 1.180 ms.

Tính kết quả và số slot cần giữ. Sau đó nêu vì sao chính sách này không dùng nguyên xi cho hộp thư thông báo nhiệm vụ quan trọng.

### Bài 5: Cấu hình hỏng và giới hạn phạm vi

Đưa ba chuỗi độc lập vào `load()`:

1. `{"version":2}`.
2. Một JSON đầy đủ theo DEFAULTS nhưng `emphasis:"flash"`.
3. JSON đầy đủ theo `on`.

Với mỗi chuỗi, nêu `recovered`, giá trị trả về và điều UI được nói với người chơi. Phân biệt việc loader trả fallback với việc form runtime phải commit cấu hình; chỉ ra một test bảo đảm raw invalid edit không đổi snapshot.

### Bài 6: Nguồn hệ thống thay đổi

Instance mới bật haptics strength 0,5 và camera system; device 1; trạng thái hệ thống unknown. Nhận event 1 tại 0 ms.

Tại 50 ms, đổi system thành no-preference rồi nhận event 2 tại 50. Tại 60 ms, đổi system thành reduce rồi nhận event 3 tại 60. Tính plan ngay sau mỗi receive. Giải thích vì sao cue thứ ba có thể còn haptic nhưng cameraBudgetPx bằng 0, và vì sao đổi nguồn đã hủy slot cũ.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài</summary>

**Bài 1.** Trần haptic = 0,75 × 0,4 = 0,3; trần camera reduced = 2 pixel logic. Bao tại ba thời điểm lần lượt là 1; 0,5; 0. Kết quả là (0,3; 2), (0,15; 1), (0; 0). Active trong [1.000; 1.180), không active tại 1.180. Đây là số đề xuất trong bộ nhớ, không phải cường độ vật lý, độ lệch camera đã render hoặc đánh giá phù hợp với người dùng.

**Bài 2.** Edit đầu trả true, revision thành 1, slot bị xóa và generation tăng. Edit sau trả false vì expectedRevision = 0 khác 1; không được ghi đè lựa chọn mới. Plan tại 140 là haptic 0/camera 0; token tại 100 không usable. Adapter cần dừng đầu ra đang sở hữu, hủy/bỏ callback pending và không để module khác ghi lại giá trị cũ. Phần save cần xử lý riêng, không được dùng revision 1 làm bằng chứng đã ghi bền vững.

**Bài 3.**

| Hành động | Kết quả receive | Sequence của cảnh hiện tại |
|---|---|---:|
| Nhận a/1 lúc ẩn | suppressed | 1 |
| Hiện lại | Không gọi receive | 1 |
| Gửi lại a/1 | duplicate-or-old | 1 |
| Nhận a/2 tại 100 | accepted | 2 |
| Đổi sang b tại 101 | Hủy slot, reset sequence | 0 |
| Nhận a/3 | wrong-scene | 0 |
| Nhận b/1 tại 101 | accepted | 1 |

Cuối cùng chỉ cue b/1 có thể active. Cue a/1 không sống lại khi hiện cửa sổ. Mỗi scene phải dùng identity vòng đời phù hợp; nếu nạp lại cùng tên scene thì thêm epoch thay vì tái sử dụng identity không phân biệt được.

**Bài 4.** Plan tại 1.000 có envelope 1 do cue 1.000 vừa thay slot: haptic 0,4 và camera 6. Tại 1.180 slot hết hạn, cả hai bằng 0. Chỉ cần một slot, không có 1.000 timer. Nhưng thay cue làm mất các cue trước; lỗi cần người chơi xử lý hoặc kết quả nhiệm vụ phải nằm trong trạng thái/panel bền vững hoặc hàng đợi có hợp đồng riêng.

**Bài 5.** Hai chuỗi đầu trả recovered true và DEFAULTS nguyên vẹn, không giữ từng trường được đoán là hợp lệ. Chuỗi ba trả recovered false và bản cấu hình on đã kiểm tra. UI có thể báo cấu hình đã khôi phục về mặc định cho hai ca đầu, không được nói “đã tải tùy chọn của bạn” như một thành công không có ngoại lệ. `load` chưa đổi instance runtime. Một test là chụp `snapshot()`, gọi `edit({...on,strength:NaN}, revision, now)` và bắt lỗi, rồi deepEqual snapshot cũ/mới. Nếu muốn áp fallback, bên gọi thực hiện một commit hợp lệ theo chính sách sản phẩm.

**Bài 6.** Ngay sau event 1: (0,2; 0), vì system unknown giải thành camera off. Sau đổi nguồn ở 50, slot trước bị hủy; event 2 mới tạo (0,2; 2). Sau đổi nguồn ở 60, slot trước lại bị hủy; event 3 tạo (0,2; 0). Yêu cầu giảm chuyển động chỉ tác động nhánh camera system trong mô hình. Haptics là lựa chọn độc lập. Hủy slot khi đổi nguồn là chính sách đơn giản để không giữ công việc được lập dưới điều kiện cũ; nó không cấm haptic tương lai nếu người chơi vẫn bật.

</details>

## 13. Câu hỏi tự kiểm tra

Trả lời bằng hợp đồng hoặc bằng chứng cụ thể:

1. Thông tin nào phải còn nếu tắt cả rung và camera phụ?
2. Tại sao một giá trị strength 0,5 không đại diện một mức cảm nhận cố định?
3. Tắt rung khác dừng lệnh rung đang chạy ở đâu?
4. Vì sao event bị suppress vẫn cần được tiêu thụ trong stream trang trí?
5. “Theo hệ thống” khác “Bật đầy đủ” ở điểm nào trong mô hình?
6. Vì sao một nhãn metadata `flash:false` không chứng minh video/cảnh cuối đã được đánh giá?
7. Một callback còn đúng scene nhưng khác generation có được gửi backend không?
8. Kết quả 3.900 checks chưa chứng minh được những lớp tích hợp nào?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Dữ kiện và trạng thái vẫn phải truy cập được.** Ví dụ luống đã được tưới, độ ẩm và nhãn xác nhận không phụ thuộc rung hoặc offset camera. Giữ biểu tượng/nhãn hoặc đường phản hồi phù hợp khác; nếu cần hỗ trợ người không dùng thị giác, phải thiết kế và kiểm thử kênh phi thị giác riêng, không coi nhãn nhìn thấy là đủ.
2. **Strength là tham số chuẩn hóa, không phải đơn vị cảm nhận.** Hai thiết bị có motor, cách gắn và khả năng backend khác nhau; số 0,5 chỉ tham gia công thức nội bộ. Vì vậy cung cấp quyền tắt/chỉnh và kiểm tra target cụ thể, không hứa cùng giá trị thì trải nghiệm giống nhau.
3. **Chặn start mới và dừng request cũ là hai việc.** Policy xóa slot, tăng generation và trả đề xuất trung tính; adapter còn phải hủy callback chờ và gửi stop cho đầu ra mình đang sở hữu. Chỉ đổi checkbox không tự dừng một lệnh đã gửi xuống phần cứng.
4. **Tiêu thụ sequence ngăn cue trang trí sống lại.** Nếu bỏ qua mà không ghi nhận thứ tự, bản gửi lại sau khi hiện cửa sổ có thể bị nhầm là cue mới. Hợp đồng này chấp nhận mất trang trí; không áp nó thay log giao dịch hay thông báo cần người chơi xử lý.
5. **System là phép giải lựa chọn theo nguồn, full là ghi đè tường minh.** Trong mô hình, system với unknown hoặc reduce cho camera off; no-preference chỉ giải thành reduced. Full chọn trần riêng của ví dụ, không suy từ việc hệ thống chưa nêu yêu cầu giảm và không vượt rào nội dung.
6. **Metadata không quan sát ảnh đã phối hợp cuối.** Video, vật liệu, hậu kỳ và các lớp độc lập có thể tạo biến thiên dù cue chủ ý mang flash:false. Cần bằng chứng rà soát đầu ra/nội dung đúng phạm vi nền tảng; test cờ không chứng minh đã làm bước đó.
7. **Không được gửi callback khác generation.** Cùng scene chưa đủ: thay tùy chọn, môi trường hoặc cue mới đã vô hiệu kế hoạch cũ. Adapter chỉ dùng token do chính instance phát khi đồng thời khớp scene, generation, revision, device, hạn dùng và trạng thái hiện/không pause.
8. **3.900 checks chỉ xác minh mô hình số đã thực thi.** Chúng chưa chứng minh adapter thực hủy lệnh đúng, motor/camera/UI đã tạo đầu ra như dự tính, nội dung toàn bộ build đã được đánh giá, hay người tham gia đã dùng được các lựa chọn. Những lớp đó cần bằng chứng riêng; không đổi tên test thành bảo đảm cảm nhận, sức khỏe hoặc chứng nhận tiếp cận.

</details>

## 14. Checklist nghiệm thu

Có thể coi phần chuẩn bị kỹ thuật đạt khi:

- [ ] Các trường tùy chọn có schema, đơn vị và giá trị mặc định rõ.
- [ ] Tắt một kênh không xóa dữ kiện hoặc thay đổi mô phỏng.
- [ ] Có đường dừng đầu ra đang sở hữu, không chỉ chặn start mới.
- [ ] Mọi callback có token vòng đời và hạn dùng.
- [ ] Không phát bù sau resume, reconnect hoặc cảnh mới.
- [ ] Revision cũ không ghi đè form mới.
- [ ] Cấu hình không hợp lệ có fallback minh bạch.
- [ ] Nguồn hệ thống chưa biết có nhánh riêng.
- [ ] Bộ code chính sách chạy mà không tạo rung/chuyển động/chớp.
- [ ] Có kế hoạch kiểm tra adapter, bản build và nội dung, tách khỏi unit test.
- [ ] Không dùng cảnh báo hoặc tùy chọn tắt để thay thế việc sửa nội dung hình ảnh cần sửa.
- [ ] Báo cáo không gọi test số là kiểm tra sức khỏe, cảm nhận hay chứng nhận tiếp cận.

Các câu hỏi trên chưa phải bằng chứng mọi yêu cầu của sản phẩm đã đạt. Khi chuyển từ nguyên mẫu sang phát hành, cần chốt engine, target, danh mục nội dung và quy trình đánh giá tương ứng; không lấy việc chạy bài học làm bước thay thế.

## 15. Tài liệu tham khảo

Các liên kết dưới đây được kiểm tra khi biên soạn. Nguồn hỗ trợ khái niệm/API được dẫn; robot nhà kính, schema, bao, 180/250 ms, trần 0,4 và 2/6 pixel là thiết kế riêng của ví dụ, không phải cấu hình tiêu chuẩn hoặc phép đánh giá sức khỏe. Trang trực tuyến và khả năng export có thể đổi; hãy đối chiếu với phiên bản của dự án.

1. [Xbox XAG 110: Haptic feedback](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-110-haptic-feedback): quyền tắt, chỉnh mức và kênh thay thế cho thông tin quan trọng.
2. [Xbox XAG 117: Visual distractions and motion settings](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-117-visual-distractions-motion): chuyển động trang trí, nội dung tự chuyển động và tùy chọn camera.
3. [Xbox XAG 118: Photosensitivity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-118-photosensitivity): phạm vi đánh giá nội dung hình ảnh, không chỉ các cue chớp chủ ý.
4. [W3C: Understanding SC 2.3.1, Three Flashes or Below Threshold](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html): tài liệu diễn giải cho tiêu chí Web, phải đọc cùng định nghĩa và phạm vi của tiêu chí.
5. [W3C Media Queries Level 5: prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion): ý nghĩa truy vấn tùy chọn chuyển động; bản hiện đọc là Working Draft.
6. [W3C SCR40: dùng prefers-reduced-motion trong JavaScript](https://www.w3.org/WAI/WCAG22/Techniques/client-side-script/SCR40): kỹ thuật cho animation Web; không tự điều khiển một camera engine.
7. [Godot 4.5 Input](https://docs.godotengine.org/en/4.5/classes/class_input.html#class-input-method-start-joy-vibration): API bắt đầu/dừng rung, đơn vị và giới hạn hỗ trợ cần kiểm tra trên target.

