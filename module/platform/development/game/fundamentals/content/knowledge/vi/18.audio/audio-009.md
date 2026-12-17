# Thiết kế cài đặt âm thanh, phụ đề và phản hồi thay thế

> **Trọng tâm bài học:** Thiết kế cài đặt âm lượng, phụ đề, chú thích âm thanh và phản hồi thay thế để người chơi chọn cách nhận thông tin mà không vô tình thay đổi luật chơi. **Nguyên tắc cốt lõi:** Tách sự kiện có ý nghĩa khỏi việc phát âm thanh, rồi tạo từng đường phản hồi theo lựa chọn hiện hành của người chơi. Một thanh trượt chạy đúng chưa chứng minh trò chơi dễ tiếp cận.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế các nhóm âm lượng độc lập, giải thích đường đi của gain và kiểm tra hành vi mute.
2. Phân biệt phụ đề lời thoại, chú thích âm thanh, văn bản nhiệm vụ và mô tả âm thanh cho nội dung hình ảnh.
3. Tạo sự kiện ngữ nghĩa dùng chung cho âm thanh, chữ, biểu tượng và rung tùy chọn, không để việc phát loa quyết định thông tin gameplay.
4. Quản lý thời điểm, ưu tiên, hết hạn và quá tải của bảng chú thích với giới hạn bộ nhớ rõ ràng.
5. Lưu cài đặt có phiên bản, áp dụng thay đổi trong phiên hiện tại và xử lý lỗi lưu mà không nói sai với người chơi.
6. Lập ca kiểm thử có thể lặp lại, đồng thời chỉ ra những gì vẫn cần đánh giá bằng giao diện thật, thiết bị thật và người chơi.

## 1. Bối cảnh và phạm vi

Bài thuộc nền tảng phát triển trò chơi: thiết kế quy tắc, xây nguyên mẫu, cập nhật trạng thái và thử nghiệm trải nghiệm. Mẫu JavaScript chạy độc lập ở mục 9 chỉ mô phỏng quyết định điều khiển. Nó không phát âm thanh, dựng giao diện hay rung thiết bị.

**Kiến thức cần có:** biến, hàm, đối tượng, mảng, vòng lặp cập nhật, sự kiện và ý nghĩa gain biên độ. Không cần một engine cụ thể. Không cần ghi âm người chơi, gửi dữ liệu ra mạng hay thu thập thông tin về khuyết tật.

**Ngoài phạm vi:** nhận dạng giọng nói trực tiếp, kiểm duyệt voice chat, dịch máy, đo thính lực, chứng nhận khả năng tiếp cận và triển khai bộ đọc màn hình hoàn chỉnh. Những hệ thống đó có yêu cầu riêng, không được suy là đã giải quyết từ ví dụ này.

## 2. Bắt đầu từ thông tin người chơi cần, không từ số nút cài đặt

Trong một nguyên mẫu chăm vườn, Mai nói cách xoay van, máy bơm báo bình đầy, nước chảy xác nhận tưới và chim hót tạo không khí. Nếu tất cả cùng đi qua một thanh “Âm thanh”, người chơi giảm tiếng chim cũng có thể mất hướng dẫn. Nếu bản phụ đề chỉ nhận callback khi một voice thực sự được cấp kênh phát, thiếu kênh hoặc mute có thể làm mất cả chữ.

Hãy đặt ba câu hỏi cho từng thông tin:

- Người chơi cần biết **điều gì** để hiểu hoặc hành động?
- Trong cảnh hiện tại, họ được phép biết thông tin đó bằng những cách nào?
- Nếu một kênh bị tắt, bận hoặc không có trên thiết bị, còn đường nào đã được thiết kế và thử nghiệm?

Các câu hỏi khác nhau. “Có chuông” mô tả tín hiệu. “Bình nước đã đầy” diễn đạt ý nghĩa của chuông. Nếu luật chơi chỉ yêu cầu nhận biết trạng thái đầy, một nhãn trên bình có thể hữu ích hơn một caption “ting”. Nếu luật chơi thật sự yêu cầu nhận ra loại âm thanh, caption phải truyền đạt sự phân biệt ấy, không chỉ thông báo chung.

### 2.1. Bốn khái niệm không thay thế lẫn nhau

| Thành phần | Việc nó biểu đạt | Ví dụ trong khu vườn | Không nên hiểu nhầm thành |
|---|---|---|---|
| Phụ đề lời thoại | Lời nói và người nói khi cần xác định | “Mai: Xoay van có hình giọt nước.” | Toàn bộ thông tin âm thanh |
| Chú thích âm thanh | Nội dung âm thanh có ý nghĩa ngoài lời nói | “[Máy bơm] Bình nước đã đầy.” | Chép mọi tiếng động thành chữ |
| Văn bản trạng thái/nhiệm vụ | Trạng thái hoặc mục tiêu có thể xem lại | “Bình: đầy; nhiệm vụ: tưới ba chậu.” | Bản ghi chính xác diễn biến âm thanh |
| Mô tả âm thanh cho hình ảnh | Dùng lời nói truyền đạt nội dung hình ảnh | Lời mô tả một cảnh nếu được thiết kế | Một loại phụ đề cho người không nghe |

Microsoft phân biệt phụ đề lời nói với captions rộng hơn và nhấn mạnh thông tin âm thanh quan trọng cần có cách hiểu khác. Đây là điểm xuất phát, không phải bằng chứng rằng một giao diện bất kỳ đã đáp ứng hướng dẫn. [XAG 104: Subtitles and captions](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-104-subtitles-captions)

Trong bài này, từ **phụ đề** chỉ văn bản lời thoại; **caption âm thanh** chỉ văn bản mô tả tín hiệu không phải lời thoại. Khi viết nhãn sản phẩm thực tế, dùng thuật ngữ người chơi của ngôn ngữ đó hiểu được. Không giả định mọi nơi đều dùng hai từ tiếng Anh theo cùng một cách.

### 2.2. Không tạo thêm thông tin mà người chơi chưa được phép biết

Caption không được vô tình trở thành một hệ thống biết tất cả. Nếu tiếng máy chỉ nghe được trong nhà kính, không phát caption cho mọi máy trên bản đồ. Nếu âm thanh chỉ gợi ý một nguồn ở bên trái, đừng hiện chính xác vị trí và lượng nước ở phòng chưa khám phá.

Bộ lọc liên quan tới người chơi, khoảng nghe thiết kế, quan hệ cảnh và quyền hiển thị phải được áp dụng **trước** khi chia sự kiện sang các kênh trình bày. Cùng một quy tắc liên quan không có nghĩa mọi kênh dùng cùng cường độ: một nhãn vẫn có thể đọc được khi âm thanh nhỏ. Điều quan trọng là mô tả hợp đồng, không suy ra từ âm lượng của từng mẫu âm.

## 3. Cài đặt âm thanh: lựa chọn độc lập, đường gain dễ giải thích

### 3.1. Nhóm âm lượng theo vai trò, không theo đuôi file

Nguyên mẫu dùng sáu giá trị 0–100:

| Nhóm | Dữ liệu đi vào | Vì sao cần điều khiển riêng |
|---|---|---|
| Master | Toàn bộ âm thanh của nguyên mẫu | Tắt hoặc giảm nhanh tổng thể trong trò chơi |
| Music | Nhạc nền | Giảm nhạc mà vẫn giữ hướng dẫn |
| Effects | Tín hiệu thao tác và trạng thái vật thể | Điều chỉnh tiếng nước, van, bình |
| Ambience | Chim, gió và nền môi trường | Giảm lớp tạo không khí không cần cho hành động |
| Dialogue | Lời Mai | Giữ lời hướng dẫn rõ hơn các lớp khác |
| UI | Âm xác nhận và điều hướng menu | Điều chỉnh phản hồi giao diện |

Đó là phân nhóm của **ca học tập**, không phải danh sách đủ cho mọi trò chơi. Nếu sản phẩm có voice chat hoặc lời đọc giao diện do trò chơi tạo, thiết kế nhóm và nhãn riêng phù hợp. Không gộp lời đọc trợ giúp vào Effects chỉ vì cùng được engine phát.

XAG 105 đề xuất điều chỉnh độc lập các loại đầu ra âm thanh để người chơi có thể chọn phối trộn phù hợp. Nguyên mẫu vận dụng ý tưởng đó bằng các bus có tên và kiểm thử riêng. [XAG 105: Audio accessibility](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-105-audio-accessibility)

Làm rõ nghĩa của “Master”. Trong ví dụ, nó áp dụng cho mọi âm thanh do mô hình phát; không điều khiển âm lượng hệ điều hành, thiết bị, ứng dụng đọc màn hình bên ngoài hay cuộc gọi khác. Nếu trò chơi tách lời đọc giao diện ra khỏi Master, phải công bố rõ trên nhãn và cung cấp mute riêng có thể tìm thấy. Đừng bí mật bỏ qua lựa chọn tắt âm của người chơi.

### 3.2. Giá trị thanh trượt không tự là gain tuyến tính

Mô hình chọn một đường cong minh họa:

- Nếu thanh trượt bằng 0: gain bằng 0 chính xác.
- Nếu giá trị \(p\) lớn hơn 0: \(d(p)=-60+0.6p\) dB.
- Gain biên độ là \(g(p)=10^{d(p)/20}\).

Một vài mốc:

| Thanh trượt | Mức dB của mô hình | Gain biên độ xấp xỉ |
|---:|---:|---:|
| 0 | Mute đặc biệt | 0 |
| 25 | -45 | 0.005623 |
| 50 | -30 | 0.031623 |
| 75 | -15 | 0.177828 |
| 100 | 0 | 1 |

“50%” ở đây không có nghĩa biên độ 0.5, công suất 0.5 hay người chơi cảm thấy lớn bằng một nửa. Hình dạng thanh trượt là quyết định sản phẩm cần đánh giá. Điểm 0 riêng bảo đảm mute thực sự; khoảng rất nhỏ giữa 0 và 1 của thanh trượt vẫn cần làm mượt ở backend để tránh bước nhảy.

Với một leaf voice thuộc Dialogue:

\[
g_{\text{voice}}=g_{\text{nội dung}}\times g_{\text{Dialogue}}\times g_{\text{Master}}.
\]

