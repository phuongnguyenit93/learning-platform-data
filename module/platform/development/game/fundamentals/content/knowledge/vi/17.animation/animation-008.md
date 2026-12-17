# Hiệu ứng chuẩn bị, tác động và hồi phục trong hành động

> **Trọng tâm bài học:** Thiết kế chuẩn bị, tiếp xúc và hồi phục để người chơi đọc được việc nhận lệnh, kết quả và thời điểm được làm tiếp. **Nguyên tắc cốt lõi:** Một nguồn mô phỏng xác nhận kết quả; hoạt ảnh, âm thanh và hiệu ứng chỉ diễn đạt kết quả ấy, không được đổi luật khi bị tắt hoặc giảm chuyển động.

## Mục tiêu học tập

- Chia hành động thành chuẩn bị, đi vào tiếp xúc, nhấn giữ ngắn và hồi phục, thay vì chia đều clip thành ba đoạn cho đẹp.
- Đặt một mốc xác nhận kết quả rõ ràng, phân biệt nó với khung hình đẹp nhất hoặc lúc âm thanh được phát.
- Xử lý bước cập nhật vượt qua nhiều mốc mà không bỏ sót hoặc lặp kết quả.
- Quy định hủy trước xác nhận, từ chối hủy sau xác nhận và hành vi khi mục tiêu không còn hợp lệ.
- Tách quyền ghi gameplay khỏi lớp trình bày; giữ luật chơi khi tắt âm thanh hoặc giảm chuyển động.
- Dùng ca kiểm thử và thử nghiệm quan sát để tìm đúng nguyên nhân của cảm giác chậm, nhẹ, rối hoặc thiếu trung thực.

## 1. Hành động phải đọc được, không chỉ chuyển động được

Một chiếc máy đóng dấu trong trò chơi làm vườn có thể đổi trạng thái tờ nhãn từ “chưa đóng” thành “đã đóng” chỉ bằng một phép gán. Tuy nhiên, người chơi vẫn cần hiểu ba điều: máy đã nhận yêu cầu chưa, kết quả xảy ra lúc nào và bao giờ có thể làm tiếp. Hoạt ảnh tốt nối ba câu hỏi ấy thành một hành động có nguyên nhân và kết quả.

Bài này dùng **máy đóng dấu lên nhãn chậu cây**, không có tình huống bạo lực. Người chơi chọn một nhãn, nhấn nút, thấy đầu dấu chuẩn bị, hạ xuống tiếp xúc và trở về vị trí nghỉ. Kết quả gameplay là một nhãn được đánh dấu cùng một đơn vị mực bị tiêu thụ. Chuyển động, âm thanh và hình ảnh phản hồi giúp đọc kết quả ấy; chúng không được tùy tiện tạo thêm kết quả.

Kiến thức cần có: thời gian trôi qua giữa các lần cập nhật, nội suy tuyến tính, máy trạng thái, sự kiện một lần và khác biệt giữa cập nhật mô phỏng với dựng hình. Mã thực hành là JavaScript thuần, chạy bằng Node.js, không yêu cầu engine hay tài nguyên đồ họa.

**Giới hạn:** các thời lượng, khoảng cách, tỷ lệ co giãn và quy tắc hủy trong bài là dữ kiện thiết kế của ví dụ. Chúng không phải định luật về mọi trò chơi, tiêu chuẩn phản xạ của con người hoặc chứng nhận khả năng tiếp cận. Kiểm thử số học không thay thế việc xem hoạt ảnh thật trên thiết bị đích.

## 2. Ba vai trò và bốn khoảng thời gian

### 2.1. Chuẩn bị là lời báo trước có nội dung

Chuẩn bị, thường gọi là anticipation, cho người chơi thấy hướng, điểm chú ý hoặc mức độ sắp thay đổi. Với máy đóng dấu, đầu dấu nhấc nhẹ lên trước khi hạ xuống. Với nút giao diện, viền được chọn có thể đổi trạng thái ngay khi yêu cầu được chấp nhận. Với bệ nâng, đèn chỉ báo có thể xác nhận người chơi đã gọi bệ.

Điều quan trọng không phải luôn “chuyển động ngược hướng”. Một biểu tượng chuyển từ “sẵn sàng” sang “đang xử lý” cũng có thể làm nhiệm vụ chuẩn bị. Chuyển động ngược là một công cụ thị giác, không phải điều kiện bắt buộc.

Chuẩn bị hữu ích khi nó trả lời “điều gì sắp xảy ra”. Chuẩn bị thừa là khoảng chờ không bổ sung thông tin nhưng chặn hành động. Không nên viện dẫn nguyên lý hoạt ảnh để thêm một khoảng khóa dài cho mọi cú nhấn nút. Nếu tương tác cần phản hồi tức thì, hãy xác nhận tiếp nhận ngay và giữ phần diễn giải sau đó ngắn, hoặc cho phép thực hiện việc khác theo luật đã công bố.

### 2.2. Tác động là thời điểm quan hệ nhân quả được nhìn thấy

Trong bài, “tác động” có nghĩa là **tiếp xúc của con dấu với nhãn và sự thay đổi của nhãn**, không nhất thiết là một chuyển động mạnh. Ta tách hai khái niệm:

1. **Mốc xác nhận gameplay:** quyền đóng dấu được kiểm tra và kết quả được ghi.
2. **Biểu đạt tiếp xúc:** tư thế chạm, một chút co giãn, âm thanh ngắn hoặc nhãn trạng thái.

Chúng cần được phối hợp nhưng không được đánh đồng. Một lớp trang trí bị tắt không được làm mất kết quả. Một clip được xem lại không được tiêu thụ thêm mực. Nếu kiểm tra tại mốc xác nhận thất bại, phản hồi phải nói thất bại; không được phát dấu hiệu thành công chỉ vì đầu dấu đã hạ xuống.

### 2.3. Hồi phục giải thích kết thúc và trả quyền điều khiển

Hồi phục, thường gọi là recovery hoặc phần theo đà trở lại, cho thấy đồ vật ổn định và hành động kết thúc. Nó có thể gồm nâng đầu dấu, giảm biến dạng hoặc làm biến mất đường viền trang trí. Đây cũng là nơi dễ vô tình tạo cảm giác “nút không ăn” nếu người chơi đã thấy kết quả nhưng chưa được thao tác tiếp.

Thời gian trở lại tư thế nghỉ và thời gian được phép làm tiếp **có thể khác nhau**, nhưng khác biệt phải có chủ đích. Ví dụ nâng cao có thể nhận lệnh tiếp theo khi đầu dấu đã rời nhãn, sau đó nối chuyển động. Bản thực hành giữ chúng bằng nhau để tránh hàng đợi lệnh và chủ sở hữu hoạt ảnh chồng lấn. Đây là lựa chọn để học rõ hợp đồng, không phải khuyến cáo luôn khóa đầu vào cho hết clip.

### 2.4. Tại sao ví dụ có bốn khoảng?

Ba vai trò không bắt buộc tương ứng ba đoạn nội suy. Máy đóng dấu dùng bốn khoảng để tách chuyển động hạ xuống khỏi khoảng tiếp xúc ngắn:

| Khoảng tính từ lúc chấp nhận lệnh | Thời lượng | Vai trò | Trạng thái nhãn |
|---|---:|---|---|
| 0 đến trước 180 ms | 180 ms | Chuẩn bị, đầu dấu nhấc từ 0 lên −6 px | Chưa thay đổi |
| 180 đến trước 240 ms | 60 ms | Hạ từ −6 xuống 18 px | Chưa thay đổi |
| 240 đến trước 280 ms | 40 ms | Tiếp xúc và giữ ngắn; xác nhận tại 240 ms | Thành công hoặc thất bại đã được quyết định |
| 280 đến trước 640 ms | 360 ms | Trở về từ 18 đến 0 px | Giữ nguyên kết quả |
| Từ 640 ms | Không thêm khoảng chờ | Sẵn sàng | Có thể nhận lệnh mới nếu nhãn hợp lệ |

Quy ước khoảng nửa kín giúp một thời điểm không thuộc hai pha. Tại đúng 180 ms đã vào đoạn hạ; tại đúng 240 ms đã chạm; tại đúng 280 ms bắt đầu hồi phục. Tổng thời gian là 180 + 60 + 40 + 360 = **640 ms**. Hủy được chấp nhận trước 240 ms tạo một đường trở về riêng dài 120 ms, không đi qua mốc đóng dấu.

Nếu dựng ở 60 ảnh/giây, 180 ms tương đương 10,8 khoảng ảnh và 60 ms tương đương 3,6 khoảng ảnh. Do đó, không thể dựa vào việc bộ dựng hình sẽ hiển thị chính xác một ảnh tại mỗi mốc. Một bước mô phỏng có thể đi từ 233 ms đến 250 ms; mốc 240 ms vẫn phải xảy ra dù không có ảnh nào tại đúng thời điểm ấy.

## 3. Hợp đồng trước khi vẽ đường cong

### 3.1. Một nơi chịu trách nhiệm xác nhận

Ta chọn bộ điều khiển hành động trong mô phỏng làm nơi duy nhất yêu cầu ghi kết quả. Dữ liệu thế giới kiểm tra lại điều kiện và thực hiện phép thay đổi đồng bộ. Lớp trình bày chỉ đọc sự kiện đã quyết định.

Với một lệnh được chấp nhận, mã định danh hành động có dạng `pressA#1`. Tại mốc tiếp xúc, thế giới nhận mã này và mã nhãn. Nó trả về một kết quả đã chốt: thành công hoặc lý do từ chối. Nếu cùng yêu cầu bị gửi lặp trong phiên, sổ kết quả trả lại kết quả cũ thay vì thực hiện lần hai.

