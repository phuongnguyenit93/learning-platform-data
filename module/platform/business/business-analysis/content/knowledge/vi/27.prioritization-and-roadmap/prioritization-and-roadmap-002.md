# Sử dụng MoSCoW, Kano và mô hình chấm điểm khi phù hợp

## 1. Ba công cụ, ba câu hỏi khác nhau

Một danh sách yêu cầu có thể chứa kiểm soát bắt buộc, mong muốn làm việc thuận tiện hơn, ý tưởng tạo trải nghiệm mới và công việc dữ liệu làm nền. Nếu dùng một cách xếp hạng cho tất cả, nhóm dễ đưa một màn hình hấp dẫn lên trước điều kiện để vận hành đúng, hoặc gọi mọi mục là “ưu tiên cao” mà không có phạm vi thực hiện khả thi.

Ba công cụ trong bài trả lời các câu hỏi bổ sung nhau:

- **MoSCoW:** trong một phạm vi và thời hạn đã chốt, phần nào phải có, phần nào nên có, phần nào có thể có và phần nào chưa thực hiện đợt này?
- **Kano:** sự có mặt hoặc thiếu vắng của một năng lực ảnh hưởng đến kỳ vọng và hài lòng của những nhóm người dùng nào?
- **Mô hình chấm điểm:** với các tiêu chí và bằng chứng đã thống nhất, những hạng mục có thể đánh đổi nên được so sánh ra sao?

BA cần chọn công cụ theo quyết định đang chờ, không chỉ vì một biểu mẫu được dùng quen. Cùng một yêu cầu có thể có ba loại thông tin: bắt buộc cho vận hành, được người dùng coi là điều hiển nhiên, và không được đưa vào vòng điểm bù trừ. Những thông tin đó không mâu thuẫn vì chúng trả lời các câu hỏi khác nhau.

Sau bài học, người học có thể chọn cách ưu tiên phù hợp, diễn đạt lý do, nhận ra giới hạn bằng chứng và chuyển kết quả thành một lộ trình có phụ thuộc. Người học cũng biết khi nào cần quay lại nhu cầu, quy tắc hoặc dữ liệu thay vì tiếp tục tranh luận điểm số.

**Phạm vi ví dụ:** bài dùng quy trình duyệt phiếu chi phí. Toàn bộ danh sách, khối lượng, công sức, kết quả khảo sát và điểm số bổ sung đều là giả định học tập, không phải kết quả khảo sát hoặc triển khai thật. Các ca hoàn tiền, CRM, ba nhà cung cấp và API giao hàng không được cộng vào ví dụ này.

## 2. Chuẩn bị trước khi chọn phương pháp

Cần làm rõ ít nhất năm nội dung:

1. Quyết định là chốt phạm vi một đợt, tìm hiểu kỳ vọng hay xếp thứ tự đầu tư?
2. Mốc thời gian và năng lực thực hiện nào được xét?
3. Đơn vị so sánh là kết quả, hạng mục có thể nghiệm thu hay ý tưởng chưa phân rã?
4. Điều kiện nghiệp vụ hoặc ràng buộc nào không được phép đánh đổi?
5. Ai có quyền xác nhận phạm vi, tiêu chí và thay đổi ưu tiên?

Một hạng mục “hoàn thiện toàn bộ hệ thống” không thể so trực tiếp với “thêm một bộ lọc” như thể cùng kích thước. Cần phân rã thành đơn vị có kết quả và điều kiện nghiệm thu đủ rõ. Ngược lại, không tách nhỏ một kiểm soát thành nhiều phần dễ đạt rồi cho phép bỏ một phần quan trọng.

Một lộ trình cũng cần các hạng mục nền như danh mục người duyệt, dữ liệu sự kiện và kiểm tra quyền. Người dùng có thể không yêu cầu chúng bằng tên, nhưng chúng cần để đạt kết quả được yêu cầu. Không cho điểm thấp chỉ vì chúng ít xuất hiện trong câu trả lời khảo sát.

Trước khi chấm, nên có mã hạng mục, nhu cầu liên quan, kết quả kỳ vọng, cách nghiệm thu, phụ thuộc, ước lượng và nguồn bằng chứng. Nếu còn là ý tưởng mơ hồ, có thể ưu tiên làm rõ hoặc thử giả thuyết thay vì tự gán công sức và lợi ích chắc chắn.

## 3. Giữ các kiểm soát nghiệp vụ trước mọi cơ chế ưu tiên

Trong ca duyệt, các quy tắc phải được giữ đúng:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Không chấp nhận 0, số âm hoặc phần thập phân; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hay giao hàng chờ chưa phải là người có thẩm quyền đã duyệt. Cần tách các sự kiện giao, bắt đầu và hoàn tất trong quy trình cùng dữ liệu.

Không được dùng mức hài lòng cao của một tính năng để bù hành vi chọn cấp khi thiếu chứng từ. Không dùng tổng điểm chi phí tốt để cho phép làm tròn số thập phân. Những hành vi cần đạt là điều kiện trước khi chấp nhận luồng vận hành thật trong phạm vi này.

Có thể chia các phần phát triển hoặc kiểm tra ra theo thứ tự kỹ thuật. Nhưng việc hoàn thành một phần không có nghĩa được phát hành luồng thật khi kiểm soát còn thiếu. Một nguyên mẫu chỉ phục vụ học tập hoặc kiểm chứng phải được ghi rõ phạm vi, không trình bày như một bản vận hành đã đáp ứng toàn bộ.

## 4. MoSCoW: chốt mức cần thiết trong một phạm vi cụ thể

MoSCoW sử dụng bốn nhóm:

| Nhóm | Cách hiểu khi chốt một đợt | Câu hỏi kiểm tra |
|---|---|---|
| Must have | Không có thì không thể chấp nhận kết quả của đợt theo các điều kiện đã xác nhận | Nếu thiếu, có thật sự phải hoãn hoặc đổi phạm vi không? |
| Should have | Rất quan trọng, nhưng có cách tạm thời được chấp nhận nếu chưa làm ngay | Cách tạm là gì, ai làm, dùng được bao lâu và có giá gì? |
| Could have | Có giá trị nhưng có thể bỏ khỏi đợt với tác động chấp nhận được | Nếu không đủ năng lực, có thể chủ động lùi không? |
| Won’t have this time | Được ghi nhận nhưng không thuộc phạm vi đợt đang xét | Có nói rõ là chưa làm đợt này, không phải cấm mãi mãi không? |

