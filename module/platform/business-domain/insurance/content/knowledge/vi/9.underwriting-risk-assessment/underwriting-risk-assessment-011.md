# Xử lý mâu thuẫn giữa tờ khai, kết quả khám và dữ liệu đối chiếu

> Mâu thuẫn giữa các nguồn là một vấn đề cần làm rõ, không phải kết luận sẵn rằng khách hàng khai gian hoặc cơ sở khám sai. Một kết quả xử lý tốt phải chỉ ra đúng người, đúng câu hỏi, đúng thời điểm, bằng chứng đã dùng và việc gì còn thuộc thẩm quyền chuyên môn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt khác biệt về danh tính, thời gian, ý nghĩa câu hỏi, dữ liệu trích xuất và sự kiện được ghi nhận.
- Đặc tả đơn vị mâu thuẫn thay vì gắn một cờ chung lên cả khách hàng hoặc hợp đồng.
- Lập yêu cầu làm rõ đúng người, đúng phạm vi và đủ căn cứ để người nhận trả lời.
- Giữ nguyên tờ khai, tài liệu gốc và các bản sửa; nối chúng với kết luận xử lý có phiên bản.
- Tách hoàn tất đối chiếu dữ kiện khỏi kết luận y khoa, quyết định thẩm định và điều kiện phát hành.
- Kiểm soát bằng chứng bổ sung, gửi trùng, kết quả đến muộn và thay đổi đồng thời.
- Chuyển giao kết quả có thể kiểm chứng mà không dùng bản khai mới để tự sửa quyền lợi của hợp đồng trong quá khứ.

## 1. Phạm vi: giải quyết bất nhất để có đầu vào thẩm định đáng tin cậy

Bài học tập trung vào công việc BA bảo hiểm khi ba nhóm thông tin không khớp nhau:

1. **Tờ khai:** câu trả lời của một chủ thể đối với bộ câu hỏi xác định.
2. **Kết quả khám hoặc hồ sơ y tế:** tài liệu do đơn vị chuyên môn phát hành, có người được khám, thời điểm và phạm vi riêng.
3. **Dữ liệu đối chiếu:** thông tin nhận từ hệ thống khách hàng, hồ sơ trước, đối tác hoặc nguồn được phép sử dụng cho mục đích đang xét.

BA cần làm rõ cách hệ thống tiếp nhận, phân loại, giao xử lý và lưu kết quả. BA không tự chẩn đoán bệnh, giải thích chỉ số xét nghiệm, lựa chọn khám lại hoặc quyết định rằng một khác biệt đủ để tăng phí, loại trừ, từ chối hay hủy hợp đồng.

Trong bài, **mọi người, mã hồ sơ, ngày tháng, sản phẩm, thẩm quyền và quy tắc xử lý minh họa đều là giả lập**. Các mốc năm 2027 chỉ dùng để đọc thứ tự sự kiện, không mô tả quy định sẽ có hiệu lực trong tương lai. Doanh nghiệp thực tế phải xác nhận quy trình, phân quyền, điều khoản sản phẩm và căn cứ pháp lý áp dụng.

Một bài toán xử lý mâu thuẫn thường có bốn đầu ra riêng:

| Đầu ra | Câu hỏi phải trả lời | Không được suy ra thay |
|---|---|---|
| Kết quả đối chiếu dữ kiện | Hai nguồn nói về cùng ai, việc gì, khi nào; khác ở đâu? | Khách hàng có bệnh hay không |
| Kết luận chuyên môn | Người có thẩm quyền đã đánh giá thông tin thuộc chuyên môn ra sao? | Hồ sơ đã được chấp thuận bảo hiểm |
| Quyết định thẩm định | Doanh nghiệp chấp nhận, đề xuất điều kiện khác, hoãn hay từ chối theo quy trình nào? | Hợp đồng đã được phát hành và có hiệu lực |
| Kết quả phát hành | Đủ đúng bộ điều kiện, phiên bản và chấp thuận để phát hành chưa? | Mọi yêu cầu quyền lợi tương lai đều được chi trả |

## 2. Bắt đầu từ đúng chủ thể và đúng quyền tiếp cận

### 2.1 Ba vai trò bảo hiểm không thay thế nhau

- **Bên mua bảo hiểm:** chủ thể giao kết, thực hiện các nghĩa vụ và quyền theo hợp đồng; có thể cũng là người được bảo hiểm.
- **Người được bảo hiểm:** người có tính mạng, sức khỏe hoặc đối tượng liên quan được bảo vệ theo sản phẩm; thông tin khám phải nối đúng người này.
- **Người thụ hưởng:** người được nhận quyền lợi theo căn cứ và điều kiện áp dụng; tư cách này không tự tạo quyền sửa tờ khai sức khỏe của người được bảo hiểm.

Khi ba vai trò do ba người khác nhau đảm nhận, thao tác gửi hồ sơ của bên mua không được biến thành xác nhận rằng họ đã trực tiếp trải qua một lần khám của người được bảo hiểm. Người hỗ trợ nhập liệu cũng không mặc nhiên là người khai hoặc người có quyền xem toàn bộ hồ sơ y tế.

### 2.2 Tách tư cách thao tác khỏi trách nhiệm nội dung

| Vai trò trong quy trình giả lập | Việc được thực hiện | Giới hạn cần giữ |
|---|---|---|
| Người hỗ trợ tiếp nhận | Nhận tệp, ghi nguồn, ghi người gửi | Không tự thay câu trả lời khách hàng |
| Người khai có thẩm quyền | Giải thích câu trả lời và xác nhận bản sửa thuộc trách nhiệm của mình | Không sửa nội dung do cơ sở khám phát hành |
| Cơ sở khám | Làm rõ hoặc phát hành bản đính chính thuộc tài liệu của đơn vị | Không xác nhận thay ý định hoặc mức độ hiểu câu hỏi của khách hàng |
| Nhân sự đối chiếu | Kiểm tra liên kết chủ thể, tài liệu, thời gian và hoàn tất phần hành chính được giao | Không tự diễn giải kết quả y khoa |
| Chuyên viên thẩm định y khoa | Đánh giá phần chuyên môn theo quyền được giao | Không mặc nhiên quyết định mọi hậu quả pháp lý |
| Người có quyền quyết định thẩm định | Chốt phương án trong phạm vi thẩm quyền | Không bỏ qua chấp thuận hoặc cổng phát hành bắt buộc |
| Bộ phận pháp chế/kiểm soát được giao | Xem xét vấn đề pháp lý khi được chuyển đúng quy trình | Không được nhận toàn bộ dữ liệu ngoài phạm vi cần thiết chỉ vì có nhãn “mâu thuẫn” |

Việc xác minh danh tính cần đủ căn cứ cho mục đích đang thực hiện. Trùng họ tên hoặc ngày sinh là dấu hiệu tìm kiếm, chưa phải kết luận rằng hai hồ sơ thuộc cùng người. Nếu liên kết sai người, các phép so sánh sức khỏe tiếp theo có thể rất chi tiết nhưng vẫn sai ngay từ nền.

### 2.3 Căn cứ đọc, không biến chênh lệch thành chế tài tự động