Quy tắc một lần trong bộ điều khiển và quy tắc lũy đẳng ở dữ liệu thế giới là hai lớp khác nhau:

- Bộ điều khiển không tự phát lại mốc vì thời gian tiến đơn điệu và xét khoảng vượt mốc.
- Thế giới không tiêu thụ thêm mực nếu một callback vô tình gửi lại cùng mã.

Mã ví dụ dùng sổ kết quả trong bộ nhớ cho một phiên hữu hạn. Nó **không** cung cấp giao dịch lưu đĩa, phục hồi sau sự cố hoặc cam kết xử lý một lần qua mạng. Khi đưa vào trò chơi có lưu trạng thái, hãy thiết kế việc lưu mã yêu cầu và thay đổi dữ liệu cùng một giao dịch phù hợp, hoặc chấp nhận mô hình phục hồi được ghi rõ. Không gắn nhãn “exactly once toàn hệ thống” cho một `Set` trong RAM.

### 3.2. Kiểm tra lúc nhận lệnh và lúc tiếp xúc

Kiểm tra lúc nhận lệnh giúp phản hồi sớm: đang bận, nhãn không tồn tại, nhãn bị vô hiệu hóa, nhãn đã đóng hoặc hết mực. Nhưng điều kiện có thể đổi trong 240 ms chờ đợi. Vì vậy, tại tiếp xúc phải kiểm tra lại.

Bài dùng chính sách **không giữ chỗ mực hay nhãn trong lúc chuẩn bị**. Nếu một hệ thống khác đã dùng hết mực hoặc đóng nhãn trước, hành động này thất bại tại tiếp xúc, không trừ thêm tài nguyên. Người chơi nhìn thấy trạng thái không thể thực hiện, và máy vẫn đi hết phần trở về.

Giữ chỗ tài nguyên là một thiết kế khác có thể hợp lý, nhưng phải có hợp đồng hoàn trả khi hủy hoặc lỗi. Không thêm giữ chỗ nửa vời bằng cách trừ mực lúc bắt đầu rồi hy vọng callback cuối clip sẽ hoàn lại. Việc chuyển cảnh hoặc hủy node có thể làm callback đó không chạy.

### 3.3. Sự kiện phải mang danh tính, không chỉ tên

Một thông điệp “đóng dấu” không đủ để gỡ lỗi. Ít nhất cần biết hành động nào, nhãn nào, loại mốc nào và thời gian cục bộ của mốc. Ví dụ:

`{ id: "pressA#1:committed", type: "committed", actionId: "pressA#1", sheetId: "pot-7", atMs: 240 }`

Trong ví dụ, `atMs` là thời gian cục bộ của hành động, không phải giờ đồng hồ và không đủ để tính độ trễ xuyên mạng. Khi tích hợp một hàng đợi hiệu ứng có nhiều hành động, cần thêm dấu thời gian mô phỏng chung và chính sách loại hiệu ứng trang trí đã quá muộn. Kết quả nhãn phải luôn được cập nhật; âm thanh trang trí quá trễ có thể bỏ theo ngân sách thiết kế.

Tiền tố `pressA` phải duy nhất giữa các bộ điều khiển cùng ghi vào một thế giới. Bộ đếm tăng chỉ tạo duy nhất trong một chủ sở hữu, không tự tạo duy nhất toàn trò chơi. Khi tải lại phiên, đổi định danh phiên hoặc phục hồi đúng bộ đếm/sổ kết quả theo mô hình lưu trữ đã chọn.

### 3.4. Thứ tự xử lý đầu vào ở đúng biên

Trong bài, mỗi lần cập nhật nhận lệnh rồi mới gọi `advance`. Vì vậy:

- Nếu thời gian hành động hiện tại là 239 ms và lệnh hủy được xử lý trước khi tiến thêm 1 ms, hủy thắng; không có kết quả đóng dấu.
- Nếu đã gọi `advance(1)` từ 239 ms lên 240 ms, kết quả đã chốt; lệnh hủy sau đó bị từ chối.
- Không có khái niệm “hủy đồng thời” không cần thứ tự. Đầu vào cần được gắn vào một bước cập nhật có quy tắc.

Đây là hợp đồng xác định cho nguyên mẫu chơi đơn. Trong dự án có bước mô phỏng cố định, hãy diễn đạt nó bằng tick và thứ tự xử lý lệnh của tick, không dùng sự đến trước ngẫu nhiên giữa luồng dựng hình và luồng mô phỏng.

### 3.5. Sơ đồ luồng chính và nhánh hủy

Sơ đồ phân biệt từ chối ngay lúc nhận lệnh với thất bại tại tiếp xúc. Hai đường hủy chỉ hợp lệ khi thời gian còn trước 240 ms; sau khi quyết định đã chốt, đường trở về không được hoàn mực. Các mốc trên đường chính vẫn được xử lý đủ và đúng thứ tự nếu một bước cập nhật vượt qua nhiều khoảng.

```mermaid
flowchart TD
  request["Yêu cầu đóng dấu"] --> eligible{"Máy rảnh và nhãn hợp lệ?"}
  eligible -- "Không" --> denied["Từ chối yêu cầu, không tạo hành động"]
  eligible -- "Có" --> started["Nhận lệnh, started tại 0 ms"]
  started --> prep["Chuẩn bị: 0 đến trước 180 ms"]
  prep --> travel["Hạ: 180 đến trước 240 ms"]
  travel --> commit{"Kiểm tra lại điều kiện tại 240 ms"}
  commit -- "Đạt" --> success["Ghi dấu, trừ một mực, committed"]
  commit -- "Không đạt" --> failure["Không đổi tài nguyên, rejected kèm lý do"]
  success --> hold["Giữ tiếp xúc đến 280 ms"]
  failure --> hold
  hold --> recovery["released rồi hồi phục đến 640 ms"]
  recovery --> ready["ready tại 640 ms, giữ kết quả đã chốt"]
  prep -- "Hủy hợp lệ trước 240 ms" --> cancel["cancelled, vô hiệu mốc xác nhận cũ"]
  travel -- "Hủy hợp lệ trước 240 ms" --> cancel
  cancel --> returning["Trở về từ tư thế hiện tại trong 120 ms"]
  returning --> cancelReady["ready sau hủy, nhãn và mực không đổi"]
```

## 4. Thiết kế chuyển động để sự thay đổi có trọng lượng

### 4.1. Tọa độ và đường cong

Gốc cục bộ của đầu dấu nằm ở vị trí nghỉ; trục y dương hướng xuống màn hình. Điểm tiếp xúc ở y = 18 px, điểm chuẩn bị ở y = −6 px. Các số pixel là đơn vị thiết kế cục bộ của ví dụ, không phải khoảng cách thế giới áp dụng cho mọi độ phân giải. Khi tích hợp, dùng tỷ lệ chuyển đổi rõ ràng hoặc một gốc trình bày đã được co theo giao diện.

Với tiến độ chuẩn hóa u trong [0, 1], nội suy một giá trị là:

**v(u) = v₀ + (v₁ − v₀) × e(u).**

Bài chọn ba hàm đơn giản:

- Chuẩn bị: `e(u) = u²(3 − 2u)`, có độ dốc bằng 0 ở hai đầu đoạn.
- Hạ xuống: `e(u) = u²`, tăng tốc về phía tiếp xúc.
- Trở về: `e(u) = 1 − (1 − u)³`, tiến nhanh hơn lúc đầu và chậm dần khi ổn định.

Tại 210 ms, đoạn hạ đã đi 30/60 = 0,5 nên `e = 0,25`. Vị trí là −6 + 24 × 0,25 = **0 px**. Đây không phải nội suy đều: nửa thời gian không có nghĩa đã đi nửa quãng đường.

Đường cong hợp lệ về toán không bảo đảm đẹp. Đoạn hạ được phép đổi vận tốc rõ rệt tại tiếp xúc để làm điểm chạm đọc được; nếu cần chuyển động cơ học liên tục và mô phỏng lực thật thì mô hình này chưa đủ. Không gọi đường cong tự chọn là mô phỏng vật lý.

### 4.2. Giữ ngắn khác với treo mô phỏng

Trong 40 ms tiếp xúc, y giữ ở 18 px. Độ co giãn dùng `s = sin(πu)`, tỷ lệ ngang là `1 + 0,06s`, tỷ lệ dọc là `1 − 0,06s`. Tại 260 ms, u = 0,5, đầu dấu rộng 1,06 và cao 0,94 so với hình gốc. Tại 240 và 280 ms, tỷ lệ trở lại 1 nên không tạo bước nhảy tỷ lệ ở biên.

Tích hai tỷ lệ tại điểm giữa bằng 1,06 × 0,94 = **0,9964**, không bằng đúng 1. Đây là biến dạng thẩm mỹ nhỏ, không phải bảo toàn diện tích. Nếu cần giữ diện tích chính xác, chọn một trục rồi tính trục kia bằng nghịch đảo và kiểm tra lại hình ảnh.

Khoảng giữ tư thế không bắt engine dừng thời gian. Trong ví dụ, đồng hồ mô phỏng vẫn tiến; các hệ thống khác không bị treo. Nếu muốn dừng rất ngắn riêng hoạt ảnh để nhấn tiếp xúc, phải tách đồng hồ đó khỏi đồng hồ luật chơi và quyết định các hiệu ứng khác có dừng cùng hay không. Đổi toàn bộ time scale để tạo điểm nhấn có thể kéo theo vật lý, âm thanh, UI và đầu vào; không làm khi chưa có hợp đồng.

### 4.3. Phân biệt đặc tính hành động bằng tỷ lệ, không chỉ độ lớn

