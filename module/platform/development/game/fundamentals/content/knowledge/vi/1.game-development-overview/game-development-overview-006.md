# Đặc điểm của phát triển game 2D và 3D

> Trọng tâm của việc chọn 2D hay 3D là xác định người chơi được hành động trong không gian nào, hệ thống phải mô phỏng những gì và đội ngũ phải sản xuất loại nội dung nào. Không thể suy ra toàn bộ kiến trúc của một trò chơi chỉ từ việc nó trông phẳng hay có chiều sâu trên màn hình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt số chiều của luật chơi, không gian mô phỏng và cách trình bày hình ảnh.
- So sánh tác động của 2D và 3D lên điều khiển, camera, va chạm, tài nguyên và kiểm thử.
- Giải thích vì sao các cách kết hợp thường gọi là 2.5D cần được mô tả bằng ràng buộc cụ thể.
- Xây dựng một nguyên mẫu logic nhỏ để kiểm chứng khác biệt giữa khoảng cách trên mặt phẳng và trong không gian.
- Lựa chọn phạm vi nguyên mẫu phù hợp với giả thuyết trải nghiệm, thay vì chọn theo mức độ bóng bẩy của hình ảnh.

## 1. Ba câu hỏi cần tách riêng

Một trò chơi luôn được trình bày qua thiết bị hiển thị, nhưng số chiều của màn hình không quyết định số chiều của thế giới trong game. Để mô tả chính xác một dự án, hãy trả lời ba câu hỏi độc lập.

| Câu hỏi | Điều cần xác định | Ví dụ |
| --- | --- | --- |
| Luật chơi dùng những bậc tự do nào? | Những thay đổi vị trí hoặc hướng nào thực sự ảnh hưởng tới quyết định và kết quả chơi? | Nhân vật chạy ngang và nhảy; quân cờ di chuyển trên bàn; vật thể bay tự do trong một căn phòng. |
| Trạng thái được mô phỏng thế nào? | Vị trí, vận tốc, va chạm, độ cao và quan hệ không gian được lưu và xử lý bằng mô hình nào? | Hai tọa độ trên mặt phẳng; lưới ô; ba tọa độ trong không gian; mặt phẳng kèm một biến độ cao. |
| Hình ảnh được tạo ra thế nào? | Tài nguyên và camera biến trạng thái thành hình ảnh bằng cách nào? | Sprite vẽ tay; mô hình 3D; camera trực giao; camera phối cảnh; mô hình 3D được dựng trước thành ảnh. |

**2D không có nghĩa là mọi dữ liệu chỉ có hai thành phần.** Một game 2D vẫn lưu thời gian, máu, điểm, lớp hiển thị và nhiều trạng thái khác. Số chiều đang nói tới cấu trúc không gian có ý nghĩa đối với mô phỏng hoặc tương tác, không phải số lượng trường trong đối tượng.

**3D không có nghĩa là người chơi luôn điều khiển cả ba trục.** Một nhân vật đi bộ trong thế giới 3D thường chỉ chủ động di chuyển trên mặt đất; độ cao có thể do địa hình, trọng lực và thao tác nhảy quyết định. Ngược lại, một trò chơi bay tự do có thể cho người chơi chủ động thay đổi cả độ cao lẫn vị trí ngang.

### Ví dụ phân loại

- Game xếp khối có luật trên lưới hai chiều, hiển thị bằng hình phẳng: luật chơi 2D, biểu diễn 2D.
- Game đi cảnh dùng mô hình nhân vật 3D nhưng khóa chuyển động vào một mặt phẳng: hình ảnh 3D, tương tác bị giới hạn theo hai chiều.
- Game nhìn từ trên xuống với nhân vật vẽ bằng sprite: có thể dùng mô phỏng 2D; việc sprite có bóng giả không tự tạo ra va chạm 3D.
- Game giải đố trong phòng sử dụng camera trực giao: vẫn có thể là mô phỏng 3D nếu vị trí theo chiều sâu, che khuất hoặc độ cao ảnh hưởng đến luật chơi.