Các chữ trong tên phương pháp không phải phần trăm công sức. Bài không tự áp một tỷ lệ chuẩn cho Must, Should hay Could. Năng lực và phần dự phòng phải được nhóm xác nhận theo hoàn cảnh.

MoSCoW không tự xếp thứ tự tất cả mục trong một nhóm. Hai mục Should vẫn có thể khác giá trị, phụ thuộc và công sức. Muốn chọn giữa chúng có thể cần bằng chứng, phương pháp chấm hoặc thảo luận thêm.

Phân loại phải gắn mốc. Một mục Should trong bản thử có thể trở thành Must trước vận hành, nếu điều kiện chấp nhận khác nhau. Không dùng sự thay đổi nhãn để bỏ quy tắc đã xác nhận; cần diễn đạt đúng phạm vi và loại kết quả.

## 5. Cách tổ chức thảo luận MoSCoW

Một buổi làm việc có thể gồm:

1. Chốt kết quả đợt và điều kiện chấp nhận.
2. Đọc từng hạng mục theo hành vi và bằng chứng, không chỉ tên tính năng.
3. Xác định Must bằng hậu quả thiếu nó trong phạm vi đó.
4. Với Should, ghi cách tạm được chấp nhận cùng chi phí và người chịu trách nhiệm.
5. Với Could, xác định phần có thể bỏ khi nguồn lực không đủ.
6. Ghi rõ Won’t this time và điều kiện xem xét lại nếu có.
7. Kiểm tra tổng công sức, phụ thuộc và năng lực thực hiện.
8. Chốt người có quyền đổi phạm vi và lý do từng nhóm.

Một cách tạm chỉ hợp lệ nếu vẫn đạt các kiểm soát bắt buộc và được tổ chức chấp thuận. “Kế toán tự nhớ để không giao sai” chưa phải cách tạm có bằng chứng. Cần biết quy tắc được kiểm tra thế nào, ai làm, dấu vết gì được giữ và khối lượng có khả thi không.

Nếu tổng Must vượt năng lực, không đổi nhãn một kiểm soát bắt buộc chỉ để bảng cân. Có thể thu hẹp số đơn vị, loại giao dịch, tăng thời gian hoặc nguồn lực, hoặc tách một phần kết quả có thể chấp nhận độc lập. Những thay đổi đó cần thẩm quyền và cập nhật tiêu chí nghiệm thu.

Không gọi mọi yêu cầu của bên có ảnh hưởng là Must mà không xét hậu quả và phạm vi. Cũng không dùng từ Could như đánh giá rằng một nhu cầu không quan trọng trong mọi thời điểm; nó chỉ nói mức cần thiết của đợt đang chốt.

## 6. Kano: tìm hiểu kỳ vọng và hài lòng theo nhóm người dùng

Kano giúp phân biệt các kiểu tác động của một năng lực lên sự hài lòng. Trong cách diễn giải của bài:

| Nhóm thường gặp | Cách hiểu | Ví dụ giả thuyết trong ca duyệt |
|---|---|---|
| Nhu cầu cơ bản | Khi thiếu gây khó chịu, có mặt đúng mức có thể được coi là điều đương nhiên | Biết hồ sơ có được gửi thành công không |
| Nhu cầu theo mức thực hiện | Làm tốt hơn trong một khoảng phù hợp có thể tăng hài lòng; làm kém làm giảm hài lòng | Dễ và nhanh tìm được trạng thái phiếu |
| Yếu tố hấp dẫn | Có thể tạo thích thú khi xuất hiện, nhưng thiếu chưa chắc gây bất mãn | Một gợi ý hỗ trợ mới mà người dùng chưa kỳ vọng |
| Ít ảnh hưởng | Có hoặc không ít làm thay đổi hài lòng trong nhóm đang xét | Một tùy chọn trình bày mà nhóm hiếm dùng |
| Kỳ vọng ngược | Một số người muốn điều ngược lại hoặc thấy tính năng gây phiền | Tự nhận thông báo quá thường xuyên |

Các ví dụ trên chỉ là giả thuyết, chưa phải kết quả khảo sát. Không tự gắn một tính năng vào nhóm hấp dẫn vì người thiết kế thích nó. Nhóm còn có thể nhận các câu trả lời mâu thuẫn hoặc khó hiểu, cần kiểm tra câu hỏi, bối cảnh và chất lượng phản hồi thay vì ép vào một nhãn thuận lợi.

Một nhu cầu cơ bản theo Kano không tự đồng nghĩa Must của một đợt. Must còn do điều kiện nghiệp vụ, phạm vi và khả năng chấp nhận quyết định. Ngược lại, một kiểm soát dữ liệu có thể là Must dù người dùng không nhận ra hoặc không quan tâm trong khảo sát.

Kết quả phụ thuộc vai trò, bối cảnh và thời điểm. Điều hấp dẫn hôm nay có thể trở thành kỳ vọng cơ bản sau khi được dùng quen. Một thông báo phù hợp với người gửi có thể gây quá tải cho người duyệt. Nên giữ phân đoạn thay vì chỉ một nhãn toàn tổ chức.

## 7. Thu thập dữ liệu Kano mà không dẫn câu trả lời

Một cách khảo sát thường dùng là đặt cặp câu hỏi về cùng một năng lực:

- Người dùng cảm thấy thế nào nếu năng lực có mặt?
- Người dùng cảm thấy thế nào nếu năng lực không có mặt?

Các mức trả lời cần phân biệt thích, coi là điều phải có, không quan tâm, chấp nhận được và không thích. Hai câu phải mô tả cùng một mức hành vi. Nếu câu có nói “thông báo đúng lúc, rất hữu ích” còn câu không có nói “không biết gì và bỏ lỡ”, nhóm đang dẫn người trả lời bằng hai mô tả không tương xứng.

Ví dụ trung tính hơn:

