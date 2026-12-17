# Đánh giá công bằng giữa nhân vật, vị trí và thiết bị điều khiển

> **Trọng tâm bài học:** Đánh giá công bằng giữa avatar, vị trí và cấu hình điều khiển bằng các so sánh có cùng hợp đồng, đầy đủ tổ hợp và có thể kiểm tra lại. **Nguyên tắc cốt lõi:** Kiểm tra đường thực hiện action, chênh lệch trong khối và tương tác trước khi nhìn số trung bình; kết quả của mô hình không chứng nhận thiết bị hay trải nghiệm người chơi thật.

## Mục tiêu học tập

1. Viết một phát biểu công bằng có đối tượng, ngữ cảnh, đại lượng đo và giới hạn rõ ràng.
2. Lập ma trận nhân vật × vị trí × cấu hình điều khiển mà không bỏ sót tổ hợp.
3. Thiết kế phép đổi bên và đổi nhân vật để giảm nhầm lẫn giữa lựa chọn với kỹ năng người chơi.
4. Tính chênh lệch ghép cặp và hiệu ứng tương tác, kể cả khi số trung bình toàn bộ trông bình thường.
5. Phân biệt độ phủ action, hiệu năng thao tác, kết quả thi đấu và cảm nhận của người chơi.
6. Dùng một bộ phân tích JavaScript tự chứa để bắt lỗi dữ liệu, tổ hợp thiếu và hồi quy tổng hợp.

Cùng một tỉ lệ thắng không có nghĩa là cùng một cơ hội chơi. Hai nhân vật có thể đạt trung bình giống nhau vì người có kinh nghiệm chọn nhân vật khó hơn. Hai điểm xuất phát có thể cân nhau về quãng đường nhưng khác khả năng đọc đường. Hai thiết bị có thể phát cùng một action trong mã, nhưng một thiết bị đòi hỏi người dùng giữ đồng thời ba nút, còn thiết bị kia chỉ cần một lần nhấn.

Bài học này xây dựng một cách đánh giá có thể kiểm tra lại: nói rõ loại công bằng đang xét, đổi có kiểm soát nhân vật, vị trí và cấu hình điều khiển, so sánh trong các điều kiện tương đương, rồi tìm cả hiệu ứng riêng lẫn tương tác. Đích đến không phải làm mọi lựa chọn giống hệt nhau. Đích đến là nhận ra lợi thế không chủ ý, rào cản truy cập và kết luận vượt quá dữ liệu trước khi sửa trò chơi.

Ví dụ xuyên suốt là **Hội Vườn Nhỏ**, một cuộc thi hư cấu không có bạo lực: robot làm vườn thu thập hạt giống và chăm cây trong một lượt giới hạn thời gian. Mọi dữ liệu trong chương trình là dữ liệu tổng hợp do công thức tạo ra. Chưa có người chơi thật, thiết bị thật hoặc trận thi đấu thật nào được đo.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Bạn nên biết object, array, vòng lặp, hàm thuần và kiểm thử khẳng định trong JavaScript. Kiến thức về action đầu vào, trạng thái nhân vật, vòng cập nhật và thống kê trung bình sẽ giúp đọc nhanh hơn. Chưa cần mô hình thống kê suy luận để chạy ví dụ; cũng không được vì vậy mà xem các phép tính mô tả là bằng chứng suy luận.

Bài học nằm trong phần cân bằng lối chơi của phát triển trò chơi cơ bản. Công việc ở đây nối luật chơi, điều khiển, không gian màn chơi và trải nghiệm nhiều người. Nếu một phép sửa làm chỉ số đẹp hơn nhưng khiến thao tác khó hiểu hoặc không thể dùng, đó chưa phải một bản sửa đạt mục tiêu.

## 2. Bốn câu hỏi khác nhau thường bị gộp thành “công bằng”

### 2.1 Công bằng của luật và quyền thực hiện hành động

Một người có được phép làm cùng loại việc mà luật hứa hẹn không?

Ví dụ: cả Leaf và Bloom đều được phép thu thập hạt giống, hủy một thao tác đang chuẩn bị và thay đổi lựa chọn trước khi xác nhận. Nếu Bloom trên tay cầm không có đường gọi action hủy, đây là lỗ hổng chức năng. Nó tồn tại ngay cả khi người dùng tay cầm trong mẫu thử vẫn ghi được nhiều điểm.

Đánh giá loại này bắt đầu từ hợp đồng action và các trạng thái có thể tới. Nó không bắt đầu từ tỉ lệ thắng.

### 2.2 Công bằng về cơ hội trong một cấu hình

Với điều kiện đã định, có một bất lợi cơ học không chủ ý nào gắn với nhân vật, bên xuất phát hoặc cấu hình điều khiển không?

Ví dụ:

- Bên đông đi một đoạn ngắn hơn đến thùng hạt đầu tiên.
- Hình ảnh Bloom che khuất bảng gợi ý ở một góc camera.
- Bộ chuyển đổi analog tạo vận tốc đường chéo lớn hơn giới hạn thiết kế.
- Một kiểu điều khiển phải chờ hết animation mới hủy, kiểu kia được hủy ngay theo cùng một luật.

Câu hỏi này thường cần bot hồi quy, đo trên engine và thiết bị, cùng dữ liệu hành vi. Không phải cứ có chênh lệch là có lỗi. Một khác biệt có chủ ý vẫn cần được nêu, bù trừ hoặc giới hạn phù hợp với chế độ chơi.

### 2.3 Công bằng của kết quả

Trong một tập điều kiện được xác định trước, phân phối điểm, khả năng hoàn thành hoặc cơ hội đạt mục tiêu có phù hợp với thiết kế không?

“Tỉ lệ thắng xấp xỉ một nửa” chỉ có ý nghĩa khi biết mẫu gồm ai, đối thủ nào, cách chọn nhân vật, bản đồ, chế độ, hỗ trợ và trận bị thiếu. Một nhân vật dễ học có thể được người mới chọn nhiều hơn; một nhân vật khó có thể tập trung người thành thạo. So sánh thô hai nhóm không tách được những yếu tố đó.

Kết quả cũng có thể che lấp trải nghiệm. Một người hoàn thành được nhờ cố gắng liên tục với cơn mỏi tay không chứng minh cấu hình đó có yêu cầu thao tác tương đương.

### 2.4 Công bằng được cảm nhận và khả năng tiếp cận

Người chơi có hiểu vì sao mình thành công hoặc thất bại không? Họ có cách điều khiển khả thi phù hợp với mình không? Lựa chọn hỗ trợ có bị mô tả như một sự gian lận dù nó chỉ loại bỏ rào cản không cần thiết không?

Những câu hỏi này cần nghiên cứu với người chơi một cách tự nguyện, tôn trọng quyền dừng và dùng dữ liệu tối thiểu. Một mô hình số không trả lời thay họ. Một lựa chọn có thể có hiệu suất trung bình tương đương nhưng cách truyền đạt, thời gian phản hồi và yêu cầu cơ thể rất khác.

| Câu hỏi | Bằng chứng phù hợp ban đầu | Điều chưa thể kết luận từ nó |
|---|---|---|
| Action có đường truy cập không? | Kiểm tra binding, trạng thái, route và hủy | Dễ sử dụng hoặc ít mỏi |
| Cơ chế có lệch cấu hình không? | Replay có kiểm soát, phép đo engine, kiểm tra biên | Tất cả người chơi sẽ đạt cùng kết quả |
| Kết quả có lệch không? | Mẫu có mẫu số, nhóm và điều kiện rõ ràng | Nguyên nhân chắc chắn nằm ở thiết bị |
| Người chơi thấy hợp lý không? | Quan sát và phản hồi tự nguyện theo nhiệm vụ | Mọi nhóm đều có trải nghiệm giống nhau |

Bốn lớp hỗ trợ nhau nhưng không thay thế nhau. Khi báo cáo, hãy gọi đúng lớp đang có bằng chứng.

## 3. Chốt hợp đồng đánh giá trước khi xem kết quả

### 3.1 Một phát biểu đủ cụ thể để có thể sai

Thay vì “tay cầm phải công bằng với bàn phím”, hãy viết:

> Trong nhiệm vụ thu hạt 60 giây của bản thử nghiệm H, với hai avatar Leaf/Bloom, hai ô xuất phát tây/đông và hai profile điều khiển đã ghi nhận, không có chênh lệch điểm cơ học theo tổ hợp nào vượt quá biên thiết kế đã chọn. Mọi profile đều có đường thực hiện và hủy các action thiết yếu. Kết luận này không bao gồm độ mỏi, khả năng đọc hay thiết bị ngoài danh sách.

Câu này vẫn là một **hợp đồng thiết kế cần kiểm tra**, không phải kết luận đã được chứng minh. Nó chỉ ra cách bác bỏ: một tổ hợp không có action hủy hoặc một tương tác vượt biên đã đủ buộc nhóm điều tra.

### 3.2 Ghi cả điều kiện áp dụng lẫn ngoại lệ

Một phiếu thử tối thiểu nên có:

- Build trò chơi và phiên bản cấu hình cân bằng.
- Chế độ, mục tiêu, độ dài lượt và quy tắc tính điểm.
- Bản đồ, seed, phiên bản bộ sinh nếu có.
- Avatar và mọi thông số có ảnh hưởng đến chuyển động, va chạm, tương tác.
- Vị trí xuất phát, hướng camera và quyền đi trước nếu có.
- Thiết bị vật lý, profile binding, dead zone, độ nhạy, tùy chọn hỗ trợ.
- Phân nhóm kinh nghiệm khai báo trước; không gán nhóm sau khi thấy điểm.
- Điều kiện phần cứng, hiển thị, tốc độ khung hình và mạng khi chúng thuộc phạm vi.
- Trạng thái hoàn thành, dừng tự nguyện, lỗi kỹ thuật, bản ghi thiếu.
- Ngưỡng điều tra và cách xử lý tổ hợp không đủ bằng chứng.

Trong bài, profile “keys” và “pad” chỉ là nhãn của hai cấu hình trong dữ liệu tổng hợp. Không có đo bàn phím hoặc tay cầm vật lý. Không được gắn kết quả của nhãn này cho mọi thiết bị có tên tương tự.

### 3.3 Chọn đại lượng theo câu hỏi

Điểm cuối lượt là một đại lượng, không phải toàn bộ trải nghiệm. Có thể bổ sung:

