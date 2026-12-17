# Hiển thị HUD theo thông tin cần cho quyết định của người chơi

> **Trọng tâm bài học:** Thiết kế HUD từ quyết định người chơi cần đưa ra, rồi chiếu state đã xác nhận thành nhãn, đồng hồ, thanh và gợi ý có nghĩa. **Nguyên tắc cốt lõi:** HUD không tự tạo điểm, tiêu tài nguyên hay tiến clock gameplay; tính đúng của mô hình dữ liệu phải được kiểm tra tách biệt với khả năng đọc và thao tác trên bản build thật.

## Mục tiêu học tập

- Lập ma trận nối một thông tin HUD với quyết định, thời điểm cần biết và hậu quả nếu đọc sai.
- Phân biệt state đã xác nhận, ý định thao tác và thông báo một lần; không cho HUD trở thành nơi sở hữu điểm hoặc tài nguyên.
- Định nghĩa đơn vị và quy tắc làm tròn cho đồng hồ, phân số tài nguyên và các trường hợp chưa có dữ liệu.
- Chọn gợi ý tương tác ổn định mà vẫn thay ngay khi điều kiện hợp lệ biến mất.
- Tính bố cục theo vùng an toàn và kích thước nội dung đã đo, phát hiện trường hợp không thể đặt đủ thay vì thu nhỏ chữ vô hạn.
- Thiết kế bộ kiểm thử gồm số liệu, luồng state, resize và kiểm tra thực tế; nêu đúng giới hạn của từng loại bằng chứng.

Một HUD có thể hiển thị đúng mọi con số mà vẫn khiến người chơi quyết định sai: đồng hồ trông như đã hết khi còn một phần giây, thanh nước còn đầy vì đang chạy hiệu ứng trễ, hoặc dòng “Tưới cây” nhấp nháy giữa hai luống. Bài học này xây dựng HUD từ câu hỏi người chơi cần trả lời, rồi mới chọn chữ, thanh, biểu tượng và vị trí.

Ví dụ xuyên suốt là một nhà kính hư cấu. Người chơi điều khiển robot chăm cây, nhận điểm sau khi thao tác được xác nhận, mang một lượng nước hữu hạn và hoàn thành lượt chơi có thời hạn. Không cần đồ họa hay âm thanh để chạy mô hình JavaScript; phần nhìn, nghe và thao tác trong engine phải được kiểm tra riêng.

## 1. Bối cảnh và điều kiện đầu vào

Kiến thức cần có: vòng lặp cập nhật, biến trạng thái, mảng và hàm JavaScript, tọa độ hình chữ nhật. Không cần biết Godot để chạy ví dụ; các điểm tích hợp ở cuối bài chỉ giúp chuyển hợp đồng sang một engine cụ thể.

**Phạm vi:** HUD là lớp thông tin trong lúc chơi. Màn hình chính, hệ điều hướng menu, cấu hình phụ đề và màn hình kết quả đầy đủ là những hệ liên quan nhưng không được triển khai trọn vẹn ở đây. Một nút tạm dừng có thể thuộc HUD, song nó phải giao lệnh cho hệ điều hướng thay vì tự sửa thời gian mô phỏng.

## 2. Bắt đầu bằng quyết định, không bằng danh sách biến

### 2.1. Ma trận thông tin–quyết định

Đừng đưa một biến lên HUD chỉ vì debug đang có nó. Hãy viết một câu dạng: “Người chơi cần biết X để quyết định Y, trước thời điểm Z”.

| Thông tin trong nhà kính | Quyết định nó phục vụ | Khi cần biết | Biểu diễn ban đầu | Dữ liệu không cần công khai |
|---|---|---|---|---|
| Điểm đã được xác nhận | Có tiếp tục thử nhiệm vụ phụ hay chuyển mục tiêu? | Sau một kết quả và khi xem tiến độ | Nhãn “Điểm: 12” | Số lượng yêu cầu đang chờ xử lý |
| Thời gian còn lại | Kịp tới luống xa hay nên chọn luống gần? | Liên tục khi lượt chơi có giới hạn | “Còn 00:18” | Thời gian CPU của từng hệ |
| Nước còn lại và sức chứa | Tưới tiếp hay tới trạm nạp? | Trước thao tác tốn nước | “Nước: 2/10” kèm thanh tỷ lệ | Toàn bộ hàng đợi âm thanh nước chảy |
| Đối tượng đang có thể tương tác | Lệnh tương tác hiện áp dụng vào đâu? | Khi có đối tượng phù hợp | Tên hành động và đối tượng | Danh sách mọi collider được quét |
| Lý do thao tác chưa dùng được | Cần thay đổi điều kiện nào? | Khi người chơi nhìn thấy lựa chọn bị chặn | “Tưới luống A — cần thêm nước” | Tên lớp hoặc mã lỗi nội bộ |
| Dữ liệu đang chậm cập nhật | Có nên tin trạng thái tức thời này? | Khi nguồn cập nhật bị gián đoạn | Cảnh báo rõ, tạm ẩn gợi ý thực thi | Stack trace của transport |

Một thông tin có thể cần ở nhiều nơi nhưng không nhất thiết cùng độ chi tiết. Trong khi di chuyển, “Nước: 2/10” giúp chọn đường. Trong bảng chi tiết, người chơi có thể xem dự báo nhu cầu từng luống. Chép cả bảng dự báo lên HUD chỉ để tránh mở bảng chi tiết có thể che mất luống cây cần quan sát.

### 2.2. Ba tầng ưu tiên, không phải ba cỡ chữ cố định

Với ca nhà kính, chia nội dung thành:

1. **Quyết định ngay:** thao tác hiện hành, tài nguyên không đủ, thông tin thời gian quyết định một hành động đang cân nhắc.
2. **Định hướng lượt chơi:** điểm, tiến độ, lượng nước và thời gian thông thường.
3. **Tra cứu:** giải thích hệ số điểm, lịch sử thao tác, thống kê chi tiết.

Tầng thứ nhất không có nghĩa luôn nhấp nháy, phát âm lớn hoặc phủ giữa màn hình. Một cảnh báo ổn định, ở vị trí dự đoán được, thường ít tranh chú ý hơn một hiệu ứng mới mỗi frame. Nếu hai cảnh báo quan trọng đồng thời xuất hiện, chính sách phải nói rõ cái nào chiếm vị trí nổi bật và cái nào vẫn tồn tại trong nhãn phụ.

Ví dụ, mẫu chạy bên dưới ưu tiên một thông báo trạng thái theo thứ tự: dữ liệu cũ → kết thúc lượt → tạm dừng → nước thấp → sắp hết giờ. Nhãn nước và đồng hồ vẫn hiện. Vì vậy một dòng “Sắp hết nước” không làm biến mất giá trị thời gian. Đây là lựa chọn riêng cho bài, không phải thứ tự đúng cho mọi trò chơi.

### 2.3. Giảm tải mà không giấu luật

Có thể rút gọn thông tin không liên quan đến chế độ hiện tại. Chế độ tham quan không dùng nước có thể hiện “Nước: không áp dụng” ở bản kiểm thử rồi bỏ hẳn khối đó trong layout sản phẩm. Không dùng số 0 thay cho “không áp dụng”: 0/10 nghĩa là có hệ tài nguyên nhưng đang cạn.

Tương tự, chưa nhận state không phải là đã đạt 0 điểm. Dấu “—” cùng “Đang chờ dữ liệu” tránh bịa ra một kết quả. Nếu người chơi đang xem lại lượt hoàn tất đã được xác nhận, điểm cuối có thể lưu ổn định mà không cần heartbeat như dữ liệu đang diễn ra.

## 3. Hợp đồng dữ liệu: HUD là phép chiếu, không là trọng tài

### 3.1. Luồng một chiều

Mô hình cơ bản là:

**Mô phỏng có thẩm quyền → snapshot đã xác nhận → phép chiếu HUD → renderer.**

Hành động của người chơi đi theo đường khác:

**Thiết bị nhập → ý định hành động → kiểm tra điều kiện trong gameplay → state mới.**

Nếu nhấn tương tác, HUD không tự trừ nước rồi hy vọng gameplay làm theo. Nó có thể hiển thị “Đang xử lý” nếu thiết kế cần phản hồi chờ, nhưng số nước có thẩm quyền chỉ đổi khi snapshot xác nhận. Với trò chơi có dự đoán trên client, phải có hợp đồng riêng cho giá trị tạm dự đoán và cách hòa giải; mẫu này cố ý không triển khai dự đoán.

```mermaid
flowchart TD
    A["Ý định tương tác"] --> B["Gameplay kiểm tra điều kiện"]
    B --> C{"Kết quả đã được xác nhận?"}
    C -->|"Chưa"| D["Giữ số liệu đã xác nhận"]
    C -->|"Có"| E["Xuất snapshot có revision"]
    E --> F["Kiểm tra toàn bộ gói dữ liệu"]
    F --> G{"Đúng context và mới hơn?"}
    G -->|"Không"| H["Bỏ gói cũ hoặc báo mâu thuẫn"]
    G -->|"Có"| I["Chiếu nhãn, tỷ lệ và gợi ý"]
    I --> J["So sánh view cũ với view mới"]
    J --> K["Chỉ cập nhật thuộc tính đổi"]
    K --> L["Kiểm tra bố cục và khả năng đọc"]
    D --> I
```

State trả lời “hiện là bao nhiêu”; sự kiện trả lời “điều gì vừa xảy ra”. Nhãn điểm lấy từ state. Hiệu ứng “+1” có thể lấy từ sự kiện có định danh để tránh phát trùng. Không được lấy sự kiện làm nguồn duy nhất của tổng điểm nếu HUD có thể bị đóng, tái tạo hoặc bỏ lỡ một số sự kiện.

### 3.2. Các trường của snapshot

| Trường | Ý nghĩa trong bài | Ràng buộc chính |
|---|---|---|
| context | Định danh phiên/lượt mà HUD đã được mount vào | Không tự đổi context khi thấy một gói lạ |
| revision | Thứ tự công bố snapshot trong context | Số nguyên an toàn, tăng; bản trùng không gia hạn độ tươi |
| tick | Tick mô phỏng đã được xác nhận | Không lùi trong cùng context |
| hz | Số tick mô phỏng trên một giây | 1–240 trong mô hình |
| remainingTicks | Thời lượng còn lại theo clock gameplay | Không âm; không bị HUD tự trừ |
| score | Điểm hiện có | Không âm; là kết quả chứ không là số ý định |
| mode | playing, paused hoặc complete | Điều khiển ý nghĩa và khả năng hiển thị gợi ý |
| water | null hoặc cặp value/max | null là không áp dụng; max dương; value nằm trong miền |
| prompts | Ảnh chụp đầy đủ ứng viên đã qua lớp gameplay | Tối đa 16 trong mô hình; không phải luồng thêm/xóa từng phần |

