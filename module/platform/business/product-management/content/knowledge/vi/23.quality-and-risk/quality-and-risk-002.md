# Đánh giá rủi ro theo xác suất, mức độ ảnh hưởng và khả năng phát hiện

> **Trọng tâm bài học:** Chấm xác suất P, mức độ ảnh hưởng I và điểm khó phát hiện D cho cùng một kịch bản, cùng phạm vi để chọn hành động giảm rủi ro có căn cứ. **Nguyên tắc cốt lõi:** RPN chỉ hỗ trợ thảo luận; hậu quả nghiêm trọng, bằng chứng kiểm soát và thẩm quyền chấp nhận phải được xem riêng trước quyết định ra mắt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết một kịch bản rủi ro theo nguyên nhân, sự kiện, đối tượng, hậu quả và phạm vi thời gian.
- Chấm và giải thích P, I, D bằng thang điểm có cùng chiều bất lợi, chỉ rõ bằng chứng và độ bất định.
- Tính RPN, phân tích trường hợp bằng điểm hoặc I cao và tránh diễn giải tích điểm như thiệt hại kỳ vọng.
- Phân biệt điểm hiện tại, mục tiêu dự kiến và điểm còn lại đã được kiểm chứng cho từng biện pháp.
- Lập hồ sơ quyết định có người phụ trách, hạn, tiêu chí nghiệm thu, điều kiện dừng và mốc đánh giá lại.

Một nhóm sản phẩm không thể xử lý mọi rủi ro cùng lúc. Nếu chỉ hỏi “điều gì dễ xảy ra nhất?”, nhóm có thể bỏ qua sự cố hiếm nhưng gây thiệt hại nghiêm trọng. Nếu chỉ hỏi “điều gì nguy hiểm nhất?”, nhóm có thể dành toàn bộ nguồn lực cho một kịch bản thiếu căn cứ. Nếu chỉ tin vào hệ thống giám sát, nhóm có thể nhầm việc nhìn thấy sự cố với việc ngăn thiệt hại.

Đánh giá theo **xác suất, mức độ ảnh hưởng và khả năng phát hiện** giúp Product Manager cùng thiết kế, kỹ thuật, vận hành và các bên liên quan tạo một ngôn ngữ chung để quyết định. Kết quả cần dẫn tới hành động: kiểm chứng thêm giả thuyết, thay đổi thiết kế, bổ sung kiểm soát, thu hẹp phạm vi ra mắt hoặc chấp nhận phần rủi ro còn lại có điều kiện. Bảng điểm không thay thế trách nhiệm ra quyết định.

## 1. Viết đúng rủi ro trước khi chấm điểm

### 1.1. Phân biệt rủi ro, vấn đề và giả định

- **Rủi ro:** một sự kiện hoặc tình huống chưa chắc xảy ra, có thể ảnh hưởng đến mục tiêu sản phẩm.
- **Vấn đề hiện hữu:** điều đã xảy ra hoặc đang xảy ra, cần được xử lý chứ không chỉ ghi vào danh sách theo dõi.
- **Giả định:** điều nhóm đang coi là đúng để đưa ra quyết định nhưng chưa có đủ bằng chứng.

Ví dụ, “người dùng không hiểu quyền chia sẻ mới” là mô tả còn mơ hồ. Nếu thử nghiệm đã cho thấy nhiều người hiểu sai, đó là một vấn đề đã được quan sát. Nếu nhóm chưa thử nghiệm, “người dùng sẽ hiểu đúng quyền chia sẻ” là một giả định; rủi ro có thể là họ vô tình cấp quyền rộng hơn mong muốn và làm lộ tài liệu.

Một vấn đề đã xảy ra vẫn có thể sinh ra rủi ro tiếp theo. Khi lỗi đồng bộ đã được xác nhận, rủi ro cần đánh giá có thể là lỗi tiếp tục ảnh hưởng đến người dùng mới, lan rộng hoặc gây mất dữ liệu trước khi bản sửa được triển khai.

### 1.2. Dùng cấu trúc nguyên nhân – sự kiện – hậu quả

Một câu rủi ro tốt có thể viết như sau:

> Do **[điều kiện hoặc nguyên nhân]**, **[sự kiện không mong muốn]** có thể xảy ra với **[nhóm người dùng hoặc quy trình]**, dẫn đến **[hậu quả đối với mục tiêu]** trong **[phạm vi thời gian]**.

Ví dụ minh họa:

> Do màn hình chia sẻ mặc định chọn phạm vi rộng và chưa có bước xác nhận dễ hiểu, chủ dự án có thể cấp quyền xem nhầm cho người ngoài nhóm trong đợt ra mắt đầu tiên, khiến thông tin dự án bị truy cập ngoài ý muốn.

Câu này giúp nhóm biết cần đánh giá điều gì. “Rủi ro bảo mật cao”, “chất lượng kém” hoặc “ra mắt thất bại” quá rộng để chấm điểm nhất quán.

**Không gộp nhiều chuỗi hậu quả khác nhau vào một dòng.** Lỗi xuất báo cáo sai số và lỗi xuất báo cáo chậm có thể cùng nằm trong một tính năng nhưng cần kiểm soát khác nhau. Chỉ gộp khi nguyên nhân, hậu quả và cách xử lý đủ tương đồng.

## 2. Ba chiều đánh giá trả lời ba câu hỏi khác nhau

| Chiều đánh giá | Câu hỏi cần trả lời | Điểm dễ nhầm |
|---|---|---|
| Xác suất, ký hiệu P | Trong phạm vi đã chọn, sự kiện có khả năng xảy ra đến đâu? | Lẫn giữa khả năng xảy ra với mức độ lo lắng hoặc số người bị ảnh hưởng |
| Mức độ ảnh hưởng, ký hiệu I | Nếu sự kiện xảy ra, hậu quả nghiêm trọng đến đâu? | Chỉ tính doanh thu, bỏ qua quyền lợi người dùng, dữ liệu hoặc khả năng khôi phục |
| Khả năng phát hiện, biểu diễn bằng điểm khó phát hiện D | Các kiểm soát hiện có có phát hiện và tạo cơ hội chặn trước hậu quả cần tránh không? | Coi mọi cảnh báo sau khi thiệt hại xảy ra là phát hiện tốt |

Trong bài này, **P, I và D đều tăng theo chiều bất lợi**: xác suất cao hơn, ảnh hưởng nặng hơn và khó phát hiện hơn thì điểm cao hơn. Riêng D phải được ghi rõ là **điểm khó phát hiện**, dù tên chiều đánh giá là khả năng phát hiện.

Một số nhóm có thể dùng thang “khả năng phát hiện tốt” với điểm cao là tốt. Cách đó không sai nếu nhất quán, nhưng không được đưa trực tiếp vào công thức tích điểm dưới đây: khi đó phép tính sẽ vô tình ưu tiên rủi ro dễ phát hiện hơn.

### 2.1. Xác suất không tồn tại ngoài ngữ cảnh

“Xác suất lỗi là 2%” chưa đủ rõ. Đó là 2% mỗi giao dịch, mỗi người dùng, mỗi ngày hay khả năng có ít nhất một lỗi trong toàn bộ đợt ra mắt?

Cần chốt đồng thời:

1. **Sự kiện:** tính điều gì là một lần xảy ra?
2. **Đơn vị:** một thao tác, một tài khoản, một tổ chức hay toàn bộ đợt triển khai?
3. **Thời gian:** một phiên, bốn tuần hay một quý?
4. **Mức tiếp xúc:** bao nhiêu người dùng hoặc lượt thực hiện tính năng?
5. **Điều kiện vận hành:** đang xét bản nào, quy mô nào và các kiểm soát nào đang có hiệu lực?

