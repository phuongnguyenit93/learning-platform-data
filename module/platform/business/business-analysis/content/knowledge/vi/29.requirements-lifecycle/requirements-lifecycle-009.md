# Lưu trữ, tái sử dụng và ngừng hiệu lực yêu cầu

Một dự án có thể kết thúc trong khi quy tắc nghiệp vụ mà dự án triển khai vẫn tiếp tục có hiệu lực. Ngược lại, một tài liệu vẫn còn trên kho dùng chung có thể chỉ là bằng chứng lịch sử, không còn là căn cứ cho phát triển mới. BA cần làm rõ cả hai tình huống để người đọc biết yêu cầu nào được dùng, dùng ở đâu và dựa trên quyết định nào.

Bài học này thuộc chủ đề vòng đời yêu cầu trong Business Analysis. Trọng tâm là duy trì tri thức yêu cầu sau bàn giao, đánh giá khả năng dùng lại và xử lý việc ngừng áp dụng mà vẫn giữ được dấu vết cần thiết. Việc mô hình hóa BPMN, diễn đạt quyết định bằng DMN, đối soát dữ liệu, nghiệm thu và đánh giá sau thay đổi đều phụ thuộc vào một câu hỏi chung: các bên có đang sử dụng đúng yêu cầu, đúng phiên bản và đúng bối cảnh hay không?

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt lưu trữ, lưu trữ hồ sơ lịch sử, sao lưu, ngừng hiệu lực và xóa.
- Thiết kế hồ sơ đủ để tìm lại yêu cầu và hiểu phạm vi áp dụng của từng phiên bản.
- Chọn cách tái sử dụng phù hợp, đồng thời giữ nguồn gốc và đánh giá lại bối cảnh.
- Lập phương án ngừng hiệu lực có xét phụ thuộc, giao dịch đang xử lý, bằng chứng và thay thế.
- Xác định thông tin phải được xác nhận thay vì tự đặt thời hạn lưu giữ, thẩm quyền hay chính sách.
- Nhận diện tác động của thay đổi yêu cầu tới các phép đo thời gian chờ và tỷ lệ chuyển sai cấp.

Trong *The Business Analysis Standard*, IIBA mô tả việc duy trì yêu cầu và thiết kế là hoạt động giữ tính chính xác, nhất quán xuyên suốt và sau sáng kiến thay đổi, đồng thời hỗ trợ tái sử dụng trong giải pháp khác. Vì vậy, hoàn tất bàn giao không làm mất nhu cầu quản lý yêu cầu. [IIBA — Maintain Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=38)

Các bảng, trường thông tin và quy trình bên dưới là cách tổ chức thực hành cho bài học, không phải một bộ trạng thái bắt buộc cho mọi doanh nghiệp.

## 2. Phân biệt các hành động thường bị gộp chung

### 2.1. Lưu trữ không tự nói lên hiệu lực

“Đã lưu” chỉ cho biết nội dung đã được ghi vào một nơi có thể truy cập theo cơ chế của tổ chức. Nó chưa trả lời nội dung đã được xác nhận hay chưa, áp dụng cho đối tượng nào, còn được dùng cho công việc mới hay chỉ phục vụ tra cứu.

| Khái niệm | Câu hỏi chính | Kết quả mong đợi | Điều không thể suy ra chỉ từ hành động đó |
|---|---|---|---|
| Lưu trữ trong kho yêu cầu | Nội dung nằm ở đâu và tìm bằng cách nào? | Có định danh, nội dung và cách truy cập | Yêu cầu đã được chấp thuận hoặc đang có hiệu lực |
| Sao lưu | Có thể khôi phục khi mất hoặc hỏng dữ liệu không? | Có bản phục hồi theo cơ chế được thiết lập | Người dùng đã biết bản nào là nguồn chính thức |
| Lưu trữ hồ sơ lịch sử | Cần giữ phiên bản và bằng chứng nào để tra cứu? | Có hồ sơ đọc lại được, thể hiện rõ trạng thái lịch sử | Quy tắc bên trong đã hết hiệu lực nghiệp vụ |
| Ngừng hiệu lực | Yêu cầu hoặc phiên bản không còn áp dụng trong phạm vi nào? | Có quyết định, phạm vi và điều kiện kết thúc áp dụng | Tính năng đã bị tắt hoặc dữ liệu đã được xóa |
| Xóa | Nội dung nào bị loại bỏ và theo căn cứ nào? | Việc loại bỏ được thực hiện theo quyết định và nghĩa vụ áp dụng | Tất cả bản sao, liên kết và dữ liệu liên quan đã tự biến mất |

Sao lưu bảo vệ khả năng khôi phục. Kho yêu cầu phục vụ hiểu biết và phối hợp công việc. Một thư mục sao lưu chứa hàng trăm bản xuất không thay thế được danh mục yêu cầu hiện hành có người chịu trách nhiệm.

### 2.2. Đóng công việc khác với kết thúc hiệu lực nghiệp vụ

Cần tách ít nhất ba chiều:

1. **Tình trạng công việc:** đang phân tích, đang triển khai, đã nghiệm thu hay đã đóng.
2. **Hiệu lực nghiệp vụ:** quy tắc có áp dụng cho phạm vi đang xét hay không.
3. **Cách quản lý hồ sơ:** đang được sử dụng thường xuyên, đã chuyển sang hồ sơ lịch sử hay đã được xử lý theo chính sách lưu giữ.

Một hạng mục “đã hoàn thành” có thể triển khai quy tắc còn được dùng mỗi ngày. Một bản nháp “đã hủy” có thể vẫn phải được giữ để giải thích vì sao phương án đó không được chọn. Một yêu cầu chưa triển khai cũng có thể được giữ làm ứng viên cho sáng kiến sau, nhưng không được giới thiệu như một khả năng hệ thống đang có.

Ví dụ giả lập: dự án phê duyệt chi phí đã bàn giao. Quy tắc phân cấp phê duyệt vẫn đang được vận hành theo bối cảnh đã xác nhận. Việc đóng dự án chỉ kết thúc công việc của dự án; nó không tự bãi bỏ quy tắc đó.

### 2.3. Ngừng một phiên bản khác với bỏ nhu cầu

Có thể ngừng dùng phiên bản cũ vì đã có phiên bản diễn đạt đầy đủ hơn. Điều này không đồng nghĩa nhu cầu nghiệp vụ tương ứng đã mất đi.

Ví dụ giả lập: một tài liệu quy trình cũ được thay bằng hồ sơ yêu cầu có liên kết tới mô hình BPMN và bảng quyết định. Nếu nội dung nghiệp vụ giữ nguyên, quyết định cần mô tả việc thay nguồn tham chiếu, không nên ghi mơ hồ “bỏ quy tắc phê duyệt”. Nếu nội dung có thay đổi, phải chỉ ra phần thay đổi và phạm vi ảnh hưởng.

Tương tự, ngừng một yêu cầu không tự cho phép:

- Tắt tác vụ đang chạy trong hệ thống.
- Gỡ kiểm soát đang bảo vệ giao dịch.
- Xóa dữ liệu giao dịch và nhật ký.
- Kết luận hệ thống tích hợp đã không còn phụ thuộc.
- Chuyển tất cả hồ sơ đang xử lý sang cơ chế mới.

Mỗi hành động cần được phân tích và quyết định theo phạm vi thực tế.

## 3. Hồ sơ yêu cầu cần giữ được điều gì?

Một câu mô tả được sao chép sang tài liệu mới thường mất phần quan trọng nhất: nguồn, bối cảnh và lý do tồn tại. Hồ sơ tốt phải giúp người đọc trả lời được “vì sao yêu cầu này có mặt?” và “có thể dùng nó cho trường hợp hiện tại không?”.

IREB mô tả truy vết yêu cầu bao gồm liên hệ về nguồn gốc, tới thiết kế, mã và kiểm thử, cũng như tới các yêu cầu phụ thuộc. Đây là cơ sở để tìm tác động khi dùng lại hoặc ngừng một yêu cầu. [IREB — CPRE Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary)

### 3.1. Nhóm thông tin thực hành

