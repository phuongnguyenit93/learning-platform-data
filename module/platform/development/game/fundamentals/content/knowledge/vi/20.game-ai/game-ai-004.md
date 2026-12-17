# Phát hiện tầm nhìn, khoảng cách và tín hiệu âm thanh

> **Trọng tâm bài học:** Xây dựng lớp bằng chứng có tuổi cho NPC trong câu đố nhà kính, tách phép nhìn hình học và sự kiện tiếng game khỏi dữ liệu thế giới mà hành vi không được biết. **Nguyên tắc cốt lõi:** chỉ bằng chứng dương mới cập nhật vị trí nhớ; trạng thái chú ý ổn định, trí nhớ còn hạn và quyền thực hiện tương tác là ba điều kiện khác nhau, phải kiểm tra riêng.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Định nghĩa hợp đồng tọa độ, đơn vị và tick cho cùng một lần quan sát.
2. Lọc giỏ theo khoảng cách và hướng bằng vector, không nhầm góc toàn phần với nửa góc.
3. Kiểm tra một đoạn nhìn với vật cản hình chữ nhật, bao gồm điểm đầu nằm trong vật cản và tiếp xúc cạnh.
4. Mô hình hóa tiếng báo bằng sự kiện có vị trí trong game, hạn sống và định danh, không phụ thuộc âm lượng loa.
5. Phân biệt “đang thấy”, “đã chú ý ổn định” và “còn nhớ vị trí cũ”.
6. Viết kiểm thử cho biên hình học, phát lặp, hết hạn, đổi scene và ngân sách bộ nhớ.

Một trợ lý trong trò chơi nhà kính không nên biết vị trí mới của giỏ rau sau khi giỏ đã khuất sau giá kệ. Nó cũng không nên coi tiếng báo nước là bằng chứng rằng đã nhìn thấy trạm nước. Cả hai lỗi thường xuất hiện khi phần quyết định đọc thẳng dữ liệu thế giới thay vì đọc bằng chứng mà luật chơi cho phép.

Bài này xây dựng lớp **nhận biết trong một trò chơi 2D**, dùng giỏ rau, trạm nước và vật cản ảo. “Nhìn” là phép thử hình học do game quy định; “nghe” là tiếp nhận một sự kiện ngữ nghĩa do mô phỏng phát ra. Không có camera, microphone, xử lý âm thanh thật hay thiết bị cảm biến. Mục đích là làm cho hành vi NPC trong câu đố nhà kính có thể hiểu, kiểm tra và cân bằng.

Luồng cần tách rõ:

**Dữ liệu thế giới → phép quan sát được phép → bằng chứng có thời điểm → bộ nhớ hữu hạn → lựa chọn việc làm.**

Trong phạm vi bài, chúng ta viết đến bộ nhớ và bản ghi chẩn đoán. Chọn đường đi tới giỏ, tránh robot khác và điều khiển chuyển động là trách nhiệm của lớp khác.

## 1. Bối cảnh, phạm vi và điều kiện chuẩn bị

Bạn cần biết phép trừ vector, tích vô hướng, vòng cập nhật game, mảng và map. Ví dụ dùng JavaScript chạy độc lập bằng Node.js, không cần engine hay gói ngoài. Thư viện kiểm thử node:assert/strict là thành phần có sẵn của Node.

| Tên trong bài | Ý nghĩa chính xác | Không có nghĩa là |
|---|---|---|
| Observer | Điểm quan sát và hướng của trợ lý ảo | Thiết bị hay người quan sát ngoài đời |
| Object | Giỏ rau/trạm nước do game cho phép xem xét | Đối tượng cần bám theo ở thế giới thật |
| Visible | Mẫu điểm của giỏ qua đủ phép thử tại tick hiện tại | Toàn bộ sprite chắc chắn được người chơi nhận ra |
| Sound event | Thông điệp như water do game phát | Dữ liệu PCM, tiếng thật hoặc nhận dạng giọng nói |
| Memory | Bằng chứng cũ, có nguồn và hết hạn | Quyền đọc vị trí hiện thời của một giỏ đang khuất |
| Debug trace | Bản ghi phát triển để giải thích phép thử | Giao diện thông tin cho bộ quyết định hoặc người chơi |

Giữ ranh giới này ngay từ đầu giúp bạn không vô tình xây một NPC “toàn tri” dù mỗi phép toán riêng lẻ đều đúng.

## 2. Ba sự thật khác nhau trong một lần cập nhật

### 2.1 Sự thật thế giới

Mô phỏng có thể biết giỏ carrots@1 hiện ở (5, 0), có giá kệ giữa giỏ và trợ lý, còn trạm nước ở (0, 3). Đây là dữ liệu phục vụ kiểm tra. Nó không tự động trở thành thông tin cho hành vi.

Một thiết kế đơn giản nhưng sai:

- Chạy phép nhìn để đặt cờ visible.
- Vẫn gán lastKnownPosition từ vị trí object ngoài nhánh nhìn thấy.
- Khi cờ nhìn tắt, hành vi dùng vị trí “được nhớ” nhưng thực ra được cập nhật liên tục.

Giỏ khuất vẫn bị biết chính xác. Thời gian nhớ dài hay ngắn không sửa được lỗi này.

### 2.2 Bằng chứng hiện tại

Kết quả phép nhìn cần mang lý do: ngoài bán kính, ngoài góc, bị che, điểm quan sát nằm trong vật cản, object bị vô hiệu hóa, hoặc qua mọi bước.

Bằng chứng âm thanh có kênh khác: water_ping mang vị trí giả lập (0, 3) và thời điểm phát. Nó nói “có tín hiệu nước ở vị trí được sự kiện cung cấp”, không tự nói giỏ nào vừa di chuyển hay trạm nào còn khả dụng.

### 2.3 Niềm tin có tuổi

Bộ nhớ lưu **bản sao dữ liệu tại lúc có bằng chứng**, không giữ tham chiếu tới node đang chuyển động. Mỗi mục có khóa nhận diện, kênh sight/sound, vị trí, tick bằng chứng và tick hết hạn.

Ví dụ v:carrots@1 quan sát lúc 1, hết hạn lúc 5: mục nhớ hợp lệ trong khoảng [1, 5). Tại tick 5 phải bỏ nó trước khi xuất dữ liệu cho hành vi.

Mục nhớ không chứng minh giỏ còn tồn tại, đường đi tới đó còn thông hay tương tác sẽ thành công. Khi thực sự nhặt giỏ hoặc dùng trạm nước, hệ tương tác phải kiểm tra lại trạng thái hiện tại. Nhận biết đưa ra thông tin để cân nhắc, không thay thế điều kiện thực hiện.

## 3. Chốt hợp đồng trước khi viết công thức

### 3.1 Không gian và đơn vị

Ví dụ dùng:

- Một scene 2D phẳng, không chia tầng cao.
- Tọa độ thế giới theo **GU**, tức đơn vị game tùy chọn.
- x tăng sang phải, y tăng xuống dưới.
- Hướng mặc định (1, 0), tức sang phải.
- Giỏ được đại diện bởi một điểm mẫu.
- Vật cản là hình chữ nhật song song trục, có diện tích dương.
- Mọi vị trí trong một lần gọi thuộc cùng snapshot.

GU không mặc định là mét, pixel hiển thị hay ô lưới. Nếu đồ họa đang hiển thị 32 pixel cho một GU, camera zoom không được làm thay đổi bán kính nhận biết 6 GU.

Công thức vector không phụ thuộc việc trục y hướng lên hay xuống nếu mọi dữ liệu nhất quán. Đối chiếu cách biểu diễn và chuẩn hóa vector với [Godot Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html).

### 3.2 Thời gian và trình tự

Tick là số nguyên không âm, tăng đúng một ở mỗi lần gọi trong cùng scene. Dự án có thể đặt một tick bằng 100 ms; các phép thử bên dưới chỉ cần thứ tự tick, không đo đồng hồ thật.

Hợp đồng của bản mẫu:

1. Kiểm tra toàn bộ dữ liệu đầu vào.
2. Kiểm tra thứ tự tick và xung đột định danh còn sống.
3. Nếu chuyển scene hợp lệ theo bên gọi, xóa state cũ.
4. Xóa bằng chứng đã hết hạn.
5. Đánh giá các giỏ của snapshot.
6. Tiếp nhận các sự kiện âm thanh mới.
7. Áp ngân sách bộ nhớ.
8. Trả về một bản sao đầu ra.

Không gọi hai lần cho cùng tick rồi tăng bộ đếm “đã thấy hai lần”. Nếu tick bị nhảy từ 1 sang 5, bản mẫu báo lỗi thay vì giả định có bốn quan sát âm tính. Adapter trong engine phải gọi đều mỗi tick, hoặc có thiết kế riêng cho độ trễ lấy mẫu.

Scene mới có thể bắt đầu tick 0. **Bên sở hữu scene phải lọc callback cũ**; lớp này xem một tên scene khác là yêu cầu reset được bên gọi cho phép. Nó không tự biết thông điệp scene cũ nào đến muộn.

### 3.3 Hai loại tính đầy đủ

Mảng objects là danh sách đầy đủ các giỏ thuộc hợp đồng xét của snapshot, tối đa 32 phần tử. Trong ví dụ nhỏ, adapter có thể cung cấp tất cả giỏ của phòng. Hệ thống loại bỏ track không còn trong danh sách.

Mảng events không phải trạng thái đầy đủ: đó là các thông báo rời rạc có thể bị gửi lại. Không có sự kiện ở tick sau không có nghĩa tiếng trước bị “rút lại”.

Nếu dùng truy vấn không gian có giới hạn số kết quả, phải biết danh sách object có bị cắt không. Danh sách thiếu do hết ngân sách không thể được diễn giải như bằng chứng rằng mọi giỏ bị bỏ sót đã biến mất.