Một lỗi hiếm trên mỗi thao tác vẫn có thể xuất hiện thường xuyên khi sản phẩm có lượng sử dụng lớn. Ngược lại, kết quả từ một nhóm thử nghiệm nhỏ chưa chắc đại diện cho nhóm người dùng mới hoặc điều kiện vận hành mới.

### 2.2. Ảnh hưởng phải gắn với một kịch bản cụ thể

Ảnh hưởng có thể bao gồm:

- Người dùng không hoàn thành công việc quan trọng hoặc phải làm lại.
- Mất, sai lệch hoặc truy cập ngoài ý muốn đối với dữ liệu.
- Thiệt hại tài chính, gián đoạn hoạt động hoặc vi phạm cam kết.
- Mất niềm tin, tăng khiếu nại, giảm khả năng tiếp tục sử dụng sản phẩm.
- Gánh nặng hỗ trợ, khôi phục hoặc xử lý sự cố cho đội ngũ.

Chấm mức ảnh hưởng cho **kịch bản đáng tin cậy đã mô tả**, không cho mọi hậu quả có thể tưởng tượng. Với tình huống nghiêm trọng nhưng còn thiếu dữ kiện, ghi rõ cơ sở và nhờ người có chuyên môn đánh giá thay vì tự hạ mức ảnh hưởng vì chưa thấy sự cố trước đây.

Không lấy trung bình các chiều để làm nhẹ một hậu quả đặc biệt nghiêm trọng. Nếu nguy cơ liên quan đến quyền riêng tư hoặc mất dữ liệu không thể khôi phục, việc tác động doanh thu ngắn hạn nhỏ không làm rủi ro đó trở nên nhẹ.

### 2.3. Phát hiện tốt phải đủ sớm để hành động

Cần chỉ ra chuỗi kiểm soát:

```mermaid
flowchart TD
    A["Dấu hiệu lỗi xuất hiện"] --> B["Kiểm soát quan sát được tín hiệu"]
    B --> C["Người hoặc hệ thống nhận biết"]
    C --> D["Quyết định cách can thiệp"]
    D --> E{"Còn đủ thời gian trước hậu quả?"}
    E -->|Có| F["Thực hiện hành động chặn đã kiểm chứng"]
    F --> G["Ngăn hoặc giới hạn hậu quả"]
    E -->|Không| H["Hậu quả đã xảy ra"]
    H --> I["Ứng phó và phục hồi; không coi là phát hiện sớm"]
```

Một nhật ký kỹ thuật chỉ hữu ích cho phát hiện sớm khi có cách đọc hoặc giám sát nó đúng lúc. Một cảnh báo gửi tới kênh không có người trực cũng không tạo ra khả năng phản ứng đáng tin cậy.

Ví dụ: phát hiện báo cáo sai **trước khi gửi cho khách hàng** khác với chỉ nhận ra sai số **sau khi khách hàng đã ra quyết định dựa vào báo cáo**. Tương tự, cảnh báo truy cập bất thường có thể giúp giới hạn sự cố tiếp diễn nhưng không thu hồi được thông tin đã bị xem.

## 3. Thiết kế thang điểm chung trước buổi đánh giá

Nhóm có thể dùng thang ba hoặc năm mức. Số mức không quan trọng bằng mô tả rõ ràng và cách áp dụng nhất quán. Các thang dưới đây là **quy ước minh họa phục vụ học tập**, không phải ngưỡng bắt buộc cho mọi tổ chức.

### 3.1. Thang xác suất P

Giả sử nhóm chọn sự kiện “có ít nhất một trường hợp thuộc kịch bản này trong bốn tuần đầu của đợt ra mắt với quy mô đã dự kiến”. Khi đủ cơ sở ước lượng, có thể dùng:

| P | Mức | Xác suất trong đúng phạm vi đã chọn |
|---|---|---|
| 1 | Rất thấp | Dưới 5% |
| 2 | Thấp | Từ 5% đến dưới 20% |
| 3 | Trung bình | Từ 20% đến dưới 40% |
| 4 | Cao | Từ 40% đến dưới 70% |
| 5 | Rất cao | Từ 70% trở lên |

Những khoảng này chỉ giúp nhóm quy đổi một ước lượng sang mức điểm. Chúng không tạo ra dữ liệu. Nếu chưa đủ bằng chứng để nói xác suất là 15% hay 45%, nên ghi khoảng ước lượng, mức tin cậy và điều cần kiểm chứng, thay vì chọn một con số đẹp.

Nguồn bằng chứng có thể là dữ liệu sự cố cũ, kết quả thử nghiệm, phân tích hành vi, thử tải hoặc quan sát cách người dùng thực hiện công việc. Phải ghi giới hạn chuyển giao: sự cố cũ có cùng loại người dùng, quy mô, phiên bản và cách sử dụng hay không?

**Chưa biết không đồng nghĩa với xác suất trung bình.** Khi thiếu dữ kiện, dùng nhãn “chưa đủ dữ liệu” hoặc khoảng P, và quyết định xem cần nghiên cứu thêm trước khi triển khai hay có thể giới hạn mức tiếp xúc để học an toàn hơn.

### 3.2. Thang mức độ ảnh hưởng I

| I | Mức | Mốc diễn giải minh họa |
|---|---|---|
| 1 | Không đáng kể | Bất tiện nhỏ; người dùng vẫn hoàn thành công việc, không cần khôi phục đáng kể |
| 2 | Nhẹ | Phải thao tác lại hoặc gặp gián đoạn ngắn; có cách xử lý thay thế đơn giản |
| 3 | Đáng kể | Một nhóm người dùng không hoàn thành luồng chính; cần hỗ trợ hoặc khôi phục có tổ chức |
| 4 | Nghiêm trọng | Công việc quan trọng bị gián đoạn lớn, dữ liệu sai đáng kể hoặc việc khôi phục khó khăn |
| 5 | Đặc biệt nghiêm trọng | Hậu quả đặc biệt nghiêm trọng, cần xét duyệt theo chính sách của tổ chức, chẳng hạn mất dữ liệu quan trọng không thể khôi phục hoặc lộ thông tin nhạy cảm |

Để dùng thực tế, nhóm cần bổ sung mốc phù hợp: số người hoặc tổ chức bị ảnh hưởng, thời gian gián đoạn, loại dữ liệu, khả năng khôi phục, chi phí và các nghĩa vụ liên quan. Không nên dùng cùng một mốc tiền tệ cho sản phẩm nhỏ và một dịch vụ có quy mô rất lớn mà không xem lại ý nghĩa.

Nếu nhiều kịch bản có phạm vi ảnh hưởng khác nhau, phải thống nhất: đang chấm hậu quả cho một trường hợp điển hình đáng tin cậy hay cho sự cố lan rộng. Không chấm P của một trường hợp đơn lẻ nhưng lại lấy I của kịch bản toàn hệ thống mà không mô tả mối liên hệ.

### 3.3. Thang điểm khó phát hiện D