Giới hạn 16 ứng viên là hợp đồng có chủ ý của ví dụ. Nó không chứng minh quét vật lý hay sắp xếp trong trò chơi thật luôn có chi phí tốt. Nếu một khu vườn thực có hàng nghìn đối tượng, hệ tương tác phải giảm tập trước khi xuất dữ liệu cho HUD. Không im lặng cắt 16 phần tử đầu vì thứ tự đó có thể loại mất lựa chọn quan trọng nhất.

Ở đây parser chọn các trường cần dùng và chuẩn hóa thứ tự prompts theo id. Nó không phải bộ giải mã giao thức mạng hoàn chỉnh, bộ xác thực chống gian lận hay công cụ xử lý dữ liệu không tin cậy tùy ý. Cần thêm giới hạn kích thước gói, version schema, quyền truy cập và quan sát lỗi trong sản phẩm.

### 3.3. Vì sao cả context và revision đều cần thiết?

Sau khi chơi lại, một gói chậm của lượt trước có thể có revision lớn hơn lượt mới. So sánh mỗi revision sẽ nhận nhầm. Context là ranh giới; chỉ quản lý vòng đời mới có quyền gọi mount cho lượt mới.

Trong cùng context:

- Revision nhỏ hơn bản hiện tại bị bỏ.
- Revision bằng và nội dung chuẩn hóa giống nhau là bản trùng.
- Revision bằng nhưng nội dung khác là mâu thuẫn, không chọn ngẫu nhiên gói đến sau.
- Revision lớn hơn nhưng tick lùi là lỗi hợp đồng; rewind có chủ đích cần một context hoặc giao thức riêng.

Việc kiểm tra cả gói trước khi sửa state bảo đảm một ứng viên cuối danh sách bị hỏng không khiến điểm đổi còn gợi ý giữ của gói trước. Mô hình còn sao chép dữ liệu và đóng băng bản đã nhận, nên caller sửa object gốc không âm thầm sửa HUD.

## 4. Đồng hồ và thanh tài nguyên: đúng nghĩa trước khi đẹp

### 4.1. Làm tròn đồng hồ

Với R tick còn lại và tốc độ h tick/giây, số giây nguyên hiển thị là:

**S = ceil(R / h).**

Khi R = 1 và h = 10, hiển thị 1 giây, không hiển thị 0. Khi R = 0 mới hiển thị 00:00. Định dạng mm:ss của bài cho phép số phút dài hơn hai chữ số; nếu sản phẩm có thời lượng dài, cần đo chiều rộng thật hoặc đổi sang hh:mm:ss.

Ceil là lựa chọn biểu diễn cho countdown này. Nó không tạo thêm thời gian chơi và không quyết định việc hết giờ. Gameplay so sánh clock của chính nó. Với một đồng hồ ghi thành tích hoặc thời gian đã trôi qua, quy tắc làm tròn có thể khác; cần ghi trong đặc tả thay vì dùng chung một hàm không xét ý nghĩa.

Mẫu không giảm remainingTicks theo frame. 120 lần render không nhận state mới vẫn có cùng giá trị. Điều này tránh trôi clock khi pause hoặc giảm tốc mô phỏng. Đổi lại, nguồn phải công bố snapshot đủ đều cho trải nghiệm mong muốn. Mẫu dùng ngưỡng stale 1.000 ms chỉ để minh họa: bản còn tươi tại đúng ngưỡng, cũ khi vượt ngưỡng. Đây không phải SLA mạng được khuyến nghị.

Để một HUD ở chế độ paused không bị báo cũ giả, producer trong bài tiếp tục công bố revision mới với tick và remainingTicks không đổi. Lượt complete là snapshot cuối bất biến đã xác nhận nên được miễn stale. Nếu “complete” của hệ thật vẫn có thể bị sửa kết quả, không được áp dụng miễn trừ đó mà không có giao thức kết thúc đáng tin cậy.

### 4.2. Tỷ lệ không thay thế số tuyệt đối

Với lượng nước V và sức chứa C > 0, tỷ lệ thanh là V/C. Thanh 20% chưa đủ cho quyết định nếu một hành động tốn 3 lượt mà bình chỉ còn 2. Số “2/10” và lý do “cần thêm nước” bổ sung ý nghĩa thao tác.

Đừng chia cho 0 rồi dùng clamp để che NaN. Trong mô hình, max = 0 là lỗi; null mới biểu diễn chế độ không có tài nguyên. Một dữ liệu lỗi không được biến thành thanh rỗng có vẻ hợp lệ.

Trong sản phẩm, có thể vẽ thêm phần đuôi giảm chậm để người chơi nhận biết thay đổi. Phần đuôi đó là trang trí: số chính và phần thanh có ý nghĩa dùng được phải phản ánh giá trị xác nhận ngay. Nếu phần sáng trang trí còn tới 70% trong khi nước thực chỉ còn 20%, phải có quy ước nhìn rõ; nếu không, hiệu ứng đẹp đang nói dối về khả năng hành động.

### 4.3. Hysteresis cho cảnh báo, không cho số liệu

Chọn một ngưỡng bật và một ngưỡng tắt khác nhau:

- Bật cảnh báo khi tỷ lệ ≤ 20%.
- Đã bật thì giữ cho đến tỷ lệ ≥ 30%.
- Luôn hiển thị đúng V và C, kể cả trong dải 20–30%.

Đây là một latch trình bày, không sửa luật tiêu thụ nước. Ở 25%, cảnh báo có thể bật nếu trước đó từng xuống 20%, hoặc tắt nếu trước đó đang cao rồi mới giảm tới 25%. Vì trạng thái quá khứ có ý nghĩa, test phải ghi đường đi tới 25%, không chỉ một mẫu cuối.

Khi đổi sức chứa, mô hình tính lại theo tỷ lệ mới. Khi water chuyển sang null, latch bị xóa. Khi mount lượt mới, latch cũng bị xóa. Sản phẩm khác có thể cần đặt cảnh báo theo số lượt dùng thực tế thay vì phần trăm, đặc biệt khi mỗi dụng cụ có chi phí khác nhau.

## 5. Gợi ý tương tác: ổn định nhưng không “dính” sai

### 5.1. Phân biệt đủ điều kiện hình học và có thể thực hiện

Lớp gameplay đã lọc phạm vi, quyền điều khiển và hình học thích hợp trước khi xuất prompts. Một ứng viên có thể hiện nhưng không thực hiện được vì thiếu nước. Trạng thái available và reason giúp nói rõ điều này.

HUD không tự tìm collider, không tự kéo dài tầm tương tác và không coi dòng chữ đang hiện là giấy phép thực hiện. Khi nhấn, gameplay kiểm tra lại id, version và điều kiện hiện tại. Nhân vật có thể đã bước đi hoặc một hệ khác vừa dùng luống cây sau snapshot gần nhất.

Label nên nói về hành động ngữ nghĩa: “Tưới luống A”, “Nạp nước”. Glyph phím được ghép từ bản đồ nhập hiện tại, không ghi cứng “Nhấn E” trong dữ liệu gameplay. Khi người chơi đổi phím hoặc chuyển tay cầm, nghĩa hành động giữ nguyên, biểu tượng nhập đổi. Chỉ cần giữ input glyph cũ trong một frame không làm sai số điểm, nhưng có thể làm người chơi bấm nhầm; đây là một kênh cập nhật riêng phải được kiểm tra.

### 5.2. Thứ tự chọn của ví dụ

Chọn theo:

1. available trước unavailable.
2. Priority lớn trước.
3. Khoảng cách nhỏ trước.
4. Id theo thứ tự ổn định nếu còn hòa.

Cùng lớp availability và priority, giữ đối tượng cũ nếu đối thủ mới chưa gần hơn quá 2 dm ảo. Ví dụ A cách 5 dm, B cách 4 dm: đang giữ A thì vẫn A. B phải cách 2 dm mới thắng vì 2 + 2 < 5. Khi B có priority cao hơn hoặc A hết hạn, không áp dụng giữ này.

Khoảng cách dm trong code là đơn vị nguyên của thế giới ảo, không phải đo đạc thực. Nếu engine dùng world-unit khác, đổi đơn vị ở adapter. Đừng so một giá trị world-unit với ngưỡng “2” vốn được viết cho dm.

untilTick dùng khoảng nửa mở: ứng viên chỉ còn hiệu lực khi tick < untilTick. Tại đúng hạn, phải mất. Tính ổn định không được vượt qua ranh giới hợp lệ. Khi state đang cũ, mẫu ẩn hoàn toàn gợi ý thực thi; các số còn lại được báo là dữ liệu cũ. Điều đó không thay thế việc từ chối yêu cầu tại gameplay.

### 5.3. Đổi thứ tự mảng không được đổi gợi ý

API vật lý hoặc tập hợp object có thể trả ứng viên theo thứ tự khác giữa hai lần gọi. Một phép “lấy phần tử đầu” gây nhấp nháy dù thế giới không đổi. Tiebreak bằng định danh cố định làm kết quả tái hiện được và giúp gỡ lỗi.

Không dùng một danh sách giữ vĩnh viễn không xóa để đạt ổn định. Mỗi snapshot là tập đầy đủ, có giới hạn. Khi ứng viên không còn trong snapshot mới, nó không được giữ chỉ vì HUD vẫn nhớ id. Việc giữ theo oldId chỉ áp dụng nếu ứng viên đó còn hợp lệ trong tập mới.

## 6. Ví dụ hoàn chỉnh: một lượt nhà kính, một nguồn sự thật

### 6.1. Dữ kiện độc lập

Ta xét riêng một lượt garden:round1, tốc độ 10 tick/giây:

| Mốc | Dữ kiện đã xác nhận | HUD cần thể hiện |
|---|---|---|
| Chưa có snapshot | Không biết điểm, nước hoặc thời gian | Dấu “—”, thông báo chờ |
| Revision 1, tick 0 | 0 điểm; 6/10 nước; 600 tick còn lại | 0 điểm, 01:00, 6/10 |
| Render lặp 120 lần | Không có xác nhận gameplay mới | Không tự cộng điểm hoặc trừ tick |
| Revision 2, tick 4 | Một kết quả thành công; tổng điểm 1; còn 596 tick | 1 điểm; vẫn 01:00 theo ceil |
| Revision 2 gửi lại | Trùng nội dung | Không đổi số, không giả làm dữ liệu mới |
| Revision 3, tick 5, paused | State tạm dừng đã xác nhận | Giữ countdown, có nhãn tạm dừng, không gợi ý thao tác |
| Mount garden:round2 | Lượt mới do quản lý vòng đời chỉ định | Quay về chưa biết cho đến snapshot lượt mới |