> Có: “Sau khi gửi, bạn có thể xem trạng thái xử lý hiện tại của phiếu.”
>
> Không có: “Sau khi gửi, bạn không có màn hình xem trạng thái xử lý hiện tại của phiếu.”

Cần nêu điều kiện bối cảnh và dùng một quy tắc phân loại cặp trả lời được thống nhất trước. Không chỉ đếm câu “thích khi có” rồi gọi tất cả là hấp dẫn. Một người có thể thích khi có và rất không thích khi thiếu; đó là thông tin khác với thích khi có nhưng chấp nhận khi không có.

BA nên thử câu hỏi trước, xác định người tham gia, vai trò, số phản hồi hợp lệ, cách xử lý không hiểu hoặc mâu thuẫn và cách lưu cặp phản hồi. Nếu dùng một bảng quy đổi hoặc biến thể thang, cần ghi rõ để người khác kiểm tra lại, không tự ghép những quy tắc khác nhau giữa các nhóm.

Một bộ khảo sát nhỏ không đại diện toàn bộ người dùng. Số đông cũng không thay thế một kiểm soát bắt buộc hoặc nhu cầu của một vai trò có trách nhiệm đặc biệt. Nếu nhóm dữ liệu ít người nhưng chịu trách nhiệm đối soát, việc họ cần dữ liệu đúng không thể bị xóa bằng biểu quyết của nhóm đông hơn.

## 8. Mô hình chấm điểm: dùng cho sự đánh đổi có định nghĩa

Chấm điểm có ích khi cần so sánh các hạng mục đủ rõ, có tiêu chí và bằng chứng tương đương. Cần tách các điều kiện không được bù trừ trước khi tính.

Một mô hình đơn giản có thể dùng điểm 1–5 và trọng số tổng 100:

**Điểm quy đổi = trọng số × điểm đánh giá / 5.**

**Tổng điểm = tổng các điểm quy đổi.**

Cần định nghĩa hướng tốt hơn. Nếu tiêu chí là công sức, có thể chuyển thành “mức thuận lợi về công sức” với điểm cao cho ít công sức hơn, hoặc dùng cách so khác đã thống nhất. Không để tiêu chí giá trị dùng điểm cao là tốt nhưng công sức cũng điểm cao cho rất tốn công rồi cộng như cùng hướng.

Trọng số thể hiện ưu tiên trong khoảng thang đã định. Thang 1–5 không tự có khoảng cách hoàn hảo; phép cộng giả định cách quy đổi đủ phù hợp cho việc so sánh. Giữ dữ liệu gốc, quy tắc chấm và giới hạn. Không gọi 80 điểm là 80% xác suất thành công hay lợi ích tiền tệ.

Các tiêu chí cần tránh đếm trùng. “Nhiều người được hưởng” và “tổng lợi ích người dùng” có thể cùng phản ánh một phần quy mô nếu không làm rõ. Công việc nền cũng có thể tạo giá trị qua hạng mục phụ thuộc; không coi nó không có giá trị chỉ vì không có người dùng trực tiếp.

Thông tin thiếu không tự được điểm 0 như thể đã chứng minh không có giá trị, cũng không tự được điểm 5 vì lời hứa. Ghi chưa đủ bằng chứng, làm rõ hoặc phân tích khoảng theo quy tắc. Nếu thông tin thiếu là điều kiện bắt buộc, không dùng khoảng tổng điểm để cho qua.

## 9. Danh sách giả lập cho một đợt cải tiến luồng duyệt

Giả định tổ chức có một đợt dự kiến hỗ trợ luồng thực, từ gửi phiếu đến quyết định duyệt và quan sát xử lý. Đây là phạm vi học tập cần chủ quy trình xác nhận khi làm thật.

| Mã | Hạng mục | Điều kiện nghiệm thu hoặc kết quả | Công sức giả lập |
|---|---|---|---:|
| H1 | Kiểm tra số tiền nguyên dương | Chặn 0, âm, thập phân trước chọn cấp; không làm tròn | 2 đơn vị |
| H2 | Kiểm tra chứng từ trước phân cấp | Thiếu chứng từ thì trả lại, chưa tạo cấp | 3 |
| H3 | Chọn đúng cấp và kiểm soát người ghi quyết định | Dưới/từ 20 triệu đúng cấp; người không có quyền không ghi quyết định | 4 |
| H4 | Dữ liệu sự kiện, lịch sử và số đo nền | Giữ giao đầu, sửa cấp, bắt đầu, chưa bắt đầu, thiếu mốc; đối chiếu được | 4 |
| H5 | Thông báo trạng thái chủ động có tùy chọn nhận | Người dùng biết đổi trạng thái theo tần suất được chấp nhận | 4 |
| H6 | Bộ lọc hàng chờ theo đơn vị | Người phụ trách tìm được phần việc trong đúng phạm vi quyền | 2 |
| H7 | Tóm tắt công việc cần xử lý theo ngày | Có danh sách đúng, không bỏ phiếu ngoài nhóm dễ xử lý | 3 |
| H8 | Gợi ý trình bày màn hình theo thói quen | Ý tưởng trải nghiệm cần kiểm chứng trước | Chưa ước lượng |

“Đơn vị công sức” là cùng một thước đo kế hoạch giả lập trong bài, không phải ngày, tiền hoặc cam kết của một đội thật. Chúng được giả định cộng được để minh họa năng lực. Trong thực tế phải dùng ước lượng của đội làm việc và xét kỹ năng, phụ thuộc, thời gian chờ cùng rủi ro.

H3 có thêm kiểm tra quyền ghi quyết định là yêu cầu bổ sung được giả định cho phạm vi phát hành; không chỉ chọn đúng tên cấp là đã duyệt đúng thẩm quyền. H4 là phần tối thiểu đo được; các tiện ích hiển thị nâng cao không nằm hết trong H4.

Phụ thuộc chính:

