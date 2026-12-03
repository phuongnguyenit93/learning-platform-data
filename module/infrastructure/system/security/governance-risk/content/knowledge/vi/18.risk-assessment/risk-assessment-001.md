# Risk assessment là gì?

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích được risk assessment (đánh giá rủi ro), mục đích và vị trí của hoạt động này trong quản trị rủi ro an toàn thông tin.
- Phân biệt nhận diện rủi ro, phân tích rủi ro, đánh giá rủi ro và xử lý rủi ro.
- Xác định phạm vi, bối cảnh, tiêu chí và thông tin đầu vào cần thiết trước khi đánh giá.
- Mô tả một kịch bản rủi ro và phân tích khả năng xảy ra, tác động cùng hiệu lực kiểm soát hiện có.
- So sánh kết quả với tiêu chí rủi ro để xác định mức ưu tiên và nhu cầu xử lý.
- Ghi lại kết quả, giả định, bằng chứng và trách nhiệm để hỗ trợ quyết định quản trị.

## 1. Risk assessment là gì?

**Risk assessment (đánh giá rủi ro) là quá trình tổng thể gồm nhận diện rủi ro, phân tích rủi ro và đánh giá rủi ro theo các tiêu chí đã xác định.** Trong quản trị rủi ro an toàn thông tin, quá trình này giúp tổ chức hiểu những điều không chắc chắn nào có thể ảnh hưởng đến mục tiêu bảo vệ thông tin và duy trì hoạt động, mức độ đáng quan tâm của từng kịch bản và rủi ro nào cần được ưu tiên xử lý.

Theo cách hiểu rộng của quản trị rủi ro, risk là ảnh hưởng của sự không chắc chắn đối với mục tiêu. Trong bối cảnh an toàn thông tin, nhóm đánh giá thường tập trung vào những kịch bản có thể làm suy giảm tính bảo mật, tính toàn vẹn, tính sẵn sàng, khả năng phục hồi, tuân thủ hoặc niềm tin của các bên liên quan.

Đánh giá rủi ro không chỉ tạo ra một con số. Kết quả cần giúp người có trách nhiệm trả lời được:

- Điều gì có thể xảy ra và tài sản, dịch vụ hay mục tiêu nào chịu ảnh hưởng?
- Kịch bản có thể xảy ra trong những điều kiện nào và bằng chứng nào hỗ trợ nhận định đó?
- Nếu xảy ra, hậu quả có thể nghiêm trọng đến đâu?
- Các biện pháp kiểm soát hiện tại có tác dụng như thế nào?
- Mức rủi ro có đáp ứng tiêu chí chấp nhận của tổ chức không?
- Ai cần quyết định, thực hiện hành động hoặc chấp nhận rủi ro còn lại?

Một đánh giá tốt tạo ra cơ sở minh bạch để lựa chọn hành động. Nó không loại bỏ hoàn toàn sự không chắc chắn và cũng không bảo đảm rằng mọi sự cố đều đã được dự đoán.

## 2. Ba hoạt động cấu thành đánh giá rủi ro

Đánh giá rủi ro thường được triển khai qua ba hoạt động liên kết với nhau: nhận diện, phân tích và đánh giá. Có thể lặp lại các hoạt động này khi xuất hiện thông tin mới hoặc bối cảnh thay đổi.

```mermaid
flowchart TD
    A[Phạm vi, bối cảnh và tiêu chí] --> B[Nhận diện rủi ro]
    B --> C[Phân tích rủi ro]
    C --> D[Đánh giá rủi ro]
    D --> E{Đáp ứng tiêu chí chấp nhận?}
    E -->|Có| F[Ghi nhận quyết định và theo dõi]
    E -->|Không| G[Chuyển sang xem xét xử lý rủi ro]
    G --> H[Đánh giá lại rủi ro còn lại]
    H --> D
```

### Nhận diện rủi ro (risk identification)

Nhận diện rủi ro là tìm, mô tả và ghi lại những rủi ro có thể ảnh hưởng đến mục tiêu trong phạm vi đánh giá. Nhóm đánh giá xem xét tài sản, quy trình, nguồn rủi ro, mối đe dọa, điểm yếu, sự kiện có thể xảy ra và hậu quả.

Ví dụ, với cổng thông tin nhân sự, nhóm có thể nhận diện kịch bản kẻ tấn công sử dụng thông tin đăng nhập bị đánh cắp để truy cập hồ sơ nhân viên. Kịch bản có thể liên quan đến email giả mạo, tài khoản thiếu xác thực đa yếu tố và hoạt động giám sát đăng nhập chưa đầy đủ.