| Đại lượng | Đơn vị và mẫu số | Câu hỏi nó giúp trả lời |
|---|---|---|
| Điểm hợp lệ | Điểm/lượt đã ghi nhận kết quả | Năng suất trong nhiệm vụ |
| Hoàn thành mục tiêu | Lượt thành công/lượt được phân công | Có đi đến đích không |
| Sai lựa chọn | Lần xác nhận sai/cơ hội lựa chọn | Gợi ý và điều hướng có gây lỗi không |
| Hủy thành công | Hủy hợp lệ/yêu cầu hủy hợp lệ | Route hủy có đúng hợp đồng không |
| Thời gian đến tương tác đầu tiên | Giây, chỉ ở lượt có dấu mốc đó | Chênh lệch tiếp cận ban đầu |
| Mức yêu cầu thao tác | Mô tả hành động, số nhấn/giữ theo nhiệm vụ | Đòi hỏi đầu vào khác nhau thế nào |
| Phản hồi chủ quan | Câu hỏi và thang được nêu trước | Có điều gì người chơi thấy khó hiểu hoặc nặng nề |

Đừng đổi mẫu số giữa các cấu hình để làm kết quả dễ nhìn. “Thời gian hoàn thành trung bình” chỉ tính người hoàn thành phải đi kèm số người không hoàn thành và số dừng. Nếu loại họ khỏi bảng mà không nói, cấu hình gây nhiều lần bỏ cuộc có thể trông nhanh nhất.

### 3.4 Ngưỡng thực tiễn không phải ngưỡng thống kê

Ví dụ có hai ngưỡng minh họa:

- Chênh lệch đơn giản theo một yếu tố trong mỗi tổ hợp cố định của hai yếu tố còn lại: tối đa 3 điểm.
- Chênh lệch-của-chênh lệch cho tương tác hai yếu tố: tối đa 4 điểm.

Đây là quyết định học tập được khai báo trước. Nó không phải con số chuẩn cho trò chơi khác, không được trích từ hướng dẫn Xbox và không tương đương mức ý nghĩa thống kê. Bằng ngưỡng được chấp nhận trong bộ kiểm tra; lớn hơn ngưỡng mới bị gắn cờ.

Ở dữ liệu thật có nhiễu, cần kế hoạch độ bất định và cỡ mẫu thích hợp. Một ước lượng nằm trong 3 điểm nhưng khoảng bất định quá rộng không đủ để tuyên bố tương đương. Ngược lại, một chênh lệch rất nhỏ có thể dễ phát hiện thống kê nhưng không phải ưu tiên lớn của thiết kế. Hãy giữ riêng hai câu hỏi.

## 4. Thiết kế so sánh: đổi một nhãn chưa chắc đổi đúng điều kiện

### 4.1 Vì sao cần ghép cặp và chia khối?

Giả sử bạn đo Leaf bằng người mới và Bloom bằng người đã chơi lâu. Chênh lệch điểm chứa cả nhân vật lẫn kinh nghiệm. Hoán đổi nhân vật giữa các lần chơi giúp quan sát cùng người dưới hai cấu hình; giữ seed/nhiệm vụ và bối cảnh tương ứng giúp giảm thêm các khác biệt không liên quan.

Một **khối** là nhóm lần thử có những điều kiện nền được cố định hoặc ghi rõ, trong đó các cấu hình quan tâm đều xuất hiện. Trong mô hình bài này, khối là một actor hư cấu × một seed. Mỗi khối có đủ tám tổ hợp của ba yếu tố hai mức:

- Avatar: Leaf, Bloom.
- Ô xuất phát: west, east.
- Profile: keys, pad.

Hai actor hư cấu × bốn seed × tám tổ hợp tạo 64 dòng. **Đó không phải 64 người, cũng không phải 64 quan sát người chơi độc lập.** “new” và “returning” là nhãn phân tầng của hai actor giả định, không phải dữ liệu về người mới hoặc người quay lại ngoài đời.

### 4.2 Đổi bên trong cùng bản đồ và phản chiếu cả bản đồ là hai phép thử

Đổi vị trí xuất phát trong một bản đồ giữ nguyên giúp tìm lợi thế vị trí. Phản chiếu hình học bản đồ có thể tìm lỗi xử lý trái/phải, camera hoặc binding. Không được xem chúng là một:

- Đổi bên: actor bắt đầu ở đầu kia của cùng layout.
- Phản chiếu: layout, dấu mốc, hướng và dữ liệu tương ứng được biến đổi.
- Đổi nhân vật: cùng điều kiện, đổi bộ thông số/avatar.
- Đổi profile: cùng mục tiêu, đổi đường diễn giải đầu vào theo profile cụ thể.

Nếu phản chiếu chỉ hình ảnh mà không phản chiếu collider hoặc bảng điểm, bạn đã tạo một điều kiện mới không nhất quán. Lưu mã phép biến đổi, phiên bản layout và các bất biến phải giữ, chẳng hạn số điểm tối đa, khoảng cách tương ứng và thứ tự mở cổng ảo.

Chương trình ở phần sau **không tạo bản đồ hay phép phản chiếu engine**. Nó chỉ yêu cầu đủ hai mức slot trong mỗi khối. Việc đo bản đồ phản chiếu là một bước tích hợp riêng, phải có dữ liệu và kiểm tra riêng.

### 4.3 Thiết kế lượt thật cần tính thứ tự, học và mỏi

Tám tổ hợp chạy theo một thứ tự cố định sẽ trộn cấu hình cuối với kinh nghiệm đã tích lũy hoặc mỏi. Một bảng đầy đủ không tự sửa được vấn đề này.

Với nghiên cứu phù hợp:

1. Cho thời gian làm quen hợp lý với các profile mà người tham gia sẵn sàng dùng.
2. Phân bổ thứ tự đã chuẩn bị trước; ngẫu nhiên hóa trong khối khi hợp lý.
3. Cân đối thứ tự để một profile không luôn là cuối.
4. Cho nghỉ và dừng tự nguyện; không buộc ai dùng cấu hình không phù hợp để “đủ ô”.
5. Ghi lượt tập riêng, không âm thầm trộn vào lượt đánh giá.
6. Giữ build và các điều kiện liên quan nhất quán hoặc chia đợt phân tích rõ ràng.

Nếu không thể đổi thiết bị cho cùng người, có thể dùng so sánh giữa nhóm với thiết kế phù hợp, nhưng phải thừa nhận sự khác biệt về kỹ năng, lựa chọn và bối cảnh. Ghép nhóm theo một vài thuộc tính không xóa hết yếu tố gây nhiễu.

### 4.4 Đối thủ và đồng đội làm thay đổi đơn vị đo

Một nhiệm vụ chuẩn hóa riêng lẻ khác một trận thi đấu trực tiếp. Trong trận đối kháng không bạo lực, kết quả của một bên phụ thuộc bên kia; hai dòng của cùng trận không phải hai trận độc lập. Đổi avatar một người có thể thay đổi hành vi của đối phương, chứ không chỉ thêm một hệ số điểm.

Cần lưu match ID, đội hình, đối thủ, luật hòa, chế độ ghép đội và toàn bộ lượt đổi bên. Không lấy bộ phân tích điểm nhiệm vụ dưới đây rồi đổi tên trường score thành win rate. Muốn đánh giá trận trực tiếp, phải định nghĩa lại outcome, phép ghép cặp và đơn vị phân tích.

Mẫu chuẩn hóa vẫn có ích: nó tìm lỗi cơ học có thể tái hiện trước khi tổ chức thử trận. Nhưng kết quả của nó không chứng minh cân bằng meta, cân bằng đội hay cảm nhận công bằng trong thi đấu thực.

## 5. Đọc chênh lệch và tương tác mà không để trung bình đánh lừa

### 5.1 Chênh lệch trong cùng khối

Cố định slot và profile. Tại một khối, chênh lệch avatar là:

**Δavatar = điểm(Bloom) − điểm(Leaf).**

Lấy trung bình các chênh lệch cùng loại trên các khối trong kế hoạch, thay vì so mọi dòng Bloom với một tập Leaf có thành phần khác. Đổi thứ tự trừ sẽ đổi dấu; ghi rõ quy ước trước khi đọc bảng.

Tương tự:

- Δslot = điểm(east) − điểm(west).
- Δdevice = điểm(pad) − điểm(keys).

“Chênh lệch thiết bị” trong mô hình chỉ là chênh lệch giữa nhãn cấu hình đã tạo. Trong thử thật, profile, hỗ trợ, binding và phần cứng đều là phần định danh điều kiện, không chỉ tên loại thiết bị.

### 5.2 Hiệu ứng đơn giản và hiệu ứng chính

**Hiệu ứng đơn giản** giữ hai yếu tố còn lại tại mức cụ thể. Ví dụ Δavatar ở west + keys.

**Hiệu ứng chính** trong ma trận cân đối này lấy trung bình bốn hiệu ứng đơn giản của cùng yếu tố. Vì bốn ô có trọng số bằng nhau theo kế hoạch, phép tính có nghĩa rõ ràng. Nó không tự đại diện cơ cấu người chơi thực tế.

Nếu muốn một cơ cấu mục tiêu khác, phải công bố trọng số và dùng cùng cơ cấu cho các cấu hình. Không lấy tỉ trọng quan sát khác nhau làm trọng số rồi gọi kết quả là so sánh công bằng đã chuẩn hóa.

### 5.3 Tương tác hai yếu tố

Tương tác avatar × device trả lời: lợi thế Bloom so với Leaf có thay đổi khi đổi profile không?

**Iavatar,device = Δavatar(pad) − Δavatar(keys).**

Trong công thức lỗi của ví dụ:

- Δavatar(keys) = −6 điểm.
- Δavatar(pad) = +10 điểm.
- Tương tác = 10 − (−6) = 16 điểm.
- Trung bình hai chênh lệch = +2 điểm.

Nhìn riêng +2 có vẻ nằm trong biên 3 điểm, nhưng ở pad chênh lệch là +10. “Trung bình ổn” không xóa được tổ hợp gặp lỗi. Phép tương tác cho biết sự phụ thuộc giữa hai yếu tố, không tự xác định dòng mã gây ra nó.

Đừng nhầm hai cách gọi độ lớn: bài dùng **difference of differences** 16 điểm. Một mô hình hồi quy mã hóa mức −1/+1 có thể cho hệ số tương tác bằng 4 trong công thức của ví dụ. Hai con số không mâu thuẫn; chúng khác quy ước tỷ lệ. Ghi công thức thay vì chỉ ghi “interaction = 4”.

### 5.4 Các tầng kinh nghiệm cũng có thể triệt tiêu nhau

Nếu người mới có Δavatar = +10 và người quay lại có Δavatar = −6, trung bình cân đối vẫn +2. Đó không phải bằng chứng mọi người đều chỉ khác 2 điểm.