| D | Mức | Kiểm soát hiện có trước hậu quả cần tránh |
|---|---|---|
| 1 | Rất dễ phát hiện | Có cơ chế phát hiện và chặn sớm đã được kiểm chứng, còn đủ thời gian xử lý |
| 2 | Khá dễ phát hiện | Có kiểm tra hoặc cảnh báo đáng tin cậy và người chịu trách nhiệm phản ứng; vẫn có khả năng bỏ sót |
| 3 | Trung bình | Chỉ phát hiện được một phần, phụ thuộc lấy mẫu hoặc theo dõi thủ công có giới hạn |
| 4 | Khó phát hiện | Ít tín hiệu sớm hoặc tín hiệu không đáng tin; phần lớn cần điều tra chủ động mới thấy |
| 5 | Rất khó phát hiện | Chưa có cơ chế hữu hiệu trước hậu quả; thường chỉ biết khi người dùng báo hoặc thiệt hại đã xảy ra |

Khi chấm D, hỏi thêm:

- Kiểm soát bắt được loại sai hỏng nào, bỏ sót loại nào?
- Đã thử cơ chế phát hiện bằng một tình huống lỗi đại diện chưa?
- Thời gian từ tín hiệu đến phản ứng có ngắn hơn thời gian từ lỗi đến thiệt hại không?
- Kiểm soát có hoạt động vào thời điểm triển khai và ngoài giờ làm việc không?
- Có quá nhiều cảnh báo khiến tín hiệu quan trọng bị bỏ qua không?

Không ghi điểm D thấp chỉ vì nhóm “dự định bổ sung giám sát”. Kiểm soát chưa triển khai hoặc chưa kiểm chứng thuộc kế hoạch hành động, không thuộc trạng thái kiểm soát hiện tại.

## 4. Kết hợp ba chiều để quyết định ưu tiên

### 4.1. Bắt đầu từ P và I

Có thể dùng tích P × I để nhìn sơ bộ rủi ro thường gặp và rủi ro gây hậu quả nặng. Tuy nhiên, phải giữ nguyên hai điểm thành phần khi thảo luận. Cặp P = 1, I = 5 không có cùng ý nghĩa với P = 5, I = 1 dù tích đều bằng 5.

Một cách làm thực tế là:

1. Đánh dấu riêng các hậu quả vượt mức chấp nhận hoặc cần chuyên gia xem xét.
2. Xem ma trận P–I để phân nhóm thảo luận.
3. Dùng D để nhận diện chỗ nhóm có thể bị bất ngờ hoặc không còn cơ hội can thiệp.
4. Chọn hành động dựa trên hậu quả, độ bất định, hiệu quả kiểm soát và nguồn lực, không chỉ một thứ hạng số học.

### 4.2. Dùng tích P × I × D như tín hiệu hỗ trợ

Một cách tổng hợp thường gặp là số ưu tiên rủi ro, gọi tắt là RPN trong cách trình bày này:

```text
RPN = P × I × D
```

Với mỗi chiều từ 1 đến 5, RPN nằm trong khoảng từ 1 đến 125. Điểm lớn hơn là tín hiệu cần chú ý hơn **trong cùng bộ quy ước và cùng đợt đánh giá**.

Nhưng P, I và D ở đây là thang thứ bậc, không phải ba đại lượng đo lường có tính tỷ lệ. Do đó:

- RPN = 80 không có nghĩa thiệt hại kỳ vọng lớn gấp đôi RPN = 40.
- Không coi P = 4 là xác suất gấp đôi P = 2.
- Không xem RPN là một số tiền hay xác suất sự cố.
- Không so sánh trực tiếp hai bảng dùng thang điểm, thời gian hoặc phạm vi khác nhau.
- Không có một ngưỡng “an toàn” chung chỉ dựa trên RPN.

Nếu cần ước tính tổn thất tài chính kỳ vọng, phải xây dựng phân tích riêng bằng xác suất và hậu quả có đơn vị phù hợp, kèm giả định và khoảng bất định. Không thay bằng phép nhân các mức điểm.

### 4.3. Thêm quy tắc ưu tiên cho hậu quả nghiêm trọng

Có thể quy ước nội bộ rằng mọi rủi ro I = 5 phải được rà soát bởi người có thẩm quyền trước khi quyết định ra mắt, bất kể RPN. Đây là một ví dụ về **quy tắc xét duyệt**, không phải kết luận rằng mọi mục I = 5 đều buộc phải hủy sản phẩm.

Quyết định có thể là loại bỏ nguyên nhân, thay đổi thiết kế, không đưa trường hợp sử dụng đó vào đợt đầu hoặc yêu cầu kiểm soát bổ sung có bằng chứng. Product Manager không tự tuyên bố chấp nhận một rủi ro vượt thẩm quyền chỉ vì lợi ích doanh thu dự kiến lớn. Nếu chính sách xác định phần rủi ro còn lại là không được phép chấp nhận, cần đổi thiết kế, thu hẹp phạm vi hoặc dừng; một chữ ký không thay thế việc tuân thủ chính sách.

## 5. Sản phẩm mẫu: ra mắt tính năng xuất và chia sẻ báo cáo

Các tình huống và điểm số sau **hoàn toàn giả định**, dùng để minh họa cách lập luận, không phải dữ liệu của một sản phẩm thực tế.

Một nhóm đang chuẩn bị ra mắt tính năng xuất và chia sẻ báo cáo cho một công cụ quản lý dự án. Phạm vi đánh giá là bốn tuần đầu với một nhóm khách hàng thử nghiệm có giới hạn. Với từng dòng, P xét khả năng có ít nhất một sự kiện thuộc mô tả trong phạm vi này; I xét hậu quả nếu kịch bản xảy ra; D chỉ xét các kiểm soát hiện đã có.

| Mã | Kịch bản rủi ro | P | I | D | RPN |
|---|---|---:|---:|---:|---:|
| R1 | Nhãn lựa chọn định dạng chưa rõ khiến người dùng xuất nhầm định dạng và phải làm lại | 4 | 2 | 3 | 24 |
| R2 | Một trường hợp tính toán chưa được bao phủ khiến báo cáo hiển thị tổng sai, người quản lý dùng số đó để lập kế hoạch | 3 | 4 | 4 | 48 |
| R3 | Quyền chia sẻ sai làm người ngoài nhóm truy cập được một báo cáo chứa thông tin nhạy cảm | 2 | 5 | 2 | 20 |
| R4 | Tệp lớn gây treo tác vụ xuất; kiểm tra trước khi nhận tác vụ thường phát hiện sớm nhưng chưa bao phủ mọi trường hợp | 4 | 3 | 2 | 24 |

### 5.1. Đọc bảng mà không bị thứ hạng dẫn dắt

- **R2 có RPN cao nhất:** nhóm cần ưu tiên xác minh tính đúng đắn của phép tính, bổ sung kiểm soát và xem lại điều kiện ra mắt.
- **R3 có RPN thấp hơn R1 nhưng I = 5:** không được xếp sau chỉ vì tổng điểm nhỏ. Cần rà soát chuyên môn về quyền truy cập và quyết định chấp nhận rủi ro đúng thẩm quyền.
- **R1 và R4 bằng điểm:** không có nghĩa cùng cách xử lý. R1 có thể giảm nhầm lẫn bằng thiết kế và kiểm thử sử dụng; R4 cần xử lý giới hạn tệp và độ bền của quy trình xuất.
- **D = 2 của R3 cần được kiểm tra kỹ:** cơ sở có thể là một bước kiểm tra quyền tự động trước khi liên kết được kích hoạt. Nếu thực tế chỉ có nhật ký truy cập sau khi báo cáo đã bị xem, điểm D này không phù hợp và phải đánh giá lại.

Các điểm số là kết luận tạm thời có căn cứ, không phải dữ kiện bất biến. Nhóm cần ghi lý do để người đọc biết điểm nào đến từ bằng chứng, điểm nào chủ yếu là phán đoán.

