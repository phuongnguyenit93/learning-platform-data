# Kiểm tra lỗi chuyển trạng thái và tối ưu cập nhật hoạt ảnh

> **Trọng tâm bài học:** Lần theo snapshot, cạnh thắng và đồng hồ clip để tìm phân kỳ đầu tiên, rồi kiểm chứng lỗi chuyển trạng thái bằng ca tái hiện xác định.
> **Nguyên tắc cốt lõi:** Chỉ giảm công việc lấy mẫu tư thế trong phạm vi sai số đã công bố; giữ nguyên quyền quyết định và sự kiện mô phỏng, đồng thời tách số lượt tổng hợp khỏi thời gian đo thực và chất lượng hình ảnh.

## Mục tiêu học tập

1. Phân biệt lỗi đầu vào, lỗi chọn trạng thái, lỗi thời gian, lỗi trộn tư thế và lỗi ghi transform bằng một chuỗi quan sát cụ thể.
2. Lập ca tái hiện có tick, điều kiện đầu và kỳ vọng; tìm thời điểm sai đầu tiên thay vì chỉ chụp khung hình cuối.
3. Kiểm tra điều kiện chuyển, độ ưu tiên, tái nhập và hủy hành động ở những tick sát ranh giới.
4. Tách cập nhật logic cần đúng khỏi lấy mẫu tư thế có thể giảm tần suất.
5. Dùng bộ đệm vết có giới hạn và các bất biến để phát hiện rung trạng thái, phát sự kiện lặp và trạng thái bị kẹt.
6. So sánh số lượt công việc, thời gian CPU trên thiết bị đích và sai khác hình ảnh mà không đánh đồng ba loại bằng chứng này.

## 1. Bối cảnh và nền tảng cần có

Một nhân vật có thể bước đúng trên mặt đất nhưng vẫn trượt chân trong hình ảnh; cũng có thể trông hoàn toàn bình thường khi ở gần camera nhưng làm sai hành động khi bị đưa ra ngoài khung hình. Hai lỗi này không có cùng nguyên nhân. Lỗi thứ nhất có thể nằm ở cách lấy mẫu hoặc trộn tư thế. Lỗi thứ hai thường cho thấy một phần logic đang phụ thuộc vào việc có cập nhật hình ảnh hay không.

Bài học dùng nguyên mẫu khu vườn: một nhân vật đi lại, chạy, bước qua một bậc thấp và tưới cây. Ta không xây lại toàn bộ hệ thống hoạt ảnh. Ta học cách tạo bằng chứng để biết trạng thái nào sai, sửa đúng ranh giới, rồi giảm công việc hình ảnh mà không làm đổi kết quả mô phỏng.

Kiến thức đầu vào: hiểu vòng lặp cập nhật, delta time, máy trạng thái, clip lặp và không lặp; đọc được lớp, mảng và điều kiện trong JavaScript. Ví dụ chạy bằng Node.js không cần thư viện, engine, mô hình 3D hay tệp âm thanh.

**Giới hạn:** chương trình chỉ tạo mô tả tư thế và đếm lượt lấy mẫu. Nó không giải bộ xương, không đo GPU, không render, không chứng minh một thiết bị đạt tốc độ khung hình cụ thể. Những con số về tần suất trong bài là dữ kiện của mô hình học tập, không phải thiết lập tối ưu mặc định cho mọi trò chơi.

## 2. Bắt đầu từ hợp đồng, không bắt đầu từ một nút chuyển

### 2.1. Một ảnh sai có thể đến từ nhiều tầng đúng riêng lẻ

Hãy đi theo dòng dữ liệu:

| Tầng | Câu hỏi cần trả lời | Bằng chứng nên thu |
|---|---|---|
| Mô phỏng chuyển động | Nhân vật thực sự đi được bao nhiêu? Có chạm đất không? | Tick, vị trí sau va chạm, tốc độ thực tế, grounded |
| Chuyển đổi tham số | Giá trị đưa vào bộ hoạt ảnh có đúng đơn vị và đúng đối tượng? | Giá trị trước/sau chuẩn hóa, nguồn snapshot |
| Quyết định trạng thái | Vì sao chọn WALK chứ không chọn IDLE hoặc WATER? | Trạng thái trước, các guard, cạnh thắng, lý do |
| Đồng hồ clip | Clip đang ở thời điểm nào? Có bị reset không? | Thời điểm vào, tuổi trạng thái, chiều dài, phase |
| Trộn và lấy mẫu | Tư thế cuối là hỗn hợp nào? | Clip tham gia, trọng số, mask, thời gian blend |
| Ghi và hiển thị | Ai ghi cuối lên transform? Có thật sự được render không? | Người sở hữu transform, tầng cha, camera, bounds |

Nếu snapshot ghi tốc độ 0 nhưng tham số hiển thị là 3, chưa cần sửa blend. Nếu trạng thái đã là WALK, phase tiến đều nhưng chân không đổi, hãy kiểm tra đường đi từ clip đến output, mask và người ghi transform cuối. Nếu cả tư thế CPU đúng mà màn hình sai, điều tra renderer, skinning, bounds và camera thay vì thêm cạnh vào máy trạng thái.

Không giả định mọi engine có đúng sáu bước thực thi theo thứ tự trên. Đây là cách phân loại bằng chứng. Khi tích hợp, ánh xạ mỗi tầng sang callback và công cụ thực tế của phiên bản đang dùng.

### 2.2. Viết điều được phép thay đổi khi tối ưu

Ví dụ một hợp đồng cho khu vườn:

- Logic hành động và điều kiện chuyển chạy mỗi tick mô phỏng.
- Sự kiện tưới cây xuất hiện đúng một lần tại tick tiếp xúc đã định, kể cả nhân vật không nằm trong camera.
- Khi chuyển trạng thái, hình ảnh nhận trạng thái mới ngay ở lần trình bày của tick đó.
- Với nhân vật tầm trung, tư thế trong cùng trạng thái được phép giữ tối đa ba tick giữa hai lần lấy mẫu.
- Khi nhân vật trở lại nhóm gần, lấy mẫu ngay thời điểm hiện tại; không phát lại một loạt âm thanh cũ.
- Hình ảnh không có quyền tăng lượng nước đã tưới, tạo vật phẩm hoặc tự thay vị trí va chạm.

Bốn điều đầu là lựa chọn thiết kế cho ví dụ. Trò chơi khác có thể cho phép trì hoãn chuyển trạng thái của nhân vật nền, nhưng phải định nghĩa mức trì hoãn và kiểm tra riêng. Không biến một ngoại lệ đã chọn thành hành vi ngầm.

Điều quan trọng là **tối ưu giữ nguyên những gì đã cam kết**, không phải giữ nguyên mọi phép tính. Nếu chỉ đếm ít lần gọi hơn mà bỏ mất kết quả hành động, đó là thay đổi luật chơi ngoài ý muốn.

## 3. Tạo ca tái hiện có thể chạy lại

### 3.1. Ghi điều kiện đầu và chuỗi đầu vào

Một báo lỗi tốt không chỉ ghi “đôi khi nhân vật không đứng dậy”. Nó cần đủ dữ kiện để người khác tạo lại:

- Phiên bản bản dựng và tài nguyên liên quan.
- ID đối tượng hoặc một đối tượng thay thế trong cảnh tối giản.
- Trạng thái, tuổi clip và trọng số ban đầu.
- Chuỗi snapshot hoặc chuỗi lệnh kèm tick.
- Cấu hình update mode, culling, LOD và time scale.
- Điểm kỳ vọng đầu tiên khác thực tế.
- Có xảy ra khi camera không nhìn, khi pause hoặc sau khi tái sử dụng đối tượng không.

Không nhất thiết lưu toàn bộ phiên chơi. Có thể duy trì vòng đệm ngắn, khi bất biến hỏng thì chụp phần trước và sau sự kiện. Bản ghi phục vụ lỗi hoạt ảnh thường không cần tên thật hay nội dung trò chuyện của người chơi.

Đừng phát lại đầu vào bằng cách gõ phím “gần giống”. Hai lần nhấn cách nhau một tick có thể rơi vào hai phía của cửa sổ hủy. Hãy phát lại snapshot xác định hoặc lệnh có timestamp đã được quy về tick mô phỏng.

### 3.2. Ma trận nhỏ thường có ích hơn một cảnh lớn

Với một hành động tưới cây có tiếp xúc ở tuổi 12 tick và kết thúc ở tuổi 30 tick, nên kiểm tra:

| Ca | Thay đổi duy nhất | Điều cần quan sát |
|---|---|---|
| Bình thường | Bắt đầu khi đứng yên, đang chạm đất | Vào WATER một lần, tiếp xúc một lần, ra sau 30 tick |
| Hủy sớm | Hủy ở tuổi 11 | Không có sự kiện tưới |
| Đúng biên | Hủy ở tuổi 12 | Kết quả theo quy tắc ưu tiên đã công bố |
| Lệnh lặp | Gửi lại cùng sequence ID | Không reset tuổi và không tạo lần tưới thứ hai |
| Đang di chuyển | Yêu cầu khi tốc độ vượt ngưỡng nhận hành động | Có lý do từ chối; không tự phát lại về sau |
| Mất mặt đất | grounded thành false trước tiếp xúc | Chuyển AIR, hành động bị ngắt, không tiếp xúc trễ |
| Ngoài camera | Chỉ dừng lấy mẫu hình ảnh định kỳ | Kết quả logic không đổi |
| Quay lại gần | Tăng chất lượng giữa hành động | Tư thế đồng bộ thời gian hiện tại, không quay về đầu clip |

“Ở tuổi 12” nghĩa là tick hiện tại trừ tick vào trạng thái bằng 12. Nếu hành động bắt đầu ở tick 70, tiếp xúc ở tick 82. Đây không phải đếm 12 lần render sau khi bấm.