Bộ phân tích sẽ giữ các báo cáo theo nhóm đã khai báo, bên cạnh tổng thể. Tuy nhiên mỗi nhóm tổng hợp trong ví dụ chỉ chứa một actor qua nhiều seed. Tách bảng làm lộ lỗi tính toán triệt tiêu, không tạo ra bằng chứng về một dân số người chơi thật.

### 5.5 Mức điểm nền lớn không nên làm đổi các tương phản cộng tính

Nếu cộng 100 điểm nền như nhau vào mọi dòng, các chênh lệch trong cùng khối và tương tác phải giữ nguyên. Chương trình kiểm tra bất biến này.

Nhưng nếu đổi thang đo, ví dụ từ điểm sang phần trăm của mức tối đa riêng từng avatar, bạn đã đổi đại lượng. Phần trăm có thể hữu ích khi có lý do, nhưng cũng có thể che một lỗi điểm tuyệt đối. Tránh chuẩn hóa riêng từng cấu hình chỉ để làm chênh lệch biến mất.

## 6. Sản phẩm mẫu: lỗi cấu hình ẩn trong Hội Vườn Nhỏ

### 6.1 Đầu vào và ranh giới của ca

Ta có hai actor tổng hợp:

- moss, nhãn “new”, điểm nền 40.
- fern, nhãn “returning”, điểm nền 60.

Bốn seed 0, 1, 2, 3 chỉ cộng thêm chính giá trị seed vào điểm nền. Đây là biến thiên kiểm thử được dựng bằng công thức, không phải độ khó đo từ bản đồ.

Mã hóa ba yếu tố:

| Yếu tố | Mức −1 | Mức +1 |
|---|---|---|
| a: avatar | leaf | bloom |
| s: slot | west | east |
| d: profile | keys | pad |

Công thức gốc:

**score = base + a + 2s + 4ad.**

Bản sửa minh họa:

**score = base + a.**

Giữ hệ số a = 1 nghĩa là hai avatar còn chênh 2 điểm theo thiết kế của ca. Xóa 2s và 4ad là một **phép sửa công thức tổng hợp để thử bộ phát hiện**, không phải hướng dẫn xóa mọi lợi thế vị trí hoặc mọi đặc tính avatar trong game thật. Bạn phải điều tra nguyên nhân thực tế trước khi sửa engine.

Với moss, seed 0:

| Avatar | Slot | Profile | Điểm công thức gốc | Điểm công thức sửa |
|---|---|---|---:|---:|
| leaf | west | keys | 41 | 39 |
| bloom | west | keys | 35 | 41 |
| leaf | east | keys | 45 | 39 |
| bloom | east | keys | 39 | 41 |
| leaf | west | pad | 33 | 39 |
| bloom | west | pad | 43 | 41 |
| leaf | east | pad | 37 | 39 |
| bloom | east | pad | 47 | 41 |

Bạn có thể tính một dòng: leaf/west/keys có a = −1, s = −1, d = −1; score = 40 − 1 − 2 + 4 = 41.

### 6.2 Đầu ra cần có

Bộ phân tích phải:

1. Báo đủ 64/64 lượt theo manifest.
2. Tìm hiệu ứng chính avatar = 2, slot = 4, device = 0.
3. Tìm tương tác avatar × device = 16.
4. Không chấp nhận công thức gốc chỉ vì device trung bình bằng 0.
5. Báo bản sửa nằm trong giới hạn **mô hình**.
6. Nếu thiếu một dòng hoặc có lượt dừng/lỗi, trả INCOMPLETE thay vì PASS.
7. Báo thiếu route hủy riêng với báo cáo điểm.
8. Không sửa dữ liệu đầu vào trong quá trình phân tích.

Ba trạng thái điểm dùng trong ca:

- MODEL_REGRESSION_DETECTED: phép thử mô hình đã hoàn tất và có tương phản vượt biên khai báo.
- MODEL_WITHIN_LIMIT: phép thử mô hình đã hoàn tất và các tương phản được kiểm tra nằm trong biên.
- INCOMPLETE: thiếu ít nhất một tổ hợp hoặc có lượt không có kết quả hoàn thành; chưa chạy cổng số liệu đầy đủ.

Không trạng thái nào mang tên FAIR hoặc ACCESSIBLE. Tên cố ý giới hạn kết luận.

### 6.3 Tại sao tách route action khỏi điểm?

Giả sử mọi con số đều ổn nhưng Bloom/pad không hủy được lựa chọn. Chương trình có thể kiểm tra ba action thiết yếu move, collect, cancel trên cả hai avatar và cả hai profile.

ROUTE_COVERAGE_ONLY chỉ có nghĩa các dòng route được khai báo bật. Nó chưa kiểm tra chất lượng binding, dead zone, thao tác giữ, tổ hợp nút, nhận dạng UI hoặc lỗi của adapter vật lý. Một bảng nói có route có thể sai so với game thật; cần đối chiếu bằng tích hợp.

Bản demo cố tình tắt đúng một route Bloom/pad/cancel để đầu ra thể hiện lỗi riêng này.

### 6.4 Bốn quyết định thiết kế đáng giữ

**Dùng manifest độc lập.** Nếu suy danh sách dự kiến từ các dòng đã đến, dòng bị mất không còn được nhận ra là thiếu. Manifest khai báo trước cả các khối chưa có kết quả.

**Không im lặng bỏ các dòng không hoàn thành.** Chương trình đếm riêng withdrawn và technical. Cổng tổng hợp trở thành INCOMPLETE, không biến chúng thành điểm 0 và cũng không loại chúng để tạo kết luận đẹp.

**Báo đơn giản lẫn tương tác.** Hiệu ứng chính không đủ để bắt lỗi đổi dấu theo profile. Cổng kiểm tra cả các ô cố định và các nhóm đã khai báo.

**Giữ dữ liệu bất biến.** Phân tích không ghi đè điểm hay nhãn. Thử lại với thứ tự dòng đảo ngược vẫn phải cho cùng kết quả nội dung. Điều này tránh một loại lỗi “sửa dữ liệu trong khi báo cáo” khó phát hiện.

### 6.5 Sơ đồ một vòng đánh giá


```mermaid
flowchart TD
  A["Chốt câu hỏi, điều kiện và giới hạn"] --> B["Lập manifest các khối và tổ hợp"]
  B --> C["Kiểm tra đường vào action thiết yếu"]
  C --> D{"Có route hoặc lựa chọn thay thế khả thi?"}
  D -- "Chưa" --> E["Sửa rào cản và kiểm tra lại"]
  E --> C
  D -- "Có bằng chứng bước đầu" --> F["Thu kết quả và trạng thái thiếu/dừng/lỗi"]
  F --> G{"Đủ các ô theo kế hoạch?"}
  G -- "Không" --> H["Báo INCOMPLETE, không suy PASS"]
  G -- "Có" --> I["Tính chênh lệch trong khối"]
  I --> J["Xem tương tác và các nhóm đã khai báo"]
  J --> K{"Vượt biên hoặc còn bất định?"}
  K -- "Có" --> L["Tái hiện, nêu giả thuyết, sửa có kiểm soát"]
  L --> F
  K -- "Chưa thấy" --> M["Kiểm tra engine, thiết bị và người chơi phù hợp"]
  H --> B
```

## 7. Ví dụ chạy được: bộ phân tích ma trận ghép cặp

Lưu khối JavaScript sau vào một file, chẳng hạn fairness-audit.cjs, và chạy bằng Node.js có structuredClone. Chương trình không cài gói ngoài, không đọc dữ liệu cá nhân, không mở mạng và không phát điều khiển thiết bị. Cả fixture lẫn lỗi được tạo trong bộ nhớ.

Số lần khẳng định kiểm thử là số kiểm tra chương trình, không phải cỡ mẫu nghiên cứu người chơi. Tập 64 dòng chỉ là đầu vào tổng hợp có cấu trúc đầy đủ.

