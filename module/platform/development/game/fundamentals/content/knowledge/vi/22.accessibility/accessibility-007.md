# Điều chỉnh độ khó, tốc độ và hỗ trợ thao tác

> **Trọng tâm bài học:** Tách độ khó của luật, tốc độ mô phỏng và trợ giúp thao tác thành những lựa chọn độc lập, để người chơi giảm đúng rào cản mà vẫn giữ quyết định họ muốn thực hiện. **Nguyên tắc cốt lõi:** Chỉ áp dụng tùy chọn sau một yêu cầu rõ ràng đã được kiểm tra; cho phép thay đổi hoặc khôi phục cấu hình mà không viết lại tiến trình đã xác nhận, đồng thời giữ nguyên ranh giới thời gian và quyền hủy.

## Mục tiêu học tập

1. Phân tích một cơ chế thành các đòi hỏi về thời gian, độ chính xác, trí nhớ, tài nguyên và số bước thao tác.
2. Thiết kế preset cùng các tùy chọn chi tiết mà không bí mật ghi đè lựa chọn khác.
3. Phân biệt thời gian thực đơn điệu, thời gian mô phỏng và thời gian chờ xác nhận của giao diện.
4. Áp dụng thay đổi cấu hình theo giao dịch, có phát hiện bản sửa cũ và quy tắc xử lý hành động đang chờ.
5. Xây dựng hỗ trợ tự hoàn tất có sự đồng ý, kiểm tra lại điều kiện lúc xác nhận và chỉ ghi kết quả một lần.
6. Viết kiểm thử xác định cho tổ hợp tùy chọn, đồng thời nêu rõ những gì chỉ có bản chơi và người chơi thật mới kiểm chứng được.

## 1. Bối cảnh và phạm vi

Trong một trò chơi chăm sóc nhà kính, có người muốn tính toán lượng nước thật chặt, nhưng cần thêm thời gian để bấm xác nhận. Có người điều khiển rất nhanh nhưng muốn tắt phần thao tác căn thời điểm để tập trung vào khám phá. Đặt cả hai vào một lựa chọn duy nhất tên “Dễ” không nói được họ đang nhận được gì.

Bài học này xây dựng các lựa chọn độc lập cho **yêu cầu của luật chơi**, **nhịp thời gian mô phỏng** và **phần công việc trò chơi làm thay sau một ý định rõ ràng**. Mục đích không phải tìm một cấu hình “đúng cho người khuyết tật”, cũng không đoán khả năng của một người từ số lần thất bại. Mục đích là đưa ra lựa chọn dễ hiểu, có thể thử, thay đổi và khôi phục mà không mất tiến trình.

Kiến thức đầu vào: biến trạng thái, hàm, đối tượng JavaScript, điều kiện, vòng lặp và ý tưởng cập nhật theo thời gian. Ví dụ chạy với Node.js có mô-đun chuẩn 'node:assert/strict', không cần thư viện ngoài. Đây là chương trình số học và giao thức trạng thái; không phải một trò chơi đã có giao diện hay bộ điều khiển vật lý.

Trong bài, mọi robot, bồn cây, khoảng cách và hành động đều là thực thể ảo trong trò chơi không bạo lực. Các số 0,5×, 600 ms, bán kính 1 hoặc 2 đơn vị là **dữ kiện riêng của mô hình học tập**, không phải ngưỡng tiếp cận phổ quát.

## 2. Bắt đầu từ rào cản, không bắt đầu từ nhãn người chơi

### 2.1. Một kết quả thất bại có thể có nhiều nguyên nhân

Giả sử người chơi không hoàn tất việc tưới cây:

- Họ biết phải làm gì nhưng chưa kịp bấm trước khi cửa sổ đóng.
- Họ bấm đúng lúc nhưng con trỏ khó đặt vào vùng nhỏ.
- Họ thực hiện được thao tác nhưng không đọc được thông báo hết nước.
- Họ muốn thử lại nhưng mất quá nhiều tiến trình.
- Họ vẫn đủ nước, nhưng giao diện chỉ chấp nhận một tổ hợp hai nút cùng lúc.
- Họ hiểu trò chơi, nhưng môi trường hiện tại không cho phép dùng âm thanh.

Hạ giá nước không sửa được chữ khó đọc. Giảm tốc thế giới không sửa được nút xác nhận không có focus. Tăng bán kính tương tác không giúp người chơi biết việc tưới đã thành công hay chưa. Vì vậy, “độ khó” là một mô tả quá gộp nếu dùng nó thay cho việc xác định trở ngại cụ thể.

Một bảng khảo sát cơ chế nên ghi được **việc người chơi cần làm**, **điều kiện có thể thay đổi**, **thông tin phải giữ nguyên** và **kiểu thử nghiệm phù hợp**.

| Đòi hỏi của cơ chế | Ví dụ rào cản trong nhà kính | Biến có thể mở cho người chơi | Điều không nên bị thay đổi ngầm |
|---|---|---|---|
| Quản lý tài nguyên | Mỗi lần tưới tiêu hao nhiều nước | Chi phí, mức dự trữ hoặc điểm nạp lại | Tốc độ thế giới |
| Phản ứng theo thời gian | Xác nhận trong một cửa sổ ngắn | Độ dài cửa sổ, bỏ bước căn thời điểm | Cỡ chữ và nhịp đọc menu |
| Độ chính xác không gian | Bồn cây phải nằm trong vùng tương tác nhỏ | Độ rộng vùng cho phép | Đích mà người chơi đã chọn |
| Đọc và lập kế hoạch | Không nhớ công việc tiếp theo | Gợi ý theo yêu cầu, nhật ký mục tiêu | Điểm đã kiếm được |
| Số bước vận động | Phải lặp lại một bước xác nhận phụ | Tự hoàn tất sau lệnh bắt đầu rõ ràng | Quyền hủy và điều kiện hợp lệ |
| Hậu quả thử sai | Bắt đầu lại cả khu vườn khi sai | Checkpoint hoặc thử lại cục bộ | Bản lưu khác của người chơi |

Đây là bản đồ thiết kế, không phải bảng chẩn đoán. Cùng một tùy chọn có thể hữu ích với nhiều người trong nhiều tình huống. Không cần hỏi họ chứng minh một nhu cầu trước khi cho dùng tùy chọn.

### 2.2. Preset là lối tắt, không phải chiếc khóa

Một preset giúp người mới bắt đầu nhanh. Các điều khiển chi tiết giúp họ sửa đúng phần chưa phù hợp. Hai lớp này nên phối hợp theo hợp đồng rõ ràng:

- Mô tả preset nói chính xác biến nào sẽ đổi.
- Nếu preset ghi đè tùy chỉnh hiện có, hiển thị bản so sánh trước khi áp dụng.
- Sau khi chỉnh một biến, hiển thị “Tùy chỉnh” thay vì tiếp tục nhận là nguyên preset.
- Không bắt đầu lại phiên chơi chỉ vì mở hoặc đóng bảng tùy chọn.
- Không xóa thành tích đã xác nhận khi trở lại cấu hình cũ.
- Nếu một chế độ có quy tắc kết quả riêng, công bố trước khi tham gia; không âm thầm trừng phạt việc mở tùy chọn trong lúc chơi.

XAG 108 của Xbox phân biệt preset với các điều chỉnh theo từng cơ chế, đồng thời nhấn mạnh ngôn ngữ tôn trọng và khả năng thay đổi lựa chọn mà không mất tiến trình. Ta dùng định hướng này để đặt câu hỏi thiết kế; các con số và giao thức bên dưới do bài học tự xây dựng, không phải một bản kiểm chứng tuân thủ XAG. [XAG 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options)

Đừng gọi cấu hình nhiều trợ giúp là “cho người không biết chơi”. Một mô tả hữu ích hơn là: “Mỗi lần tưới dùng 1 nước; các luật còn lại không đổi”. Người chơi có thông tin để chọn, thay vì phải nhận một đánh giá về bản thân.

## 3. Ba nhóm điều chỉnh phải độc lập

### 3.1. Độ khó của luật: thay chi phí, không đổi tốc độ ngầm

Trong mô hình, độ khó tài nguyên có bốn mức:

| Mã ổn định | Nhãn gợi ý trong giao diện | Nước cho mỗi lần tưới thành công |
|---|---|---:|
| abundant | Dự trữ dồi dào | 1 |
| balanced | Dự trữ cân đối | 2 |
| careful | Cần tính toán nước | 3 |
| scarce | Dự trữ hạn chế | 4 |

Tất cả bắt đầu với 6 nước. Các mức này chỉ thay **chi phí lần tưới kế tiếp**. Chúng không tăng tốc robot, không giảm thời lượng cửa sổ, không đổi việc trợ giúp đang bật và không xóa điểm.

Ví dụ, sau khi đã dùng 2 nước, đổi từ 'balanced' sang 'abundant' không hoàn lại 1 nước cho lần cũ. Sự kiện đã xác nhận theo luật lúc đó vẫn là sự kiện thật. Cấu hình mới tác động các hành động mới, không viết lại lịch sử.

Trong sản phẩm đầy đủ, bạn có thể mở thêm mật độ nhiệm vụ, tài nguyên đầu vào hoặc mức gợi ý câu đố. Không bắt buộc gom mọi hệ thống vào cùng một mức. Cũng không được mặc định rằng tăng một biến luôn làm trò chơi khó hơn theo cùng một cách với mọi người.

### 3.2. Tốc độ: thay quan hệ giữa hai miền thời gian

'speedPct' nhận một trong ba giá trị: 50, 75 hoặc 100. Nghĩa tương ứng là mỗi giây thực tạo ra 0,5, 0,75 hoặc 1 giây mô phỏng, khi không tạm dừng.

Chậm thế giới không đồng nghĩa chậm giao diện:

- Diễn biến bồn cây, hoạt ảnh gắn với hành động và cửa sổ xác nhận trong mô hình dùng thời gian mô phỏng.
- Điều hướng menu, thao tác đóng bảng, thông báo lưu lỗi và đường thoát khỏi màn hình dùng thời gian giao diện độc lập.
- Âm nhạc, lời thoại và phản hồi thông báo cần chính sách riêng; không suy rằng đổi tốc độ mô phỏng sẽ tự xử lý đúng âm thanh.
- Tốc độ lấy mẫu đầu vào không được giảm xuống chỉ vì thế giới chạy chậm.
- Sự kiện đã xếp lịch phải biết miền thời gian của nó. Không so một mốc giây thực với một mốc giây mô phỏng.