Trong cảnh engine, thêm các ca riêng cho tải lại scene, disable/enable, object pool, thay tốc độ clip, đổi mask và bị che khuất. Không gộp tất cả thay đổi vào một lần thử, vì khi lỗi biến mất bạn sẽ không biết yếu tố nào quyết định.

### 3.3. Tìm sai khác đầu tiên

Đối chiếu hai bản chạy theo thứ tự:

1. Snapshot đầu vào có giống không?
2. Tập guard và cạnh thắng có giống không?
3. Tick vào trạng thái có giống không?
4. Sự kiện logic có giống không?
5. Tư thế ở các thời điểm lấy mẫu chung có giống không?
6. Hình ảnh cuối có khác ngoài sai số đã cho phép không?

Nếu hai bản đã khác snapshot ở tick 64, khác biệt phase ở tick 100 chỉ là hậu quả. Sửa từ điểm phân kỳ đầu tiên tránh việc chèn thêm thời gian blend để che một lỗi điều khiển.

## 4. Các lỗi chuyển trạng thái cần chứng minh bằng vết

### 4.1. Guard đúng nhưng đọc sai thời điểm

Một điều kiện “tốc độ > ngưỡng” có vẻ đơn giản, nhưng “tốc độ” nào?

- Tốc độ mong muốn từ input có thể lớn trong lúc nhân vật bị tường chặn.
- Tốc độ thực tế sau va chạm phù hợp hơn khi cần khớp nhịp chân với di chuyển.
- Tốc độ đã làm mượt có thể hữu ích cho hình ảnh nhưng chậm hơn trạng thái thật.
- Dữ liệu của tick trước không nhất thiết là lỗi nếu hợp đồng dùng trễ một tick; nó là lỗi nếu chỉ một nhánh dùng dữ liệu cũ.

Ghi rõ nguồn, đơn vị và tuổi dữ liệu. Nếu dùng tốc độ bình phương để tránh căn bậc hai, ngưỡng cũng phải bình phương. So sánh tốc độ bình phương với 0,2 thay vì 0,04 làm đổi ranh giới. Không đổi phép đo giữa bản chuẩn và bản tối ưu rồi kết luận scheduler gây lỗi.

### 4.2. Rung qua lại quanh ngưỡng

Nếu cùng dùng 0,2 đơn vị/giây cho cả vào WALK lẫn ra IDLE, chuỗi 0,19; 0,21; 0,19; 0,21 có thể tạo chuyển trạng thái liên tục. Mỗi lần chuyển còn có thể reset clip hoặc bắt đầu blend mới.

Dùng hai ngưỡng có ý nghĩa:

- Từ IDLE, vào WALK khi tốc độ đạt ít nhất 0,2.
- Đã ở WALK, giữ WALK khi tốc độ còn ít nhất 0,12.
- Giữa 0,12 và 0,2, trạng thái phụ thuộc lịch sử.

Đây là hysteresis. Nó không phải “làm mượt mọi thứ”. Nó tạo khoảng tránh đổi quyết định do nhiễu nhỏ. Giá trị khoảng cần phù hợp với đơn vị và điều khiển của trò chơi. Nếu nhân vật thật sự tăng giảm tốc mạnh, hysteresis quá rộng cũng có thể làm phản hồi chậm.

Mã mẫu thử 20 giá trị xen kẽ 0,19 và 0,21. Quy tắc một ngưỡng đổi 19 lần; quy tắc có hysteresis đổi một lần. Kết quả này chứng minh hành vi của hai quy tắc trên chuỗi đã cho, không tự chứng minh cảm giác điều khiển tốt trên tay cầm.

### 4.3. Nhiều cạnh cùng đúng

“Có đường đến đích” khác với “đường đó thắng”. Cần trả lời:

- Mất mặt đất và nhận lệnh tưới cùng tick thì cạnh nào thắng?
- Hết clip và yêu cầu hành động mới cùng tick thì có nối ngay không?
- Hủy hành động đúng tick tiếp xúc có hoàn tác được không?
- Một cạnh từ mọi trạng thái có tự chuyển lại chính trạng thái đang phát không?

Trong ví dụ, mất mặt đất có ưu tiên cao nhất. Hủy chỉ hợp lệ khi tuổi nhỏ hơn 12. Ở tuổi 12, nếu vẫn grounded thì tiếp xúc được ghi nhận. Mỗi tick chỉ đổi trạng thái tối đa một lần; không đi xuyên một chuỗi trạng thái trong cùng tick.

Đây là luật của mô hình, không phải mô phỏng chính xác hàng đợi transition của engine. Khi dùng Animator của Unity, các thuộc tính như exitTime, interruptionSource và orderedInterruption là những mục cần kiểm tra ở chính cạnh liên quan. Hãy đọc theo phiên bản dự án, không suy thứ tự engine từ thứ tự các nhánh if trong bài. [Tài liệu AnimatorStateTransition](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/animations/animatorstatetransition).

### 4.4. Tái nhập làm clip không tiến

Một lỗi thường gặp là mỗi tick đều gọi “phát từ đầu” vì tham số vẫn đúng. Tên trạng thái trên bảng debug vẫn là WATER, nhưng tick vào liên tục bị gán lại; tuổi không bao giờ đến 12. Nhìn tên trạng thái là chưa đủ.

Ghi cả:

- Số lần vào trạng thái.
- Tick vào gần nhất.
- Tuổi trạng thái trước xử lý.
- ID lệnh khởi tạo.
- Cạnh hoặc nơi gọi reset.

Trong mẫu, sequence ID đã tiêu thụ không được dùng lại. Lệnh bị từ chối cũng được tiêu thụ: nó không tự sống lại khi nhân vật dừng vài giây sau. Nếu sản phẩm cần hàng đợi input, phải có hàng đợi hữu hạn, thời hạn và quy tắc thay thế rõ ràng; đó là tính năng khác, không phải để boolean mắc lại mãi.

### 4.5. Đã chuyển đúng nhưng hình ảnh vẫn sai

Máy trạng thái có thể chọn đúng trong khi blend nguồn giữ ảnh cũ quá lâu, một layer che toàn thân, bone mask bỏ sót tay, hoặc script cuối frame ghi đè tư thế. Đừng “sửa” bằng cách tăng ngưỡng tốc độ.

Thử tạm thời hiển thị từng tầng: tắt layer phụ, đặt trọng số layer cơ sở về 1 trong cảnh thử riêng, hiển thị thời gian clip và vị trí khớp đại diện. Chỉ thay một biến. Sau khi xác định tầng sai, khôi phục cấu hình cần thiết và tạo kiểm thử hồi quy cho đúng lỗi đó.

## 5. Tách ba đồng hồ và ba loại công việc

### 5.1. Tick mô phỏng, thời gian clip, thời điểm trình bày

Trong ví dụ:

- Mô phỏng chạy 60 tick/giây; tick là số nguyên liên tiếp.
- Tuổi trạng thái tính bằng tick hiện tại trừ tick vào.
- Thời gian clip biểu diễn bằng phase dựa trên tuổi và chiều dài clip tính theo tick.
- Hình ảnh có thể chỉ lấy mẫu mỗi 4 hoặc 12 tick.

Một scheduler thưa không được làm thời gian clip trôi chậm bốn lần. Khi lấy mẫu ở tick 84, phải lấy tư thế tương ứng tick 84, không tăng clip thêm đúng một tick kể từ lần mẫu trước ở tick 80.

Có hai hướng hợp lệ nếu được triển khai đầy đủ:

1. Lấy mẫu theo thời gian tuyệt đối từ mốc vào trạng thái.
2. Tích lũy toàn bộ thời gian chưa xử lý rồi đưa delta tích lũy vào hệ thống có ngữ nghĩa phù hợp.

Mã mẫu chọn hướng đầu vì phase là hàm đơn giản. Không có nghĩa mọi mixer engine hỗ trợ nhảy thời gian mà vẫn phát callback, root motion và sự kiện giống cập nhật liên tục.

### 5.2. Logic không nằm sau điều kiện nhìn thấy

Ta tách:

- **Logic hành động và trạng thái:** tiêu thụ lệnh, xét grounded, ghi sự kiện tiếp xúc, quyết định trạng thái.
- **Lấy mẫu tư thế:** xác định tư thế ở thời gian hiện tại.
- **Áp dụng và render:** ghi các giá trị trình bày, skinning, gửi vẽ.

Đối tượng ngoài camera vẫn có thể tưới cây, chạm công tắc hoặc hoàn thành một hành động. Nếu những kết quả đó thuộc mô phỏng, chúng không được phụ thuộc callback của clip đã bị ngừng cập nhật.

Tuy nhiên không phải trò chơi nào cũng có quyền chia tách như vậy ngay. Nếu chuyển động gốc của clip điều khiển va chạm, ngừng đánh giá clip có thể ngừng cả chuyển động. Trước khi giảm cadence, hãy xác định ai cấp displacement, ai kiểm tra va chạm và ai phát sự kiện. Nếu còn phụ thuộc không thể tách an toàn, giữ đối tượng ở nhóm cập nhật đầy đủ.

### 5.3. Đi qua mốc khác với bằng đúng mốc

Với thời gian liên tục, kiểm tra phase bằng đúng 0,4 có thể không bao giờ đúng. Nếu lần trước là 0,38 và lần sau là 0,45, mốc đã bị đi qua. Cần xét khoảng thời gian và có cơ chế chống lặp.

Trong chương trình, logic không bỏ tick và dùng điều kiện tuổi ít nhất 12 cộng cờ committed. Vì vậy sự kiện tiếp xúc không cần chờ tư thế được lấy mẫu đúng mốc. Nếu sau này bạn gom nhiều tick logic thành một bước, hợp đồng thay đổi: phải xử lý thứ tự nhiều mốc, hủy, thay đổi input ở giữa và giới hạn backlog. Không chỉ thay điều kiện bằng một phép lớn hơn rồi coi đã tương đương.