```javascript
"use strict";
const assert = require("node:assert/strict");
const FACTORS = Object.freeze({
  avatar: Object.freeze(["leaf", "bloom"]),
  slot: Object.freeze(["west", "east"]),
  device: Object.freeze(["keys", "pad"])
});
const NAMES = Object.keys(FACTORS);
const CELLS = [];
for (const avatar of FACTORS.avatar)
  for (const slot of FACTORS.slot)
    for (const device of FACTORS.device)
      CELLS.push(Object.freeze({ avatar, slot, device }));
const clone = x => structuredClone(x);
const cellKey = x => NAMES.map(k => x[k]).join("/");
const rowKey = x => JSON.stringify([x.blockId, cellKey(x)]);
const mean = xs => xs.reduce((a, b) => a + b, 0) / xs.length;
function need(ok, message) {
  if (!ok) throw new Error(message);
}
function validateManifest(manifest) {
  need(Array.isArray(manifest) && manifest.length > 0 &&
       manifest.length <= 10000, "manifest size");
  const seen = new Set();
  const actorGroups = new Map();
  const plannedPairs = new Set();
  for (const b of manifest) {
    need(b && typeof b === "object", "block object");
    need(typeof b.blockId === "string" && b.blockId.length > 0 &&
         b.blockId.length <= 80 && !seen.has(b.blockId), "block id");
    need(typeof b.actorId === "string" && b.actorId.length > 0 &&
         b.actorId.length <= 80, "actor id");
    need(["new", "returning"].includes(b.familiarity), "stratum");
    need(Number.isSafeInteger(b.seed) && b.seed >= 0, "seed");
    need(b.build === "garden-audit-v1", "build");
    const pair = JSON.stringify([b.actorId, b.seed]);
    need(!plannedPairs.has(pair), "duplicate actor/seed");
    need(!actorGroups.has(b.actorId) ||
         actorGroups.get(b.actorId) === b.familiarity, "actor stratum changed");
    plannedPairs.add(pair);
    actorGroups.set(b.actorId, b.familiarity);
    seen.add(b.blockId);
  }
}
function validateRows(manifest, rows) {
  validateManifest(manifest);
  need(Array.isArray(rows) && rows.length <= manifest.length * 8, "rows size");
  const blocks = new Map(manifest.map(b => [b.blockId, b]));
  const table = new Map();
  const counts = { planned: manifest.length * 8, received: rows.length,
                   completed: 0, withdrawn: 0, technical: 0, missing: 0 };
  for (const r of rows) {
    need(r && typeof r === "object" && blocks.has(r.blockId), "unknown block");
    const b = blocks.get(r.blockId);
    need(r.actorId === b.actorId && r.build === b.build &&
         r.seed === b.seed, "row identity");
    for (const name of NAMES)
      need(FACTORS[name].includes(r[name]), "factor " + name);
    need(["completed", "withdrawn", "technical"].includes(r.status), "status");
    if (r.status === "completed") {
      need(Number.isSafeInteger(r.score) && r.score >= 0 &&
           r.score <= 1000000, "score");
    } else {
      need(r.score === null, "noncompleted score must be null");
    }
    const key = rowKey(r);
    need(!table.has(key), "duplicate row");
    table.set(key, r);
    counts[r.status]++;
  }
  counts.missing = counts.planned - counts.received;
  return { table, counts };
}
function summarize(manifest, table) {
  const simple = {};
  const perBlock = [];
  for (const b of manifest) {
    const local = {};
    for (const factor of NAMES) {
      const others = NAMES.filter(k => k !== factor);
      const [lo, hi] = FACTORS[factor];
      for (const x of FACTORS[others[0]])
        for (const y of FACTORS[others[1]]) {
          const base = { blockId: b.blockId,
                         [others[0]]: x, [others[1]]: y };
          const l = table.get(rowKey({ ...base, [factor]: lo })).score;
          const h = table.get(rowKey({ ...base, [factor]: hi })).score;
          const label = factor + "|" + others[0] + "=" + x +
                        "," + others[1] + "=" + y;
          local[label] = h - l;
          (simple[label] ??= []).push(h - l);
        }
    }
    perBlock.push({ blockId: b.blockId, effects: local });
  }
  const simpleMean = Object.fromEntries(
    Object.entries(simple).map(([key, values]) => [key, mean(values)])
  );
  const main = {};
  for (const factor of NAMES)
    main[factor] = mean(Object.entries(simpleMean)
      .filter(([key]) => key.startsWith(factor + "|"))
      .map(([, value]) => value));
  function interaction(first, second) {
    const third = NAMES.find(k => k !== first && k !== second);
    const [f0, f1] = FACTORS[first];
    const [s0, s1] = FACTORS[second];
    const values = [];
    for (const b of manifest)
      for (const t of FACTORS[third]) {
        const at = (f, s) => table.get(rowKey({
          blockId: b.blockId, [first]: f, [second]: s, [third]: t
        })).score;
        values.push((at(f1, s1) - at(f0, s1)) -
                    (at(f1, s0) - at(f0, s0)));
      }
    return mean(values);
  }
  return {
    main,
    simpleMean,
    interactions: {
      avatar_device: interaction("avatar", "device"),
      avatar_slot: interaction("avatar", "slot"),
      slot_device: interaction("slot", "device")
    },
    perBlock
  };
}
function analyze(manifest, rows, limits = { simple: 3, interaction: 4 }) {
  need(limits && Number.isFinite(limits.simple) && limits.simple >= 0 &&
       Number.isFinite(limits.interaction) && limits.interaction >= 0,
       "limits");
  const { table, counts } = validateRows(manifest, rows);
  if (counts.missing || counts.withdrawn || counts.technical) {
    return { status: "INCOMPLETE", counts, overall: null, strata: null,
             violations: [] };
  }
  const overall = summarize(manifest, table);
  const strata = {};
  for (const level of ["new", "returning"]) {
    const group = manifest.filter(b => b.familiarity === level);
    if (group.length) strata[level] = summarize(group, table);
  }
  const violations = [];
  for (const [scope, result] of [["all", overall], ...Object.entries(strata)]) {
    for (const [name, value] of Object.entries(result.simpleMean))
      if (Math.abs(value) > limits.simple)
        violations.push({ scope, kind: "simple", name, value });
    for (const [name, value] of Object.entries(result.interactions))
      if (Math.abs(value) > limits.interaction)
        violations.push({ scope, kind: "interaction", name, value });
  }
  return {
    status: violations.length ? "MODEL_REGRESSION_DETECTED" : "MODEL_WITHIN_LIMIT",
    counts, overall, strata, violations
  };
}
function makeManifest() {
  const result = [];
  for (let seed = 0; seed < 4; seed++)
    for (const [actorId, familiarity] of [["moss", "new"], ["fern", "returning"]])
      result.push({ blockId: actorId + ":" + seed, actorId, familiarity,
                    seed, build: "garden-audit-v1" });
  return result;
}
function synth(manifest, patched = false) {
  return manifest.flatMap(b => CELLS.map(c => {
    const a = c.avatar === "bloom" ? 1 : -1;
    const s = c.slot === "east" ? 1 : -1;
    const d = c.device === "pad" ? 1 : -1;
    const base = (b.actorId === "moss" ? 40 : 60) + b.seed;
    const score = base + a + (patched ? 0 : 2 * s + 4 * a * d);
    return { blockId: b.blockId, actorId: b.actorId, build: b.build,
             seed: b.seed, ...c, status: "completed", score };
  }));
}
const ACTIONS = Object.freeze(["move", "collect", "cancel"]);
function auditRoutes(routes) {
  need(Array.isArray(routes) && routes.length <= 1000, "routes size");
  const seen = new Set();
  const enabled = new Set();
  for (const r of routes) {
    need(r && FACTORS.avatar.includes(r.avatar) &&
         FACTORS.device.includes(r.device) &&
         ACTIONS.includes(r.action) &&
         typeof r.enabled === "boolean", "route");
    const key = JSON.stringify([r.avatar, r.device, r.action]);
    need(!seen.has(key), "duplicate route");
    seen.add(key);
    if (r.enabled) enabled.add(key);
  }
  const missing = [];
  for (const avatar of FACTORS.avatar)
    for (const device of FACTORS.device)
      for (const action of ACTIONS)
        if (!enabled.has(JSON.stringify([avatar, device, action])))
          missing.push({ avatar, device, action });
  return { status: missing.length ? "INPUT_ROUTE_MISSING" : "ROUTE_COVERAGE_ONLY",
           missing };
}
function completeRoutes() {
  return FACTORS.avatar.flatMap(avatar => FACTORS.device.flatMap(device =>
    ACTIONS.map(action => ({ avatar, device, action, enabled: true }))));
}
let checks = 0;
function eq(actual, expected) { assert.deepEqual(actual, expected); checks++; }
function bad(fn) { assert.throws(fn); checks++; }
const manifest = makeManifest();
const rows = synth(manifest);
const before = JSON.stringify(rows);
const raw = analyze(manifest, rows);
const fixed = analyze(manifest, synth(manifest, true));
eq(raw.counts, { planned: 64, received: 64, completed: 64,
                  withdrawn: 0, technical: 0, missing: 0 });
eq(raw.status, "MODEL_REGRESSION_DETECTED");
eq(raw.overall.main, { avatar: 2, slot: 4, device: 0 });
eq(raw.overall.interactions, { avatar_device: 16, avatar_slot: 0, slot_device: 0 });
eq(raw.overall.simpleMean["avatar|slot=west,device=keys"], -6);
eq(raw.overall.simpleMean["avatar|slot=west,device=pad"], 10);
eq(fixed.status, "MODEL_WITHIN_LIMIT");
eq(fixed.overall.main, { avatar: 2, slot: 0, device: 0 });
eq(fixed.overall.interactions, { avatar_device: 0, avatar_slot: 0, slot_device: 0 });
eq(JSON.stringify(rows), before);
eq(analyze(manifest, [...rows].reverse()), raw);
eq(analyze([...manifest].reverse(), rows).overall.main, raw.overall.main);
const short = analyze(manifest, rows.slice(1));
eq(short.status, "INCOMPLETE");
eq(short.counts.missing, 1);
eq(short.overall, null);
for (const status of ["withdrawn", "technical"]) {
  const copy = clone(rows);
  copy[0].status = status; copy[0].score = null;
  const r = analyze(manifest, copy);
  eq(r.status, "INCOMPLETE");
  eq(r.counts[status], 1);
  eq(r.overall, null);
}
const duplicate = clone(rows); duplicate[1] = clone(duplicate[0]);
bad(() => analyze(manifest, duplicate));
for (const [key, value] of [["score", NaN], ["score", -1], ["score", 0.5],
                            ["slot", "north"], ["actorId", "other"],
                            ["build", "wrong"], ["seed", 999]]) {
  const copy = clone(rows); copy[0][key] = value;
  bad(() => analyze(manifest, copy));
}
const inconsistent = clone(manifest);
inconsistent[2].familiarity = "returning";
bad(() => analyze(inconsistent, rows));
const repeatedPair = clone(manifest);
repeatedPair[2].seed = repeatedPair[0].seed;
bad(() => analyze(repeatedPair, rows));
bad(() => analyze([], []));
bad(() => analyze([...manifest, manifest[0]], rows));
bad(() => analyze(manifest, rows, { simple: -1, interaction: 4 }));
bad(() => analyze(manifest, rows, { simple: 3, interaction: Infinity }));
eq(analyze(manifest, synth(manifest, true), { simple: 2, interaction: 0 }).status,
   "MODEL_WITHIN_LIMIT");
eq(analyze(manifest, synth(manifest, true), { simple: 1.99, interaction: 0 }).status,
   "MODEL_REGRESSION_DETECTED");
const heterogeneous = synth(manifest, true);
for (const r of heterogeneous) {
  const a = r.avatar === "bloom" ? 1 : -1;
  r.score += (r.actorId === "moss" ? 4 : -4) * a;
}
const mixed = analyze(manifest, heterogeneous);
eq(mixed.overall.main.avatar, 2);
eq(mixed.strata.new.main.avatar, 10);
eq(mixed.strata.returning.main.avatar, -6);
eq(mixed.status, "MODEL_REGRESSION_DETECTED");
eq(auditRoutes(completeRoutes()).status, "ROUTE_COVERAGE_ONLY");
const missingRoute = completeRoutes();
missingRoute.find(r => r.avatar === "bloom" &&
  r.device === "pad" && r.action === "cancel").enabled = false;
eq(auditRoutes(missingRoute), {
  status: "INPUT_ROUTE_MISSING",
  missing: [{ avatar: "bloom", device: "pad", action: "cancel" }]
});
bad(() => auditRoutes([...completeRoutes(), completeRoutes()[0]]));
for (let offset = 0; offset <= 100; offset++) {
  const shifted = rows.map(r => ({ ...r, score: r.score + offset }));
  eq(analyze(manifest, shifted).overall.main, raw.overall.main);
  eq(analyze(manifest, shifted).overall.interactions, raw.overall.interactions);
}
function compact(r) {
  return { status: r.status, counts: r.counts, main: r.overall?.main ?? null,
           interactions: r.overall?.interactions ?? null };
}
console.log(JSON.stringify({
  original: compact(raw), patched: compact(fixed),
  missingTrial: compact(short), routes: auditRoutes(missingRoute)
}, null, 2));
console.log("checks=" + checks);
```