| Nhóm | Nội dung nên ghi | Giá trị khi tra cứu |
|---|---|---|
| Nhận diện | Mã ổn định, tên, loại yêu cầu, phiên bản | Phân biệt các nội dung gần giống và trỏ tới đúng bản |
| Nội dung | Phát biểu yêu cầu, điều kiện, kết quả, ngoại lệ đã xác nhận | Hiểu hành vi mong đợi |
| Nguồn và lý do | Nguồn phát sinh, nhu cầu, mục tiêu, căn cứ quyết định | Đánh giá lại tính phù hợp |
| Bối cảnh | Đơn vị, quy trình, đối tượng, hệ thống, điều kiện áp dụng | Tránh chuyển nguyên quy tắc sang phạm vi khác |
| Tình trạng | Tình trạng công việc, hiệu lực, cách quản lý hồ sơ | Phân biệt lịch sử với hiện hành |
| Quyết định | Nội dung quyết định, người hoặc vai trò có thẩm quyền, bằng chứng | Hiểu ai xác nhận điều gì |
| Thời điểm hoặc điều kiện | Bắt đầu áp dụng, kết thúc áp dụng, điều kiện chuyển đổi nếu có | Xử lý ranh giới phiên bản |
| Truy vết | Quy tắc, BPMN/DMN, thiết kế, API, dữ liệu, kiểm thử, bản phát hành | Tìm các bên và tài sản chịu ảnh hưởng |
| Kế thừa | Bản nguồn, bản thay thế, phần điều chỉnh, lý do | Theo dõi tái sử dụng và thay thế |
| Quản lý hồ sơ | Chủ trì duy trì, nơi lưu, quyền truy cập, căn cứ lưu giữ | Giữ khả năng sử dụng lâu dài |

Không phải mọi trường đều đã có giá trị ngay khi tạo yêu cầu. Có thể ghi rõ “chưa xác nhận” kèm câu hỏi và người cần làm rõ. Trường trống hoặc một ngày được điền tùy ý có thể khiến người dùng hiểu nhầm rằng quyết định đã tồn tại.

### 3.2. Phân biệt ngày ghi nhận và thời điểm áp dụng

Ngày BA cập nhật kho không nhất thiết là ngày quy tắc bắt đầu áp dụng. Ngày phê duyệt đề xuất cũng chưa chắc là ngày triển khai. Nên phân biệt các mốc theo nhu cầu thực tế:

- Khi nội dung được tạo hoặc sửa.
- Khi quyết định được xác nhận.
- Khi phiên bản được đưa vào một bản phát hành.
- Khi phiên bản áp dụng cho giao dịch hoặc nhóm đối tượng cụ thể.
- Khi hệ thống thực sự quan sát được hành vi tương ứng.

Nếu chỉ lưu một trường “ngày cập nhật”, nhóm có thể không tái dựng được quy tắc nào đã được dùng cho một giao dịch quá khứ. Cách xác định phiên bản theo ngày gửi, ngày tiếp nhận, nhóm khách hàng hay điều kiện khác phải được làm rõ; BA không tự chọn một mốc thay cơ quan có thẩm quyền.

### 3.3. Mã ổn định và phiên bản

Mã nhận diện giúp các tài sản liên quan trỏ tới cùng một yêu cầu. Phiên bản giúp phân biệt các lần thay đổi nội dung. Nếu đổi mã chỉ vì chuyển thư mục, liên kết cũ có thể bị đứt và người đọc có thể tưởng rằng đó là yêu cầu mới.

Một tham chiếu “xem yêu cầu mới nhất” thuận tiện cho người vận hành hôm nay, nhưng không đủ để tái hiện căn cứ nghiệm thu của một bản phát hành cũ. Tài sản lịch sử nên có cách nhận diện phiên bản đã dùng. Cách hiện thực có thể là liên kết phiên bản trong công cụ hoặc gói hồ sơ được chốt; điều quan trọng là người đọc lấy lại đúng nội dung, không chỉ đúng tiêu đề.

## 4. Tổ chức lưu trữ để người khác dùng đúng

### 4.1. Bắt đầu từ câu hỏi tra cứu

Kho yêu cầu nên hỗ trợ những câu hỏi công việc cụ thể:

- Quy tắc hiện áp dụng cho phạm vi này là gì?
- Bản phát hành này đã được nghiệm thu theo phiên bản nào?
- Vì sao một phương án bị từ chối hoặc thay thế?
- Có yêu cầu tương tự để tham khảo cho sáng kiến mới không?
- Nếu thay đổi nội dung này, những tài sản và bên sử dụng nào chịu tác động?
- Ai tiếp tục duy trì thông tin sau khi nhóm dự án giải thể?

Đặt câu hỏi trước giúp chọn cấu trúc lưu trữ phù hợp. Một thư mục chia theo dự án có thể hữu ích cho quản lý bàn giao, nhưng người xử lý một quy tắc dùng chung còn cần tìm theo quy trình, chủ đề hoặc hệ thống. Không nên buộc họ biết tên dự án cũ mới tìm được nội dung.

### 4.2. Một nguồn quản lý có trách nhiệm, nhiều hình thức trình bày

Yêu cầu có thể được thể hiện ở văn bản, sơ đồ quy trình, bảng quyết định, tiêu chí nghiệm thu và tài liệu tích hợp. Không cần ép mọi thứ vào một tệp, nhưng cần biết nơi nào quản lý nội dung nào và quan hệ giữa chúng.

Ví dụ giả lập:

- Hồ sơ quy tắc quản lý điều kiện phân cấp phê duyệt.
- BPMN thể hiện thứ tự kiểm tra và luồng trả bổ sung.
- Bảng quyết định thể hiện kết quả theo dữ kiện đã được xác nhận.
- Bộ kiểm thử kiểm chứng các nhánh và ranh giới.
- Hồ sơ phát hành cho biết phiên bản nào đã được triển khai.

Nếu ngưỡng tiền được sửa trong văn bản nhưng không sửa bảng quyết định và kiểm thử, kho vẫn lưu đủ tài liệu mà nội dung đã thiếu nhất quán. Vì thế, việc duy trì bao gồm liên kết và sự nhất quán giữa các biểu diễn, không chỉ việc giữ tệp.

Bản xuất PDF hoặc bản sao phục vụ họp nên thể hiện được bản nguồn và thời điểm chụp nội dung. Khi bản xuất có khả năng bị dùng để đưa quyết định, cần chỉ dẫn để kiểm tra tình trạng áp dụng tại nguồn quản lý. Không mặc nhiên xem một bản xuất cũ là bản hiện hành.

### 4.3. Làm rõ kết quả tìm kiếm

Kết quả tìm kiếm nên giúp người đọc nhận ra ngay:

- Mã và phiên bản.
- Phạm vi áp dụng.
- Tình trạng hiệu lực đã biết.
- Bản thay thế nếu có.
- Nguồn hoặc người quản lý để xác nhận thêm.

Một kết quả có tiêu đề hấp dẫn nhưng là bản nháp bị hủy có thể nguy hiểm hơn một kết quả không tìm thấy. Có thể tách chế độ xem hiện hành và chế độ xem lịch sử, đồng thời cho phép tra cứu lịch sử khi cần. Không nên ẩn hoàn toàn bản cũ đến mức nhóm không giải thích được quyết định quá khứ.

Nhãn như “đã lưu trữ” cần có định nghĩa trong kho. Nếu nhãn đó chỉ có nghĩa là hồ sơ được chuyển sang khu vực ít truy cập, người dùng không được suy ra rằng mọi quy tắc trong hồ sơ đều ngừng hiệu lực.

### 4.4. Bàn giao trách nhiệm duy trì

Trước khi nhóm dự án đóng công việc, cần xác định ai tiếp nhận:

1. Cập nhật nguồn và tình trạng khi có thay đổi nghiệp vụ.
2. Tiếp nhận câu hỏi về phạm vi áp dụng.
3. Điều phối việc sửa các tài sản phụ thuộc.
4. Kiểm tra khả năng truy cập và tính đọc được của hồ sơ.
5. Xử lý đề nghị tái sử dụng hoặc ngừng hiệu lực theo cơ chế của tổ chức.

Tên người phụ trách trong dự án cũ không bảo đảm còn là đầu mối sau bàn giao. Cần xác nhận vai trò tiếp nhận và cách liên hệ thực tế. Không nên tự gán BA là người phê duyệt cuối cùng chỉ vì BA quản lý kho.

### 4.5. Lưu giữ và quyền truy cập

Thời hạn lưu giữ, điều kiện xóa và quyền xem phụ thuộc vào chính sách, hợp đồng và các nghĩa vụ áp dụng cho tổ chức. Bài học không đặt một số năm lưu giữ chung cho mọi hồ sơ.

BA có thể giúp nhận diện loại nội dung, mục đích sử dụng, phụ thuộc và nhu cầu truy xuất; sau đó làm rõ căn cứ với bên có trách nhiệm. Khi lưu trữ yêu cầu có đính kèm dữ liệu thực tế, phải phân biệt nhu cầu giữ đặc tả với nhu cầu giữ từng tài liệu hoặc tập dữ liệu minh chứng. Giữ đặc tả không tự chứng minh phải giữ mọi dữ liệu đính kèm vô thời hạn.

Hồ sơ vẫn tồn tại nhưng không ai có quyền mở, liên kết đã hỏng hoặc định dạng không còn đọc được thì chưa đáp ứng nhu cầu tra cứu. Khả năng truy cập nên được kiểm tra theo cơ chế quản lý hồ sơ mà tổ chức lựa chọn, không tự tạo một chu kỳ bắt buộc chưa được xác nhận.

