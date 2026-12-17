# Thời gian sống thêm và điều kiện chi trả của quyền lợi cụ thể

> **Trọng tâm nghiệp vụ:** Thời gian sống thêm không phải thời gian chờ từ ngày hợp đồng có hiệu lực, cũng không phải thời gian doanh nghiệp bảo hiểm được dùng để xử lý hồ sơ. BA phải xác định điều kiện này thuộc quyền lợi nào, áp dụng cho người nào, bắt đầu từ sự kiện được định nghĩa nào và được chứng minh bằng hồ sơ nào trước khi xây dựng quyết định chi trả.
>
> Một hồ sơ có thể đồng thời có quyền lợi bệnh hiểm nghèo đang chờ đủ điều kiện, quyền lợi viện phí đã đủ điều kiện và quyền lợi tử vong cần được xem xét riêng. Không dùng một kết luận cho toàn hợp đồng chỉ vì các quyền lợi cùng gắn với một người được bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thời gian sống thêm với thời gian chờ ban đầu, khoảng thời gian xác nhận tình trạng bệnh, khoảng cách giữa các lần chi trả và thời hạn giải quyết yêu cầu.
2. Bóc tách điều khoản sống thêm thành bộ quy tắc có điểm bắt đầu, cách đếm, phạm vi, ngoại lệ và chứng cứ rõ ràng.
3. Xác định đúng bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người nhận tiền của từng quyền lợi.
4. Chọn phiên bản hợp đồng và quyền lợi có hiệu lực tại ngày xảy ra sự kiện, không lấy ngày nộp hồ sơ hoặc ngày hoàn thành điều kiện để thay thế tùy tiện.
5. Phân biệt chưa đủ thời gian, thiếu chứng cứ, không đạt điều kiện và đã đạt điều kiện nhưng chưa thể thanh toán.
6. Thiết kế quy tắc quyết định và tiêu chí nghiệm thu để xử lý hồ sơ bổ sung, yêu cầu trùng, quyền lợi chi trả cố định và nhiều yêu cầu cùng dùng hạn mức; kiểm chứng cả ranh giới thời gian, thay đổi dữ liệu và thanh toán lại.

## 1. Bối cảnh và phạm vi

Bài thuộc nghiệp vụ bảo hiểm nhân thọ, sức khỏe và tai nạn trong module **BUSINESS_DOMAIN_INSURANCE**. Nội dung đi từ tư vấn, mô hình sản phẩm và thẩm định đến phát hành, thu phí, thay đổi quyền lợi, giải quyết yêu cầu và tái tục, nhưng chỉ đào sâu ảnh hưởng của điều kiện sống thêm đến quyền lợi cụ thể. Các kỹ thuật BA căn bản được coi là kiến thức đã có; bài không nhắc lại cách viết tài liệu yêu cầu chung.

Các con số, tên người, sản phẩm, hợp đồng và hồ sơ trong tình huống thực hành đều **giả lập**. Chúng không mô tả một sản phẩm đang bán và không phải ý kiến y khoa hoặc kết luận giải quyết hồ sơ thực tế. Điều kiện thực tế phải đối chiếu đúng bộ hợp đồng, quy tắc điều khoản, phụ lục và quy định pháp luật áp dụng.

## 2. Hiểu đúng bản chất của thời gian sống thêm

### 2.1. Điều kiện của quyền lợi, không phải một bộ đếm dùng chung

Thời gian sống thêm là một điều kiện theo đó người được điều khoản xác định phải còn sống qua một khoảng thời gian sau một mốc được định nghĩa. Mốc có thể liên quan đến chẩn đoán, thủ thuật hoặc một sự kiện khác tùy quyền lợi. Chỉ nhìn nhãn “bệnh hiểm nghèo” chưa đủ để biết có điều kiện này hay không.

