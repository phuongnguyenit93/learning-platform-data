# Cơ chế tấn công, hitbox, hurtbox và thời gian hiệu lực

> **Trọng tâm bài học:** Thiết kế vùng phát, vùng nhận và cửa sổ có hiệu lực như một hợp đồng sự kiện theo tick trong trò chơi hình học không bạo lực. **Nguyên tắc cốt lõi:** Hình học chỉ tạo ứng viên; chỉ luật mô phỏng có định danh, chống lặp và commit đồng bộ mới được thay đổi bảng điểm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tách hình hiển thị, khối va chạm cứng, vùng phát sự kiện và vùng nhận sự kiện.
2. Lập bảng tick cho các pha chuẩn bị, có hiệu lực và hồi phục; chỉ rõ biên đầu và biên cuối.
3. Chuyển một vùng cục bộ sang tọa độ thế giới theo hợp đồng đơn vị và hướng đã chốt.
4. Biến danh sách shape chồng lấn thành các ứng viên thực thể, rồi áp dụng chính sách một lần cho mỗi lượt kích hoạt.
5. Gắn định danh ổn định cho sự kiện để phát lại đầu vào không tự nhân đôi bảng điểm.
6. Chứng minh bằng kiểm thử những điều mô hình thực sự bảo đảm, đồng thời chỉ ra giới hạn của lấy mẫu rời rạc và tích hợp engine.

Trong lập trình trò chơi, các từ *hitbox* và *hurtbox* thường xuất hiện cùng một hành động có thời điểm bắt đầu, khoảng được phép ghi nhận tiếp xúc và khoảng chờ kết thúc. Điều cần học không phải là dựng một chuyển động trông thật mạnh, mà là xây dựng một **hợp đồng sự kiện trong mô phỏng**: ở tick nào một vùng được phép xét, vùng nào được nhận, một cặp được tính mấy lần và kết quả nào còn đúng khi phát lại.

Bài này sử dụng hoàn toàn một trò chơi đồ chơi không bạo lực. Robot làm vườn bật một **vùng đóng dấu ảo** để ghi điểm lên các bảng hình học. Bảng không phải con người, không có thương tích, không có vũ khí hay mô hình tác động ngoài đời. Những thuật ngữ trong tiêu đề được ánh xạ sang vùng phát và vùng nhận điểm để tập trung vào cấu trúc dữ liệu, thời gian và phép kiểm tra chồng lấn.

Một sprite đẹp không chứng minh luật đúng. Một callback báo chồng lấn cũng chưa chứng minh được cộng điểm. Giữa chúng còn có trạng thái hành động, định danh đối tượng, bộ lọc, quyết định chấp nhận và quyền ghi dữ liệu.

## 1. Bối cảnh, phạm vi và kiến thức chuẩn bị

Nên biết trước biến, mảng, tập hợp, hàm thuần, vector 2D và vòng lặp cập nhật cố định. Không cần biết thuật toán động lực học vật rắn. Ví dụ dùng JavaScript chạy trong Node.js có sẵn API chuẩn; không cần engine, ảnh, âm thanh, thư viện hay tài khoản dịch vụ.

Khi đọc các ví dụ số, phân biệt ba đơn vị:

- **wu**: đơn vị thế giới giả lập, không phải pixel và không gắn với mét ngoài đời.
- **tick**: chỉ số bước mô phỏng nguyên.
- **điểm**: dữ liệu luật chơi, không phải lực hay mức độ tổn hại.

Trong cảnh 2D của bài, trục x tăng sang phải và trục y tăng lên trên. Đây là quy ước riêng của mô hình. Engine hoặc dự án có trục y hướng xuống phải chuyển đổi ở một nơi được chỉ định, không rải dấu trừ khắp mã.

## 2. Bốn lớp không được gộp làm một

### 2.1. Hình hiển thị trả lời “người chơi đang thấy gì?”

Sprite, mesh, hạt sáng và nhãn trạng thái giúp người chơi hiểu hành động. Hình có thể co giãn, chớp màu hoặc bị tắt khi ở ngoài màn hình. Những quyết định trình bày ấy không được tự làm điểm số thay đổi.

Một robot không còn được camera nhìn thấy vẫn có thể đang hoàn thành hành động trong mô phỏng. Ngược lại, một hình hiệu ứng còn lưu trên màn hình sau khi hủy hành động không có quyền ghi điểm. Cần cho cả hai trường hợp đi qua cùng một luật.

### 2.2. Khối va chạm cứng trả lời “vật thể có được đi qua đây không?”

Khối cứng thuộc bộ giải chuyển động. Chức năng của nó là ngăn robot đi xuyên tường hoặc giữ nó đứng trên nền theo luật vật lý của trò chơi. Nó không nhất thiết có cùng kích thước với sprite.

Đổi hình trang trí không nên làm robot mắc kẹt trong cửa. Tương tự, bật một vùng đóng dấu không được vô tình đẩy các bảng điểm sang chỗ khác. Khi vùng chỉ phục vụ phát hiện, hãy giữ nó là sensor hoặc truy vấn hình học, không biến nó thành khối tham gia phản ứng cứng.

### 2.3. Hitbox được hiểu là vùng phát sự kiện

Trong phạm vi bài, hitbox là vùng hình học do một lượt hành động phát ra. Chỉ khi lượt đó đang có hiệu lực, vùng phát mới có quyền đề nghị một sự kiện điểm. Một lượt có thể có nhiều shape, nhưng bản sắc của lượt không phải bản sắc của từng shape.

Tên “box” không bắt buộc dữ liệu phải là hộp: dự án có thể dùng tròn, capsule hoặc đa giác. Bài dùng hộp song song trục để làm rõ điều kiện chồng lấn và kiểm tra biên. Đây là lựa chọn giảng dạy, không phải kết luận rằng hộp luôn phù hợp hơn các hình khác.

### 2.4. Hurtbox được hiểu là vùng nhận sự kiện

Vùng nhận là một hoặc nhiều shape gắn với bảng điểm. Chúng trả lời “phần nào của thực thể được phép nhận loại sự kiện này?”. Một bảng có hai shape vẫn chỉ là **một bảng** nếu chính sách tính theo thực thể.

Vùng nhận có thể bị vô hiệu hóa vì bảng đang khóa, đang bị gỡ khỏi cảnh hoặc chưa sẵn sàng. Hình bảng vẫn hiện không đồng nghĩa nó đang nhận điểm. Dữ liệu đủ điều kiện phải được mô phỏng sở hữu.

| Lớp | Chủ sở hữu chính | Có trực tiếp cộng điểm không? | Thay đổi hình hiển thị có được đổi lớp này không? |
| --- | --- | --- | --- |
| Sprite/mesh/hiệu ứng | Hệ trình bày | Không | Chỉ qua cấu hình có chủ đích |
| Khối cứng | Hệ chuyển động/vật lý | Không | Không tự động |
| Vùng phát | Lượt hành động trong mô phỏng | Chỉ đề nghị sự kiện | Không |
| Vùng nhận | Thực thể bảng điểm | Qua luật nhận và bước commit | Không |

Một sensor không tạo phản ứng cứng vẫn có chi phí quản lý và phát hiện. Ví dụ chính thức của Box2D mô tả sensor như một shape báo chồng lấn; việc đọc và tiêu thụ các sự kiện vẫn là trách nhiệm chương trình trò chơi. [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html)

## 3. Hành động là một khoảng thời gian có định danh

### 3.1. Mỗi lượt kích hoạt cần sống độc lập

Đừng chỉ lưu một cờ toàn cục như “đang bật vùng”. Dữ liệu tối thiểu hữu ích gồm:

- Định danh phiên cảnh.
- Định danh robot và thế hệ hiện tại của nó.
- Số thứ tự lượt kích hoạt của robot.
- Tick bắt đầu.
- Cấu hình thời gian.
- Hướng được chốt khi chấp nhận lệnh.
- Các thực thể đã nhận điểm trong lượt này.

Nếu người chơi kích hoạt hai lần cách nhau một chu kỳ, đó là hai lượt khác nhau. Nếu callback cũ đến muộn sau khi robot được tạo lại, đó không được coi là callback của phiên robot mới.

Một định danh tốt không cần là chuỗi bí hiểm. Một tuple có cấu trúc như “phiên cảnh, robot kèm thế hệ, số lượt” đã biểu đạt được ý nghĩa. Nếu serialize thành chuỗi, dùng cách mã hóa không nhập nhằng, chẳng hạn JSON của một mảng, thay vì nối các thành phần tùy ý bằng dấu phân cách mà chính tên cũng có thể chứa.

### 3.2. Ba pha và một miền thời gian nửa mở

Cấu hình đồ chơi:

| Đại lượng | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Tick cố định | 60 tick/giây | Chỉ để quy đổi dễ đọc |
| Chuẩn bị | 2 tick | Chưa có quyền ghi điểm |
| Có hiệu lực | 3 tick | Được kiểm tra vùng phát |
| Hồi phục | 2 tick | Không còn ghi điểm, chưa nhận lượt mới |
| Tổng chu kỳ | 7 tick | Sau đó có thể nhận lệnh mới |

Gọi k là tick hiện tại, k0 là tick bắt đầu và a = k − k0 là tuổi lượt. Tại các điểm lấy mẫu nguyên:

- Chuẩn bị khi 0 ≤ a < 2.
- Có hiệu lực khi 2 ≤ a < 5.
- Hồi phục khi 5 ≤ a < 7.
- Kết thúc khi a ≥ 7.

Nếu chấp nhận lệnh ở tick 100, các mẫu có hiệu lực là 102, 103, 104. Tick 105 đã hồi phục. Lượt cũ hết hạn ở đầu tick 107; một lệnh mới hợp lệ ở tick ấy có thể bắt đầu lượt kế tiếp ngay.

Cách viết nửa mở tránh một tick vừa thuộc pha trước vừa thuộc pha sau. Ba tick có hiệu lực tương ứng khoảng thiết kế 3/60 giây, nhưng chương trình rời rạc không vì thế quan sát mọi vị trí liên tục trong khoảng đó. Mục 9 sẽ chỉ rõ sự khác biệt này.

### 3.3. “Frame” nào đang được nói đến?

Trong thảo luận hoạt ảnh, “frame” có thể là:

- Ảnh thứ mấy trong một sprite sheet.
- Mẫu thứ mấy của clip.
- Lần dựng hình của màn hình.
- Bước mô phỏng cố định.