Trong bản demo in cuối chương trình, revision 2 còn 2/10 nước để minh họa cảnh báo. Đó là một fixture minh họa khác với trace 6/10 mặc định; nó không mô phỏng chính xác một lần tưới đã làm hao 4 đơn vị. Luật tiêu thụ nước nằm ngoài projector. Việc tách fixture giúp không biến một con số test thành luật gameplay ngầm.

### 6.2. Những lựa chọn thiết kế cần bảo vệ được

**Điểm là số tổng trong snapshot.** Mở lại HUD vẫn ra 1, không phụ thuộc việc đã xem sự kiện tăng điểm hay chưa.

**Bản trùng không gia hạn độ tươi.** Một bộ phát lại cùng một gói cũ 60 lần/giây không thể làm nguồn dữ liệu trông còn sống. Nếu hệ cần heartbeat, heartbeat phải có định danh hoặc revision có ý nghĩa riêng.

**Toàn gói được kiểm tra trước khi nhận.** Nếu prompt cuối có untilTick = Infinity, điểm trong cùng gói cũng không được áp dụng.

**Trình bày không sửa thời gian.** Tạm dừng hay thay đổi frame rate không làm một widget tự tiến simulation clock.

**Thông tin cũ được giữ có nhãn.** Xóa hết số thành 0 sẽ làm người chơi hiểu nhầm đã mất tài nguyên. Giữ số cuối mà không cảnh báo lại khiến họ tin vào giá trị tức thời. Mẫu chọn giữ giá trị cuối và báo cũ, đồng thời ẩn gợi ý có thể thực thi.

**Layout có kết quả “không đủ chỗ”.** Một thuật toán không thể làm toàn bộ nội dung đọc được trên mọi kích thước màn hình. Trả fallback-required buộc thiết kế xử lý ranh giới thay vì tuyên bố một bố cục bị cắt là thành công.

### 6.3. Đầu vào, đầu ra và điều không được tuyên bố

Đầu vào chương trình là các snapshot và kích thước đo giả định đã nêu. Đầu ra là view dữ liệu, quyết định bố cục hình chữ nhật, danh sách thuộc tính cần cập nhật và các assertion. Sản phẩm hoàn chỉnh là chương trình tự chứa ở mục 7: chạy nguyên khối để nhận view mẫu có “Điểm: 1”, “Còn 01:00”, “Nước: 2/10”, trạng thái nước thấp và dòng `PASS checks=2191`. Trace mặc định ở bảng 6.1 và fixture in ở cuối chương trình được tách rõ; cả hai cùng kiểm chứng rằng chỉ state đã xác nhận mới đổi số HUD.

Không có cửa sổ game, phông chữ, giọng đọc hoặc thiết bị nhập thật được tạo ra. Kiểm thử số học không cho phép nói “HUD đã đọc được trên điện thoại”, “đã đạt chuẩn tiếp cận” hoặc “không làm giảm FPS”. Nó chỉ chứng minh các trường hợp mô hình được kiểm tra có kết quả như mô tả.

## 7. Chương trình JavaScript tự chứa

Dán toàn bộ khối dưới vào một tệp JavaScript và chạy bằng Node.js có hỗ trợ các cấu trúc ECMAScript đang dùng. Không cần thư viện ngoài hoặc asset. Những hàm kiểm tra ở đầu chỉ phục vụ bài thực hành; chúng không ghi state game lên ổ đĩa.

Chương trình cố ý không triển khai thuật toán vật lý, nhận input thiết bị, chống gian lận hoặc hệ networking. Tham số nowMs là số nguyên millisecond từ clock trình bày đơn điệu; nếu dùng performance.now(), adapter cần lấy phần nguyên và giữ cùng gốc clock trong một lần mount.