Không dùng 'speedPct = 0' để biểu diễn một “mức chậm hơn nữa” trong ví dụ. Tạm dừng là trạng thái riêng với quyền sở hữu, đầu vào và quy tắc hủy riêng.

### 3.3. Trợ giúp: đổi đúng phần công việc được ủy quyền

Ví dụ có các điều khiển trợ giúp riêng:

| Tùy chọn | Khi tắt hoặc mức cơ sở | Khi bật hoặc mở rộng | Điều vẫn phải đúng |
|---|---|---|---|
| windowMs | Cửa sổ 600 ms mô phỏng | Cửa sổ 1.200 ms mô phỏng | Không xác nhận trước khi mở hoặc sau khi đóng |
| precisionAssist | Khoảng cách cho phép ≤ 1 đơn vị ảo | Khoảng cách cho phép ≤ 2 đơn vị ảo | Vẫn là bồn cây đã chọn, cùng generation |
| completionAssist | Người chơi bấm xác nhận trong cửa sổ | Sau lệnh bắt đầu, trò chơi xác nhận ở mẫu cập nhật hợp lệ đầu tiên | Vẫn kiểm tra đích, tài nguyên và vòng đời |
| hints | Không hiện gợi ý bổ sung | Cho phép hiện gợi ý bổ sung | Không tự chọn hành động hay tiêu nước |

'completionAssist' không đi tìm bồn cây và không tự bắt đầu chuỗi tưới. Nó chỉ thay phần xác nhận thời điểm sau một lệnh bắt đầu có chủ ý. Người chơi vẫn có thể dừng, đổi ý qua menu hoặc rời cảnh. Nếu bật trợ giúp là một lựa chọn, tắt lại phải thực sự tắt cho các lệnh mới, không để lại một bộ hẹn giờ lén chạy.

Một trợ giúp có thể bỏ một đòi hỏi thao tác mà vẫn giữ quyết định cốt lõi. Chẳng hạn, người chơi vẫn chọn bồn nào xứng đáng dùng nước, dù không cần căn thời điểm bấm. Đừng tự kết luận rằng loại bỏ một bước vận động đã loại bỏ toàn bộ lối chơi.

XAG 107 xem tốc độ, độ phức tạp và thời lượng thao tác là các mặt khác nhau của rào cản đầu vào. Bài này chỉ dùng ý đó để tránh coi một nút “Dễ” là phương án thay thế cho mọi thiết kế điều khiển. Việc đổi phím, kiểu giữ/bật tắt và cách đi qua menu còn phải được kiểm tra riêng. [XAG 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input)

## 4. Hợp đồng thời gian trước khi viết mã

### 4.1. Dùng một thang số nguyên cho ví dụ

Ta đặt:

- 'realMs': số mili giây thực đã được adapter cung cấp hợp lệ.
- 'simQ': thời gian mô phỏng, theo đơn vị Q.
- 100 Q = 1 ms mô phỏng.
- Mỗi lần gọi 'advance', 'deltaRealMs' phải là số nguyên từ 0 đến 250.
- Khi không tạm dừng: 'simQ += deltaRealMs × speedPct'.

Do 'speedPct' là 50, 75 hoặc 100, bước 1 ms thực ở 75% tạo ra chính xác 75 Q, tức 0,75 ms mô phỏng. Không cần cộng lặp số thực 0,75 vào một tổng rất dài.

Ví dụ 200 ms thực ở 100%, sau đó 400 ms thực ở 50%:

- Đoạn đầu: 200 × 100 = 20.000 Q.
- Đoạn sau: 400 × 50 = 20.000 Q.
- Tổng: 40.000 Q = 400 ms mô phỏng, trong 600 ms thực.

Không được lấy tổng 600 ms thực nhân với tốc độ cuối cùng 0,5. Cách đó cho 300 ms mô phỏng và làm thời gian đã qua bị thay đổi hồi tố.

Chương trình chấp nhận các delta nhỏ, không tự đo đồng hồ. Trong adapter trình duyệt, nguồn thời gian đơn điệu như 'performance.now()' phù hợp cho việc đo khoảng trong cùng time origin; không dùng việc đồng hồ lịch bị người dùng chỉnh làm tốc độ trò chơi thay đổi. Cần xử lý nền, ngủ máy và độ phân giải thực tế riêng, không coi một timestamp là bằng chứng rằng khung hình đã hiển thị. [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/)

### 4.2. Không nuốt một quãng treo dài rồi xử lý như khung bình thường

Ví dụ từ chối delta lớn hơn 250 ms, thay vì tự giới hạn xuống 250 ms và nói rằng mọi thứ đã cập nhật đầy đủ. Từ chối không làm thay đổi cả hai đồng hồ.

Adapter phải quyết định rõ:

1. Nếu ứng dụng mất focus, tạm dừng phù hợp với chế độ, hủy hành động chờ và ghi mốc đồng hồ mới khi trở lại.
2. Nếu một khung trễ nhưng mô phỏng vẫn cần bắt kịp, chia việc bằng vòng fixed-step có ngân sách, giữ backlog hoặc công bố cơ chế bỏ thời gian.
3. Không giả vờ chia một quãng không quan sát được thành nhiều mẫu đầu vào có thật.
4. Không dùng việc từ chối delta để lặng lẽ kéo dài một thời hạn mạng do máy chủ sở hữu.

Mô hình chỉ kiểm tra chính sách đầu vào thời gian. Nó không giải bài toán catch-up của engine, không đo độ trễ trình bày và không thay thế đồng hồ có thẩm quyền của phiên nhiều người.

### 4.3. Cửa sổ nửa mở

Mỗi hành động bắt đầu ở S có:

- Thời điểm mở: S + 400 ms mô phỏng.
- Thời điểm đóng: S + 400 + windowMs.
- Miền xác nhận hợp lệ: **mở ≤ hiện tại < đóng**.

Ở cấu hình cơ sở, cửa sổ là [400, 1000) ms kể từ lúc bắt đầu:

- 399 ms: quá sớm, hành động vẫn chờ.
- 400 ms: có thể xác nhận.
- 999 ms: vẫn có thể xác nhận.
- 1.000 ms: hết hạn, không trừ nước.

Tăng cửa sổ lên 1.200 ms tạo miền [400, 1600), không làm thời điểm mở thành 0. Khi tốc độ 50%, đoạn đợi 400 ms mô phỏng cần 800 ms thực; cửa sổ cơ sở dài 1.200 ms thực. Đây là hai tác động độc lập và phải được mô tả để người chơi dự đoán được.

XAG 116 tập trung vào giới hạn thời gian của giao diện không phải cơ chế cốt lõi. Không lấy tiêu chí cho một hộp thoại sắp biến mất để kết luận mọi đồng hồ gameplay đều giống nhau. Trong thiết kế của bài, bảng thay tùy chọn không có đếm ngược, còn cửa sổ tưới là luật minh họa có điều chỉnh riêng. [XAG 116: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits)

## 5. Thay cấu hình là một giao dịch, không phải sáu callback rời rạc

### 5.1. Bản nháp khác cấu hình đã áp dụng

Một màn hình tùy chọn có thể dùng ba lớp:

1. **Bản nháp:** giá trị người chơi đang chỉnh.
2. **Cấu hình đang chạy:** giá trị runtime đã chấp nhận.
3. **Bản lưu sở thích:** dữ liệu đã được lưu bền vững cho lần sau.

Bấm “Hủy” bỏ bản nháp, không tự đưa thế giới trở lại trạng thái vài giây trước. Bấm “Áp dụng” gửi một cấu hình đầy đủ cùng 'expectedRevision' và 'epoch' của cảnh. Chỉ sau khi runtime chấp nhận mới cập nhật trạng thái hiển thị là đã áp dụng. Lưu xuống đĩa có thể thất bại dù áp dụng runtime thành công; hai kết quả phải được thông báo khác nhau.

Trong mã, 'configure' chỉ mô phỏng lớp runtime. Không có đĩa, tài khoản, đồng bộ thiết bị hay hàng đợi mạng.

### 5.2. Kiểm tra toàn bộ trước khi ghi bất cứ thứ gì

Hợp đồng của 'configure':

- Cấu hình phải có đúng sáu khóa, đúng kiểu và thuộc miền giá trị được hỗ trợ.
- Một field không hợp lệ làm toàn bộ yêu cầu bị từ chối, không áp dụng một nửa.
- Nếu 'epoch' khác cảnh hiện tại, trả 'stale-scene'.
- Nếu revision khác bản runtime đang có, trả 'conflict'.
- Yêu cầu không làm thay đổi giá trị nào trả 'unchanged', không tăng revision.
- Kết quả từ chối không thêm thông báo, không hủy hành động và không làm tăng revision.
- Tạo bản sao mới để đối tượng người gửi giữ không thể chỉnh ngầm cấu hình sau đó.

Không ép chuỗi "50" thành số 50, không ép 1 thành true, không âm thầm sửa tốc độ 0 thành 50. Trong một màn hình thật, bạn có thể hiển thị lỗi cụ thể và giữ nguyên bản nháp để người chơi sửa.

### 5.3. Hành động đang chờ được xử lý ra sao?

Bài chọn chính sách sau để người học có thể chứng minh hành vi:

| Field đổi | Hành động đang chờ | Tiến trình đã xác nhận | Vì sao |
|---|---|---|---|
| speedPct | Giữ nguyên mốc mô phỏng | Giữ nguyên | Chỉ thay lượng thời gian mô phỏng của các đoạn tương lai |
| hints | Giữ nguyên | Giữ nguyên | Chỉ thay lựa chọn trình bày |
| challenge | Hủy, chưa tiêu nước | Giữ nguyên | Tránh một hành động đổi chi phí ở giữa |
| windowMs | Hủy, chưa tiêu nước | Giữ nguyên | Tránh co một deadline làm lệnh hết hạn bất ngờ |
| precisionAssist | Hủy, chưa tiêu nước | Giữ nguyên | Tránh vùng hợp lệ thay giữa một lần xác nhận |
| completionAssist | Hủy, chưa tiêu nước | Giữ nguyên | Tránh tự xác nhận một lệnh đã bắt đầu bằng ý định khác |

Hủy ở đây không phải hình phạt: không trừ nước, không trừ điểm và giao diện phải giải thích rằng người chơi có thể bắt đầu lại ngay sau khi thả nút. Một sản phẩm khác có thể chọn giữ luật cũ đến hết hành động. Cả hai đều hợp lệ nếu được công bố và kiểm thử; sai là đọc vài field mới, vài field cũ tùy theo callback chạy trước.