Đầu ra của bước này là các mô tả rủi ro đủ rõ để phân tích. Câu “có hacker” hoặc “hệ thống có lỗ hổng” chưa phải mô tả hoàn chỉnh vì chưa nêu kịch bản, tài sản và hậu quả.

### Phân tích rủi ro (risk analysis)

Phân tích rủi ro giúp hiểu bản chất và mức độ của từng rủi ro. Nhóm đánh giá xem xét nguyên nhân, điều kiện, khả năng xảy ra, tác động, mức độ không chắc chắn và các biện pháp kiểm soát hiện có.

Ví dụ, nhóm có thể xem xét mức độ phơi lộ của cổng nhân sự, tần suất email giả mạo, số lượng tài khoản chưa bật xác thực đa yếu tố, quyền truy cập của tài khoản và khả năng phát hiện đăng nhập bất thường. Tác động được xem xét qua loại dữ liệu có thể bị lộ, số người bị ảnh hưởng, nghĩa vụ thông báo, chi phí điều tra và ảnh hưởng đến hoạt động nhân sự.

Đầu ra là kết quả phân tích, chẳng hạn mô tả định tính, điểm số, khoảng ước lượng hoặc phân bố xác suất nếu có dữ liệu phù hợp. Kết quả cần nêu rõ cơ sở, giả định và giới hạn.

### Đánh giá rủi ro (risk evaluation)

Đánh giá rủi ro là so sánh kết quả phân tích với tiêu chí rủi ro của tổ chức để xác định rủi ro có thể chấp nhận, cần theo dõi hay cần ưu tiên xử lý. Bước này đưa kết quả phân tích vào bối cảnh mục tiêu, nghĩa vụ và khẩu vị rủi ro.

Ví dụ, tổ chức có thể quy định mọi rủi ro có khả năng làm lộ dữ liệu nhạy cảm trên diện rộng phải được trình người có thẩm quyền xem xét, kể cả khi điểm số tổng hợp chưa nằm trong nhóm cao nhất. Khi đó, tiêu chí về loại tác động cũng có vai trò trong quyết định, không chỉ điểm số.

Đầu ra là quyết định về mức độ chấp nhận và thứ tự ưu tiên, cùng lý do và người có thẩm quyền quyết định. Rủi ro không đáp ứng tiêu chí thường được chuyển sang quá trình xử lý rủi ro.

## 3. Đánh giá rủi ro khác gì xử lý rủi ro?

Hai hoạt động này liên quan chặt chẽ nhưng trả lời các câu hỏi khác nhau:

| Hoạt động | Câu hỏi chính | Đầu ra điển hình |
|---|---|---|
| Nhận diện rủi ro | Điều gì có thể xảy ra và ảnh hưởng đến mục tiêu nào? | Danh sách hoặc mô tả kịch bản rủi ro. |
| Phân tích rủi ro | Khả năng, tác động và kiểm soát hiện tại có ý nghĩa ra sao? | Mức phân tích, điểm số hoặc ước lượng cùng giả định. |
| Đánh giá rủi ro | Kết quả có đáp ứng tiêu chí chấp nhận và ưu tiên nào? | Quyết định chấp nhận, theo dõi hoặc yêu cầu xử lý. |
| Xử lý rủi ro (risk treatment) | Cần thay đổi điều gì để điều chỉnh rủi ro? | Biện pháp, kế hoạch, người phụ trách, thời hạn và rủi ro còn lại dự kiến. |

Ví dụ, phát hiện rằng máy chủ có thể bị mã độc mã hóa dữ liệu là một phần của nhận diện. Ước lượng khả năng và thời gian gián đoạn là phân tích. So sánh kết quả với mức gián đoạn tối đa mà tổ chức chấp nhận là đánh giá. Triển khai phân đoạn mạng, sao lưu bất biến và diễn tập khôi phục là xử lý rủi ro.

Đánh giá rủi ro có thể được thực hiện lại sau khi các biện pháp xử lý đã triển khai để xác định rủi ro còn lại. Kế hoạch chưa triển khai không được tính như một kiểm soát đang hoạt động; hiệu lực của kiểm soát cần được xác minh bằng bằng chứng phù hợp.

## 4. Xác định phạm vi, bối cảnh và tiêu chí

Trước khi chấm điểm hoặc ước lượng, tổ chức cần xác định rõ điều gì đang được đánh giá và cách kết quả sẽ được sử dụng. Nếu thiếu bước chuẩn bị này, hai nhóm có thể đưa ra các điểm số khác nhau dù cùng xem xét một kịch bản.