```javascript
"use strict";

let checks = 0;
function ok(value, message = "check") {
  checks++;
  if (!value) throw new Error(message);
}
function eq(actual, expected, message = "equal") {
  ok(JSON.stringify(actual) === JSON.stringify(expected),
     message + ": " + JSON.stringify(actual));
}
function throws(fn, message = "must reject") {
  let failed = false;
  try { fn(); } catch (_) { failed = true; }
  ok(failed, message);
}
function int(x, name, min = 0, max = Number.MAX_SAFE_INTEGER) {
  if (!Number.isSafeInteger(x) || x < min || x > max)
    throw new TypeError("Invalid " + name);
  return x;
}
function text(x, name, max = 100) {
  if (typeof x !== "string" || !x.trim() || [...x].length > max)
    throw new TypeError("Invalid " + name);
  return x;
}
function cmp(a, b) { return a < b ? -1 : a > b ? 1 : 0; }
function identity(x) {
  if (typeof x !== "string" || !/^[a-z0-9:-]{1,60}$/.test(x))
    throw new TypeError("Invalid identity");
  return x;
}
function normalizeSnapshot(s) {
  if (!s || typeof s !== "object" || Array.isArray(s))
    throw new TypeError("Invalid snapshot");
  const context = identity(s.context);
  const revision = int(s.revision, "revision");
  const tick = int(s.tick, "tick");
  const hz = int(s.hz, "hz", 1, 240);
  const remainingTicks = int(s.remainingTicks, "remainingTicks", 0, 20736000);
  const score = int(s.score, "score", 0, 999999999);
  if (!["playing", "paused", "complete"].includes(s.mode))
    throw new TypeError("Invalid mode");
  let water = null;
  if (s.water !== null) {
    if (!s.water || typeof s.water !== "object")
      throw new TypeError("Invalid water");
    const max = int(s.water.max, "water.max", 1, 1000000);
    water = { value: int(s.water.value, "water.value", 0, max), max };
  }
  if (!Array.isArray(s.prompts) || s.prompts.length > 16)
    throw new TypeError("Invalid prompt list");
  const seen = new Set();
  const prompts = s.prompts.map(p => {
    if (!p || typeof p !== "object") throw new TypeError("Invalid prompt");
    const id = identity(p.id);
    if (seen.has(id)) throw new TypeError("Duplicate prompt id");
    seen.add(id);
    if (typeof p.available !== "boolean")
      throw new TypeError("Invalid availability");
    return {
      id, version: int(p.version, "prompt.version"),
      priority: int(p.priority, "prompt.priority", 0, 100),
      distanceDm: int(p.distanceDm, "prompt.distanceDm", 0, 100000),
      untilTick: int(p.untilTick, "prompt.untilTick"),
      available: p.available,
      label: text(p.label, "prompt.label", 80),
      reason: p.available ? "" : text(p.reason, "prompt.reason", 100)
    };
  }).sort((a, b) => cmp(a.id, b.id));
  return { context, revision, tick, hz, remainingTicks,
           score, mode: s.mode, water, prompts };
}
function clockLabel(ticks, hz) {
  int(ticks, "ticks", 0, 20736000);
  int(hz, "hz", 1, 240);
  const sec = Math.ceil(ticks / hz);
  const mm = Math.floor(sec / 60);
  const ss = sec % 60;
  return String(mm).padStart(2, "0") + ":" +
         String(ss).padStart(2, "0");
}
function choosePrompt(list, tick, oldId) {
  const candidates = list.filter(p => p.untilTick > tick);
  candidates.sort((a, b) =>
    Number(b.available) - Number(a.available) ||
    b.priority - a.priority ||
    a.distanceDm - b.distanceDm ||
    cmp(a.id, b.id));
  if (!candidates.length) return null;
  const best = candidates[0];
  const old = candidates.find(p => p.id === oldId);
  // Retain only within the same availability/priority class.
  // A 2-dm margin reduces flicker; it never expands valid geometry.
  if (old && old.available === best.available &&
      old.priority === best.priority &&
      best.distanceDm + 2 >= old.distanceDm)
    return old;
  return best;
}
function deepFreeze(o) {
  if (o && typeof o === "object") {
    Object.freeze(o);
    for (const value of Object.values(o)) deepFreeze(value);
  }
  return o;
}
class HudProjection {
  constructor(context) { this.mount(context); }
  mount(context) {
    this.context = identity(context);
    this.state = null;
    this.signature = "";
    this.receivedMs = 0;
    this.lastNow = 0;
    this.lowWater = false;
    this.promptId = null;
  }
  checkClock(nowMs) {
    int(nowMs, "presentation clock");
    if (nowMs < this.lastNow)
      throw new RangeError("Presentation clock moved backward");
  }
  accept(raw, nowMs) {
    // Validate the entire incoming packet before changing any field.
    const next = normalizeSnapshot(raw);
    this.checkClock(nowMs);
    if (next.context !== this.context) return "wrong-context";
    const sig = JSON.stringify(next);
    if (this.state && next.revision === this.state.revision) {
      if (sig !== this.signature) throw new Error("Conflicting revision");
      // A duplicate is not evidence that the producer is fresh.
      return "duplicate";
    }
    if (this.state && next.revision < this.state.revision) return "old";
    if (this.state && next.tick < this.state.tick)
      throw new Error("Tick rewind requires a new context");
    const nextLow = next.water === null ? false :
      this.lowWater ? next.water.value / next.water.max < 0.30 :
                      next.water.value / next.water.max <= 0.20;
    const prompt = choosePrompt(next.prompts, next.tick, this.promptId);
    this.state = deepFreeze(next);
    this.signature = sig;
    this.lowWater = nextLow;
    this.promptId = prompt ? prompt.id : null;
    this.receivedMs = nowMs;
    this.lastNow = nowMs;
    return "accepted";
  }
  view(nowMs) {
    this.checkClock(nowMs);
    this.lastNow = nowMs;
    if (!this.state) {
      return deepFreeze({
        known: false, stale: false, score: "Điểm: —",
        timer: "Thời gian: —", resource: "Nước: —",
        ratio: null, waterWarning: false,
        status: "Đang chờ dữ liệu", prompt: null,
        readout: "Đang chờ dữ liệu lượt chơi."
      });
    }
    const s = this.state;
    const stale = s.mode !== "complete" && nowMs - this.receivedMs > 1000;
    const water = s.water === null ? "Nước: không áp dụng" :
                  "Nước: " + s.water.value + "/" + s.water.max;
    const timer = "Còn " + clockLabel(s.remainingTicks, s.hz) +
                  (s.mode === "paused" ? " (tạm dừng)" : "");
    const chosen = s.prompts.find(p => p.id === this.promptId) || null;
    const prompt = !stale && s.mode === "playing" && chosen ? {
      id: chosen.id, version: chosen.version,
      // This is a semantic action label, not a hard-coded physical key.
      text: chosen.available ? chosen.label :
            chosen.label + " — " + chosen.reason,
      enabled: chosen.available
    } : null;
    let status = "";
    if (stale) status = "Dữ liệu cũ: đang chờ cập nhật";
    else if (s.mode === "complete") status = "Lượt chơi đã kết thúc";
    else if (s.mode === "paused") status = "Đang tạm dừng";
    else if (this.lowWater) status = "Sắp hết nước: tới trạm nạp";
    else if (s.remainingTicks <= s.hz * 10) status = "Sắp hết giờ";
    return deepFreeze({
      known: true, stale, score: "Điểm: " + s.score,
      timer, resource: water,
      ratio: s.water === null ? null : s.water.value / s.water.max,
      waterWarning: this.lowWater, status, prompt,
      readout: ["Điểm " + s.score, timer, water,
                status, prompt ? prompt.text : ""].filter(Boolean).join(". ")
    });
  }
}
class RendererDiff {
  constructor() { this.previous = null; }
  apply(view) {
    const changed = Object.keys(view).filter(k =>
      !this.previous ||
      JSON.stringify(this.previous[k]) !== JSON.stringify(view[k]));
    this.previous = view;
    return changed;
  }
}
function planLayout(width, height, insets, metrics) {
  int(width, "width", 1, 10000);
  int(height, "height", 1, 10000);
  for (const k of ["left", "right", "top", "bottom"])
    int(insets[k], "inset." + k, 0, 10000);
  for (const k of ["gap", "cardH", "promptH", "minCardW"])
    int(metrics[k], "metrics." + k, 1, 10000);
  const safe = {
    x: insets.left, y: insets.top,
    w: width - insets.left - insets.right,
    h: height - insets.top - insets.bottom
  };
  if (safe.w <= 0 || safe.h <= 0)
    throw new RangeError("Empty safe region");
  const { gap, cardH, promptH, minCardW } = metrics;
  const row = safe.w >= 3 * minCardW + 2 * gap;
  const topH = row ? cardH : 3 * cardH + 2 * gap;
  // Do not pretend that arbitrarily small windows fit every HUD item.
  if (safe.w < minCardW || topH + gap + promptH > safe.h)
    return { mode: "fallback-required", safe, cards: [], prompt: null };
  const cardW = row ? (safe.w - 2 * gap) / 3 : safe.w;
  const cards = Array.from({ length: 3 }, (_, i) => ({
    x: safe.x + (row ? i * (cardW + gap) : 0),
    y: safe.y + (row ? 0 : i * (cardH + gap)),
    w: cardW, h: cardH
  }));
  const prompt = { x: safe.x, y: safe.y + safe.h - promptH,
                   w: safe.w, h: promptH };
  return { mode: row ? "row" : "stack", safe, cards, prompt };
}

// Fixtures and executable checks.
function prompt(id, distanceDm, extra = {}) {
  return { id, version: 1, priority: 30, distanceDm, untilTick: 1000,
           available: true, label: "Tương tác: " + id, reason: "", ...extra };
}
function snapshot(extra = {}) {
  return { context: "garden:round1", revision: 1, tick: 0, hz: 10,
           remainingTicks: 600, score: 0, mode: "playing",
           water: { value: 6, max: 10 },
           prompts: [prompt("bed-a", 5)], ...extra };
}
const hud = new HudProjection("garden:round1");
eq(hud.view(0).known, false);
eq(hud.view(0).score, "Điểm: —");
eq(hud.accept(snapshot(), 0), "accepted");
eq(hud.view(0).timer, "Còn 01:00");
eq(hud.view(0).score, "Điểm: 0");
// Preparing or redrawing never awards points.
const diff = new RendererDiff();
ok(diff.apply(hud.view(0)).length > 0);
for (let frame = 1; frame <= 120; frame++) {
  eq(hud.view(frame).score, "Điểm: 0");
  eq(diff.apply(hud.view(frame)), []);
}
const scored = snapshot({ revision: 2, tick: 4, score: 1,
                         remainingTicks: 596 });
eq(hud.accept(scored, 400), "accepted");
eq(hud.view(400).score, "Điểm: 1");
eq(hud.accept(scored, 500), "duplicate");
eq(hud.accept(snapshot(), 600), "old");
eq(hud.view(600).score, "Điểm: 1");
const conflict = { ...scored, score: 999 };
throws(() => hud.accept(conflict, 600));
eq(hud.view(600).score, "Điểm: 1");
eq(hud.view(1400).stale, false);
eq(hud.view(1401).stale, true);
eq(hud.view(1401).prompt, null);
// Duplicate delivery cannot keep stale data looking fresh.
eq(hud.accept(scored, 1450), "duplicate");
eq(hud.view(1450).stale, true);
eq(hud.view(1450).timer, "Còn 01:00");
eq(hud.accept(snapshot({ revision: 3, tick: 5, score: 1,
  remainingTicks: 595, mode: "paused" }), 1500), "accepted");
eq(hud.view(1500).timer, "Còn 01:00 (tạm dừng)");
eq(hud.view(1500).prompt, null);
eq(hud.accept(snapshot({ context: "garden:round2", revision: 4 }), 1500),
   "wrong-context");
throws(() => hud.accept(snapshot({ revision: 4, tick: 4 }), 1500));
eq(hud.view(1500).score, "Điểm: 1");
throws(() => hud.view(1499));
hud.mount("garden:round2");
eq(hud.view(0).known, false);
eq(hud.accept(snapshot({ context: "garden:round2", revision: 0 }), 0),
   "accepted");
eq(hud.view(0).score, "Điểm: 0");

const finished = new HudProjection("garden:round1");
finished.accept(snapshot({ mode: "complete", score: 12 }), 0);
eq(finished.view(60000).stale, false);
eq(finished.view(60000).status, "Lượt chơi đã kết thúc");
eq(finished.view(60000).prompt, null);

// Timer boundary oracle, independent quotient/remainder calculation.
for (let hz = 1; hz <= 120; hz++) {
  for (const ticks of [0, 1, hz, hz + 1, 59 * hz, 60 * hz, 61 * hz]) {
    const seconds = Math.floor(ticks / hz) + (ticks % hz === 0 ? 0 : 1);
    const expected = String(Math.floor(seconds / 60)).padStart(2, "0") +
                     ":" + String(seconds % 60).padStart(2, "0");
    eq(clockLabel(ticks, hz), expected);
  }
}
throws(() => clockLabel(-1, 10));
throws(() => clockLabel(1, 0));

const low = new HudProjection("garden:round1");
for (const [i, value, expected] of [
  [1, 2, true], [2, 2.5, null], [3, 2, true],
  [4, 3, false], [5, 2, true], [6, 0, true]
]) {
  if (expected === null) {
    throws(() => low.accept(snapshot({ revision: i, tick: i,
      water: { value, max: 10 } }), i));
  } else {
    low.accept(snapshot({ revision: i, tick: i,
      water: { value, max: 10 } }), i);
    eq(low.view(i).waterWarning, expected);
  }
}
low.accept(snapshot({ revision: 7, tick: 7, water: { value: 25, max: 100 } }), 7);
eq(low.view(7).waterWarning, true);
eq(low.view(7).ratio, 0.25);
low.accept(snapshot({ revision: 8, tick: 8, water: null }), 8);
eq(low.view(8).ratio, null);
eq(low.view(8).waterWarning, false);
eq(low.view(8).resource, "Nước: không áp dụng");

// Prompt stability and exact expiry.
const a = prompt("bed-a", 5), b = prompt("bed-b", 4);
eq(choosePrompt([a, b], 0, null).id, "bed-b");
eq(choosePrompt([a, b], 0, "bed-a").id, "bed-a");
eq(choosePrompt([a, prompt("bed-b", 2)], 0, "bed-a").id, "bed-b");
eq(choosePrompt([a, prompt("bed-b", 8, { priority: 31 })], 0, "bed-a").id,
   "bed-b");
eq(choosePrompt([a, prompt("bed-b", 1, {
  available: false, reason: "Cần thêm nước", priority: 100
})], 0, null).id, "bed-a");
eq(choosePrompt([prompt("bed-a", 1, { untilTick: 9 })], 9, "bed-a"), null);
for (let d = 0; d < 100; d++) {
  const list = [prompt("bed-z", d), prompt("bed-a", d)];
  eq(choosePrompt(list, 0, null).id, "bed-a");
  eq(choosePrompt([...list].reverse(), 0, null).id, "bed-a");
}

// Invalid packets are atomic, including a bad last prompt.
const atomic = new HudProjection("garden:round1");
atomic.accept(snapshot(), 0);
const before = JSON.stringify(atomic.view(0));
for (const bad of [
  snapshot({ revision: -1 }),
  snapshot({ remainingTicks: NaN }),
  snapshot({ water: { value: 11, max: 10 } }),
  snapshot({ water: { value: 0, max: 0 } }),
  snapshot({ prompts: [a, { ...b, untilTick: Infinity }] }),
  snapshot({ prompts: [a, a] }),
  snapshot({ prompts: Array.from({ length: 17 }, (_, i) => prompt("p-" + i, i)) }),
  snapshot({ prompts: [prompt("bed-a", 1, { available: false, reason: "" })] })
]) {
  throws(() => atomic.accept(bad, 1));
  eq(JSON.stringify(atomic.view(0)), before);
}
const raw = snapshot({ revision: 2 });
atomic.accept(raw, 1);
raw.score = 200;
raw.water.value = 0;
raw.prompts[0].label = "changed outside";
eq(atomic.view(1).score, "Điểm: 0");
eq(atomic.view(1).resource, "Nước: 6/10");
eq(atomic.view(1).prompt.text, "Tương tác: bed-a");

// Layout is numeric geometry, not a font/visual accessibility proof.
const insets = { left: 16, right: 16, top: 16, bottom: 16 };
for (const width of [320, 360, 640, 1280, 1920]) {
  for (const height of [240, 480, 720, 1080]) {
    for (const scale of [1, 1.5, 2]) {
      const m = { gap: Math.ceil(12 * scale), cardH: Math.ceil(44 * scale),
                  promptH: Math.ceil(72 * scale), minCardW: Math.ceil(160 * scale) };
      const layout = planLayout(width, height, insets, m);
      if (layout.mode === "fallback-required") {
        eq(layout.cards, []);
        eq(layout.prompt, null);
        continue;
      }
      const s = layout.safe;
      for (const r of [...layout.cards, layout.prompt]) {
        ok(r.x >= s.x && r.y >= s.y && r.w > 0 && r.h > 0);
        ok(r.x + r.w <= s.x + s.w + 1e-8);
        ok(r.y + r.h <= s.y + s.h + 1e-8);
      }
      for (let i = 0; i < layout.cards.length; i++) {
        const r = layout.cards[i];
        ok(r.y + r.h + m.gap <= layout.prompt.y);
        for (let j = i + 1; j < layout.cards.length; j++) {
          const q = layout.cards[j];
          ok(r.x + r.w <= q.x || q.x + q.w <= r.x ||
             r.y + r.h <= q.y || q.y + q.h <= r.y);
        }
      }
    }
  }
}
throws(() => planLayout(20, 20, insets,
  { gap: 12, cardH: 44, promptH: 72, minCardW: 160 }));
const demo = new HudProjection("garden:round1");
demo.accept(snapshot(), 0);
demo.accept(snapshot({ revision: 2, tick: 4, score: 1,
  water: { value: 2, max: 10 }, remainingTicks: 596 }), 400);
console.log(JSON.stringify({
  score: demo.view(400).score,
  timer: demo.view(400).timer,
  resource: demo.view(400).resource,
  status: demo.view(400).status,
  stableFrames: 120
}, null, 2));
console.log("PASS checks=" + checks);
```