Một con dấu nhỏ có thể hạ nhanh và trở lại nhẹ. Một tay quay có thể cần chuẩn bị ngắn nhưng quay đều lâu. Một bệ nâng có thể cần chỉ báo rõ trong lúc chờ và giảm tốc khi đến đích. Cảm giác khác nhau không chỉ đến từ việc tăng độ rung hoặc âm lượng.

Trong ca máy đóng dấu, có thể thử hai biến thể giữ nguyên tổng 640 ms:

| Biến thể độc lập | Chuẩn bị | Hạ | Tiếp xúc | Hồi phục | Mốc xác nhận |
|---|---:|---:|---:|---:|---:|
| A, dữ kiện chính | 180 | 60 | 40 | 360 | 240 ms |
| B, nhận kết quả sớm hơn | 100 | 60 | 40 | 440 | 160 ms |

B không có tổng hành động ngắn hơn; nó chỉ đưa kết quả ra sớm rồi dành lâu hơn cho phần trở về. Nếu vẫn khóa đầu vào hết 640 ms, tốc độ làm liên tiếp không đổi. Do đó, câu “B nhanh hơn” cần chỉ rõ nhanh nhận kết quả hay nhanh thao tác tiếp. Đây là ví dụ lý do nên đo riêng độ trễ đến tiếp nhận, đến kết quả và đến sẵn sàng.

## 5. Ghép phản hồi mà không che mất kết quả

### 5.1. Một tín hiệu chính, vài tín hiệu hỗ trợ

Tín hiệu chính của máy đóng dấu là **dấu xuất hiện trên nhãn và trạng thái “Đã đóng dấu”**. Âm thanh ngắn, co giãn đầu dấu hoặc vòng viền nhỏ chỉ là hỗ trợ. Nếu mọi tín hiệu đều chuyển động mạnh, người chơi không biết nên nhìn vào đâu.

Một bảng ưu tiên giúp giới hạn hiệu ứng:

| Thông tin | Kênh chính | Kênh hỗ trợ tùy chọn | Điều không được làm |
|---|---|---|---|
| Lệnh đã được nhận | Trạng thái “Đang đóng dấu” | Đổi tư thế chuẩn bị | Phát thành công ngay |
| Kết quả thành công | Dấu bền trên nhãn và nhãn chữ | Âm tiếp xúc ngắn, co giãn nhẹ | Chỉ dùng màu hoặc chỉ dùng âm |
| Kết quả bị từ chối | Nhãn chữ nêu lý do | Biểu tượng khác hình | Giữ âm thành công rồi báo lỗi sau |
| Hủy trước xác nhận | “Đã hủy”, nhãn không đổi | Trở về nhẹ | Hiện dấu tạm rồi không nói đã gỡ |
| Được thao tác tiếp | Trạng thái nút sẵn sàng | Đầu dấu về nghỉ | Nút nhìn sẵn sàng nhưng vẫn bỏ lệnh |

Không có rung camera trong ví dụ. Thêm rung cho một thao tác nhãn nhỏ thường chiếm quá nhiều sự chú ý. Nếu dự án cần phản hồi không gian, ưu tiên gốc cục bộ của vật thể thay vì di chuyển toàn bộ thế giới, con trỏ và giao diện. Không để lớp hiệu ứng sửa collider hoặc vị trí dùng để xác định mục tiêu.

### 5.2. Giảm chuyển động không được đổi luật chơi

Bản giảm chuyển động giữ đầu dấu ở tư thế tĩnh, bỏ co giãn và vòng chuyển động, nhưng vẫn hiển thị trạng thái đang xử lý rồi kết quả thật tại cùng mốc xác nhận. Mực, quyền hủy và thời điểm nhận lệnh tiếp theo không đổi. Nếu người chơi tắt âm thanh, nhãn kết quả vẫn đủ để hiểu.

[W3C giải thích tiêu chí về hoạt ảnh do tương tác](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) trong bối cảnh nội dung web và khả năng tắt chuyển động không thiết yếu. Với nguyên mẫu trò chơi, bài áp dụng nguyên tắc thiết kế tương ứng: tách thông tin cần có khỏi chuyển động trang trí và cho phép giảm nó. Điều này không có nghĩa một tùy chọn duy nhất đã đáp ứng toàn bộ yêu cầu tiếp cận hoặc phù hợp với mọi người.