Không dùng cùng một biến frameIndex cho tất cả. Bảng thời gian trong bài là **tick mô phỏng**, không phải số lần render. Clip có thể được lấy mẫu theo tuổi hành động; quyền hiệu lực vẫn đi theo tick.

Godot tách xử lý theo khung hiển thị khỏi xử lý vật lý ở nhịp cố định. Điều quan trọng khi tích hợp là chọn đúng vòng cho luật chơi và biết nó nằm ở đâu trong bước vật lý, không giả định mỗi lần render tương ứng một bước luật. [Godot 4.5: Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html)

### 3.4. Pause, đổi tốc độ và nhảy thời gian

Mô hình bên dưới chỉ cho phép tick liên tiếp. Pause nghĩa là không bước mô phỏng; render vẫn có thể vẽ lại. Sau pause không tự cộng hàng loạt thời gian đồng hồ thực vào tuổi hành động.

Nếu dự án muốn làm chậm thời gian, phải định nghĩa nó tác động vào nhịp mô phỏng, số tick của cấu hình hay chỉ clip. Chỉ làm chậm sprite mà giữ cửa sổ hiệu lực cũ có thể khiến phản hồi trông sai dù số học vẫn nhất quán.

Khi mất một khoảng xử lý dài, chọn chính sách riêng:

1. Chạy đủ các tick còn thiếu với đầu vào/snapshot phù hợp.
2. Tạm dừng và đồng bộ lại tại một ranh giới rõ.
3. Dùng một thuật toán khoảng có chứng minh phù hợp với dữ liệu chuyển động.

Không gọi thẳng một bước với tick nhảy từ 3 lên 20 rồi suy rằng đã kiểm tra được toàn bộ giai đoạn ở giữa. Chương trình minh họa từ chối kiểu đầu vào ấy để lỗi không bị che giấu.

## 4. Hợp đồng tick: ai đọc gì, ai được quyết định?

Một bước tích hợp có thể được thiết kế theo thứ tự:

1. Nhận đầu vào đã gắn tick; tạo lệnh cạnh nhấn với số thứ tự tăng.
2. Hệ chuyển động chốt pose mô phỏng của robot và các bảng cho tick này.
3. Hệ hành động kết thúc lượt đã hết hạn, xử lý hủy hoặc mất chủ sở hữu.
4. Nếu có lệnh mới và đang rảnh, chấp nhận một lượt mới.
5. Tính pha từ tuổi; chỉ tạo vùng truy vấn trong pha có hiệu lực.
6. Thu ứng viên, lọc nhóm, trạng thái và định danh thực thể.
7. Tạo sự kiện điểm chưa commit.
8. Commit trạng thái lượt và bảng điểm như một đơn vị.
9. Gửi sự kiện đã chấp nhận sang hình, âm thanh, nhãn hoặc phản hồi thay thế.

Đây là hợp đồng riêng của bài. Từng engine có lịch đồng bộ không gian và callback riêng; hãy lắp các bước vào vị trí thực tế thay vì sao chép thứ tự một cách máy móc.

### 4.1. Sự kiện hình học chỉ là một dữ kiện

“Sensor A đang chồng lấn sensor B” không quyết định:

- Lượt đã bắt đầu chưa?
- Còn nằm trong cửa sổ không?
- Bảng có bật không?
- Bảng có cùng nhóm bị loại không?
- Thực thể đã nhận điểm trong lượt này chưa?
- Callback đang nói về thế hệ nào?
- Kết quả còn thuộc cảnh đang mở không?

Một hàm callback tốt có thể chuyển dữ kiện sang hàng đợi ứng viên. Bước quyết định vẫn xác minh đủ điều kiện và làm việc với snapshot xác định.

### 4.2. Không chỉ dựa vào callback “vừa đi vào”

Giả sử robot và bảng đã chồng lấn từ lúc chuẩn bị. Đến tick đầu có hiệu lực, không nhất thiết có một sự kiện “vừa đi vào” mới. Nếu chỉ cộng điểm trong callback enter mà lúc enter pha còn chưa cho phép, bảng có thể không bao giờ được ghi nhận.

Hai cách nhất quán:

- Duy trì tập chồng lấn từ callback, rồi đọc tập hiện tại ở từng tick có hiệu lực.
- Truy vấn trực tiếp vùng hình học ở thời điểm được quy định.

Cả hai đều cần xử lý object bị xóa, thay thế và bộ đệm kết quả bị giới hạn. Bài dùng truy vấn AABB tự chứa trên snapshot, không mô phỏng callback engine.

Trong Godot, danh sách overlap của Area2D không cập nhật ngay khi bạn vừa đổi vị trí. Điều đó khiến “set transform rồi đọc danh sách cũ ngay” khác với một truy vấn snapshot do bạn tự tính. [Godot 4.5: Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html)

### 4.3. Hủy thắng lệnh kích hoạt trong cùng tick

Chính sách của bài:

- Hủy hoặc không còn robot: bỏ lượt hiện tại, không ghi điểm tại tick đó.
- Lệnh mới cùng tick với hủy: được đánh dấu đã tiêu thụ nhưng không tạo lượt.
- Lệnh đến khi bận: được tiêu thụ, không xếp hàng.
- Lệnh có số thứ tự cũ: bỏ qua, không kích hoạt lại.
- Lệnh mới ở tick hết hạn lượt cũ: có thể bắt đầu lượt kế tiếp.

Đây không phải quy tắc duy nhất cho mọi trò chơi. Nếu muốn buffer đầu vào, hãy thêm một đối tượng buffer có hạn dùng và tiêu thụ rõ ràng. Không vô tình tạo buffer chỉ vì quên cập nhật lastCommand khi đang bận.

## 5. Từ vùng cục bộ đến AABB trong thế giới

### 5.1. Khóa hướng, nhưng không khóa vị trí chủ sở hữu

Robot có tâm mô phỏng (x, y). Tại lúc chấp nhận lệnh, chốt hướng f ∈ {−1, +1}. Vùng phát dùng:

- Độ lệch ngang cục bộ ox = 1,25 wu.
- Độ lệch dọc oy = 0 wu.
- Nửa chiều rộng hx = 0,75 wu.
- Nửa chiều cao hy = 0,5 wu.

Tâm thế giới:

cx = x + f × ox  
cy = y + oy

Biên hộp:

left = cx − hx; right = cx + hx  
bottom = cy − hy; top = cy + hy

Ở (0, 0), hướng +1 cho hộp x từ 0,5 đến 2. Hướng −1 cho hộp x từ −2 đến −0,5. Đổi hướng sprite sau khi đã nhận lệnh không làm hộp chuyển bên; muốn chính sách xoay theo hướng mới thì phải thay cả hợp đồng lẫn kiểm thử.

Vị trí robot trong snapshot vẫn được lấy mới mỗi tick. Điều đó không nói robot thực sự đã đi qua mọi điểm giữa hai snapshot. Nó chỉ xác định nơi lấy mẫu vùng tại tick hiện tại. Bản minh họa không sở hữu bộ giải chuyển động.

### 5.2. Điều kiện chồng lấn đóng, bao gồm chạm biên

Hai AABB A và B chồng lấn trong mô hình nếu:

A.left ≤ B.right và B.left ≤ A.right  
A.bottom ≤ B.top và B.bottom ≤ A.top

Vì dùng “≤”, chỉ chạm cạnh cũng được tính. Nếu luật muốn có diện tích giao dương, cần dùng “<” phù hợp ở cả hai trục và cập nhật các ca biên. Không tùy tiện thêm epsilon để “làm nó dễ trúng hơn”: epsilon thay đổi miền chấp nhận.

Nửa kích thước phải hữu hạn và dương. Tọa độ phải hữu hạn, các phép cộng biên không được tràn thành Infinity. NaN làm nhiều phép so sánh trả false, có thể biến dữ liệu hỏng thành một lỗi “không phát hiện được” rất khó truy.

### 5.3. Tỷ lệ, xoay và collider con

Ví dụ cố ý không hỗ trợ xoay hộp hay scale tùy ý. Nếu một hộp cục bộ quay, lấy tâm đã quay nhưng giữ nguyên nửa kích thước không tạo thành hộp định hướng đúng. Một AABB bao quanh hộp quay có thể dùng ở broad phase, nhưng không mặc nhiên là kết quả cuối cùng.

Tương tự, sprite bị flip không đảm bảo collider đã flip cùng. Hãy chỉ định dữ liệu mô phỏng chuyển đổi shape; đừng dựa vào một cờ render được thay bởi hoạt ảnh.

Một thực thể bảng trong bài có thể chứa tối đa bốn shape. Kết quả phải quy về khóa thực thể trước khi ghi điểm. Shape index hữu ích để chẩn đoán hoặc chọn metadata, không tự trở thành quyền được cộng thêm điểm.

### 5.4. Bộ lọc nhóm không thay phép giao hình học

Có thể lọc rẻ trước khi kiểm tra hộp:

- Bảng có bật không?
- Nhóm có được nhận không?
- Khóa thực thể đã nhận trong lượt chưa?

Sau đó mới kiểm tra các shape của bảng. Tên nhóm không nên được suy từ màu sprite; dữ liệu gameplay quyết định.