## 8. Đọc đầu ra và những điều chương trình cố ý không làm

### 8.1 Kết quả chính

Lần chạy nguyên khối phải kết thúc bằng **checks=246**. JSON trước đó có các kết quả chính:

| Trường hợp | Trạng thái | Hiệu ứng chính avatar / slot / device | Tương tác avatar × device |
|---|---|---|---:|
| Công thức gốc | MODEL_REGRESSION_DETECTED | 2 / 4 / 0 điểm | 16 điểm |
| Công thức sửa | MODEL_WITHIN_LIMIT | 2 / 0 / 0 điểm | 0 điểm |
| Bỏ một dòng | INCOMPLETE | Không tính | Không tính |
| Tắt Bloom/pad/cancel | INPUT_ROUTE_MISSING | Báo cáo route riêng | Không áp dụng |

Bản gốc bị gắn cờ không chỉ vì slot = 4. Ngay cả khi xóa riêng 2s, chênh lệch avatar theo profile −6/+10 và tương tác 16 vẫn còn. Nếu sửa riêng 4ad nhưng để 2s, slot = 4 vẫn vượt biên. Kiểm tra từng giả thuyết là cách biết bản sửa đã giải quyết vấn đề nào.

Các trường simpleMean trong báo cáo đầy đủ cho phép đọc từng lát cắt. Chẳng hạn:

- avatar|slot=west,device=keys bằng −6.
- avatar|slot=west,device=pad bằng +10.
- device|avatar=leaf,slot=west bằng −8.
- device|avatar=bloom,slot=west bằng +8.

Một dấu âm không tự nghĩa là một thiết bị “xấu”. Nó biểu diễn hướng của một chênh lệch trong ca tổng hợp. Phải đọc cùng quy ước high − low, cấu hình và cơ chế tạo dữ liệu.

### 8.2 Tại sao báo cáo có cả all và strata?

all dùng tất cả các khối theo trọng số bằng nhau trong manifest. strata tính lại cho từng nhãn kinh nghiệm có trong kế hoạch. Cổng kiểm tra các hiệu ứng đơn giản và tương tác ở cả hai phạm vi.

Trong test heterogeneous, hiệu ứng avatar tổng thể vẫn +2 nhưng hai nhóm là +10 và −6. Cổng phải phát hiện. Trường hợp này minh họa một lỗi tổng hợp có thể tái hiện, không ước lượng mức độ chênh lệch của người mới hay người có kinh nghiệm thật.

Nếu nghiên cứu thật có nhiều lần thử trên một người, không được dùng số dòng làm số người độc lập. Khi cần độ bất định, đơn vị lấy mẫu lại hoặc mô hình phải tôn trọng cấu trúc người/nhóm/trận. Bài này chưa cài bootstrap, khoảng tin cậy, kiểm định giả thuyết hoặc mô hình hỗn hợp; đừng thêm chữ “có ý nghĩa thống kê” vào đầu ra.

### 8.3 Tại sao không suy điểm cho một ô bị thiếu?

Một ô có thể thiếu do mất telemetry, người dừng, adapter lỗi hoặc nhiệm vụ chưa kết thúc. Các nguyên nhân không tương đương. Điền bằng trung bình hoặc điểm 0 sẽ thêm giả định chưa được cho phép.

Cách xử lý minh bạch trong ví dụ:

- Dòng chưa nhận: missing tăng.
- Người dừng: status withdrawn, score phải null.
- Lỗi kỹ thuật: status technical, score phải null.
- Dòng hoàn thành thật: score là số nguyên trong miền quy định, kể cả 0.

Nếu bất kỳ trường hợp không hoàn thành nào có mặt, báo cáo điểm của toàn thiết kế là INCOMPLETE. Bạn vẫn giữ được số lượng từng loại để điều tra. Không dùng “thu thêm cho đủ” như lý do ép người đã dừng tiếp tục; một lần đánh giá mới cần kế hoạch và sự tự nguyện phù hợp.

Quy tắc này cố ý bảo thủ. Trong sản phẩm thật, một kế hoạch phân tích có thể cho phép báo cáo mô tả có điều kiện hoặc mô hình cho dữ liệu không đầy đủ. Khi đó phải nêu rõ giả định, không đổi chính sách sau khi xem tổ hợp nào bị bất lợi.

### 8.4 Phạm vi mà validator thực sự xác minh

Bộ kiểm tra xác minh:

- block ID không trùng.
- Mỗi actor/seed xuất hiện đúng một lần trong manifest của schema này.
- Nhãn kinh nghiệm của cùng actor không tự thay đổi giữa các seed.
- Mỗi dòng thuộc một khối đã khai báo, đúng actor/build/seed.
- Ba yếu tố có giá trị trong danh sách hợp lệ.
- Không có hai dòng chiếm cùng một ô.
- Kết quả số chỉ gắn với completed và nằm trong miền đã định.
- Không có kết luận đầy đủ khi thiếu ô hoặc có lượt không hoàn thành.
- Phân tích không biến đổi mảng đầu vào.

Nó **không** xác minh các dòng nói thật. Một producer có thể gắn nhãn nhầm nhưng nhất quán; validator không có engine, camera hoặc thiết bị để đối chiếu. Build ID đúng cũng không chứng minh binary hoặc mọi cài đặt thật giống nhau.

Muốn mở rộng schema để có lượt lặp cùng actor/seed, phải thêm replicate ID rõ ràng vào định danh và kế hoạch. Đừng chỉ tắt kiểm tra trùng rồi vô tình cho một cấu hình nhiều trọng số hơn.

### 8.5 Mô hình không phải bộ mô phỏng người chơi

Hàm synth được viết để tạo các tương phản biết trước. Nó không mô phỏng kỹ năng, phản xạ, độ mỏi hoặc cảm nhận người chơi; không giả lập input lag; không chạy luật di chuyển hay thu thập hạt.

Điều ta kiểm tra được là: khi dữ liệu chứa kiểu lệch này, bộ phân tích có phát hiện và báo đúng không? Đây là một lớp kiểm thử quan trọng nhưng nhỏ. Chạy nó trên mọi máy vẫn không biến nó thành phép thử thiết bị vật lý.

## 9. Từ phát hiện đến kiểm tra trong engine

### 9.1 Avatar: tính cách khác nhau không nhất thiết là bất công

Avatar có thể khác có chủ ý: một robot mang nhiều hạt nhưng quay chậm; robot khác mang ít nhưng đổi hướng nhanh. Mục tiêu không phải xóa sự khác biệt, mà làm rõ:

- Nhiệm vụ nào mỗi lựa chọn được kỳ vọng có lợi?
- Bất lợi có được truyền đạt trước không?
- Có tổ hợp nào làm một avatar mất action thiết yếu?
- Mức độ khác biệt có phù hợp độ dài lượt và bản đồ?
- Chọn avatar có ảnh hưởng đến khả năng tiếp cận cơ bản không?
- Có lựa chọn thực sự khả thi cho người không dùng được cấu hình đầu vào mặc định không?

Một avatar “nhanh” dễ thắng nhiệm vụ ngắn không tự chứng minh toàn trò chơi mất cân bằng. Nhưng nếu mọi nhiệm vụ quan trọng đều thưởng cùng một loại tốc độ, lựa chọn chậm có thể chỉ là một nhược điểm chưa được bù.

Tách lỗi hình ảnh khỏi lỗi mô phỏng: mesh lớn không nên vô tình kéo collider tương tác lớn nếu thiết kế không nói vậy; nhãn avatar không được làm đổi thứ tự xử lý; hiệu ứng trang trí không được che thông tin chỉ của một lựa chọn. Nếu thay avatar nhưng vẫn dùng collider khác, ghi đó là một phần của điều kiện, không gọi là đổi skin thuần túy.

### 9.2 Vị trí: cùng khoảng cách chưa phải cùng cơ hội

Hai đường có cùng chiều dài nhưng một đường có nhiều lần quay, ít dấu mốc hoặc camera khó hơn. Trong game có vật cản động, thời điểm xuất phát và pha vật thể có thể tạo lợi thế vị trí.

Bộ test vị trí nên tách:

1. Khoảng cách và chi phí đường đi theo luật đã khai báo.
2. Số thao tác cần thiết và các ngưỡng thời gian.
3. Khả năng nhìn thấy, đọc và tiếp cận thông tin.
4. Thứ tự ưu tiên khi hai người yêu cầu cùng một vật phẩm.
5. Pha sự kiện tại lúc bắt đầu.
6. Điểm xuất hiện lại và thứ được giữ khi thử lại.

Nếu actor ID nhỏ luôn thắng tranh chấp vì vòng lặp duyệt theo ID, đổi slot vẫn có thể không tìm ra lỗi. Hãy đổi cả thứ tự xử lý, ID và quyền đi trước theo kế hoạch riêng. Đừng gộp những yếu tố này thành “bên trái” nếu dữ liệu thực tế thay nhiều thứ cùng lúc.

Để kiểm thử đối xứng, đặt bất biến cụ thể: sau phép phản chiếu hợp lệ, chuyển động tương ứng phải có cùng chi phí, điểm và khả năng thực hiện theo luật. Điều đó chưa đảm bảo người chơi đọc hai phía dễ như nhau; cần kiểm tra trải nghiệm tiếp theo.

### 9.3 Thiết bị: cùng action, không cùng cách thực hiện

Một lớp action chung là nền tảng tốt: move, collect, cancel, pause không nên gắn chặt vào phím vật lý trong luật gameplay. Godot InputMap và Unity Input System đều có cơ chế binding phù hợp để triển khai ý tưởng này, theo phiên bản dự án.

Nhưng lớp action không đủ. Cần kiểm tra:

- Analog và digital có cùng giới hạn vận tốc thiết kế không?
- Đường chéo có vượt trần do cộng hai trục không?
- Dead zone có làm mất vùng đầu vào nhỏ cần thiết không?
- Độ nhạy, đường cong và phạm vi chỉnh có hợp lý không?
- Có đường thay thế cho giữ dài, nhấn liên tiếp hoặc nhiều nút đồng thời không?
- Hủy, quay lại và đổi lựa chọn có dùng được bằng cùng phương thức không?
- UI đã tiêu thụ nút xác nhận có ngăn lệnh collect rơi xuống gameplay không?
- Khi cắm/rút/đổi thiết bị hoặc mất focus, action giữ có bị kẹt không?
- Khi remap, gợi ý trên màn hình có phản ánh mapping mới không?

