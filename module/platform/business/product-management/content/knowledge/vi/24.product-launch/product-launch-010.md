# Theo dõi chỉ số, lỗi và phản hồi trong giai đoạn đầu ra mắt

> **Trọng tâm bài học:** Kết hợp chỉ số hành vi, lỗi và phản hồi để quyết định giữ, mở rộng hay thu hẹp một đợt ra mắt. **Nguyên tắc cốt lõi:** Chỉ diễn giải kết quả khi đơn vị đo và chất lượng dữ liệu đã rõ; tín hiệu tăng trưởng không được bù trừ cho vi phạm an toàn của người dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế bộ theo dõi tách biệt tiếp xúc, giá trị ban đầu, chỉ số bảo vệ và chất lượng phép đo.
- Tính tỷ lệ theo đúng đơn vị, cửa sổ quan sát và quy tắc gộp thử lại; phân biệt điểm phần trăm với thay đổi tương đối.
- Phân loại lỗi và gộp phản hồi mà không nhầm số lượt liên hệ với số người dùng bị ảnh hưởng.
- Lập quy tắc quyết định có điều kiện, người chịu trách nhiệm, hành động và điểm đánh giá lại.
- Kiểm chứng phục hồi trên đúng nhóm từng gặp vấn đề trước khi đề xuất mở rộng.

Một sản phẩm đã mở cho người dùng chưa đồng nghĩa với một đợt ra mắt thành công. Trong những giờ và ngày đầu, nhóm sản phẩm cần biết người dùng có tiếp cận được thay đổi, hoàn thành được công việc và nhận được giá trị như giả thuyết hay không. Đồng thời, nhóm phải phát hiện đủ sớm những ảnh hưởng xấu để hạn chế thiệt hại.

Bài học này tập trung vào cách tổ chức vòng theo dõi sau khi bắt đầu ra mắt: thiết kế bộ chỉ số, kiểm tra chất lượng dữ liệu, phân loại lỗi, tổng hợp phản hồi và chuyển các tín hiệu đó thành quyết định. Các ví dụ và ngưỡng trong bài đều là dữ liệu giả định phục vụ học tập, không phải chuẩn áp dụng cho mọi sản phẩm.

## 1. Bốn câu hỏi cần trả lời sau khi mở sản phẩm

Theo dõi giai đoạn đầu nên giúp trả lời bốn câu hỏi khác nhau:

1. **Đã đến đúng người chưa?** Nhóm mục tiêu có thực sự nhìn thấy và sử dụng phiên bản mới không?
2. **Có nhận được giá trị không?** Người dùng có hoàn thành công việc cốt lõi mà sản phẩm hứa hẹn không?
3. **Có gây tổn hại không?** Thay đổi có làm tăng lỗi, mất dữ liệu, thời gian chờ, chi phí hoặc khối lượng hỗ trợ không?
4. **Cần quyết định gì tiếp theo?** Tiếp tục quan sát, mở rộng, giữ nguyên phạm vi, sửa nhanh hay thu hẹp đợt ra mắt?

Mỗi câu hỏi cần một nhóm bằng chứng riêng. Số lượt truy cập cao chỉ trả lời được một phần câu hỏi về tiếp cận. Nó không chứng minh người dùng đã thành công hoặc trải nghiệm vẫn an toàn.

Ví dụ, một tính năng tạo dự án từ mẫu có thể có nhiều lượt mở do thông báo ra mắt hấp dẫn, nhưng người dùng không lưu được dự án. Nếu chỉ báo cáo lượt mở, nhóm có thể mở rộng một luồng đang bị lỗi.

Trong phạm vi quản lý sản phẩm, theo dõi sau ra mắt là phần nối giữa giả thuyết giá trị, vận hành sản phẩm và quyết định ưu tiên. PM không thay thế người trực hệ thống hay tự kết luận nguyên nhân kỹ thuật; PM cần bảo đảm tác động đến người dùng, mức độ chắc chắn và hành động tiếp theo được hiểu thống nhất.

## 2. Xây bộ theo dõi theo lớp, không gom mọi thứ thành một con số

Một bảng theo dõi gọn có thể chia thành các lớp sau:

| Lớp theo dõi | Câu hỏi | Ví dụ | Quyết định có thể hỗ trợ |
|---|---|---|---|
| Phân phối và tiếp xúc | Ai đã được mở và ai thực sự thấy thay đổi? | Số đơn vị đủ điều kiện, số được bật, số nhìn thấy | Kiểm tra cấu hình, cách phân phối hoặc vị trí giới thiệu |
| Giá trị ban đầu | Người dùng hoàn thành việc cốt lõi chưa? | Tạo và lưu thành công dự án đầu tiên | Giữ hay điều chỉnh luồng kích hoạt |
| Chất lượng và an toàn | Trải nghiệm có bị suy giảm không? | Tỷ lệ lưu thành công, lỗi chặn tác vụ, độ trễ, sự cố dữ liệu | Dừng mở rộng, giảm phạm vi, xử lý sự cố |
| Phản hồi định tính | Người dùng vướng ở đâu và vì sao? | Không hiểu quyền chia sẻ, không tìm được nút lưu | Sửa hướng dẫn, nghiên cứu thêm, sửa thiết kế |
| Chất lượng phép đo | Có thể tin số liệu đến mức nào? | Sự kiện đến trễ, thiếu phiên bản, không khớp nguồn máy chủ | Sửa đo lường, hoãn kết luận hoặc dùng nguồn thay thế |

### Chỉ số kết quả, chỉ số dẫn đường và chỉ số bảo vệ

- **Chỉ số kết quả** phản ánh giá trị cần đạt, chẳng hạn tỷ lệ nhóm làm việc tạo được dự án có dữ liệu thật.
- **Chỉ số dẫn đường** mô tả các bước có thể dẫn tới kết quả, chẳng hạn chọn mẫu hoặc bắt đầu tạo dự án. Tăng ở đây chưa bảo đảm giá trị cuối cùng tăng.
- **Chỉ số bảo vệ**, thường gọi là guardrail, phát hiện điều không được đánh đổi để lấy tăng trưởng, chẳng hạn tỷ lệ lưu thành công hoặc số sự cố mất dữ liệu.

Không nên lấy tăng lượt sử dụng bù cho một sự cố nghiêm trọng về dữ liệu. Một số điều kiện an toàn là ràng buộc độc lập, không phải các thành phần có thể cộng trừ trong cùng một điểm tổng hợp.

Các chỉ số dài hạn như giữ chân hoặc gia hạn vẫn quan trọng, nhưng chưa thể đọc đầy đủ ngay ngày đầu. Nhóm có thể dùng tín hiệu giá trị ban đầu để điều hành đợt mở, đồng thời ghi rõ rằng kết luận về giữ chân còn đang chờ đủ thời gian.

## 3. Viết định nghĩa chỉ số trước khi đọc kết quả

Tên chỉ số giống nhau có thể che giấu cách tính khác nhau. “Tỷ lệ thành công 95%” không đủ để ra quyết định nếu chưa biết thành công của người dùng, phiên hay yêu cầu mạng.

Với mỗi chỉ số quan trọng, cần thống nhất:

- Mục đích và quyết định mà chỉ số phục vụ.
- Đơn vị phân tích: người dùng, nhóm làm việc, phiên, đơn hàng hay thao tác.
- Tử số, mẫu số và điều kiện đủ để được tính.
- Mốc thời gian bắt đầu, thời hạn hoàn tất và cửa sổ báo cáo.
- Cách xử lý thao tác lặp, thử lại, dữ liệu đến trễ và tài khoản kiểm thử.
- Nguồn dữ liệu, người phụ trách và độ trễ cập nhật dự kiến.
- Mốc tham chiếu, điều kiện cảnh báo và những điều chưa thể suy ra.

### Ví dụ về một hợp đồng đo lường

```text
Tên: Tỷ lệ thao tác tạo dự án lưu thành công
Đơn vị: operation_id duy nhất của thao tác tạo dự án
Mẫu số: thao tác hợp lệ đã bắt đầu và đã có đủ 5 phút theo dõi
Tử số: thao tác trong mẫu số có bản ghi dự án được lưu bền vững
        trên máy chủ trong vòng 5 phút từ lúc bắt đầu
Thử lại: dùng cùng operation_id, không tạo thêm một thao tác trong mẫu số
Loại trừ: tài khoản kiểm thử đã được gắn nhãn trước khi chạy
Nguồn: nhật ký bắt đầu thao tác kết hợp xác nhận lưu của máy chủ
Thời gian: một múi giờ báo cáo thống nhất, ghi cả thời điểm cập nhật dữ liệu
Phân đoạn: phiên bản ứng dụng, nền tảng, đợt mở và loại tài khoản
Phụ trách: người phụ trách dữ liệu cùng kỹ sư sở hữu luồng tạo dự án
Giới hạn: không chứng minh dự án đã giúp nhóm làm việc hiệu quả lâu dài
```