## 5. Tái sử dụng yêu cầu có kiểm soát

### 5.1. Tái sử dụng bắt đầu bằng đánh giá, không bắt đầu bằng sao chép

Hai yêu cầu có cùng câu chữ vẫn có thể khác ý nghĩa vì khác đối tượng, quy trình, dữ liệu hoặc thẩm quyền. Ngược lại, hai cách diễn đạt khác nhau có thể cùng thể hiện một quy tắc dùng chung.

Trước khi dùng lại, cần hỏi:

| Mặt cần so sánh | Câu hỏi kiểm tra | Rủi ro nếu bỏ qua |
|---|---|---|
| Nhu cầu và mục tiêu | Yêu cầu cũ giải quyết vấn đề gì; vấn đề mới có giống không? | Dùng lại giải pháp cho một nhu cầu khác |
| Nguồn và hiệu lực | Quy tắc đến từ đâu, bản nào có căn cứ và còn áp dụng? | Kế thừa bản nháp hoặc bản đã thay thế |
| Đối tượng và phạm vi | Cùng loại giao dịch, đơn vị, vai trò và điều kiện không? | Áp quy tắc ngoài phạm vi |
| Thuật ngữ và dữ liệu | Các trường, đơn vị, định danh và trạng thái có cùng nghĩa không? | Cùng tên nhưng khác dữ kiện đầu vào |
| Trình tự và ngoại lệ | Điều kiện tiên quyết, luồng trả về, lỗi và trường hợp biên có phù hợp không? | Chép kết quả mà mất logic xử lý |
| Hệ thống và tích hợp | Nguồn dữ liệu, bên quyết định và bên thực thi có thay đổi không? | Phân công trách nhiệm sai giữa các hệ thống |
| Nghiệm thu và đo lường | Có thể dùng lại tiêu chí, dữ liệu kiểm thử, cách đo không? | Kiểm thử qua nhưng chưa chứng minh đúng bối cảnh |
| Quyết định sử dụng | Ai cần xác nhận việc áp dụng trong sáng kiến mới? | Xem chấp thuận cũ như chấp thuận cho mọi nơi |

Nếu câu trả lời chưa rõ, ghi nhận khoảng trống và làm rõ trước khi coi nội dung là yêu cầu đã chốt. Đã dùng thành công ở một dự án là bằng chứng hữu ích, nhưng chưa đủ để kết luận phù hợp ở dự án khác.

### 5.2. Ba cách dùng lại

| Cách | Khi phù hợp | Cách giữ kiểm soát |
|---|---|---|
| Tham chiếu yêu cầu dùng chung | Các bên thực sự áp dụng cùng quy tắc được quản lý chung | Trỏ tới mã, phiên bản hoặc cơ chế hiệu lực; xác định bên quản lý và cách thông báo thay đổi |
| Tạo bản điều chỉnh từ yêu cầu nguồn | Nhu cầu gần nhau nhưng phạm vi hoặc hành vi có khác biệt | Giữ liên kết nguồn, chỉ rõ điểm kế thừa và điểm sửa; đánh giá và chấp thuận trong bối cảnh mới |
| Dùng mẫu cấu trúc hoặc mẫu phân tích | Có thể học cách mô tả, chưa có căn cứ dùng lại nội dung nghiệp vụ | Giữ câu hỏi, bố cục, loại trường hợp kiểm thử; điền quy tắc bằng dữ kiện mới đã xác nhận |

Dùng lại mẫu bảng quyết định không đồng nghĩa dùng lại các giá trị trong bảng. Dùng lại mẫu yêu cầu API không đồng nghĩa mọi hệ thống có cùng khả năng bảo đảm thứ tự và độ đầy đủ sự kiện.

Một thư viện có thể chứa cả ba loại. Cần ghi rõ “mẫu để điền” hay “quy tắc áp dụng chung”, tránh để người đọc lấy một ví dụ điền sẵn làm chính sách.

### 5.3. Quy trình ngắn từ ứng viên đến yêu cầu được dùng lại

1. **Tìm ứng viên:** tìm theo nhu cầu, quy trình, quy tắc hoặc loại dữ liệu, không chỉ theo từ khóa tiêu đề.
2. **Kiểm tra nguồn:** xác định phiên bản, trạng thái và căn cứ; đánh dấu nếu chỉ là ý tưởng chưa triển khai.
3. **So sánh bối cảnh:** mô tả phần giống, phần khác và thông tin chưa biết.
4. **Chọn hình thức:** tham chiếu, điều chỉnh hoặc chỉ dùng mẫu.
5. **Tạo nội dung cho phạm vi mới:** bổ sung điều kiện, ngoại lệ, truy vết và trách nhiệm còn thiếu.
6. **Xác nhận:** thực hiện cơ chế xem xét và chấp thuận phù hợp với sáng kiến mới.
7. **Kết nối việc triển khai:** gắn tiêu chí nghiệm thu, mô hình, thiết kế và bằng chứng kiểm thử.
8. **Duy trì liên hệ:** ghi bên cần biết khi bản nguồn hoặc bản điều chỉnh thay đổi.

Khi bản nguồn thay đổi, không nên tự đồng bộ mọi bản điều chỉnh mà không phân tích. Phần được điều chỉnh có thể là lý do khiến hai phạm vi cần tồn tại độc lập.

### 5.4. Bảng so sánh cho một quyết định tái sử dụng

Ví dụ giả lập: một nhóm muốn dùng bộ yêu cầu phê duyệt chi phí của quy trình A cho quy trình B. Các dữ kiện về A không tự trở thành chính sách của B.

| Nội dung | Bối cảnh A trong ví dụ | Bối cảnh B cần làm rõ | Cách xử lý |
|---|---|---|---|
| Kiểm tra số tiền | Số nguyên dương | Định nghĩa đầu vào của B đã được xác nhận chưa? | Giữ làm ứng viên; xác nhận đơn vị và tính hợp lệ |
| Hồ sơ còn thiếu | Trả bổ sung trước khi chọn cấp | B có cùng yêu cầu trình tự không? | Đối chiếu quy trình và quy tắc được xác nhận |
| Mức phê duyệt | Trưởng phòng dưới 20.000.000 VND; giám đốc từ 20.000.000 VND | B có cùng thẩm quyền và phạm vi không? | Không chuyển ngưỡng thành quy tắc của B khi chưa có căn cứ |
| Danh mục chứng từ | Chưa có danh sách cụ thể trong dữ kiện | Nguồn xác định tính đầy đủ là gì? | Ghi khoảng trống, không tự điền tên chứng từ |
| Đo lường | Thời gian chờ và tỷ lệ chuyển sai cấp | Có cùng sự kiện và khả năng thu thập dữ liệu không? | Xác nhận lại định nghĩa và nguồn chứng cứ |

Đầu ra có thể là: “Dùng lại cấu trúc yêu cầu, bảng kiểm và trường hợp biên; việc áp dụng quy tắc phân cấp cho B đang chờ xác nhận”. Đây là kết quả có ích vì phần dùng lại và phần chưa được chốt đã rõ ràng.

Không nên kết luận “reuse hoàn tất” chỉ vì tài liệu mới đã được tạo từ mẫu cũ.

## 6. Ngừng hiệu lực: một quyết định có phạm vi và hệ quả

### 6.1. Những lý do thường gặp

Yêu cầu có thể được đề nghị ngừng áp dụng vì nhu cầu không còn, quy trình đã thay đổi, một yêu cầu khác thay thế, hoặc phát hiện các bản mô tả trùng nhau. Tuy nhiên, lý do đề xuất chưa phải bằng chứng cho thấy việc ngừng áp dụng đã được chấp thuận và thực thi.

Cũng cần phân biệt:

- **Bị từ chối:** đề xuất không được chọn.
- **Chưa ưu tiên hoặc hoãn:** chưa thực hiện ở thời điểm này.
- **Được thay thế:** một phiên bản hoặc yêu cầu khác đảm nhiệm phạm vi xác định.
- **Ngừng áp dụng:** không còn dùng theo điều kiện và phạm vi đã quyết định.
- **Không rõ tình trạng:** thiếu bằng chứng, cần xác minh.

Không nên đổi một yêu cầu ít được nhắc đến thành “ngừng hiệu lực” chỉ vì nó lâu chưa được cập nhật. Một kiểm soát hiếm khi được kích hoạt vẫn có thể cần thiết.

### 6.2. Phạm vi phải đủ cụ thể

Một quyết định tốt phải trả lời:

- Ngừng toàn bộ yêu cầu hay chỉ một phiên bản, một nhánh xử lý hoặc một phạm vi đối tượng?
- Ngừng áp dụng cho công việc mới hay còn ảnh hưởng hồ sơ đang xử lý?
- Có yêu cầu thay thế không; thay thế một phần hay toàn bộ?
- Điều kiện chuyển tiếp là gì và ai có thẩm quyền xác nhận?
- Những biểu diễn, hệ thống và bên sử dụng nào cần cập nhật?
- Cần giữ hồ sơ nào để giải thích hoạt động quá khứ?
- Dấu hiệu nào chứng minh việc chuyển đổi đã được thực hiện?

Câu “yêu cầu cũ không dùng nữa” không trả lời được các câu hỏi trên. Nếu chưa biết thời điểm hiệu lực, ghi rõ đang chờ xác nhận và không trình bày đề xuất như một sự kiện đã xảy ra.

### 6.3. Phân tích phụ thuộc trước khi thay đổi trạng thái

Truy vết là điểm khởi đầu để tìm tác động; nhóm còn cần kiểm tra việc sử dụng thực tế. Một liên kết không tồn tại trong kho không chứng minh rằng không có bên nào đang dùng nội dung.

| Phụ thuộc cần rà soát | Ví dụ câu hỏi | Việc cần quyết định |
|---|---|---|
| Nhu cầu và yêu cầu liên quan | Bỏ yêu cầu này có làm một mục tiêu hoặc yêu cầu cấp trên không còn được đáp ứng? | Bỏ, thay thế hay vẫn duy trì một phần |
| BPMN và quy trình vận hành | Có bước, nhánh ngoại lệ hoặc hướng dẫn nào còn dẫn tới yêu cầu cũ? | Sửa mô hình, hướng dẫn và phân công |
| DMN và quy tắc | Bảng quyết định có đang dùng cùng điều kiện không? | Thay hoặc giữ quy tắc theo phạm vi đã chốt |
| Giao diện và API | Có bên gửi, bên nhận hoặc hợp đồng dữ liệu đang phụ thuộc? | Phối hợp thay đổi và xử lý tương thích |
| Dữ liệu | Có trường, trạng thái, dữ liệu lịch sử cần tiếp tục giải thích? | Giữ ánh xạ và cách đọc dữ liệu cần thiết |
| Kiểm thử | Có ca kiểm thử còn hợp lệ cho phiên bản hoặc nhóm giao dịch khác? | Phân loại lại, sửa hoặc lưu lịch sử đúng phạm vi |
| Bản phát hành và môi trường | Môi trường nào còn chạy hành vi cũ? | Lập kế hoạch triển khai, xác minh thực tế |
| Công việc đang mở | Có hồ sơ, sự cố, yêu cầu thay đổi hoặc tranh chấp đang xử lý? | Xác định cách tiếp tục và người xử lý |
| Báo cáo và phép đo | Cách phân loại đúng/sai hoặc mẫu số có bị đổi? | Giữ phiên bản định nghĩa và tách nhóm so sánh |

Không xóa toàn bộ kiểm thử cũ chỉ vì yêu cầu đã ngừng áp dụng cho công việc mới. Một số ca vẫn hữu ích để giải thích bản phát hành cũ, kiểm tra chuyển đổi hoặc phục vụ các phạm vi còn được hỗ trợ. Cần phân biệt ca đang dùng trong bộ kiểm thử hiện hành với bằng chứng lịch sử.

### 6.4. Xử lý hồ sơ đang chạy

Ví dụ giả lập: tại thời điểm chuyển đổi, một số đề nghị đã gửi nhưng chưa hoàn tất. Không đủ dữ kiện để tự kết luận chúng phải theo quy tắc cũ hay mới.

BA cần làm rõ cách phân nhóm và xử lý, chẳng hạn:

- Dùng dấu mốc hoặc điều kiện nào để xác định phiên bản áp dụng?
- Hồ sơ đang chờ có tiếp tục tuyến xử lý hiện tại không?
- Trường hợp phải chuyển có giữ lại lịch sử phân công không?
- Ai chịu trách nhiệm thông báo và xử lý ngoại lệ?
- Nếu cần khôi phục vận hành, điều kiện và quyền quyết định là gì?

Đây là các câu hỏi thiết kế phương án chuyển tiếp, không phải các phương án mặc định đã được cho phép. Trong hồ sơ quyết định, phải ghi cách đã được chọn và nguồn xác nhận.

Không nên sửa ngược nhật ký để làm giao dịch quá khứ trông như đã đi theo quy tắc mới. Có thể bổ sung thông tin điều chỉnh với dấu vết rõ ràng theo cơ chế quản lý dữ liệu của tổ chức; bằng chứng ban đầu cần được xử lý theo nghĩa vụ áp dụng.

### 6.5. Quy trình ngừng hiệu lực gợi ý

```mermaid
flowchart TD
    A["Đề xuất ngừng áp dụng hoặc thay thế"] --> B["Xác định đúng mã, phiên bản và phạm vi"]
    B --> C["Phân tích phụ thuộc và công việc đang mở"]
    C --> D["Làm rõ phương án thay thế, chuyển tiếp và lưu hồ sơ"]
    D --> E["Xin quyết định theo thẩm quyền đã xác định"]
    E --> F{"Đã có quyết định phù hợp?"}
    F -->|"Chưa"| G["Giữ tình trạng thực tế; ghi phần còn chờ"]
    F -->|"Có"| H["Cập nhật tài sản và triển khai theo kế hoạch"]
    H --> I["Xác minh hành vi và liên kết sau chuyển đổi"]
    I --> J["Ghi hiệu lực, bằng chứng và bản thay thế"]
    J --> K["Theo dõi vấn đề còn mở"]
```

Sơ đồ chỉ minh họa logic quản lý. Không quy định mọi tổ chức phải có một hội đồng hay một chức danh cố định. Người phê duyệt phải được xác định theo cơ chế quản trị thực tế.

Ở bước xác minh, cần đối chiếu cả kho và vận hành. Nếu kho đã đánh dấu ngừng hiệu lực nhưng một hệ thống vẫn dùng hành vi cũ, đó là chênh lệch cần xử lý, không phải lý do để ghi rằng chuyển đổi đã hoàn tất.

### 6.6. Mẫu hồ sơ quyết định

Mẫu sau dùng để thu thập thông tin; các chỗ chưa có căn cứ phải để rõ tình trạng chưa xác nhận.

| Trường | Nội dung cần điền |
|---|---|
| Đối tượng | Mã yêu cầu, phiên bản hoặc phần nội dung được đề nghị ngừng áp dụng |
| Lý do | Nhu cầu thay đổi, bản trùng, bản thay thế hoặc căn cứ khác |
| Phạm vi | Đối tượng, quy trình, hệ thống, nhóm giao dịch chịu ảnh hưởng |
| Nguồn quyết định | Ai quyết định điều gì, bằng chứng và ngày ghi nhận |
| Hiệu lực | Điều kiện hoặc thời điểm áp dụng được xác nhận |
| Thay thế | Mã và phiên bản thay thế; nếu không có thì ghi rõ |
| Phụ thuộc | Danh sách tài sản, bên sử dụng và kết quả xử lý |
| Công việc đang mở | Cách phân loại và phương án đã được chấp thuận |
| Triển khai | Các hành động cần thực hiện, người phụ trách, bằng chứng hoàn tất |
| Hồ sơ lịch sử | Nội dung cần giữ, nơi lưu, quyền truy cập, căn cứ lưu giữ |
| Vấn đề còn mở | Thông tin chưa rõ, tác động và người cần làm rõ |
| Xác minh sau thay đổi | Bằng chứng cho thấy phạm vi chuyển đổi đạt kết quả mong đợi |

Mẫu không thay quyết định. Một ô “đã duyệt” thiếu nội dung được duyệt và bằng chứng có thể không đủ để biết liệu quyền ngừng áp dụng đã được trao hay chỉ mới đồng ý tiếp tục phân tích.

## 7. Ví dụ xuyên suốt: bộ yêu cầu phê duyệt chi phí

**Tình huống giả lập phục vụ học tập.** Các mã trong phần này là mã minh họa. Quy tắc nghiệp vụ được cho dưới đây; chưa có dữ kiện về danh mục chứng từ cụ thể, chính sách lưu giữ, SLA, ngày hiệu lực hoặc người có quyền bãi bỏ quy tắc.

### 7.1. Bộ quy tắc đã cho

Trình tự cần bảo toàn:

1. Trước hết kiểm tra số tiền là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng chứng từ chưa đầy đủ, **trả bổ sung trước khi chọn cấp phê duyệt**.
3. Với yêu cầu có số tiền hợp lệ và chứng từ đầy đủ:
   - Dưới **20.000.000 VND**: chuyển trưởng phòng.
   - Từ **20.000.000 VND**, bao gồm đúng ngưỡng: chuyển giám đốc.
4. Theo dõi thời gian chờ và tỷ lệ chuyển sai cấp theo định nghĩa rõ ràng.