Tại thời điểm đổi cơ chế, 'armed = false'. Người chơi phải thả thao tác cũ rồi mới bắt đầu lệnh mới. Điều này chặn trường hợp đóng menu trong khi còn giữ nút làm robot tự tưới ngay. Runtime minh họa một **hàng rào ý định**, không triển khai trực tiếp bàn phím, touch hay switch access.

### 5.4. Hoàn tác tùy chọn không phải hoàn tác thế giới

Ví dụ bật trợ giúp hoàn tất, bắt đầu một lệnh mới và tưới thành công: 2 nước đã dùng, 1 điểm đã được xác nhận. Tắt trợ giúp sau đó không trả lại 2 nước và cũng không xóa 1 điểm.

Nếu có thao tác hoàn tác gameplay, nó là một tính năng riêng với bản chụp trạng thái và ranh giới riêng. Đừng dùng nút “Khôi phục mặc định” để viết lại tài nguyên hoặc bí mật đổi checkpoint.

## 6. Ví dụ hoàn chỉnh: robot tưới cây Vườn Nhỏ

### 6.1. Dữ kiện đủ để tái hiện

Thế giới ban đầu:

- Phiên chơi đơn, cảnh epoch = 1.
- Robot có 6 đơn vị nước, 0 điểm.
- Bồn bed-A, generation 1, còn hoạt động, cách robot 0,8 đơn vị ảo.
- Cấu hình: balanced, tốc độ 100%, cửa sổ 600 ms, hai trợ giúp đều tắt, gợi ý bật.
- Bắt đầu một lần tưới không trừ tài nguyên ngay.
- Thành công trừ chi phí của cấu hình hành động và cộng đúng 1 điểm.
- Hủy, hết hạn hoặc đích mất hiệu lực đều không trừ tài nguyên.
- Mỗi thời điểm chỉ có một hành động đang chờ.

Kết quả chuẩn của ca đổi tốc độ:

| Bước | Thao tác | Thời gian thực tích lũy | Thời gian mô phỏng | Kết quả |
|---|---|---:|---:|---|
| 1 | begin() | 0 ms | 0 ms | Chờ mở tại 400, đóng tại 1.000 |
| 2 | advance(200) | 200 ms | 200 ms | Chưa thể xác nhận |
| 3 | Áp dụng tốc độ 50% | 200 ms | 200 ms | Không lùi tiến trình |
| 4 | advance(200) | 400 ms | 300 ms | Chưa thể xác nhận |
| 5 | advance(200) | 600 ms | 400 ms | Cửa sổ vừa mở |
| 6 | confirm() | 600 ms | 400 ms | Còn 4 nước, 1 điểm |

Các field khác hoàn toàn không bị lựa chọn tốc độ ghi đè.

**Sản phẩm đầu ra của ca:** chương trình tự chứa ở mục 7, bảng chuyển trạng thái ở trên và kết quả in ra với matrix = 192, realMs = 600, simMs = 400, water = 4, score = 1, speedPct = 50. Tái hiện ca trên một instance mới; không cộng dồn trạng thái của các bài tập độc lập. Đạt yêu cầu khi đổi tốc độ không đổi giá nước hay lùi tiến trình, và gọi xác nhận lặp không tạo thêm điểm. Các nhánh từ chối ở mục 6.3 là một phần của sản phẩm, không phải những trường hợp được phép bỏ qua khi đưa vào adapter.

### 6.2. Vì sao chọn thiết kế này?

**Thứ nhất, thu tài nguyên lúc commit.** Mô hình một người, đồng bộ và chỉ một hành động chờ nên có thể kiểm tra lại rồi trừ nước trong cùng một đoạn không gọi observer. Không cần xây bộ reservation ở đây. Nếu có nhiều tác vụ song song cùng dùng nước, phải đặt chỗ tài nguyên hoặc có authority chung; không được lấy ví dụ này làm bằng chứng rằng mọi giao dịch đều an toàn.

**Thứ hai, không đổi mốc đã qua khi thay tốc độ.** Hành động giữ mốc theo mô phỏng. Đổi tốc độ ở ranh giới xử lý chỉ đổi tốc độ tiến tới mốc, không đổi kết quả của đoạn thời gian đã được nhận.

**Thứ ba, trợ giúp chính xác không đổi đích.** Bồn ở 1,5 đơn vị chỉ được bắt đầu khi bật 'precisionAssist'; runtime vẫn khóa id và generation của bồn đó. Nó không tự thay bằng bồn gần nhất mà người chơi chưa chọn.

**Thứ tư, tự hoàn tất vẫn kiểm tra điều kiện thật.** Nếu bồn bị thay generation trước lúc xác nhận, lệnh không được cộng điểm. Trợ giúp giảm đòi hỏi về thao tác, không bỏ qua luật nhất quán của thế giới.

**Thứ năm, trạng thái menu không trở thành nguồn điểm.** Giao diện đọc 'score' đã xác nhận; thông báo có thể bị bỏ lỡ hoặc hiện lại nhưng không được cộng điểm lần nữa. Một lần gọi 'confirm()' sau thành công trả 'no-action'.

**Thứ sáu, chính sách chia sẻ được nói ra.** Ở chế độ 'shared' minh họa, chỉ thay 'hints' được chấp nhận cục bộ. Mọi thay đổi thế giới cần authority của phiên; runtime trả lỗi rõ ràng thay vì để mỗi người chạy một tốc độ khác nhau.

### 6.3. Các nhánh cần nhìn thấy trong giao diện

- **Quá sớm:** giữ lệnh, cho biết thời điểm chưa mở; không cần mở hộp lỗi cản trở.
- **Hết hạn:** kết thúc lệnh, không tiêu nước; hướng dẫn bắt đầu lại bằng kênh phù hợp.
- **Không đủ nước:** không tạo lệnh, chỉ đường tới nguồn bổ sung nước trong trò chơi.
- **Đích đổi hoặc ra ngoài vùng:** hủy kết quả chờ, giữ tài nguyên, làm mới gợi ý thay vì xác nhận vào vật thể cũ.
- **Bản tùy chọn cũ:** giữ bản nháp và hỏi tải giá trị hiện tại; không ghi đè vô điều kiện.
- **Khác cảnh:** bỏ callback của màn hình cũ; không mở lại menu cũ trên cảnh mới.
- **Không được hỗ trợ trong phiên chung:** mô tả phạm vi trước khi người chơi dựa vào tính năng; hỗ trợ cục bộ vẫn phải đúng phạm vi đã công bố.

Sơ đồ sau thể hiện đường đi của **một** thay đổi tùy chọn, không phải toàn bộ game loop:

```mermaid
flowchart TD
    A["Người chơi sửa bản nháp"] --> B["Kiểm tra kiểu và miền giá trị"]
    B -->|Lỗi| C["Giữ bản cũ và mô tả cách sửa"]
    B -->|Hợp lệ| D["Kiểm tra epoch và revision"]
    D -->|Cũ| C
    D -->|Đúng| E["Phiên có cho đổi luật thế giới?"]
    E -->|Không| C
    E -->|Có| F{"Đổi cơ chế của lệnh chờ?"}
    F -->|Có| G["Hủy lệnh chưa commit, giữ nước và điểm"]
    F -->|Không| H["Giữ hành động và mốc mô phỏng"]
    G --> I["Áp dụng bản cấu hình bất biến"]
    H --> I
    I --> J["Hiển thị cấu hình đã áp dụng"]
    J --> K["Ý định mới sau hàng rào thả nút"]
    K --> L["Kiểm tra đích, chi phí và cửa sổ"]
    L --> M["Commit một lần hoặc giữ nguyên tài nguyên"]
```

## 7. Chương trình JavaScript tự chứa

Sao chép toàn bộ khối sau vào một chương trình Node.js rồi chạy. Khối có cả mô hình lẫn assertion. Những thay đổi trong ví dụ chỉ diễn ra trong bộ nhớ. Lớp có các thành viên dễ quan sát để học và kiểm thử; một bản tích hợp thực phải không cho mã giao diện tự ghi trực tiếp vào 'water', 'score', 'simQ' hoặc 'pending'.

Quy ước của API:

- 'configure' nhận cấu hình đầy đủ, không phải patch. Hàm tiện ích 'apply' chỉ dùng để ghép patch trên bản hiện tại trong ví dụ.
- 'setTarget' mô phỏng authority của thế giới cập nhật **cùng slot bồn cây**. Nó không cho đổi id, không cho giảm generation trong cùng cảnh. Khi tái sử dụng slot, authority phải tăng generation.
- 'begin', 'confirm' là lệnh đã được adapter chuyển từ ý định đầu vào; không phải callback xử lý phím vật lý.
- 'untilOpen' chỉ là hàm kiểm thử bước đồng hồ, không phải lịch âm thanh hay timer render.
- 'enterScene' giữ nước, điểm và sở thích theo chính sách của ca, nhưng đổi epoch, xóa lệnh và reset thời gian mô phỏng.
- Ở đây không có chủ động điều chỉnh độ khó theo telemetry, không có giảm thưởng bí mật và không có tác động bên ngoài máy.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const ok = (v, m) => { checks++; assert.ok(v, m); };
const eq = (a, b) => { checks++; assert.deepEqual(a, b); };
const copy = x => JSON.parse(JSON.stringify(x));