Pause, đổi time scale và tua lại cũng cần quy tắc riêng. Tua đến tư thế quá khứ để xem debug không được tự ghi thêm kết quả gameplay. Dòng thời gian quan sát và dòng thời gian có quyền thay đổi thế giới phải tách biệt.

## 6. Quan sát đủ sâu nhưng không để công cụ gây lỗi mới

### 6.1. Bộ đệm vết có giới hạn

Mỗi bản ghi chuyển trạng thái nên đủ ngắn:

| Trường | Ý nghĩa |
|---|---|
| tick, entityId, generation | Xác định thời điểm, đối tượng và lần tái sử dụng |
| from, to, reason | Cạnh thực sự thắng |
| stateAge, enteredTick | Phát hiện reset hoặc kẹt thời gian |
| speed, grounded | Snapshot quyết định ở tick đó |
| commandSeq | Liên hệ với lệnh một lần |
| cadence, lastPoseTick | Kiểm tra mức cũ của tư thế |
| sourceVersion | Phân biệt cấu hình hoặc tài nguyên khác nhau |

Không nhất thiết ghi tất cả trường mỗi tick trên mọi đối tượng. Có thể ghi chuyển trạng thái, lỗi bất biến và lấy mẫu có chọn lọc. Một vòng đệm 64 bản ghi giữ 64 bản gần nhất; khi tràn, dữ liệu cũ bị thay thế có chủ đích. Không dùng một mảng tăng vô hạn rồi coi chi phí debug là chi phí hoạt ảnh.

Trong ví dụ, Ring giữ tối đa 16 lần chuyển. Mảng events giữ toàn bộ 200 tick để kiểm thử hữu hạn. Nếu đưa mô hình vào trò chơi chạy lâu, hãy tiêu thụ và xóa sự kiện theo tick hoặc dùng hàng đợi hữu hạn có thống kê tràn. Hai cấu trúc này phục vụ hai mục đích khác nhau.

### 6.2. Bất biến tốt thường rẻ hơn một video dài

Một số bất biến hữu ích:

- Tick logic tăng đúng một đơn vị mỗi lần gọi trong mô hình fixed-step.
- Đầu vào số phải hữu hạn; tốc độ không âm.
- Trạng thái có clip hoặc cách trình bày hợp lệ.
- Không có hơn một sự kiện tiếp xúc cho cùng hành động.
- Hạ chất lượng hình ảnh không làm đổi danh sách sự kiện logic.
- Khi có force resync, tick lấy mẫu bằng tick hiện tại.
- Trong chế độ chu kỳ P đang ổn định, tuổi mẫu nhỏ hơn P.
- Tổng trọng số chuẩn hóa đúng hợp đồng nếu có blend.
- Đối tượng tái sử dụng không giữ command ID, listener hoặc mốc thời gian của thế hệ cũ.

Vi phạm bất biến chỉ ra nơi hợp đồng bị phá; nó không thay thế thiết kế đúng. Ví dụ “tổng trọng số bằng 1” không đủ chứng minh blend đúng clip. Cần vừa kiểm tra số học vừa xem kết quả.

### 6.3. Đừng đo bản debug rồi kết luận bản phát hành chậm

In tên trạng thái ra console mỗi frame, dựng chuỗi lớn và giữ toàn bộ snapshot có thể tạo cấp phát và làm đổi lịch thực thi. Khi đo thời gian, tắt vết chi tiết hoặc giữ cùng mức instrumentation ở hai cấu hình; thu chẩn đoán sâu trong lượt riêng.

Trong môi trường web, đo khoảng thời gian bằng đồng hồ phù hợp cho duration. High Resolution Time mô tả đồng hồ đơn điệu và time origin; không trừ timestamp từ các nguồn có mốc khác nhau. Đây là cơ sở đo thời gian, không bảo đảm mọi phép đo có độ chính xác vô hạn. [Đặc tả W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/).

## 7. Kiến trúc cho phép giảm lấy mẫu mà không đổi luật

Luồng đề xuất cho mô hình này:

```mermaid
flowchart TD
  A["Snapshot mô phỏng của tick"] --> B["Kiểm tra hợp đồng dữ liệu"]
  B --> C["Tiêu thụ lệnh một lần"]
  C --> D["Xét guard theo ưu tiên"]
  D --> E["Cập nhật trạng thái và mốc vào"]
  E --> F["Ghi sự kiện logic đúng tick"]
  E --> G{"Đổi trạng thái hoặc tăng chất lượng?"}
  G -- "Có" --> H["Lấy mẫu ngay tại tick hiện tại"]
  G -- "Không" --> I{"Đến lịch lấy mẫu?"}
  I -- "Có" --> H
  I -- "Không" --> J["Giữ mẫu hình ảnh trước"]
  H --> K["Áp dụng tư thế trình bày"]
  J --> K
  F --> L["Mô phỏng tiêu thụ sự kiện, không phụ thuộc camera"]
```

Sơ đồ cố ý không nối kết quả “đến lịch lấy mẫu” về quyết định gameplay. Nếu sau khi vẽ sơ đồ thực tế bạn thấy callback tiếp xúc, root motion hoặc thay collider nằm dưới nhánh lấy mẫu, đó là phụ thuộc cần xử lý trước khi giảm tần suất.

### 7.1. Các đường bắt buộc và đường có thể trì hoãn

| Công việc | Chính sách trong ví dụ | Vì sao |
|---|---|---|
| Đọc snapshot và tiêu thụ sequence | Mỗi tick logic | Không làm mất hay khởi động lại lệnh |
| Xét grounded, hủy và kết thúc hành động | Mỗi tick logic | Giữ đúng thứ tự và ranh giới |
| Phát sự kiện tiếp xúc | Mỗi tick logic | Không phụ thuộc camera |
| Chọn state và ghi tick vào | Mỗi tick logic | Phase được suy từ mốc thật |
| Tính mô tả tư thế trong cùng state | Theo cadence | Được phép giữ hình cũ có giới hạn |
| Lấy mẫu sau chuyển state | Force trong tick hiện tại | Không giữ hình của state cũ |
| Lấy mẫu khi được đưa về nhóm gần | Force trong tick hiện tại | Tránh hiện ra với tư thế quá cũ |
| Ghi vết chi tiết | Chỉ khi có thay đổi hoặc bật điều tra | Giới hạn chi phí quan sát |

Bảng này không nói logic lúc nào cũng rẻ. Một graph quá lớn, nhiều layer và truy vấn rải rác vẫn có thể tốn kém. Trước tiên sửa tính đúng; sau đó dùng profile để biết phần nào đáng tách tiếp. Không nhân đôi toàn bộ state machine trong gameplay và engine mà không có một nguồn quyết định chính, vì hai bản có thể phân kỳ.

### 7.2. Tăng chất lượng là một sự kiện đồng bộ

Một nhân vật đang ở cadence 12 tick được đưa về cadence 1 tick tại tick 72. Phải lấy mẫu ngay tick 72 dù lịch cũ chưa tới hạn. Các hệ thống có cache cần đồng bộ thêm dữ liệu phụ thuộc: giới hạn xương, hình học dùng cho hit-test không mang tính gameplay, pose trước để tính vận tốc hình ảnh và trạng thái hiệu ứng.

Nếu chỉ muốn cập nhật sau một frame để phân bổ tải, hãy công bố độ trễ và bảo đảm đối tượng chưa hiện ra sai trong frame đó. Đừng gọi một lần nâng chất lượng có chủ đích là “force” khi nó vẫn chờ lịch thường.

### 7.3. Không trả nợ bằng cách nhân đôi thời gian

Nếu mixer đã được tăng thời gian riêng mỗi tick thì khi lấy mẫu lại không cộng thêm toàn bộ khoảng đã trôi. Ngược lại, nếu mixer đã dừng hoàn toàn thì đưa delta của một frame sẽ thiếu thời gian.

Hãy chọn rõ đồng hồ nào là chủ, đánh dấu thời điểm cuối đã tiêu thụ và chỉ hạch toán mỗi đoạn thời gian một lần. Mô hình phase tuyệt đối trong bài tránh cơ chế trả nợ này, nhưng chỉ áp dụng được vì poseAt là hàm đơn giản của state và tuổi. Không sao chép cách nhảy phase vào một graph có spring hoặc solver phụ thuộc lịch sử mà chưa kiểm tra.

## 8. Chọn cadence bằng sai số được phép, không chỉ bằng khoảng cách

### 8.1. Giới hạn tuổi mẫu

Giả sử logic 60 tick/giây và lấy mẫu đều mỗi P tick. Với giữ mẫu cũ, ở các tick logic, tuổi mẫu lớn nhất là P trừ 1 tick. Ở giữa hai tick lấy mẫu trong thời gian liên tục, độ cũ có thể tiến gần P/60 giây.

- P = 1: mỗi tick có mẫu mới; vẫn có thể có sai khác do render giữa hai tick.
- P = 4: tuổi tại tick tối đa 3/60 = 0,05 giây.
- P = 12: tuổi tại tick tối đa 11/60, khoảng 0,183 giây.

Không lấy 0,05 giây rồi tuyên bố đó là độ trễ đầu vào toàn hệ thống. Đây chỉ là tuổi của mẫu tư thế trong lịch đã định; còn input, mô phỏng, dựng hình, hàng đợi hiển thị và màn hình.

Nếu một điểm ảnh đại diện chuyển động không quá v pixel/giây trên màn hình, ước lượng đơn giản của sai lệch do giữ mẫu là v nhân tuổi mẫu. Với v = 80 pixel/giây và tuổi 0,05 giây, khoảng cách có thể đạt 4 pixel theo giả định tốc độ giới hạn. Đó không phải cận chung cho biến dạng bộ xương: chuyển động nhanh của tay, camera zoom, che khuất và thay đổi state có thể làm mô hình ước lượng không còn phù hợp.