“Chứng từ đầy đủ” là một điều kiện cần nguồn xác định trong bối cảnh triển khai. Dữ kiện bài học không cung cấp danh sách chứng từ; người viết đặc tả không tự thêm tên tài liệu vào quy tắc.

Có thể tách bộ yêu cầu để dễ duy trì:

| Mã minh họa | Nội dung quản lý | Liên hệ quan trọng |
|---|---|---|
| APP-VAL-01 | Kiểm tra số tiền là số nguyên dương trước các quyết định tiếp theo | Kiểm tra đầu vào, trường hợp số tiền không hợp lệ |
| APP-DOC-01 | Với số tiền hợp lệ, hồ sơ thiếu chứng từ được trả bổ sung trước khi chọn cấp | Nhánh quy trình và nguồn xác định đầy đủ |
| APP-ROUTE-01 | Chọn trưởng phòng hoặc giám đốc cho hồ sơ hợp lệ, đầy đủ theo ngưỡng đã cho | Bảng quyết định, phân công thực tế, kiểm thử ranh giới |
| APP-OBS-01 | Ghi nhận và tính phép đo đã định nghĩa | Sự kiện phân công, bắt đầu xử lý và dữ liệu đối soát |

Cách tách này nhằm giúp nhìn thấy trách nhiệm và phụ thuộc. Nó không làm các điều kiện trở thành những quy tắc độc lập có thể thực hiện tùy thứ tự. APP-ROUTE-01 vẫn phụ thuộc vào kết quả kiểm tra đầu vào và chứng từ.

### 7.2. Bảng diễn giải hành vi cần giữ khi lưu và tái sử dụng

| Số tiền | Chứng từ | Kết quả theo dữ kiện đã cho |
|---|---|---|
| 0, số âm hoặc số không nguyên | Chưa cần dùng để chọn cấp | Số tiền không đạt điều kiện; không chuyển sang chọn cấp phê duyệt |
| Số nguyên dương | Chưa đầy đủ | Trả bổ sung; chưa chọn trưởng phòng hay giám đốc |
| Số nguyên dương dưới 20.000.000 VND | Đầy đủ | Chuyển trưởng phòng |
| Số nguyên dương từ 20.000.000 VND | Đầy đủ | Chuyển giám đốc |

Bài học không xác định thông báo lỗi cụ thể, cách lưu nháp hay giao diện cho số tiền không hợp lệ. Những chi tiết này có thể cần được làm rõ trong một đặc tả triển khai, nhưng không nên được trình bày như quy tắc đã cho.

Các tình huống kiểm chứng sau có thể được lưu cùng bộ yêu cầu:

| Dữ kiện giả lập | Kết quả cần bảo toàn |
|---|---|
| 19.999.999 VND, chứng từ đầy đủ | Trưởng phòng |
| 20.000.000 VND, chứng từ đầy đủ | Giám đốc |
| 20.000.001 VND, chứng từ đầy đủ | Giám đốc |
| 20.000.000 VND, thiếu chứng từ | Trả bổ sung trước khi chọn cấp |
| 0 VND, thiếu chứng từ | Không đạt kiểm tra số nguyên dương; chưa đi vào quyết định chọn cấp |
| 1,5 VND, chứng từ đầy đủ | Không đạt điều kiện số nguyên dương |

Nếu một nhóm tái sử dụng chỉ hai dòng phân cấp mà bỏ các điều kiện tiên quyết, họ đã làm mất một phần hành vi. Nếu một bản tóm tắt ghi “trên 20 triệu” cho giám đốc, nó bỏ sai trường hợp đúng 20.000.000 VND.

### 7.3. Lưu hồ sơ sau khi dự án bàn giao

Giả sử dự án đã nghiệm thu và chuẩn bị đóng. Nhóm có thể chuyển hồ sơ dự án sang khu vực lịch sử trong khi vẫn duy trì bộ quy tắc đang áp dụng ở danh mục hiện hành.

Đầu ra bàn giao nên làm rõ:

- Nguồn quản lý bộ quy tắc và phiên bản được dùng để nghiệm thu.
- Phiên bản BPMN, bảng quyết định và các trường hợp kiểm thử liên quan.
- Bản phát hành đã triển khai và phần nào còn chưa triển khai, nếu có.
- Nơi tìm bằng chứng xác nhận quy tắc và kết quả nghiệm thu.
- Vai trò tiếp nhận việc duy trì và xử lý câu hỏi sau dự án.
- Các điểm chưa xác định, như nguồn danh mục chứng từ hoặc cách chọn phiên bản nếu chưa được chốt.

Không cần nhân đôi toàn bộ hồ sơ để giữ quy tắc hiện hành. Có thể duy trì một nguồn có kiểm soát và các liên kết từ hồ sơ dự án tới đúng phiên bản. Cách làm phải bảo đảm người đọc lịch sử lấy lại được căn cứ cũ ngay cả khi bản hiện hành đã đổi.

### 7.4. Dùng lại cho một sáng kiến khác

Một nhóm khác muốn sử dụng bộ yêu cầu trên. Họ có thể lấy cách phân rã thành kiểm tra đầu vào, kiểm tra chứng từ, chọn cấp và quan sát kết quả. Trước khi áp dụng nội dung nghiệp vụ, họ cần xác nhận bối cảnh mới có cùng phạm vi và thẩm quyền hay không.

Hồ sơ tái sử dụng có thể ghi:

> Nguồn tham khảo: bộ APP của tình huống A, phiên bản được nhận diện trong kho. Dùng lại cấu trúc và cách kiểm tra ranh giới. Việc áp dụng ngưỡng và vai trò cho tình huống B chưa có căn cứ xác nhận. Không coi yêu cầu của B đã được chấp thuận.

Nếu sau đó các bên xác nhận B áp dụng cùng quy tắc, hồ sơ mới phải ghi căn cứ đó. Việc xác nhận không được suy ra từ việc người dùng đã xem bản nguồn hoặc nhóm phát triển đã chép bảng quyết định.

### 7.5. Thu hồi một bản nháp dễ gây nhầm

Giả sử trong kho còn một bản nháp mô phỏng chỉ ghi ngưỡng phân cấp, thiếu điều kiện kiểm tra số tiền và chứng từ. Dữ kiện của ví dụ xác định đây là **bản nháp chưa được chấp thuận**, không phải quy tắc cũ đã từng có hiệu lực.

Cách xử lý phù hợp là nhận diện đúng trạng thái bản nháp, ghi lý do không dùng làm căn cứ, liên kết tới bộ yêu cầu đầy đủ và xử lý hồ sơ theo cơ chế lưu giữ đã được xác định. Không dùng thao tác này để tuyên bố rằng quy tắc kiểm tra chứng từ vừa mới được ban hành hoặc bộ phê duyệt đã bị bãi bỏ.

Nếu một màn hình hay kiểm thử đã vô tình lấy bản nháp, cần phân tích và xử lý sai lệch đó. Đổi nhãn tài liệu không tự sửa hành vi đang triển khai.

### 7.6. Đề xuất ngừng quy tắc chọn cấp

Nếu có đề nghị “bỏ APP-ROUTE-01”, dữ kiện hiện tại chưa đủ để thực hiện. BA cần làm rõ nhu cầu thay thế, cơ chế phê duyệt sau thay đổi, phạm vi, thẩm quyền quyết định, hồ sơ đang chờ và tác động tới đo lường.

Không được tự suy ra rằng trưởng phòng có thể xử lý mọi mức tiền, giám đốc có thể xử lý mọi hồ sơ, hay hệ thống sẽ tự động phê duyệt. Đây đều là các hành vi mới chưa được cung cấp.

Một đầu ra phân tích có thể kết luận: “Chưa đủ căn cứ để ngừng áp dụng; đã nhận diện các phụ thuộc và thông tin cần xác nhận”. Kết luận này giữ đúng tình trạng thực tế trong khi giúp người quyết định hiểu bước còn thiếu.

## 8. Giữ định nghĩa phép đo cùng yêu cầu

Yêu cầu thay đổi có thể làm phép đo đổi ý nghĩa dù tên báo cáo giữ nguyên. Kho yêu cầu nên liên kết tới định nghĩa phép đo, nguồn dữ liệu, cách phân loại và phiên bản áp dụng để người đọc hiểu số liệu trước và sau thay đổi.

Không chỉ lưu công thức. Cần lưu cả điều kiện chọn dữ liệu, sự kiện dùng làm mốc và cách xử lý dữ liệu chưa biết.

### 8.1. Tỷ lệ chuyển sai cấp lần đầu

Với tình huống phê duyệt đã cho, có thể định nghĩa:

- **Mẫu số:** các yêu cầu có số tiền là số nguyên dương, đã xác nhận chứng từ đầy đủ và đã xác minh được cấp thực tế được giao lần đầu.
- **Tử số:** các yêu cầu trong mẫu số có cấp được giao lần đầu khác cấp đúng theo quy tắc.
- **Tỷ lệ:** tử số chia mẫu số, nhân 100%.