Từ **2.5D** thường được dùng cho nhiều cách lai khác nhau, không phải một kiểu dữ liệu hay chuẩn vật lý duy nhất. Trong tài liệu thiết kế, thay câu “làm game 2.5D” bằng mô tả như: “dùng mô hình 3D; nhân vật chỉ di chuyển trên mặt phẳng XY; camera cố định; va chạm dùng hệ 3D và khóa trục Z”. Mô tả này cho đội ngũ biết phải xây dựng và kiểm thử điều gì. [Unity: 2D and 3D projects](https://docs.unity3d.com/Manual/2Dor3D.html)

## 2. Không gian, tọa độ và chuyển động

### 2.1. Biểu diễn 2D

Vị trí trên mặt phẳng có thể viết:

```text
p = (x, y)
v = (vx, vy)
p_mới = p_cũ + v × Δt
```

`Δt` là khoảng thời gian giữa hai lần cập nhật, tính theo giây trong công thức này. Nếu vận tốc là 3 đơn vị/giây thì sau 0,2 giây, chuyển động theo một hướng cố định tạo ra quãng đường 0,6 đơn vị, khi không có vật cản hay ràng buộc khác.

Hai trục có ý nghĩa tùy kiểu trò chơi:

- **Đi cảnh nhìn ngang:** một trục là ngang; trục còn lại thường thể hiện độ cao trong thế giới chơi.
- **Nhìn từ trên xuống:** hai trục biểu diễn chuyển động trên mặt sàn; độ cao có thể không tồn tại trong luật chơi.
- **Trò chơi lưới:** hai tọa độ có thể là chỉ số hàng và cột, không phải vị trí liên tục.

Phải ghi rõ quy ước trục và đơn vị. Trong một hệ tọa độ màn hình, Y có thể tăng xuống dưới; trong một hệ tọa độ thế giới khác, Y có thể tăng lên trên. Không chép dấu của trọng lực hoặc chiều quay từ ví dụ của một engine sang engine khác mà không kiểm tra quy ước.

### 2.2. Biểu diễn 3D

Vị trí và vận tốc có thêm thành phần:

```text
p = (x, y, z)
v = (vx, vy, vz)
p_mới = p_cũ + v × Δt
```

Nhưng “thêm Z” chưa đủ để chuyển một game 2D thành 3D. Bạn còn phải quyết định:

- Trục nào là trục lên và hướng tiến của nhân vật được định nghĩa thế nào?
- Người chơi đi theo trục thế giới hay tương đối với camera?
- Nhân vật được quay quanh một trục hay được định hướng tự do?
- Mục tiêu ở phía sau vật cản có nhìn thấy và tương tác được không?
- Chạm đất, leo dốc, rơi và giới hạn không gian được xử lý thế nào?

Ví dụ, Godot sử dụng Y làm hướng lên trong không gian 3D và khuyến nghị quy mô vật lý theo mét. Đây là quy ước cụ thể của công cụ, không phải định nghĩa phổ quát rằng mọi engine 3D đều dùng cùng trục và đơn vị. [Godot: Introduction to 3D](https://docs.godotengine.org/en/stable/tutorials/3d/introduction_to_3d.html)

### 2.3. Tọa độ thế giới không phải tọa độ màn hình

Một vật ở tọa độ cục bộ của nhân vật có thể đổi vị trí thế giới khi nhân vật di chuyển. Sau đó, camera lại biến vị trí thế giới thành vị trí nhìn thấy trên màn hình.

Có thể hình dung chuỗi biến đổi:

```text
Tọa độ cục bộ → Tọa độ thế giới → Góc nhìn camera → Phép chiếu → Điểm ảnh
```

Trong 2D, camera vẫn có thể cuộn, xoay và phóng to. Trong 3D, phép chiếu còn khiến một điểm trên màn hình tương ứng với một tia trong thế giới, thay vì luôn xác định ngay một vị trí 3D duy nhất. Khi người chơi bấm vào mặt đất, hệ thống phải tìm giao điểm phù hợp, chẳng hạn giao của tia camera với mặt sàn hoặc collider được chọn.

Không dùng trực tiếp vị trí con trỏ theo điểm ảnh làm tọa độ thế giới. Lỗi này có thể chưa lộ ra ở cảnh đầu tiên nhưng sẽ xuất hiện khi camera di chuyển, tỷ lệ hiển thị thay đổi hoặc cửa sổ đổi kích thước.

## 3. Camera và khả năng đọc tình huống

Camera không chỉ phục vụ vẻ đẹp. Nó quyết định người chơi nhận được thông tin gì trước khi hành động.

### 3.1. Trong game 2D

Những vấn đề phổ biến gồm:

- Chọn vùng nhìn đủ rộng để người chơi dự đoán nguy hiểm hoặc đường đi.
- Giới hạn camera tại biên bản đồ mà không để lộ vùng trống.
- Đảm bảo nhân vật, vật thể tương tác và hiệu ứng không che nhau quá mức.
- Giữ kích thước chữ, biểu tượng và chi tiết quan trọng phù hợp với màn hình đích.
- Với pixel art, chọn cách phóng và lấy mẫu sao cho hình ảnh không rung hoặc nhòe ngoài ý đồ.

Sprite nằm trước sprite khác trên màn hình không nhất thiết có vị trí “gần camera hơn” theo một hệ vật lý. Nhiều dự án sử dụng lớp vẽ hoặc thứ tự sắp xếp riêng. Trong game nhìn từ trên xuống, việc sắp xếp theo tọa độ chân nhân vật có thể tạo cảm giác đi trước hoặc sau đồ vật, nhưng collider phải được thiết kế độc lập.

### 3.2. Trong game 3D

Bạn phải xử lý thêm độ sâu và che khuất:

- Camera có bị tường chặn hoặc đi xuyên qua hình học không?
- Người chơi có đọc được khoảng cách đến điểm đáp, cửa ra hoặc vật phẩm không?
- Khi camera xoay, hướng điều khiển có còn nhất quán với kỳ vọng của người chơi không?
- Vật thể quan trọng bị che có cần viền sáng, ký hiệu hay thay đổi độ trong suốt không?
- Chuyển động camera có quá đột ngột hoặc buộc người chơi vừa điều khiển nhân vật vừa liên tục sửa góc nhìn không?

**Phối cảnh** tạo ra thay đổi kích thước biểu kiến theo khoảng cách đến camera. **Trực giao** không thu nhỏ vật thể chỉ vì nó ở xa hơn theo chiều sâu, khi giữ nguyên kích thước và hướng vật thể. Camera trực giao không loại bỏ chiều sâu khỏi mô phỏng; vật thể 3D vẫn có thể che nhau và va chạm trong không gian.

Trong nguyên mẫu đầu tiên, camera cố định thường giúp cô lập lỗi. Nếu phải liên tục xoay camera mới nhận ra vật phẩm ở đâu, vấn đề có thể là cách trình bày không gian chứ không phải luật thu thập vật phẩm.

## 4. Tài nguyên và quy trình sản xuất

### 4.1. Đặc trưng của quy trình 2D

Một quy trình 2D có thể gồm:

```text
Phác thảo → Sprite hoặc lớp ảnh → Animation → Atlas/đóng gói → Lắp cảnh → Chơi thử
```

Các hạng mục cần thống nhất từ sớm:

- Kích thước nhân vật, độ dày nét, bảng màu hoặc mức độ chi tiết.
- Điểm neo của sprite để animation không làm nhân vật nhảy vị trí ngoài ý muốn.
- Số hướng nhìn và số trạng thái animation: đứng, đi, nhảy, tương tác.
- Tile có ghép liền được không; collider dùng chung hay thiết kế riêng?
- Cách quản lý ảnh trong suốt, texture lớn và biến thể độ phân giải.

Một nhân vật có 6 trạng thái, mỗi trạng thái 8 khung và được vẽ riêng cho 4 hướng sẽ có tối đa `6 × 8 × 4 = 192` khung trong kế hoạch minh họa này. Đây là phép tính lập kế hoạch, không phải yêu cầu bắt buộc của game 2D. Animation xương, dùng lại hình ảnh hoặc thay đổi phong cách có thể làm quy trình khác hẳn.

Godot cung cấp các công cụ riêng cho 2D như sprite, animation cutout, hệ vật lý và hiệu ứng ánh sáng. Vì vậy, “2D chỉ là dán ảnh lên màn hình” không phản ánh đầy đủ những công việc của một dự án 2D thực tế. [Godot: Introduction to 2D](https://docs.godotengine.org/en/stable/tutorials/2d/introduction_to_2d.html)

### 4.2. Đặc trưng của quy trình 3D

Một quy trình 3D thường phải phối hợp nhiều dạng tài nguyên:

```text
Phác thảo → Mô hình → UV/vật liệu → Rig/animation → Import → Lắp cảnh → Chơi thử
```

Không phải mọi vật thể đều cần rig hay UV riêng. Một khối hộp làm vật cản có thể dùng vật liệu đơn giản; một nhân vật có khớp chuyển động thường cần quy trình khác.

Các câu hỏi quan trọng:

- Tỷ lệ mô hình và trục hướng có nhất quán khi import không?
- Tâm xoay đặt ở đâu để cửa mở hoặc bánh xe quay đúng?
- Bề mặt nào người chơi có thể nhìn thấy, kể cả khi camera đổi góc?
- Hình học hiển thị và hình học va chạm khác nhau thế nào?
- Animation có giữ chân bám đất và tránh xuyên vật thể không?
- Vật liệu có đọc được dưới những điều kiện ánh sáng dự kiến không?

Một mô hình 3D có thể tái sử dụng cùng animation ở nhiều góc nhìn, nhưng phải trả chi phí dựng hình, rig, skinning và xử lý lỗi xuyên hình. Không nên kết luận rằng 3D luôn tốn hơn hoặc luôn tiết kiệm hơn 2D chỉ từ số lượng góc nhìn.

### 4.3. Âm thanh và giao diện

Cả 2D và 3D đều cần âm thanh phản hồi và giao diện rõ ràng. Khác biệt nằm ở quyết định trình bày:

- Âm thanh có gắn với vị trí nguồn phát hay phát trực tiếp để báo trạng thái giao diện?
- Người chơi có cần nghe hướng và khoảng cách của một vật thể ngoài khung hình không?
- Thanh trạng thái bám trên nhân vật hay giữ cố định ở màn hình?
- Biểu tượng trong thế giới 3D có bị vật thể khác che không; khi ra ngoài màn hình có cần ký hiệu chỉ hướng không?

Không phải game 3D nào cũng cần mọi âm thanh được không gian hóa; âm báo hoàn thành nhiệm vụ có thể là phản hồi phi không gian. Game 2D cũng có thể sử dụng âm thanh có vị trí để hỗ trợ cảm nhận không gian.

## 5. Va chạm, vật lý và tìm đường

### 5.1. Hình dạng hiển thị không phải hình dạng va chạm

Trong 2D, có thể dùng hình tròn, hình chữ nhật hoặc đa giác đơn giản để biểu diễn vùng chạm. Trong 3D, có thể dùng cầu, hộp, capsule hoặc cấu trúc hình học khác. Vùng va chạm thường đơn giản hơn tài nguyên nhìn thấy để dễ điều chỉnh hành vi và chi phí xử lý.

Ví dụ: mái tóc của nhân vật không nhất thiết phải có collider riêng. Với thao tác đi qua cửa, vùng thân chính mới có thể là dữ kiện cần kiểm tra. Ngược lại, một trò chơi yêu cầu ghép khối chính xác sẽ cần mô hình va chạm phù hợp với chính luật đó.

### 5.2. Tách trigger và phản ứng vật lý

- **Vùng kích hoạt:** phát hiện bước vào vùng thu thập hoặc bắt đầu hội thoại, không nhất thiết đẩy vật thể ra xa.
- **Vật cản:** ngăn chuyển động hoặc tạo phản ứng va chạm.
- **Vùng truy vấn:** kiểm tra có đối tượng trong phạm vi hay trên đường ngắm mà không nhất thiết tạo tiếp xúc vật lý.

Cần định nghĩa các nhóm tương tác. Nhân vật có thể chạm tường, kích hoạt vật phẩm nhưng không va chạm với hiệu ứng trang trí. Trong game lai, không mặc định collider thuộc hệ 2D sẽ tự tương tác với collider thuộc hệ 3D; phải kiểm tra hệ thống vật lý cụ thể hoặc viết cầu nối có chủ đích.

### 5.3. Chiều cao làm thay đổi luật tiếp xúc

Giả sử hai tâm có cùng tọa độ mặt đất nhưng khác độ cao:

```text
A = (2, 0, 3)
B = (2, 4, 3)
```

Khoảng cách theo mặt đất XZ bằng 0, nhưng khoảng cách trong không gian bằng 4 đơn vị. Nếu luật quy định thu thập trong bán kính 0,5 đơn vị theo không gian, A chưa được thu thập B. Nếu luật chỉ xét vùng bàn cờ phẳng, độ cao trang trí có thể không được đưa vào phép kiểm tra.

Không có công thức đúng cho mọi thiết kế. Điều cần đúng là **phép đo phải khớp với không gian mà luật chơi sử dụng**.

### 5.4. Tìm đường không chỉ phụ thuộc vào việc nhìn thấy 2D hay 3D

- Lưới hai chiều có thể đủ cho một bản đồ phẳng không có tầng chồng.
- Thế giới 3D với nhân vật chỉ đi trên bề mặt có thể dùng biểu diễn đường đi trên các bề mặt được phép.
- Một game có nhiều tầng cần phân biệt các vị trí trùng tọa độ ngang nhưng thuộc tầng khác.
- Vật thể bay tự do có thể cần mô hình kết nối không gian khác với nhân vật đi trên mặt đất.

Một game 2D có cửa khóa, một chiều đi hoặc phương tiện đặc biệt vẫn có bài toán tìm đường phức tạp. “2D” không tự làm biến mất các ràng buộc luật chơi.

## 6. Phần kiến trúc giống nhau và phần phải thay đổi

Dù lựa chọn cách thể hiện nào, một vòng lặp game vẫn cần biến đầu vào thành thay đổi trạng thái và phản hồi dễ hiểu.

```mermaid
flowchart LR
    I["Nhận đầu vào"] --> A["Chuyển thành ý định hành động"]
    A --> U["Cập nhật trạng thái và chuyển động"]
    U --> C["Kiểm tra va chạm và điều kiện luật"]
    C --> S["Ghi nhận trạng thái mới"]
    S --> V["Camera và hình ảnh"]
    S --> O["Âm thanh và giao diện"]
    V --> I
    O --> I
```

Sơ đồ mô tả luồng logic, không bắt buộc mọi engine thực thi từng hộp thành một hàm hay một luồng riêng. Trong thực tế, bước vật lý có thể chạy theo nhịp cố định khác với nhịp dựng hình.

### Những phần có thể dùng chung

- Quy tắc thắng thua, tính điểm và quản lý nhiệm vụ.
- Trạng thái màn chơi, tạm dừng, chơi lại và lưu tiến trình.
- Dữ liệu cấu hình vật phẩm, độ khó hoặc thời lượng.
- Quy tắc phát sự kiện, chẳng hạn `ItemCollected` hoặc `LevelCompleted`.

### Những phần thường cần một lớp thích nghi

| Hệ thống | Trường hợp mặt phẳng | Trường hợp không gian |
| --- | --- | --- |
| Ý định di chuyển | Hai thành phần trên mặt phẳng đã chọn. | Hướng tương đối camera, ràng buộc mặt đất hoặc ba thành phần cho bay tự do. |
| Chọn đối tượng | Biến con trỏ về không gian chơi và truy vấn vùng phù hợp. | Tạo tia từ camera và chọn giao điểm hợp lệ. |
| Kiểm tra tiếp xúc | Đo khoảng cách hoặc kiểm tra collider theo mô hình 2D. | Đo đủ thành phần cần thiết hoặc dùng hệ va chạm 3D. |
| Thể hiện | Sprite, animation 2D, lớp vẽ. | Mesh, vật liệu, animation 3D, quan hệ che khuất. |
| Camera | Khung nhìn, cuộn, zoom, biên bản đồ. | Thêm lựa chọn phép chiếu, xoay, che khuất và va chạm camera. |

Tách luật thu thập vật phẩm khỏi cách vẽ sprite hoặc mesh giúp thử nhiều kiểu thể hiện mà không viết lại toàn bộ luật. Tuy nhiên, không nên xây dựng một framework hỗ trợ mọi kiểu game trước khi có nguyên mẫu chứng minh nhu cầu.

## 7. Hiệu năng và kiểm thử

### 7.1. Không xếp hạng chi phí chỉ bằng nhãn 2D hay 3D

Một cảnh 2D có nhiều lớp ảnh lớn trong suốt có thể làm GPU phải xử lý lặp lại cùng vùng màn hình. Một cảnh 3D ít vật thể, vật liệu đơn giản và camera cố định có thể nhẹ hơn cảnh đó trên thiết bị cụ thể.

Các nhóm chi phí cần xem xét:

| Nhóm | Ví dụ trong 2D | Ví dụ trong 3D |
| --- | --- | --- |
| CPU | Logic nhiều đối tượng, cập nhật animation, truy vấn va chạm. | Logic tương tự, thêm các hệ thống chuyển động hoặc mô phỏng không gian cần thiết. |
| GPU | Diện tích ảnh trong suốt chồng lớp, shader, số lần đổi trạng thái vẽ. | Hình học, vật liệu, ánh sáng, bóng, hiệu ứng hậu kỳ. |
| Bộ nhớ | Texture lớn, nhiều khung animation, dữ liệu màn chơi. | Texture, mesh, dữ liệu animation, bản đồ và các tài nguyên khác. |
| Sản xuất nội dung | Số khung, số hướng, độ phân giải và số biến thể. | Số mô hình, vật liệu, bộ xương, animation và mức chi tiết. |

Mục tiêu 60 khung hình/giây tương ứng khoảng `1000 / 60 ≈ 16,67 ms` cho một khoảng khung hình. Đây chỉ là phép đổi đơn vị để hình dung ngân sách, không phải cam kết rằng mọi thiết bị phải hoặc sẽ đạt 60 FPS. Cần đo thời gian từng nhóm công việc trên thiết bị mục tiêu và kiểm tra các khung hình chậm, không chỉ nhìn FPS trung bình.

### 7.2. Kiểm thử phải phản ánh số bậc tự do thực tế

Đối với 2D, hãy kiểm tra ít nhất:

- Đi chéo không nhanh hơn đi thẳng nếu đó là ý đồ điều khiển.
- Nhân vật không kẹt ở mép tile và không lọt qua vùng va chạm.
- Thứ tự vẽ không làm nhân vật bị che sai.
- Tỷ lệ màn hình khác không làm mất thông tin quan trọng.

Đối với 3D, bổ sung các tình huống như:

- Cùng tọa độ ngang nhưng khác độ cao không bị coi nhầm là cùng vị trí.
- Camera gần tường, dưới vật cản hoặc khi nhân vật lên xuống dốc.
- Hướng di chuyển sau khi camera xoay.
- Mục tiêu ở trước, sau, trên và dưới nhân vật.
- Mô hình không bị nhân đôi tỷ lệ hoặc đổi hướng sau import.

Với một game có chuyển động 2D nhưng hình ảnh 3D, phải kiểm tra cả ràng buộc mặt phẳng lẫn các vấn đề trình bày của camera 3D. Nhãn “lai” không giảm nghĩa vụ kiểm thử.

## 8. Ví dụ hoàn chỉnh: cùng luật thu thập, hai không gian

### 8.1. Mục tiêu và giới hạn nguyên mẫu

Ta cần kiểm chứng quy tắc: **một vật phẩm chỉ được thu thập nếu khoảng cách giữa tâm người chơi và tâm vật phẩm không vượt quá bán kính tương tác**.

Hai biến thể:

1. **Mặt phẳng 2D:** nhân vật có vị trí `(x, y)` và di chuyển trên mặt phẳng.
2. **Không gian 3D:** nhân vật bay có vị trí `(x, y, z)`, chủ động di chuyển cả theo độ cao. Đây không phải mô hình nhân vật đi bộ chịu trọng lực.

Quy ước chung của ví dụ:

- Khoảng cách dùng đơn vị thế giới; tốc độ 2 đơn vị/giây.
- Bán kính tương tác là 0,25 đơn vị.
- Vectơ đầu vào chỉ biểu thị hướng, không biểu thị mức nghiêng cần analog.
- Mỗi lần cập nhật nhận `dt` từ 0 đến 1 giây để dễ kiểm chứng bằng các bước rời rạc.
- Thu thập được kiểm tra tại vị trí cuối bước; ví dụ không có va chạm tường, trọng lực, camera hay dựng hình.

Giới hạn cuối cùng rất quan trọng: đây là nguyên mẫu **logic không gian và luật**, chưa phải bộ điều khiển nhân vật dùng trực tiếp cho sản phẩm. Với bước lớn và vật thể di chuyển nhanh, việc chỉ xét vị trí cuối có thể bỏ qua vật phẩm đi ngang qua giữa bước; hệ thống hoàn chỉnh cần bước mô phỏng phù hợp hoặc phép kiểm tra quét.

### 8.2. Mã JavaScript tự chứa

Chạy toàn bộ khối mã trong môi trường JavaScript hỗ trợ cú pháp hiện đại, chẳng hạn console của trình duyệt hoặc Node.js. Mã không phụ thuộc engine và không tải tài nguyên ngoài.

```javascript
"use strict";

const SPEED = 2;
const PICKUP_RADIUS = 0.25;

function checkVector(values, dimensions, name) {
  if (!Array.isArray(values) || values.length !== dimensions ||
      !values.every(Number.isFinite)) {
    throw new Error(`${name}: số chiều hoặc thành phần không hợp lệ`);
  }
}

function distance(a, b) {
  return Math.hypot(...a.map((value, i) => value - b[i]));
}

function createGame(dimensions, itemPosition) {
  if (dimensions !== 2 && dimensions !== 3) {
    throw new Error("Ví dụ chỉ hỗ trợ không gian 2D hoặc 3D");
  }
  checkVector(itemPosition, dimensions, "itemPosition");
  return {
    dimensions,
    position: Array(dimensions).fill(0),
    itemPosition: itemPosition.slice(),
    collected: false,
    score: 0
  };
}

function update(game, inputDirection, dt) {
  checkVector(inputDirection, game.dimensions, "inputDirection");
  if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
    throw new Error("dt phải nằm trong [0, 1] giây");
  }

  const magnitude = Math.hypot(...inputDirection);
  const direction = magnitude > 0
    ? inputDirection.map(value => value / magnitude)
    : inputDirection.map(() => 0);

  game.position = game.position.map(
    (value, i) => value + direction[i] * SPEED * dt
  );

  if (!game.collected &&
      distance(game.position, game.itemPosition) <= PICKUP_RADIUS) {
    game.collected = true;
    game.score += 1;
  }
}

function expect(condition, message) {
  if (!condition) throw new Error(message);
}

// 2D: đi từ (0, 0) đến đúng vật phẩm (2, 0).
const flat = createGame(2, [2, 0]);
update(flat, [1, 0], 1);
expect(flat.collected && flat.score === 1, "2D phải thu thập được");

// 3D: cùng x, z nhưng vật phẩm vẫn cao hơn nhân vật 1 đơn vị.
const space = createGame(3, [2, 1, 0]);
update(space, [1, 0, 0], 1);
expect(!space.collected, "Không được bỏ qua khác biệt độ cao");

// Nhân vật bay lên 1 đơn vị rồi mới chạm vật phẩm.
update(space, [0, 1, 0], 0.5);
expect(space.collected && space.score === 1, "3D phải thu thập sau khi bay lên");
update(space, [0, 0, 0], 0);
expect(space.score === 1, "Không được tính điểm lặp cho cùng vật phẩm");

// Chuẩn hóa hướng giữ tốc độ đi chéo bằng tốc độ đi thẳng.
const diagonal = createGame(2, [20, 20]);
update(diagonal, [1, 1], 1);
expect(Math.abs(distance([0, 0], diagonal.position) - SPEED) < 1e-9,
       "Đi chéo không được tăng tốc độ");

// Không có đầu vào phải đứng yên, không tạo giá trị NaN.
const idle = createGame(3, [10, 10, 10]);
update(idle, [0, 0, 0], 1);
expect(idle.position.every(value => value === 0), "Đứng yên phải giữ vị trí");

console.log("PASS: 2D thu thập; 3D xét độ cao; điểm không lặp; tốc độ ổn định.");
```

### 8.3. Vì sao thiết kế như vậy?

**Thứ nhất, luật thu thập không phụ thuộc loại hình ảnh.** `collected` và `score` có thể phát sự kiện cho sprite, mô hình 3D, âm thanh hoặc giao diện. Một lần đổi đồ họa không buộc phải đổi cách tính điểm.

**Thứ hai, phép đo khoảng cách phải dùng đủ số chiều của luật.** Biến thể 3D ở ví dụ có bay tự do và vật phẩm ở trên cao, nên bỏ thành phần Y sẽ tạo ra hành vi sai. Nếu đổi thiết kế sang bàn chơi phẳng, ta phải mô tả lại quy tắc thay vì âm thầm bỏ một thành phần.

**Thứ ba, chuẩn hóa hướng xử lý một lỗi chung cho cả hai không gian.** Vectơ `(1, 1)` có độ dài lớn hơn `(1, 0)`. Khi dùng chúng trực tiếp làm vận tốc, đi chéo sẽ nhanh hơn. Với cần analog, không nên luôn chuẩn hóa mọi đầu vào khác 0 như ví dụ này vì sẽ mất mức điều khiển chậm; khi đó cần giữ cường độ theo thiết kế.

**Thứ tư, trạng thái vật phẩm ngăn tính điểm nhiều lần.** Nếu mỗi khung hình đều tăng điểm khi người chơi còn ở trong bán kính, số điểm sẽ phụ thuộc thời gian đứng lại và nhịp cập nhật. Cờ `collected` biến việc thu thập thành một sự kiện xảy ra một lần.

### 8.4. Từ nguyên mẫu logic đến hai bản chơi thử

| Hạng mục | Bản chơi thử 2D | Bản chơi thử 3D |
| --- | --- | --- |
| Thể hiện người chơi | Một hình tròn hoặc sprite. | Một khối cầu hoặc mô hình đơn giản. |
| Camera | Cố định, hiển thị mặt phẳng chơi. | Cố định trước để quan sát đủ khoảng không có vật phẩm. |
| Điều khiển | Hai hướng thành phần trên mặt phẳng. | Hai hướng ngang và một thao tác lên/xuống cho nhân vật bay. |
| Cách báo vật phẩm trên cao | Không áp dụng khi luật không có độ cao. | Bóng chiếu hoặc đường chỉ độ cao, nếu người chơi khó nhận ra vị trí. |
| Kiểm tra luật | Đúng khoảng cách phẳng và thu thập một lần. | Đúng khoảng cách không gian và thu thập một lần. |
| Câu hỏi chơi thử | Người chơi có đoán được lúc nào sẽ chạm vật phẩm không? | Người chơi có phân biệt được “đang ở ngay dưới” với “đã chạm” không? |

Chỉ khi quy tắc và khả năng đọc tình huống đã đạt yêu cầu mới tăng số lượng vật phẩm, thêm vật cản hoặc thay tài nguyên đại diện bằng tài nguyên hoàn thiện.

## 9. Chọn hướng triển khai cho một dự án nhỏ

Không dùng một bảng điểm “2D tốt hơn 3D” cho mọi dự án. Hãy chọn theo rủi ro quan trọng nhất của trải nghiệm.

### Bước 1: Nêu giả thuyết trải nghiệm

Ví dụ:

- “Người chơi thấy thú vị khi dự đoán chuỗi di chuyển trên lưới.”
- “Người chơi thích khám phá một vật thể từ nhiều góc và nhận ra lối đi bị che.”
- “Người chơi cần cảm nhận độ cao và chiều sâu khi điều khiển vật thể bay.”

Hai giả thuyết sau phụ thuộc rõ hơn vào cách tổ chức không gian và camera; nguyên mẫu phẳng có thể chưa kiểm chứng đúng điều cần học.

### Bước 2: Chọn biểu diễn tối thiểu còn giữ được giả thuyết

Nếu rủi ro nằm ở thứ tự hành động và tính điểm, một nguyên mẫu 2D hoặc giao diện đơn giản có thể đủ. Nếu rủi ro nằm ở định hướng trong phòng, hãy làm một cảnh 3D bằng các khối cơ bản trước, thay vì xây cả bộ tài nguyên hoàn chỉnh.

### Bước 3: Đối chiếu năng lực sản xuất

Đặt câu hỏi cụ thể: đội ngũ có thể tạo bao nhiêu animation, vật liệu hoặc màn chơi trong một vòng thử nghiệm? Đã có quy ước kích thước và công cụ import chưa? Có người chịu trách nhiệm camera và khả năng đọc không gian không?

Không chọn 2D vì tưởng rằng sẽ không cần mỹ thuật, và không chọn 3D vì cho rằng mọi mô hình mua sẵn đều ghép được với nhau. Sự nhất quán của bộ tài nguyên và khối lượng tích hợp quan trọng hơn số lượng tài nguyên có sẵn.

### Bước 4: Chốt một lát cắt kiểm chứng được

Một lát cắt nhỏ có thể gồm một khu vực, một nhân vật, một hành động chính, một điều kiện thắng và một phản hồi âm thanh. Đặt điều kiện đạt trước khi xây thêm:

- Người chơi mới nhận ra vật có thể tương tác mà không cần người hướng dẫn chỉ tay.
- Hành động có kết quả nhất quán ở nhịp cập nhật dự kiến.
- Camera không che mất mục tiêu trong đường đi đã định.
- Thời gian khung hình được đo trên thiết bị đích phù hợp với ngân sách đã đặt.

Đây là tiêu chí cho nguyên mẫu cụ thể, không phải bằng chứng rằng toàn bộ sản phẩm đã hoàn tất.

## Lỗi thường gặp và cách sửa

| Cách hiểu sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Có phối cảnh thì toàn bộ luật phải là 3D. | Mô phỏng thêm độ sâu không cần thiết, khó giữ nhân vật trên mặt phẳng. | Ghi riêng bậc tự do của luật, mô hình vật lý và camera. |
| Dùng sprite nghĩa là không có bài toán che khuất. | Thứ tự vẽ làm nhân vật đi trước hoặc sau đồ vật sai. | Xác định quy tắc lớp vẽ và điểm dùng để sắp xếp. |
| Hình thấy chạm nhau thì collider chắc chắn đã chạm. | Người chơi nhận phản hồi không khớp hình ảnh. | Quan sát vùng va chạm và điều chỉnh theo trải nghiệm mong muốn. |
| Thêm tọa độ Z là hoàn thành việc chuyển sang 3D. | Điều khiển, camera và kiểm tra khoảng cách còn theo giả định cũ. | Thiết kế lại giao diện giữa đầu vào, không gian chơi và cách trình bày. |
| Game 2D luôn nhẹ hơn game 3D. | Bỏ qua texture, ảnh trong suốt và số lượng đối tượng. | Đo CPU, GPU và bộ nhớ của cảnh đại diện trên thiết bị đích. |
| Vật phẩm trùng tọa độ ngang thì đủ gần. | Nhặt được vật phẩm ở tầng trên hoặc dưới ngoài ý đồ. | Chọn phép đo theo luật: mặt phẳng, không gian hoặc quan hệ tầng rõ ràng. |

## Bài thực hành

1. **Viết bản mô tả không gian:** Một nguyên mẫu đi cảnh dùng mô hình 3D, người chơi chỉ chạy trái/phải và nhảy; nhóm muốn giữ kích thước biểu kiến nhân vật không đổi khi nhân vật chạy. Hãy chốt mặt phẳng di chuyển, phép chiếu camera, hệ collider và cách ngăn nhân vật rời mặt phẳng. Đầu ra là bốn quyết định rõ ràng cùng lý do, không chỉ một nhãn “2.5D”.
2. **Đọc tình huống độ cao:** Trong hệ trục Y hướng lên, người chơi ở `(1, 0, 2)`, vật phẩm ở `(1, 2, 2)`, bán kính thu thập là 0,5. Tính khoảng cách theo mặt đất XZ và khoảng cách không gian. Nêu kết quả thu thập nếu luật chỉ xét mặt đất, rồi đối chiếu với luật của nhân vật bay có tính độ cao.
3. **Kiểm chứng giới hạn phép kiểm tra cuối bước:** Dùng quy ước của nguyên mẫu, nhân vật 2D bắt đầu ở `(0, 0)`, hướng đầu vào `(1, 0)`, tốc độ 2 đơn vị/giây, `dt = 1` giây; vật phẩm ở `(1, 0)`, bán kính thu thập 0,25. Tính vị trí cuối, khoảng cách từ hai đầu bước đến vật phẩm và kết quả của hàm `update`. Nếu thiết kế muốn thu thập khi đường di chuyển đi qua bán kính vật phẩm, hãy nêu một phép kiểm tra thay thế và điều kiện để không cộng điểm lặp. Không cần triển khai engine vật lý.
4. **Lập kế hoạch một nhân vật 2D:** Nhân vật có 5 trạng thái, mỗi trạng thái 6 khung, được vẽ riêng cho 4 hướng. Tính số khung dự kiến. Đội ngũ chỉ đủ thời gian vẽ 80 khung cho nguyên mẫu; đề xuất một thay đổi đưa số khung xuống trong giới hạn này, tính lại tổng và nêu rõ thay đổi ảnh hưởng tới luật chơi hay chỉ tới cách thể hiện. Ghi một điều cần kiểm tra khi chơi thử phương án đó.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Một cấu hình nhất quán:** Chọn mặt phẳng XY, X cho chạy và Y cho độ cao; dùng camera trực giao cố định để kích thước biểu kiến không đổi do khoảng cách. Chọn collider và mô phỏng 3D cho toàn bộ vật thể tương tác; khóa chuyển động theo Z và các trục xoay không cần thiết, đồng thời giữ các collider cùng vùng chiều sâu tương tác. Như vậy hình ảnh vẫn dùng mô hình 3D nhưng luật chạy/nhảy chỉ có hai bậc tự do. Một giải pháp khác vẫn có thể đúng nếu mô tả đầy đủ cầu nối giữa hệ va chạm và hình ảnh, không giả định hai hệ vật lý tự phối hợp.
2. **Khoảng cách mặt đất là 0; khoảng cách không gian là 2 đơn vị.** Hai vị trí có cùng X và Z nên luật chỉ xét XZ cho phép thu thập, vì `0 ≤ 0,5`. Với nhân vật bay và luật đo đủ ba chiều, vật phẩm chưa được thu thập, vì `2 > 0,5`. Không thể dùng độ cao nhìn thấy để tự kết luận nếu chưa biết luật coi độ cao là dữ kiện hay trang trí.
3. **Cuối bước nhân vật ở `(2, 0)`; khoảng cách ở cả đầu và cuối đều là 1.** Hàm `update` chỉ xét cuối bước nên trả trạng thái chưa thu thập, dù đường đi chứa điểm `(1, 0)`. Với luật thu thập trên cả đường đi, kiểm tra khoảng cách ngắn nhất từ tâm vật phẩm đến đoạn nối vị trí cũ và mới; trong ca này khoảng cách bằng 0 nên đạt bán kính 0,25. Chỉ phát sự kiện và tăng điểm khi `collected` còn sai, rồi đặt nó thành đúng. Chia bước nhỏ có thể giảm nguy cơ bỏ sót nhưng một bước cố định tùy ý không tự bảo đảm phát hiện mọi vật phẩm nhỏ ở mọi tốc độ.
4. **Kế hoạch ban đầu có `5 × 6 × 4 = 120` khung.** Một phương án là giữ đủ 5 trạng thái và 4 hướng nhưng dùng 4 khung cho mỗi trạng thái/hướng: `5 × 4 × 4 = 80`. Luật chạy, nhảy và tương tác chưa đổi; độ mượt và khả năng phân biệt tư thế có thể giảm. Cần chơi thử xem người mới còn nhận ra điểm bắt đầu/kết thúc hành động quan trọng không. Nếu đề xuất chỉ vẽ 2 hướng rồi lật ảnh, phải kiểm tra chi tiết bất đối xứng; đây không phải thay đổi miễn phí cho mọi nhân vật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một game dùng camera trực giao vẫn có thể cần mô phỏng 3D?
2. Khi thay sprite bằng mesh mà giữ nguyên luật thu thập, phần nào có thể dùng lại và phần nào phải kiểm tra lại?
3. Vì sao nhân vật đi bộ trong thế giới 3D không đồng nghĩa với việc người chơi chủ động điều khiển tự do cả ba trục?
4. Điều gì có thể sai nếu dùng tọa độ con trỏ theo điểm ảnh làm vị trí thế giới sau khi camera zoom?
5. Vì sao không thể kết luận một cảnh 2D nhẹ hơn một cảnh 3D chỉ bằng cách đếm số chiều?
6. Trong ví dụ, vì sao chuẩn hóa mọi hướng khác 0 phù hợp với đầu vào chỉ hướng nhưng có thể sai với cần analog?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Phép chiếu chỉ quyết định cách nhìn, không quyết định dữ liệu luật chơi.** Vật thể 3D vẫn có độ sâu, có thể che nhau, nằm khác tầng và va chạm theo ba chiều khi được camera trực giao trình bày.
2. **Có thể giữ lại trạng thái thu thập, điểm và sự kiện kết quả.** Cần kiểm tra lại tỷ lệ, vị trí hiển thị, collider, camera và cách thể hiện phản hồi; mesh mới nhìn thấy chạm vật phẩm không bảo đảm phép kiểm tra của luật đã chạm.
3. **Các bậc tự do điều khiển và mô phỏng khác nhau.** Người chơi có thể chỉ chọn hướng trên mặt đất, còn độ cao do địa hình, trọng lực hoặc thao tác nhảy có giới hạn quyết định. Nhân vật bay tự do mới là một lựa chọn khác, không phải mặc định của mọi game 3D.
4. **Vị trí đích có thể lệch khỏi vật mà người chơi nhìn thấy.** Zoom thay đổi quan hệ giữa điểm ảnh và đơn vị thế giới; phải biến đổi qua camera. Trong 3D, còn cần xác định giao điểm của tia camera với bề mặt hoặc đối tượng hợp lệ.
5. **Chi phí phụ thuộc công việc thực tế.** Ảnh lớn trong suốt chồng lớp, texture, shader và số đối tượng có thể khiến cảnh 2D tốn kém. Phải đo CPU, GPU và bộ nhớ trên thiết bị đích với cảnh đại diện; nhãn 2D/3D không thay thế số đo.
6. **Chuẩn hóa bỏ độ lớn đầu vào.** Hai vectơ viết theo mảng JavaScript `[0.2, 0]` và `[1, 0]` đều thành cùng hướng đơn vị `[1, 0]`, khiến nghiêng nhẹ chạy nhanh như nghiêng hết. Đầu vào analog thường cần giữ cường độ có chủ đích sau khi xử lý vùng chết và giới hạn độ lớn; đầu vào chỉ hướng của ví dụ không có thông tin này.

</details>

## Checklist trước khi xuất bản

- [ ] Mô tả riêng số chiều của luật, dữ liệu mô phỏng và hình ảnh; không chỉ ghi nhãn “2.5D”.
- [ ] Ghi rõ trục lên, mặt phẳng chuyển động và đơn vị thế giới cho từng biến thể.
- [ ] Chọn phép chiếu camera và kiểm tra mục tiêu vẫn đọc được khi đổi tỷ lệ màn hình.
- [ ] Xác định một hệ collider nhất quán cho các vật cần tương tác; không mặc định collider 2D chạm được collider 3D.
- [ ] Kiểm chứng ca cùng tọa độ mặt đất nhưng khác độ cao bằng đúng phép đo mà luật quy định.
- [ ] Chạy nguyên mẫu và xác nhận đi chéo không nhanh hơn đi thẳng, đầu vào 0 không sinh `NaN`.
- [ ] Xác nhận một vật phẩm chỉ cộng điểm một lần khi gọi cập nhật lặp hoặc `dt = 0`.
- [ ] Ghi rõ phép kiểm tra cuối bước chưa phát hiện đầy đủ tương tác trên đường di chuyển; không trình bày nguyên mẫu như bộ điều khiển sản phẩm.
- [ ] Tính ngân sách khung animation hoặc tài nguyên 3D theo phạm vi thực tế, kèm giả định tái sử dụng.
- [ ] Khi báo hiệu năng, có cảnh đại diện và thiết bị đích được nêu; tách số đo thật khỏi ngân sách hoặc ước tính.
- [ ] Đối chiếu đủ 4 lời giải thực hành và 6 đáp án tự kiểm tra, giữ chúng trong các khối đáp án có thể thu gọn.

## Tổng kết

2D và 3D không phải hai cấp độ chất lượng. Chúng là các lựa chọn về không gian tương tác, biểu diễn và quy trình sản xuất. Phần lớn luật chơi và vòng lặp phản hồi vẫn có cấu trúc tương tự, nhưng camera, tọa độ, va chạm, tài nguyên và kiểm thử phải khớp với bậc tự do thực tế của trò chơi.

Khi bắt đầu một module hoặc nguyên mẫu, hãy viết rõ: người chơi được làm gì, trạng thái được lưu trong không gian nào, camera cho thấy gì và đội ngũ cần tạo những tài nguyên nào. Một mô tả cụ thể như vậy hữu ích hơn câu “làm 2D cho dễ” hay “làm 3D cho đẹp”.

## Tài liệu tham khảo

- [Unity Manual: 2D and 3D projects](https://docs.unity3d.com/Manual/2Dor3D.html): Đối chiếu các cách kết hợp 2D, 3D, camera trực giao và lối chơi bị giới hạn vào mặt phẳng.
- [Godot: Introduction to 2D](https://docs.godotengine.org/en/stable/tutorials/2d/introduction_to_2d.html): Tra cứu nhóm công cụ và quy trình làm việc dành riêng cho cảnh 2D.
- [Godot: Introduction to 3D](https://docs.godotengine.org/en/stable/tutorials/3d/introduction_to_3d.html): Tra cứu không gian làm việc, quy ước tọa độ và quy mô tài nguyên 3D của Godot.
