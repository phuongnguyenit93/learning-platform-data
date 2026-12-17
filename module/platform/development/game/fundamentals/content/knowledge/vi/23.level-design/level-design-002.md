# Dựng màn bằng hình khối đơn giản trước khi hoàn thiện hình ảnh

> **Trọng tâm bài học:** Dùng blockout để kiểm tra một giả thuyết về không gian chơi bằng nhân vật, camera và quy tắc đang có. Một hành lang nhìn rộng trong cửa sổ biên tập chưa chắc đi qua được; một bản dựng đẹp chưa chắc đã chứng minh đúng điều cần học.
>
> **Nguyên tắc cốt lõi:** Chốt đơn vị, kích thước va chạm và phép thử trước; dựng hình đơn giản; đo trong bản chạy; sửa có lý do. Chỉ chuyển sang hoàn thiện hình ảnh khi đội ngũ biết những gì đã được kiểm chứng và những gì vẫn còn là giả định.

## Mục tiêu học tập

Sau khi thực hiện bài, bạn có thể:

1. Viết một giả thuyết blockout có đầu vào, điều kiện chấp nhận và bằng chứng cần thu.
2. Định nghĩa rõ mét, trục tọa độ, chiều cao đầy đủ của capsule, bán kính và khoảng dư thiết kế.
3. Dựng sàn, tường, cổng, bệ và dốc bằng các khối ít chi tiết nhưng giữ được chức năng chơi.
4. Ước lượng khoảng trống, thời gian di chuyển, độ dốc và khoảng nhảy, đồng thời nêu giới hạn của từng công thức.
5. Phân biệt tuyến mẫu bị chặn, không tìm thấy tuyến trên lưới mẫu và toàn bộ màn không thể hoàn thành.
6. Tổ chức vòng thử–sửa và bàn giao cho họa sĩ mà không vô tình đổi va chạm, tầm nhìn hoặc phiên bản cấu hình.

Bài học dùng nhà kính ảo nơi một robot mang khay hạt giống từ cửa vào đến bàn làm việc rồi ra cổng. Không có mô phỏng công trình thật. Mọi kích thước là thông số cho trò chơi ví dụ, không phải quy chuẩn xây dựng hay một bộ “kích thước chuẩn” áp dụng cho mọi game.

Các phép tính và chương trình JavaScript ở đây là mô hình học tập tự chứa. Chúng chạy được bằng Node.js, kiểm tra dữ liệu, bao hình học và tuyến mẫu trên mặt phẳng. Chúng **không chạy engine, không dựng ảnh, không thay thế capsule sweep của bộ vật lý, và không đo trải nghiệm của người chơi thật**. Phân biệt này là một phần của kỹ năng làm blockout, không phải ghi chú có thể bỏ qua.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết vector, đoạn thẳng, hộp bao và ý nghĩa của va chạm; biết mở một cảnh thử trong engine đã chọn. Để chạy phần số học, chỉ cần Node.js và khả năng đọc JavaScript cơ bản. Không cần tài nguyên mỹ thuật, animation hoàn chỉnh, máy chủ mạng hay hệ thống sinh màn.

Nếu controller chưa ổn định, vẫn có thể dựng cảnh thăm dò, nhưng phải gắn nhãn rõ “thử giả thuyết với profile tạm”. Đừng dùng kết quả của nhân vật tạm để khóa kích thước cho một nhân vật cuối cùng chưa được xác định.

## 2. Blockout là một thí nghiệm có thể bỏ, không phải tác phẩm cần bảo vệ

**Blockout**, **greybox** và **whitebox** thường được dùng cho bản dựng không gian bằng hình học đơn giản. Tên màu không quan trọng. Điều quan trọng là sửa một cửa, kéo một phòng hoặc bỏ một nhánh đường phải rẻ hơn nhiều so với khi tất cả đã có vật liệu, đồ trang trí và ánh sáng hoàn thiện.

Một khối hộp có thể đại diện cho:

- Tường thực sự chặn robot.
- Chậu cây có va chạm nhưng chưa có lá.
- Thể tích dành chỗ cho một tài nguyên chưa được làm.
- Dấu đánh dấu bàn thao tác, không chặn di chuyển.
- Thể tích kiểm tra camera, không phải vật thể người chơi nhìn thấy.

Nếu cả năm loại đều giống nhau và không được đặt tên, bản blockout tạo thêm sự mơ hồ thay vì giảm nó. Vì vậy, “đơn giản về hình ảnh” cần đi cùng “rõ về vai trò”.

Tài liệu Geometry Brush của Epic mô tả việc dùng hình học thô để thử bố cục, thử cách chơi, lặp lại rồi thay dần bằng mesh hoàn thiện; công cụ brush không được khuyến nghị là phương pháp cuối cùng cho mọi màn. Bài này dùng ý tưởng thử trước–hoàn thiện sau, không yêu cầu bạn chọn BSP hay engine cụ thể. [Nguồn: Epic, Geometry Brush Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/geometry-brush-actors-in-unreal-engine).

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Blockout giúp trả lời thế nào? | Bằng chứng chưa đủ |
| --- | --- | --- |
| Robot có lọt cổng không? | Dùng collider thật, chạy từ hai phía và góc lệch | Một ảnh nhìn từ trên xuống |
| Người chơi có biết đi đâu không? | Chạy bằng camera chơi, quan sát quyết định đầu tiên | Đường màu chỉ có trong editor |
| Thay chậu thô bằng cây thật có phá màn không? | So bao va chạm, kiểm tra che khuất và chạy lại | Mesh mới có cùng tên file |

Không gom ba câu hỏi thành một câu “màn đã ổn chưa?”. Một thay đổi có thể làm tốt câu thứ nhất và làm xấu câu thứ hai. Ví dụ, mở rộng cổng giúp đi qua dễ hơn nhưng làm mất vai trò của cổng như điểm nén không gian; thêm giàn cây khiến đường đi hấp dẫn hơn nhưng che bàn làm việc.

### 2.2. Đừng dựng vượt quá câu hỏi đang cần trả lời

Nếu câu hỏi là độ rộng cửa, bạn chưa cần làm hệ thống thời tiết. Nếu câu hỏi là góc quay ở ngã rẽ, chỉ dùng bản vẽ phẳng sẽ thiếu bằng chứng. Nếu câu hỏi là người chơi có nhìn thấy mục tiêu, ánh sáng thử cần đủ gần với ý định cuối để đối tượng không chỉ nổi bật nhờ vật liệu phát sáng tạm thời.

Một bản blockout hữu ích có thể “xấu” và vẫn có ánh sáng đọc hình, nhãn đo, khung tham chiếu kích thước. Nó không cần đơn sắc tuyệt đối. Tuy nhiên, màu hoặc nhãn debug không được trở thành cách duy nhất để tìm đường nếu chúng sẽ bị bỏ khi hoàn thiện.

## 3. Chốt hợp đồng đo trước khi kéo khối

### 3.1. Profile chuyển động là đầu vào, không phải hệ quả của căn phòng

Ví dụ nhà kính dùng hợp đồng sau:

| Đại lượng | Giá trị | Ý nghĩa chính xác |
| --- | ---: | --- |
| Đơn vị thiết kế | m | Một đơn vị trong mô hình số tương ứng một mét ảo |
| Trục đứng | +Y | Mặt sàn kiểm tra là Y = 0 |
| Mặt bằng | XZ | Bản đồ nhìn từ trên xuống nằm trên hai trục này |
| Bán kính collider | 0,35 m | Bán kính phần ngang của robot đứng |
| Chiều cao collider | 1,80 m | Chiều cao đầy đủ, gồm cả hai đầu capsule |
| Khoảng dư bên | 0,10 m mỗi bên | Chính sách kiểm tra của bài, không phải skin width của engine |
| Khoảng dư trên đầu | 0,15 m | Chính sách đứng dưới vật cản trên cao |
| Vận tốc tối đa | 4 m/s | Không mặc định đạt ngay từ trạng thái đứng |
| Gia tốc | 12 m/s² | Mô hình tăng tốc tuyến tính trên đường thẳng |
| Độ lớn giảm tốc | 16 m/s² | Dùng khi phanh về 0 |
| Vận tốc nhảy ban đầu | 6 m/s | Chỉ dùng trong ước lượng nhảy phụ trợ |
| Gia tốc trọng trường | 18 m/s² | Hướng xuống, không có lực cản trong ước lượng |
| Góc dốc thử | dưới 35° | Giả định controller, phải kiểm tra trong engine |

Giá trị này được chọn cho ví dụ. Việc robot cao 1,8 m không có nghĩa mọi nhân vật trong game phải có kích thước đó.

