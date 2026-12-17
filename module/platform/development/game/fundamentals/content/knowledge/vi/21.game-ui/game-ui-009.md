# Kiểm tra khả năng đọc và độ rõ trong tình huống chơi thực tế

> **Trọng tâm bài học:** Kiểm chứng giao diện trong tình huống chơi có nhiệm vụ cụ thể, thay vì suy khả năng đọc từ ảnh tĩnh hoặc thời gian click. **Nguyên tắc cốt lõi:** Tách bằng chứng phần mềm, chất lượng trình bày và điều con người thực sự hiểu; giữ rõ mẫu số, quyền từ chối/dừng cùng giới hạn của mọi kết luận.

## Mục tiêu học tập

Sau khi thực hành, người học có thể:

- Tách lỗi **không thấy**, **không đọc được**, **không hiểu** và **không thao tác được** thay vì gom tất cả thành “UI khó dùng”.
- Viết một nhiệm vụ đo được trong bối cảnh chơi, có kết quả đúng, điều kiện bắt đầu, thời hạn và cách ghi nhận trợ giúp.
- Chọn ma trận kiểm tra bao phủ chữ tiếng Việt, màn hình hẹp, chữ lớn, nền chuyển động và kênh phản hồi bị tắt.
- Thu thời điểm xuất hiện ở tầng trình bày mà không đánh đồng với lúc con người nhìn thấy hoặc hiểu thông tin.
- Phân tích dữ liệu có lần dừng, lần không dựng được UI, phản hồi sai và nhiều điều kiện thử mà không che mất mẫu số.
- Viết báo cáo lỗi có build, đường tái hiện, bằng chứng, ảnh hưởng và cách kiểm tra lại.

## 1. Bối cảnh và phạm vi kiểm chứng

Một giao diện có thể rất gọn trong cửa sổ thiết kế nhưng vẫn khiến người chơi chọn nhầm hạt giống khi camera đang di chuyển, hiệu ứng phủ lên bảng điều khiển và thông báo vừa xuất hiện. Một ảnh chụp tĩnh không cho biết người chơi có nhận ra thông tin đúng lúc, hiểu nó đúng và thực hiện được hành động hay không.

Bài này đặt giao diện vào vòng kiểm chứng: xác định quyết định cần hỗ trợ, tạo tình huống chơi có thể lặp lại, thu bằng chứng đúng tầng, phân tích cả thành công lẫn lần dừng và sửa một giả thuyết cụ thể. Phạm vi là kiểm tra giao diện của nguyên mẫu trò chơi, không phải chẩn đoán thị giác, tuyển chọn người chơi hay chứng nhận tiếp cận cho mọi đối tượng.

Cần biết HUD, bố cục thích ứng, focus và sự khác nhau giữa trạng thái gameplay với thông báo. Ví dụ chạy bằng JavaScript trên Node.js chỉ xử lý nhật ký và các khoảng thời gian. Nó không dựng chữ, mở âm thanh, đo thiết bị hoặc tổ chức thử nghiệm với người thật.

Trong bài, Vườn Nhỏ là trò chơi giả định: người chơi chọn hạt giống, tưới cây và nhận điểm khi mô phỏng xác nhận thao tác. Không cần tài khoản hay tài nguyên bên ngoài để chạy chương trình.

## 2. Bốn lớp của “rõ”: tìm nguyên nhân trước khi đổi kích thước chữ

### 2.1. Nhìn thấy không đồng nghĩa đọc và hiểu

Xét thông báo: **“Đã ghi 1 điểm — hạt giống đã được kiểm tra”**. Bốn câu hỏi khác nhau là:

| Lớp | Câu hỏi cần kiểm tra | Bằng chứng có ích | Điều bằng chứng đó chưa nói được |
| --- | --- | --- | --- |
| Nhận ra tín hiệu | Người chơi có phát hiện điều gì vừa thay đổi? | Chỉ đúng vùng đổi hoặc nói có thông báo mới | Có thể chỉ thấy chuyển động, chưa đọc chữ |
| Đọc nội dung | Đọc được đúng số và từ quan trọng? | Đọc lại “1 điểm” và “hạt giống” | Có thể đọc đúng nhưng hiểu nhầm là điểm dự kiến |
| Hiểu ý nghĩa | Biết điểm đã xác nhận hay còn đang chờ? | Giải thích rằng kết quả đã ghi trong lượt chơi | Chưa chứng minh điều hướng đến nút tiếp theo thành công |
| Hành động | Chọn được việc tiếp theo bằng thiết bị đang dùng? | Tưới đúng luống hoặc đóng bảng, quay lại chơi | Thành công có thể nhờ đoán, nhớ vị trí hoặc được hướng dẫn |

Một người chỉ đúng nút nhưng diễn giải sai trạng thái vẫn cần được ghi là vấn đề về ý nghĩa. Một người giải thích chính xác nhưng không tìm được focus gặp vấn đề điều khiển, không nhất thiết là lỗi câu chữ.

Không hỏi “có thấy rõ không?” rồi coi câu “có” là toàn bộ kết quả. Hãy hỏi một việc cụ thể, sau đó xem họ làm gì và giải thích điều gì.

### 2.2. Một kết quả chậm có nhiều nguyên nhân

Thời gian hoàn thành một nhiệm vụ có thể gồm:

\[
T_\text{toàn lượt} =
T_\text{UI chưa sẵn sàng}
+ T_\text{tìm và đọc}
+ T_\text{hiểu và quyết định}
+ T_\text{điều khiển}.
\]

Đây là mô hình để đặt câu hỏi, không phải cách lấy bốn con số từ một timestamp duy nhất. Chỉ ghi lúc giao đề và lúc nhấn nút thì không tự suy ra được thời gian đọc. Camera che bảng, bộ điều khiển chưa nhận input hoặc người chơi đọc đề lâu đều có thể làm thời gian tăng.

Vì vậy, ghi rõ nguồn của từng mốc, gọi đúng tên đại lượng thực sự đo được và dùng quan sát có sự đồng ý để tìm nguyên nhân khi cần. Không biến dự đoán về sự chú ý thành một sự kiện chắc chắn.

### 2.3. Bối cảnh chơi là một phần của đầu vào

Một nhãn trắng trên nền đen trong menu không giống nhãn đó trên ruộng cây sáng khi hiệu ứng phủ qua và người chơi vừa xoay camera. Đừng chỉ thay màu chữ. Hãy ghi:

- Nền thực tế và lớp nào có quyền vẽ lên UI.
- Độ dài thông điệp và việc hàng đợi có trì hoãn nó không.
- Camera đứng yên, chuyển động chậm hay vừa cắt cảnh.
- Focus, bảng modal và input đã đổi nút hay chưa.
- Mục tiêu gameplay nào đang cạnh tranh sự chú ý với bảng điều khiển.

Kiểm tra cần đủ giống lúc sử dụng để lỗi có cơ hội xuất hiện, nhưng đủ ổn định để tái hiện.

## 3. Từ phán xét thẩm mỹ sang nhiệm vụ có thể quan sát

### 3.1. Viết câu hỏi kiểm tra trước khi chuẩn bị cảnh

Câu hỏi mơ hồ: “HUD có đẹp và dễ hiểu không?”

Câu hỏi dùng được: “Sau khi luống 2 được xác nhận đã tưới, người chơi có phân biệt được kết quả đã ghi nhận với thông báo đang xử lý, trong khi tự điều khiển nhân vật bằng bàn phím không?”

Một nhiệm vụ nên có sáu thành phần:

| Thành phần | Ví dụ trong Vườn Nhỏ |
| --- | --- |
| Trạng thái đầu | Đứng cạnh luống 2, bộ đếm 0, chưa mở bảng |
| Việc cần làm | Chọn loại hạt mà bảng xác nhận đã kiểm tra |
| Thông tin cung cấp | Tên hạt và trạng thái trong UI; người điều phối không nhắc vị trí |
| Tiêu chí đúng | Gameplay ghi nhận đúng mã hạt, không chỉ chọn đúng ô UI |
| Điểm kết thúc | Chọn đúng, chọn sai kết thúc lượt, hết hạn hoặc yêu cầu dừng |
| Bằng chứng | Nhật ký, cấu hình build và ghi chú; ghi màn hình chỉ khi có đồng ý riêng |

Không dùng “hãy nhấn nút màu xanh ở góc phải” nếu điều đang kiểm là người chơi có hiểu nhãn và tự tìm hành động. Câu đó đã tiết lộ vị trí và kênh màu.

### 3.2. Ba nhiệm vụ để phân biệt ba vấn đề

**Nhiệm vụ A — nhận biết trạng thái:** Chọn hạt mà trò chơi đã xác nhận, không chọn hạt đang xử lý.

- Thành công: lựa chọn trùng trạng thái đã commit.
- Sai: chọn mục có vòng chờ vì tưởng vòng chờ nghĩa là đã xong.
- Hỏi sau lượt: “Thông tin nào khiến bạn nghĩ thao tác đã hoàn tất?”

**Nhiệm vụ B — điều hướng:** Từ lúc có bảng xác nhận, quay lại điều khiển nhân vật mà không dùng chuột.

- Thành công: đóng đúng bảng, focus trở về hợp lý, input gameplay không bị kẹt.
- Sai: focus biến mất hoặc nút xác nhận vừa đóng bảng vừa kích hoạt thao tác trong cảnh.
- Giới hạn: đây không phải bài đo tốc độ đọc chữ.