Một lần chạy thành công in kết quả:

```json
{
  "score": "Điểm: 1",
  "timer": "Còn 01:00",
  "resource": "Nước: 2/10",
  "status": "Sắp hết nước: tới trạm nạp",
  "stableFrames": 120
}
```

Tiếp sau là dòng `PASS checks=2191`. Đây là số assertion của phiên bản chương trình trong bài, không phải số mẫu người chơi hay số frame engine đã render.

### 7.1. Đọc chương trình theo trách nhiệm

- `normalizeSnapshot` kiểm tra toàn gói, sao chép dữ liệu cần dùng và chuẩn hóa thứ tự ứng viên.
- `HudProjection.accept` thực hiện ranh giới context/revision/tick, cập nhật latch cảnh báo và chọn prompt.
- `HudProjection.view` tạo view để renderer đọc. Nó có clock trình bày riêng cho stale nhưng không thay tick mô phỏng.
- `RendererDiff` chỉ phát hiện khóa nào có giá trị khác. Nó chưa gọi API nhãn, thanh hoặc accessibility tree.
- `planLayout` giải hình học với kích thước nội dung do caller cung cấp. Nó không đo chữ và không vẽ widget.

Tách theo trách nhiệm giúp chẩn đoán: nếu `score` trong view sai, xem state và accept; nếu view đúng nhưng chữ trên màn hình sai, xem renderer hoặc vòng đời binding. Nếu nhãn bị cắt, không sửa điểm số để chuỗi ngắn hơn; xem đo chữ, constraints và bố cục.

### 7.2. Giới hạn cố ý của stale và revision

Mỗi lần accept snapshot mới được coi là một mẫu mới từ producer, ngay cả khi tick đứng yên vì paused. Vì thế “mới” ở đây là revision mới trong context hợp lệ, không phải chỉ “có byte vừa đến”. Trong kiến trúc nhiều nguồn hoặc mạng, cần xác thực revision, đánh dấu thời điểm nguồn phát và xử lý độ trễ thích hợp; không để một component tùy ý tự tăng revision để che nguồn chết.

Mẫu dùng receivedMs để nhận biết khoảng trống giữa các lần công bố. Nó không đo được tuổi thật của dữ liệu trước khi gói tới. Một gói có tick cũ nhưng revision lớn và clock phía nguồn sai có thể vượt qua một số kiểm tra hiện tại. Sản phẩm cần hợp đồng về clock/sequence của chính nguồn, không thể suy tuổi nguồn hoàn chỉnh từ clock nhận.

`mount` là thao tác vòng đời có thẩm quyền. Đặt context từ chính gói đến rồi gọi mount sẽ vô hiệu hóa bảo vệ chống gói cũ khác lượt. Khi resume hoặc reconnect, hệ quản lý phải quyết định đang tiếp tục cùng lượt, tái đồng bộ hay tạo context mới; HUD không tự đoán.

### 7.3. Dirty update không đồng nghĩa “không tốn gì”

`RendererDiff` vẫn so sánh view, và `view` vẫn tạo object/chuỗi. Nó minh họa việc không ghi lại thuộc tính hiển thị khi không đổi, không phải bộ renderer cấp phát bằng 0. Với HUD lớn:

1. Đo số lần layout, cập nhật text và rebuild mesh thật trong profiler.
2. Tách giá trị ít đổi khỏi thành phần có animation mỗi frame.
3. Không biến cả cây UI thành dirty vì một số giây thay đổi.
4. Giữ cache theo locale, phông chữ, thiết bị nhập và tỷ lệ chữ đúng phiên bản.
5. Vô hiệu cache khi các điều kiện đo chữ đổi.
6. Đo lại sau tối ưu; assertion đếm khóa đổi không phải benchmark CPU/GPU.

Có thể nhận snapshot 10 lần/giây nhưng render 60 lần/giây. Không cần ép toàn HUD cập nhật text 60 lần/giây nếu chuỗi đang y hệt. Ngược lại, gợi ý vừa mất hiệu lực không nên bị giữ thêm 500 ms chỉ để tiết kiệm một lần cập nhật.

## 8. Bố cục thích nghi mà vẫn giữ nghĩa thông tin

### 8.1. Tách vùng an toàn, số đo nội dung và quy tắc bố trí

Một layout có ít nhất ba đầu vào:

- Vùng viewport thực dành cho người chơi đó.
- Insets tránh phần bị che hoặc vùng thiết kế muốn chừa.
- Kích thước nội dung đo từ phông chữ, bản dịch và tùy chọn hiện tại.

Trong code, width/height/insets/metrics dùng cùng một hệ đơn vị pixel logic của lớp layout. Không trộn pixel vật lý với tọa độ world hoặc giá trị đã qua UI scale hai lần. Giá trị “16” chỉ là fixture; sản phẩm phải xác định safe area thực hoặc insets theo nền tảng.

Tính:

**W_safe = W − left − right**  
**H_safe = H − top − bottom**

Nếu W_safe hoặc H_safe không dương, input không tạo vùng hợp lệ và bị từ chối. Không đặt một widget ở tọa độ âm rồi gọi đó là fallback. Một cảnh báo cấu hình rõ tốt hơn một UI hỏng âm thầm.

`minCardW` là bề rộng tối thiểu đã đo cho một thẻ, `cardH` là chiều cao tối thiểu cho nhãn/thanh và `promptH` là chiều cao prompt sau khi wrap. Tham số là số đo, không phải giả định “mọi ký tự đều rộng 8 px”. Với chữ Việt, glyph và dấu kết hợp phải được đo bằng đúng phông và shaping của bản build.

### 8.2. Khi nào dùng hàng, khi nào dùng cột?

Có ba thẻ trong mẫu: điểm, đồng hồ và nước.

- Đủ `3 × minCardW + 2 × gap` thì xếp một hàng.
- Không đủ bề rộng nhưng đủ chiều cao thì xếp cột.
- Vẫn không đủ cho các thẻ, khoảng cách và prompt thì trả `fallback-required`.

Với vùng an toàn 608 px, minCardW = 160 và gap = 12: cần 504 px nên xếp hàng. Mỗi thẻ rộng (608 − 24)/3 = 194,666… px. Fraction ở layout logic là hợp lệ; renderer phải áp dụng chính sách pixel snapping nếu cần, đồng thời kiểm tra không tạo khe hở hoặc chồng lấn sau làm tròn.

Với viewport 360 × 720 và insets 16 mọi cạnh, vùng an toàn là 328 × 688. Bộ đo cơ bản 160/44/72/12 không đủ cho một hàng nên xếp cột. TopH = 3 × 44 + 2 × 12 = 156. Cần tổng 156 + 12 + 72 = 240, nhỏ hơn 688, nên đủ.

Nếu scale chữ gấp đôi, fixture dùng minCardW = 320, cardH = 88, promptH = 144, gap = 24. Trong cùng vùng an toàn 328 × 688 vẫn xếp cột; topH = 312 và tổng cần 480, còn đủ. Viewport thấp 360 × 400 chỉ có 368 px chiều cao nên phải fallback. Đừng suy rằng “scale 200% luôn vừa” chỉ vì test trên khung cao.

### 8.3. Fallback là một quyết định sản phẩm

Khi nhận fallback-required, có thể:

- Dùng bố cục ngắn gọn khác đã được kiểm tra, nhưng vẫn giữ số liệu phục vụ quyết định.
- Cho phép mở một bảng tóm tắt tạm dừng đối với trò chơi chơi đơn có hỗ trợ pause.
- Bảo đảm viewport tối thiểu được công bố và hướng dẫn người chơi đổi chế độ hiển thị.
- Phân trang chi tiết không cấp bách, giữ nội dung cấp bách tại chỗ.
- Đổi vị trí hoặc gộp vùng của các thẻ mà không bỏ nhãn nghĩa.

Không được mặc định tạm dừng một phiên nhiều người hoặc tác vụ thời gian thực chỉ vì UI của một người không đủ chỗ. Không thay lặng lẽ cỡ chữ người chơi đã chọn bằng chữ nhỏ hơn. Nếu phải chọn chế độ fallback, hệ cần nói rõ đổi gì và vẫn cho điều khiển bằng phương thức nhập đang dùng.

Trong bài, hàm chỉ báo không đủ. Nó không tự xây bảng chi tiết, bắt focus, pause mô phỏng hay chứng minh thông tin không bị che. Phần kết nối phải được hoàn thiện và thử trong engine.

### 8.4. Điểm nhìn, camera và chia màn hình

HUD cố định theo màn hình khác nhãn nằm trong thế giới. Với nhãn trên luống cây, cần biến đổi world → viewport, xác định đối tượng có nằm sau camera, có bị che và có nên chỉ ra ngoài khung hay không. Một số trên góc HUD không nên tự chạy theo camera thế giới.

Trong Godot, một CanvasLayer có thể phục vụ lớp HUD riêng; với chia màn hình cần gắn đúng viewport cho từng người chơi. Không dùng view của robot A rồi render vào viewport B. [Tài liệu CanvasLayer của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_canvaslayer.html) mô tả phạm vi lớp và viewport; nó không tự quyết định chính sách chia thông tin của trò chơi.