### 8.2. Nội suy giúp liên tục, không tự chữa mọi thứ

Có hai mẫu ở hai đầu đoạn và một cách trộn hợp lệ, bạn có thể nội suy để giảm giật. Nhưng:

- Nội suy có thể cần trễ một mẫu hoặc cần biết mẫu tương lai.
- Trộn góc không đúng có thể quay vòng dài.
- Nội suy đi xuyên điểm tiếp xúc có thể làm chân trượt.
- Tư thế mới được tính ít hơn không có nghĩa GPU skinning và draw cũng giảm tương ứng.
- Đối với spring hoặc IK, bỏ bước tích phân có thể đổi kết quả, không chỉ đổi độ mượt.

Mã mẫu **không nội suy tư thế**. Nó giữ descriptor cũ để sai số và cadence dễ quan sát. Khi mở rộng, phải thêm kiểm tra cho phép nội suy cụ thể thay vì chỉ nhìn số lượt cập nhật.

### 8.3. Tránh dồn mọi nhân vật vào cùng một tick

Giảm tổng công việc có thể vẫn tạo đỉnh định kỳ. Nếu mọi nhân vật tầm trung lấy mẫu ở tick chia hết cho 4 và nhóm xa ở tick chia hết cho 12, mỗi 12 tick lại có một đỉnh.

Có thể gán slot ổn định cho từng đối tượng, chẳng hạn ID nội bộ modulo chu kỳ. Dàn slot giúp phân bố công việc, nhưng không bảo đảm không có đỉnh: khởi tạo, đổi scene, chuyển state hàng loạt và nâng chất lượng đồng thời vẫn có thể ép lấy mẫu.

Đừng dùng ID cá nhân của người chơi chỉ để dàn lịch. Một số thứ tự nội bộ ổn định trong vòng đời đối tượng là đủ. Khi dùng object pool, thay generation và reset cache để không giữ lịch hoặc pose sai của lần trước.

## 9. Ví dụ hoàn chỉnh: nhân vật chăm cây đi qua các mức chất lượng

### 9.1. Dữ kiện và đầu ra cần kiểm chứng

Mô phỏng 200 tick, đánh số 0 đến 199, ở 60 tick/giây. Các trạng thái là IDLE, WALK, RUN, AIR và WATER. Clip WATER có tiếp xúc ở tuổi 12 và hết ở tuổi 30. Các clip lặp có chiều dài giả định: IDLE 120, WALK 40, RUN 24, AIR 60 tick. AIR trong mô hình chỉ là nhãn và phase minh họa; không mô phỏng vật lý rơi.

Tốc độ:

- Tick 0–19: 0.
- Tick 20–39: 0,3.
- Tick 40–49: 0,16.
- Tick 50–59: 0,1.
- Tick 125–149: 0,3.
- Những tick còn lại: 0.

RUN dùng ngưỡng vào 2,6 và ngưỡng giữ 2,2 đơn vị/giây; khi rời RUN vì tốc độ thấp, chọn WALK nếu còn ít nhất 0,12, nếu không chọn IDLE. Khi vừa đáp đất, chọn locomotion như đi từ IDLE, không giữ lịch sử RUN trước khi ở AIR.

grounded chỉ false ở tick 115–119. Có lệnh tưới sequence 1 ở tick 30; sequence 2 ở 60; sequence 3 ở 70 và được gửi lại tại 90; sequence 4 ở 110; sequence 5 ở 160. Chỉ có một yêu cầu hủy ở tick 65.

Quy tắc của ca:

1. Chỉ nhận lệnh tưới mới khi đang ở locomotion trên mặt đất và tốc độ không quá 0,12.
2. Sequence là số nguyên an toàn, không âm, tăng dần trong một phiên cục bộ. Lệnh mới nhưng không đủ điều kiện bị từ chối và tiêu thụ, không được đệm.
3. Sequence đã xử lý hoặc cũ hơn không được khởi động lại hành động.
4. Mất mặt đất luôn thắng; khi đáp xuống chỉ trở lại locomotion trong tick đó.
5. WATER nhận hủy trước tuổi 12, không nhận hủy đúng hoặc sau tuổi 12.
6. Tiếp xúc phát đúng một sự kiện logic; người tiêu thụ gameplay chịu trách nhiệm áp dụng idempotent nếu hệ thống của họ có thể giao lại sự kiện.
7. Tốc độ của ca giữ bằng 0 trong các đoạn WATER; mô hình không xử lý một lực ngoài đẩy nhân vật đang tưới. Một bản tích hợp có tình huống đó phải định nghĩa thêm luật ngắt hoặc tiếp tục.

Đầu ra quan trọng không phải “trông mượt” mà là:

- Hai sự kiện tưới tại tick 82 và 172.
- Sequence 1 bị từ chối ở tick 30 do đang đi.
- Sequence 3 lặp ở tick 90 bị nhận diện, không reset hành động.
- Hành động sequence 2 hủy trước tiếp xúc; sequence 4 mất mặt đất trước tiếp xúc.
- Danh sách state và sự kiện logic giống nhau giữa lịch lấy mẫu mỗi tick, mỗi 4 tick, ngừng định kỳ và nâng chất lượng tại tick 72.
- Mỗi lần chuyển state đều force lấy mẫu; vì vậy “ngừng định kỳ” không có nghĩa hoàn toàn không có mẫu.

### 9.2. Vì sao chọn thiết kế này?

**Quyết định 1: dùng tick nguyên.** Nó làm mốc 12 và 30 dễ kiểm tra. Đổi lại, không chứng minh mọi hành vi delta time biến thiên. Trong engine, cần quy đổi hợp đồng từ giây hoặc tick chính xác và kiểm tra vòng lặp thực tế.

**Quyết định 2: tách Logic khỏi Presenter.** Tính đúng của action không phụ thuộc cadence. Đổi lại, đây chỉ là ví dụ đơn giản không dùng root motion. Hệ thống đang buộc displacement vào pose không thể áp dụng nguyên xi.

**Quyết định 3: tiêu thụ sequence khi nhận.** Một lệnh bị từ chối không phát bất ngờ nhiều tick sau. Đổi lại, chưa có input buffering; nếu muốn buffer phải thiết kế dữ liệu, thời hạn và phản hồi rõ ràng.

**Quyết định 4: force khi chuyển state.** Tránh giữ ảnh WALK trong lúc logic đã WATER. Đổi lại, số lượt lấy mẫu thực tế lớn hơn công thức lấy số tick chia chu kỳ; nhiều chuyển state đồng thời có thể tạo đỉnh.

**Quyết định 5: phase tính từ thời gian tuyệt đối.** Lấy mẫu thưa không làm chậm clip. Đổi lại, descriptor không chứa tính động học của solver có nhớ lịch sử, chuyển tiếp blend hay xương thật.

**Quyết định 6: kiểm thử đầu vào lỗi.** NaN hoặc tick bị nhảy bị từ chối ngay. Đổi lại, một trò chơi thật còn cần chính sách khôi phục, telemetry và không để dữ liệu lỗi gây ngừng toàn bộ phiên chơi. Throw ở đây giúp bài tập bộc lộ vi phạm hợp đồng.

### 9.3. Nhánh ngoại lệ không được giấu

- Nếu game pause, chính sách trong bài là không gọi step cho các tick mô phỏng chưa diễn ra; không giả lập một chuỗi tick nhảy cóc khi resume.
- Nếu đổi scene hoặc tái dùng đối tượng, tạo/reset Logic và Presenter cùng thế hệ. Không chỉ xóa hình mà giữ commandSeq cũ.
- Nếu nhận sequence không theo thứ tự từ mạng, mô hình cục bộ “ID nhỏ hơn là cũ” chưa đủ. Cần lớp đồng bộ có epoch, thứ tự và quy tắc giao lại phù hợp; không tuyên bố mã này là giao thức mạng.
- Nếu không thể bỏ qua root motion hoặc callback engine mà vẫn giữ mô phỏng, giữ cadence đầy đủ cho nhóm đó hoặc tái cấu trúc quyền sở hữu trước.
- Nếu giảm cadence làm mất tính đọc được của hành động quan trọng, tăng chất lượng dù profile cho thấy còn cơ hội tiết kiệm. Ngân sách hiệu năng không thay thế yêu cầu trải nghiệm.

## 10. Ví dụ chạy được: vết quyết định và lịch lấy mẫu độc lập

Lưu toàn bộ khối sau thành một tệp JavaScript CommonJS, ví dụ animation-audit.cjs, rồi chạy bằng Node.js. Không cần cài gói. Mọi dữ liệu là tổng hợp cục bộ của bài học; không truy cập hệ thống ngoài hay sửa dữ liệu trò chơi.

Lớp Logic đại diện phần điều khiển nhẹ chạy ở nhịp mô phỏng. Sự kiện water là đầu ra logic, không phải callback từ renderer. Lớp Presenter chỉ nhận quyết định và thời gian để tạo descriptor. Ring là bộ đệm vòng có dung lượng cố định.