Nếu một yêu cầu bị chuyển sai lần đầu rồi được sửa, lỗi lần đầu vẫn thuộc tử số. Chỉ lấy cấp cuối cùng sẽ làm mất bằng chứng định tuyến sai.

Yêu cầu có số tiền không hợp lệ nhưng vẫn được chuyển cấp, hoặc thiếu chứng từ nhưng đã bị chọn cấp, là các vi phạm điều kiện định tuyến. Cần báo riêng; không đưa chúng vào mẫu số ở trên để làm biến dạng phép đo chọn cấp cho hồ sơ đủ điều kiện.

Khi mẫu số bằng 0, báo chưa có dữ liệu đủ điều kiện hoặc không xác định được tỷ lệ. Không biểu diễn thành 0% lỗi.

### 8.2. Thời gian chờ cần mốc bắt đầu rõ ràng

Nếu mục tiêu là đo khoảng chờ trước khi người nhận lần đầu bắt đầu xử lý:

**Thời gian chờ đã hoàn tất = thời điểm người nhận lần đầu bắt đầu xử lý − thời điểm phân công lần đầu.**

Cần có bằng chứng cho cả hai mốc, cùng quy ước thời gian. Đây không phải thời gian đến khi phê duyệt xong.

Phân biệt ba nhóm:

| Nhóm | Bằng chứng | Cách báo |
|---|---|---|
| Đã bắt đầu xử lý | Xác minh được mốc bắt đầu của người nhận lần đầu | Tính khoảng chờ đã hoàn tất |
| Chưa bắt đầu tại thời điểm chốt | Có xác nhận chưa bắt đầu và có mốc phân công | Báo tuổi chờ đang mở tại thời điểm chốt |
| Chưa xác minh được | Dữ liệu không đủ để biết đã bắt đầu hay chưa | Báo chưa xác định, không gán 0 và không tự xếp vào đang mở |

Nếu người nhận sai cấp đã bắt đầu xử lý, đó vẫn là mốc cho phép đo chờ của người nhận lần đầu theo định nghĩa trên. Nó không phải mốc bắt đầu xử lý của đúng cấp có thẩm quyền.

Ví dụ giả lập: phân công đầu tiên lúc 09:00; người nhận sai cấp bắt đầu lúc 09:04; chuyển đúng cấp lúc 09:10; người nhận đúng cấp bắt đầu lúc 09:18. Khoảng chờ của người nhận đầu tiên là 4 phút. Nếu muốn đo khoảng từ phân công đầu tiên đến khi đúng cấp bắt đầu, kết quả là 18 phút; nếu đo từ lần phân công lại tới khi đúng cấp bắt đầu, kết quả là 8 phút. Ba phép đo có mốc và ý nghĩa khác nhau, phải đặt tên và định nghĩa riêng.

Không có dữ kiện SLA hoặc mục tiêu trong tình huống này. Không suy ra yêu cầu đạt SLA, vi phạm SLA hay đã được phê duyệt chỉ từ các mốc bắt đầu xử lý.

### 8.3. Tái sử dụng báo cáo và so sánh sau thay đổi

Khi dùng lại một báo cáo cho sáng kiến khác, hãy kiểm tra:

1. Dữ kiện đầu vào có cùng nghĩa và đơn vị không?
2. Sự kiện “phân công”, “bắt đầu” và “đầy đủ chứng từ” được xác định thế nào?
3. Cấp đúng được tính theo phiên bản quy tắc nào?
4. Phạm vi và thời điểm chốt có tương thích không?
5. Dữ liệu thiếu, trùng hoặc chưa xác minh được xử lý ra sao?
6. Có phân biệt dữ liệu trước và sau điều kiện hiệu lực không?

Nếu thay đổi làm nhóm giao dịch hoặc cách ghi nhận sự kiện khác đi, chênh lệch báo cáo chưa đủ để kết luận giá trị nghiệp vụ đã tăng hoặc giảm. Cần kiểm tra khả năng so sánh và giải thích giới hạn của dữ liệu.

Đối soát bằng SQL có thể hỗ trợ tìm sai lệch, nhưng kết quả chỉ đáng tin khi truy vấn dùng đúng khóa, điều kiện lọc và định nghĩa sự kiện. Lưu truy vấn mà không lưu định nghĩa nghiệp vụ vẫn có thể khiến lần dùng sau diễn giải sai.

## 9. Hai ví dụ bổ sung độc lập

Các ví dụ sau là **giả lập**, độc lập với phê duyệt chi phí và độc lập với nhau. Không cộng số tiền, quy tắc hoặc kết quả giữa các tình huống.

### 9.1. Hoàn tiền: giữ nhận diện nghiệp vụ khi dùng lại yêu cầu

**Dữ kiện đã cho:**

- Giá trị đơn hàng: **900.000 VND**.
- Hai khoản hoàn tiền nghiệp vụ: **300.000 VND** và **200.000 VND**.
- Yêu cầu hoàn tiền thứ hai được truyền lặp.

Tổng hoàn tiền duy nhất là:

**300.000 + 200.000 = 500.000 VND.**

Số tiền còn lại của đơn hàng là:

**900.000 − 500.000 = 400.000 VND.**

Lần truyền lặp không tạo ra khoản hoàn tiền thứ ba. Cộng lại thành 700.000 VND là nhầm số lần truyền với số khoản nghiệp vụ.

Bài học về lưu trữ và tái sử dụng:

- Giữ điều kiện phân biệt một yêu cầu nghiệp vụ với lần truyền lại.
- Giữ tiêu chí nghiệm thu bao phủ việc truyền lặp.
- Ghi rõ nguồn xác định một yêu cầu trùng và các điểm phải làm rõ khi chuyển sang hệ thống khác.
- Giữ liên hệ giữa yêu cầu, giao diện tích hợp, dữ liệu đối soát và kiểm thử.
- Không bỏ yêu cầu xử lý trùng chỉ vì một dự án tích hợp cũ đã đóng.

Dữ kiện chưa cung cấp cơ chế kỹ thuật nhận diện trùng của tình huống hoàn tiền. Không tự coi một tên trường hay cách tạo khóa cụ thể là quy tắc đã xác nhận. Khi tái sử dụng sang hệ thống mới, đây là nội dung cần làm rõ với các bên liên quan.

Nếu chỉ thay nhà cung cấp tích hợp, có thể vẫn cần giữ nguyên nhu cầu không tính một khoản hoàn tiền nhiều lần. Ngừng hợp đồng hoặc tắt một kết nối không tự làm nhu cầu đó biến mất. Những yêu cầu kỹ thuật gắn riêng với kết nối cũ cần được đánh giá riêng.

### 9.2. Sự kiện giao hàng: giữ giả định về nguồn dữ liệu

**Dữ kiện đã cho:** sự kiện API giao hàng có thể đến không đúng thứ tự, bị trùng hoặc bị thiếu. Đối soát theo **mã vận đơn + mã sự kiện**.

Bộ yêu cầu được lưu lại cần giữ được những điểm này. Nếu người dùng lại chỉ lấy câu “cập nhật trạng thái khi nhận sự kiện” và bỏ điều kiện về thứ tự, trùng, thiếu, họ đã dùng một bản mô tả không đủ.

Các câu hỏi phải được giữ hoặc tiếp tục làm rõ gồm:

- Với cùng mã vận đơn và mã sự kiện, hệ thống nhận biết lần gửi lặp thế nào?
- Nếu một sự kiện đến muộn hơn sự kiện khác, cách xác định trạng thái đúng dựa trên quy tắc nào?
- Làm sao phát hiện hoặc xác minh sự kiện thiếu theo khả năng nguồn cung cấp?
- Bên nào ghi nhận bằng chứng tiếp nhận và bên nào cung cấp dữ liệu để đối soát?
- Khi chuyển kết nối, mã vận đơn và mã sự kiện có giữ được cùng ý nghĩa không?

Khóa đối soát giúp xác định sự kiện, nhưng tự nó không chứng minh rằng tập sự kiện đã đầy đủ hoặc cho phép chọn trạng thái cuối cùng theo thứ tự nhận. Các quy tắc còn thiếu phải được xác nhận; không tự đặt một thứ tự trạng thái hay thời hạn chờ.

Nếu đề nghị ngừng yêu cầu đối soát cho một kết nối cũ, cần xem còn vận đơn đang theo dõi, sự kiện đến muộn hoặc yêu cầu điều tra đang mở không. Phương án xử lý phải được chốt theo phạm vi cụ thể trước khi tuyên bố yêu cầu không còn cần thiết.