Nếu gain nội dung là 0.8, Dialogue bằng 100, Master bằng 80, thì Master tương ứng -12 dB:

\[
g_{\text{voice}}=0.8\times 1\times10^{-12/20}
\approx0.200951.
\]

Có hai kiểu triển khai hợp lệ nhưng **không được trộn lẫn**:

1. Mỗi voice được nhân gain tổng hợp một lần, bus phía sau giữ unity cho phần user volume.
2. Voice chỉ mang gain nội dung, bus Dialogue và Master lần lượt nhân cài đặt.

Hàm `outputGain` của mẫu chọn cách 1 để kiểm toán số học. Nếu chuyển nó sang đồ thị bus thật mà vẫn để các bus tiếp tục nhân Dialogue và Master, cài đặt bị áp dụng hai lần.

### 3.3. Mute không phải xóa sự kiện và cũng không bảo đảm chống clipping

Cờ mute của mẫu đưa gain về 0, nhưng caption và nhãn trạng thái vẫn được lập kế hoạch. Tắt SFX không nên xóa sự kiện “bình đã đầy”. Ngược lại, bật SFX không nên tự bật rung.

Gain từng voice không vượt 1 cũng không bảo đảm tổng nhiều voice không vượt headroom. Việc phân bổ kênh, cân bằng bản thu, limiter nếu dùng và đo đầu ra là việc của hệ phối trộn. Bài này kiểm tra đường điều khiển cài đặt, không tuyên bố đã có một bản mix hoàn chỉnh.

### 3.4. Dùng thử âm thanh phải là hành động rõ ràng

Thiết kế nút “Nghe thử tiếng nước” tách khỏi việc kéo thanh trượt. Khi người chơi bấm, preview phải đi qua đúng cài đặt và có nút dừng. Không tăng âm lượng tạm để “bảo đảm nghe thấy”, không tự bật lại Master hoặc phát liên tục mỗi lần focus đi qua thanh trượt.