Ví dụ, trang giới thiệu PRU-NĂNG ĐỘNG của Prudential nêu điều kiện sống sau 14 ngày đối với các quyền lợi bệnh lý được chỉ rõ, đồng thời nêu một thời gian chờ tính từ ngày hiệu lực cho các bệnh liên quan. Hai yêu cầu xuất hiện trong cùng sản phẩm nhưng không cùng điểm bắt đầu và không được hoán đổi. Trang cũng yêu cầu đọc quy tắc điều khoản đầy đủ thay vì dùng bản tóm lược để kết luận hồ sơ. [Nguồn chính thức: PRU-NĂNG ĐỘNG](https://www.prudential.com.vn/vi/san-pham-bao-hiem/cham-soc-suc-khoe/san-pham-bao-hiem-nghiep-vu-suc-khoe-pru-nang-dong/)

Không suy ra rằng mọi quyền lợi trong sản phẩm đó, mọi sản phẩm của cùng doanh nghiệp hoặc mọi hợp đồng bảo hiểm đều có điều kiện 14 ngày. Cũng không chuyển một ngoại lệ của thời gian chờ sang thời gian sống thêm nếu điều khoản không cho phép.

### 2.2. Năm loại thời gian cần đặt cạnh nhau

| Loại thời gian | Câu hỏi nghiệp vụ | Mốc thường cần tra trong điều khoản | Sai lầm cần tránh |
|---|---|---|---|
| Chờ ban đầu hoặc sau khôi phục | Sự kiện phát sinh trong khoảng bị giới hạn ban đầu không? | Ngày hiệu lực, ngày khôi phục hoặc ngày tăng quyền lợi theo quy tắc | Lấy ngày chẩn đoán cộng thời gian chờ ban đầu |
| Xác nhận đủ định nghĩa bệnh/tình trạng | Khi nào tình trạng đáp ứng đủ tiêu chí của quyền lợi? | Chẩn đoán, thủ thuật, thời gian tồn tại di chứng hoặc kết luận chuyên môn | Coi một giấy nghi ngờ bệnh là sự kiện đủ điều kiện |
| Sống thêm | Đúng người có còn sống qua ngưỡng sau mốc quy định không? | Mốc được điều khoản sống thêm dẫn chiếu | Lấy ngày doanh nghiệp nhận đủ giấy tờ làm ngày bắt đầu |
| Khoảng cách giữa các lần hưởng | Một lần sau có được coi là lần độc lập đủ điều kiện không? | Lần chẩn đoán, lần chi trả hoặc mốc khác được quy định | Tự đặt lại quyền lợi khi nộp đơn mới |
| Thông báo, yêu cầu và giải quyết | Hồ sơ phải được gửi, bổ sung, xử lý khi nào? | Các mốc theo hợp đồng và pháp luật áp dụng | Chờ đủ sống thêm rồi mới ghi nhận ngày tiếp nhận thực tế |

Một bệnh có định nghĩa yêu cầu tình trạng kéo dài không có nghĩa chính khoảng kéo dài đó là thời gian sống thêm. BA phải lưu riêng điều kiện chuyên môn và điều kiện còn sống. Với cách dẫn chiếu phức tạp, cần xác nhận mốc dùng để tính sống thêm bằng chính điều khoản, không tự cộng nối hoặc cho các khoảng thời gian chạy song song.

### 2.3. Đạt ngưỡng thời gian chưa đồng nghĩa được trả tiền

Có thể hình dung một quyền lợi cần đồng thời các nhóm điều kiện sau:

```text
Đúng người và đúng quyền lợi
AND có bảo hiểm theo bộ hợp đồng áp dụng cho sự kiện
AND sự kiện đáp ứng định nghĩa quyền lợi
AND đạt các điều kiện thời gian có áp dụng
AND không rơi vào giới hạn hoặc loại trừ tương ứng
AND số tiền có thể xác định theo quy tắc sản phẩm
```

Khả năng thanh toán còn đòi hỏi xác minh đúng người có quyền nhận, chỉ dẫn thanh toán hợp lệ, thẩm quyền phê duyệt và kiểm soát giao dịch. Một người đã sống qua ngưỡng vẫn có thể thiếu bằng chứng đáp ứng định nghĩa bệnh; ngược lại, hồ sơ y khoa đầy đủ tại ngày nhận sớm chưa chứng minh được một điều kiện tương lai.

BA không để hệ thống chuyển từ “đã qua 14 ngày” thẳng sang “đã chi trả”. Quyền hưởng, số tiền được chấp thuận và tình trạng chuyển tiền là ba kết quả khác nhau.

## 3. Đọc điều khoản theo từng quyền lợi và phiên bản

### 3.1. Bắt đầu từ bộ hợp đồng của sự kiện

Điều 17 Luật Kinh doanh bảo hiểm quy định các nội dung chủ yếu của hợp đồng, trong đó có các chủ thể, phạm vi hoặc quyền lợi, điều kiện điều khoản, giới hạn và thời điểm hiệu lực. Điều 19 đặt yêu cầu đối với điều khoản loại trừ; đây không phải căn cứ để BA tự tạo thêm một loại trừ do hệ thống chưa thu được dữ liệu. Khi cần áp dụng vào hồ sơ thực tế, phải rà soát cả điều khoản và quy định liên quan, không chỉ một trường cấu hình sản phẩm. [Văn bản hợp nhất 31/VBHN-VPQH, Điều 17–19](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf)

Trong mô hình phân tích, chọn bộ hợp đồng có hiệu lực tại ngày xảy ra sự kiện để xác định phạm vi, khấu trừ, giới hạn và số tiền còn có thể chi trả. Trước hết phải làm rõ **ngày xảy ra sự kiện được điều khoản của quyền lợi định nghĩa như thế nào**. Ngày nhập viện, ngày bác sĩ ký giấy, ngày trả kết quả xét nghiệm, ngày xác lập chẩn đoán đủ điều kiện và ngày nhận hồ sơ có thể khác nhau.

Một phụ lục tăng số tiền bảo hiểm sau ngày sự kiện không tự làm tăng quyền lợi của sự kiện cũ. Ngược lại, một tài liệu nộp muộn nhưng chứng minh sự kiện thực tế xảy ra sớm hơn có thể làm thay đổi phiên bản cần dùng. Hệ thống phải giữ kết quả cũ và lập lần đánh giá mới có lý do, thay vì ghi đè ngày để “khớp” số tiền mong muốn.

Khi điều khoản có quy định riêng về hiệu lực tiếp tục, chấm dứt sau sự kiện hoặc điều kiện tại ngày hoàn thành sống thêm, cần mô hình hóa riêng. Không dùng trạng thái hợp đồng hôm nay để phủ nhận hoặc thừa nhận toàn bộ sự kiện quá khứ. Khoản phí đến hạn và việc khôi phục có thể quan trọng, nhưng chỉ tác động theo quy tắc đã được xác nhận.

### 3.2. Phiếu bóc tách điều kiện sống thêm

| Thuộc tính cần chốt | Nội dung BA phải hỏi và ghi nhận |
|---|---|
| Quyền lợi áp dụng | Mã quyền lợi, giai đoạn bệnh, mức độ, người được bảo hiểm nào |
| Chủ thể phải sống thêm | Người được bảo hiểm chính, người được bảo hiểm bổ sung hay bên mua trong một quyền lợi riêng |
| Phiên bản điều khoản | Mã tài liệu, ngày hiệu lực, phụ lục thay đổi và phạm vi áp dụng |
| Sự kiện kích hoạt | Chẩn đoán đủ định nghĩa, thực hiện thủ thuật hay một mốc khác |
| Giá trị thời gian | Số lượng và đơn vị; không mặc định ngày làm việc |
| Quy ước ranh giới | Có tính ngày đầu không, “sau” hay “ít nhất”, dữ liệu theo ngày hay theo thời điểm |
| Quan hệ với định nghĩa bệnh | Mốc sống thêm dẫn chiếu kết luận ban đầu hay kết luận cuối cùng nào |
| Bằng chứng được chấp nhận | Tài liệu, nguồn xác minh, người kiểm tra, hiệu lực của tài liệu |
| Ngoại lệ | Ngoại lệ gắn riêng điều kiện nào; có bao gồm nguyên nhân tai nạn không |
| Kết quả khi chưa đủ thời gian | Có thể tiếp nhận và chờ đánh giá lại, kèm lịch công việc nào |
| Kết quả khi không sống qua ngưỡng | Quyền lợi nào không đạt và các quyền lợi khác cần mở nhánh đánh giá nào |
| Quy tắc sau khi đã đạt | Ảnh hưởng của tử vong sau ngưỡng, thay đổi người nhận tiền và hồ sơ cần bổ sung |

Không tự chọn một cách đếm khi câu chữ hợp đồng hoặc dữ liệu thời điểm chưa rõ. BA lập vấn đề cần xác nhận cho chủ sản phẩm, bộ phận giải quyết quyền lợi và pháp chế; thiết kế đường xử lý thủ công có kiểm soát cho đến khi quy tắc được chốt. “Lấy đủ 14 × 24 giờ” chỉ được dùng khi đó là quy tắc đã xác định, không phải cách diễn giải chung cho mọi hợp đồng.

### 3.3. Hai ví dụ đọc tài liệu chính thức

**Ví dụ thứ nhất:** Quy tắc điều khoản PRU-NĂNG ĐỘNG thể hiện điều kiện sống sau 14 ngày tại các quyền lợi bệnh lý tương ứng, đồng thời dẫn chiếu phụ lục định nghĩa bệnh. Điều này cho thấy BA phải kiểm tra cả phạm vi áp dụng lẫn định nghĩa, không chỉ đếm ngày trên giấy chẩn đoán. Không dùng ví dụ này để tự xác định tiêu chuẩn y khoa cho một hồ sơ. [Quy tắc điều khoản PRU-NĂNG ĐỘNG, mục 7.3–7.4](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/san-pham-bao-hiem/pru-nang-dong-tnc.pdf)

**Ví dụ thứ hai:** Điều 7 trong quy tắc bảo hiểm hỗn hợp giáo dục 2022 của Cathay tách “thời gian chờ” và “thời gian sống”. Phần thời gian sống dẫn chiếu chẩn đoán bệnh hiểm nghèo giai đoạn sau và chủ thể tương ứng. Khoản 7.2 cũng gắn hệ quả không chi trả với các quyền lợi được dẫn chiếu nếu chủ thể tương ứng tử vong trong khoảng đó. Bài học ở đây là phải bảo toàn mối liên hệ giữa điều kiện, chủ thể và quyền lợi, không sao chép một tham số ra toàn hợp đồng. [Quy tắc Cathay, khoản 7.1–7.2](https://www.cathaylife.com.vn/resource/public/image/files/QTDK%20BH%20hon%20hop%20giao%20duc%202022.pdf)

Các ví dụ trên chỉ minh họa cách đọc tài liệu công khai, không chứng minh rằng cùng một số ngày có cùng cách đếm ở mọi sản phẩm. Đối với một hợp đồng cụ thể, phải sử dụng tài liệu thực sự cấu thành hợp đồng đó.

## 4. Chủ thể, ngày và chứng cứ không được gộp

### 4.1. Bốn vai trò có thể thuộc bốn người khác nhau

| Vai trò | Ý nghĩa trong xử lý quyền lợi | Điều không được suy diễn |
|---|---|---|
| Bên mua bảo hiểm | Giao kết và thực hiện nghĩa vụ theo hợp đồng; có thể có quyền yêu cầu hoặc đại diện hợp lệ | Đóng phí không đương nhiên là người hưởng mọi quyền lợi |
| Người được bảo hiểm | Người có tính mạng, sức khỏe hoặc rủi ro liên quan được bảo hiểm | Có cùng tên với người nộp hồ sơ không có nghĩa đã xác minh đúng vai trò |
| Người thụ hưởng | Người có quyền nhận tiền theo chỉ định và điều kiện áp dụng | Người thụ hưởng tử vong không tự động nhận quyền lợi bệnh khi người được bảo hiểm còn sống |
| Người nhận tiền hợp lệ của lần chi | Người có quyền nhận hoặc người nhận theo ủy quyền/chỉ dẫn hợp lệ của quyền lợi đó | Có số tài khoản trong đơn không đủ để xác nhận quyền nhận |

Người gửi yêu cầu cũng có thể chỉ là đại lý hoặc người thân hỗ trợ. Cần lưu vai trò khi gửi, căn cứ đại diện và quyền xem thông tin. Một quyền lợi miễn đóng phí do tình trạng của bên mua có thể cần đánh giá người khác với quyền lợi bệnh của người được bảo hiểm chính.

Nếu người được bảo hiểm chết **sau** khi đã hoàn thành điều kiện sống thêm nhưng **trước** ngày trả tiền, không được tự sửa kết quả thành “không sống đủ”. Cần giữ kết luận điều kiện thời gian, sau đó xác định quyền hưởng còn lại và người có quyền nhận theo đúng hợp đồng và pháp luật. Không tự mặc định chuyển tiền cho người thụ hưởng tử vong, bên mua hoặc tài khoản đã lưu.

### 4.2. Tách các mốc thời gian trong dữ liệu hồ sơ

Một hồ sơ nên phân biệt ít nhất các mốc có liên quan sau:

- Ngày bắt đầu hiệu lực của hợp đồng và của quyền lợi đang xét.
- Ngày thay đổi, khôi phục hoặc tái tục có thể ảnh hưởng đến phạm vi quyền lợi.
- Ngày sự kiện theo định nghĩa quyền lợi.
- Ngày phát sinh tài liệu y khoa và ngày người có thẩm quyền ký/xác nhận.
- Ngày doanh nghiệp tiếp nhận thông báo, yêu cầu đầu tiên và từng lần bổ sung.
- Mốc bắt đầu tính sống thêm và mốc hoàn thành dự kiến.
- Ngày hoặc thời điểm được bằng chứng xác nhận còn sống, hoặc tử vong nếu có.
- Ngày đánh giá, ngày phê duyệt, ngày lập lệnh chi và ngày giao dịch thực sự thành công.

Không phải sản phẩm nào cũng có dữ liệu theo giờ. Khi đầu vào chỉ có ngày, không tự thêm `00:00` để biến dữ liệu chưa chính xác thành kết quả chắc chắn. Cần ghi độ chính xác của dữ liệu và đường xử lý ranh giới. Nếu hệ thống phải làm việc xuyên múi giờ, quy tắc quy đổi phải thống nhất với cách ghi nhận sự kiện và không làm đổi ngày một cách âm thầm.

### 4.3. Chứng cứ đủ để đánh giá khác với thời gian đã trôi qua

| Tình huống | Kết luận thích hợp về điều kiện sống thêm | Hành động nghiệp vụ |
|---|---|---|
| Hồ sơ đến trước ngưỡng và không có thông tin tử vong | Chưa thể đánh giá hoàn tất một điều kiện tương lai | Ghi nhận hồ sơ, hẹn đánh giá lại và chỉ yêu cầu tài liệu phù hợp |
| Hôm nay đã qua ngưỡng nhưng chưa có chứng cứ theo quy định | Chưa đủ căn cứ kết luận, không phải tự động không đạt | Yêu cầu xác minh đúng nội dung còn thiếu |
| Có chứng cứ tin cậy xác nhận còn sống sau ngưỡng | Có cơ sở đạt điều kiện thời gian nếu mốc và quy tắc đúng | Tiếp tục kiểm tra các điều kiện khác |
| Có chứng cứ tử vong trước ngưỡng | Có cơ sở không đạt điều kiện sống thêm của quyền lợi đó | Xem xét quyền lợi khác độc lập; lập căn cứ quyết định |
| Tài liệu mâu thuẫn về ngày chẩn đoán hoặc tử vong | Chưa đủ căn cứ xác lập mốc hoặc kết quả | Chuyển xác minh chuyên môn, giữ lịch sử dữ liệu |
| Đã đạt điều kiện nhưng giấy tờ người nhận tiền chưa hợp lệ | Điều kiện sống thêm không thay đổi | Chặn thanh toán vì lý do người nhận, không ghi sai lý do từ chối quyền lợi |

Không nhất thiết yêu cầu người được bảo hiểm chứng minh còn sống từng ngày liên tục. Bộ chứng cứ phải phù hợp với điều khoản và quy trình được phê duyệt; BA xác định kết luận nào có thể rút ra từ chứng cứ được chấp nhận. Ví dụ một tài liệu hợp lệ xác nhận người đó có mặt tại cơ sở y tế sau ngưỡng có ý nghĩa khác với một giấy chỉ xác nhận ngày chẩn đoán trước ngưỡng.

## 5. Mô hình quyết định theo quyền lợi

### 5.1. Tách bốn trục trạng thái

Không nên gom mọi thứ vào một trường “trạng thái yêu cầu”. Có thể tổ chức bốn trục nghiệp vụ độc lập:

1. **Trạng thái hồ sơ:** mới nhận, thiếu hồ sơ, đang xác minh, đủ thông tin cho lần đánh giá.
2. **Trạng thái điều kiện quyền lợi:** chưa đến thời điểm đánh giá, chưa xác định, đạt, không đạt, cần thẩm định chuyên môn.
3. **Trạng thái nghĩa vụ chi trả:** chưa xác định số tiền, được chấp thuận, không chấp thuận, đang điều chỉnh.
4. **Trạng thái thanh toán:** chưa lập lệnh, đang xử lý, thành công, thất bại, cần đối soát.

Một hồ sơ có thể “đủ giấy tờ hiện có” nhưng “chưa đến ngưỡng sống thêm”; một quyền lợi có thể “được chấp thuận” nhưng “thanh toán thất bại”. Các thông báo cho khách hàng phải phản ánh đúng trục đang vướng để không tạo ấn tượng từ chối hoặc yêu cầu nộp lại toàn bộ vô cớ.

### 5.2. Luồng xử lý tham chiếu

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu và người gửi] --> B[Định danh người được bảo hiểm và sự kiện]
    B --> C[Phát hiện yêu cầu trùng hoặc hồ sơ bổ sung]
    C --> D[Chọn quyền lợi và phiên bản tại ngày sự kiện]
    D --> E{Đủ căn cứ xác lập sự kiện?}
    E -->|Chưa| F[Bổ sung hoặc xác minh có mục tiêu]
    F --> E
    E -->|Có| G{Hiệu lực và phạm vi quyền lợi đạt?}
    G -->|Chưa rõ| F
    G -->|Không đạt có căn cứ| N
    G -->|Đạt| H{Có điều kiện sống thêm?}
    H -->|Không| M[Đánh giá các điều kiện còn lại]
    H -->|Có| I[Xác định mốc và cách đếm đúng điều khoản]
    I --> T{Đã có căn cứ không đạt sống thêm?}
    T -->|Có| N
    T -->|Chưa có| J{Đã tới ngưỡng đánh giá?}
    J -->|Chưa| K[Chờ đến mốc và tạo công việc đánh giá lại]
    K --> T
    J -->|Rồi| L{Chứng cứ còn sống đạt yêu cầu?}
    L -->|Chưa rõ| F
    L -->|Không đạt có căn cứ| N[Kết luận riêng quyền lợi và xem quyền lợi khác]
    L -->|Đạt| M
    M --> S{Đạt các điều kiện còn lại?}
    S -->|Thiếu căn cứ| F
    S -->|Không đạt có căn cứ| N
    S -->|Đạt| O[Tính số tiền và kiểm soát hạn mức dùng chung]
    O --> P[Phê duyệt và xác minh người có quyền nhận]
    P --> Q[Lập lệnh chi và đối soát kết quả]
    Q --> R[Lưu quyết định chứng cứ và lịch sử điều chỉnh]
    N --> R
```

Sơ đồ không có nghĩa mọi hồ sơ phải chờ hoàn tất sống thêm mới được kiểm tra phạm vi hoặc tính thử số tiền. Những kiểm tra độc lập có thể thực hiện sớm để giảm thời gian chờ, nhưng kết quả tạm tính phải được ghi rõ chưa phải chấp thuận cuối cùng. Khi đã có căn cứ không thuộc quyền lợi, cách ra quyết định và thông báo vẫn theo quy trình được phê duyệt, không tiếp tục chờ vô ích chỉ để hết bộ đếm.

Mỗi quyền lợi trong cùng sự kiện chạy một nhánh đánh giá riêng. Nhánh không áp dụng sống thêm không bị giữ lại chỉ vì một nhánh khác chưa đến ngưỡng, trừ khi có một phụ thuộc cụ thể trong hợp đồng hoặc kiểm soát cần thiết được nêu rõ.

### 5.3. Bảng quyết định tối thiểu

| Phạm vi và hiệu lực | Có áp dụng sống thêm | Mốc/chứng cứ | Kết quả riêng điều kiện | Được làm gì tiếp |
|---|---|---|---|---|
| Chưa xác định | Chưa rõ | Thiếu bản hợp đồng hoặc ngày sự kiện | Chưa kết luận | Xác minh đúng phiên bản, không dùng cấu hình mới nhất |
| Đủ căn cứ xem xét | Không | Không cần bộ đếm sống thêm | Không áp dụng | Xét các điều kiện riêng còn lại |
| Đủ căn cứ xem xét | Có | Chưa tới ngưỡng, chưa có căn cứ không đạt | Chưa đến thời điểm | Lên công việc đánh giá lại, không tự từ chối |
| Đủ căn cứ xem xét | Có | Đã tới ngưỡng, thiếu chứng cứ | Chưa xác định | Yêu cầu nội dung chứng cứ còn thiếu |
| Đủ căn cứ xem xét | Có | Có chứng cứ còn sống đáp ứng | Đạt điều kiện sống thêm | Xét số tiền và các điều kiện khác |
| Đủ căn cứ xem xét | Có | Có chứng cứ tử vong không đạt ngưỡng | Không đạt điều kiện sống thêm | Kết luận đúng quyền lợi, mở đánh giá quyền lợi khác nếu phù hợp |
| Đủ căn cứ xem xét | Có | Chứng cứ mâu thuẫn | Cần xác minh | Chuyển người có thẩm quyền; không chọn ngày có lợi cho xử lý tự động |

Các hàng này chưa bao quát mọi trường hợp loại trừ, khấu trừ hoặc hiệu lực sản phẩm. Đó là bảng dành cho điều kiện sống thêm; phải ghép với quy tắc tương ứng của từng quyền lợi trước khi ban hành quyết định cuối cùng.

## 6. Mô hình dữ liệu và khả năng giải thích quyết định

### 6.1. Đơn vị đánh giá nhỏ hơn một hồ sơ

Một cấu trúc tham chiếu có thể tách:

| Đối tượng | Dữ liệu nghiệp vụ cốt lõi |
|---|---|
| Hợp đồng và phiên bản | Số hợp đồng, khoảng hiệu lực, bộ tài liệu, phụ lục và lịch sử thay đổi |
| Người tham gia và vai trò | Định danh người, vai trò, quyền lợi liên quan, khoảng hiệu lực, căn cứ đại diện |
| Sự kiện bảo hiểm | Mã sự kiện, người được bảo hiểm, loại sự kiện, ngày theo định nghĩa, độ chính xác và chứng cứ nguồn |
| Đánh giá quyền lợi | Sự kiện, mã quyền lợi, phiên bản quy tắc, điều kiện áp dụng, kết luận và người phê duyệt |
| Kiểm tra sống thêm | Chủ thể, mốc bắt đầu, công thức đếm, mốc yêu cầu, chứng cứ, kết quả, thời điểm đánh giá lại |
| Gói hồ sơ bổ sung | Hồ sơ cha, tài liệu mới, nội dung sửa, thời gian tiếp nhận và kết luận ảnh hưởng |
| Nghĩa vụ và hạn mức | Nhóm hạn mức, kỳ, đã chi, đang giữ chỗ, điều chỉnh và liên kết đến quyết định |
| Thanh toán | Người có quyền nhận, căn cứ xác minh, lệnh chi, trạng thái giao dịch và đối soát |

Mã sự kiện không nên chỉ bằng số đơn yêu cầu. Một sự kiện có thể được nộp qua nhiều kênh và có nhiều yêu cầu theo các quyền lợi khác nhau. Ngược lại, hai sự kiện của cùng một bệnh nhân không mặc nhiên là một sự kiện; việc phân biệt phụ thuộc định nghĩa lần mắc, lần tái phát hoặc đợt điều trị của sản phẩm.

### 6.2. Lưu dấu vết đủ để trả lời “vì sao”

Với mỗi lần đánh giá, cần trả lời được:

- Đã dùng tài liệu hợp đồng và phiên bản quyền lợi nào, vì sao chọn chúng?
- Ngày sự kiện được chấp nhận là ngày nào và lấy từ chứng cứ nào?
- Điều kiện sống thêm áp dụng cho ai, tính từ đâu, theo cách đếm nào?
- Tại thời điểm đánh giá, tài liệu nào đã có và tài liệu nào chưa có?
- Kết luận nào thay đổi sau bổ sung, kết luận nào giữ nguyên?
- Số tiền tính theo công thức nào, hạn mức nào, đã trừ khoản đã cam kết nào?
- Ai được phép phê duyệt ngoại lệ hoặc sửa mốc; quyết định cũ được liên kết ra sao?

Hồ sơ chứa thông tin sức khỏe và quan hệ gia đình nhạy cảm. Chỉ thu thập dữ liệu cần thiết cho mục đích xử lý, phân quyền theo nhiệm vụ và giữ kiểm soát truy cập theo quy định áp dụng. Nhật ký kỹ thuật hoặc màn hình tư vấn không cần hiển thị toàn bộ bệnh án chỉ để cho biết hồ sơ đang chờ chứng cứ sống thêm.

## 7. Hồ sơ bổ sung, yêu cầu trùng và hạn mức

### 7.1. Hồ sơ bổ sung không tự tạo một lần hưởng mới

Một tài liệu bổ sung có thể:

1. Chứng minh người được bảo hiểm đã sống qua mốc yêu cầu.
2. Sửa hoặc làm rõ ngày sự kiện, mức độ bệnh hoặc nội dung điều trị.
3. Bổ sung chi phí cho cùng đợt điều trị đã được xử lý một phần.
4. Xác minh người có quyền nhận tiền hoặc chỉ dẫn thanh toán.

Mỗi loại có tác động khác nhau. Bổ sung chứng cứ sống thêm không làm ngày nhận bổ sung thành ngày chẩn đoán mới. Bổ sung hóa đơn không tự tạo một quyền lợi bệnh hiểm nghèo chi trả cố định lần thứ hai. Bổ sung tài khoản không mở lại kiểm tra điều kiện y khoa nếu không có dữ liệu mới liên quan.

Với quyền lợi hoàn trả chi phí, nên tính lại **tổng quyền lợi hợp lệ của cùng hồ sơ** từ dữ liệu chi phí lũy kế, rồi so với nghĩa vụ đã chấp thuận trước đó. Nếu phiên bản mới chỉ làm tăng tổng quyền lợi, phần tăng mới được xem xét chi thêm. Nếu kết quả giảm, phải đi qua quy trình điều chỉnh, kiểm tra khoản đã chi và thẩm quyền xử lý; không âm thầm tạo lệnh chi âm hoặc thu hồi tiền.

```text
Phần tăng đang xem xét
= tổng quyền lợi được xác định lại cho cùng hồ sơ
  - tổng nghĩa vụ đã được chấp thuận còn hiệu lực cho hồ sơ đó
```

Đây là chênh lệch quyền lợi trước khi kiểm soát các điều kiện chung còn lại, không phải lúc nào cũng là số chuyển khoản ngay. Phải loại khỏi phép so sánh những lần phê duyệt đã bị hủy hợp lệ nhưng không được xóa lịch sử; đồng thời tránh cộng trùng một khoản vừa là “đã chi” vừa là “đã chấp thuận”.

### 7.2. Phát hiện trùng theo sự kiện và quyền lợi

Nhận diện trùng cần kết hợp người được bảo hiểm, hợp đồng, mã quyền lợi, loại và ngày sự kiện, cơ sở y tế, chứng từ và quan hệ với yêu cầu cũ. Một mã yêu cầu mới không chứng minh có sự kiện mới. Một tệp có tên khác không chứng minh có hóa đơn mới.

Cần phân biệt:

- **Gửi lại kỹ thuật:** cùng thông điệp hoặc tài liệu gửi lại; trả về kết quả tiếp nhận nhất quán, không tạo nghĩa vụ mới.
- **Hồ sơ bổ sung:** có thông tin mới cho cùng sự kiện; gắn với hồ sơ gốc và đánh giá tác động.
- **Nghi ngờ trùng:** có nhiều dấu hiệu giống nhưng chưa đủ chắc chắn; chuyển xác minh, không tự kết luận gian lận.
- **Quyền lợi khác cùng sự kiện:** có thể hoàn toàn hợp lệ; đánh giá độc lập theo điều khoản và quy tắc phối hợp quyền lợi.
- **Sự kiện hoặc lần tái phát khác:** cần xác nhận điều kiện lần sau, khoảng cách và số lần được hưởng của sản phẩm.

Với quyền lợi cố định chi một lần cho một điều kiện, kiểm soát trùng phải bao trùm cả nghĩa vụ đã duyệt nhưng chưa trả. Nếu chỉ tìm trong giao dịch đã thanh toán, hai hồ sơ đồng thời có thể cùng được duyệt trọn số tiền.

### 7.3. Không nhập nhằng số tiền cố định và hoàn trả chi phí

Một quyền lợi trả số tiền cố định theo chẩn đoán không tự động bị khấu trừ theo hóa đơn viện phí. Một quyền lợi hoàn trả chi phí phải xét chi phí hợp lệ, khấu trừ, tỷ lệ chi trả, giới hạn và các quy tắc phối hợp áp dụng. Quan hệ giữa chúng do sản phẩm quy định, không suy ra chỉ vì cùng một sự kiện.

Nếu hợp đồng quy định một khoản chi là ứng trước hoặc làm giảm quyền lợi tử vong, phải ghi rõ nhóm quyền lợi liên đới và thời điểm trừ. Nếu không có quan hệ đó trong dữ liệu đã xác nhận, không tự thiết kế một hạn mức chung để “an toàn”. Cắt nhầm quyền lợi cũng là sai nghiệp vụ như chi vượt.

### 7.4. Nhiều hồ sơ cùng sử dụng một hạn mức

Một khóa hạn mức có thể bao gồm hợp đồng, người được bảo hiểm, nhóm quyền lợi và năm bảo hiểm. Hạn mức theo năm bảo hiểm không mặc nhiên trùng năm dương lịch; ngày gán hồ sơ vào kỳ phải theo quy tắc sản phẩm.

Để minh họa kiểm soát vận hành, dùng:

```text
Khả dụng để cam kết mới
= hạn mức của nhóm và kỳ
  - đã thanh toán được tính vào hạn mức
  - giữ chỗ/cam kết chưa thanh toán còn hiệu lực
```

Trong công thức này, khoản đã duyệt nhưng chưa trả nằm trong nhóm giữ chỗ/cam kết. Khi thanh toán thành công, chuyển giá trị từ nhóm đó sang đã thanh toán, không trừ lần thứ hai. Các khoản dự phòng nội bộ chỉ phục vụ ước tính tài chính phải được phân biệt với giữ chỗ hạn mức dùng để chặn cam kết vượt.

Khi hai hồ sơ cùng đọc số dư, phải có bước xác nhận và cập nhật nhất quán trước khi chấp thuận. Thứ tự ưu tiên hồ sơ là một quy tắc cần được phê duyệt và có thể giải thích, không mặc định hồ sơ nào tới máy chủ nhanh hơn sẽ luôn có quyền ưu tiên theo hợp đồng. Nếu có tranh chấp thứ tự hoặc yêu cầu chưa thể kết luận, giữ đường chuyển xử lý phù hợp.

Một giao dịch ngân hàng thất bại không đương nhiên giải phóng hạn mức của nghĩa vụ đã được duyệt. Chỉ giải phóng hoặc điều chỉnh sau khi có căn cứ hủy/giảm nghĩa vụ và quyết định có thẩm quyền. Tái tục cũng không tự chuyển một sự kiện cũ sang hạn mức năm mới.

## 8. Ví dụ hoàn chỉnh: một sự kiện, hai cách chi trả

### 8.1. Dữ liệu giả lập và quy tắc đã được chốt

Doanh nghiệp giả lập An Tâm phát hành hợp đồng **AT-260101**. Các quy tắc sau chỉ phục vụ bài tập, không lấy từ bất kỳ sản phẩm thực tế nào.

| Dữ kiện | Giá trị giả lập |
|---|---|
| Bên mua bảo hiểm | Anh Nam |
| Người được bảo hiểm của các quyền lợi trong ca | Chị Lan |
| Người thụ hưởng tử vong theo chỉ định trong ca | Chị Mai; không đồng nhất với người nhận quyền lợi khi Lan còn sống |
| Người gửi yêu cầu | Nam, có căn cứ đại diện hợp lệ trong phạm vi nộp và bổ sung hồ sơ |
| Hiệu lực ban đầu | 01/01/2026; các quyền lợi liên quan có hiệu lực theo bộ quy tắc của ca |
| Ngày sự kiện của quyền lợi CI-01 | 01/09/2026 lúc 10:00, là thời điểm chẩn đoán đã được xác nhận đáp ứng định nghĩa giả lập |
| Quyền lợi CI-01 | Chi cố định 200 triệu đồng, một lần cho sự kiện đang xét; không liên kết giảm hạn mức MED-01 |
| Điều kiện sống thêm CI-01 | Lan còn sống tại hoặc sau mốc bắt đầu cộng đúng 14 × 24 giờ; đây là quy ước riêng đã chốt của ca |
| Thay đổi quyền lợi | Phụ lục tăng CI-01 lên 300 triệu có hiệu lực 10/09/2026, không hồi tố cho sự kiện 01/09 |
| MED-01 | Hoàn trả chi phí hợp lệ; không áp dụng điều kiện sống thêm của CI-01 |
| Kỳ MED-01 | Năm bảo hiểm 01/01–31/12/2026; hạn mức nhóm 120 triệu cho Lan |
| Khấu trừ MED-01 | 4 triệu cho cả năm bảo hiểm, áp dụng trước tỷ lệ chi trả; chưa sử dụng trước hồ sơ M1 |
| Tỷ lệ MED-01 | Doanh nghiệp chi 80% phần chi phí hợp lệ còn lại sau khấu trừ |
| Trạng thái trước M1 | Các hồ sơ cũ đã chi 50 triệu trong hạn mức; không dùng khấu trừ của nhóm chi phí M1–M3 trong ca |

Để tránh một mâu thuẫn ngầm: trong mô hình giả lập, 50 triệu đã chi trước thuộc một cấu phần cùng hạn mức 120 triệu nhưng **không thuộc nhóm chi phí áp dụng khấu trừ 4 triệu**. M1–M3 thuộc nhóm có khấu trừ, vì vậy khấu trừ 4 triệu còn nguyên trước M1. Quan hệ nhóm hạn mức rộng hơn nhóm áp dụng khấu trừ là một dữ kiện sản phẩm cần mô hình hóa, không phải quy tắc mặc định của bảo hiểm sức khỏe.

Trong ca, không còn giới hạn phụ, quy tắc phối hợp chi phí hoặc loại trừ nào khác sau khi đã xác minh chuyên môn. Mọi chi phí đưa vào phép tính dưới đây đều đã được xác định là hợp lệ; không dùng số tiền bệnh viện kê ban đầu để thay thế cho bước đó. Người có quyền nhận quyền lợi CI-01 khi Lan còn sống là Lan theo bộ hợp đồng giả lập; hồ sơ đại diện của Nam không cho phép đổi người có quyền hưởng.

### 8.2. Dòng thời gian và kết luận CI-01

| Mốc | Diễn biến | Kết quả cần ghi nhận |
|---|---|---|
| 01/09, 10:00 | Sự kiện CI-01 được xác lập bằng hồ sơ chuyên môn hợp lệ | Lưu mốc tính sống thêm, phiên bản CI-01 200 triệu |
| 05/09 | Nam nộp yêu cầu; các tài liệu hiện có đã được tiếp nhận | Chưa tới ngưỡng; không sửa ngày tiếp nhận và không kết luận không đạt |
| 10/09 | Phụ lục tăng CI-01 lên 300 triệu có hiệu lực cho phạm vi tương lai của ca | Không thay số tiền của sự kiện 01/09 |
| 15/09, 10:00 | Hoàn thành 14 × 24 giờ theo quy ước giả lập | Đến mốc đánh giá, nhưng phải kiểm tra chứng cứ còn sống |
| 18/09 | Lan có mặt trong một lần khám được xác minh hợp lệ | Chứng cứ có thể hỗ trợ kết luận Lan còn sống sau ngưỡng theo quy trình của ca |
| 20/09 | Hồ sơ bổ sung của lần khám 18/09 được tiếp nhận | Gắn hồ sơ cũ, không tạo sự kiện CI-01 mới |
| 22/09 | Bộ phận có thẩm quyền xác nhận các điều kiện còn lại đạt | Chấp thuận quyền lợi cố định 200 triệu, không phải 300 triệu |

Phép tính mốc riêng của ca:

```text
Mốc bắt đầu:     01/09/2026 10:00
Khoảng yêu cầu:  14 × 24 giờ
Ngưỡng của ca:   15/09/2026 10:00
```

Ngày 15/09 là ngày hoàn thành điều kiện sống thêm theo dữ kiện giả lập, **không thay thế ngày sự kiện 01/09**. Vì sự kiện thuộc phiên bản 200 triệu và phụ lục không hồi tố, kết quả là 200 triệu. Hồ sơ được nhận ngày 20/09 cũng không làm mốc bắt đầu chuyển sang ngày 20/09.

Sau chấp thuận, phải xác minh chỉ dẫn thanh toán của Lan. Nếu Nam cung cấp tài khoản của mình nhưng chưa có căn cứ nhận tiền phù hợp, hệ thống giữ nghĩa vụ 200 triệu và trạng thái chờ xác minh thanh toán. Không đổi kết luận sống thêm thành chưa đạt, cũng không tự chi cho Mai vì Mai là người thụ hưởng tử vong.

### 8.3. MED-01: bổ sung cùng hồ sơ rồi hai yêu cầu cùng hạn mức

Trong ca, MED-01 không có điều kiện sống thêm nêu cho CI-01. M1, M2 và M3 đều được gán đúng năm bảo hiểm 2026. Quy tắc ưu tiên vận hành đã được phê duyệt cho đợt xử lý giả lập này là hoàn tất phần bổ sung M1 trước, sau đó chấp thuận M2 rồi M3; không suy rộng quy tắc đó cho sản phẩm khác.

**Lần đầu M1:** Chi phí hợp lệ 24 triệu; khấu trừ năm của nhóm là 4 triệu còn nguyên.

```text
Quyền lợi M1 lần đầu = (24 - 4) × 80% = 16 triệu
Hạn mức đã sử dụng sau khi chi M1 = 50 + 16 = 66 triệu
Khấu trừ còn lại của nhóm sau M1 = 0
```

**Bổ sung M1:** Tài liệu mới xác minh thêm 10 triệu chi phí hợp lệ của **cùng** đợt M1. Tổng chi phí hợp lệ M1 thành 34 triệu; không áp dụng lại khấu trừ 4 triệu cho phần bổ sung.

```text
Tổng quyền lợi M1 sau bổ sung = (34 - 4) × 80% = 24 triệu
Phần tăng có thể chấp thuận   = 24 - 16 = 8 triệu
Tổng đã chi/cam kết của nhóm  = 50 + 16 + 8 = 74 triệu
Hạn mức còn để cam kết mới   = 120 - 74 = 46 triệu
```

Nếu tính riêng phần 10 triệu rồi trừ thêm 4 triệu, kết quả sai là 4,8 triệu thay vì 8 triệu. Nếu chi lại trọn 24 triệu sau bổ sung, doanh nghiệp trả trùng 16 triệu đã xử lý lần đầu. Cả hai lỗi đều xuất phát từ việc mất quan hệ hồ sơ gốc và số liệu lũy kế.

**M2 và M3:** Sau khi khấu trừ của nhóm đã dùng hết, M2 có chi phí hợp lệ 40 triệu, M3 có 30 triệu. Không còn điều kiện khác ngăn chi.

| Hồ sơ | Quyền lợi trước hạn mức | Hạn mức khả dụng trước cam kết | Cam kết được chấp thuận | Khả dụng còn lại |
|---|---:|---:|---:|---:|
| M2 | 40 × 80% = 32 triệu | 46 triệu | 32 triệu | 14 triệu |
| M3 | 30 × 80% = 24 triệu | 14 triệu | 14 triệu | 0 |

Tổng của nhóm là `50 + 24 + 32 + 14 = 120 triệu`. Phần 10 triệu chênh giữa quyền lợi M3 trước hạn mức và số được chấp thuận không trở thành một khoản nợ chờ chuyển sang năm sau; cách xử lý phải theo giới hạn của hợp đồng, không tự hứa sẽ thanh toán khi tái tục.

Giả sử 8 triệu bổ sung M1 đã được duyệt nhưng chưa chi, nó vẫn chiếm 8 triệu cam kết khi tính 46 triệu. Nếu M2 và M3 cùng lúc đọc một số dư cũ 46 triệu rồi cùng chấp thuận 32 và 24 triệu, tổng cam kết mới là 56 triệu và vượt 10 triệu. Kiểm soát phải nằm ở bước chấp thuận/cam kết nhất quán, không chờ đến khi ngân hàng trả kết quả mới phát hiện.

CI-01 được chấp thuận 200 triệu ở nhánh khác, không làm giảm 120 triệu của MED-01 trong ca. Ngược lại, hóa đơn của MED-01 không tạo khấu trừ cho quyền lợi CI-01. Quan hệ độc lập này là dữ kiện rõ ràng của sản phẩm giả lập, không phải kết luận cho mọi hợp đồng có hai quyền lợi tương tự.

### 8.4. Ba lựa chọn thiết kế và lý do

**Lựa chọn 1: Giữ ngày sự kiện và ngày hoàn thành sống thêm ở hai trường khác nhau.** Nhờ đó phụ lục ngày 10/09 không vô tình làm số tiền 200 triệu biến thành 300 triệu. Chỉ giữ một trường “ngày đủ điều kiện” sẽ làm mất cơ sở chọn phiên bản và khó giải thích kết quả sau khi bổ sung giấy tờ.

**Lựa chọn 2: Tách nhánh CI-01 khỏi MED-01 nhưng cùng liên kết sự kiện và người được bảo hiểm.** Điều này cho phép dùng lại chứng cứ đã xác minh phù hợp mà không gộp các điều kiện chi trả. MED-01 không bị treo vì bộ đếm CI-01, trong khi việc phát hiện hồ sơ cùng người và cùng đợt điều trị vẫn thực hiện được.

**Lựa chọn 3: Quản lý cam kết hạn mức trước thanh toán, kèm điều chỉnh lũy kế của hồ sơ.** Khi 8 triệu M1 chưa chi, số dư vẫn chính xác; khi M2 và M3 xử lý đồng thời, bước cam kết ngăn vượt 120 triệu. Không dùng trạng thái ngân hàng làm bằng chứng duy nhất về nghĩa vụ đã được chấp thuận.

### 8.5. Các nhánh thay thế độc lập

Các nhánh dưới đây thay đổi dữ kiện của ca gốc **mỗi lần một nhánh**, không cộng các thay đổi với nhau.

**Nhánh A: Lan tử vong trước ngưỡng.** Thay chứng cứ còn sống ngày 18/09 bằng chứng cứ xác minh Lan tử vong ngày 14/09 lúc 20:00; các dữ kiện khác giữ nguyên. CI-01 không đạt điều kiện sống thêm theo quy ước của ca. Điều đó không tự quyết định MED-01 hoặc quyền lợi tử vong: mỗi quyền lợi phải kiểm tra phạm vi, nguyên nhân, người hưởng và giới hạn riêng; không ghi “toàn bộ hợp đồng không được chi”.

**Nhánh B: Ngày sự kiện được sửa có căn cứ.** Thay ngày sự kiện bằng 03/09 lúc 10:00 sau khi chuyên gia xác minh hồ sơ ban đầu đã ghi nhầm. Ngưỡng riêng của ca chuyển thành 17/09 lúc 10:00; cần đánh giá lại kết luận phụ thuộc mốc đó. Phải lưu giá trị cũ, chứng cứ sửa và lần quyết định mới; không lấy ngày nhận tài liệu sửa làm ngày sự kiện. Phiên bản CI-01 vẫn là phiên bản 200 triệu vì sự kiện 03/09 vẫn trước 10/09.

**Nhánh C: Lan tử vong sau khi đã đạt ngưỡng nhưng trước thanh toán.** Thay diễn biến sau 20/09 bằng việc tử vong đã được xác minh ngày 21/09; các chứng cứ sống sau ngưỡng vẫn hợp lệ. Điều kiện sống thêm không biến thành không đạt. Tuy nhiên, quyền hưởng còn lại và người có quyền nhận khoản CI-01 cần được xem xét theo điều khoản và pháp luật; phải xác minh hồ sơ liên quan, không tự đổi lệnh chi sang tài khoản Mai hoặc Nam.

**Nhánh D: Yêu cầu bổ sung M1 thực chất là bản gửi lại.** Thay tài liệu 10 triệu mới bằng bản sao của chi phí đã nằm trong 24 triệu ban đầu. Không có cơ sở nâng tổng chi phí lên 34 triệu, không có phần tăng 8 triệu. Gắn kết bản gửi lại, giữ bằng chứng xử lý và phản hồi rõ; không cáo buộc gian lận chỉ từ dấu hiệu trùng.

**Nhánh E: Ngân hàng trả thất bại giao dịch M2.** M2 vẫn có nghĩa vụ được chấp thuận 32 triệu. Trạng thái chuyển tiền thất bại không làm hạn mức mở lại 32 triệu cho M3. Cần đối soát và thanh toán lại trên cùng nghĩa vụ theo kiểm soát chống chi trùng, hoặc thực hiện quyết định hủy/điều chỉnh hợp lệ nếu có căn cứ độc lập.

## 9. Bộ quy tắc nghiệp vụ tham chiếu

Các mã dưới đây dùng để liên kết trao đổi giữa chủ sản phẩm, giải quyết quyền lợi và đội triển khai. Khi áp dụng thực tế phải thay bằng quy tắc đã được phê duyệt của sản phẩm.

| Mã | Quy tắc | Kết quả/kiểm soát cần có |
|---|---|---|
| ST-01 | Chỉ áp dụng sống thêm cho đúng quyền lợi, chủ thể và phiên bản có quy định | Không có bộ đếm mặc định cho toàn hợp đồng |
| ST-02 | Ngày sự kiện được xác lập theo định nghĩa quyền lợi và chứng cứ nguồn | Tách khỏi ngày nộp đơn, ngày nhận đủ giấy tờ |
| ST-03 | Phạm vi, khấu trừ, giới hạn và số tiền được xác định từ phiên bản có hiệu lực tại sự kiện | Có bản chụp quy tắc dùng cho từng lần đánh giá |
| ST-04 | Cách đếm và ranh giới phải được chốt trước tự động hóa | Trường hợp thiếu độ chính xác được chuyển xử lý, không đoán giờ |
| ST-05 | Chưa đến ngưỡng không tương đương không đạt | Có trạng thái chờ và công việc đánh giá lại |
| ST-06 | Qua ngưỡng nhưng thiếu chứng cứ không tương đương đã đạt | Có yêu cầu xác minh cụ thể, tránh tự phê duyệt theo lịch |
| ST-07 | Tử vong trước ngưỡng chỉ kết luận điều kiện của quyền lợi đang xét | Các quyền lợi khác có nhánh đánh giá độc lập |
| ST-08 | Tử vong sau ngưỡng không xóa kết quả đã đạt | Đánh giá quyền hưởng và người nhận tiền theo căn cứ riêng |
| ST-09 | Hồ sơ bổ sung phải liên kết sự kiện và lần đánh giá trước | Phân biệt chứng cứ mới, chi phí mới, sửa dữ liệu và gửi lại |
| ST-10 | Quyền lợi cố định một lần kiểm tra cả đã chi lẫn nghĩa vụ đang chờ chi | Không tạo lần hưởng mới do mã yêu cầu mới |
| ST-11 | Chi phí bổ sung cùng hồ sơ được tính lũy kế và đối chiếu phần đã cam kết | Không trừ lại khấu trừ không được phép, không trả lại phần cũ |
| ST-12 | Hạn mức chung kiểm soát đồng thời tại bước cam kết | Số dư khả dụng phản ánh cả đã trả và cam kết chưa trả |
| ST-13 | Chỉ thanh toán cho người có quyền nhận được xác minh | Đại diện nộp hồ sơ không mặc định là người hưởng |
| ST-14 | Quyết định thay đổi phải có căn cứ, thẩm quyền và lịch sử | Không sửa lùi ngày hoặc xóa quyết định để làm khớp số dư |

## 10. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dùng dữ liệu giả lập ở mục 8 trừ khi ghi rõ khác. “Khi” mô tả hành động được phép trong quy trình, không phải chỉ thị gửi liên hệ ra ngoài hoặc tự ra quyết định y khoa.

### AC-01. Chọn phiên bản theo ngày sự kiện

**Cho trước** sự kiện CI-01 ngày 01/09/2026 và phụ lục 300 triệu có hiệu lực 10/09, không hồi tố. **Khi** đánh giá ngày 22/09, **thì** hệ thống dùng phiên bản 200 triệu, lưu liên kết đến phiên bản đó và không thay bằng cấu hình hiện tại 300 triệu.

### AC-02. Nhận yêu cầu trước ngưỡng

**Cho trước** Nam nộp hồ sơ ngày 05/09. **Khi** tiếp nhận, **thì** ghi ngày nhận thực tế, đặt riêng tình trạng chưa đến ngưỡng CI-01 và tạo công việc đánh giá lại; không từ chối chỉ vì hôm nhận còn sớm, không giả ghi ngày nhận là 15/09.

### AC-03. Kiểm tra đúng ranh giới của ca

**Cho trước** quy tắc giả lập đòi còn sống tại hoặc sau `01/09 10:00 + 14 × 24 giờ`. **Khi** so sánh các bằng chứng tại 15/09 09:59 và 15/09 10:00, **thì** bằng chứng trước ngưỡng chưa đủ cho điều kiện này, còn bằng chứng đúng ngưỡng có thể đáp ứng nếu được xác minh hợp lệ. Không dùng kết quả đó làm quy ước chung cho hợp đồng khác.

### AC-04. Qua ngày nhưng thiếu bằng chứng

**Cho trước** ngày đánh giá là 16/09 nhưng tài liệu cuối chỉ xác nhận Lan còn sống ngày 05/09. **Khi** kiểm tra sống thêm, **thì** kết quả là chưa đủ chứng cứ, không tự đạt do đồng hồ đã qua ngưỡng và không tự không đạt do chưa nộp tài liệu mới.

### AC-05. Bổ sung xác nhận sống sau ngưỡng

**Cho trước** tài liệu bổ sung nhận 20/09 xác nhận hợp lệ Lan có mặt ngày 18/09. **Khi** đánh giá bổ sung, **thì** dùng nó cho hồ sơ cũ, giữ ngày sự kiện 01/09 và ghi lần kết luận điều kiện thời gian; không tạo lần hưởng CI-01 mới.

### AC-06. Tử vong trước ngưỡng

**Cho trước** nhánh A có chứng cứ tử vong 14/09 lúc 20:00. **Khi** đánh giá, **thì** CI-01 không đạt sống thêm theo ca, có căn cứ rõ, còn MED-01 và quyền lợi tử vong không bị tự gán cùng một kết luận.

### AC-07. Tử vong sau ngưỡng

**Cho trước** nhánh C đã có bằng chứng sống qua ngưỡng rồi tử vong trước trả tiền. **Khi** xử lý, **thì** giữ kết quả sống thêm và mở kiểm tra quyền hưởng/người nhận tiền phù hợp; không chuyển tự động cho Mai chỉ vì chỉ định tử vong.

### AC-08. Sửa ngày sự kiện có chứng cứ

**Cho trước** nhánh B sửa sự kiện sang 03/09 10:00. **Khi** người có thẩm quyền xác nhận sửa, **thì** ngưỡng được đánh giá lại thành 17/09 10:00, lịch sử 01/09 không bị xóa, phiên bản được kiểm tra lại và các kết luận liên quan được đưa vào lần đánh giá mới.

### AC-09. Không giữ nhầm quyền lợi độc lập

**Cho trước** MED-01 không áp dụng điều kiện sống thêm CI-01 và đã đủ điều kiện riêng. **Khi** CI-01 còn đang chờ ngưỡng, **thì** MED-01 vẫn được tiếp tục xử lý; mọi chặn khác nếu có phải chỉ rõ căn cứ của MED-01 chứ không dùng nhãn “hồ sơ chưa đủ 14 ngày”.

### AC-10. Bổ sung chi phí theo lũy kế

**Cho trước** M1 đã được chấp thuận 16 triệu từ chi phí hợp lệ 24 triệu; thêm 10 triệu hợp lệ cùng hồ sơ. **Khi** đánh giá lại, **thì** tổng M1 là 24 triệu, phần tăng 8 triệu, khấu trừ không bị áp dụng lại và phần 16 triệu cũ không được lập lại để chi.

### AC-11. Yêu cầu trùng khi chưa thanh toán

**Cho trước** CI-01 đã chấp thuận 200 triệu nhưng ngân hàng chưa trả kết quả. **Khi** một mã yêu cầu khác đến với cùng sự kiện và quyền lợi, **thì** hệ thống phát hiện quan hệ nghi trùng/đã xử lý, không tạo thêm nghĩa vụ 200 triệu chỉ vì chưa có giao dịch thành công.

### AC-12. Cam kết hạn mức đồng thời

**Cho trước** tổng đã chi và cam kết MED-01 là 74 triệu, còn 46 triệu; M2 là 32 triệu và M3 là 24 triệu trước hạn mức. **Khi** xử lý theo thứ tự đã chốt M2 rồi M3, **thì** tổng cam kết mới không quá 46 triệu, M2 là 32 và M3 là 14; hai yêu cầu không được cùng tiêu một số dư cũ.

### AC-13. Thanh toán thất bại không mở lại hạn mức

**Cho trước** M2 được duyệt 32 triệu nhưng giao dịch thất bại. **Khi** cập nhật thanh toán, **thì** nghĩa vụ và cam kết hạn mức 32 triệu còn nguyên cho đến khi có quyết định hợp lệ khác; lần thanh toán lại liên kết cùng nghĩa vụ và không tạo thêm một quyền lợi mới.

### AC-14. Đúng người nhận và đúng lý do chặn

**Cho trước** Lan đủ điều kiện CI-01 nhưng Nam chỉ có quyền nộp hồ sơ, chưa có căn cứ nhận tiền. **Khi** tài khoản Nam được đưa vào chỉ dẫn chi, **thì** lệnh chi bị giữ để xác minh người nhận, còn quyết định sống thêm và số tiền đã duyệt không bị đổi thành không đạt hoặc bằng không.

## Lỗi thường gặp và cách sửa

| STT | Lỗi nghiệp vụ | Hệ quả | Cách sửa |
|---|---|---|---|
| 1 | Gán 14 ngày cho mọi quyền lợi có nhãn bệnh hiểm nghèo | Giữ hoặc từ chối cả quyền lợi không có điều kiện đó | Cấu hình theo mã quyền lợi, chủ thể và phiên bản; liên kết điều khoản nguồn |
| 2 | Nhập thời gian chờ ban đầu và sống thêm vào một trường | Bộ đếm bắt đầu sai; ngoại lệ có thể bị áp dụng sai | Tách điều kiện, mốc và ngoại lệ của từng loại thời gian |
| 3 | Dùng ngày có giấy kết quả hoặc ngày nhận đủ hồ sơ làm ngày sự kiện | Chọn sai phiên bản, sai mức hưởng hoặc sai kỳ hạn mức | Xác lập ngày theo định nghĩa quyền lợi và chứng cứ chuyên môn |
| 4 | Tự hiểu “sau 14 ngày” bằng giờ dù hợp đồng và đầu vào chỉ có ngày | Tạo quyết định sai tại ranh giới không đủ dữ liệu | Chốt cách đếm; lưu độ chính xác và đường xác minh thủ công |
| 5 | Hồ sơ nộp trước ngưỡng bị coi là không đạt vĩnh viễn | Khách phải nộp lại, mất ngày tiếp nhận và phát sinh khiếu nại | Giữ hồ sơ, trạng thái chờ và công việc đánh giá lại có căn cứ |
| 6 | Đồng hồ qua ngưỡng là tự đạt | Chi trả khi chưa có chứng cứ còn sống hoặc ngày sự kiện chưa đúng | Kết hợp điều kiện thời gian với chứng cứ được chấp nhận |
| 7 | Thiếu giấy tờ bị ghi thành không sống đủ | Lý do quyết định không phản ánh sự thật và khó khắc phục khi bổ sung | Phân biệt chưa xác định với không đạt có căn cứ |
| 8 | Không đạt CI thì từ chối toàn hợp đồng | Bỏ sót viện phí hoặc tử vong đủ điều kiện riêng | Đánh giá từng quyền lợi và chỉ chia sẻ dữ kiện thích hợp |
| 9 | Dùng số tiền bảo hiểm mới nhất cho sự kiện cũ | Chi sai khi có phụ lục tăng/giảm quyền lợi | Chốt bộ hợp đồng tại ngày sự kiện; không hồi tố nếu không có căn cứ |
| 10 | Người đóng phí hoặc người gửi đơn được coi là người nhận tiền | Chi sai chủ thể, lộ thông tin hoặc phải xử lý thu hồi | Tách vai trò, quyền đại diện và căn cứ nhận của từng khoản chi |
| 11 | Bổ sung giấy xác nhận thành yêu cầu bệnh hiểm nghèo mới | Chi lặp khoản cố định một lần | Liên kết sự kiện, kiểm tra đã chi và cam kết chưa chi |
| 12 | Trừ khấu trừ lại hoặc chi lại toàn bộ khi thêm hóa đơn | Trả thiếu hoặc trùng tiền cho cùng hồ sơ | Tính lũy kế, so nghĩa vụ cũ và chỉ xử lý chênh lệch được phép |
| 13 | Chỉ trừ hạn mức sau khi chuyển tiền thành công | Hai hồ sơ đồng thời vượt giới hạn hoặc số dư bị dùng lại khi ngân hàng lỗi | Giữ chỗ/cam kết nhất quán, tách với kết quả giao dịch |
| 14 | Sửa dữ liệu sự kiện bằng cách ghi đè và xóa quyết định cũ | Không giải thích được phiên bản, điều kiện và số tiền thay đổi | Lưu chứng cứ sửa, người phê duyệt, các phiên bản đánh giá và điều chỉnh |

## Bài thực hành

Mỗi bài dưới đây có đủ dữ kiện riêng. Không mang số dư, người nhận hoặc cách đếm của bài trước sang bài sau nếu đề không nêu.

### Bài 1. Hai bộ đếm trong một quyền lợi

Hợp đồng giả lập B1 có hiệu lực 01/01/2026. Quyền lợi Q yêu cầu sự kiện không nằm trong thời gian chờ 60 ngày đầu từ hiệu lực; cơ quan nghiệp vụ đã xác nhận thời gian chờ kết thúc trước ngày 15/03/2026. Chẩn đoán đủ định nghĩa của Q được xác lập 15/03/2026 lúc 09:00. Q yêu cầu người được bảo hiểm còn sống tại hoặc sau mốc chẩn đoán cộng đúng 10 × 24 giờ. Hồ sơ nhận 20/03; tài liệu được xác minh xác nhận người được bảo hiểm còn sống 26/03 lúc 11:00. Các điều kiện khác đủ để tiếp tục xem xét, số tiền cố định 100 triệu, chưa từng được chấp thuận.

Hãy xác định mốc sống thêm, kết luận tại ngày nhận và kết luận sau xác minh. Có được bắt đầu tính sống thêm từ 01/01 hoặc 20/03 không?

<details>
<summary>Đáp án và giải thích bài 1</summary>

Ngưỡng sống thêm là 25/03/2026 lúc 09:00 theo quy tắc riêng của đề. Tại ngày nhận 20/03, điều kiện tương lai chưa hoàn tất; ghi nhận hồ sơ và chờ đánh giá lại, không coi là không đạt vĩnh viễn. Sau xác minh tài liệu 26/03, có căn cứ đáp ứng điều kiện sống thêm và tiếp tục quy trình quyền lợi 100 triệu theo các kiểm soát còn lại.

Ngày hiệu lực 01/01 thuộc bộ đếm chờ ban đầu, không phải mốc sống thêm. Ngày nhận 20/03 là mốc vận hành hồ sơ, cũng không thay thế chẩn đoán đủ định nghĩa. Việc thời gian chờ đã kết thúc không làm điều kiện sống thêm tự đạt.

</details>

### Bài 2. Tăng số tiền sau ngày sự kiện

Hợp đồng giả lập B2 có quyền lợi Q chi cố định 150 triệu theo phiên bản V1 có hiệu lực trước 01/06/2026. Phiên bản V2 tăng lên 250 triệu từ 10/06/2026 và ghi rõ không hồi tố. Ngày sự kiện được xác minh là 05/06/2026 lúc 08:00; Q yêu cầu sống tại hoặc sau 20 × 24 giờ kể từ mốc đó. Có bằng chứng hợp lệ người được bảo hiểm còn sống 26/06/2026, hồ sơ nhận đủ ngày 01/07. Người có quyền nhận khi còn sống là người được bảo hiểm; người mua là cha, người thụ hưởng tử vong là em gái. Không có điều kiện khác làm giảm hoặc chặn quyền lợi.

Xác định phiên bản, mốc sống thêm, số tiền và người có quyền nhận. Nêu hai trường dữ liệu không được thay bằng ngày nhận đủ hồ sơ.

<details>
<summary>Đáp án và giải thích bài 2</summary>

Sự kiện 05/06 thuộc V1, do đó số tiền là 150 triệu. Ngưỡng sống thêm là 25/06/2026 lúc 08:00; chứng cứ ngày 26/06 sau ngưỡng đáp ứng theo dữ kiện. Ngày 01/07 không làm sự kiện chuyển sang V2. Người có quyền nhận là người được bảo hiểm theo đề, không tự chuyển cho cha hoặc em gái.

Ít nhất ngày sự kiện và mốc bắt đầu tính sống thêm không được thay bằng ngày nhận đủ. Ngày nhận đủ vẫn phải được lưu riêng cho vận hành và các nghĩa vụ xử lý áp dụng.

</details>

### Bài 3. Không đạt sống thêm có làm mất mọi quyền lợi không?

Trong hợp đồng giả lập B3, Q1 chi bệnh hiểm nghèo 300 triệu nếu sống tại hoặc sau chẩn đoán đủ định nghĩa cộng 14 × 24 giờ. Chẩn đoán được xác minh ngày 01/08/2026 lúc 12:00; người được bảo hiểm tử vong 12/08 lúc 07:00. Q2 là quyền lợi hoàn trả viện phí không có điều kiện sống thêm; chi phí hợp lệ 20 triệu, không khấu trừ, tỷ lệ chi 100%, hạn mức còn 50 triệu. Q3 là quyền lợi tử vong phải đánh giá riêng, đề chưa cho đủ dữ liệu về nguyên nhân, phạm vi và người có quyền nhận. Các điều kiện Q2 đã đạt.

Hãy kết luận từng quyền lợi trong phạm vi dữ kiện. Không tự bổ sung giả định để tính Q3.

<details>
<summary>Đáp án và giải thích bài 3</summary>

Q1 không đạt điều kiện sống thêm vì ngưỡng riêng của đề là 15/08 lúc 12:00, trong khi đã có chứng cứ tử vong trước ngưỡng. Q2 không chịu điều kiện đó và đủ dữ kiện để xác định quyền lợi 20 triệu, còn phải đi qua phê duyệt và thanh toán hợp lệ. Q3 chưa thể kết luận; cần kiểm tra đúng điều khoản, sự kiện tử vong và chủ thể nhận tiền.

Không dùng kết luận Q1 để tự từ chối Q2 hoặc Q3. Cũng không suy luận “đã tử vong nên Q3 chắc chắn trả” khi chưa đủ căn cứ.

</details>

### Bài 4. Khấu trừ năm và hồ sơ bổ sung

Quyền lợi giả lập B4 hoàn trả chi phí có hạn mức năm 100 triệu, khấu trừ 5 triệu cho nhóm chi phí của đề trong cả năm, tỷ lệ chi 80% sau khấu trừ. Trước hồ sơ H1 chưa dùng hạn mức và khấu trừ còn đủ 5 triệu. H1 có chi phí hợp lệ 25 triệu, đã chấp thuận và thanh toán theo đúng công thức. Sau đó bổ sung 10 triệu chi phí hợp lệ cùng H1, không phải chứng từ trùng. Cùng đợt đánh giá còn H2 có chi phí hợp lệ 50 triệu thuộc đúng nhóm khấu trừ đã dùng ở H1. Không có giới hạn phụ, loại trừ hay điều kiện khác.

Tính quyền lợi H1 ban đầu, tổng sau bổ sung, phần tăng và quyền lợi H2. Một tệp bổ sung giống hệt sau đó có tạo thêm quyền lợi không?

<details>
<summary>Đáp án và giải thích bài 4</summary>

H1 ban đầu là `(25 - 5) × 80% = 16 triệu`. Tổng H1 sau bổ sung là `(35 - 5) × 80% = 24 triệu`, nên phần tăng là 8 triệu. Khấu trừ năm của nhóm đã dùng hết ở H1; H2 có quyền lợi trước hạn mức là `50 × 80% = 40 triệu`. Tổng sau H1 và H2 là 64 triệu, chưa vượt 100 triệu nên H2 được chấp thuận 40 triệu theo dữ kiện.

Tệp gửi lại không chứng minh chi phí mới và không làm tổng chi phí H1 tăng. Phải nhận diện quan hệ trùng hoặc bổ sung và không tạo thêm nghĩa vụ chỉ vì có lần tải tệp mới.

</details>

### Bài 5. Hạn mức chung và chuyển tiền thất bại

Quyền lợi giả lập B5 có hạn mức năm 90 triệu. Đã thanh toán 40 triệu, đang có nghĩa vụ được duyệt chưa trả 15 triệu; không có khoản giữ chỗ khác. Hai hồ sơ X và Y có quyền lợi hợp lệ trước hạn mức lần lượt 25 triệu và 20 triệu, cùng dùng đúng nhóm và kỳ. Quy tắc của đề cho phép chấp thuận X trước Y. Sau khi chấp thuận, lần chuyển tiền X thất bại nhưng nghĩa vụ không bị hủy. Mã yêu cầu X-NEW được gửi lại với cùng sự kiện và quyền lợi của X, không có dữ kiện mới.

Tính số dư cam kết mới, số X/Y được chấp thuận, và cách xử lý thất bại cùng X-NEW.

<details>
<summary>Đáp án và giải thích bài 5</summary>

Khả dụng ban đầu là `90 - 40 - 15 = 35 triệu`. X được cam kết 25 triệu, còn 10 triệu cho Y; Y được chấp thuận 10 triệu theo giới hạn của đề. Sau đó tổng đã chi và cam kết là 90 triệu.

Ngân hàng báo thất bại không xóa nghĩa vụ X và không mở lại 25 triệu cho Y. Cần đối soát, sửa chỉ dẫn nếu hợp lệ và thanh toán lại có kiểm soát trên cùng nghĩa vụ. X-NEW phải được liên kết/phát hiện là yêu cầu gửi lại của X, không tạo thêm cam kết 25 triệu. Không kết luận gian lận chỉ vì mã yêu cầu thay đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã qua thời gian chờ ban đầu” không đủ để kết luận đã đạt điều kiện sống thêm?
2. Một quyền lợi hoàn trả viện phí cùng hợp đồng có bắt buộc chờ bộ đếm của quyền lợi bệnh hiểm nghèo không?
3. Trong tình huống chính, vì sao không dùng mức 300 triệu dù ngày hoàn thành sống thêm sau 10/09?
4. Phân biệt “chưa đến ngưỡng”, “thiếu chứng cứ” và “không đạt có căn cứ” bằng một hành động nghiệp vụ cho mỗi loại.
5. Bên mua, người được bảo hiểm, người thụ hưởng và người nhận tiền có nhất thiết là một người không?
6. Vì sao khi M1 bổ sung hóa đơn phải tính tổng lũy kế thay vì áp dụng lại khấu trừ cho phần mới?
7. Vì sao chỉ tìm yêu cầu đã thanh toán thành công là chưa đủ để chống chi trùng?
8. Nếu người được bảo hiểm chết sau ngưỡng trước khi nhận tiền, hai vấn đề nào phải tách để xử lý?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Hai điều kiện có điểm bắt đầu, phạm vi và mục đích khác nhau; vượt bộ đếm từ hiệu lực không chứng minh còn sống qua ngưỡng sau sự kiện.
2. Không tự động. Phải xem điều kiện và quan hệ phụ thuộc cụ thể của quyền lợi viện phí; cùng hợp đồng không đồng nghĩa cùng bộ điều kiện.
3. Sự kiện được xác định 01/09, thuộc phiên bản 200 triệu; phụ lục 10/09 không hồi tố. Hoàn thành sống thêm không đổi ngày sự kiện của ca.
4. Chưa đến ngưỡng: giữ chờ và hẹn đánh giá lại. Thiếu chứng cứ: yêu cầu hoặc xác minh đúng nội dung. Không đạt có căn cứ: lập kết luận đúng quyền lợi và xem các quyền lợi khác độc lập.
5. Không. Phải xác minh vai trò và căn cứ nhận tiền của từng quyền lợi; người nộp hồ sơ hoặc đóng phí không mặc nhiên nhận mọi khoản.
6. Khấu trừ và quyền lợi đã xử lý thuộc cùng hồ sơ/nhóm/kỳ; tính rời có thể trừ hai lần hoặc chi lại phần cũ. Cần xác định tổng quyền lợi mới và chênh lệch nghĩa vụ.
7. Nghĩa vụ đã duyệt nhưng chưa trả cũng có thể bị tạo lặp; thanh toán thất bại cũng không chứng minh nghĩa vụ đã bị hủy.
8. Tách kết quả điều kiện sống thêm đã đạt khỏi việc xác định quyền hưởng còn lại và người có quyền nhận sau tử vong; không tự động đổi một kết quả thành kết quả kia.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định đúng mã quyền lợi, người được bảo hiểm và chủ thể phải đáp ứng sống thêm.
- [ ] Đã xác minh vai trò riêng của bên mua, người thụ hưởng, người gửi và người nhận tiền.
- [ ] Đã lấy đúng bộ hợp đồng, phụ lục và phiên bản có hiệu lực tại ngày sự kiện.
- [ ] Đã định nghĩa ngày sự kiện theo quyền lợi, không lấy ngày tiếp nhận thay thế.
- [ ] Đã tách ngày phát sinh tài liệu, ngày ký xác nhận và ngày nhận tài liệu.
- [ ] Đã phân biệt chờ ban đầu, sống thêm, xác nhận tình trạng và khoảng cách lần hưởng.
- [ ] Đã ghi mốc bắt đầu, đơn vị thời gian, quy ước ranh giới và độ chính xác dữ liệu.
- [ ] Đã xác nhận ngoại lệ áp dụng cho chính điều kiện nào, không chuyển ngoại lệ tùy tiện.
- [ ] Đã có đường xử lý hồ sơ đến trước ngưỡng và công việc đánh giá lại.
- [ ] Đã phân biệt thiếu bằng chứng với bằng chứng cho thấy không đạt.
- [ ] Đã chỉ rõ chứng cứ được chấp nhận và người có thẩm quyền xác minh.
- [ ] Đã xử lý riêng trường hợp tử vong trước ngưỡng và sau ngưỡng trước thanh toán.
- [ ] Đã giữ các quyền lợi không phụ thuộc sống thêm ở nhánh đánh giá phù hợp.
- [ ] Đã liên kết hồ sơ bổ sung, chứng từ mới và yêu cầu gửi lại với sự kiện gốc.
- [ ] Đã kiểm tra trùng trên cả đã thanh toán lẫn nghĩa vụ đang được cam kết.
- [ ] Đã phân biệt chi cố định với hoàn trả chi phí và quan hệ giảm quyền lợi nếu có.
- [ ] Đã tính khấu trừ, tỷ lệ và giới hạn theo đúng nhóm, kỳ và số liệu lũy kế.
- [ ] Đã bảo vệ hạn mức chung trước các phê duyệt đồng thời, không trừ trùng lúc thanh toán.
- [ ] Đã tách thất bại giao dịch khỏi hủy nghĩa vụ và kiểm soát thanh toán lại.
- [ ] Đã lưu căn cứ quyết định, lịch sử điều chỉnh và quyền truy cập dữ liệu nhạy cảm.

**Kết luận:** Một thiết kế đúng không chỉ biết ngày nào hết bộ đếm. Nó phải giải thích được người nào, quyền lợi nào, sự kiện nào, phiên bản nào, chứng cứ nào và số tiền còn có thể cam kết nào đã dẫn đến quyết định, đồng thời xử lý nhất quán khi hồ sơ được bổ sung hoặc giao dịch chưa hoàn tất.

## Tài liệu tham khảo

Các tài liệu sau là nguồn sơ cấp được đối chiếu ngày **17/12/2026**. Chúng hỗ trợ cách hiểu cấu trúc điều khoản và các ví dụ đã dẫn; toàn bộ tình huống số học, trạng thái và thiết kế trong bài là mô hình học tập do bài đặt ra. Không ghép điều kiện từ nhiều sản phẩm thành một hợp đồng tưởng tượng rồi dùng để giải quyết hồ sơ thực.

1. [Văn bản hợp nhất 31/VBHN-VPQH năm 2026 – Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Tham khảo Điều 17–19 về cấu trúc nội dung hợp đồng, bằng chứng giao kết và điều khoản loại trừ. Không dùng văn bản này để suy ra một số ngày sống thêm chung cho mọi quyền lợi.
2. [Prudential – Quy tắc điều khoản PRU-NĂNG ĐỘNG](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/san-pham-bao-hiem/pru-nang-dong-tnc.pdf) và [trang giới thiệu chính thức của sản phẩm](https://www.prudential.com.vn/vi/san-pham-bao-hiem/cham-soc-suc-khoe/san-pham-bao-hiem-nghiep-vu-suc-khoe-pru-nang-dong/). Dùng để quan sát điều kiện sống thêm gắn với quyền lợi bệnh lý được chỉ rõ và sự cần thiết của định nghĩa đi kèm. Bản giới thiệu không thay thế bộ hợp đồng của người tham gia.
3. [Cathay – Quy tắc và điều khoản bảo hiểm hỗn hợp giáo dục 2022](https://www.cathaylife.com.vn/resource/public/image/files/QTDK%20BH%20hon%20hop%20giao%20duc%202022.pdf). Tham khảo khoản 7.1–7.2 về cách tách thời gian chờ, thời gian sống, chủ thể và các quyền lợi chịu điều kiện này. Không mở rộng ví dụ này sang quyền lợi hoặc phiên bản khác.