**Nhiệm vụ C — đọc thông tin trong cảnh:** Khi nhân vật đi chậm theo tuyến cố định, đọc số bình nước còn lại và quyết định có quay về trạm không.

- Thành công: nói đúng số và chọn hành động phù hợp.
- Sai: nhầm 8 với 3 hoặc bỏ qua đơn vị.
- Điều kiện kiểm soát: tốc độ camera, seed cảnh và thời điểm thông báo khác xuất hiện.

Không gộp ba nhiệm vụ vào một tỷ lệ. Có thể UI đọc tốt nhưng điều hướng hỏng, hoặc điều khiển tốt nhưng trạng thái bị hiểu sai.

### 3.3. Đặt ngưỡng dự án, không mượn danh tiêu chuẩn

Trong nguyên mẫu có thể đặt cổng kỹ thuật “không có dấu tiếng Việt bị cắt”, “không có focus vô hình” và “thông tin quyết định vẫn còn sau khi toast biến mất”. Đó là tiêu chí định danh rõ, có thể kiểm lại.

Thời hạn 3.000 ms sau ready trong dữ liệu thực hành bên dưới không nói mọi người phải đọc trong ba giây. Với thông tin không cần quyết định nhanh, cho xem lại hoặc giữ đến khi đóng có thể là giả thuyết hợp lý hơn việc ép hoàn thành nhanh.

Tương tự, 1,5 lần cỡ chữ, viewport 640 × 360 và mức bao phủ 95% trong chương trình chỉ là điểm kiểm của bài. Chúng không thay thế thông số nền tảng, không là mức tối thiểu phổ quát và không là chứng nhận tiếp cận.

## 4. Ma trận tình huống: thay đổi có mục đích

### 4.1. Phân biệt yếu tố, mức, điều kiện và lượt

- **Yếu tố:** chiều có thể tác động, ví dụ cỡ chữ.
- **Mức:** giá trị của yếu tố, ví dụ 100% hoặc 150%.
- **Điều kiện:** tổ hợp được đặt tên và đóng băng cho một lượt.
- **Lượt:** một người thực hiện một nhiệm vụ dưới một điều kiện.

Điều kiện `narrow` trong ví dụ đồng thời đổi viewport, cỡ chữ, grayscale và âm thanh. Nó dùng để phát hiện lỗi trong **một gói tình huống chịu tải**, không dùng để kết luận riêng cỡ chữ là nguyên nhân. Sau khi tìm lỗi, tách biến để điều tra.

| Nhóm kiểm | Điều kiện chủ động tạo | Câu hỏi |
| --- | --- | --- |
| Hình học | Màn hình hẹp, safe area có inset, cửa sổ đổi kích thước | Nhãn, số và nút đóng còn trong vùng dùng được? |
| Chữ | Tiếng Việt thật, chữ lớn, tên dài, số nhiều chữ số | Dấu trên/dưới đủ chỗ, có mất nghĩa vì cắt dòng? |
| Nền | Sáng, tối, hiệu ứng nhẹ, camera chuyển động | Bảng còn tách khỏi nền ở thời điểm bất lợi? |
| Thời gian | Toast đang chờ, thông báo liên tiếp, pause/resume | Thông tin còn đúng và xem lại được? |
| Kênh | Tắt âm thanh; grayscale để soi phụ thuộc màu | Ý nghĩa thiết yếu còn được truyền đạt? |
| Input | Bàn phím, tay cầm, touch theo nền tảng đích | Focus, nhãn nút và thao tác nhất quán? |

Grayscale là phép soi rủi ro phụ thuộc màu, không mô phỏng đầy đủ mọi dạng cảm nhận màu. Tắt âm thanh thử đường phản hồi không dựa âm thanh, không chứng minh UI dùng được khi không nhìn. Muốn đánh giá đường không thị giác cần kiểm kênh phù hợp và công nghệ hỗ trợ thực tế riêng.

### 4.2. Đường kiểm nhanh và đường khám phá

**Hồi quy kỹ thuật:** Chạy cùng seed và điểm quan sát sau mỗi thay đổi. Kiểm dấu cắt, số sai, focus ngoài màn hình, thông báo lặp và dữ liệu cũ. Cần ít ngẫu nhiên, tên build rõ.

**Khám phá với người chơi:** Giao việc gần cách chơi thực, không chỉ vị trí; quan sát giải thích và lỗi bất ngờ. Người tham gia có thể đổi cài đặt theo nhu cầu. Ghi thay đổi đó thay vì âm thầm đưa họ về mặc định.

Hồi quy xem lỗi đã biết có quay lại không. Người thật giúp phát hiện câu hỏi nhóm chưa nghĩ đến. Hai đường không thay thế nhau.

### 4.3. Thứ tự thử và hiệu ứng học

Người chơi làm lần thứ hai có thể nhanh hơn vì nhớ vị trí. Nếu ai cũng thử A trước rồi B, B có thể tốt hơn dù UI không đổi.

Với thử nội bộ nhỏ, có thể chia thứ tự A→B và B→A, ghi thứ tự, dùng nhiệm vụ tương đương và tách lượt tập khỏi lượt phân tích. Không giả vờ cách này loại hết sai lệch. Cùng một người có nhiều lượt không trở thành nhiều con người độc lập.

Báo số người, số lượt và phạm vi cấu hình. Đừng viết “90% người chơi” nếu dữ liệu là 9/10 lượt của một người.

## 5. Tổ chức buổi kiểm tra tôn trọng người tham gia

Trước khi thu dữ liệu, giải thích đang kiểm UI, không chấm năng lực cá nhân. Cho biết có thể dừng bất kỳ lúc nào, cách dừng và dữ liệu định ghi. Đồng ý làm nhiệm vụ không tự động là đồng ý ghi âm hay ghi màn hình.

Trong nguyên mẫu:

- Dùng mã người tham gia thay tên thật trong log kỹ thuật.
- Không thu chẩn đoán sức khỏe, địa chỉ, tài khoản hoặc thông tin nhạy cảm không cần cho câu hỏi.
- Hỏi cách họ muốn điều khiển và cấu hình, không buộc công bố tình trạng cá nhân.
- Cho dùng các cài đặt hỗ trợ vốn cần và ghi cấu hình thực.
- Có nút hoặc phím dừng rõ; không yêu cầu “cố thêm cho đủ mẫu”.
- Không cố tạo chớp, rung, tiếng lớn hoặc tình huống khó chịu để đo giới hạn.
- Dùng cảnh vô hại, ngắn và dễ kết thúc.
- Chốt cách lưu, người truy cập và thời điểm xóa trước buổi thử.

Khi có yêu cầu dừng, kết thúc lượt và lưu `stopped` nếu vẫn phù hợp quyền dùng dữ liệu. Không ghi thất bại hoặc hỏi thêm để ép có một đáp án đúng/sai. Nếu người tham gia rút quyền dùng dữ liệu, xử lý theo thỏa thuận, không giữ lại vì chương trình cần đủ mẫu.

Giao thức bài này không phải tư vấn pháp lý hay mẫu đồng ý đầy đủ cho mọi tổ chức. Áp dụng yêu cầu riêng của đơn vị trước khi mời người tham gia.

## 6. Quan sát chữ và phản hồi trong bản chạy thật

### 6.1. Kiểm dấu và khung chữ, không chỉ chuỗi tồn tại

Một key dịch trả đúng chuỗi chưa chứng minh font dựng đúng. Với câu:

> Đã ghi 1 điểm — hạt giống đã được kiểm tra

Kiểm ít nhất:

1. Đủ dấu của “Đã”, “điểm”, “giống”, “được”, “kiểm”.
2. Dấu không bị cắt bởi line box, panel clip hoặc safe area.
3. “Đ” và “đ” đúng hình, không thành ô vuông.
4. Khoảng trắng và gạch ngăn cách không làm dòng quá dài.
5. Khi chữ lớn và hẹp, xuống dòng còn giữ số điểm và ý nghĩa “đã”.
6. Nút đóng và bộ đếm không bị đẩy ra ngoài vùng cuộn.
7. Font dự phòng không làm baseline nhảy giữa các từ.

Lưu ảnh ở viewport đích với font thật của build. Có thể chuẩn hóa Unicode để phát hiện khác biệt dữ liệu, nhưng `.normalize("NFC")` hay đếm code point không đo chiều rộng chữ. Nội dung ngôn ngữ đúng vẫn cần renderer và font thực để xác minh.

Trong Godot 4, cấu hình font/cỡ chữ thuộc theme hoặc override cụ thể. Khi kiểm bản xuất, xác nhận tài nguyên font đã đóng gói và được node đích dùng, không chỉ nhìn editor. [Using Fonts](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_using_fonts.html) là nguồn đối chiếu thao tác.

### 6.2. Tương phản là một phép đo, không phải toàn bộ khả năng đọc

Dùng công cụ tương phản để phát hiện chữ/nền yếu. Với nền chuyển động hoặc panel trong suốt, kiểm các vị trí và thời điểm bất lợi; không lấy một điểm tối đẹp nhất làm đại diện.

WCAG có tiêu chí tương phản cho nội dung web và cách phân biệt cỡ chữ. Dùng [giải thích của W3C](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) đúng phạm vi UI web. Không đổi máy móc giá trị font engine sang phân loại CSS, và không gọi trò chơi “đạt WCAG” chỉ vì đo một cặp màu.