### Phạm vi đánh giá

Phạm vi cần chỉ rõ:

- Đơn vị, dịch vụ, quy trình, hệ thống hoặc dự án được đánh giá.
- Dữ liệu và tài sản nằm trong phạm vi, cùng các phụ thuộc quan trọng.
- Ranh giới với nhà cung cấp, đối tác, hệ thống tích hợp và môi trường bên ngoài.
- Khoảng thời gian, thời điểm và các giả định về hoạt động.
- Mục tiêu, quyết định hoặc yêu cầu quản trị mà kết quả đánh giá cần hỗ trợ.

Ví dụ, “đánh giá rủi ro hệ thống công nghệ thông tin” là phạm vi quá rộng. Mô tả rõ hơn có thể là “đánh giá rủi ro đối với dịch vụ tiếp nhận và xử lý đơn hàng trực tuyến, gồm ứng dụng, cơ sở dữ liệu, dịch vụ định danh và nhà cung cấp hạ tầng, trong điều kiện vận hành bình thường và giai đoạn cao điểm”.

### Bối cảnh nội bộ và bên ngoài

Bối cảnh nội bộ gồm mục tiêu kinh doanh, cơ cấu quản trị, vai trò, năng lực nhân sự, kiến trúc hệ thống, quy trình, văn hóa, nguồn lực và các biện pháp kiểm soát đang có. Bối cảnh bên ngoài gồm khách hàng, nhà cung cấp, đối thủ, môi trường pháp lý, yêu cầu hợp đồng, xu hướng công nghệ và phương thức đe dọa.

Bối cảnh quyết định cách hiểu khả năng và tác động. Một giờ gián đoạn có thể ít ảnh hưởng với hệ thống báo cáo nội bộ nhưng gây hậu quả nghiêm trọng với dịch vụ thanh toán đang xử lý giao dịch trực tiếp.

### Tiêu chí rủi ro (risk criteria)

Tiêu chí rủi ro là các điều kiện tham chiếu để tổ chức đánh giá mức độ quan trọng và khả năng chấp nhận rủi ro. Tiêu chí nên được thống nhất trước khi phân tích và có thể bao gồm:

- Thang đo khả năng xảy ra và mức độ tác động.
- Ngưỡng phân loại rủi ro thấp, trung bình, cao hoặc nghiêm trọng.
- Các loại tác động cần xem xét: bảo mật, toàn vẹn, sẵn sàng, pháp lý, tài chính, vận hành, an toàn con người và uy tín.
- Khẩu vị rủi ro và mức chịu đựng rủi ro của tổ chức.
- Các điều kiện bắt buộc phải báo cáo hoặc chuyển cấp, bất kể điểm số tổng hợp.
- Người hoặc cấp có thẩm quyền chấp nhận từng loại rủi ro.

Khẩu vị rủi ro thể hiện mức và loại rủi ro mà tổ chức sẵn sàng theo đuổi hoặc duy trì để đạt mục tiêu. Mức chịu đựng rủi ro cụ thể hóa giới hạn có thể chấp nhận trong một hoạt động hoặc chỉ tiêu. Ví dụ, tổ chức có thể có khẩu vị rất thấp đối với việc tiết lộ dữ liệu định danh nhưng chấp nhận một mức gián đoạn ngắn của hệ thống báo cáo nội bộ.

Tiêu chí cần được phê duyệt, truyền đạt và áp dụng nhất quán. Khi mục tiêu, quy định hoặc mức chấp nhận thay đổi, tổ chức cần xem xét cập nhật tiêu chí.

## 5. Phân tích khả năng xảy ra và tác động

### Khả năng xảy ra (likelihood)

Khả năng xảy ra thể hiện mức độ có thể xảy ra của một kịch bản trong khoảng thời gian và điều kiện đã xác định. Đây không chỉ là số lần sự kiện từng xảy ra. Nhóm đánh giá có thể xem xét:

- Lịch sử sự cố và tình huống suýt xảy ra trong tổ chức hoặc ngành.
- Mức độ phơi lộ của hệ thống, dữ liệu và tài khoản.
- Năng lực, động cơ và cơ hội của tác nhân đe dọa nếu có.
- Mức độ phổ biến và độ khó của phương thức khai thác.
- Tần suất hoạt động, số lượng giao dịch hoặc số lần có thể tiếp xúc với sự kiện.
- Hiệu lực của kiểm soát phòng ngừa, phát hiện và phản ứng.
- Những thay đổi sắp tới có thể làm tăng hoặc giảm khả năng.

