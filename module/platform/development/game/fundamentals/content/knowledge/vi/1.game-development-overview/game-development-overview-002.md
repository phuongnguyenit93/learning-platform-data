# Phân loại thể loại, góc nhìn và hình thức chơi

> **Trọng tâm bài học:** Tách thể loại, góc nhìn, không gian, quan hệ người chơi và nhịp chơi thành các quyết định có thể mô tả, kiểm chứng riêng. **Nguyên tắc cốt lõi:** Chỉ chọn nhãn sau khi đã nói rõ người chơi làm gì, nhìn thấy gì và hoàn tất lượt chơi ra sao; không suy ra hạ tầng hay luật chơi từ một nhãn đơn lẻ.

## Mục tiêu học tập

- Phân loại một ý tưởng game theo ít nhất năm trục mà không gộp thể loại, camera và kết nối.
- Phân biệt góc nhìn, phép chiếu, cách dựng hình và số chiều của luật di chuyển bằng ví dụ cụ thể.
- Mô tả riêng số người, quan hệ mục tiêu, nhịp tương tác và thiết bị của một phiên chơi.
- Thiết kế một bản mô tả nguyên mẫu nhất quán, nêu rõ phạm vi loại trừ và tiêu chí chơi thử.
- Phát hiện mâu thuẫn giữa nhãn game, thông tin hiển thị và điều kiện hoàn tất; đề xuất cách sửa có thể kiểm chứng.

Một ý tưởng như “game phiêu lưu góc nhìn từ trên xuống, hai người chơi” chứa ít nhất ba quyết định khác nhau: người chơi làm gì, họ quan sát thế giới bằng cách nào và họ chơi với ai. Nếu gộp các quyết định đó thành một nhãn duy nhất, nhóm rất dễ hiểu khác nhau về sản phẩm cần làm.

Bài học này xây dựng một cách mô tả game bằng nhiều trục độc lập, sau đó dùng mô tả đó để lựa chọn cơ chế, camera, điều khiển và phạm vi nguyên mẫu. Mục tiêu không phải tìm một nhãn đúng tuyệt đối cho mọi trò chơi, mà là giúp thiết kế và lập trình cùng hiểu một trải nghiệm cụ thể.

## 1. Vì sao phải phân loại theo nhiều trục?

Một trò chơi có thể đồng thời là giải đố, phiêu lưu, có yếu tố hành động, sử dụng camera góc nhìn thứ ba và hỗ trợ hợp tác qua mạng. Những mô tả ấy không mâu thuẫn: chúng trả lời các câu hỏi khác nhau.

| Trục mô tả | Câu hỏi cần trả lời | Ví dụ giá trị |
| --- | --- | --- |
| Thể loại và cơ chế | Người chơi chủ yếu làm gì, quyết định điều gì? | Giải đố vị trí; hành động phản xạ; chiến thuật theo lượt |
| Góc nhìn | Người chơi quan sát nhân vật và không gian từ đâu? | Thứ nhất; thứ ba; từ trên xuống; ngang |
| Biểu diễn không gian | Không gian và hình ảnh được tổ chức ra sao? | Bàn cờ 2D; thế giới 3D; hình ảnh 3D nhưng di chuyển trên mặt phẳng |
| Hình thức tham gia | Có bao nhiêu người tham gia và họ liên hệ với nhau thế nào? | Chơi đơn; hợp tác; đối kháng; đồng đội |
| Nhịp tương tác | Khi nào người chơi được ra quyết định? | Thời gian thực; theo lượt; thời gian thực có tạm dừng |
| Kết nối và thiết bị | Người chơi chia sẻ trải nghiệm bằng hạ tầng nào? | Cùng thiết bị; mạng cục bộ; trực tuyến |
| Cấu trúc phiên | Một lượt chơi bắt đầu, kết thúc và lưu tiến độ thế nào? | Màn ngắn; trận đấu; chiến dịch; thế giới liên tục |

Các trục có liên hệ nhưng không đồng nhất. Chẳng hạn, trò chơi chiến thuật không bắt buộc dùng góc nhìn từ trên xuống; game từ trên xuống không nhất thiết là chiến thuật; nhiều người chơi không đồng nghĩa phải có Internet.