Để điều tra, thử panel nền, độ dày nét, khoảng dòng hoặc thứ bậc có kiểm soát. Chữ to hơn nhưng cắt mất nhãn có thể làm tình hình xấu hơn.

### 6.3. Kiểm rõ nghĩa và focus giữa nhiều kênh

Với xác nhận điểm, không dùng mỗi màu xanh hoặc tiếng “ting”. Cho nội dung đọc được, biểu tượng có nghĩa, bộ đếm và kênh hỗ trợ phù hợp. Kiểm âm thanh tắt xem xác nhận còn hiểu được. Muốn hỗ trợ người không nhìn màn hình cần kiểm kênh phi thị giác riêng; hai dấu hiệu thị giác không thay thế nó.

[XAG 103](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) hướng dẫn bổ sung kênh thông tin. Việc chọn kênh vẫn cần kiểm cụ thể. Rung là tùy chọn, không được giả định mọi thiết bị có.

Sau khi mở bảng, hỏi hành động nào sẽ nhận nút xác nhận. Nếu người chơi không biết vì focus chỉ đổi màu rất nhẹ, thử viền hoặc nền rõ hơn rồi kiểm lại. [XAG 113](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling) hỗ trợ nguyên tắc giữ chỉ báo focus nhìn thấy. Biến `focusedId` đúng trong log không chứng minh viền đã thực sự xuất hiện.

## 7. Hợp đồng đo: callback không phải “người chơi đã thấy”

### 7.1. Các mốc có nghĩa khác nhau

| Mốc | Nguồn phù hợp | Điều được khẳng định |
| --- | --- | --- |
| `beginMs` | Bộ điều phối bắt đầu nhiệm vụ | Đề được giao theo giao thức |
| `readyMs` | Adapter báo dựng UI lần đầu | Phần mềm báo cue vào pipeline/khung theo nghĩa adapter |
| Khoảng cue đầy đủ | Geometry đã xác minh hoặc phân tích khung hình | Toàn bộ cue nằm trong vùng hiển thị theo phương pháp công bố |
| Phản hồi | Input xác nhận hoặc người điều phối ghi đáp án | Có phản hồi, chưa biết lúc bắt đầu đọc |
| `endMs` | Kết thúc lượt | Đúng/sai/hết hạn/dừng đã ghi |

Adapter có thể báo lúc layout, gửi lệnh vẽ hoặc callback sau frame. Chọn một nghĩa, ghi rõ, không đổi giữa các build. Không từ đó suy ra độ trễ quét màn hình, ánh sáng tới mắt hay nhận thức. Nếu cần đo độ trễ vật lý, dùng quy trình và công cụ riêng; chương trình dưới không làm.

### 7.2. Một miền đồng hồ cho một lượt