- H2 và H3 cần cùng mô hình quy tắc với H1; không phát hành H3 bỏ bước kiểm tra trước đó.
- H4 phải dựa trên sự kiện đúng nghĩa của luồng, có danh mục và mã phiếu liên kết.
- H6 cần H4 và danh mục đơn vị, quyền xem được xác nhận.
- H5 và H7 cần nguồn trạng thái, sự kiện và quy tắc người nhận đúng; không dùng một phép chấm điểm để bỏ phụ thuộc đó.
- H8 chưa rõ giá trị và công sức nên phù hợp để khám phá trước, không tự đưa vào kế hoạch như một tính năng đã sẵn sàng.

## 10. Áp dụng MoSCoW cho đợt giả lập

Giả định H1–H4 gồm cả cách tra cứu trạng thái tối thiểu đúng quyền, đã nằm trong phạm vi và ước lượng lõi. H5 là thông báo chủ động, không phải điều kiện duy nhất để người dùng biết có gửi thành công hay không. Nếu thực tế chưa có cách tra cứu tối thiểu, phải bổ sung yêu cầu, công sức và phân loại lại; không tự coi nó miễn phí.

Giả định chủ quy trình chấp nhận việc người dùng chủ động tra cứu trạng thái trong một đợt nếu chưa có H5. Cách tạm cần hướng dẫn, đầu mối hỗ trợ và phạm vi được xác nhận. Bài không tuyên bố một tổ chức thật đã chấp nhận cách này.

| Hạng mục | MoSCoW trong đợt | Lý do và điều kiện |
|---|---|---|
| H1 | Must | Không thể chấp nhận luồng thật nhận số tiền không hợp lệ rồi chọn cấp |
| H2 | Must | Thứ tự chứng từ trước chọn cấp là yêu cầu cần giữ |
| H3 | Must | Đúng ngưỡng và quyền ghi quyết định trong phạm vi giả lập |
| H4 | Must | Đợt yêu cầu có dữ liệu kiểm tra chờ và sai cấp đúng định nghĩa |
| H5 | Should | Quan trọng cho việc cập nhật chủ động; có cách tra cứu tạm được giả định chấp nhận |
| H6 | Should | Hỗ trợ người phụ trách tìm phần việc; có thể tra cứu tối thiểu theo quyền nếu phải lùi, nhưng công sức cao hơn |
| H7 | Could | Có thể lùi nếu chưa đủ năng lực, chưa có bằng chứng cần nó như điều kiện phát hành |
| H8 | Won’t this time | Ý tưởng chưa được làm rõ giá trị và công sức; không đưa vào phạm vi tính năng của đợt |

Tổng Must là 2 + 3 + 4 + 4 = **13 đơn vị**. Đây không phải bốn ưu điểm có thể đổi chác; chúng cùng tạo điều kiện chấp nhận luồng thật của đợt.

Won’t this time với H8 không cấm khám phá trong tương lai. Nếu tổ chức muốn khảo sát H8 ngay, phải có một hạng mục khám phá với công sức, đầu ra và quyền phân bổ riêng, không giấu vào “không làm”.

Không thể kết luận H5 hay H6 chắc chắn sẽ có chỉ vì là Should. MoSCoW là cách chốt mức cần thiết; còn phải xét công sức, phụ thuộc, cách tạm và năng lực thực hiện. Bản phạm vi cuối cần ghi mục nào đã được chọn và mục nào bị lùi, không để người dùng hiểu mọi Should đều đã được cam kết.

## 11. Ví dụ Kano: giữ khác biệt giữa người gửi và người xử lý

Bảng sau là **kết quả tổng hợp giả lập** cho H5, không phải khảo sát đã thực hiện. Giả định các cặp trả lời đã được phân loại theo một quy tắc thống nhất; bài không cung cấp từng cặp phản hồi, nên chưa có đủ dữ liệu để kiểm tra lại việc phân loại mỗi người.

| Nhóm người tham gia | Cơ bản | Theo mức thực hiện | Hấp dẫn | Ít ảnh hưởng | Ngược | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| Người gửi phiếu | 6 | 4 | 1 | 1 | 0 | 12 |
| Người duyệt | 0 | 1 | 1 | 2 | 2 | 6 |
| Người kiểm tra, đối chiếu | 0 | 2 | 0 | 4 | 0 | 6 |
| **Tổng** | **6** | **7** | **2** | **7** | **2** | **24** |

Cách đọc phù hợp:

- Trong mẫu người gửi, có nhiều phản hồi coi thông báo là cơ bản hoặc gắn hài lòng với mức thực hiện. Cần làm rõ họ mong thông báo điều gì và khi nào.
- Một số người duyệt có phản hồi ngược; có thể họ không muốn bị làm phiền. Cần hỏi tiếp thay vì kết luận họ phản đối mọi cách cập nhật trạng thái.
- Người kiểm tra có nhiều phản hồi ít ảnh hưởng với H5, nhưng điều đó không có nghĩa dữ liệu đúng ở H4 kém quan trọng.
- Tổng theo mức thực hiện và ít ảnh hưởng cùng bằng bảy. Không có cơ sở gắn một nhãn duy nhất rõ ràng cho toàn bộ tổ chức từ bảng này.

Các con số mô tả bộ mẫu giả lập, không phải tỷ lệ đại diện chắc chắn. Chưa có cặp phản hồi, cách chọn người và kiểm tra câu hỏi thì độ tin cậy của kết luận còn hạn chế.

Thông tin Kano có thể dẫn tới **thiết kế khác**, không chỉ thứ hạng khác. Ví dụ, thông báo theo vai trò, gộp theo khoảng thời gian hoặc cho chọn nhận có thể cần được khám phá. Không tự ghi các cách đó đã được người dùng chấp nhận; phải thử lại bằng tình huống đủ rõ.

H5 vẫn có thể là Should của đợt vì có cách tra cứu tối thiểu được giả định chấp nhận. Không tự nâng nó lên Must chỉ vì sáu người gửi phản hồi cơ bản, hoặc hạ xuống Could vì bảy người trong tổng bảng ít quan tâm. Cần nối kỳ vọng với mục tiêu đợt, ảnh hưởng và điều kiện chấp nhận.

Nếu nghiên cứu cho thấy cách tra cứu tạm không đáp ứng nhu cầu thiết yếu, nhóm phải cập nhật căn cứ và phạm vi cùng chủ quy trình. Sự thay đổi cần được ghi, không lấy nhãn Kano để tự thay quyền quyết định.