## 10. Những lỗi thường gặp và cách xử lý

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đóng dự án rồi gắn mọi yêu cầu là hết hiệu lực | Quy tắc đang vận hành mất nguồn quản lý | Tách tình trạng công việc khỏi hiệu lực nghiệp vụ |
| Chỉ giữ tài liệu có tên “final” | Không biết bản nào được xác nhận và dùng ở đâu | Dùng mã, phiên bản, phạm vi và bằng chứng quyết định |
| Chép nguyên yêu cầu đã từng được duyệt | Áp nội dung ra ngoài bối cảnh được xác nhận | So sánh bối cảnh, ghi căn cứ áp dụng mới |
| Xem một mẫu điền sẵn là quy tắc dùng chung | Ví dụ minh họa trở thành chính sách ngoài ý muốn | Gắn nhãn mẫu và tách giá trị minh họa |
| Ngừng một bản mô tả rồi hiểu là bỏ quy tắc | Mất kiểm soát nghiệp vụ vẫn còn cần | Chỉ rõ đối tượng ngừng: bản ghi, phiên bản hay yêu cầu |
| Xóa bản cũ khi bản mới xuất hiện | Không tái dựng được căn cứ quá khứ | Giữ lịch sử theo chính sách và nghĩa vụ áp dụng |
| Đổi trạng thái trong kho mà không sửa hệ thống | Tài liệu và vận hành mâu thuẫn | Liên kết quyết định với kế hoạch và bằng chứng triển khai |
| Gỡ kiểm thử vì không còn thấy yêu cầu trong danh mục hiện hành | Mất kiểm chứng cho phạm vi vẫn cần hỗ trợ | Phân loại phạm vi, phiên bản và mục đích của kiểm thử |
| Tự điền ngày hiệu lực hoặc số năm lưu giữ | Tạo quyết định không có căn cứ | Ghi rõ thông tin chưa xác nhận và làm rõ với bên có trách nhiệm |
| Chỉ xem cấp cuối cùng khi báo chuyển sai cấp | Lỗi ban đầu bị che khuất | Giữ lịch sử phân công và định nghĩa lần đầu |
| Coi dữ liệu thời gian thiếu là 0 | Báo cáo thời gian chờ bị giảm giả tạo | Tách nhóm chưa xác định với nhóm đã có chứng cứ |

## 11. Bài tập tự thực hành

Toàn bộ dữ liệu trong phần này là **giả lập phục vụ học tập**. Chỉ coi những dữ kiện được nêu là đã biết trong bài; không suy ra chính sách thực tế của một tổ chức.

### Bài 1. Phân loại hành động

Cho bốn tình huống:

1. Một dự án đã đóng, nhưng hệ thống vẫn áp dụng bộ quy tắc được nghiệm thu.
2. Một bản nháp chưa được chấp thuận xuất hiện trong tìm kiếm và dễ bị dùng nhầm.
3. Một phiên bản được thay thế cho hồ sơ mới, nhưng chưa có quyết định cho hồ sơ đang xử lý.
4. Một yêu cầu bị đề nghị bỏ vì lâu không được sửa.

Với mỗi tình huống:

- Xác định điều gì đã biết và điều gì chưa biết.
- Đề xuất cách ghi tình trạng trong kho.
- Nêu một hành động không thể tự suy ra từ dữ kiện.

### Bài 2. Lập ghi nhận tái sử dụng

Nhóm B muốn dùng lại bộ yêu cầu phê duyệt chi phí của nhóm A. Dữ kiện của A:

- Số tiền phải là số nguyên dương và được kiểm tra đầu tiên.
- Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp.
- Hồ sơ hợp lệ, đầy đủ dưới 20.000.000 VND chuyển trưởng phòng; từ 20.000.000 VND chuyển giám đốc.
- Có đo thời gian chờ và tỷ lệ chuyển sai cấp.

Nhóm B chưa cung cấp quy tắc thẩm quyền, nguồn xác nhận đầy đủ chứng từ hay khả năng ghi nhận sự kiện.

Hãy viết một ghi nhận ngắn gồm: phần có thể dùng lại ngay dưới dạng mẫu phân tích, phần phải xác nhận, cách giữ nguồn gốc và điều kiện để coi yêu cầu của B đã được chốt.

### Bài 3. Chuẩn bị ngừng một phiên bản

Một hồ sơ yêu cầu cũ đã có phiên bản thay thế cho công việc mới. Nhóm vận hành báo vẫn còn hồ sơ đang chờ xử lý. Bản BPMN của một đơn vị và một bộ kiểm thử vẫn trỏ tới phiên bản cũ. Chưa có dữ kiện về thời điểm chuyển tiếp, thẩm quyền quyết định hoặc căn cứ lưu giữ.

Hãy lập danh sách thông tin cần làm rõ và đầu ra cần có trước khi ghi rằng phiên bản cũ đã ngừng áp dụng trong toàn bộ phạm vi. Không tự đặt ngày hiệu lực, thời hạn lưu hay cách chuyển các hồ sơ đang chờ.

### Bài 4. Tính và phân loại phép đo

Dùng đúng bộ quy tắc phê duyệt ở Bài 2. Các mốc nằm trong cùng một ngày giả lập, cùng quy ước thời gian. Thời điểm chốt quan sát là **10:00**.

Trong bài tập này, báo thời gian chờ cho cùng nhóm hồ sơ có số tiền hợp lệ, chứng từ đầy đủ và xác minh được cấp giao lần đầu. Mốc chờ là từ phân công đầu tiên đến người nhận lần đầu bắt đầu xử lý.

| Mã | Số tiền VND | Chứng từ | Cấp giao lần đầu đã xác minh | Phân công lần đầu | Bằng chứng bắt đầu của người nhận lần đầu |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Đầy đủ | Trưởng phòng | 09:00 | Bắt đầu lúc 09:06 |
| P02 | 20.000.000 | Đầy đủ | Trưởng phòng | 09:00 | Bắt đầu lúc 09:04 |
| P03 | 25.000.000 | Thiếu | Giám đốc | 09:10 | Bắt đầu lúc 09:15 |
| P04 | 0 | Đầy đủ | Trưởng phòng | 09:15 | Bắt đầu lúc 09:20 |
| P05 | 30.000.000 | Đầy đủ | Giám đốc | 09:20 | Đã xác nhận chưa bắt đầu tại 10:00 |
| P06 | 5.000.000 | Đầy đủ | Trưởng phòng | 09:30 | Chưa xác minh được đã bắt đầu hay chưa |

P02 sau đó được chuyển sang giám đốc lúc 09:10; giám đốc bắt đầu xử lý lúc 09:18.

Yêu cầu:

1. Xác định mẫu số, tử số và tỷ lệ chuyển sai cấp lần đầu.
2. Phân loại P03 và P04.
3. Tính các khoảng chờ đã hoàn tất trong nhóm đã xác định; có thể tính trung bình cho riêng nhóm có đủ hai mốc.
4. Xác định tuổi chờ đang mở và số trường hợp chưa xác định.
5. Giải thích vì sao sửa cấp của P02 không xóa lỗi ban đầu.
6. Nêu những kết luận không đủ dữ kiện để đưa ra.

### Bài 5. Hai ca độc lập

**Ca hoàn tiền:** đơn hàng 900.000 VND; hai khoản hoàn 300.000 VND và 200.000 VND; yêu cầu thứ hai được truyền lặp. Tính tổng hoàn duy nhất và số tiền còn lại. Nêu điều kiện cần giữ khi tái sử dụng yêu cầu sang tích hợp mới.

**Ca giao hàng:** API có thể gửi sự kiện không đúng thứ tự, trùng hoặc thiếu; đối soát bằng mã vận đơn + mã sự kiện. Nêu vì sao không thể kết luận trạng thái đúng chỉ từ thứ tự tiếp nhận, và cần rà soát gì trước khi ngừng yêu cầu đối soát của kết nối cũ.

Không dùng kết quả hoặc khóa nghiệp vụ của ca này để tự bổ sung quy tắc cho ca kia.

## 12. Gợi ý tự đối chiếu

### Bài 1

1. **Dự án đã đóng:** biết tình trạng công việc; chưa có căn cứ cho thấy quy tắc đã ngừng hiệu lực. Có thể lưu hồ sơ dự án lịch sử và duy trì nguồn quy tắc hiện hành cùng vai trò tiếp nhận. Không tự tắt tính năng.
2. **Bản nháp chưa chấp thuận:** biết nó không phải căn cứ đã được xác nhận. Ghi rõ trạng thái bản nháp, chỉ dẫn tới nguồn phù hợp và điều chỉnh cách hiển thị để tránh nhầm. Không biến ngày xử lý bản nháp thành ngày ban hành một quy tắc mới.
3. **Bản thay thế cho công việc mới:** biết phạm vi thay thế đối với công việc mới; chưa biết phạm vi hồ sơ đang xử lý. Ghi rõ giới hạn và phần chuyển tiếp còn chờ. Không tuyên bố ngừng toàn bộ hoặc tự chuyển mọi hồ sơ đang mở.
4. **Lâu không sửa:** chỉ biết lịch sử cập nhật. Cần kiểm tra nhu cầu, việc sử dụng và căn cứ hiệu lực. Không coi thiếu cập nhật là bằng chứng yêu cầu không còn cần.