Mốc trong một lượt dùng cùng đồng hồ đơn điệu, origin và đơn vị ms. Trong browser có thể dùng `performance.now()` cho thời lượng nội bộ; không trộn trực tiếp với `Date.now()`, giờ server hay tick mô phỏng. [High Resolution Time](https://www.w3.org/TR/hr-time-3/) mô tả đồng hồ không phụ thuộc chỉnh giờ hệ thống; tài liệu hiện là dự thảo và độ phân giải thực có thể bị giới hạn.

Nếu chuyển worker/context, xác minh phép đổi origin hoặc ghi mốc tại một nơi. String `clockId` chỉ nêu nguồn dự kiến; không tự chứng minh adapter không dùng sai clock.

Pause gameplay không làm dừng đồng hồ đánh giá bí mật. Nếu xin ngưng giữa lượt, kết thúc là dừng hoặc dùng giao thức pause riêng. Không trừ pause sau khi xem kết quả để làm số đẹp.

### 7.3. Khoảng hiển thị và biên thời gian

Khoảng `[a, b)` nghĩa cue đầy đủ từ `a` tới trước `b`. Nhiều log chồng nhau phải lấy hợp, không cộng trùng.

Ví dụ:

- `[100, 800)` và `[500, 1.100)` có bao phủ 1.000 ms, không phải 1.300 ms.
- Lượt ready 100, kết thúc 1.100 có cửa sổ sau ready dài 1.000 ms.
- Cue bị cắt từ 600 đến 800: khoảng đầy đủ là `[100, 600)` và `[800, 1.100)`, bao phủ 800/1.000.
- Đáp án đúng dù cue bị cắt có thể nhờ nhớ hoặc đoán. Không sửa dữ liệu cho khớp kết quả.

Bao phủ là **cờ điều tra tình trạng trình bày**, không phải thời gian nhìn/đọc. Nếu không thu geometry, đừng tự điền toàn khoảng là nhìn thấy; pipeline thực phải báo thiếu bằng chứng. Fixture bài tập khai báo khoảng để kiểm thuật toán. Trong schema rút gọn bên dưới, `fullCueSpans: []` của lượt đã ready có nghĩa đã xác minh không có khoảng cue đầy đủ, **không** có nghĩa chưa đo. Chưa có nguồn đo thì không gán mảng rỗng cho xong; cần bổ sung trạng thái coverage-unknown và bỏ riêng phép tính coverage, hoặc giữ batch đó ngoài analyzer này cho tới khi hợp đồng được mở rộng. Không được đổi `readyMs` thành null chỉ vì thiếu geometry.

### 7.4. Đúng, sai, hết hạn, dừng và không sẵn sàng

- `completed`: phản hồi đúng trong thời hạn.
- `wrong`: phản hồi sai kết thúc lượt.
- `timeout`: kết thúc đúng deadline.
- `stopped`: chủ động kết thúc, không chấm thất bại.
- `readyMs: null`: không có xác nhận sẵn sàng; báo riêng, không đổ thành lỗi đọc.

Trong giao thức này, đúng **tại deadline** vẫn là hoàn thành; timeout có `endMs === deadlineMs`. Muốn dùng quy tắc khác cần đổi hợp đồng và kiểm thử cùng lúc, không đổi mẫu số sau khi nhìn kết quả.

Lượt có ready và không dừng gọi là `evaluable`. Tên chỉ phục vụ phân tích nhiệm vụ, không phải bằng chứng đủ về tiếp cận. Nếu khung hình hỏng, lượt vẫn có trong báo cáo và tạo cờ UI; không loại âm thầm để tăng tỷ lệ.

## 8. Ví dụ hoàn chỉnh: kiểm bảng xác nhận hạt giống của Vườn Nhỏ

### 8.1. Đầu vào và đầu ra

Build `garden-ui-17` có nhiệm vụ `confirm-seed`: phân biệt mục đang kiểm tra với mục đã chấp nhận, rồi chọn đúng hạt. Bộ đếm chỉ tăng sau sự kiện gameplay xác nhận.

| Profile | Viewport | Cỡ chữ tương đối | Chế độ màu | Âm thanh | Input |
| --- | --- | --- | --- | --- | --- |
| `base` | 1.280 × 720 | 1,0 | Bình thường | Không tắt | Bàn phím |
| `narrow` | 640 × 360 | 1,5 | Grayscale | Tắt | Bàn phím |

Cả hai dùng seed `garden-seed-7`. Đây là cấu hình giả lập thử bộ phân tích, không là đo người thật. Deadline mỗi dòng là 3.100 ms từ origin 0; ready thường 100 ms. Phần sau ready của một lượt hết hạn thường dài 3.000 ms.

Đầu ra tách theo **build + task + condition**, kèm:

- Số lượt và số mã người.
- Lượt dừng và lượt không ready.
- Mẫu số nhiệm vụ.
- Đúng, sai, hết hạn, hoàn thành không trợ giúp.
- Trung vị chờ ready.
- Trung vị và P90 **chỉ của lượt hoàn thành**, cùng số lượng dùng.
- Số lượt bao phủ cue đầy đủ dưới ngưỡng chẩn đoán.

### 8.2. Vì sao thiết kế như vậy?

1. **Tách ready lag khỏi phản hồi:** UI hiện trễ khác việc mất thời gian quyết định; chỉ số sau ready vẫn gồm đọc, hiểu và điều khiển.
2. **Giữ mọi loại kết thúc:** dừng không là thất bại, thiếu ready không là lỗi đọc, nhưng cả hai phải thấy trong bảng.
3. **Không trộn profile dưới một tên:** dòng có chữ 150% nhưng vẫn gọi `base` bị từ chối để tránh gộp sai điều kiện.
4. **Gộp khoảng chồng:** nhiều nguồn geometry có thể báo cùng cue, không được tạo bao phủ hơn 100%.
5. **Không suy font từ độ dài:** không renderer/font thì không thể kiểm dấu và clipping.
6. **Xác thực toàn batch:** dòng sai không được tạo báo cáo nửa bộ khiến người đọc tưởng đầy đủ.

### 8.3. Luồng kiểm và ngoại lệ

```mermaid
flowchart TD
    A["Chốt nhiệm vụ, build và điều kiện"] --> B{"Đồng ý và đã rõ quyền dừng?"}
    B -->|"Không"| P["Không thu lượt; tôn trọng từ chối"]
    B -->|"Có"| C["Giao nhiệm vụ; mở lượt cùng clock"]
    C --> D{"Có xác nhận UI sẵn sàng?"}
    D -->|"Có"| E["Thu input, trợ giúp, khoảng cue"]
    D -->|"Không, đến hạn"| F["Giữ lượt không ready; điều tra hệ thống"]
    E --> G{"Muốn dừng?"}
    G -->|"Có"| H["Kết thúc stopped; không chấm thất bại"]
    G -->|"Không"| I["Ghi đúng, sai hoặc timeout"]
    F --> J["Xác thực toàn bộ batch"]
    H --> J
    I --> J
    J --> K{"Dữ liệu và cấu hình hợp lệ?"}
    K -->|"Không"| L["Sửa nguồn ghi; không đoán dữ liệu"]
    K -->|"Có"| M["Tách nhóm; báo mẫu số và giới hạn"]
    M --> N["Tái hiện nguyên nhân; sửa một giả thuyết"]
    N --> O["Hồi quy kỹ thuật rồi kiểm lại nhiệm vụ"]
```

Không đồng ý thì không bắt đầu thu lượt. Sơ đồ rút gọn quyền đó ở B, không yêu cầu người tham gia phải đi vào nhánh dừng để từ chối.

Nhánh cần có: UI không ready phải điều tra hệ thống; cue cắt dù trả lời đúng vẫn mở lỗi; dừng không là sai; lệch origin phải cách ly thay vì lấy trị tuyệt đối thời lượng âm; profile mâu thuẫn phải sửa định danh thay vì chọn ngẫu nhiên.

## 9. Chương trình chạy được: phân tích mà không bịa kết quả người thật

### 9.1. Cách chạy và giới hạn

Cần Node.js có module tích hợp `node:assert/strict`. Sao chép toàn bộ block JavaScript vào `readability-audit.cjs` trong thư mục thực hành của bạn, chạy `node readability-audit.cjs`. Chương trình không truy cập mạng, camera/microphone hoặc thu dữ liệu người dùng.

Tám dòng `rows` được tự tạo. Nhãn `synthetic` có trong từng nhóm đầu ra. Gọi `analyzeBatch(rows, "observed")` chỉ đổi nhãn nguồn, không thể biến fixture thành đo thật. Nhóm chịu trách nhiệm nguồn gốc nhật ký, quyền thu và xác minh adapter.

Schema đóng từ chối field thừa/thiếu, timestamp không hữu hạn, ID lượt trùng, khoảng ngoài cửa sổ và profile mâu thuẫn. Đây là bộ phân tích trong bộ nhớ, không có lưu bền, phân quyền, nhập file hay giới hạn dung lượng cho sản phẩm.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const check = (ok, message = "check") => { assert.ok(ok, message); checks++; };
const eq = (a, b) => { assert.deepEqual(a, b); checks++; };
const rejects = fn => { assert.throws(fn); checks++; };
const clone = x => JSON.parse(JSON.stringify(x));

function objectKeys(x, keys, name) {
  if (x === null || typeof x !== "object" || Array.isArray(x)) {
    throw new Error(name + ": object required");
  }
  const got = Object.keys(x).sort();
  const wanted = [...keys].sort();
  if (JSON.stringify(got) !== JSON.stringify(wanted)) {
    throw new Error(name + ": unknown or missing field");
  }
}
function finite(x, name) {
  if (!Number.isFinite(x) || x < 0) throw new Error(name + ": finite >= 0 required");
}
function integer(x, min, name) {
  if (!Number.isSafeInteger(x) || x < min) throw new Error(name + ": invalid integer");
}
function nonempty(x, name) {
  if (typeof x !== "string" || x.trim() === "") throw new Error(name + ": text required");
}
function median(values) {
  if (!values.length) return null;
  const a = [...values].sort((x, y) => x - y);
  const m = Math.floor(a.length / 2);
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
}
function nearestRank(values, p) {
  if (!(p > 0 && p <= 1)) throw new Error("p outside (0,1]");
  if (!values.length) return null;
  const a = [...values].sort((x, y) => x - y);
  return a[Math.ceil(a.length * p) - 1];
}
function unionDuration(spans) {
  const a = spans.map(s => [...s]).sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  if (!a.length) return 0;
  let [from, to] = a[0], total = 0;
  for (const [x, y] of a.slice(1)) {
    if (x <= to) to = Math.max(to, y);
    else { total += to - from; from = x; to = y; }
  }
  return total + to - from;
}
const PROFILE_KEYS = [
  "viewportW", "viewportH", "textScale", "grayscale",
  "audioMuted", "input", "scene"
];
function validateProfile(p) {
  objectKeys(p, PROFILE_KEYS, "profile");
  integer(p.viewportW, 1, "viewportW");
  integer(p.viewportH, 1, "viewportH");
  if (!Number.isFinite(p.textScale) || p.textScale <= 0) throw new Error("textScale");
  if (typeof p.grayscale !== "boolean" || typeof p.audioMuted !== "boolean") throw new Error("mode");
  nonempty(p.input, "input");
  nonempty(p.scene, "scene");
}
const ROW_KEYS = [
  "id", "person", "build", "task", "condition", "clockId", "profile",
  "beginMs", "readyMs", "deadlineMs", "endMs", "outcome",
  "helpCount", "wrongActions", "fullCueSpans"
];
function validateTrial(r) {
  objectKeys(r, ROW_KEYS, "trial");
  for (const k of ["id", "person", "build", "task", "condition", "clockId"]) nonempty(r[k], k);
  validateProfile(r.profile);
  for (const k of ["beginMs", "deadlineMs", "endMs"]) finite(r[k], k);
  if (!(r.deadlineMs > r.beginMs)) throw new Error("empty trial window");
  if (r.endMs < r.beginMs || r.endMs > r.deadlineMs) throw new Error("terminal outside trial");
  if (!["completed", "wrong", "timeout", "stopped"].includes(r.outcome)) throw new Error("outcome");
  integer(r.helpCount, 0, "helpCount");
  integer(r.wrongActions, 0, "wrongActions");
  if (r.readyMs !== null) {
    finite(r.readyMs, "readyMs");
    if (r.readyMs < r.beginMs || r.readyMs > r.endMs) throw new Error("ready order");
  }
  if (["completed", "wrong"].includes(r.outcome) && r.readyMs === null) throw new Error("response without ready");
  if (r.outcome === "timeout" && r.endMs !== r.deadlineMs) throw new Error("timeout must end at deadline");
  if (!Array.isArray(r.fullCueSpans)) throw new Error("fullCueSpans");
  if (r.readyMs === null && r.fullCueSpans.length) throw new Error("exposure without ready");
  for (const span of r.fullCueSpans) {
    if (!Array.isArray(span) || span.length !== 2) throw new Error("span pair");
    const [a, b] = span;
    finite(a, "span start"); finite(b, "span end");
    if (!(a < b) || a < r.readyMs || b > r.endMs) throw new Error("span outside exposure window");
  }
}
function analyzeBatch(rows, evidenceMode) {
  if (!["synthetic", "observed"].includes(evidenceMode)) throw new Error("evidence label required");
  if (!Array.isArray(rows)) throw new Error("rows");
  const seen = new Set(), profiles = new Map();
  // Validate the entire input before producing any group/result.
  for (const r of rows) {
    validateTrial(r);
    if (seen.has(r.id)) throw new Error("duplicate trial id");
    seen.add(r.id);
    const groupKey = JSON.stringify([r.build, r.task, r.condition]);
    const fingerprint = JSON.stringify(PROFILE_KEYS.map(k => r.profile[k]));
    if (profiles.has(groupKey) && profiles.get(groupKey) !== fingerprint) {
      throw new Error("same condition id, different profile");
    }
    profiles.set(groupKey, fingerprint);
  }
  const groups = new Map();
  for (const r of rows) {
    const key = JSON.stringify([r.build, r.task, r.condition]);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(r);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([key, group]) => {
    const [build, task, condition] = JSON.parse(key);
    const stopped = group.filter(r => r.outcome === "stopped");
    const noReady = group.filter(r => r.readyMs === null);
    const evaluable = group.filter(r => r.readyMs !== null && r.outcome !== "stopped");
    const completed = evaluable.filter(r => r.outcome === "completed");
    const unassisted = completed.filter(r => r.helpCount === 0);
    const successTimes = completed.map(r => r.endMs - r.readyMs);
    const coverage = evaluable.map(r => {
      const windowMs = r.endMs - r.readyMs;
      return windowMs === 0 ? null : unionDuration(r.fullCueSpans) / windowMs;
    });
    return {
      evidenceMode, build, task, condition,
      trials: group.length,
      people: new Set(group.map(r => r.person)).size,
      stopped: stopped.length,
      noReady: noReady.length,
      evaluable: evaluable.length,
      completed: completed.length,
      wrong: evaluable.filter(r => r.outcome === "wrong").length,
      timeout: evaluable.filter(r => r.outcome === "timeout").length,
      unassistedCompleted: unassisted.length,
      completionFraction: evaluable.length ? completed.length / evaluable.length : null,
      unassistedFraction: evaluable.length ? unassisted.length / evaluable.length : null,
      wrongActionsAll: group.reduce((s, r) => s + r.wrongActions, 0),
      readyLagMedianMs: median(group.filter(r => r.readyMs !== null).map(r => r.readyMs - r.beginMs)),
      successfulDecisionMedianMs: median(successTimes),
      successfulDecisionP90Ms: nearestRank(successTimes, 0.9),
      successfulDecisionN: successTimes.length,
      fullCueCoverageBelow095: coverage.filter(x => x !== null && x < 0.95).length,
      zeroDecisionWindow: coverage.filter(x => x === null).length
    };
  });
}

const baseProfile = {
  viewportW: 1280, viewportH: 720, textScale: 1,
  grayscale: false, audioMuted: false, input: "keyboard", scene: "garden-seed-7"
};
const narrowProfile = {
  viewportW: 640, viewportH: 360, textScale: 1.5,
  grayscale: true, audioMuted: true, input: "keyboard", scene: "garden-seed-7"
};
function trial(id, condition, changes = {}) {
  const p = condition === "base" ? baseProfile : narrowProfile;
  return {
    id, person: "P-" + id, build: "garden-ui-17",
    task: "confirm-seed", condition, clockId: "mono-session-" + id,
    profile: { ...p },
    beginMs: 0, readyMs: 100, deadlineMs: 3100, endMs: 900,
    outcome: "completed", helpCount: 0, wrongActions: 0,
    fullCueSpans: [[100, 900]], ...changes
  };
}
// Entirely fabricated fixtures. Not measurements from people.
const rows = [
  trial("1", "base"),
  trial("2", "base", { endMs: 1100, helpCount: 1, wrongActions: 1, fullCueSpans: [[100, 1100]] }),
  trial("3", "base", { endMs: 700, outcome: "wrong", wrongActions: 1, fullCueSpans: [[100, 700]] }),
  trial("4", "base", { endMs: 3100, outcome: "timeout", fullCueSpans: [[100, 2100]] }),
  trial("5", "narrow", { endMs: 1500, fullCueSpans: [[100, 1500]] }),
  trial("6", "narrow", { endMs: 600, outcome: "stopped", fullCueSpans: [[100, 600]] }),
  trial("7", "narrow", { readyMs: null, endMs: 3100, outcome: "timeout", fullCueSpans: [] }),
  trial("8", "narrow", { readyMs: 200, endMs: 1000, fullCueSpans: [[200, 1000]] })
];
const before = JSON.stringify(rows);
const summary = analyzeBatch(rows, "synthetic");
eq(JSON.stringify(rows), before);
const b = summary.find(x => x.condition === "base");
const n = summary.find(x => x.condition === "narrow");
eq([b.trials, b.evaluable, b.completed, b.wrong, b.timeout], [4, 4, 2, 1, 1]);
eq([b.completionFraction, b.unassistedFraction], [0.5, 0.25]);
eq([b.successfulDecisionMedianMs, b.successfulDecisionP90Ms, b.fullCueCoverageBelow095], [900, 1000, 1]);
eq([n.trials, n.evaluable, n.completed, n.stopped, n.noReady], [4, 2, 2, 1, 1]);
eq([n.successfulDecisionMedianMs, n.successfulDecisionP90Ms], [1100, 1400]);
eq(unionDuration([[0, 10], [5, 15], [15, 20], [30, 40]]), 30);
eq(median([]), null);
eq(nearestRank([], 0.9), null);
eq(nearestRank([9, 1, 3], 0.9), 9);
rejects(() => nearestRank([1], 0));
rejects(() => analyzeBatch(rows, "unlabelled"));
rejects(() => analyzeBatch([...rows, rows[0]], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { readyMs: 1000 })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { endMs: 3101 })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { outcome: "timeout" })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { readyMs: null })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { fullCueSpans: [[50, 900]] })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { fullCueSpans: [[100, 901]] })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { extra: true })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { wrongActions: -1 })], "synthetic"));
rejects(() => analyzeBatch([trial("x", "base", { endMs: NaN })], "synthetic"));
const mismatched = clone(rows);
mismatched[1].profile.textScale = 2;
rejects(() => analyzeBatch(mismatched, "synthetic"));
const noReadyStop = trial("q", "base", { readyMs: null, endMs: 50, outcome: "stopped", fullCueSpans: [] });
eq(analyzeBatch([noReadyStop], "synthetic")[0].evaluable, 0);
eq(analyzeBatch([noReadyStop], "synthetic")[0].completionFraction, null);
const zero = trial("z", "base", { readyMs: 100, endMs: 100, fullCueSpans: [] });
eq(analyzeBatch([zero], "synthetic")[0].zeroDecisionWindow, 1);
const atDeadline = trial("d", "base", { endMs: 3100, fullCueSpans: [[100, 3100]] });
eq(analyzeBatch([atDeadline], "synthetic")[0].completed, 1);

