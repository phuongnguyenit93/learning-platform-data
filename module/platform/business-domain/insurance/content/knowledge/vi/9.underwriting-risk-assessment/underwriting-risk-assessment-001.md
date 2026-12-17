# Phân luồng hồ sơ theo rủi ro và thẩm quyền thẩm định

> Phân luồng đúng không phải là tìm người đang rảnh, mà là đưa đúng phiên bản hồ sơ đến người có đủ chuyên môn và quyền quyết định. Một hồ sơ được chuyển lên cấp cao hơn chưa đồng nghĩa với rủi ro bị từ chối; một hồ sơ vào luồng nhanh cũng chưa mặc nhiên được chấp thuận bảo hiểm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách việc kiểm tra đầu vào, phân loại nhu cầu thẩm định, xác định thẩm quyền và phân công người xử lý.
- Xác định đúng chủ thể, đối tượng, quyền lợi và tổng mức dùng để xét thẩm quyền.
- Chuyển các quy định phân luồng thành bảng quyết định có thứ tự ưu tiên, phạm vi và phiên bản rõ ràng.
- Thiết kế hồ sơ cần nhiều ý kiến chuyên môn mà vẫn có một đầu mối chịu trách nhiệm tổng hợp.
- Kiểm soát bổ sung, hồ sơ trùng, thay đổi thẩm quyền và kết quả trả về muộn.
- Viết tiêu chí nghiệm thu chứng minh hệ thống không dùng kết quả phân luồng thay cho quyết định nhận bảo hiểm hoặc quyền lợi hợp đồng.

## 1. Phạm vi và cách đọc ví dụ

Bài học xét **hồ sơ yêu cầu tham gia bảo hiểm trước khi phát hành**, cùng yêu cầu thẩm định lại khi người mua đề nghị thay đổi quyền lợi. Trọng tâm là BA bảo hiểm: hồ sơ cần đánh giá gì, ai được nhận xét, ai được kết luận, dựa trên bản dữ liệu nào và bàn giao ra sao.

Không xây dựng mô hình chẩn đoán y khoa, không hướng dẫn định phí và không tự quyết định tiêu chuẩn nhận bảo hiểm. Các mức tiền, mã nhóm nghề, tuyến, tên người, mốc thời gian, quyền hạn và thời gian xử lý trong bài đều là **giả lập phục vụ học tập**. Chúng không phải tiêu chuẩn của doanh nghiệp có thật, ngưỡng pháp luật hay lời khuyên lựa chọn sản phẩm.

Một tài liệu giới thiệu của AIA nêu sức khỏe, tài chính và nghề nghiệp là các nhóm thông tin được xem xét trong thẩm định nhân thọ. Điều này giúp nhận diện chiều dữ liệu cần hỏi, không cung cấp bảng thẩm quyền để áp dụng cho mọi doanh nghiệp. [Nguồn AIA về thẩm định](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html).

Khi triển khai thật, BA phải lấy chính sách đã được doanh nghiệp phê duyệt cho sản phẩm, kênh, thị trường và thời kỳ áp dụng. Không suy ngưỡng từ một bài giới thiệu công khai hoặc sao chép chính sách của sản phẩm khác.

## 2. Bốn quyết định không được gộp thành một

| Quyết định | Câu hỏi cần trả lời | Đầu ra điển hình | Không có nghĩa là |
|---|---|---|---|
| Kiểm tra điều kiện đầu vào | Đã nhận đủ thông tin để thực hiện bước đang xét chưa? | Chờ bổ sung; đủ để phân luồng; đủ để thẩm định | Đủ thông tin thì chắc chắn nhận bảo hiểm |
| Phân luồng nghiệp vụ | Cần những loại đánh giá nào? | Tổng quát; y khoa; tài chính; nghề nghiệp; tài sản | Nhãn tuyến là kết quả thẩm định |
| Xác định thẩm quyền | Cấp hoặc người nào được ký kết luận trong phạm vi này? | Cấp A1, A2 hoặc cấp ngoại lệ theo chính sách | Cấp cao được bỏ qua mọi điều kiện |
| Phân công thực hiện | Ai trong tập người đủ điều kiện sẽ nhận việc? | Người nhận, người dự phòng, hàng đợi, hạn xử lý | Người được nhận việc đã được phép duyệt |

Sau bốn quyết định đó còn có **kết luận thẩm định**, chẳng hạn đề nghị chấp thuận theo điều kiện cụ thể, yêu cầu thêm thông tin, hoặc một kết quả khác theo sản phẩm. Việc thông báo, ghi nhận lựa chọn của bên mua và phát hành cũng có cổng kiểm soát riêng.

Ví dụ: hồ sơ vào hàng đợi A2 do vượt ngưỡng thẩm quyền A1. Người A2 có thể vẫn cần đợi ý kiến chuyên môn. Trên màn hình khách hàng, nội dung đúng là “đang thẩm định” hoặc “cần bổ sung thông tin” theo tình trạng thực tế, không phải “đã được bảo hiểm”.

### 2.1 Thiếu dữ kiện không phải rủi ro thấp

Nếu trường “đã từng điều trị” chưa có câu trả lời, hệ thống phải giữ trạng thái chưa xác định. Không chuyển giá trị rỗng thành “không”, rồi đưa hồ sơ vào luồng nhanh vì không thấy dấu hiệu cần xem xét.

Tương tự, tài liệu đã tải lên không đồng nghĩa với tài liệu đã đọc được, đúng người và được chấp nhận cho yêu cầu đang xét. BA cần phân biệt **đã nhận**, **đã kiểm tra** và **đã đáp ứng yêu cầu**.

### 2.2 Hàng đợi ưu tiên không làm tăng quyền hạn

Một hồ sơ khách hàng cần gấp có thể được ưu tiên về thời gian. Nó vẫn phải đi qua các chuyên môn và cấp kết luận đã xác định. Quy tắc ưu tiên không được âm thầm đổi tuyến A2 thành A1 hoặc bỏ yêu cầu xác minh.

## 3. Đúng chủ thể trước khi đọc dấu hiệu rủi ro