Định nghĩa trên yêu cầu nguồn ghi nhận được cả thao tác bắt đầu nhưng thất bại. Nếu chỉ có bản ghi thành công từ máy chủ, nhóm chưa có mẫu số hợp lệ để tính tỷ lệ thành công.

Công thức cơ bản:

```text
Tỷ lệ thành công = số thao tác thành công / số thao tác đủ điều kiện
Tỷ lệ bắt đầu = số đơn vị đã bắt đầu / số đơn vị đã tiếp xúc
Tỷ lệ đạt giá trị ban đầu = số đơn vị đạt giá trị / số đơn vị đã tiếp xúc
```

Luôn hiển thị số đếm kèm tỷ lệ, ví dụ `48/60 = 80%`. Một kết quả `4/5 = 80%` có độ bất định lớn hơn nhiều so với `800/1.000 = 80%`, dù tỷ lệ hiển thị giống nhau.

### Tránh ba lỗi mẫu số phổ biến

**Dùng người đủ điều kiện thay cho người thực sự nhìn thấy.** Một nhóm có thể được bật tính năng nhưng chưa đăng nhập. Tỷ lệ sử dụng trên nhóm được bật hữu ích cho đánh giá mức tiếp cận, còn tỷ lệ trên nhóm đã nhìn thấy hữu ích cho đánh giá sức hút của luồng. Hai tỷ lệ trả lời hai câu hỏi khác nhau.

**Đếm thử lại như nhiều người thất bại.** Một người bấm lưu năm lần có thể sinh năm yêu cầu mạng. Số yêu cầu lỗi vẫn hữu ích cho vận hành, nhưng không được gọi là năm người dùng bị ảnh hưởng.

**Đưa thao tác chưa đủ thời gian vào mẫu số.** Nếu định nghĩa thành công trong năm phút, thao tác bắt đầu một phút trước khi chốt báo cáo chưa có đủ cơ hội hoàn thành. Hãy báo riêng phần đang chờ hoặc chỉ tính nhóm đã đủ thời gian quan sát.

## 4. Xác minh dữ liệu trước khi diễn giải sản phẩm

Dữ liệu giảm có thể do sản phẩm hỏng, nhưng cũng có thể do mất sự kiện hoặc báo cáo chưa cập nhật. Hai trường hợp cần cách xử lý khác nhau và đôi khi xảy ra cùng lúc.

### Kiểm tra đường đi tối thiểu của sự kiện

Với luồng tạo dự án, nhóm nên quan sát được các mốc có ý nghĩa như:

```mermaid
flowchart TD
    A["Đủ điều kiện"] --> B["Được bật"]
    B --> C["Thực sự nhìn thấy"]
    C --> D["Bắt đầu với operation_id"]
    D --> E{"Đã đủ năm phút quan sát?"}
    E -->|Chưa| F["Chờ, chưa đưa vào mẫu số"]
    F --> E
    E -->|Rồi| G{"Có xác nhận lưu đúng hạn?"}
    G -->|Có| H["Thành công trong mẫu số"]
    G -->|Không| I["Không hoàn tất đúng hạn, phân loại nguyên nhân"]
```

Các bước cần có khóa liên kết phù hợp để đối chiếu mà không nhân bản lượt đếm. “Được bật” là điều kiện phân phối; “nhìn thấy” là tiếp xúc thực tế. Một sự kiện giao diện báo “đã gửi” cũng chưa thay thế được xác nhận dữ liệu đã được lưu.

Trước và trong đợt mở, đối chiếu một số trường hợp thử đã biết kết quả:

1. Một luồng thành công có được ghi đúng một lần ở từng mốc cần thiết không?
2. Một luồng thất bại có xuất hiện trong mẫu số và có mã lỗi để tra cứu không?
3. Thử lại có bị tính thành thao tác mới ngoài dự kiến không?
4. Phiên bản cũ, phiên bản mới và từng đợt mở có được phân biệt không?
5. Thời điểm xảy ra sự kiện có bị nhầm với thời điểm hệ thống nhận sự kiện không?
6. Số liệu giao diện, máy chủ và hệ thống hỗ trợ khác nhau ở đâu, có lý do giải thích được không?

Không cần các hệ thống luôn bằng nhau tuyệt đối. Chúng có thể dùng đơn vị, thời hạn cập nhật hoặc phạm vi khác nhau. Điều cần thiết là hiểu và ghi rõ phần chênh lệch, thay vì chọn con số thuận lợi nhất.

### Cho biết độ mới và độ đầy đủ của dữ liệu

Mỗi bảng theo dõi cần thể hiện ít nhất khoảng thời gian được đo và thời điểm cập nhật gần nhất. Nếu dữ liệu sản phẩm chậm 30 phút nhưng nhật ký máy chủ gần thời gian thực, không thể coi hai biểu đồ đang mô tả cùng một thời điểm.

Khi một chỉ số bảo vệ quan trọng không còn đáng tin, hãy đánh dấu **chưa biết**, không tô xanh theo giá trị cuối cùng. Nhóm có thể phải giữ nguyên phạm vi hoặc dùng nguồn kiểm chứng độc lập cho tới khi có đủ khả năng quan sát.

### Thu thập đủ để chẩn đoán, không thu thập tùy tiện

Ưu tiên mã lỗi, phiên bản, thời điểm, định danh kỹ thuật đã được kiểm soát và các bước tái hiện. Không đưa mật khẩu, mã truy cập hoặc toàn bộ nội dung riêng tư của người dùng vào bảng tổng hợp. Giới hạn người có quyền xem dữ liệu hỗ trợ chi tiết; bản báo cáo chung nên dùng dữ liệu tổng hợp hoặc đã che thông tin nhận diện.

## 5. Thiết lập nhịp theo dõi và người chịu trách nhiệm

Nhịp theo dõi phụ thuộc tốc độ phát sinh tác động và khả năng can thiệp, không chỉ phụ thuộc ngày trong lịch. Một luồng thanh toán quan trọng cần phản ứng khác với một thay đổi trang hướng dẫn ít rủi ro.

Một lịch minh họa cho đợt mở có kiểm soát:

| Giai đoạn | Trọng tâm | Đầu ra |
|---|---|---|
| Ngay sau khi bật | Phân phối đúng, luồng cốt lõi hoạt động, dữ liệu có về | Xác nhận mở đúng nhóm hoặc xử lý lệch cấu hình |
| Các giờ đầu | Lỗi chặn tác vụ, chỉ số bảo vệ, các nhóm bị ảnh hưởng | Giữ, thu hẹp hoặc tiếp tục phạm vi hiện tại |
| Các ngày đầu | Phễu sử dụng, vấn đề lặp lại, chất lượng hỗ trợ | Danh sách ưu tiên sửa và giả thuyết cần kiểm chứng |
| Khi nhóm người dùng đủ tuổi quan sát | Dùng lại, giá trị lặp lại, tác động bền vững | Đánh giá kết quả vượt ra ngoài tín hiệu ngày đầu |

Đây không phải lịch trực cố định. Nhóm cần thống nhất thời gian có người theo dõi, tuyến gọi hỗ trợ ngoài giờ và điều kiện phải đánh thức người phụ trách. Nếu không có năng lực phản ứng, nên cân nhắc thời điểm và quy mô mở phù hợp hơn.

### Phân vai theo quyết định

- **PM:** giữ mục tiêu giá trị, tổng hợp tác động đến người dùng, duy trì nhật ký quyết định và đề xuất ưu tiên.
- **Kỹ thuật/vận hành:** xác minh tình trạng kỹ thuật, chẩn đoán nguyên nhân, thực hiện biện pháp giảm tác động và kiểm tra phục hồi.
- **Dữ liệu:** kiểm tra định nghĩa, nguồn đo, độ trễ, phân đoạn và mức chắc chắn của kết luận.
- **Hỗ trợ khách hàng/nghiên cứu/thiết kế:** ghi nhận bối cảnh, phân loại trở ngại và kiểm chứng cách người dùng hiểu sản phẩm.
- **Người có quyền điều phối sự cố:** quyết định vận hành theo quy trình đã thống nhất, nhất là khi có nhiều đội cùng tham gia.

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Tuy nhiên, mỗi cảnh báo phải có một người nhận trách nhiệm, hành động dự kiến và thời điểm cập nhật tiếp theo. Cảnh báo gửi vào một kênh đông người chưa có nghĩa là đã được tiếp nhận.