// Invariance: timestamps shifted together preserve all durations and counts.
for (let i = 1; i <= 200; i++) {
  const shift = i * 7.25;
  const moved = rows.map(r => ({
    ...clone(r), beginMs: r.beginMs + shift,
    readyMs: r.readyMs === null ? null : r.readyMs + shift,
    deadlineMs: r.deadlineMs + shift, endMs: r.endMs + shift,
    fullCueSpans: r.fullCueSpans.map(([a, b]) => [a + shift, b + shift])
  }));
  eq(analyzeBatch(moved, "synthetic"), summary);
  eq(analyzeBatch([...moved].reverse(), "synthetic"), summary);
}
// Invariance: duplicated overlapping geometry spans do not double exposure.
for (let i = 1; i <= 100; i++) {
  const r = trial("overlap-" + i, "base", {
    endMs: 1100,
    fullCueSpans: [[100, 1100], [200, 800], [300, 700]]
  });
  const s = analyzeBatch([r], "synthetic")[0];
  eq(s.fullCueCoverageBelow095, 0);
}
console.log(JSON.stringify(summary, null, 2));
console.log("checks=" + checks);

```
### 9.2. Đọc đầu ra đúng mẫu số

Phần JSON in đủ các field. Các số chính phải là:

| Chỉ số | `base` | `narrow` |
| --- | --- | --- |
| Tổng lượt | 4 | 4 |
| Mã người trong fixture | 4 | 4 |
| Lượt dừng | 0 | 1 |
| Lượt không ready | 0 | 1 |
| Lượt có ready và không dừng | 4 | 2 |
| Hoàn thành | 2 | 2 |
| Kết thúc sai | 1 | 0 |
| Hết hạn trong nhóm evaluable | 1 | 0 |
| Hoàn thành không trợ giúp | 1 | 2 |
| Hoàn thành / evaluable | 2/4 | 2/2 |
| Không trợ giúp / evaluable | 1/4 | 2/2 |
| Trung vị ready lag | 100 ms | 100 ms |
| Trung vị sau ready của thành công | 900 ms | 1.100 ms |
| P90 gần nhất của thành công | 1.000 ms | 1.400 ms |
| Số thành công dùng tính thời gian | 2 | 2 |
| Lượt evaluable có bao phủ dưới 95% | 1 | 0 |

Dòng cuối chương trình là `checks=527`. Số này là số assertions của harness, không là số lượt người thật hay phép kiểm thị giác. Các vòng lặp timestamp và thứ tự chỉ kiểm tính bất biến của thuật toán.

`noReady` và `stopped` là hai cờ có thể cùng đúng trong một lượt. Ví dụ người tham gia dừng trước khi UI xuất hiện. Do đó không tính evaluable bằng cách lấy tổng trừ stopped rồi trừ noReady nếu không loại phần giao; chương trình lọc trực tiếp theo điều kiện.

`readyLagMedianMs` dùng mọi lượt có ready, kể cả lượt sau đó dừng; tên chỉ số nói đúng nguồn dữ liệu. `successfulDecisionMedianMs` chỉ dùng lượt hoàn thành. Nếu cần phân tích thời gian tới mọi loại kết thúc, phải thêm chỉ số được đặt tên khác, không tráo ý nghĩa của field hiện tại.

“Không trợ giúp” không có nghĩa “không từng làm sai”. Nó chỉ kiểm `helpCount === 0` trong các lượt hoàn thành; nếu muốn chỉ số hoàn thành sạch lỗi, cần thêm điều kiện `wrongActions === 0` và công bố mẫu số. Tránh đổi tên chỉ số để hứa nhiều hơn logic.

### 9.3. Vì sao không thể nói narrow tốt hơn?

Nhìn 2/2 so với 2/4 dễ đưa ra kết luận “bản hẹp tốt gấp đôi”. Kết luận đó không hợp lệ:

1. Toàn bộ là fixture, không phải quan sát.
2. `narrow` có một lần dừng và một lần không ready; chúng vẫn là tín hiệu quan trọng.
3. Hai điều kiện đổi nhiều yếu tố cùng lúc, không cho biết nguyên nhân.
4. Chỉ có hai thời gian thành công mỗi nhóm; P90 lúc này là giá trị lớn nhất trong hai số, không là ước lượng ổn định của đuôi phân phối.
5. Mã người là giả định độc lập trong dữ liệu, chưa có mô tả tuyển mẫu, thứ tự hay mức quen trò chơi.
6. Thời gian thành công bỏ qua lượt sai/hết hạn; nó có thể đẹp hơn chỉ vì người gặp khó không hoàn thành.

Kết luận phù hợp: “Bộ phân tích giữ đủ các loại kết thúc, không trộn nhóm và tính đúng fixture. Cần kiểm nguyên nhân thiếu ready/cắt cue và thu bằng chứng thật theo giao thức trước khi đánh giá thiết kế.”

### 9.4. Phần kiểm thử bảo vệ điều gì?

- Timestamp dịch cùng một lượng không đổi thời lượng.
- Đảo thứ tự bản ghi không đổi kết quả nhóm.
- Khoảng geometry chồng không làm tăng giả thời gian hiển thị.
- Profile mâu thuẫn, ID lượt trùng và dữ liệu ngoài cửa sổ bị từ chối.
- Hoàn thành đúng deadline được giữ theo hợp đồng.
- Cửa sổ quyết định dài 0 được gắn cờ, không chia 0 hoặc giả định không có vấn đề.

Một bài thử không phát hiện được log nói dối. Nếu adapter điền `fullCueSpans` đầy đủ nhưng màn hình thật cắt chữ, chương trình không biết. Cũng không thể thấy việc người tham gia đoán đúng, người điều phối lỡ chỉ tay, tay cầm lỗi hoặc cue nằm trên vùng màn hình bị phản chiếu. Đây là lý do phải phối hợp kiểm kỹ thuật với quan sát thực.

## 10. Đưa quy trình vào engine mà không làm telemetry thành nguồn chân lý mới

### 10.1. Adapter mỏng, định nghĩa có tài liệu

Tạo adapter ghi sự kiện từ bản chạy:

1. Bộ điều phối cấp trial ID duy nhất và profile đã chốt.
2. Logic gameplay phát trạng thái đã xác nhận; UI chỉ phản chiếu.
3. Adapter trình bày ghi ready theo nghĩa đã công bố.
4. Bộ quan sát geometry ghi những khoảng cue đầy đủ nếu đã có cách xác minh đáng tin.
5. Input/đáp án đóng lượt qua một đường duy nhất.
6. Sự kiện dừng có độ ưu tiên để kết thúc ngay; callback muộn không biến dừng thành thành công.
7. Export chỉ chứa dữ liệu được đồng ý, có build và schema version ở lớp bao ngoài.

Không để telemetry tự tăng điểm hay quyết định nhiệm vụ thành công. Nó ghi nhận kết quả từ logic đã xác nhận. Nếu logger bị tắt, trò chơi vẫn phải chơi đúng. Kiểm một trace bật/tắt instrumentation và so sánh snapshot gameplay cuối, không chỉ so FPS.

### 10.2. Field thực tế cần thêm trước khi dùng sản phẩm

Profile của chương trình được rút gọn cho bài học. Nó chưa đủ làm hồ sơ thí nghiệm thật. Lớp bao ngoài thường cần:

- ID schema và build chính xác, nhánh cấu hình giao diện.
- Locale, font asset/version, font fallback và renderer.
- Nền tảng, độ phân giải bản xuất, viewport và scaling của hệ thống.
- Cách lấy ready, cách suy khoảng geometry và sai số/thời lượng frame.
- Nhóm nhiệm vụ, thứ tự, lượt tập, hướng dẫn đã dùng.
- Thiết bị input, mapping và cài đặt thực tế người tham gia chọn.
- Cách ghi trợ giúp, lỗi hệ thống và nguyên nhân cách ly dữ liệu.

Không nhét những trường này thành dữ liệu sức khỏe cá nhân. Nếu field ảnh hưởng nhóm, đưa nó vào profile fingerprint hoặc key phân nhóm có chủ ý. Bộ phân tích không thể phát hiện thay font nếu font chưa được ghi trong schema.

Lượt thử trong cùng phiên có thể dùng các `clockId` khác nhau cho từng miền đã khai báo, nhưng mọi timestamp của **một lượt** phải cùng miền. Trừ hai thời lượng đã tính hợp lệ khác phiên để so sánh là được; trừ trực tiếp timestamp của hai origin khác nhau là sai.

### 10.3. Callback muộn, mất focus và đổi cấu hình

Có ba dạng thay đổi cần quy tắc rõ:

**Mất focus cửa sổ:** Không cứ để deadline tiếp tục rồi đổ hết thành chậm đọc. Nếu giao thức dự kiến kiểm mất focus thì ghi điều kiện đó. Nếu là sự cố ngoài kế hoạch, kết thúc/cách ly theo quy tắc đã chốt; không quyết định tùy từng kết quả.

**Thay cỡ chữ hoặc locale giữa lượt:** Đây có thể là thao tác tự nhiên cần kiểm trong nhiệm vụ riêng. Với lượt so sánh profile cố định, kết thúc lượt hiện tại và bắt đầu lượt mới, không đổi profile của bản ghi cũ.

**Tải font xong muộn:** Callback cho build hoặc screen generation cũ phải bị bỏ qua. Nếu font fallback đã hiện trước, định nghĩa rõ ready có nghĩa “có chữ tạm” hay “font mục tiêu đã sẵn sàng”; đừng để bản A và B dùng hai định nghĩa.

### 10.4. Log hữu ích phải có giới hạn

Giới hạn số trial, dung lượng và thời gian lưu ở pipeline thực; phân quyền nơi giữ ảnh/video. Không gửi mọi tọa độ con trỏ hoặc text tự do nếu câu hỏi chỉ cần mã hành động và đúng/sai. Giảm dữ liệu không chỉ tiết kiệm dung lượng mà còn làm báo cáo dễ giải thích.

ID lượt trùng trong analyzer bị từ chối để người điều tra thấy nguồn ghi lặp. Nếu hệ thống export có thể gửi lại một batch, thực hiện nhập idempotent tại lớp lưu với quy tắc xung đột rõ. Không âm thầm bỏ bản sau khi hai dòng cùng ID nhưng nội dung khác nhau.

## 11. Từ số liệu sang lỗi có thể sửa

### 11.1. Tách quan sát, giả thuyết và kết luận

Ba câu sau không tương đương:

- Quan sát: “Trong build A, ảnh ở viewport 640 × 360 cho thấy dấu trên của từ ‘kiểm’ nằm ngoài vùng clip.”
- Giả thuyết: “Panel dùng chiều cao cố định nên textScale làm line box tăng nhưng clip không tăng.”
- Kết luận sau tái kiểm: “Khi panel lấy chiều cao theo nội dung, ảnh ở cùng cấu hình không còn cắt dấu; cần tiếp tục kiểm font và nền khác.”

Đừng viết ngay “người dùng không nhìn rõ vì font kém” khi chỉ có một timeout. Có thể thông báo chưa xuất hiện, focus bị kẹt hoặc nhãn đúng nhưng ý nghĩa chưa rõ.

### 11.2. Mẫu báo lỗi thực hành

Mẫu dưới là **ví dụ giả định cách ghi**, không là kết quả đã đo trong chương trình:

| Trường | Nội dung mẫu |
| --- | --- |
| Tiêu đề | Dấu tiếng Việt bị clip ở bảng xác nhận khi textScale 1,5 |
| Build/profile | `garden-ui-17`, `narrow`, font và renderer ghi trong manifest |
| Trước khi thử | Chọn tiếng Việt, đặt viewport 640 × 360, textScale 1,5 |
| Các bước | Mở luống 2, xác nhận hạt, giữ bảng và thay đổi kích thước theo điểm kiểm |
| Mong đợi | Thông điệp đầy đủ, dấu không cắt, nút đóng truy cập được |
| Quan sát | Chỉ ghi những gì ảnh/video/nhật ký thật thể hiện |
| Bằng chứng | Mã lượt, frame/ảnh phù hợp quyền thu; không chèn tên người |
| Ảnh hưởng | Không phân biệt được “đã kiểm tra” và “đang kiểm tra” nếu phần trạng thái mất |
| Giả thuyết | Chiều cao panel không theo line height |
| Tái kiểm | Cùng profile, thêm tên hạt dài và font fallback; kiểm focus và cuộn |

Một ảnh đẹp sau sửa không đủ nếu fix làm nút xác nhận trượt ra ngoài vùng điều khiển. Tiêu chí tái kiểm phải giữ cả khả năng đọc lẫn hành động.

### 11.3. Ưu tiên dựa vào hậu quả, không chỉ tần suất

Có thể phân loại trong backlog của dự án:

- **Chặn nhiệm vụ:** không biết hành động nào được xác nhận hoặc không thể đóng modal bằng thiết bị được hỗ trợ.
- **Dẫn đến lựa chọn sai:** nhãn trạng thái mơ hồ, số/đơn vị bị che.
- **Tăng gánh nặng:** phải mở lại bảng nhiều lần, ghi nhớ số ở nơi khác.
- **Hoàn thiện trình bày:** khoảng cách chưa đều nhưng không mất thông tin hay đường điều khiển đã kiểm.

Một lỗi chỉ xuất hiện khi bật chữ lớn vẫn có thể chặn toàn bộ đường chơi đối với người cần cài đặt đó. Không giảm ưu tiên chỉ vì ít người trong mẫu sử dụng điều kiện ấy.

### 11.4. Vòng sửa nhỏ nhưng có kiểm chứng

Chọn một giả thuyết, ví dụ “nhãn ‘Xong’ không nói rõ xong bước nào”. Tạo bản B dùng “Đã kiểm tra hạt”, giữ phần khác ổn định. Chạy hồi quy để bảo đảm không vỡ layout, rồi thử nhiệm vụ tương đương và ghi điều người chơi hiểu. Nếu đồng thời đổi câu, vị trí, màu, âm thanh và input, có thể cải thiện nhưng không biết yếu tố nào giúp.

Với thử nghiệm nhỏ, báo quan sát và độ bao phủ, không viết kết luận nhân quả mạnh. Với nghiên cứu có mục tiêu suy rộng, cần thiết kế lấy mẫu, phân tích và chuyên môn phù hợp trước khi thu, không chỉ thêm nhiều dòng vào analyzer.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm và sửa |
| --- | --- | --- |
| Ảnh menu đẹp nhưng người chơi bỏ qua xác nhận | Chỉ kiểm tĩnh, không có cạnh tranh chú ý | Tái hiện cùng cảnh chuyển động, đặt thông tin quyết định ổn định và cho xem lại |
| Tỷ lệ đúng cao nhưng giải thích trạng thái sai | Đoán hoặc nhớ vị trí | Hỏi lý do sau lượt, đổi vị trí hợp lý trong nhiệm vụ tương đương, không chỉ chấm click |
| Cỡ chữ lớn làm mất dấu | Clip/line box không theo nội dung | Kiểm font thật, tăng không gian/reflow và kiểm lại dấu trên/dưới |
| Bảng hẹp biến nhãn quan trọng thành dấu ba chấm | Truncation áp cho thông tin quyết định | Cho wrap hoặc chi tiết mở được; đừng rút mất “đang/đã” |
| Tắt âm thanh thì không biết đã xong | Xác nhận chỉ có tiếng | Thêm trạng thái đọc được và đường phản hồi bổ sung phù hợp, thử âm thanh tắt |
| Grayscale làm hai trạng thái giống nhau | Chỉ phân biệt bằng màu | Thêm nhãn/hình dạng, kiểm riêng ý nghĩa; không coi grayscale là chứng nhận |
| `focusedId` đúng nhưng người chơi không biết focus | Chỉ báo vẽ dưới overlay hoặc quá nhẹ | Xem khung thật, sửa thứ tự lớp/viền và thử nền bất lợi |
| Thời gian âm hoặc rất lớn | Trộn clock/origin/đơn vị | Sửa nguồn đo, cách ly dòng; không lấy trị tuyệt đối hay chia 1.000 tùy đoán |
| Chữ chưa hiện mà lượt bị chấm sai | Bắt đầu đo như thể UI đã ready | Ghi ready lag, tách không ready khỏi kết quả đọc |
| Tỷ lệ hoàn thành tăng sau khi bỏ người xin dừng | Chọn mẫu sau khi nhìn kết quả | Giữ số dừng và lý do phù hợp quyền thu, công bố mẫu số |
| P90 trông đẹp dù nhiều timeout | Chỉ tính thời gian thành công | Giữ P90 có tên/số mẫu rõ, trình bày cạnh đúng/sai/hết hạn |
| Bao phủ cue vượt 100% | Cộng khoảng chồng | Gộp hợp các khoảng trước khi tính |
| Bản B luôn nhanh hơn nhưng ai cũng thử B sau | Hiệu ứng học | Cân nhắc thứ tự đối ứng, nhiệm vụ tương đương và tách lượt tập |
| Hết toast thì người chơi mất thông tin quyết định | Dùng thông báo nhất thời làm nguồn duy nhất | Giữ trạng thái ở HUD/nhật ký truy cập được, toast chỉ báo thay đổi |
| Chuyển locale mà log vẫn ở profile cũ | Thiếu boundary cấu hình | Chốt profile theo lượt, tạo lượt mới hoặc ghi thay đổi đúng giao thức |
| Tự động test xanh nên bỏ thử bản xuất | Nhầm mô hình với renderer/thiết bị | Chạy bản build đích với font, input và màn hình thật, ghi phần chưa kiểm |
| Đếm lượt như người độc lập | Một người lặp nhiều lần | Báo cả hai số và cách lặp, không phóng tỷ lệ thành đại diện cộng đồng |
| Video ghi cả thông tin riêng không cần | Thu quá mức | Chọn crop/nguồn ghi phù hợp trước, tách quyền ghi và giới hạn truy cập/lưu |

## 13. Bài thực hành

Mỗi bài dưới độc lập. Không cộng dữ liệu của bài này với bài khác hoặc với fixture tám dòng. Với câu yêu cầu chạy chương trình, có thể thay fixture trong bản sao thực hành của bạn, không cần đổi thuật toán lõi.

### Bài 1 — Một nhiệm vụ không tiết lộ đáp án

Trong trò chơi vườn, có hai mục: hạt A còn `pending`, hạt B đã `confirmed`. Màn hình dùng một vòng chờ ở A, nhãn “Đã kiểm tra” ở B; màu có thể giống nhau. Mục tiêu là biết người chơi có hiểu hạt nào dùng được.

Hãy viết:

- Câu giao nhiệm vụ không chỉ vị trí, màu hoặc tên đáp án.
- Điều kiện bắt đầu/kết thúc và kết quả gameplay đúng.
- Một câu hỏi sau lượt để phân biệt đọc đúng với đoán.
- Hai bằng chứng cần thêm ngoài thời gian click.

Đầu ra là phiếu khoảng 8–12 dòng, không là câu hỏi “có dễ không?”.

### Bài 2 — Tự tính mẫu số

Có năm lượt dưới cùng build/task/profile. Mốc cùng clock của từng lượt, begin 0 và deadline 2.100 ms. Mỗi dòng có một mã người khác nhau:

| ID | Ready | Kết thúc | Outcome | Trợ giúp |
| --- | --- | --- | --- | --- |
| A | 100 | 600 | completed | 0 |
| B | 100 | 1.000 | completed | 1 |
| C | 100 | 400 | wrong | 0 |
| D | 100 | 500 | stopped | 0 |
| E | null | 2.100 | timeout | 0 |

Giả định các field còn lại hợp lệ. Tính evaluable, completed, wrong, timeout của evaluable, stopped, noReady, completionFraction, unassistedFraction, trung vị và P90 gần nhất của thời gian **thành công sau ready**. Ghi mẫu số cạnh hai tỷ lệ.

### Bài 3 — Khoảng cue chồng và bị hở

Một lượt có ready 200 ms, kết thúc 1.200 ms. Khoảng cue đầy đủ là `[200,600)`, `[500,800)`, `[1000,1200)`.

1. Tính hợp khoảng, tổng bao phủ và tỷ lệ.
2. Thêm `[250,400)` có thay kết quả không?
3. Thêm `[1190,1210)` thì analyzer nên tự cắt hay từ chối?
4. Người chơi trả lời đúng: có được xóa khoảng hở không?

Đầu ra là phép tính và quy tắc xử lý, không đoán thời gian mắt nhìn.

### Bài 4 — Xác thực biên

Base độc lập của mỗi trường hợp có begin 0, ready 100, end 900, deadline 2.100, completed, trợ giúp/lỗi bằng 0 và khoảng `[100,900)`. ID/profile/field khác hợp lệ. Đối với từng trường hợp, nêu chấp nhận hay từ chối và vì sao:

1. Đổi ready thành 950, giữ end 900.
2. Đổi outcome thành timeout, giữ end 900.
3. Đổi outcome thành stopped, ready null, end 50, khoảng rỗng.
4. Đổi end thành 2.100 và khoảng thành `[100,2100)`, giữ completed.
5. Gửi hai lượt cùng condition nhưng một dòng textScale 1,0 và dòng kia 1,5.
6. Đổi wrongActions thành -1.
7. Đổi ready và end cùng 100, khoảng rỗng, giữ completed.

Trường hợp 7 nếu chấp nhận cần chỉ rõ chỉ số điều tra nào tăng.

### Bài 5 — Chống kết luận quá mức

Một đồng nghiệp nhìn đầu ra fixture của mục 9 và nói: “Narrow có 100% hoàn thành còn base 50%, vậy chữ lớn giúp mọi người đọc tốt gấp đôi.”

Viết một phản hồi tối đa sáu câu:

- Nêu ít nhất ba lý do kết luận không được dữ liệu hỗ trợ.
- Đề xuất một phép so sánh hẹp hơn để điều tra tác động cỡ chữ.
- Nêu thông tin bắt buộc vẫn xuất hiện trong báo cáo sau khi thu thật.
- Không tự gán lại các lượt dừng hoặc noReady thành thành công.

### Bài 6 — Phiếu hồi quy tiếng Việt và kênh phản hồi

Với câu **“Đã ghi 1 điểm — hạt giống đã được kiểm tra”**, lập phiếu kiểm cho bản xuất đích của một nguyên mẫu an toàn. Dùng bốn cấu hình hình học độc lập: viewport rộng/chữ mặc định, rộng/chữ 1,5, hẹp/chữ mặc định, hẹp/chữ 1,5. Bổ sung phép kiểm grayscale và âm thanh tắt như những thay đổi được ghi rõ.

Phiếu phải có:

- Build, locale, font, renderer, viewport, scaling và input.
- Bằng chứng dấu/khung chữ/nút đóng và focus.
- Cách xác minh “đã ghi điểm” không chỉ bằng màu hoặc âm thanh.
- Quyền ghi màn hình và cách dừng nếu có người tham gia.
- Một câu phân biệt kết quả kiểm kỹ thuật với kết luận tiếp cận rộng.

Không cần tổ chức thử với người thật để hoàn thành đề viết. Nếu chưa chạy bản xuất, đánh dấu “chưa kiểm”, không tự tạo ảnh/kết quả rồi gọi là quan sát.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1.** Một câu dùng được: “Hãy chọn loại hạt mà trò chơi cho biết đã hoàn tất kiểm tra.” Không nói hạt B, vòng chờ, góc hoặc màu. Bắt đầu khi nhiệm vụ được giao với profile chốt; ghi ready riêng; kết thúc bằng lựa chọn, deadline hoặc dừng. Đúng khi gameplay xác nhận chọn mã B. Câu hỏi sau lượt: “Dấu hiệu nào cho bạn biết hạt ấy đã được kiểm tra?” Bằng chứng thêm: lời diễn giải và quan sát nhãn/focus trong frame phù hợp; có thể ghi số thao tác sai/trợ giúp. Click đúng không đủ chứng minh hiểu chữ “đã”.

**Bài 2.** E không ready nên không vào evaluable; D dừng cũng không vào. Evaluable A,B,C = 3. Completed 2, wrong 1, timeout trong evaluable 0; stopped 1, noReady 1. Completion = 2/3, không trợ giúp = 1/3. Hai thời gian thành công là 500 và 900 ms, trung vị 700 ms. P90 gần nhất với hai số lấy vị trí ceil(0,9 × 2) = 2 nên bằng 900 ms. Không gọi đó là tốc độ đọc của mọi người; tổng vẫn là năm lượt, và E vẫn là một timeout không ready được báo ở loại khác.

**Bài 3.** Hai khoảng đầu gộp thành `[200,800)`, dài 600 ms; khoảng cuối dài 200 ms. Tổng 800 ms trên cửa sổ 1.000 ms, tỷ lệ 0,8; cờ dưới 0,95 tăng. Khoảng con `[250,400)` không thêm thời gian. Khoảng tới 1.210 vượt end 1.200 nên bị từ chối, không tự cắt trong hợp đồng này. Trả lời đúng không cho phép sửa mất khoảng hở và không đo được thời gian chú ý.

**Bài 4.** (1) Từ chối vì ready sau end. (2) Từ chối vì timeout phải kết thúc đúng deadline. (3) Chấp nhận: không ready và dừng có thể đồng thời đúng; evaluable 0. (4) Chấp nhận completed tại deadline theo hợp đồng. (5) Từ chối batch vì cùng tên condition nhưng profile khác. (6) Từ chối vì đếm lỗi phải là số nguyên an toàn không âm. (7) Chấp nhận với `zeroDecisionWindow = 1`, coverage không chia 0; cần điều tra timestamp/độ phân giải/quy trình, không suy ra đọc tức thì. Đặt tên condition mới chỉ khi nó thực sự là điều kiện khác đã được định nghĩa, không để che lỗi nguồn ghi.

**Bài 5.** Có thể viết: “Đây là dữ liệu tự tạo để kiểm chương trình, không phải bằng chứng về người chơi. Narrow đồng thời đổi viewport, màu, âm thanh và chữ nên không tách được tác động cỡ chữ. Nó còn có một lượt dừng và một lượt không ready, trong khi tỷ lệ 100% chỉ dùng hai lượt evaluable. Muốn điều tra cỡ chữ, giữ phần khác ổn định, dùng nhiệm vụ tương đương và cân nhắc thứ tự đối ứng, ghi cài đặt thực tế. Báo số người/lượt, đúng/sai/hết hạn/dừng/noReady, trợ giúp và giới hạn mẫu. Thời gian thành công phải có số mẫu và không được thay thành kết luận cho mọi người.”

**Bài 6.** Phiếu nên có ma trận bốn cấu hình với trạng thái pass/fail/chưa kiểm cho từng tiêu chí: dấu trên/dưới không clip, không ô vuông, nhãn đầy đủ, xuống dòng giữ nghĩa, bộ đếm/nút đóng/focus truy cập được. Ghi chính xác font đóng gói, không chỉ “font mặc định”. Với grayscale và âm thanh tắt, xác minh nội dung “Đã ghi 1 điểm”, bộ đếm 1 và biểu tượng/nhãn trạng thái không mâu thuẫn; nếu cần hỗ trợ không thị giác phải kiểm kênh riêng, không suy từ chữ+icon. Chỉ ghi hình khi được đồng ý, cho dừng không phạt và không thu thông tin riêng thừa. Một câu giới hạn đúng: “Các ảnh và phép kiểm này xác minh một số cấu hình đã chạy, chưa chứng minh khả năng sử dụng của mọi người hoặc tuân thủ toàn bộ hướng dẫn.”

</details>

## 14. Câu hỏi tự kiểm tra

1. Người chơi click đúng nhưng nói trạng thái vẫn đang xử lý: kết luận UI rõ chưa?
2. Một callback after-layout có chứng minh người chơi đã nhìn thấy cue?
3. Vì sao không được cộng stopped và noReady rồi trừ cả hai khỏi tổng một cách máy móc?
4. P90 của hai lượt thành công có nói rõ đuôi trải nghiệm của cả nhóm?
5. Grayscale và âm thanh tắt có thay thế kiểm với người sử dụng công nghệ hỗ trợ không?
6. Khi thay locale/font giữa lượt so sánh profile cố định, xử lý thế nào?
7. Nếu glyph đúng trong chuỗi mà dấu bị cắt trong bản xuất, tầng nào cần kiểm?
8. Vì sao giữ lỗi UI làm timeout trong báo cáo thay vì xóa “ngoại lệ” để tăng tỷ lệ?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Chưa. Click có thể nhờ đoán/nhớ; cần ghi vấn đề hiểu nghĩa và kiểm lời giải thích, nhãn trạng thái.
2. Không. Nó chỉ xác nhận một mốc phần mềm theo định nghĩa adapter, không đo phát sáng/nhận thức.
3. Một lượt có thể dừng trước ready nên thuộc cả hai cờ. Lọc điều kiện trực tiếp hoặc dùng tập hợp đúng, không trừ trùng.
4. Không. Với hai số, nearest-rank P90 là số lớn nhất; còn bỏ các lượt sai/hết hạn/dừng và chưa đủ suy rộng.
5. Không. Đó là kiểm phụ thuộc kênh có ích nhưng không mô phỏng đầy đủ trải nghiệm cá nhân hoặc công nghệ hỗ trợ.
6. Chốt kết thúc/đánh dấu theo giao thức và mở lượt mới, hoặc dùng nhiệm vụ thay cấu hình đã định nghĩa riêng. Không sửa profile lịch sử sau khi biết kết quả.
7. Font đóng gói/fallback, shaping/line height, layout và clipping của renderer đích. Unicode đúng không chứng minh hình đúng.
8. Vì đó chính là hậu quả UI đối với nhiệm vụ. Giữ mẫu số, gắn cờ nguyên nhân và báo riêng; chỉ cách ly dữ liệu hỏng theo quy tắc công bố, không vì kết quả xấu.

</details>

## 15. Checklist nghiệm thu

- [ ] Nêu một quyết định gameplay cụ thể mà UI phải hỗ trợ.
- [ ] Tách phát hiện, đọc, hiểu và thao tác trong câu hỏi đánh giá.
- [ ] Ghi build, task, condition và mọi cấu hình ảnh hưởng so sánh.
- [ ] Giữ câu giao việc không tiết lộ vị trí/màu/đáp án.
- [ ] Có quyền từ chối/dừng và quyền ghi hình riêng nếu thu người thật.
- [ ] Xác minh clock, ready và cách đo geometry; không gọi callback là nhận thức.
- [ ] Giữ đúng/sai/hết hạn/dừng/không ready và mẫu số cạnh tỷ lệ.
- [ ] Gộp khoảng chồng, phát hiện profile mâu thuẫn và ID lượt trùng.
- [ ] Kiểm tiếng Việt thật, chữ lớn/màn hình hẹp với font của bản xuất.
- [ ] Kiểm focus và phản hồi khi màu/âm thanh không thể là kênh duy nhất.
- [ ] Ghi rõ kết quả là mô hình, kỹ thuật trên thiết bị hay quan sát con người.
- [ ] Sửa một giả thuyết có thể kiểm lại và không tuyên bố tiếp cận phổ quát.

## 16. Tài liệu tham khảo

Các nguồn sau đã được đối chiếu khi soạn bài. Chúng hỗ trợ nguyên tắc hoặc API, không xác nhận dữ kiện Vườn Nhỏ, ngưỡng 95%, deadline và các con số fixture do bài tự thiết kế.

1. [Xbox XAG 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): tham khảo khi lập kiểm chữ trên nền tảng đích; phân biệt cỡ font cài đặt và kích thước chữ được dựng. Không lấy một con số trong engine làm chứng nhận.
2. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): đối chiếu cách tránh thông tin thiết yếu chỉ qua màu/âm thanh và nhu cầu kênh phù hợp.
3. [Xbox XAG 113 — UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling): đối chiếu chỉ báo focus rõ và còn trong màn hình.
4. [W3C WAI — Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/): nguồn phương pháp phối hợp đánh giá kỹ thuật với người dùng; bối cảnh gốc là web, không tự chuyển thành nghiên cứu game đã được chứng minh.
5. [W3C — Understanding Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): đọc đúng phạm vi nội dung web khi dùng kiểm tương phản; không thay phép kiểm cả trò chơi.
6. [W3C — High Resolution Time](https://www.w3.org/TR/hr-time-3/): nguồn về origin/clock đơn điệu cho timing web; tại thời điểm tra cứu là tài liệu dự thảo đang phát triển.
7. [Godot 4.5 — Using Fonts](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_using_fonts.html): điểm kiểm tài nguyên/font/cỡ chữ và giới hạn hiển thị thực.
8. [Godot 4.5 — Internationalizing games](https://docs.godotengine.org/en/4.5/tutorials/i18n/internationalizing_games.html): đối chiếu bản địa hóa và chuỗi có tham số; xác minh API/font theo phiên bản dự án, không sao chép cấu hình cũ khác phiên bản.

Kết quả của chương trình chỉ xác minh logic phân tích và fixture. Chưa có engine, font renderer, thiết bị input, màn hình, âm thanh, công nghệ hỗ trợ hoặc người tham gia thật được kiểm trong bài viết này. Những phần đó là công việc thực nghiệm người học phải thực hiện và báo trạng thái trung thực khi áp dụng.