Godot định nghĩa chiều cao của CapsuleShape3D là chiều cao đầy đủ gồm hai bán cầu; đó không phải chiều dài riêng của đoạn trụ. Các engine hay công cụ khác có thể dùng tham số bán chiều cao hoặc đoạn trụ. Khi đổi công cụ, cần đổi theo định nghĩa, không chỉ chép số 1,8 sang ô có chữ “height”. [Nguồn: Godot 4.5, CapsuleShape3D](https://docs.godotengine.org/en/4.5/classes/class_capsuleshape3d.html).

### 3.2. Đơn vị hiển thị và dữ liệu runtime không tự động giống nhau

Bảng thiết kế của bài dùng mét. Khi đưa vào engine, chọn một chỗ chịu trách nhiệm chuyển đổi. Ví dụ, tài liệu Unreal ghi đơn vị chiều dài mặc định là centimet; cổng rộng 1,2 m trong bảng tương ứng 120 cm nếu dự án giữ quy ước đó. Đừng đổi vị trí mà quên đổi bán kính, khoảng dư, vận tốc hoặc gia tốc trong đoạn mã tự viết. [Nguồn: Epic, Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine).

Một quy trình kiểm tra đơn vị ngắn:

1. Đặt khối tham chiếu có kích thước đã biết.
2. Đặt collider nhân vật cạnh khối, không chỉ mesh nhân vật.
3. Đo khoảng cách giữa hai điểm trong cảnh.
4. Chạy một bài thử di chuyển có đầu vào và thời gian xác định.
5. So dữ liệu đo với giá trị trong profile.
6. Ghi phiên bản controller và đơn vị cùng kết quả.

Không sửa tỷ lệ toàn bộ cảnh để “nhìn vừa mắt” rồi giữ nguyên gravity, camera gần hoặc khoảng tương tác. Cách đó dễ tạo một bản dựng trông hợp lý nhưng các hệ thống không còn dùng cùng thang đo.

### 3.3. Phân biệt bốn khoảng dư

- **Khoảng dư thiết kế:** chừa đường đủ dễ đi theo ý định trò chơi.
- **Biên số học:** xử lý sai số dấu phẩy động trong bộ kiểm tra.
- **Thông số va chạm của controller:** safe margin, skin hoặc cách engine phục hồi giao nhau.
- **Khoảng dành cho camera:** thể tích camera cần dùng để nhìn và di chuyển.

Trong bài, khoảng dư bên 0,10 m là khoảng đầu tiên. Hằng EPS = 10⁻⁹ m trong chương trình là khoảng thứ hai. Chúng không thay cho các tham số còn lại.

Tăng EPS để làm một cổng bị chặn hoặc giảm safe margin của engine để “cứu” một cổng quá hẹp đều là cách sửa nhầm tầng. Đầu tiên phải quyết định bạn đang sửa hình học, chính sách dễ đi hay lỗi tích hợp.

## 4. Từ ý đồ không gian đến bộ hình khối nhỏ

### 4.1. Bộ kit tối thiểu cho nhà kính

| Khối | Dữ liệu cần có | Chức năng thử |
| --- | --- | --- |
| Sàn | Mặt trên, biên ngoài, collider | Diện tích đi và mốc cao độ |
| Tường | Độ dày, chiều cao, hai đầu | Chặn đường, che tầm nhìn, tạo cổng |
| Cổng | Mép trong, chiều cao thoáng, chiều dài đoạn hẹp | Thử lọt và quay hướng |
| Chậu thô | Bao va chạm, độ cao, vai trò | Tạo vật cản có lý do |
| Dầm | Mặt dưới và bao ngang | Thử khoảng đầu |
| Bệ | Mặt trên, cạnh và vùng tiếp cận | Thử lên/xuống, đọc cao độ |
| Dốc | Độ cao tăng, độ chạy ngang, chiều rộng | Thử góc, bám sàn và chuyển tiếp |
| Marker | ID, nhãn, có/không va chạm | Chỉ chỗ bàn làm việc hoặc đích |
| Vùng dành cho camera | Kích thước và vị trí tương đối | Phát hiện bố cục cần thử thêm |

Dùng một khối làm tường thử thì có thể sửa trực tiếp. Dùng nhiều bản sao thì nên có prefab/scene/asset nguồn với kích thước tham số rõ. Khi sửa nguồn, phải biết những vị trí nào đổi theo. Một bản sao bị kéo không đều có thể làm cửa ở phòng B khác cửa mẫu dù cùng tên.

### 4.2. Grid giúp lặp lại, không quyết định thiết kế thay bạn

Trong ví dụ, grid đặt khối có thể là 0,10 m hoặc 0,25 m tùy nhu cầu. Grid tìm đường mẫu trong chương trình cố định 0,25 m. Hai grid này có mục đích khác nhau.

- Grid đặt khối giảm khe hở và giúp ghép kit.
- Grid tìm đường lấy mẫu các vị trí tâm mà chương trình xem xét.
- Kích thước tile trong một công cụ dựng cảnh lại là hợp đồng riêng.

Đừng đưa một cửa đang rộng đúng ý về grid thô chỉ để dữ liệu “đẹp”. Cũng đừng hạ bước tìm đường từ 0,25 xuống 0,01 m mà không tính chi phí và mục đích.

GridMap của Godot hỗ trợ đặt mesh từ MeshLibrary theo ô và có thể gắn collision/navigation. Tài liệu cũng mô tả cấu trúc riêng của MeshLibrary; nó không phải công cụ đặt tùy ý mọi node theo grid. Nếu chọn công cụ này, hãy xác minh mesh, collider và dữ liệu navigation thực sự được xuất ra đúng vai trò. [Nguồn: Godot 4.5, Using GridMaps](https://docs.godotengine.org/en/4.5/tutorials/3d/using_gridmaps.html).

### 4.3. Đọc mặt trong, không chỉ kích thước tổng

Hai bức tường dày 0,20 m đặt hai bên đoạn đường có khoảng cách tâm 1,40 m không tạo lối thoáng 1,40 m. Nếu mỗi tường lấn vào 0,10 m thì khoảng trong chỉ còn 1,20 m.

Tương tự, một mesh cửa cao 2,4 m tính cả khung không có nghĩa khoảng thông bên dưới là 2,4 m. Trong bảng blockout, dùng riêng:

- Kích thước bao ngoài tài nguyên.
- Kích thước va chạm.
- Khoảng trống hữu ích.
- Khoảng dành cho animation và camera.
- Vị trí pivot/origin.

Khi tranh luận “cửa đang rộng bao nhiêu”, phải chỉ được hai mép nào đang được đo.

### 4.4. Bỏ chi tiết nhưng giữ thông tin chức năng

Một cầu thang tạm có thể dùng dốc cho collision và các bậc hộp cho hình ảnh. Tuy nhiên, phải ghi rõ controller được thử trên collider dốc, không phải trên từng bậc. Nếu bản cuối đổi sang va chạm từng bậc, đó là thay đổi gameplay cần kiểm tra lại.

Một giàn cây tạm có thể chỉ là các cột và một khối lá. Nhưng nếu lá cuối cùng sẽ che đường, khối lá cần xuất hiện đủ sớm trong thử camera, dù không có va chạm nhân vật. “Trang trí” không đồng nghĩa “không ảnh hưởng cách chơi”.

## 5. Các phép tính nhỏ giúp đặt câu hỏi đúng

Các công thức sau là công cụ chọn ứng viên để thử, không phải cam kết engine sẽ thực hiện đúng mọi trường hợp.

### 5.1. Khoảng ngang cho một nhân vật

Với bán kính r = 0,35 m và khoảng dư c = 0,10 m mỗi bên:

R = r + c = 0,45 m.

Một đoạn thẳng giữa hai mặt phẳng song song cần độ rộng lớn hơn 2R = 0,90 m theo chính sách bảo thủ của bài. Cổng rộng 1,20 m có dư tổng 0,30 m, tức dư thêm 0,15 m mỗi bên nếu tâm đi chính giữa.

Dư này không phải vùng có thể đặt tay nắm hoặc cành cây va chạm tùy ý. Nếu trang trí xâm nhập, phải tính lại khoảng thực tế.

Một nhân vật to hơn có r = 0,52 m, giữ c = 0,10 m, cần rộng hơn 1,24 m. Cổng 1,20 m cũ không còn đạt. Thay mesh nhân vật mà không đổi capsule thì kết quả số cũ có thể vẫn đạt, nhưng hình ảnh xuyên tường; đổi capsule mà không thử lại thì có thể không qua.

### 5.2. Khoảng đứng dưới dầm

Hồ sơ đứng yêu cầu:

H = chiều cao đầy đủ + khoảng dư đầu = 1,80 + 0,15 = 1,95 m.

Mặt dưới dầm ở 2,20 m có dư 0,25 m. Hạ xuống 1,90 m làm thiếu 0,05 m. Chương trình coi chạm biên là bị chặn nên đúng 1,95 m cũng không được chấp nhận.

Đây chỉ là kiểm tra một vật đứng trên mặt sàn Y = 0. Khi có dốc, bậc, nhảy, cúi, ngồi hoặc platform chuyển động, phải xét cao độ chân và hình dạng theo trạng thái. Đừng lấy 1,95 m như một “chiều cao cửa chuẩn” cho toàn bộ cảnh.

### 5.3. Đường dài không bằng thời gian đi

Nếu đi ngay ở 4 m/s trên đoạn 14 m, công thức L/v cho 3,5 s. Nhưng từ đứng yên, với gia tốc 12 m/s² và phanh 16 m/s²:

- Thời gian tăng tốc: 4/12 = 0,333333 s.
- Quãng tăng tốc: 4²/(2×12) = 0,666667 m.
- Thời gian phanh: 4/16 = 0,25 s.
- Quãng phanh: 4²/(2×16) = 0,50 m.
- Quãng chạy đều: 14 − 0,666667 − 0,50 = 12,833333 m.
- Tổng: 0,333333 + 12,833333/4 + 0,25 = 3,791667 s.

Đó vẫn chưa phải thời gian hoàn thành màn: chưa có đọc gợi ý, chỉnh camera, tương tác, lạc đường hay tốc độ bị giới hạn khi ôm cua.

Nếu robot dừng tại bàn sau 11 m, thao tác 2 s rồi đi tiếp 3 m và dừng ở đích, mô hình đường thẳng cho khoảng 6,083333 s. Không được cộng thêm tăng tốc/phanh tại mọi waypoint ghi chép nếu robot thật không dừng tại đó.

Với đoạn quá ngắn để đạt tốc độ tối đa, phải dùng vận tốc đỉnh thấp hơn. Hàm trong ví dụ xử lý cả nhánh này; nó không “cho” robot tăng tốc ngay lập tức chỉ vì đoạn ngắn.

### 5.4. Độ dốc đo theo chiều ngang

Dốc tăng cao h trên độ chạy ngang d có:

góc = atan2(h, d).

Với h = 0,90 m, d = 2,00 m, góc xấp xỉ 24,23°. Với d = 1,00 m, góc xấp xỉ 41,99°. Trong giả định dưới 35° của bài, ứng viên thứ nhất phù hợp để thử, ứng viên thứ hai không đạt tiêu chí đầu vào.

Độ dài mặt dốc là căn(h² + d²), không phải d. Ngoài góc trung bình còn phải thử mép nối chân dốc, đỉnh dốc, trần, độ rộng và hướng đi chéo. Controller có thể phân loại mặt sàn theo góc và xử lý bám sàn riêng. Với Godot, các tham số floor_max_angle và floor_snap_length có vai trò khác nhau; đặt một giá trị không chứng minh cả đoạn dốc dễ đi. [Nguồn: Godot 4.5, CharacterBody3D](https://docs.godotengine.org/en/4.5/classes/class_characterbody3d.html).

### 5.5. Khoảng nhảy lý tưởng chỉ là một trần tham khảo

Với vận tốc nhảy vY = 6 m/s, g = 18 m/s², cất cánh và tiếp đất cùng cao độ, không lực cản:

- Thời gian bay lý tưởng: 2vY/g = 0,666667 s.
- Độ cao đỉnh so với điểm cất cánh: vY²/(2g) = 1,00 m.
- Nếu tốc độ ngang đã là 4 m/s và không đổi: tầm ngang lý tưởng 2,666667 m.

Để tạo ứng viên dễ thử hơn, bài đặt ngân sách thiết kế bằng 80% tầm lý tưởng, khoảng 2,133333 m. Đây là chính sách ví dụ, không phải chứng cứ rằng 80% sẽ phù hợp với người mới.

Giả sử tâm ở điểm cất cánh lùi mép 0,25 m, tâm mục tiêu nằm sâu 0,45 m trên bệ đáp. Khe hở 1,40 m yêu cầu tâm đi 2,10 m, thấp hơn ngân sách; khe 1,50 m yêu cầu 2,20 m, vượt ngân sách. Không được chỉ so bề rộng khe với tầm ngang mà quên hai khoảng tâm.

Bộ kiểm tra không mô phỏng quỹ đạo và va chạm khi nhảy. Không có chứng nhận “nhảy qua được” từ kết quả candidate. Hãy thử với controller thật, điểm chạy đà thật, camera chơi, trạng thái đầu vào và trần hiện có.

### 5.6. Camera không đi bằng capsule của nhân vật

Cổng mà robot lọt có thể khiến camera lùi vào dầm, đổi khoảng cách liên tục hoặc nhìn xuyên tường. Dùng proxy riêng cho camera và thử:

- Đứng sát mép cửa, quay từ hai phía.
- Đi chéo qua cổng khi nhìn ngược hướng.
- Đổi khoảng cách camera hoặc FOV nếu trò chơi cho phép.
- Dừng tại bàn và quay vòng.
- Thử cạnh tường thấp, góc lõm và mái nghiêng.
- Xác nhận prompt và mục tiêu không bị mesh trang trí che kín.

Phần số học tiếp theo không có camera. Một báo cáo đạt không được dùng để đóng vấn đề camera.

## 6. Sản phẩm mẫu / Ví dụ hoàn chỉnh: tuyến mang hạt qua nhà kính

### 6.1. Đầu vào và hình dung mặt bằng

Nhà kính có biên X từ 0 đến 18 m, Z từ 0 đến 12 m. Sàn phẳng Y = 0. Robot bắt đầu ở (2,6), bàn thao tác tại (13,6), điểm ra ở (16,6).

Tường ngăn nằm từ X = 7,8 đến 8,2. Nửa phía nam kết thúc ở Z = 5,4; nửa phía bắc bắt đầu ở Z = 6,6. Khoảng giữa là cổng rộng 1,2 m.

Một chậu hộp nằm X = 12,8…13,8; Z = 7,5…8,5; cao 0,9 m. Một dầm có bao ngang X = 11,5…12,5 và Z = 4,5…7,5; mặt dưới ở Y = 2,2. Marker điểm ra có hình hộp nhưng solid=false.

Sơ đồ là quan hệ không gian, không phải bản vẽ đúng tỷ lệ:

```text
Z = 12      phía tây       | tường |        phía đông
                          |       |
                          |       |      [chậu]
Z = 6       S ---- A ------  cổng  ---- B ---- T ---- E
                          |       |       [dầm ở trên]
                          |       |
Z = 0                     |       |
             X=2         7,8     8,2      13       16
```

Tuyến tác giả chọn là S(2,6) → A(6,8;6) → B(9,2;6) → T(13,6) → E(16,6). Dấu chấm phẩy trong A/B tách X và Z; số thập phân dùng dấu phẩy trong văn xuôi. Trong mã, các số dùng dấu chấm và mỗi điểm có field x,z để tránh mơ hồ.

### 6.2. Đầu ra cần giao

Bản blockout cần có:

1. Cảnh có thể chạy bằng controller đã ghi phiên bản.
2. Sàn/tường/cổng/chậu/dầm/marker được đặt tên, phân vai collision rõ.
3. Tuyến bắt buộc và điểm tương tác được đánh dấu để tester có thể tái hiện.
4. Báo cáo kiểm tra số của đúng snapshot, profile và revision.
5. Biên bản thử engine: các hướng vào cổng, camera, quay đầu, tái khởi động.
6. Danh sách giả thuyết chưa được kiểm chứng bằng người chơi.
7. Ràng buộc bàn giao cho hình ảnh và tiêu chí chạy lại sau thay tài nguyên.

Không cần vật liệu kính vật lý, lá cây chi tiết, hệ thống âm nhạc hay một cảnh menu hoàn chỉnh để trả lời giả thuyết hình học hiện tại.

Sản phẩm chạy được của bài nằm ở mục 8: một snapshot nhà kính, profile robot, bộ kiểm tra tuyến và bộ thử tự chứa. Dùng nguyên đầu vào ở mục 6.1 để nhận JSON hoàn chỉnh ở mục 8.2, rồi thử hai biến thể tại mục 6.4. Đây là đầu ra số có thể tái hiện; cảnh engine, báo cáo camera và quan sát người chơi trong danh sách trên là phần bạn phải thực hiện riêng nếu muốn nghiệm thu bản dựng thật.

### 6.3. Vì sao chọn như vậy?

**Cổng ở giữa tường:** Hai khối tường cho phép thay độ rộng cổng bằng hai tọa độ. Nó rẻ hơn thay một mesh khung cửa phức tạp; tường vẫn có chiều dày để thử đoạn chui qua thay vì một mặt phẳng vô hạn mỏng.

**Chậu lệch tuyến:** Chậu cho mốc không gian và một chỗ thử đi vòng, nhưng không cố ép người chơi ôm sát góc ngay trước lần đầu đi qua cổng. Nếu sau này mục tiêu là học né vật cản, có thể thay giả thuyết và vị trí, không ngầm coi đó là cùng phép thử.

**Dầm riêng khỏi tường:** Có thể hạ mặt dưới để kiểm tra khoảng đầu mà không cùng lúc đổi độ rộng cửa. Nhờ vậy, ta biết sự cố mới liên quan đến trần, không phải “đụng đâu đó”.

**Marker không va chạm:** Điểm ra là ý nghĩa gameplay, không nhất thiết là vật rắn. Nếu hình debug của marker tự chặn robot, tester sẽ báo sai về khoảng trống hoặc mục tiêu.

**Tuyến tác giả và đường tìm tự động cùng tồn tại:** Tuyến tác giả kiểm tra hành trình dự kiến. Tìm đường mẫu kiểm tra có một đường đi khác trong mô hình hay không. Hai kết quả không thay thế nhau.

**Không có nhảy trên đường bắt buộc:** Bài blockout đầu tiên tách câu hỏi về cổng, đầu và camera khỏi kỹ năng nhảy. Dốc và khe nhảy có thể đặt trong sân đo riêng để kiểm chứng profile, chưa cần thành điều kiện hoàn thành nhà kính.

### 6.4. Hai biến thể bắt lỗi

- **Cổng hẹp 0,80 m:** Tường ngăn vẫn kéo từ biên này đến biên kia. Với bao ngang cần hơn 0,90 m, tuyến thẳng và lưới mẫu đều bị chặn.
- **Dầm thấp 1,90 m:** Tuyến Z = 6 đi dưới dầm nên bị chặn. Mô hình vẫn tìm được một đường vòng quanh đầu dầm trong phòng phía đông. Điều đó không làm tuyến tác giả đạt: nếu người mới được dẫn đi thẳng, họ vẫn gặp vật cản không đúng ý định.

Ngoài ra, đổi bán kính robot từ 0,35 lên 0,52 m làm cổng ban đầu không đạt. Báo cáo của profile cũ phải mất hiệu lực ngay cả khi ai đó quên tăng revision của cảnh.

## 7. Thực hiện bản dựng trong engine mà không lẫn vai trò

### 7.1. Một trình tự có thể áp dụng cho nhiều công cụ

1. Tạo cảnh thử riêng và ghi phiên bản controller.
2. Đặt gốc/trục theo quy ước, đặt khối tham chiếu 1 m.
3. Dựng sàn với mặt trên đúng Y = 0; đừng nhầm tâm khối sàn với mặt trên.
4. Đặt nhân vật ở vị trí bắt đầu sao cho collider không giao sàn/tường; xác minh origin của nhân vật.
5. Dựng hai khối tường và đo khoảng trong cổng.
6. Dựng chậu, dầm, marker; bật hiển thị collision để rà từng khối.
7. Chạy từ spawn thật, không chỉ thả camera editor vào giữa màn.
8. Thử tuyến, quay camera, dừng/tương tác và reset.
9. Lưu cảnh và profile dưới cùng một mốc thử.
10. Chỉ thêm chi tiết để trả lời câu hỏi tiếp theo.

Một tường có mesh nhưng thiếu collider không phải “đã qua phép thử va chạm”. Một collider vô hình còn sót sau khi xóa mesh cũng không phải bằng chứng cửa quá hẹp.

### 7.2. Nếu dùng Godot

Một cách tổ chức là Node3D gốc cho blockout, mỗi vật tĩnh có MeshInstance3D để nhìn và StaticBody3D/CollisionShape3D để va chạm. CharacterBody3D điều khiển robot; vùng tương tác dùng sensor riêng. Đây là gợi ý phân vai, không phải dự án engine đã được chạy trong bài.

Đặt kích thước shape bằng tài nguyên shape phù hợp; tránh dùng scale không đều để thay một cấu hình collider mà bạn không hiểu. Gắn layer/mask đúng để nhân vật gặp vật rắn nhưng không bị hình đánh dấu debug cản. Callback vật lý và callback render không cùng mục đích. Tài liệu Physics introduction giải thích sự khác biệt giữa các body, detection/response và nhịp cập nhật vật lý. [Nguồn: Godot 4.5, Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html).

Trong dự án thật, hãy kiểm tra đúng tài liệu của phiên bản đang khóa. Không diễn dịch các API Godot thành tên property có vẻ tương đương trong engine khác rồi mặc định hành vi giống nhau.

### 7.3. Tách lớp trong cây cảnh và trong trách nhiệm

Bạn có thể dùng các nhóm tên như Collision_Blockout, Visual_Proxy, Gameplay_Markers và Camera_Test. Tên chỉ hỗ trợ tổ chức; chính dữ liệu runtime quyết định vật nào va chạm.

Họa sĩ không nên phải đoán rằng một chậu “có màu đỏ” là chậu có va chạm. Dùng ID/role và một bảng quy ước rõ; màu debug có thể là tín hiệu phụ. Khi tắt overlay debug, đường đi và điểm tương tác vẫn phải đọc được theo mức thử đang làm.

Đừng cho toàn bộ prefab nguồn một collider khổng lồ để “tiện”. Một vòm cửa và hai cạnh có thể tạo khoảng trống nhìn thấy, trong khi hộp bao chung của cả prefab bịt kín khoảng đó.

## 8. Chương trình tự chứa: kiểm tra một snapshot blockout

### 8.1. Hợp đồng của mô hình

Chương trình dưới đây:

- Dùng đơn vị mét, XZ là mặt bằng, chân robot luôn trên Y = 0.
- Xem các vật rắn là hộp song song trục, không quay.
- Kiểm tra phần đứng bằng một chiều cao đầy đủ cộng dư đầu.
- Nở hộp theo bán kính cộng dư bên rồi kiểm tra đoạn của tâm.
- Dùng bao vuông bảo thủ ở góc, không tuyên bố là capsule sweep chính xác.
- Coi chạm bao hoặc biên là bị chặn, có EPS nhỏ để tránh chấp nhận vì làm tròn.
- Xét tuyến tác giả và tìm một đường trên lưới 0,25 m, bốn láng giềng.
- Từ chối điểm đầu/đích không nằm đúng trên lưới thay vì tự làm tròn.
- Giới hạn số nút lưới; không âm thầm hạ chất lượng khi quá ngân sách.
- Gắn kết quả vào dữ liệu/profile hiện tại bằng stamp so sánh.

Nó không mô phỏng trượt tường, step-up, chuyển động dốc, nhảy, động lực học, camera, navmesh, hai nhân vật tránh nhau hay cách đọc màn. Stamp không phải chữ ký bảo mật và không xác minh cảnh engine đang mở khớp dữ liệu này.

Dán toàn bộ khối mã vào một file thử của bạn, chẳng hạn blockout-check.cjs, rồi chạy bằng Node.js. Mã chỉ in báo cáo, không ghi file hay tác động vào engine.

```javascript
"use strict";

// Mô hình blockout phẳng, không phải bộ giải vật lý.
const EPS = 1e-9;
let checks = 0;
function ok(condition, label = "assertion") {
  checks++;
  if (!condition) throw new Error(label);
}
function near(a, b, eps = 1e-9) {
  return Math.abs(a - b) <= eps;
}
function finite(n, label) {
  if (!Number.isFinite(n)) throw new Error(label + ": finite required");
}
function positive(n, label) {
  finite(n, label);
  if (n <= 0) throw new Error(label + ": positive required");
}
function fail(fn) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  ok(threw, "must reject invalid data");
}
const copy = value => JSON.parse(JSON.stringify(value));

const avatar = {
  movementVersion: "walk-v1",
  radius: 0.35,
  height: 1.8,
  sideReserve: 0.1,
  headReserve: 0.15,
  speed: 4,
  acceleration: 12,
  braking: 16,
  jumpSpeed: 6,
  gravity: 18,
  slopeLimitDeg: 35
};

const base = {
  id: "greenhouse-blockout",
  revision: 1,
  units: "m",
  // x ngang, z chiều sâu; mặt sàn phẳng y = 0.
  bounds: { x0: 0, z0: 0, x1: 18, z1: 12 },
  spawn: { x: 2, z: 6 },
  goal: { x: 16, z: 6 },
  route: [
    { x: 2, z: 6 }, { x: 6.8, z: 6 },
    { x: 9.2, z: 6 }, { x: 13, z: 6 },
    { x: 16, z: 6 }
  ],
  boxes: [
    { id: "wall-south", solid: true,
      x0: 7.8, x1: 8.2, y0: 0, y1: 2.6, z0: 0, z1: 5.4 },
    { id: "wall-north", solid: true,
      x0: 7.8, x1: 8.2, y0: 0, y1: 2.6, z0: 6.6, z1: 12 },
    { id: "planter", solid: true,
      x0: 12.8, x1: 13.8, y0: 0, y1: 0.9, z0: 7.5, z1: 8.5 },
    { id: "beam", solid: true,
      x0: 11.5, x1: 12.5, y0: 2.2, y1: 2.5, z0: 4.5, z1: 7.5 },
    { id: "marker", solid: false,
      x0: 15.5, x1: 16.5, y0: 0, y1: 2.2, z0: 5.5, z1: 6.5 }
  ]
};

function validate(s, a) {
  if (s.units !== "m" || typeof s.id !== "string" || !s.id)
    throw new Error("invalid world identity or units");
  if (!Number.isSafeInteger(s.revision) || s.revision < 1)
    throw new Error("invalid revision");
  if (typeof a.movementVersion !== "string" || !a.movementVersion)
    throw new Error("invalid movement version");
  for (const key of ["radius", "height", "speed", "acceleration", "braking",
                     "jumpSpeed", "gravity"]) positive(a[key], key);
  for (const key of ["sideReserve", "headReserve"]) {
    finite(a[key], key);
    if (a[key] < 0) throw new Error("negative reserve");
  }
  finite(a.slopeLimitDeg, "slope");
  if (a.slopeLimitDeg <= 0 || a.slopeLimitDeg >= 90 ||
      a.height < 2 * a.radius) throw new Error("invalid character profile");
  for (const key of ["x0", "z0", "x1", "z1"])
    finite(s.bounds[key], "bounds." + key);
  if (s.bounds.x1 <= s.bounds.x0 || s.bounds.z1 <= s.bounds.z0)
    throw new Error("empty bounds");
  const validPoint = p => {
    if (!p) throw new Error("missing point");
    finite(p.x, "point.x"); finite(p.z, "point.z");
  };
  validPoint(s.spawn); validPoint(s.goal);
  if (!Array.isArray(s.route) || s.route.length < 2 ||
      !Array.isArray(s.boxes)) throw new Error("invalid lists");
  s.route.forEach(validPoint);
  if (!near(s.route[0].x, s.spawn.x) ||
      !near(s.route[0].z, s.spawn.z) ||
      !near(s.route.at(-1).x, s.goal.x) ||
      !near(s.route.at(-1).z, s.goal.z))
    throw new Error("route endpoints do not match spawn/goal");
  const ids = new Set();
  for (const b of s.boxes) {
    if (typeof b.id !== "string" || !b.id || ids.has(b.id) ||
        typeof b.solid !== "boolean") throw new Error("invalid box identity");
    ids.add(b.id);
    for (const k of ["x0", "x1", "y0", "y1", "z0", "z1"])
      finite(b[k], "box." + k);
    if (b.x1 <= b.x0 || b.y1 <= b.y0 || b.z1 <= b.z0 ||
        b.y0 < 0) throw new Error("invalid box dimensions");
  }
}

// Đóng ở biên: chạm bao kiểm tra cũng bị từ chối.
// Bao vuông này bảo thủ hơn sweep hình tròn ở góc.
function rectHit(p, q, r) {
  let lo = 0, hi = 1;
  for (const axis of ["x", "z"]) {
    const d = q[axis] - p[axis];
    const mn = r[axis + "0"] - EPS, mx = r[axis + "1"] + EPS;
    if (d === 0) {
      if (p[axis] < mn || p[axis] > mx) return false;
    } else {
      let t0 = (mn - p[axis]) / d;
      let t1 = (mx - p[axis]) / d;
      if (t0 > t1) [t0, t1] = [t1, t0];
      lo = Math.max(lo, t0); hi = Math.min(hi, t1);
      if (lo > hi) return false;
    }
  }
  return true;
}
function blockers(s, a) {
  const r = a.radius + a.sideReserve;
  const top = a.height + a.headReserve;
  return s.boxes
    .filter(b => b.solid && b.y0 <= top + EPS && b.y1 >= -EPS)
    .map(b => ({
      id: b.id, x0: b.x0 - r, x1: b.x1 + r,
      z0: b.z0 - r, z1: b.z1 + r
    }));
}
function inside(p, s, a) {
  const r = a.radius + a.sideReserve, b = s.bounds;
  return p.x > b.x0 + r + EPS && p.x < b.x1 - r - EPS &&
         p.z > b.z0 + r + EPS && p.z < b.z1 - r - EPS;
}
function segmentClear(p, q, s, a, expanded = blockers(s, a)) {
  if (!inside(p, s, a) || !inside(q, s, a)) return false;
  return !expanded.some(r => rectHit(p, q, r));
}
function routeAudit(s, a) {
  validate(s, a);
  const expanded = blockers(s, a), badSegments = [];
  let length = 0;
  for (let i = 1; i < s.route.length; i++) {
    const p = s.route[i - 1], q = s.route[i];
    length += Math.hypot(q.x - p.x, q.z - p.z);
    if (!segmentClear(p, q, s, a, expanded)) badSegments.push(i - 1);
  }
  return { clear: badSegments.length === 0, length, badSegments };
}

// Lưới hữu hạn 4 láng giềng, không phải tìm đường trên navmesh.
// Không lượng tử hóa điểm đầu/đích âm thầm.
function sampledRoute(s, a, step = 0.25) {
  validate(s, a); positive(step, "step");
  const b = s.bounds;
  const nx = (b.x1 - b.x0) / step, nz = (b.z1 - b.z0) / step;
  if (!Number.isSafeInteger(nx) || !Number.isSafeInteger(nz) ||
      (nx + 1) * (nz + 1) > 20000) throw new Error("grid budget/alignment");
  function index(p) {
    const x = (p.x - b.x0) / step, z = (p.z - b.z0) / step;
    if (!near(x, Math.round(x)) || !near(z, Math.round(z)) ||
        x < 0 || x > nx || z < 0 || z > nz)
      throw new Error("endpoint not on sampled grid");
    return [Math.round(x), Math.round(z)];
  }
  const point = ([x, z]) => ({ x: b.x0 + x * step, z: b.z0 + z * step });
  const key = ([x, z]) => x + "," + z;
  const start = index(s.spawn), target = index(s.goal);
  const expanded = blockers(s, a);
  if (!segmentClear(s.spawn, s.spawn, s, a, expanded) ||
      !segmentClear(s.goal, s.goal, s, a, expanded))
    return { found: false, reason: "ENDPOINT_BLOCKED", nodes: [] };
  const queue = [start], previous = new Map([[key(start), null]]);
  const coords = new Map([[key(start), start]]);
  let head = 0, hit = false;
  while (head < queue.length) {
    const v = queue[head++];
    if (key(v) === key(target)) { hit = true; break; }
    for (const [dx, dz] of [[1,0],[0,1],[-1,0],[0,-1]]) {
      const w = [v[0] + dx, v[1] + dz], k = key(w);
      if (w[0] < 0 || w[0] > nx || w[1] < 0 || w[1] > nz ||
          previous.has(k)) continue;
      if (!segmentClear(point(v), point(w), s, a, expanded)) continue;
      previous.set(k, key(v)); coords.set(k, w); queue.push(w);
    }
  }
  if (!hit) return { found: false, reason: "NO_SAMPLED_PATH", nodes: [] };
  const nodes = [];
  for (let k = key(target); k !== null; k = previous.get(k))
    nodes.push(point(coords.get(k)));
  nodes.reverse();
  return { found: true, reason: "SAMPLED_WITNESS", nodes };
}

function restToRestTime(distance, a) {
  finite(distance, "distance");
  if (distance < 0) throw new Error("negative distance");
  for (const k of ["speed", "acceleration", "braking"]) positive(a[k], k);
  const v = a.speed, up = a.acceleration, down = a.braking;
  const needed = v * v / (2 * up) + v * v / (2 * down);
  if (distance < needed) {
    const peak = Math.sqrt(2 * distance / (1 / up + 1 / down));
    return peak / up + peak / down;
  }
  return v / up + (distance - needed) / v + v / down;
}
function rampCandidate(rise, run, limitDeg) {
  finite(rise, "rise"); positive(run, "run"); finite(limitDeg, "limit");
  if (rise < 0 || limitDeg <= 0 || limitDeg >= 90)
    throw new Error("invalid ramp");
  const angleDeg = Math.atan2(rise, run) * 180 / Math.PI;
  return { angleDeg, candidate: angleDeg < limitDeg };
}
function jumpCandidate(gap, a) {
  finite(gap, "gap");
  if (gap < 0) throw new Error("negative gap");
  positive(a.jumpSpeed, "jumpSpeed"); positive(a.gravity, "gravity");
  positive(a.speed, "speed");
  const airTime = 2 * a.jumpSpeed / a.gravity;
  const idealRange = a.speed * airTime;
  const designRange = idealRange * 0.8;
  const required = gap + 0.25 + 0.45;
  return { apex: a.jumpSpeed ** 2 / (2 * a.gravity),
           airTime, idealRange, designRange, required,
           candidate: required < designRange };
}

// So khớp dữ liệu, không phải chữ ký bảo mật hoặc chứng minh build.
function stamp(s, a) {
  validate(s, a);
  return JSON.stringify({
    checker: "flat-blockout-v1",
    id: s.id, revision: s.revision, units: s.units,
    bounds: s.bounds, spawn: s.spawn, goal: s.goal, route: s.route,
    boxes: [...s.boxes].sort((x, y) => x.id < y.id ? -1 : x.id > y.id ? 1 : 0),
    avatar: a
  });
}
function report(s, a) {
  const route = routeAudit(s, a), search = sampledRoute(s, a);
  return {
    stamp: stamp(s, a),
    passed: route.clear && search.found,
    route, search
  };
}
function accepts(s, a, r) {
  return r.passed === true && r.stamp === stamp(s, a);
}
function gateWidth(width) {
  positive(width, "gate width");
  const s = copy(base);
  s.boxes.find(b => b.id === "wall-south").z1 = 6 - width / 2;
  s.boxes.find(b => b.id === "wall-north").z0 = 6 + width / 2;
  return s;
}
const baseline = report(base, avatar);
ok(baseline.passed && baseline.search.found);
ok(near(baseline.route.length, 14));
ok(baseline.search.nodes.length === 57);
for (let i = 1; i < baseline.search.nodes.length; i++)
  ok(segmentClear(baseline.search.nodes[i - 1],
                  baseline.search.nodes[i], base, avatar));
ok(accepts(base, avatar, baseline));
const reorder = copy(base); reorder.boxes.reverse();
ok(accepts(reorder, avatar, baseline), "box order is not geometry");
const narrow = gateWidth(0.8);
ok(!report(narrow, avatar).passed);
ok(sampledRoute(narrow, avatar).reason === "NO_SAMPLED_PATH");
const low = copy(base); low.boxes.find(b => b.id === "beam").y0 = 1.9;
ok(!routeAudit(low, avatar).clear);
const lowSearch = sampledRoute(low, avatar);
ok(lowSearch.found, "a detour exists even though authored route fails");
for (let i = 1; i < lowSearch.nodes.length; i++)
  ok(segmentClear(lowSearch.nodes[i - 1], lowSearch.nodes[i], low, avatar));
const grown = { ...avatar, radius: 0.52 };
ok(!report(base, grown).passed, "old door is too narrow for new profile");
ok(!accepts(base, grown, baseline));
const newer = copy(base); newer.revision++;
ok(!accepts(newer, avatar, baseline));
const silentEdit = copy(base);
silentEdit.boxes.find(b => b.id === "beam").y0 = 1.9;
ok(!accepts(silentEdit, avatar, baseline), "stamp catches same-revision edits");
const art = copy(base);
art.boxes.find(b => b.id === "marker").x0 = 10;
ok(routeAudit(art, avatar).clear, "non-solid art is not collision");
ok(!accepts(art, avatar, baseline), "art edit still requires a new report");

ok(near(restToRestTime(14, avatar), 3.7916666666666665));
ok(near(restToRestTime(0, avatar), 0));
ok(near(restToRestTime(11, avatar) + 2 + restToRestTime(3, avatar),
        6.083333333333333));
ok(rampCandidate(0.9, 2, 35).candidate);
ok(!rampCandidate(0.9, 1, 35).candidate);
ok(jumpCandidate(1.4, avatar).candidate);
ok(!jumpCandidate(1.5, avatar).candidate);
ok(near(jumpCandidate(1.4, avatar).apex, 1));

// Tính chất: với tuyến thẳng này, độ mở > 2(r + reserve)
// tương đương qua được bao kiểm tra; chỉ kiểm tra họ hình học này.
for (let i = 1; i <= 180; i++) {
  const width = 0.5 + i * 0.005, s = gateWidth(width);
  const clearance = width - 2 * (avatar.radius + avatar.sideReserve);
  if (Math.abs(clearance) < 1e-9) continue; // tránh tranh luận làm tròn
  ok(routeAudit(s, avatar).clear === (clearance > 0), "gate threshold");
}
for (let i = 0; i < 300; i++) {
  const p = { x: (i * 17 % 161) / 10, z: (i * 13 % 101) / 10 };
  const q = { x: (i * 7 % 161) / 10, z: (i * 19 % 101) / 10 };
  const r = { x0: 3, x1: 4, z0: 5, z1: 7 };
  ok(rectHit(p, q, r) === rectHit(q, p, r), "segment symmetry");
  if (rectHit(p, q, r))
    ok(rectHit(p, q, { x0: 2, x1: 5, z0: 4, z1: 8 }), "expansion");
}
ok(rectHit({ x: 0, z: 0 }, { x: 1, z: 1 },
           { x0: 1, x1: 2, z0: 1, z1: 2 }), "touch is blocked");
ok(!segmentClear({ x: 0.45, z: 6 }, { x: 2, z: 6 }, base, avatar));
fail(() => validate({ ...base, units: "cm" }, avatar));
fail(() => validate(base, { ...avatar, radius: NaN }));
fail(() => validate(base, { ...avatar, height: 0.4 }));
fail(() => validate(base, { ...avatar, sideReserve: -0.1 }));
fail(() => { const s = copy(base); s.boxes[1].id = s.boxes[0].id; validate(s, avatar); });
fail(() => { const s = copy(base); s.boxes[0].x1 = s.boxes[0].x0; validate(s, avatar); });
fail(() => { const s = copy(base); s.route[0].x++; validate(s, avatar); });
fail(() => sampledRoute(base, avatar, 0.3));
fail(() => sampledRoute(base, avatar, 0.01));
fail(() => restToRestTime(-1, avatar));
fail(() => rampCandidate(1, 0, 35));
fail(() => jumpCandidate(-1, avatar));

console.log(JSON.stringify({
  routeLengthM: baseline.route.length,
  routeClear: baseline.route.clear,
  sampledPathNodes: baseline.search.nodes.length,
  narrowDoor: report(narrow, avatar).passed,
  lowBeamRouteClear: routeAudit(low, avatar).clear,
  lowBeamHasDetour: lowSearch.found,
  newRadiusPassed: report(base, grown).passed,
  straightRestToRestS: Number(restToRestTime(14, avatar).toFixed(6)),
  plannedJumpRangeM: Number(jumpCandidate(1.4, avatar).designRange.toFixed(6)),
  checks
}, null, 2));

```

### 8.2. Kết quả dự kiến

Với dữ liệu nguyên vẹn, chương trình in:

```json
{
  "routeLengthM": 14,
  "routeClear": true,
  "sampledPathNodes": 57,
  "narrowDoor": false,
  "lowBeamRouteClear": false,
  "lowBeamHasDetour": true,
  "newRadiusPassed": false,
  "straightRestToRestS": 3.791667,
  "plannedJumpRangeM": 2.133333,
  "checks": 691
}
```

691 là số lần hàm kiểm tra của ví dụ được gọi thành công trong bộ thử đã cho, không phải số màn đã kiểm thử hay một tỷ lệ đảm bảo chất lượng. Trong số đó có kiểm tra ngưỡng cổng, đường chứng kiến, đối xứng đoạn, nở bao và từ chối đầu vào sai. Các lần tìm đường bên trong báo cáo không tự biến thành “691 phép thử engine”.

Đường gồm 57 nút có 56 bước, mỗi bước 0,25 m, nên dài 14 m trong trường hợp thẳng này. Không được nhân số nút với 0,25 để ra 14,25 m: đếm cạnh mới ra độ dài đường.

### 8.3. Vì sao tuyến có thể sai mà vẫn có đường vòng?

Hạ dầm xuống 1,90 m làm routeClear=false nhưng lowBeamHasDetour=true. Đó là hai bằng chứng tương thích:

- Tuyến tác giả đi qua vùng dưới dầm, nên không đạt.
- Lưới tìm được tuyến tránh bao ngang của dầm ở cùng mặt sàn.

Trong report, passed chỉ đúng khi cả tuyến tác giả clear và có tuyến lưới. Việc tác giả đòi cả hai là **chính sách nghiệm thu của bài**, không phải định nghĩa toán học duy nhất của “màn chơi được”.

Nếu chủ đích là buộc người chơi tìm đường vòng, hãy sửa đặc tả tuyến và hướng dẫn tương ứng rồi tạo revision mới. Đừng đổi ý nghĩa passed giữa chừng chỉ để báo cáo chuyển xanh.

### 8.4. Vì sao không chỉ kiểm tra các điểm trên đường?

Hai đầu một đoạn có thể hợp lệ trong khi đoạn giữa xuyên tường. Vì thế, bộ tìm đường xét đoạn nối giữa các nút, không chỉ vị trí nút. Một bước lớn hơn không được phép bỏ qua vật cản nằm ở giữa.

Cách slab trong rectHit tìm khoảng tham số mà đoạn nằm trong mỗi dải X/Z, rồi giao các khoảng. Đây là kiểm tra hình học trong một snapshot tĩnh. Nó không tính thời gian robot đến, vật cản đang di chuyển hay phản ứng vật lý.

Bộ thử đảo chiều đoạn nhằm xác minh tính đối xứng của phép giao trong cùng bao. Nó không chứng minh một hành động gameplay có thể đảo ngược: một cửa một chiều hay một lần rơi xuống bệ là quy tắc khác, chưa được mô hình này biểu diễn.

### 8.5. Khi không tìm thấy tuyến trên lưới, kết luận gì?

NO_SAMPLED_PATH nghĩa là lưới, profile và snapshot đã cho không sinh được đường. Một đường liên tục hẹp có thể nằm lệch các hàng lưới. Vì vậy:

- Có đường mẫu hợp lệ: đã có một chứng cứ hình học trong mô hình này.
- Không có đường mẫu: chưa có chứng cứ đó; chưa đủ để kết luận mọi cách di chuyển liên tục đều bất khả thi.
- Đầu/đích bị chặn: sửa hoặc điều tra đầu vào trước, đừng đổ lỗi cho thuật toán tìm đường.
- Quá ngân sách/alignment không hợp lệ: chương trình ném lỗi thay vì giả vờ “không có đường”.

Trong ca cổng 0,80 m cụ thể, ta còn có lập luận hình học độc lập: tường ngăn kín chiều sâu và khoảng hở nhỏ hơn đường kính bao kiểm tra. Không được khái quát chứng minh của cấu trúc đơn giản đó sang mọi mê cung.

### 8.6. Bao vuông bảo thủ cho capsule tròn

Nở hộp thêm R theo cả X/Z tạo góc vuông. Cấu hình va chạm chính xác giữa hình tròn và hộp có phần góc bo tròn. Bao vuông có thể từ chối một đường đi sát góc mà phép sweep tròn chấp nhận.

Bài chọn cách bảo thủ để lọc ứng viên đơn giản, không dùng nó để khẳng định “người chơi chắc chắn sẽ mắc tại góc này”. Nếu một cảnh thực tế bị từ chối chỉ gần góc, chuyển sang phép kiểm tra hình học/engine phù hợp hoặc điều chỉnh khoảng trống theo ý đồ. Không xóa test chỉ để các con số đẹp hơn.

Ngược lại, mô hình bảo thủ ở mặt bằng vẫn không bảo vệ bạn khỏi thiếu lớp dữ liệu: collider trong engine bị lệch, vật thể chuyển động, camera bị che, sàn không phẳng hay mask không đúng. Bảo thủ trong một giả định không đồng nghĩa an toàn cho mọi giả định khác.

### 8.7. Stamp giúp chống kết quả cũ, không chống mọi sai sót

Báo cáo chứa profile chuyển động, revision, geometry và cấu hình bài kiểm tra. Đổi radius hoặc mặt dưới dầm làm accepts=false, kể cả khi quên tăng revision. Đảo thứ tự danh sách hộp không đổi geometry nên stamp vẫn khớp sau bước sắp theo ID.

Tuy nhiên:

- Đây là chuỗi so sánh, không phải chữ ký xác thực.
- Nó không đọc collider từ cảnh engine.
- Nó không biết mesh đã được đặt sai layer.
- Nó không phát hiện thay camera hoặc vật liệu trong dữ liệu không được mô hình hóa.
- Nó không ngăn ai đó tự chế một báo cáo khác.
- Thay thuật toán checker phải thay phiên bản checker và chạy lại.
- Việc chấp nhận báo cáo có thể bảo thủ: cùng ý nghĩa nhưng cách biểu diễn dữ liệu khác vẫn có thể yêu cầu tính lại.

Dùng stamp để tránh ghép kết quả cũ với dữ liệu mới trong quy trình của bạn. Không trình bày nó như hệ thống bảo mật hay kiểm định build hoàn chỉnh.

## 9. Vòng thử–sửa trong bản chạy

### 9.1. Từ bảng kích thước đến bằng chứng

Một vòng lặp thực tế:

```mermaid
flowchart TD
    A["Nêu câu hỏi không gian"] --> B["Khóa profile và đơn vị"]
    B --> C["Dựng các khối có role rõ"]
    C --> D["Kiểm tra dữ liệu và tuyến số"]
    D --> E{"Đầu vào và mô hình đạt?"}
    E -- "Không" --> F["Sửa đúng tầng, ghi revision"]
    F --> C
    E -- "Có" --> G["Chạy controller và camera thật"]
    G --> H{"Hành vi quan sát khớp ý định?"}
    H -- "Không" --> I["Phân loại hình học, motor, camera hoặc tín hiệu"]
    I --> F
    H -- "Có" --> J["Thử tác vụ với người chơi có đồng thuận"]
    J --> K["Ghi bằng chứng và điều chưa biết"]
    K --> L["Bàn giao hình ảnh có điều kiện"]
    L --> M["Thay tài nguyên, xuất dữ liệu và thử hồi quy"]
    M --> H
```

Sơ đồ mô tả quy trình, không tuyên bố các bước engine hoặc thử người dùng đã được thực hiện trong bài.

### 9.2. Ma trận thử nhỏ hơn một danh sách “đi vài vòng”

| Tình huống | Bắt đầu | Hành động | Quan sát cần ghi |
| --- | --- | --- | --- |
| Cổng chính diện | Đứng yên trước cổng | Đi thẳng, dừng sau cổng | Có qua, có rung/trượt bất ngờ |
| Cổng góc lệch | Cách mép bên một khoảng cố định | Đi chéo và đổi hướng | Kẹt cạnh, bị đẩy, lệch camera |
| Dưới dầm | Hai phía vùng dầm | Đi, dừng, quay camera | Collider đầu, camera, đọc prompt |
| Gần chậu | Tâm ở điểm đo đã ghi | Ôm góc và đi vòng | Góc hình học, sự rõ của đường |
| Bàn thao tác | Đến bằng tuyến dự kiến | Dừng, tương tác, đi tiếp | Khoảng dừng, tầm với, che khuất |
| Reset | Từ giữa màn | Khởi động lại theo luồng thật | Spawn/camera/input trở về đúng |
| Bản thay mesh | Cùng snapshot gameplay | Lặp lại cả tuyến | Collision/visibility có đổi |

Với thử lặp, lưu tọa độ, hướng nhìn, profile, input và build ID. “Lần trước tôi đi qua được” thiếu dữ liệu để phân biệt một sửa đổi geometry với một góc vào thuận lợi hơn.

Nếu cần tự động hóa đường đi trong engine, hãy dùng đầu vào/điểm đặt đã biết và theo dõi kết quả. Đừng di chuyển thẳng transform qua tường rồi gọi đó là kiểm tra controller. Teleport là thao tác setup, không phải hành trình đã đi qua.

### 9.3. Đo cái đã xảy ra, không chỉ cái đã ra lệnh

Đối với một lần đi qua cổng, có thể ghi:

- Mốc bắt đầu/kết thúc theo đồng hồ nào.
- Vị trí/vận tốc thực sau bộ giải chuyển động.
- Có chạm tường, có bị dừng, có phục hồi giao nhau không.
- Có phải điều chỉnh camera hoặc đổi đầu vào ngoài tác vụ không.
- Có đọc được bàn làm việc, prompt và lối ra không.
- Nếu bỏ dở, lý do được người chơi tự nguyện chia sẻ, không tự suy diễn.

Một lệnh velocity=4 không chứng minh nhân vật di chuyển 4 m/s. Bộ giải có thể trượt, giảm tốc, gặp vật cản hoặc không bám mặt đất. Thời gian từ input đến hình ảnh cũng khác thời gian di chuyển mô phỏng.

Đừng gộp người tự dừng để xem cảnh với người mắc kẹt vì collider vào cùng nhãn “hoàn thành chậm”. Dữ liệu thao tác cần được hiểu trong ngữ cảnh nhiệm vụ.

### 9.4. Mẫu ghi thay đổi

Một ghi chú tốt nêu giả thuyết và kết quả riêng:

- Vấn đề: ba lần tái hiện trong build thử bị dừng ở cạnh cổng khi đi chéo từ phía tây; chưa có thử người dùng.
- Giả thuyết: cạnh tường và khoảng dư hiện tại khiến controller phục hồi giao nhau.
- Thay đổi duy nhất: mở cổng từ 1,20 lên 1,30 m, giữ camera/controller.
- Phép thử: cùng spawn, góc nhìn và chuỗi input, hai hướng.
- Kết quả: điền sau khi thực sự chạy, không viết trước “đã sửa”.
- Điều cần theo dõi: cửa rộng hơn có làm mất nhịp nén không gian không.

Không dùng ví dụ ghi chú trên như dữ liệu thực nghiệm đã thu của nhà kính trong bài. Nó là mẫu cách viết.

### 9.5. Không khóa layout chỉ vì tác giả thuộc đường

Tác giả biết bàn nằm sau vách vì vừa đặt nó. Người mới không có tri thức đó. Nếu muốn biết bố cục có truyền đạt mục tiêu không, cần thử từ thông tin mà người chơi thực sự nhận được.

Nêu tác vụ vừa đủ, chẳng hạn “mang khay đến bàn xử lý rồi tìm lối ra”, không chỉ tay vào đúng cổng. Thử tự nguyện, cho phép dừng và không diễn giải việc hỏi đường như thiếu năng lực của người chơi.

Nếu chưa có người thử, ghi đúng “đã tự chạy bởi người dựng” hoặc “đã kiểm tra số”. Không đổi tên thành “đã kiểm tra trải nghiệm” để vượt mốc bàn giao.

## 10. Bàn giao cho hình ảnh mà không làm mất hợp đồng gameplay

### 10.1. Giao phần được thay và phần phải giữ

Bản blockout không nhất thiết tồn tại dưới dạng geometry hiển thị cuối. Nhưng các ràng buộc cần đi theo tài nguyên thay thế.

| Phần | Có thể thay | Điều phải kiểm tra lại |
| --- | --- | --- |
| Tường | Mesh, vật liệu, chi tiết mặt | Mặt trong, độ dày, collider, che mục tiêu |
| Khung cổng | Hình dáng và trang trí | Khoảng thoáng ở mọi cao độ cần dùng |
| Chậu | Hình dáng thị giác | Bao chân, lá che camera, lối đi bên |
| Dầm | Chi tiết kết cấu ảo | Mặt dưới, collider và ảnh hưởng camera |
| Bàn | Tỷ lệ hình ảnh trong giới hạn đã thống nhất | Vị trí tương tác, tầm với, prompt |
| Ánh sáng | Phong cách và chất lượng | Đường đi, tương phản chức năng, bóng gây hiểu nhầm |
| Collider | Có thể tối ưu có kiểm soát | Hành vi đi, trượt, step và trạng thái reset |

“Giữ collider y hệt” không chứng minh trải nghiệm y hệt. Một vật liệu kính mới có phản chiếu mạnh có thể làm người chơi tưởng đó là lối ra; cụm lá không có va chạm có thể che prompt.

### 10.2. Tránh hai nguồn va chạm cùng tồn tại

Một lỗi thường gặp là giữ collider thô rồi nhập mesh mới có auto-collision. Hai lớp chồng lên nhau làm robot rung hoặc mắc tại chỗ tưởng đã đo.

Quy định rõ nguồn collision nào là chính:

- Geometry thô vẫn là nguồn gameplay; mesh mới chỉ trình bày.
- Hoặc mesh/collider cuối thay nguồn thô theo một lần chuyển có kiểm tra.
- Hoặc hai nguồn cùng dùng nhưng ở vai trò và layer khác nhau được ghi rõ.

Không tắt toàn bộ collision của một nhóm lớn để né lỗi chồng mà vô tình cho đi xuyên tường. Kiểm tra từng role và bản xuất runtime.

### 10.3. Mốc chốt có điều kiện

Một mốc chốt tốt không có nghĩa “không bao giờ sửa”. Nó có nghĩa:

- Quy tắc chuyển động đang dùng đã được ghi.
- Các câu hỏi ưu tiên đã có loại bằng chứng thích hợp.
- Vấn đề còn mở có người chịu trách nhiệm và cách kiểm tra.
- Những thay đổi làm mất hiệu lực được liệt kê.
- Bản blockout có thể phục hồi để so sánh.
- Asset pass không được tự coi là phép thử lại.

Nếu về sau controller đổi bán kính hoặc thêm hành động cúi, revision layout cần được đánh giá lại. Không nên cấm sửa gameplay chỉ vì đã đầu tư mỹ thuật; nhưng cũng không đổi âm thầm để đội hình ảnh không biết kích thước đã mất hiệu lực.

### 10.4. Bộ ảnh và dữ liệu nên đi cùng nhau

Ảnh từ editor hỗ trợ thảo luận, nhưng nên có góc camera chơi, layer collision và sơ đồ kích thước. Nếu ảnh không ghi revision, rất dễ so một ảnh cũ với một cảnh mới.

Lưu một bảng đầu vào nhỏ: scene/build, controller profile, camera mode, kích thước chính, phép thử đã chạy và trạng thái. Không cần đưa toàn bộ log dài vào mỗi bài bàn giao; giữ đường dẫn nội bộ dự án theo quy ước của nhóm, tránh phát tán dữ liệu người thử không cần thiết.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân khả dĩ | Phép kiểm tra phân biệt | Sửa ở đúng tầng |
| --- | --- | --- | --- |
| Editor nhìn rộng nhưng nhân vật không qua | Đo bao ngoài thay vì mặt trong | Hiện collider và đo khoảng trong | Chỉnh kích thước hữu ích |
| Mesh lọt, thân bị chặn | Mesh và capsule khác nhau | Hiện cả hai ở cùng tỷ lệ | Chốt profile, chỉnh geometry hoặc collider có chủ đích |
| Qua cửa khi đi thẳng, kẹt khi đi chéo | Góc, safe margin hoặc phản ứng motor | Cùng input/góc vào, bật contact debug | Thử hình học/điều khiển riêng, không chỉ tăng speed |
| Đầu robot đụng dù số height có vẻ đúng | Nhầm full height với half height/đoạn trụ | Đọc định nghĩa shape trong engine | Chuyển tham số đúng nghĩa |
| Chạy được trong mô hình, xuyên tường ở engine | Layer/mask/collider export sai | So dữ liệu xuất và đối tượng runtime | Sửa tích hợp collision |
| Mô hình từ chối gần góc, engine đi được | Bao vuông bảo thủ | Đối chiếu với sweep đúng hình | Ghi false positive, dùng kiểm tra phù hợp |
| Tuyến tác giả lỗi nhưng tìm được đường | Tìm đường vòng khác | Hiển thị cả tuyến và đường chứng kiến | Sửa ý đồ hoặc sửa tuyến có revision |
| Không tìm được đường trên grid | Bước mẫu bỏ sót khe hoặc thật sự kín | Kiểm tra đầu/đích, phân tích khe, thay độ phân giải có kiểm soát | Không gọi mọi thất bại là “màn bất khả thi” |
| Marker điểm ra chặn nhân vật | Hộp debug vô tình có collision | Tắt hiển thị mesh, xem collider | Tách role marker khỏi vật rắn |
| Đổi profile nhưng báo cáo vẫn xanh | Kết quả cũ không ràng vào đầu vào | Kiểm tra stamp/profile/build | Mất hiệu lực và chạy lại |
| Thay mesh xong mới rung ở sàn | Collision cũ và mới chồng | Kiểm tra từng lớp runtime | Chuyển nguồn collision rõ ràng |
| Qua cổng nhưng camera nhảy khoảng cách | Chỉ thử capsule nhân vật | Quay camera tại mép/dưới dầm | Thử proxy/camera controller riêng |
| Người mới không thấy bàn | Debug marker đã thay cho tín hiệu thật | Tắt overlay, thử tác vụ từ spawn | Chỉnh bố cục/tín hiệu theo bằng chứng |
| Thời gian tính ngắn hơn bản chạy | Bỏ gia tốc, phanh, tương tác | So motion thực và mô hình | Ghi rõ loại ước lượng, thêm yếu tố cần thiết |
| Sửa một cửa làm nhiều phòng đổi | Shared asset không có kiểm soát thay đổi | Liệt kê instance/phụ thuộc | Đổi nguồn có revision và hồi quy |
| Đẹp hơn nhưng đường đi khó đọc | Trang trí/ánh sáng đổi cue | So camera chơi trước/sau | Sửa presentation, không phủ nhận bằng chứng layout |

Bảng nêu giả thuyết cần phân biệt, không phải suy luận chắc chắn chỉ từ một biểu hiện. Một lỗi có thể gồm nhiều tầng; hãy thay có kiểm soát và giữ bằng chứng trước/sau.

## Bài thực hành

Các bài độc lập. Bắt đầu mỗi bài từ base và avatar nguyên vẹn trong chương trình, trừ khi đề nói khác. Không mang thay đổi của bài trước sang bài sau.

### Bài 1. Đo cửa từ hợp đồng collider

Giữ radius=0,35; sideReserve=0,10. Xét ba cổng có khoảng trong 0,85 m; 1,00 m; 1,20 m. Đường đi chính giữa, hai mặt tường song song, không có khung trang trí.

1. Tính đường kính bao kiểm tra.
2. Tính dư tổng của từng cổng.
3. Cổng nào đạt chính sách hình học này?
4. Vì sao không được dùng kết quả để kết luận mọi góc đi và camera đều đạt?

Yêu cầu đầu ra: bảng ba hàng có width, dư tổng, đạt/không đạt và một câu giới hạn. Thử routeAudit(gateWidth(1.00), avatar) để đối chiếu cổng 1,00 m; thay tham số width tương ứng để kiểm tra hai cổng còn lại.

### Bài 2. Dầm thấp và ý nghĩa của đường vòng

Giữ base, chỉ đổi beam.y0 từ 2,20 xuống 1,90 m.

1. Tính độ cao yêu cầu và lượng thiếu.
2. Dự đoán routeAudit và sampledRoute.
3. Nếu nâng mặt dưới lên đúng 1,95 m thì đã đạt chính sách bảo thủ chưa?
4. Nếu mục tiêu thiết kế là đi thẳng qua phòng, có thể nghiệm thu chỉ vì tìm được một đường vòng không?

Đầu ra: hai kết quả phân biệt tuyến tác giả/đường tìm được, một quyết định sửa có lý do. Không cần dựng engine để trả lời phần số học, nhưng phải nêu phần thử engine còn thiếu.

### Bài 3. Đổi speed không đổi kích thước

Từ profile gốc, đổi speed thành 5 m/s, giữ acceleration=12, braking=16, jumpSpeed=6, gravity=18 và kích thước collider không đổi.

1. Tính thời gian đứng–đi–dừng trên đoạn thẳng 14 m.
2. Tính tầm ngang lý tưởng và ngân sách 80% của ước lượng nhảy cùng cao độ.
3. Với khe 1,50 m, khoảng lùi tâm 0,25 m và sâu tâm đáp 0,45 m, kết quả candidate đổi thế nào?
4. Báo cáo base với avatar gốc có còn được chấp nhận cho avatar mới không? Có thể nói geometry cổng đã đổi không?

Đầu ra: các số làm tròn sáu chữ số sau dấu phẩy khi cần; phân biệt thay motion với thay geometry.

### Bài 4. Dốc là đầu vào cho phép thử, không phải chứng nhận

Xét hai dốc ảo, đều tăng 0,90 m. Dốc A có độ chạy ngang 2,00 m, dốc B có độ chạy ngang 1,00 m; policy là góc phải nhỏ hơn 35°.

1. Tính góc từng dốc và đánh giá ứng viên.
2. Tính độ dài bề mặt dốc A.
3. Nêu ít nhất bốn thứ còn phải thử bằng controller/camera thật.
4. Giải thích vì sao đặt bước lấy mẫu đường bằng 0,25 m không mô phỏng được dốc trong chương trình hiện tại.

Đầu ra: bảng số và danh sách kiểm tra, không thay một số policy thành một “quy chuẩn dốc”.

### Bài 5. Lỗi marker và báo cáo cũ

Từ base, chỉ đổi marker.solid từ false sang true, giữ toàn bộ vị trí hộp. Giữ goal ở (16,6). Đồng thời giả sử bạn vẫn giữ đối tượng baseline đã tính trước thay đổi.

1. Dự đoán routeAudit.clear.
2. Dự đoán reason của sampledRoute.
3. accepts(snapshot mới, avatar, baseline) phải ra gì?
4. Nếu marker chỉ là vị trí mục tiêu, sửa collision hay tăng tốc nhân vật? Vì sao?
5. Nếu chỉ thay vật liệu của marker trong engine mà không có field đó trong mô hình, stamp có thể chứng minh ảnh không đổi không?

Đầu ra: ba kết quả, một sửa đổi đúng vai trò và một giới hạn của stamp.

### Bài 6. Viết kế hoạch thử A/B không bịa kết quả

Bạn thấy robot trong một build engine bị mắc khi vào cổng từ góc lệch. Chưa có dữ liệu người chơi.

Thiết kế một vòng điều tra với:

- Một giả thuyết hình học và một giả thuyết controller/camera khác.
- Điều kiện đầu, input, camera và phiên bản được giữ.
- Một thay đổi có kiểm soát trong mỗi so sánh.
- Ít nhất sáu ca: hai chiều qua cổng, một góc lệch, vùng dầm, bàn tương tác và reset.
- Cách ghi pass/fail/không đủ bằng chứng.
- Quy tắc mất hiệu lực khi đổi radius hoặc thay mesh.
- Phần kết luận chưa được phép viết trước khi thực sự chạy.

Không cần báo cáo rằng bạn đã chạy engine nếu chưa chạy. Nếu thực hiện thật, dùng dữ liệu của chính bạn và tách kết quả số khỏi ghi chép quan sát.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1.** R=0,45 m, đường kính bao là 0,90 m. Cổng 0,85 có dư −0,05 m, không đạt. Cổng 1,00 có dư 0,10 m, đạt trong mô hình tuyến giữa. Cổng 1,20 có dư 0,30 m, đạt. Chạm đúng đường kính vẫn bị từ chối theo policy. Đây là hai mặt song song và tuyến nhất định; không có camera, khung trang trí hoặc motor trượt tường.

**Bài 2.** Yêu cầu đứng là 1,95 m, mặt dưới 1,90 thiếu 0,05 m. Tuyến tác giả không clear; lưới mẫu tìm được đường vòng. Mặt dưới đúng 1,95 vẫn bị chặn vì tiếp xúc biên bị từ chối. Mức 2,20 ban đầu có dư 0,25 m. Nếu ý định là đi thẳng, không nghiệm thu chỉ nhờ đường vòng: nâng/chuyển dầm hoặc đổi đặc tả tuyến và tín hiệu có chủ đích. Vẫn phải thử phản ứng controller và camera trong engine.

**Bài 3.** Với tốc độ tối đa 5: quãng tăng tốc 25/24 m; quãng phanh 25/32 m. Tổng thời gian là 5/12 + (14−25/24−25/32)/5 + 5/16 = 3,164583 s. Tầm lý tưởng là 5×(2×6/18)=3,333333 m; ngân sách là 2,666667 m. Khe 1,50 cần 2,20 m nên candidate=true ở mô hình mới, trong khi mô hình cũ là false. Stamp của avatar gốc không khớp nên báo cáo cũ không được dùng. Cổng không đổi kích thước; motion/profile đổi, còn hình học cổng có thể giữ nguyên.

**Bài 4.** A khoảng 24,227745°, B khoảng 41,987212°. A là ứng viên dưới 35°, B không đạt. Độ dài mặt A là căn(4+0,81)≈2,193171 m. Cần thử chân/đỉnh dốc, đi chéo, bám sàn, phanh, trần, camera và trạng thái nhảy nếu có. Chương trình giữ chân trên Y=0, nên grid nhỏ hơn không bổ sung trục Y, normal sàn hay motor dốc.

**Bài 5.** routeAudit.clear=false vì đoạn cuối/đích nằm trong hộp marker đã thành vật rắn. sampledRoute trả ENDPOINT_BLOCKED. accepts=false vì field solid đã đổi, kể cả revision không tăng. Sửa role/collision nếu marker không phải vật rắn; tăng speed không mở được một đích bị chiếm. Stamp không biểu diễn vật liệu/camera thật nên không chứng minh hình ảnh hoặc che khuất không đổi.

**Bài 6.** Một đáp án đạt cần tái hiện cùng profile, cùng điểm/hướng vào, cùng input và camera. Chẳng hạn so cổng 1,20/1,30 m với motor không đổi, rồi thử camera hoặc tham số motor trong một so sánh riêng, không đổi tất cả cùng lúc. Ghi đúng sáu ca và kết quả sau khi chạy. Pass hình học số, pass motor và pass đọc đường là các trạng thái riêng. Thay radius hoặc collision asset làm test cũ mất hiệu lực; thay visual cũng yêu cầu thử che khuất/camera. Không viết “đã sửa hoàn toàn” hoặc “người mới thấy dễ” nếu chỉ có suy luận hay tác giả tự chạy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khối tham chiếu kích thước và collider nhân vật quan trọng hơn việc nhìn mesh thấy “vừa”?
2. Khoảng dư thiết kế 0,10 m có vai trò gì khác EPS?
3. Bao vuông nở theo bán kính có thể sai theo hướng nào so với hình tròn ở góc?
4. routeClear=false và sampledRoute.found=true có mâu thuẫn không?
5. NO_SAMPLED_PATH có chứng minh mọi đường liên tục đều không tồn tại không?
6. Vì sao 14/4 không phải thời gian đứng–đi–dừng chính xác trong mô hình của bài?
7. Stamp khớp có đủ để nói cảnh engine và trải nghiệm camera đã đúng không?
8. Khi thay blockout bằng mesh cuối, những loại bằng chứng nào cần được làm mới?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Mesh là phần nhìn; collider và hệ đơn vị quyết định bao di chuyển. Một mesh bị scale có thể nhìn vừa nhưng collider không đổi hoặc tham số khác nghĩa.
2. Khoảng dư thiết kế phục vụ trải nghiệm/khả năng đi, có độ lớn theo ý đồ. EPS chỉ xử lý biên số học rất nhỏ; không phải cách điều chỉnh độ khó hoặc shape engine.
3. Ở góc, bao vuông lớn hơn vùng nở theo đĩa tròn, nên có thể báo chặn dù hình tròn chính xác đi được. Điều này không khắc phục thiếu chiều Y, camera hay sai dữ liệu engine.
4. Không: tuyến dự kiến có thể hỏng trong khi đường khác vẫn tồn tại. Quyết định nghiệm thu phụ thuộc đặc tả hành trình, không chỉ một boolean chung.
5. Không: chỉ là không có đường trên tập nút/cạnh đã lấy mẫu với quy tắc đang dùng. Với ca tường/cổng đơn giản, có thể bổ sung lập luận hình học riêng.
6. 14/4 giả định đi ngay ở tốc độ 4. Bài có tăng tốc và phanh nên ra 3,791667 s; còn bản chạy thật có thể thêm thao tác, cua và đọc đường.
7. Không: stamp chỉ ràng dữ liệu được biểu diễn và phiên bản checker, không xác minh import, layer, mesh/camera hoặc hành vi engine.
8. Chạy lại collision/controller, khoảng đầu, camera và che khuất; so nguồn collision cũ/mới; cập nhật snapshot/profile/build; thử lại đọc mục tiêu và các vấn đề trải nghiệm liên quan.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Có một câu hỏi thiết kế cụ thể, không chỉ mục tiêu “làm màn đẹp”.
- [ ] Đơn vị, trục đứng, origin và cách đo kích thước đã được ghi.
- [ ] Profile collider/controller có phiên bản; full height không bị nhầm nghĩa.
- [ ] Sàn, tường, marker và vật trang trí có vai trò collision rõ.
- [ ] Đo khoảng thông bên trong cổng và khoảng đầu từ mặt sàn đang dùng.
- [ ] Tuyến tác giả được kiểm tra theo đoạn, không chỉ các waypoint.
- [ ] Đường tìm tự động và ý nghĩa thất bại có giới hạn được ghi.
- [ ] Ước lượng thời gian/nhảy/dốc không bị trình bày như kết quả engine.
- [ ] Đã nêu kế hoạch thử các góc vào, camera, tương tác và reset.
- [ ] Kết quả số, tự chạy và thử người dùng được tách riêng.
- [ ] Thay profile/geometry/asset có quy tắc mất hiệu lực và hồi quy.
- [ ] Bàn giao hình ảnh chỉ rõ khoảng được thay, phần phải giữ và vấn đề còn mở.

Một blockout tốt không chứng minh rằng màn không còn lỗi. Nó làm rõ rủi ro nào đã được giảm bằng chứng cứ, rủi ro nào cần thử tiếp và sửa đổi nào sẽ khiến kết quả cũ không còn dùng được.

## Tài liệu tham khảo

Các nguồn sau được mở và đối chiếu khi biên soạn. Chúng hỗ trợ công cụ, thuật ngữ và biên tích hợp; không xác nhận số liệu nhà kính, thuật toán kiểm tra, ngưỡng dự phòng hay kết quả chơi của ví dụ. Khóa phiên bản engine/package trước khi áp dụng API.

1. [Epic Games, Geometry Brush Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/geometry-brush-actors-in-unreal-engine): vai trò thử bố cục và thay geometry thô trong quy trình phát triển màn.
2. [Epic Games, Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine): kiểm tra quy ước đơn vị của dự án và công cụ.
3. [Godot 4.5, Using GridMaps](https://docs.godotengine.org/en/4.5/tutorials/3d/using_gridmaps.html): MeshLibrary, grid và dữ liệu collision/navigation theo cấu trúc công cụ.
4. [Godot 4.5, CapsuleShape3D](https://docs.godotengine.org/en/4.5/classes/class_capsuleshape3d.html): định nghĩa chiều cao và bán kính của shape.
5. [Godot 4.5, CharacterBody3D](https://docs.godotengine.org/en/4.5/classes/class_characterbody3d.html): chuyển động có script, phân loại sàn, góc dốc và bám sàn.
6. [Godot 4.5, Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html): phân vai collision body/shape, layer/mask và nhịp vật lý.

Bài học không yêu cầu mở một demo khác, tải tài nguyên hay thay đổi dự án của bạn để chạy chương trình số. Khi thử trong engine, chỉ thao tác trên cảnh thử và tài nguyên bạn được phép sửa.