## 6. Đọc tín hiệu khi mẫu nhỏ và thành phần người dùng đang thay đổi

### Đừng nhầm biến động với kết luận

Ngày đầu thường có ít dữ liệu và nhiều yếu tố bất thường: người dùng tò mò, khách hàng đã được hướng dẫn trước, thời điểm gửi thông báo hoặc tỷ trọng nền tảng khác thường. Một tỷ lệ tăng chưa đủ chứng minh sản phẩm mới tốt hơn; một tỷ lệ giảm cũng cần kiểm tra phép đo và thành phần mẫu.

Với chỉ số tối ưu hóa thông thường, nên xem số đếm, khoảng bất định khi có phân tích phù hợp và thêm nhiều cửa sổ liên tiếp. Không cần đợi đủ mẫu thống kê để phản ứng với một báo cáo đáng tin về mất dữ liệu hoặc lộ thông tin. Mức độ nghiêm trọng có thể quan trọng hơn tần suất.

### Phân đoạn trước khi lấy trung bình

Các lát cắt thường có ích gồm:

- Đợt được bật và thời điểm tiếp xúc đầu tiên.
- Nền tảng hoặc phiên bản ứng dụng.
- Người dùng mới và người dùng đã quen luồng cũ.
- Loại tài khoản hoặc quy mô nhóm làm việc.
- Nguồn tiếp cận và khu vực vận hành, nếu liên quan đến giả thuyết.

Chỉ phân đoạn khi có câu hỏi rõ ràng và đủ dữ liệu để hiểu. Việc cắt hàng chục nhóm rồi chọn đúng một nhóm có tỷ lệ nổi bật dễ dẫn tới kết luận ngẫu nhiên.

Ví dụ, tỷ lệ thành công tổng thể có thể tăng chỉ vì đợt sau có nhiều người dùng máy tính hơn, trong khi lỗi trên thiết bị di động không hề được sửa. Hãy giữ cả số tổng và số theo nhóm quan trọng.

### So sánh phải tương xứng

Khi so với trước ra mắt hoặc nhóm chưa được bật, cần xem điều kiện đủ, mùa vụ, nguồn người dùng, thiết bị và cách đo có giống nhau không. So sánh trước/sau có thể gợi ý cần điều tra, nhưng không tự loại trừ các nguyên nhân khác.

Muốn kết luận thay đổi gây ra kết quả, cần thiết kế kiểm chứng phù hợp hơn, chẳng hạn một thử nghiệm có phân nhóm đáng tin cậy. Trong điều hành sau ra mắt, nhóm vẫn có thể quyết định giảm rủi ro khi bằng chứng chưa đủ để kết luận nhân quả, miễn là ghi rõ lý do và điều chưa biết.

## 7. Quản lý lỗi theo tác động, phạm vi và khả năng phục hồi

Không phải phản hồi tiêu cực nào cũng là lỗi kỹ thuật. Một vấn đề có thể thuộc một trong các nhóm:

- **Lỗi hoạt động:** hành vi sai so với chức năng đã cam kết, như không lưu được dữ liệu hợp lệ.
- **Vấn đề khả dụng:** chức năng chạy đúng nhưng người dùng khó tìm, khó hiểu hoặc dễ thao tác nhầm.
- **Khoảng trống giá trị:** sản phẩm hoạt động như thiết kế nhưng chưa giải quyết đủ công việc người dùng cần.
- **Vấn đề truyền đạt:** người dùng kỳ vọng khác do nội dung giới thiệu hoặc hướng dẫn.
- **Vấn đề đo lường:** hệ thống báo cáo không phản ánh đúng điều đã xảy ra.

Phân loại giúp chọn cách xử lý, không nhằm gạt bỏ trải nghiệm của người dùng. Một vấn đề khả dụng chặn phần lớn người dùng hoàn thành tác vụ vẫn có thể cần ưu tiên rất cao.

### Tách mức nghiêm trọng khỏi thứ tự ưu tiên

**Mức nghiêm trọng** mô tả hậu quả đối với người dùng và hệ thống. **Ưu tiên** quyết định nhóm xử lý việc gì trước, sau khi cân nhắc mức nghiêm trọng, độ lan rộng, tốc độ phát sinh, giải pháp tạm thời và nguồn lực.

| Mức tác động minh họa | Dấu hiệu | Phản ứng ban đầu |
|---|---|---|
| Đặc biệt nghiêm trọng | Nghi ngờ đáng tin về mất dữ liệu không thể phục hồi hoặc truy cập dữ liệu trái phép | Kích hoạt tuyến xử lý chuyên trách, hạn chế tác động ngay |
| Nghiêm trọng | Tác vụ cốt lõi bị chặn ở một nhóm quan trọng, không có cách thay thế chấp nhận được | Dừng mở rộng và điều tra khẩn |
| Đáng kể | Tác vụ khó hoàn thành nhưng có cách thay thế được kiểm chứng | Hướng dẫn tạm thời, theo dõi phạm vi và ưu tiên sửa |
| Nhẹ | Vấn đề trình bày không làm sai nghĩa hoặc cản trở tác vụ | Ghi nhận để xử lý có kế hoạch |

Tên và số cấp do từng tổ chức quy định. Không tự suy ra một nhãn ưu tiên chỉ từ số phiếu phản ánh. Một khách hàng duy nhất gặp lộ dữ liệu có thể cần phản ứng nhanh hơn hàng chục đề nghị đổi màu giao diện.

### Một bản ghi lỗi cần đủ để hành động

```text
Tóm tắt: Tạo dự án từ mẫu không hoàn tất đúng hạn ở di động cũ.
Ghi nhận: Điểm đánh giá sau 24 giờ; thời điểm phát sinh đầu tiên chưa xác minh.
Nền tảng / đợt mở: Di động phiên bản cũ trong đợt mở đang theo dõi.
Mong đợi: Lưu bền vững trong năm phút; thực tế: 24/30 thao tác không đạt.
Tái hiện: Chưa tái hiện có kiểm soát; kỹ thuật đối chiếu nhật ký theo mã thao tác.
Phạm vi xác minh: 24 nhóm không hoàn tất đúng hạn; chưa biết tất cả nguyên nhân.
Phạm vi có thể ảnh hưởng: Nhóm dùng di động cũ đang được bật; cần xác định số lượng.
Nguồn: Nhật ký bắt đầu, xác nhận lưu máy chủ và phản hồi hỗ trợ có quyền truy cập.
Mức tác động tạm thời: Nghiêm trọng vì tác vụ cốt lõi bị chặn; điều phối xác nhận lại.
Giảm tác động: Dừng mở rộng; chưa công bố cách thay thế khi chưa kiểm chứng.
Phụ trách: Kỹ thuật sở hữu luồng tạo dự án; điều phối chốt mốc cập nhật khi nhận việc.
Phục hồi: Kiểm tra đúng nhóm, lưu đạt cổng đã duyệt và xử lý thao tác dở dang.
```

Phân biệt **đã xác minh ảnh hưởng** với **có thể ảnh hưởng**. Nếu lỗi xuất hiện ở một phiên bản có 500 tài khoản, chưa thể tuyên bố cả 500 đều đã gặp lỗi.

### Thu hẹp hoặc quay lui cũng cần kiểm tra hậu quả

Biện pháp giảm tác động có thể là dừng mở rộng, tắt tính năng cho một nhóm, chuyển về luồng cũ hoặc khôi phục phiên bản. Không mặc định quay lui luôn an toàn: dữ liệu đã tạo, thay đổi lược đồ, tác vụ đang chạy và sự tương thích với phiên bản cũ cần được kỹ thuật kiểm tra.

Sau can thiệp, cần xác minh người dùng làm lại được tác vụ, dữ liệu không bị bỏ dở và chỉ số bảo vệ phục hồi ở đúng nhóm từng gặp lỗi. Việc cảnh báo im lặng do không còn ai sử dụng chưa chứng minh lỗi đã hết.

## 8. Biến phản hồi thành bằng chứng có cấu trúc

Phản hồi từ hỗ trợ, phỏng vấn, khảo sát trong sản phẩm hoặc kênh cộng đồng có thể chỉ ra nguyên nhân mà biểu đồ không giải thích được. Tuy nhiên, người chủ động lên tiếng không nhất thiết đại diện cho toàn bộ người dùng.

### Dùng một nơi tổng hợp, giữ liên kết về nguồn

Mỗi phản hồi nên được gắn với:

- Người dùng đang cố hoàn thành công việc gì.
- Bước gặp trở ngại và kết quả họ mong đợi.
- Nhóm người dùng, phiên bản và thời điểm có liên quan.
- Loại vấn đề và mức tác động được mô tả.
- Tham chiếu tới bản gốc trong nơi có quyền truy cập phù hợp.
- Trạng thái xác minh, vấn đề gốc được liên kết và người phụ trách.

Không sao chép nguyên nội dung nhạy cảm sang một bảng chia sẻ rộng chỉ để tiện tổng hợp.

### Gộp trùng nhưng không làm mất bối cảnh

Một lỗi có thể tạo nhiều thư, nhiều phiếu hỗ trợ và nhiều bình luận từ cùng một khách hàng. Nên theo dõi riêng:

1. Số thông điệp hoặc lượt liên hệ, phản ánh tải hỗ trợ.
2. Số người hoặc nhóm làm việc duy nhất đã phản ánh.
3. Số trường hợp xác minh có cùng nguyên nhân hoặc cùng triệu chứng.
4. Phạm vi ảnh hưởng ước tính từ dữ liệu sử dụng, nếu đo được.

Không được cộng các nhóm phản hồi có chồng lặp rồi gọi kết quả là số người dùng duy nhất. Chưa biết nguyên nhân thì gộp theo triệu chứng và giữ khả năng tách lại, tránh kết luận mọi lỗi “không lưu được” đều do cùng một nguyên nhân.

### Tách yêu cầu giải pháp khỏi nhu cầu

Phản hồi “hãy thêm nút xuất tệp ở màn hình đầu” là một đề xuất giải pháp. Cần tìm hiểu người dùng đang muốn làm gì, chẳng hạn kiểm tra dữ liệu trước khi chia sẻ. Có thể giải quyết bằng vị trí nút, bản xem trước hoặc thay đổi quy trình; số phiếu yêu cầu nút không tự quyết định giải pháp tối ưu.

Trong báo cáo, có thể ghép một chủ đề định tính với số liệu liên quan: “6 nhóm phản ánh không lưu được; dữ liệu thao tác xác nhận tỷ lệ lưu thấp ở phiên bản di động cũ”. Phản hồi giúp định hướng điều tra, còn dữ liệu hành vi giúp ước lượng phạm vi. Cả hai vẫn cần xác minh nguyên nhân.

### Khép vòng phản hồi

Với người dùng đã liên hệ, đội phụ trách cần ghi nhận vấn đề, cung cấp cách xử lý tạm thời đã được kiểm chứng nếu có và thông báo khi tình trạng thay đổi theo quy trình hỗ trợ. Không hứa ngày sửa khi chưa được thống nhất. Sau khi sửa, nên xác minh công việc của người dùng thực sự hoàn thành được, thay vì đóng phản hồi chỉ vì mã đã được triển khai.

## 9. Đặt quy tắc quyết định trước khi bị áp lực bởi kết quả

Bảng theo dõi cần nối được với hành động. Có thể dùng bốn trạng thái:

| Trạng thái | Điều kiện điển hình | Hành động |
|---|---|---|
| Có thể mở rộng | Phép đo đáng tin, đủ bằng chứng trong cửa sổ đã định, đạt chỉ số bảo vệ và điều kiện giá trị | Mở thêm một đợt theo kế hoạch, tiếp tục theo dõi |
| Giữ nguyên | Chưa đủ mẫu hoặc tín hiệu chưa rõ nhưng chưa có nguy cơ cần can thiệp ngay | Giữ phạm vi, bổ sung bằng chứng, hẹn điểm quyết định |
| Thu hẹp hoặc tạm dừng | Chỉ số bảo vệ vi phạm, dữ liệu quan trọng bị mù hoặc nhóm người dùng bị chặn đáng kể | Giảm tác động, phân công xử lý và kiểm tra phục hồi |
| Xử lý sự cố khẩn | Có bằng chứng đáng tin về hậu quả nghiêm trọng | Theo quy trình sự cố và tuyến chuyên trách, không đợi báo cáo định kỳ |

Không có ngưỡng phần trăm dùng chung cho mọi sản phẩm. Ngưỡng cần dựa trên mức phục vụ đã cam kết, mốc tham chiếu, rủi ro và chi phí của việc phát hiện muộn hoặc báo động nhầm.

Một quy tắc minh họa cho tính năng tạo dự án:

- Nếu có dấu hiệu đáng tin về mất dữ liệu hoặc truy cập trái phép: kích hoạt xử lý ngay, không cần đạt cỡ mẫu tối thiểu.
- Nếu tỷ lệ lưu thành công dưới 97% trong cửa sổ 30 phút với ít nhất 50 thao tác đã đủ thời gian quan sát: dừng mở rộng, người trực xác minh và chọn biện pháp giảm tác động.
- Nếu dữ liệu lưu thành công bị thiếu hoặc quá trễ so với giới hạn đã thỏa thuận: không dùng trạng thái xanh cũ để tiếp tục mở.
- Chỉ xét mở rộng khi chỉ số bảo vệ đạt, nhóm bị ảnh hưởng đã được kiểm tra lại và bằng chứng giá trị đủ cho quyết định của đợt mở đó.

Quy tắc phải ghi rõ ai được quyền quyết định. Việc nhóm nhận thấy một tín hiệu đáng lo là lý do để gọi đúng người và hành động theo thẩm quyền, không phải lý do chờ tới cuộc họp ngày mai.

## 10. Sản phẩm mẫu: lượt dùng tốt nhưng không nên mở rộng

Một sản phẩm quản lý công việc ra mắt tính năng **tạo dự án từ mẫu**. Đơn vị tiếp cận là nhóm làm việc. Trong ví dụ này, mỗi nhóm chỉ khởi tạo một thao tác tạo dự án được theo dõi trong ngày đầu; thử lại giữ cùng mã thao tác.

Dữ liệu được chốt sau 24 giờ. Các thao tác trong bảng đều đã có đủ năm phút quan sát. Nguồn xác nhận lưu là máy chủ, đã đối chiếu với nhật ký bắt đầu thao tác.

### Dữ kiện

| Mốc trong phễu | Số nhóm làm việc duy nhất |
|---|---:|
| Đủ điều kiện | 500 |
| Đã được bật tính năng | 300 |
| Đã thực sự nhìn thấy tính năng | 240 |
| Đã bắt đầu tạo dự án | 150 |
| Đã lưu dự án thành công trong năm phút | 120 |

Có thêm 45 yêu cầu mạng do thử lại. Các yêu cầu này không tạo thêm nhóm làm việc hoặc thao tác trong mẫu số của chỉ số thành công đã định nghĩa.

Phân đoạn những nhóm đã bắt đầu:

| Nhóm sử dụng | Bắt đầu | Lưu thành công | Không hoàn tất trong năm phút |
|---|---:|---:|---:|
| Ứng dụng di động phiên bản cũ | 30 | 6 | 24 |
| Máy tính | 120 | 114 | 6 |
| Tổng | 150 | 120 | 30 |

Trong cửa sổ 30 phút mới nhất, có 60 thao tác đã đủ thời gian quan sát, 48 thao tác thành công. Đây là tập con của số liệu 24 giờ, không được cộng thêm vào tổng ngày.

Đội hỗ trợ nhận 16 lượt liên hệ từ 10 nhóm làm việc khác nhau. Sau gộp trùng, không có nhóm chồng lặp giữa ba chủ đề trong bản tổng hợp này:

- 10 lượt liên hệ từ 6 nhóm về việc không lưu được.
- 4 lượt liên hệ từ 3 nhóm về cách chọn mẫu.
- 2 lượt liên hệ từ 1 nhóm đề nghị thêm mẫu mới.

Mốc tham chiếu trước đó là 98 thao tác thành công trên 100 thao tác của luồng cũ. Thành phần người dùng của mốc cũ chưa được xác nhận tương đương với đợt mở mới.

### Đọc kết quả đúng đơn vị

```text
Tiếp xúc trên nhóm được bật = 240 / 300 = 80%
Tiếp xúc trên toàn bộ nhóm đủ điều kiện = 240 / 500 = 48%
Bắt đầu trên nhóm đã tiếp xúc = 150 / 240 = 62,5%
Đạt giá trị ban đầu trên nhóm đã tiếp xúc = 120 / 240 = 50%
Lưu thành công trên thao tác bắt đầu = 120 / 150 = 80%
Lưu thành công trên di động phiên bản cũ = 6 / 30 = 20%
Lưu thành công trên máy tính = 114 / 120 = 95%
Lưu thành công trong cửa sổ mới nhất = 48 / 60 = 80%
```