### 5.2. Từ bảng điểm sang hành động cụ thể

| Rủi ro | Hành động ưu tiên | Bằng chứng cần có trước khi đánh giá lại |
|---|---|---|
| R1 | Viết lại lựa chọn định dạng, thêm bản xem trước và kiểm thử với người dùng mục tiêu | Quan sát người dùng chọn đúng định dạng và hiểu kết quả xuất |
| R2 | Kiểm tra các trường hợp tính toán quan trọng; đối chiếu kết quả với nguồn dữ liệu độc lập trước khi báo cáo được sử dụng | Tập trường hợp sai trước đây được bao phủ, quy trình đối chiếu phát hiện được lỗi đại diện |
| R3 | Dùng quyền truy cập mặc định hạn chế; kiểm tra chéo vai trò và đối tượng; yêu cầu rà soát chuyên môn trước mở rộng | Người không có quyền không xem được báo cáo trong các kịch bản đã xác định; cơ chế kiểm tra trước phát hành liên kết hoạt động |
| R4 | Xác định giới hạn hỗ trợ, kiểm tra đầu vào và có thông báo phục hồi rõ ràng | Thử nghiệm các kích thước tệp ở sát giới hạn, ngoài giới hạn và điều kiện xử lý thất bại |

“Cải thiện chất lượng” không phải một hành động đủ rõ. Mỗi hành động phải có người chịu trách nhiệm, hạn hoàn thành, kết quả cần chứng minh và người quyết định bước tiếp theo.

### 5.3. Hồ sơ quyết định hoàn chỉnh RM-EXPORT-01

Đầu ra của buổi đánh giá là **hồ sơ xét duyệt**, không chỉ bảng RPN. Để hoàn tất ví dụ, bổ sung các giả định mô phỏng sau: bản v1 chỉ thử với 10 tổ chức trong 28 ngày, tối đa 100 báo cáo mỗi ngày cho toàn đợt; tệp hỗ trợ tối đa 10.000 dòng. D0 là ngày mở thử nghiệm, D−2 là hạn nghiệm thu, D−1 là ngày người có thẩm quyền ra quyết định. Điểm đầu vào là R1–R4 ở bảng trên; thang P vẫn xét ít nhất một sự kiện trong bốn tuần của đúng phạm vi này.

**Đầu ra A: sổ theo dõi sau nghiệm thu tại D−2.** Toàn bộ kết quả kiểm tra trong bảng là dữ kiện giả định của ca học tập, không phải kết quả đo thực tế. Các phép thử lỗi đại diện chỉ chứng minh mức bao phủ được nêu, không chứng minh xác suất sự cố bằng không.

| Mã | Bằng chứng kiểm soát trong mô phỏng | Điểm còn lại P/I/D và RPN | Phụ trách; hạn; phần chưa chắc chắn |
|---|---|---|---|
| R1 | Bản xem trước được kiểm thử trong 8 tình huống chọn nhầm định dạng; cả 8 được nhận ra trước khi tải; vẫn phụ thuộc người dùng đọc bản xem trước | 4/2/2 → 16 | Thiết kế sản phẩm; D−2; chưa đủ dữ liệu để hạ P, tiếp tục quan sát hành vi |
| R2 | Đối chiếu tổng với nguồn độc lập trước khi tải chặn được 12 bộ dữ liệu cố ý sai tổng; đã thử báo cho người trực khi bộ đối chiếu lỗi | 3/4/2 → 24 | Kỹ thuật dữ liệu và QA; D−2; vẫn có sai hỏng chưa được tập kiểm thử bao phủ, chưa đạt P mục tiêu là 2 |
| R3 | Kiểm tra quyền trước kích hoạt liên kết được kiểm chứng ở 12 tổ hợp vai trò–đối tượng, gồm người ngoài tổ chức và quyền vừa bị thu hồi; không có ca truy cập trái quyền trong tập này | 2/5/2 → 20 | Phụ trách quyền truy cập; D−2; giữ nguyên điểm, kiểm thử hữu hạn chưa cho phép coi hậu quả lộ thông tin là nhẹ |
| R4 | Các ca 9.999, 10.000 dòng và lỗi xử lý có thông báo phục hồi; 10.001 dòng bị từ chối trước khi nhận tác vụ | 4/3/2 → 24 | Kỹ thuật vận hành; D−2; còn nguy cơ treo trong điều kiện chưa thử, chưa đủ cơ sở giảm P hoặc D |

**Đầu ra B: quy tắc xét duyệt và nghiệm thu.** Các quy tắc này do nhóm đặt cho ví dụ, không phải ngưỡng bắt buộc từ một tiêu chuẩn ngành.

| Điều kiện kiểm chứng | Quyết định ghi vào hồ sơ |
|---|---|
| Có ca sai tổng lọt đến tệp tải, kiểm tra quyền thất bại hoặc kiểm soát chưa được nghiệm thu | Không mở thử nghiệm; chủ hành động sửa và gửi lại bằng chứng |
| I = 5 nhưng chưa có quyết định của người được tổ chức ủy quyền chấp nhận rủi ro dữ liệu | Chặn ra mắt, kể cả khi RPN thấp hơn mọi dòng khác |
| Tất cả kiểm soát trên đạt; người có thẩm quyền chấp nhận R3 trong đúng giới hạn; người trực đã diễn tập dừng | Có thể mở thử nghiệm 10 tổ chức, không coi là phê duyệt ra mắt toàn bộ |
| Hết 28 ngày, vượt 10 tổ chức hoặc dự kiến vượt 100 báo cáo/ngày | Quyết định thử nghiệm hết phạm vi; đánh giá lại trước khi tiếp tục hoặc mở rộng |

Các tiêu chí Given–When–Then giúp chuyển điều kiện trên thành kiểm tra được:

- **AC1, luồng bình thường:** Given thành viên có quyền và tệp không vượt 10.000 dòng; When xuất báo cáo có tổng đối chiếu khớp; Then hệ thống cho tải đúng tệp, ghi nhận lần xuất và giữ phạm vi chia sẻ đã chọn.
- **AC2, lỗi đối chiếu:** Given bộ đối chiếu không hoạt động hoặc trả kết quả không khớp; When người dùng yêu cầu tải; Then chặn tải, thông báo cách thử lại và gửi tín hiệu cho người trực; không mặc định coi thiếu kết quả là đã đạt.
- **AC3, biên quyền truy cập:** Given quyền của người nhận vừa bị thu hồi; When liên kết đang tồn tại được mở; Then hệ thống kiểm tra quyền hiện tại và từ chối; quyền lúc tạo liên kết không đủ để cho xem mãi.
- **AC4, biên kích thước:** Given tệp có 10.001 dòng; When gửi yêu cầu xuất; Then từ chối trước hàng đợi, nêu giới hạn và không báo thành công giả.

**Đầu ra C: biên bản quyết định D−1 trong mô phỏng.** Người được ủy quyền chấp nhận rủi ro dữ liệu ký chấp nhận có điều kiện cho R3 sau rà soát; Trưởng sản phẩm phê duyệt thử nghiệm trong giới hạn; PM giữ hồ sơ, vận hành trực trong thời gian tính năng mở. Lý do chọn thử nghiệm là kiểm soát đã đạt tập kiểm tra đã thống nhất và cần học thêm hành vi, trong khi P chưa đủ căn cứ để hạ. Không dùng RPN = 20 làm lý do duy nhất chấp nhận R3. Xem lại hằng tuần và bắt buộc vào D+28, trước khi hết hiệu lực cho giai đoạn tiếp theo.