Khi dùng thang định tính, tổ chức cần mô tả ý nghĩa từng mức. Ví dụ, thang năm mức có thể được định nghĩa như sau:

| Mức | Nhãn tham khảo | Diễn giải minh họa |
|---:|---|---|
| 1 | Hiếm | Chỉ có thể xảy ra trong điều kiện đặc biệt; chưa có dấu hiệu đáng kể trong bối cảnh đánh giá. |
| 2 | Ít khả năng | Có thể xảy ra nhưng cần một số điều kiện ít gặp. |
| 3 | Có thể | Có cơ sở để xảy ra trong khoảng thời gian đánh giá; đã có dấu hiệu hoặc trường hợp tương tự. |
| 4 | Nhiều khả năng | Điều kiện thuận lợi đã tồn tại hoặc sự kiện đã xuất hiện lặp lại. |
| 5 | Gần như chắc chắn | Dự kiến xảy ra thường xuyên hoặc đã có bằng chứng mạnh cho thấy sẽ xảy ra trong thời gian đánh giá. |

Các mô tả trên chỉ là ví dụ. Tổ chức phải xác định khoảng thời gian và bằng chứng phù hợp cho từng mức. “Hiếm” trong một tháng có thể mang ý nghĩa khác “hiếm” trong năm năm.

### Mức độ tác động (impact)

Tác động mô tả mức độ hậu quả nếu kịch bản xảy ra. Không nên chỉ nhìn vào chi phí trực tiếp. Một sự cố có thể đồng thời ảnh hưởng đến nhiều mục tiêu:

- **Bảo mật:** dữ liệu bị xem, sao chép hoặc tiết lộ cho người không có thẩm quyền.
- **Toàn vẹn:** dữ liệu hoặc giao dịch bị sửa, xóa hay làm sai lệch.
- **Sẵn sàng:** hệ thống hoặc thông tin không thể truy cập khi cần.
- **Pháp lý và tuân thủ:** vi phạm nghĩa vụ hợp đồng, quy định hoặc cam kết với khách hàng.
- **Vận hành:** công việc bị chậm, gián đoạn hoặc phải thực hiện thủ công.
- **Tài chính:** mất doanh thu, chi phí điều tra, khắc phục, bồi thường hoặc khôi phục.
- **Uy tín và niềm tin:** khách hàng, nhân viên hoặc đối tác mất niềm tin.
- **An toàn con người:** thông tin hoặc dịch vụ bị gián đoạn có thể ảnh hưởng đến sức khỏe và an toàn.

Thang năm mức có thể được diễn giải như sau:

| Mức | Nhãn tham khảo | Diễn giải minh họa |
|---:|---|---|
| 1 | Không đáng kể | Ảnh hưởng cục bộ, xử lý nhanh, không làm gián đoạn mục tiêu quan trọng. |
| 2 | Nhỏ | Ảnh hưởng hạn chế, cần nguồn lực xử lý thông thường, ít tác động đến khách hàng. |
| 3 | Trung bình | Gián đoạn hoặc tổn thất đáng kể trong một đơn vị; cần phối hợp nhiều bộ phận để khắc phục. |
| 4 | Lớn | Ảnh hưởng đến dịch vụ quan trọng, nhiều khách hàng hoặc nghĩa vụ tuân thủ; cần lãnh đạo tham gia xử lý. |
| 5 | Nghiêm trọng | Đe dọa mục tiêu trọng yếu, gây gián đoạn diện rộng hoặc hậu quả pháp lý, tài chính, an toàn hay uy tín rất lớn. |

Khi có nhiều loại tác động, tổ chức cần quy định cách tổng hợp. Có thể dùng tác động nghiêm trọng nhất, đánh giá riêng từng chiều hoặc áp dụng quy tắc chuyên biệt cho dữ liệu nhạy cảm và dịch vụ thiết yếu. Không nên lấy trung bình một cách máy móc nếu nó làm giảm nhẹ một hậu quả đặc biệt nghiêm trọng.

### Vai trò của kiểm soát hiện có

Phân tích cần xem xét các biện pháp đang thực sự vận hành và mức độ hiệu quả của chúng. Ví dụ:

- Kiểm soát phòng ngừa: xác thực đa yếu tố, phân quyền tối thiểu, phân đoạn mạng, quản lý bản vá.
- Kiểm soát phát hiện: giám sát nhật ký, cảnh báo hành vi bất thường, phát hiện mã độc.
- Kiểm soát ứng phó và phục hồi: quy trình ứng phó sự cố, sao lưu, phương án dự phòng và diễn tập khôi phục.