Điều 20–22 của Luật Kinh doanh bảo hiểm, được thể hiện trong Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, đề cập quyền yêu cầu thông tin, nghĩa vụ cung cấp thông tin, bảo mật và hậu quả pháp lý trong những trường hợp có điều kiện cụ thể. Một dòng dữ liệu khác nhau chưa tự chứng minh đầy đủ các điều kiện ấy. Thiết kế hệ thống phải tách phát hiện bất nhất khỏi kết luận vi phạm và chuyển việc xem xét hậu quả cho người có thẩm quyền. [Văn bản chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

## 3. Một mâu thuẫn phải được viết thành hai phát biểu có thể so sánh

Không nên lưu vấn đề dưới dạng duy nhất: “Sức khỏe không khớp”. Cần diễn đạt được:

> Nguồn A, phiên bản A1, do ai xác nhận, khẳng định điều gì về người nào và khoảng thời gian nào; nguồn B, phiên bản B2, ghi điều gì khác về cùng phạm vi; điểm chưa rõ là gì?

### 3.1 Đơn vị đối chiếu tối thiểu

Mỗi phát biểu cần gắn với:

- Chủ thể và tư cách của người cung cấp.
- Đối tượng của thông tin, có thể khác người gửi.
- Câu hỏi hoặc loại sự kiện đang nói tới.
- Câu trả lời gốc, không chỉ giá trị đã chuẩn hóa.
- Thời điểm xảy ra sự kiện; ngày khám hoặc lấy mẫu nếu có liên quan.
- Thời điểm người khai trả lời, tài liệu được phát hành và hệ thống nhận được.
- Phiên bản câu hỏi, hồ sơ, tài liệu và kết quả trích xuất.
- Nguồn và căn cứ cho phép sử dụng trong mục đích đối chiếu.
- Phạm vi bằng chứng thực sự hỗ trợ; điều chưa thể kết luận.

Ví dụ, hai câu sau **chưa phải một cặp mâu thuẫn trực tiếp**:

- Tờ khai ngày 01/04: “Trong ba năm trước ngày ký, tôi chưa từng khám ngoại trú.”
- Phiếu khám ngày 03/04: “Đã thực hiện khám ngày 03/04.”

Lần khám ngày 03/04 xảy ra sau ngày ký 01/04 nên không tự bác bỏ câu trả lời về quá khứ tại ngày ký. Nó có thể là thông tin mới cần quy trình cập nhật trước phát hành, nhưng phải phân loại đúng là biến động sau khai báo, không tự ghi là khai sai tại thời điểm ban đầu.

### 3.2 Không đối chiếu câu hỏi hiện tại với câu trả lời của mẫu cũ

Nếu mẫu F1 hỏi “đã điều trị nội trú trong hai năm” còn F2 hỏi “đã khám hoặc tư vấn trong ba năm”, câu “Không” của F1 không thể được đánh giá như thể khách hàng đã trả lời F2. Cần giữ nguyên văn câu hỏi, hướng dẫn và khoảng nhìn lại của phiên bản đã được xác nhận.

Nếu hệ thống chỉ giữ mã `Q07`, còn nội dung mã này được sửa trực tiếp, người kiểm tra có thể nhìn thấy một mâu thuẫn do chính hệ thống tạo ra. Vì vậy, định danh câu hỏi phải đi cùng phiên bản và nội dung đã dùng tại lúc khai.

### 3.3 Bốn mốc thời gian không được gộp

| Mốc | Ví dụ | Giá trị đối chiếu |
|---|---|---|
| Thời gian của sự kiện | Một lần khám diễn ra ngày 20/11/2024 | Xét có nằm trong khoảng câu hỏi không |
| Thời gian xác nhận | Khách hàng ký tờ khai ngày 03/04/2027 | Xác định phạm vi điều đã được hỏi và trả lời |
| Thời gian tài liệu phát hành | Bản đính chính được phát hành ngày 06/04/2027 | Đọc quan hệ tài liệu gốc–bản sửa |
| Thời gian hệ thống tiếp nhận | Bản đính chính nhận ngày 07/04/2027 | Xác định lúc nào người xử lý có đầu vào mới |

Ngày nhận muộn không có nghĩa sự kiện mới xảy ra. Ngược lại, sự kiện mới xảy ra không được ghi lùi thành sự kiện đã biết lúc ký chỉ vì cùng xuất hiện trong một tệp bổ sung.

## 4. Phân loại trước khi quyết định hành động

### 4.1 Bảng phân loại nghiệp vụ

| Loại khác biệt | Dấu hiệu | Hướng làm rõ | Không được làm |
|---|---|---|---|
| Chưa xác định cùng người | Tên giống, mã định danh khác hoặc còn thiếu | Kiểm tra liên kết danh tính qua quy trình được phép | Gắn bệnh sử của ứng viên lên người được bảo hiểm |
| Sai trích xuất | Bản đọc máy khác ảnh/tài liệu gốc | Soát nguồn, sửa kết quả trích xuất có dấu vết | Sửa tài liệu gốc để khớp dữ liệu máy |
| Sai cấu trúc hoặc đơn vị | Một hệ thống lưu mã, hệ thống khác lưu nhãn | Kiểm tra ánh xạ và phiên bản danh mục | Tự quy đổi ý nghĩa y khoa |
| Không cùng khoảng thời gian | Sự kiện sau ngày khai, hoặc ngoài khoảng được hỏi | Phân loại biến động hay khác phạm vi | Quy kết khai sai chỉ từ thời điểm nhận tệp |
| Không cùng nghĩa câu hỏi | Một bên là từng khám, bên kia là đã được chẩn đoán | Làm rõ khái niệm và câu hỏi gốc | Đồng nhất khám với mắc bệnh |
| Khác biệt dữ kiện cùng phạm vi | Khách hàng nói chưa từng khám, nguồn xác minh ghi một lần khám trong khoảng | Yêu cầu giải thích và bằng chứng đúng trọng tâm | Tự đánh dấu gian dối hoặc tự chốt chấp nhận |
| Bản tài liệu đã được đính chính | Cơ sở phát hành sửa ngày, thông tin hoặc nội dung | Giữ chuỗi gốc–sửa, kiểm tra phạm vi thay thế | Xóa bản cũ hoặc mặc nhiên coi mọi bản mới là hợp lệ |
| Ý kiến chuyên môn khác nhau | Hai kết luận chuyên môn thực sự không đồng nhất | Chuyển tuyến có quyền xem xét | Cho bộ phận nhập liệu chọn kết luận thuận tiện |
| Thiếu căn cứ sử dụng nguồn | Nguồn có dữ liệu nhưng không rõ quyền dùng/mục đích | Kiểm tra phạm vi tiếp cận trước khi sử dụng | Mở rộng tra cứu hồ sơ cá nhân không giới hạn |

Một hồ sơ có thể có nhiều loại khác biệt. Cùng một báo cáo có thể chứa một lỗi trích xuất đã làm rõ và một điểm chuyên môn vẫn đang chờ. Không đóng toàn bộ hồ sơ chỉ vì lỗi đầu tiên đã được sửa.

### 4.2 Không dùng thứ bậc nguồn tuyệt đối

Quy tắc “kết quả khám luôn đúng hơn tờ khai” quá thô. Tờ khai có thể cho biết điều khách hàng biết và đã trả lời tại thời điểm ký; kết quả khám có thể mô tả một quan sát ở thời điểm khác; dữ liệu đối chiếu có thể chỉ là ứng viên liên kết.

Đánh giá tính dùng được của từng nguồn theo các chiều:

1. **Đúng người:** tài liệu thực sự thuộc chủ thể đang xét chưa?
2. **Đúng mục đích:** nguồn được phép dùng cho lần xử lý này không?
3. **Đúng phạm vi:** nguồn có trả lời câu hỏi đang tranh chấp không?
4. **Tính xác thực:** đã kiểm tra được nơi phát hành và bản tài liệu chưa?
5. **Thời gian:** sự kiện và kết luận thuộc thời điểm nào?
6. **Phiên bản:** có đính chính, thu hồi hoặc tài liệu thay thế không?
7. **Tính đầy đủ:** phần trích có bị thiếu trang, thiếu kết luận hoặc mất ngữ cảnh không?
8. **Thẩm quyền đánh giá:** ai được kết luận về nội dung đó?

Không biến các chiều này thành một điểm tổng hợp đủ để tự động quyết định bệnh lý. Nếu có thang điểm hỗ trợ phân tuyến, nó phải được mô tả là công cụ xếp hàng hoặc ưu tiên xem xét theo quy tắc đã phê duyệt, không thay thế kết luận chuyên môn.

## 5. Tách trạng thái mâu thuẫn, bằng chứng và hồ sơ

### 5.1 Trạng thái của một điểm mâu thuẫn

Một mô hình giả lập có thể gồm:

| Trạng thái | Ý nghĩa | Điều kiện rời trạng thái |
|---|---|---|
| Phát hiện, chưa phân loại | Có dấu hiệu cần đối chiếu | Đã xác định hai phát biểu và phạm vi |
| Chờ xác minh chủ thể/nguồn | Chưa đủ điều kiện dùng để so sánh | Có kết quả kiểm tra hoặc loại nguồn khỏi phạm vi sử dụng |
| Chờ làm rõ | Đã có yêu cầu rõ người chịu trách nhiệm | Nhận phản hồi hoặc xử lý hết hạn theo quy trình |
| Đang xem xét | Có tài liệu nhưng chưa kết luận | Người có quyền hoàn tất phần được giao |
| Đã làm rõ dữ kiện | Có căn cứ cho điểm đang xét | Chuyển đầu vào hợp lệ sang đánh giá tiếp theo |
| Chưa thể kết luận | Bằng chứng không đủ hoặc vẫn trái nhau | Chờ quyết định xử lý phù hợp, không tự coi đã giải quyết |
| Không phải mâu thuẫn cùng phạm vi | Khác người, khác thời gian hoặc khác ý nghĩa | Có lý do và phạm vi loại trừ rõ ràng |
| Mở lại do đầu vào mới | Bằng chứng hoặc phiên bản quan trọng thay đổi | Đánh giá lại phần bị ảnh hưởng |

“Đã làm rõ dữ kiện” không có nghĩa “khách hàng được chấp thuận theo điều kiện chuẩn”. “Không phải mâu thuẫn cùng phạm vi” cũng không có nghĩa tài liệu bị xóa hoặc thông tin mới không cần chuyển cho người đánh giá đúng phạm vi.

### 5.2 Trạng thái bằng chứng độc lập

Một tài liệu có thể đã nhận, đang kiểm tra tính đọc được, đang xác minh nguồn, được phép dùng, chỉ dùng một phần, bị thay thế bởi bản đính chính hoặc không được dùng cho hồ sơ này. Các trạng thái này khác với trạng thái nội dung đã được chuyên viên đọc và chấp nhận.

Ví dụ:

- Có tệp không có nghĩa có đủ chứng cứ.
- Tệp đúng người không có nghĩa đủ phạm vi chuyên môn.
- Bản scan rõ không chứng minh nơi phát hành đã được xác minh.
- Tài liệu được loại khỏi lần đối chiếu này không đồng nghĩa nó là giả.
- Một điểm mâu thuẫn được đóng không cho phép xóa lịch sử tài liệu đã dùng.

### 5.3 Trạng thái tổng của hồ sơ là kết quả tổng hợp có quy tắc

Đề xuất cổng chuyển bước giả lập:

- Không còn điểm mâu thuẫn bắt buộc chưa có hướng xử lý hợp lệ.
- Các điểm còn mở đều có người nhận trách nhiệm và được tuyến đích chấp nhận trong phạm vi cho phép.
- Đúng bản khai và bằng chứng được liên kết vào bộ chuyển.
- Không có nguồn chưa xác minh bị trình bày như dữ kiện đã xác nhận.
- Kết quả và quyền người chốt còn phù hợp lúc ghi nhận chuyển bước.

Cổng chuyển tới chuyên viên có thể cho phép hồ sơ còn vấn đề chuyên môn; cổng phát hành lại có điều kiện khác. Không dùng một cờ `complete=true` cho cả hai cổng.

## 6. Dữ liệu tối thiểu cho hồ sơ xử lý bất nhất

### 6.1 Bản ghi điểm mâu thuẫn

| Nhóm | Trường nghiệp vụ cần diễn đạt | Lý do |
|---|---|---|
| Phạm vi | Mã hồ sơ, người được bảo hiểm, quyền lợi/phương án, phiên bản hồ sơ | Không gắn lỗi lên cả người trong mọi quan hệ |
| Phát biểu A | Nguồn, phiên bản, nội dung gốc, người xác nhận, mốc thời gian | Biết khách hàng thực sự đã được hỏi gì |
| Phát biểu B | Tài liệu/trường đối chiếu, nguồn, phiên bản, thời gian sự kiện | Không so câu trả lời với dữ liệu vô ngữ cảnh |
| Phân loại | Loại khác biệt, điểm chưa rõ, mức chặn theo quy tắc | Tách phát hiện và kết luận |
| Phân công | Người/nhóm chịu trách nhiệm, phạm vi quyền, ngày hẹn xử lý nội bộ | Có nơi nhận và đường chuyển tuyến |
| Bổ sung | Yêu cầu, mục cần làm rõ, người nhận hợp lệ, các lần phản hồi | Không gửi lại câu hỏi chung chung |
| Kết quả | Dữ kiện chốt, bằng chứng dùng/không dùng, lý do, điều còn mở | Kết quả có thể kiểm tra lại |
| Dấu vết | Người chốt, lúc chốt, ảnh chụp đầu vào, bản kết quả thay thế | Ngăn kết luận cũ áp lên dữ liệu mới |

### 6.2 Tài liệu, lần gửi và sự kiện không phải cùng một đối tượng

Một lần khám có thể được chứng minh bằng phiếu gốc, bản có chữ ký, bản đính chính và thư làm rõ. Bốn tệp không đồng nghĩa bốn lần khám.

Ngược lại, một tệp tổng hợp có thể chứa nhiều lần khám. Không deduplicate theo tên tệp hoặc ngày tải lên rồi bỏ qua sự kiện khác bên trong.

Cần phân biệt:

- **Khóa lần gửi:** nhận lại cùng một yêu cầu truyền tải thì không tạo yêu cầu bổ sung mới.
- **Định danh tài liệu và bản sửa:** biết tài liệu nào thay thế phần nào.
- **Định danh sự kiện:** biết các tài liệu đang cùng nói về một lần khám hay nhiều lần khám.
- **Định danh điểm mâu thuẫn:** một sự kiện có thể làm rõ nhiều câu hỏi, nhưng mỗi kết luận vẫn gắn đúng phạm vi.

Nếu cùng nội dung được gửi từ hai kênh, giữ được nguồn nhận và liên kết với cùng tài liệu khi đã xác minh. Không coi “hai bản giống nhau” là hai nguồn xác nhận độc lập.

## 7. Yêu cầu làm rõ phải hướng tới một câu trả lời có thể sử dụng

### 7.1 Nội dung của yêu cầu

Một yêu cầu giả lập nên nêu:

1. Mã hồ sơ và người có thông tin cần làm rõ.
2. Câu hỏi và phiên bản tờ khai liên quan.
3. Điểm khác nhau được trình bày trung tính.
4. Điều cần xác nhận: ngày, sự kiện, tài liệu hoặc phạm vi; không yêu cầu khách hàng tự kết luận bệnh.
5. Người có trách nhiệm cung cấp hoặc cơ sở phát hành cần làm rõ.
6. Tài liệu/phương thức phản hồi được chấp nhận theo quy trình đã phê duyệt.
7. Thời hạn và kênh phản hồi theo quy định áp dụng, không tự đặt là thời hạn luật định.
8. Mục nào đã nhận để tránh yêu cầu lại.
9. Cách hỗ trợ khi khách hàng không hiểu câu hỏi hoặc không có tài liệu.
10. Phạm vi người nhận thông báo, tách thông tin hành chính và y tế chi tiết.

Ví dụ diễn đạt trung tính trong hệ thống học tập:

> Tại câu Q07/F3 của bản khai DECL-M/v1 được xác nhận ngày 03/04/2027, câu trả lời về lần khám ngoại trú trong ba năm trước ngày ký là “Không”. Tài liệu EV-02/v2 được tiếp nhận sau đó ghi một lần khám ngày 20/11/2024 của người được bảo hiểm P-M. Đề nghị người khai có thẩm quyền làm rõ lần khám này và xác nhận nội dung khai bổ sung; nếu thông tin tài liệu chưa đúng, vui lòng cung cấp căn cứ hoặc yêu cầu đơn vị phát hành làm rõ theo kênh được chấp nhận.

Đây là mẫu nội dung phân tích, không phải tin nhắn đã gửi cho người thật và không là kết luận vi phạm.

### 7.2 Yêu cầu cơ sở khám và yêu cầu người khai khác nhau

- Nếu vấn đề là sai ngày hoặc sai người trên tài liệu do cơ sở phát hành, cần làm rõ qua kênh và người có thẩm quyền của nguồn phát hành.
- Nếu vấn đề là nội dung khách hàng hiểu và đã khai, cần người khai giải thích, sửa hoặc bổ sung theo ma trận xác nhận.
- Nếu vấn đề là ý nghĩa chuyên môn, cần chuyển chuyên viên; không yêu cầu khách hàng tự giải thích một chỉ số ngoài hiểu biết của mình.

BA phải xác định hành động nào được hệ thống hỗ trợ và hành động nào cần quy trình trao đổi có phê duyệt. Việc có tài liệu đối chiếu không cho phép nhân sự gọi đến bất kỳ cơ sở y tế nào để hỏi toàn bộ lịch sử sức khỏe.

### 7.3 Không nhận được phản hồi

Tách các trường hợp: chưa phát được yêu cầu; đã phát nhưng chưa có xác nhận tiếp nhận nếu quy trình yêu cầu; khách hàng phản hồi chưa đủ; không thể lấy được tài liệu; không muốn cung cấp; hết thời hạn xử lý theo quy trình.

Không phản hồi không đồng nghĩa thừa nhận câu hỏi nghi vấn. Đầu ra có thể là chuyển chuyên viên quyết định hướng xử lý trong giới hạn quyền, chứ không phải chuyển trạng thái dữ kiện thành “Đã xác nhận sai”.

## 8. Luồng nghiệp vụ từ dấu hiệu đến bàn giao

```mermaid
flowchart TD
    A["Nhận dấu hiệu bất nhất"] --> B["Khóa phạm vi hồ sơ và chủ thể"]
    B --> C["Giữ nguồn gốc và các phiên bản"]
    C --> D{"Đủ quyền dùng và đúng người?"}
    D -->|"Chưa"| E["Xác minh hoặc tách nguồn khỏi phạm vi"]
    E --> C
    D -->|"Có"| F["So câu hỏi, sự kiện và thời gian"]
    F --> G{"Còn mâu thuẫn cùng phạm vi?"}
    G -->|"Không"| H["Ghi lý do và chuyển thông tin mới nếu cần"]
    G -->|"Có"| I["Lập yêu cầu làm rõ hoặc chuyển chuyên môn"]
    I --> J["Nhận phản hồi, bản sửa và kiểm soát trùng"]
    J --> K["Người có quyền chốt phần được giao"]
    H --> L["Kiểm tra lại ảnh chụp đầu vào và cổng chuyển"]
    K --> L
    L --> M["Ghi bàn giao có phiên bản và theo dõi tiếp nhận"]
```

Sơ đồ nêu các hoạt động nghiệp vụ, không buộc dự án chọn hàng đợi, cơ sở dữ liệu hoặc cơ chế khóa cụ thể. Điều cần nghiệm thu là kết quả được ghi cho đúng bộ đầu vào, không mất thông tin bổ sung giữa lúc xem và chốt.

Nếu tài liệu mới tới sau khi phát hiện dấu hiệu nhưng trước khi có kết luận, người xử lý cần thấy tác động. Nếu tài liệu mới không liên quan điểm đang xét, ghi lý do không mở lại điểm đó; không bắt buộc làm lại toàn bộ hồ sơ một cách máy móc.

## 9. Ví dụ hoàn chỉnh: ba bất nhất nhưng không có một kết luận chung về khách hàng

### 9.1 Phạm vi và dữ kiện giả lập

Hồ sơ **APP-CF911** đang trước quyết định thẩm định cuối, chưa có hợp đồng được phát hành.

| Thành phần | Dữ kiện đã xác định trong kịch bản |
|---|---|
| Bên mua bảo hiểm | Linh, mã P-L |
| Người được bảo hiểm | Minh, mã P-M, liên kết định danh đã được xác minh trong bộ hồ sơ này |
| Người thụ hưởng được đề nghị | An, mã P-A; không tham gia xác nhận tờ khai sức khỏe |
| Hồ sơ hiện tại | APP-CF911/v2, bộ câu hỏi F3 |
| Câu Q07 | “Trong ba năm trước ngày ký tờ khai, anh/chị có từng khám hoặc tư vấn ngoại trú tại cơ sở y tế không? Nếu Có, cung cấp ngày, nơi và lý do đã được thông báo.” |
| Câu trả lời ban đầu | DECL-M/v1, Minh xác nhận ngày 03/04/2027: Không |
| Khám phục vụ thẩm định | Khám ngày 05/04/2027 theo yêu cầu có mã MED-911; không có kết luận y khoa để người học tự diễn giải |
| Người đối chiếu | X-12, được kiểm tra liên kết và dữ kiện hành chính, không được kết luận y khoa hay chấp thuận bảo hiểm |
| Tuyến nhận tiếp | Nhóm UW-MED-02, có nhiệm vụ đánh giá chuyên môn sau khi nhận bộ hồ sơ |
| Quy tắc giả lập CF-R1 | Không chuyển phát hành khi còn điểm bắt buộc chưa xử lý; cho phép chuyển tuyến y khoa với nhiệm vụ mở được mô tả rõ |

Bộ nguồn nhận được:

| Mã | Nội dung và trạng thái xác minh |
|---|---|
| EV-01/v1 | Tài liệu khám ngày 05/04; nguồn gốc được kiểm tra; phần mô tả hành chính ghi “chờ hồ sơ bổ sung” |
| OCR-01/v1 | Bản trích xuất từ EV-01/v1 lại ghi “đang điều trị”; chưa phải dữ liệu đã chấp thuận |
| EV-02/v1 | Bản tóm tắt liên quan cùng P-M; phần ngày khám ghi 20/11/2023 |
| EV-02/v2 | Ngày 06/04, cơ sở phát hành đã xác nhận đính chính riêng ngày khám thành 20/11/2024; hệ thống tiếp nhận và hoàn tất kiểm tra nguồn, liên kết chủ thể cùng ngày |
| CMP-01/v1 | Kết quả tìm ứng viên cùng họ tên/ngày sinh nhưng mã định danh thuộc P-X khác; chưa từng được xác nhận là tài liệu của P-M |

Không có dữ kiện nào trong bảng cho phép người học kết luận Minh mắc bệnh cụ thể. Tài liệu có chữ “khám” không được thay bằng một chẩn đoán.

### 9.2 Tạo ba điểm xử lý riêng

**CF-01: lịch sử khám và câu Q07.**

- Tại ngày ký 03/04/2027, sự kiện 20/11/2024 nằm trong ba năm trước ngày ký.
- EV-02/v2 đúng P-M và đã được nguồn phát hành xác nhận là bản sửa ngày.
- DECL-M/v1 trả lời Không về lần khám trong khoảng đó.
- Đây là khác biệt dữ kiện cùng phạm vi cần người khai làm rõ; không được đóng chỉ vì EV-02/v1 từng ghi năm 2023.

**CF-02: dữ liệu trích xuất và tài liệu gốc.**

- OCR-01/v1 ghi khác nội dung của EV-01/v1.
- X-12 đối chiếu nguyên văn và xác định đây là lỗi trích xuất, không phải hai kết luận y khoa mâu thuẫn.
- Bản trích sửa OCR-01/v2 ghi đúng “chờ hồ sơ bổ sung”; bản trích v1 được giữ trong lịch sử, đánh dấu bị thay thế cho trường tương ứng.
- Việc sửa chữ không tạo ra kết luận rằng sức khỏe đạt yêu cầu.

**CF-03: liên kết ứng viên đối chiếu.**

- CMP-01/v1 không thuộc P-M theo kết quả kiểm tra định danh của kịch bản.
- Không dùng nội dung sức khỏe của P-X để đánh giá Minh.
- Ghi lý do loại khỏi bộ dùng cho APP-CF911; không xóa nhật ký tìm ứng viên, không đưa chi tiết y tế của P-X vào thông báo cho Linh hoặc Minh.

### 9.3 Phản hồi, bản sửa và kết quả đã xảy ra

Ngày 06/04, yêu cầu CLAR-911/01 được lập đúng Q07 và gửi cho Minh qua kênh được phép trong quy trình giả lập. Phần thông báo hành chính cho Linh chỉ nêu hồ sơ cần hoàn tất khai bổ sung, không đính kèm nội dung y tế của người khác.

Ngày 07/04, Minh xác nhận **DECL-M/v2**:

- Chuyển Q07 thành Có.
- Ghi lần khám ngày 20/11/2024 tại đơn vị tương ứng EV-02/v2.
- Giải thích rằng v1 bỏ sót lần khám này; không có dữ kiện trong kịch bản để kết luận chủ ý.
- Xác nhận rõ bản sửa, không ký lại lên bản v1 đã bị ghi đè.

X-12 kiểm tra phần hành chính được giao và chốt:

| Điểm | Trạng thái kết quả | Căn cứ | Điều không được suy ra |
|---|---|---|---|
| CF-01 | Đã làm rõ dữ kiện lịch sử khám | EV-02/v2 và DECL-M/v2 được xác nhận; liên kết cùng P-M | Chưa kết luận ý định vi phạm, mức rủi ro hoặc điều kiện nhận bảo hiểm |
| CF-02 | Đã sửa sai trích xuất | EV-01/v1, OCR-01/v1 và OCR-01/v2 | Không có kết luận lâm sàng mới |
| CF-03 | Không phải mâu thuẫn cùng chủ thể | Kết quả xác minh CMP-01/v1 thuộc P-X | Không kết luận nguồn CMP sai về chính P-X |
| TASK-MED-911 | Còn mở, UW-MED-02 nhận | Cần đánh giá chuyên môn bộ tài liệu hiện tại | Không được coi là chấp thuận bảo hiểm |

### 9.4 Bản bàn giao đã điền

Trong kịch bản, X-12 hoàn tất chuyển vào ngày 07/04/2027; UW-MED-02 đã ghi nhận tiếp nhận bằng **ACK-911/01**. Đây là kết quả giả lập đã được cho, không suy ra chỉ từ thao tác bấm gửi.

| Thành phần HANDOFF-CF911/01 | Giá trị đã chốt |
|---|---|
| Phạm vi | APP-CF911/v2, P-M, F3, quy tắc CF-R1 |
| Bộ dùng | BUNDLE-911/E4; danh mục MAN-911/E4 gồm DECL-M/v2, EV-01/v1, OCR-01/v2, EV-02/v2, CLAR-911/01 và kết quả ba điểm CF |
| Bản gốc được nối lịch sử | DECL-M/v1, OCR-01/v1, EV-02/v1; không được dùng thay bản hiện hành trong phạm vi đã sửa |
| Nguồn không đưa vào đánh giá P-M | CMP-01/v1; chỉ chuyển lý do loại và kết quả liên kết cần thiết, không chuyển bệnh sử P-X |
| Người chốt phần đối chiếu | X-12; trong phạm vi hành chính, không chốt chuyên môn y khoa |
| Căn cứ tại thời điểm chốt | X-12 kiểm tra lại APP-CF911/v2, F3, CF-R1, BUNDLE-911/E4 và MAN-911/E4 vẫn là bộ áp dụng; quyền chốt hành chính còn hiệu lực; không có bản sửa liên quan chưa được đánh giá tác động |
| Kết quả | CF-01/02/03 được phân giải theo bảng trên |
| Trách nhiệm còn mở | TASK-MED-911 do UW-MED-02 nhận; người quyết định thẩm định cuối chưa có kết luận |
| Bằng chứng chuyển | Bản gửi HANDOFF-CF911/01 và ACK-911/01 khớp cùng BUNDLE-911/E4 |
| Cổng được đi qua | Chuyển đánh giá chuyên môn |
| Cổng chưa được đi qua | Phát hành; chưa có quyết định thẩm định cuối và các điều kiện tiếp theo |

Bản bàn giao không ghi “tất cả đã hợp lệ, tự động phát hành”. Nó khẳng định đúng phần đã giải quyết và giao rõ phần còn mở.

Điều kiện chốt trên là kết quả kiểm tra được cho trong kịch bản hoàn chỉnh, không phải suy ra rằng mọi lần mở màn hình đều đủ quyền hoặc dữ liệu luôn không đổi. Nếu điều kiện không còn đúng trước khi ghi, giữ phần đối chiếu đã làm để truy nguyên nhưng không công bố một bàn giao mới cho bộ đầu vào khác. Nếu chỉ chưa rõ phía nhận đã tiếp nhận chưa, ghi trạng thái chưa xác định và đối soát đúng mã bản gửi; không khẳng định thất bại rồi tự tạo nhiệm vụ thay thế.

### 9.5 Ba quyết định thiết kế và lý do

**Quyết định 1: giữ ba điểm xử lý riêng.**

Nếu chỉ có cờ “mâu thuẫn sức khỏe”, sửa OCR có thể vô tình xóa yêu cầu làm rõ lịch sử khám. Ba điểm riêng cho phép đóng CF-02 trước mà không mất CF-01.

**Quyết định 2: không có một trường sức khỏe duy nhất bị ghi đè.**

Tờ khai thể hiện câu trả lời của Minh; báo cáo thể hiện nội dung do cơ sở phát hành; bản trích phục vụ xử lý dữ liệu. Kết quả đối chiếu nối ba lớp chứ không sửa báo cáo hoặc thay lời khai bằng dữ liệu máy.

**Quyết định 3: hoàn tất bàn giao không đồng nghĩa hoàn tất thẩm định.**

ACK-911/01 chứng minh tuyến nhận đã tiếp nhận BUNDLE-911/E4, không chứng minh tuyến đó đã đưa ra ý kiến y khoa. TASK-MED-911 phải còn mở và cổng phát hành phải phản ánh đúng điều này.

### 9.6 Nhánh ngoại lệ cần thử

1. **Minh chưa xác nhận DECL-M/v2:** CF-01 vẫn chờ phần xác nhận cần thiết theo CF-R1; không lấy bản nháp v2 làm tờ khai đã sửa. Người có quyền quyết định xem có thể chuyển chuyên môn với phần mở hay phải chờ, không tự hợp thức hóa.
2. **EV-02/v2 không xác minh được nguồn:** ghi chưa đủ căn cứ dùng bản đính chính; không âm thầm quay lại v1 để có kết quả thuận tiện. Giao rõ việc xác minh và tạm giữ kết luận bị ảnh hưởng.
3. **EV-01/v2 đến trước khi chốt bàn giao:** so tác động với E4; nếu thay nội dung đang được xét thì tạo bộ E5 và rà lại phần liên quan. Không đóng dấu E4 lên bộ E5.
4. **Gửi bàn giao thất bại:** không tạo ACK giả; giữ trạng thái chuyển chưa hoàn tất, thử lại theo cùng định danh khi nội dung không đổi. Nếu đổi bộ tài liệu, phải phân biệt bản gửi mới với thử lại bản cũ.
5. **Phát hiện CMP còn ứng viên chưa xác minh khác:** điểm CF-03 chỉ kết luận về CMP-01/v1 đã kiểm tra, không đóng mọi ứng viên tương lai. Phân loại ứng viên mới mà không tự nhập bệnh sử vào P-M.

## 10. Bản sửa, bổ sung và kết quả đến muộn không được xóa dấu vết

### 10.1 Sửa tờ khai khác sửa tài liệu khám

- Người khai sửa câu trả lời bằng một bản khai mới đúng ma trận xác nhận.
- Đơn vị phát hành làm rõ hoặc đính chính tài liệu của họ; hệ thống lưu quan hệ thay thế một phần hay toàn bộ.
- Nhân sự xử lý sửa dữ liệu nhập/trích xuất sai bằng một lần thay đổi có căn cứ.

Ba loại sửa có thể cùng xảy ra nhưng không thay thế nhau. Việc khách hàng sửa Q07 không khiến một tài liệu sai người trở thành đúng người. Việc sửa OCR không tự thỏa yêu cầu khách hàng xác nhận.

Biểu mẫu NBA05 V3.2026 công khai của Prudential cho thấy một yêu cầu điều chỉnh có thể phân biệt chủ thể, hồ sơ/hợp đồng và các phần xác nhận. Chỉ dùng nó để quan sát cấu trúc yêu cầu thay đổi; **không coi đây là mẫu sửa tờ khai sức khỏe hay quy trình chung của mọi sản phẩm**. [Biểu mẫu chính thức](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/pyc-dieu-chinh.pdf).

### 10.2 Bổ sung phải nối đúng mục chưa rõ

Một tài liệu bổ sung có thể:

- Trả lời đầy đủ một mục.
- Chỉ trả lời một phần, còn ngày hoặc chủ thể chưa rõ.
- Không liên quan mục được yêu cầu nhưng có thông tin mới cần tuyến khác xem xét.
- Là bản lặp đã nhận.
- Là bản đính chính thay thế tài liệu đang được dùng.

Không tự đóng yêu cầu chỉ vì số lượng tệp đạt một ngưỡng. Kết quả phản hồi cần gắn với từng mục, nêu rõ phần đã đủ và phần còn thiếu.

### 10.3 Chốt đồng thời và ảnh chụp đầu vào

Giả sử X-12 mở E4 để xử lý, trong lúc đó EV-01/v2 được nhận và E5 trở thành bộ cần xét. Nếu X-12 bấm hoàn tất, hệ thống phải kiểm tra rằng kết quả còn dùng được cho đúng ảnh chụp.

Yêu cầu nghiệp vụ là:

- Không công bố kết quả của E4 như kết quả đã xét E5.
- Giữ được bản nháp/kết quả lịch sử E4 nếu cần truy nguyên.
- Hiển thị nội dung thay đổi và giao việc đánh giá lại phần liên quan.
- Không tạo hai nhiệm vụ hoặc hai bàn giao giống hệt do thử lại sau lỗi mạng.
- Phân biệt “lưu kết quả thành công” với “tuyến nhận đã tiếp nhận”.

BA cần mô tả tình huống và kết quả mong muốn. Cơ chế kỹ thuật cụ thể được đội triển khai lựa chọn và kiểm chứng riêng.

## 11. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các quy tắc dưới đây thuộc thiết kế giả lập của bài học, không là ngưỡng pháp lý hoặc quy trình hãng bảo hiểm cụ thể.

| Mã | Quy tắc |
|---|---|
| BR01 | Chưa xác định cùng chủ thể thì không dùng nội dung đối chiếu như dữ kiện xác nhận về người được bảo hiểm |
| BR02 | Phát biểu phải gắn câu hỏi, thời gian và phiên bản; không đối chiếu chỉ theo tên trường |
| BR03 | Tài liệu gốc, dữ liệu trích xuất, lời khai và kết luận là các lớp riêng |
| BR04 | Mỗi điểm xử lý có phạm vi, người nhận trách nhiệm và kết quả riêng |
| BR05 | Nguồn đã thay thế vẫn được nối lịch sử, không tự xóa khỏi dấu vết |
| BR06 | Bản khai sửa chỉ được dùng như bản xác nhận khi đáp ứng đúng ma trận xác nhận |
| BR07 | Kết luận hành chính không thay kết luận y khoa, quyết định thẩm định hoặc quyết định pháp lý |
| BR08 | Chuyển bước kiểm tra lại phiên bản, ảnh chụp và quyền người chốt |
| BR09 | Thử lại cùng bản gửi không tạo thêm một kết quả nghiệp vụ độc lập |
| BR10 | Đầu vào mới mở lại phần bị ảnh hưởng; không tự kết luận mọi phần cũ đều sai |

Các tiêu chí Given–When–Then:

1. **Given** CMP-01/v1 thuộc P-X, **When** đối chiếu APP-CF911 của P-M, **Then** không nhập bệnh sử của CMP vào P-M và lưu lý do tách nguồn.
2. **Given** EV-01/v1 ghi “chờ hồ sơ bổ sung” còn OCR-01/v1 ghi khác, **When** X-12 xác minh lỗi trích xuất, **Then** tạo OCR-01/v2 có căn cứ, giữ v1 và không sửa EV-01/v1.
3. **Given** Q07/F3 hỏi ba năm trước ngày 03/04/2027 và EV-02/v2 ghi 20/11/2024, **When** phân loại CF-01, **Then** nhận diện khác biệt cùng khoảng thời gian, không lấy ngày nhận 06/04 làm ngày sự kiện.
4. **Given** DECL-M/v2 mới là bản nháp, **When** chuẩn bị bàn giao như thể lời khai đã được sửa, **Then** chặn cách trình bày đó và nêu thiếu xác nhận nào theo CF-R1.
5. **Given** ba điểm CF đã có kết quả nhưng TASK-MED-911 chưa có kết luận, **When** người dùng xem tình trạng, **Then** thấy phần đối chiếu hoàn tất và chuyên môn còn mở, không thấy nhãn chấp thuận bảo hiểm.
6. **Given** yêu cầu CLAR nhận lại cùng phản hồi do gửi lặp, **When** tiếp nhận lần nữa, **Then** nối lần nhận mà không tạo một lần khám hay nhiệm vụ giải quyết mới chỉ vì trùng truyền tải.
7. **Given** X-12 đang chốt E4 nhưng đầu vào liên quan đã đổi thành E5, **When** ghi kết quả chuyển, **Then** không đóng E5 bằng kết quả E4; yêu cầu đánh giá tác động.
8. **Given** HANDOFF-CF911/01 lưu được nhưng bên nhận chưa xác nhận tiếp nhận, **When** hiển thị tiến độ, **Then** phân biệt đã ghi bên gửi và đang chờ phía nhận; không tự tạo ACK.
9. **Given** một nhân sự chỉ có quyền xem tình trạng hành chính, **When** mở công việc bổ sung, **Then** không hiển thị chi tiết y tế hoặc bệnh sử người khác ngoài phạm vi được cấp.
10. **Given** bên gửi đã lưu HANDOFF-CF911/01 nhưng chưa nhận được phản hồi xác nhận, **When** kiểm tra tiến độ hoặc thử lại, **Then** giữ trạng thái tiếp nhận chưa xác định, đối soát cùng mã bàn giao và bộ E4; không tạo ACK hoặc nhiệm vụ y khoa thứ hai chỉ vì mất phản hồi.

## 12. Màn hình và thông báo phải giúp xử lý, không gắn nhãn quy chụp

Màn hình nên cho phép so cạnh nhau các phát biểu, nhưng không nhất thiết bày toàn bộ hồ sơ y tế lên cùng một trang cho mọi vai trò.

Thông tin ưu tiên gồm:

- Điểm đang hỏi là gì, thuộc ai, thuộc hồ sơ nào.
- Nội dung gốc và phần khác biệt, không chỉ tô đỏ một giá trị.
- Mốc thời gian sự kiện và mốc xác nhận.
- Nguồn đang được phép dùng, nguồn bị thay thế hoặc chưa xác minh.
- Hành động tiếp theo, người chịu trách nhiệm và điều kiện đủ.
- Kết quả đã có và phần còn mở.

Nhãn “Không khớp ngày khám”, “Chưa xác minh cùng người”, “Chờ người khai xác nhận bản sửa” giúp hành động rõ hơn “Khách hàng rủi ro” hoặc “Nghi gian lận”. Nếu cần công việc điều tra theo quy trình riêng, nó cần phạm vi, thẩm quyền và căn cứ riêng, không được tự phát sinh chỉ từ một lỗi OCR.

Không đưa thông tin sức khỏe nhạy cảm vào tiêu đề thông báo rộng rãi, bản xuất công khai hoặc nhật ký kỹ thuật không cần thiết. Bản xuất phục vụ một nhóm phải kiểm tra cả dữ liệu ẩn, bình luận, tài liệu liên kết và tệp đính kèm, không chỉ các cột đang nhìn thấy.

## 13. Sau phát hành: không dùng kết quả đối chiếu mới để tự sửa quá khứ

### 13.1 Hai dòng thời gian khác nhau

Nếu bất nhất được phát hiện sau khi hợp đồng đã phát hành, lưu đồng thời:

- Nội dung và phiên bản thực sự được dùng khi quyết định/phát hành.
- Thông tin mới nhận, nguồn và ngày nhận.
- Quan hệ giữa thông tin mới với sự kiện đã có trước đây hay sự kiện mới.
- Quyết định xử lý mới được người có quyền đưa ra và phạm vi hiệu lực của quyết định đó.

Không ghi đè bản khai trong bộ phát hành, rồi để người giải quyết quyền lợi tưởng rằng phiên bản mới đã tồn tại lúc giao kết. Không tự hủy, sửa điều khoản hoặc từ chối chi trả chỉ bằng thao tác đóng một điểm mâu thuẫn.

Bài giới thiệu thẩm định của AIA là nguồn tham khảo để thấy dữ liệu khách hàng, giấy tờ và kết quả đánh giá cần được phân biệt. Bài này không được dùng để suy ra một dấu hiệu sức khỏe cụ thể chắc chắn dẫn tới loại trừ hoặc từ chối. [Nguồn AIA](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html).

### 13.2 Ví dụ độc lập về phiên bản quyền lợi và hạn mức

Tình huống này độc lập với APP-CF911, chỉ minh họa ranh giới giữa xử lý dữ kiện và tính quyền lợi. Sản phẩm sức khỏe giả lập **H-CLAIM** có quy tắc đã được cho:

- Phiên bản V1 có hiệu lực đến hết 30/06; hạn mức năm là 120 triệu đồng, khấu trừ 2 triệu mỗi yêu cầu độc lập.
- V2 có hiệu lực từ 01/07; hạn mức tăng lên 180 triệu, không hồi tố sự kiện trước 01/07.
- Yêu cầu CL-A có sự kiện ngày 28/06, nhận ngày 05/07; chi phí đủ điều kiện đã được xác định độc lập là 42 triệu.
- Hạn mức dùng chung V1 trước CL-A còn 60 triệu; cách tính giả lập là trừ khấu trừ trước rồi giới hạn bởi số dư năm.
- Một lần gửi bổ sung CL-A/S1 chỉ thêm chứng từ cho CL-A, không tạo yêu cầu độc lập mới. Không có mâu thuẫn chưa xử lý nào làm thay đổi các dữ kiện tính toán được cho.

Khi đó:

- Dùng V1 theo ngày sự kiện 28/06, không dùng V2 vì ngày tiếp nhận nằm trong tháng 07.
- Số tiền theo quy tắc giả lập: nhỏ hơn giữa 42 − 2 = 40 triệu và số dư 60 triệu, bằng **40 triệu**.
- Nếu đã chi trả 40 triệu thì số dư theo sổ giả lập còn **20 triệu**, không trừ thêm khi nhận CL-A/S1.
- Nếu 40 triệu mới được giữ chỗ mà chưa chi trả, phải thể hiện đúng trạng thái giữ chỗ, không gọi đó là khoản đã trả; việc giải phóng/thay đổi giữ chỗ có quy trình riêng.

Bản giải thích mâu thuẫn mới có thể là đầu vào xem xét, nhưng không tự tạo quyền dùng V2, khấu trừ hai lần hoặc trả hai lần cho cùng CL-A. Nếu một bằng chứng mới thực sự ảnh hưởng điều kiện đủ, chuyển người có thẩm quyền đánh giá, không giữ nguyên phép tính như thể không có thay đổi và cũng không tự động phủ nhận toàn bộ quyền lợi.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Trùng tên là cùng người | Gắn bệnh sử của người khác | Có cổng liên kết chủ thể và trạng thái chưa xác minh |
| Kết quả khám luôn thắng lời khai | Bỏ qua câu hỏi và thời điểm | So phát biểu theo phạm vi, không xếp nguồn tuyệt đối |
| Khám là mắc bệnh | Tạo kết luận chuyên môn không có căn cứ | Giữ đúng loại sự kiện; chuyển người có quyền đánh giá |
| Dùng câu hỏi mẫu mới để xét bản khai cũ | Tạo mâu thuẫn giả | Lưu nội dung và phiên bản câu hỏi đã xác nhận |
| Ngày nhận tệp là ngày xảy ra sự kiện | Xét sai khoảng lịch sử | Tách thời gian sự kiện, phát hành, khai và tiếp nhận |
| Sửa OCR bằng cách sửa tài liệu gốc | Mất bằng chứng nguyên thủy | Tạo bản trích sửa có quan hệ nguồn |
| Có bản sửa là tự động hợp lệ | Dùng bản nháp hoặc nguồn chưa xác minh | Kiểm tra người xác nhận, bản thay thế và phạm vi sửa |
| Đủ tệp là đủ thông tin | Đóng yêu cầu khi câu hỏi chưa được trả lời | Nghiệm thu theo từng mục cần làm rõ |
| Không phản hồi là thừa nhận sai | Quy chụp ngoài dữ kiện | Lưu trạng thái chưa đủ và chuyển xử lý theo thẩm quyền |
| Xóa cờ chung sau khi sửa một lỗi | Bỏ sót điểm chuyên môn khác | Quản lý từng điểm xử lý và trạng thái tổng có quy tắc |
| Gửi thành công là bên nhận đã đồng ý | Mất công việc ở ranh giới bàn giao | Tách lưu, gửi, tiếp nhận và kết luận |
| Kết quả E4 được dùng cho E5 | Thẩm định trên đầu vào lỗi thời | Kiểm tra ảnh chụp ngay lúc chốt |
| Gửi lặp tạo hai lần khám hoặc hai hồ sơ | Cộng trùng rủi ro, yêu cầu bổ sung lặp | Phân biệt lần gửi, tài liệu và sự kiện |
| Bản khai mới sửa luôn hợp đồng cũ | Làm sai căn cứ xử lý quyền lợi | Giữ bộ phát hành và quy trình quyết định thay đổi riêng |

## 15. Bài thực hành

Các bài sau độc lập, không kế thừa dữ kiện hoặc kết quả của nhau. Không dùng ngưỡng y khoa, suy đoán chẩn đoán hoặc kết luận chủ ý từ dữ liệu đề bài.

### Bài 1 — Có thực sự cùng khoảng thời gian?

**Đầu vào:** Tờ khai D1 của P1 được xác nhận ngày 10/05/2027. Câu Q1 hỏi: “Trong 12 tháng trước ngày ký, đã từng khám ngoại trú chưa?”. P1 trả lời Không. Ba thông tin đã được xác minh đúng P1: E1 ghi khám ngày 15/05/2027; E2 ghi khám ngày 09/05/2027; E3 ghi khám ngày 01/03/2026. Bộ câu hỏi không có quy tắc lấy ngày nhận thay ngày sự kiện.

**Đầu ra:** Lập ba dòng phân loại. Nêu nguồn nào tạo khác biệt trực tiếp với Q1, nguồn nào là sự kiện mới và nguồn nào ngoài khoảng; chỉ ra điều chưa được phép kết luận.

### Bài 2 — Chọn hành động chứ không chọn nguồn “thắng”

**Đầu vào:** Hồ sơ A2 của người được bảo hiểm P2 có tờ khai đã xác nhận D2 ghi chưa từng khám trong khoảng đang hỏi. Một tệp E2 ghi có lần khám trong khoảng nhưng mã định danh khác P2; nguồn chưa xác minh liên kết. Bản trích O2 từ tài liệu gốc G2 ghi “đang điều trị”; G2 thật sự ghi “chờ đối chiếu hồ sơ”. Nhân sự X2 được sửa lỗi trích xuất có căn cứ và phân công xác minh liên kết, không có quyền đánh giá y khoa hoặc chấp thuận bảo hiểm. Chưa có tài liệu khác.

**Đầu ra:** Tạo hai điểm xử lý với hành động, người chịu trách nhiệm theo dữ kiện, nguồn được/không được dùng và trạng thái. Có thể kết luận khách hàng khai sai hoặc hồ sơ được chấp thuận chưa?

### Bài 3 — Bản sửa và gửi lặp

**Đầu vào:** Hồ sơ A3 của P3 có yêu cầu CLAR3 gồm mục I1 làm rõ ngày khám và mục I2 cung cấp phần kết luận của tài liệu do cơ sở phát hành. P3 gửi phản hồi R3, khóa gửi K3, kèm tờ khai sửa D3/v2 đã được P3 xác nhận, giải đáp I1. Cũng khóa K3 được truyền lại do lỗi mạng, nội dung và tệp không đổi. Phần kết luận cần cho I2 chưa có. D3/v1 vẫn là bản khai ban đầu. Quy trình giả lập yêu cầu cơ sở phát hành cung cấp/làm rõ tài liệu thuộc I2; người khai không được sửa tài liệu ấy.

**Đầu ra:** Mô tả sổ mục I1/I2, quan hệ D3/v1–v2, xử lý lần gửi lặp và yêu cầu còn lại. Nêu tối thiểu hai điều không được tự tạo ra.

### Bài 4 — Quyền lợi và một lần bổ sung, không phải hai yêu cầu

**Đầu vào:** Sản phẩm giả lập B4 dùng phiên bản theo ngày sự kiện. V1 hiệu lực đến hết 30/09 có khấu trừ 3 triệu/yêu cầu độc lập; V2 từ 01/10 có khấu trừ 1 triệu, không hồi tố. C4 có sự kiện ngày 29/09, nhận ngày 04/10. Chi phí đủ điều kiện đã chốt là 38 triệu. Số dư hạn mức chung V1 trước C4 là 50 triệu. Quy tắc tính là trừ khấu trừ rồi lấy không quá số dư. Bản bổ sung C4/S1 chỉ trả lời mục còn thiếu của chính C4; không thay chi phí đủ điều kiện, không có yêu cầu cạnh tranh khác và giả sử các điều kiện chi trả khác đã được người có quyền xác nhận.

**Đầu ra:** Chọn phiên bản, tính tiền và số dư sau khi trả. Nếu trước khi trả khoản tiền đó được giữ chỗ, ghi trạng thái nào? Giải thích vì sao C4/S1 không chịu một lần khấu trừ hoặc tạo một khoản chi trả riêng.

### Bài 5 — Thiết kế kết quả chốt có phạm vi và chịu được thay đổi

**Đầu vào:** Hồ sơ A5/v3 của P5 có bộ bằng chứng E7 gồm tờ khai D5/v2 đã được P5 xác nhận, báo cáo M5/v1, bản trích O5/v2 và kết quả C51/C52. C51 về lần khám cũ đã được làm rõ bằng D5/v2 và nguồn đúng người; C52 về OCR đã sửa theo M5/v1. Chuyên viên hành chính X5 chỉ được chốt phần đối chiếu; nhiệm vụ y khoa MED5 vẫn mở do nhóm U5 nhận. Quy tắc R5 cho phép chuyển U5 với MED5 mở, nhưng cấm phát hành khi MED5 chưa có kết luận và các điều kiện phát hành khác chưa được kiểm tra. Ở tình trạng hiện tại, E7 chưa được chuyển và chưa có biên nhận phía nhận.

Xét **năm biến thể độc lập**, không cộng dồn:

- A: E7 không đổi, quyền X5 còn hiệu lực, lưu và gửi thành công; U5 xác nhận tiếp nhận đúng E7 bằng ACK5.
- B: Trong lúc X5 kiểm tra E7, M5/v2 hợp lệ đến, thay phần liên quan C51; bộ cần xét chuyển thành E8 trước lúc chốt.
- C: E7 không đổi nhưng ghi bản bàn giao thất bại; chưa có sự kiện gửi hoặc biên nhận.
- D: E7 không đổi nhưng quyền chốt của X5 bị thu hồi trước lúc bấm hoàn tất; chưa có người thay thế được giao.
- E: E7 không đổi, quyền X5 còn hiệu lực; bản bàn giao đã lưu và được gửi, nhưng phía gửi chưa nhận phản hồi từ U5 do gián đoạn kênh. Chưa biết U5 đã tiếp nhận hay chưa; được phép đối soát cùng định danh bản gửi và thử lại nội dung không đổi, không được tạo thêm nhiệm vụ MED5 chỉ từ việc thiếu phản hồi.

**Đầu ra:** Thiết kế một bảng năm dòng nêu kết quả được công bố, điều kiện chuyển tiếp và phần không được suy ra. Điền bản bàn giao cho biến thể A từ dữ kiện có thật trong đề; không tự bịa quyết định y khoa. Viết bốn tiêu chí Given–When–Then bao phủ thay đổi phiên bản, thất bại ghi, phân quyền và phản hồi tiếp nhận chưa xác định.

## 16. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1 — Đối chiếu thời gian và phạm vi</summary>

- E1 ngày 15/05 xảy ra sau ngày ký 10/05: thông tin mới, không tự bác bỏ lời khai về 12 tháng trước khi ký. Cần xem quy trình cập nhật trước quyết định theo phạm vi sản phẩm, nhưng đề chưa cho kết quả đó.
- E2 ngày 09/05 nằm trong khoảng 12 tháng trước 10/05/2027: khác biệt trực tiếp cần P1 làm rõ với câu trả lời Không.
- E3 ngày 01/03/2026 nằm ngoài khoảng đang hỏi: không phải bằng chứng bác bỏ Q1 trong khoảng này. Không được suy từ đó rằng mọi câu hỏi khác đều không liên quan E3.
- Chưa có căn cứ kết luận cố ý, chẩn đoán bệnh, điều kiện nhận bảo hiểm hoặc hậu quả pháp lý.

</details>

<details>
<summary>Bài 2 — Phân giải hai điểm độc lập</summary>

| Điểm | Xử lý | Kết quả được ghi |
|---|---|---|
| Liên kết E2 với P2 | X2 phân công xác minh theo quyền; chưa dùng E2 như bệnh sử P2 | Chờ xác minh chủ thể/nguồn; chưa đủ để kết luận D2 sai |
| O2 khác G2 | X2 đối chiếu G2, tạo bản trích mới đúng nội dung, giữ lịch sử | Lỗi trích xuất được xử lý trong phạm vi quyền; G2 không bị sửa |

Không chọn E2 thắng D2 khi còn khác định danh. Cũng không coi sửa O2 là hoàn thành đánh giá y khoa. Chưa có quyết định chấp thuận bảo hiểm hoặc đủ căn cứ gắn nhãn cố ý khai sai. Nếu chưa xác định người chuyên môn cụ thể, ghi nhiệm vụ phải được tuyến có quyền tiếp nhận, không tự gán cho X2.

</details>

<details>
<summary>Bài 3 — Trạng thái từng mục và lần gửi</summary>

- I1: đã nhận D3/v2, có xác nhận của P3 và nội dung trả lời phần ngày khám. Đây là căn cứ để người có quyền kiểm tra mức đáp ứng; đề chưa cho kết quả kiểm tra nội bộ, nên không tự ghi I1 đã được chuyên viên nghiệm thu. Nếu quy trình có bước nghiệm thu riêng, giữ trạng thái đã phản hồi/chờ kiểm tra đến khi có người chốt và căn cứ thực tế.
- I2: vẫn thiếu phần kết luận do cơ sở phát hành; giữ yêu cầu mở và giao đúng tuyến lấy/làm rõ tài liệu.
- D3/v2 nối D3/v1, ghi phạm vi thay đổi; không xóa v1 và không sửa thời điểm xác nhận của v1.
- K3 lặp không tạo phản hồi có nội dung mới, một lần khám mới hay thêm nghĩa vụ phản hồi. Có thể lưu lần tiếp nhận lặp để truy nguyên, liên kết cùng R3.
- Không tự tạo kết luận của cơ sở khám; không tự đóng toàn bộ CLAR3 chỉ vì D3/v2 đã có; không tự tạo chấp thuận bảo hiểm.

</details>

<details>
<summary>Bài 4 — Tính theo phiên bản sự kiện và quản lý đúng trạng thái</summary>

Sự kiện 29/09 thuộc V1 dù nhận ngày 04/10. Sau khấu trừ: 38 − 3 = 35 triệu. Số tiền theo giả định là nhỏ hơn giữa 35 và 50, bằng **35 triệu**. Sau khi thực sự trả, số dư V1 còn **15 triệu**.

Trước khi trả, nếu giữ chỗ 35 triệu, sổ phải tách **đã giữ 35, chưa trả**, số còn khả dụng cho yêu cầu khác là 15 theo cơ chế giả lập; không ghi là đã chi 35. Không đồng thời cộng cả khoản giữ và khoản đã trả cho cùng nghĩa vụ khi thanh toán chuyển trạng thái thành công.

C4/S1 chỉ là phản hồi bổ sung cho C4. Nó không tạo sự kiện mới, không tạo yêu cầu độc lập và không làm phát sinh lần khấu trừ thứ hai. Không dùng khấu trừ 1 triệu của V2 để được kết quả 37 triệu. Mọi phép tính ở đây dựa trên điều kiện đủ và chi phí đã được cho, không phải kết luận chi trả của một sản phẩm thật.

</details>

<details>
<summary>Bài 5 — Bàn giao, đầu vào lỗi thời, lỗi ghi, quyền chốt và mất phản hồi</summary>

| Biến thể | Kết quả được công bố | Hướng tiếp theo và giới hạn |
|---|---|---|
| A | Phần C51/C52 của E7 hoàn tất đối chiếu; A5/v3 đã chuyển U5, có ACK5 | MED5 còn mở; không công bố đã chấp thuận hay đã phát hành |
| B | Kết quả đang xem E7 không được đại diện cho E8 | Giữ lịch sử E7, xem tác động M5/v2 lên C51 và những phụ thuộc liên quan, chốt lại đúng E8; không tự giả C52 cũng sai |
| C | Chưa ghi được bàn giao, chưa chuyển; không có biên nhận | Khôi phục/thử lại theo quy trình, không tạo thông báo chuyển thành công; cùng nội dung không tạo hai công việc nghiệp vụ độc lập |
| D | X5 không còn quyền chốt; không hoàn tất bằng quyền cũ | Phân công người có quyền, rà đầu vào và chốt lại; không dùng quyền xem như quyền phê duyệt |
| E | Đã ghi và gửi E7, chưa xác định U5 đã tiếp nhận | Đối soát cùng bản gửi/bộ E7; chỉ ghi đã nhận khi có căn cứ khớp; thử lại không tạo MED5 thứ hai và thiếu phản hồi không tự chứng minh gửi thất bại |

Bản bàn giao biến thể A: phạm vi A5/v3, P5, quy tắc R5; bộ E7 gồm D5/v2, M5/v1, O5/v2 và kết quả C51/C52. X5 chốt phần đối chiếu theo quyền còn hiệu lực. U5 nhận với ACK5 khớp E7; MED5 vẫn do U5 xử lý. Cổng chuyển chuyên môn đã qua; cổng phát hành chưa qua. Đề không cho mã tài liệu ký mới, thời điểm chi tiết hay quyết định chuyên môn nên không tự thêm các bằng chứng đó.

Bốn tiêu chí mẫu:

1. Given người xử lý đang chốt E7 và M5/v2 đã làm bộ cần xét thành E8, When hoàn tất chuyển, Then không công bố E8 đã được xử lý từ kết quả E7; mở đánh giá tác động và giữ dấu vết phiên bản.
2. Given bản bàn giao chưa ghi được, When thao tác lưu thất bại, Then trạng thái không chuyển thành đã gửi/đã nhận; thử lại nội dung không đổi không tạo hai bản chuyển nghiệp vụ.
3. Given quyền chốt X5 đã bị thu hồi, When X5 bấm hoàn tất, Then không chấp nhận kết quả chốt theo quyền cũ, dù X5 vẫn có thể còn quyền xem trong phạm vi khác.
4. Given đã ghi và gửi E7 nhưng phản hồi của U5 chưa tới, When đối soát hoặc thử lại bản gửi, Then không tự tạo ACK hay MED5 thứ hai; trạng thái tiếp nhận chỉ thay đổi theo bằng chứng khớp cùng bản gửi và bộ E7.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao “đã khám” và “đã được chẩn đoán bệnh” không phải hai nhãn có thể thay thế nhau?
2. Tại sao một bản kết quả mới hơn chưa chắc thay thế được toàn bộ tài liệu cũ?
3. Phải biết những mốc thời gian nào trước khi kết luận lời khai khác hồ sơ khám?
4. Sửa OCR xong có thể đóng một mâu thuẫn về lịch sử khám chưa?
5. Người thụ hưởng có mặc nhiên được xem hoặc sửa tờ khai sức khỏe không?
6. Dấu hiệu nào phân biệt một lần gửi lặp với một bằng chứng bổ sung có nội dung mới?
7. Khi nào “đã bàn giao” khác “đã chấp thuận bảo hiểm”?
8. Tại sao ngày nhận yêu cầu chi trả không tự quyết định phiên bản quyền lợi được dùng?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. Một lần khám là loại sự kiện; kết luận bệnh là nội dung chuyên môn có căn cứ và thẩm quyền riêng. Không suy một cái chỉ từ cái còn lại.
2. Phải xem nguồn phát hành, xác minh và phạm vi đính chính; có bản chỉ sửa ngày hoặc một trường, không phủ định toàn bộ nội dung khác.
3. Cần ngày sự kiện/khám, ngày trả lời và xác nhận, ngày phát hành/đính chính tài liệu, ngày tiếp nhận; đồng thời biết khoảng thời gian của câu hỏi.
4. Chỉ đóng phần lỗi trích xuất đã có căn cứ. Điểm về lịch sử khám cần bằng chứng, phản hồi và người chốt riêng nếu chưa được giải quyết.
5. Không. Quyền nhận quyền lợi và quyền tiếp cận/xác nhận thông tin sức khỏe là các phạm vi khác nhau, phải được kiểm tra theo quy trình phù hợp.
6. So khóa gửi, nội dung, chủ thể, phiên bản tài liệu và phạm vi thay đổi; tệp có tên giống hoặc mã gửi khác chưa tự chứng minh là sự kiện mới.
7. Khi mới hoàn tất chuyển trách nhiệm hoặc tuyến nhận mới tiếp nhận; quyết định thẩm định vẫn có thể còn mở, chưa kể điều kiện phát hành và hiệu lực.
8. Vì phải dùng căn cứ thời gian và phạm vi hiệu lực của hợp đồng/sản phẩm; trong các ví dụ đã cho, phiên bản được chọn theo ngày sự kiện, không theo ngày nhận.

</details>

## 18. Checklist nghiệm thu đặc tả

- [ ] Đã xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và người trực tiếp khai/gửi.
- [ ] Nguồn đối chiếu được dùng đúng mục đích và quyền tiếp cận.
- [ ] Không dùng trùng tên/ngày sinh làm bằng chứng duy nhất để gắn bệnh sử.
- [ ] Mỗi điểm xử lý chỉ ra hai phát biểu, nội dung gốc và phạm vi so sánh.
- [ ] Câu hỏi và câu trả lời có phiên bản, không bị diễn giải lại theo mẫu mới.
- [ ] Tách thời gian sự kiện, xác nhận, phát hành tài liệu và tiếp nhận.
- [ ] Tài liệu gốc, trích xuất, lời khai và kết luận được giữ riêng.
- [ ] Phân biệt sai hành chính, sai trích xuất, khác phạm vi và vấn đề chuyên môn.
- [ ] Không có quy tắc tự động đánh dấu gian dối hoặc chẩn đoán từ một khác biệt.
- [ ] Yêu cầu làm rõ có đúng người nhận, mục cần trả lời và phần đã nhận.
- [ ] Bản sửa xác định rõ người xác nhận, quan hệ thay thế và phạm vi sửa.
- [ ] Lần gửi lặp không tạo thêm sự kiện hoặc công việc nghiệp vụ không cần thiết.
- [ ] Trạng thái từng điểm, bằng chứng và hồ sơ không bị gộp vào một cờ hoàn tất.
- [ ] Chốt kết quả kiểm tra lại bộ đầu vào, quyền và thay đổi đồng thời.
- [ ] Bàn giao phân biệt lưu, gửi, tiếp nhận và kết luận tuyến đích.
- [ ] Kết quả có thể hiện phần còn mở, người nhận trách nhiệm và cổng chưa được đi qua.
- [ ] Thông báo/bản xuất không làm lộ dữ liệu sức khỏe vượt phạm vi được phép.
- [ ] Thông tin sau phát hành không ghi đè bộ căn cứ cũ hoặc tự sửa quyền lợi tại ngày sự kiện.

## 19. Tài liệu tham khảo và giới hạn sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 — Luật Kinh doanh bảo hiểm, nguồn Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 20–22 khi xác định trách nhiệm thông tin, bảo mật và điều kiện xem xét hậu quả pháp lý. Cần đối chiếu văn bản có hiệu lực và hoàn cảnh thực tế khi áp dụng; bảng trạng thái của bài không được trích từ luật.
2. [AIA Việt Nam — Thẩm định bảo hiểm là gì, các thông tin và kết quả thẩm định](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html). Dùng làm nguồn tổng quan về đầu vào đánh giá và sự tồn tại của các kết quả thẩm định, không dùng để suy ngưỡng y khoa hay quy tắc nhận bảo hiểm cho mọi sản phẩm. Trong bài học này, đánh giá trước phát hành và giải quyết quyền lợi sau sự kiện được tách thành hai quá trình.
3. [Prudential Việt Nam — NBA05, Phiếu yêu cầu điều chỉnh hồ sơ/hợp đồng bảo hiểm nhân thọ, V3.2026](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/pyc-dieu-chinh.pdf). Chỉ quan sát cấu trúc chủ thể, hồ sơ, phần thay đổi và xác nhận; không sử dụng như biểu mẫu sửa khai báo sức khỏe. Các mã, bằng chứng, quy tắc và phép tính trong bài là thiết kế học tập độc lập.