const COST = Object.freeze({
  abundant: 1, balanced: 2, careful: 3, scarce: 4
});
const DEFAULT = Object.freeze({
  challenge: "balanced",
  speedPct: 100,
  windowMs: 600,
  precisionAssist: false,
  completionAssist: false,
  hints: true
});
const KEYS = Object.keys(DEFAULT).sort();
const MECHANICAL = [
  "challenge", "windowMs", "precisionAssist", "completionAssist"
];
function validConfig(x) {
  if (!x || typeof x !== "object" || Array.isArray(x)) return false;
  if (Object.keys(x).sort().join(",") !== KEYS.join(",")) return false;
  return typeof x.challenge === "string" && Object.hasOwn(COST, x.challenge) &&
    [50, 75, 100].includes(x.speedPct) &&
    [600, 1200].includes(x.windowMs) &&
    ["precisionAssist", "completionAssist", "hints"]
      .every(k => typeof x[k] === "boolean");
}
function rulesOf(c) {
  return Object.freeze({
    cost: COST[c.challenge],
    windowMs: c.windowMs,
    radius: c.precisionAssist ? 2 : 1,
    automatic: c.completionAssist
  });
}
class Garden {
  constructor(mode = "solo") {
    assert.ok(["solo", "shared"].includes(mode));
    this.mode = mode;
    this.config = Object.freeze({...DEFAULT});
    this.revision = 0;
    this.epoch = 1;
    this.realMs = 0;
    this.simQ = 0; // 100 Q = 1 simulation millisecond
    this.water = 6;
    this.score = 0;
    this.serial = 0;
    this.pending = null;
    this.paused = false;
    this.armed = true;
    this.target = {id: "bed-A", generation: 1, active: true, distance: 0.8};
    this.notices = [];
  }
  note(kind) {
    this.notices.push({kind, epoch: this.epoch, simQ: this.simQ});
    if (this.notices.length > 16) this.notices.shift();
  }
  snapshot() {
    return copy({
      config: this.config, revision: this.revision, epoch: this.epoch,
      realMs: this.realMs, simQ: this.simQ, water: this.water,
      score: this.score, pending: this.pending, paused: this.paused,
      armed: this.armed, target: this.target, notices: this.notices
    });
  }
  configure(next, expectedRevision, epoch) {
    // Validate everything before any mutation, including notice mutation.
    if (!validConfig(next)) return {ok: false, reason: "invalid"};
    if (epoch !== this.epoch) return {ok: false, reason: "stale-scene"};
    if (expectedRevision !== this.revision)
      return {ok: false, reason: "conflict"};
    const changed = KEYS.filter(k => next[k] !== this.config[k]);
    if (this.mode === "shared" &&
        changed.some(k => k !== "hints"))
      return {ok: false, reason: "world-authority-required"};
    if (changed.length === 0)
      return {ok: true, reason: "unchanged", revision: this.revision};
    if (changed.some(k => MECHANICAL.includes(k))) {
      this.pending = null;
      this.armed = false;
      this.note("mechanics-changed-action-cancelled");
    }
    this.config = Object.freeze({...next});
    this.revision++;
    this.note("preferences-applied");
    return {ok: true, revision: this.revision};
  }
  release() {
    if (!this.paused) this.armed = true;
  }
  begin() {
    if (this.paused) return "paused";
    if (!this.armed) return "release-required";
    if (this.pending) return "busy";
    this.armed = false;
    const r = rulesOf(this.config);
    if (!this.target.active || this.target.distance > r.radius)
      return "unavailable";
    if (this.water < r.cost) return "insufficient-water";
    this.serial++;
    this.pending = {
      id: this.epoch + ":" + this.serial,
      epoch: this.epoch,
      targetId: this.target.id,
      generation: this.target.generation,
      rules: r,
      openQ: this.simQ + 400 * 100,
      closeQ: this.simQ + (400 + r.windowMs) * 100
    };
    this.note("action-started");
    return "started";
  }
  commit(automatic) {
    const a = this.pending;
    if (!a) return "no-action";
    if (a.epoch !== this.epoch) {
      this.pending = null; return "stale-action";
    }
    if (this.simQ < a.openQ) return "too-early";
    if (this.simQ >= a.closeQ) {
      this.pending = null; this.note("expired"); return "expired";
    }
    if (automatic !== a.rules.automatic) return "wrong-confirmation-route";
    if (!this.target.active ||
        this.target.id !== a.targetId ||
        this.target.generation !== a.generation ||
        this.target.distance > a.rules.radius ||
        this.water < a.rules.cost) {
      this.pending = null;
      this.note("commit-rejected");
      return "invalidated";
    }
    // One synchronous authority: no observer is called inside this block.
    this.water -= a.rules.cost;
    this.score++;
    this.pending = null;
    this.note(automatic ? "watered-assisted" : "watered-manual");
    return "watered";
  }
  confirm() {
    if (this.paused) return "paused";
    return this.commit(false);
  }
  advance(deltaRealMs) {
    if (!Number.isSafeInteger(deltaRealMs) ||
        deltaRealMs < 0 || deltaRealMs > 250)
      return {ok: false, reason: "invalid-or-suspended-delta"};
    if (!Number.isSafeInteger(this.realMs + deltaRealMs) ||
        !Number.isSafeInteger(this.simQ +
          deltaRealMs * this.config.speedPct))
      return {ok: false, reason: "clock-overflow"};
    this.realMs += deltaRealMs;
    if (this.paused) return {ok: true, reason: "paused"};
    this.simQ += deltaRealMs * this.config.speedPct;
    const a = this.pending;
    if (!a) return {ok: true, reason: "idle"};
    if (this.simQ >= a.closeQ) {
      this.pending = null;
      this.note("expired");
      return {ok: true, reason: "expired"};
    }
    if (a.rules.automatic && this.simQ >= a.openQ)
      return {ok: true, reason: this.commit(true)};
    return {ok: true, reason: "waiting"};
  }
  pause(value) {
    if (typeof value !== "boolean") return false;
    if (value && !this.paused) {
      this.pending = null;
      this.armed = false;
      this.note("paused-action-cancelled");
    }
    this.paused = value;
    return true;
  }
  setTarget(patch) {
    const t = {...this.target, ...patch};
    const allowed = ["active", "distance", "generation", "id"];
    if (!patch || typeof patch !== "object" || Array.isArray(patch) ||
        Object.keys(patch).some(k => !allowed.includes(k)) ||
        typeof t.id !== "string" || t.id !== this.target.id ||
        !Number.isSafeInteger(t.generation) || t.generation < this.target.generation ||
        typeof t.active !== "boolean" ||
        !Number.isFinite(t.distance) || t.distance < 0)
      return false;
    this.target = t;
    return true;
  }
  enterScene() {
    this.epoch++;
    this.simQ = 0;
    this.pending = null;
    this.paused = false;
    this.armed = false;
    this.target = {
      id: "bed-A", generation: 1, active: true, distance: 0.8
    };
    this.notices = [];
    // World time resets in a new epoch; progress and preferences survive.
  }
}
function apply(g, patch) {
  return g.configure({...g.config, ...patch}, g.revision, g.epoch);
}
function untilOpen(g) {
  const q = g.pending.openQ;
  let guard = 0;
  while (g.simQ < q && guard++ < 100) {
    ok(g.advance(20).ok);
  }
  ok(g.simQ >= q);
}
function newConfigured(patch = {}) {
  const g = new Garden();
  ok(apply(g, patch).ok);
  g.release();
  return g;
}

// A. Full independence matrix: 4*3*2*2*2*2 = 192 configurations.
let matrix = 0;
for (const challenge of Object.keys(COST))
for (const speedPct of [50, 75, 100])
for (const windowMs of [600, 1200])
for (const precisionAssist of [false, true])
for (const completionAssist of [false, true])
for (const hints of [false, true]) {
  const g = newConfigured({
    challenge, speedPct, windowMs,
    precisionAssist, completionAssist, hints
  });
  const supplied = {...g.config};
  eq(g.begin(), "started");
  eq(g.pending.rules.cost, COST[challenge]);
  eq(g.pending.rules.radius, precisionAssist ? 2 : 1);
  eq(g.pending.closeQ - g.pending.openQ, windowMs * 100);
  supplied.speedPct = 999; // Caller-owned objects cannot mutate live config.
  eq(g.config.speedPct, speedPct);
  untilOpen(g);
  if (!completionAssist) eq(g.confirm(), "watered");
  eq(g.water, 6 - COST[challenge]);
  eq(g.score, 1);
  eq(g.confirm(), "no-action");
  eq(g.score, 1);
  eq(g.pending, null);
  matrix++;
}
eq(matrix, 192);

// B. Exact half-open boundaries; early confirmation is non-destructive.
{
  const g = new Garden();
  eq(g.begin(), "started");
  eq(g.confirm(), "too-early");
  ok(g.pending !== null);
  for (let i = 0; i < 3; i++) ok(g.advance(100).ok);
  ok(g.advance(99).ok);
  eq(g.simQ, 39900);
  eq(g.confirm(), "too-early");
  ok(g.advance(1).ok);
  eq(g.confirm(), "watered");
  eq([g.water, g.score], [4, 1]);
}
{
  const g = new Garden();
  eq(g.begin(), "started");
  for (let i = 0; i < 4; i++) ok(g.advance(250).ok);
  eq(g.simQ, 100000);
  eq(g.pending, null);
  eq(g.confirm(), "no-action");
  eq([g.water, g.score], [6, 0]);
}

// C. Speed changes affect future intervals only, not progress or rules.
{
  const g = new Garden();
  eq(g.begin(), "started");
  ok(g.advance(200).ok);
  const id = g.pending.id;
  ok(apply(g, {speedPct: 50}).ok);
  eq([g.simQ, g.pending.id], [20000, id]);
  ok(g.advance(200).ok);
  eq([g.realMs, g.simQ], [400, 30000]);
  ok(g.advance(200).ok);
  eq(g.confirm(), "watered");
  eq([g.realMs, g.simQ, g.water, g.score], [600, 40000, 4, 1]);
}

// D. Mechanics changes cancel without debit; hints do not cancel.
{
  const g = new Garden();
  eq(g.begin(), "started");
  const id = g.pending.id;
  ok(apply(g, {hints: false}).ok);
  eq(g.pending.id, id);
  ok(apply(g, {completionAssist: true}).ok);
  eq(g.pending, null);
  eq([g.water, g.score], [6, 0]);
  eq(g.begin(), "release-required");
  g.release();
  eq(g.begin(), "started");
  for (let i = 0; i < 4; i++) ok(g.advance(100).ok);
  eq([g.water, g.score], [4, 1]);
  const before = [g.water, g.score];
  ok(apply(g, {...DEFAULT}).ok);
  eq([g.water, g.score], before); // Preference undo is not world undo.
}

// E. Range, live target generation, resources.
{
  const g = new Garden();
  ok(g.setTarget({distance: 1.5}));
  eq(g.begin(), "unavailable");
  ok(apply(g, {precisionAssist: true}).ok);
  g.release();
  eq(g.begin(), "started");
  untilOpen(g);
  eq(g.confirm(), "watered");
  g.release();
  eq(g.begin(), "started");
  untilOpen(g);
  ok(g.setTarget({generation: 2}));
  eq(g.confirm(), "invalidated");
  eq([g.water, g.score], [4, 1]);
}
{
  const g = newConfigured({challenge: "scarce", completionAssist: true});
  eq(g.begin(), "started");
  untilOpen(g);
  eq([g.water, g.score], [2, 1]);
  g.release();
  eq(g.begin(), "insufficient-water");
  eq(g.pending, null);
  eq(g.water, 2);
}