Với một trò chơi web, đừng phụ thuộc vào âm thanh tự khởi động để giải thích cách tắt nó. WCAG có hướng dẫn riêng về điều khiển âm tự phát trên trang web; không nên diễn giải một đoạn giới thiệu ngắn hơn ngưỡng của tiêu chí thành quyền bỏ qua thiết kế tôn trọng người dùng. [W3C: Understanding Audio Control](https://www.w3.org/WAI/WCAG22/Understanding/audio-control.html)

## 4. Thiết kế màn hình cài đặt như một phần của vòng chơi

### 4.1. Phân biệt “đã áp dụng” và “đã lưu”

Trong nguyên mẫu:

- Di chuyển thanh trượt cập nhật mô hình cài đặt hiện hành ngay.
- Audio adapter làm mượt gain; renderer cập nhật chữ và các kênh thay thế theo cài đặt mới.
- Chọn Lưu mới yêu cầu storage ghi.
- Nếu ghi thất bại, phiên hiện tại vẫn dùng giá trị mới nhưng giao diện báo “Đã áp dụng cho phiên này; chưa lưu được”.
- “Hủy thay đổi” phục hồi snapshot khi mở menu, đồng thời hủy các preview đang chạy.

Một dòng “Đã lưu” chỉ được xuất hiện sau khi adapter lưu báo thành công. Nút bấm phát tiếng xác nhận không phải bằng chứng dữ liệu đã tồn tại.

Không cần mọi trò chơi dùng quy tắc này. Có thể tự lưu sau mỗi thay đổi hoặc xác nhận trước khi áp dụng; điều cần giữ là nhất quán giữa nhãn, hành vi và khả năng phục hồi. Ghi rõ chính sách trong thiết kế, rồi kiểm tra lúc mất quyền ghi hoặc đầy dung lượng.

### 4.2. Các điều khiển phải tìm thấy và vận hành được

Một menu nhỏ vẫn cần:

- Tên nhóm và giá trị hiện tại, chẳng hạn “Nhạc: 45/100”, không chỉ một thanh màu.
- Thứ tự focus ổn định; thoát menu trở về đúng vị trí điều khiển trước đó.
- Nhãn của công tắc mô tả **kết quả**, chẳng hạn “Hiện lời thoại” và “Hiện chú thích âm thanh”.
- Mô tả ngắn cho lựa chọn dễ nhầm: “Rung là phản hồi thêm, không bắt buộc để hoàn thành nhiệm vụ”.
- Nút khôi phục nhóm hiện tại tách khỏi khôi phục toàn bộ; tránh reset mọi thiết lập chỉ vì người chơi thử âm thanh.
- Nội dung menu có thể đọc và điều khiển bằng những phương thức đầu vào sản phẩm hỗ trợ.

Không dùng âm thanh duy nhất báo đang chọn công tắc; cũng không dùng một biến đổi màu duy nhất báo nó đã bật. Văn bản trạng thái là một cách độc lập dễ kiểm tra. Phần điều hướng và lời đọc UI cần tích hợp riêng; hàm JavaScript của bài không chứng minh các điều đó.

### 4.3. Lựa chọn hiển thị phụ đề

Mẫu lưu `textScale` và độ đục nền, nhưng **không vẽ** chữ. Renderer thật còn phải giải quyết độ dài dòng, ngắt câu, vùng an toàn, độ tương phản, ký tự có dấu, ngôn ngữ phải-sang-trái nếu có và xung đột với HUD.

Để thấy vì sao không chỉ cần một thanh “kích thước chữ”, đặt cùng câu hướng dẫn trên ba nền: đất tối, nền kính sáng và mặt nước chuyển động. Nếu chữ vẫn cùng màu, một kích thước lớn hơn chưa giải quyết mọi trường hợp. Hãy có bản xem trước, thử nhiều nền và kiểm tra bố cục khi scale lớn nhất.

Trong ca này, người chơi được tắt caption phụ trợ. Trạng thái cần cho nhiệm vụ vẫn có tại nhãn bình và bảng mục tiêu. Đừng dùng việc có caption để hợp thức hóa mục tiêu chỉ thoáng hiện vài giây rồi mất vĩnh viễn.

## 5. Từ sự kiện ngữ nghĩa tới nhiều đường trình bày

### 5.1. Đừng bắt phụ đề “nghe lén” máy phát âm

Một voice có thể bị từ chối vì hết kênh, không nạp kịp, lỗi backend hoặc gain bằng 0. Đó là trạng thái kỹ thuật của đầu ra, không phải bằng chứng sự kiện trong thế giới không xảy ra.

Kiến trúc mẫu:

1. Luật chơi xác nhận trạng thái phù hợp, chẳng hạn bình vừa chuyển từ chưa đầy sang đầy.
2. Tầng liên quan tới người chơi quyết định sự kiện có nên được trình bày cho người này.
3. Phát một sự kiện ngữ nghĩa có ID, scene và thời điểm.
4. Chống lặp trong cửa sổ giữ ID, trước khi chia kênh.
5. Bộ lập kế hoạch tra catalog nội dung và cài đặt hiện hành.
6. Các adapter âm thanh, chữ, hình và rung thực hiện phần mình; báo rõ những gì không thực hiện được.

Như vậy, “âm thanh không có thiết bị phát” có thể đi kèm chữ vẫn hiện. Nhưng nếu sự kiện gameplay chưa được xác nhận, không tự phát caption hoàn thành chỉ vì animation của nhân vật đi đến một frame.

### 5.2. Hợp đồng dữ liệu của bài

| Trường | Ý nghĩa | Ràng buộc |
|---|---|---|
| `id` | Định danh lần xảy ra, không phải tên loại âm | Chuỗi 1–80 đơn vị mã UTF-16 trong mẫu; duy nhất trong cửa sổ giữ |
| `scene` | Mã thế hệ cảnh | Khác khi tải lại cùng một bản đồ |
| `cue` | Khóa vào catalog nội dung đã biên soạn | Chỉ nhận một trong bốn cue mẫu |
| `atMs` | Thời điểm theo đồng hồ trình bày đã thống nhất | Số nguyên ms không âm, trong miền an toàn số học |
| `kind` của caption | Lời thoại hay âm thanh không lời | Quyết định công tắc nào điều khiển |
| `priority` | Ưu tiên hiển thị theo ca học tập | 1 thấp, 3 cao; không suy từ độ lớn bản thu |

ID lần xảy ra khác ID nội dung: hai lần tưới chậu đều dùng cue `watered`, nhưng phải có hai ID khác nhau. Ngược lại, cùng một sự kiện gửi lại phải giữ ID, không sinh ID mới ở mỗi lần nhận.

Không nhét câu phụ đề vào tên file âm thanh. Catalog có thể được bản địa hóa mà không đổi ID sự kiện. Mẫu dùng nội dung tĩnh để dễ chạy; ứng dụng nhiều ngôn ngữ phải quản lý khóa, tham số có kiểu và dữ liệu thời lượng riêng.

### 5.3. Chống lặp là một cam kết hữu hạn

`FeedbackSession` giữ tối đa 64 ID theo thứ tự thêm. Bản sao của một ID còn trong tập bị loại **trước** cả âm thanh lẫn caption, nhãn và rung. Khi ID bị đẩy ra ngoài cửa sổ, cùng ID có thể được chấp nhận lại. Đó là giới hạn được kiểm thử, không phải “exactly once” suốt đời trò chơi.

Đối với sự kiện có thể phát lại rất muộn, cần thêm số thứ tự có phạm vi, độ tuổi tối đa, checkpoint hoặc chính sách resynchronization phù hợp. Không giải quyết bằng cách để tập ID tăng vô hạn.

Khi đổi cảnh, host phải làm cả ba việc:

- Đổi mã thế hệ dùng để từ chối callback cũ, kể cả khi tên bản đồ vẫn là “garden”.
- Xóa caption/visual thuộc cảnh cũ.
- Hủy vật lý các lệnh rung và preview còn chờ ở adapter.

Hàm `reset` chỉ trả về **yêu cầu dọn**. Nó không thể dừng một thiết bị chưa được kết nối với mô hình. Phải có ca tích hợp xác nhận host thực hiện yêu cầu.

## 6. Caption có thời gian, tải và giới hạn đọc

### 6.1. Chọn đồng hồ trước khi chọn thời lượng

Mẫu coi `atMs`, `nowMs`, `startMs` và `endMs` cùng một miền thời gian trình bày đơn điệu. Caption tồn tại trong khoảng nửa mở:

\[
startMs \le nowMs < endMs.
\]

Tại đúng `endMs`, nó đã hết hạn. Trước `startMs`, nó chưa được hiển thị. Dùng một đồng hồ cho các phép so sánh này; không trộn số giây của audio context với millisecond của vòng lặp.

Trò chơi thật có thể tạm dừng thế giới mà vẫn cho menu chạy. Hãy quyết định đồng hồ caption dừng theo thế giới hay theo media đang tiếp tục. Với đoạn thoại được lên lịch thực sự, anchor caption vào kế hoạch phát đã được chấp thuận và xử lý thay đổi lịch. Bài không đo độ trễ loa, không biến `atMs` thành thời điểm sóng âm tới tai.

Caption chỉ được lên kế hoạch cùng cue đủ điều kiện trình bày. Nếu backend thất bại và caption vẫn giữ, nội dung phải còn đúng theo **sự kiện ngữ nghĩa**. Trường hợp một đoạn thu chưa từng được chấp nhận để bắt đầu nhưng chữ nói rằng nó đang vang lên cần chính sách cụ thể; không lấy mẫu đơn giản làm lời giải cho mọi cutscene.

### 6.2. Ưu tiên không thể thay cho thiết kế nhịp thông tin

Bảng mẫu giữ tối đa 8 mục, chỉ hiện tối đa 2 mục cùng lúc. Khi đầy:

1. Chọn mục ưu tiên thấp nhất; nếu bằng nhau, mục đến sau là ứng viên thay thế.
2. Chỉ thay nếu mục mới có ưu tiên **cao hơn hẳn**.
3. Nếu không, từ chối mục mới.
4. Tăng bộ đếm `dropped` trong cả hai kiểu mất mục do sức chứa.

Khi chọn các mục đang hiện, ưu tiên cao đứng trước; cùng ưu tiên xét thời điểm bắt đầu rồi thứ tự đến. Đây là một chính sách xác định, dễ tái hiện; không phải khẳng định thứ tự đó tối ưu cho mọi người.

Hai mục ở hàng đợi chưa chắc hai dòng vật lý: một caption có thể được renderer ngắt thành nhiều dòng. `visibleLimit=2` chỉ là giới hạn **mục**, không giải quyết chiều cao màn hình.

Thêm nhiều ưu tiên cao có thể làm một lời thoại quan trọng che một lời thoại quan trọng khác. Không có thuật toán sắp xếp nào làm người chơi đọc mười câu đồng thời. Giảm tần suất thông tin, phân tầng nhật ký, cho xem lại và sửa cách dàn cảnh là các công việc thiết kế cần thiết. Nếu đếm `dropped=0` nhưng caption liên tục đổi trước khi đọc xong, hệ thống vẫn có vấn đề.

### 6.3. Không cắt câu để “hết tràn” mà không biết mất gì

Mẫu từ chối caption dài quá 280 đơn vị mã UTF-16. Đây là rào kỹ thuật của ca học tập, không phải chuẩn độ dài hoặc tốc độ đọc. Nó không cắt câu và không tuyên bố 280 ký tự luôn vừa màn hình. Emoji và dấu tổ hợp cho thấy đơn vị mã không tương đương ký tự người dùng nhìn thấy.

Catalog thật nên được kiểm tra trước khi đóng gói: câu nào dài, split ở đâu, speaker label có lặp không, thời gian nào tương ứng với từng đoạn. Đừng để runtime chặt mất chữ “không” hoặc phần hướng dẫn quyết định.

Phụ đề cho video có khái niệm đồng bộ cả nội dung lời nói và âm thanh có ý nghĩa. Tuy nhiên, áp dụng một mục WCAG về media ghi sẵn không tự chứng minh một toàn bộ trò chơi tương tác đáp ứng mọi yêu cầu liên quan. [W3C: Understanding Captions (Prerecorded)](https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html)

## 7. Phản hồi thay thế phải cho phép từ chối

### 7.1. Chữ và hình không đồng nghĩa với nhiều hiệu ứng hơn

Đối với bình đầy, nguyên mẫu cung cấp nhãn chữ “Đầy” bên cạnh hình bình; hình thức “giảm chuyển động” là tĩnh. Với tín hiệu tưới, một biểu tượng có nhãn có thể đủ; không cần lắc camera hay làm toàn bộ màn hình nhấp nháy.

Quy tắc thiết kế của ca này:

- Màu dùng bổ sung, không là dấu hiệu duy nhất.
- Không tạo nhấp nháy toàn màn hình để “thay âm thanh”.
- Khi người chơi chọn giảm chuyển động, không giữ các tween trang trí chỉ vì chúng thuộc lớp UI thay vì camera.
- Cho tắt visual cue phụ trợ nhưng vẫn giữ cách xem trạng thái cơ bản và mục tiêu.
- Không dùng biểu tượng mơ hồ làm đường thay thế duy nhất cho một câu hướng dẫn có nhiều bước.

Mô hình chỉ trả token `full-tank-label` với kiểu `static` hoặc `gentle`. Nghĩa của `gentle` phải được renderer định nghĩa và đánh giá; tên biến này không bảo đảm một hiệu ứng thực tế không gây khó chịu.

### 7.2. Rung là kênh tùy chọn, không là nền móng duy nhất

Mẫu mặc định `haptics=false`. Chỉ khi người chơi bật **và** adapter khai báo hỗ trợ, sự kiện có pulse mới sinh kế hoạch rung. Hai pulse 25 ms và 40 ms chỉ là số liệu minh họa để kiểm thử rẽ nhánh. Chúng không phải mức khuyến nghị y tế, mức an toàn thiết bị hay đảm bảo phân biệt được bằng xúc giác.

Khi bật một lựa chọn, có thể có nút “Thử rung” riêng; nêu rõ hành vi, cho dừng và không tự lặp. Nếu người chơi tắt rung trong khi một pulse đang chạy, host phải hủy nó và bỏ các pulse đang chờ. Cờ `false` trong kế hoạch mới không tự ngăn một callback cũ gọi thiết bị.

Ở web, Vibration API có giới hạn triển khai và điều kiện trạng thái trang; khả năng có hàm không bảo đảm người chơi sẽ cảm nhận được rung. Bài chỉ dùng capability do test cấp, không thực hiện khám phá thiết bị. [W3C: Vibration API](https://www.w3.org/TR/vibration/)

Nếu không có motor, không báo lỗi chặn chơi. Giữ chữ/nhãn đã thiết kế. Nếu một trò chơi muốn dùng rung để truyền thông tin phong phú, cần thiết kế mẫu, tùy biến và đánh giá riêng, không chỉ tăng số pulse.

### 7.3. Đổi cài đặt là một sự kiện có vòng đời

Tại thời điểm bấm tắt phụ đề:

1. Cập nhật mô hình cài đặt.
2. Xóa các caption thuộc loại đó đang hiện hoặc đang chờ.
3. Các sự kiện mới tôn trọng cờ mới.
4. Không phát lại các sự kiện đã qua chỉ vì sau đó bật lại cờ.

Nếu muốn hiện lại câu thoại **đang nói**, hãy lấy trạng thái thoại hiện hành từ hệ thoại và dựng lại phần còn liên quan bằng đường resync rõ ràng. Không phát lại toàn bộ hàng đợi cũ, không phát lại audio hoặc rung chỉ để lấy lại chữ.

Tương tự, sau khi tắt rung, mỗi callback trì hoãn phải kiểm tra cờ hiện hành, mã thế hệ và thời hạn của sự kiện ngay trước lúc gọi adapter. Có thể hủy theo token; đừng chỉ kiểm tra cài đặt khi lên lịch rồi quên.

## 8. Ví dụ hoàn chỉnh: khu vườn có thể chơi khi tắt tiếng

### 8.1. Dữ kiện và đầu ra cần tạo

Nguyên mẫu có một khu vườn, không có tình huống bạo lực:

- Cue `instruction`: Mai hướng dẫn xoay van; lời thoại ưu tiên 3, dài 4.000 ms trong catalog mẫu.
- Cue `filled`: bình đầy; caption âm thanh ưu tiên 3, tồn tại 3.000 ms.
- Cue `watered`: một lần nước chảy vào chậu; ưu tiên 2, 1.800 ms.
- Cue `birds`: chim ở vòm cây; ưu tiên 1, 2.000 ms.
- Mã cảnh ban đầu là `garden`; trong sản phẩm thật nó nên có thêm thế hệ.
- Cùng một lần bình đầy có ID `tank-7-full-1`; lần gửi lại giữ nguyên ID.
- Các số thời lượng, ưu tiên, giới hạn và lựa chọn mặc định là dữ liệu của bài, không lấy từ một chuẩn.

Yêu cầu đầu ra là một bộ lập kế hoạch tạo bốn nhánh riêng và một bảng caption hữu hạn. Khi `muted=true`, sự kiện bình đầy vẫn phải có caption và nhãn theo các cờ hiển thị. Khi rung chưa bật, không có lệnh rung. Khi đổi sang cảnh mới, sự kiện từ `garden` cũ bị từ chối.

Đối với nhiệm vụ tưới ba chậu, bộ đếm nhiệm vụ thuộc mô phỏng gameplay, không thuộc bộ đếm caption. Bỏ một caption do quá tải không được trừ một chậu; phát lại caption cũng không được tăng tiến độ. Đó là ranh giới giúp nguyên mẫu không vô tình buộc luật chơi vào hệ trình bày.

### 8.2. Vì sao chọn cấu trúc này?

- **Catalog thay cho chuỗi nhập tùy ý:** dễ kiểm tra bản địa hóa và tránh lộ dữ liệu nội bộ qua caption. Mẫu không nhận văn bản từ mạng rồi đưa thẳng lên giao diện.
- **Cài đặt dùng chung nhưng các kênh độc lập:** đảm bảo một lần mute không làm biến mất chữ; mỗi adapter nhận đúng phần việc.
- **Chống lặp trước khi chia kênh:** gửi lại một ID không làm rung hai lần trong khi caption chỉ hiện một lần.
- **Ưu tiên và sức chứa tường minh:** người học có thể dự đoán khi đầy, thay vì gọi mọi mất caption là lỗi render.
- **Đồng hồ đơn điệu:** thời điểm hết hạn có thể kiểm thử tại biên chính xác.
- **Lỗi lưu được trả về:** ứng dụng có thể thông báo đúng mà không lật lại cài đặt đang có hiệu lực.

Giới hạn quan trọng: để giữ bài tự chứa, các âm được đại diện bằng mã cue, hình bằng token và rung bằng một đối tượng kế hoạch. Không có tài sản âm thanh, browser audio context hay motor được gọi.

### 8.3. Luồng dữ liệu

```mermaid
flowchart TD
    A["Luật chơi xác nhận sự kiện"] --> B["Lọc thông tin được phép trình bày"]
    B --> C["Kiểm tra scene và ID"]
    C --> D{"Bản sao trong cửa sổ giữ?"}
    D -->|"Có"| E["Bỏ bản sao, không phát kênh nào"]
    D -->|"Không"| F["Tra catalog và cài đặt hiện hành"]
    F --> G["Gain âm thanh theo nhóm"]
    F --> H["Phụ đề hoặc caption theo công tắc"]
    F --> I["Nhãn hình tĩnh hoặc tùy chọn"]
    F --> J["Rung khi đã bật và có hỗ trợ"]
    H --> K["Hàng đợi hữu hạn và thời điểm"]
    K --> L["Renderer kiểm tra bố cục thật"]
    M["Đổi cảnh hoặc tắt tùy chọn"] --> N["Hủy đầu ra cũ tại adapter"]
    N --> C
```

Sơ đồ mô tả trách nhiệm, không chứng minh các nhánh diễn ra cùng lúc trên thiết bị. Thời điểm đầu ra thực tế phải được đo hoặc kiểm tra trong môi trường triển khai.

## 9. Ví dụ chạy được: mô hình cài đặt và đa kênh phản hồi

### 9.1. Cách chạy và giới hạn hợp đồng

Dùng môi trường JavaScript có các tính năng chuẩn như `Set`, object spread và `Object.fromEntries`, chẳng hạn Node.js hiện đại. Sao chép toàn bộ khối dưới thành một tệp cục bộ trong dự án học tập rồi chạy bằng Node. Không cần package ngoài, trình duyệt, tài khoản hay kết nối mạng.

- Các phần trăm là số hữu hạn; chuỗi `"100"` không được tự ép thành số.
- `readSettings` chỉ nhận dữ liệu JSON có phiên bản được biết.
- Một payload có schema mới hơn không bị tự ghi đè; host phải tôn trọng `canSave=false`.
- `writeSettings` dùng adapter giả trong test; nó không chạm kho cài đặt thật.
- Sự kiện là đối tượng nội bộ đã được tầng game tạo, không phải bộ xác thực thông điệp mạng đối kháng.
- Các timestamp event là millisecond nguyên không âm; đồng hồ board phải không đi lùi.
- Chính sách `dropped` chỉ đếm mất do sức chứa, không phải mọi lý do không hiện.
- Các chữ dài trong catalog cần biên soạn/split trước; mô hình không ngắt dòng hoặc đo glyph.

```javascript
"use strict";

// Pure control model: no AudioContext, DOM, device vibration or storage writes.
const CHANNELS = ["master", "music", "effects", "ambience", "dialogue", "ui"];
const DEFAULT_VOLUMES = {
  master: 80, music: 45, effects: 70, ambience: 40, dialogue: 90, ui: 65
};
const record = x => x !== null && typeof x === "object" && !Array.isArray(x);
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function bounded(x, lo, hi, fallback) {
  return typeof x === "number" && Number.isFinite(x)
    ? Math.min(hi, Math.max(lo, x)) : fallback;
}
function flag(x, fallback) { return typeof x === "boolean" ? x : fallback; }
function normalizeSettings(input = {}) {
  const r = record(input) ? input : {};
  const v = record(r.volumes) ? r.volumes : {};
  return {
    schema: 2,
    volumes: Object.fromEntries(CHANNELS.map(k =>
      [k, Math.round(bounded(v[k], 0, 100, DEFAULT_VOLUMES[k]))])),
    muted: flag(r.muted, false),
    subtitles: flag(r.subtitles, true),
    soundCaptions: flag(r.soundCaptions, true),
    visualCues: flag(r.visualCues, true),
    haptics: flag(r.haptics, false),
    reducedMotion: flag(r.reducedMotion, true),
    textScale: bounded(r.textScale, 1, 2, 1.25),
    backgroundOpacity: bounded(r.backgroundOpacity, 0, 1, 0.85)
  };
}
function readSettings(text) {
  if (typeof text !== "string" || text.length > 8192)
    return { settings: normalizeSettings(), source: "invalid", canSave: true };
  let r;
  try { r = JSON.parse(text); }
  catch { return { settings: normalizeSettings(), source: "invalid", canSave: true }; }
  if (!record(r))
    return { settings: normalizeSettings(), source: "invalid", canSave: true };
  if (r.schema === 1) {
    return {
      settings: normalizeSettings({
        volumes: { master: r.volume }, subtitles: r.subtitles
      }),
      source: "migrated-v1", canSave: true
    };
  }
  if (r.schema !== 2)
    return { settings: normalizeSettings(), source: "unsupported", canSave: false };
  return { settings: normalizeSettings(r), source: "v2", canSave: true };
}
function writeSettings(storage, settings) {
  try {
    storage.setItem("garden.audio.v2", JSON.stringify(normalizeSettings(settings)));
    return { saved: true };
  } catch {
    return { saved: false, reason: "storage-unavailable" };
  }
}
function sliderGain(percent) {
  if (!Number.isFinite(percent) || percent < 0 || percent > 100)
    throw new RangeError("slider must be finite and within 0..100");
  return percent === 0 ? 0 : 10 ** ((-60 + 0.6 * percent) / 20);
}
function outputGain(settings, category, baseGain = 1) {
  if (!CHANNELS.includes(category) || category === "master")
    throw new RangeError("invalid audio category");
  if (!Number.isFinite(baseGain) || baseGain < 0 || baseGain > 1)
    throw new RangeError("baseGain must be within 0..1");
  const s = normalizeSettings(settings);
  return s.muted ? 0 :
    baseGain * sliderGain(s.volumes.master) * sliderGain(s.volumes[category]);
}
const CUES = Object.freeze({
  instruction: Object.freeze({
    category: "dialogue", kind: "dialogue", priority: 3, durationMs: 4000,
    text: "Mai: Hãy xoay van màu xanh có hình giọt nước.",
    visual: "instruction-card", pulseMs: 0
  }),
  filled: Object.freeze({
    category: "effects", kind: "sound", priority: 3, durationMs: 3000,
    text: "[Máy bơm] Bình nước đã đầy.",
    visual: "full-tank-label", pulseMs: 40
  }),
  watered: Object.freeze({
    category: "effects", kind: "sound", priority: 2, durationMs: 1800,
    text: "[Nước chảy vào chậu]",
    visual: "watered-icon", pulseMs: 25
  }),
  birds: Object.freeze({
    category: "ambience", kind: "sound", priority: 1, durationMs: 2000,
    text: "[Chim hót ở vòm cây]",
    visual: null, pulseMs: 0
  })
});
function validEvent(e) {
  return record(e) && typeof e.id === "string" && e.id.length > 0 &&
    e.id.length <= 80 && typeof e.scene === "string" &&
    typeof e.cue === "string" && own(CUES, e.cue) &&
    Number.isSafeInteger(e.atMs) && e.atMs >= 0 &&
    e.atMs <= Number.MAX_SAFE_INTEGER - 4000;
}
function feedbackPlan(event, settings, capabilities = {}) {
  if (!validEvent(event)) throw new TypeError("invalid semantic event");
  const s = normalizeSettings(settings), cue = CUES[event.cue];
  const captionEnabled = cue.kind === "dialogue" ? s.subtitles : s.soundCaptions;
  return {
    id: event.id,
    scene: event.scene,
    audio: { cue: event.cue, category: cue.category,
      gain: outputGain(s, cue.category), atMs: event.atMs },
    caption: captionEnabled ? {
      id: event.id, scene: event.scene, kind: cue.kind, priority: cue.priority,
      text: cue.text, startMs: event.atMs, endMs: event.atMs + cue.durationMs
    } : null,
    visual: s.visualCues && cue.visual ? {
      token: cue.visual, style: s.reducedMotion ? "static" : "gentle",
      atMs: event.atMs
    } : null,
    haptic: s.haptics && capabilities.haptics === true && cue.pulseMs > 0
      ? { durationMs: cue.pulseMs, atMs: event.atMs } : null
  };
}
class FeedbackSession {
  constructor(scene, seenLimit = 64) {
    if (typeof scene !== "string" || !scene ||
        !Number.isInteger(seenLimit) || seenLimit < 1 || seenLimit > 4096)
      throw new TypeError("invalid session options");
    this.scene = scene;
    this.seenLimit = seenLimit;
    this.seen = new Set();
  }
  emit(event, settings, capabilities) {
    if (!validEvent(event)) return { accepted: false, reason: "invalid" };
    if (event.scene !== this.scene) return { accepted: false, reason: "stale-scene" };
    if (this.seen.has(event.id)) return { accepted: false, reason: "duplicate" };
    this.seen.add(event.id);
    if (this.seen.size > this.seenLimit)
      this.seen.delete(this.seen.values().next().value);
    return { accepted: true, plan: feedbackPlan(event, settings, capabilities) };
  }
  reset(scene) {
    if (typeof scene !== "string" || !scene) throw new TypeError("invalid scene");
    this.scene = scene;
    this.seen.clear();
    return { clearCaptions: true, clearVisuals: true, cancelHaptics: true };
  }
}
class CaptionBoard {
  constructor(scene, capacity = 8, visibleLimit = 2) {
    if (typeof scene !== "string" || !scene ||
        !Number.isInteger(capacity) || capacity < 1 || capacity > 128 ||
        !Number.isInteger(visibleLimit) || visibleLimit < 1 || visibleLimit > capacity)
      throw new TypeError("invalid board options");
    this.scene = scene;
    this.capacity = capacity;
    this.visibleLimit = visibleLimit;
    this.items = [];
    this.nowMs = 0;
    this.sequence = 0;
    this.dropped = 0;
  }
  tick(nowMs) {
    if (!Number.isFinite(nowMs) || nowMs < this.nowMs)
      throw new RangeError("presentation clock must be monotonic");
    this.nowMs = nowMs;
    this.items = this.items.filter(c => c.endMs > nowMs);
  }
  offer(caption, nowMs) {
    this.tick(nowMs);
    if (caption === null) return { queued: false, reason: "disabled" };
    const c = caption;
    if (!record(c) || c.scene !== this.scene || typeof c.id !== "string" ||
        typeof c.text !== "string" || c.text.length === 0 || c.text.length > 280 ||
        !["dialogue", "sound"].includes(c.kind) ||
        !Number.isInteger(c.priority) || c.priority < 1 || c.priority > 3 ||
        !Number.isFinite(c.startMs) || !Number.isFinite(c.endMs) ||
        c.startMs < 0 || c.endMs <= c.startMs)
      return { queued: false, reason: "invalid" };
    if (c.endMs <= nowMs) return { queued: false, reason: "expired" };
    if (this.items.some(x => x.id === c.id))
      return { queued: false, reason: "duplicate" };
    if (this.items.length === this.capacity) {
      // Lowest priority, then newest arrival, is the eviction candidate.
      let worst = 0;
      for (let i = 1; i < this.items.length; i++) {
        const a = this.items[i], b = this.items[worst];
        if (a.priority < b.priority ||
            (a.priority === b.priority && a.sequence > b.sequence)) worst = i;
      }
      this.dropped++;
      if (c.priority <= this.items[worst].priority)
        return { queued: false, reason: "capacity" };
      this.items.splice(worst, 1);
    }
    this.items.push({ ...c, sequence: this.sequence++ });
    return { queued: true };
  }
  applySettings(settings) {
    const s = normalizeSettings(settings);
    this.items = this.items.filter(c =>
      c.kind === "dialogue" ? s.subtitles : s.soundCaptions);
  }
  visible(nowMs) {
    this.tick(nowMs);
    return this.items
      .filter(c => c.startMs <= nowMs)
      .sort((a, b) => b.priority - a.priority ||
        a.startMs - b.startMs || a.sequence - b.sequence)
      .slice(0, this.visibleLimit).map(c => ({ ...c }));
  }
  reset(scene) {
    if (typeof scene !== "string" || !scene) throw new TypeError("invalid scene");
    this.scene = scene;
    this.items = [];
    // Clock remains monotonic across scene changes.
  }
}

let checks = 0;
function check(condition, message) {
  checks++;
  if (!condition) throw new Error("check failed: " + message);
}
function near(actual, expected, message) {
  check(Math.abs(actual - expected) < 1e-10, message);
}
function rejects(fn, message) {
  let thrown = false;
  try { fn(); } catch { thrown = true; }
  check(thrown, message);
}
function event(id, cue, atMs = 0, scene = "garden") {
  return { id, cue, atMs, scene };
}
const defaults = normalizeSettings();
check(defaults.subtitles && defaults.soundCaptions, "text defaults");
check(!defaults.haptics, "haptics opt-in");
const bad = normalizeSettings({
  volumes: { master: 200, music: -20, dialogue: "100", ui: NaN },
  haptics: "true", textScale: Infinity, backgroundOpacity: -1
});
check(bad.volumes.master === 100 && bad.volumes.music === 0, "clamp");
check(bad.volumes.dialogue === 90 && bad.volumes.ui === 65, "numeric only");
check(!bad.haptics && bad.textScale === 1.25, "typed fallback");
check(bad.backgroundOpacity === 0, "opacity clamp");
check(JSON.stringify(normalizeSettings(defaults)) === JSON.stringify(defaults),
  "normalization idempotent");
for (let p = 0; p <= 100; p++) {
  check(sliderGain(p) >= 0 && sliderGain(p) <= 1, "gain range");
  if (p > 0) check(sliderGain(p) >= sliderGain(p - 1), "gain monotonic");
}
near(sliderGain(50), 10 ** (-30 / 20), "midpoint is -30 dB");
near(outputGain({ volumes: { master: 80, dialogue: 100 } }, "dialogue", 0.8),
  0.8 * 10 ** (-12 / 20), "master applied once");
check(outputGain({ muted: true }, "dialogue") === 0, "mute exact zero");
check(outputGain({ volumes: { effects: 0 } }, "effects") === 0, "category zero");
rejects(() => sliderGain(NaN), "invalid gain input");
rejects(() => outputGain({}, "master"), "no master as leaf");
const old = readSettings('{"schema":1,"volume":30,"subtitles":false}');
check(old.source === "migrated-v1" && old.settings.volumes.master === 30,
  "migration master");
check(!old.settings.subtitles && old.settings.soundCaptions, "migration text axes");
check(readSettings("{").source === "invalid", "corrupt JSON");
check(!readSettings('{"schema":99}').canSave, "future schema preserved");
check(readSettings("x".repeat(8193)).source === "invalid", "bounded load");
let saved = "";
check(writeSettings({ setItem(k, v) { saved = k + ":" + v; } }, defaults).saved,
  "save success");
check(saved.startsWith("garden.audio.v2:"), "save key");
check(!writeSettings({ setItem() { throw new Error("quota"); } }, defaults).saved,
  "save failure reported");
const silent = feedbackPlan(event("s", "filled"), { muted: true }, {});
check(silent.audio.gain === 0 && silent.caption !== null && silent.visual !== null,
  "mute does not delete information");
check(silent.haptic === null, "no haptic by default");
const h = feedbackPlan(event("h", "filled"), { haptics: true }, { haptics: true });
check(h.haptic.durationMs === 40, "explicit haptic support");
check(feedbackPlan(event("h2", "filled"), { haptics: true }, {}).haptic === null,
  "unsupported haptic is optional");
const onlySpeech = feedbackPlan(event("sp", "instruction"),
  { subtitles: true, soundCaptions: false }, {});
const noSoundText = feedbackPlan(event("so", "filled"),
  { subtitles: true, soundCaptions: false }, {});
check(onlySpeech.caption !== null && noSoundText.caption === null, "text axes");
check(feedbackPlan(event("v", "filled"), { visualCues: false }, {}).visual === null,
  "visual opt-out");
check(feedbackPlan(event("r", "filled"), {}, {}).visual.style === "static",
  "reduced-motion static");
rejects(() => feedbackPlan(event("u", "unknown"), {}, {}), "unknown cue");
const session = new FeedbackSession("garden", 4);
check(session.emit(event("same", "filled"), {}, {}).accepted, "first delivery");
check(session.emit(event("same", "filled"), {}, {}).reason === "duplicate",
  "dedup before fan-out");
check(session.emit(event("x", "filled", 0, "old"), {}, {}).reason === "stale-scene",
  "scene guard");
for (let i = 0; i < 10; i++) session.emit(event("n" + i, "birds"), {}, {});
check(session.seen.size === 4, "bounded dedup memory");
check(session.emit(event("same", "filled"), {}, {}).accepted,
  "old id may recur beyond retained window");
const reset = session.reset("shed");
check(reset.cancelHaptics && reset.clearCaptions && session.seen.size === 0,
  "scene cleanup command");
const board = new CaptionBoard("garden", 2, 1);
const plan = (id, cue, at = 0) => feedbackPlan(event(id, cue, at), {}, {}).caption;
check(board.offer(plan("bird", "birds"), 0).queued, "queue ambient");
check(board.offer(plan("water", "watered"), 0).queued, "queue action");
check(board.offer(plan("full", "filled"), 0).queued, "priority evicts ambient");
check(board.dropped === 1 && board.items.length === 2, "bounded caption queue");
check(board.visible(100)[0].id === "full", "highest priority visible");
check(board.offer(plan("more", "watered"), 100).reason === "capacity",
  "equal low priority refused");
check(board.dropped === 2, "overflow observable");
check(board.offer(plan("full", "filled"), 100).reason === "duplicate",
  "duplicate active caption");
check(board.visible(1800).length === 1, "half-open expiry");
check(board.visible(3000).length === 0, "all expired");
rejects(() => board.visible(2999), "clock reversal");
const future = new CaptionBoard("garden", 3, 2);
future.offer(plan("later", "instruction", 1000), 0);
check(future.visible(999).length === 0, "not early");
check(future.visible(1000).length === 1, "start inclusive");
future.applySettings({ subtitles: false });
check(future.visible(1100).length === 0, "toggle clears active speech");
future.applySettings({ subtitles: true });
check(future.visible(1200).length === 0, "no replay after toggle");
future.reset("shed");
check(future.offer(plan("late", "filled"), 1200).reason === "invalid",
  "old scene rejected");
const stress = new CaptionBoard("garden", 8, 2);
for (let i = 0; i < 1000; i++) {
  const c = plan("f" + i, i % 2 ? "birds" : "filled", 0);
  stress.offer(c, 0);
  check(stress.items.length <= 8, "stress capacity");
  check(stress.visible(0).length <= 2, "stress visible bound");
}
console.log(JSON.stringify({
  checks,
  dialogueGainAt80: Number(outputGain(
    { volumes: { master: 80, dialogue: 100 } }, "dialogue", 0.8).toFixed(6)),
  silentCaption: silent.caption.text,
  selectedAt100: "full",
  stressDropped: stress.dropped,
  hardwareCalled: false
}, null, 2));

```

### 9.2. Kết quả mẫu và cách đọc

Khi chạy đầy đủ, chương trình in:

```json
{
  "checks": 2252,
  "dialogueGainAt80": 0.200951,
  "silentCaption": "[Máy bơm] Bình nước đã đầy.",
  "selectedAt100": "full",
  "stressDropped": 992,
  "hardwareCalled": false
}
```

Những con số này là kết quả kiểm thử mô hình:

- 2.252 phép kiểm tra gồm chuẩn hóa, đường gain, lưu giả, phân nhánh phản hồi, cảnh/ID và giới hạn bảng caption.
- `dialogueGainAt80` khớp phép tính Master -12 dB, gain nội dung 0.8.
- `silentCaption` chứng minh trong mô hình, mute âm thanh không tự hủy thông tin chữ.
- `selectedAt100` là ID của caption ưu tiên cao nhất trong ca kiểm tra ở 100 ms.
- 1.000 yêu cầu vào bảng sức chứa 8 làm 992 mục bị từ chối/thay thế do sức chứa trong ca stress này. Nó không đo tốc độ đọc, số frame hay thời gian CPU.
- `hardwareCalled=false` nhắc rằng không hề có thiết bị âm thanh/rung được sử dụng.

Số lượng assertion không phải điểm đánh giá khả năng tiếp cận. Một nghìn lần kiểm tra số phần tử không thay được một lần phát hiện chữ bị HUD che trong bản build thật.

### 9.3. Đọc code theo trách nhiệm

**Chuẩn hóa cài đặt.** `normalizeSettings` luôn tạo đối tượng mới với danh sách trường đã biết; không nhập mọi thuộc tính từ payload. Nó giữ giá trị số trong miền và từ chối ép chuỗi thành boolean. Cờ `"false"` không trở thành true chỉ vì chuỗi không rỗng.

**Đọc dữ liệu cũ.** Schema 1 chỉ có âm lượng tổng và phụ đề; hàm chuyển sang schema 2, giữ các trục mới ở mặc định. Đối với schema không hỗ trợ, mô hình trả mặc định để phiên hiện tại có giá trị hợp lệ nhưng cấm tự ghi đè. Nếu người chơi muốn reset, UI cần nêu rõ đó là hành động chủ động; hàm lưu tự nó không xác minh `canSave`, host phải giữ ranh giới này.

**Lập kế hoạch.** `feedbackPlan` không gọi callback audio để sinh chữ. Cả bốn nhánh đến từ catalog. `muted` chỉ thay gain; `subtitles` và `soundCaptions` điều khiển hai loại văn bản độc lập.

**Chống lặp.** `FeedbackSession.emit` kiểm tra scene trước khi nhớ ID. Sự kiện cũ không làm bẩn tập ID của cảnh mới. Cửa sổ giữ bị giới hạn; test cố ý cho thấy ID quá cũ có thể được chấp nhận lại, để tránh hiểu sai độ bảo đảm.

**Bảng caption.** `offer` kiểm tra dữ liệu, hết hạn và sức chứa. `visible` tạo mảng mới đã sắp thứ tự, không thay mảng nội bộ bằng một thứ tự ngẫu nhiên theo lời gọi render. Bộ đếm `sequence` giải quyết hòa cho các timestamp giống nhau.

**Thay đổi cài đặt.** `applySettings` xóa các mục thuộc loại vừa bị tắt. Bật lại không làm chúng tái xuất. Mẫu chưa có hệ thoại hiện hành để khôi phục phần câu đang nói; đó là một yêu cầu tích hợp riêng, không phải lỗi cần che bằng cách phát lại mọi ID.

### 9.4. Những giới hạn nên giữ trong tài liệu nguyên mẫu

Nếu chuyển mẫu vào dự án, ghi ít nhất các giới hạn sau cho nhóm:

1. Timestamp đã cùng miền, không thực hiện đồng bộ audio context hay bù độ trễ thiết bị.
2. Văn bản catalog tĩnh, chưa có font shaping, xuống dòng, đo kích thước và dịch nội dung.
3. Không xử lý đầy đủ narration, screen reader hoặc voice chat.
4. Tập ID có cửa sổ hữu hạn; không có giao thức mạng chống phát lại lâu dài.
5. Capability rung là đầu vào giả, không xác nhận motor đã thực hiện.
6. Chưa làm mượt gain thật, chưa đo click/pop, clipping hoặc độ dễ nghe.
7. Bảng ưu tiên có thể che thông tin khi tải cao; cần thiết kế nhịp nội dung và đường xem lại.
8. `writeSettings` minh họa hợp đồng adapter, chưa có cô lập hồ sơ nhiều người dùng hay xung đột cloud save.
9. Catalog được tin cậy; nếu nguồn khác có thể cung cấp đối tượng tùy ý, cần thêm một lớp xác thực riêng phù hợp bề mặt đó.
10. Không có kết luận chứng nhận, pháp lý hoặc y tế nào từ kết quả mô hình.

## 10. Tích hợp vào engine và kiểm tra bằng trải nghiệm thật

### 10.1. Audio adapter: một người sở hữu mỗi gain

Khi dùng đồ thị bus thực, xác định nơi áp dụng user volume trong sơ đồ route. Đánh dấu Master và từng nhóm, rồi theo một voice từ source tới output. Nếu một hệ thống mixer snapshot và một menu cùng viết vào một AudioParam, cần phân tách user gain khỏi gain sáng tạo hoặc có một bộ tổng hợp đích duy nhất.

Ví dụ về phân trách nhiệm:

- User settings quyết định `userMusicGain`.
- Hệ thoại yêu cầu `musicDuckGain`.
- Cảnh chuyển yêu cầu `sceneFadeGain`.
- Bộ mix tổng hợp ba thành phần theo chính sách, không để ba callback lần lượt ghi đè cùng một giá trị.

Thay gain đột ngột có thể tạo bước nhảy tín hiệu. Web Audio có hệ automation trên `AudioParam`; khi triển khai ramp bị gián đoạn, cần hủy/giữ lịch cũ đúng ngữ nghĩa thay vì giả định `.value` luôn là giá trị đã nghe tại thời điểm đó. Kiểm tra API được hỗ trợ trong môi trường mục tiêu và cả trường hợp gain về 0. [W3C Web Audio Recommendation 2021: AudioParam](https://www.w3.org/TR/2021/REC-webaudio-20210617/#AudioParam)

Bài không kèm đoạn adapter gọi API để tránh đánh đồng một hàm số học đã kiểm thử với một mixer đã chạy. Phần tích hợp cần test nghe có kiểm soát, route thật và phát hiện lỗi backend.

### 10.2. Renderer: đo vùng chứ không chỉ đếm ký tự

Đối với caption board, renderer nhận danh sách mục đang hoạt động và cài đặt text. Nó cần xác định:

- Vị trí panel không che tương tác trọng yếu trong từng bố cục màn hình.
- Kích thước chữ theo thiết bị, scale và khoảng xem dự kiến.
- Cách gắn speaker label, tone có ý nghĩa và hướng nguồn mà không lộ thông tin không được phép.
- Trường hợp hai mục dài cùng hiện, khác biệt phông và bản dịch.
- Hành vi khi mở menu, xem mục tiêu, xem lại hội thoại hoặc đổi độ phân giải.

Không dùng `aria-live` cho mọi tiếng chim chỉ vì đó là cách nhanh nhất có lời đọc. Dồn thông báo liên tục có thể khiến thông tin quan trọng khó theo dõi. Hệ đọc giao diện cần phân loại mức ưu tiên, tránh đọc lặp và được kiểm thử với công nghệ hỗ trợ mục tiêu. Renderer canvas cũng không tự trở thành cây ngữ nghĩa cho công nghệ hỗ trợ chỉ vì đã có text trong một đối tượng JavaScript.

### 10.3. Adapter rung/hình: kiểm tra lần cuối trước khi thực hiện

Một kế hoạch có thể được tạo khi rung đang bật, nhưng đến lúc thực hiện người chơi đã tắt. Vì vậy, cổng thực hiện cần kiểm tra:

1. Scene/thế hệ vẫn khớp.
2. Tùy chọn hiện hành vẫn cho phép.
3. Trang/ứng dụng đang ở trạng thái được phép phản hồi.
4. Thời điểm chưa quá cũ theo chính sách.
5. Thiết bị và API còn sẵn sàng.
6. Yêu cầu không bị hủy bởi đổi menu, mất focus, đổi thiết bị hoặc thoát cảnh.

Nếu bất kỳ điều kiện nào sai, bỏ phản hồi phụ trợ và ghi lý do kỹ thuật ngắn nếu cần debug. Không tự bật lại tính năng. Với visual cue, xóa instance cũ và token liên quan; với rung, gọi đường hủy của adapter, không chỉ xóa phần tử trong mảng JavaScript.

### 10.4. Ma trận kiểm thử tối thiểu cho nguyên mẫu này

| Trạng thái thử | Kết quả cần quan sát | Mô hình đã kiểm tra? | Còn phải kiểm tra ở bản build? |
|---|---|---|---|
| Master mute, caption bật | Loa im theo lựa chọn; trạng thái bình vẫn có chữ/nhãn | Chỉ gain và plan | Route, tail, mọi source thực |
| Music bằng 0, Dialogue còn | Hướng dẫn không bị kéo xuống theo nhạc | Độc lập gain số học | Routing và nội dung thu thật |
| Chỉ bật phụ đề lời thoại | Câu Mai có chữ; không có caption chim | Có | Nhãn, bố cục và bản dịch |
| Không có motor rung | Có thể hoàn thành tưới mà không cần rung | Plan trả null | Thiết bị, UI báo lựa chọn không hỗ trợ |
| Tắt rung sau khi lên lịch | Không có pulse trễ bật lại | Chưa, host phải hủy | Callback và hành vi thiết bị |
| Scale chữ lớn nhất | Đọc đủ, không che nút/tín hiệu cần | Không | Render, font và HUD thật |
| Lưu cài đặt thất bại | Thông báo chưa lưu, phiên hiện tại vẫn dùng được | Adapter giả | Kho lưu thật và ngắt kết nối |
| Tải lại cùng bản đồ | Callback thế hệ trước không phát gì | Scene guard cơ bản | Token mọi adapter và hàng đợi |
| Dồn nhiều caption | Mất mục được phát hiện; không âm thầm mất mục tiêu | Giới hạn/sort | Nhịp đọc, ưu tiên nội dung và đường xem lại |
| Tắt hoàn toàn audio | Hiểu hướng dẫn và trạng thái cốt lõi | Không chứng minh toàn tuyến | Đi trọn nhiệm vụ không dựa vào nghe |

“Đi trọn nhiệm vụ không dựa vào nghe” trong bảng là một ca sản phẩm cụ thể. Nó không thay thế việc đánh giá các cách chơi khác, công nghệ hỗ trợ hay nhu cầu khác nhau.

### 10.5. Thu thập bằng chứng mà không thu thông tin nhạy cảm không cần thiết

Để debug, có thể ghi mã cue, scene-generation, lý do bỏ và số mục chờ. Tránh ghi toàn văn lời thoại người chơi, nội dung voice chat, thông tin sức khỏe hoặc suy đoán khuyết tật.

Một biên bản hữu ích có thể nêu:

- Build, nền tảng, thiết bị đầu vào/đầu ra và ngôn ngữ.
- Snapshot cài đặt do người thử đồng ý chia sẻ.
- Bước tái hiện và trạng thái mong đợi.
- Quan sát được: câu nào bị che, lúc nào mất mục hoặc điều khiển nào không tới được.
- Giới hạn: chưa thử phần nào và không suy rộng kết quả.

Khi mời người chơi đánh giá, mô tả nhiệm vụ và quyền dừng/đổi cài đặt. Không bắt họ dùng mức âm khó chịu hoặc tiếp tục với hiệu ứng gây khó chịu để “hoàn thành mẫu test”. Hỏi thông tin họ muốn chia sẻ, không yêu cầu một chẩn đoán để coi phản hồi là hợp lệ.

## 11. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra | Hướng sửa cụ thể |
|---|---|---|---|
| Tắt SFX làm mất chữ “bình đầy” | Caption gắn vào callback voice đã phát | Mute SFX và theo trace sự kiện | Phát từ sự kiện ngữ nghĩa đã được lọc |
| Master 80 khiến thoại nhỏ quá dự kiến | Gain tổng hợp và bus đều nhân Master | So sánh đường route với công thức | Chỉ một nơi áp dụng mỗi user gain |
| Kéo một thanh làm đổi nhiều nhóm | Các UI cùng trỏ vào một biến | Đổi Music, đọc toàn bộ snapshot | Tách trường, binding và test độc lập |
| “Tắt” vẫn còn tiếng nền | Một source bypass bus hoặc tail chưa dừng | Solo từng route, kiểm tra instance còn sống | Đưa source vào route đúng; định nghĩa fade/mute tail |
| Phụ đề bật nhưng không hiểu ai nói | Thiếu người nói/ngữ cảnh cần | Xem cảnh không có audio | Bổ sung label đã biên soạn; không chỉ đổi màu |
| Thấy caption phòng chưa khám phá | Đăng ký toàn bộ thế giới | Tạo sự kiện ở nguồn không liên quan | Lọc thông tin được phép trước fan-out |
| Mỗi lần gửi lại lại rung | Chống lặp chỉ nằm trong bảng caption | Gửi cùng ID hai lần | Dedup trước khi chia tất cả các kênh |
| Vừa tắt rung lại có một pulse muộn | Callback giữ snapshot cũ | Lên lịch rồi đổi cài đặt trước lúc chạy | Hủy token và kiểm tra cờ hiện hành tại dispatch |
| Tải lại cảnh phát lại cue cũ | Scene chỉ dùng tên bản đồ, không có thế hệ | Reload cùng bản đồ trước callback | Dùng mã thế hệ và dọn mọi adapter |
| Lưu thất bại nhưng UI nói đã lưu | Tin vào nhấn nút thay vì kết quả ghi | Dùng adapter ném lỗi | Phân biệt applied/saved và báo đúng |
| Bản cũ ghi đè cài đặt bản mới | Không kiểm tra schema | Đọc payload schema 99 | Chặn tự lưu, chỉ reset bằng lựa chọn rõ ràng |
| Chữ bị cắt dù số mục chỉ bằng 2 | Nhầm số mục với số dòng/diện tích | Scale lớn nhất, câu dịch dài | Đo layout, sửa nội dung/ngắt đoạn, kiểm tra HUD |
| Hai caption quan trọng cạnh tranh | Quá nhiều thông tin cùng hạn | Theo trace priority và thời gian | Sửa nhịp cảnh, cho xem lại, không chỉ tăng queue |
| Chỉ có màu hoặc rung truyền trạng thái | Đường thay thế cũng là điểm phụ thuộc đơn | Tắt rung, bỏ phân biệt màu trong ca thử | Thêm chữ/hình có nghĩa và thử nhiệm vụ |
| Stress test xanh nên công bố “đã đạt tiếp cận” | Suy từ logic sang trải nghiệm | Liệt kê hạng mục chưa thử | Đánh giá UI/thiết bị/người chơi; mô tả đúng phạm vi |

Một lỗi có thể có nhiều nguyên nhân. Bảng là điểm bắt đầu cho ca học tập, không phải chẩn đoán mọi engine. Giữ trace ngắn đủ cho ranh giới cần điều tra thay vì ghi toàn bộ dữ liệu phiên.

## 12. Bài thực hành

Mỗi bài dưới là một ca **độc lập**, trừ những bước ghi rõ nối tiếp trong cùng bài. Dùng đúng đường cong và giá trị mặc định ở mục 9. Không yêu cầu phát âm thanh hoặc rung thiết bị thật.

### Bài 1 — Chuẩn hóa và giữ đúng nghĩa của boolean

Truyền vào `normalizeSettings`:

- `volumes.master=140`;
- `volumes.music=-10`;
- `volumes.dialogue="80"` là chuỗi;
- `haptics="false"` là chuỗi;
- `subtitles=false` là boolean;
- `textScale=3`;
- `backgroundOpacity=NaN`.

Ghi giá trị kết quả của bảy trường đó, cờ `soundCaptions` và chứng minh chuẩn hóa lần nữa không đổi kết quả. Vì sao `Boolean("false")` không phù hợp để nhập cài đặt?

**Sản phẩm:** đối tượng kết quả rút gọn và assertion idempotence.

### Bài 2 — Tính gain và phân biệt mute với ẩn chữ

Trong ca mới, Master=75, Effects=50, gain nội dung=0.5; các lựa chọn khác ở mặc định.

1. Tính gain đầu ra của voice Effects.
2. Đổi riêng Music sang 100; gain Effects có thay không?
3. Bật `muted=true`, lập kế hoạch cue `filled` ở 0 ms. Gain, caption và visual ra sao?
4. Vì sao kết quả không chứng minh bản mix không clipping khi nhiều nguồn cộng lại?

**Sản phẩm:** một kết quả số tới sáu chữ số thập phân và ba kết luận có lý do.

### Bài 3 — Các đường phản hồi không bật tắt hộ nhau

Với `subtitles=false`, `soundCaptions=true`, `visualCues=false`, `haptics=true`; capability rung=true. Các trường khác ở mặc định.

Lập kế hoạch độc lập cho `instruction` và `filled`, mỗi cue có ID khác nhau tại 0 ms. Cho biết có caption, visual và haptic không. Sau đó với riêng `filled`, thay capability thành đối tượng rỗng; điều gì đổi?

Cuối cùng mô tả host phải làm gì nếu người chơi tắt rung sau khi plan được tạo nhưng trước khi thực hiện.

**Sản phẩm:** bảng hai cue, một biến thể không hỗ trợ và hợp đồng hủy.

### Bài 4 — Tranh chỗ và biên hết hạn

Board mới: scene `garden`, capacity=3, visibleLimit=2. Các thao tác **nối tiếp nhau trong bài này**:

1. Ở now=0, offer lần lượt caption của `birds`, `watered`, `instruction`, đều at=0 và ID riêng.
2. Ở now=1.000, offer `filled` có at=1.000 và ID mới.
3. Cũng now=1.000, offer thêm `watered` có at=1.000, ID khác tất cả.
4. Đọc visible ở now=1.000, 1.800 và 4.000.

Mục nào bị thay ở bước 2? Mục bước 3 có nhận không? dropped bằng bao nhiêu? Ghi hai cue được chọn ở 1.000 và giải thích vì sao ở 4.000 không còn mục nào.

**Sản phẩm:** trace sức chứa và kết quả tại ba mốc.

### Bài 5 — Giới hạn chống lặp và vòng đời

Session mới `garden:1`, seenLimit=2; mọi sự kiện dùng `filled`, `atMs=0` và scene đó. Nhận lần lượt ID A, B, A, C, A. Ghi accepted/reason từng bước và tập ID cuối.

Sau đó reset sang `garden:2`, gửi lại A mang scene cũ. Có được nhận không? Liệt kê ba việc adapter phải thực hiện theo kết quả reset.

Trong ca riêng, tạo `CaptionBoard("garden", 3, 2)`, offer caption của `instruction` với ID `future`, scene `garden`, atMs=1.000 tại now=0; các trường khác lấy từ catalog. Tắt subtitles ở now=500 rồi bật ở now=600 ms. Theo mẫu nó có tự hiện ở 1.000 không? Nếu muốn hiện câu đang nói sau khi bật, cần dữ liệu từ đâu?

**Sản phẩm:** trace thứ tự, không gọi đây là exactly-once toàn phiên.

### Bài 6 — Dữ liệu lưu và khoảng trống kiểm thử

Ba ca độc lập:

- A: đọc JSON `{"schema":1,"volume":50,"subtitles":false}`.
- B: đọc JSON `{"schema":99}`.
- C: lưu với adapter có `setItem` luôn ném lỗi.

Ghi source/canSave hoặc saved tương ứng. Trong C, UI có thể nói gì mà không gây hiểu lầm?

Trong ca mới, lấy caption của cue `filled` với ID `too-long`, scene `garden`, atMs=0 bằng `feedbackPlan`, thay riêng text thành chuỗi 281 ký tự ASCII rồi offer tại now=0 vào `CaptionBoard("garden", 3, 2)` trống. Mẫu nhận hay từ chối, dropped có tăng không? Cuối cùng đề xuất ba ca bằng bản build thật mà 2.252 assertion chưa thể kết luận thay.

**Sản phẩm:** kết quả logic và kế hoạch đánh giá có giới hạn rõ.

<details>
<summary>Đáp án và lập luận để tự đối chiếu sáu bài tập</summary>

**Bài 1.** Master=100, Music=0, Dialogue=90 do chuỗi không phải số; Haptics=false do chuỗi không phải boolean; Subtitles=false; TextScale=2; BackgroundOpacity=0.85 do NaN không hữu hạn. SoundCaptions=true. Các trường đã hợp lệ nên chuẩn hóa lần hai giống lần một. Chuỗi không rỗng `"false"` có truthiness true; ép bằng Boolean sẽ làm ngược ý nghĩa.

**Bài 2.** Master cho -15 dB, Effects cho -30 dB. Gain là \(0.5\times10^{-45/20}\approx0.002811707\), làm tròn sáu chữ số là 0.002812. Đổi Music không đổi Effects. Mute cho gain=0, nhưng caption của filled còn và visual là nhãn static theo mặc định. Gain mỗi voice không chặn tổng nhiều voice vượt headroom; còn phụ thuộc nội dung và phối trộn.

**Bài 3.** instruction không caption vì phụ đề tắt, không visual và không haptic vì pulse=0. filled có caption âm thanh, không visual, có kế hoạch rung 40 ms. Capability rỗng làm nhánh haptic=null, nhánh khác không đổi. Tắt rung phải hủy yêu cầu chờ/đang chạy; callback kiểm tra cài đặt và scene-generation hiện hành trước dispatch. Chỉ đổi plan mới chưa đủ.

**Bài 4.** Ở 1.000 ms ba mục cũ chưa hết hạn; birds priority=1 bị filled priority=3 thay. Bảng còn watered đầu, instruction và filled. watered mới priority=2 bằng mức thấp nhất còn lại, nên bị từ chối; dropped=2. Ở 1.000 chọn instruction trước, filled sau vì cùng priority=3 nhưng instruction bắt đầu sớm hơn. Ở 1.800 watered đầu hết hạn; hai mục priority=3 vẫn được chọn. Instruction kết thúc tại 4.000; filled bắt đầu 1.000, dài 3.000 nên cũng kết thúc tại 4.000. Khoảng sống nửa mở loại cả hai đúng mốc đó.

**Bài 5.** A nhận; B nhận; A lặp bị duplicate; C nhận và đẩy A; A nhận lại và đẩy B. Tập cuối theo thứ tự chèn: C, A. Sau reset, scene cũ bị stale-scene dù tập ID đã xóa. Adapter xóa captions, xóa visuals và hủy haptics theo yêu cầu; audio/preview cũ cũng phải theo chính sách vòng đời host. Board xóa mục thoại đang chờ khi tắt; bật lại không tái tạo, nên không tự hiện. Muốn khôi phục câu còn diễn ra, cần snapshot thoại/timeline hiện hành và đường resync, không phát lại cả sự kiện.

**Bài 6.** A: migrated-v1, canSave=true, Master=50, Subtitles=false, trục mới mặc định và SoundCaptions=true. B: unsupported, canSave=false; không tự ghi đè schema 99. C: saved=false, reason=storage-unavailable. Nếu host đã áp dụng trong phiên, UI có thể nói “Đã áp dụng cho phiên này; chưa lưu được”. Caption 281 đơn vị mã bị invalid; dropped không tăng vì chỉ đo sức chứa. Ba ca build thật: chữ scale lớn không che tương tác; đi trọn nhiệm vụ khi tắt audio; hủy rung trên thiết bị khi đổi cài đặt. Ghi kết quả cụ thể, không suy thành chứng nhận từ một vòng thử.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao caption không nên phụ thuộc vào việc voice được cấp kênh phát?
2. Master=50 trong mẫu có nghĩa gain=0.5 không? Công thức nào quyết định?
3. Tắt phụ đề lời thoại khác tắt caption âm thanh thế nào?
4. Vì sao một biểu tượng nhấp nháy hoặc rung chưa đủ thay một hướng dẫn nhiều bước?
5. dropped=0 cho biết điều gì và không cho biết điều gì?
6. Tại sao tải lại cùng tên bản đồ mà không đổi thế hệ có thể cho callback cũ sống lại?
7. Vì sao dùng mặc định để chạy phiên không đồng nghĩa được ghi đè dữ liệu schema mới hơn?
8. Cần những lớp bằng chứng nào trước khi mô tả khả năng tiếp cận của sản phẩm?

Trả lời bằng tình huống khu vườn, không chỉ tên hàm. Nếu dùng “luôn luôn” hoặc “tất cả”, hãy chỉ ra miền áp dụng và trường hợp ngoài mô hình.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Caption không phụ thuộc voice.** Sự kiện bình đầy vẫn có ý nghĩa khi loa bị mute hoặc backend từ chối voice. Tạo chữ từ sự kiện ngữ nghĩa đã xác nhận và lọc liên quan; nếu lấy callback phát âm làm nguồn duy nhất, người chơi mất thông tin đúng lúc họ tắt âm.
2. **Master=50 không phải gain=0.5.** Công thức mẫu cho mức dB là `-60 + 0.6 × 50 = -30`, nên gain biên độ là `10^(-30/20) ≈ 0.031623`. Đó là đường điều khiển được chọn cho ca học tập, không phải kết luận về độ lớn cảm nhận.
3. **Hai cờ phục vụ hai loại nội dung.** Tắt phụ đề lời thoại loại chữ của cue `instruction` do Mai nói; caption `filled` vẫn còn nếu `soundCaptions=true`. Nếu chỉ một cờ âm thầm tắt cả hai, lựa chọn giao diện không còn khớp hành vi.
4. **Một pulse không mang đủ câu hướng dẫn.** Rung hoặc nhấp nháy đơn lẻ không nói rõ cần xoay van nào hay theo thứ tự gì, đồng thời thiết bị hoặc người chơi có thể không dùng được kênh đó. Giữ văn bản/nội dung có nghĩa và đường xem lại; phản hồi phụ trợ phải cho tắt, không tăng hiệu ứng để che thiếu thông tin.
5. **`dropped=0` chỉ là bằng chứng về bộ đếm sức chứa của mô hình.** Nó cho biết chưa có mục bị loại do đầy theo chính sách này; mục sai, đã hết hạn hoặc bị tắt không tăng bộ đếm. Nó cũng không chứng minh chữ dễ đọc, hiển thị đủ lâu, không bị HUD che hay người chơi hoàn thành nhiệm vụ.
6. **Tên cảnh không phải danh tính lần tải.** Nếu cùng dùng `garden`, callback tạo trước reload có thể còn khớp tên cảnh và bị nhận như mới. Dùng scene-generation khác, từ chối thế hệ cũ và thực sự hủy/xóa đầu ra tại mọi adapter; chỉ xóa tập ID không ngăn callback thiết bị.
7. **Giá trị chạy được không cấp quyền ghi đè.** Schema 99 có thể chứa dữ liệu mà mã schema 2 chưa hiểu. Mặc định giúp phiên hiện tại hoạt động, còn `canSave=false` bảo vệ dữ liệu mới hơn; reset phải là lựa chọn rõ ràng của người chơi, không là tác dụng phụ khi mở menu.
8. **Cần nhiều lớp bằng chứng và phạm vi kết luận.** Mô hình kiểm tra gain, cài đặt, lịch và sức chứa; bản build kiểm tra route/audio, layout, focus và hủy đầu ra trên nền tảng mục tiêu. Sau đó đánh giá nhiệm vụ với các cách chơi và công nghệ hỗ trợ phù hợp, người tham gia có quyền đổi cài đặt hoặc dừng. Mô tả từng kết quả và phần chưa thử; không đổi 2.252 assertion thành chứng nhận khả năng tiếp cận.

</details>

## 14. Checklist nghiệm thu

- [ ] Mỗi nhóm âm thanh có định nghĩa route, tên UI và một chủ sở hữu user gain.
- [ ] Master=0 và mute cho gain=0; backend thật không có source vô tình đi vòng.
- [ ] Giảm Music không kéo giảm Dialogue do binding sai.
- [ ] Sự kiện đã được lọc liên quan trước fan-out; adapter không tăng tiến độ gameplay.
- [ ] Cùng ID trong cửa sổ giữ không lặp audio, chữ, hình hoặc rung.
- [ ] Hai loại caption có công tắc độc lập, xóa mục đang hiện/chờ đúng khi tắt.
- [ ] Timestamp, pause, đổi cảnh và hết hạn có hợp đồng kiểm thử tại biên.
- [ ] Bảng caption có giới hạn/lý do từ chối; thông tin nhiệm vụ có đường xem lại.
- [ ] Rung/visual phụ trợ có opt-out; callback cũ không vượt qua lựa chọn mới.
- [ ] Dữ liệu lưu có schema; lỗi ghi và phiên bản chưa biết không bị che giấu.
- [ ] Chữ/điều khiển được kiểm tra trên build với bố cục, ngôn ngữ và đầu vào mục tiêu.
- [ ] Thử bằng người chơi có quyền dừng, mô tả đúng phạm vi và không thu thông tin thừa.

Một kết luận sau khi chỉ chạy code bài này là: “Mô hình điều khiển qua các ca gain, cài đặt, sự kiện và sức chứa đã nêu; chưa thử âm thanh, rung hoặc render thật.” Sau tích hợp, bổ sung kết quả quan sát thực tế. Đừng thay bằng “hệ thống đã hoàn toàn accessible”.

## 15. Tài liệu tham khảo

Các nguồn được đối chiếu khi soạn bài. Chúng giải thích khái niệm/hướng dẫn/API; không chứng nhận giá trị mặc định, thời lượng pulse, hàng đợi hay chương trình khu vườn. Số liệu và ca thực hành là mô hình giảng dạy tự xây dựng.

1. [Microsoft XAG 104 — Subtitles and captions](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-104-subtitles-captions): phạm vi lời thoại và thông tin âm thanh bằng chữ.
2. [Microsoft XAG 105 — Audio accessibility](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-105-audio-accessibility): điều khiển các nhóm đầu ra âm thanh.
3. [W3C — Understanding SC 1.2.2: Captions (Prerecorded)](https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html): caption cho media ghi sẵn; không lấy một tiêu chí kết luận toàn trò chơi.
4. [W3C — Understanding SC 1.4.2: Audio Control](https://www.w3.org/WAI/WCAG22/Understanding/audio-control.html): điều khiển âm thanh tự phát trên web.
5. [W3C Web Audio API, Recommendation 17-06-2021 — AudioParam](https://www.w3.org/TR/2021/REC-webaudio-20210617/#AudioParam): mốc đặc tả cố định cho gain automation; kiểm tra thêm hỗ trợ thực tế nền tảng đang dùng.
6. [W3C — Vibration API](https://www.w3.org/TR/vibration/): phạm vi/điều kiện rung web. Bản tra cứu là Candidate Recommendation Draft ngày 21-05-2026, không bảo đảm hỗ trợ mọi trình duyệt hay motor.