## 12. Chấm điểm H5, H6, H7 sau khi giữ phần bắt buộc

Ma trận này chỉ dùng cho ba hạng mục ưu tiên có thể đánh đổi. H1–H4 được giữ ở tầng bắt buộc, không đưa vào cùng phép cộng để tranh điểm với tiện ích.

Giả định nhóm thống nhất bốn tiêu chí:

| Tiêu chí | Trọng số | Cách chấm dùng trong bài |
|---|---:|---|
| K1. Giá trị vận hành | 40 | 5: cải thiện trực tiếp một nhu cầu lặp lại rộng trong phạm vi; 4: cải thiện rõ một công việc quan trọng; 3: lợi ích hữu ích nhưng hẹp hơn; 2: tác động nhỏ; 1: chưa rõ tác động. Mỗi điểm cần có lập luận và bằng chứng |
| K2. Mức cần sớm trong đợt | 20 | 5: cần xử lý sớm theo vấn đề đã xác nhận; 4: lùi một đợt gây ảnh hưởng đáng kể nhưng có cách tạm; 3: lùi được với tác động chấp nhận; 2: ít nhạy thời điểm; 1: chưa có căn cứ cần sớm |
| K3. Thuận lợi về công sức | 25 | Ước lượng 1–2 đơn vị: 5; 3 đơn vị: 4; 4 đơn vị: 2; từ 5 đơn vị: 1. Đây là thang bậc giả lập; chưa có ước lượng thì chưa chấm |
| K4. Mức bằng chứng cho ước lượng giá trị | 15 | 5: có kiểm tra trong phạm vi đủ tương đồng để lập kế hoạch; 4: có bộ mẫu nhưng còn giới hạn; 3: có chỉ dấu và giả thuyết chưa được thử đầy đủ; 2: chủ yếu ý kiến; 1: rất ít căn cứ |
| **Tổng** | **100** | |

Các thang định tính cần người đánh giá thống nhất nội dung. Điểm cao K4 không là bảo đảm thành công hoặc tỷ lệ xác suất. Nếu dùng thông tin hài lòng ở K1, K4 chỉ phản ánh mức kiểm chứng của ước lượng đó, không thưởng lại cùng một mức hài lòng như một lợi ích độc lập.

Dữ kiện và điểm dưới đây là giả định bổ sung cho bài, chưa phải kết quả nghiên cứu thật:

| Hạng mục | Lập luận điểm giả lập | K1 | K2 | K3 | K4 |
|---|---|---:|---:|---:|---:|
| H5 | Giá trị cập nhật chủ động rộng, có chỉ dấu từ mẫu Kano nhưng thiết kế nhận chưa được thử đầy đủ; có cách tạm | 5 | 4 | 2 | 3 |
| H6 | Hữu ích rõ cho công việc xử lý; vấn đề tìm hàng chờ được giả định xác nhận cần sớm; bộ thử trong phạm vi kế hoạch cho đủ căn cứ | 4 | 5 | 5 | 5 |
| H7 | Hữu ích nhưng hẹp hơn, có thể lùi; có bộ mẫu còn giới hạn; công sức ba đơn vị | 3 | 3 | 4 | 4 |

Không có dữ liệu bằng chứng mới cho H6 hoặc H7 được đọc từ hệ thống. Những lập luận trên là đầu vào giả lập để thực hành phép tính. Khi áp dụng thật phải dẫn hiện vật, mẫu và giới hạn thay cho một câu khẳng định chung.

### 12.1. Điểm quy đổi

| Hạng mục | K1 × 40/5 | K2 × 20/5 | K3 × 25/5 | K4 × 15/5 | Tổng |
|---|---:|---:|---:|---:|---:|
| H5 | 40 | 16 | 10 | 9 | **75** |
| H6 | 32 | 20 | 25 | 15 | **92** |
| H7 | 24 | 12 | 20 | 12 | **68** |

Theo mô hình này, H6 đứng trước H5, rồi H7. H5 có chỉ dấu hài lòng đáng quan tâm nhưng công sức cao hơn và mức kiểm chứng thấp hơn trong bộ giả định. Điểm 92 không nói H6 tạo đúng 92 đơn vị giá trị thực hoặc chắc chắn đạt kết quả.

Ma trận không tự đổi MoSCoW. H5, H6 vẫn là Should theo phạm vi; H7 vẫn Could. Nếu tổ chức muốn dùng thứ tự điểm để thay mức cần thiết, phải xem lại căn cứ chứ không để công thức tự quyết định.

### 12.2. Kiểm tra một giả định điểm

Xét độc lập kịch bản: sau làm rõ, H5 chỉ có K1 bằng 3 thay vì 5, những phần khác giữ nguyên. Khi đó H5 mất 40 × 2/5 = 16 điểm, còn **59**. H7 ở 68 sẽ đứng trước H5 trong riêng mô hình điểm.

Đây là độ nhạy của giả định, không phải dữ liệu mới. Nó gợi ý cần kiểm chứng giá trị và mức ảnh hưởng của H5 trước khi chốt. Không tự đổi điểm để làm một hạng mục được ưa thích thắng, và không tự cho phép một Could thay một Should chỉ từ thứ hạng này.

Một mâu thuẫn giữa các công cụ là tín hiệu cần thảo luận câu hỏi, phạm vi và bằng chứng. Nó không tự chứng minh một công cụ sai hoặc phải ép cả ba cho cùng đáp án.

## 13. Từ kết quả ưu tiên tới phạm vi và lộ trình

Giả định năng lực dành cho danh sách là **19 đơn vị** trong đợt, đã được đội tính sau phần dự phòng của kế hoạch. Bài không chỉ định dự phòng bao nhiêu hoặc có một tỷ lệ chuẩn; 19 chỉ là năng lực giả lập còn lại cho các hạng mục ở bảng.

- H1–H4: 13.
- H6: 2.
- H5: 4.
- Tổng: **19**.

Một phạm vi đề xuất là giữ H1–H4, làm H6 và H5, lùi H7 và H8. Phần lõi cần được kiểm tra như một luồng hoàn chỉnh trước dùng thật. H6 và H5 chỉ được xác nhận sau khi nguồn dữ liệu, quyền và phụ thuộc đủ.