```js
"use strict";

// Node.js: copy this whole block into animation-audit.cjs, then run node.
let checks = 0;
function check(ok, message) {
  checks++;
  if (!ok) throw new Error(message);
}
function same(a, b, message) {
  check(JSON.stringify(a) === JSON.stringify(b), message);
}
function throws(fn, message) {
  let caught = false;
  try { fn(); } catch { caught = true; }
  check(caught, message);
}
const CLIP = Object.freeze({
  IDLE: 120, WALK: 40, RUN: 24, AIR: 60, WATER: 30
});
class Ring {
  constructor(capacity) {
    if (!Number.isInteger(capacity) || capacity < 1) throw new Error("capacity");
    this.capacity = capacity;
    this.items = new Array(capacity);
    this.count = 0;
  }
  push(value) { this.items[this.count++ % this.capacity] = value; }
  values() {
    const n = Math.min(this.count, this.capacity);
    return Array.from({length: n}, (_, i) =>
      this.items[(this.count - n + i) % this.capacity]);
  }
}
function locomotion(previous, speed) {
  if (previous === "RUN") {
    if (speed >= 2.2) return "RUN";
    return speed >= 0.12 ? "WALK" : "IDLE";
  }
  if (previous === "WALK") {
    if (speed >= 2.6) return "RUN";
    return speed >= 0.12 ? "WALK" : "IDLE";
  }
  return speed >= 2.6 ? "RUN" : speed >= 0.2 ? "WALK" : "IDLE";
}
class Logic {
  constructor() {
    this.tick = -1;
    this.state = "IDLE";
    this.entered = 0;
    this.commandSeq = -1;
    this.activeSeq = null;
    this.committed = false;
    this.events = []; // Finite test only; production consumer drains per tick.
    this.trace = new Ring(16);
    this.transitions = 0;
  }
  step(tick, input) {
    if (!Number.isInteger(tick) || tick !== this.tick + 1)
      throw new Error("ticks must be consecutive");
    if (!Number.isFinite(input.speed) || input.speed < 0 ||
        typeof input.grounded !== "boolean" ||
        typeof input.cancel !== "boolean" ||
        (input.waterSeq !== null &&
         (!Number.isSafeInteger(input.waterSeq) || input.waterSeq < 0)))
      throw new Error("input contract");
    this.tick = tick;
    const before = this.state;
    const age = tick - this.entered;
    let fresh = false;
    let reason = "hold";
    if (input.waterSeq !== null) {
      if (input.waterSeq > this.commandSeq) {
        fresh = true;
        this.commandSeq = input.waterSeq;
      } else {
        this.events.push({tick, kind: "duplicate", seq: input.waterSeq});
      }
    }
    let next = before;
    let used = false;
    if (!input.grounded) {
      next = "AIR";
      reason = "not-grounded";
    } else if (before === "AIR") {
      next = locomotion("IDLE", input.speed);
      reason = "land";
    } else if (before === "WATER") {
      if (input.cancel && age < 12) {
        next = locomotion("IDLE", input.speed);
        reason = "cancel-before-contact";
      } else {
        if (!this.committed && age >= 12) {
          this.committed = true;
          this.events.push({tick, kind: "water", seq: this.activeSeq});
        }
        if (age >= 30) {
          next = locomotion("IDLE", input.speed);
          reason = "action-finished";
        }
      }
    } else if (fresh && input.speed <= 0.12) {
      next = "WATER";
      reason = "accepted-command";
      used = true;
      this.activeSeq = input.waterSeq;
      this.committed = false;
    } else {
      next = locomotion(before, input.speed);
      reason = "speed-band";
    }
    if (fresh && !used)
      this.events.push({tick, kind: "rejected", seq: input.waterSeq});
    const changed = next !== before;
    if (changed) {
      this.state = next;
      this.entered = tick;
      this.transitions++;
      this.trace.push({
        tick, from: before, to: next, reason,
        speed: input.speed, grounded: input.grounded,
        waterSeq: input.waterSeq, previousAge: age
      });
    }
    return changed;
  }
}
function poseAt(logic, tick) {
  const age = tick - logic.entered;
  if (age < 0 || !(logic.state in CLIP)) throw new Error("pose contract");
  const length = CLIP[logic.state];
  const phase = logic.state === "WATER"
    ? Math.min(age / length, 1)
    : (age % length) / length;
  // A pose descriptor, not sampled bones or a renderer.
  return {state: logic.state, phase, sampledAt: tick};
}
class Presenter {
  constructor(period, slot = 0) {
    if (!Number.isInteger(period) || period < 0 ||
        !Number.isInteger(slot) || slot < 0)
      throw new Error("schedule contract");
    this.period = period; // 0 means no regular visual samples.
    this.slot = slot;
    this.pose = null;
    this.samples = 0;
  }
  update(logic, tick, force = false) {
    const due = this.period > 0 && tick % this.period === this.slot % this.period;
    if (this.pose === null || due || force) {
      this.pose = poseAt(logic, tick);
      this.samples++;
    }
    return this.pose;
  }
}
function inputAt(tick) {
  const speed = tick < 20 ? 0 : tick < 40 ? 0.3
    : tick < 50 ? 0.16 : tick < 60 ? 0.1
    : tick >= 125 && tick < 150 ? 0.3 : 0;
  const commands = {30: 1, 60: 2, 70: 3, 90: 3, 110: 4, 160: 5};
  return {
    speed, grounded: !(tick >= 115 && tick < 120),
    cancel: tick === 65, waterSeq: commands[tick] ?? null
  };
}
function run(period, promoteAt = -1) {
  const logic = new Logic();
  const presenter = new Presenter(period, 0);
  const states = [];
  let maxAge = 0;
  for (let tick = 0; tick < 200; tick++) {
    const changed = logic.step(tick, inputAt(tick));
    const promoted = tick === promoteAt;
    if (promoted) presenter.period = 1;
    const p = presenter.update(logic, tick, changed || promoted);
    check(p.state === logic.state, "state change must be visible immediately");
    check(p.phase >= 0 && p.phase <= 1, "finite normalized phase");
    if (presenter.period > 0)
      check(tick - p.sampledAt < presenter.period, "pose sample age bound");
    if (promoted) check(p.sampledAt === tick, "promotion resync");
    maxAge = Math.max(maxAge, tick - p.sampledAt);
    states.push(logic.state);
  }
  return {logic, presenter, states, maxAge};
}

const baseline = run(1);
const sparse = run(4);
const hidden = run(0);
const promoted = run(12, 72);
for (const candidate of [sparse, hidden, promoted]) {
  same(candidate.states, baseline.states, "logical states independent of cadence");
  same(candidate.logic.events, baseline.logic.events, "events independent of cadence");
}
same(baseline.logic.events.filter(e => e.kind === "water"),
  [{tick: 82, kind: "water", seq: 3}, {tick: 172, kind: "water", seq: 5}],
  "exact action commits");
same(baseline.logic.events.filter(e => e.kind === "rejected"),
  [{tick: 30, kind: "rejected", seq: 1}], "moving command rejected");
same(baseline.logic.events.filter(e => e.kind === "duplicate"),
  [{tick: 90, kind: "duplicate", seq: 3}], "duplicate does not restart action");
check(sparse.presenter.samples < baseline.presenter.samples, "fewer pose samples");
check(hidden.presenter.samples < sparse.presenter.samples, "hidden regular sampling off");
check(sparse.maxAge <= 3, "4-tick cadence staleness");
let naiveState = "IDLE", stableState = "IDLE", naiveChanges = 0, stableChanges = 0;
for (let i = 0; i < 20; i++) {
  const speed = i % 2 === 0 ? 0.19 : 0.21;
  const naiveNext = speed >= 0.2 ? "WALK" : "IDLE";
  const stableNext = locomotion(stableState, speed);
  naiveChanges += Number(naiveNext !== naiveState);
  stableChanges += Number(stableNext !== stableState);
  naiveState = naiveNext; stableState = stableNext;
}
same([naiveChanges, stableChanges], [19, 1], "hysteresis regression");
same([locomotion("RUN", 2.3), locomotion("WALK", 2.3)],
  ["RUN", "WALK"], "history matters inside hysteresis band");
const ring = new Ring(3);
for (let i = 0; i < 10; i++) ring.push(i);
same(ring.values(), [7, 8, 9], "bounded chronological ring");
throws(() => new Logic().step(1, inputAt(0)), "reject missing first tick");
throws(() => new Logic().step(0, {...inputAt(0), speed: NaN}), "reject NaN");
throws(() => new Presenter(-1), "reject invalid cadence");
const cancelAtContact = new Logic();
for (let tick = 0; tick <= 12; tick++)
  cancelAtContact.step(tick, {
    speed: 0, grounded: true, cancel: tick === 12,
    waterSeq: tick === 0 ? 1 : null
  });
same(cancelAtContact.events.filter(e => e.kind === "water"),
  [{tick: 12, kind: "water", seq: 1}], "contact tick is committed, not cancellable");

function cohort(staggered) {
  const actors = [
    ...Array.from({length: 20}, (_, i) => ({period: 1, slot: i})),
    ...Array.from({length: 60}, (_, i) => ({period: 4, slot: staggered ? i : 0})),
    ...Array.from({length: 40}, (_, i) => ({period: 12, slot: staggered ? i : 0}))
  ];
  let samples = 0, steadyPeak = 0;
  for (let tick = 0; tick < 240; tick++) {
    let count = 0;
    for (const a of actors)
      if (tick === 0 || tick % a.period === a.slot % a.period) count++;
    samples += count;
    if (tick > 0) steadyPeak = Math.max(steadyPeak, count);
  }
  return {samples, steadyPeak};
}
same(cohort(false), {samples: 9200, steadyPeak: 120}, "static cohort arithmetic");
same(cohort(true), {samples: 9281, steadyPeak: 39}, "staggered cohort arithmetic");
console.log(JSON.stringify({
  checks,
  stateChanges: baseline.logic.transitions,
  waterTicks: baseline.logic.events.filter(e => e.kind === "water").map(e => e.tick),
  poseSamples: {
    everyTick: baseline.presenter.samples, every4Ticks: sparse.presenter.samples,
    hidden: hidden.presenter.samples, promotedAt72: promoted.presenter.samples
  },
  noisyThresholdChanges: {naive: naiveChanges, hysteresis: stableChanges},
  staticCohort: cohort(false),
  staggeredCohort: cohort(true)
}, null, 2));
```