Luật Kinh doanh bảo hiểm phân biệt bên mua, người được bảo hiểm và người thụ hưởng. Với bài toán phân luồng, hãy giữ riêng người giao kết/đóng phí, đối tượng có lợi ích được bảo vệ và người được chỉ định nhận tiền theo thỏa thuận. Không dùng một trường “khách hàng” thay thế cả ba vai trò. [Điều 4, văn bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

| Thông tin đầu vào | Gắn với ai hoặc cái gì? | Hệ quả khi phân luồng |
|---|---|---|
| Sức khỏe, nghề nghiệp trong bảo hiểm con người | Người được bảo hiểm tương ứng | Không dùng hồ sơ sức khỏe của bên mua thay cho người được bảo hiểm |
| Khả năng đóng phí và tài liệu tài chính | Chủ thể theo quy định sản phẩm và yêu cầu thẩm định | Phải ghi nguồn tiền/tư cách liên quan, không tự coi người nhận tiền là người đóng phí |
| Quyền lợi được đề nghị, bảo hiểm hiện hữu | Đúng người hoặc đối tượng và đúng phạm vi cộng gộp | Không cộng quyền lợi của vợ/chồng chỉ vì chung bên mua |
| Địa điểm, công năng, giá trị và phòng ngừa | Tài sản, địa điểm rủi ro, quyền lợi liên quan | Không dùng địa chỉ liên hệ thay địa điểm cần khảo sát |
| Người ký tờ khai, người nộp hộ, đại diện | Từng hành vi và phạm vi đại diện | Nộp hộ không mặc nhiên có quyền xác nhận thay |
| Chỉ định người thụ hưởng | Quan hệ chỉ định trong hồ sơ/hợp đồng liên quan | Không trở thành đầu vào đánh giá sức khỏe của người được bảo hiểm |

**Ví dụ:** chị Thu là bên mua, anh Nam là người được bảo hiểm, chị Mai là người thụ hưởng. Khai báo nghề của anh Nam có thể tạo nhu cầu thẩm định nghề nghiệp; thu nhập của chị Mai không tự thay thế bằng chứng tài chính mà chính sách yêu cầu đối với chị Thu hoặc anh Nam.

Nếu chưa xác định chắc hai hồ sơ có cùng người được bảo hiểm hay không, có thể tạo nhiệm vụ làm rõ danh tính. Không được gộp ngay để tính tổng mức, cũng không xóa một hồ sơ vì tên và ngày sinh giống nhau.

## 4. Hợp đồng quy tắc đầu vào của bộ phân luồng

Một lần phân luồng phải có thể được tái hiện. “Hệ thống thấy rủi ro cao” không đủ để giải thích cho thẩm định viên, vận hành hoặc người kiểm tra.

| Nhóm dữ liệu | Nội dung tối thiểu | Điểm BA cần chốt |
|---|---|---|
| Yêu cầu bảo hiểm | Mã hồ sơ, phiên bản, loại yêu cầu, thời điểm gửi | Hồ sơ mới, khôi phục hay tăng quyền lợi có dùng cùng chính sách không? |
| Sản phẩm | Mã, phiên bản, quyền lợi, tiền tệ, thị trường | Bộ quy tắc có thật sự áp dụng cho phiên bản này không? |
| Chủ thể và đối tượng | Mã bên mua, người được bảo hiểm, đối tượng được xét | Mức độ tin cậy của việc nối danh tính và quan hệ vai trò |
| Dữ kiện phân luồng | Câu trả lời, nhóm nghề đã xác minh, mức đề nghị, tài liệu | Trường nào bắt buộc; trường nào được để chưa xác định? |
| Căn cứ tổng mức | Hợp đồng và yêu cầu khác nằm trong phạm vi cộng | Trạng thái nào được tính, loại trùng nào bị loại, ảnh chụp tại lúc nào? |
| Chính sách nghiệp vụ | Phiên bản quy tắc, cách chọn ngày áp dụng | Quy định chuyển tiếp khi chính sách thay đổi |
| Ma trận thẩm quyền | Phạm vi sản phẩm, mức tiền, chuyên môn, thời hạn | Điều kiện người nhận và điều kiện người ký có khác nhau không? |
| Kết quả | Tuyến chính, nhiệm vụ con, cấp kết luận, lý do | Cổng còn chặn, người chịu trách nhiệm, phiên bản kết quả |

Mỗi dữ kiện quan trọng cần có nguồn, thời điểm nhận, trạng thái xác minh và phiên bản. Bản trích xuất từ tài liệu có thể hỗ trợ kiểm tra nhưng không tự biến thành dữ kiện đã được người có trách nhiệm xác nhận.

Ví dụ lý do phân luồng có ích:

- `AGG-02`: tổng mức xét thẩm quyền 2,3 tỷ VND vượt ngưỡng A1 của chính sách `ROUTE-TL01/v3`.
- `MED-01`: câu trả lời đã xác nhận thuộc nhóm cần ý kiến chuyên môn theo cấu hình của sản phẩm.
- `DOC-FIN-01`: tài liệu tài chính được yêu cầu chưa hoàn tất kiểm tra.

Không nên chỉ lưu `score=73`. Nếu có điểm hỗ trợ, phải lưu được ý nghĩa, đầu vào, phiên bản và vai trò của nó; không để một điểm không giải thích được tự thay kết luận chuyên môn.

## 5. Tính tổng mức để xét thẩm quyền mà không cộng sai

Đối với một số sản phẩm, cấp thẩm quyền phụ thuộc tổng mức liên quan đến cùng người hoặc đối tượng. **Tổng mức xét thẩm quyền không phải hạn mức chi trả còn lại**, không phải mức giữ lại tái bảo hiểm và cũng không phải phí bảo hiểm.

BA phải hỏi đủ năm điểm trước khi viết phép cộng:

1. Đơn vị cộng là người, tài sản, địa điểm hay nhóm có quan hệ được chính sách xác định?
2. Chỉ cộng quyền lợi nào, cùng sự kiện hay cùng cơ sở trách nhiệm nào?
3. Tính hợp đồng hiệu lực, yêu cầu chờ xử lý và phần tăng thêm ra sao?
4. Quy đổi tiền tệ, thời điểm tỷ giá và quy tắc làm tròn thế nào nếu có?
5. Loại bản sao, yêu cầu thay thế, yêu cầu hủy và phiên bản cũ bằng bằng chứng nào?

### 5.1 Ví dụ tổng mức giả lập

Sản phẩm tử kỳ giả lập `TL01` quy định xét tổng số tiền bảo hiểm tử vong cho cùng người tại doanh nghiệp, bằng VND, gồm hợp đồng đang hiệu lực, các ý định tham gia độc lập đang chờ và hồ sơ hiện tại. Quyền lợi chi trả theo ngày nằm viện không nằm trong phép cộng này.

| Bản ghi liên quan đến anh Nam | Mức tiền | Cách xử lý trong ví dụ |
|---|---:|---|
| Hợp đồng `POL-11`, đang hiệu lực | 600 triệu | Tính 600 triệu |
| Hồ sơ `APP-12`, ý định độc lập đang thẩm định | 500 triệu | Tính 500 triệu |
| Hồ sơ hiện tại `APP-901/v1` | 1.200 triệu | Tính một lần 1.200 triệu |
| Lần gửi lại `SUB-901-B` của chính `APP-901/v1` | 1.200 triệu | Không cộng thêm; có liên kết đã xác minh là gửi lại |
| Quyền lợi viện phí của anh Nam | 300.000 đồng/ngày | Không cộng vào số tiền tử vong |
| Hợp đồng bảo vệ chị Thu | 800 triệu | Không cộng vào tổng của anh Nam |

Tổng đúng là **600 + 500 + 1.200 = 2.300 triệu VND**, tức 2,3 tỷ VND. Con số 3,5 tỷ do đếm thêm lần gửi lại là sai. Việc loại bản sao chỉ được thực hiện khi liên kết trùng đã được xác định; “cùng số tiền” không đủ chứng minh là cùng ý định.

### 5.2 Yêu cầu thay thế và tăng quyền lợi

Nếu `APP-901/v2` thay thế `v1`, hai phiên bản không trở thành hai đề nghị độc lập để cộng hai lần. Nếu `v2` đổi số tiền từ 1,2 lên 1,6 tỷ thì tổng được tính lại theo chính sách, không đơn giản cộng thêm cả `v1` và `v2`.

Với yêu cầu tăng quyền lợi hợp đồng, cần biết chính sách xét **tổng sau tăng** hay chỉ **phần tăng** cho từng kiểm tra. Ví dụ tổng sau tăng dùng để xét cấp ký có thể khác số tiền tăng dùng để tính phần phí bổ sung. Không dùng một trường tiền cho tất cả quyết định.

Nếu trạng thái của hồ sơ khác thay đổi trong lúc thẩm định, phải xác định việc đó có ảnh hưởng tổng mức không. Lưu cả danh sách thành phần và ảnh chụp tổng, không chỉ lưu kết quả cộng cuối cùng.

## 6. Xây dựng bảng phân luồng có thứ tự và có cổng chặn

Bộ quy tắc tốt trả lời được hai câu khác nhau:

- Có thể xác định **tuyến xử lý sơ bộ** chưa?
- Có đủ điều kiện để **ban hành kết luận cuối** chưa?

Hồ sơ có thể được giao đầu mối A2 trong khi còn chờ tài liệu. Cách này tránh hồ sơ vô chủ, nhưng không được biến “đã phân công” thành “đủ để kết luận”.

### 6.1 Bộ quy tắc `ROUTE-TL01/v3` dùng trong bài

Các quy tắc sau hoàn toàn giả lập. Phạm vi chỉ là sản phẩm `TL01`, số tiền bằng VND và nhóm hồ sơ mới nêu trong ví dụ; tuổi hay nhóm nghề không được suy rộng sang sản phẩm thật.

| Ưu tiên | Điều kiện | Tuyến/cấp cần có | Cổng hoặc nhiệm vụ bổ sung |
|---|---|---|---|
| 1 | Không chọn được một bộ quy tắc áp dụng duy nhất | Hàng đợi kiểm soát cấu hình, có đầu mối vận hành | Chưa cho kết luận; phải giải quyết thiếu/chồng phạm vi quy tắc |
| 2 | Chưa xác định được người được bảo hiểm hoặc phiên bản hồ sơ đã gửi | Tiếp nhận/làm rõ đầu vào | Chưa tính tổng chính thức; không tự gán không có dấu hiệu rủi ro |
| 3 | Có bằng chứng gửi lại hoặc nhiều phiên bản cùng ý định | Kiểm tra liên kết hồ sơ | Loại đếm trùng khi có căn cứ; giữ lịch sử |
| 4 | Có cờ y khoa theo chính sách | Thêm nhiệm vụ chuyên môn y khoa | Phải có ý kiến phù hợp phiên bản trước khi kết luận |
| 5 | Nhóm nghề đã xác minh là O3 | Cấp kết luận tối thiểu A2 và nhiệm vụ nghề nghiệp | Không được hạ cấp chỉ vì số tiền thấp |
| 6 | Tổng mức lớn hơn 2 tỷ, không vượt 5 tỷ | Cấp kết luận tối thiểu A2 | Thêm kiểm tra tài chính được chính sách yêu cầu |
| 7 | Tổng mức lớn hơn 5 tỷ hoặc có ngoại lệ ngoài A2 | Cấp A3/kiểm soát ngoại lệ | Không có người đủ quyền thì chờ, không tự chia nhỏ đề nghị |
| 8 | Tổng mức không vượt 2 tỷ, không có yêu cầu cấp cao hơn | Có thể xét A1 | Chỉ mở cổng kết luận khi đủ đầu vào và các kiểm tra bắt buộc |

Những hàng 4–7 không loại trừ nhau. Một hồ sơ có thể đồng thời cần ý kiến y khoa, kiểm tra nghề nghiệp và cấp A2. Hệ thống phải thu thập đầy đủ điều kiện, không dừng ở hàng đầu tiên rồi bỏ mất yêu cầu chuyên môn khác.

“Ưu tiên” trong bảng thể hiện thứ tự xử lý cổng và đánh giá, không có nghĩa dùng cơ chế chọn một dòng duy nhất cho toàn bộ hồ sơ. BA cần ghi rõ cách kết hợp quy tắc: cổng chặn, tập nhiệm vụ và cấp tối thiểu được tính thành các đầu ra riêng.

### 6.2 Cách xác định cấp cuối

Trong cấu hình giả lập, A1, A2, A3 có thứ bậc cho **cấp kết luận tổng hợp của TL01**. Hệ thống lấy cấp tối thiểu đáp ứng tất cả điều kiện còn hiệu lực. Với chuyên môn y khoa, tài chính hoặc khảo sát tài sản, không được coi các chứng nhận đó là một con số để xếp chung rồi lấy giá trị lớn nhất.

Ví dụ: A2 về tài chính không mặc nhiên có chuyên môn y khoa. Nếu không có một người vừa đủ phạm vi kết luận vừa đáp ứng các yêu cầu chuyên môn, thiết kế phải cho phép nhiều ý kiến đầu vào và một đầu mối tổng hợp được ủy quyền.

### 6.3 Biên bằng và điều kiện chưa biết

- Đúng 2 tỷ: điều kiện “không vượt 2 tỷ” có thể thỏa A1 nếu không còn điều kiện nâng cấp khác.
- 2 tỷ cộng 1 đồng: đã vượt ngưỡng trong cấu hình giả lập; không làm tròn xuống để giữ A1.
- Chưa biết tổng mức do chưa xác minh liên kết danh tính: chưa đủ căn cứ xác nhận nằm dưới ngưỡng.
- Không có giá trị nhóm nghề: không tự coi là O1; cần làm rõ theo trường bắt buộc của sản phẩm.

## 7. Thẩm quyền là một phạm vi, không chỉ là chức danh

Một người là trưởng nhóm chưa chắc được ký mọi sản phẩm hoặc mọi loại ngoại lệ. Ma trận thẩm quyền nên được kiểm tra ở **thời điểm nhận việc** và kiểm tra lại ở **thời điểm ký kết luận**.

| Chiều thẩm quyền | Ví dụ cần lưu | Lỗi nếu bỏ qua |
|---|---|---|
| Sản phẩm, quyền lợi, thị trường | TL01, quyền lợi tử vong, thị trường nội địa | Người có quyền ở sản phẩm khác ký nhầm |
| Loại nghiệp vụ | Hồ sơ mới, tăng quyền lợi, khôi phục | Dùng quyền xét tăng thêm để chấp thuận hồ sơ mới |
| Mức tiền và cơ sở tính | Tổng mức xét thẩm quyền, VND, ngưỡng cụ thể | So ngưỡng VND với phí hoặc ngoại tệ chưa quy đổi |
| Điều kiện/ngoại lệ | Có được kết luận trường hợp O3 hay điều kiện đặc biệt không? | Hạn mức đủ nhưng phạm vi ngoại lệ không đủ |
| Chuyên môn | Y khoa, nghề nghiệp, tài chính theo nhiệm vụ | Coi mọi ý kiến chuyên môn là thay thế nhau |
| Thời gian hiệu lực | Có hiệu lực từ/đến; bị đình chỉ hay thu hồi | Người đã hết quyền tiếp tục ký việc cũ |
| Ủy quyền, thay thế | Người ủy quyền, phạm vi, thời hạn, điều kiện | Vắng mặt trở thành lý do tự mở rộng quyền |
| Kiểm soát xung đột | Quy tắc người lập/người duyệt của doanh nghiệp | Một người tự duyệt ngoại lệ do chính mình đề xuất |

Trong bài tập, chính sách giả lập yêu cầu tách người đề xuất ngoại lệ và người phê duyệt ngoại lệ. Đây là thiết kế kiểm soát của tình huống, không khẳng định một mô hình tổ chức bắt buộc cho mọi doanh nghiệp.

Nếu A1 nhận một hồ sơ rồi tài liệu mới làm tổng mức vượt quyền, hệ thống cần chuyển cấp có dấu vết. Không để A1 ký với lý do “đã nhận từ đầu”, cũng không xóa mọi công việc A1 đã thực hiện. Các nhận xét cũ có thể được giữ làm thông tin tham khảo, kèm phạm vi và phiên bản.

## 8. Phân công một đầu mối và nhiều nhiệm vụ chuyên môn

### 8.1 Ba vai trò vận hành nên thể hiện riêng

1. **Đầu mối hồ sơ:** theo dõi tình trạng chung, điều phối bổ sung và bảo đảm không bỏ nhiệm vụ.
2. **Người cho ý kiến chuyên môn:** xem phần dữ liệu được phép, trả kết quả trong phạm vi được giao.
3. **Người ký kết luận tổng hợp:** có thẩm quyền thích hợp, chịu trách nhiệm kết luận trên đúng bộ dữ kiện.

Một người có thể đảm nhiệm nhiều vai trò nếu chính sách và kiểm soát cho phép, nhưng dữ liệu không được xóa mất sự khác nhau giữa các vai trò.

### 8.2 Cổng tổng hợp

Không dùng “có ít nhất một nhiệm vụ hoàn thành” làm điều kiện kết thúc cả hồ sơ. Một kết luận tổng hợp chỉ sẵn sàng khi:

- Các nhiệm vụ bắt buộc đã có kết quả hợp lệ hoặc được miễn bởi người có quyền với căn cứ rõ ràng.
- Kết quả đều tham chiếu đúng phiên bản hoặc đã được đánh giá tác động khi hồ sơ thay đổi.
- Mâu thuẫn giữa các ý kiến đã được xử lý theo quy trình, không chọn ý kiến thuận lợi nhất.
- Người ký còn đủ quyền trên tổng mức và ngoại lệ thực tế tại thời điểm ký.
- Không còn cổng chặn bắt buộc về dữ kiện, xác nhận hoặc yêu cầu liên quan.

“Không cần nhiệm vụ y khoa” và “đã hoàn tất ý kiến y khoa” là hai kết quả khác nhau. Việc bỏ nhiệm vụ phải có căn cứ áp dụng, không đơn giản đánh dấu hoàn thành cho đẹp báo cáo.

### 8.3 Phân quyền nội dung

Nhân viên vận hành có thể cần biết hồ sơ đang chờ chuyên môn, nhưng không cần nhìn toàn bộ nội dung sức khỏe. Chuyên viên nghề nghiệp cần mô tả công việc liên quan; người thụ hưởng không vì được chỉ định mà mặc nhiên có quyền đọc tờ khai của người được bảo hiểm.

Màn hình hàng đợi nên hiển thị mã lý do đủ dùng để điều phối; phần tài liệu nhạy cảm có kiểm soát theo vai trò và mục đích. Nhật ký truy cập và nhật ký ra quyết định là hai lớp thông tin có liên quan nhưng không thay thế nhau.

## 9. Luồng nghiệp vụ từ tiếp nhận đến bàn giao kết luận

```mermaid
flowchart TD
    A["Nhận phiên bản hồ sơ đã gửi"] --> B["Kiểm tra chủ thể, sản phẩm và bộ quy tắc"]
    B --> C{"Đủ để phân luồng?"}
    C -->|"Chưa"| D["Giao đầu mối làm rõ đầu vào"]
    D --> A
    C -->|"Đủ"| E["Đối chiếu hồ sơ liên quan và tính tổng đúng phạm vi"]
    E --> F["Xác định tuyến, chuyên môn và cấp tối thiểu"]
    F --> G["Phân công người đủ điều kiện và lưu lý do"]
    G --> H["Thu nhận bổ sung và các ý kiến bắt buộc"]
    H --> I{"Dữ kiện hoặc phiên bản thay đổi?"}
    I -->|"Có"| E
    I -->|"Không"| J{"Đủ cổng tổng hợp và quyền ký?"}
    J -->|"Chưa"| H
    J -->|"Đủ"| K["Ban hành kết luận thẩm định đúng phiên bản"]
    K --> L["Bàn giao thông báo, chấp thuận và phát hành theo điều kiện riêng"]
```

Sơ đồ có 12 nút. Nó không mô tả mọi trạng thái chi tiết, nhưng chỉ rõ hai lần kiểm tra khác nhau: đủ để phân luồng và đủ để kết luận. Mỗi lần lặp phải tạo dấu vết của sự kiện làm thay đổi hồ sơ, không ghi đè lịch sử vòng trước.

Trong quy trình công khai của AIA, thẩm định là một bước riêng trước phát hành; doanh nghiệp có thể cần thêm thông tin để xử lý hồ sơ. Phần mô tả này là ví dụ thực tế về ranh giới bước, không phải nguồn cho các ngưỡng A1/A2/A3 trong bài. [Quy trình cung cấp dịch vụ trực tuyến của AIA](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html).

## 10. Ví dụ hoàn chỉnh: APP-901 cần nhiều tuyến cùng lúc

### 10.1 Bộ dữ kiện độc lập

Toàn bộ tình huống là giả lập. Thời gian dùng giờ Việt Nam; tiền dùng VND. Áp dụng `ROUTE-TL01/v3` và ma trận `AUTH-TL01/v2`; cả hai có hiệu lực suốt các mốc trong ví dụ. Quy tắc chọn phiên bản là ngày nhận bản yêu cầu cần đánh giá. Mọi lần bổ sung ở đây vẫn thuộc cùng một chính sách áp dụng.

| Dữ kiện tại ngày 08/04/2027 | Giá trị và trạng thái |
|---|---|
| Hồ sơ | `APP-901/v1`, tiếp nhận 09:00 |
| Bên mua | Chị Thu; hồ sơ định danh đã đối chiếu cho bước tiếp nhận |
| Người được bảo hiểm | Anh Nam, mã `P-NAM-01`; đã nối đúng các bản ghi liên quan |
| Người thụ hưởng | Chị Mai; không phải người khai thay sức khỏe anh Nam |
| Sản phẩm/quyền lợi | TL01, tử vong, đề nghị 1,2 tỷ |
| Bảo hiểm và yêu cầu khác | `POL-11`: 0,6 tỷ hiệu lực; `APP-12`: 0,5 tỷ, ý định độc lập đang xét |
| Gửi lại | `SUB-901-B` đã xác minh là gửi lại `APP-901/v1`, không phải đề nghị mới |
| Nghề nghiệp | Mô tả công việc đã xác minh thuộc nhóm giả lập O3 |
| Khai báo chuyên môn | Có cờ yêu cầu ý kiến y khoa theo chính sách; không có kết luận nhận/từ chối |
| Tài chính | Yêu cầu `REQ-FIN-01` còn mở; có tệp tải lên nhưng chưa kiểm tra đúng người/đúng kỳ |
| Xác nhận hồ sơ | Bản v1 đã có xác nhận theo ma trận đầu vào của sản phẩm |

Danh sách người và nhóm có thể tham gia:

| Đối tượng xử lý | Quyền/phạm vi có hiệu lực | Có thể làm gì với APP-901? |
|---|---|---|
| Chuyên viên `U11` | A1 TL01, tổng mức tối đa 2 tỷ; không ký trường hợp O3 | Không đủ quyền ký kết luận tổng hợp |
| Chuyên viên `U22` | A2 TL01, tổng mức tối đa 5 tỷ, được tổng hợp trường hợp O3 | Có thể là đầu mối và người ký sau khi đủ các cổng |
| Nhóm `MED-TL` | Được cho ý kiến y khoa TL01 theo nhiệm vụ | Nhận nhiệm vụ y khoa; không tự thay kết luận tổng hợp |
| Nhóm `OCC-TL` | Được nhận xét nghề nghiệp TL01 | Nhận nhiệm vụ nghề nghiệp |
| Nhóm `FIN-TL` | Được kiểm tra tài liệu tài chính TL01 | Xử lý `REQ-FIN-01` và trả kết quả trong phạm vi |

### 10.2 Thực hiện phân luồng

**Bước 1: khóa đầu vào của lần đánh giá.** Bản ghi phân luồng `ROUTE-901/01` liên kết `APP-901/v1`, danh sách thành phần tổng mức và hai phiên bản chính sách. Các tài liệu chưa kiểm tra không được biến thành trạng thái hợp lệ.

**Bước 2: tính tổng.** `0,6 + 0,5 + 1,2 = 2,3 tỷ`. Lần gửi lại không tạo thêm 1,2 tỷ. Tổng này vượt A1 và không vượt ngưỡng A2.

**Bước 3: thu thập mọi yêu cầu.** Hệ thống xác định cấp tổng hợp tối thiểu A2 do cả tổng mức và nhóm O3; tạo nhiệm vụ y khoa, nghề nghiệp và tài chính. Thiếu tài liệu tài chính không xóa yêu cầu A2 đã xác định.

**Bước 4: phân công.** U22 nhận đầu mối; U11 không xuất hiện trong danh sách người đủ quyền ký. Hàng đợi con có người/nhóm chịu trách nhiệm và yêu cầu đầu ra. Hồ sơ có thể được điều phối nhưng `READY_FOR_DECISION=false`.

### 10.3 Nhận bổ sung và giữ đúng phiên bản

Ngày 09/04 lúc 10:00, hồ sơ nhận bản bổ sung đã xác nhận `APP-901/v2`. Nội dung bổ sung gồm tài liệu tài chính, giải thích công việc và tài liệu phục vụ ý kiến y khoa; số tiền đề nghị không đổi. Đây là giả định dữ kiện của ví dụ, không phải bằng chứng về một khách hàng thật.

Trong bộ quy tắc giả lập, mọi ý kiến bắt buộc đều phải xác nhận tham chiếu v2 trước kết luận tổng hợp. Hệ thống tạo `ROUTE-901/02` và đánh giá lại:

- Tổng vẫn 2,3 tỷ; liên kết gửi lại đã kiểm tra được giữ lại có dấu vết.
- O3 vẫn giữ nguyên nên cấp A2 không thay đổi.
- FIN-TL kiểm tra đúng tài liệu của v2 và trả `FIN-901/02`: yêu cầu tài liệu tài chính đã đáp ứng cho nhiệm vụ đang xét.
- OCC-TL trả `OCC-901/02`: đã xem mô tả v2, xác nhận việc phân nhóm O3 trong kịch bản.
- MED-TL đã nhận tài liệu v2 nhưng chưa ban hành ý kiến. Trạng thái nhiệm vụ là đang xử lý, không phải hoàn thành.
- Một nhận xét dự thảo trên v1 vẫn nằm trong lịch sử; không được dùng để đóng nhiệm vụ y khoa của v2.

### 10.4 Đầu ra bàn giao đã điền đủ

Tại 15:00 ngày 09/04/2027, kết quả của **công việc phân luồng** là bản bàn giao sau. Nó hoàn chỉnh về điều phối dù toàn bộ việc thẩm định chưa kết thúc.

| Thành phần `HANDOFF-901/02` | Giá trị đã xác định trong tình huống |
|---|---|
| Hồ sơ nguồn | `APP-901/v2`, xác nhận bổ sung lúc 10:00 ngày 09/04 |
| Lần phân luồng được bàn giao | `ROUTE-901/02`, ảnh chụp của v2 và tập `POL-11`, `APP-12`, `APP-901`; chốt lúc 15:00 ngày 09/04 |
| Quy tắc/ma trận | `ROUTE-TL01/v3`; `AUTH-TL01/v2` |
| Tổng mức và nguồn | 2,3 tỷ = `POL-11` 0,6 + `APP-12` 0,5 + `APP-901` 1,2 |
| Loại trừ đếm trùng | `SUB-901-B`, liên kết gửi lại đã xác minh; không xóa bản ghi |
| Cấp kết luận | A2; lý do tổng mức vượt A1 và nhóm nghề O3 |
| Đầu mối | U22, quyền A2 TL01 còn hiệu lực tại thời điểm phân công |
| Tài chính | `FIN-901/02` trên v2: đã đáp ứng nhiệm vụ tài liệu |
| Nghề nghiệp | `OCC-901/02` trên v2: đã xác nhận phân nhóm |
| Y khoa | `TASK-MED-901/02` trên v2: đang xử lý; chưa có ý kiến kết thúc |
| Cổng còn mở | Chờ ý kiến y khoa; sau đó kiểm tra tổng mức, phiên bản và quyền ký một lần nữa |
| Trạng thái tổng thể | Đang thẩm định chuyên môn; chưa đủ điều kiện kết luận |
| Đầu ra bị cấm suy diễn | Chưa có kết quả chấp thuận bảo hiểm; chưa tạo hợp đồng từ bản bàn giao này |
| Người nhận việc tiếp theo | MED-TL hoàn thành nhiệm vụ; U22 tổng hợp khi đủ điều kiện |

**Kết quả kiểm tra lúc chốt trong kịch bản:** v2 vẫn là bản hiện hành; các thành phần tổng, quy tắc và phạm vi quyền của U22 chưa đổi so với lần phân luồng. Bản bàn giao được ghi nhận cho đúng `ROUTE-901/02`; nhiệm vụ y khoa vẫn mở. Nếu lần ghi bản bàn giao thất bại, trạng thái phải thể hiện chưa bàn giao thành công và cho phép thử lại cùng lần xử lý, không tạo thêm một bộ nhiệm vụ hoặc thông báo rằng thẩm định đã kết thúc.

**Kết luận đúng:** hồ sơ đã được phân luồng và có người chịu trách nhiệm. Không trả lời khách hàng rằng “đã được duyệt 2,3 tỷ”, vì 2,3 tỷ là tổng mức xét thẩm quyền chứ không phải mức đề nghị của APP-901 hoặc số tiền đã chấp thuận.

### 10.5 Ba quyết định thiết kế và lý do

1. **Một đầu mối, nhiều nhiệm vụ có điều kiện đóng riêng.** U22 biết hồ sơ còn chờ MED-TL; việc tài chính hoàn tất không đóng toàn bộ hồ sơ.
2. **Lưu cả tổng và thành phần tổng.** Có thể giải thích vì sao 2,3 tỷ, chứng minh lần gửi lại không bị đếm thêm, đồng thời phát hiện ảnh hưởng khi APP-12 thay đổi.
3. **Gắn ý kiến vào phiên bản được xét.** Tài liệu đến thêm không tự hợp thức hóa nhận xét cũ. Người xử lý phải xác nhận lại phạm vi ý kiến đối với v2.

### 10.6 Ba nhánh ngoại lệ

**U22 bị thu hồi quyền trước khi ký:** giữ nhận xét của U22 có dấu vết, chặn ký và chuyển đầu mối/người ký theo chính sách. Không dùng kết quả kiểm tra quyền lúc phân công để vượt kiểm tra lúc ký.

**APP-12 chưa chắc độc lập:** nếu có thông tin mới cho thấy APP-12 có thể là đề nghị thay thế, phải mở nhiệm vụ phân giải quan hệ và đánh dấu tổng mức chưa được xác nhận lại. Không tự xóa 0,5 tỷ để hạ A2. Trong tình huống này O3 vẫn là căn cứ A2 ngay cả khi tổng sau làm rõ giảm xuống.

**Có v3 hoặc thành phần tổng đổi ngay trước khi chốt bàn giao:** đây là biến thể độc lập, không phải sự kiện đã xảy ra trong kết quả 15:00. Chặn công bố kết quả cũ như thể áp dụng cho dữ kiện mới; giữ `ROUTE-901/02` trong lịch sử, đánh giá tác động và tạo lần phân luồng tiếp theo. Kiểm tra này không được bỏ qua chỉ vì lần rà soát vài phút trước đã đạt.

## 11. Bổ sung, nhiều hồ sơ và kết quả trả muộn

### 11.1 Tài liệu bổ sung có thể làm thay đổi tuyến

Tiếp nhận tài liệu cần đi qua các bước: nhận đúng hồ sơ, xác định loại bổ sung, kiểm tra phiên bản, đối chiếu yêu cầu còn mở, đánh giá tác động và thông báo việc mới cho người liên quan.

Ví dụ bổ sung chỉ làm ảnh rõ hơn có thể không đổi tuyến, nhưng vẫn cần lưu liên kết tệp thay thế và kết quả kiểm tra. Sửa nghề hoặc tăng số tiền đề nghị có thể làm thay đổi cấp kết luận. BA phải lấy quy tắc tác động từ chính sách, không cho mọi thay đổi chạy lại như nhau hoặc bỏ qua tất cả.

### 11.2 Một yêu cầu gửi nhiều lần khác nhiều ý định tham gia

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Cùng lần gửi được truyền lại do lỗi kết nối | Tiếp nhận không tạo hai công việc nghiệp vụ độc lập; ghi nhận lần thử |
| Nộp thêm tài liệu cho yêu cầu đang mở | Gắn đúng yêu cầu bổ sung, không tạo đề nghị bảo hiểm mới |
| Bản v2 thay thế v1 của cùng ý định | Quản lý quan hệ thay thế; không cộng hai phiên bản |
| Cùng người mua thêm một bảo vệ độc lập | Không tự xóa là trùng; cộng hoặc đối chiếu theo phạm vi chính sách |
| Chỉ có dấu hiệu tương đồng chưa xác minh | Đưa vào làm rõ; không tự gộp danh tính hay kết luận gian dối |

### 11.3 Hai hồ sơ đồng thời

Giả sử tổng mức đã có là 1,4 tỷ, hai yêu cầu độc lập X và Y cùng đề nghị 0,5 tỷ cho cùng người, cùng quyền lợi được cộng. Từng yêu cầu nhìn riêng sẽ thấy 1,9 tỷ; xét đủ cả hai là 2,4 tỷ.

Thiết kế phải ngăn hai tiến trình cùng ký như thể không có hồ sơ còn lại. Có thể kiểm soát bằng cơ chế tuần tự hóa nghiệp vụ hoặc xác nhận lại tập nghĩa vụ liên quan ngay trước kết luận. BA cần đặc tả kết quả phải đạt và cách xử lý khi có thay đổi, không chỉ ghi “hệ thống tự cập nhật tổng”.

Không phải mọi sản phẩm đều dùng cách cộng này. Điều cần bảo đảm là hai kết luận không dựa trên những ảnh chụp mâu thuẫn mà vẫn cùng được coi là hợp lệ.

### 11.4 Kết quả chuyên môn đến sau khi phiên bản đã đổi

Một ý kiến trả cho v1 khi hồ sơ hiện ở v3 phải được nhận và lưu, nhưng chưa được tự áp vào v3. Cần xác định loại thay đổi và người có quyền đánh giá tác động. Nếu được kế thừa, lưu căn cứ và người xác nhận; nếu không, tạo nhiệm vụ mới hoặc yêu cầu xem lại.

Không sửa thuộc tính nguồn của kết quả cũ từ v1 thành v3 để khiến bảng điều khiển trông nhất quán. Làm vậy sẽ mất bằng chứng về dữ kiện thực sự đã được chuyên viên xem.

## 12. Quản lý ngoại lệ, thời gian và thông báo

### 12.1 Không có người đủ quyền

Hàng đợi A3 trống không có nghĩa cho A2 ký thay. Hồ sơ cần có trạng thái chờ phân công có kiểm soát, đầu mối chịu trách nhiệm tìm người có thẩm quyền và quy tắc báo quá hạn. Nếu có ủy quyền hợp lệ, phải kiểm tra phạm vi và thời gian của chính ủy quyền đó.

Thao tác chuyển cấp nên lưu người đề nghị, lý do, tuyến cũ/mới và công việc được giữ lại. Chuyển cấp không tự xóa thời gian đã chờ, cũng không mặc nhiên khởi động lại mọi đồng hồ xử lý.

### 12.2 Thời gian xử lý có nhiều loại

Phân biệt thời gian chờ được nhận, thời gian thực sự thẩm định, chờ khách hàng bổ sung và chờ ý kiến nội bộ. Việc tạm dừng hoặc tiếp tục một thời hạn phải theo quy tắc cụ thể; không coi tài liệu bất kỳ được tải lên là đã kết thúc thời gian chờ bổ sung.

Không đưa một thời hạn giả lập thành cam kết với khách hàng thật. Trong đặc tả, ghi rõ lịch làm việc, mốc bắt đầu, điều kiện tạm dừng, thay đổi tuyến có làm đổi hạn không và người nhận thông báo quá hạn.

### 12.3 Nội dung thông báo đúng phạm vi

| Người xem | Thông tin nên có | Điều cần tránh |
|---|---|---|
| Khách hàng | Hồ sơ đang xử lý, yêu cầu cần bổ sung rõ ràng, cách theo dõi | Đưa mã rủi ro nội bộ như một kết luận sức khỏe hay cam kết nhận bảo hiểm |
| Đại lý/tiếp nhận | Mục còn thiếu và hành động hỗ trợ trong phạm vi được phép | Hiện toàn bộ tài liệu nhạy cảm chỉ vì người đó đã nộp hộ |
| Đầu mối | Nhiệm vụ còn mở, phiên bản, hạn, lý do chuyển cấp | Một nhãn hoàn thành che mất nhiệm vụ chưa có ý kiến |
| Người ký | Bộ dữ kiện đã khóa, kết quả cần có, tổng mức và quyền hiện tại | Chỉ đưa hồ sơ gốc mà thiếu lịch sử bổ sung có tác động |

## 13. Điểm nối sang hợp đồng và giải quyết quyền lợi

Phân luồng trước phát hành không quyết định quyền lợi cho sự kiện xảy ra sau này. Khi giải quyết yêu cầu bảo hiểm, phải quay về **phiên bản hợp đồng có hiệu lực tại ngày sự kiện**, quyền lợi, mức khấu trừ, giới hạn và sổ sử dụng hạn mức tương ứng.

Tổng số tiền bảo hiểm dùng xét thẩm quyền trong TL01 không thể dùng làm hạn mức bồi hoàn y tế. Nhãn A2 của hồ sơ tham gia cũng không phải chứng cứ rằng mọi yêu cầu sau này đều được chi trả.

### 13.1 Ví dụ độc lập về phiên bản và hạn mức chung

Giả sử một sản phẩm bồi hoàn chi phí giả lập có quy tắc rõ ràng:

- Phiên bản hợp đồng P1 áp dụng sự kiện từ 01/01 đến hết 30/06/2027: giới hạn năm 100 triệu, khấu trừ 2 triệu cho mỗi sự kiện.
- P2 áp dụng sự kiện từ 01/07/2027: giới hạn năm 150 triệu, khấu trừ 1 triệu. Phụ lục quy định dùng chung sổ năm và giữ nguyên phần đã sử dụng, không mở lại một năm hạn mức mới.
- Tất cả các khoản dưới đây thuộc cùng một sổ hạn mức, không có giới hạn phụ hoặc đồng chi trả khác. Mỗi yêu cầu là một sự kiện khác nhau, trừ bản bổ sung được chỉ rõ.
- Đã trả 50 triệu cho các sự kiện trước. Yêu cầu B đã giữ chỗ 15 triệu; chưa trả và không nằm trong 50 triệu đã trả.
- Sự kiện A ngày 20/06 có chi phí thuộc phạm vi hợp lệ 25 triệu, đang xét lần đầu; không có khoản đã trả hay giữ chỗ cho chính A.

A phải dùng P1, dù người xử lý mở hồ sơ vào tháng 7. Số khả dụng trước A là `100 - 50 - 15 = 35 triệu`. Mức đề nghị giữ chỗ cho A là `min(25 - 2, 35) = 23 triệu`. Đây là kết quả theo dữ kiện bài tập, không phải lệnh chi trả đã được phê duyệt.

Sau khi A được giữ chỗ 23 triệu, còn `100 - 50 - 15 - 23 = 12 triệu` theo P1. Một tệp bổ sung của A không tạo thêm một yêu cầu giữ chỗ 23 triệu. Nếu C là sự kiện độc lập ngày 25/06 có chi phí hợp lệ 20 triệu, phần sau khấu trừ là 18 triệu nhưng chỉ còn tối đa 12 triệu theo giả định hạn mức của ví dụ.

Nếu A và C được xét đồng thời, việc giữ chỗ phải có kiểm soát để không cùng sử dụng phần khả dụng cũ. Khi một khoản chuyển từ giữ chỗ sang đã trả, phải chuyển trạng thái của cùng khoản, không trừ cả giữ chỗ cũ lẫn khoản trả mới.

Điểm BA cần mang từ ví dụ này về phân luồng: **luôn ghi rõ loại tổng, phạm vi, ngày áp dụng và quan hệ giữa các hồ sơ**. Một cơ chế chống đếm trùng trước phát hành không tự thay thế cơ chế quản lý hạn mức sau phát hành.

## 14. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các tiêu chí sau dùng đúng cấu hình giả lập TL01, không phải bộ tiêu chuẩn thẩm định cho hoạt động thật.

| Mã | Given: dữ kiện đã có | When: thao tác | Then: kết quả cần quan sát |
|---|---|---|---|
| AC-01 | Hồ sơ cùng người có 0,6 tỷ hiệu lực, 0,5 tỷ chờ độc lập và 1,2 tỷ hiện tại | Phân luồng | Tổng là 2,3 tỷ; bản gửi lại đã xác minh không cộng thêm |
| AC-02 | Tổng 1,7 tỷ nhưng nhóm nghề O3 | Xác định cấp kết luận | Yêu cầu tối thiểu A2; không cho A1 chỉ vì dưới 2 tỷ |
| AC-03 | Tổng đúng 2 tỷ, không có cờ nâng cấp, đầu vào đầy đủ | Xét điều kiện A1 | Thỏa điều kiện tiền của A1; vẫn kiểm tra người ký và cổng khác |
| AC-04 | Cờ y khoa đang chờ và nhiệm vụ tài chính đã hoàn tất | Tổng hợp | Chưa đủ điều kiện kết luận; hiển thị đúng nhiệm vụ còn mở |
| AC-05 | Tài liệu v2 đã nhận; ý kiến trả về tham chiếu v1 | Nhận kết quả muộn | Lưu kết quả nguồn v1; không tự đóng nhiệm vụ bắt buộc trên v2 |
| AC-06 | Người A2 còn quyền khi nhận, đã bị thu hồi trước khi ký | Ký kết luận | Chặn ký; ghi lý do, chuyển việc theo chính sách |
| AC-07 | Hai yêu cầu độc lập cùng làm thay đổi tổng qua ngưỡng | Kiểm tra trước ký | Phát hiện thay đổi tập liên quan; không cùng duyệt trên tổng thiếu hồ sơ kia |
| AC-08 | Tổng trên 5 tỷ và không có người A3 sẵn sàng | Phân công | Giữ chờ có đầu mối và báo điều phối; không giao A2 ký thay |
| AC-09 | Quy tắc cũ/mới chồng phạm vi mà không có quy định chọn duy nhất | Phân luồng | Chặn kết luận, đưa vào xử lý cấu hình có dấu vết |
| AC-10 | Có hồ sơ cùng tên nhưng chưa xác minh cùng người | Đối chiếu liên quan | Tạo yêu cầu làm rõ; không tự gộp hoặc tự kết luận trục lợi |
| AC-11 | Kết quả phân luồng được tính trên v2 nhưng trước khi lưu đã xuất hiện v3 hoặc tập hồ sơ liên quan thay đổi | Chốt bàn giao | Không công bố kết quả cũ cho dữ kiện mới; ghi lý do và đánh giá lại, không tạo nhiệm vụ trùng khi thử lại |

Ngoài kết quả màn hình, kiểm tra bản ghi nguồn, trạng thái nhiệm vụ, căn cứ tổng và lịch sử chuyển cấp. Một bài kiểm thử chỉ nhìn thấy nhãn A2 chưa chứng minh hệ thống đã tạo đủ nhiệm vụ hoặc bảo vệ được cổng ký.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa đặc tả |
|---|---|---|
| Gộp bên mua và người được bảo hiểm | Đọc sai sức khỏe/nghề, cộng sai tổng mức | Gắn vai trò và đối tượng vào từng dữ kiện, kiểm tra danh tính trước khi cộng |
| Trường trống được coi là câu trả lời không | Hồ sơ thiếu dữ liệu rơi vào luồng đơn giản | Có trạng thái chưa xác định và cổng hoàn thiện đầu vào |
| Chọn một dòng quy tắc rồi dừng | Bỏ nhiệm vụ chuyên môn cần song song | Tách tập nhiệm vụ, cấp tối thiểu và cổng chặn |
| Cộng cả bản gửi lại và bản cũ | Nâng cấp hoặc yêu cầu tài liệu sai | Lưu quan hệ ý định/phiên bản/lần gửi, loại trùng bằng căn cứ |
| Chỉ xét hồ sơ hiện tại | Cấp được chọn thấp hơn phạm vi nghĩa vụ | Quy định rõ tập hợp đồng/yêu cầu liên quan và kiểm tra lại trước ký |
| Dùng phí thay số tiền xét thẩm quyền | So sánh sai đơn vị | Đặt tên, đơn vị và cơ sở tính riêng cho từng loại tiền |
| Chức danh cao được coi là toàn quyền | Ký ngoài sản phẩm, thời hạn hoặc ngoại lệ được phép | Kiểm tra ma trận nhiều chiều tại nhận việc và tại ký |
| Hoàn tất một nhiệm vụ là hoàn tất hồ sơ | Bỏ sót ý kiến y khoa hoặc tài chính | Định nghĩa cổng tổng hợp từ danh sách nhiệm vụ bắt buộc |
| Bổ sung tự đóng mọi yêu cầu còn mở | Tài liệu sai người/sai kỳ được chấp nhận | Đối chiếu từng mục, giữ trạng thái kiểm tra riêng |
| Kết quả v1 bị đổi nhãn thành v2 | Không biết chuyên viên đã xem gì | Giữ nguồn; xác nhận kế thừa hoặc yêu cầu đánh giá lại |
| Chuyển cấp để né quá hạn | Báo cáo đẹp nhưng hồ sơ kéo dài | Giữ lịch sử thời gian, quy tắc đồng hồ và trách nhiệm rõ |
| Dùng nhãn phân luồng để suy quyền lợi | Thông báo sai hoặc tính sai yêu cầu sau này | Bàn giao hợp đồng đúng phiên bản; tính theo ngày sự kiện và sổ quyền lợi |

## 16. Bài thực hành

Mỗi bài có đầu vào riêng. Không cộng số liệu giữa các bài, không tự bổ sung tiêu chuẩn y khoa hay suy kết quả nhận bảo hiểm.

### Bài 1: Chọn tuyến và nêu phần chưa được phép kết luận

Một sản phẩm giả lập dùng quy tắc: tổng mức không vượt 2 tỷ có thể thuộc A1; lớn hơn 2 đến 5 tỷ thuộc A2; trên 5 tỷ thuộc A3. Nhóm nghề O3 luôn yêu cầu ít nhất A2. Cờ y khoa tạo nhiệm vụ bắt buộc; có nhiệm vụ còn mở thì chưa được kết luận. Giả định mọi dữ kiện khác đầy đủ, không có ngoại lệ khác.

| Hồ sơ | Tổng mức đã xác minh | Nghề | Cờ y khoa |
|---|---:|---|---|
| H1 | 2 tỷ | O1 | Không |
| H2 | 1,5 tỷ | O3 | Không |
| H3 | 2,4 tỷ | O1 | Có, ý kiến chưa có |
| H4 | 5 tỷ cộng 1 đồng | O1 | Không |

**Đầu ra:** ghi cấp tối thiểu, nhiệm vụ thêm và trạng thái cổng tổng hợp cho từng dòng. Giải thích vì sao H1 chưa tự động trở thành hợp đồng đã phát hành.

### Bài 2: Tính tổng khi có bản thay thế

Chính sách giả lập chỉ cộng quyền lợi tử vong của cùng người bằng VND, gồm hợp đồng hiệu lực và các ý định tham gia độc lập còn chờ. Có các bản ghi:

- Hợp đồng của anh Bình: 700 triệu, hiệu lực.
- Ý định X của anh Bình: v1 là 900 triệu, đã được v2 thay thế; v2 hiện tại là 1.100 triệu.
- Lần gửi lại của X/v2: 1.100 triệu, đã xác minh là cùng lần đề nghị.
- Ý định Y của anh Bình: 400 triệu, độc lập, đang chờ.
- Quyền lợi viện phí của anh Bình: 500.000 đồng/ngày, không thuộc phạm vi cộng.
- Hợp đồng của chị Lan cùng bên mua: 600 triệu, không bảo vệ anh Bình.

Quy tắc cấp của riêng bài này: tổng mức không vượt 2 tỷ thuộc phạm vi A1; lớn hơn 2 đến 5 tỷ cần A2; trên 5 tỷ cần A3. Không có cờ chuyên môn hoặc ngoại lệ nâng cấp khác.

**Đầu ra:** tính tổng xét thẩm quyền cho anh Bình, liệt kê thành phần được tính/không tính và chọn cấp tối thiểu theo các ngưỡng vừa cho. Không coi cấp được chọn là quyết định chấp thuận bảo hiểm.

### Bài 3: Có người nhận việc nhưng ai được ký?

Hồ sơ T cần A2 cho TL01, tổng mức 3 tỷ; có ý kiến y khoa bắt buộc chưa hoàn tất. Chính sách giả lập yêu cầu quyền còn hiệu lực tại thời điểm ký và không cho quyền ở sản phẩm khác thay thế.

| Người | Phạm vi tại thời điểm sắp ký |
|---|---|
| A | A2, tối đa 5 tỷ nhưng chỉ sản phẩm TL02 |
| B | A2 TL01, tối đa 5 tỷ; quyền đã hết hiệu lực hôm trước |
| C | A2 TL01, tối đa 5 tỷ; đang hiệu lực |
| D | Chuyên môn y khoa TL01, không có quyền ký tổng hợp |

**Đầu ra:** chọn người có thể ký tổng hợp khi đủ cổng, người phù hợp nhiệm vụ chuyên môn và hành động ngay lúc này. Nêu vì sao không được ký dù đã tìm được C.

### Bài 4: Tài liệu đến sau và hai hồ sơ cùng tăng tổng

Một người có tổng hợp đồng đang hiệu lực 1,4 tỷ. X và Y là hai ý định độc lập, mỗi ý định 0,5 tỷ, cùng quyền lợi cần cộng. Cả hai được gửi cùng buổi. Nhóm A1 chỉ được ký tổng không vượt 2 tỷ; A2 đến 5 tỷ. Không có cờ khác.

X đã nhận bản bổ sung v2 thay v1 nhưng không đổi số tiền. Một ý kiến bắt buộc trả về tham chiếu X/v1; quy tắc của tình huống yêu cầu xác nhận áp dụng lên v2 trước khi kết luận. Y chưa được đưa vào ảnh chụp tổng của X.

**Đầu ra:** tính tổng đúng, nêu hai cổng phải xử lý trước ký và viết hai tiêu chí Given–When–Then cho kiểm soát đồng thời, kết quả trả muộn. Không xóa Y để giữ quyền A1.

### Bài 5: Thiết kế bản bàn giao và bảo vệ ranh giới quyền lợi

Phần A là một hồ sơ tham gia mới độc lập: tổng mức đã xác minh 2,7 tỷ, cần A2, có nhiệm vụ tài chính hoàn tất trên v3 và nhiệm vụ nghề nghiệp còn mở trên v3. Người U có quyền A2 còn hiệu lực; chưa có kết luận thẩm định. Chính sách không cho bỏ nhiệm vụ nghề nghiệp. Đề nghị của riêng hồ sơ hiện tại là 900 triệu; phần còn lại thuộc các hợp đồng/yêu cầu liên quan.

Phần B là tình huống bồi hoàn độc lập, không liên quan người hoặc số tiền ở phần A. Sự kiện ngày 20/06/2027 phải dùng phiên bản P1 có giới hạn năm 100 triệu, khấu trừ 2 triệu/sự kiện. P2 tăng giới hạn lên 150 triệu và giảm khấu trừ còn 1 triệu, chỉ áp dụng sự kiện từ 01/07; phụ lục giữ chung sổ năm, không reset phần đã sử dụng. Có 50 triệu đã trả, 15 triệu giữ chỗ cho sự kiện khác; chi phí hợp lệ của sự kiện đang xét là 25 triệu. Không có khoản giữ chỗ hoặc đã trả cho chính sự kiện đang xét, không có giới hạn phụ hoặc đồng chi trả.

**Đầu ra:**

1. Thiết kế bản bàn giao phần A có ít nhất tám thành phần đã điền giá trị, chỉ rõ việc tiếp theo và điều kiện chưa cho ký.
2. Viết ba tiêu chí Given–When–Then: hai tiêu chí ngăn dùng tổng 2,7 tỷ thành số tiền đã được chấp thuận hoặc dùng tuyến A2 để bỏ cổng còn mở; một tiêu chí cho biến thể độc lập trong đó v4 thay v3 ngay trước khi lưu bản bàn giao. Khi v4 xuất hiện, chính sách yêu cầu đánh giá lại tác động trước khi dùng kết quả trên v3; chưa có dữ kiện về nội dung v4 để tự kết luận tuyến mới.
3. Với phần B, xác định phiên bản, số khả dụng và mức có thể đề nghị giữ chỗ theo dữ kiện. Nêu cách xử lý một tệp bổ sung gửi lặp và việc chuyển khoản giữ chỗ sang đã trả, không dùng nhãn A2 làm căn cứ chi trả.

## 17. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1 — Cấp tối thiểu không phải kết luận nhận bảo hiểm</summary>

| Hồ sơ | Kết quả phân luồng | Cổng tổng hợp |
|---|---|---|
| H1 | A1; không phát sinh nhiệm vụ thêm từ các dữ kiện đã cho | Có thể tiếp tục kiểm tra để kết luận; còn phải kiểm quyền và các điều kiện nghiệp vụ của bước đó |
| H2 | A2 do O3 | Theo dữ kiện không có nhiệm vụ còn mở; vẫn cần người đủ quyền kết luận |
| H3 | A2 do 2,4 tỷ; thêm nhiệm vụ y khoa | Chưa đủ, đang đợi ý kiến |
| H4 | A3 do vượt 5 tỷ, không làm tròn xuống | Cần cấp/người A3, không giao A2 ký thay |

H1 chỉ thỏa điều kiện phân tuyến. Chưa có kết luận cụ thể, chưa kiểm tra đầy đủ các cổng phát hành và chưa tạo bằng chứng hợp đồng có hiệu lực.

</details>

<details>
<summary>Bài 2 — Cộng ý định hiện tại, không cộng mọi bản ghi</summary>

Tổng là `700 + 1.100 + 400 = 2.200 triệu VND`, tức 2,2 tỷ. Cấp tối thiểu là A2.

- Tính hợp đồng 700 triệu, X/v2 là 1.100 triệu và Y là 400 triệu.
- Không cộng X/v1 900 triệu vì đã được thay thế; không cộng lần gửi lại X/v2.
- Không cộng 500.000 đồng/ngày vì khác cơ sở quyền lợi, cũng không cộng hợp đồng của chị Lan vì khác người được bảo hiểm.
- Giữ các liên kết thay thế/gửi lại và căn cứ xác minh. Không xóa lịch sử để tạo ra tổng đúng bằng cách không thể kiểm tra lại.

</details>

<details>
<summary>Bài 3 — Phạm vi sản phẩm và thời hạn quyền là điều kiện độc lập</summary>

C có thể ký tổng hợp **sau khi** nhiệm vụ y khoa và các cổng còn lại được đáp ứng. D phù hợp nhiệm vụ y khoa nhưng không thay quyền ký tổng hợp. A sai phạm vi sản phẩm, B đã hết quyền.

Ngay lúc này hồ sơ vẫn chờ ý kiến y khoa. Có C không làm nhiệm vụ đó tự hoàn tất. Giữ đầu mối, giao hoặc theo dõi nhiệm vụ với D theo quy trình; kiểm tra lại quyền của C ở lần ký thực tế, không chỉ ở lần chọn tên.

</details>

<details>
<summary>Bài 4 — Kiểm soát tập hồ sơ liên quan và phiên bản ý kiến</summary>

Tổng đúng là `1,4 + 0,5 + 0,5 = 2,4 tỷ`, cần A2. X/v1 và X/v2 là hai phiên bản của cùng ý định, chỉ tính một mức 0,5 tỷ.

Hai cổng chính: xác nhận lại tổng đã gồm Y; xác nhận hoặc thực hiện lại ý kiến bắt buộc cho X/v2. Một cổng được xử lý không thay thế cổng còn lại.

Tiêu chí mẫu:

- **Given** X đang dùng tổng 1,9 tỷ trong khi Y độc lập đã tồn tại và cần cộng, **When** X chuẩn bị ký, **Then** hệ thống nhận diện ảnh chụp tổng thiếu Y, tính 2,4 tỷ và không cho hoàn tất bằng quyền A1.
- **Given** X hiện là v2 và ý kiến bắt buộc mới nhận tham chiếu v1, **When** hệ thống ghi nhận ý kiến, **Then** giữ đúng nguồn v1, chưa đóng cổng ý kiến cho v2 và yêu cầu xác nhận phạm vi hoặc đánh giá lại theo chính sách.

</details>

<details>
<summary>Bài 5 — Bàn giao đầy đủ và hai loại giới hạn không thay thế nhau</summary>

Một bản bàn giao phần A có thể ghi:

| Thành phần | Giá trị |
|---|---|
| Phiên bản đang xét | v3 |
| Đề nghị riêng | 900 triệu |
| Tổng mức xét thẩm quyền | 2,7 tỷ, gồm các bản ghi liên quan đã xác minh |
| Cấp tối thiểu | A2 |
| Đầu mối/người ký dự kiến | U, quyền A2 còn hiệu lực; kiểm tra lại trước ký |
| Tài chính | Hoàn tất trên v3 |
| Nghề nghiệp | Còn mở trên v3, bắt buộc |
| Trạng thái | Đang thẩm định, chưa đủ cổng kết luận |
| Việc tiếp theo | Hoàn thành ý kiến nghề nghiệp rồi tổng hợp; không miễn nhiệm vụ |
| Kết quả chưa tồn tại | Chưa có số tiền được chấp thuận hay hợp đồng phát hành |

Ba tiêu chí mẫu:

- **Given** 2,7 tỷ là tổng xét thẩm quyền và hồ sơ hiện chỉ đề nghị 900 triệu, **When** xuất bản bàn giao, **Then** hai trường và nhãn được giữ riêng, không tạo thông báo chấp thuận 2,7 tỷ.
- **Given** nhiệm vụ nghề nghiệp còn mở và chưa có kết luận, **When** người dùng chuyển hồ sơ sang bước ký/phát hành, **Then** hệ thống chặn ở cổng liên quan và không suy số tiền được chấp thuận từ tuyến A2.
- **Given** bản bàn giao đang soạn từ v3 nhưng v4 vừa trở thành bản hiện hành trước lần lưu, **When** chốt bản bàn giao, **Then** không công bố kết quả v3 cho v4; giữ dấu vết lần xử lý, yêu cầu đánh giá tác động và không tự suy cấp của v4 khi chưa đủ dữ kiện. Đây là biến thể riêng, không thay đổi kết quả phần A khi hồ sơ vẫn ở v3.

Phần B dùng P1 theo ngày sự kiện 20/06. Khả dụng trước sự kiện là `100 - 50 - 15 = 35 triệu`; phần sau khấu trừ là `25 - 2 = 23 triệu`, nên có thể đề nghị giữ chỗ 23 triệu theo dữ kiện. Chưa được coi đó là khoản đã phê duyệt chi trả.

Tệp bổ sung gửi lặp gắn vào cùng yêu cầu, không thêm một khoản giữ chỗ 23 triệu. Khi khoản giữ chỗ được trả, chuyển cùng nghĩa vụ từ giữ chỗ sang đã trả để tổng sử dụng không tăng hai lần. P2 không được kéo lùi về sự kiện này; điều khoản giữ chung sổ cũng không có nghĩa dùng giới hạn P2 cho mọi sự kiện trước đó.

</details>

## 18. Câu hỏi tự kiểm tra

1. Vì sao “hồ sơ đã phân luồng” khác “hồ sơ đủ điều kiện kết luận”?
2. Cần kiểm tra gì trước khi cộng mức tiền của hai hồ sơ cùng tên?
3. Vì sao một người có thẩm quyền A2 vẫn có thể cần ý kiến chuyên môn từ người khác?
4. Nếu số tiền dưới ngưỡng A1 nhưng nhóm nghề yêu cầu A2, chọn theo điều kiện nào?
5. Tại sao kiểm tra quyền lúc phân công chưa đủ cho lần ký sau đó?
6. Ý kiến v1 đến khi hồ sơ đã là v2 cần được xử lý ra sao?
7. Khi hai hồ sơ độc lập đồng thời làm vượt ngưỡng, kiểm soát chỉ ở màn hình tiếp nhận có đủ không?
8. Tổng mức xét thẩm quyền và hạn mức quyền lợi còn lại khác nhau thế nào?

<details>
<summary>Gợi ý tự đối chiếu tám câu hỏi</summary>

1. Phân luồng xác định nơi và cấp xử lý. Kết luận còn cần đủ dữ kiện, ý kiến bắt buộc, phiên bản phù hợp và người ký đủ quyền.
2. Xác minh cùng người/đối tượng, quan hệ ý định và phiên bản, phạm vi quyền lợi, trạng thái được cộng, đơn vị và thời điểm của ảnh chụp tổng.
3. Cấp tổng hợp không chứng minh có mọi chuyên môn. Các ý kiến được giao có phạm vi riêng và phải được tổng hợp đúng quy trình.
4. Đáp ứng toàn bộ điều kiện; nhóm nghề là căn cứ A2 độc lập, không được hạ xuống chỉ theo số tiền.
5. Quyền, tổng mức hoặc chính sách áp dụng có thể thay đổi. Người từng đủ quyền có thể không còn đủ khi phát sinh hành vi ký.
6. Giữ đúng nguồn v1; xác định tác động và căn cứ kế thừa hoặc giao đánh giá lại. Không đổi nhãn nguồn để giả vờ đã xét v2.
7. Không. Cần phát hiện thay đổi tập hồ sơ liên quan và ngăn các kết luận dựa trên ảnh chụp thiếu hoặc mâu thuẫn trước khi hoàn tất.
8. Tổng xét thẩm quyền xác định cấp xử lý theo phạm vi cộng của chính sách. Hạn mức còn lại là phần có thể sử dụng của quyền lợi/hợp đồng và sổ sử dụng đúng kỳ, có xét đã trả, giữ chỗ cùng các điều kiện liên quan.

</details>

## 19. Checklist nghiệm thu đặc tả phân luồng

- [ ] Xác định loại yêu cầu, sản phẩm, thị trường, quyền lợi và phiên bản trong phạm vi.
- [ ] Tách bên mua, người được bảo hiểm, người thụ hưởng, người nộp và người xác nhận.
- [ ] Mỗi dấu hiệu có nguồn, trạng thái xác minh và đối tượng liên quan.
- [ ] Không dùng giá trị rỗng như câu trả lời không hoặc nhóm rủi ro thấp.
- [ ] Tách đủ để phân luồng khỏi đủ để kết luận.
- [ ] Có bảng quyết định rõ biên bằng, đơn vị và cách xử lý chưa xác định.
- [ ] Nêu cách kết hợp nhiều quy tắc, không bỏ nhiệm vụ chuyên môn song song.
- [ ] Định nghĩa phạm vi tổng mức, thành phần cộng và xử lý bản thay thế/gửi lại.
- [ ] Có cơ chế xác nhận lại ảnh chụp tổng khi các hồ sơ liên quan thay đổi.
- [ ] Ma trận thẩm quyền bao gồm sản phẩm, nghiệp vụ, tiền, ngoại lệ và thời gian.
- [ ] Kiểm quyền ở nhận việc và ký; có nhánh thu hồi, hết quyền, thiếu người đủ quyền.
- [ ] Một đầu mối theo dõi toàn bộ nhiệm vụ và cổng tổng hợp.
- [ ] Bổ sung được đối chiếu từng yêu cầu; tài liệu sai phiên bản không tự đóng việc.
- [ ] Ý kiến muộn giữ nguyên nguồn; quy tắc kế thừa hoặc đánh giá lại có căn cứ.
- [ ] Chuyển cấp, ưu tiên và thời gian chờ không làm mất lịch sử hoặc bỏ kiểm soát.
- [ ] Thông báo và quyền đọc tài liệu phù hợp từng vai trò.
- [ ] Bàn giao không biến kết quả phân luồng thành chấp thuận hay hợp đồng có hiệu lực.
- [ ] Điểm nối quyền lợi dùng đúng phiên bản theo ngày sự kiện, khấu trừ, giới hạn và sổ dùng chung.

## 20. Tài liệu tham khảo và giới hạn sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 — Luật Kinh doanh bảo hiểm, bản công bố trên Cổng Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Dùng đối chiếu thuật ngữ vai trò tại Điều 4 và bối cảnh pháp lý. Không dùng văn bản này để gán các mức A1/A2/A3 giả lập.
2. [AIA Việt Nam — Thẩm định bảo hiểm là gì?](https://www.aia.com.vn/vi/song-khoe/loi-khuyen/tai-chinh/tham-dinh-bao-hiem.html). Dùng nhận diện các chiều thông tin sức khỏe, tài chính, nghề nghiệp. Đây là tài liệu giới thiệu của một doanh nghiệp, không phải ma trận thẩm quyền công bố cho mọi sản phẩm.
3. [AIA Việt Nam — Mô tả quy trình cung cấp sản phẩm, dịch vụ qua môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html). Dùng minh họa ranh giới tiếp nhận, thẩm định, bổ sung và phát hành; không suy thành thời hạn hay quyền hạn chung của thị trường.

Các nguồn trên được mở kiểm tra ngày 17/12/2026. Toàn bộ ngưỡng tiền, mã sản phẩm, cách cộng, yêu cầu chuyên môn, phân cấp, phép tính và điều khoản mẫu trong bài là dữ kiện học tập được ghi rõ. Khi đưa đặc tả vào vận hành, cần đối chiếu bộ quy tắc sản phẩm, văn bản pháp luật và ủy quyền nội bộ thực sự áp dụng.