// F. Pause, scene boundary, stale settings transaction.
{
  const g = new Garden();
  eq(g.begin(), "started");
  ok(g.advance(100).ok);
  eq(g.pause(true), true);
  ok(g.advance(250).ok);
  eq([g.realMs, g.simQ, g.water], [350, 10000, 6]);
  eq(g.confirm(), "paused");
  g.release();
  eq(g.pause(false), true);
  eq(g.begin(), "release-required");
  g.release();
  eq(g.begin(), "started");
  const oldEpoch = g.epoch;
  const oldRevision = g.revision;
  g.enterScene();
  eq(g.configure({...g.config, hints: false}, oldRevision, oldEpoch),
    {ok: false, reason: "stale-scene"});
  eq([g.pending, g.water, g.score, g.simQ], [null, 6, 0, 0]);
  eq(g.begin(), "release-required");
}

// G. Invalid requests and revision conflicts have no observable mutation.
{
  const g = new Garden();
  const invalid = [
    {...DEFAULT, speedPct: 0}, {...DEFAULT, speedPct: NaN},
    {...DEFAULT, speedPct: "50"}, {...DEFAULT, windowMs: -1},
    {...DEFAULT, precisionAssist: 1}, {...DEFAULT, challenge: "secret"},
    {...DEFAULT, extra: true}, {...DEFAULT, challenge: ["balanced"]}, null, []
  ];
  for (const c of invalid) {
    const before = g.snapshot();
    eq(g.configure(c, g.revision, g.epoch),
      {ok: false, reason: "invalid"});
    eq(g.snapshot(), before);
  }
  const before = g.snapshot();
  eq(g.configure({...DEFAULT, hints: false}, 99, g.epoch),
    {ok: false, reason: "conflict"});
  eq(g.snapshot(), before);
  for (const d of [-1, 1.5, 251, NaN, Infinity]) {
    const s = g.snapshot();
    eq(g.advance(d), {ok: false, reason: "invalid-or-suspended-delta"});
    eq(g.snapshot(), s);
  }
  const s = g.snapshot();
  eq(g.setTarget({distance: -1}), false);
  eq(g.snapshot(), s);
  const publicCopy = g.snapshot();
  publicCopy.config.speedPct = 0;
  publicCopy.target.distance = 999;
  eq(g.config.speedPct, 100);
  eq(g.target.distance, 0.8);
}
{
  const g = new Garden("shared");
  const before = g.snapshot();
  eq(apply(g, {speedPct: 50}),
    {ok: false, reason: "world-authority-required"});
  eq(g.snapshot(), before);
  ok(apply(g, {hints: false}).ok);
  eq(g.config.speedPct, 100);
}

// H. 50% and 75% carry exact Q instead of accumulating float rounding.
for (const speedPct of [50, 75, 100]) {
  const a = newConfigured({speedPct});
  const b = newConfigured({speedPct});
  for (let i = 0; i < 2000; i++) {
    ok(a.advance(1).ok);
    eq(a.simQ, (i + 1) * speedPct);
  }
  for (let i = 0; i < 8; i++) ok(b.advance(250).ok);
  eq([a.realMs, a.simQ], [b.realMs, b.simQ]);
}

// I. Bounded notices and unchanged request are explicit, no hidden adaptive AI.
{
  const g = new Garden();
  for (let i = 0; i < 200; i++) {
    ok(apply(g, {hints: !g.config.hints}).ok);
    ok(g.notices.length <= 16);
  }
  const before = g.snapshot();
  eq(g.configure({...g.config}, g.revision, g.epoch),
    {ok: true, reason: "unchanged", revision: g.revision});
  eq(g.snapshot(), before);
}

const demo = new Garden();
demo.begin();
demo.advance(200);
apply(demo, {speedPct: 50});
demo.advance(200);
demo.advance(200);
demo.confirm();
console.log(JSON.stringify({
  matrix,
  demo: {
    realMs: demo.realMs, simMs: demo.simQ / 100,
    water: demo.water, score: demo.score,
    speedPct: demo.config.speedPct
  },
  checks
}, null, 2));