Không chỉ ghi “đã có chính sách” là đủ để kết luận kiểm soát hiệu quả. Cần kiểm tra việc triển khai, phạm vi bao phủ, mức tuân thủ, kết quả thử nghiệm và bằng chứng vận hành. Một biện pháp có thể tồn tại trên tài liệu nhưng không hoạt động ở một số hệ thống hoặc nhóm người dùng.

## 6. Phương pháp đánh giá rủi ro

Tùy mục tiêu, dữ liệu và nguồn lực, tổ chức có thể chọn phương pháp định tính, bán định lượng hoặc định lượng. Một đánh giá có thể kết hợp nhiều phương pháp cho các kịch bản khác nhau.

### Định tính (qualitative)

Định tính sử dụng mô tả và thang phân loại như thấp, trung bình, cao hoặc hiếm, có thể, gần như chắc chắn. Phương pháp phù hợp khi dữ liệu số còn hạn chế, cần thảo luận với nhiều bên liên quan hoặc cần sàng lọc nhanh nhiều rủi ro.

Ưu điểm là dễ trao đổi và triển khai. Hạn chế là kết quả có thể phụ thuộc vào nhận định của người đánh giá. Cần định nghĩa thang đo, ghi rõ lý do và lưu bằng chứng để hạn chế khác biệt giữa các nhóm.

### Bán định lượng (semi-quantitative)

Bán định lượng gán điểm số cho các mức định tính để hỗ trợ so sánh và xếp ưu tiên. Ví dụ, khả năng và tác động được chấm từ 1 đến 5; điểm tổng hợp có thể tính bằng tích hai giá trị:

\[
R = L \times I
\]

Trong đó, `R` là điểm rủi ro tham khảo, `L` là điểm khả năng và `I` là điểm tác động. Nếu `L=4` và `I=5`, điểm tổng hợp là 20.

Một quy ước minh họa có thể chia điểm thành các dải: 1–4 thấp, 5–9 trung bình, 10–16 cao và 17–25 nghiêm trọng. Đây không phải ngưỡng phổ quát. Tổ chức phải thiết kế dải điểm, quy tắc chuyển cấp và tiêu chí chấp nhận phù hợp với mục tiêu, khẩu vị và nghĩa vụ của mình.

Phép nhân giúp sắp xếp tương đối nhưng có giới hạn: điểm số là thứ bậc quy ước, không chứng minh rằng rủi ro 20 lớn gấp đôi rủi ro 10. Hai kịch bản có cùng tích cũng có thể mang ý nghĩa rất khác, chẳng hạn khả năng cao với tác động vừa phải và khả năng thấp với tác động thảm khốc. Cần xem xét cả điểm thành phần và điều kiện chuyển cấp đặc biệt.

### Định lượng (quantitative)

Định lượng ước lượng rủi ro bằng giá trị số có ý nghĩa đo lường, chẳng hạn xác suất, tần suất, thời gian gián đoạn hoặc tổn thất tài chính trong một khoảng thời gian xác định. Phương pháp có thể hỗ trợ phân tích chi phí, lựa chọn đầu tư và so sánh phương án khi dữ liệu đủ tin cậy.

Ví dụ, tổ chức có thể ước lượng số giờ gián đoạn dự kiến trong năm, chi phí mỗi giờ ngừng dịch vụ và chi phí khôi phục. Tuy nhiên, số liệu cần có nguồn, giả định và khoảng bất định. Nếu thiếu dữ liệu hoặc sự kiện hiếm có hậu quả rất lớn, một con số đơn lẻ dễ tạo cảm giác chính xác quá mức.

Không phải mọi rủi ro đều có thể quy đổi thành tiền. Tác động pháp lý, niềm tin, an toàn con người hoặc vi phạm nghĩa vụ có thể cần tiêu chí riêng và quyết định của người có thẩm quyền.

## 7. Ví dụ thực hành: đánh giá rủi ro mã độc tống tiền

Một doanh nghiệp vận hành hệ thống quản lý đơn hàng và lưu bản sao dữ liệu trên thiết bị kết nối thường xuyên với mạng nội bộ. Máy chủ có thể bị mã độc tống tiền mã hóa dữ liệu. Tổ chức có phần mềm bảo vệ điểm cuối và sao lưu hằng ngày, nhưng chưa diễn tập khôi phục gần đây; một số máy chủ chưa được vá đúng thời hạn.

### Nhận diện kịch bản