## 4. Khoảng cách và góc nhìn: lọc rẻ trước, hỏi khó sau

### 4.1 Bình phương khoảng cách

Gọi vị trí trợ lý là \(p\), điểm mẫu của giỏ là \(q\), độ lệch \(d=q-p\). Khi bán kính là \(R\):

\[
d_x^2+d_y^2 \le R^2.
\]

Chỉ để biết nằm trong bán kính hay không, không cần căn bậc hai. Với R = 6:

- (6, 0) nằm đúng biên, được xét tiếp.
- (6.01, 0) ngoài bán kính.
- (3, 3) có bình phương khoảng cách 18, nằm trong bán kính.
- (-1, 0) gần nhưng có thể ở phía sau.

So sánh distanceSquared với radius là sai đơn vị: vế trái là GU², vế phải là GU. Tên biến radiusSquared thường ngăn lỗi này tốt hơn một dòng comment.

Các phương thức độ dài bình phương và tích vô hướng được mô tả trong [Godot Vector2](https://docs.godotengine.org/en/stable/classes/class_vector2.html). Công thức và giới hạn số của bài là mô hình riêng, không phải cam kết hành vi số học giữa mọi engine.

### 4.2 Nửa góc và hướng đã chuẩn hóa

Góc nhìn toàn phần 90° tương ứng **nửa góc 45°** hai bên hướng phía trước.

Với vector hướng đơn vị \(f\), giỏ đủ điều kiện góc nếu:

\[
f\cdot d \ge \cos(45^\circ)\,\|d\|.
\]

Bản mẫu chuẩn hóa hướng bằng độ dài mỗi lần kiểm tra. Do đó (1, 0) và (10, 0) cho cùng miền nhìn. Hướng (0, 0) là dữ liệu không hợp lệ, bị từ chối trước khi sửa state.

Không bình phương hai vế rồi bỏ qua dấu. Với nửa góc nhỏ hơn 90°, một điểm phía sau có tích vô hướng âm; bình phương có thể khiến nó bị nhận nhầm là phía trước.

Trường hợp d = (0, 0) không có hướng tương đối. Bài chọn chính sách: bỏ qua phép góc khi hai điểm trùng nhau, nhưng vẫn kiểm tra vật cản và enabled. Đây là quyết định game, không phải quy luật bắt buộc cho mọi NPC.

### 4.3 Sai số không phải bán kính phụ

Ví dụ thêm dung sai EPS = 1e-10 cho so sánh sát biên góc. Dữ liệu được giới hạn trong miền tọa độ nhỏ, hướng và bán kính hữu hạn. Dung sai giúp phép tính như (3, 3) không đổi kết quả vì làm tròn cực nhỏ.

Không dùng epsilon lớn để che lỗi transform hay sai đơn vị. Hãy dịch điểm một khoảng có nghĩa trong game, kiểm tra nó đã nằm chắc một bên biên, rồi đo hiện tượng rung trên engine thật. Muốn ổn định tín hiệu, ưu tiên chính sách thời gian rõ ràng thay vì nới hình học tùy tiện.

Phép kiểm tra bán kính trong mã không cộng dung sai. Điểm nằm đúng vòng tròn được chấp nhận là một phần hợp đồng, có kiểm thử khóa lại.

## 5. Che khuất: khoảng cách đúng chưa đủ

### 5.1 Kiểm tra đoạn, không phải đường thẳng vô hạn

Sau bán kính và góc, kiểm tra đoạn từ điểm quan sát tới điểm mẫu của giỏ. Chỉ vật cản trên **đoạn hữu hạn** mới liên quan:

\[
s(t)=p+t(q-p),\qquad t\in[0,1].
\]

Vật cản nằm phía sau giỏ không được chặn giỏ. Với API engine, kiểm tra tọa độ global/local, mặt nạ, lựa chọn xét Area. [Godot Ray-casting](https://docs.godotengine.org/en/stable/tutorials/physics/ray-casting.html) là nguồn đối chiếu cho adapter, không phải mã thay thế trực tiếp cho phép hình chữ nhật của bài.

### 5.2 Chia đoạn theo hai dải tọa độ

Với hình chữ nhật [minX, maxX] × [minY, maxY]:

- Tìm khoảng t mà x nằm trong dải ngang.
- Tìm khoảng t mà y nằm trong dải dọc.
- Giao hai khoảng với [0, 1].
- Giao không rỗng nghĩa là đoạn chạm hoặc đi qua hình.

Nếu dịch chuyển theo một trục bằng 0, đoạn song song dải đó. Khi điểm đầu ngoài dải, không có giao; khi trong, trục đó không thu hẹp khoảng t. Không chia cho 0 rồi hy vọng Infinity xử lý mọi ca.

Hình chữ nhật trong bài là **đóng**: chạm cạnh hoặc góc được tính chặn. Dung sai rất nhỏ khi so khoảng t làm phép giao bảo thủ ở sát tiếp xúc. Trong miền GU đã khóa, đây là chính sách rõ ràng; chưa phải bộ hình học bền vững cho mọi thang đo.

### 5.3 Điểm quan sát nằm trong vật cản

Nếu điểm quan sát ở trong giá kệ chặn nhìn, trả observer-in-wall. Cách này không đẩy đoạn ra ngoài rồi vô tình thấy các giỏ xung quanh.

Đừng lẫn với việc loại collider của chính trợ lý. Collider thân trợ lý có thể cần được loại trừ, nhưng loại nhầm toàn bộ nhóm môi trường sẽ tạo nhìn xuyên kệ. Các tham số exclude, collision_mask và kiểm tra điểm đầu bên trong hình cần cấu hình riêng. Xem [PhysicsRayQueryParameters2D](https://docs.godotengine.org/en/stable/classes/class_physicsrayqueryparameters2d.html).

### 5.4 Một giỏ không luôn là một điểm

Dùng tâm giỏ dễ kiểm thử nhưng giỏ lớn lộ một phần có thể vẫn bị báo khuất. Có thể chọn nhiều điểm mẫu cố định:

- Thấy ít nhất một điểm: dễ nhận biết hơn.
- Thấy đủ tỷ lệ điểm: phải ghi rõ mẫu và ngưỡng.
- Chỉ thấy điểm nhãn: hợp một số câu đố.

Nhiều điểm không chứng minh nhìn được mọi pixel. Đừng gọi tỷ lệ điểm nhìn thông là “phần trăm diện tích nhìn thấy” nếu mẫu không đại diện diện tích. Bài giữ một điểm để không giấu vấn đề lấy mẫu.

### 5.5 Chặn nhìn khác chặn di chuyển, khác chặn tiếng

Mỗi hình có hai cờ độc lập vision và sound:

- Giá kệ đặc có thể chặn cả hai.
- Tấm kính có thể không chặn nhìn nhưng chặn tín hiệu tiếng theo luật câu đố.
- Cột ảo có thể chặn đường đi mà cho tiếng đi qua.
- Vùng sự kiện không nhất thiết che khuất.

Đây là quy tắc thế giới ảo, không mô phỏng truyền âm hay vật liệu thật. Cũng không suy ra “nhìn thông thì đi được”. Bộ nhận biết và bộ tìm đường có câu hỏi, dữ liệu và đầu ra khác nhau.

## 6. “Nghe” là hợp đồng sự kiện, không phải đọc loa

### 6.1 Mẫu sự kiện

Một tiếng báo gồm:

- id: mã duy nhất trong scene.
- scene: ngữ cảnh phát.
- created: tick phát.
- expires: tick hết thời gian tiếp nhận.
- kind: basket hoặc water.
- p: vị trí công bố trong game.
- radius: bán kính tiếp nhận theo luật game.

Ví dụ water_ping phát ở tick 0, hết tiếp nhận tick 3, ở (0, 3), bán kính 4. Sự kiện được tiếp nhận trong [0, 3), không nhận ở tick 3.

Bán kính hiệu dụng là min(hearingRadius, event.radius). Trợ lý có giới hạn 5 GU nhưng tín hiệu chỉ 4 GU thì không thể nhận xa 5 GU. Bài không suy cự ly từ độ lớn tiếng.

### 6.2 Tách sự kiện game khỏi tiếng trình bày

Mô phỏng có thể phát cùng lúc game event, cue âm thanh và chú thích cho người chơi. Tắt âm lượng không được thay đổi khả năng nhận tín hiệu của trợ lý nếu luật game không quy định vậy. Không chờ thiết bị phát tiếng thành công mới tạo bằng chứng game.

Cue trang trí không nhất thiết tạo bằng chứng. Nếu tiếng máy bơm lặp cần cập nhật liên tục, phát sự kiện mới theo nhịp được quy định hoặc dùng mô hình trạng thái nguồn khác. Đừng gửi lại cùng id mỗi frame để giả làm tiếng mới.

### 6.3 Tiếp nhận một lần hay một vùng còn ngân vang?

Mã chọn chính sách:

- Lần đầu sự kiện còn sống được giao, kiểm tra khoảng cách và vật cản.
- Ghi dấu đã xử lý, dù có nghe được hay không.
- Gửi lại không tạo lần thử mới khi trợ lý đi gần hơn.

Đây là **thông báo một lần được giao**, không phải mặt sóng hay âm kéo dài. Sự kiện ở xa đã được kiểm tra tick 0 thì đi gần hơn tick 1 không tự nghe lại.

Muốn khác phải định nghĩa khác: xét vùng còn hiệu lực mọi tick, chỉ đánh dấu sau thành công, hoặc phát tín hiệu theo chu kỳ. Không đổi chính sách mà giữ nguyên kỳ vọng kiểm thử.

### 6.4 Che tiếng là phép lọc game

Phép audible kiểm tra bán kính và đoạn giữa hai điểm có cắt hình mang cờ sound không. Mô hình nhị phân: qua hoặc không.

Không có suy hao, phản xạ, nhiễu xạ, phân tích phổ, HRTF hay độ trễ thiết bị. Thêm tên gọi đó vào biến không biến mô hình thành âm học. Tiếng vòng theo hành lang ảo cần thiết kế khác, dữ liệu và kiểm thử khác.

### 6.5 Không biến tiếng thành danh tính bí mật

Sự kiện chỉ chứa loại và vị trí được phép công bố. Nó không chứa tham chiếu tới object ẩn để bộ nhớ âm thanh theo dõi vị trí mới.

Khóa h:water_ping là bằng chứng từ sự kiện, không phải “đã thấy trạm nước mã X”. Giỏ và tiếng ở gần nhau không tự hợp nhất thành một sự thật. Luật câu đố muốn liên kết phải quy định và kiểm tra mối liên kết đó.

## 7. Trí nhớ và độ ổn định mà không làm sai bằng chứng

### 7.1 Ba giá trị không được gộp

Với mỗi giỏ:

1. raw: phép nhìn hiện tại có thông không.
2. noticed: đã qua ngưỡng để bật tín hiệu chú ý ổn định.
3. memory: vị trí cũ còn thời hạn.

Cấu hình cần hai lần dương liên tiếp để bật noticed, hai lần âm liên tiếp để tắt. Một dương tick 0 rồi âm tick 1 không đủ bật. Đây là hysteresis thời gian, không tăng góc hay bán kính.

Khi raw vừa âm nhưng noticed còn bật một tick, không được nói giỏ đang chắc chắn nhìn thấy. Đó là khoảng giữ trạng thái để tín hiệu không giật. Tương tác chính xác cần bằng chứng hiện tại hoặc tự xác minh lại.

### 7.2 Vị trí chỉ chép ở nhánh dương

Khi thấy: chép vị trí, cập nhật thời điểm, tính hạn nhớ mới, tăng đếm dương và xóa đếm âm. Khi không thấy: giữ nguyên vị trí cũ, không làm mới thời điểm, xóa đếm dương và tăng đếm âm.

Trường known trong trace là dấu vết lịch sử cho lập trình viên, có thể tồn tại lâu hơn mục nhớ quyết định. **Không đưa trace, tracks hay known vào API bộ quyết định.** Sản phẩm nên trả riêng bằng chứng công khai và gửi trace sang công cụ debug có quyền thích hợp.

Mẫu không viết bộ lựa chọn việc làm. Muốn “chỉ nhặt giỏ sau khi chú ý ổn định”, lớp sau phải dùng tín hiệu ổn định kèm bằng chứng/kiểm tra hiện tại; không chỉ chọn bất kỳ mục nhớ nào rồi cho rằng đã áp ngưỡng hai tick.

### 7.3 Tuổi tiếng tính từ khi phát

Bộ nhớ tiếng hết hạn ở created + soundMemoryTicks, không phải tickReceived + soundMemoryTicks.

Phát lúc 0, nhận muộn lúc 2, nhớ 5 tick thì hết hạn lúc 5. Giao chậm không khiến bằng chứng trở nên mới. observed của tiếng là tick phát được công bố, không phải thời điểm âm thanh đến thiết bị.

Với thị giác, observed là tick snapshot. Hai kênh có quy ước nguồn thời điểm khác nhau được ghi rõ, không trộn thành độ trễ vật lý.

### 7.4 Giới hạn và chính sách loại bỏ

Giới hạn cả số giỏ, vật cản, sự kiện mỗi tick, dấu chống lặp, mục nhớ, độ dài tên và miền số.

Mẫu giữ tối đa 8 mục nhớ, xếp:

1. Mới hơn trước.
2. Cùng thời điểm: thị giác trước tiếng.
3. Vẫn bằng: khóa chuỗi theo thứ tự xác định.

Đây là chính sách tái lập, không phải ưu tiên bắt buộc mọi game. Nếu trạm nước quan trọng hơn giỏ, thêm trọng số nhiệm vụ nhưng ghi rõ thứ tự so sánh và kiểm thử ca hòa.

Map chống lặp tối đa 32. Hết chỗ thì sự kiện mới bị từ chối ở lần này, tăng dropped, không nới map. Nếu adapter gửi lại trong hạn sống, sự kiện bị từ chối có thể thử lại. Cần theo dõi dropped, không giả vờ mọi tiếng đều được xử lý.

Bộ nhớ hữu hạn không chống lặp vô hạn. Nhà phát sự kiện phải không tái sử dụng id trong cùng scene. Sau khi dấu vết đã dọn, lớp này không biết một id bị dùng lại nếu dữ liệu mới đã đổi.

## 8. Sản phẩm mẫu: giỏ cà rốt và tiếng báo nước

### 8.1 Dữ kiện

Trợ lý đứng (0, 0), nhìn (1, 0):

- Bán kính nhìn 6 GU, góc toàn phần 90°.
- carrots@1 ở (4, 0) tại tick 0 và 1.
- beans@1 ở (0, 4), ngoài góc.
- Tick 0 phát water_ping tại (0, 3), bán kính 4, sống tới trước tick 3.
- Từ tick 2 cà rốt chuyển đến (5, 0).
- Đồng thời có kệ [2, 3] × [-1, 1], chặn nhìn và tiếng.
- Tick 4 và 5 danh sách giỏ trống.
- Nhớ thị giác 4 tick, nhớ tiếng 5 tick.
- Bật/tắt chú ý cần hai lần dương/âm liên tiếp.

**Đầu ra cần nộp:** bảng theo tick chứa giỏ qua phép nhìn, thông báo chú ý, tiếng mới và mỗi mục nhớ kèm tuổi. Chứng minh vị trí nhớ tick 2 vẫn (4, 0), không phải vị trí mới (5, 0).

### 8.2 Dự đoán trước khi chạy

| Tick | Nhìn hiện tại | Thông báo | Tiếng mới | Điểm cần chú ý |
|---|---|---|---|---|
| 0 | Cà rốt | Chưa bật chú ý | 1 | Có thoáng thấy và tiếng riêng |
| 1 | Cà rốt | noticed | 0 | Nhớ thị giác tới trước tick 5 |
| 2 | Không | Chưa lost | 0 | Bị che; giữ tọa độ cũ |
| 3 | Không | lost | 0 | Chưa xóa vị trí nhớ |
| 4 | Không | Không | 0 | Xóa track; nhớ còn đúng hạn |
| 5 | Không | Không | 0 | Cả hai mục nhớ hết hạn |

Tick 0 giỏ đậu gần 4 GU nhưng ngoài hướng nhìn, còn tiếng nước phía dưới vẫn được nhận. Hai kênh có điều kiện khác nhau chứ không mâu thuẫn.

### 8.3 Vì sao chọn thiết kế này?

- **Snapshot trước, quyết định sau:** không ghép vị trí giỏ mới với kệ cũ.
- **Chép trong nhánh dương:** không rò vị trí đang khuất.
- **Nhớ và chú ý tách nhau:** ổn định tín hiệu không bắt buộc xóa bằng chứng cũ.
- **Tiếng mang ngữ nghĩa riêng:** tắt loa/thay clip không đổi luật.
- **Hạn tính từ nguồn thời gian:** giao muộn/gửi lại không kéo dài tuổi.
- **ID có thế hệ và scene:** giỏ mới không thừa hưởng chú ý giỏ cũ.

Ngoại lệ có đường xử lý: NaN, tick nhảy, hướng 0 bị từ chối; scene mới xóa state; điểm trong kệ không nhìn xuyên; ID sự kiện còn sống mà đổi nội dung bị từ chối trước khi sửa state.

## 9. Ví dụ chạy được: hình học và bộ nhớ

Chép toàn bộ khối dưới vào greenhouse-perception.cjs, chạy node greenhouse-perception.cjs. Tên file chỉ là gợi ý cho người học tự thực hành.

Khối gồm triển khai, kiểm thử và ca thực hành. Không có truy cập mạng, dữ liệu cá nhân, đầu vào camera/microphone, chuyển động thật hay điều khiển phần cứng.

Hợp đồng đầu vào:

- Tọa độ trong [-1000, 1000] GU, số hữu hạn.
- Tên 1–40 ký tự chữ, số, gạch dưới hoặc gạch ngang.
- Mỗi id giỏ xuất hiện tối đa một lần, kèm generation.
- Tick/thời hạn là số nguyên an toàn.
- Sự kiện sống tối đa 4 tick, loại basket/water.
- Mảng quá giới hạn làm **cả lần gọi bị từ chối**, không cắt âm thầm.
- Mọi vật cản/sự kiện được kiểm tra trước khi sửa state.

```mermaid
flowchart TD
    A["Snapshot nhà kính cùng tick"] --> B{"Dữ liệu và định danh hợp lệ?"}
    B -- "Không" --> X["Báo lỗi, giữ nguyên state"]
    B -- "Có" --> C["Chốt scene và dọn bằng chứng hết hạn"]
    C --> D["Giỏ: bán kính rồi góc"]
    D --> E{"Đoạn nhìn có bị che?"}
    E -- "Không" --> F["Bằng chứng mới, sao chép vị trí"]
    E -- "Có" --> G["Không làm mới vị trí cũ"]
    F --> H["Cập nhật chuỗi dương và tín hiệu chú ý"]
    G --> I["Cập nhật chuỗi âm, để TTL tiếp tục"]
    C --> J["Tiếng: scene, hạn sống và chống lặp"]
    J --> K["Kiểm tra bán kính và cờ chặn tiếng"]
    K --> L["Lưu bằng chứng tiếng theo tick phát"]
    H --> M["Xếp hạng và giới hạn bộ nhớ"]
    I --> M
    L --> M
    M --> N["Xuất bản sao bằng chứng; debug tách riêng"]
```

Không có bằng chứng mới không đồng nghĩa phải xóa mọi vị trí cũ ngay; nhưng cũng không được làm mới tuổi của chúng.

```javascript
"use strict";
const assert = require("node:assert/strict");
const cfg = Object.freeze({
  visionRadius: 6, halfAngleDeg: 45, acquireTicks: 2,
  loseTicks: 2, sightMemoryTicks: 4, soundMemoryTicks: 5,
  hearingRadius: 5, maxEventTicks: 4, maxObjects: 32,
  maxWalls: 32, maxEvents: 16, maxMemories: 8, maxSeen: 32
});
const EPS = 1e-10;
function valid(ok, message) {
  if (!ok) throw new Error(message);
}
function int(n) { return Number.isSafeInteger(n) && n >= 0; }
function name(s) { return typeof s === "string" && /^[A-Za-z0-9_-]{1,40}$/.test(s); }
function point(p) {
  return p && Number.isFinite(p.x) && Number.isFinite(p.y)
    && Math.abs(p.x) <= 1000 && Math.abs(p.y) <= 1000;
}
function pos(p) { return {x: p.x, y: p.y}; }
function distance2(a, b) {
  return (a.x-b.x)**2 + (a.y-b.y)**2;
}
function inBox(p, b) {
  return p.x >= b.minX && p.x <= b.maxX
    && p.y >= b.minY && p.y <= b.maxY;
}
// Closed segment versus a closed, nondegenerate axis-aligned rectangle.
function segmentBox(a, b, box) {
  let lo = 0, hi = 1;
  for (const [origin, delta, min, max] of [
    [a.x, b.x-a.x, box.minX, box.maxX],
    [a.y, b.y-a.y, box.minY, box.maxY]
  ]) {
    if (delta === 0) {
      if (origin < min || origin > max) return false;
    } else {
      let t0 = (min-origin)/delta, t1 = (max-origin)/delta;
      if (t0 > t1) [t0,t1] = [t1,t0];
      lo = Math.max(lo,t0); hi = Math.min(hi,t1);
      if (lo > hi + EPS) return false;
    }
  }
  return true;
}
function blocked(a, b, walls, flag) {
  return walls.some(w => w[flag] && segmentBox(a,b,w));
}
function sight(observer, object, walls) {
  if (walls.some(w => w.vision && inBox(observer.p,w))) {
    return {visible:false, reason:"observer-in-wall"};
  }
  if (!object.enabled) return {visible:false,reason:"disabled"};
  const dx = object.p.x-observer.p.x, dy = object.p.y-observer.p.y;
  const d2 = dx*dx+dy*dy;
  if (d2 > cfg.visionRadius**2) return {visible:false,reason:"range"};
  if (d2 !== 0) {
    const h = Math.hypot(observer.forward.x,observer.forward.y);
    const dot = (observer.forward.x*dx+observer.forward.y*dy)/h;
    const threshold = Math.cos(cfg.halfAngleDeg*Math.PI/180)*Math.sqrt(d2);
    if (dot + EPS < threshold) return {visible:false,reason:"angle"};
  }
  if (blocked(observer.p,object.p,walls,"vision")) {
    return {visible:false,reason:"occluded"};
  }
  return {visible:true,reason:"clear"};
}
function audible(observer, e, walls) {
  const r = Math.min(cfg.hearingRadius,e.radius);
  return distance2(observer.p,e.p) <= r*r
    && !blocked(observer.p,e.p,walls,"sound");
}
function fingerprint(e) {
  return JSON.stringify([e.scene,e.id,e.created,e.expires,
    e.kind,e.p.x,e.p.y,e.radius]);
}
function lex(a,b) { return a < b ? -1 : a > b ? 1 : 0; }
function validateFrame(s) {
  valid(s && name(s.scene) && int(s.tick),"invalid scene/tick");
  valid(s.observer && point(s.observer.p) && point(s.observer.forward),
    "invalid observer");
  valid(Math.hypot(s.observer.forward.x,s.observer.forward.y)>0,
    "zero forward");
  valid(Array.isArray(s.objects) && s.objects.length <= cfg.maxObjects,
    "object bound");
  valid(Array.isArray(s.walls) && s.walls.length <= cfg.maxWalls,"wall bound");
  valid(Array.isArray(s.events) && s.events.length <= cfg.maxEvents,"event bound");
  const ids = new Set();
  for (const o of s.objects) {
    valid(o && name(o.id) && int(o.generation) && point(o.p)
      && typeof o.enabled==="boolean","invalid object");
    const key = o.id+"@"+o.generation;
    valid(!ids.has(o.id),"duplicate object identity"); ids.add(o.id);
  }
  const wallIds = new Set();
  for (const w of s.walls) {
    valid(w && name(w.id) && !wallIds.has(w.id),"duplicate/invalid wall");
    wallIds.add(w.id);
    valid([w.minX,w.minY,w.maxX,w.maxY].every(Number.isFinite)
      && [w.minX,w.minY,w.maxX,w.maxY].every(n=>Math.abs(n)<=1000)
      && w.minX<w.maxX && w.minY<w.maxY
      && typeof w.vision==="boolean" && typeof w.sound==="boolean",
      "invalid wall geometry/mask");
  }
  const eventIds = new Map();
  for (const e of s.events) {
    valid(e && name(e.id) && name(e.scene) && int(e.created) && int(e.expires)
      && e.created<e.expires && e.expires-e.created<=cfg.maxEventTicks
      && Number.isSafeInteger(e.created+cfg.soundMemoryTicks)
      && point(e.p) && Number.isFinite(e.radius)
      && e.radius>=0 && e.radius<=1000
      && ["basket","water"].includes(e.kind),"invalid event");
    const fp = fingerprint(e), k = e.scene+":"+e.id;
    valid(!eventIds.has(k) || eventIds.get(k)===fp,"conflicting event duplicate");
    eventIds.set(k,fp);
  }
  valid(Number.isSafeInteger(s.tick+cfg.sightMemoryTicks),"tick overflow");
}
class GreenhousePerception {
  constructor() {
    this.scene=null; this.lastTick=null;
    this.tracks=new Map(); this.memories=new Map(); this.seen=new Map();
  }
  dump() {
    return JSON.stringify({
      scene:this.scene,lastTick:this.lastTick,
      tracks:[...this.tracks],memories:[...this.memories],seen:[...this.seen]
    });
  }
  step(s) {
    validateFrame(s);
    const sameScene = s.scene===this.scene;
    valid(!sameScene || s.tick===this.lastTick+1,"expected consecutive tick");
    // Verify immutable live event IDs before touching any state.
    if (sameScene) {
      for (const e of s.events) {
        const old=this.seen.get(e.id);
        if (e.scene===s.scene && old && s.tick<old.until) {
          valid(old.fp===fingerprint(e),"live event identity changed");
        }
      }
    }
    if (!sameScene) {
      this.scene=s.scene; this.tracks.clear(); this.memories.clear();
      this.seen.clear(); this.lastTick=null;
    }
    this.lastTick=s.tick;
    const tick=s.tick;
    for (const [k,v] of this.memories) if (tick>=v.expires) this.memories.delete(k);
    for (const [k,v] of this.seen) if (tick>=v.until) this.seen.delete(k);
    const present=new Set(), trace=[], notices=[];
    const objects=[...s.objects].sort((a,b)=>lex(a.id+"@"+a.generation,b.id+"@"+b.generation));
    for (const o of objects) {
      const k=o.id+"@"+o.generation; present.add(k);
      const t=this.tracks.get(k) ?? {on:false,yes:0,no:0,last:null};
      const raw=sight(s.observer,o,s.walls);
      if (raw.visible) {
        t.yes=Math.min(cfg.acquireTicks,t.yes+1); t.no=0;
        t.last=pos(o.p); // Only fresh positive evidence copies position.
        if (!t.on && t.yes===cfg.acquireTicks) {
          t.on=true; notices.push("noticed:"+k);
        }
        this.memories.set("v:"+k,{
          key:"v:"+k,channel:"sight",p:pos(o.p),
          observed:tick,expires:tick+cfg.sightMemoryTicks
        });
      } else {
        t.yes=0; t.no=Math.min(cfg.loseTicks,t.no+1);
        if (t.on && t.no===cfg.loseTicks) {
          t.on=false; notices.push("lost:"+k);
        }
      }
      this.tracks.set(k,t);
      trace.push({key:k,raw:raw.visible,reason:raw.reason,
        noticed:t.on,known:t.last ? pos(t.last) : null});
    }
    // Missing from this COMPLETE observation list is not a fresh position.
    for (const [k,t] of this.tracks) if (!present.has(k)) {
      if (t.on) notices.push("removed:"+k);
      this.tracks.delete(k);
      // A location memory may remain until its original TTL, without ID validity.
    }
    const events=[...s.events].sort((a,b)=>a.created-b.created||lex(a.id,b.id));
    const packetSeen=new Set();
    let heard=0, dropped=0;
    for (const e of events) {
      if (e.scene!==s.scene || packetSeen.has(e.id)) continue;
      packetSeen.add(e.id);
      if (e.created>tick || tick>=e.expires
        || tick>=e.created+cfg.soundMemoryTicks) continue;
      const previous=this.seen.get(e.id);
      if (previous) continue;
      // Bounded admission; a refused event may retry while still live.
      if (this.seen.size===cfg.maxSeen) { dropped++; continue; }
      this.seen.set(e.id,{
        fp:fingerprint(e),until:Math.max(e.expires,e.created+cfg.soundMemoryTicks)
      });
      // Event is tested exactly once, audible or not, at first live delivery.
      if (!audible(s.observer,e,s.walls)) continue;
      heard++;
      this.memories.set("h:"+e.id,{
        key:"h:"+e.id,channel:"sound",kind:e.kind,p:pos(e.p),
        observed:e.created,expires:e.created+cfg.soundMemoryTicks
      });
    }
    const ranked=[...this.memories.values()].sort((a,b)=>
      b.observed-a.observed
      || (a.channel==="sight"?0:1)-(b.channel==="sight"?0:1)
      || lex(a.key,b.key));
    for (const m of ranked.slice(cfg.maxMemories)) this.memories.delete(m.key);
    const memory=[...this.memories.values()].sort((a,b)=>lex(a.key,b.key));
    return JSON.parse(JSON.stringify({tick,trace,notices,heard,dropped,memory}));
  }
}
const observer={p:{x:0,y:0},forward:{x:1,y:0}};
const basket=(id,x,y,generation=1)=>({id,generation,p:{x,y},enabled:true});
const wall={id:"shelf",minX:2,minY:-1,maxX:3,maxY:1,vision:true,sound:true};
const event=(id,created=0,p={x:0,y:3})=>({
  id,scene:"garden",created,expires:created+3,kind:"water",p,radius:4
});
const frame=(tick,objects=[],walls=[],events=[],scene="garden")=>
  ({scene,tick,observer,objects,walls,events});
let checks=0;
function ok(b) { checks++; assert.ok(b); }
function eq(a,b) { checks++; assert.deepEqual(a,b); }
function throws(f) { checks++; assert.throws(f); }
function tests() {
  eq(sight(observer,basket("a",6,0),[]).visible,true);
  eq(sight(observer,basket("a",6.01,0),[]).reason,"range");
  eq(sight(observer,basket("a",3,3),[]).visible,true);
  eq(sight(observer,basket("a",3,3.01),[]).reason,"angle");
  eq(sight(observer,basket("a",-1,0),[]).reason,"angle");
  eq(sight(observer,basket("a",0,0),[]).visible,true);
  eq(sight(observer,basket("a",4,0),[wall]).reason,"occluded");
  eq(sight(observer,basket("a",4,0),[{...wall,vision:false}]).visible,true);
  eq(sight(observer,basket("a",1,0),[{...wall,minX:0}]).reason,"observer-in-wall");
  ok(segmentBox({x:0,y:1},{x:4,y:1},wall)); // Grazing blocks.
  ok(!segmentBox({x:0,y:1.1},{x:4,y:1.1},wall));
  ok(segmentBox({x:2.5,y:0},{x:2.5,y:0},wall));
  ok(!segmentBox({x:0,y:0},{x:0,y:0},wall));
  for(let x=-10;x<=10;x++) for(let y=-10;y<=10;y++) {
    const a={x:x/2,y:y/2}, b={x:4-x/3,y:2-y/4};
    eq(segmentBox(a,b,wall),segmentBox(b,a,wall));
    const shift={...wall,minX:wall.minX+7,maxX:wall.maxX+7,
      minY:wall.minY-5,maxY:wall.maxY-5};
    eq(segmentBox(a,b,wall),segmentBox({x:a.x+7,y:a.y-5},
      {x:b.x+7,y:b.y-5},shift));
  }
  const p=new GreenhousePerception();
  eq(p.step(frame(0,[basket("a",4,0)])).notices,[]);
  eq(p.step(frame(1,[basket("a",4,0)])).notices,["noticed:a@1"]);
  const lost1=p.step(frame(2,[basket("a",5,0)],[wall]));
  eq(lost1.trace[0].raw,false); eq(lost1.trace[0].noticed,true);
  eq(lost1.trace[0].known,{x:4,y:0});
  eq(lost1.memory[0].observed,1);
  eq(p.step(frame(3,[basket("a",5,0)],[wall])).notices,["lost:a@1"]);
  eq(p.step(frame(4)).memory.length,1);
  eq(p.step(frame(5)).memory.length,0);
  const h=new GreenhousePerception(), e=event("ping");
  eq(h.step(frame(0,[],[],[e,e])).heard,1);
  eq(h.step(frame(1,[],[],[e])).heard,0);
  eq(h.step(frame(2,[],[],[e])).memory[0].expires,5);
  h.step(frame(3)); h.step(frame(4));
  eq(h.step(frame(5)).memory.length,0);
  const delayed=new GreenhousePerception();
  eq(delayed.step(frame(2,[],[],[e])).memory[0].observed,0);
  const future=new GreenhousePerception();
  eq(future.step(frame(0,[],[],[event("later",1)])).heard,0);
  eq(future.step(frame(1,[],[],[event("later",1)])).heard,1);
  const once=new GreenhousePerception();
  const far=event("far",0,{x:50,y:0});
  eq(once.step(frame(0,[],[],[far])).heard,0);
  eq(once.step({...frame(1,[],[],[far]),observer:{...observer,p:{x:49,y:0}}}).heard,0);
  const occluded=new GreenhousePerception(), across=event("x",0,{x:4,y:0});
  eq(occluded.step(frame(0,[],[wall],[across])).heard,0);
  const transparent=new GreenhousePerception();
  eq(transparent.step(frame(0,[],[{...wall,sound:false}],[across])).heard,1);
  const atomic=new GreenhousePerception();
  atomic.step(frame(0,[],[],[e]));
  const before=atomic.dump();
  throws(()=>atomic.step(frame(1,[],[],[{...e,p:{x:1,y:3}}])));
  eq(atomic.dump(),before);
  throws(()=>atomic.step(frame(1,[{...basket("a",0,0),p:{x:NaN,y:0}}])));
  eq(atomic.dump(),before);
  throws(()=>atomic.step(frame(1,[],[],[e,{...e,radius:2}])));
  eq(atomic.dump(),before);
  throws(()=>atomic.step(frame(3)));
  eq(atomic.dump(),before);
  const snapshot=atomic.step(frame(1));
  if(snapshot.memory.length) snapshot.memory[0].p.x=999;
  ok(!atomic.dump().includes('"x":999'));
  const gen=new GreenhousePerception();
  gen.step(frame(0,[basket("a",4,0)]));
  gen.step(frame(1,[basket("a",4,0)]));
  const gen2=gen.step(frame(2,[basket("a",4,0,2)]));
  eq(gen2.trace[0].noticed,false); ok(gen2.notices.includes("removed:a@1"));
  eq(gen.step(frame(0,[],[],[],"next")).memory,[]);
  const bound=new GreenhousePerception();
  for(let tick=0;tick<200;tick++) {
    const es=Array.from({length:16},(_,i)=>event("e"+tick+"_"+i,tick,{x:0,y:1}));
    const out=bound.step(frame(tick,[],[],es));
    ok(out.memory.length<=cfg.maxMemories);
    ok(bound.seen.size<=cfg.maxSeen);
    ok(bound.tracks.size<=cfg.maxObjects);
  }
  const orderA=new GreenhousePerception(), orderB=new GreenhousePerception();
  const es=[event("z"),event("a")], os=[basket("z",4,0),basket("a",3,0)];
  eq(orderA.step(frame(0,os,[],es)),orderB.step(frame(0,[...os].reverse(),[],[...es].reverse())));
  const noDir=new GreenhousePerception();
  throws(()=>noDir.step({...frame(0),observer:{...observer,forward:{x:0,y:0}}}));
}
tests();
const demo=new GreenhousePerception();
const outputs=[
  demo.step(frame(0,[basket("carrots",4,0),basket("beans",0,4)],[],[event("water_ping")])),
  demo.step(frame(1,[basket("carrots",4,0),basket("beans",0,4)])),
  demo.step(frame(2,[basket("carrots",5,0),basket("beans",0,4)],[wall])),
  demo.step(frame(3,[basket("carrots",5,0),basket("beans",0,4)],[wall])),
  demo.step(frame(4,[],[wall])),
  demo.step(frame(5,[],[wall]))
].map(o=>({tick:o.tick,
  seen:o.trace.filter(v=>v.raw).map(v=>v.key),
  notices:o.notices,heard:o.heard,
  memory:o.memory.map(m=>m.key+"@"+m.observed+".."+m.expires)}));
console.log(JSON.stringify({checks,outputs},null,2));
```

## 10. Đọc kết quả và giải thích thứ tự xử lý

Nếu chạy nguyên khối mã, trường checks là 1529. Đó là số lời gọi xác nhận do bộ đếm của bài ghi nhận, không phải số cảnh engine hay số kết quả đo hiệu năng. Một assertion thất bại sẽ dừng chương trình.

Mảng outputs có sáu phần tử. Có thể rút gọn thành:

| Tick | seen | notices | heard | memory |
|---|---|---|---|---|
| 0 | carrots@1 | Rỗng | 1 | h:water_ping@0..5; v:carrots@1@0..4 |
| 1 | carrots@1 | noticed:carrots@1 | 0 | h:water_ping@0..5; v:carrots@1@1..5 |
| 2 | Rỗng | Rỗng | 0 | Hai mục như tick 1 |
| 3 | Rỗng | lost:carrots@1 | 0 | Hai mục như tick 1 |
| 4 | Rỗng | Rỗng | 0 | Hai mục như tick 1 |
| 5 | Rỗng | Rỗng | 0 | Rỗng |

Chuỗi v:carrots@1@1..5 gồm khóa v:carrots@1, thời điểm quan sát 1 và hạn 5. Dấu @ thứ hai chỉ phục vụ in báo cáo, không phải định dạng nên phân tích ngược trong sản phẩm.

### 10.1 Các kiểm thử đang bảo vệ điều gì?

- Điểm đúng bán kính, đúng biên góc, ở sau lưng và trùng điểm quan sát.
- Kệ chặn nhìn, cờ thị giác tắt và điểm quan sát nằm trong kệ.
- Đoạn song song, tiếp xúc cạnh và đoạn dài 0.
- Đảo hai đầu đoạn và tịnh tiến đồng thời cả đoạn lẫn kệ vẫn giữ kết quả.
- Hai lần quan sát dương/âm liên tiếp.
- Vị trí nhớ không bị thay bởi vị trí mới sau kệ.
- Hết hạn đúng tick, không kéo dài vì sự kiện bị gửi lại.
- Nhận tiếng muộn vẫn giữ tick phát làm tuổi bằng chứng.
- Sự kiện tương lai được bỏ qua, có thể nhận ở tick nó bắt đầu sống.
- Một tiếng đã xét khi ở xa không được xét lại sau khi trợ lý đi gần.
- Chặn tiếng độc lập với chặn nhìn.
- Dữ liệu sai hoặc xung đột ID không để lại state dở dang.
- Đầu ra bị người dùng sửa không đổi bộ nhớ nội bộ.
- Thay thế hệ giỏ không kế thừa noticed.
- Chuyển scene xóa bộ nhớ.
- Chạy 200 tick vẫn giữ giới hạn map và bộ nhớ.
- Đảo thứ tự giỏ/sự kiện không đổi đầu ra.

Các kiểm thử hình học theo lưới tạo nhiều ca nhưng không chứng minh thuật toán đúng với mọi số thực. Đặc biệt không suy ra tính chính xác tuyệt đối ở quy mô tọa độ lớn hơn miền quy định.

### 10.2 Đầu ra nào được dùng để ra quyết định?

Trong bản minh họa, trace cố ý chứa cả các giỏ bị loại và lý do để người học debug. Nó không phải API hành vi. Không cho lớp chọn việc đọc reason, known hoặc danh sách hidden object từ trace.

Một adapter sản phẩm nên xuất riêng:

- Bằng chứng đang có hiệu lực, đã lọc theo quyền thông tin của game.
- Sự kiện noticed/lost cần thiết cho máy trạng thái.
- Mục nhớ còn hạn, được đánh dấu là cũ.
- Số liệu debug tới bảng phát triển riêng.

Khi một giỏ bị dọn, mục nhớ vị trí có thể còn đến TTL. Nó chỉ còn là “vị trí từng có giỏ”, không bảo đảm danh tính đó còn dùng được. Hệ thực thi cần kiểm tra identity/generation và khả dụng hiện tại trước khi nhặt.

Trong JavaScript ví dụ, các Map là thuộc tính công khai để kiểm thử ngắn gọn. Một sản phẩm có thể đóng gói state kín hơn. Đóng gói không tự sửa rò thông tin nếu bạn vẫn xuất vị trí bí mật ở đầu ra.

### 10.3 Chú ý tới tính nguyên tử

validateFrame kiểm tra dữ liệu toàn bộ lô. Sau đó step kiểm tra tick và mọi fingerprint sự kiện còn lưu. Chỉ khi các bước này qua, chương trình mới bắt đầu xóa hoặc thêm state.

Nhờ vậy, một sự kiện thứ hai hỏng không để sự kiện thứ nhất được xử lý nửa chừng. “Nguyên tử” ở đây là **từ chối đầu vào hợp lệ/không hợp lệ trước pha sửa state trong hàm đồng bộ**, không phải giao dịch đĩa bền vững hay bảo đảm trước lỗi hết bộ nhớ của runtime.

Các callback engine hoặc truy vấn có thể thất bại giữa chừng cần được gom thành snapshot trước. Không nhét một lời gọi vật lý có side effect vào giữa vòng sửa Map rồi tiếp tục tuyên bố cùng tính nguyên tử.

## 11. Đưa vào engine mà không đổi ngầm hợp đồng

### 11.1 Adapter tạo snapshot

Một cách tổ chức hợp lý:

1. Bên điều phối chốt scene token và tick.
2. Thu thập điểm quan sát, hướng, điểm mẫu các giỏ và trạng thái kệ.
3. Chuẩn hóa mọi transform về cùng tọa độ thế giới.
4. Lấy các sự kiện ngữ nghĩa đã chốt của tick.
5. Hoàn tất truy vấn che khuất ở thời điểm engine cho phép.
6. Chạy lớp bằng chứng/bộ nhớ.
7. Giao đầu ra giới hạn cho lớp hành vi.
8. Dùng bản sao trace để vẽ debug.

Điều quan trọng là ranh giới snapshot, không phải tên callback cố định cho mọi engine. Với Godot, xử lý physics và xử lý theo khung hình có nhịp khác nhau. Đối chiếu [Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html) khi đặt tác vụ truy vấn vật lý.

Bài dùng một tick trừu tượng và hình chữ nhật thuần. Nó chưa thực thi callback Godot, chưa đo thứ tự cập nhật scene/physics trên dự án của bạn.

### 11.2 Thay AABB bằng truy vấn của engine

Trong Godot, PhysicsDirectSpaceState2D cung cấp các truy vấn điểm, đoạn và hình. Có thể dùng truy vấn rộng để lấy ứng viên, rồi ray query để hỏi che khuất. Hãy đối chiếu kiểu kết quả và giới hạn max_results ở [PhysicsDirectSpaceState2D](https://docs.godotengine.org/en/stable/classes/class_physicsdirectspacestate2d.html).

Có hai hợp đồng hợp lệ thường gặp:

- Truy vấn chỉ lớp vật cản nhìn: không có kết quả nghĩa là không có blocker trên đoạn.
- Truy vấn cả giỏ và blocker: phải giải thích vật thể đầu tiên thuộc về ai, và bỏ qua đúng các collider không liên quan.

Không trộn cách diễn giải. “Ray không chạm giỏ” trong truy vấn chỉ lớp kệ không có nghĩa giỏ bị che. Tương tự, kết quả không rỗng không phải lúc nào cũng là blocker nếu truy vấn gồm cả collider giỏ.

Nếu giỏ có nhiều collider con, ánh xạ kết quả về entity/generation, đừng coi mỗi collider là một giỏ độc lập. Bài không triển khai adapter engine vì hình học, layer và lifecycle tùy scene cụ thể.

### 11.3 Broad phase không phải kết luận nhìn thấy

Một Area2D có thể giúp duy trì danh sách giỏ ở vùng gần. Tài liệu [Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html) mô tả cơ chế overlap và các tín hiệu vào/ra.

Overlap chỉ là danh sách ứng viên theo hình và layer:

- Không thay phép góc.
- Không chứng minh đoạn nhìn thông.
- Không tự chọn điểm mẫu.
- Không bảo đảm danh sách vừa cập nhật theo cùng thời điểm với transform bạn đang đọc.
- Không biến thiếu callback thoát vùng thành bằng chứng object còn sống.

Đối chiếu thời điểm cập nhật của API và có cơ chế dọn khi object/scene bị hủy. Với nhóm scene rất nhỏ, quét một danh sách rõ ràng có thể dễ kiểm tra hơn việc dựng cache callback sớm.

### 11.4 Tách lịch sử bằng chứng khỏi node sống

Một mục nhớ nên giữ các số tọa độ và định danh giá trị. Không giữ node để đọc position về sau. Khi bản đồ đổi, một vị trí cũ có thể không còn đi tới được; lớp điều hướng nhận vị trí đó phải trả về thất bại rõ ràng.

Nếu muốn theo dõi giỏ nhiều thế hệ, bộ sinh entity phải quản lý generation. Đừng lấy chỉ số mảng làm ID: xóa một giỏ có thể khiến chỉ số của giỏ khác đổi và kế thừa sai state.

Callback nhận kết quả truy vấn bất đồng bộ phải mang scene/tick hoặc revision đủ để bên sở hữu từ chối kết quả cũ. Bản mẫu đồng bộ không thực hiện hàng đợi bất đồng bộ, nên không tự giải quyết vấn đề đó.

### 11.5 Debug đúng đối tượng người xem

Trong bảng debug nhà phát triển, vẽ:

- Vòng bán kính và hai cạnh góc nhìn.
- Điểm mẫu của giỏ.
- Đoạn thông hay bị chặn.
- Hộp vật cản cùng cờ vision/sound.
- Dấu chấm vị trí nhớ có nhãn tick và kênh.
- Bộ đếm dương/âm và số dropped.

Với người chơi, chỉ cung cấp thông tin giúp hiểu luật câu đố: trợ lý đang chú ý tới giỏ, vừa nhận tiếng báo nước, hoặc đang đi tới vị trí cũ. Không bật mặc định toàn bộ thông tin nội bộ vì nó có thể tiết lộ vật thể game cố ý chưa công bố.

Để người chơi không phụ thuộc tiếng thật, biểu diễn tiếng quan trọng bằng chú thích/biểu tượng theo thiết kế. Những biểu diễn đó vẫn không thay thế việc kiểm tra tính dễ hiểu với người dùng thật. Bài chưa thực hiện thử nghiệm truy cập hay chứng nhận tuân thủ nền tảng.

## 12. Ngân sách, nhịp quét và giới hạn suy luận

### 12.1 Ước lượng công việc, không bịa benchmark

Với N giỏ, W vật cản và E tiếng mỗi tick:

- Lọc giỏ và xét từng vật cản có chi phí cỡ O(NW) trong bản thuần.
- Xử lý tiếng có phần hình học cỡ O(EW).
- Sắp mục nhớ có chi phí O(M log M), M được giới hạn.
- Sắp dữ liệu đầu vào tạo thứ tự xác định nhưng có thêm cấp phát.

Đây là ước lượng thao tác theo kích thước dữ liệu, không phải thời gian CPU đo được. Không chuyển 1529 kiểm thử thành con số FPS.

Có thể tối ưu theo thứ tự: đo trên scene đại diện; giảm số ứng viên bằng phân vùng; lọc bán kính/góc trước; chỉ hỏi che khuất với phần còn lại; dùng lại cấu trúc truy vấn nếu API cho phép; đo lại cả phân phối thời gian chứ không chỉ trung bình.

### 12.2 Giảm tần suất không được làm sai nghĩa

Nếu bạn chỉ quét nhìn mỗi ba tick, không được coi một lần quét dương là ba lần dương liên tiếp. Các lựa chọn:

- Định nghĩa ngưỡng theo số lần quét thực sự.
- Dùng thời gian tích lũy nhưng chỉ khi chính sách cho phép giữ bằng chứng giữa lần quét.
- Thêm trạng thái “chưa quan sát lại”, khác “đã kiểm tra nhưng không thấy”.

Bản mẫu bắt buộc gọi liên tiếp và thực sự xét mỗi tick, nên không hỗ trợ chế độ bỏ quét. Đừng bọc nó bằng cách đưa objects trống ở tick nghỉ: danh sách trống được hiểu là không còn giỏ trong snapshot xét, không phải nghỉ quét.

Nếu dự án chia ngân sách giữa nhiều trợ lý, mỗi trợ lý cần biết tick bằng chứng của chính nó. Vị trí nhớ phải có tuổi thật; không lấy tick render hiện tại để làm mới một kết quả truy vấn cũ.

### 12.3 Tái lập không đồng nghĩa giống mọi máy

Mã sắp thứ tự bằng so sánh chuỗi trực tiếp và chốt quy tắc hòa. Các kiểm thử dựa trên số hữu hạn nhỏ, không dùng ngẫu nhiên hay đồng hồ thật.

Điều đó hỗ trợ tái lập trong mô hình đã khóa. Nó chưa chứng minh physics engine, số thực, đa luồng hay thứ tự callback trên mọi nền tảng sẽ giống hệt. Game cần replay/network đồng nhất phải có thiết kế riêng cho snapshot, số học và giao thức sự kiện.

### 12.4 Những điều bài chưa làm

- Không mô phỏng tầm nhìn theo pixel, độ sáng hay vật liệu quang học.
- Không nhận dạng hình ảnh hay tiếng thật.
- Không mô phỏng truyền âm hoặc đo độ trễ thiết bị.
- Không giải bài tìm đường hay tránh va chạm.
- Không chọn nhiệm vụ, lập kế hoạch hoặc thực hiện tương tác.
- Không truy cập nguồn cảm biến hay điều khiển hệ thống ngoài game.
- Không chạy engine, render Mermaid hoặc kiểm thử hình ảnh.

Các giới hạn này giúp đọc đúng giá trị của phần đã kiểm thử, không làm bản mẫu kém hữu ích. Một phép thử nhỏ, rõ hợp đồng tốt hơn một tên tính năng rộng nhưng không chứng minh được.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa và thử lại |
|---|---|---|
| Giỏ gần nhưng ở sau vẫn được thấy | Bình phương tích vô hướng và mất dấu | Dùng phép dot có dấu; thêm điểm (-1, 0) |
| Camera zoom làm đổi bán kính | Trộn pixel hiển thị với GU | Chuẩn hóa tọa độ; đổi zoom mà snapshot không đổi |
| Giỏ đúng biên góc chớp kết quả | Sai nửa góc hoặc sai số sát biên | Ghi rõ góc toàn phần; thử điểm nằm chắc hai phía |
| Nhìn xuyên kệ | Sai mask hoặc xét đường không đúng đoạn | Hiện đoạn và hộp debug; thử kệ giữa/ngoài đoạn |
| Chính trợ lý che mọi giỏ | Collider thân không được loại đúng | Loại đúng RID thân trong adapter; giữ blocker môi trường |
| Spawn trong kệ vẫn thấy xung quanh | Không có chính sách điểm đầu trong hình | Phát hiện và trả observer-in-wall, sửa vị trí spawn |
| Nhớ giỏ luôn đúng vị trí sau kệ | Cập nhật vị trí ngoài nhánh dương | Chỉ sao chép khi raw đúng; di chuyển giỏ khi bị che |
| Thấy thoáng một tick đã bật chú ý | Đếm không đặt lại khi âm | Khóa chuỗi dương liên tiếp bằng ca 1–0–1–1 |
| Mất nhìn nhưng vẫn nhặt giỏ ở xa | Dùng noticed như quyền tương tác | Kiểm tra lại khả dụng/khoảng cách lúc thực hiện |
| Gửi lại tiếng kéo dài trí nhớ | Lấy thời điểm nhận để làm mới TTL | Hạn dựa created; gửi lại cùng ID nhiều tick |
| Tắt loa làm NPC không nhận tiếng | Game event phụ thuộc backend phát | Phát ngữ nghĩa từ mô phỏng, tách cue trình bày |
| Tiếng cũ xuất hiện trong scene mới | Thiếu scene token hoặc reset | Lọc ngữ cảnh, xóa state, thử callback scene cũ |
| Giỏ mới kế thừa chú ý giỏ cũ | Tái dùng id mà không đổi generation | Dùng identity có thế hệ, thử thay object trong cùng vị trí |
| Danh sách ứng viên lớn làm mất giỏ ngẫu nhiên | Query bị cắt nhưng xem là đầy đủ | Phát hiện giới hạn và báo trạng thái thiếu, không kết luận biến mất |
| Bộ nhớ tăng mãi | Không TTL/cap chống lặp | Theo dõi kích thước sau nhiều tick và từ chối có đếm |
| Sửa snapshot đầu ra làm đổi tick sau | Dùng chung tham chiếu tới state | Trả bản sao và thử sửa p.x của đầu ra |
| Một event hỏng để lại nửa state | Vừa validate vừa mutate | Kiểm tra toàn lô trước; so dump trước/sau lỗi |

Đừng sửa bằng việc tăng bán kính hay thời gian nhớ trước khi xác định loại lỗi. Một phép hình học sai và một chính sách bằng chứng sai cần hai bản sửa khác nhau.

## 14. Bài thực hành

Các bài độc lập, không cộng dồn thay đổi. Dùng cấu hình mã gốc trừ khi đề nói khác. Trả bảng kết quả và ít nhất một kiểm thử cho mỗi lập luận.

### Bài 1 — Biên khoảng cách và góc

Observer tại (0, 0), forward (1, 0), không có vật cản, giỏ enabled:

A. (6, 0)  
B. (3, 3)  
C. (-2, 0)  
D. (6.1, 0)  
E. (0, 0)  
F. (3, 3.1)

Cho biết visible và lý do. Sau đó thay forward bằng (10, 0): sáu kết quả có đổi không? Giải thích bằng công thức, không chỉ chép đầu ra.

### Bài 2 — Đoạn và vật cản đóng

Dùng kệ [2, 3] × [-1, 1], hai cờ đều true, observer (0, 0), nhìn (1, 0). Kiểm tra giỏ tại:

A. (1, 0)  
B. (4, 0)  
C. (4, 2)  
D. (4, 2.2)

Giải thích vì sao C và D khác nhau dù đều gần đường mép dưới của kệ. Tiếp theo đặt observer vào (2.5, 0), giỏ (4, 0), forward không đổi. Cuối cùng trả observer về gốc và đặt vision=false: B còn bị che không? Chưa đổi cờ sound.

### Bài 3 — Không làm mới vị trí khi khuất

Dùng observer=(0, 0), forward=(1, 0), scene=garden và không có sự kiện tiếng. Giỏ a@1 có mẫu ở (4, 0) và không có kệ khi nhìn thông. Ở tick bị che, snapshot vẫn chứa giỏ nhưng ở (5, 0), kèm kệ như bài 2. Mỗi tick lấy đúng một trong hai snapshot đó để tạo chuỗi bên dưới.

Chuỗi raw cần tạo qua các snapshot từ tick 0 đến 7 là:

**Dương, âm, dương, dương, âm, âm, âm, âm.**

Giữ object trong danh sách cả tám tick. Nộp tick nào phát noticed/lost; tick quan sát và hạn của mục nhớ sau từng bước; tick nào bộ nhớ rỗng. Tọa độ được nhớ tại tick 4 là gì?

### Bài 4 — Nhận muộn, lặp và xung đột ID

Một bộ mới bắt đầu ở tick 12, scene garden. Có sự kiện water id=p, created=10, expires=13, p=(0, 3), radius=4.

- Tick 12 nhận sự kiện hai bản sao giống nhau.
- Tick 13 không có sự kiện.
- Tick 14 không có sự kiện.
- Tick 15 không có sự kiện.

Nộp heard, observed và expires của mục nhớ. Trong một phép thử độc lập, sau tick 12, gửi lại id=p ở tick 13 nhưng đổi p thành (1, 3), giữ các trường còn lại. Hàm có sửa state không? Tick hợp lệ tiếp theo cần là bao nhiêu sau khi lời gọi lỗi?

### Bài 5 — Quyết định loại bỏ có thể dự đoán

Ở tick 0 một bộ mới nhận 10 sự kiện water e00…e09, cùng created=0, expires=3, p=(0, 1), radius=4, không có giỏ/kệ.

- Có bao nhiêu tiếng mới được nhận?
- Mục nhớ cuối cùng giữ khóa nào?
- seen có bao nhiêu dấu?
- Nếu đảo thứ tự mảng đầu vào, kết quả có đổi không?

Phân biệt số sự kiện nghe được với số mục nhớ được giữ. Không thay maxMemories hoặc maxSeen.

### Bài 6 — Hợp đồng lỗi và thế hệ

Một bộ mới dùng scene=garden, observer=(0, 0), forward=(1, 0), không có kệ/sự kiện tiếng. Bộ nhận tick 0 với a@1 tại (4, 0) nhìn thông và tick 1 với cùng giỏ tại (4, 0) nhìn thông.

Thực hiện các thử nghiệm độc lập từ state sau tick 1:

A. Tick 2 chứa hai object cùng id=a nhưng generation 1 và 2.  
B. Tick 2 chỉ chứa a@2 ở (4, 0).  
C. Tick 3 không có object, bỏ qua tick 2.  
D. Đổi scene sang roomB, tick 0, không có object.  
E. Tick 2 có forward=(0, 0).

Cho biết lỗi hay thành công, state có được sửa không và thông báo nào cần có. Với B, noticed của a@2 có bật ngay không? Nhớ cũ v:a@1 còn ý nghĩa gì?

<details>
<summary>Đáp án và giải thích để tự đối chiếu</summary>

**Bài 1**

A, B, E nhìn thấy; C bị loại bởi angle; D bởi range; F bởi angle. A ở đúng bán kính 6, B đúng biên 45°, E trùng điểm nên bỏ phép góc. F có y lớn hơn x nên lệch quá 45°. Nhân forward dương 10 lần không đổi hướng đã chuẩn hóa, vì vậy mọi kết quả giữ nguyên.

**Bài 2**

A nhìn thông vì đoạn kết thúc trước kệ. B bị che. C bị che vì đoạn y=x/2 chạm góc (2, 1); hộp đóng tính tiếp xúc là chặn. D nhìn thông: ở x=2, y=1.1, đã ở trên giới hạn y=1 của kệ và tiếp tục ra xa. Khoảng cách và góc của C/D đều qua, nên lý do khác nằm ở đoạn-vật cản.

Observer (2.5, 0) cho observer-in-wall. Khi vision=false và observer ở gốc, B nhìn thông; sound còn true chỉ tác động tiếng.

**Bài 3**

- Tick 0: chưa noticed, nhớ observed=0, expires=4.
- Tick 1: đếm dương về 0, chưa noticed; nhớ 0..4.
- Tick 2: một lần dương mới; nhớ 2..6.
- Tick 3: noticed:a@1; nhớ 3..7.
- Tick 4: raw âm nhưng noticed còn; nhớ 3..7, p=(4, 0).
- Tick 5: lost:a@1; nhớ 3..7.
- Tick 6: nhớ 3..7.
- Tick 7: xóa mục nhớ trước khi xử lý; raw âm nên không tạo lại.

Không có noticed ở tick 2 vì lần âm tick 1 đã cắt chuỗi. Tọa độ (5, 0) sau kệ không được sao chép.

**Bài 4**

Tick 12 heard=1, observed=10, expires=15. Hai bản giống nhau chỉ xét một lần. Tick 13 và 14 heard=0 nhưng nhớ còn. Tick 15 remembered rỗng.

Ở phép độc lập, đổi nội dung một ID còn trong seen bị từ chối trước khi sửa state, kể cả thời gian tiếp nhận event vừa kết thúc. Dấu còn được giữ tới mốc bảo vệ cả hạn nhớ là 15. Sau lỗi ở tick 13, lastTick vẫn 12; lời gọi hợp lệ kế tiếp vẫn phải tick 13, không phải 14.

**Bài 5**

heard=10, nhưng chỉ giữ 8 mục nhớ h:e00 tới h:e07. Cùng thời điểm và cùng kênh, thứ tự khóa quyết định phần bị loại. seen giữ cả 10 dấu vì “đã tiếp nhận để kiểm tra” khác “còn nằm trong tám bằng chứng được ưu tiên”.

Đảo mảng không đổi kết quả: đầu vào sự kiện được sắp trước, mục nhớ được xếp theo quy tắc xác định. Không dùng heard làm kích thước bộ nhớ.

**Bài 6**

A lỗi duplicate object identity; không sửa state. Một scene snapshot chỉ được chứa một thế hệ đang hoạt động cho mỗi id.

B thành công: a@2 mới có một lần dương, noticed=false. Có removed:a@1; mục nhớ v:a@1 vẫn có thể còn đến hạn gốc, nhưng chỉ nói vị trí cũ, không bảo đảm entity thế hệ 1 còn hợp lệ. v:a@2 là bằng chứng mới tách biệt.

C lỗi expected consecutive tick; không sửa state. D thành công, xóa mọi bộ nhớ/track/dấu cũ và khởi tạo ngữ cảnh roomB theo quyền bên gọi. E lỗi zero forward; không sửa state.

</details>

## 15. Câu hỏi tự kiểm tra

Trả lời bằng lời của bạn:

1. Vì sao một vị trí trong world snapshot chưa tự động là thông tin NPC được dùng?
2. Bán kính nhìn 6 GU có ý nghĩa gì khi camera tăng zoom gấp đôi?
3. Tại sao cần xét dấu tích vô hướng thay vì chỉ so bình phương?
4. Một ray không chạm gì có luôn chứng minh đã nhìn thấy giỏ không?
5. Khi raw=false nhưng noticed=true một tick, điều gì được phép suy ra?
6. Vì sao nhận tiếng muộn không nên kéo dài tuổi bằng chứng từ thời điểm nhận?
7. Vì sao map chống lặp có giới hạn cần hợp đồng ID từ bên phát?
8. Khi query ứng viên bị cắt vì max_results, tại sao không được xem object thiếu là đã biến mất?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **World snapshot là đầu vào cho phép kiểm tra, không phải quyền thông tin của hành vi.** Vị trí giỏ đang khuất chỉ được dùng để tính phép quan sát; nếu luôn sao chép nó sang bộ nhớ thì NPC biết bí mật dù raw=false. Lớp hành vi chỉ nhận bằng chứng được phép và còn hạn.
2. **Bán kính vẫn là 6 GU.** Zoom chỉ đổi cách trình bày GU lên pixel. Thay đổi radius theo zoom sẽ khiến một thao tác camera làm đổi luật NPC dù scene mô phỏng không đổi.
3. **Dấu phân biệt phía trước với phía sau.** Điểm sau lưng có dot âm; bình phương làm mất dấu đó và có thể nhận sai điểm phía sau vào miền nhìn. Chuẩn hóa forward rồi so với ngưỡng có dấu như công thức của bài.
4. **Không luôn.** Với truy vấn chỉ blocker, rỗng chỉ nói không tìm blocker theo mask; giỏ vẫn phải qua điều kiện tồn tại, enabled, khoảng cách và góc. Với truy vấn gồm cả giỏ và blocker, phải diễn giải collider đầu tiên và ánh xạ đúng entity; mask sai cũng có thể tạo rỗng giả.
5. **Chỉ biết trạng thái chú ý đang trong khoảng giữ của hysteresis, không có bằng chứng nhìn mới.** Vị trí nhớ vẫn là bản sao ở tick dương gần nhất. Không làm mới tọa độ/TTL và không dùng noticed làm quyền nhặt giỏ; hệ tương tác phải xác minh lại.
6. **Tuổi bằng chứng thuộc thời điểm phát, không phải thời điểm giao.** Nhận muộn hay gửi lại không làm sự kiện mới hơn. Lấy tick nhận cộng TTL sẽ kéo dài trí nhớ chỉ vì hàng đợi chậm; bản mẫu dùng created + soundMemoryTicks và giữ observed=created.
7. **Map hữu hạn cuối cùng phải dọn dấu cũ nên không nhận biết lịch sử vô hạn.** Bên phát phải cấp ID không tái sử dụng trong cùng scene; nếu dấu đã bị dọn, bộ nhận không thể phân biệt một ID được dùng lại với sự kiện mới chỉ bằng trạng thái hiện có. Cần thêm hợp đồng định danh thay vì quảng cáo exactly-once vô hạn.
8. **Thiếu vì giới hạn truy vấn khác với snapshot đầy đủ xác nhận không còn object.** Nếu dùng mảng bị cắt như mảng đầy đủ, vòng dọn track có thể phát removed sai. Adapter phải phát hiện đầy giới hạn, hoàn tất tập ứng viên hoặc dùng một giao thức partial/unknown khác; bản mẫu này chưa nhận snapshot không đầy đủ.

</details>

## 16. Checklist nghiệm thu

Một bản triển khai được xem là có nền tảng kiểm tra được khi bạn tự xác nhận:

- [ ] Tọa độ giỏ, kệ và observer cùng không gian.
- [ ] GU và tick không bị trộn với pixel render hay thời gian loa.
- [ ] Góc toàn phần/nửa góc được ghi tường minh.
- [ ] Có ca đúng biên bán kính và phía sau.
- [ ] Có ca chạm cạnh và điểm đầu trong vật cản.
- [ ] Chỉ nhánh nhìn dương cập nhật vị trí nhớ.
- [ ] Có ca hai lần dương bị ngắt bởi một lần âm.
- [ ] ID tiếng lặp không tạo bằng chứng mới.
- [ ] Hạn tiếng dựa vào tick phát.
- [ ] Scene/generation mới không kế thừa sai state.
- [ ] Dữ liệu không hợp lệ để nguyên state trước lời gọi.
- [ ] Ghi rõ phần chỉ mô phỏng và phần chưa kiểm thử trên engine.

Các câu tự kiểm tra không thay thế kiểm thử thực thi. Ngược lại, chạy hết assertion cũng không thay thế việc giải thích hợp đồng cho người khác hiểu. Bạn cần cả hai để biết mình đang kiểm tra đúng câu hỏi.

## 17. Tài liệu tham khảo

Các nguồn sau được mở khi soạn bài. Chọn phiên bản tài liệu khớp engine dự án; đường stable có thể thay đổi. Những tọa độ, ngưỡng, robot nhà kính, cơ chế sự kiện và chương trình JavaScript trong bài là mô hình học tập riêng, không phải bản sao triển khai nội bộ của engine.

1. [Godot Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html): nền tảng vector và chuẩn hóa.
2. [Godot Vector2](https://docs.godotengine.org/en/stable/classes/class_vector2.html): tích vô hướng và các phép độ dài/khoảng cách.
3. [Godot Ray-casting](https://docs.godotengine.org/en/stable/tutorials/physics/ray-casting.html): ngữ cảnh truy vấn, tọa độ và cách tiếp cận raycast.
4. [PhysicsRayQueryParameters2D](https://docs.godotengine.org/en/stable/classes/class_physicsrayqueryparameters2d.html): các tham số lọc của truy vấn đoạn.
5. [PhysicsDirectSpaceState2D](https://docs.godotengine.org/en/stable/classes/class_physicsdirectspacestate2d.html): các loại truy vấn và cấu trúc kết quả.
6. [Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html): vùng overlap để tổ chức ứng viên trong game.
7. [Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): phân biệt nhịp render và nhịp physics.