Các phép thử này kiểm tra **hợp đồng đầu vào**, không buộc mọi thiết bị tạo cùng chuỗi giá trị analog. Một nút digital không có vô hạn mức trung gian. Thiết kế có thể cần hỗ trợ lựa chọn mức, đi chậm, tự giữ hoặc cơ chế tương đương thay vì giả vờ dữ liệu vật lý giống nhau.

### 9.4 Đo độ trễ đúng ranh giới

Độ trễ từ action nội bộ đến cập nhật state khác độ trễ từ chạm thiết bị đến hình ảnh hoặc âm thanh mà người dùng nhận được. Chỉ log thời điểm callback không đo toàn bộ chuỗi.

Khi độ trễ thuộc giả thuyết:

- Ghi ranh giới đo, đồng hồ và đơn vị.
- Khóa hoặc ghi cấu hình hiển thị, tốc độ khung hình và chế độ xử lý input.
- Kiểm tra polling, buffered input, timestamp và bước mô phỏng.
- Phân biệt độ trễ trung bình với đuôi chậm và jitter.
- Không gọi số thời gian sinh từ công thức là đo end-to-end.
- Đặt phương pháp thiết bị thật thành một công việc xác minh riêng có tài nguyên và quyền phù hợp.

Mã trong bài không đo độ trễ nào. Nếu một profile đạt điểm thấp hơn trong bộ dữ liệu thật, đừng mặc nhiên gán nguyên nhân cho input lag trước khi có bằng chứng.

### 9.5 Một replay xác định trả lời câu hỏi nào?

Replay cùng chuỗi action đã chuẩn hóa giúp cô lập lỗi mô phỏng: ví dụ cùng yêu cầu collect nhưng một slot nhận hai điểm. Nó cũng có thể bỏ qua chính rào cản ở lớp adapter vật lý.

Vì vậy nên có hai lớp:

- **Replay action**: cùng ý định ngữ nghĩa, xác minh luật và mô phỏng.
- **Thử đường input hoàn chỉnh**: kiểm tra mapping, focus, hủy và các giới hạn thực tế của cấu hình.

Nếu chỉ chạy lớp đầu, tên test phải nói “luật sau khi nhận action”. Không gọi đó là kiểm tra mọi thiết bị. Nếu chỉ chạy lớp sau, khó biết lỗi nằm ở luật, adapter hay khác biệt hành vi; khi ấy replay có thể giúp điều tra.

## 10. Lựa chọn hỗ trợ và quyền tham gia

### 10.1 Tương đương chức năng không đồng nghĩa ép đồng nhất thao tác

Một người dùng toggle để duy trì tưới cây và người khác giữ nút có thể cùng yêu cầu một trạng thái “đang tưới”. Cách chuyển ý định thành hành động khác nhau nhưng chức năng có thể tương đương.

Điều quan trọng là luật chi phí, thời gian và hủy được xác định, phản hồi rõ ràng và có lựa chọn phù hợp. Đừng đo “số lần nhấn ít hơn” rồi tự kết luận có lợi thế không chấp nhận được. Bài toán thiết kế là loại rào cản không cần thiết mà không làm sai hợp đồng của chế độ.

Nếu một hỗ trợ thay đổi thông tin hoặc tự thực hiện quyết định chiến lược, hãy phân tích tác động trong đúng chế độ. Không giấu khác biệt đó, nhưng cũng không dùng nó để phủ nhận mọi hỗ trợ đầu vào.

### 10.2 Không giải quyết công bằng bằng cách loại người chơi

“Chỉ cho dùng một loại thiết bị” có thể đơn giản hóa một cuộc thử cơ học, nhưng không chứng minh sản phẩm công bằng hơn. Nó cũng có thể làm mất đường tham gia của người dùng công nghệ hỗ trợ.

Nếu cần phạm vi hẹp để kiểm thử, ghi rõ đây là phạm vi nghiên cứu tạm thời và lập kế hoạch cho các cấu hình còn thiếu. Nếu trò chơi có các playlist hoặc luật riêng, mô tả mục tiêu, quyền lựa chọn và giới hạn bằng ngôn ngữ trung tính; không tự động xếp hỗ trợ cơ bản thành một nhóm kém giá trị.

Những quyết định phát hành hoặc phân chia cộng đồng có hệ quả rộng hơn bộ test này. Chúng cần thiết kế sản phẩm và đánh giá với những người có nhu cầu liên quan, không thể suy từ 64 dòng tổng hợp.

### 10.3 Thu ít dữ liệu nhưng đúng câu hỏi

Để thử thao tác, thường cần biết cấu hình và các rào cản chức năng liên quan, không cần thu chẩn đoán hoặc thông tin nhạy cảm không phục vụ câu hỏi.

Có thể hỏi người tham gia muốn dùng loại đầu vào nào, có cần phương án thay giữ nút không, và phần nào của nhiệm vụ họ chọn thử. Giải thích dữ liệu nào được lưu, mục đích, thời hạn và quyền dừng theo quy trình được chấp thuận. Dùng mã nghiên cứu thay danh tính trong bảng phân tích khi phù hợp.

Một nhãn giả hoặc bảng đã bỏ tên không tự đảm bảo ẩn danh. Tổ hợp thiết bị hiếm, thời gian và thông tin tự do vẫn có thể nhận diện người. Không công bố ô nhỏ hoặc bản ghi chi tiết chỉ vì muốn một bảng tương tác đầy đủ.

### 10.4 Menu cũng nằm trên đường đến trận chơi

Người chơi không tới được màn remap hoặc không thoát được hộp thoại thì kết quả gameplay của họ sẽ không xuất hiện. Nếu chỉ phân tích người đã vào trận, bạn có thể bỏ qua rào cản lớn nhất.

Giữ riêng các giai đoạn:

1. Vào menu.
2. Chọn hoặc chỉnh cấu hình.
3. Bắt đầu nhiệm vụ.
4. Thực hiện các action thiết yếu.
5. Hoàn thành hoặc chọn dừng.
6. Xem kết quả và quay lại.

Kiểm tra bàn phím hoặc tay cầm chỉ dùng một phương thức từ đầu đến cuối, không được âm thầm dùng chuột giúp ở giữa rồi tính là hoàn thành độc lập. Với phương thức thay thế, dùng quy trình phù hợp và tôn trọng sự lựa chọn của người tham gia.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa cụ thể |
|---|---|---|
| Avatar có tỉ lệ thắng đẹp nhưng một profile luôn khó dùng | Tổng hợp che tương tác | Tách avatar × profile trong các khối tương ứng; kiểm tra route thực tế |
| Hai bên hòa điểm nhưng một bên luôn đi trước | Tần suất đi trước không được ghi | Thêm yếu tố quyền đi trước, đổi luân phiên và đối chiếu trong cùng khối |
| Đổi skin làm đổi khả năng thu hạt | Collider hoặc origin gắn vào mesh | Ghi thông số thực tế, so replay cùng action và kiểm tra bộ phận sở hữu collider |
| Mọi avatar đều tốt ở phía đông | Vị trí có đường ngắn, ít vật cản hoặc dễ đọc hơn | Đổi slot, phản chiếu layout riêng, đo từng giả thuyết thay vì thêm điểm bù ngay |
| Profile keys thỉnh thoảng nhận hai lần collect | UI và gameplay cùng xử lý một press | Xác định nơi tiêu thụ input, loại repeat không phù hợp và thử mở/đóng menu |
| Tay cầm đi chéo nhanh hơn | Chuẩn hóa vector hoặc processor khác | So trần tốc độ theo hướng với cấu hình đã khóa; không bỏ dead zone để che lỗi |
| Không thấy chênh lệch device | Lợi thế trái dấu giữa hai avatar | Xem hiệu ứng đơn giản và difference of differences |
| Bản báo cáo pass sau một dòng telemetry mất | Danh sách dự kiến suy từ dữ liệu đã nhận | Dùng manifest độc lập, kiểm tra missing trước tính kết luận |
| Nhiều người dừng nhưng thời gian hoàn thành rất tốt | Chỉ tính người về đích | Giữ số lượt phân công, dừng, lỗi và hoàn thành; ghi rõ thời gian có điều kiện |
| Số lần thử tăng làm khoảng kết luận quá hẹp | Coi lượt lặp trên cùng người là độc lập | Giữ participant/session/match structure và chọn phương pháp độ bất định tương ứng |
| Mẫu trái/phải đầy đủ nhưng kết quả đổi theo thứ tự test | Học, mỏi hoặc build khác | Cân đối thứ tự, có nghỉ, khóa build và tách giai đoạn thử |
| Route hủy được khai báo nhưng người không hủy được | Adapter hoặc focus không đúng trạng thái | Chạy từ thiết bị vào UI/gameplay đầy đủ, thử từng trạng thái chuẩn bị/hủy |
| Mọi support bị tắt để “công bằng” | Nhầm tính đồng nhất với khả năng tiếp cận | Tách ý định chức năng khỏi thao tác; kiểm tra lựa chọn thay thế khả thi |
| Sau patch chỉ số tốt hơn nhưng trò chơi khó hiểu | Chỉ tối ưu điểm tổng hợp | Kiểm tra readable cues và nhiệm vụ thực, đối chiếu với quan sát tự nguyện |
| Test đổi thứ tự mảng làm thay đổi kết luận | Ghép cặp theo index hoặc trạng thái toàn cục | Ghép theo định danh, dùng hàm thuần và thêm test permutation |
| Bảng ghi “chắc chắn công bằng” sau mô phỏng | Vượt phạm vi bằng chứng | Đổi thành kết luận giới hạn, liệt kê phần chưa đo và bước xác minh kế tiếp |

Chỉ dùng bảng như các giả thuyết điều tra. Một triệu chứng không chứng minh nguyên nhân đã nêu. Tái hiện điều kiện, thu bằng chứng và chạy lại regression trước khi kết luận.

## 11. Quy trình áp dụng vào một nguyên mẫu

### 11.1 Lập baseline có thể khôi phục

Chọn một build, một cấu hình cân bằng và một bản đồ nhỏ. Ghi toàn bộ phiên bản liên quan; nếu có sinh thủ tục, lưu seed và định danh bộ sinh, không chỉ một số seed trơ trọi.

Lưu định nghĩa các action, cửa sổ hợp lệ, luật điểm và cách xử lý khi nhiều người cùng tương tác. Những điều này giúp phân biệt thay đổi cân bằng có chủ ý với hồi quy kỹ thuật.

### 11.2 Kiểm tra route trước khi thu điểm

Lập bảng action thiết yếu theo avatar/profile/trạng thái. Đánh dấu không chỉ binding mà cả hủy, trở lại và phục hồi sau mất focus.