Kết quả kiểm thử của phiên bản mã trên:

```json
{
  "checks": 2222,
  "stateChanges": 13,
  "waterTicks": [82, 172],
  "poseSamples": {
    "everyTick": 200,
    "every4Ticks": 58,
    "hidden": 14,
    "promotedAt72": 138
  },
  "noisyThresholdChanges": {"naive": 19, "hysteresis": 1},
  "staticCohort": {"samples": 9200, "steadyPeak": 120},
  "staggeredCohort": {"samples": 9281, "steadyPeak": 39}
}
```

Whitespace của JSON có thể khác cách trình bày rút gọn ở đây; các giá trị phải khớp. Nếu sửa số phép check hoặc dữ kiện, tổng checks thay đổi là bình thường, nhưng không bỏ assertion đang thất bại chỉ để có dòng kết quả.

## 11. Đọc kết quả đúng phạm vi bằng chứng

### 11.1. Vì sao mỗi 4 tick lại có 58 mẫu chứ không phải 50?

Trong 200 tick, lịch định kỳ tại 0, 4, 8, …, 196 tạo 50 mẫu. Các lần chuyển state không trùng lịch còn force thêm mẫu. Kết quả của toàn bộ chuỗi là 58.

Nếu một dự toán dùng 50 nhưng hệ thống có nhiều chuyển state, dự toán đã bỏ một loại công việc bắt buộc. Cần đếm riêng:

- Mẫu đến hạn.
- Mẫu do chuyển state.
- Mẫu do nâng chất lượng hoặc xuất hiện.
- Mẫu do thay tài nguyên hoặc invalidation.
- Mẫu bị gộp vì nhiều lý do cùng tick.

Không cộng số lý do force rồi coi là số mẫu: cùng một tick có thể vừa đến lịch vừa chuyển state nhưng chỉ cần lấy mẫu một lần.

Trong chế độ hidden, chương trình không lấy mẫu định kỳ, nhưng vẫn có mẫu đầu và 13 lần chuyển, tổng 14. Nó giữ state hình ảnh đúng ngay khi logic đổi nhưng có thể giữ phase rất cũ giữa hai chuyển. Chế độ này chỉ minh họa một chính sách cho đối tượng không cần được nhìn; không dùng để đánh giá cảm giác của nhân vật gần.

### 11.2. Tương đương logic không có nghĩa hình ảnh giống hệt

Các mảng state và event giống nhau giữa bốn cấu hình. Đây là điều bài yêu cầu giữ nguyên. Nhưng descriptor tại tick 81 có thể lấy từ tick 80 trong lịch thưa; bản chuẩn lấy ngay tick 81. Nếu bắt hai descriptor giống hệt ở mọi tick, bạn đang cấm chính kỹ thuật giữ mẫu mà mình vừa cho phép.

Cần kiểm tra ba lớp khác nhau:

1. **Oracle logic độc lập:** biết trước contact phải ở 82 và 172; không chỉ so hai bản có thể cùng sai.
2. **Tương đương theo hợp đồng:** các lịch trình bày không làm đổi logic, và state mới được force.
3. **Chất lượng hình ảnh:** thử nghiệm trong engine để xác định sai số, độ giật, chân trượt, độ đọc được, chuyển camera và hiệu ứng.

Đoạn mã xử lý hai lớp đầu trong mô hình đơn giản. Nó không thực hiện lớp ba.

### 11.3. Tổng ít hơn nhưng đỉnh vẫn lớn

Đoạn cohort cố ý dùng một bài toán khác, tĩnh và không có chuyển state, để tách riêng chi phí lịch:

- 20 đối tượng lấy mẫu mỗi tick.
- 60 đối tượng mỗi 4 tick.
- 40 đối tượng mỗi 12 tick.
- Tất cả khởi tạo một mẫu tại tick 0.
- Quan sát 240 tick, từ 0 đến 239.

Nếu tất cả 120 đối tượng lấy mẫu mỗi tick, có 120 × 240 = 28.800 lượt. Với lịch đồng pha:

- Nhóm gần: 20 × 240 = 4.800.
- Nhóm giữa: 60 × 60 = 3.600.
- Nhóm xa: 40 × 20 = 800.
- Tổng: 9.200.

Nhưng sau khởi tạo, có tick cả 120 đối tượng cùng đến lịch. Khi dàn slot như mã, tổng thành 9.281, đỉnh ổn định sau tick 0 là 39. Tổng cao hơn 81 lượt vì ở tick 0 ta ép khởi tạo cả 120, trong khi theo slot chỉ có 39 đối tượng đến lịch. Đó là chi phí khởi tạo đã hạch toán rõ, không phải lỗi cộng.

Dàn lịch không đảm bảo đỉnh toàn phiên bằng 39: tick 0 vẫn là 120; cảnh thật còn có chuyển state, xuất hiện và nâng chất lượng. Có thể cần phân bổ khởi tạo trong giai đoạn tải, cache dùng chung phù hợp hoặc dự phòng ngân sách. Không trì hoãn logic thiết yếu chỉ để đồ thị trông phẳng.

**Không suy ra “nhanh gấp ba” từ 28.800 và 9.200.** Mỗi mẫu thật có thể tốn khác nhau do số xương, layer, IK, cache, job và đồng bộ. Logic vẫn chạy đủ. Skinning/render có thể không giảm. Những con số này là số lượt công việc trong chương trình, không phải mili giây CPU hay FPS của một thiết bị.

## 12. Đưa cách điều tra vào engine mà không đoán ngữ nghĩa API

### 12.1. Unity: xem cạnh, update và marker là các câu hỏi khác nhau

Khi thấy state bị kẹt, quan sát state hiện tại, state đang chuyển tới, thời gian chuẩn hóa, các điều kiện và quyền ngắt của cạnh. Thông tin về transition giúp giải thích lựa chọn; nó không chứng minh pose đã được ghi đúng.

Animator có updateMode và cullingMode để kiểm soát khía cạnh cập nhật. Không suy rằng chọn một culling mode sẽ giữ toàn bộ gameplay callback hoặc root motion theo đúng cách bạn mong muốn. Hãy đọc enum tương ứng ở phiên bản dự án và kiểm thử đối tượng ngoài camera. [Tài liệu Animator](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/animator).