Trong một engine, layer/mask giúp giảm ứng viên. Chẳng hạn Godot phân biệt layer mà vật thuộc về với mask mà nó quét; phải cấu hình đúng hướng phát hiện. Bộ lọc nhóm orange/blue trong chương trình là luật tự định nghĩa, không phải bản sao đầy đủ của hệ layer/mask. [Godot 4.5: CollisionObject2D](https://docs.godotengine.org/en/4.5/classes/class_collisionobject2d.html)

## 6. Tính một lần: theo shape, theo thực thể hay theo cả lượt?

Câu “chỉ tính một lần” chưa đủ để lập trình. Cần nói rõ khóa.

| Chính sách | Khóa nhận một lần | Hệ quả |
| --- | --- | --- |
| Mỗi shape | lượt + shape | Một bảng nhiều shape có thể nhận nhiều điểm |
| Mỗi thực thể | lượt + thực thể kèm thế hệ | Một bảng chỉ nhận một lần trong lượt |
| Mỗi lượt tổng cộng | lượt | Sau bảng đầu tiên, không bảng nào khác được nhận |
| Theo nhịp định kỳ | lượt + thực thể + nhịp | Cho phép lặp có quy tắc, cần lịch riêng |

Bài chọn **mỗi thực thể, mỗi lượt**. Vì vậy A nhận một điểm ở tick 2, B có thể nhận một điểm ở tick 3 trong cùng lượt; quay lại A ở tick 4 không thêm điểm. Lượt mới có thể nhận A lại.

### 6.1. Vì sao không xóa tập đã nhận khi rời vùng?

Nếu xóa ngay khi không còn chồng lấn, một lần ra-vào trong cùng lượt sẽ cộng điểm lại. Khi muốn chính sách mỗi lượt, tập đã nhận sống đến hết lượt, không sống theo cặp enter/exit.

Một bảng tạm bị disable rồi enable cũng không tự trở thành bảng mới. Nếu cùng định danh/thế hệ, nó vẫn đã nhận. Nếu thật sự tạo một bảng instance mới, thế hệ mới là một đối tượng khác theo luật của ví dụ.

### 6.2. Định danh thế hệ giải quyết điều gì?

Giả sử pool tái sử dụng một node tên A. Callback cũ đến sau khi node đã mang dữ liệu bảng mới. So sánh tên A là chưa đủ.

Khóa A@1 khác A@2. Lượt đang nhớ A@1 không đồng nhất nó với instance A@2. Đây là lựa chọn có chủ ý: instance mới có thể nhận điểm trong cùng lượt nếu xuất hiện ở vùng có hiệu lực.

Nếu thiết kế muốn “một vị trí bảng logic chỉ tính một lần dù thay instance”, cần khóa logic khác và giữ nó qua tái tạo. Không dùng generation rồi lại mong có ngữ nghĩa nhận một lần theo vị trí vĩnh viễn.

### 6.3. Thứ tự ứng viên phải có luật

Trong chính sách tất cả thực thể hợp lệ đều được nhận, sắp xếp khóa tạo ra luồng sự kiện ổn định, thuận tiện đối chiếu. Nó không quyết định hình nào gần hơn.

Nếu đổi sang chỉ một bảng cho cả lượt, chọn “phần tử đầu tiên engine trả về” sẽ làm luật phụ thuộc thứ tự truy vấn không được bảo đảm. Lúc đó phải chỉ định thứ tự: chẳng hạn ưu tiên cấu hình rồi khóa ổn định. Đó là một quyết định gameplay khác, không phải tối ưu vô hại.

### 6.4. Giới hạn bộ nhớ phải là một phần hợp đồng

Mỗi lượt ở ví dụ chỉ cần nhớ tối đa số bảng snapshot cho phép, 32 bảng. Khi lượt hết, tập này được giải phóng cùng lượt.

Bảng ghi nhận sự kiện của một phiên có giới hạn 256 khóa. Khi đầy, chương trình từ chối batch mới một cách nguyên vẹn; nó **không tự xóa khóa cũ rồi tiếp tục nhận lại sự kiện cũ**. Phiên trò chơi thực phải có chính sách checkpoint, lưu trữ hoặc kết thúc phiên. Giới hạn trong bài là một hàng rào kiểm thử, không phải cách mở rộng vô hạn.

## 7. Từ đề nghị điểm tới kết quả được commit

### 7.1. Hai tầng chống lặp khác nhau

Tầng lượt hành động nhớ những thực thể đã nhận, để không phát cùng một sự kiện ở nhiều tick có hiệu lực.

Tầng bảng điểm nhớ định danh sự kiện đã commit, để giao cùng một thông điệp hai lần không cộng hai lần. Hai tầng giải quyết hai nguồn lặp khác nhau. Bỏ một tầng sẽ đổi đặc tính:

- Chỉ có tập của lượt: gửi lại thông điệp cũ cho bảng điểm vẫn có thể cộng lại nếu bảng điểm không nhớ.
- Chỉ có bảng điểm: mã mô phỏng vẫn sinh thừa dữ liệu ở mỗi tick và khó nhận ra cấu hình sai.
- Chỉ có callback enter: không bảo đảm cả hai tầng.

Khóa sự kiện là mảng JSON của phiên cảnh, robot@thế_hệ, số lượt và bảng@thế_hệ. Tick là payload để kiểm tra mâu thuẫn, không nằm trong khóa, vì một bảng chỉ nhận một lần trong một lượt.

### 7.2. “Không nhân đôi” không đồng nghĩa rollback hoàn chỉnh

Nếu phát lại **cùng đầu vào và cùng snapshot** từ đầu, chương trình tạo cùng tập sự kiện. Giao lại các sự kiện giống hệt được bảng điểm bỏ qua.

Nếu sửa lịch sử để một sự kiện từ tick 2 chuyển sang tick 3, payload của cùng khóa đã đổi. Ví dụ sẽ báo cần reconcile, không giả vờ đây là giao lặp bình thường. Nếu sự kiện cũ biến mất khỏi lịch sử, bảng điểm cộng dồn cũng không tự trừ nó.

Muốn sửa lịch sử có thẩm quyền, cần khôi phục snapshot bảng điểm ở ranh giới thích hợp, rồi xây lại phần hậu tố từ kết quả mới hoặc dùng một cơ chế bù trừ được định nghĩa riêng. Bộ demo không thực hiện rollback mạng, giao dịch cơ sở dữ liệu, xác thực thông điệp hay bảo đảm chính xác một lần trên hệ phân tán.

### 7.3. Commit cặp trạng thái là một giao dịch ứng dụng

Hàm advance không sửa đầu vào; nó trả trạng thái ứng viên và danh sách sự kiện. Hàm applyEvents cũng tạo bảng điểm mới, chỉ trả kết quả khi cả batch hợp lệ.

Trong vòng thật, chỉ thay cả hai giá trị sau khi hai bước thành công. Nếu bảng điểm từ chối do đầy khóa, không giữ trạng thái lượt đã đánh dấu bảng là “đã nhận” nhưng lại bỏ sự kiện. Làm vậy sẽ mất điểm mà không thể thử lại.

Độ nguyên vẹn ở đây là trong bộ nhớ của một chương trình đơn luồng. Không có lời hứa rằng tiến trình tắt đột ngột vẫn phục hồi được dữ liệu; đó là yêu cầu lưu bền khác.

### 7.4. Đầu ra trình bày chỉ theo kết quả đã chấp nhận

Nhãn “+1”, âm báo dịu, viền sáng và các phản hồi thay thế nên cùng xuất phát từ một sự kiện đã commit. Render chạy lại không được tự tăng điểm; âm thanh phát lại cũng không phải bằng chứng rằng sự kiện gameplay mới xảy ra.

Nếu người dùng tắt chuyển động phụ hoặc âm thanh, họ vẫn phải đọc được trạng thái thành công qua một kênh khác. Không chỉ dùng đổi màu để phân biệt chuẩn bị và hiệu lực; nhãn hoặc ký hiệu rõ ràng giúp kiểm thử và sử dụng.

## 8. Sơ đồ quyết định trong một bước

Sơ đồ sau biểu diễn hợp đồng, không phải lịch callback mặc định của engine.

```mermaid
flowchart TD
    A["Nhận tick liên tiếp và snapshot đã chốt"] --> B["Xác minh định danh, số hữu hạn và giới hạn"]
    B --> C["Loại lượt đã hết hạn"]
    C --> D{"Hủy hoặc robot không còn?"}
    D -->|Có| E["Xóa lượt, tiêu thụ lệnh, không ghi điểm"]
    D -->|Không| F{"Lệnh mới và đang rảnh?"}
    F -->|Có| G["Tạo lượt, chốt hướng và tick bắt đầu"]
    F -->|Không| H["Giữ lượt hoặc trạng thái rảnh"]
    G --> I{"Đang trong cửa sổ có hiệu lực?"}
    H --> I
    I -->|Không| J["Chỉ cập nhật trạng thái"]
    I -->|Có| K["Tạo AABB từ pose mô phỏng"]
    K --> L["Lọc bảng hợp lệ và gom theo thực thể"]
    L --> M["Loại thực thể đã nhận trong lượt"]
    M --> N["Tạo sự kiện với khóa ổn định"]
    N --> O{"Batch bảng điểm hợp lệ?"}
    O -->|Có| P["Commit cả lượt và bảng điểm"]
    O -->|Không| Q["Giữ trạng thái trước bước, báo lỗi rõ"]
    P --> R["Phản hồi hình, nhãn và âm thanh tùy chọn"]
```

Ba điểm dễ bỏ sót:

- “Không có lệnh mới” không đồng nghĩa bỏ qua lượt đang chạy.
- “Không có ứng viên” vẫn phải tiến tuổi lượt bình thường.
- “Không có hình hiển thị” không đồng nghĩa bỏ qua mô phỏng.

## 9. Lấy mẫu rời rạc không nhìn thấy toàn bộ chuyển động

### 9.1. Có hiệu lực ở thời gian nào chưa đủ

Giả sử một hộp nhỏ nằm ở x = −2 tại tick trước và x = +2 tại tick sau. Một bảng rất mỏng ở x = 0. Cả hai snapshot đều không chồng lấn, nhưng đường chuyển giữa chúng có thể đi qua bảng.

Thêm một pha active dài hơn chỉ tạo thêm cơ hội lấy mẫu; không tự chứng minh không bỏ sót. Bật continuous collision cho khối cứng cũng không mặc nhiên làm mọi sensor hoặc mọi truy vấn vùng thành liên tục.

Chương trình có ba kiểm tra minh họa: điểm đầu không giao, điểm cuối không giao, điểm giữa giao. Nó không giải chuyển động liên tục và không trả về thời điểm tiếp xúc.

### 9.2. Chọn giải pháp theo phạm vi trò chơi, không theo tên cờ

Các hướng cần đánh giá ở cấp thiết kế engine:

- Giới hạn dịch chuyển theo tick và kích thước vùng để sai số nằm trong phạm vi chấp nhận.
- Tăng tần suất lấy mẫu có kiểm thử, biết chi phí và trường hợp còn có thể bỏ sót.
- Dùng truy vấn chuyển động phù hợp với loại shape, chuyển động và tính chất đối tượng.
- Thiết kế luật theo snapshot rời rạc một cách công khai nếu điều đó phù hợp với trải nghiệm.

Mỗi hướng cần kiểm thử trường hợp đã ở trong vùng, vật nhận cũng chuyển động, đổi cảnh và nhiều shape. Không có một lệnh “bật chính xác” cho mọi tình huống.

Trong Godot, cast_motion và intersect_shape là các phép hỏi khác nhau; tài liệu cast_motion còn nêu lưu ý với shape đã giao ngay từ đầu. Vì vậy không thay một phép hỏi bằng phép khác mà giữ nguyên giả định. [Godot 4.5: PhysicsDirectSpaceState2D](https://docs.godotengine.org/en/4.5/classes/class_physicsdirectspacestate2d.html)

### 9.3. Giới hạn kiểm chứng của ví dụ

Các kiểm thử Node xác minh:

- Quy tắc tick và biên pha.
- Số học AABB song song trục.
- Bộ lọc, định danh thực thể và thế hệ.
- Chống lặp theo lượt và theo sự kiện.
- Một số điều kiện nhập sai và tính nguyên vẹn khi từ chối.

Chúng không xác minh:

- Việc engine đồng bộ transform vào không gian vật lý.
- Thứ tự callback hoặc độ trễ thật.
- Hiệu năng trên một máy, GPU hay nền tảng cụ thể.
- Va chạm đa giác, hộp xoay, chuyển động liên tục.
- Rollback trực tuyến, bảo mật hoặc chống gian lận.
- Hình ảnh, âm thanh, mức độ dễ hiểu với người chơi.

Một bài kiểm thử đúng phạm vi có giá trị hơn một con số lớn đi cùng lời hứa sai phạm vi.

## 10. Sản phẩm mẫu: hai bảng điểm trong khu vườn

### 10.1. Dữ kiện và đầu ra dự kiến

Robot có id robot, thế hệ 1, thuộc nhóm blue. A và B thuộc nhóm orange và bật. A có hai shape chồng lấn một phần; B có một shape. Các hộp đều dùng wu.

- Robot bắt đầu ở (0, 0), hướng +1.
- Bảng A ở (1,75; 0), với hai tâm shape lệch −0,1 và +0,1 theo x; mỗi shape có nửa kích thước (0,3; 0,3).
- Bảng B ở (5; 0), nửa kích thước (0,25; 0,25).
- Lệnh số 1 bắt đầu tại tick 0.
- Snapshot tick 3 đặt robot tại x = 3,25; các tick khác ở x = 0.
- Lệnh số 2 bắt đầu tại tick 7.
- Chạy hết tick 9.

Đầu ra cần đối chiếu là ba sự kiện: A@1 ở tick 2, B@1 ở tick 3, A@1 ở tick 9; tổng 3 điểm. Hai shape của A không tạo hai điểm. A xuất hiện lại trong vùng ở tick 4 cũng không tạo điểm. Lượt số 2 được phép tính A lại.

Việc thay x trong snapshot là dữ liệu kiểm thử, không phải một đoạn mã điều khiển robot xuyên cảnh. Nó cố ý tách bài này khỏi hệ chuyển động và không tuyên bố kiểm tra quãng đường ở giữa.

### 10.2. Chạy chương trình

Dùng Node.js có hỗ trợ structuredClone. Dán toàn bộ khối JavaScript sau vào một tệp thử nghiệm của bạn rồi chạy bằng Node. Khối không đọc tệp, gọi mạng, mở cửa sổ hay phát âm thanh. Phần cuối là kiểm thử; một kiểm tra sai sẽ ném lỗi thay vì in kết quả thành công.

```javascript
"use strict";

// Node.js, no packages; this program never loads an engine or device.
const LIMIT = { pads: 32, shapes: 4, ledger: 256 };
const SPEC = Object.freeze({ startup: 2, active: 3, recovery: 2,
  offsetX: 1.25, offsetY: 0, hx: 0.75, hy: 0.5 });
let checks = 0;
function ok(condition, message) {
  checks++;
  if (!condition) throw new Error("CHECK: " + message);
}
function eq(actual, expected, label) {
  ok(JSON.stringify(actual) === JSON.stringify(expected), label);
}
function mustThrow(fn, label) {
  let threw = false;
  try { fn(); } catch (_) { threw = true; }
  ok(threw, label);
}
function integer(n, min = 0) {
  if (!Number.isSafeInteger(n) || n < min) throw new Error("integer");
}
function finite(n) {
  if (!Number.isFinite(n)) throw new Error("finite");
}
function word(s) {
  if (typeof s !== "string" || !/^[A-Za-z0-9_-]{1,32}$/.test(s))
    throw new Error("identifier");
}
function keyOf(id, generation) {
  word(id); integer(generation, 1);
  return id + "@" + generation;
}
function copy(x) { return structuredClone(x); }
function box(cx, cy, hx, hy) {
  for (const x of [cx, cy, hx, hy]) finite(x);
  if (hx <= 0 || hy <= 0) throw new Error("extent");
  const b = { left: cx - hx, right: cx + hx,
    bottom: cy - hy, top: cy + hy };
  for (const x of Object.values(b)) finite(x);
  return b;
}
function overlaps(a, b) {
  return a.left <= b.right && b.left <= a.right &&
    a.bottom <= b.top && b.bottom <= a.top;
}
function phase(age) {
  integer(age);
  if (age < SPEC.startup) return "startup";
  if (age < SPEC.startup + SPEC.active) return "active";
  if (age < SPEC.startup + SPEC.active + SPEC.recovery) return "recovery";
  return "done";
}
function makeState(epoch = "garden1", actorId = "robot", generation = 1) {
  word(epoch);
  return { epoch, actorKey: keyOf(actorId, generation), tick: -1,
    lastCommand: 0, serial: 0, action: null };
}
function prepareWorld(world, actorKey) {
  if (!world || !Array.isArray(world.pads) ||
      world.pads.length > LIMIT.pads) throw new Error("world");
  let actor = null;
  if (world.actor !== null) {
    const a = world.actor;
    if (!a || keyOf(a.id, a.generation) !== actorKey)
      throw new Error("actor generation");
    finite(a.x); finite(a.y); word(a.group);
    if (a.facing !== -1 && a.facing !== 1) throw new Error("facing");
    actor = { ...a };
  }
  const keys = new Set();
  const pads = world.pads.map(p => {
    const key = keyOf(p.id, p.generation);
    if (keys.has(key)) throw new Error("duplicate pad entity");
    keys.add(key);
    finite(p.x); finite(p.y); word(p.group);
    if (typeof p.enabled !== "boolean" || !Array.isArray(p.shapes) ||
        p.shapes.length < 1 || p.shapes.length > LIMIT.shapes)
      throw new Error("pad shape list");
    const boxes = p.shapes.map(s => {
      finite(s.dx); finite(s.dy);
      return box(p.x + s.dx, p.y + s.dy, s.hx, s.hy);
    });
    return { key, group: p.group, enabled: p.enabled, boxes };
  });
  pads.sort((a, b) => a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
  return { actor, pads };
}
function advance(old, input, world) {
  // State is trusted output of makeState/advance or a verified snapshot.
  integer(input.tick);
  if (input.tick !== old.tick + 1) throw new Error("nonconsecutive tick");
  const command = input.command === undefined ? 0 : input.command;
  integer(command);
  const cancel = input.cancel === undefined ? false : input.cancel;
  if (typeof cancel !== "boolean") throw new Error("cancel");
  const w = prepareWorld(world, old.actorKey); // Validate before mutation.
  const s = copy(old);
  s.tick = input.tick;
  if (s.action && phase(s.tick - s.action.startTick) === "done")
    s.action = null;
  const fresh = command > s.lastCommand;
  if (fresh) s.lastCommand = command; // Busy/invalidated commands are consumed.
  if (cancel || !w.actor) {
    s.action = null;
    return { state: s, events: [], phase: "idle" };
  }
  if (fresh && !s.action) {
    integer(s.serial + 1, 1);
    s.serial++;
    s.action = { startTick: s.tick, serial: s.serial,
      facing: w.actor.facing, scored: [] };
  }
  const a = s.action;
  if (!a) return { state: s, events: [], phase: "idle" };
  const p = phase(s.tick - a.startTick);
  if (p !== "active") return { state: s, events: [], phase: p };
  const query = box(w.actor.x + a.facing * SPEC.offsetX,
    w.actor.y + SPEC.offsetY, SPEC.hx, SPEC.hy);
  const events = [];
  for (const pad of w.pads) {
    if (!pad.enabled || pad.group === w.actor.group ||
        a.scored.includes(pad.key)) continue;
    if (!pad.boxes.some(b => overlaps(query, b))) continue;
    // Entity identity, not collider identity, owns this one-score policy.
    a.scored.push(pad.key);
    const id = JSON.stringify([s.epoch, s.actorKey, a.serial, pad.key]);
    events.push({ id, epoch: s.epoch, actor: s.actorKey,
      serial: a.serial, pad: pad.key, tick: s.tick, points: 1 });
  }
  return { state: s, events, phase: p };
}
function makeLedger(epoch = "garden1", maxKeys = LIMIT.ledger) {
  word(epoch); integer(maxKeys, 1);
  return { epoch, maxKeys, points: 0, seen: new Map() };
}
function applyEvents(old, events) {
  if (!Array.isArray(events)) throw new Error("event list");
  const next = { ...old, seen: new Map(old.seen) };
  for (const e of events) {
    if (!e || e.epoch !== old.epoch || typeof e.actor !== "string" ||
        typeof e.pad !== "string") throw new Error("event scope");
    integer(e.serial, 1); integer(e.tick);
    if (e.points !== 1 || e.id !== JSON.stringify(
      [e.epoch, e.actor, e.serial, e.pad])) throw new Error("event identity");
    const payload = JSON.stringify([e.tick, e.points]);
    if (next.seen.has(e.id)) {
      if (next.seen.get(e.id) !== payload) throw new Error("reconcile");
      continue;
    }
    if (next.seen.size >= next.maxKeys) throw new Error("ledger capacity");
    integer(next.points + e.points);
    next.seen.set(e.id, payload);
    next.points += e.points;
  }
  return next; // Original ledger unchanged even if any check throws.
}
function sampleWorld(x = 0, facing = 1) {
  return { actor: { id: "robot", generation: 1, x, y: 0,
      facing, group: "blue" },
    pads: [
      { id: "A", generation: 1, x: 1.75, y: 0,
        group: "orange", enabled: true,
        shapes: [{ dx: -0.1, dy: 0, hx: 0.3, hy: 0.3 },
                 { dx: 0.1, dy: 0, hx: 0.3, hy: 0.3 }] },
      { id: "B", generation: 1, x: 5, y: 0,
        group: "orange", enabled: true,
        shapes: [{ dx: 0, dy: 0, hx: 0.25, hy: 0.25 }] }
    ] };
}
function toActive(world = sampleWorld()) {
  let s = makeState();
  for (let t = 0; t < 2; t++)
    s = advance(s, { tick: t, command: t === 0 ? 1 : 0 }, world).state;
  return s; // Next step is tick 2, the first active tick.
}
function runDemo() {
  let state = makeState(), ledger = makeLedger();
  const events = [], phases = [];
  for (let t = 0; t <= 9; t++) {
    const input = { tick: t, command: t === 0 ? 1 : t === 7 ? 2 : 0 };
    const world = sampleWorld(t === 3 ? 3.25 : 0);
    const next = advance(state, input, world);
    state = next.state;
    ledger = applyEvents(ledger, next.events);
    events.push(...next.events);
    phases.push(next.phase);
  }
  return { state, ledger, events, phases };
}

// Boundaries, filtering, identity and no source mutation.
eq(Array.from({ length: 8 }, (_, i) => phase(i)),
  ["startup", "startup", "active", "active", "active",
   "recovery", "recovery", "done"], "phase endpoints");
ok(overlaps(box(0, 0, 1, 1), box(2, 0, 1, 1)), "edge touching included");
ok(!overlaps(box(0, 0, 1, 1), box(2.01, 0, 1, 1)), "separation");
mustThrow(() => box(0, 0, 0, 1), "zero extent");
mustThrow(() => box(Infinity, 0, 1, 1), "nonfinite position");
mustThrow(() => advance(makeState(), { tick: 1 }, sampleWorld()), "skip");
mustThrow(() => advance(makeState(), { tick: 0.5 }, sampleWorld()), "fraction tick");
mustThrow(() => advance(makeState(), { tick: 0, command: -1 }, sampleWorld()), "command");
mustThrow(() => advance(makeState(), { tick: 0, cancel: 1 }, sampleWorld()), "cancel");
const before = toActive();
const saved = JSON.stringify(before), w0 = sampleWorld(), wSaved = JSON.stringify(w0);
const first = advance(before, { tick: 2 }, w0);
eq(first.events.map(e => e.pad), ["A@1"], "two shapes one entity score");
eq(JSON.stringify(before), saved, "state input immutable");
eq(JSON.stringify(w0), wSaved, "world input immutable");
eq(advance(first.state, { tick: 3 }, sampleWorld()).events, [], "stay no repeat");
const disabled = sampleWorld(); disabled.pads[0].enabled = false;
eq(advance(before, { tick: 2 }, disabled).events, [], "disabled");
const friend = sampleWorld(); friend.pads[0].group = "blue";
eq(advance(before, { tick: 2 }, friend).events, [], "group filter");
const absent = sampleWorld(); absent.actor = null;
eq(advance(before, { tick: 2 }, absent).state.action, null, "despawn cancel");
eq(advance(before, { tick: 2, cancel: true, command: 2 }, w0).events, [], "cancel first");
const invalidGeneration = sampleWorld(); invalidGeneration.actor.generation = 2;
mustThrow(() => advance(before, { tick: 2 }, invalidGeneration), "actor generation");
const duplicatePad = sampleWorld(); duplicatePad.pads.push(copy(duplicatePad.pads[0]));
mustThrow(() => advance(before, { tick: 2 }, duplicatePad), "entity duplicate");
const badFacing = sampleWorld(); badFacing.actor.facing = 0;
mustThrow(() => advance(before, { tick: 2 }, badFacing), "facing contract");

// Frozen facing: source geometry does not follow later sprite direction flips.
const flipped = sampleWorld(0, -1);
eq(advance(before, { tick: 2 }, flipped).events.map(e => e.pad),
  ["A@1"], "accepted facing frozen");
let negativeState = makeState();
const leftWorld = sampleWorld(0, -1); leftWorld.pads[0].x = -1.75;
for (let t = 0; t <= 2; t++) {
  const r = advance(negativeState, { tick: t, command: t === 0 ? 1 : 0 }, leftWorld);
  negativeState = r.state;
  if (t === 2) eq(r.events.map(e => e.pad), ["A@1"], "mirrored query");
}
// New receiver generation is a distinct entity, deliberately eligible again.
const replacement = sampleWorld(); replacement.pads[0].generation = 2;
eq(advance(first.state, { tick: 3 }, replacement).events.map(e => e.pad),
  ["A@2"], "pad instance generation");

// Busy command is consumed, not buffered for a future activation.
let busy = makeState();
for (let t = 0; t <= 7; t++)
  busy = advance(busy, { tick: t, command: t === 0 ? 1 : 2 }, sampleWorld()).state;
eq(busy.action, null, "no implicit queue");
eq(busy.lastCommand, 2, "busy command consumed");

// Query ordering cannot choose which entity wins under all-eligible policy.
const both = sampleWorld(); both.pads[1].x = 1.5;
const reversed = copy(both); reversed.pads.reverse();
eq(advance(before, { tick: 2 }, both).events,
   advance(before, { tick: 2 }, reversed).events, "stable entity order");

const demo = runDemo(), replay = runDemo();
eq(demo.events.map(e => [e.tick, e.pad]),
  [[2, "A@1"], [3, "B@1"], [9, "A@1"]], "main trace");
eq(demo.ledger.points, 3, "score");
eq(demo.events, replay.events, "same-input replay");
const deliveredTwice = applyEvents(demo.ledger, demo.events);
eq(deliveredTwice.points, 3, "duplicate delivery");
eq(deliveredTwice.seen.size, 3, "event keys retained");
const conflict = { ...demo.events[0], tick: 3 };
mustThrow(() => applyEvents(demo.ledger, [conflict]), "changed replay needs reconcile");
const otherEpoch = { ...demo.events[0], epoch: "garden2" };
mustThrow(() => applyEvents(demo.ledger, [otherEpoch]), "wrong scene");
const cap = makeLedger("garden1", 1);
mustThrow(() => applyEvents(cap, demo.events), "ledger hard capacity");
eq([cap.points, cap.seen.size], [0, 0], "failed batch atomic");

// Discrete snapshots deliberately do not claim continuous coverage.
const thin = box(0, 0, 0.1, 0.25);
ok(!overlaps(box(-2, 0, 0.25, 0.25), thin), "start outside");
ok(!overlaps(box(2, 0, 0.25, 0.25), thin), "end outside");
ok(overlaps(box(0, 0, 0.25, 0.25), thin), "intermediate overlap");

// Repeat broad numerical checks without randomness or engine dependencies.
for (let i = -400; i <= 400; i++) {
  const a = box(i / 16, 0, 0.75, 0.5), b = box(1.5, 0.25, 0.25, 0.25);
  eq(overlaps(a, b), overlaps(b, a), "symmetric AABB");
  const dx = 7, dy = -3;
  const move = q => ({ left: q.left + dx, right: q.right + dx,
    bottom: q.bottom + dy, top: q.top + dy });
  eq(overlaps(a, b), overlaps(move(a), move(b)), "translation invariance");
  const mirror = q => ({ left: -q.right, right: -q.left,
    bottom: q.bottom, top: q.top });
  eq(overlaps(a, b), overlaps(mirror(a), mirror(b)), "mirror invariance");
}
for (let length = 0; length <= 64; length++) {
  let s = makeState(), collected = [];
  for (let t = 0; t < length; t++) {
    const r = advance(s, { tick: t, command: t === 0 ? 1 : 0 }, sampleWorld());
    s = r.state; collected.push(...r.events);
  }
  eq(collected.length, length >= 3 ? 1 : 0, "one activation at all run lengths");
}
console.log(JSON.stringify({
  checks,
  trace: demo.events.map(e => [e.tick, e.pad]),
  phases: demo.phases,
  score: demo.ledger.points,
  replayScore: deliveredTwice.points
}, null, 2));
```

### 10.3. Kết quả chuẩn và cách đọc

Trên Node, chương trình in checks = 2506. Ba phần cần đọc trước là trace, phases và score:

```json
{
  "checks": 2506,
  "trace": [
    [2, "A@1"],
    [3, "B@1"],
    [9, "A@1"]
  ],
  "phases": [
    "startup",
    "startup",
    "active",
    "active",
    "active",
    "recovery",
    "recovery",
    "startup",
    "startup",
    "active"
  ],
  "score": 3,
  "replayScore": 3
}
```

Bộ đếm checks là số lần hàm xác nhận được gọi, không phải số cảnh engine được chạy. Nhiều kiểm tra là các biến thể số học đối xứng, tịnh tiến hoặc độ dài chạy. Không chuyển con số này thành tỷ lệ “độ chính xác” hay mức bảo đảm an toàn của phần mềm.

Ở tick 3, robot nhìn thấy B theo snapshot mới và lượt vẫn active. Ở tick 4, nó lại ở cạnh A nhưng A đã nằm trong scored. Ở tick 7, phase của lượt trước được xét là done trước khi đọc lệnh mới, nên lượt số 2 bắt đầu ở startup. Tick 9 là tuổi 2 của lượt ấy.

replayScore bằng 3 vì bảng điểm đã giữ ba khóa sự kiện. Giao lại đúng ba sự kiện không thêm khóa, không thêm điểm.

### 10.4. Vì sao thiết kế ví dụ theo cách này?

**Lý do 1: reducer không sửa đầu vào.** Có thể lưu snapshot trước bước, chạy thử, kiểm tra kết quả rồi mới commit. Nó cũng giúp kiểm thử rằng một lỗi ở bảng điểm không làm mất trạng thái trước bước. Trả trạng thái mới không tự biến toàn bộ game thành hàm thuần; các hệ bên ngoài vẫn phải giữ hợp đồng.

**Lý do 2: đếm theo thực thể, không theo collider.** A có hai shape để tạo ra trường hợp lặp ngay từ dữ liệu mẫu. Điều kiện some trên danh sách shape chỉ trả câu trả lời về một thực thể. Một lần nhận điểm được ghi bằng A@1, không bằng shape 0 hoặc shape 1.

**Lý do 3: lệnh đầu vào có số thứ tự tăng.** Giao lại command = 1 không tạo hành động mới. Lệnh mới đến khi bận cũng được tiêu thụ, nên không bỗng xuất hiện một lượt sau hồi phục. Đầu vào giữ phím không được biểu diễn thành “lệnh mới mỗi tick”; lớp nhập tạo lệnh cạnh nhấn theo chính sách riêng.

**Lý do 4: hướng được chốt khi nhận lệnh.** Bản hiển thị có thể xoay do input ở tick sau, nhưng phép hỏi hình học của lượt không đổi bên giữa chừng. Đây là một luật đơn giản có thể kiểm thử. Với trò chơi cho phép đổi hướng trong lượt, phải mô tả khi nào hướng được cập nhật và cách nội suy hình ảnh cho khớp.

**Lý do 5: query dùng pose mô phỏng hiện tại.** Hệ hành động không sở hữu chuyển động và không tạo thêm lực. Dữ liệu world là snapshot của hệ chuyển động, không phải transform nội suy từ render. Như vậy một lỗi thời gian ở hiệu ứng không lây sang điểm.

**Lý do 6: bảng điểm kiểm tra payload của khóa đã thấy.** Một sự kiện giống hệt được bỏ qua; cùng khóa nhưng tick khác gây lỗi reconcile. Cách này bộc lộ việc lịch sử đã đổi thay vì che nó bằng một Set. Nó vẫn không là bộ máy sửa lịch sử; cần snapshot/checkpoint nếu muốn hỗ trợ hiệu chỉnh.

### 10.5. Những nhánh ngoại lệ đã được xác định

- **Không còn robot:** xóa lượt, không ghi điểm, không để lượt cũ bám vào object tái sử dụng.
- **Hủy và lệnh mới cùng tick:** tiêu thụ lệnh, hủy thắng.
- **Bảng bị vô hiệu hóa:** bỏ qua bảng ấy, không đánh dấu là đã nhận.
- **Snapshot có trùng khóa thực thể:** từ chối toàn bộ bước thay vì đếm theo thứ tự tình cờ.
- **Hướng bằng 0, tọa độ vô hạn, shape rỗng:** từ chối dữ liệu thay vì suy diễn.
- **Tick nhảy hoặc lùi:** báo sai hợp đồng; không tự dựng dữ liệu các tick bị thiếu.
- **Bảng điểm đầy:** từ chối batch không làm thay đổi bảng cũ.
- **Cùng khóa sự kiện nhưng payload đổi:** yêu cầu reconcile, không cộng hoặc bỏ qua tùy tiện.

Nhánh “bảng bị vô hiệu hóa” không thêm nó vào scored là một lựa chọn quan trọng. Nếu bảng bật lại trong lúc lượt còn active và chưa từng nhận, nó có thể nhận một điểm. Nếu muốn bảng phải hợp lệ từ đầu lượt, cần chốt thêm danh sách đủ điều kiện lúc bắt đầu; ví dụ không thực hiện luật đó.

## 11. Lắp vào engine mà không đổi nghĩa của mô hình

### 11.1. Bắt đầu từ sơ đồ dữ liệu, không từ callback

Có thể chia thành các thành phần:

- **ActionController:** thời gian lượt, số lượt, quy tắc nhận/hủy lệnh.
- **ZoneDefinition:** shape cục bộ và bộ lọc cấu hình.
- **ReceiverIdentity:** khóa thực thể, generation, nhóm và trạng thái nhận.
- **QueryAdapter:** đổi kiểu shape/không gian của engine thành ứng viên.
- **RuleResolver:** gom thực thể, kiểm tra điều kiện, tạo sự kiện.
- **ScoreProjection:** áp dụng sự kiện đã chấp nhận.
- **PresentationBridge:** nhãn, hình hoặc âm thanh đi theo sự kiện.

Tên lớp chỉ là gợi ý. Điều phải giữ là quyền sở hữu và hướng dữ liệu. Nếu callback engine trực tiếp đổi bảng điểm, trong khi controller cũng ghi điểm theo tick, bạn đã tạo hai nguồn quyết định.

Tại vị trí tích hợp, ghi rõ query đang đọc thế giới trước hay sau bước vật lý. Nếu nó dùng snapshot cũ, hãy mô tả độ trễ ấy hoặc đổi lịch; không giấu nó bằng cách tăng kích thước sensor.

### 11.2. Một node không nhất thiết là một thực thể gameplay

Một bảng có thể chứa nhiều node collider con, hoặc nhiều shape nằm dưới cùng một collision object. Bộ chuyển đổi cần ánh xạ kết quả về ReceiverIdentity. Sau đó kiểm tra generation còn đúng và đối tượng còn tồn tại.

Không tra ngược theo tên hiển thị trong cây scene ở mọi callback. Tên có thể trùng, đổi lúc chạy hoặc được tái sử dụng. Một handle có generation rõ là hợp đồng tốt hơn; vẫn phải xóa tham chiếu khi cảnh đổi.

Nếu backend trả cùng receiver qua nhiều kết quả shape, việc gom trước khi tạo sự kiện phải hoạt động dù các kết quả không đứng cạnh nhau.

### 11.3. Truy vấn có thể bị giới hạn kết quả

Một truy vấn thường có giới hạn số kết quả hoặc một mảng kết quả tái sử dụng. Nếu số collider vượt trần, “đã trả về 32 kết quả” không chứng minh thế giới chỉ có 32 collider phù hợp. Đặc biệt, một thực thể có nhiều shape có thể chiếm nhiều chỗ trước khi gom.

Cần chọn và kiểm thử chính sách:

1. Trần cấu hình có bảo đảm về mật độ đối tượng.
2. Chia vùng hoặc truy vấn bổ sung mà không mất ứng viên.
3. Đánh dấu kết quả không đầy đủ và xử lý rõ.
4. Chủ động đơn giản hóa cấu trúc sensor của nội dung.

Trong Godot, intersect_shape nhận max_results. Khi đặt trần, người dùng API phải tính đến ảnh hưởng của nó lên tính đầy đủ của kết quả. Ví dụ Node duyệt toàn bộ danh sách tối đa 32 thực thể; nó không mô phỏng việc backend âm thầm cắt một tập lớn hơn. [Godot 4.5: PhysicsDirectSpaceState2D](https://docs.godotengine.org/en/4.5/classes/class_physicsdirectspacestate2d.html)

### 11.4. Các tham số giống tên vẫn có thể khác đơn vị

Trong Unity, Physics.OverlapBox nhận tâm, nửa kích thước, hướng và các lựa chọn lọc, bao gồm cách đối xử với trigger. Không truyền toàn bộ kích thước vào chỗ nửa kích thước. Cũng không lấy một ví dụ 3D rồi mặc định hệ 2D có cùng kiểu đối tượng hoặc lịch callback. [Unity 6000.0: Physics.OverlapBox](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/overlapbox)

Lớp chuyển đổi nên có một phép thử scene tối giản:

- Hộp mẫu ở gốc với kích thước đã biết.
- Một bảng trong vùng, một bảng chạm cạnh, một bảng ngoài vùng.
- Một bảng có hai collider con.
- Một bảng sai lớp và một bảng đã disable.
- Robot đổi hướng sau khi nhận lệnh.
- Bảng bị xóa và tạo lại cùng vị trí.

Đây là đề xuất kiểm chứng phần tích hợp trò chơi trừu tượng, không phải chứng nhận rằng Node đã chạy engine. Kết quả scene phải được ghi riêng khi thực sự thử.

### 11.5. Đổi cảnh và pooling

Khi kết thúc cảnh, đừng chỉ tắt sprite. Cần hủy lượt, bỏ các công việc callback thuộc generation cũ và dừng phản hồi presentation đang chờ.

Nếu bắt đầu phiên cảnh mới:

- Tạo epoch mới hoặc khôi phục một snapshot đồng bộ có chủ đích.
- Không mang tập scored của lượt cũ sang lượt mới.
- Không dùng lại ledger cũ nếu ngữ nghĩa phiên đã thay đổi.
- Không đổi generation giữa một bước đang commit.

Trong ví dụ, makeState và makeLedger phải nhận cùng epoch. Chúng không tự nghe sự kiện scene của engine. Đó là trách nhiệm của vòng đời ứng dụng.

## 12. Chẩn đoán bằng trace và hình kiểm tra

### 12.1. Trace tối thiểu có thể tái hiện

Một dòng trace hữu ích gồm:

- Tick và phase.
- Phiên cảnh, robot@generation và số lượt.
- Tick bắt đầu, hướng đã chốt.
- Tâm và nửa kích thước vùng hỏi trong thế giới.
- Khóa receiver và lý do lọc.
- Kết quả đã nhận trong lượt hay chưa.
- Khóa sự kiện, kết quả commit hoặc lỗi.

Không cần in mọi dòng vào console mỗi tick trong bản phát hành. Có thể dùng vòng đệm giới hạn và bật cho một lượt cụ thể. Lưu thông tin đủ để tái hiện, không lưu dữ liệu riêng tư hoặc đầu vào ngoài phạm vi cần thiết.

Các lý do nên khác nhau, chẳng hạn inactive_phase, receiver_disabled, same_group, no_overlap, already_scored, generation_mismatch, ledger_capacity. Gộp tất cả thành “miss” làm mất giá trị chẩn đoán.

### 12.2. Overlay thể hiện mô phỏng, không vẽ lại từ sprite

Một overlay tốt vẽ hộp truy vấn từ cùng dữ liệu được resolver sử dụng, kèm tick và hướng đã chốt. Nếu bạn vẽ từ transform render nội suy còn query lấy pose vật lý, hình có thể lệch dù cả hai đều đúng theo nguồn của chúng.

Nên có:

- Đường viền khác kiểu cho khối cứng, vùng phát và vùng nhận.
- Nhãn phase bằng chữ, không chỉ bằng màu.
- Nhãn receiver key và generation.
- Dấu xác nhận tại sự kiện đã commit, phân biệt với ứng viên.
- Tùy chọn tắt hoặc giảm chuyển động phụ.

Overlay không nên tự gọi logic cộng điểm để “thử vẽ”. Chế độ debug phải quan sát chứ không âm thầm trở thành nguồn luật thứ hai.

### 12.3. Tìm lỗi theo chuỗi bằng chứng

Nếu A không ghi điểm ở tick 2:

1. Lượt có thật sự bắt đầu tick 0 hay lệnh bị tiêu thụ lúc bận?
2. Ở tick 2 có hủy hoặc mất robot không?
3. Phase đang là active theo tick nào?
4. Query box có biên đúng và thuộc snapshot nào?
5. Bảng A đang enabled, đúng nhóm và đúng generation không?
6. Collider đã được adapter gom về A@1 chưa?
7. A@1 đã có trong scored từ trước không?
8. Sự kiện có được tạo nhưng ledger từ chối không?
9. Ledger đã commit nhưng nhãn UI chưa đọc đúng dữ liệu không?

Đừng bắt đầu bằng tăng kích thước hộp. Thay hình có thể che lỗi trạng thái rồi làm luật sai rộng hơn.

### 12.4. Tối ưu sau khi biết phần nào tốn

Bản minh họa duyệt tối đa P bảng, mỗi bảng tối đa S shape, với tìm kiếm tuyến tính trong scored. Đây là cách đơn giản, dễ kiểm tra cho P ≤ 32 và S ≤ 4. Nó không phải benchmark cho một engine thực.

Có thể tối ưu ở các tầng khác nhau:

- Broad phase giảm số thực thể cần hỏi sâu.
- Tái sử dụng bộ nhớ kết quả mà vẫn phát hiện tràn.
- Lưu scored dưới dạng Set khi số receiver thực sự lớn.
- Tách trace khỏi đường chạy thường.
- Hạn chế chỉ query ở phase active.
- Gom nhiều collider về receiver qua bảng ánh xạ có vòng đời rõ.

Sau mỗi thay đổi, kiểm tra trace sự kiện không đổi cho cùng đầu vào. Số phép kiểm tra giảm không chứng minh tổng thời gian giảm; cần đo riêng CPU, bộ nhớ, đồng bộ backend và chi phí callback trong môi trường mục tiêu.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
| --- | --- | --- |
| Một bảng cộng nhiều điểm trong vài tick | Không có scored theo lượt | Thêm khóa receiver@generation vào trạng thái lượt sau sự kiện đầu |
| Bảng hai collider cộng hai điểm ngay một tick | Đếm theo shape | Gom về thực thể trước khi áp dụng chính sách |
| Ra rồi vào lại được tính thêm trong cùng lượt | Xóa scored khi exit | Giữ scored đến cuối lượt nếu luật là mỗi lượt |
| Bảng đã nằm trong vùng từ startup không được nhận | Chỉ xử lý callback enter | Đọc tập hiện tại hoặc query tại tick active đầu tiên |
| Điểm còn tăng ở hồi phục | Biên cuối dùng sai hoặc cờ không tắt | Tính phase từ tuổi, kiểm tra tuổi bằng 4 và 5 |
| Kích hoạt ngoài ý muốn sau khi hồi phục | Lệnh lúc bận chưa bị tiêu thụ | Chốt chính sách bỏ hoặc buffer; thử command lặp qua tick 7 |
| Sprite đổi hướng làm vùng nhảy bên | Dùng hướng render thay hướng đã chốt | Lưu facing trong lượt và dùng nó cho query |
| Vùng debug đúng nhưng backend khác | Hai nguồn pose/scale khác nhau | Vẽ từ cùng hợp đồng query, hiển thị tick của mỗi nguồn |
| Gửi lại kết quả cũ làm tổng điểm tăng | Ledger không nhớ khóa sự kiện | Thêm nhận diện theo event ID và kiểm tra payload trùng |
| Hiệu chỉnh lịch sử bị bỏ qua âm thầm | Set chỉ nhớ ID, không so payload | Phát hiện mâu thuẫn và đi qua cơ chế reconcile có snapshot |
| Bảng mới dùng node cũ bị loại nhầm | Chỉ nhớ tên hoặc con trỏ | Thêm generation hoặc khóa logic phù hợp luật |
| Đổi cảnh còn nhãn điểm từ lượt trước | Callback không gắn epoch/vòng đời | Hủy công việc cũ, xác minh epoch trước tiêu thụ |
| Bảng mỏng bị bỏ sót dù active đúng | Chỉ lấy mẫu hai snapshot | Ghi giới hạn rời rạc và chọn chính sách chuyển động/phép hỏi phù hợp |
| Có lúc mất bảng khi cảnh đông | Kết quả query bị giới hạn | Theo dõi độ đầy, mật độ và chính sách khi vượt trần |
| Điểm bị mất sau lỗi bộ nhớ ledger | Commit lượt trước, ledger sau | Commit cặp trạng thái khi toàn bộ batch thành công |
| “Không phát hiện” chỉ xảy ra với một nội dung | NaN, extent bằng 0 hoặc layer sai | Validate dữ liệu, in lý do cụ thể, không tăng sensor để chữa |

Một triệu chứng có thể có nhiều nguyên nhân. Mỗi dòng là điểm khởi đầu cho phép kiểm chứng, không phải kết luận tự động. Hãy giữ một scene tối thiểu cùng trace ngắn để tách lỗi dữ liệu, luật và backend.

## 14. Bài thực hành

Các bài độc lập, trừ khi đề nói rõ sử dụng một trace nội bộ. Không mang scored, command hay ledger từ bài trước sang bài sau. Có thể giải bằng bảng trước, sau đó dùng các hàm trong ví dụ để kiểm tra. Không cần mở engine.

### Bài 1 — Biên thời gian

Một lượt bắt đầu ở tick 40, dùng cấu hình startup = 2, active = 3, recovery = 2. Không có hủy hoặc mất chủ sở hữu.

- Liệt kê tất cả tick có quyền query.
- Tick 45 còn có quyền query không?
- Tick sớm nhất có thể chấp nhận một lệnh mới là bao nhiêu?
- Nếu người làm nội dung nói “active từ 42 đến 45”, cần hỏi lại điều gì?

Đầu ra: một dòng cho mỗi pha, dùng miền nửa mở và danh sách tick nguyên.

### Bài 2 — Tọa độ và chạm biên

Một lượt được chấp nhận khi robot ở (3; 2), hướng −1. Robot không đổi vị trí trong bài này. Dùng offset và half-extents của SPEC. Bảng C có một shape tâm (2,75; 2), nửa kích thước (0,25; 0,25), bật và khác nhóm.

- Tính tâm và bốn biên vùng phát.
- Shape của C có được coi là chồng lấn không theo quy tắc của bài?
- Nếu tâm C chuyển sang x = 2,7501 thì sao?
- Nếu sprite đổi sang nhìn +1 sau khi lệnh được nhận, vùng có đổi theo không?

Đầu ra: bảng số và kết luận riêng cho hai vị trí C. Không thêm epsilon.

### Bài 3 — Hai shape, ra-vào và lượt mới

Bắt đầu phiên mới tại tick 0 với command = 1. A giống sampleWorld; loại B khỏi danh sách để bài chỉ có một receiver. Ở tick 2 robot x = 0; tick 3 robot x = 10; tick 4 robot x = 0. Các tick khác giữ x = 0. Tại tick 7 gửi command = 2. Không hủy, không đổi generation. Chạy đến hết tick 9.

- Sự kiện nhận điểm xảy ra ở tick nào?
- Hai shape của A ảnh hưởng tổng điểm thế nào?
- Nếu bạn xóa scored ở tick 3 vì rời vùng, kết quả sai sẽ ra sao?

Đầu ra: danh sách cặp tick–receiver, tổng điểm đúng và một giải thích về trạng thái cần giữ.

### Bài 4 — Hủy, lệnh lặp và lệnh mới

Bắt đầu phiên mới, sampleWorld giữ nguyên ở x = 0. Gửi command = 1 tại tick 0. Tick 2 có cancel = true và command = 2. Tick 3 gửi lại command = 2. Tick 4 gửi command = 3. Các tick khác command = 0 và cancel = false. Chạy đến hết tick 8.

- Lệnh 2 có tạo lượt ở tick 2 hoặc 3 không?
- Tuổi lượt sau tick 4 được tính thế nào?
- Sự kiện điểm xuất hiện ở tick nào và tổng bao nhiêu?
- Nếu muốn lệnh lúc bận được xếp hàng, phải thêm loại dữ liệu nào thay vì chỉ sửa một điều kiện?

Đầu ra: bảng tick 0–8 với phase và các sự kiện. Phân biệt “lệnh đã tiêu thụ” với “lượt đã được tạo”.

### Bài 5 — Instance mới trong cùng một lượt

Bắt đầu phiên mới và lệnh đầu ở tick 0. Chỉ có A. Ở tick 2 A@1 đã nhận điểm. Trước snapshot tick 3, A@1 được gỡ và thay bằng A@2 ở cùng hình học, cùng nhóm, đang bật. Tick 4 vẫn là A@2. Robot không di chuyển, không có lệnh mới.

- Theo code, có bao nhiêu sự kiện và khóa receiver nào?
- Đây có phải một lỗi chống lặp không?
- Nếu yêu cầu mới là “mỗi ô bảng logic chỉ tính một lần trong lượt, dù instance thay”, cần đổi khóa ở tầng nào?

Đầu ra: trace và hai chính sách viết bằng câu rõ ràng. Không coi hai chính sách là cùng nghĩa.

### Bài 6 — Ledger đầy và giao lặp

Lấy ba sự kiện của runDemo làm dữ liệu học tập đã được resolver tin cậy tạo ra.

- Tạo ledger mới có maxKeys = 1. Áp dụng cả ba sự kiện trong một batch. Ledger đầu vào thay đổi không?
- Tạo lại ledger maxKeys = 1. Áp dụng chỉ sự kiện đầu, giữ kết quả thành công. Sau đó thử sự kiện thứ hai. Điểm đã commit còn bao nhiêu?
- Giao lại chính xác sự kiện đầu cho ledger đã giữ nó có thêm điểm không?
- Thay tick của sự kiện đầu từ 2 sang 3 nhưng giữ ID. Hệ thống phải coi đó là trường hợp nào?
- Tại sao không thể sửa bằng cách xóa khóa cũ nhất ngay khi đầy?

Đầu ra: điểm và số khóa sau từng bước, cộng một chính sách khi đầy. Không bắt ngoại lệ rồi tiếp tục commit trạng thái lượt ứng viên.

<details>
<summary>Đáp án gợi ý và giải thích cho sáu bài tập</summary>

**Bài 1.** Chuẩn bị [40, 42): tick 40, 41. Có hiệu lực [42, 45): tick 42, 43, 44. Hồi phục [45, 47): tick 45, 46. Tick 45 không query. Đầu tick 47 lượt cũ hết hạn; một lệnh mới có thể được nhận. Cụm “từ 42 đến 45” cần làm rõ 45 có bao gồm không và đang nói tick mô phỏng hay frame hình ảnh. Không đổi cách so sánh chỉ theo lời mô tả mơ hồ.

**Bài 2.** Tâm nguồn là (1,75; 2). Biên trái 1, phải 2,5; dưới 1,5, trên 2,5. C tại x = 2,75 có biên x từ 2,5 đến 3, nên chạm đúng cạnh phải của nguồn; hai hộp được tính giao theo quy tắc đóng. Đổi tâm C thành 2,7501 tạo biên trái 2,5001, tách khỏi nguồn: không giao. Đổi hướng sprite không đổi facing đã chốt trong lượt.

**Bài 3.** Trace đúng là (2, A@1), (9, A@1), tổng 2. Hai shape chỉ cung cấp các cách phát hiện cùng thực thể. Tick 3 không giao nhưng scored của lượt số 1 vẫn chứa A@1. Nếu xóa ở tick 3, tick 4 sẽ sinh thêm một sự kiện sai cho cùng lượt; nếu event ID vẫn đúng, ledger có thể báo payload mâu thuẫn hoặc chống lặp, nhưng resolver vẫn sai và không nên dựa vào tầng sau để che lỗi.

**Bài 4.** Các pha: tick 0 startup, 1 startup, 2 idle do hủy, 3 idle vì command 2 đã tiêu thụ, 4 startup, 5 startup, 6 active, 7 active, 8 active. Chỉ tick 6 có sự kiện A@1, tổng 1; B ở xa không nhận. Lượt mới bắt đầu k0 = 4 nên tuổi ở tick 6 là 2. Muốn buffer phải có lệnh chờ, tick nhận/hạn dùng, chính sách thay thế và điểm tiêu thụ; không để lastCommand vô tình đóng vai hàng đợi không hạn.

| Tick | Pha sau xử lý | Sự kiện điểm mới |
| --- | --- | --- |
| 0 | startup, lượt 1 | Không |
| 1 | startup, lượt 1 | Không |
| 2 | idle, hủy thắng và lệnh 2 đã tiêu thụ | Không |
| 3 | idle, lệnh 2 không còn mới | Không |
| 4 | startup, lượt 2 từ lệnh 3 | Không |
| 5 | startup, lượt 2 | Không |
| 6 | active, tuổi 2 | A@1: +1 |
| 7 | active, tuổi 3 | Không, A@1 đã nhận |
| 8 | active, tuổi 4 | Không, A@1 đã nhận |

**Bài 5.** Trace có (2, A@1), (3, A@2); tick 4 không thêm. Tổng 2 trong cùng lượt nhưng trên hai instance khác nhau. Đây đúng với chính sách per-instance. Nếu luật mới muốn per-logical-slot, tập scored và khóa sự kiện cần dùng định danh ô bảng logic ổn định thay vì receiver instance; mapping generation vẫn cần ở adapter để tránh callback cũ trỏ nhầm instance. Không xóa kiểm tra vòng đời chỉ vì đổi khóa gameplay.

**Bài 6.** Batch ba sự kiện không vừa trần 1 nên bị từ chối; ledger đầu vào vẫn 0 điểm, 0 khóa. Khi áp dụng riêng sự kiện đầu thành công rồi sự kiện hai thất bại, ledger thành công trước đó vẫn là 1 điểm, 1 khóa. Giao lại sự kiện đầu y hệt giữ nguyên 1 điểm. Cùng ID nhưng tick 3 là lịch sử mâu thuẫn cần reconcile, không phải một lần giao lặp vô hại. Xóa khóa cũ làm mất bằng chứng chống lặp; một thông điệp cũ đến sau có thể được cộng lại. Chính sách phù hợp là dừng/đổi phiên có điều kiện, checkpoint hoặc lưu bền theo thiết kế, không âm thầm trượt cửa sổ.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao khối cứng, vùng phát và vùng nhận có thể dùng hình học khác nhau?
2. Một bảng đã chồng lấn từ startup có cần sự kiện enter mới ở tick active đầu không?
3. Tại sao cập nhật scored theo exit mâu thuẫn với luật một lần mỗi lượt?
4. Điều gì bảo đảm chạm biên được tính trong ví dụ, và điều gì chưa bảo đảm với engine?
5. Chạy replay cùng đầu vào khác gì hiệu chỉnh lịch sử đã commit?
6. Khi ledger từ chối batch, vì sao không được giữ trạng thái lượt ứng viên?
7. Nếu animation bị culling ngoài màn hình, quyền active có nên biến mất không?
8. Một bộ kiểm thử Node nhiều assertions chứng minh được và không chứng minh được những gì?

Hãy trả lời bằng ví dụ tick, key và shape cụ thể. Câu trả lời “vì engine xử lý” không đủ để xác minh một hợp đồng.

<details>
<summary>Đáp án gợi ý và giải thích cho tám câu hỏi tự kiểm tra</summary>

1. **Bốn lớp trả lời các câu hỏi khác nhau.** Khối cứng giải việc đi xuyên nền/tường; vùng phát mô tả đề nghị điểm của một lượt; vùng nhận mô tả phần bảng đủ điều kiện; sprite truyền đạt thông tin. Bảng A có hai shape nhưng luật vẫn chỉ tính A@1 một lần, nên không thể lấy số collider hay kích thước sprite làm luật tính điểm.

2. **Không cần một enter mới tại tick đầu có hiệu lực.** Nếu A đã nằm trong vùng từ startup, phép query ở tick 2 vẫn xét A theo snapshot hiện tại. Một cách tích hợp khác có thể đọc tập overlap được duy trì đúng vòng đời; chỉ cộng ở enter trước tick 2 sẽ bỏ mất trường hợp này.

3. **Exit kết thúc một quan hệ hình học, không kết thúc lượt.** Trong lượt bắt đầu tick 0, A@1 được ghi vào scored ở tick 2 và phải còn đó đến hết lượt. Xóa nó khi robot tạm rời ở tick 3 sẽ cho phép phát thêm sự kiện sai ở tick 4 khi robot quay lại.

4. **Phép so sánh đóng quy định chạm cạnh trong mô hình.** Hai điều kiện dùng dấu ≤ ở mỗi trục chấp nhận cạnh chung; ví dụ hộp nguồn có cạnh phải 2,5 và bảng C có cạnh trái 2,5 vẫn giao. Engine có sai số, shape và quy tắc backend riêng; kiểm thử số học Node không chứng nhận chính sách tiếp xúc hay lịch đồng bộ của nó.

5. **Replay giống hệt không phải sửa lịch sử.** Cùng đầu vào/snapshot tạo lại cùng ID và payload nên giao lại không tăng điểm. Nếu cùng ID nay có tick khác hoặc một sự kiện cũ biến mất, phải dùng snapshot/checkpoint và cơ chế dựng lại hay bù trừ có thẩm quyền; Set chống giao lặp không tự hoàn tác điểm đã commit.

6. **Phải giữ nguyên cả hai trạng thái trước bước khi batch bị từ chối.** Trạng thái lượt ứng viên đã thêm receiver vào scored, trong khi ledger chưa thêm điểm. Giữ riêng trạng thái ấy sẽ làm lần thử lại bỏ receiver và mất sự kiện; chỉ thay lượt và ledger sau khi cả hai kết quả ứng viên hợp lệ.

7. **Culling trình bày không tự thay quyền hiệu lực.** Lượt được tính từ tick mô phỏng dù clip không được vẽ. Nếu thiết kế thật sự tạm dừng mô phỏng đối tượng ngoài màn hình, đó là một chính sách khác cần hợp đồng đồng hồ, vòng đời và kiểm thử; không dùng trạng thái sprite làm nguồn quyền ghi điểm.

8. **Assertions xác minh những mệnh đề cụ thể của mô hình.** Chúng kiểm tra biên tick, AABB, lọc, generation, chống lặp và một số nhánh từ chối với dữ liệu đã nêu. Chúng không chạy backend vật lý, không đo hiệu năng hay callback thực, không xác minh va chạm liên tục, hình ảnh, âm thanh hoặc trải nghiệm người chơi; số kiểm tra không phải tỷ lệ chính xác tổng quát.

</details>

## 16. Checklist nghiệm thu

- [ ] Có bảng đơn vị, trục tọa độ và nguồn pose mô phỏng.
- [ ] Mọi biên thời gian đều có kiểm thử trước, đúng tại và sau biên.
- [ ] Lệnh lúc bận có chính sách rõ, không vô tình xếp hàng.
- [ ] Một bảng nhiều shape không bị tính nhiều lần trái luật.
- [ ] Bảng đã trong vùng trước active vẫn được xem xét đúng.
- [ ] Hủy, despawn, thay generation và đổi scene không để lượt cũ sống tiếp.
- [ ] Query order không thay đổi luật chọn receiver.
- [ ] Mọi giới hạn kết quả/bộ nhớ đều có hành vi khi vượt trần.
- [ ] Trạng thái lượt và bảng điểm được commit đồng bộ.
- [ ] Giao lặp và hiệu chỉnh lịch sử được phân biệt.
- [ ] Overlay nhìn cùng dữ liệu với resolver, không lấy nhầm sprite.
- [ ] Phạm vi rời rạc, không xoay và chưa tích hợp engine được ghi rõ.

## 17. Tài liệu tham khảo

Các nguồn sau đã được mở để đối chiếu API và thuật ngữ. Cấu hình 2–3–2 tick, số liệu khu vườn, thuật toán reducer và bài tập là mô hình tự xây dựng của bài; chúng không phải mã mẫu sao chép từ engine. Khi áp dụng, giữ phiên bản tài liệu phù hợp với dự án và đọc lại giới hạn backend.

1. [Godot 4.5: Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html) — phân biệt vòng hiển thị và bước vật lý cố định.
2. [Godot 4.5: Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html) — vùng phát hiện, monitoring/monitorable và thời điểm cập nhật overlap.
3. [Godot 4.5: CollisionObject2D](https://docs.godotengine.org/en/4.5/classes/class_collisionobject2d.html) — shape owner, layer và mask.
4. [Godot 4.5: PhysicsDirectSpaceState2D](https://docs.godotengine.org/en/4.5/classes/class_physicsdirectspacestate2d.html) — truy vấn shape, giới hạn kết quả và khác biệt với truy vấn chuyển động.
5. [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html) — sensor, sự kiện bước mô phỏng và dữ liệu vòng đời; tài liệu trực tuyến cần khóa theo bản thư viện sử dụng.
6. [Unity 6000.0: Physics.OverlapBox](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/overlapbox) — tâm, half-extents, orientation, layer mask và trigger policy của phép hỏi 3D; không thay thế API 2D.