> Mã độc tống tiền có thể xâm nhập qua thiết bị hoặc tài khoản bị xâm phạm, khai thác máy chủ chưa được cập nhật và lan sang thiết bị sao lưu đang kết nối mạng, khiến dữ liệu đơn hàng không thể truy cập hoặc khôi phục kịp thời, làm gián đoạn hoạt động bán hàng.

### Phân tích khả năng

Nhóm đánh giá xem xét lịch sử cảnh báo mã độc, mức độ phơi lộ của máy chủ, tình trạng bản vá, phạm vi bảo vệ điểm cuối, quyền ghi vào kho sao lưu, khả năng phân đoạn mạng và kết quả giám sát. Vì một số máy chủ chưa được vá đúng hạn và bản sao lưu vẫn kết nối mạng, nhóm có cơ sở xem khả năng xảy ra là mức 4 theo thang nội bộ.

### Phân tích tác động

Nếu dữ liệu đơn hàng không thể truy cập, doanh nghiệp có thể không xử lý được đơn mới, giao hàng bị chậm, phát sinh chi phí khôi phục và ảnh hưởng đến khách hàng. Nếu sự cố kéo dài trong giai đoạn cao điểm, tác động đến doanh thu và uy tín có thể lớn. Nhóm chấm tác động mức 4 theo tiêu chí minh họa.

### Đánh giá theo tiêu chí

Với thang bán định lượng 1–5, điểm tham khảo là:

\[
R = 4 \times 4 = 16
\]

Nếu quy ước nội bộ xếp 10–16 là cao, kịch bản nằm ở mức cao và cần được xem xét xử lý. Điểm số này chỉ là kết quả theo tiêu chí giả định của ví dụ. Nhóm vẫn cần trình bày lý do, các kiểm soát đang có, bằng chứng và điều kiện có thể khiến mức đánh giá thay đổi.

### Kết quả và quyết định tiếp theo

Nhóm đề xuất vá máy chủ theo mức ưu tiên, phân đoạn mạng, hạn chế quyền ghi vào bản sao lưu, tạo bản sao lưu ngoại tuyến hoặc bất biến và tổ chức diễn tập khôi phục. Người sở hữu rủi ro và cấp quản lý có thẩm quyền xem xét kế hoạch, thời hạn và nguồn lực. Sau khi kiểm soát được triển khai và kiểm chứng, nhóm đánh giá lại khả năng, tác động và rủi ro còn lại.

Ví dụ cho thấy đánh giá rủi ro kết nối mô tả kịch bản với bằng chứng, tiêu chí và quyết định. Điểm số chỉ hỗ trợ trao đổi; quyết định vẫn cần xét bối cảnh hoạt động và hậu quả cụ thể.

## 8. Rủi ro vốn có, rủi ro hiện tại và rủi ro còn lại

Một số phương pháp phân biệt các trạng thái rủi ro để làm rõ vai trò của kiểm soát:

- **Rủi ro vốn có (inherent risk):** mức rủi ro khi chưa tính đến tác động của các biện pháp kiểm soát.
- **Rủi ro hiện tại (current risk):** mức rủi ro trong điều kiện hiện tại, sau khi xem xét các kiểm soát đang vận hành.
- **Rủi ro còn lại (residual risk):** mức rủi ro còn tồn tại sau khi các biện pháp xử lý đã được triển khai và hiệu lực của chúng được xem xét.

Không phải tổ chức hoặc phương pháp nào cũng dùng đủ ba nhãn này; một số phương pháp chỉ phân biệt rủi ro vốn có và rủi ro còn lại. Cần định nghĩa thuật ngữ trong quy trình nội bộ để mọi người hiểu cùng một cách.

Ví dụ, trước khi có xác thực đa yếu tố, kịch bản chiếm quyền tài khoản có thể có khả năng cao. Khi xác thực đa yếu tố và giám sát đăng nhập đã vận hành, khả năng có thể giảm và tạo ra mức rủi ro hiện tại thấp hơn. Nếu tổ chức tiếp tục triển khai quy trình thu hồi phiên đăng nhập và kiểm soát khôi phục tài khoản, rủi ro còn lại có thể giảm thêm. Mỗi mức chỉ được điều chỉnh khi có bằng chứng rằng kiểm soát tương ứng đã hoạt động.

Tác động không nhất thiết giảm cùng với khả năng. Một kiểm soát phòng ngừa có thể làm sự kiện khó xảy ra hơn nhưng không làm giảm hậu quả nếu sự kiện vẫn xảy ra. Ngược lại, sao lưu và phương án khôi phục có thể giảm tác động mà không ngăn được cuộc tấn công ban đầu.

## 9. Bằng chứng, ghi nhận và trách nhiệm