Một đối chiếu thực tế là [Steamworks — Steam Tags](https://partner.steamgames.com/doc/store/tags): tài liệu tách nhóm thể loại, đặc điểm hình ảnh, góc nhìn và các tính năng khi mô tả sản phẩm. Hệ trục trong bài là công cụ làm rõ thiết kế, không phải yêu cầu mọi cửa hàng phải có cùng một hệ phân loại.

Trong tài liệu dự án, nên ghi **mô tả trải nghiệm chính trước**, rồi mới ghi nhãn thể loại. Câu “điều khiển một nhân vật đẩy hộp để mở đường tới đích, không có giới hạn thời gian” giúp nhóm thiết kế hiểu rõ hơn câu “game casual”.

## 2. Phân loại thể loại qua hoạt động cốt lõi

### 2.1. Nhận diện vòng lặp chơi

Một vòng lặp chơi cơ bản có thể được diễn đạt thành:

**Quan sát tình huống → lựa chọn hành động → thực hiện → nhận phản hồi → điều chỉnh lựa chọn.**

Để nhận diện thể loại chính, hãy hỏi:

- Hành động nào được lặp lại trong phần lớn thời gian có ý nghĩa của lượt chơi?
- Kỹ năng nào quyết định người chơi thành công: phản xạ, suy luận, lập kế hoạch, ghi nhớ, phối hợp hay quản lý nguồn lực?
- Người chơi nhận phản hồi gì sau một lựa chọn tốt hoặc sai?
- Nếu bỏ một cơ chế, trải nghiệm có còn giữ được bản sắc không?

Một game có vài câu đố trong chiến dịch hành động chưa chắc là game giải đố. Ngược lại, nếu phần lớn thách thức nằm ở việc suy luận quy tắc và tìm lời giải, nhãn giải đố có thể là mô tả chính ngay cả khi người chơi điều khiển nhân vật chạy nhảy.

### 2.2. Các nhóm thường gặp và hệ quả thiết kế

Bảng sau là công cụ định hướng, không phải hệ phân loại khép kín. Một sản phẩm có thể nằm ở nhiều nhóm.

| Nhóm | Hoạt động hoặc thách thức nổi bật | Câu hỏi thiết kế quan trọng | Hạng mục kỹ thuật cần sớm chú ý |
| --- | --- | --- | --- |
| Hành động | Thực hiện hành động đúng thời điểm, vị trí và nhịp | Phản hồi có đủ nhanh và rõ để người chơi sửa thao tác không? | Đọc input; cập nhật chuyển động; va chạm; hoạt ảnh; phản hồi hình và âm |
| Giải đố | Suy luận quy tắc, thử giả thuyết và tìm lời giải | Người chơi có đủ dữ kiện để suy ra lời giải không? | Biểu diễn trạng thái; kiểm tra hành động hợp lệ; hoàn tác hoặc khởi động lại |
| Phiêu lưu | Khám phá không gian hoặc tình huống, thu thập thông tin và tiến triển | Người chơi biết đang tìm gì và vì sao cần khám phá không? | Tương tác đối tượng; trạng thái nhiệm vụ; hội thoại; lưu tiến độ |
| Nhập vai | Phát triển nhân vật và lựa chọn cách giải quyết tình huống | Các lựa chọn phát triển có tạo khác biệt thực chất không? | Thuộc tính; vật phẩm; hiệu ứng; tiến trình; lưu dữ liệu |
| Chiến thuật, chiến lược | Phân bổ nguồn lực và dự đoán hệ quả của nhiều quyết định | Thông tin nào được công khai, che giấu hoặc dự báo? | Luật lượt hoặc nhịp mô phỏng; đường đi; hành vi tác nhân; giao diện thông tin |
| Mô phỏng, quản lý | Điều khiển một hệ thống có nhiều quan hệ nhân quả | Mức độ mô phỏng nào phục vụ mục tiêu trải nghiệm? | Mô hình dữ liệu; bước thời gian; thống kê; trạng thái lưu; công cụ quan sát |
| Đua xe, thể thao | Điều khiển, định vị và cạnh tranh theo bộ luật hoạt động | Người chơi nhận biết tốc độ, khoảng cách và kết quả thế nào? | Chuyển động; camera; luật tính điểm; cảm giác điều khiển |
| Nhịp điệu | Đồng bộ thao tác với mốc hoặc chuỗi nhịp | Tín hiệu nghe, nhìn và cửa sổ chấm điểm có nhất quán không? | Đồng hồ tham chiếu; lập lịch âm thanh; ghi nhận thời điểm input |
| Sandbox, sáng tạo | Thử nghiệm, xây dựng và tự đặt mục tiêu | Người chơi có công cụ gì để tạo ra điều đáng quan sát? | Công cụ tương tác; chỉnh sửa trạng thái; lưu; giới hạn tài nguyên |

“Casual”, “hardcore”, “indie” hoặc “AAA” không mô tả đầy đủ hoạt động cốt lõi. Chúng có thể liên quan tới nhóm người chơi, cách sản xuất, mức độ đầu tư hoặc cách định vị sản phẩm. Tương tự, “mobile” là nền tảng, “free-to-play” là mô hình kinh doanh và “giáo dục” là mục đích sử dụng; không nhãn nào thay thế được mô tả cơ chế.

### 2.3. Game lai và thứ tự ưu tiên

Khi kết hợp nhiều nhóm, nên ghi rõ:

1. **Thể loại chính:** vòng lặp quyết định bản sắc của nguyên mẫu.
2. **Cơ chế phụ:** bổ trợ cho vòng lặp chính.
3. **Điều chưa làm:** những kỳ vọng thường gắn với nhãn nhưng không thuộc phạm vi.

Ví dụ: “Giải đố hợp tác là chính; có di chuyển thời gian thực để phối hợp vị trí; không có chiến đấu, hệ thống cấp độ nhân vật hoặc chế tạo vật phẩm.”

Cách ghi này tránh tình huống một thành viên nghe “phiêu lưu nhập vai” và tự bổ sung hàng chục hệ thống chưa được thống nhất. Với các nhãn có nhiều cách hiểu như roguelike, nên liệt kê đặc điểm thực tế cần dùng, chẳng hạn màn thay đổi giữa các lượt và tiến độ nào được giữ lại, thay vì trông chờ mọi người cùng hiểu một định nghĩa.

## 3. Phân biệt góc nhìn, camera và không gian 2D/3D

### 3.1. Những góc nhìn thường gặp

| Góc nhìn | Người chơi thường quan sát được gì? | Lợi thế thiết kế | Rủi ro cần thử sớm |
| --- | --- | --- | --- |
| Thứ nhất | Thế giới từ vị trí gần với mắt hoặc điểm nhìn của nhân vật | Tập trung hướng quan sát và cảm giác hiện diện | Khó nhận biết phía sau; cần tín hiệu định hướng; chuyển động camera có thể gây khó chịu |
| Thứ ba | Nhân vật và một phần không gian quanh nhân vật | Dễ thấy tư thế, hướng di chuyển và tương quan gần | Che khuất; camera va vào địa hình; nhân vật chắn vật thể quan trọng |
| Từ trên xuống | Bố trí mặt bằng và vị trí tương đối của nhiều đối tượng | Đọc không gian, định vị và lập kế hoạch | Khó thể hiện độ cao hoặc vật thể nằm dưới mái, cây, cầu |
| Ngang | Một lát cắt hoặc mặt phẳng hành động từ bên cạnh | Theo dõi khoảng nhảy, chướng ngại và tiến trình ngang | Che mất thông tin ở chiều sâu; cần quy ước rõ vật thể nào có thể tương tác |
| Cố định hoặc toàn cảnh | Một khu vực với điểm quan sát ít thay đổi | Bố cục có thể kiểm soát tốt; phù hợp bàn chơi hoặc phòng nhỏ | Đối tượng quan trọng quá nhỏ; hành động ngoài khung; điểm mù |

Đây không phải danh sách loại trừ lẫn nhau. Một game có thể chuyển từ camera thứ ba sang camera cố định trong một phòng. Khi đó cần quyết định cách chuyển điều khiển, cách giữ định hướng và có cho người chơi tiếp tục thao tác trong lúc chuyển hay không.

Góc nhìn thứ nhất cũng không đồng nghĩa với thể loại bắn súng. Một trò chơi khám phá hoặc giải đố có thể dùng cùng góc nhìn nhưng yêu cầu kỹ năng và cấu trúc luật hoàn toàn khác.

### 3.2. Ba lớp thường bị nhầm

Cần tách ít nhất ba lớp sau:

- **Không gian luật chơi:** người chơi thực sự có thể di chuyển hoặc tác động theo những chiều nào?
- **Dữ liệu và hình ảnh:** đối tượng được biểu diễn bằng sprite, hình học 3D, giao diện văn bản hay tổ hợp nhiều cách?
- **Phép quan sát:** camera đặt ở đâu, theo ai và sử dụng phép chiếu nào?

Một game dùng mô hình 3D vẫn có thể giới hạn di chuyển trên mặt phẳng hai chiều. Ngược lại, một bàn chơi 2D có thể dùng hình ảnh tạo cảm giác chiều sâu. Góc nhìn thường được gọi là isometric cũng không tự xác định game có vật lý 2D hay 3D.

Phép chiếu trực giao thường giữ kích thước biểu kiến của một vật khi vật chỉ thay đổi khoảng cách theo hướng nhìn. Phép chiếu phối cảnh tạo hiệu ứng vật ở xa trông nhỏ hơn. Tuy vậy, lựa chọn phép chiếu không đủ để kết luận thể loại hoặc luật di chuyển. Với nguyên mẫu, hãy ghi rõ hành vi cần kiểm chứng thay vì chỉ viết “dùng camera 2.5D”, vì “2.5D” có thể được dùng cho nhiều cấu trúc khác nhau.

Trong engine, các lựa chọn phép chiếu cũng có thể tồn tại ngay trên cùng một camera 3D; xem [Godot — Camera3D, ProjectionType](https://docs.godotengine.org/en/stable/classes/class_camera3d.html#enum-camera3d-projectiontype). Vì thế, “trực giao” không phải bằng chứng rằng toàn bộ game dùng dữ liệu hoặc vật lý 2D.

### 3.3. Camera là một phần của thiết kế điều khiển

Câu hỏi “nhấn lên thì nhân vật đi đâu?” phải được trả lời cùng với quyết định camera:

- Theo trục thế giới cố định?
- Theo hướng hiện tại của camera?
- Theo hướng nhân vật đang nhìn?
- Tới vị trí người chơi chọn trên màn hình?

Trong game từ trên xuống có camera cố định, ánh xạ theo trục thế giới có thể dễ dự đoán. Trong game thứ ba cho xoay camera, ánh xạ tương đối camera thường tạo cảm giác khác. Không có lựa chọn tốt nhất cho mọi game: cần thử khả năng người chơi dự đoán kết quả, nhất là khi camera tự xoay hoặc đổi cảnh.

Camera còn ảnh hưởng tới giao diện, âm thanh và nội dung màn chơi. Nếu mục tiêu đang ở ngoài khung, thiết kế có thể cần mũi tên chỉ hướng hoặc tín hiệu âm thanh. Nếu hai người cùng màn hình thường đi xa nhau, nhóm phải lựa chọn giới hạn khoảng cách, chia màn hình hoặc đổi cấu trúc khu vực chơi.

## 4. Phân loại hình thức chơi mà không gộp nhầm các trục

### 4.1. Số người tham gia và quan hệ mục tiêu

**Chơi đơn** nghĩa là trải nghiệm chính do một người tham gia với hệ thống. Có nhân vật do máy điều khiển không tự biến game thành nhiều người chơi.

**Nhiều người chơi** cần được mô tả thêm bằng quan hệ giữa mục tiêu của những người tham gia:

- **Hợp tác:** người chơi phối hợp để đạt mục tiêu chung.
- **Đối kháng:** kết quả của các bên có quan hệ cạnh tranh theo luật.
- **Đồng đội:** hợp tác trong đội và cạnh tranh giữa các đội.
- **Mục tiêu hỗn hợp:** có phần việc chung nhưng điểm số hoặc điều kiện kết thúc riêng.
- **Bất đối xứng:** các vai có khả năng, thông tin hoặc trách nhiệm khác nhau. Bất đối xứng có thể xuất hiện trong cả hợp tác lẫn đối kháng.

Hai người cùng có mặt trong một thế giới chưa chắc đang hợp tác. Ngược lại, một trải nghiệm hợp tác có thể không yêu cầu hai người thực hiện hành động cùng lúc. Cần ghi điều kiện thắng, thua hoặc hoàn tất của từng vai để xác định quan hệ thật sự.

### 4.2. Thời gian thực, theo lượt và bất đồng bộ

| Cách tổ chức | Quyết định được ghi nhận thế nào? | Vấn đề phải quy định |
| --- | --- | --- |
| Thời gian thực | Trạng thái tiến triển liên tục theo nhịp mô phỏng; nhiều người có thể thao tác trong cùng khoảng thời gian | Thứ tự xử lý xung đột; tạm dừng; độ trễ input |
| Theo lượt | Quyền quyết định hoặc tiến triển được chia thành lượt | Ai được hành động; hết lượt khi nào; xử lý người chơi không phản hồi |
| Lượt đồng thời | Mỗi người chọn trong một khoảng lượt, sau đó hệ thống giải quyết tập lựa chọn | Giữ bí mật lựa chọn; thứ tự phân giải; trường hợp hòa hoặc xung đột |
| Bất đồng bộ | Người chơi có thể đóng góp vào những thời điểm khác nhau | Hạn chờ; lưu trạng thái; thông báo; dữ liệu nào được nhìn thấy trước |

Theo lượt không đồng nghĩa với bất đồng bộ: hai người có thể ngồi cạnh nhau và luân phiên thao tác liên tục. Một game trực tuyến theo lượt cũng có thể yêu cầu mọi người đang kết nối trong cùng một phiên.

### 4.3. Cùng thiết bị, mạng cục bộ và trực tuyến

**Cùng thiết bị** có thể là cùng màn hình, chia màn hình hoặc luân phiên cầm một bộ điều khiển. Những cách này phát sinh bài toán riêng: phân biệt input của từng người, chia sẻ vùng nhìn và tránh để lộ thông tin bí mật.

**Mạng cục bộ** và **trực tuyến** cho phép các thiết bị trao đổi trạng thái nhưng không tự quy định thể loại, quan hệ mục tiêu hoặc nhịp chơi. Từ góc nhìn nguyên mẫu, bổ sung kết nối làm xuất hiện yêu cầu về mất kết nối, đồng bộ dữ liệu và thẩm quyền quyết định trạng thái. Không nên coi “sau này thêm online” là một thay đổi chỉ ở màn hình chọn chế độ.

Tài liệu [Godot — High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html) mô tả riêng việc thiết lập kết nối và đồng bộ trạng thái. Dùng nó để tra cứu phần triển khai mạng sau khi đã xác định nhu cầu tham gia, không dùng tên API để quyết định game phải hợp tác hay đối kháng.

Cũng cần phân biệt:

- Một game chơi đơn có bảng xếp hạng trực tuyến vẫn có thể giữ vòng chơi chính là chơi đơn.
- Lưu dữ liệu trên dịch vụ từ xa không tự tạo ra chế độ nhiều người.
- Hỗ trợ nhiều nền tảng không đồng nghĩa người dùng các nền tảng đó được chơi chung.
- Chơi chung giữa các nền tảng và chuyển tiến độ giữa các nền tảng là hai khả năng khác nhau.

## 5. Một quy trình chọn cấu hình cho nguyên mẫu

Không nên bắt đầu bằng danh sách thể loại dài rồi chọn mọi thứ hấp dẫn. Hãy đi từ trải nghiệm muốn kiểm chứng tới cấu hình nhỏ nhất có thể chứng minh trải nghiệm đó.

```mermaid
flowchart TD
    A["Mục tiêu trải nghiệm"] --> B["Hành động và quyết định lặp lại"]
    B --> C["Thể loại chính và cơ chế phụ"]
    C --> D["Thông tin người chơi cần quan sát"]
    D --> E["Góc nhìn và điều khiển"]
    C --> F["Quan hệ mục tiêu giữa người chơi"]
    F --> G["Nhịp chơi và phương thức kết nối"]
    E --> H["Phạm vi nguyên mẫu có thể kiểm chứng"]
    G --> H
    H --> I["Chơi thử và ghi nhận điểm khó hiểu"]
    I --> B
```

Trước khi triển khai, nhóm nên trả lời được một bộ câu hỏi ngắn:

1. **Trải nghiệm đích:** muốn người chơi cảm thấy đang suy luận, phản ứng nhanh hay phối hợp?
2. **Hành động lõi:** người chơi làm gì nhiều lần để tiến tới mục tiêu?
3. **Thông tin:** dữ kiện nào luôn thấy, chỉ thấy khi khám phá hoặc chỉ một vai biết?
4. **Quan sát và input:** camera có giúp nhìn đúng dữ kiện đó không, và thao tác có thể dự đoán không?
5. **Quan hệ người chơi:** mục tiêu chung hay riêng; bao nhiêu người được hỗ trợ trong bản này?
6. **Giới hạn:** điều gì được chủ động loại khỏi nguyên mẫu?
7. **Bằng chứng:** sau chơi thử, quan sát nào khiến nhóm giữ hoặc đổi cấu hình?

Số lượng người chơi, thiết bị và phạm vi mạng phải gắn với một phiên bản cụ thể. “Từ một tới nhiều người” là mô tả quá rộng nếu chưa xác định luật khác nhau thế nào khi chỉ có một người.

## 6. Sản phẩm mẫu: Hai công tắc, một cánh cửa

### 6.1. Ý tưởng ban đầu

Nhóm muốn kiểm chứng trải nghiệm **hai người cùng quan sát và phối hợp vị trí**. Trong một phòng, mỗi người điều khiển một nhân vật. Cánh cửa chỉ mở khi hai công tắc ở hai vị trí khác nhau đang được giữ đồng thời. Khi cả hai nhân vật đi qua cửa, màn chơi kết thúc.

Đây là tình huống giả định để luyện mô tả thiết kế. Chưa có yêu cầu kết nối Internet, chiến đấu hoặc hệ thống tiến trình nhân vật.

### 6.2. Bản mô tả đã tách trục để rà soát

```yaml
title: Hai công tắc, một cánh cửa
version_scope: Nguyên mẫu một phòng
experience_goal: Hai người trao đổi để phối hợp vị trí và thời điểm
primary_genre: Giải đố hợp tác
secondary_mechanics:
  - Di chuyển thời gian thực
  - Kích hoạt công tắc bằng vị trí nhân vật
view:
  perspective: Từ trên xuống
  camera: Cố định, thấy toàn bộ phòng
  projection: Trực giao
space:
  movement: Mặt phẳng hai chiều
  height_gameplay: Không có
participation:
  human_players: 2
  relationship: Hợp tác, cùng điều kiện hoàn tất
  role_symmetry: Hai nhân vật có cùng khả năng
  timing: Thời gian thực
  connection: Cùng thiết bị
  display: Một màn hình chung
controls:
  player_1: Một nhóm phím riêng
  player_2: Một nhóm phím riêng, không trùng nhóm thứ nhất
session:
  start: Cả hai nhân vật ở vị trí xuất phát
  completion: Cả hai đã đi vào vùng đích khi cửa mở
  restart: Đặt lại cả hai nhân vật và trạng thái công tắc
excluded:
  - Chơi đơn với nhân vật máy
  - Kết nối mạng
  - Điểm số và bảng xếp hạng
  - Lưu tiến trình qua nhiều màn
```

Đây là bản nháp thiết kế minh họa, không phải cấu hình của một engine cụ thể. Các trục đã rõ hơn nhưng luật cửa và cách khởi động lại vẫn cần chốt ở phần tiếp theo; không coi bản nháp này là đặc tả đã nghiệm thu.

### 6.3. Phát hiện mâu thuẫn trước khi lập trình

Mô tả trên có một vấn đề quan trọng: nếu cửa chỉ mở khi **cả hai công tắc đang được giữ**, người chơi phải rời công tắc để đi qua cửa. Với hai người và không có cơ chế giữ công tắc bằng vật thể, điều kiện hoàn tất có thể không đạt được.

Nhãn “giải đố hợp tác” không giải quyết mâu thuẫn đó. Nhóm phải lựa chọn một luật cụ thể. Với nguyên mẫu này, chọn:

> Khi cả hai công tắc cùng được kích hoạt, cửa được mở cố định tới khi khởi động lại màn. Việc rời công tắc không đóng cửa.

Sau quyết định đó, chuỗi hoàn tất rõ ràng là:

1. Hai người tìm và đi tới hai công tắc.
2. Hệ thống nhận diện hai công tắc cùng hoạt động và chốt trạng thái cửa mở.
3. Hình ảnh và âm thanh báo rõ việc mở cửa.
4. Hai người rời công tắc, đi qua cửa và vào vùng đích.
5. Khi cả hai ở đích, hệ thống chuyển sang trạng thái hoàn tất, không tiếp tục tính tương tác trong phòng.

**Phân tích các quyết định:**

- Góc nhìn từ trên xuống, cố định giúp cả hai nhìn thấy quan hệ giữa vị trí công tắc và cửa; người chơi không phải giải thêm bài toán điều khiển camera.
- Một màn hình chung phù hợp vì nguyên mẫu chỉ có một phòng nhỏ; nó giảm nhu cầu xử lý hai camera nhưng không phù hợp nếu sau này cho hai người đi quá xa nhau.
- Hai vai đối xứng giúp nhóm tập trung kiểm chứng phối hợp vị trí trước khi thử khả năng riêng của từng vai.
- Chơi cùng thiết bị loại khỏi nguyên mẫu bài toán truyền trạng thái qua mạng; quyết định này không chứng minh phiên bản trực tuyến sẽ có cùng chất lượng trải nghiệm.
- Cửa mở cố định là một lựa chọn thiết kế cho bản này, không phải thuộc tính mặc định của mọi game hợp tác.

### 6.4. Tình huống biên và điều cần quan sát

Nếu một người nhấn khởi động lại khi người kia đang ở đích, cả hai nhân vật, công tắc, cửa và trạng thái hoàn tất phải được đặt lại như cùng một lần chơi mới. Chỉ đưa nhân vật về vị trí xuất phát mà quên trạng thái cửa sẽ làm sai luật.

Nếu một người có thể điều khiển đồng thời cả hai nhân vật quá dễ, nguyên mẫu có thể chưa tạo nhu cầu phối hợp như mục tiêu ban đầu. Khi chơi thử, hãy quan sát người chơi có trao đổi để phân công hay không, có nhận biết thời điểm cửa mở không và có hiểu điều kiện “cả hai tới đích” không. Không nên lập tức thêm mạng, chiến đấu hoặc điểm số để che vấn đề của vòng lặp cốt lõi.

### 6.5. Bản chốt và mô hình luật chạy được

Bản giao triển khai giữ nguyên các trục ở mục 6.2 và bổ sung ba quy ước cuối: cửa mở có chốt; chỉ hoàn tất khi **cả hai đang ở đích**; khởi động lại đặt lại toàn bộ phiên. Trong bản mô hình, vị trí được rút gọn thành bốn vùng `start`, `switchA`, `switchB`, `exit`; một lệnh `move` đại diện cho nhân vật vừa tới vùng đó. Đây không phải mã xử lý phím, camera hay va chạm của engine. Nó kiểm chứng luật đầu-cuối trước khi nhóm đầu tư vào phần hiển thị.

Mã JavaScript sau không cần thư viện ngoài. Có thể dán toàn bộ vào console JavaScript của trình duyệt hoặc lưu thành `two-switches.js` rồi chạy bằng Node.js. Phần kiểm chứng ném lỗi nếu kết quả không khớp, thay vì chỉ in trạng thái để người học tự đoán.

```javascript
function newSession() {
  return { positions: ["start", "start"], doorOpen: false, completed: false };
}

function update(state, event) {
  if (event.type === "restart") return newSession();
  if (state.completed) return state;
  const validZones = ["start", "switchA", "switchB", "exit"];
  if (event.type !== "move" || ![0, 1].includes(event.player) ||
      !validZones.includes(event.to)) {
    throw new Error("Lệnh di chuyển không hợp lệ");
  }
  // Chưa mở cửa thì không được tới đích ở phía sau cửa.
  if (event.to === "exit" && !state.doorOpen) return state;
  const positions = state.positions.slice();
  positions[event.player] = event.to;
  const bothSwitches = positions.includes("switchA") && positions.includes("switchB");
  const doorOpen = state.doorOpen || bothSwitches;
  return {
    positions,
    doorOpen,
    completed: doorOpen && positions.every(zone => zone === "exit")
  };
}

function check(condition, message) {
  if (!condition) throw new Error(message);
}

let state = newSession();
state = update(state, { type: "move", player: 0, to: "exit" });
check(state.positions[0] === "start", "Không được qua cửa đang đóng");
state = update(state, { type: "move", player: 0, to: "switchA" });
check(!state.doorOpen, "Một công tắc chưa đủ mở cửa");
state = update(state, { type: "move", player: 1, to: "switchB" });
check(state.doorOpen && !state.completed, "Mở cửa không đồng nghĩa hoàn tất");
state = update(state, { type: "move", player: 0, to: "exit" });
check(state.doorOpen && !state.completed, "Rời công tắc không đóng cửa");
state = update(state, { type: "move", player: 1, to: "exit" });
check(state.completed, "Cả hai tới đích phải hoàn tất");
console.log("Hoàn tất:", state.completed);

state = update(state, { type: "move", player: 0, to: "start" });
check(state.completed && state.positions[0] === "exit", "Khóa tương tác khi hoàn tất");
state = update(state, { type: "restart" });
check(!state.doorOpen && !state.completed &&
      state.positions.every(zone => zone === "start"), "Khởi động lại phải xóa trạng thái cũ");
console.log("Đặt lại:", state.positions.join(", "), state.doorOpen, state.completed);

let rejected = false;
try {
  update(state, { type: "move", player: 2, to: "switchA" });
} catch (error) {
  rejected = error instanceof Error;
}
check(rejected, "Chỉ có hai chỉ số nhân vật hợp lệ: 0 và 1");
console.log("Tất cả kiểm chứng đều đạt");
```

Kết quả mong đợi:

```text
Hoàn tất: true
Đặt lại: start, start false false
Tất cả kiểm chứng đều đạt
```

Mô hình phản ánh **hai nhân vật hợp tác trong cùng một phiên**, không triển khai trao đổi mạng và không tự chứng minh người thật sẽ phối hợp tốt. Khi ghép vào engine, hình ảnh/âm thanh đọc trạng thái cửa và trạng thái hoàn tất; điều khiển ánh xạ riêng cho từng người. Camera cố định vẫn là quyết định hiển thị độc lập, không phải thuộc tính mà hàm `update` tự suy ra.

**Tiêu chí bàn giao của nguyên mẫu:** Với cửa đang đóng, một nhân vật không tới được vùng đích; khi hai công tắc cùng hoạt động, cửa chốt mở; khi một người rời công tắc, cửa vẫn mở; khi chỉ một người ở đích, phiên chưa hoàn tất; khi cả hai ở đích, phiên hoàn tất; sau khởi động lại, cả hai về xuất phát và cửa đóng. Những tiêu chí này nối mô tả thể loại với luật cụ thể, thay vì chỉ kiểm tra xem nhãn “hợp tác” có xuất hiện trong tài liệu không.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Viết “game nhập vai” rồi mặc định phải có chế tạo, giao dịch và hội thoại phân nhánh | Nhãn thể loại bị dùng thay đặc tả; nhóm triển khai thêm hệ thống không phục vụ vòng lặp chính | Viết hành động lõi và điều kiện thành công trước; tách cơ chế phụ, đánh dấu rõ tính năng bị loại khỏi bản thử |
| Ghi “từ trên xuống = 2D” | Nhầm góc quan sát với dữ liệu và vật lý; dễ chọn sai công cụ hoặc giới hạn di chuyển | Ghi riêng ba dòng: không gian luật chơi, cách dựng hình, vị trí/phép chiếu camera |
| Cứ có hai người là dựng máy chủ | Nhầm số người với phương thức kết nối; tăng phạm vi trước khi có nhu cầu | Chọn cùng thiết bị, LAN hoặc trực tuyến theo cách hai người tham gia; bản cùng thiết bị không cần thêm máy chủ mạng |
| Đổi camera mà giữ mọi ánh xạ input và bố trí màn cũ | Hướng thao tác hoặc thông tin cần thiết có thể không còn đọc được; người chơi mất định hướng | Ghi hướng “lên” theo trục nào; kiểm thử lại góc khuất, mục tiêu ngoài khung và thao tác khi camera đổi hướng |
| Thêm thể loại phụ nhưng không ghi tác động tới phạm vi | Mỗi cơ chế mới có thể kéo theo giao diện, dữ liệu, âm thanh, hoạt ảnh và cân bằng | Với từng cơ chế phụ, nêu mục tiêu trải nghiệm, phần việc phát sinh và phép thử chứng minh nên giữ nó |
| Ghi “chơi online, có cloud save” rồi kết luận đã hỗ trợ chơi chéo | Nhầm giao tiếp trong phiên với lưu tiến độ; người chơi hai nền tảng có thể không vào chung trận | Đặc tả riêng chơi chéo và chuyển tiến độ; đặt ca thử cho từng khả năng, không lấy kết quả của khả năng này nghiệm thu khả năng kia |

## Bài thực hành

**1. Tách một mô tả bị gộp nhãn.** Một game cho một người đẩy hộp trên lưới để mở đường tới đích; không tính thời gian. Hình ảnh dùng mô hình 3D, camera từ trên xuống trực giao, di chuyển chỉ trên mặt phẳng, sau màn có thể gửi điểm lên bảng xếp hạng. Nộp bảng ít nhất sáu trục mô tả và một câu giải thích vì sao bảng xếp hạng không đủ biến vòng chơi thành nhiều người thời gian thực.

**2. So sánh hai cách quan sát.** Một mê cung có lối thoát ở phía bắc, tường che tầm nhìn và các biển chỉ đường đặt ở ngã rẽ. So sánh bản camera thứ nhất với bản camera từ trên xuống cố định; hai bản đều cho một người tìm lối ra, không thêm kẻ địch hay đồng hồ. Nộp bảng thông tin người chơi biết ở mỗi bản, cách quy định hướng di chuyển và hai ca chơi thử chứng minh người chơi nhận ra biển chỉ đường. Nêu dữ kiện chưa đủ để quyết định bản nào tốt hơn.

**3. Xử lý mâu thuẫn về hình thức chơi.** Một game bài cho hai người cạnh tranh, mỗi người có ba lá bí mật, đánh luân phiên trên một máy tính chỉ có một màn hình. Bản nháp luôn vẽ cả hai bộ bài ở dưới màn hình. Không được thêm mạng và không được đổi thành bài công khai. Nộp phương án màn hình bàn giao lượt, luật hiển thị khi đang bàn giao, cách người chơi xác nhận đã nhận máy và ba tiêu chí nghiệm thu. Ghi rõ giới hạn riêng tư mà phần mềm một màn hình không thể bảo đảm nếu người kia cố nhìn trộm.

**4. Thiết kế phiên quản lý khu vườn.** Người chơi quản lý một khu vườn nhỏ: mỗi ngày chọn trồng, tưới hoặc bán cây; hai người thay phiên trên một thiết bị và dùng chung tiền, đất, cây. Luật kết thúc ngày và quan hệ mục tiêu chưa được chốt. Nộp bản mô tả ngắn gồm vòng lặp, thể loại chính, góc nhìn và dữ kiện cần thấy, số người, nhịp chơi, kết nối, điều kiện đổi lượt, kết thúc ngày và dữ liệu cần giữ. Chủ động chốt quan hệ mục tiêu thành một phương án rõ ràng, đánh dấu các luật mới là lựa chọn của bạn, nêu một giới hạn phạm vi và một ca biên khi người thứ hai không tiếp tục chơi.

Không có duy nhất một cấu hình đúng cho các bài thiết kế mở. Một phương án tốt phải nhất quán giữa mục tiêu, luật và thông tin hiển thị; không tự suy quan hệ hợp tác chỉ vì hai người dùng chung tài nguyên hoặc thiết bị.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Thể loại/cơ chế:** giải đố đẩy hộp, suy luận vị trí; **góc nhìn:** từ trên xuống; **biểu diễn:** mô hình 3D; **không gian luật:** lưới trên mặt phẳng; **tham gia:** một người điều khiển; **nhịp:** không bị áp lực thời gian, mỗi thao tác hợp lệ đổi trạng thái; **kết nối:** vòng chơi cục bộ, gửi điểm sau màn; **phiên:** từ bố trí đầu tới điều kiện thoát. Không có thông tin người khác cùng tác động trạng thái phòng theo thời gian thực; bảng xếp hạng chỉ so sánh kết quả. Dữ kiện không đủ kết luận engine chạy mô phỏng theo lượt hay liên tục, nên không tự thêm điều đó.
2. **Thứ nhất:** thấy hướng đang nhìn, biển sau góc tường có thể bị che; có thể dùng tiến/lùi theo hướng nhìn và điều khiển quay. **Từ trên xuống:** có thể thấy mặt bằng trong khung nhưng phải chốt có che vùng khuất hay không; có thể dùng hướng bắc cố định theo trục thế giới. Ca thử một: bắt đầu quay ngược biển, kiểm tra người chơi tìm thấy hướng đi mà không cần người hướng dẫn. Ca thử hai: tiếp cận một ngã rẽ có tường che biển, ghi có thấy/đọc được biển ở mỗi bản không. Chưa biết mục tiêu là cảm giác khám phá hay lập kế hoạch, độ cao/cỡ chữ biển, kích thước khung và khả năng người chơi; vì thế không thể chọn chỉ bằng tên camera.
3. Sau khi kết thúc lượt, che toàn bộ bài riêng, hiện màn bàn giao chỉ có tên người nhận; không để nút xem bài của người trước còn tác dụng. Người nhận nhấn xác nhận rồi mới mở bài của chính mình; bài đối thủ vẫn úp. Ba tiêu chí: bàn giao không lộ mặt lá nào; xác nhận đúng người chỉ mở ba lá của họ; kết thúc lượt lại che bài trước khi máy được chuyển tay. Cần quy ước người không cầm lượt quay đi hoặc dùng vật che; phần mềm không ngăn được người đứng cạnh nhìn màn hình sau khi bài đã mở, nên không tuyên bố riêng tư tuyệt đối.
4. Một phương án: quản lý hợp tác, camera từ trên xuống, một khu vườn và một quỹ tiền chung, không chia điểm riêng. Mỗi ngày A chọn một hành động hợp lệ rồi B chọn một hành động hợp lệ; cuối lượt B mới tăng ngày và cập nhật cây đúng một lần. Hiện ô đất, cây, trạng thái cần nước, tiền và tên người đang có lượt. Lưu trạng thái vườn, ngày, tiền và người đang có lượt; không đổi lượt vì rê chuột hay xem bảng. Loại khỏi bản thử thị trường trực tuyến. Nếu B ngừng chơi, cho lưu và tạm dừng, không tự cho A thêm lượt hoặc bán cây hộ B. Đây là luật đề xuất, không phải dữ kiện bắt buộc: nó giúp kiểm chứng cùng quản lý tài nguyên mà không làm mơ hồ thời điểm tăng ngày.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “góc nhìn thứ nhất” chưa đủ xác định game thuộc thể loại nào?
2. Hai người cùng một đội, cùng màn hình và hành động thời gian thực thuộc những trục nào? Có buộc phải dùng Internet không?
3. Một game chuyển tiến độ giữa điện thoại và máy tính đã chắc cho hai nền tảng chơi chung một trận chưa? Vì sao?
4. Camera trực giao trong một cảnh có mô hình 3D có làm luật di chuyển tự động thành hai chiều không?
5. “AAA, mobile, free-to-play” còn thiếu dữ kiện gì để một lập trình viên bắt đầu dựng vòng chơi?
6. Vì sao thêm chế độ trực tuyến sau bản cùng thiết bị không chỉ là thêm nút chọn phòng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Góc nhìn chỉ mô tả cách quan sát, không nói hành động hay thách thức chính. Cùng camera thứ nhất có thể là khám phá, giải đố hoặc hành động, nên cần mô tả vòng lặp và điều kiện thành công.
2. “Hai người” là số người tham gia, “cùng đội” là quan hệ mục tiêu, “cùng màn hình” là cách hiển thị, “thời gian thực” là nhịp tương tác. Có thể dùng một thiết bị với hai nhóm điều khiển; Internet không suy ra từ các nhãn đó.
3. Chưa. Chuyển tiến độ là đọc/ghi trạng thái giữa các thiết bị, còn chơi chéo cần các máy tham gia cùng phiên với giao thức và luật tương thích. Kiểm chứng lưu tiến độ không thay cho kiểm chứng phiên chơi chung.
4. Không. Phép chiếu là cách đưa cảnh lên màn hình; số chiều di chuyển do mô hình và luật giới hạn. Nhân vật có thể được phép đổi độ cao ngay cả khi camera trực giao, hoặc bị giữ trên mặt phẳng khi dùng phối cảnh.
5. Các nhãn nói tới định vị sản xuất, nền tảng và kinh doanh nhưng chưa cho biết người chơi làm gì, thấy gì, thắng/thua ra sao và trạng thái đổi thế nào. Phải bổ sung cơ chế, input, phiên và tiêu chí thử trước khi suy ra hệ thống cần xây.
6. Bản trực tuyến phát sinh trao đổi/đồng bộ trạng thái, quy định bên có thẩm quyền, độ trễ, người rời phiên và kết nối lại. Các việc đó ảnh hưởng trực tiếp tới luật và phản hồi; nút chọn phòng chỉ là giao diện của một phần yêu cầu.

</details>

## Checklist nghiệm thu

- [ ] Mô tả thể loại bằng hành động và quyết định cốt lõi, không chỉ liệt kê nhãn.
- [ ] Tách góc nhìn, phép chiếu, cách dựng hình và không gian luật chơi thành các dòng riêng.
- [ ] Nêu số người hỗ trợ và điều kiện thành công của từng vai trong phiên bản đang thử.
- [ ] Chốt quan hệ hợp tác/đối kháng, không suy từ việc dùng chung thiết bị hoặc tài nguyên.
- [ ] Chỉ rõ nhịp tương tác và thời điểm đổi lượt hoặc ghi nhận hành động.
- [ ] Ghi cùng thiết bị, LAN hay trực tuyến; tách chơi chéo khỏi chuyển tiến độ.
- [ ] Quy định hướng input khi camera đổi vị trí hoặc hướng nhìn.
- [ ] Kiểm tra thông tin quan trọng và dữ kiện bí mật có hiển thị đúng cho từng người.
- [ ] Có đường đi từ trạng thái đầu tới hoàn tất; không để luật công tắc chặn mọi lời giải.
- [ ] Ca khởi động lại đặt lại toàn bộ dữ liệu phiên, kể cả cửa và cờ hoàn tất.
- [ ] Liệt kê tính năng bị loại khỏi nguyên mẫu và bằng chứng chơi thử cần thu thập.
- [ ] Đối chiếu mô tả thể loại với ít nhất một ca bình thường và một ca biên cụ thể.

## Tổng kết

Thể loại, góc nhìn và hình thức chơi là các trục mô tả khác nhau. Dùng chúng như một bộ câu hỏi thiết kế: người chơi làm gì, nhìn thấy gì, thao tác thế nào, tham gia cùng ai và theo nhịp nào. Với nguyên mẫu, một mô tả cụ thể kèm phạm vi loại trừ có giá trị hơn một chuỗi nhãn hấp dẫn nhưng không giải thích được luật chơi.

## Tài liệu tham khảo

- [Valve — Steamworks: Steam Tags](https://partner.steamgames.com/doc/store/tags): Đối chiếu cách mô tả thể loại, góc nhìn, đặc điểm hình ảnh và tính năng bằng nhiều nhóm nhãn; không dùng nhãn cửa hàng thay cho đặc tả luật chơi.
- [Godot Engine — Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html): Tra mục `ProjectionType` để phân biệt trực giao và phối cảnh trong chính camera 3D.
- [Godot Engine — High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html): Tra phần khởi tạo mạng, kết nối và đồng bộ để nhận diện công việc phát sinh khi chuyển từ cùng thiết bị sang phiên qua mạng.
- [MDN — JavaScript: Control flow and error handling](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Control_flow_and_error_handling): Tra câu lệnh điều kiện và `throw`/`try`/`catch` dùng trong mô hình luật và các kiểm chứng của sản phẩm mẫu.