Khi profile, nhìn cả chuỗi công việc hoạt ảnh thay vì chỉ thời gian script gọi SetFloat. Tài liệu marker phân biệt công việc liên quan state machine và các giai đoạn xử lý hoạt ảnh; tên và khả năng quan sát phụ thuộc phiên bản. Đặt marker riêng cho việc gom snapshot, quyết định trạng thái và cập nhật theo lịch giúp liên hệ mã của bạn với dấu vết engine. Không cộng bừa các marker cha/con đang chứa nhau. [Tham chiếu Profiler markers](https://docs.unity.com/en-us/engine/6000.5/manual/analysis/profiler/markers).

Đây là quy trình quan sát, không phải đoạn C# sao chép được ngay. Trước khi đổi cấu hình trên dự án thật, tạo cảnh thử có một đối tượng và một sự kiện đếm được.

### 12.2. Godot: phân biệt tài nguyên clip và bộ điều khiển graph

AnimationTree sử dụng các animation từ AnimationPlayer, và state machine có cơ chế travel qua graph. Khi đang có tree điều khiển, cần xác định một nơi sở hữu quyết định phát; đừng coi việc gọi một đường điều khiển khác là bằng chứng tree đã đổi trạng thái như mong muốn.

Kiểm tra tham số runtime của đúng instance, đường dẫn playback, liên kết graph tới output và chế độ xử lý. Khi tài nguyên graph được dùng chung, thao tác cấu hình tài nguyên và thao tác trạng thái riêng của một nhân vật là hai việc cần phân biệt. [Hướng dẫn AnimationTree của Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_tree.html).

Cách xác minh vẫn là chạy cảnh tối giản, ghi tick và sự kiện, rồi thay một cấu hình. Không khẳng định chế độ xử lý của bản đang cài từ một ảnh chụp của phiên bản khác.

### 12.3. Three.js: mixer không phải chỉ là hàm vẽ

AnimationMixer.update nhận delta tính bằng giây và tiến thời gian của mixer. setTime đặt thời gian, nhưng ngữ nghĩa liên quan timeScale cần đọc theo tài liệu. Vì vậy “bỏ qua update” và “chỉ bỏ qua áp dụng hình ảnh” không thể mặc nhiên xem như tương đương. [Tài liệu AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html).

Nếu tạm dừng mixer để tiết kiệm, phải quyết định điều gì xảy ra với clip time, action events, trọng số và hành động đang chuyển. Mã phase tuyệt đối của bài không phải lớp bọc thay thế mixer. Cũng cần quản lý vòng đời action và tài nguyên khi loại bỏ đối tượng, tránh listener hoặc tham chiếu còn sống sau mỗi lần tạo lại.

## 13. Đo tối ưu bằng một thí nghiệm có kiểm soát

### 13.1. Đặt giả thuyết trước khi thay mã

Ví dụ giả thuyết tốt:

“Trong cảnh 120 người làm vườn ở tuyến camera cố định, chi phí đánh giá tư thế chiếm phần lớn ngân sách hoạt ảnh CPU. Giảm cadence của 100 người không tương tác trực tiếp, giữ logic và force resync, sẽ giảm thời gian phần đó mà không tạo sai khác gameplay.”

Giả thuyết có thể sai: có thể bottleneck thực sự là skinning GPU, hoặc main thread đang chờ job, hoặc cảnh không bị giới hạn bởi hoạt ảnh. Đó là kết quả hữu ích. Không tiếp tục giảm chất lượng chỉ vì đã viết scheduler.

Ghi rõ chỉ tiêu:

- Thời gian frame và marker liên quan ở trung vị, một percentile cao đã chọn và đỉnh.
- Số đối tượng ở mỗi cadence.
- Số force update và lý do.
- Số lần chuyển, số sự kiện và lỗi bất biến.
- Sai khác hình ảnh trong các ca bắt buộc.
- Chi phí bộ nhớ, cấp phát và instrumentation.

Percentile cần nêu cách tính và cửa sổ dữ liệu. Không chọn lại đoạn thời gian sau khi xem kết quả chỉ để tránh các frame chậm.

### 13.2. Giữ điều kiện so sánh

Chạy cùng tuyến camera, cùng số nhân vật, cùng seed, cùng luồng hành động và cùng cấu hình hình ảnh. Ghi thiết bị, phiên bản, chất lượng, độ phân giải và bản dựng. Đo sau một giai đoạn làm nóng đã định, đồng thời có lượt riêng cho tải ban đầu và tăng chất lượng hàng loạt.

Ưu tiên kiểm tra trên thiết bị đích. Unity có quy trình kết nối Profiler với bản chạy trên nền tảng đích; kết quả trong Editor không thay cho kết quả thiết bị thực tế. [Thu dữ liệu trên thiết bị đích](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/profiling-applications/profiling-target-device).

Không dùng “cùng 60 FPS” làm bằng chứng hai cấu hình bằng nhau. VSync hoặc giới hạn frame có thể che thời gian dư. Ngược lại, giảm một marker chưa chắc giảm frame time nếu nó không nằm trên đường quyết định thời gian hoàn thành frame.

### 13.3. Thay một yếu tố, rồi thử tương tác

Một lộ trình đơn giản:

1. Bản chuẩn, đủ cadence, tắt vết chi tiết.
2. Chỉ giảm cadence, chưa dàn slot.
3. Giữ cadence và thêm dàn slot.
4. Thêm lực ép nhiều chuyển state cùng tick.
5. Thử camera quay nhanh khiến nhiều đối tượng tăng chất lượng.
6. Thử pool, scene mới, pause và quay lại.
7. Lặp các bước quan trọng với cấu hình cần phát hành.

Lượt 2 cho biết tổng công việc; lượt 3 cho biết phân bố; lượt 4 và 5 phơi bày chi phí force mà cảnh tĩnh không có. Nếu lượt 3 tăng tổng một chút nhưng hạ đỉnh, đó có thể là đánh đổi tốt. Nếu chỉ hạ trung vị nhưng tạo một khựng lớn khi quay camera, cần đánh giá lại.

### 13.4. Một biên bản kết luận nên có gì?

Viết ngắn nhưng có thể kiểm chứng:

- Thay đổi cụ thể và nhóm đối tượng áp dụng.
- Điều không thay đổi: snapshot, sequence, sự kiện và các bất biến.
- Dữ liệu đo cùng điều kiện, khoảng quan sát và số lượt.
- Kết quả hình ảnh, kể cả ca chưa đạt.
- Giới hạn: chưa thử nền tảng nào, chưa bao phủ loại clip nào.
- Điều kiện quay lui nếu có hồi quy.

Nếu mới chạy mã Node trong bài, kết luận hợp lệ là “mô hình giữ nguyên hai sự kiện và giảm số descriptor trong dữ kiện tổng hợp”. Không được viết “đã tối ưu hệ thống hoạt ảnh engine” hoặc “GPU đã nhanh hơn”.

## 14. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hành động và phép kiểm chứng |
|---|---|---|
| WATER không bao giờ tới tiếp xúc | Mỗi tick reset tick vào hoặc clip | Ghi enteredTick và commandSeq; chỉ vào khi lệnh mới được nhận |
| IDLE/WALK nhấp nháy | Một ngưỡng cho cả hai chiều, input nhiễu | Thêm hysteresis có đơn vị; phát lại chuỗi quanh ngưỡng |
| Nhân vật bị tường chặn nhưng chân chạy nhanh | Dùng ý định thay vì tốc độ sau va chạm | Hiển thị cả hai vận tốc; chọn nguồn theo hợp đồng |
| Sự kiện tưới mất ngoài camera | Logic dựa vào callback clip bị cull | Chuyển kết quả thiết yếu về nhịp mô phỏng hoặc giữ đầy đủ cập nhật |
| Tưới hai lần khi nhận cùng lệnh | Không chống lặp hoặc reset cờ committed | Gắn sequence và kiểm tra số sự kiện trên ca lặp |
| Quay lại camera bị tua từ đầu | Reset mixer hoặc mốc thời gian khi nâng chất lượng | Giữ mốc logic, resync hiện tại; kiểm tra giữa hành động |
| Giảm cadence làm clip chậm đi | Chỉ tăng một delta nhỏ mỗi lần mẫu | Dùng thời gian đúng hợp đồng; so phase tại thời điểm chung |
| Sau resume clip nhảy xa gấp đôi | Đã tăng clock nhưng lại cộng nợ lần nữa | Ghi clock đã tiêu thụ; chỉ tính mỗi đoạn thời gian một lần |
| Tổng mẫu giảm nhưng khựng định kỳ | Nhiều đối tượng chung slot | Đếm mẫu theo tick; dàn slot và kiểm tra đỉnh force |
| Profile cho thấy console tốn nhất | Debug chuỗi và log đang chi phối | Tách lượt điều tra và lượt đo; dùng vòng đệm hữu hạn |
| State đúng nhưng tay vẫn giữ pose cũ | Layer, mask hoặc người ghi transform khác | Cô lập từng tầng ở cảnh thử; xem pose trước và sau áp dụng |
| Đối tượng pool bỏ qua lệnh đầu | Còn commandSeq hoặc generation cũ | Reset trạng thái và listener theo vòng đời; thử tái dùng nhiều lần |
| Cùng một timestamp nhưng hai hệ không khớp | Trộn clock hoặc mốc thời gian khác nhau | Ghi nguồn và đơn vị; quy đổi trước khi so sánh |
| Mã test pass nhưng hình vẫn giật | Test chỉ kiểm logic và descriptor | Thêm kiểm tra hình ảnh/cảm giác trong engine theo sai số đã chọn |

Một hàng trong bảng là giả thuyết, không phải chẩn đoán tự động. Chỉ coi nguyên nhân được xác nhận khi phép quan sát liên quan giải thích được ca tái hiện và bản sửa làm ca đó qua mà không phá ca khác.

## 15. Bài thực hành

Mỗi bài độc lập, dùng dữ kiện ngay trong đề. Viết lập luận trước khi mở phần tự đối chiếu.

### Bài 1 — Tên trạng thái không đủ để chẩn đoán

Một vết của cùng đối tượng cho thấy:

| Tick | State | enteredTick | commandSeq |
|---|---|---|---|
| 200 | WATER | 200 | 7 |
| 201 | WATER | 201 | 7 |
| 202 | WATER | 202 | 7 |
| 203 | WATER | 203 | 7 |

Tiếp xúc cần tuổi 12. Hãy nêu giả thuyết chính, hai trường quan sát bổ sung và bản sửa tối thiểu. Vì sao tăng thời lượng WATER từ 30 lên 60 không sửa gốc lỗi?

### Bài 2 — Ba ca ở ranh giới

Mỗi ca bắt đầu WATER mới tại tick 100, sequence 9, grounded true, speed 0; không có lệnh khác.

- A: hủy ở tick 111.
- B: hủy ở tick 112.
- C: không hủy, nhưng grounded false ở tick 112.

Dùng đúng thứ tự ưu tiên trong mã. Với mỗi ca, ghi có sự kiện tưới không, và trạng thái ở tick thay đổi quan trọng. Không cộng ba ca vào cùng một phiên.

### Bài 3 — Chọn chu kỳ từ sai số

Logic 60 tick/giây. Một điểm ảnh đại diện dịch chuyển tuyến tính không quá 80 pixel/giây; không có chuyển state, không có camera chuyển động, giữ mẫu cũ giữa hai mẫu, không nội suy. Bạn có ngân sách sai lệch tối đa 3 pixel.

1. Nếu chỉ đánh giá tại các tick mô phỏng, P nguyên lớn nhất là bao nhiêu?
2. Nếu yêu cầu giới hạn đúng tại mọi thời điểm liên tục giữa các mẫu, P nguyên lớn nhất là bao nhiêu?
3. Với P = 4, tuổi mẫu và sai số lớn nhất tại tick là bao nhiêu?
4. Nêu hai lý do không áp dụng cận này cho mọi khớp của một bộ xương thật.

### Bài 4 — Tổng công việc và đỉnh

Quan sát đúng 240 tick, 0–239. Có 20 đối tượng P=1, 60 đối tượng P=4, 40 đối tượng P=12. Mọi đối tượng cần mẫu ban đầu tại tick 0, không đổi state.

1. Tính số mẫu nếu cả 120 đối tượng đều P=1.
2. Tính tổng lịch đồng pha và đỉnh sau tick 0.
3. Với cách dàn slot i modulo P của hàm cohort, chương trình cho tổng 9.281 và đỉnh sau tick 0 là 39. Giải thích tại sao tổng tăng 81 so với đồng pha.
4. Có được suy phần trăm giảm CPU trực tiếp từ số mẫu không? Cần đo bổ sung gì?

### Bài 5 — Hai bản cùng sai

Một nhóm sửa chương trình để water contact phát ở tuổi 13 thay vì 12 trong cả bản chuẩn và bản thưa. So sánh event giữa hai bản vẫn pass. Hãy viết thêm ít nhất ba kỳ vọng độc lập từ dữ kiện ca thực hành để phát hiện hồi quy, và phân biệt một kiểm tra logic với một kiểm tra hình ảnh còn thiếu.

### Bài 6 — Không phải mọi đối tượng đều được cull giống nhau

Một nhân vật nền dùng chuyển động gốc từ clip để di chuyển qua cổng. Một callback của clip đang mở cổng. Khi không nhìn thấy, cả mixer bị dừng; nhân vật và cổng không thay đổi nữa. Có người đề xuất “giữ nguyên vì không ai nhìn”.

Hãy viết một đề xuất xử lý gồm: xác định quyền sở hữu, giải pháp trước mắt an toàn cho tính đúng, hướng kiến trúc nếu muốn tối ưu tiếp và phép thử khi camera quay lại. Không hứa một culling mode duy nhất sửa được mọi phụ thuộc.

<details>
<summary>Tự đối chiếu sáu bài tập</summary>

**Bài 1.** enteredTick đổi mỗi tick dù sequence 7 không đổi cho thấy hành động rất có thể bị tái nhập/reset liên tục. Quan sát thêm cạnh hoặc nơi gọi reset và số lần vào state; có thể ghi tuổi trước xử lý, thời gian clip và guard để phân biệt reset logic với reset mixer. Sửa: tiêu thụ lệnh một lần, chỉ ghi tick vào khi thực sự chuyển hoặc chấp nhận tái nhập theo luật. Nếu tuổi luôn trở về 0, kéo dài clip không giúp đến mốc 12.

**Bài 2.** A: tuổi 11 thỏa hủy sớm, chuyển về IDLE ở 111, không tưới. B: tuổi 12 không còn thỏa điều kiện tuổi nhỏ hơn 12; grounded vẫn true nên ghi một water ở 112, state vẫn WATER; sau đó về IDLE ở 130 nếu không có thay đổi. C: mất mặt đất được xét trước WATER, chuyển AIR ở 112 và không ghi water. Đây là ba phiên riêng cùng mốc bắt đầu, không phải ba input nối tiếp.

**Bài 3.** Tại tick, độ cũ tối đa là (P−1)/60 giây. Điều kiện 80(P−1)/60 ≤ 3 cho P−1 ≤ 2,25, nên P lớn nhất là 3. Với thời gian liên tục, độ cũ tiến gần P/60; dùng điều kiện bảo thủ 80P/60 ≤ 3 cho P ≤ 2,25, nên P lớn nhất là 2. Với P=4, tuổi tại tick là 3/60=0,05 giây và sai số tối đa theo giả định là 4 pixel. Tốc độ khớp không được chặn bởi tốc độ điểm đại diện; camera/zoom làm đổi tốc độ màn hình; nội suy, biến dạng và tiếp xúc cũng phá giả định đơn giản.

**Bài 4.** Chuẩn: 28.800. Đồng pha: 4.800 + 3.600 + 800 = 9.200; đỉnh sau tick 0 là 120 ở các bội chung của 4 và 12. Dàn slot: tại tick 0 chỉ 20 + 15 + 4 = 39 đối tượng đến lịch thường nhưng phải khởi tạo 120, nên thêm 81. Mỗi đối tượng vẫn có số lượt theo slot trong chu kỳ quan sát, cộng những mẫu khởi tạo ngoài slot; tổng 9.281. Số lượt không cho phần trăm CPU: cần thời gian trên thiết bị đích, marker phù hợp, force update, cấp phát, đồng bộ và kiểm tra bottleneck frame.

**Bài 5.** Kỳ vọng độc lập: water tại tick 82 và 172, chỉ hai sự kiện; sequence 1 bị từ chối tại tick 30; sequence 3 lặp tại 90 không reset; sequence 2 và 4 không tạo water. Hai mốc contact cố định sẽ bắt lỗi tuổi 13. Kiểm tra event là logic; vẫn cần xem tư thế tiếp xúc, độ đọc được và độ giật theo camera trong engine. Có thể cả hai bản logic đúng mà hình ảnh không đạt.

**Bài 6.** Hiện tại mixer có ảnh hưởng gameplay, nên không được dừng chỉ vì renderer không thấy. Trước mắt giữ cập nhật cần thiết cho nhân vật/cổng đó và kiểm thử ngoài camera. Hướng tiếp: xác định một nguồn có quyền quyết định chuyển động, va chạm và mở cổng; tách sự kiện thiết yếu khỏi mẫu hình ảnh hoặc cung cấp cơ chế tiến logic tương đương đã kiểm chứng. Chỉ giảm phần pose an toàn. Khi camera quay lại, kiểm tra vị trí, trạng thái cổng, số lần mở, phase hiện tại và không phát lại hàng loạt callback cũ. Quyết định giữ phụ thuộc root motion hay thay kiến trúc phải dựa vào yêu cầu trò chơi.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao chỉ quay video nhân vật bị kẹt chưa đủ tìm lỗi transition?
2. Một lệnh bị từ chối có nên còn là boolean true mãi không?
3. Hysteresis khác với kéo dài blend như thế nào?
4. Tại sao sự kiện logic phải được kiểm độc lập với số lần lấy mẫu?
5. Cấu hình hidden trong ví dụ có thật sự tạo 0 mẫu không?
6. Vì sao tăng chất lượng cần force resync?
7. Dàn slot giảm đỉnh có luôn giảm tổng công việc không?
8. Một báo cáo đúng sau khi chỉ chạy mã Node có thể kết luận đến đâu?

<details>
<summary>Đáp án gợi ý cho phần tự kiểm tra</summary>

1. Video cho biết biểu hiện, nhưng không cho nguồn snapshot, cạnh thắng, tick vào hay người ghi pose cuối. Cần vết theo thời gian để tìm phân kỳ đầu tiên.
2. Không. Theo luật của bài, lệnh mới được tiêu thụ dù được nhận hay từ chối. Nếu cần buffer thì dùng cấu trúc và thời hạn rõ ràng.
3. Hysteresis đổi điều kiện ra/vào để tránh đổi quyết định gần ngưỡng. Blend thay cách hình ảnh đi từ tư thế nguồn sang đích; kéo dài blend không chữa lệnh reset hoặc guard sai.
4. Nếu logic bị đặt dưới nhánh lấy mẫu/culling, thay cadence có thể đổi luật chơi. Oracle contact cố định phát hiện điều đó ngay cả khi hình ảnh khó quan sát.
5. Không. Có mẫu đầu và mẫu force khi state đổi, tổng 14 trong ca. Chỉ tắt mẫu định kỳ.
6. Mẫu cũ có thể cách xa thời gian hiện tại; chờ lịch cũ tạo tư thế xuất hiện sai. Force lấy thời gian hiện tại, nhưng không phát lại mọi sự kiện hình ảnh đã bỏ.
7. Không. Khởi tạo ngoài slot hoặc chi phí điều phối có thể làm tổng tăng. Ví dụ tăng từ 9.200 lên 9.281 nhưng hạ đỉnh sau khởi tạo.
8. Có thể xác nhận các assertion và số lượt trong mô hình tổng hợp. Chưa thể khẳng định thời gian CPU engine, FPS, GPU, chất lượng hình ảnh hay trải nghiệm trên thiết bị.

</details>

## 17. Checklist nghiệm thu

- [ ] Có ca tái hiện với snapshot, tick và kỳ vọng không phụ thuộc thao tác gõ lại.
- [ ] Biết tốc độ, grounded và tham số đến từ đâu, dùng đơn vị nào.
- [ ] Ghi được cạnh thắng, tick vào và ID hành động khi có lỗi.
- [ ] Quy tắc hủy, tiếp xúc, hết clip và ngắt đã có thứ tự rõ.
- [ ] Lệnh lặp không reset clip, lệnh từ chối không phát bất ngờ.
- [ ] Tư thế không có quyền tự tạo kết quả gameplay thiết yếu.
- [ ] Đã phân loại phụ thuộc root motion, IK, callback và collider.
- [ ] Giảm cadence giữ các bất biến logic và giới hạn tuổi mẫu đã chọn.
- [ ] Force update khi chuyển state hoặc nâng chất lượng được tính vào chi phí.
- [ ] Đã thử object pool, pause, scene mới và camera đổi nhanh.
- [ ] Bộ đệm vết hữu hạn; đo hiệu năng không bị log chi phối.
- [ ] Báo cáo tách số lượt công việc, thời gian đo thực và chất lượng hình ảnh.

Một lần kiểm thử pass là bằng chứng cho điều đã kiểm, không phải chứng nhận toàn bộ hệ thống. Giữ ca hồi quy cùng thay đổi để lần sửa graph hoặc clip sau không vô tình đưa lỗi trở lại.

## 18. Tài liệu tham khảo

Các liên kết được đối chiếu khi soạn bài. Khóa phiên bản engine/package của dự án trước khi áp dụng API. Các ngưỡng, dữ liệu khu vườn, scheduler và số đếm trong bài là mô hình tự xây dựng; không phải benchmark hoặc cấu hình tối ưu do nhà cung cấp công bố.

1. [Unity 6000.0 — AnimatorStateTransition](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/animations/animatorstatetransition): thuộc tính điều kiện thời gian, độ ưu tiên và ngắt transition.
2. [Unity 6000.5 — Animator](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/animator): điểm bắt đầu để tra update mode, culling và quyền điều khiển Animator theo phiên bản.
3. [Unity 6000.5 — Profiler markers reference](https://docs.unity.com/en-us/engine/6000.5/manual/analysis/profiler/markers): ánh xạ công việc engine sang marker khi đọc trace.
4. [Unity 6000.0 — Collect performance data on a target platform](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/profiling-applications/profiling-target-device): thiết lập thu dữ liệu từ bản chạy trên thiết bị đích.
5. [Godot 4.5 — Using AnimationTree](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_tree.html): quan hệ với AnimationPlayer, graph, tham số và state-machine playback.
6. [Three.js — AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html): thời gian mixer, update theo giây, đặt thời gian và vòng đời action.
7. [W3C — High Resolution Time](https://www.w3.org/TR/hr-time-3/): khái niệm đồng hồ, time origin và API đo thời gian; đây là tài liệu đang phát triển, cần đọc trạng thái phiên bản hiện hành.