Kết quả đánh giá cần đủ thông tin để người khác có thể hiểu và xem xét lại. Một bản ghi nên bao gồm:

| Trường | Nội dung |
|---|---|
| Mã và tên rủi ro | Định danh và mô tả kịch bản rõ ràng. |
| Phạm vi và mục tiêu | Hệ thống, dữ liệu, dịch vụ và mục tiêu được đánh giá. |
| Nguồn, nguyên nhân và sự kiện | Các yếu tố dẫn đến kịch bản và điều có thể xảy ra. |
| Hậu quả | Ảnh hưởng đến bảo mật, toàn vẹn, sẵn sàng và mục tiêu liên quan. |
| Kiểm soát hiện có | Biện pháp đang vận hành, phạm vi và bằng chứng hiệu lực. |
| Khả năng và tác động | Mức, điểm số hoặc ước lượng cùng lý do. |
| Kết quả đánh giá | Mức ưu tiên và so sánh với tiêu chí chấp nhận. |
| Giả định và độ tin cậy | Điều chưa chắc chắn, nguồn dữ liệu và giới hạn phân tích. |
| Người sở hữu rủi ro | Người có trách nhiệm theo dõi và đề xuất quyết định. |
| Quyết định và bước tiếp theo | Chấp nhận, theo dõi, chuyển cấp hoặc xử lý; người quyết định và thời hạn. |
| Thời điểm rà soát | Ngày đánh giá và điều kiện cần đánh giá lại. |

**Người thực hiện phân tích và người chấp nhận rủi ro có thể là hai vai trò khác nhau.** Nhóm kỹ thuật có thể cung cấp bằng chứng về lỗ hổng và kiểm soát, chủ quy trình mô tả tác động vận hành, bộ phận pháp chế giải thích nghĩa vụ, còn người có thẩm quyền quản lý mục tiêu quyết định chấp nhận hoặc yêu cầu xử lý theo quy định nội bộ.

Phải ghi lại lý do nếu tổ chức chấp nhận một rủi ro cao hoặc khác với khuyến nghị của nhóm đánh giá. Quyết định cần được đưa ra bởi đúng cấp thẩm quyền, có thời hạn hoặc điều kiện rà soát nếu phù hợp. Việc một nhóm kỹ thuật chưa thể khắc phục ngay không tự động đồng nghĩa tổ chức đã chấp nhận rủi ro.

## 10. Khi nào cần đánh giá lại?

Đánh giá rủi ro không chỉ thực hiện một lần khi bắt đầu dự án. Cần xem xét lại khi có thay đổi có thể làm thay đổi kịch bản, khả năng, tác động hoặc hiệu lực kiểm soát, chẳng hạn:

- Triển khai hệ thống, ứng dụng, dữ liệu hoặc dịch vụ mới.
- Thay đổi kiến trúc, cấu hình, kết nối hoặc quyền truy cập.
- Thay đổi nhà cung cấp, nhà thầu phụ hoặc điều khoản dịch vụ.
- Xuất hiện lỗ hổng nghiêm trọng, phương thức tấn công mới hoặc thông tin tình báo có liên quan.
- Xảy ra sự cố, tình huống suýt xảy ra hoặc phát hiện kiểm toán mới.
- Thay đổi quy định, hợp đồng, mục tiêu kinh doanh hoặc khẩu vị rủi ro.
- Kiểm soát không đạt yêu cầu, hết hiệu lực hoặc không còn bao phủ phạm vi.

Tổ chức cũng nên đặt chu kỳ rà soát định kỳ dựa trên mức độ quan trọng và tốc độ thay đổi của phạm vi. Dịch vụ thiết yếu hoặc môi trường biến động nhanh thường cần được xem xét thường xuyên hơn hệ thống ổn định, ít tác động.

## 11. Lỗi thường gặp khi đánh giá rủi ro