Sự khác nhau giữa 98% của mốc tham chiếu và 80% của đợt mới là **18 điểm phần trăm**, không phải giảm 18% theo nghĩa tương đối. Nếu tính mức giảm tương đối thì là `(98% - 80%) / 98% ≈ 18,4%`. Phép tính này mô tả chênh lệch, chưa chứng minh đợt ra mắt là nguyên nhân duy nhất vì điều kiện hai nhóm chưa được kiểm soát.

### Quyết định hợp lý

Với quy tắc giả định ở phần trước, cửa sổ mới nhất đã đủ 50 thao tác và có tỷ lệ thành công 80%, thấp hơn ngưỡng 97%. Nhóm cần dừng mở rộng và xác minh ngay, không chỉ tiếp tục quan sát vì lượt bắt đầu cao.

Di động phiên bản cũ là lát cắt cần ưu tiên điều tra. Tuy nhiên, máy tính cũng chỉ đạt 95% trong tổng ngày; không nên mặc định phần này hoàn toàn an toàn hoặc quy tất cả lỗi cho di động.

Các bước tiếp theo:

1. Người phụ trách dữ liệu xác nhận mẫu số và đối chiếu thao tác không thành công với nguồn máy chủ.
2. Kỹ thuật kiểm tra lỗi theo phiên bản, khả năng tái hiện và biện pháp an toàn để khôi phục tác vụ.
3. Người có quyền điều phối quyết định giữ, tắt theo nhóm hoặc đưa về luồng cũ dựa trên bằng chứng và khả năng tương thích.
4. Hỗ trợ dùng hướng dẫn tạm thời đã kiểm chứng; 6 nhóm phản ánh lỗi không được coi là toàn bộ 30 nhóm không hoàn tất.
5. PM ghi lại ảnh hưởng, giả thuyết nguyên nhân, hành động, người phụ trách và thời điểm đánh giá lại.

Chưa có bằng chứng trong dữ kiện trên để khẳng định mất dữ liệu vĩnh viễn, nguyên nhân nằm ở mã phiên bản cũ hay việc sửa hướng dẫn sẽ giải quyết được lỗi lưu. Những phát biểu này cần được kiểm chứng riêng.

### Một cập nhật nội bộ đủ để hành động

```text
Tình trạng: Dừng mở rộng tính năng tạo dự án từ mẫu.
Tác động: 30/150 nhóm đã bắt đầu chưa lưu thành công trong năm phút.
          Di động phiên bản cũ có 24/30 trường hợp không hoàn tất.
Bằng chứng mới nhất: 48/60 thao tác thành công trong cửa sổ 30 phút,
                    thấp hơn ngưỡng 97%; dữ liệu đã đủ thời gian quan sát.
Đã biết: Vấn đề tập trung ở di động cũ nhưng máy tính cũng có lỗi.
Chưa biết: Nguyên nhân gốc và khả năng phục hồi các thao tác dở dang.
Tiếp theo: Kỹ thuật xác minh cách giảm tác động; dữ liệu đối chiếu nguồn;
           hỗ trợ kiểm tra lại với các nhóm đã phản ánh.
Điểm quyết định kế tiếp: Theo mốc cập nhật do người điều phối ấn định.
```

Thông báo này tách sự thật khỏi điều chưa biết và không hứa giờ sửa khi chưa có căn cứ.

### Đầu ra hoàn chỉnh: bảng điều hành quyết định của ca ra mắt

Bảng dưới nối dữ liệu đầu vào với hành động, quyền quyết định và điều kiện kết thúc. Áp dụng theo thứ tự từ trên xuống; điều kiện an toàn nghiêm trọng luôn được kiểm tra trước. Các ngưỡng dưới đây chỉ dùng cho ca học tập này, không phải khuyến nghị chung.

| Thứ tự và điều kiện | Quyết định / hành động | Người chịu trách nhiệm | Bằng chứng để đánh giá lại |
|---|---|---|---|
| 1. Có báo cáo đáng tin về mất dữ liệu hoặc truy cập trái phép | Kích hoạt quy trình sự cố, hạn chế tiếp xúc theo thẩm quyền, không chờ đủ mẫu | Người điều phối cùng tuyến kỹ thuật hoặc an toàn liên quan | Xác minh mức ảnh hưởng, biện pháp bảo vệ và điều kiện phục hồi chuyên trách |
| 2. Không có tín hiệu ở dòng 1 nhưng dữ liệu lưu thiếu hoặc vượt giới hạn trễ đã duyệt | Không mở rộng; khôi phục quan sát hoặc dùng nguồn kiểm chứng độc lập | Phụ trách dữ liệu nhận việc, người điều phối quyết định phạm vi an toàn | Mẫu thao tác đối chiếu khớp nguồn bắt đầu và máy chủ; có thời điểm cập nhật mới |
| 3. Dữ liệu đáng tin, cửa sổ 30 phút có ít nhất 50 thao tác đủ tuổi và lưu dưới 97% | Dừng mở rộng, điều tra nhóm bị ảnh hưởng và chọn biện pháp giảm tác động | Người điều phối quyết định; kỹ thuật thực hiện; PM ghi quyết định | Kiểm tra phục hồi theo từng nhóm, không chỉ số tổng |
| 4. Dữ liệu đáng tin nhưng chưa đủ mẫu xét mở, chưa có vi phạm cần can thiệp | Giữ phạm vi, tiếp tục quan sát và hẹn điểm đánh giá | PM cùng phụ trách dữ liệu đề xuất, người có quyền mở duyệt | Cửa sổ kế tiếp có số đếm đủ điều kiện; phản hồi đã được rà soát |
| 5. Đủ mẫu nhưng chưa đạt một trong các cổng giá trị hoặc phục hồi | Chưa mở thêm; tìm bước chưa đạt và kiểm chứng phương án cải thiện | PM tổng hợp, kỹ thuật và dữ liệu xác minh, người có quyền mở duyệt việc giữ phạm vi | Đạt cổng còn thiếu mà không hạ ngưỡng sau khi đọc kết quả |
| 6. Đề nghị mở tiếp sau khi các dòng trên không còn chặn | Chỉ xét mở từng đợt khi qua cổng phục hồi và giá trị, không tự động mở vì hết cảnh báo | Người có quyền mở duyệt sau kiểm tra của kỹ thuật, dữ liệu và PM | Trong ca này: tối thiểu 97% trên ít nhất 100 thao tác hợp lệ đủ tuổi ở cửa sổ xét mở, các nhóm rủi ro được kiểm tra, không vi phạm an toàn; ít nhất 50% nhóm tiếp xúc lưu được dự án trong cửa sổ xét mở |

Cổng giá trị 50% và cổng xét mở ít nhất 100 thao tác là giả định bổ sung để hoàn thiện sản phẩm mẫu: coi như nhóm đã chốt chúng trước lúc mở, không phải chọn theo kết quả vừa thấy. Chúng khác cảnh báo ngắn hạn ở dòng 3. Đạt tỷ lệ lưu là điều kiện cần, không đủ để kết luận giá trị lâu dài hoặc mở lại nhóm từng bị tắt. Trong ca hiện tại, dòng 3 được kích hoạt bởi `48/60 = 80%`; vì vậy quyết định đầu ra là **dừng mở rộng**, chưa xét dòng 6 dù tỷ lệ giá trị trong ngày đạt 50%.

**Một bản ghi quyết định đã điền:** Mã nội bộ `LAUNCH-TEMPLATE-D1`; thời điểm: điểm đánh giá 24 giờ; lựa chọn: dừng mở rộng; cơ sở: 48/60 thao tác thành công trong cửa sổ 30 phút, 24/30 thao tác di động cũ chưa hoàn tất; nguyên nhân: chưa xác minh. Điều phối sở hữu quyết định phạm vi; kỹ thuật nhận điều tra, dữ liệu nhận đối chiếu và hỗ trợ nhận kiểm tra với 6 nhóm đã phản ánh. Điểm đánh giá tiếp theo được ấn định **30 phút sau khi tiếp nhận cảnh báo**, kèm cập nhật ngay nếu phát hiện tổn hại nghiêm trọng. Đây là hạn cập nhật, không phải cam kết sửa xong.

### Vì sao chọn thiết kế này?