```

Kết quả in ra của phiên bản trên:

```json
{
  "matrix": 192,
  "demo": {
    "realMs": 600,
    "simMs": 400,
    "water": 4,
    "score": 1,
    "speedPct": 50
  },
  "checks": 20579
}
```

Số assertion lớn chủ yếu đến từ bước đồng hồ nhỏ và vòng tổ hợp cấu hình; **không** phải 20.579 người chơi hoặc phép đo thiết bị. Số lần kiểm tra cũng không thay thế việc nhìn vào chất lượng các điều kiện. Một chương trình có thể lặp một assertion sai giả định rất nhiều lần.

### 7.1. Các quyết định đáng đọc trong mã

**Thứ tự lỗi được xác định.** Kiểu dữ liệu được kiểm tra trước epoch và revision. Một cấu hình vừa sai kiểu vừa đến từ cảnh cũ trả 'invalid'. Nếu bạn thay thứ tự, cập nhật cả giao diện lẫn kiểm thử; không để thông báo lỗi phụ thuộc vào một nhánh thực thi tình cờ.

**Cấu hình hành động được chụp lúc bắt đầu.** Các giá trị cost, radius, window và đường xác nhận không được đọc tùy tiện từ menu trong mỗi khung. Đổi một trường cơ chế hủy lệnh, nên không có trạng thái “giá cũ nhưng bán kính mới”. Đổi tốc độ hoặc gợi ý không làm snapshot hành động mất giá trị.

**Thành công chỉ có một nơi ghi.** 'commit' kiểm tra lại điều kiện rồi thay nước, điểm và pending trong cùng đoạn đồng bộ. Không phát sự kiện ra callback bên ngoài trước khi hoàn tất. Nếu listener hiển thị lỗi, thế giới vẫn không được lặp lại giao dịch. Hệ thống sự kiện thực tế cần cơ chế cách ly listener; ví dụ này chỉ lưu một thông báo trong bộ nhớ.

**Đường manual và automatic không bị trộn.** Gọi 'confirm' cho một hành động đã chọn xác nhận tự động trả 'wrong-confirmation-route' nếu đang ở thời gian hợp lệ. Nó không mở một con đường thứ hai để ghi điểm. Điều này giúp định nghĩa và kiểm tra đúng phần được trợ giúp, thay vì coi mọi callback đến là lời xác nhận.

**Không xác nhận ngược thời gian.** 'advance' kiểm tra hết hạn trước tự hoàn tất. Nếu một adapter thực tế để một mẫu nhảy qua toàn bộ cửa sổ, runtime không bịa rằng đích từng hợp lệ ở mốc mở. Với miền delta và độ dài cửa sổ hiện tại, cập nhật đều đặn sẽ không nhảy qua cả cửa sổ; quy tắc này vẫn cần nói ra để tránh sửa thành bộ máy khôi phục lịch sử giả khi mở rộng mã.

**Mốc cảnh và generation có chức năng khác nhau.** Epoch phân biệt vòng đời của cảnh. Generation phân biệt các lần sử dụng cùng slot bồn cây trong cảnh. Chỉ so id 'bed-A' là không đủ. Việc quản lý generation nằm ở authority của thế giới, không ở văn bản đang hiển thị trên nút tương tác.

**Nhật ký có giới hạn.** Chỉ 16 thông báo gần nhất được giữ. Chúng phục vụ quan sát và không phải nguồn truth cho điểm, hệ thống lưu hay replay hoàn chỉnh. Đọc hết 16 thông báo không có nghĩa đã đọc hết lịch sử phiên chơi.

### 7.2. Những gì chương trình cố ý không làm

- Không có vật lý hoặc tính khoảng cách từ transform; 'distance' là dữ kiện do authority mô phỏng cung cấp.
- Không có phát hiện input thiết bị, repeat của hệ điều hành, focus hoặc thiết bị hỗ trợ thực tế.
- Không có font, bố cục, đọc màn hình, âm thanh, rung hoặc hoạt ảnh đã được render.
- Không có tự nạp nước; kiểm thử dùng nhiều instance mới để các ca độc lập.
- Không có mạng, máy chủ xác thực, cơ chế chống gian lận hoặc giao dịch phân tán.
- Không có lưu đĩa, khôi phục sau crash hoặc đồng bộ profile giữa thiết bị.
- Không có đo khả năng của con người, suy luận tình trạng sức khỏe hoặc chứng nhận tiếp cận.
- Không có cam kết rằng mọi tổ hợp tùy chọn sẽ phù hợp với mọi người chơi.

Các giới hạn này không làm mô hình vô ích. Chúng xác định đúng điều nó chứng minh: một số bất biến của trạng thái và thời gian trong một miền đầu vào được công bố.

## 8. Đưa chính sách vào engine mà không nhân thời gian hai lần

### 8.1. Chọn đúng một chủ sở hữu của tốc độ

Có hai hướng tích hợp cơ bản:

**Hướng A: engine sở hữu tốc độ thế giới.** Gameplay nhận delta đã scale từ engine; mã nghiệp vụ không nhân thêm 'speedPct'. UI và dịch vụ ngoài mô phỏng chọn nguồn delta phù hợp riêng.

**Hướng B: game sở hữu đồng hồ mô phỏng.** Adapter nhận delta không scale và xây đồng hồ của mình như 'simQ'. Chỉ các hệ thống đã thống nhất dùng đồng hồ này mới được coi là đã đổi tốc độ. Không thể chỉ làm chậm một counter rồi tuyên bố vật lý, animation và timer đều đã được xử lý.

Sai lầm là kết hợp nửa A nửa B: engine scale 0,5 và mã tưới tiếp tục nhân 0,5, khiến hành động chạy ở 0,25 tốc độ mà giao diện vẫn nói 0,5. Chiều ngược lại cũng có thể xảy ra: chuyển động chậm nhưng deadline vẫn theo đồng hồ thực, nên thời gian để hoàn thành nhiệm vụ ít đi tương đối.

Lập bảng phụ thuộc trước khi viết adapter:

| Hệ thống | Miền thời gian của thiết kế nhà kính | Khi tốc độ 50% | Khi tạm dừng |
|---|---|---|---|
| Mốc mở/đóng tưới | Mô phỏng | Đi chậm tương ứng | Đứng yên, lệnh chờ bị hủy theo chính sách |
| Chi phí nước | Không phải đồng hồ | Không đổi | Không trừ |
| Menu chọn tùy chọn | Giao diện, không scale gameplay | Vẫn phản hồi bình thường | Vẫn thao tác được |
| Hướng dẫn cần người đọc | Giao diện; có tiến tiếp thủ công | Không ép đọc chậm theo tốc độ thế giới | Vẫn có cách đọc/đóng |
| Hoạt ảnh gameplay | Đồng bộ với trạng thái hành động | Không chạy trước commit | Dừng hoặc chuyển tư thế tạm dừng phù hợp |
| Nhạc/lời thoại | Chính sách âm thanh riêng | Không tự suy rằng pitch phải giảm | Theo cài đặt/thiết kế đã công bố |
| Request lưu sở thích | I/O, không phải mô phỏng | Không chờ 2 lần lâu mới ghi | Vẫn có thể hoàn tất |
| Timeout phiên chung | Authority của phiên | Không bị client kéo dài | Theo giao thức của phiên |

Đối với cửa sổ input thật, còn có độ trễ từ thiết bị tới xử lý và từ xử lý tới trình bày. Chậm mô phỏng không bảo đảm rằng người chơi đã nhìn thấy tín hiệu đủ lâu. Muốn đánh giá điều đó cần timestamp đúng chỗ và thử trên thiết bị đích.

### 8.2. Godot: time scale không bao gồm mọi thứ

Tài liệu 'Engine.time_scale' của Godot mô tả hệ số của thời gian trong game, tác động lên mô phỏng dùng delta; âm thanh có điều khiển tốc độ riêng. Tài liệu cũng nói rằng thay hệ số không tự đổi 'physics_ticks_per_second'. Vì vậy, kiểm tra timer, physics, process mode và audio trên đúng bản engine trước khi chọn cách triển khai. Không sao chép phép tính Q của bài vào delta đã scale. [Godot Engine: time_scale](https://docs.godotengine.org/en/stable/classes/class_engine.html#class-engine-property-time-scale)

Một kế hoạch tích hợp có thể là:

1. Gắn gameplay vào một dịch vụ chính sách duy nhất.
2. Khi cấu hình được chấp nhận, áp dụng ở ranh giới cập nhật đã định.
3. Gắn action animation vào thời gian gameplay, nhưng menu dùng xử lý phù hợp khi pause.
4. Hủy input chờ khi chuyển ngữ cảnh; không để tín hiệu cũ từ UI sang gameplay.
5. Đo và so trạng thái trước/sau khi đổi tốc độ ở giữa hành động.
6. Chạy cùng ca ở vài tốc độ render và vài loại input, không chỉ trên một cửa sổ editor.

Các bước này là kế hoạch phải thực hiện trong dự án, không phải báo cáo rằng bài đã chạy Godot.

### 8.3. Unity: fixed-step cần một quyết định riêng

Tài liệu Unity 6000.0 cho biết 'Time.timeScale' ảnh hưởng cách thời gian trôi và tần suất gọi 'FixedUpdate' theo khung; chọn có điều chỉnh 'fixedDeltaTime' cùng hệ số hay không là quyết định riêng của game. Khi bằng 0, các callback fixed và một số coroutine chờ scaled time không chạy. Điều đó đủ để thấy vì sao menu không được phụ thuộc vào tiến triển của mô phỏng đã dừng. [Unity Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale)

Không đổi fixed timestep nhiều lần bằng cách lấy giá trị hiện tại nhân tiếp với hệ số mới. Nếu thiết kế yêu cầu suy nó từ một giá trị gốc, giữ giá trị gốc riêng và tính từ cấu hình đã chấp nhận. Sau đó thử lại va chạm, chuyển động nhanh và nhịp input. Đây không phải lời khuyên rằng mọi game đều nên giữ cùng số callback mỗi giây thực.

## 9. Giao diện lựa chọn, lưu sở thích và phiên chơi chung

### 9.1. Trình bày phạm vi trước khi người chơi dùng

Một mục tùy chọn nên cho biết:

- **Tên:** “Tự xác nhận tưới”.
- **Điều nó làm:** “Sau khi bạn bắt đầu, trò chơi xác nhận tưới khi cửa sổ hợp lệ mở”.
- **Điều nó không làm:** “Không tự chọn bồn cây; vẫn dùng nước như cấu hình hiện tại”.
- **Phạm vi:** “Áp dụng cho chơi đơn trong bản nguyên mẫu này”.
- **Hệ quả khi đổi giữa chừng:** “Lệnh đang chờ sẽ hủy và không mất nước”.
- **Trạng thái thật:** tắt, bật, đang áp dụng, bị từ chối, hoặc đã áp dụng nhưng chưa lưu.

Không để người chơi khám phá một giới hạn bằng cách mất tiến trình. Nếu tùy chọn không dùng được ở chế độ hiện tại, cho biết lý do và một đường lựa chọn hợp lệ khác. Một nút xám không có lời giải thích chưa đủ.

Các chế độ hỗ trợ cũng cần đường quay lại dễ tìm. Đừng yêu cầu làm một thao tác khó hơn thao tác đang muốn hỗ trợ chỉ để mở bảng trợ giúp.

### 9.2. “Khôi phục mặc định” phải có phạm vi hẹp

Khôi phục mặc định của màn hình này chỉ đặt sáu field của profile về giá trị cơ sở. Không chạm:

- Tiến trình khu vườn.
- Điểm đã xác nhận.
- Cấu hình caption, cỡ chữ hay điều khiển ở màn hình khác.
- Bản lưu thế giới.
- Quyền được dùng lại tùy chọn ở lần sau.

Một sản phẩm thực có thể có nút khôi phục toàn bộ cài đặt, nhưng phải gọi đúng tên, giải thích phạm vi và cho hủy. Với các thay đổi có thể làm giao diện khó dùng, cần có cơ chế phục hồi không dựa vào chính điều khiển vừa bị làm mất khả năng sử dụng.

### 9.3. Lưu đủ dữ liệu, không lưu suy đoán về con người

Một profile có thể lưu mã lựa chọn, schema version và số sửa của kho lưu. Không cần lưu một nhãn như “người chơi phản xạ kém”. Nếu đo một lỗi thời gian để cải thiện thiết kế, đó là sự kiện sử dụng trong ngữ cảnh cụ thể, không là thuộc tính cố định của người đó.

Khi tải profile:

1. Xác nhận phiên bản schema.
2. Kiểm tra giá trị enum và kiểu.
3. Di trú có chủ ý nếu biết phiên bản cũ.
4. Nếu không thể hiểu dữ liệu, không tự ghi đè bản cũ bằng mặc định ngay.
5. Cho người chơi thấy cấu hình runtime thực đang dùng.
6. Tách lỗi lưu khỏi lỗi áp dụng.

Nếu cần gợi ý thay đổi, dùng lời mời có thể bỏ qua: “Bạn có muốn mở rộng thời gian xác nhận không?”. Đừng tự bật trợ giúp, tự giảm thử thách hoặc hạ phần thưởng chỉ vì đếm được vài lần không thành công. Nếu làm adaptive difficulty như tính năng thiết kế, phải công bố phạm vi và lựa chọn tham gia, đồng thời kiểm thử khả năng thoát khỏi thích nghi.

### 9.4. Vì sao shared không chỉ là solo nhân đôi?

Một thế giới dùng chung không thể đồng thời tiến 50% trên máy A và 100% trên máy B mà vẫn coi cùng một deadline là sự thật chung. Một thiết kế nhiều người có thể:

- Cho chủ phiên thương lượng tốc độ chung trước hoặc tại ranh giới phù hợp.
- Giữ tốc độ thế giới chung nhưng mở các hỗ trợ đầu vào/trình bày cục bộ không phá hợp đồng.
- Có playlist hay quy tắc đồng thuận riêng.
- Dùng server xác nhận cấu hình thế giới và báo rõ khi client chỉ đang hiển thị bản nháp.

Ví dụ chỉ chọn cách từ chối thay đổi thế giới cục bộ trong mode 'shared'. Nó **không** triển khai thương lượng, bảo mật, chống giả mạo hay cân bằng thi đấu. Người học không nên biến nhánh trả lỗi thành tuyên bố “đã hỗ trợ accessibility multiplayer”.

## 10. Kiểm thử theo bất biến và theo trải nghiệm

### 10.1. Ma trận cấu hình không chỉ gồm preset mặc định

Chương trình thử toàn bộ:

4 mức tài nguyên × 3 tốc độ × 2 cửa sổ × 2 mức chính xác × 2 kiểu hoàn tất × 2 trạng thái gợi ý = **192 cấu hình**.

Trong mỗi cấu hình, nó xác nhận chi phí, bán kính, độ dài cửa sổ, trạng thái cuối, việc không ghi điểm hai lần và tách đối tượng người gửi khỏi cấu hình runtime. Ma trận này phát hiện việc một lựa chọn vô tình ghi đè lựa chọn khác.

Ma trận không thử mọi lịch thao tác theo thời gian. Do đó còn có các ca riêng:

- Đổi tốc độ đúng giữa đoạn chờ.
- Bật trợ giúp sau khi một lệnh manual đã bắt đầu.
- Xác nhận ở đúng biên mở hoặc đóng.
- Bồn đổi generation trước commit.
- Tạm dừng khi input còn giữ.
- Cảnh đổi trong lúc màn hình cũ còn giữ bản nháp.
- Cấu hình sai kiểu, có field lạ hoặc sai revision.
- Delta quá dài hoặc không hợp lệ.
- Nhật ký đầy và yêu cầu lặp lại không thay đổi gì.

### 10.2. Một tập bất biến nên luôn giữ

- Nước không âm và chỉ giảm ở commit thành công.
- Mỗi hành động hoàn tất cộng tối đa một điểm.
- Hết hạn, hủy hoặc từ chối không tiêu nước.
- Hints không thay chi phí, thời gian hay đích.
- Đổi tốc độ không lùi hoặc nhân lại thời gian đã xử lý.
- Đổi cơ chế không xác nhận một hành động cũ theo ý định mới.
- Request cấu hình bị từ chối không có mutation quan sát được.
- Màn hình của epoch cũ không sửa cảnh mới.
- Trở về mặc định không xóa điểm đã xác nhận.
- Bộ thông báo không tăng không giới hạn.

Trong mã nguồn thật, thêm việc kiểm tra khi giới hạn số nguyên/counter sắp đạt ngưỡng và khi authority khởi động lại. Các counter của ví dụ đủ cho ca hữu hạn đang thử, không là định dạng định danh vĩnh viễn hay giao thức qua mạng.

### 10.3. Những phép thử phải làm trong bản chơi

Bắt đầu bằng những nhiệm vụ có thể quan sát, không bằng câu hỏi chung chung “Có dễ chơi hơn không?”:

1. Mở tùy chọn từ đầu game mà không cần hoàn thành một thử thách trước.
2. Tìm điều khiển đúng cho việc tăng thời gian, không vô tình đổi độ khó tài nguyên.
3. Bật trợ giúp, đọc được nó sẽ làm gì và bắt đầu một lần tưới có chủ ý.
4. Tắt lại trợ giúp và xác nhận rằng thao tác cũ không tiếp tục tự chạy.
5. Chuyển tốc độ giữa chừng và nhận biết được cửa sổ còn lại.
6. Hủy thay đổi, thoát menu và không kích hoạt nhầm lệnh gameplay.
7. Đổi cài đặt trong lúc thiết bị đầu vào thay hoặc ứng dụng mất focus.
8. Tải lại sau lỗi lưu và phân biệt được cấu hình đang chạy với cấu hình đã lưu.

Nếu mời người chơi thử, thống nhất nhiệm vụ, dữ liệu được ghi và quyền dừng. Không cần yêu cầu họ cung cấp tình trạng sức khỏe để thử một điều khiển. Không đưa ra một hỗ trợ rồi bất ngờ tắt để đo họ “phụ thuộc” tới đâu. Các phản hồi định tính về cảm giác kiểm soát có giá trị riêng; một con số thành công không giải thích hết nguyên nhân.

Bài này chưa thực hiện các thử nghiệm đó. Chạy được Node chỉ cho phép báo những điều chương trình số học đã xác nhận.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa trong thiết kế này |
|---|---|---|
| Tốc độ hiển thị 50% nhưng tưới chậm gấp bốn | Engine và mã nghiệp vụ cùng scale delta | Chọn một chủ sở hữu và ghi miền của delta tại adapter |
| Giảm tốc làm menu khó đóng | Menu dùng timer hoặc update đã scale | Tách luồng UI và đường thoát khỏi thời gian mô phỏng |
| Đổi mức tài nguyên cũng tắt trợ giúp | Preset ghi cả object mặc định lên mọi field | Công bố field preset sở hữu; giữ hoặc hỏi trước khi ghi đè tùy chỉnh |
| Bật tự hoàn tất làm lệnh cũ tự tiêu nước | Callback đọc cấu hình mới giữa lệnh | Hủy lệnh chưa commit, không trừ nước, chờ ý định mới |
| Thu nhỏ cửa sổ làm người chơi bị hết hạn ngay | Deadline mới áp lên hành động cũ | Chọn giữ luật cũ hoặc hủy an toàn; không trộn chính sách |
| Đổi tốc độ khiến progress nhảy lùi | Tính lại tổng thời gian bằng tốc độ cuối | Tích lũy từng đoạn, chỉ scale các đoạn tương lai |
| Bấm lại xác nhận cộng thêm điểm | UI tự cộng hoặc pending chưa kết thúc | Ghi ở một commit đồng bộ, sau đó pending phải rỗng |
| Tưới vào bồn mới mang cùng id | Chỉ so tên hoặc id, bỏ generation | Khóa epoch/id/generation và kiểm tra lại tại commit |
| Tắt trợ giúp xóa điểm đã có | Nhầm khôi phục cấu hình với khôi phục thế giới | Giữ hai loại hoàn tác tách biệt |
| Sau đóng menu robot tưới ngay | Nút đang giữ bị coi như một ý định mới | Hàng rào thả nút trước khi nhận begin mới |
| Profile lỗi nhưng vẫn đổi một vài field | Áp từng slider trước khi validate toàn bộ | Validate bản đầy đủ rồi commit một lần |
| Request cũ ghi đè lựa chọn mới | Không có revision hoặc bỏ qua xung đột | Trả conflict, tải bản hiện tại, cho người dùng quyết định ghép |
| Client solo chạy được nhưng shared lệch timer | Dùng tốc độ cục bộ cho truth chung | Authority thế giới hoặc từ chối rõ ràng trước khi áp dụng |
| Treo tab rồi tự hoàn tất hàng loạt | Nuốt delta lớn, dựng mẫu input giả | Pause/resync hoặc fixed-step có chính sách backlog rõ |
| Có nhãn “dễ tiếp cận” nhưng người dùng không mở được menu | Chỉ kiểm thử các field nội bộ | Thử luồng đầu vào, focus, đọc và phục hồi trên build đích |
| Chạy nhiều assertion nên tuyên bố “ai cũng chơi được” | Nhầm bằng chứng logic với bằng chứng trải nghiệm | Báo riêng ca máy đã thử, ca engine/device và ca người chơi |

Một báo cáo sửa lỗi tốt ghi được cấu hình đầu, thứ tự lệnh, miền thời gian, trạng thái cuối mong đợi và trạng thái thực. “Assist mode hỏng” chưa đủ để người khác tái hiện.

## Bài thực hành

Các bài dưới đây độc lập. Mỗi bài bắt đầu bằng instance mới, trừ khi đề mô tả chuỗi cụ thể. Có thể dùng lớp Garden ở mục 7, nhưng không sửa thẳng các thành viên nội bộ để làm test đi qua. Các lần tiến thời gian phải chia thành delta nguyên không quá 250 ms.

### Bài 1 — Tài nguyên và tốc độ là hai lựa chọn khác nhau

Dùng chế độ solo. Áp dụng 'abundant', tốc độ 75%, cửa sổ 1.200 ms, precisionAssist bật, completionAssist tắt, hints bật. Thả hàng rào rồi đặt bồn cách 1,5 đơn vị và bắt đầu.

1. Sau hai lần advance(200), thời gian mô phỏng bằng bao nhiêu? confirm trả gì?
2. Tiến thêm advance(200), rồi confirm. Nước và điểm bằng bao nhiêu?
3. Áp dụng toàn bộ DEFAULT. Nước và điểm có đổi không? Lệnh begin ngay sau đó có được nhận không?
4. Viết ít nhất sáu assertion xác nhận những kết quả này và việc đổi tốc độ không làm giá nước thành 2.

### Bài 2 — Biên cửa sổ tại tốc độ chậm

Mỗi dòng trong bảng dùng một instance mới. Cấu hình 'balanced', tốc độ 50%, windowMs = 1200, hai trợ giúp tắt. Begin ở simQ = 0.

Tính miền xác nhận theo thời gian thực khi liên tục cập nhật bình thường. Xác định kết quả và nước/điểm nếu lần confirm đầu tiên đến tại:

- 799 ms thực.
- 800 ms thực.
- 3.199 ms thực.
- 3.200 ms thực.

Viết helper tiến tới mốc bằng các delta tối đa 250 ms. Đừng xác nhận ở mốc trước rồi tiếp tục dùng chính instance đó cho mốc sau, vì thành công trước đó đã kết thúc hành động.

### Bài 3 — Hai màn hình có bản nháp khác revision

Instance solo ở DEFAULT, revision 0, begin đã tạo lệnh.

- Màn A giữ bản nháp revision 0, định bật completionAssist.
- Màn B áp dụng hints = false với expectedRevision = 0 và đúng epoch.
- Màn A gửi bản nháp cũ với expectedRevision = 0.
- Sau khi nhận xung đột, A đọc lại cấu hình runtime, giữ hints = false và gửi cấu hình có completionAssist = true với revision hiện tại.
- Người chơi thả nút, bắt đầu một lệnh mới và tiến bốn lần 100 ms.

Yêu cầu: liệt kê revision, pending, nước và điểm sau mỗi lần áp dụng; xác định điều gì phải được hiển thị cho người dùng; sau thành công, tắt completionAssist và kiểm tra điểm không bị xóa.

### Bài 4 — Trợ giúp chính xác không cho phép dùng đích cũ

Solo DEFAULT, bật precisionAssist trước khi bắt đầu; bồn cách 1,5 đơn vị, id bed-A, generation 1. Thả hàng rào, begin, tiến tới đúng 400 ms mô phỏng.

Authority cập nhật generation thành 2 trước confirm.

1. confirm trả gì? Nước/điểm có đổi không?
2. setTarget({generation: 1}) có được nhận không? Vì sao?
3. Thả nút, begin một lệnh mới ở generation 2, rồi gọi enterScene trước khi mở cửa sổ.
4. Dùng epoch cũ và revision hiện tại gửi một cấu hình hợp lệ đổi hints. Dự đoán lỗi và kiểm tra cả snapshot trước/sau.
5. Lệnh từ cảnh mới cần điều kiện đầu vào nào trước khi bắt đầu?

### Bài 5 — Pause, đoạn thời gian bị từ chối và thay tốc độ

Solo DEFAULT:

1. begin; advance(200).
2. pause(true); advance(250); confirm; release trong khi vẫn pause.
3. pause(false); thử begin.
4. Gọi advance(251). Xác nhận không có đồng hồ nào đổi.
5. release; begin lệnh mới.
6. advance(200); áp dụng speedPct = 50.
7. advance(250); advance(150); confirm.

Tính thời gian thực, thời gian mô phỏng, nước, điểm cuối. Giải thích vì sao không được coi quãng pause là tiến triển hành động, và vì sao release khi pause chưa gỡ hàng rào cho begin sau resume.

### Bài 6 — Từ chối atomically ở phiên chung

Instance 'shared' ở DEFAULT, begin đã tạo lệnh. Thử gửi một cấu hình đầy đủ vừa đổi speedPct = 50 vừa đổi hints = false, đúng revision và epoch.

- Yêu cầu đầu phải trả gì? Gợi ý có bị tắt một nửa không?
- Sau đó chỉ đổi hints = false. Revision và pending phải ra sao?
- Tiến tới 400 ms mô phỏng rồi confirm. Dự đoán nước/điểm.
- Viết một mô tả giao diện ngắn cho trường hợp tốc độ chưa được phép đổi cục bộ.
- Đề xuất sáu assertion, trong đó có snapshot bằng nhau sau lần từ chối, cùng id hành động sau đổi hints và không có điểm thưởng do mở menu.

Không triển khai mạng hoặc chống gian lận trong bài tập. Mục tiêu là nói đúng điều mô hình hiện có làm được và chưa làm được.

<details>
<summary>Tự đối chiếu bài tập sau khi làm</summary>

**Bài 1**

400 ms thực × 0,75 = 300 ms mô phỏng; confirm trả 'too-early' và giữ pending. Sau 200 ms thực nữa, tổng là 450 ms mô phỏng, nằm trong cửa sổ [400,1600), confirm trả 'watered'. Còn 5 nước và 1 điểm vì abundant có giá 1, không phụ thuộc tốc độ.

Áp DEFAULT thay field cơ chế nên pending rỗng và armed false; nước/điểm vẫn 5/1. Begin ngay trả 'release-required'. Sau release mới có thể bắt đầu bằng giá balanced = 2 nếu các điều kiện khác hợp lệ.

Các assertion nên gồm simQ = 30000, too-early, simQ = 45000, water = 5, score = 1, cấu hình tốc độ sau reset = 100, nước/điểm giữ nguyên sau reset và hàng rào còn hiệu lực.

**Bài 2**

Thời điểm mở 400/0,5 = 800 ms thực; đóng 1600/0,5 = 3.200 ms thực. Miền [800,3200) là nửa mở.

| Thời gian thực | Thời gian mô phỏng | Kết quả confirm | Nước | Điểm |
|---|---:|---|---:|---:|
| 799 ms | 399,5 ms | too-early, còn pending | 6 | 0 |
| 800 ms | 400 ms | watered | 4 | 1 |
| 3.199 ms | 1.599,5 ms | watered | 4 | 1 |
| 3.200 ms | 1.600 ms | no-action sau advance đã làm hết hạn | 6 | 0 |

Dòng cuối trả 'no-action', không phải 'expired', vì advance ở mốc đóng đã xóa pending và ghi expired vào notice. Nếu gọi hàm commit nội bộ trực tiếp sau tự thay simQ thì đó không còn là đường API được đề yêu cầu.

**Bài 3**

Sau B: revision 1, hints false, pending cũ giữ nguyên, nước 6 điểm 0. A gửi revision 0 trả conflict, toàn snapshot không đổi; đặc biệt không tự hủy pending trong nhánh bị từ chối.

A đọc lại, đổi completionAssist và gửi revision 1: nhận thành công revision 2, hủy pending, armed false, vẫn 6/0. UI nói cấu hình đã áp dụng và hành động chờ đã hủy không mất nước. Không được chỉ hiển thị “đã bật” khi request còn bị conflict.

Sau release, begin mới và bốn bước 100 ms, auto commit ở 400 ms mô phỏng: nước 4, điểm 1. Tắt completionAssist bằng revision 2 nhận revision 3, giữ 4/1; không có một thế giới được hoàn tác ngầm.

**Bài 4**

Confirm trả invalidated, pending rỗng, nước 6 điểm 0. Trợ giúp chỉ mở rộng vùng khoảng cách, không coi generation cũ là generation mới.

setTarget generation 1 bị từ chối vì giảm generation trong cùng slot/cảnh. Sau release, begin mới khóa generation 2. enterScene tăng epoch, reset simQ = 0, xóa lệnh và armed false; cấu hình, nước và điểm được giữ theo chính sách mô hình.

Gửi cấu hình với epoch cũ trả stale-scene, snapshot không đổi. Revision đúng cũng không thay được kiểm tra epoch. Cần release ở cảnh mới trước begin; callback hoặc nút cũ không được tự gỡ hàng rào.

**Bài 5**

Sau bước 1: real 200, sim 200. Quãng pause thêm 250 vào real nên real 450, sim vẫn 200; lệnh cũ đã hủy, nước 6 điểm 0. Confirm trả paused. Release trong pause không gỡ armed. Resume rồi begin trả release-required.

Delta 251 bị từ chối, real vẫn 450 và sim vẫn 200. Sau release, lệnh mới bắt đầu tại sim 200, nên mốc mở là sim 600.

advance(200) tạo sim 400, real 650. Đổi tốc độ giữ mốc và tiến trình. advance(250) ở 50% tạo thêm 125 ms mô phỏng: sim 525, real 900. advance(150) tạo thêm 75: sim 600, real 1050. Confirm thành công: còn 4 nước và 1 điểm.

Không được lấy real 1050 nhân một tốc độ cuối để tính sim; có cả đoạn tốc độ cũ và đoạn pause.

**Bài 6**

Request đổi tốc độ và hints trả world-authority-required. Snapshot giữ nguyên hoàn toàn: hints vẫn true, revision 0 và pending cũ vẫn tồn tại. Đây là kiểm tra atomicity, không phải chỉ so speedPct.

Request chỉ đổi hints nhận revision 1, hints false; id pending không đổi và luật giá vẫn 2. Ở 400 ms mô phỏng, confirm thành công với nước 4/điểm 1.

Mô tả có thể là: “Tốc độ thế giới dùng quy tắc chung của phiên. Tùy chọn gợi ý chỉ thay trên máy bạn. Hãy chọn phiên chơi đơn để dùng tốc độ cá nhân trong bản nguyên mẫu này.” Không nói rằng chủ phiên có thể đổi nếu tính năng đó chưa được triển khai.

Sáu điều kiện tối thiểu: rejected reason đúng, snapshot giữ nguyên, hints-only thành công revision 1, id pending giữ nguyên, kết quả 4/1, confirm lặp trả no-action và không đổi điểm. Nếu thêm assertion điểm trước commit = 0, càng dễ phát hiện UI tự ghi điểm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người chơi muốn tốc độ chậm hơn nhưng vẫn có thể muốn chi phí tài nguyên cao?
2. Tại sao lấy tổng thời gian thực nhân tốc độ hiện tại làm sai hành động đã bắt đầu trước khi đổi tốc độ?
3. Một request cấu hình bị conflict có nên hủy hành động đang chờ trước khi báo lỗi không?
4. Vì sao tự hoàn tất vẫn phải kiểm tra id, generation, khoảng cách và tài nguyên ở commit?
5. “Trở về mặc định” và “hoàn tác hành động gameplay” khác nhau ở nguồn dữ liệu nào?
6. Ở mô hình này, thông báo expired trong nhật ký và kết quả no-action từ confirm có thể cùng đúng không?
7. Tại sao một tùy chọn cục bộ hợp lệ trong solo chưa chắc có cùng ý nghĩa trong shared?
8. 192 cấu hình và 20.579 assertion đã đủ để tuyên bố người dùng thật mở menu, đọc được và thao tác thuận tiện chưa?

<details>
<summary>Gợi ý trả lời</summary>

1. Thời gian vận động và lựa chọn tài nguyên là hai đòi hỏi độc lập. Gộp chúng lấy mất quyền chọn mức thử thách mà người chơi muốn giữ.
2. Tốc độ cuối chỉ áp dụng các đoạn tương lai. Tích lũy theo từng đoạn mới giữ nguyên lịch sử thời gian đã xử lý.
3. Không. Kiểm tra phải hoàn tất trước mọi mutation. Nếu bị từ chối, pending, config, revision và cả nhật ký phải giữ nguyên theo hợp đồng ví dụ.
4. Trợ giúp thay một đòi hỏi input, không cấp quyền xác nhận vào đích cũ hay tiêu tài nguyên không tồn tại. Điều kiện khi bắt đầu không bảo đảm còn đúng khi kết thúc.
5. Sở thích thuộc profile/runtime config; hành động đã xác nhận thuộc trạng thái thế giới và lịch sử giao dịch. Đổi cái đầu không tự viết lại cái sau.
6. Có. Advance đến biên đóng đã kết thúc pending và ghi expired. Confirm đến sau không còn hành động để xử lý nên trả no-action; đó là hai quan sát ở hai bước khác nhau.
7. Thế giới dùng chung cần một định nghĩa thời gian/luật chung. Cấu hình hiển thị riêng có thể cục bộ, còn đổi tốc độ hoặc cơ chế cần authority và quy tắc của phiên.
8. Chưa. Chúng chỉ thử logic trong miền số học đã công bố. Cần chạy engine, đầu vào, trình bày và nghiên cứu người chơi phù hợp; không suy ra tuân thủ từ số assertion.

</details>

## Checklist nghiệm thu

Trước khi mời người chơi, kiểm tra tối thiểu:

- [ ] Đối chiếu nhãn từng điều khiển với sáu field được hỗ trợ; mô tả cả tác động và phạm vi không thay đổi.
- [ ] Chạy ma trận 192 cấu hình và xác nhận thay một lựa chọn không bí mật ghi đè lựa chọn độc lập.
- [ ] Tái hiện áp dụng thành công nhưng lưu thất bại; giao diện phân biệt bản nháp, runtime và trạng thái lưu.
- [ ] Mở, hủy, đóng bảng tùy chọn khi còn giữ đầu vào; gameplay chỉ nhận lệnh mới sau hàng rào thả nút.
- [ ] Kiểm tra đúng biên mở/đóng bằng cùng đơn vị Q; khẳng định miền xác nhận là nửa mở.
- [ ] Đổi từng field trong lúc chờ; xác nhận speed/hints giữ lệnh, còn field cơ chế hủy không trừ nước.
- [ ] Gọi xác nhận lần hai sau thành công; điểm và nước giữ nguyên, giao diện không tự cộng kết quả.
- [ ] Gửi cấu hình sai kiểu, revision cũ và epoch cũ; toàn snapshot không đổi khi bị từ chối.
- [ ] Bật rồi tắt completionAssist, sau đó khôi phục mặc định; không còn tự xác nhận cũ và điểm đã có được giữ.
- [ ] Thay generation của đích hoặc chuyển cảnh trước commit; callback/lệnh cũ không tác động vào đích mới.
- [ ] Thử shared với thay tốc độ kèm hints; yêu cầu bị từ chối nguyên khối và lý do/phương án hợp lệ được công bố.
- [ ] Đính kèm bằng chứng theo từng lớp: logic Node đã chạy; các ca engine, thiết bị, trình bày và người chơi chưa thử được ghi riêng.

Một mục được đánh dấu trong checklist không phải là chứng nhận. Nó là cam kết có một ca thử và bằng chứng cụ thể để nhóm phát triển xem lại.

## Tài liệu tham khảo

Các tài liệu sau được mở kiểm tra khi soạn bài. Hướng dẫn thiết kế và hành vi API có thể thay đổi theo phiên bản; dùng bản khớp sản phẩm của bạn. Mô hình Vườn Nhỏ, giá nước, cửa sổ, số Q, giao thức revision và toàn bộ bài tập là ví dụ tự xây dựng, không phải sample của các hãng.

1. [Xbox XAG 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) — preset, tùy chọn chi tiết, thay đổi lựa chọn và cách đặt nhãn.
2. [Xbox XAG 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input) — phân tích rào cản thao tác; không chỉ đổi tên nút.
3. [Xbox XAG 116: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits) — phạm vi thời hạn UI không phải cơ chế gameplay cốt lõi.
4. [Godot Engine: Engine.time_scale](https://docs.godotengine.org/en/stable/classes/class_engine.html#class-engine-property-time-scale) — ảnh hưởng của hệ số thời gian và các hệ thống cần xem riêng.
5. [Unity 6000.0: Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale) — quan hệ với fixed update và quyết định fixed timestep.
6. [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/) — khái niệm đồng hồ đơn điệu và time origin; tài liệu đang ở trạng thái dự thảo tại lần đối chiếu, không phải phép đo độ trễ trình bày của ví dụ.