Nếu một đường không tồn tại, sửa hoặc cung cấp phương án thay thế trước. Không dùng hiệu suất trung bình của người đã vượt qua rào cản để biện minh rằng route đó không cần thiết.

### 11.3 Chạy hồi quy mô phỏng nhỏ

Dùng action replay hoặc mô hình luật để tìm:

- Lỗi thứ tự ID.
- Trần vận tốc khác nhau.
- Tính điểm lặp.
- Cửa sổ hủy khác không chủ ý.
- Vị trí phản chiếu không còn tương ứng.
- Tổ hợp cấu hình không xuất hiện trong manifest.

Giữ fixture lỗi tối thiểu sau khi sửa. Tên fixture nên mô tả hành vi và phạm vi, chẳng hạn avatar-profile-sign-reversal, thay vì fair-all-devices.

### 11.4 Thu bằng chứng tích hợp

Khi thử engine, không lấy trạng thái nội bộ làm bằng chứng giao diện đã hiển thị. Kiểm tra viewport, UI focus, lựa chọn remap, hướng camera, actual binding và trạng thái pause.

Chạy trên đúng thiết bị trong phạm vi và ghi phiên bản. Nếu một tổ hợp không được thử, gọi là chưa có bằng chứng thay vì tự suy từ tổ hợp gần giống.

### 11.5 Quan sát nhiệm vụ với người tham gia phù hợp

Chuẩn bị nhiệm vụ rõ ràng, thời gian làm quen, quyền dừng và phương thức tương tác do người tham gia chọn. Không cần biến mọi bước thành một cuộc thi căng thẳng; phần thực hiện chức năng và phần kết quả thi đấu có thể được đánh giá riêng.

Ghi quan sát “không tìm thấy action hủy bằng profile P trong bước X”, khác với diễn giải “người dùng không biết chơi”. Tìm bằng chứng phản bác giả thuyết của nhóm thiết kế, không chỉ xác nhận điều mong đợi.

### 11.6 Chọn một sửa đổi và giữ đối chứng

Nếu nghi tương tác avatar/profile đến từ độ nhạy, không đồng thời sửa cả độ nhạy, tốc độ avatar và vị trí hạt đầu tiên rồi quy mọi thay đổi cho một nguyên nhân.

Bạn có thể cần nhiều bản sửa để giải quyết một vấn đề, nhưng nên biết mỗi bản sửa kiểm tra giả thuyết nào. Giữ các test route, kết quả và guardrail. Một bản sửa giảm chênh lệch nhưng khiến cả hai cấu hình khó dùng hơn không tự là tiến bộ.

### 11.7 Viết kết luận kèm điều chưa biết

Mẫu ngắn:

> Với build H, hai avatar, hai slot và hai profile trong fixture tổng hợp đã khai báo, bộ phân tích tìm được lệch slot 4 điểm và tương tác avatar × profile 16 điểm. Công thức sửa không vượt biên mô hình. Chưa có đo engine, thiết bị, trận trực tiếp hoặc người chơi; bước tiếp theo là tái hiện nguyên nhân trên đường input đầy đủ và đánh giá nhiệm vụ tương ứng.

Khi có dữ liệu thật, thay phần bằng chứng bằng dữ kiện thật và giữ giới hạn còn lại. Không tái sử dụng con số của mô hình làm kết quả sản phẩm.

## Bài thực hành

Mỗi bài độc lập; trừ khi được chỉ định, không mang thay đổi từ bài trước sang bài sau. Giữ nguyên manifest tám khối và ma trận tám ô/khối của ví dụ.

### Bài 1 — Đọc đúng trường hợp đổi dấu

Dùng công thức gốc với moss, seed 0.

1. Tính Δavatar ở west/keys và west/pad.
2. Tính chênh lệch avatar trung bình của hai profile.
3. Tính tương tác avatar × device theo quy ước trong bài.
4. Giải thích vì sao device trung bình bằng 0 không đủ để chấp nhận thiết kế.

Đầu ra: một bảng số và kết luận không quá bốn câu, không dùng cụm “tay cầm tốt hơn cho mọi người”.

### Bài 2 — Hai bản sửa, hai lỗi độc lập

Tạo hai mảng rows độc lập bằng hàm sinh riêng hoặc map từ dữ liệu gốc; không sửa các khẳng định regression gốc và không dùng patched:

- Bản A: score = base + a + 4ad, tức chỉ bỏ 2s.
- Bản B: score = base + a + 2s, tức chỉ bỏ 4ad.

Giữ limits simple = 3, interaction = 4.

Với mỗi bản, dự đoán và kiểm tra:

- Hiệu ứng chính avatar, slot, device.
- Tương tác avatar × device.
- Trạng thái cổng mô hình.
- Một bước điều tra còn cần trong engine.

Không đổi tên build để giả vờ đây là hai lần đo sản phẩm thật; chúng vẫn là hai fixture công thức tổng hợp.

### Bài 3 — Thiếu không có nghĩa bằng không

Bắt đầu mỗi ca từ rows gốc riêng biệt:

- Ca A: bỏ dòng đầu.
- Ca B: giữ đủ 64 dòng, đổi dòng đầu thành withdrawn và score = null.
- Ca C: giữ đủ 64 dòng, đổi dòng đầu thành technical và score = null.
- Ca D: giữ status completed nhưng đặt score = null.

Nêu expected status hoặc lỗi validation và các mẫu số chính. Giải thích tại sao ca B không nên tự đổi thành completed/0 để “đủ ma trận”.

### Bài 4 — Trung bình toàn bộ che khác biệt theo nhóm

Bắt đầu từ dữ liệu patched = true. Với mỗi dòng:

- a = +1 cho bloom và −1 cho leaf.
- Nếu actor là moss, cộng 4a vào score.
- Nếu actor là fern, trừ 4a khỏi score.

Tính hiệu ứng avatar tổng thể, của strata.new và strata.returning. Dự đoán trạng thái analyze với giới hạn mặc định. Nêu ít nhất hai lý do không thể biến kết quả này thành kết luận dân số về người mới và người quay lại.

### Bài 5 — Điểm ổn nhưng action bị mất

Dùng dữ liệu patched = true và completeRoutes.

Tắt route avatar = bloom, device = pad, action = cancel; không đổi dòng score nào.

1. Phân tích điểm trả gì?
2. Audit route trả gì và thiếu route nào?
3. Viết một tiêu chí thử tích hợp thật có thể phát hiện lỗi này từ đầu vào, không chỉ kiểm tra bảng enabled.
4. Nêu một điều vẫn không chứng minh được nếu tiêu chí đó qua một lần.

### Bài 6 — Thiết kế một phép đổi bên không trộn yếu tố

Bạn có hai người tham gia giả định P và Q trong một **kế hoạch chưa thực hiện**, hai avatar Leaf/Bloom và hai vị trí west/east. Chỉ xét cùng một profile đã được cả hai chấp nhận dùng và một layout cố định. Cần mỗi người thử đủ avatar × vị trí, đồng thời tránh một avatar luôn xuất hiện cuối.

1. Đưa ra một kế hoạch bốn lượt cho P và kế hoạch thứ tự đảo tương ứng cho Q để mỗi người có đủ bốn tổ hợp.
2. Phân biệt đổi slot trong layout cố định với phản chiếu layout.
3. Thêm các cột tối thiểu để không lẫn trạng thái dừng, lỗi và kết quả.
4. Nêu vì sao bốn lượt trên một người không phải bốn người độc lập.
5. Nếu mở rộng kế hoạch sang profile thứ hai mà một người không muốn đổi profile, xử lý thế nào để không ép họ và không giả vờ phép crossover đã hoàn tất?

Bài này không yêu cầu tuyển người, thu dữ liệu hay liên lạc bên ngoài. Bạn chỉ tạo kế hoạch và kiểm tra độ phủ bằng dữ liệu giả.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở sau khi đã tự tính và dự đoán đầu ra</summary>

### Lời giải bài 1

Ở west/keys, Bloom 35 và Leaf 41, nên Δavatar = −6 điểm.

Ở west/pad, Bloom 43 và Leaf 33, nên Δavatar = +10 điểm.

Trung bình cân đối = (−6 + 10)/2 = +2 điểm. Tương tác = 10 − (−6) = 16 điểm. Device trung bình bằng 0 do −8 trên Leaf và +8 trên Bloom triệt tiêu, không vì mọi tổ hợp đều tương đương. Kết luận đúng là mô hình có tương tác lớn theo profile; chưa có dữ liệu thiết bị hoặc người chơi thật.

### Lời giải bài 2

| Fixture | Main avatar | Main slot | Main device | Iavatar,device | Trạng thái |
|---|---:|---:|---:|---:|---|
| A: base + a + 4ad | 2 | 0 | 0 | 16 | MODEL_REGRESSION_DETECTED |
| B: base + a + 2s | 2 | 4 | 0 | 0 | MODEL_REGRESSION_DETECTED |

A vẫn có các hiệu ứng avatar −6/+10 và device −8/+8. B đã hết tương tác đó nhưng chênh lệch slot 4 điểm vượt biên 3. Trước khi sửa game, có thể dùng replay và phép thử adapter để tìm nguyên nhân profile ở A; dùng đổi vị trí, camera và đường đến hạt đầu tiên ở B. Chưa biết nguyên nhân thật chỉ từ công thức.

### Lời giải bài 3

| Ca | planned / received / completed | missing | withdrawn | technical | Kết quả |
|---|---|---:|---:|---:|---|
| A | 64 / 63 / 63 | 1 | 0 | 0 | INCOMPLETE |
| B | 64 / 64 / 63 | 0 | 1 | 0 | INCOMPLETE |
| C | 64 / 64 / 63 | 0 | 0 | 1 | INCOMPLETE |
| D | Không xuất báo cáo hợp lệ | Không áp dụng | Không áp dụng | Không áp dụng | Ném lỗi score |

Ở B/C, score phải null vì không có điểm hoàn thành theo hợp đồng; null không phải 0 điểm. Ca D vi phạm yêu cầu completed phải có số nguyên hợp lệ. Đổi withdrawn thành completed/0 làm mất ý nghĩa trạng thái dừng, thêm một kết quả chưa quan sát và có thể tạo giả kết luận về cấu hình.

### Lời giải bài 4

Ở bản patched, hiệu ứng avatar gốc bằng 2. Cộng 4a vào một dòng tạo thêm 8 điểm cho chênh lệch Bloom − Leaf; trừ 4a tạo bớt 8 điểm.

- strata.new: 2 + 8 = 10.
- strata.returning: 2 − 8 = −6.
- all theo trọng số cân đối: (10 − 6)/2 = 2.