**Nhánh ngoại lệ sau mở:** Một truy cập trái quyền đã xác nhận hoặc một báo cáo sai tổng lọt qua là điều kiện dừng ngay luồng liên quan. Người trực vô hiệu hóa chia sẻ hoặc xuất, báo người quyết định và kích hoạt xử lý sự cố; hồ sơ quay về trạng thái cần rà soát. Nếu chưa xác minh được tín hiệu nghiêm trọng, tạm khóa luồng liên quan để điều tra thay vì hạ I. Tắt liên kết không thu hồi thông tin đã bị xem nên phục hồi và thông báo theo quy trình vẫn là công việc riêng.

**Bốn lựa chọn thiết kế cần nhận ra:**

1. Giữ cả P/I/D và bằng chứng để tránh cho R3 biến mất sau thứ hạng RPN thấp.
2. Không hạ P chỉ vì tập kiểm thử đạt; điểm mục tiêu của R2 ở phần sau chưa phải điểm còn lại thực tế.
3. Chặn khi thiếu kết quả kiểm soát, vì một kiểm tra không chạy không chứng minh báo cáo hay quyền truy cập đúng.
4. Giới hạn quyết định theo quy mô, thời gian và chủ sở hữu; tín hiệu dừng có người thực hiện nên hồ sơ dẫn tới hành động cụ thể.

## 6. Đánh giá rủi ro hiện tại và rủi ro còn lại

Cần phân biệt ba trạng thái:

1. **Trước kiểm soát:** dùng khi muốn hiểu mức phơi nhiễm nếu chưa có các biện pháp đang xem xét. Phải ghi rõ giả định vì không phải lúc nào cũng ước lượng đáng tin.
2. **Hiện tại:** với các kiểm soát đang thực sự vận hành và đã biết hiệu quả đến đâu.
3. **Còn lại sau hành động:** với biện pháp đã hoàn thành và được kiểm chứng. Trước thời điểm đó, chỉ gọi là **mức mục tiêu dự kiến**.

Không đặt điểm của ba trạng thái trên cùng bảng mà thiếu nhãn. Điểm trước kiểm soát của một rủi ro và điểm hiện tại của rủi ro khác không tạo thành phép so sánh công bằng.

### 6.1. Đừng giảm cả ba điểm cho cùng một biện pháp

Ví dụ với R2 tại lúc lập kế hoạch, trước nghiệm thu ở mục 5.3; đây là ảnh chụp trạng thái đầu đợt, không phải cập nhật thay cho bảng điểm còn lại:

| Trạng thái | P | I | D | RPN | Ý nghĩa |
|---|---:|---:|---:|---:|---|
| Hiện tại trước hành động | 3 | 4 | 4 | 48 | Chưa đủ kiểm tra và thiếu phát hiện trước khi sử dụng |
| Mục tiêu sau cải tiến | 2 | 4 | 2 | 16 | Dự kiến ít sai hơn và dễ phát hiện hơn, nhưng nếu lọt qua thì hậu quả vẫn nặng |

P chỉ nên giảm khi có lý do tin rằng sự kiện ít xảy ra hơn. D chỉ nên giảm khi khả năng phát hiện sớm thực sự tốt hơn. I chỉ nên giảm khi hậu quả của sự kiện đã bị giới hạn, ví dụ cơ chế thiết kế ngăn dữ liệu sai được dùng cho quyết định quan trọng hoặc phạm vi thiệt hại được thu hẹp một cách có căn cứ.

Việc có thêm bảng giám sát không tự làm cho phép tính đúng hơn. Việc thêm kiểm thử trong phát triển có thể giảm khả năng đưa lỗi ra sản phẩm; không tự chứng minh nhóm sẽ phát hiện được mọi lỗi đã lọt ra khi vận hành.

Với các biện pháp có tác dụng ở nhiều điểm trong chuỗi sự cố, ghi rõ từng tác dụng và bằng chứng. Tránh ghi nhận cùng một lợi ích hai lần chỉ để RPN giảm mạnh.

### 6.2. Chấp nhận rủi ro là quyết định có điều kiện

Một bản chấp nhận rủi ro nên nêu:

- Rủi ro nào còn tồn tại và ai có thể bị ảnh hưởng.
- Các biện pháp nào đã được xác minh, phần nào còn bất định.
- Vì sao tiếp tục là hợp lý so với trì hoãn, thu hẹp hoặc đổi phương án.
- Ai có thẩm quyền chấp nhận và ai chịu trách nhiệm theo dõi.
- Quy mô, thời hạn và điều kiện làm quyết định hết hiệu lực.
- Ngưỡng cần dừng, quay lui hoặc đưa ra đánh giá lại.

Không coi “đội ngũ đã biết rủi ro” là đồng nghĩa với “đã có người chịu trách nhiệm chấp nhận rủi ro”. Cũng không coi một quyết định cho thử nghiệm nhỏ là phê duyệt tự động cho ra mắt toàn bộ.

## 7. Xử lý bất định và bất đồng trong buổi đánh giá

### 7.1. Tách điểm rủi ro khỏi độ tin cậy

Một mục P = 2, I = 4, D = 3 với bằng chứng yếu khác với cùng bộ điểm được hỗ trợ bởi dữ liệu phù hợp. Có thể thêm nhãn độ tin cậy cao, trung bình hoặc thấp và ghi căn cứ.

Không đưa “độ tin cậy thấp” vào công thức nhân một cách tùy tiện. Điều cần làm là xác định quyết định nào có thể đổi nếu ước lượng sai và bằng chứng nào đáng thu thập nhất.

Ví dụ, một rủi ro có P từ 2 đến 4, I = 4, D = 3 sẽ có RPN từ 24 đến 48. Nếu cả hai đầu khoảng đều dẫn tới cùng hành động, nhóm có thể hành động ngay thay vì tranh luận để chọn một điểm. Nếu hai đầu dẫn tới hai quyết định khác nhau về ra mắt, việc kiểm chứng thêm có giá trị hơn.

### 7.2. Chấm riêng trước, thảo luận sau

Một buổi đánh giá có thể thực hiện theo trình tự:

1. Người điều phối trình bày kịch bản, phạm vi và thang điểm.
2. Các thành viên đưa điểm ban đầu và căn cứ độc lập.
3. Tập trung vào những chỗ lệch nhau nhiều, không chỉ lấy trung bình.
4. Xác định bất đồng do khác dữ kiện, khác kịch bản hay khác cách hiểu thang điểm.
5. Ghi kết luận, khoảng còn chưa chắc chắn và bước tìm bằng chứng tiếp theo.

Nếu người thiết kế đang nghĩ về một người dùng cá nhân còn kỹ sư đang nghĩ về sự cố toàn bộ hệ thống, tranh luận điểm số sẽ không giải quyết được cho đến khi hai bên thống nhất kịch bản.

### 7.3. Phân biệt rủi ro cao với ưu tiên tìm hiểu cao

Có rủi ro đã rõ và cần xử lý ngay. Có rủi ro chưa rõ nhưng nếu đúng sẽ thay đổi định hướng sản phẩm, nên ưu tiên kiểm chứng. Hai loại công việc có thể đứng cạnh nhau trong kế hoạch nhưng không nên bị đánh đồng.

Với giả thuyết về hành vi người dùng, thử nghiệm nguyên mẫu có thể cung cấp bằng chứng tốt hơn việc chỉnh thang điểm. Với nguy cơ sai quyền truy cập, chỉ phỏng vấn người dùng không đủ để xác minh kiểm soát kỹ thuật. Chọn phương pháp theo điều chưa biết, không theo công cụ nhóm quen dùng nhất.