Không nên chỉ vẽ H6 lên đầu một lịch vì nó được 92 điểm. H6 cần H4; H4 cần sự kiện đúng từ luồng. Trình tự xây dựng có thể làm song song một số phần nếu đội xác nhận khả thi, nhưng thứ tự nghiệm thu và điều kiện chấp nhận vẫn phải rõ.

Một mô tả lộ trình theo kết quả có thể là:

| Phần | Kết quả cần đạt | Điều kiện chuyển tiếp |
|---|---|---|
| Làm rõ và chuẩn bị | Quy tắc, vai trò, danh mục, định nghĩa sự kiện được thống nhất | Có dữ liệu thử và tiêu chí nghiệm thu |
| Xây và kiểm tra lõi | H1–H4 hoạt động nhất quán, đủ bằng chứng về đầu vào, cấp và số đo | Đạt kiểm soát bắt buộc trước luồng thật |
| Thêm hỗ trợ xử lý | H6 lọc đúng hàng chờ trong quyền; H5 thông báo đúng trạng thái và người nhận theo thiết kế được chấp nhận | Thử từng phần và điểm nối, không chỉ màn hình |
| Xem lại phần chưa làm | H7, H8 được xét cùng bằng chứng mới và năng lực đợt sau | Không mặc định mọi mục bị lùi đều sẽ thực hiện |

Lộ trình này chưa có ngày cam kết vì đề không cung cấp lịch, kỹ năng và thời gian chờ thực. Tổng công sức không tự đổi thành thời hạn. Đội thực hiện cần xác nhận ước lượng, phụ thuộc và năng lực theo vai trò.

### Khi năng lực giảm còn 18

Giữ Must 13, còn 5. H6 và H5 cần 6 nên không thể hứa cả hai trong bộ ước lượng hiện tại. Các lựa chọn cần thảo luận có thể là:

- Giữ H6, lùi H5 với cách tra cứu tạm đã chấp thuận, giữ phần năng lực còn lại cho xử lý bất định.
- Giữ H6 và xem có nên làm H7 trong phần còn lại hay không, nếu H7 tạo kết quả độc lập và không làm việc lùi H5 có hại hơn.
- Giữ H5, lùi H6 nếu bằng chứng mới cho thấy cần ưu tiên H5 hơn; phải ghi lý do khác với bảng điểm hiện tại.
- Chia một hạng mục Should thành một phần có giá trị, kiểm chứng được và có ước lượng mới, thay vì cắt tùy tiện làm hỏng kết quả.

Không tự động chọn Could chỉ để dùng hết năng lực. Không tự hạ H2 thành Could để giữ tính năng hấp dẫn. Không ép đội hứa 19 trong năng lực 18 mà giữ biểu mẫu như đã khả thi.

## 14. Đo kết quả sau khi thực hiện để cập nhật ưu tiên

Thứ hạng là giả thuyết về giá trị và mức cần thiết tại thời điểm chốt. Sau thực hiện cần xem kết quả, không chỉ đếm số hạng mục hoàn thành.

### 14.1. Thời gian chờ

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, vẫn giữ mốc giao đầu để không xóa phần chờ trước đó. Nếu đo từng chặng, định nghĩa chỉ số riêng. Không dùng hoàn tất thay bắt đầu.

Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu. Không gán hai trường hợp bằng 0. Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu xét toàn trình.

### 14.2. Sai cấp

**Tỷ lệ sai cấp = số phiếu đủ điều kiện giao sai ở lần đầu / số phiếu đủ điều kiện đã giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi lần đầu. Giao phiếu không hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

### 14.3. Kết quả của hạng mục ưu tiên

Có thể đo H6 bằng nhiệm vụ tìm hàng chờ đúng, thời gian thao tác thực tế và lỗi trong phạm vi quyền. Với H5, cần xem người nhận, trạng thái, mức đọc, phản hồi và sự làm phiền theo vai trò; đăng nhập không tự chứng minh thông báo giúp ích. Với H7, kiểm tra không bỏ sót phiếu hoặc tạo một danh sách có vẻ gọn bằng cách loại phiếu khó.

So trước và sau cần cùng định nghĩa, tập phiếu, mốc chốt và cách xử lý dữ liệu thiếu. Ghi thay đổi về người xử lý, khối lượng, độ phức tạp và chính sách. Không gán toàn bộ chênh lệch cho một tính năng khi nhiều điều kiện cùng đổi.

Kết quả đo có thể làm đổi phân loại MoSCoW, giả thuyết Kano hoặc điểm của đợt sau. Giữ phiên bản cũ và lý do thay đổi; không viết lại điểm trước để làm nó trông như đã dự báo chính xác.

## 15. Chọn và kết hợp công cụ theo tình huống

| Tình huống | Cách dùng phù hợp | Điều không nên làm |
|---|---|---|
| Cần chốt phạm vi trong một đợt có hạn chế | MoSCoW cùng ước lượng, phụ thuộc và điều kiện chấp nhận | Chỉ gắn nhãn cao/thấp mà không kiểm tra năng lực |
| Chưa hiểu người dùng kỳ vọng gì | Nghiên cứu nhu cầu và Kano theo nhóm phù hợp | Dùng biểu quyết hài lòng để bỏ kiểm soát bắt buộc |
| Nhiều hạng mục cùng đủ điều kiện và có thể đánh đổi | Mô hình điểm với thang, trọng số, nguồn và độ nhạy | Cộng các điểm không cùng hướng hoặc thiếu căn cứ |
| Một hạng mục có giả thuyết giá trị chưa rõ | Ưu tiên khám phá hoặc thử nghiệm có câu hỏi cụ thể | Ghi một điểm rất chính xác cho điều chưa biết |
| Công việc nền ít người dùng nhìn thấy | Liên kết tới kết quả phụ thuộc và điều kiện phát hành | Gọi không giá trị vì khảo sát không ai nhắc tên |
| Kết quả ba công cụ khác nhau | Xem chúng trả lời câu hỏi nào và kiểm tra căn cứ | Ép cả ba ra cùng một nhãn hoặc tổng điểm |