Anchor phù hợp cho quan hệ với cạnh màn hình, còn nhóm nội dung có thay đổi kích thước thường cần layout container. Với Godot, container quản lý vị trí các Control con, nên không vừa nhờ container xếp vừa liên tục gán vị trí thủ công của chính các con đó. Xem [Size and anchors](https://docs.godotengine.org/en/4.5/tutorials/ui/size_and_anchors.html) và [Using Containers](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_containers.html) cho chi tiết API theo phiên bản.

## 9. Đọc được, hiểu được và không phụ thuộc một tín hiệu

### 9.1. Một bộ ngữ nghĩa, nhiều cách trình bày

Từ một giá trị nước xác nhận, có thể tạo:

| Ý nghĩa | Biểu diễn nhìn thấy trong ví dụ | Cách tiếp cận bổ sung có thể triển khai | Điều cần thử riêng |
|---|---|---|---|
| Còn 2 trong 10 lượt nước | Số 2/10 và thanh ngắn | Readout theo yêu cầu | Cách phát âm “hai trên mười” và thứ tự đọc |
| Cảnh báo nước thấp | Chữ “Sắp hết nước” và biểu tượng ổn định | Âm ngắn hoặc thông báo hỗ trợ đọc, tùy chọn | Không lặp mỗi frame hoặc át thông tin khác |
| Gợi ý hiện bị chặn | Tên hành động + lý do | Đọc lý do khi người chơi hỏi/focus | Lý do phải đúng với điều kiện gameplay |
| Nguồn dữ liệu cũ | Nhãn cũ rõ nghĩa, ẩn prompt thực thi | Một thông báo trạng thái có kiểm soát | Không spam khi mất/khôi phục nguồn chập chờn |

Bài học tạo chuỗi `readout` nhưng không kết nối trình đọc màn hình hoặc hệ giọng nói. Không phát toàn bộ readout mỗi lần `view` được gọi. Với đồng hồ, thông báo mỗi frame hoặc mỗi tick sẽ lấp kênh nghe; nên thiết kế ngưỡng thông báo, truy vấn theo yêu cầu và quyền tắt phù hợp.

Màu chỉ nên bổ trợ ý nghĩa. Chữ và biểu tượng cùng là tín hiệu thị giác, nên không đủ để tuyên bố hỗ trợ người không nhìn thấy màn hình. XAG 103 nhấn mạnh việc truyền thông tin thiết yếu qua kênh giác quan bổ sung; lựa chọn cụ thể phải được triển khai và kiểm tra. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues).

### 9.2. Cỡ chữ là số đo trong ngữ cảnh sử dụng

Cỡ phông trong editor không bảo đảm chiều cao glyph cuối cùng hoặc độ đọc được trên thiết bị. Hãy kiểm tra chuỗi thật như “Nước: 2/10 — cần thêm nước”, dấu tiếng Việt, nền sáng/tối và khoảng cách quan sát dự kiến. Cho phép tăng chữ phải đi cùng tăng khung, wrap và bố cục. XAG 101 là tài liệu tham chiếu cho việc hiển thị chữ và khả năng điều chỉnh; không nên coi một fixture 44 px trong mô hình là yêu cầu cỡ chữ của Xbox. [Xbox XAG 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display).

Với ca tự xây, thử ít nhất:

- Chuỗi điểm ngắn và giá trị tối đa được hỗ trợ.
- Đồng hồ đủ dài tới thời lượng tối đa của chế độ.
- Tên luống có dấu, khoảng trắng và trường hợp dài nhất có chủ ý.
- Label hành động khi ghép glyph của bàn phím lẫn tay cầm.
- Cỡ chữ mặc định và cỡ lớn nhất mà sản phẩm cho phép.
- Nền có chuyển động hoặc thay đổi độ sáng ở phía sau HUD.

Nếu một nhãn quan trọng không vừa, dùng cách bố trí khác hoặc mô tả ngắn tương đương. Không cắt “không đủ nước” thành “đủ nước” vì ellipsis hoặc thiếu chiều rộng. Phần bị ẩn phải có đường truy cập có chủ ý, không chỉ tooltip xuất hiện khi rê chuột nếu game hỗ trợ tay cầm.

### 9.3. HUD thụ động không nên cướp focus

Việc số điểm đổi không tự chuyển focus từ điều khiển robot sang một nút trong HUD. Nếu mở bảng pause/chi tiết, hệ điều hướng phải đặt focus rõ ràng trong bảng, giữ focus trong phạm vi modal nếu đúng thiết kế và trả lại điểm hợp lý khi đóng. Không để một widget đã ẩn vẫn nhận xác nhận.

XAG 113 cung cấp hướng dẫn về chỉ báo focus thấy được và tránh focus trên thành phần ẩn/ngoài màn hình. Đây là điểm tích hợp cho HUD có điều khiển, không phải chức năng của projector trong bài. [Xbox XAG 113 — UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling).

Với HUD tự ẩn để chụp ảnh hoặc chế độ nhập vai, cần phân biệt ẩn hình và ngắt state. Có thể không vẽ nhưng vẫn giữ snapshot mới, rồi dựng lại từ state khi hiện. Nếu unsubscribe để tiết kiệm tài nguyên, lúc bật lại phải lấy snapshot hiện tại trước khi tái cho phép gợi ý tương tác.

## 10. Nối mô hình vào engine theo các ranh giới nhỏ

### 10.1. Adapter state

Adapter nhận dữ liệu gameplay, không đọc text từ widget để suy ngược điểm. Nó chuyển đơn vị và kiểm tra gói trước khi gọi projector.

Một trình tự triển khai có thể là:

```text
Sau bước mô phỏng đã commit:
  tạo snapshot cho đúng người chơi và context
  tăng revision công bố theo hợp đồng
  chuyển đơn vị thời gian và khoảng cách một lần
  gửi snapshot nguyên vẹn tới presenter

Trong bước trình bày:
  lấy clock trình bày đơn điệu
  hỏi projector.view(now)
  so sánh view với lần vẽ trước
  gán text, tỷ lệ và trạng thái của các widget bị đổi

Khi rời lượt:
  tháo các kết nối thuộc lượt cũ
  vô hiệu callback chưa xong của lượt cũ
  mount context mới chỉ khi quản lý lượt quyết định
```

Không nhận nửa state của tick này và nửa state tick khác. Nếu điểm commit ở revision 20 nhưng nước lấy từ callback revision 18, người chơi có thể thấy một trạng thái chưa từng tồn tại. Ảnh chụp nhất quán hoặc một cơ chế ghép version rõ ràng tốt hơn một tập listener độc lập không có ranh giới.

Godot tách cập nhật theo frame và cập nhật vật lý; đừng giả định số lần render bằng số tick. Đặt việc quyết định luật ở clock có thẩm quyền, còn vẽ và hiệu ứng ở lớp trình bày thích hợp. [Idle and Physics Processing, Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html).

### 10.2. Adapter widget

Gán text bằng API văn bản literal. Nếu widget có rich text hoặc markup, label từ dữ liệu không được tự trở thành cú pháp định dạng. Chuỗi có dấu ngoặc không nên làm biến mất phần nhãn hoặc chèn nội dung lạ.