## 8. Gắn đánh giá với lộ trình và quyết định ra mắt

Quản trị rủi ro không phải một danh sách riêng để hoàn thành thủ tục. Kết quả đánh giá cần làm thay đổi cách phát triển sản phẩm khi cần:

- **Trong khám phá vấn đề:** tìm giả định có thể làm giải pháp thất bại hoặc gây hại; kiểm chứng trước khi đầu tư lớn.
- **Khi chọn giải pháp:** so sánh các phương án theo cả giá trị mang lại và rủi ro chúng tạo thêm hoặc loại bỏ.
- **Khi ưu tiên tính năng:** dành chỗ cho công việc giảm rủi ro, không chỉ cho các tính năng dễ trình diễn.
- **Trước ra mắt:** xác nhận điều kiện triển khai, bằng chứng kiểm soát và người có quyền dừng.
- **Sau ra mắt:** theo dõi tín hiệu, kiểm tra giả định và đánh giá lại khi mức tiếp xúc tăng hoặc phát sinh thông tin mới.

Triển khai giới hạn có thể giúp giảm số người tiếp xúc và tăng cơ hội học trước khi mở rộng. Tuy nhiên, nó không tự làm hậu quả đối với một người bị ảnh hưởng trở nên nhẹ. Một thử nghiệm nhỏ cũng không thích hợp nếu hậu quả có thể xảy ra là không thể chấp nhận.

Khi dự kiến quay lui, phải kiểm tra khả năng phục hồi thật sự. Tắt tính năng không nhất thiết khôi phục dữ liệu đã sai hoặc thu hồi thông tin đã chia sẻ.

### Hồ sơ rủi ro tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Mã và mô tả | Nguyên nhân, sự kiện, đối tượng, hậu quả |
| Phạm vi | Phiên bản, nhóm người dùng, mức tiếp xúc, thời gian đánh giá |
| Kiểm soát hiện có | Biện pháp nào đang hoạt động và bằng chứng hiệu quả |
| P, I, D | Điểm, lý do, nguồn bằng chứng, độ tin cậy |
| Quyết định | Tránh, giảm, chia sẻ trách nhiệm phù hợp hoặc chấp nhận có điều kiện |
| Hành động | Việc cụ thể, người chịu trách nhiệm, hạn, tiêu chí hoàn thành |
| Đánh giá lại | Điểm còn lại, người quyết định, ngày xem lại và tín hiệu kích hoạt |

Việc mua dịch vụ hoặc giao một phần xử lý cho đối tác có thể thay đổi cách phân bổ trách nhiệm và biện pháp kiểm soát; không tự xóa ảnh hưởng lên người dùng hay nghĩa vụ của nhóm sản phẩm.

Những thay đổi cần kích hoạt đánh giá lại gồm mở rộng nhóm người dùng, tăng quy mô, thay kiến trúc, thay chính sách quyền truy cập, xuất hiện sự cố hoặc sự cố suýt xảy ra, phát hiện kiểm soát không hoạt động và thay đổi cách người dùng sử dụng tính năng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Chấm điểm trước khi thống nhất kịch bản | Mỗi người đánh giá một rủi ro khác nhau | Viết lại nguyên nhân, sự kiện và hậu quả trước |
| Lẫn xác suất trên mỗi thao tác với xác suất trong cả đợt | So sánh sai giữa tính năng ít và nhiều lượt sử dụng | Ghi rõ đơn vị, thời gian và mức tiếp xúc |
| D cao nghĩa là dễ phát hiện nhưng vẫn nhân trực tiếp | Đảo ngược ý nghĩa ưu tiên | Dùng điểm khó phát hiện và ghi chú chiều thang |
| Cho rằng log hoặc dashboard luôn giúp phát hiện tốt | Tin nhầm vào kiểm soát không có phản ứng kịp | Kiểm tra tín hiệu, người nhận và thời gian can thiệp |
| Chỉ xếp hạng theo RPN | Bỏ sót hậu quả nghiêm trọng có xác suất thấp | Giữ điểm thành phần và quy tắc xét duyệt riêng |
| Giảm điểm ngay khi có kế hoạch sửa | Báo cáo thấp hơn mức rủi ro thật | Tách trạng thái hiện tại, mục tiêu và còn lại đã kiểm chứng |
| Giảm P, I, D cùng lúc mà không có căn cứ | Tạo cảm giác tiến bộ giả | Gắn từng thay đổi điểm với tác dụng và bằng chứng cụ thể |
| Đánh giá một lần rồi giữ nguyên | Bảng điểm không phản ánh quy mô và hành vi mới | Có chủ sở hữu và điều kiện đánh giá lại |

## Bài thực hành

Các bài độc lập sau dùng dữ kiện giả định, không cộng dồn người dùng hay điểm giữa các ca. Khi thiếu căn cứ, ghi rõ phần chưa biết thay vì tự bịa xác suất.

### Bài 1. Đọc hai rủi ro bằng điểm

Ứng dụng cộng tác đang thử nghiệm bốn tuần với 200 tài khoản. P là khả năng có ít nhất một sự kiện trong cả đợt; I và D dùng đúng thang ở phần 3.

| Mã | Kịch bản và kiểm soát hiện tại | P | I | D |
|---|---|---:|---:|---:|
| N | Lỗi gộp lịch làm một nhóm không thể hoàn thành sắp lịch và cần hỗ trợ; chỉ có ít tín hiệu để điều tra trước khi lịch được dùng | 2 | 3 | 4 |
| M | Nhắc lịch đến chậm khiến người dùng phải xem lịch thủ công nhưng vẫn làm việc được; người trực kiểm tra mẫu nên chỉ bắt được một phần trước giờ họp | 4 | 2 | 3 |

**Đầu ra:** tính RPN từng dòng; viết hai câu giải thích vì sao bằng điểm không có nghĩa cùng hậu quả hoặc cùng kiểm soát; đề xuất một hành động riêng cho mỗi dòng và bằng chứng cần có trước khi hạ D.

### Bài 2. Xử lý thao tác xóa và giới hạn phát hiện

Một ứng dụng quản lý công việc sắp cho phép xóa hàng loạt nhiệm vụ. Trong một đợt thử nghiệm bốn tuần có giới hạn, nhóm ghi nhận ba rủi ro giả định dưới đây. Các điểm được cung cấp để luyện cách đọc và ra quyết định, không yêu cầu người học tự suy ra xác suất từ dữ liệu chưa có.

| Mã | Kịch bản | P | I | D |
|---|---|---:|---:|---:|
| A | Người dùng chọn nhầm bộ lọc, xóa các nhiệm vụ đang cần và việc khôi phục phải nhờ hỗ trợ | 3 | 4 | 4 |
| B | Thông báo hoàn tất bị chậm khiến người dùng bối rối nhưng không mất dữ liệu và có thể tiếp tục làm việc | 5 | 2 | 2 |
| C | Một lỗi hiếm làm xóa vĩnh viễn dữ liệu quan trọng của một tổ chức; chỉ được phát hiện sau khi dữ liệu đã mất | 1 | 5 | 5 |

Hãy trả lời:

1. Tính RPN của A, B và C. Vì sao không thể chỉ xử lý theo thứ tự RPN giảm dần?
2. Nếu thêm một cảnh báo gửi cho nhóm vận hành sau khi xóa xong, có đủ cơ sở để giảm D của C không?
3. Đề xuất một thay đổi nhằm giảm xác suất của A và một thay đổi nhằm giảm hậu quả nếu A xảy ra.
4. Cần có bằng chứng gì trước khi coi cơ chế khôi phục là biện pháp hiệu quả?
5. Nếu chưa rõ cơ chế chọn bộ lọc có dễ gây nhầm hay không, nên làm gì thay vì tranh luận mãi giữa P = 2 và P = 4?

**Đầu ra:** một bảng ba dòng có RPN và ghi chú ưu tiên, cùng câu trả lời có lý do cho đủ năm yêu cầu trên.

### Bài 3. Quyết định khi khoảng điểm đi qua ngưỡng

Một công cụ nhập tài liệu dự kiến mở rộng từ 6 lên 600 tổ chức. Đợt đánh giá mới xét ít nhất một sự cố làm sai nội dung quan trọng trong bốn tuần sau mở rộng. Chưa có dữ liệu đại diện cho tải mới; nhóm tạm ghi P từ 2 đến 4, I = 4, D = 3. Quy tắc nội bộ của ca này: khi RPN từ 36 trở lên, phải bổ sung bằng chứng trước quyết định mở rộng; mọi I = 5 luôn cần xét duyệt riêng.

**Đầu ra:** tính hai đầu khoảng RPN; nêu liệu có thể lấy P = 3 để báo là đã rõ hay không; viết kế hoạch kiểm chứng gồm điều chưa biết, phép thử an toàn, bằng chứng, người phụ trách và điều kiện cho phép ra quyết định lại. Phân biệt rõ kết quả kiểm soát trong thử nghiệm với xác suất trong cả đợt 600 tổ chức.

### Bài 4. Thiết kế hồ sơ ra mắt có quyền dừng

Ứng dụng đặt phòng họp dự kiến mở bản mới vào D0. Cả hai dòng xét cùng 20 tổ chức trong bốn tuần:

| Mã | Rủi ro | Điểm đầu đợt P/I/D | Tình trạng hành động |
|---|---|---|---|
| H1 | Hai yêu cầu đồng thời đặt trùng phòng làm nhóm không dùng được phòng, cần hỗ trợ đổi lịch | 3/3/4 | Kiểm soát mới đã nghiệm thu và có căn cứ thống nhất cho điểm còn lại 2/3/2 |
| H2 | Quyền nhóm sai làm người ngoài tổ chức thấy tên cuộc họp nhạy cảm | 2/5/3 | Kiểm tra quyền mới chưa triển khai; 1/5/2 chỉ là mục tiêu; chưa có người có thẩm quyền ký chấp nhận |

Quy tắc ca này: mọi I = 5 phải có người được ủy quyền chấp nhận sau kiểm chứng kiểm soát; PM không tự ký thay.

**Đầu ra:** lập hồ sơ hai dòng ghi điểm đầu đợt, điểm còn lại hoặc mục tiêu đúng trạng thái, RPN, chủ hành động theo vai trò, hạn tương đối D0 và bằng chứng cần thu; ghi quyết định ra mắt hiện giờ; thêm hai tiêu chí Given–When–Then cho đặt đồng thời và quyền bị thu hồi, một tín hiệu dừng và một điều kiện đánh giá lại. Không tự biến biện pháp chưa làm thành bằng chứng đã đạt.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** N = 2 × 3 × 4 = **24**; M = 4 × 2 × 3 = **24**. N ít khả năng hơn nhưng nặng hơn và khó phát hiện hơn; M thường gặp hơn nhưng có đường làm việc thay thế. Với N, bổ sung đối chiếu lịch gộp trước khi phát hành và thử lỗi gộp đại diện để chứng minh chặn được trước sử dụng. Với M, bổ sung phát hiện hàng đợi nhắc lịch chậm và người trực phản ứng trước giờ họp; thử độ trễ đại diện để đo còn đủ thời gian xử lý. Chỉ giảm D sau khi kiểm chứng chuỗi phát hiện–phản ứng, không do hai dòng cùng RPN.

**Bài 2.** Đối chiếu từng yêu cầu:

1. A = 3 × 4 × 4 = **48**; B = 5 × 2 × 2 = **20**; C = 1 × 5 × 5 = **25**. A có điểm cao nhất nhưng C vẫn phải được xem xét riêng do hậu quả đặc biệt nghiêm trọng. B không nhất thiết bị bỏ qua; có thể là việc dễ sửa và đem lại lợi ích rõ, nhưng không được lấy đó làm lý do né tránh A và C.
2. **Không.** Cảnh báo sau xóa không phát hiện trước hậu quả mất dữ liệu vĩnh viễn đã mô tả. Nó có thể hỗ trợ nhận biết hoặc giới hạn sự cố tiếp diễn, nhưng chưa chứng minh giảm D cho mốc hậu quả đang xét.
3. Giảm xác suất: trình bày rõ tập nhiệm vụ được chọn và yêu cầu xác nhận có ý nghĩa trước thao tác. Giảm hậu quả: thiết kế xóa mềm và khôi phục phù hợp. Đây mới là đề xuất; hiệu quả cần kiểm chứng và việc lưu giữ dữ liệu phải tuân theo chính sách phù hợp của sản phẩm.
4. Cần thử khôi phục đúng dữ liệu, đúng quyền sở hữu, trong thời hạn hỗ trợ và điều kiện đại diện; đo thời gian phục hồi, kiểm tra tính toàn vẹn và bảo đảm người chịu trách nhiệm thực hiện được quy trình. Chỉ có nút “Khôi phục” trong thiết kế chưa đủ.
5. Quan sát người dùng mục tiêu thao tác với nguyên mẫu hoặc phiên bản thử nghiệm an toàn, tập trung vào cách họ hiểu tập nhiệm vụ được chọn. Ghi khoảng bất định của P cho đến khi có bằng chứng tốt hơn. Không cho người dùng tiếp xúc với hậu quả nghiêm trọng chỉ để thu thập dữ liệu.

**Bài 3.** Khoảng RPN là **2 × 4 × 3 = 24** đến **4 × 4 × 3 = 48**. Hai đầu nằm hai phía ngưỡng 36 nên quyết định mở rộng nhạy với điều chưa biết; không lấy P = 3 hay lấy trung bình để che bất định. Kỹ thuật nhập liệu cùng QA chịu trách nhiệm dựng môi trường tách biệt, dùng tài liệu tổng hợp và tải đại diện cho quy mô mới; đo loại sai nội dung, khả năng chặn trước người dùng và giới hạn bao phủ. PM ghi nguồn dữ liệu còn thiếu để ước lượng khả năng có sự cố trong cả bốn tuần. Chỉ trình xét duyệt lại khi có bằng chứng đủ hẹp khoảng P theo phạm vi mới hoặc có phương án kiểm soát/phạm vi mới được đánh giá rõ. Không mở rộng chỉ vì thử tải không thấy lỗi; phép thử hữu hạn không trực tiếp cho xác suất sự cố của 600 tổ chức.

**Bài 4.** Một hồ sơ hợp lệ:

| Mã | Trạng thái điểm và RPN | Chủ hành động; hạn; bằng chứng |
|---|---|---|
| H1 | Đầu đợt 3/3/4 = 36; còn lại đã nghiệm thu 2/3/2 = 12 | Trưởng kỹ thuật đặt phòng và QA; lưu biên bản trước D−1; kết quả kiểm soát đồng thời và căn cứ thay đổi P/D đã thống nhất |
| H2 | Đầu đợt và hiện tại vẫn là 2/5/3 = 30; mục tiêu chưa đạt 1/5/2 = 10 | Phụ trách quyền truy cập; triển khai và kiểm chứng trước D−2; ma trận quyền gồm khác tổ chức và thu hồi; xin quyết định đúng thẩm quyền trước D−1 |