Một trình tự thường có ích là: xác nhận mục tiêu và điều kiện không đánh đổi → tìm hiểu nhu cầu, kỳ vọng → phân loại phạm vi theo MoSCoW → dùng điểm nếu cần trong phần có thể đánh đổi → kiểm tra phụ thuộc, năng lực → chốt và đo lại.

Không cần áp cả ba cho mọi quyết định. Một lỗi kiểm soát rõ cần sửa trước vận hành có thể không cần khảo sát Kano. Một ý tưởng trải nghiệm chưa được hiểu có thể cần nghiên cứu trước khi chốt MoSCoW. Một danh sách ngắn có lý do rõ có thể không cần tạo ma trận nhiều tiêu chí chỉ để trông khách quan.

## 16. Bài tập thực hành

Hãy làm phần đề trước khi xem phần tự đối chiếu ở mục 17. Các số liệu, điểm và kết quả khảo sát đều giả lập.

### Bài tập 1 — Chọn công cụ

Với từng tình huống, chọn công cụ chính và nêu một giới hạn:

1. Nhóm cần biết có thể bỏ phần nào khỏi một đợt mà vẫn đạt điều kiện phát hành.
2. Người gửi và người duyệt phản ứng khác nhau với tần suất thông báo.
3. Có ba hạng mục đều đủ điều kiện, nhưng giá trị, công sức và mức bằng chứng khác nhau.
4. Một bản cấu hình làm tròn số tiền thập phân rồi chọn cấp.

Có cần áp cả ba công cụ cho tình huống 4 không?

### Bài tập 2 — Phân loại MoSCoW

Dùng H1–H8 và phạm vi ở mục 9–10. Giải thích vì sao H2 là Must, H5 có thể là Should theo giả định và H8 là Won’t this time. Nếu cách tra cứu trạng thái tạm không tồn tại trong phần lõi thì phải thay đổi điều gì trong hồ sơ?

Năng lực 12, nhỏ hơn 13 Must, có cho phép tự hạ một kiểm soát thành Could không? Đề xuất hai hướng xử lý có thẩm quyền.

### Bài tập 3 — Đọc dữ liệu Kano

Dùng bảng H5 ở mục 11. Tính tổng từng nhóm và nêu khác biệt giữa người gửi và người duyệt. Có thể gọi H5 là hấp dẫn cho toàn bộ người dùng không? Dữ liệu nào còn thiếu để kiểm tra lại từng phân loại?

Viết hai câu hỏi tiếp theo theo vai trò, tránh tự kết luận cần gửi nhiều thông báo hơn.

### Bài tập 4 — Tính điểm

Dùng trọng số 40–20–25–15, tính H5, H6, H7 từ bảng điểm ở mục 12. Nếu K1 của H5 giảm từ 5 xuống 3, điểm mới và thứ hạng trong mô hình thế nào? Có tự động đổi nhãn Should thành Could hoặc đưa H1–H4 vào cạnh tranh điểm không?

### Bài tập 5 — Chuyển sang phạm vi thực hiện

Năng lực danh sách 19, Must tổng 13, H5 = 4, H6 = 2, H7 = 3. Lập một phạm vi phù hợp MoSCoW, điểm và phụ thuộc. Sau đó xét độc lập khi năng lực còn 18: nêu ít nhất hai lựa chọn và cách giải thích phần Should bị lùi.

Không tự chọn H7 chỉ vì nó vừa chỗ, và không biến tổng công sức thành ngày cam kết.

### Bài tập 6 — Chỉ số theo dõi độc lập

Nhật ký dưới chỉ để kiểm tra định nghĩa, **không phải kết quả của H5, H6, H7 hoặc khảo sát Kano**. Mọi mốc cùng ngày, phút lịch, chốt 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| N01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| N02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| N03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| N04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| N05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Bị giao khi thiếu chứng từ, chưa bắt đầu |

Tính sai cấp, chờ trung bình đúng nhóm, tuổi chờ, dữ liệu thiếu và lỗi đầu vào. Có được dùng mẫu này để khẳng định điểm 92 của H6 đã được chứng minh hiệu quả không?

### Bài tập 7 — Viết bản ghi ưu tiên

Viết một bản ghi cho H5 gồm mục tiêu đợt, nhãn MoSCoW và cách tạm, thông tin Kano theo nhóm, điểm và nguồn giả định, phụ thuộc, điều kiện nghiệm thu và khi nào xem lại. Giữ rõ phần đã có trong đề với phần cần kiểm chứng thêm.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

1. MoSCoW phù hợp để chốt mức cần thiết của phạm vi. Vẫn cần ước lượng, phụ thuộc và người chấp nhận phần bỏ.
2. Kano và nghiên cứu theo vai trò có ích để hiểu có/không có hoặc mức thông báo ảnh hưởng thế nào. Mẫu và câu hỏi cần được kiểm tra; không lấy nhãn thay cho thiết kế đã thử.
3. Mô hình điểm có thể hỗ trợ sự đánh đổi. Cần thang, trọng số, bằng chứng và kiểm tra độ nhạy.
4. Cần đối chiếu quy tắc và sửa lỗi bắt buộc. Số tiền phải nguyên dương, không làm tròn để hợp lệ. Không cần áp cả ba để quyết định có cho phép lỗi đó hay không; phép ưu tiên không bù được kiểm soát.

### Bài tập 2

H2 là Must vì luồng thật phải kiểm tra chứng từ trước chọn cấp. H5 là Should khi thông báo chủ động quan trọng nhưng cách tra cứu tối thiểu đã có và được giả định chấp nhận. H8 chưa được làm rõ và không thuộc phạm vi tính năng đợt này, không có nghĩa vĩnh viễn không thực hiện.

Nếu cách tra cứu tạm không có, cần bổ sung hành vi tối thiểu, công sức, phụ thuộc và điều kiện chấp nhận; phân loại lại theo phạm vi được xác nhận, không coi nó ngầm miễn phí.

Năng lực 12 không đủ Must 13. Không tự hạ kiểm soát. Có thể đề nghị thu hẹp phạm vi đối tượng vẫn tạo kết quả chấp nhận độc lập, hoặc đổi thời gian/nguồn lực theo thẩm quyền. Phải tính và kiểm tra lại, không chỉ sửa nhãn.