Báo cáo MODEL_REGRESSION_DETECTED vì các nhóm có hiệu ứng đơn giản vượt biên. Không có suy luận dân số: đây là dữ liệu sinh bằng công thức; mỗi nhóm chỉ có một actor; nhiều seed không tạo thêm người; nhãn kinh nghiệm chưa đo độc lập. Không được kết luận một nhóm người thật có lợi hoặc hại 10/−6 điểm.

### Lời giải bài 5

Điểm patched trả MODEL_WITHIN_LIMIT vì các tương phản số vẫn đúng fixture đã sửa. Audit route trả INPUT_ROUTE_MISSING với đúng một đối tượng: bloom/pad/cancel.

Một tiêu chí tích hợp: với Bloom và profile P trên thiết bị trong danh sách thử, từ gameplay đi vào trạng thái chuẩn bị collect, gửi thao tác hủy theo mapping đã hiển thị trước hạn commit; phải trở về trạng thái đã định mà không ghi điểm/chi phí ngoài hợp đồng, focus không kẹt và cùng profile có thể thao tác lại. Lặp ở các biên trước commit và sau commit theo luật; không mong hủy đảo ngược một giao dịch đã xác nhận nếu luật không cho phép.

Một lần qua chưa chứng minh dễ dùng, ít mỏi, dùng được với mọi thiết bị, mọi người hoặc mọi trạng thái. Cũng phải đối chiếu mapping/UI thay vì chỉ gọi trực tiếp action trong mã.

### Lời giải bài 6

Một lịch độ phủ hợp lệ:

| Thứ tự | P | Q, thứ tự đảo |
|---:|---|---|
| 1 | Leaf / west | Bloom / west |
| 2 | Bloom / east | Leaf / east |
| 3 | Leaf / east | Bloom / east |
| 4 | Bloom / west | Leaf / west |

Mỗi người đủ hai avatar × hai slot. Lịch đảo làm một avatar không luôn ở cuối cho cả hai. Đây chỉ là minh họa counterbalance đơn giản, không giải hết mọi hiệu ứng học/mỏi; thiết kế thực có thể cần ngẫu nhiên hóa và mẫu khác phù hợp.

Đổi slot giữ layout cố định; phản chiếu layout là biến đổi bản đồ, phải ghi layout/transform mới và kiểm tra dữ liệu liên quan. Không nên gọi lịch trên là đã thử cả bản đồ phản chiếu.

Cột tối thiểu: mã kế hoạch, participant/session/lượt, build, layout/seed, avatar, slot, profile và hỗ trợ, thứ tự, trạng thái outcome, điểm nullable, dấu mốc thời gian có ranh giới, lỗi kỹ thuật và sự kiện dừng. Chỉ thu cột phục vụ mục đích được giải thích.

Bốn lượt chung một người có kỹ năng, lịch sử học và điều kiện liên quan; chúng không độc lập như bốn người khác nhau. Nếu người tham gia không muốn hoặc không thể dùng profile khác, tôn trọng lựa chọn, ghi độ phủ còn thiếu, không dùng người khác thế vào rồi gọi là cùng người crossover; có thể thiết kế một phép so sánh khác với giới hạn phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tỉ lệ thắng của hai avatar bằng nhau không đủ chứng minh chúng có cùng cơ hội?
2. Một khối trong ví dụ là gì, và 64 dòng không tương đương điều gì?
3. Đổi bên và phản chiếu bản đồ khác nhau ở đâu?
4. Khi main device = 0 nhưng interaction avatar × device = 16, cần đọc tiếp bảng nào?
5. Vì sao không được suy mẫu dự kiến từ những dòng đã nhận?
6. ROUTE_COVERAGE_ONLY có chứng minh một người dùng thiết bị hỗ trợ sẽ thao tác được không?
7. Khi có tám lượt trên cùng người, vì sao không coi đó là tám mẫu người độc lập?
8. Một bản sửa nằm trong biên mô hình còn cần những lớp xác minh nào trước khi kết luận sản phẩm?

Phần trả lời nên giải thích bằng hợp đồng và ví dụ cụ thể, không chỉ lặp lại tên trạng thái. Nếu chưa nêu được điều chưa đo, bạn đang có nguy cơ gắn kết luận quá rộng cho bộ test.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Kết quả bằng nhau chưa chứng minh cơ hội bằng nhau.** Thành phần người chọn avatar, kỹ năng, đối thủ, vị trí hoặc hỗ trợ có thể khác; người vượt được rào cản mới xuất hiện trong dữ liệu. Cần kiểm tra route action, điều kiện so sánh và các tổ hợp, rồi đánh giá thao tác/cảm nhận riêng. Một tỉ lệ thắng không xác định được nguyên nhân.
2. **Một khối là một actor hư cấu × một seed.** Mỗi khối có tám tổ hợp avatar × slot × profile; hai actor qua bốn seed tạo 64 dòng. Chúng không phải 64 người hay 64 quan sát độc lập về người chơi. Nhãn kinh nghiệm chỉ thuộc fixture; nhiều seed không tạo thêm người tham gia.
3. **Đổi bên giữ bản đồ, phản chiếu đổi hình học.** Đổi slot thay nơi bắt đầu trong cùng layout; phản chiếu phải biến đổi đồng bộ layout, collider, dấu mốc và dữ liệu tương ứng, rồi lưu định danh phép biến đổi. Ví dụ mã chỉ bao phủ hai nhãn slot, không triển khai phép phản chiếu engine.
4. **Đọc hiệu ứng đơn giản và lát cắt avatar × profile.** Trong fixture, Δavatar ở keys là −6, ở pad là +10; chênh lệch-của-chênh lệch bằng 16. Device trung bình bằng 0 do các lợi thế trái dấu triệt tiêu, không vì mọi tổ hợp đều nằm trong biên. Xem cả báo cáo strata để không che nhóm đã khai báo.
5. **Suy kế hoạch từ dữ liệu đã đến sẽ xóa dấu vết dòng mất.** Nếu dòng thiếu cũng làm danh sách “dự kiến” nhỏ đi, kiểm tra độ phủ có thể tự báo đủ. Manifest độc lập giữ planned = 64 dù received = 63; validator còn phân biệt missing, withdrawn và technical thay vì điền điểm giả.
6. **Không: route là khai báo chức năng, chưa phải khả năng sử dụng.** ROUTE_COVERAGE_ONLY chỉ chứng minh các dòng route dự kiến được đánh dấu enabled. Cần thử mapping, focus, hủy, remap và phương thức thay thế trên đường input thực, rồi quan sát nhiệm vụ tự nguyện với người phù hợp; không suy độ mỏi hoặc mọi thiết bị từ bảng đó.
7. **Các lượt cùng người có lịch sử và điều kiện chung.** Kỹ năng, học, mỏi và hiệu ứng thứ tự có thể liên kết các kết quả, nên tám lượt không thay thế tám người độc lập. Giữ participant/session/match identity và chọn đơn vị phân tích, lấy mẫu lại hoặc mô hình phù hợp khi cần độ bất định; bộ mã hiện tại không cài suy luận ấy.
8. **Còn phải xác minh tích hợp và trải nghiệm trong phạm vi đã định.** Tái hiện nguyên nhân bằng engine/replay, thử đường input đầy đủ cùng thiết bị/binding, kiểm tra UI và thông tin thực được hiển thị, rồi đánh giá nhiệm vụ/cảm nhận có sự tự nguyện và quyền dừng. Ghi rõ build, điều kiện, tổ hợp chưa thử và độ bất định; MODEL_WITHIN_LIMIT chỉ nói về các tương phản của fixture trong biên mô hình.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi công bằng có chế độ, nhiệm vụ và phạm vi cấu hình cụ thể.
- [ ] Avatar, slot, profile, hỗ trợ, build và layout/seed có định danh rõ.
- [ ] Manifest được chốt độc lập với các dòng kết quả đã nhận.
- [ ] Mọi action thiết yếu, hủy và quay lại có route hoặc phương án thay thế được kiểm tra.
- [ ] Tổ hợp, thứ tự, làm quen và nghỉ/dừng được xét trong kế hoạch phù hợp.
- [ ] Kết quả thiếu, dừng và lỗi kỹ thuật được giữ riêng; không tự đổi thành 0 điểm.
- [ ] So sánh trong khối có dấu, đơn vị, mẫu số và trọng số được giải thích.
- [ ] Đã đọc các hiệu ứng đơn giản và tương tác, không chỉ trung bình toàn bộ.
- [ ] Các nhóm kinh nghiệm được định nghĩa trước; số lượt lặp không bị gọi là số người độc lập.
- [ ] Ngưỡng thực tiễn tách khỏi độ bất định và ý nghĩa thống kê.
- [ ] Test mô hình, engine, thiết bị, nhận thức và phản hồi người chơi không bị đánh tráo cho nhau.
- [ ] Kết luận nêu điều được quan sát, điều chưa biết và bước xác minh tiếp theo.

## Tài liệu tham khảo

Các liên kết sau được đối chiếu khi biên soạn. Mã, số liệu, công thức chèn lỗi, ngưỡng 3/4 điểm và mọi bài tập trong tài liệu là mô hình học tập tự xây dựng, không phải kết quả do các nguồn này chứng nhận. Khi tích hợp, khóa phiên bản engine/package và kiểm tra hướng dẫn hiện hành.

1. [NIST — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm). Nền tảng để giữ điều kiện nền quan trọng trong khối và so sánh các mức yếu tố bên trong khối; không tự loại bỏ mọi yếu tố gây nhiễu.
2. [NIST — Two-level full factorial designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri3331.htm). Tham khảo ma trận đầy đủ hai mức và các cột tương tác; thứ tự chuẩn trong bảng thiết kế không phải hướng dẫn luôn chạy thử theo thứ tự cố định.
3. [Xbox Accessibility Guideline 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input). Xem phương án điều khiển, remap và thay thế yêu cầu thao tác; có route action không thay thế kiểm tra khả năng sử dụng.
4. [Xbox Accessibility Guideline 112 — UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation). Kiểm tra đường vào menu, cấu hình và gameplay bằng các phương thức đầu vào, thay vì chỉ đo người đã bắt đầu trận.
5. [Godot — Using InputEvent](https://docs.godotengine.org/en/stable/tutorials/inputs/inputevent.html). Tham khảo InputMap, đường đi sự kiện và việc UI tiêu thụ input trước gameplay; API cần khớp phiên bản dự án.
6. [Unity Input System 1.14 — Input Bindings](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/ActionBindings.html). Tham khảo binding, composite và processor khi ánh xạ các cấu hình vào action; không suy từ tên binding rằng mọi thiết bị có hiệu năng tương đương.