1. **Tách mẫu số theo câu hỏi:** `120/240` đo giá trị trên nhóm đã tiếp xúc; `120/150` đo độ tin cậy thao tác. Gộp hai tỷ lệ sẽ che mất điểm rơi của luồng và dẫn tới hành động sai.
2. **Ưu tiên ràng buộc trước tăng trưởng:** Bảng có thứ tự và chặn mở rộng khi guardrail vi phạm, nên lượt bắt đầu cao không thể phủ quyết lỗi lưu.
3. **Giữ phân đoạn và nguồn xác nhận:** Số di động cũ giúp khoanh vùng, nhưng 6 lỗi máy tính vẫn được điều tra; xác nhận máy chủ tránh nhầm bấm lưu với lưu thành công.
4. **Gắn điều kiện mở lại với kiểm chứng:** Có chủ sở hữu và hạn cập nhật khiến cảnh báo chuyển thành việc có người nhận, còn kiểm tra đúng nhóm ngăn việc đóng lỗi chỉ vì đã tắt tính năng.

### Ngoại lệ và tiêu chí nghiệm thu Given–When–Then

- **Mẫu chưa đủ:** Given chỉ có 20 thao tác đủ tuổi với 16 thành công và chưa có dấu hiệu nghiêm trọng, When đọc cửa sổ, Then không gọi đó là vi phạm đã đủ điều kiện của dòng 3; giữ phạm vi, điều tra tín hiệu 4 thất bại và hẹn đánh giá. Chưa đủ mẫu không có nghĩa là an toàn.
- **Nguồn đo bị mù:** Given bảng lưu không cập nhật và đã vượt giới hạn trễ được duyệt, When đề nghị mở rộng dựa vào số xanh cũ, Then từ chối đề nghị và thực hiện dòng 2. Không chuyển thiếu dữ liệu thành 0 lỗi.
- **An toàn vượt cỡ mẫu:** Given một báo cáo đáng tin về truy cập dữ liệu trái phép, When tổng mẫu còn dưới 50, Then vẫn thực hiện dòng 1 ngay vì cỡ mẫu không phải điều kiện chặn xử lý tổn hại nghiêm trọng.
- **Giảm tác động khác sửa xong:** Given di động cũ đã bị tắt và không có thao tác mới, When lỗi mới bằng 0, Then chỉ ghi nhận đã hạn chế tiếp xúc; chỉ nghiệm thu sửa khi bản sửa và luồng phục hồi được kiểm tra trên đúng nhóm, theo cổng mở lại.

## 11. Sau biện pháp sửa: xác nhận phục hồi trước khi tuyên bố thành công

“Đã triển khai bản sửa” là trạng thái của hoạt động kỹ thuật. “Người dùng đã làm được việc” là kết quả cần xác nhận.

Một kiểm tra phục hồi có thể bao gồm:

- Luồng từng thất bại được thử lại trên đúng phiên bản và điều kiện liên quan.
- Tỷ lệ thành công đạt yêu cầu trong cửa sổ theo dõi đã thống nhất, với số quan sát đủ cho quyết định vận hành.
- Không chỉ nhìn số tổng; phân đoạn từng bị lỗi cũng phải được kiểm tra.
- Dữ liệu dở dang, thao tác thử lại và phản hồi hỗ trợ tồn đọng có phương án xử lý.
- Phép đo vẫn hoạt động sau khi tắt, bật hoặc đổi phiên bản tính năng.
- Không xuất hiện vấn đề mới ở các chỉ số bảo vệ khác.

Nếu chỉ tắt tính năng cho di động cũ, việc lỗi di động không còn xuất hiện chỉ cho thấy nguồn phát sinh mới đã bị hạn chế. Nó chưa chứng minh tính năng đã được sửa trên phiên bản đó. Báo cáo phải ghi rõ biện pháp là **giảm tác động** hay **khắc phục nguyên nhân**.

Sau khi ổn định, nhóm chuyển các phát hiện còn lại thành quyết định có chủ đích:

- Lỗi chặn giá trị: sửa và kiểm chứng trước khi mở lại nhóm liên quan.
- Khó hiểu nhưng không lỗi: thử điều chỉnh cách hướng dẫn hoặc thiết kế.
- Nhu cầu chưa được đáp ứng: đưa về bước xác định vấn đề và kiểm chứng giả thuyết, không tự động bổ sung tính năng theo số phiếu.
- Thiếu phép đo: bổ sung để lần mở tiếp theo không bị mù cùng một đoạn.

Lưu nhật ký quyết định gồm thời điểm, bằng chứng, lựa chọn, người chịu trách nhiệm và điều kiện xem xét lại. Nhật ký giúp nhóm giải thích vì sao đã giữ hoặc thay đổi lộ trình, thay vì diễn giải lại dữ liệu theo kết quả về sau.

## Bài thực hành

Các ca dưới đây là dữ liệu giả định độc lập; không cộng số của bài này vào bài khác. Bài 3 giữ bối cảnh tiếp nối sản phẩm mẫu nhưng vẫn được đánh giá trong cửa sổ riêng. Hãy tự giải trước khi mở phần đáp án tương ứng.

### Bài 1 — Tính đúng mẫu số và đơn vị

Một đợt mở cho tính năng lập lịch có 400 nhóm đủ điều kiện, 250 nhóm được bật, 200 nhóm thực sự nhìn thấy, 100 nhóm bắt đầu và 90 nhóm hoàn tất trong năm phút. Mỗi nhóm chỉ có một thao tác, tất cả đã đủ tuổi quan sát; 30 yêu cầu thử lại dùng cùng mã thao tác. Nguồn máy chủ đã đối chiếu khớp.

**Đầu ra:** Lập bảng gồm công thức, số đếm và tỷ lệ cho tiếp xúc trên nhóm được bật, tiếp xúc trên nhóm đủ điều kiện, bắt đầu trên tiếp xúc, hoàn tất trên tiếp xúc và lưu thành công trên thao tác. Giải thích cách xử lý 30 yêu cầu thử lại và nêu một kết luận chưa thể rút ra từ dữ liệu này.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

| Chỉ số | Công thức và kết quả |
|---|---|
| Tiếp xúc trên được bật | `200/250 = 80%` |
| Tiếp xúc trên đủ điều kiện | `200/400 = 50%` |
| Bắt đầu trên tiếp xúc | `100/200 = 50%` |
| Hoàn tất trên tiếp xúc | `90/200 = 45%` |
| Lưu thành công trên thao tác | `90/100 = 90%` |

Không cộng 30 yêu cầu thử lại vì đơn vị đo là thao tác duy nhất, không phải yêu cầu mạng. Chưa thể kết luận giữ chân hoặc tác động nhân quả: dữ liệu mới phản ánh một cửa sổ đầu, không có so sánh được kiểm soát hay cổng xét mở của ca này.

</details>

### Bài 2 — Gộp phản hồi và xử lý tín hiệu an toàn

Trong một cửa sổ 60 phút, 120 nhóm đủ tuổi quan sát tạo đúng một thao tác mỗi nhóm; 116 thao tác lưu thành công. Hỗ trợ có 12 lượt về khó tìm nút lưu từ 8 nhóm; 5 lượt về không lưu được từ 3 nhóm; 2 trong 3 nhóm này cũng thuộc nhóm khó tìm nút. Một lượt riêng từ 1 nhóm khác báo nhìn thấy dự án riêng tư của người khác, kèm bằng chứng đủ đáng tin để chuyển tuyến xác minh. Không có nhóm nào khác ngoài các nhóm đã nêu.

**Đầu ra:** Tính số lượt liên hệ, số nhóm duy nhất đã phản ánh và tỷ lệ lưu. Lập bảng ba chủ đề gồm tác động, trạng thái xác minh, chủ sở hữu và hành động; nêu việc phải làm trước mà không quy tất cả vấn đề về cùng nguyên nhân. Không đính kèm nội dung riêng tư vào báo cáo chung.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Có `12 + 5 + 1 = 18` lượt liên hệ; số nhóm duy nhất là `8 + 3 - 2 + 1 = 10`. Tỷ lệ lưu là `116/120 ≈ 96,7%`. Số người chủ động phản ánh không phải toàn bộ số người bị ảnh hưởng; không lấy 10 chia 120 để kết luận tỷ lệ lỗi chung vì gồm nhiều loại vấn đề và chưa xác minh cùng nguyên nhân.

| Chủ đề | Tác động và trạng thái | Chủ sở hữu / hành động |
|---|---|---|
| Khó tìm nút, 8 nhóm | Trở ngại khả dụng được phản ánh; chưa biết mức chặn tác vụ | Thiết kế cùng hỗ trợ xác minh bước vướng và cách hướng dẫn tạm thời |
| Không lưu được, 3 nhóm | Có thể chặn tác vụ; chưa biết có trùng 4 thao tác máy chủ không thành công | Kỹ thuật và dữ liệu đối chiếu mã thao tác trong nơi có quyền truy cập |
| Thấy dự án riêng của người khác, 1 nhóm | Báo cáo an toàn đáng tin, phạm vi chưa xác minh | Điều phối và tuyến an toàn tiếp nhận ngay, bảo toàn bằng chứng có kiểm soát và hạn chế tác động theo thẩm quyền |