### Bài tập 3

Tổng có 24 phản hồi: cơ bản 6, theo mức thực hiện 7, hấp dẫn 2, ít ảnh hưởng 7, ngược 2. Người gửi có 10/12 ở cơ bản hoặc theo mức thực hiện; nhóm người duyệt có hai ngược và hai ít ảnh hưởng trong sáu người. Đây là khác biệt của mẫu giả lập, chưa đại diện chắc chắn cho toàn bộ nhóm.

Không gọi H5 hấp dẫn toàn bộ: chỉ có hai phản hồi ở nhóm đó, dữ liệu tổng còn pha trộn. Cần cặp câu trả lời, quy tắc phân loại, cách chọn người, câu hỏi và bối cảnh để kiểm tra lại từng kết luận.

Có thể hỏi người gửi cần biết những lần chuyển trạng thái nào để làm việc tiếp; hỏi người duyệt tần suất và thời điểm nào gây gián đoạn, có cần tổng hợp thay vì gửi từng lần hay không. Chưa tự coi một lựa chọn thiết kế đã được chấp nhận.

### Bài tập 4

H5 = 40 + 16 + 10 + 9 = 75. H6 = 32 + 20 + 25 + 15 = 92. H7 = 24 + 12 + 20 + 12 = 68.

K1 H5 từ 5 xuống 3 làm mất 16 điểm, còn 59; thứ tự điểm thành H6, H7, H5. Đây là kịch bản thay một giả định, chưa có quan sát mới. Nó không tự đổi Should thành Could, không đưa kiểm soát H1–H4 vào bù trừ và không tạo thẩm quyền đổi phạm vi.

### Bài tập 5

Với 19, phạm vi minh họa là Must 13 + H6 2 + H5 4 = 19. Lùi H7 và H8; giữ phụ thuộc dữ liệu, quyền, quy tắc trước tiện ích và nghiệm thu lõi trước vận hành thật.

Với 18, không thể giữ cả H5 và H6 theo ước lượng cũ. Có thể giữ H6, lùi H5 với cách tạm và phần năng lực chưa dùng làm vùng xử lý bất định; hoặc làm rõ bằng chứng để chọn H5 và lùi H6, ghi lý do khác bảng điểm; hoặc xem H6 cùng H7 có tạo giá trị độc lập đủ để chấp nhận lùi H5 không. Không mặc định một lựa chọn đúng chỉ vì vừa số.

Một phần hạng mục được chia nhỏ cần kết quả và ước lượng mới, không cắt bỏ kiểm soát. Ngày thực hiện còn cần đội, kỹ năng, thời gian chờ và lịch; tổng công sức không là cam kết ngày.

### Bài tập 6

N01–N04 là bốn phiếu đủ điều kiện đã giao. N02 sai cấp lần đầu vì 20 triệu thuộc giám đốc; sửa không xóa lỗi. Tỷ lệ là 1/4 = 25%.

Chờ tính được: N01 10 phút, N02 25 phút từ 09:05, trung bình 17,5 phút. N03 chưa bắt đầu, tuổi chờ 50 phút tại 10:00. N04 là một phiếu đã bắt đầu nhưng thiếu mốc, không tính như chưa bắt đầu và không gán 0. N05 là một lỗi giao thiếu chứng từ, báo riêng và không nằm trong mẫu số hoặc nhóm chờ đủ điều kiện.

Mẫu không có thiết kế so sánh hoặc gắn tác động với H6, nên không chứng minh hiệu quả của điểm 92. Điểm là kết quả mô hình giả lập; muốn cập nhật bằng chứng phải đo đúng công việc, phạm vi và điều kiện có liên quan.

### Bài tập 7

Bản ghi cần nói rõ H5 là thông báo chủ động, không phải toàn bộ khả năng xem trạng thái; Should dựa trên cách tạm được giả định chấp nhận. Kano cho thấy mẫu người gửi và người duyệt khác nhau, chưa đủ dữ liệu từng cặp để kiểm tra phân loại. Điểm 75 dựa bộ giả định và có độ nhạy khi giá trị được chấm thấp hơn.

Cần H4 và nguồn trạng thái, quyền, người nhận đúng; cần kiểm tra thiết kế tần suất theo vai trò. Xem lại khi cách tạm không còn phù hợp, bằng chứng nhu cầu đổi, phụ thuộc chưa đạt hoặc năng lực đợt thay. Không viết như đã khảo sát thật hay đã cam kết gửi mọi thông báo.

## 18. Hồ sơ ưu tiên giúp nhóm xem lại quyết định

Có thể lưu một bảng dùng chung:

| Trường | Nội dung |
|---|---|
| Mã và kết quả | Hạng mục hỗ trợ nhu cầu nào, nghiệm thu ra sao |
| Phạm vi và mốc | Đợt nào, loại kết quả nào, nhóm nào |
| Ràng buộc | Điều kiện bắt buộc không được đánh đổi |
| MoSCoW | Nhãn, hậu quả thiếu, cách tạm, người chấp nhận |
| Kano nếu có | Nhóm người, câu hỏi, cặp phản hồi, phân loại và giới hạn mẫu |
| Điểm nếu có | Dữ liệu gốc, thang, trọng số, lập luận và độ nhạy |
| Phụ thuộc và công sức | Phần cần làm trước, ước lượng và mức chưa chắc chắn |
| Phạm vi được chọn | Có trong đợt hay bị lùi, vì sao, ai xác nhận |
| Theo dõi | Chỉ số, nguồn, kỳ xem lại và điều kiện cập nhật |
| Phiên bản | Thay đổi gì, căn cứ và quyết định nào đã thay |

Không cần điền Kano hoặc ma trận điểm khi chúng không hỗ trợ quyết định đang xét. Điều cần giữ là lý do, bằng chứng và người có thẩm quyền với phạm vi. Khi biết rõ câu hỏi của từng công cụ, BA có thể chọn đúng phương pháp, bảo vệ kiểm soát nghiệp vụ và biến danh sách mong muốn thành một lộ trình có thể kiểm tra, thực hiện và đánh giá lại.