Hiện chưa đủ điều kiện mở toàn bộ bản mới vì H2 thiếu cả kiểm soát đã xác minh lẫn chấp nhận hợp lệ. Nếu không kịp hạn thì lùi ra mắt hoặc đề xuất phạm vi khác để xét duyệt riêng, không tự hạ điểm. AC1: Given cùng một phòng và khung giờ trống; When hai yêu cầu đồng thời; Then chỉ một xác nhận đặt thành công, yêu cầu kia nhận thông báo xung đột và không tạo bản ghi trùng. AC2: Given quyền xem đã bị thu hồi; When mở lại cuộc họp bằng liên kết cũ; Then từ chối và không hiện tên nhạy cảm. Một ca lộ tên trái quyền đã xác nhận kích hoạt dừng luồng chia sẻ bởi vận hành; thay đổi mô hình nhóm hoặc mở rộng quá 20 tổ chức kích hoạt đánh giá lại. Các vai trò và hạn này là phương án đề xuất, không phải xác nhận có người thật đã nhận việc.

</details>

## Câu hỏi tự kiểm tra

1. Một lỗi đã được xác nhận khác rủi ro lỗi tiếp tục lan rộng và giả định về bản sửa như thế nào?
2. Vì sao bài dùng D cao cho khó phát hiện, thay vì điểm cao cho dễ phát hiện?
3. Hai dòng có cùng P × I có thể đòi hỏi cách xử lý khác nhau ra sao?
4. RPN = 40 có chứng minh tổn thất tài chính kỳ vọng gấp đôi RPN = 20 không? Vì sao?
5. Một cảnh báo sau khi dữ liệu đã lộ có thể hữu ích nhưng vẫn không đủ để giảm D cho việc ngăn lộ như thế nào?
6. Vì sao phê duyệt thử nghiệm giới hạn phải có ngày hết hiệu lực và không tự trở thành phê duyệt ra mắt toàn bộ?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Lỗi đã xác nhận là vấn đề hiện hữu cần xử lý; khả năng lan rộng là rủi ro tương lai; niềm tin bản sửa sẽ ngăn tái diễn là giả định cần kiểm chứng. Tách ba loại giúp không chỉ chấm điểm rồi bỏ qua việc sửa vấn đề đang có.
2. P và I đều cao theo chiều bất lợi, nên D cũng phải cùng chiều khi nhân. Nếu điểm cao nghĩa là dễ phát hiện, nhân trực tiếp sẽ làm dòng được kiểm soát tốt bị ưu tiên cao hơn một cách sai lệch.
3. P thấp/I cao cần xem xét hậu quả nghiêm trọng và thẩm quyền; P cao/I thấp có thể cần giảm bất tiện lặp lại. Tích bằng nhau che mất hai câu chuyện, nên luôn giữ điểm thành phần và kịch bản.
4. Không. Ba điểm là thang thứ bậc nội bộ, không có đơn vị tiền hoặc tỷ lệ xác suất để suy ra hệ số tổn thất. Ước tính tài chính cần xác suất và hậu quả có đơn vị cùng giả định riêng.
5. Cảnh báo giúp điều tra hoặc dừng lượt lộ tiếp theo nhưng không đảo ngược lần truy cập đã xảy ra. Chỉ ghi lợi ích ở phần hậu quả có thể giới hạn, không coi đó là phát hiện trước mốc hậu quả đang chấm.
6. Quy mô và thời gian làm thay đổi mức tiếp xúc, bằng chứng và khả năng vận hành kiểm soát. Quyết định hết hạn buộc người có thẩm quyền xem lại các giả định trước mở rộng, thay vì dùng chữ ký cũ cho một phạm vi mới.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng rủi ro chỉ rõ nguyên nhân, sự kiện, đối tượng và hậu quả; không gộp chuỗi cần kiểm soát khác nhau.
- [ ] P có đơn vị, thời gian, phiên bản và mức tiếp xúc; các dòng so sánh thuộc cùng phạm vi.
- [ ] Thang P/I/D có mô tả từng mức; D cao luôn nghĩa là khó phát hiện trong công thức đang dùng.
- [ ] I xét kịch bản đáng tin cậy, gồm dữ liệu và khả năng khôi phục; mọi I = 5 được đưa tới đúng thẩm quyền.
- [ ] Mỗi điểm có lý do, nguồn bằng chứng và giới hạn tin cậy; phần chưa biết không bị tự gán điểm trung bình.
- [ ] RPN được tính đúng và giữ cả ba điểm thành phần; không dùng một ngưỡng điểm làm chứng nhận an toàn chung.
- [ ] Mỗi thay đổi P, I hoặc D gắn với tác dụng cụ thể đã kiểm chứng; mục tiêu chưa đạt được gắn nhãn riêng.
- [ ] Phát hiện có tín hiệu, người hoặc hệ thống nhận, thời gian phản ứng và phép thử trước hậu quả; đã thử cả kiểm soát không chạy.
- [ ] Hành động có chủ sở hữu, hạn và tiêu chí đạt; quyết định chấp nhận có người được ủy quyền, phạm vi và ngày hết hiệu lực.
- [ ] Nhánh biên, tín hiệu dừng, người thực hiện, khả năng phục hồi và điều kiện đánh giá lại khi mở rộng đều được ghi và kiểm tra.

## Kết luận

Đánh giá rủi ro có giá trị khi nhóm hiểu rõ **điều gì có thể xảy ra, xảy ra trong phạm vi nào, hậu quả ra sao và còn cơ hội can thiệp hay không**. P, I và D giúp cấu trúc cuộc thảo luận; tích điểm chỉ là tín hiệu hỗ trợ. Quyết định tốt phải giữ lại bằng chứng, độ bất định, hậu quả nghiêm trọng và trách nhiệm hành động. Sau mỗi biện pháp, chỉ công nhận mức rủi ro giảm khi có cơ sở kiểm chứng tương ứng.

## Tài liệu tham khảo

- [IEC 60812:2018 — Failure modes and effects analysis (FMEA and FMECA)](https://webstore.iec.ch/en/publication/26359): Tra cứu phạm vi tiêu chuẩn về lập kế hoạch, thực hiện, ghi hồ sơ và duy trì FMEA/FMECA; trang giới thiệu chính thức không thay thế toàn văn tiêu chuẩn.
- [ASQ — What is FMEA? Failure Mode and Effects Analysis](https://asq.org/quality-resources/fmea): Đối chiếu cách nhận diện sai hỏng, hậu quả, nguyên nhân, kiểm soát và ưu tiên theo mức nghiêm trọng, khả năng xảy ra, khả năng phát hiện; xem thêm giới hạn khi thiếu dữ liệu.
- [NASA Systems Engineering Handbook — 6.4 Technical Risk Management](https://www.nasa.gov/reference/6-4-technical-risk-management/): Tra cứu đánh giá theo kịch bản, khả năng xảy ra, hậu quả và bất định, cùng việc gắn quản trị rủi ro với theo dõi và quyết định.

Các thang 1–5, ngưỡng xét duyệt và dữ kiện mô phỏng trong bài là thiết kế phục vụ học tập. Không diễn giải chúng thành yêu cầu bắt buộc của IEC, ASQ hoặc NASA, cũng không dùng thay tiêu chuẩn chuyên ngành của tổ chức.