Với thanh, cấu hình miền và quy tắc step phù hợp. Nếu dùng tỷ lệ, đặt miền 0–1 hoặc dùng đúng API ratio. Không gán tỷ lệ 0,2 vào một thanh đang chờ 0–100 mà mong nó hiểu là 20%. Trong Godot, Range có min/max/step, ratio và biến thể gán không phát signal. Tránh vòng phản hồi khi cập nhật UI từ state rồi listener lại coi đó là ý định người chơi. [Godot 4.5 — Range](https://docs.godotengine.org/en/4.5/classes/class_range.html).

Cách phân lớp thường an toàn hơn là:

- Widget chỉ đọc như ProgressBar không phát lệnh tiêu thụ.
- Slider cài đặt phát ý định khi người chơi chỉnh.
- Nhận state để đồng bộ slider không được tạo thêm ý định không cần thiết.
- Presenter không nhận quyền thay đổi trực tiếp tài nguyên.

Đối với input remapping, có một bộ giải glyph từ action id sang biểu tượng thiết bị hiện tại. Nhiều action có thể có nhiều binding; cần lựa chọn hiển thị có chủ đích. Không yêu cầu người chơi đoán một biểu tượng không tên hoặc dựa duy nhất vào màu nút.

### 10.3. Vòng đời binding

Một lỗi thường chỉ xuất hiện từ lượt thứ hai: mỗi lần mở HUD lại kết nối signal mới mà không tháo kết nối trước. Một cập nhật điểm phát ba lần, animation lặp, hoặc giọng đọc phát ba câu. Counter từ snapshot có thể vẫn đúng nên test “điểm đúng” không phát hiện hết.

Thử chuỗi:

1. Mount lượt A.
2. Nhận một cập nhật.
3. Ẩn rồi hiện HUD nhiều lần.
4. Kiểm tra mỗi thay đổi chỉ gây số hiệu ứng dự định.
5. Rời lượt A, mount lượt B.
6. Gửi thử callback chậm từ A.
7. Xác nhận B không đổi.

Các kết nối dùng chung lâu dài và kết nối thuộc lượt phải có chủ sở hữu khác nhau. Không giải quyết bằng “disconnect tất cả signal của object” nếu thao tác đó cắt cả listener của hệ khác.

## Lỗi thường gặp và cách sửa

| Dấu hiệu quan sát | Nguyên nhân cần kiểm tra | Cách sửa có thể chứng minh |
|---|---|---|
| Điểm tăng khi mới nhấn tưới | HUD tự cộng trên input | Lấy tổng từ state commit; test ý định bị từ chối |
| Mở lại HUD điểm về 0 | Số liệu chỉ sống trong widget | Hydrate từ snapshot hiện tại trước khi hiện |
| Điểm tăng hai lần | Đếm event thay vì state hoặc listener trùng | Tách counter và effect; kiểm tra vòng đời đăng ký |
| Đồng hồ nhanh hơn khi FPS cao | Trừ một lượng mỗi render | Dùng clock gameplay; render chỉ định dạng |
| 00:00 xuất hiện khi còn 1 tick | Floor countdown ngoài đặc tả | Test R = 0, 1, h, h + 1 theo ceil đã chọn |
| Pause mà timer vẫn giảm | Trộn clock trình bày với simulation | Producer xuất remainingTicks đã pause |
| Thanh nước luôn gần rỗng | Gán 0–1 vào miền 0–100 | Đồng nhất miền ở adapter, test 0/5/10 |
| Thanh ra NaN | Chia sức chứa 0 | Từ chối dữ liệu sai; dùng null cho không áp dụng |
| Cảnh báo chập chờn quanh ngưỡng | Chỉ có một ngưỡng | Latch vào/ra riêng, test cả hai lịch sử |
| Prompt nhảy qua lại | Dựa thứ tự mảng hoặc không có margin | Sort/tiebreak ổn định, giữ có điều kiện |
| Prompt cứ “dính” khi đã đi xa | Hysteresis vượt điều kiện hợp lệ | Lọc hợp lệ trước, mất ứng viên là bỏ ngay |
| Mất nguồn mà số vẫn có vẻ mới | Mọi gói lặp đều reset timeout | Trùng revision không được gia hạn |
| Chữ Việt mất dấu hoặc cắt nhãn | Sai font/fallback hoặc bounds cứng | Dùng chuỗi thật, đo lại, thử bản build xuất |
| Cửa sổ nhỏ mà chữ càng bé | Scale toàn UI để tránh overflow | Thử reflow/fallback, giữ cỡ chữ người chơi |
| Cảnh báo đọc thành tiếng liên tục | Phát readout mỗi frame | Chính sách thông báo theo chuyển trạng thái hoặc yêu cầu |
| HUD đúng dữ liệu nhưng bấm nhầm | Glyph cũ hoặc focus nằm ở widget ẩn | Kiểm tra đổi thiết bị/binding và vòng đời focus |

Một log debug tối thiểu có thể ghi context, revision nhận/bỏ, tick, khóa view đổi, prompt cũ/mới và lý do chọn. Không cần log mọi giá trị mỗi frame. Dữ liệu cá nhân hoặc nội dung trò chuyện của người chơi không cần cho việc sửa một thanh nước; đừng thu thập chỉ vì logger có thể làm.

Khi báo “prompt sai”, hãy lưu fixture có hai ứng viên và state đủ tái hiện. Ảnh một frame không cho biết margin đã đi qua lịch sử nào. Khi báo “đồng hồ trôi”, lưu cả clock gameplay, clock nhận và tần suất công bố; không chỉ một giá trị text cuối.

## Bài thực hành

Các bài dưới độc lập. Không mang state cuối bài trước sang bài sau. Phần đáp án nằm sau đề để người học tự thử trước.

### Bài 1 — Chọn thông tin cho một quyết định

Một lượt nhà kính có ba nhiệm vụ: tưới một luống gần tốn 2 nước nhận 1 điểm, tưới luống xa tốn 3 nước nhận 2 điểm, hoặc tới trạm nạp. Người chơi còn 2/10 nước và 18 giây. HUD hiện tên GPU, FPS, điểm, ngày giờ máy và số lượt tưới đã gửi.

- Chọn ba thông tin cần bổ sung hoặc thay thế để quyết định kế tiếp.
- Chỉ ra ít nhất hai mục nên đưa sang debug/chi tiết.
- Viết một gợi ý cho luống xa mà không ngụ ý thao tác hiện dùng được.
- Nêu dữ liệu còn thiếu để kết luận chắc chắn luống xa có kịp hay không.

**Đầu ra:** một bảng quyết định tối đa sáu dòng và một nhãn gợi ý. Không được tự bịa tốc độ di chuyển hoặc quãng đường.

### Bài 2 — Countdown ở biên tick

Với hz = 20, dùng đúng hàm clockLabel để tính text cho remainingTicks lần lượt là 0, 1, 20, 21, 1.199, 1.200 và 1.201. Dấu chấm trong đề là dấu phân nhóm nghìn: 1.199 nghĩa là 1199 tick.

Sau đó xét hai lần render tại nowMs = 100 và 900, không có snapshot mới và state không stale. Có được tự giảm countdown thêm 16 tick vì đã qua 800 ms không? Giải thích khác biệt giữa định dạng hiển thị và luật hết giờ.

**Đầu ra:** bảy text mm:ss, một quyết định về hai render và một test lỗi cho hz = 0.

### Bài 3 — Latch cảnh báo và sức chứa đổi

Tạo HudProjection mới cho garden:round1, không nhận mẫu nào trước đó. Gửi bốn snapshot mới hợp lệ, revision và tick tăng từ 1 đến 4, nowMs tương ứng 1–4:

1. Nước 25/100.
2. Nước 20/100.
3. Nước 25/100.
4. Nước 30/100.

Giữ các trường khác như fixture snapshot. Ghi waterWarning và ratio sau từng mẫu. Sau đó gửi revision 5, tick 5, nước 25/200 tại nowMs = 5. Latch nên thế nào? Cuối cùng gửi revision 6, tick 6, water = null tại nowMs = 6.

**Đầu ra:** sáu dòng kết quả, kèm lý do tại sao số 25 không đủ để quyết định cảnh báo nếu không biết sức chứa và lịch sử.

### Bài 4 — Chọn prompt không phụ thuộc thứ tự

Tại tick 10, đang giữ A. Cả A và B available = true, priority = 30, untilTick = 11; A cách 5 dm, B cách 4 dm. Hai mảng đầu vào [A, B] và [B, A] phải cho kết quả nào?

Xét riêng ba biến thể tại tick 10:

- B cách 2 dm, các trường khác giữ nguyên.
- B priority = 31 và cách 8 dm.
- A có untilTick = 10; B giữ priority 30, cách 4 dm, untilTick 11.

Với biến thể cuối, kiểm tra thêm tick 11. Sau đó đặt một C không available, priority 100, distanceDm 0, untilTick 20, reason = “Cần chìa khóa ảo”; ở tick 10 A và B đã hết hạn, danh sách chỉ còn C còn hiệu lực.

**Đầu ra:** bảng lựa chọn và câu giải thích vì sao stability không mở rộng phạm vi tương tác. Không sửa hàm chọn để ưu tiên phần tử đầu.

### Bài 5 — State cũ, bản trùng và mở lại HUD

Dùng mới một HudProjection garden:round1. Accept revision 10, tick 100, score 7, remainingTicks 200, hz 10, nước 6/10, prompts mặc định tại nowMs = 100. Đọc view tại nowMs = 1.100 và 1.101. Gửi lại gói revision 10 không đổi tại nowMs = 1.200 rồi đọc view ngay.

Tiếp tục thử revision 10 nhưng score = 8 tại nowMs = 1.200; bắt lỗi. Sau đó mount garden:round2 và đọc view tại nowMs = 0. Một gói context garden:round1, revision 999 đến lúc nowMs = 1 thì phải xử lý thế nào?

**Đầu ra:** stale/prompt cho ba lần đọc đầu; số điểm sau lỗi; giá trị điểm sau mount; mã trả về cho gói sai context. Giải thích cách một renderer mới lấy lại tổng điểm nếu vẫn đang ở cùng lượt và có snapshot hiện tại.

### Bài 6 — Bố cục và bằng chứng có giới hạn

Dùng insets 16 ở bốn cạnh. Đánh giá:

- Viewport 640 × 480, metrics: minCardW 160, cardH 44, promptH 72, gap 12.
- Viewport 360 × 720, cùng metrics.
- Viewport 360 × 400, metrics tăng gấp đôi: 320, 88, 144, 24.

Tính safe rect, mode, chiều cao nhóm thẻ và tổng chiều cao tối thiểu. Với ca đầu, tính bề rộng mỗi thẻ. Với ca không đủ, đề xuất một fallback cho trò chơi chơi đơn có pause, cùng hai điều phải kiểm tra trước khi gọi nó “dùng được bằng tay cầm”.

Bổ sung một thử nghiệm thực tế với chuỗi “Nước: 2/10 — cần thêm nước” ở font đích, phóng chữ lớn và khung hẹp. Ghi rõ phép kiểm tra số học ở Node chứng minh được gì và không chứng minh được gì.

**Đầu ra:** bảng số học, mô tả fallback và một biên bản kiểm tra ngắn có mục “chưa kiểm tra”.

<details>
<summary>Đáp án gợi ý và cách kiểm tra bài tập</summary>

### Bài 1

Ba thông tin trực tiếp là thời gian còn lại, nước/sức chứa và hành động khả dụng/chi phí. Điểm đã xác nhận vẫn hữu ích cho mục tiêu lượt; số “yêu cầu tưới đã gửi” không thay thế kết quả. Tên GPU và ngày giờ máy không giải quyết lựa chọn đang xét; FPS có thể ở debug nếu không có nhu cầu người chơi cụ thể.

Nhãn hợp lý: “Tưới luống xa — cần 3 nước, hiện có 2”. Có thể kèm ký hiệu chưa khả dụng không chỉ dựa màu. Chưa biết quãng đường, tốc độ robot, thời gian tưới, quy tắc hết giờ và khả năng nạp rồi quay lại, nên không kết luận kịp hay không từ 18 giây đơn lẻ.

Một đáp án chỉ ghi “luống xa tốt hơn vì nhiều điểm” bỏ qua thiếu nước. Một đáp án khẳng định “luống gần chắc kịp” cũng tự thêm giả định về thời gian hành động.

### Bài 2

| Tick còn lại | Giây theo ceil | Text |
|---|---|---|
| 0 | 0 | 00:00 |
| 1 | 1 | 00:01 |
| 20 | 1 | 00:01 |
| 21 | 2 | 00:02 |
| 1199 | 60 | 01:00 |
| 1200 | 60 | 01:00 |
| 1201 | 61 | 01:01 |

Hai render không tự giảm 16 tick. Text giữ theo snapshot cho đến lần công bố mới; nếu quá ngưỡng nhận, view báo cũ thay vì giả vờ clock gameplay đã tiến. Gameplay mới quyết định thời điểm hết lượt. clockLabel(1, 0) phải ném lỗi.

### Bài 3

| Mẫu | Giá trị | Ratio | waterWarning |
|---|---|---|---|
| 1 | 25/100 | 0,25 | false |
| 2 | 20/100 | 0,20 | true |
| 3 | 25/100 | 0,25 | true |
| 4 | 30/100 | 0,30 | false |
| 5 | 25/200 | 0,125 | true |
| 6 | null | null | false |

Bước 3 vẫn cảnh báo do chưa tới ngưỡng tắt. Bước 5 bật lại vì sức chứa đổi làm tỷ lệ xuống dưới ngưỡng vào. Null không có nghĩa 0%, nên phải xóa cảnh báo và hiển thị không áp dụng.

### Bài 4

- Hai thứ tự [A, B] và [B, A] đều giữ A; B chỉ gần hơn 1 dm.
- B ở 2 dm thắng: 2 + 2 < 5.
- B priority 31 thắng ngay dù xa hơn, vì priority nằm trước margin.
- A hết hạn tại tick 10 nên chọn B, không giữ A.
- Tại tick 11 cả A và B đều hết hạn, trả null.
- Chỉ còn C hợp lệ thì chọn C nhưng view gắn enabled = false và ghép lý do. Nó không biến thành một tương tác được phép.

Margin chỉ xét trong tập hợp còn hợp lệ; không đổi untilTick, không thêm đối tượng đã mất và không nới điều kiện hình học do gameplay cung cấp.

### Bài 5

Tại 1100 ms, tuổi mẫu đúng 1000 nên stale = false; nếu mode playing và prompt còn hiệu lực theo tick 100 thì còn prompt. Tại 1101 stale = true, prompt = null. Bản trùng tại 1200 trả duplicate, không làm mẫu tươi; đọc ngay vẫn stale = true, prompt = null.

Gói cùng revision khác score phải lỗi, điểm vẫn 7. Sau mount, view chưa có dữ liệu, score là “Điểm: —”. Gói context cũ trả wrong-context dù revision 999 lớn hơn.

Renderer mới trong cùng lượt cần nhận view từ presenter còn sống hoặc một snapshot hiện tại qua đường hydrate có chủ đích. Nó không cần phát lại toàn bộ các sự kiện cộng điểm. Khi tái dùng presenter, không gọi mount một context mới chỉ để làm widget xuất hiện.

### Bài 6

| Ca | Safe W × H | Mode | TopH | Tổng tối thiểu |
|---|---|---|---|---|
| 640 × 480, cơ bản | 608 × 448 | row | 44 | 44 + 12 + 72 = 128 |
| 360 × 720, cơ bản | 328 × 688 | stack | 156 | 156 + 12 + 72 = 240 |
| 360 × 400, gấp đôi | 328 × 368 | fallback-required | 312 nếu xếp cột | 312 + 24 + 144 = 480 |

Safe x = y = 16 cho cả ba. Ca đầu mỗi thẻ rộng 194,666… px logic. Ca cuối thiếu chiều cao, không phải lỗi dấu tiếng Việt hay lỗi số điểm.

Một fallback có thể là tạm dừng theo chính sách chơi đơn và mở bảng tóm tắt cuộn một chiều với chữ vẫn lớn. Phải thử ít nhất focus ban đầu/đường di chuyển bằng tay cầm và đường đóng bảng/trả focus; đồng thời bảo đảm thông tin quan trọng không nằm sau một vùng không tới được. Nếu game không thực sự pause, phải đánh giá tiếp rủi ro thời gian chảy khi đang tra cứu.

Node chỉ kiểm tra hình học với metrics đã cho. Đọc được chữ, dấu không bị cắt, tương phản, glyph input và khả năng thao tác cần thử bản build với phông/thiết bị thật. Một biên bản trung thực có thể ghi “constraints số học đạt; chưa render engine, chưa thử người dùng”.

</details>

## Câu hỏi tự kiểm tra

1. HUD của bạn trả lời những quyết định cụ thể nào? Có khối nào đang hiện chỉ vì debug đã có sẵn dữ liệu?
2. Nếu một thao tác bị gameplay từ chối, widget có tự trừ tài nguyên hoặc cộng điểm trước đó không?
3. Khi chỉ còn một tick, đồng hồ nói gì? Ai thực sự quyết định hết giờ?
4. Phân biệt thế nào giữa giá trị bằng 0, chưa biết và không áp dụng?
5. Nếu hai ứng viên đổi thứ tự mảng nhưng không đổi thuộc tính, prompt có đổi không? Nếu ứng viên cũ hết hạn thì sao?
6. Dữ liệu trùng liên tục có làm HUD trông còn tươi? Chuyển lượt có nhận nhầm gói của lượt trước?
7. Ở cỡ chữ lớn nhất và viewport nhỏ nhất được hỗ trợ, fallback của bạn đã có đường nhập/focus hoàn chỉnh chưa?
8. Bạn có bằng chứng nào cho tính đúng số học, có bằng chứng nào cho khả năng đọc/nghe/thao tác, và phần nào vẫn chưa thử?

Các câu hỏi không có nghĩa một assertion duy nhất chứng minh toàn HUD. Hãy trả lời bằng một fixture, một ảnh/đo đạc thật hoặc một biên bản thử, tùy loại điều cần chứng minh.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Liệt kê quyết định trước khi chọn khối HUD.** Trong nhà kính, thời gian, lượng nước và gợi ý hành động giúp chọn luống hoặc đi nạp; điểm cho biết tiến độ đã đạt. Tên GPU và danh sách collider thuộc debug trừ khi có một nhu cầu sản phẩm cụ thể, vì thêm số không tự làm quyết định rõ hơn.
2. **Không sửa số có thẩm quyền trên input.** Một yêu cầu tưới có thể bị từ chối vì điều kiện đổi trước khi commit. HUD giữ điểm/nước theo snapshot cuối, chỉ dùng trạng thái chờ có nhãn riêng nếu cần; như vậy ý định thất bại không tạo kết quả giả.
3. **Một tick còn lại vẫn hiện 00:01 theo ceil.** Chẳng hạn R = 1, h = 10 cho S = 1. Clock và luật trong gameplay quyết định hết giờ; formatter không kéo dài lượt và renderer không được tự trừ tick theo số frame.
4. **Ba trạng thái phải khác nhau.** 0/10 là tài nguyên áp dụng nhưng đang cạn; “—” là chưa nhận dữ liệu; null trong hợp đồng là không áp dụng. Gộp chúng thành 0 khiến người chơi suy sai mình đang thiếu tài nguyên hay chế độ vốn không dùng nó.
5. **Đổi thứ tự mảng không đổi kết quả nếu thuộc tính và lịch sử giữ nguyên.** Sort theo availability/priority/distance/id và margin có điều kiện tạo lựa chọn tái hiện được. Khi ứng viên cũ hết hạn hoặc biến mất, loại nó trước khi xét giữ ổn định; hysteresis không cấp thêm quyền tương tác.
6. **Bản trùng không chứng minh độ tươi, revision lớn không vượt ranh giới context.** Duplicate giữ nguyên receivedMs nên vẫn có thể stale; mount lượt mới xóa bản cũ và gói sai context bị bỏ dù revision cao. Việc biết tuổi dữ liệu trước khi nhận cần hợp đồng clock nguồn bổ sung, không suy được từ clock nhận đơn lẻ.
7. **Fallback phải có luồng nhập hoàn chỉnh ở cấu hình được hỗ trợ.** Với chữ lớn và khung hẹp, thử đường tới từng thông tin cần thiết, focus ban đầu/thấy được, thao tác đóng và trả focus; không lén giảm cỡ chữ. Ràng buộc hình chữ nhật đạt chưa đủ vì glyph, wrapping và điều khiển thật nằm ngoài mô hình Node.
8. **Phân loại bằng chứng thay vì dùng một nhãn “đã test”.** Assertion xác nhận kết quả projector và hình học trong miền dữ kiện; ảnh/render ở font đích kiểm tra dấu, cắt và nền; thử thiết bị/đọc hỗ trợ/người chơi kiểm tra thao tác và tiếp nhận. Phần chưa chạy phải ghi “chưa kiểm tra”; chuỗi readout chưa phát qua một kênh không phải bằng chứng người chơi đã nghe hoặc hiểu.

</details>

## Checklist nghiệm thu

- [ ] Gắn mỗi khối HUD với một quyết định cụ thể và ghi nguồn state; chuyển dữ liệu chỉ dành debug ra khỏi HUD người chơi.
- [ ] Gửi thử ý định bị từ chối, bản trùng và rebind: counter chỉ lấy tổng đã xác nhận, không tăng theo input hoặc hiệu ứng.
- [ ] Kiểm tra ba trường hợp chưa biết, 0 và không áp dụng có nhãn/biểu diễn phân biệt được.
- [ ] Ghi clock, đơn vị, pause và quy tắc ceil; test countdown ở 0, 1, h và h + 1 tick mà renderer không tự tiến simulation.
- [ ] Từ chối max không dương, kiểm tra value ở 0/max và đối chiếu ratio với miền thanh thực của adapter.
- [ ] Test cả hai đường lịch sử tới 25%, điểm vào 20%, điểm ra 30%, đổi sức chứa và chuyển water sang null.
- [ ] Đảo thứ tự ứng viên, thử tie, ưu tiên mới và hết hạn đúng tick; prompt không giữ đối tượng mất hợp lệ và gameplay tái kiểm tra khi thực hiện.
- [ ] Gửi context cũ, revision lùi, revision trùng mâu thuẫn và duplicate quá timeout; không làm sai lượt mới hoặc gia hạn độ tươi giả.
- [ ] Mở/đóng HUD nhiều lần: chỉ có số binding dự định, callback cũ vô hiệu và đồng bộ widget không phát ý định sửa state.
- [ ] Đo chuỗi tiếng Việt thật ở font/cỡ chữ đích; thử khung hẹp và fallback có đường nhập/đóng/trả focus, không ép chữ nhỏ lại.
- [ ] Giữ nhãn nghĩa bên cạnh màu; triển khai và thử riêng readout/kênh bổ sung theo nhu cầu, không phát thông báo toàn bộ mỗi frame.
- [ ] Ghi rõ assertion mô hình nào đã chạy, render/thiết bị/người chơi nào đã thử và phần nào chưa kiểm tra; không suy compliance hoặc hiệu năng từ Node.

## Tài liệu tham khảo

Các nguồn sau được mở khi soạn bài. Chúng hỗ trợ nguyên tắc nền hoặc API tích hợp; số liệu nhà kính, ngưỡng stale 1000 ms, margin 2 dm, parser và các bài tập là mô hình tự xây dựng cho bài. Khi áp dụng, khóa phiên bản engine, đối chiếu tài liệu nền tảng hiện hành và ghi các giả định riêng của sản phẩm.

1. [Godot 4.5 — CanvasLayer](https://docs.godotengine.org/en/4.5/classes/class_canvaslayer.html): lớp hiển thị độc lập và phạm vi viewport cho HUD.
2. [Godot 4.5 — Size and anchors](https://docs.godotengine.org/en/4.5/tutorials/ui/size_and_anchors.html): quan hệ cạnh/offset khi bố trí Control.
3. [Godot 4.5 — Using Containers](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_containers.html): cơ chế container quản lý vị trí/kích thước con.
4. [Godot 4.5 — Range](https://docs.godotengine.org/en/4.5/classes/class_range.html): min/max/step, ratio và cập nhật không phát signal.
5. [Godot 4.5 — Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html): tách tần suất frame và bước vật lý.
6. [Xbox XAG 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): tham chiếu hiển thị và khả năng điều chỉnh chữ.
7. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): tham chiếu kênh thông tin bổ sung ngoài tín hiệu đơn lẻ.
8. [Xbox XAG 113 — UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling): tham chiếu chỉ báo focus và thành phần trong vùng nhìn thấy.