Ưu tiên chuyển tín hiệu an toàn, không đợi cỡ mẫu hay kết luận lỗi lưu. Bảng chung chỉ ghi phạm vi, trạng thái và tham chiếu có kiểm soát; không sao chép dự án riêng. Các chủ đề có thể cùng hoặc khác nguyên nhân nên chưa gộp thành một lỗi gốc.

</details>

### Bài 3 — Đánh giá sau biện pháp giảm tác động

Một ngày sau tình huống trên, nhóm đã tắt tính năng cho di động phiên bản cũ để giảm tác động. Máy tính vẫn nằm trong phạm vi mở hiện tại. Ở cửa sổ đánh giá mới:

- Có 200 thao tác hợp lệ trên máy tính, tất cả đã đủ thời gian quan sát.
- 192 thao tác lưu thành công trong năm phút.
- Di động phiên bản cũ không có thao tác mới vì tính năng đang tắt.
- Khảo sát tự nguyện nhận được 12 câu trả lời, điểm trung bình 4,6/5. Nhóm chưa có bằng chứng 12 người trả lời đại diện cho toàn bộ người dùng.
- Hệ thống hỗ trợ không nhận thêm phản ánh lỗi lưu trong cửa sổ đó.
- Để xét mở rộng trong bài tập này, nhóm đã thống nhất tỷ lệ lưu thành công tối thiểu là 97% trên ít nhất 100 thao tác đã đủ thời gian quan sát, cùng các điều kiện an toàn khác. Đây là cổng xét mở rộng, khác với cảnh báo ngắn hạn 30 phút ở ví dụ trước.

Hãy trả lời:

1. Tỷ lệ lưu thành công hiện tại là bao nhiêu? Có đạt cổng xét mở rộng không?
2. Có thể kết luận lỗi trên di động đã được sửa không? Vì sao?
3. Điểm khảo sát cao và không có phiếu hỗ trợ mới có đủ để mở rộng không?
4. Viết một quyết định gồm hành động, bằng chứng và thông tin cần kiểm tra tiếp theo.

**Đầu ra nộp:** Bốn câu trả lời có số đếm, giới hạn kết luận và quyết định tiếp theo. Đây là đánh giá riêng sau can thiệp, không cộng 200 thao tác vào cửa sổ trước đó để làm đẹp kết quả.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

1. Tỷ lệ là `192/200 = 96%`. Đủ số thao tác nhưng chưa đạt mức 97% đã thống nhất cho việc mở rộng. Không nên đổi ngưỡng chỉ để kết quả được thông qua.
2. Chưa. Không có thao tác vì tính năng bị tắt là thiếu tiếp xúc mới, không phải bằng chứng hoạt động tốt. Cần kiểm chứng bản sửa trên đúng nhóm trước khi mở lại có kiểm soát.
3. Chưa đủ. Khảo sát tự nguyện có thể lệch mẫu; không có phiếu mới cũng có thể do người dùng chưa liên hệ, ít tiếp xúc hoặc đã bỏ cuộc. Hai tín hiệu này bổ sung bối cảnh nhưng không thay thế chỉ số lưu và kiểm tra an toàn.
4. Một quyết định phù hợp: giữ nguyên phạm vi hiện tại và chưa mở lại di động cũ; điều tra 8 thao tác máy tính chưa thành công, xác minh bản sửa trên di động và lên điểm đánh giá lại. Nếu phát hiện tác động nghiêm trọng, cần thu hẹp thêm thay vì chỉ giữ nguyên.

</details>

### Bài 4 — Thiết kế một vòng điều hành có nhánh dữ liệu trễ

Một nhóm ra mắt tính năng nhập danh bạ cho 100 tài khoản được bật. Trong cửa sổ đánh giá, 80 tài khoản nhìn thấy, 60 tài khoản bắt đầu đúng một thao tác mỗi tài khoản và đã có đủ 10 phút quan sát. Báo cáo hành vi chỉ ghi 42 thành công và chậm 45 phút, vượt giới hạn 15 phút đã duyệt. Nhật ký máy chủ độc lập, cập nhật đúng hạn và đối chiếu đủ 60 mã bắt đầu, ghi 58 danh bạ lưu thành công trong 10 phút, có thể đọc lại. Hỗ trợ nhận 9 lượt “không thấy danh bạ” từ 6 tài khoản; chưa xác minh các tài khoản này trùng với 2 thao tác chưa hoàn tất hay không.

Cổng xét mở của ca này: ít nhất 100 thao tác đủ tuổi; tỷ lệ lưu từ 98%; ít nhất 70% tài khoản tiếp xúc đạt giá trị ban đầu là lưu và đọc lại danh bạ trong 10 phút; không có tín hiệu an toàn nghiêm trọng. Các cổng đều phải đạt và phép đo dùng để quyết định phải được xác nhận đáng tin. Chưa có báo cáo đáng tin về mất dữ liệu hoặc truy cập trái phép.

**Đầu ra:** Viết hợp đồng đo lường ngắn, tính tỷ lệ lưu và giá trị từ nguồn có thể dùng; lập bảng quyết định với nhánh an toàn, dữ liệu trễ, chưa qua cổng và đủ điều kiện mở. Kết thúc bằng cập nhật nội bộ tối đa 120 từ, có người chịu trách nhiệm và mốc kiểm tra tiếp theo. Tách số liệu máy chủ khỏi báo cáo hành vi, không mặc định 6 tài khoản hỗ trợ là 2 tài khoản thất bại.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

**Hợp đồng đo:** Đơn vị là mã thao tác nhập duy nhất; mẫu số là thao tác hợp lệ đã đủ 10 phút, thử lại giữ mã; tử số là thao tác có dữ liệu lưu bền vững và đọc lại được trong 10 phút. Nguồn tạm dùng là nhật ký bắt đầu đối chiếu xác nhận máy chủ; hiển thị cả cửa sổ đo và thời điểm cập nhật. Phân đoạn tối thiểu theo phiên bản và đợt mở; dữ liệu sở hữu bởi phụ trách dữ liệu cùng kỹ thuật nhập danh bạ. Chỉ số giá trị dùng tài khoản tiếp xúc làm mẫu số, mỗi tài khoản trong ca có một thao tác.

Lưu thành công là `58/60 ≈ 96,7%`; giá trị ban đầu là `58/80 = 72,5%`. Không dùng `42/60` từ báo cáo hành vi quá trễ làm kết luận sản phẩm hỏng, cũng không cộng 42 và 58 vì hai nguồn mô tả cùng cửa sổ. Nguồn máy chủ đã được đối chiếu nên dùng tạm có ghi chú giới hạn; số 58 không phải bằng chứng về giữ chân.

| Điều kiện | Quyết định và trách nhiệm |
|---|---|
| Có tín hiệu an toàn nghiêm trọng đáng tin | Điều phối kích hoạt tuyến sự cố ngay, không đợi đủ 100 thao tác |
| Nguồn chính quá trễ, chưa có nguồn độc lập được xác minh | Không mở, phụ trách dữ liệu khôi phục khả năng đo; dữ liệu an toàn chưa biết có thể đòi hỏi thu hẹp thêm |
| Có nguồn thay thế đáng tin nhưng chưa đủ cổng | Giữ phạm vi hoặc thu hẹp nếu điều tra phát hiện cần thiết; kỹ thuật xem 2 thao tác chưa hoàn tất, hỗ trợ xác minh 6 tài khoản riêng |
| Ít nhất 100 thao tác, lưu từ 98%, giá trị từ 70%, an toàn đạt và đo lường đáng tin | Người có thẩm quyền mới xét mở đợt nhỏ tiếp theo, tiếp tục quan sát chứ không tuyên bố thành công dài hạn |

Trong dữ kiện hiện tại, giá trị 72,5% đạt cổng riêng nhưng mẫu 60 dưới 100 và lưu 96,7% dưới 98%, nên chưa mở rộng. Điều kiện “đủ mẫu” và “đạt tỷ lệ” phải được xét riêng; không đổi ngưỡng sau khi thấy kết quả.