Có thể dùng tên trạng thái khác nhau giữa các công cụ; câu trả lời phải thể hiện rõ bản chất và giới hạn, thay vì chỉ nêu một nhãn.

### Bài 2

Có thể dùng lại cấu trúc phân tích: đầu vào, chứng từ, chọn cấp, ngoại lệ, kiểm thử ranh giới và phép đo. Nội dung ngưỡng và vai trò của A là ứng viên tham khảo cho B, chưa phải quy tắc được xác nhận của B.

Cần làm rõ nguồn và phạm vi thẩm quyền của B, cách xác nhận chứng từ đầy đủ, ý nghĩa dữ liệu và sự kiện đo lường. Ghi mã, phiên bản nguồn; chỉ rõ phần kế thừa, phần sửa và câu hỏi còn mở. Việc chấp thuận của A không thay việc xác nhận theo cơ chế của B.

Một câu ghi nhận phù hợp:

> B đang dùng bộ APP của A làm nguồn tham khảo cho cấu trúc phân tích. Các điều kiện nghiệp vụ và cách đo cho B cần được xác nhận trong bối cảnh B. Hồ sơ giữ liên kết tới phiên bản nguồn và chưa được coi là yêu cầu đã chốt của B.

### Bài 3

Cần làm rõ ít nhất:

- Đúng phiên bản và phạm vi thay thế đã được quyết định.
- Điều kiện xác định hồ sơ mới và hồ sơ đang xử lý.
- Cách xử lý hồ sơ đang chờ và các ngoại lệ.
- Người hoặc vai trò có thẩm quyền quyết định các nội dung đó.
- Tác động tới bản BPMN, bộ kiểm thử, hệ thống và các bên dùng yêu cầu.
- Căn cứ giữ hồ sơ, quyền truy cập và cách bảo toàn liên kết lịch sử.
- Kế hoạch cập nhật, bằng chứng triển khai và cách xác minh sau thay đổi.

Đầu ra gồm phân tích tác động, quyết định có phạm vi, phương án chuyển tiếp, danh sách tài sản cần cập nhật, liên kết bản thay thế và hồ sơ bằng chứng. Khi chưa đủ thông tin, phản ánh đúng “chưa hoàn tất xác định phạm vi chuyển tiếp”, không ghi ngừng toàn bộ.

### Bài 4

**Tỷ lệ chuyển sai cấp lần đầu:**

- Mẫu số gồm **P01, P02, P05, P06**: 4 hồ sơ.
- P02 có số tiền đúng 20.000.000 VND nên cấp đúng là giám đốc; cấp đầu tiên là trưởng phòng. Đây là 1 hồ sơ sai trong mẫu số.
- Tỷ lệ là **1 / 4 × 100% = 25%**.
- P03 thiếu chứng từ nên phải trả bổ sung trước khi chọn cấp. Việc đã phân công giám đốc là vi phạm điều kiện định tuyến, báo riêng.
- P04 có số tiền 0, không phải số nguyên dương; việc chuyển cấp cũng là vi phạm đầu vào/định tuyến, báo riêng.

P03 không trở thành hồ sơ đúng chỉ vì giám đốc là cấp phù hợp với ngưỡng tiền của một hồ sơ hợp lệ và đầy đủ. Điều kiện chứng từ chưa đạt nên chưa được đi vào quyết định chọn cấp.

**Thời gian chờ trong nhóm đã xác định:**

| Hồ sơ | Kết quả |
|---|---|
| P01 | 09:06 − 09:00 = 6 phút chờ đã hoàn tất |
| P02 | 09:04 − 09:00 = 4 phút chờ đã hoàn tất của người nhận lần đầu |
| P05 | 10:00 − 09:20 = 40 phút tuổi chờ đang mở |
| P06 | Chưa xác định vì thiếu bằng chứng về bắt đầu xử lý |

Trung bình của **hai khoảng chờ đã hoàn tất** là **(6 + 4) / 2 = 5 phút**. Phải ghi rõ đây là trung bình của 2 hồ sơ có đủ mốc, không đại diện cho toàn bộ hồ sơ trong mẫu số. Có 1 hồ sơ đang mở và 1 hồ sơ chưa xác định. Không đưa 40 phút đang mở hay giá trị 0 thay cho dữ liệu P06 vào trung bình này.

P02 vẫn thuộc tử số sai cấp lần đầu dù đã chuyển lại. Với dữ kiện bổ sung, 09:18 là mốc bắt đầu của giám đốc, không thay 09:04 trong phép đo người nhận đầu tiên.

Chưa đủ dữ kiện để kết luận hồ sơ đã được phê duyệt, SLA đạt hay vi phạm, hoặc quy trình đạt mục tiêu hiệu quả. Bài không cho các căn cứ đó.

### Bài 5

**Hoàn tiền:** tổng duy nhất 500.000 VND; còn lại 400.000 VND. Truyền lặp yêu cầu thứ hai không tạo thêm khoản hoàn. Khi dùng lại yêu cầu, giữ điều kiện không tính trùng và làm rõ cơ chế nhận diện trùng trong tích hợp mới; không tự đặt khóa kỹ thuật chưa có dữ kiện.

**Giao hàng:** thứ tự nhận có thể khác thứ tự diễn biến nghiệp vụ. Mã vận đơn + mã sự kiện hỗ trợ đối soát sự kiện, nhưng chưa đủ để suy ra tính đầy đủ hoặc quy tắc xác định trạng thái cuối. Trước khi ngừng yêu cầu đối soát, cần xem phạm vi kết nối, vận đơn đang theo dõi, sự kiện đến muộn, điều tra đang mở, hệ thống phụ thuộc và phương án chuyển tiếp được quyết định.

## 13. Bảng kiểm dùng trong công việc

### Trước khi đưa hồ sơ vào khu vực lịch sử

- Đã tách tình trạng dự án khỏi hiệu lực của từng yêu cầu.
- Đã nhận diện nguồn, phiên bản và phạm vi áp dụng.
- Đã giữ liên hệ với mô hình, kiểm thử, bản phát hành và bằng chứng cần thiết.
- Người cần tra cứu có cách tìm và quyền truy cập phù hợp.
- Vai trò tiếp nhận duy trì và các vấn đề còn mở đã rõ.
- Căn cứ lưu giữ và xử lý dữ liệu đính kèm được xác định hoặc ghi rõ còn chờ.

### Trước khi tái sử dụng

- Đã kiểm tra nguồn và tình trạng của ứng viên.
- Đã so sánh nhu cầu, đối tượng, thuật ngữ, dữ liệu và trách nhiệm hệ thống.
- Đã chọn tham chiếu, bản điều chỉnh hay mẫu phân tích.
- Các phần chưa xác nhận không bị trình bày thành quy tắc.
- Đã giữ nguồn gốc và mô tả khác biệt.
- Đã xác định cách xác nhận, nghiệm thu và duy trì trong phạm vi mới.

### Trước khi xác nhận ngừng hiệu lực

- Đã xác định đúng yêu cầu, phiên bản, phạm vi và lý do.
- Đã có quyết định theo thẩm quyền phù hợp, kèm bằng chứng.
- Đã làm rõ bản thay thế hoặc tình huống không có bản thay thế.
- Đã xử lý phụ thuộc và phương án cho công việc đang mở.
- Đã phân biệt cập nhật kho với thay đổi hành vi hệ thống.
- Đã xác minh việc chuyển đổi và phản ánh đúng vấn đề còn mở.
- Đã giữ hồ sơ và liên kết lịch sử theo căn cứ áp dụng.
- Đã cập nhật định nghĩa hoặc cách diễn giải phép đo nếu bị ảnh hưởng.

Khả năng tìm lại đúng yêu cầu, biết phạm vi dùng lại và giải thích được lý do ngừng áp dụng là dấu hiệu của một kho yêu cầu có giá trị vận hành. Số lượng tài liệu được lưu chỉ là một phần nhỏ của kết quả này.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, mục Maintain Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=38): cơ sở về duy trì tính chính xác, nhất quán và hỗ trợ tái sử dụng yêu cầu.
- [IREB — CPRE Online Glossary](https://cpre.ireb.org/en/downloads-and-resources/glossary): tham chiếu thuật ngữ về quản lý yêu cầu, phiên bản và truy vết.

Các ví dụ, mã yêu cầu, bảng kiểm và bài tập trong bài là tài liệu giảng dạy giả lập; không đại diện cho chính sách, thẩm quyền, SLA hoặc thời hạn lưu giữ của một tổ chức cụ thể.