- **Chấm điểm trước khi xác định kịch bản:** khiến các thành viên đánh giá những sự kiện khác nhau nhưng ghi chung một mức rủi ro. Hãy mô tả rõ tài sản, sự kiện và hậu quả trước.
- **Không thống nhất tiêu chí:** cùng một mức “cao” nhưng mỗi người hiểu khác nhau. Hãy định nghĩa thang đo, khoảng thời gian và điều kiện chuyển cấp.
- **Chỉ nhìn vào điểm số:** điểm tổng hợp có thể che khuất một tác động đặc biệt nghiêm trọng hoặc nghĩa vụ bắt buộc. Cần xem xét điểm thành phần và tiêu chí định tính.
- **Tính kiểm soát dự kiến như kiểm soát hiện có:** làm mức rủi ro thấp giả tạo. Chỉ tính kiểm soát đã triển khai và có bằng chứng phù hợp.
- **Dùng dữ liệu cũ hoặc giả định không ghi rõ:** làm kết quả không phản ánh bối cảnh hiện tại. Hãy ghi nguồn dữ liệu, thời điểm và mức tin cậy.
- **Đồng nhất đánh giá với xử lý:** đề xuất biện pháp không thay thế cho việc phân tích và so sánh với tiêu chí. Cần có bước quyết định riêng và giao trách nhiệm.
- **Không xác định người sở hữu:** khiến rủi ro không được theo dõi và quyết định chấp nhận không rõ thẩm quyền.
- **Không đánh giá lại:** khiến điểm số và quyết định tiếp tục được sử dụng dù hệ thống hoặc mối đe dọa đã thay đổi.

## 12. Bài tập áp dụng

Một trường đại học sử dụng hệ thống quản lý học tập để lưu thông tin sinh viên, kết quả học tập và tài liệu giảng dạy. Hệ thống được vận hành trên nền tảng đám mây. Giảng viên và sinh viên truy cập qua Internet; tài khoản quản trị do một nhóm nhỏ quản lý. Hệ thống có sao lưu nhưng chưa kiểm tra khôi phục trong sáu tháng. Trong kỳ đăng ký học phần, hệ thống phải phục vụ lượng truy cập tăng cao.

**Yêu cầu:**

1. Xác định phạm vi, mục tiêu và ít nhất hai phụ thuộc quan trọng của hệ thống.
2. Viết hai kịch bản rủi ro: một kịch bản ảnh hưởng đến bảo mật hoặc toàn vẹn dữ liệu và một kịch bản ảnh hưởng đến tính sẵn sàng.
3. Với mỗi kịch bản, nêu nguồn, nguyên nhân, sự kiện và hậu quả.
4. Đề xuất thang đánh giá khả năng và tác động, giải thích tiêu chí cho từng mức được chọn.
5. Xác định kiểm soát hiện có nào cần kiểm chứng và bằng chứng cần thu thập.
6. So sánh kết quả với tiêu chí chấp nhận giả định của trường và đề xuất bước tiếp theo.

**Gợi ý phân tích:**

- Mục tiêu có thể gồm bảo vệ hồ sơ sinh viên và kết quả học tập, duy trì khả năng đăng ký học phần đúng thời hạn.
- Kịch bản bảo mật hoặc toàn vẹn có thể liên quan đến tài khoản quản trị bị chiếm quyền, quyền truy cập quá rộng hoặc dữ liệu bị sửa trái phép.
- Kịch bản sẵn sàng có thể liên quan đến quá tải trong kỳ đăng ký hoặc gián đoạn nền tảng đám mây.
- Bằng chứng cần xem xét gồm cấu hình quyền, trạng thái xác thực, nhật ký truy cập, năng lực hạ tầng, cam kết dịch vụ, kết quả kiểm thử tải và biên bản kiểm tra khôi phục.
- Nếu trường đặt yêu cầu nghiêm ngặt về thời hạn đăng ký, thời gian gián đoạn có thể có tác động lớn ngay cả khi không làm lộ dữ liệu.

## Ghi nhớ

- Risk assessment gồm nhận diện, phân tích và đánh giá rủi ro theo tiêu chí đã xác định.
- Nhận diện mô tả kịch bản; phân tích xem xét khả năng, tác động, kiểm soát và độ không chắc chắn; đánh giá so sánh kết quả với tiêu chí để xác định chấp nhận và ưu tiên.
- Phạm vi, bối cảnh và tiêu chí cần rõ trước khi phân tích để kết quả nhất quán và có thể giải thích.
- Thang điểm chỉ là công cụ hỗ trợ. Cần xem xét bằng chứng, điểm thành phần, tác động đặc biệt và nghĩa vụ của tổ chức.
- Kiểm soát chỉ được tính khi đã triển khai và có bằng chứng phù hợp về hiệu lực.
- Kết quả cần có người sở hữu, người quyết định, giả định, bằng chứng và thời điểm rà soát.

Đánh giá rủi ro cung cấp cơ sở cho quyết định quản trị: lựa chọn biện pháp ứng phó, phân bổ nguồn lực, chấp nhận rủi ro còn lại và theo dõi thay đổi. Khi bối cảnh hoặc bằng chứng thay đổi, tổ chức cần xem xét lại đánh giá để các quyết định tiếp tục phù hợp với mục tiêu và khẩu vị rủi ro.