Nếu chạy trong trình duyệt, tùy chọn hệ thống có thể được lấy qua `prefers-reduced-motion`; kỹ thuật [C39 của W3C](https://www.w3.org/WAI/WCAG22/Techniques/css/C39.html) mô tả cách CSS đáp ứng tùy chọn này. Canvas hoặc engine không tự được điều khiển chỉ vì trang có CSS. Cần đưa giá trị tùy chọn tới chính lớp trình bày của trò chơi và hỗ trợ thay đổi khi đang chạy.

Không tăng tốc toàn bộ hành động lên 0 ms rồi gọi đó là giảm chuyển động: việc đó làm đổi cửa sổ hủy, tốc độ sử dụng tài nguyên và luật chơi. Một tùy chọn riêng có chủ đích cho giảm thời gian chờ là vấn đề thiết kế khác, cần kiểm thử và ghi rõ.

### 5.3. Khi bước cập nhật quá dài

Nếu một lần cập nhật đi từ 0 đến 640 ms, mô phỏng phải ghi đúng một kết quả và trở về sẵn sàng. Bộ dựng hình có thể không hiển thị chuẩn bị hoặc tiếp xúc. Đây là giới hạn thông tin, không nên che bằng cách phát lại cả hoạt ảnh sau khi thế giới đã thay đổi.

Ở dự án thực, phân biệt:

- **Kết quả bền:** dấu trên nhãn và trạng thái tài nguyên phải cập nhật.
- **Phản hồi tức thời nhưng đã muộn:** cân nhắc bỏ âm thanh/viền trang trí quá cũ thay vì xếp hàng cho chạy mãi.
- **Tái dựng hình ảnh:** lấy mẫu tư thế hiện tại, không chạy toàn bộ ảnh trung gian chỉ để bắt kịp.

Khắc phục hitch cần đo nơi gây chậm. Kéo dài tiếp xúc không sửa được một tác vụ đồng bộ khiến cả vòng cập nhật ngừng hàng trăm mili giây.

## 6. Ví dụ hoàn chỉnh: máy đóng dấu nhãn chậu cây

### 6.1. Đầu vào và đầu ra cần kiểm chứng

Thế giới ban đầu có ba đơn vị mực và nhãn `pot-7` chưa đóng, đang hoạt động. Một bộ điều khiển tên `pressA` nhận lệnh với nhãn ấy. Dùng toàn bộ thời lượng của biến thể A, tiền tiến thời gian, không phát ngược. Một chu kỳ chỉ có một chủ sở hữu; không xếp hàng lệnh.

Đầu ra mong đợi khi không có lỗi:

1. Lệnh được chấp nhận và phát `started@0`.
2. Trước 240 ms: nhãn vẫn chưa đóng, mực vẫn bằng 3.
3. Khi vượt đến 240 ms: nhãn đã đóng, mực bằng 2, đúng một `committed@240`.
4. Tại 280 ms: có `released@280`; không trừ thêm mực.
5. Tại 640 ms: có `ready@640`, bộ điều khiển rảnh và đầu dấu ở gốc.
6. Thử đóng chính nhãn ấy lần nữa bị từ chối ngay vì đã đóng.

Ca kiểm tra lỗi: vô hiệu hóa nhãn sau khi đã nhận lệnh nhưng trước tiếp xúc. Bộ điều khiển vẫn đi đến mốc 240 ms, thế giới trả `disabled-sheet`, không có dấu và không mất mực. Hồi phục diễn ra, rồi bộ điều khiển sẵn sàng. Không cần giả tạo một thành công để clip không bị “xấu”.

### 6.2. Những quyết định có thể bảo vệ bằng lý do

**Một, chọn mốc 240 ms làm xác nhận.** Nó trùng đầu đoạn tiếp xúc nên biểu đạt và thay đổi dữ liệu có quan hệ rõ. Mốc không phụ thuộc ảnh render hay thời điểm bộ giải mã âm thanh thực sự phát ra loa.

**Hai, không giữ chỗ tài nguyên.** Điều này làm ví dụ ngắn nhưng đòi kiểm tra lại tại tiếp xúc. Một lần từ chối hợp lệ là kết quả bình thường của hợp đồng, không phải lỗi phải che đi.

**Ba, chỉ hủy trước xác nhận.** Sau xác nhận, việc xóa dấu và hoàn mực sẽ là một lệnh hoàn tác có ý nghĩa khác. Bài không cho phép “hủy” tự đảo kết quả đã chốt.

**Bốn, dùng khoảng vượt mốc thay vì so bằng thời gian.** Điều này bảo toàn sự kiện khi cách chia bước thay đổi. Nó không tự bảo đảm vật lý bên ngoài cũng bất biến theo bước; thế giới mẫu chỉ là dữ liệu rời rạc.

**Năm, nhánh hủy có đường trở về riêng.** Khi hủy ở 210 ms, đầu dấu đang ở y = 0 nhưng chưa tiếp xúc. Nhánh hủy trở về gốc, không tiếp tục đi qua vị trí 18 px. Ở các thời điểm khác, nó nội suy từ đúng tư thế tại lúc hủy, tránh giật về vị trí chuẩn bị.

**Sáu, trình bày không sở hữu mực.** Việc giảm chuyển động hay không gọi hàm lấy mẫu hình ảnh không thay đổi kết quả. Đây là cơ sở để kiểm thử luật chơi không cần GPU.

### 6.3. Các nhánh ngoại lệ đã định nghĩa

- Yêu cầu trong khi máy đang chạy hoặc đang trả về sau hủy: trả `busy`, không tạo token mới.
- Nhãn đã biến mất hoặc bị vô hiệu hóa trước tiếp xúc: kết quả thất bại, không trừ mực.
- Mực bị hệ thống khác dùng hết trước tiếp xúc: thất bại tại tiếp xúc, không tạo mực âm.
- `advance(0)`: hợp lệ, không phát lại sự kiện.
- Thời gian âm, không hữu hạn, không nguyên hoặc ngoài số nguyên an toàn: từ chối, không đổi trạng thái.
- Hủy tại đúng 240 ms sau cập nhật: từ chối vì quyết định đã chốt.
- Chuyển cảnh: phải quy định hành động còn thuộc thế giới hay bị hủy trước khi giải phóng chủ sở hữu. Demo không có scene manager hoặc lưu trạng thái.

## 7. Mã JavaScript tự chứa và các phép kiểm tra

Lưu toàn bộ khối dưới thành `stamp-action.js` trong dự án thử của bạn, rồi chạy `node stamp-action.js`. Không có thư viện ngoài. Đồng hồ dùng mili giây nguyên không âm để các ca biên dễ tái hiện. Đây là **mô hình sự kiện và tư thế số học**, không phải phép thử hoạt ảnh hiển thị hay âm thanh thực tế.

```javascript
"use strict";

const T = Object.freeze({ prep: 180, contact: 240, release: 280,
                          total: 640, cancelReturn: 120 });
const clamp01 = x => Math.max(0, Math.min(1, x));
const mix = (a, b, u) => a + (b - a) * u;
const smooth = u => u * u * (3 - 2 * u);
const easeOut = u => 1 - (1 - u) ** 3;
const neutral = phase => ({ phase, headY: 0, scaleX: 1, scaleY: 1 });

function phaseAt(t) {
  if (t < T.prep) return "anticipation";
  if (t < T.contact) return "travel";
  if (t < T.release) return "contact";
  if (t < T.total) return "recovery";
  return "idle";
}

function stampPose(t, reduceMotion = false) {
  if (!Number.isFinite(t) || t < 0) throw new RangeError("pose time");
  t = Math.min(t, T.total);
  const phase = phaseAt(t);
  if (reduceMotion || phase === "idle") return neutral(phase);
  if (t < T.prep) {
    return { ...neutral(phase), headY: mix(0, -6, smooth(t / T.prep)) };
  }
  if (t < T.contact) {
    const u = (t - T.prep) / (T.contact - T.prep);
    return { ...neutral(phase), headY: mix(-6, 18, u * u) };
  }
  if (t < T.release) {
    const u = (t - T.contact) / (T.release - T.contact);
    const s = Math.sin(Math.PI * u);
    return { phase, headY: 18, scaleX: 1 + 0.06 * s,
             scaleY: 1 - 0.06 * s };
  }
  const u = (t - T.release) / (T.total - T.release);
  return { ...neutral(phase), headY: mix(18, 0, easeOut(u)) };
}

class StampWorld {
  constructor(sheetIds, ink = 3) {
    if (!Array.isArray(sheetIds) ||
        !sheetIds.every(s => typeof s === "string" && s.length > 0) ||
        new Set(sheetIds).size !== sheetIds.length ||
        !Number.isSafeInteger(ink) || ink < 0) {
      throw new TypeError("invalid world");
    }
    this.ink = ink;
    this.sheets = new Map(sheetIds.map(id =>
      [id, { enabled: true, stamped: false }]));
    this.ledger = new Map(); // Finite demo session, not persistent storage.
  }
  eligibility(sheetId) {
    const sheet = this.sheets.get(sheetId);
    if (!sheet) return "unknown-sheet";
    if (!sheet.enabled) return "disabled-sheet";
    if (sheet.stamped) return "already-stamped";
    if (this.ink <= 0) return "no-ink";
    return "ok";
  }
  commit(actionId, sheetId) {
    if (typeof actionId !== "string" || actionId.length === 0) {
      throw new TypeError("invalid action id");
    }
    const cached = this.ledger.get(actionId);
    if (cached) {
      if (cached.sheetId !== sheetId) throw new Error("action id reused");
      return cached;
    }
    const reason = this.eligibility(sheetId);
    const ok = reason === "ok";
    if (ok) {
      this.sheets.get(sheetId).stamped = true;
      this.ink -= 1;
    }
    const result = Object.freeze({ ok, reason, sheetId });
    this.ledger.set(actionId, result);
    return result;
  }
}

class PressAction {
  constructor(world, prefix) {
    if (!(world instanceof StampWorld) || typeof prefix !== "string" ||
        prefix.length === 0) throw new TypeError("invalid controller");
    this.world = world;
    this.prefix = prefix; // Caller guarantees uniqueness in this world.
    this.sequence = 0;
    this.active = null;
    this.events = [];
  }
  emit(type, action, atMs, data = {}) {
    this.events.push(Object.freeze({
      id: action.id + ":" + type, type, actionId: action.id,
      sheetId: action.sheetId, atMs, ...data
    }));
  }
  start(sheetId) {
    if (this.active) return { ok: false, reason: "busy" };
    const reason = this.world.eligibility(sheetId);
    if (reason !== "ok") return { ok: false, reason };
    if (this.sequence === Number.MAX_SAFE_INTEGER) {
      throw new RangeError("action sequence exhausted");
    }
    const id = this.prefix + "#" + (++this.sequence);
    this.active = { id, sheetId, mode: "run", elapsed: 0 };
    this.emit("started", this.active, 0);
    return { ok: true, id };
  }
  cancel() {
    const a = this.active;
    if (!a || a.mode !== "run" || a.elapsed >= T.contact) return false;
    a.fromPose = stampPose(a.elapsed);
    a.cancelAt = a.elapsed;
    a.cancelElapsed = 0;
    a.mode = "cancel";
    this.emit("cancelled", a, a.cancelAt);
    return true;
  }
  advance(dt) {
    if (!Number.isSafeInteger(dt) || dt < 0) {
      throw new RangeError("dt must be a nonnegative safe integer");
    }
    const a = this.active;
    if (!a) return;
    if (a.mode === "cancel") {
      a.cancelElapsed += Math.min(dt, T.cancelReturn - a.cancelElapsed);
      a.elapsed = a.cancelAt + a.cancelElapsed;
      if (a.cancelElapsed === T.cancelReturn) {
        this.emit("ready", a, a.elapsed, { cancelled: true });
        this.active = null;
      }
      return;
    }
    const old = a.elapsed;
    // Cap the increment before addition to avoid overflowing old + dt.
    const next = old + Math.min(dt, T.total - old);
    a.elapsed = next;
    if (old < T.contact && T.contact <= next) {
      const result = this.world.commit(a.id, a.sheetId);
      a.result = result;
      this.emit(result.ok ? "committed" : "rejected", a, T.contact,
                { reason: result.reason });
    }
    if (old < T.release && T.release <= next) {
      this.emit("released", a, T.release);
    }
    if (old < T.total && T.total <= next) {
      this.emit("ready", a, T.total, { cancelled: false });
      this.active = null;
    }
  }
  pose(reduceMotion = false) {
    const a = this.active;
    if (!a) return neutral("idle");
    if (reduceMotion) {
      return neutral(a.mode === "cancel" ? "cancel" : phaseAt(a.elapsed));
    }
    if (a.mode === "run") return stampPose(a.elapsed);
    const u = smooth(clamp01(a.cancelElapsed / T.cancelReturn));
    return { phase: "cancel", headY: mix(a.fromPose.headY, 0, u),
             scaleX: mix(a.fromPose.scaleX, 1, u),
             scaleY: mix(a.fromPose.scaleY, 1, u) };
  }
  drainEvents() {
    return this.events.splice(0);
  }
}

// Pure description of feedback; no audio device or renderer is invoked.
function feedbackFor(event, { reduceMotion = false, soundGain = 0.5 } = {}) {
  if (!Number.isFinite(soundGain) || soundGain < 0 || soundGain > 1) {
    throw new RangeError("sound gain");
  }
  if (event.type === "started") return { label: "Đang đóng dấu" };
  if (event.type === "cancelled") return { label: "Đã hủy" };
  if (event.type === "rejected") {
    return { label: "Không thể đóng dấu: " + event.reason, soundGain: 0 };
  }
  if (event.type === "committed") {
    return { label: "Đã đóng dấu", soundGain,
             ringRadiusPx: reduceMotion ? 0 : 8, cameraShakePx: 0 };
  }
  return null;
}

let checks = 0;
function check(value, message) {
  checks += 1;
  if (!value) throw new Error("CHECK FAILED: " + message);
}
function near(a, b, message, eps = 1e-9) {
  check(Math.abs(a - b) <= eps, message);
}
function throws(fn, message) {
  let caught = false;
  try { fn(); } catch { caught = true; }
  check(caught, message);
}
function setup(prefix = "test", ink = 3) {
  const world = new StampWorld(["pot-7", "pot-8"], ink);
  return { world, press: new PressAction(world, prefix) };
}

near(stampPose(180).headY, -6, "prep boundary");
near(stampPose(210).headY, 0, "quadratic descent midpoint");
near(stampPose(240).headY, 18, "contact boundary");
near(stampPose(260).scaleX, 1.06, "squash horizontal");
near(stampPose(260).scaleY, 0.94, "squash vertical");
near(stampPose(280).headY, 18, "recovery boundary");
near(stampPose(460).headY, 2.25, "recovery midpoint");
near(stampPose(640).headY, 0, "ready at rest");
check(stampPose(180).phase === "travel", "half-open prep");
check(stampPose(240).phase === "contact", "half-open contact");
check(stampPose(280).phase === "recovery", "half-open recovery");

for (let i = 0; i <= 1000; i += 1) {
  const p = stampPose(i * T.total / 1000);
  check(p.headY >= -6 - 1e-9 && p.headY <= 18 + 1e-9, "position envelope");
  check(p.scaleX >= 1 - 1e-9 && p.scaleX <= 1.06 + 1e-9, "x scale envelope");
  check(p.scaleY >= 0.94 - 1e-9 && p.scaleY <= 1 + 1e-9, "y scale envelope");
  const reduced = stampPose(i * T.total / 1000, true);
  check(reduced.headY === 0 && reduced.scaleX === 1 &&
        reduced.scaleY === 1, "reduced motion static");
}
for (const boundary of [180, 240, 280, 640]) {
  const left = stampPose(boundary - 1e-7);
  const right = stampPose(boundary);
  near(left.headY, right.headY, "position continuity", 1e-5);
  near(left.scaleX, right.scaleX, "scale continuity", 1e-5);
}

for (let step = 1; step <= 67; step += 1) {
  const { world, press } = setup("partition" + step);
  check(press.start("pot-7").ok, "start partition");
  let remaining = T.total;
  while (remaining > 0) {
    const dt = Math.min(step, remaining);
    press.advance(dt);
    press.pose(); // Reading a pose must not alter the action.
    press.pose(true);
    remaining -= dt;
  }
  const events = press.drainEvents();
  check(events.map(e => e.type).join(",") ===
        "started,committed,released,ready", "partition event order");
  check(events.map(e => e.atMs).join(",") === "0,240,280,640", "marker times");
  check(world.ink === 2 && world.sheets.get("pot-7").stamped, "partition world");
  check(press.active === null, "partition completes");
}

for (let cancelAt = 0; cancelAt < T.contact; cancelAt += 1) {
  const { world, press } = setup("cancel" + cancelAt);
  press.start("pot-7");
  press.advance(cancelAt);
  const before = press.pose();
  check(press.cancel(), "cancel before contact accepted");
  near(press.pose().headY, before.headY, "cancel pose continuity");
  check(!press.start("pot-8").ok, "cancel return remains busy");
  press.advance(120);
  const events = press.drainEvents();
  check(events.map(e => e.type).join(",") === "started,cancelled,ready",
        "cancel bypasses contact");
  check(world.ink === 3 && !world.sheets.get("pot-7").stamped,
        "cancel leaves world unchanged");
  check(press.active === null && press.pose().headY === 0, "cancel ready");
}

{
  const { world, press } = setup("edge");
  press.start("pot-7");
  check(!press.start("pot-8").ok, "busy start rejected");
  press.advance(239);
  check(world.ink === 3, "no early commit");
  press.advance(1);
  check(world.ink === 2, "commit at exact boundary");
  check(!press.cancel(), "cannot cancel after decision");
  press.advance(0);
  press.advance(Number.MAX_SAFE_INTEGER);
  press.advance(10);
  const events = press.drainEvents();
  check(events.filter(e => e.type === "committed").length === 1, "no duplicate");
  check(events.length === 4, "large dt delivers all once");
  check(!press.start("pot-7").ok, "stamped target rejected");
}
for (const reason of ["disabled-sheet", "unknown-sheet", "no-ink",
                      "already-stamped"]) {
  const { world, press } = setup("changed-" + reason);
  press.start("pot-7");
  press.advance(100);
  if (reason === "disabled-sheet") world.sheets.get("pot-7").enabled = false;
  if (reason === "unknown-sheet") world.sheets.delete("pot-7");
  if (reason === "no-ink") world.ink = 0;
  if (reason === "already-stamped") world.sheets.get("pot-7").stamped = true;
  const beforeInk = world.ink;
  press.advance(1000);
  const rejected = press.drainEvents().find(e => e.type === "rejected");
  check(rejected && rejected.reason === reason, "revalidation reason");
  check(world.ink === beforeInk, "failure does not consume ink");
  check(press.active === null, "failed action still returns ready");
}
{
  const { world } = setup("ledger");
  const first = world.commit("unique#1", "pot-7");
  check(first.ok, "first world commit");
  check(world.commit("unique#1", "pot-7") === first, "cached object");
  check(world.ink === 2, "cached commit does not consume twice");
  throws(() => world.commit("unique#1", "pot-8"), "token collision visible");
  world.sheets.get("pot-8").enabled = false;
  const failed = world.commit("unique#2", "pot-8");
  world.sheets.get("pot-8").enabled = true;
  check(world.commit("unique#2", "pot-8") === failed && !failed.ok,
        "retry cannot turn old failure into a new action");
  check(world.commit("unique#3", "pot-8").ok, "new action may succeed");
}
{
  const { press } = setup("invalid");
  press.start("pot-7");
  for (const dt of [-1, NaN, Infinity, 1.5, Number.MAX_SAFE_INTEGER + 1]) {
    throws(() => press.advance(dt), "invalid delta");
    check(press.active.elapsed === 0, "invalid delta has no side effect");
  }
  throws(() => stampPose(-1), "negative pose time");
  throws(() => stampPose(NaN), "nonfinite pose time");
  throws(() => new StampWorld(["x", "x"]), "duplicate sheet ids");
  throws(() => new StampWorld(["x"], -1), "negative ink");
  check(!setup("empty", 0).press.start("pot-7").ok, "no ink start");
  const e = { type: "committed" };
  const normal = feedbackFor(e);
  const reduced = feedbackFor(e, { reduceMotion: true, soundGain: 0 });
  check(normal.label === reduced.label, "same semantic feedback");
  check(reduced.ringRadiusPx === 0 && reduced.soundGain === 0,
        "optional effects removable");
  throws(() => feedbackFor(e, { soundGain: 2 }), "invalid effect level");
}

const demo = setup("pressA");
demo.press.start("pot-7");
for (const dt of [100, 139, 1, 40, 360]) demo.press.advance(dt);
const timeline = demo.press.drainEvents().map(e => e.type + "@" + e.atMs);
console.log(JSON.stringify({ stamped: demo.world.sheets.get("pot-7").stamped,
  ink: demo.world.ink, timeline }, null, 2));
console.log("checks=" + checks);
```

Phần JSON cuối có `stamped: true`, `ink: 2` và timeline lần lượt `started@0`, `committed@240`, `released@280`, `ready@640`. Dòng `checks` cho biết số khẳng định đã chạy thành công; một khẳng định sai ném lỗi và ngừng chương trình.

### 7.1. Vì sao khoảng vượt mốc không bỏ sự kiện?

Điều kiện sử dụng là **old < marker ≤ next**. Nếu bước cập nhật kết thúc đúng 240 ms, mốc được xử lý trong bước đó. Bước sau bắt đầu ở 240 ms nên điều kiện `old < 240` sai; không phát lại. Nếu bước đi từ 100 ms đến 300 ms, cả mốc 240 lẫn 280 được xử lý theo thứ tự viết trong bộ điều khiển.

Cách này chỉ đúng với tiền tiến thời gian và một lần đi qua hành động. Muốn phát ngược, tua tùy ý hoặc lặp clip, phải thêm định danh chu kỳ/hướng và hợp đồng cho mỗi loại sự kiện. Không đổi `dt` thành âm rồi mong logic tự xử lý việc hoàn mực.

Việc chặn gia số trước khi cộng tránh phép `old + dt` vượt miền số nguyên an toàn. Thời gian dư sau khi hành động kết thúc không tự dùng để khởi động hành động kế tiếp, vì bản mẫu không có hàng đợi. Nếu thêm hàng đợi, cần truyền thời gian dư qua các hành động với giới hạn số lần xử lý mỗi bước, không dùng vòng lặp vô hạn khi thời lượng bằng 0.

### 7.2. Vì sao mã thế giới không nằm trong hàm lấy mẫu?

`stampPose` và `pose` chỉ trả giá trị trình bày. Có thể gọi chúng 0 lần, 1 lần hoặc nhiều lần giữa hai bước mô phỏng mà nhãn và mực không đổi. Đây là điều kiện cần để nội suy ảnh, xuất ảnh chụp hoặc thay đổi chất lượng đồ họa không sửa luật chơi.

Mỗi `pose(true)` chỉ giảm chuyển động, không thay `advance`. Nhánh tắt âm lượng cũng nằm trong hàm mô tả phản hồi, không nằm trong `commit`. Đó là hai điểm nên giữ khi chuyển sang engine: **đừng để renderer hoặc thiết bị âm thanh sở hữu kết quả gameplay**.

### 7.3. Những điều bộ kiểm tra chưa chứng minh

Bộ kiểm tra đã đối chiếu tư thế tại biên, phạm vi vị trí/tỷ lệ, tính liên tục số học, 67 cách chia bước, mọi thời điểm hủy nguyên từ 0 đến 239 ms, điều kiện đổi giữa chừng và token lặp. Nó chưa chứng minh chuyển động trông có trọng lượng, chữ đọc được ở mọi kích thước, âm thanh đồng bộ trên thiết bị thật hoặc người chơi nhận ra quyền hủy.

Các thuộc tính công khai của lớp là để bài dễ đọc và tạo lỗi có kiểm soát trong kiểm thử. Chúng không phải API chống sửa dữ liệu tùy ý. Trong dự án, đóng gói quyền ghi tài nguyên; không để một hệ thống bên ngoài đặt mực thành số âm hoặc sửa `active.elapsed` mà vẫn mong bất biến được giữ.

## 8. Đưa thiết kế vào engine mà không tạo hai nguồn sự thật

### 8.1. Phân lớp đối tượng

Một cấu trúc hợp lý cho máy đóng dấu gồm:

- Gốc mô phỏng: giữ định danh máy, mục tiêu, trạng thái hành động và quyền tương tác.
- Gốc trình bày: nhận `headY`, tỷ lệ và trạng thái chữ, không điều khiển collider gameplay.
- Bộ phát phản hồi: nhận sự kiện có định danh, điều phối âm thanh và hiệu ứng tùy ngân sách.
- Dữ liệu thế giới: kiểm tra/ghi trạng thái nhãn và mực.

Không đặt cả bộ điều khiển nhân vật, tween và animation clip cùng ghi một transform. Với đồ vật chỉ mang tính trình bày, có thể để clip ghi gốc trình bày; với phần có va chạm thực sự, vị trí mô phỏng phải theo hợp đồng vật lý riêng. Nếu hình ảnh và collider khác nhau, người chơi phải vẫn hiểu đúng vùng tương tác.

### 8.2. Hai cách đồng bộ timeline có thể chọn

**Mô phỏng dẫn, hoạt ảnh theo:** mốc của hành động thuộc timeline mô phỏng như ví dụ. Renderer lấy tiến độ từ hành động và điều khiển clip/tween hoặc lấy mẫu thủ công. Cách này giúp kết quả không phụ thuộc culling của renderer, nhưng đòi dữ liệu clip phù hợp thời lượng và một điểm xuất bản cấu hình rõ ràng.

**Clip dẫn, callback yêu cầu mô phỏng:** marker trong clip gửi một yêu cầu có token tới lớp luật chơi; thế giới vẫn xác nhận điều kiện và chống lặp. Cách này thuận tiện cho chỉnh sửa bằng mắt, nhưng phải kiểm tra callback khi seek, blend, pause, culling, chuyển clip và giải phóng đối tượng. Một callback trang trí bị bỏ khi render không được làm mất kết quả quan trọng.

Chọn một chủ sở hữu mốc xác nhận. Nếu dùng clip dẫn, đừng đồng thời giữ bộ đếm mô phỏng tự commit cùng một thời điểm rồi coi việc gọi lặp là bình thường. Chống lặp là hàng rào lỗi, không phải giấy phép tạo hai nguồn sự thật. Nếu cần một cơ chế dự phòng, ghi rõ ai có quyền chốt, ai chỉ phát hiện quá hạn và cách phục hồi đã được kiểm thử.

### 8.3. Lưu ý cụ thể với Godot

Tài liệu [AnimationPlayer](https://docs.godotengine.org/en/4.5/classes/class_animationplayer.html) mô tả công cụ phát hoạt ảnh theo track; tài liệu [các loại track](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_track_types.html) có Call Method Track để gọi phương thức ở mốc trên timeline. Các lời gọi dạng này không được thực thi khi xem trước trong editor theo mô tả của tài liệu phiên bản này. Vì vậy, xem được tư thế đúng trong editor không có nghĩa luồng xác nhận gameplay đã được kiểm thử.

Nếu chọn mô phỏng dẫn, có thể author hình bằng AnimationPlayer rồi đưa tiến độ về một nguồn thời gian đã chọn, nhưng phải kiểm tra chính xác API lấy mẫu và quy tắc sự kiện của phiên bản đang dùng. Không vừa tăng thời gian thủ công vừa để player tự chạy rồi suy ra nó sẽ trùng nhịp. Nếu dùng Tween cho gốc trình bày, giữ tham chiếu để hủy/thay thế có chủ đích và tránh tween mới tranh cùng thuộc tính với tween cũ. [Tài liệu Tween](https://docs.godotengine.org/en/4.5/classes/class_tween.html) giải thích chuỗi tween, nội suy và vòng đời; các tiện ích đó không thay thiết kế quyền ghi.

Các khái niệm trên không phải hướng dẫn bấm từng nút đã được chạy trong engine. Khi triển khai, khóa phiên bản, ghi cấu hình callback/process và thử trong scene nhỏ trước khi nối vào trò chơi chính.

### 8.4. Pause, thay tốc độ, chuyển cảnh và tải lại

**Pause:** xác định đồng hồ hành động có dừng không. Nếu dừng, quyền hủy và hiển thị nút cũng phải nhất quán. UI pause có thể chạy bằng đồng hồ khác; không vì UI đang tween mà tiếp tục trừ mực trong thế giới đã tạm dừng.

**Thay tốc độ:** ví dụ dùng thời gian hành động được cấp từ bên ngoài, không tự nhân tốc độ. Nếu thêm hệ số tốc độ, tích phân quãng thời gian được hưởng mỗi hệ số, không lấy tổng thời gian thực đã qua nhân hệ số hiện tại. Đổi tốc độ từ 1 sang 2 ở giữa hành động không được làm lùi hoặc nhảy mốc một cách không giải thích được.

**Chuyển cảnh:** quy định hành động bị hủy trước tiếp xúc hay tiếp tục ở thế giới nền. Nếu đã xác nhận, trạng thái nhãn phải sống trong dữ liệu thế giới chứ không chỉ trên sprite sắp bị xóa. Phản hồi của scene cũ không được tác động nhầm máy mới tái sử dụng cùng tên node.

**Tải lại:** không lưu mỗi tên clip. Muốn tiếp tục hành động, phải lưu trạng thái luật chơi, định danh yêu cầu, thời gian/pha, kết quả đã chốt và các dữ liệu cần thiết khác. Nếu thiết kế chọn kết thúc/hủy hành động khi lưu, hãy nêu quy tắc này rõ; không tự tái chạy toàn bộ clip sau load và trừ mực lần hai.

## 9. Đánh giá cảm giác bằng câu hỏi cụ thể

### 9.1. Ba độ trễ không được gộp

Ghi riêng các mốc:

1. Lúc hệ thống nhận lệnh hợp lệ.
2. Lúc người chơi thấy tín hiệu đã tiếp nhận.
3. Lúc kết quả được xác nhận và thông tin kết quả đến màn hình.
4. Lúc được thực hiện lệnh tiếp theo.

Trong mô hình, thời gian từ nhận đến xác nhận là 240 ms và đến sẵn sàng là 640 ms. Mô hình không đo độ trễ thiết bị nhập, hàng đợi render, màn hình hay loa. Muốn biết phản hồi đầu-cuối trên máy thật cần đo các thành phần đó hoặc dùng phép quan sát phù hợp. Không quảng cáo “độ trễ bằng 0” chỉ vì một callback được gọi ngay trong vòng lặp.

### 9.2. Thay một yếu tố, giữ các yếu tố còn lại

Bắt đầu với bản tối thiểu chỉ có tư thế và chữ. Thử riêng:

- Giữ thời lượng, đổi đường cong đoạn hạ: người xem có đọc rõ tiếp xúc hơn không?
- Giữ mốc xác nhận, bỏ co giãn: người xem có hiểu kết quả kém đi hay chỉ thấy bớt trang trí?
- Giữ tổng thời gian, đưa mốc xác nhận sớm hơn: cảm giác nhận kết quả có đổi nhưng khả năng thao tác tiếp có giữ nguyên không?
- Giữ gameplay, tắt âm: kết quả thành công/thất bại có còn phân biệt được?
- Giữ mọi luật, bật giảm chuyển động: người chơi có còn biết trạng thái chờ và sẵn sàng không?

Không dùng một so sánh đồng thời đổi độ dài, âm lượng, màu, góc camera và đường cong để kết luận nguyên nhân duy nhất là “thêm squash”. Số liệu thử nghiệm nhỏ chỉ mô tả nhóm thử đó; ghi điều kiện và tránh suy rộng thành chuẩn phổ quát.

### 9.3. Tình huống cần thử chủ động

Đưa vào danh sách kiểm thử: nhấn liên tục, nhấn khi gần kết thúc, hủy ở 239 ms, hủy ở 240 ms sau xác nhận, mất mục tiêu trước tiếp xúc, hết mực do nơi khác, bước thời gian lớn, giảm tốc độ dựng hình, tắt âm và chuyển tùy chọn chuyển động giữa hành động. Nếu có chuyển cảnh/load, kiểm thử chính những nhánh ấy thay vì giả định node được giải phóng là mọi việc đã kết thúc đúng.

Thử nghiệm với người tham gia phải tự nguyện, cho họ đổi hoặc tắt hiệu ứng và dừng khi muốn. Không cần làm rung mạnh hoặc tăng chớp để cố gây khó chịu rồi mới đánh giá. Quan sát xem họ hiểu trạng thái và quyền thao tác, không gán kết luận y khoa từ phản ứng của họ.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa hoặc phép kiểm chứng |
|---|---|---|
| Hạ xong nhưng nhãn chưa có dấu | Logic phụ thuộc ảnh tại đúng 240 ms | Dùng khoảng vượt mốc; thử bước 233 → 250 ms |
| Một lần nhấn mất hai đơn vị mực | Clip và bộ đếm cùng commit, hoặc callback lặp | Chọn một chủ sở hữu; log actionId và chống lặp tại dữ liệu thế giới |
| Tắt hoạt ảnh thì không đóng được dấu | Kết quả nằm trong renderer hoặc mẫu tư thế | Chạy mô phỏng không gọi `pose`; kết quả phải không đổi |
| Âm thành công phát dù hết mực | Phát phản hồi trước khi đọc kết quả xác nhận | Ánh xạ từ `committed`/`rejected`, không từ tư thế chạm đơn thuần |
| Hủy xong vẫn xuất hiện dấu | Nhánh hủy tiếp tục đi qua mốc cũ | Chuyển sang timeline trả về riêng và vô hiệu hóa mốc xác nhận cũ |
| Hủy sau thành công tự hoàn mực | Hủy bị dùng lẫn với hoàn tác | Từ chối sau mốc chốt; thiết kế lệnh hoàn tác riêng nếu cần |
| Máy giật về khi hủy | Trở về từ keyframe giả định thay vì tư thế hiện tại | Lấy mẫu tư thế tại lúc hủy rồi blend về gốc |
| Nút nhìn sẵn sàng nhưng nhấn bị bỏ | UI và luật mở khóa khác nhau | Lấy trạng thái sẵn sàng từ chủ sở hữu hành động, không từ opacity |
| Bật giảm chuyển động làm nhanh gấp đôi | Rút thời lượng mô phỏng thay vì bỏ trang trí | So timeline và tài nguyên ở hai chế độ; giữ cùng mốc gameplay |
| Trễ một nhịp ở bước dài | Các mốc sau không được xử lý cùng bước | Xử lý toàn bộ mốc vượt qua theo thứ tự, không dùng chuỗi `else if` |
| Vật thể giật liên tục | Hai animation/tween cùng ghi transform | Tách gốc trình bày, hủy chủ sở hữu cũ, chỉ một nơi ghi mỗi kênh |
| Sau tải lại bị đóng lần hai | Lưu hình nhưng không lưu định danh/kết quả | Xác định mô hình lưu dữ liệu và hành động; kiểm thử tại trước/sau mốc chốt |
| Nhiều âm cũ phát dồn sau hitch | Hàng đợi không có tuổi thọ hiệu ứng | Giữ kết quả bền, loại trang trí quá hạn theo đồng hồ chung |
| Tăng co giãn nhưng vẫn thấy chậm | Nguyên nhân là thời gian đến kết quả hoặc mở khóa | Đo riêng ba độ trễ; không che vấn đề thời gian bằng thêm hiệu ứng |

## 11. Bài thực hành

Các bài độc lập, không cộng dồn thay đổi giữa các bài. Khi dùng mã thực hành, bắt đầu từ bản gốc trừ khi đề nói khác. Nộp kết quả số hoặc chuỗi sự kiện cùng lý do, không chỉ một ảnh đẹp.

### Bài 1. Đọc đúng timeline và đường cong

Với T gốc, tìm pha, `headY`, `scaleX`, `scaleY` tại 180, 210, 240, 260, 280 và 460 ms. Cho biết nhãn đã được xác nhận ở những thời điểm nào nếu lệnh thành công. Tính tổng thời gian được phép hủy và thời gian từ xác nhận đến sẵn sàng. Làm tròn không quá ba chữ số thập phân nếu cần.

### Bài 2. Sự kiện khi không có ảnh ở điểm chạm

Nhận lệnh hợp lệ tại 0. Gọi lần lượt `advance(100)`, `advance(133)`, `advance(67)`, `advance(340)`, `advance(0)`. Ghi thời gian hành động sau mỗi lần, các sự kiện mới xuất hiện trong mỗi lần và số mực cuối cùng nếu ban đầu bằng 3. Không gọi hủy và không đổi thế giới. Giải thích vì sao `else if` giữa kiểm tra mốc tiếp xúc và mốc rời nhãn có thể sai ở lần thứ ba.

### Bài 3. Hai thứ tự tại biên hủy

Hai thế giới độc lập đều bắt đầu với 3 mực và nhãn mới. Cùng nhận lệnh rồi `advance(239)`.

- Ca A: gọi `cancel()`, sau đó `advance(1)` rồi `advance(119)`.
- Ca B: gọi `advance(1)`, sau đó `cancel()`, rồi `advance(400)`.

Với mỗi ca, nêu giá trị trả về của hủy, mực cuối, trạng thái nhãn, chuỗi loại sự kiện và thời gian cục bộ của sự kiện `ready`. Xác định thời điểm máy lại có thể nhận lệnh hợp lệ cho một nhãn khác.

### Bài 4. Điều kiện đổi và token lặp

Một thế giới có hai nhãn `pot-7`, `pot-8`, ba mực; bộ điều khiển `pressA` nhận lệnh với `pot-7`. Sau `advance(100)`, một hệ thống khác đặt `pot-7.enabled = false`. Sau đó tiến thêm 200 ms.

1. Sự kiện kết quả gì xuất hiện, lý do gì và còn bao nhiêu mực?
2. Bật lại nhãn. Gọi lại `world.commit` với chính token của hành động cũ, kết quả có được phép đổi sang thành công không?
3. Sau khi hành động cũ sẵn sàng, nhận một lệnh mới cho cùng nhãn, để nó tới tiếp xúc: mực còn bao nhiêu nếu không có thay đổi khác?
4. Vì sao chỉ dùng mã nhãn làm khóa chống lặp sẽ cản hành vi hợp lệ trong một trò chơi cho phép thay nhãn hoặc tái sử dụng nhãn sau này?

### Bài 5. Đổi thời gian nhưng không nói mơ hồ “nhanh hơn”

Thiết kế một cấu hình mới độc lập có tổng 640 ms: chuẩn bị 120 ms, hạ 50 ms, tiếp xúc 30 ms, hồi phục phần còn lại. Giữ quy tắc xác nhận ở đầu tiếp xúc và chỉ mở khóa khi kết thúc.

Tính bốn biên pha, phần hồi phục, mức giảm độ trễ tới xác nhận so với bản gốc và mức thay đổi thời gian tới sẵn sàng. Nếu thay cấu hình trong mã, liệt kê các bất biến và bài kiểm thử phải cập nhật; không chỉ thay số 240 trong một điều kiện. Nêu một rủi ro về cảm giác nếu thời gian tiếp xúc quá khó nhìn ở tần số dựng hình thấp.

### Bài 6. Phản hồi tối thiểu và giảm chuyển động

Từ bản gốc, viết bảng cho bốn kết quả `started`, `committed`, `rejected`, `cancelled`. Mỗi hàng phải có thông tin bắt buộc, một cách biểu đạt không dựa riêng vào âm hoặc màu và các chuyển động trang trí được bỏ khi bật giảm chuyển động. Sau đó mô tả một phép kiểm thử tự động để chứng minh hai cấu hình trình bày có cùng mực, kết quả nhãn và timeline gameplay khi đều `advance(640)`.

Không yêu cầu render hoặc tổ chức thử nghiệm với người tham gia để hoàn thành bài. Nếu triển khai hình ảnh, ghi riêng điều đã thử bằng số và điều đã quan sát trên màn hình.

<details>
<summary>Gợi ý và kết quả tự đối chiếu bài tập</summary>

**Bài 1.** Tại 180 ms: pha `travel`, y = −6, tỷ lệ 1/1, chưa xác nhận. Tại 210 ms: `travel`, y = 0, tỷ lệ 1/1, chưa xác nhận. Tại 240 ms: `contact`, y = 18, tỷ lệ 1/1, đã xác nhận. Tại 260 ms: `contact`, y = 18, tỷ lệ 1,06/0,94, đã xác nhận. Tại 280 ms: `recovery`, y = 18, tỷ lệ 1/1, đã xác nhận. Tại 460 ms: `recovery`, u = 0,5, y = 18 × (1 − 0,875) = 2,25, tỷ lệ 1/1, đã xác nhận. Quyền hủy thuộc khoảng [0, 240) ms; khoảng từ xác nhận đến sẵn sàng dài 400 ms. Tại 240 sau xử lý mốc, không còn quyền hủy.

**Bài 2.** Thời gian lần lượt 100, 233, 300, 640, rồi vẫn rảnh. `started@0` đã có lúc nhận lệnh. Hai bước đầu không thêm mốc. Bước 233 → 300 thêm `committed@240` rồi `released@280`. Bước tới 640 thêm `ready@640`. Bước 0 không thêm gì. Mực bằng 2. Nếu kiểm tra thứ hai nằm trong `else if`, việc mốc 240 đúng có thể ngăn kiểm tra mốc 280 trong cùng bước; bước sau bắt đầu ở 300 và không còn vượt 280 nữa.

**Bài 3.** A: `cancel()` trả true; đi vào trả về riêng, không xác nhận; mực 3, nhãn chưa đóng. Chuỗi là `started`, `cancelled`, `ready`; `ready.atMs = 239 + 120 = 359`. Sau tổng 120 ms kể từ hủy, máy nhận lệnh mới được. B: cập nhật tới 240 chốt thành công trước; `cancel()` trả false, mực 2, nhãn đã đóng. Chuỗi `started`, `committed`, `released`, `ready`; ready ở 640 ms. Khoảng 400 ms còn lại là phần tiếp xúc còn lại cộng hồi phục, không phải một hành động hủy.

**Bài 4.** 1: `rejected` với `disabled-sheet`, mực vẫn 3. 2: token cũ trả lại thất bại đã chốt; bật nhãn lại không biến một retry thành hành động mới. 3: token mới có thể thành công, mực còn 2. 4: danh tính nhãn và danh tính yêu cầu khác nhau. Một nhãn có thể trải qua nhiều yêu cầu hợp lệ ở các thời điểm khác nhau theo luật; khóa theo nhãn sẽ gộp chúng sai. Ngược lại, đổi token vô hạn cho cùng callback lỗi cũng làm mất ý nghĩa chống lặp.

**Bài 5.** Các biên là 120, 170, 200, 640 ms; hồi phục 440 ms. Xác nhận sớm hơn 70 ms; thời gian sẵn sàng không đổi. Cập nhật định nghĩa thời gian, mẫu tư thế, pha, điểm hủy, sự kiện và các giá trị kỳ vọng ở biên. Kiểm tra thứ tự biên tăng chặt, tổng đúng, tư thế nối liên tục, không lặp kết quả, nhánh hủy và ảnh hưởng chia bước. Tiếp xúc 30 ms có thể được hiển thị rất ít ảnh hoặc bị bỏ qua trong hitch; giữ thông tin kết quả bền, không dựa vào riêng tư thế ngắn ấy.

**Bài 6.** Ví dụ hợp lệ: `started` có chữ “Đang đóng dấu”; `committed` có dấu bền và “Đã đóng dấu”; `rejected` có biểu tượng khác hình cùng lý do ngắn; `cancelled` có chữ “Đã hủy” và nhãn không đổi. Bỏ vòng chuyển động, co giãn và chuyển vị trang trí; không bỏ thông tin trạng thái. Tạo hai thế giới giống nhau, hai bộ điều khiển với tiền tố riêng trong từng thế giới; một bên đọc `pose(false)`, một bên `pose(true)`, cùng tiến 640 ms. So trạng thái nhãn, mực, loại sự kiện và `atMs`; không so ID nguyên văn nếu tiền tố khác. Tắt âm lượng ở lớp phản hồi rồi đối chiếu các kết quả mô phỏng tương tự. Đây chưa phải kiểm thử khả năng đọc trên màn hình.

</details>

## 12. Câu hỏi tự kiểm tra

Hãy tự giải thích bằng ví dụ của bài, không chỉ nhớ thuật ngữ:

1. Vì sao một dấu xác nhận tĩnh có thể quan trọng hơn co giãn đầu dấu?
2. Một animation event tại 240 ms đã đủ bảo đảm chỉ trừ mực một lần chưa? Cần biết thêm những gì?
3. Tại sao hủy sau xác nhận không được âm thầm làm hoàn tác?
4. Vì sao thử nhiều cách chia bước có ích nhưng không chứng minh chất lượng chuyển động hiển thị?
5. Nếu bật giảm chuyển động làm thay số mực, bạn sẽ tìm lỗi ở ranh giới nào trước?
6. Nếu người chơi thấy chậm nhưng kết quả đã xuất hiện sớm, cần đo thêm thời điểm nào?
7. Tại sao dùng token giống nhau sau khi tái tạo controller có thể gây lỗi dù bộ đếm trong mỗi controller đều tăng?
8. Một lần cập nhật vượt hết hành động có cần phát lại toàn bộ ảnh chuẩn bị để “không mất nội dung” không?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Thông tin kết quả phải còn sau chuyển động.** Dấu tĩnh và nhãn chữ xác nhận trạng thái thật kể cả khi một bước dài làm mất ảnh tiếp xúc hoặc người chơi giảm chuyển động. Co giãn chỉ hỗ trợ cảm giác và không thay thông tin bền ấy.
2. **Một callback chưa đủ bảo đảm chỉ ghi một lần.** Cần biết ai có quyền xác nhận, callback có lặp khi seek/blend hay không, token nào nhận diện yêu cầu và dữ liệu thế giới xử lý retry thế nào. Trong demo, khoảng vượt mốc hạn chế phát lặp còn ledger trả lại kết quả đã chốt; cả hai chưa tạo bảo đảm bền qua sự cố hoặc mạng.
3. **Hủy và hoàn tác là hai lệnh khác nhau.** Hủy trước xác nhận tránh tạo kết quả; sau xác nhận, nhãn và mực đã đổi. Muốn đảo lại phải định nghĩa hoàn tác với điều kiện, quyền và phản hồi riêng, không dùng nhánh hủy để âm thầm sửa lịch sử.
4. **Kiểm thử chia bước đối chiếu dữ liệu, không quan sát thiết bị.** Cùng sự kiện, tài nguyên và tư thế số không chứng minh có ảnh tại điểm chạm, chữ đủ rõ hoặc âm phát đúng lúc trên loa. Những phần ấy cần kiểm thử tích hợp và quan sát riêng.
5. **Kiểm tra ranh giới mô phỏng–trình bày trước.** So ca không gọi pose, gọi pose thường và gọi pose giảm chuyển động với cùng chuỗi advance. Nếu tài nguyên khác nhau, renderer có thể đang ghi thế giới hoặc tùy chọn trình bày đã sửa đồng hồ/mốc luật chơi; sửa quyền ghi hoặc nguồn thời gian thay vì bù mực trong giao diện.
6. **Đo thêm lúc mở khóa và lúc nhận lệnh tiếp theo.** Kết quả sớm nhưng ready muộn vẫn có thể tạo cảm giác phải chờ. Cũng đối chiếu lúc tiếp nhận đầu vào với tín hiệu xác nhận đã nhận, không kết luận chỉ từ thời điểm committed hoặc thêm hiệu ứng để che độ trễ.
7. **Bộ đếm cục bộ không bảo đảm duy nhất qua vòng đời.** Controller mới có thể dùng lại tiền tố và số 1 trong cùng ledger, nên yêu cầu mới bị nhận thành retry của yêu cầu cũ hoặc va vào mục tiêu khác. Cần định danh phiên/chủ sở hữu duy nhất hoặc phục hồi đúng bộ đếm cùng sổ kết quả theo mô hình lưu trữ.
8. **Không phát lại mọi ảnh để đuổi theo quá khứ.** Xử lý đủ các mốc logic đã vượt, giữ kết quả bền và lấy mẫu tư thế hiện tại. Có thể bỏ hiệu ứng trang trí quá cũ theo chính sách; phát lại toàn bộ chuẩn bị sau khi nhãn đã đổi làm phản hồi đi sau và sai quan hệ nhân quả.

</details>

Để áp dụng vào nguyên mẫu riêng, trước hết viết trên một trang: hành động đang truyền đạt điều gì, ai xác nhận kết quả, mốc nào được hủy, khi nào nhận lệnh mới và điều gì còn đọc được khi tắt hiệu ứng. Sau đó mới chọn clip, tween hoặc đường cong. Nếu chưa trả lời được các câu hỏi ấy, thêm nhiều hiệu ứng thường chỉ làm lỗi khó thấy hơn.

## 13. Checklist nghiệm thu

- [ ] Ghi rõ bốn biên 180, 240, 280 và 640 ms cùng đơn vị, chiều tiến thời gian và quy tắc khoảng nửa kín.
- [ ] Đối chiếu mốc xác nhận dữ liệu với đầu tiếp xúc; phân biệt nó với ảnh render, âm thực tế và thời điểm ready.
- [ ] Xác định đúng một chủ sở hữu mốc gameplay và một nơi ghi trạng thái nhãn, tài nguyên.
- [ ] Kiểm thử bước 233 → 300 ms và bước 0 → 640 ms; mọi mốc logic xuất hiện đúng thứ tự, không mất hoặc lặp.
- [ ] Kiểm thử advance bằng 0, số âm, số không hữu hạn và số ngoài miền nguyên an toàn; ca bị từ chối không đổi trạng thái.
- [ ] Kiểm thử hủy trước 240 ms và hủy sau cập nhật tới đúng 240 ms; chỉ ca đầu được hủy và không trừ mực.
- [ ] Vô hiệu hóa, xóa nhãn hoặc dùng hết mực trước tiếp xúc; kết quả từ chối không tạo tài nguyên âm hay phản hồi thành công.
- [ ] Gửi lại cùng token; kết quả đã chốt không đổi và không trừ thêm mực, kể cả khi điều kiện thế giới được khôi phục.
- [ ] Kiểm tra tiền tố yêu cầu không bị dùng lại sai sau tạo lại controller, chuyển cảnh hoặc tải trạng thái.
- [ ] Chạy cùng timeline không gọi pose, với pose thường và pose giảm chuyển động; nhãn, mực, quyền hủy và ready phải giống nhau.
- [ ] Tắt âm và chuyển động trang trí; thông tin đang xử lý, thành công, từ chối và hủy vẫn có biểu đạt không chỉ dựa vào màu.
- [ ] Tách kết quả test số khỏi quan sát hình/âm trên thiết bị; ghi rõ phần engine, lưu trạng thái và trải nghiệm chưa được kiểm thử.

## 14. Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu khi soạn bài. Chúng hỗ trợ khái niệm công cụ hoặc nguyên tắc tiếp cận; không xác nhận các thời lượng, đường cong, chương trình hoặc dữ liệu máy đóng dấu tự xây dựng trong bài. Khóa phiên bản engine của dự án trước khi sao chép cách cấu hình.

1. [Godot 4.5 — Introduction to the animation features](https://docs.godotengine.org/en/4.5/tutorials/animation/introduction.html): keyframe, timeline và nội suy thuộc tính; dùng để nối thiết kế thời gian với công cụ authoring.
2. [Godot 4.5 — Animation Track types](https://docs.godotengine.org/en/4.5/tutorials/animation/animation_track_types.html): phân biệt track thuộc tính và Call Method Track, cùng giới hạn gọi phương thức khi xem trước.
3. [Godot 4.5 — AnimationPlayer](https://docs.godotengine.org/en/4.5/classes/class_animationplayer.html): công cụ phát clip và các thao tác thời gian; đọc đúng API tương ứng phiên bản triển khai.
4. [Godot 4.5 — Tween](https://docs.godotengine.org/en/4.5/classes/class_tween.html): nội suy bằng mã, chuỗi và vòng đời tween; không thay thế hợp đồng xác nhận gameplay.
5. [W3C WAI — Understanding SC 2.3.3: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html): bối cảnh web cho khả năng kiểm soát chuyển động không thiết yếu do tương tác, không phải chứng nhận cho một trò chơi.
6. [W3C WAI — Technique C39](https://www.w3.org/WAI/WCAG22/Techniques/css/C39.html): đáp ứng tùy chọn giảm chuyển động bằng media query cho nội dung CSS; trò chơi canvas/engine cần tự nối tùy chọn tới lớp trình bày.