**Cập nhật mẫu:** Chưa mở rộng nhập danh bạ. Máy chủ đối chiếu ghi 58/60 thao tác thành công, 96,7%, dưới 98% và chưa đủ 100 thao tác; giá trị ban đầu 58/80 đạt 72,5%. Báo cáo hành vi trễ 45 phút nên không dùng số 42 để kết luận. Dữ liệu sửa độ trễ; kỹ thuật kiểm tra 2 thao tác; hỗ trợ xác minh 6 tài khoản phản ánh, chưa gộp với nhóm thất bại. Điều phối đánh giá lại sau 30 phút hoặc ngay khi có tín hiệu an toàn.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hậu quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ báo cáo lượt truy cập và lượt bấm, rồi kết luận ra mắt tốt | Dễ lấy số tiếp cận sẵn có thay cho giá trị; tăng dùng che thất bại tác vụ cốt lõi | Sai: “150 nhóm bắt đầu nên mở thêm”. Đúng: xem cả `120/150` lưu thành công và ngưỡng bảo vệ trước khi xét mở |
| Tính mọi yêu cầu mạng như một người dùng | Thử lại nhân bản lượt đếm, làm sai phạm vi ảnh hưởng | Chốt đơn vị và dùng cùng `operation_id` cho thử lại; 45 yêu cầu bổ sung trong ca mẫu không làm mẫu số thành 195 |
| So các nhóm có thời gian quan sát khác nhau | Thao tác mới chưa có cơ hội hoàn tất bị tính thất bại; tỷ lệ bị kéo xuống giả | Chỉ tính thao tác đã đủ năm phút theo định nghĩa; hiển thị thao tác đang chờ thành nhóm riêng |
| Coi dữ liệu thiếu là không có lỗi | Báo cáo cũ còn xanh trong khi nhóm không phát hiện được tác hại mới | Hiển thị thời điểm cập nhật, đánh dấu “chưa biết”, dừng xét mở và đối chiếu nguồn máy chủ |
| Lấy trung bình toàn bộ để kết luận an toàn | Tỷ trọng máy tính lớn che nhóm di động bị chặn | Giữ cả tổng và lát cắt đã định; trong ca mẫu phải đọc `6/30` trên di động cùng `114/120` trên máy tính |
| Đếm phản hồi như phiếu bầu cho lộ trình | Một người liên hệ nhiều lần hoặc nhóm tích cực lên tiếng chi phối ưu tiên | Gộp theo người/nhóm và chủ đề, giữ tải hỗ trợ riêng; 16 lượt từ 10 nhóm không phải 16 nhóm bị ảnh hưởng |
| Đợi đủ mẫu mới phản ứng với tổn hại nghiêm trọng | Nhầm ngưỡng thống kê tối ưu hóa với ràng buộc an toàn, kéo dài tác động | Tách dòng xử lý khẩn khỏi cỡ mẫu; chuyển ngay báo cáo đáng tin về mất dữ liệu cho tuyến chuyên trách |
| Đóng lỗi ngay sau triển khai hoặc sau khi tắt tính năng | Nhầm hoạt động triển khai với phục hồi giá trị; không còn tiếp xúc nên cảnh báo im lặng | Thử lại đúng phiên bản, kiểm tra tỷ lệ và dữ liệu dở dang, khép vòng hỗ trợ; chỉ sau đó mới ghi “đã khắc phục” |

## Câu hỏi tự kiểm tra

1. Vì sao tỷ lệ bắt đầu dùng cao không đủ để kết luận người dùng đã nhận giá trị?
2. “Mức nghiêm trọng” và “ưu tiên xử lý” khác nhau thế nào? Nêu yếu tố ngoài số lượt phản ánh.
3. Nếu chỉ số tăng sau ra mắt, vì sao so sánh trước/sau chưa chứng minh được quan hệ nhân quả?
4. Dữ liệu chỉ số bảo vệ quá trễ nên được coi là xanh, đỏ hay chưa biết? Việc này ảnh hưởng thế nào đến xét mở rộng?
5. Tại sao không thể cộng thẳng số nhóm theo từng chủ đề phản hồi để ra số nhóm duy nhất?
6. Điều gì phân biệt “đã giảm tác động”, “đã triển khai bản sửa” và “đã xác nhận phục hồi”?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Bắt đầu dùng là chỉ số dẫn đường, có thể tăng do tò mò hay thông báo. Phải kiểm tra hoàn tất công việc và giá trị tương ứng, vì bấm vào rồi không lưu được không thực hiện lời hứa sản phẩm.
2. Mức nghiêm trọng mô tả hậu quả; ưu tiên là thứ tự xử lý trong bối cảnh cụ thể. Độ lan rộng, tốc độ phát sinh, khả năng phục hồi và cách thay thế đã kiểm chứng đều ảnh hưởng ưu tiên; một lỗi an toàn hiếm vẫn có thể cần xử lý trước.
3. Thành phần người dùng, thời điểm, cách đo hoặc hoạt động tiếp thị có thể cùng thay đổi. So sánh trước/sau chỉ gợi ý; cần thiết kế kiểm chứng phù hợp để tách tác động riêng của thay đổi.
4. Phải ghi “chưa biết”, vì giá trị cũ không mô tả được rủi ro hiện tại. Không mở dựa vào màu xanh cũ; khôi phục phép đo hoặc xác nhận nguồn độc lập rồi mới xét quyết định.
5. Một nhóm có thể phản ánh nhiều chủ đề hoặc liên hệ lặp. Phải hợp nhất theo định danh được kiểm soát, trừ phần giao và giữ riêng số lượt để không phóng đại phạm vi.
6. Giảm tác động hạn chế người gặp vấn đề, như tắt tính năng; triển khai là đưa thay đổi kỹ thuật vào hệ thống. Phục hồi đòi hỏi bằng chứng người dùng làm lại được việc trên đúng nhóm, dữ liệu dở dang được xử lý và chỉ số bảo vệ đạt yêu cầu.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Khoảng thời gian, múi giờ và thời điểm cập nhật dữ liệu đã rõ.
- [ ] Phạm vi đủ điều kiện, được bật và thực sự tiếp xúc được tách riêng.
- [ ] Chỉ số giá trị có định nghĩa, số đếm, mẫu số và thời gian quan sát phù hợp.
- [ ] Chỉ số bảo vệ và chất lượng dữ liệu được kiểm tra trước khi xét mở rộng.
- [ ] Các nhóm theo phiên bản, nền tảng hoặc rủi ro quan trọng đã được xem xét.
- [ ] Lỗi và phản hồi đã gộp trùng nhưng còn giữ tham chiếu về nguồn.
- [ ] Phân biệt được sự thật, giả thuyết, phạm vi xác minh và phạm vi có thể ảnh hưởng.
- [ ] Có hành động cụ thể: mở rộng, giữ nguyên, thu hẹp hoặc xử lý sự cố.
- [ ] Có người phụ trách, quyền quyết định, mốc cập nhật và tiêu chí kiểm tra lại.
- [ ] Kết quả sửa được xác nhận bằng khả năng hoàn thành công việc của người dùng.
- [ ] Báo cáo tổng hợp không chứa mật khẩu, mã truy cập hoặc nội dung riêng tư; tham chiếu chi tiết giữ đúng quyền xem.
- [ ] Điều kiện xử lý an toàn không bị chặn bởi cỡ mẫu; thiếu dữ liệu không bị gán thành không có lỗi.

## Tổng kết

Theo dõi sau ra mắt có ích khi nó làm thay đổi hành động đúng lúc. Một hệ thống gọn, có phép đo đáng tin, trách nhiệm rõ và vòng phản hồi khép kín thường hữu dụng hơn một bảng chứa nhiều chỉ số nhưng không cho biết nhóm nên làm gì tiếp theo.

## Tài liệu tham khảo

1. [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
   - Tra cứu cách phân biệt triệu chứng với nguyên nhân, thiết kế tín hiệu giám sát và cảnh báo có thể hành động; bổ trợ phần chỉ số bảo vệ và phát hiện lỗi.
2. [Microsoft Azure Well-Architected Framework — Safe deployment practices](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/safe-deployments)
   - Tra cứu mở dần theo nhóm, kiểm tra sức khỏe trước mỗi đợt và dừng/khôi phục khi có vấn đề; bổ trợ cổng mở rộng và kiểm tra phục hồi.
3. [GOV.UK Service Manual — Measuring success](https://www.gov.uk/service-manual/measuring-success)
   - Tra cứu hướng dẫn đặt chỉ số, đo tỷ lệ hoàn tất và mức hài lòng để cải thiện dịch vụ; bổ trợ việc đọc chung dữ liệu hành vi và phản hồi người dùng.

Các tài liệu trên cung cấp nguyên tắc tham khảo, không ấn định ngưỡng 97%, 98% hay cỡ mẫu trong các tình huống giả định của bài.
