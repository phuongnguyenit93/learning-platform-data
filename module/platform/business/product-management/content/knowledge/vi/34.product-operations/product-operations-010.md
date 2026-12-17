# Thực hiện postmortem cho quyết định sản phẩm và cải thiện cách làm

> **Trọng tâm bài học:** Dựng lại một quyết định sản phẩm bằng bằng chứng có sẵn tại thời điểm lựa chọn, rồi chuyển kết luận thành thay đổi có chủ sở hữu và kiểm tra hiệu quả. **Nguyên tắc cốt lõi:** Tách chất lượng quyết định, chất lượng thực thi và kết quả; không dùng thông tin đến sau để quy lỗi ngược hoặc dùng kết quả tốt để hợp thức hóa cách làm thiếu căn cứ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định phạm vi của một postmortem và phân biệt nó với tổng kết ra mắt, retrospective và đánh giá cá nhân.
- Lập danh mục bằng chứng, đánh dấu thời điểm thông tin xuất hiện và phân loại dữ kiện, suy luận, giả thuyết, điều chưa biết.
- Tính chênh lệch chỉ số theo điểm phần trăm, mức tăng tương đối và mức vượt chỉ số bảo vệ mà không suy diễn quá dữ liệu.
- Viết kết luận về cơ chế ra quyết định, xử lý dữ liệu thiếu và bất đồng mà không quy lỗi cá nhân.
- Thiết kế hành động cải tiến có chủ sở hữu, hạn, bằng chứng nghiệm thu và mốc kiểm tra hiệu quả sau áp dụng.

Một nhóm có thể ra mắt đúng hạn, tăng một chỉ số và vẫn đưa ra quyết định mở rộng quá sớm. Một nhóm khác có thể thực hiện đầy đủ nghiên cứu, kiểm chứng giả thuyết và quản lý rủi ro nhưng kết quả kinh doanh vẫn thấp hơn dự kiến. Muốn cải thiện cách làm sản phẩm, cần xem lại **quyết định được đưa ra như thế nào**, thay vì chỉ phân loại kết quả thành thành công hoặc thất bại.

Postmortem cho quyết định sản phẩm là một cuộc xem xét có cấu trúc sau khi đã có đủ tín hiệu kết quả. Nhóm dựng lại bối cảnh, bằng chứng, giả định, phương án và cơ chế phê duyệt tại thời điểm quyết định; sau đó đối chiếu với diễn biến thực tế để thay đổi cách làm cho lần tiếp theo.

Trong vận hành sản phẩm, đầu ra đáng giá nhất không phải một biên bản dài. Đó là một số thay đổi cụ thể giúp nhóm xác định đúng vấn đề người dùng, kiểm chứng giả thuyết tốt hơn, ưu tiên có căn cứ hơn, tổ chức ra mắt an toàn hơn và điều chỉnh lộ trình bằng số liệu phù hợp.

## 1. Xác định đúng đối tượng cần xem lại

Một postmortem nên bắt đầu bằng một câu mô tả quyết định đủ hẹp:

> Ngày nào, ai có quyền quyết định, đã chọn phương án nào cho nhóm người dùng nào, thay cho những phương án nào, với kỳ vọng gì?

Ví dụ: “Nhóm quyết định mở rộng luồng đăng ký mới từ thử nghiệm sang toàn bộ người dùng mới sau khi chỉ số kích hoạt bảy ngày tăng.” Câu này rõ hơn “Xem lại dự án onboarding”, vì một dự án có thể chứa hàng chục quyết định khác nhau.

### Phân biệt với các hoạt động gần giống

| Hoạt động | Câu hỏi trọng tâm | Đầu ra chính |
|---|---|---|
| Postmortem quyết định sản phẩm | Vì sao phương án này được chọn với thông tin lúc đó? Điều gì cần thay đổi trong cách quyết định? | Bài học có bằng chứng, thay đổi quy trình và quyết định tiếp theo |
| Tổng kết ra mắt | Kế hoạch phát hành, truyền thông và hỗ trợ đã diễn ra thế nào? | Điều chỉnh phối hợp và kế hoạch ra mắt |
| Retrospective của nhóm | Cách cộng tác trong chu kỳ vừa qua có thể tốt hơn ở đâu? | Cải tiến cách làm việc của nhóm |
| Postmortem sự cố kỹ thuật | Sự cố xuất hiện, lan rộng, được phát hiện và khắc phục thế nào? | Biện pháp giảm rủi ro và tăng khả năng phục hồi |
| Đánh giá hiệu suất cá nhân | Trách nhiệm và đóng góp của một người được thực hiện thế nào? | Phản hồi và quyết định quản lý con người |

Các hoạt động này có thể dùng chung bằng chứng, nhưng không nên nhập mọi mục tiêu vào một cuộc họp. Nếu một đợt ra mắt vừa gây lỗi hệ thống vừa làm giảm chuyển đổi, cần phân biệt nguyên nhân kỹ thuật với lý do nhóm chấp nhận mở rộng sản phẩm.

**Không quy lỗi cá nhân không có nghĩa là không có trách nhiệm.** Báo cáo vẫn ghi người có quyền quyết định, cam kết nào không được thực hiện và ai sở hữu hành động tiếp theo. Tuy nhiên, không dùng các nhãn như “cẩu thả”, “bảo thủ” hoặc “thiếu năng lực” thay cho phân tích cơ chế. Nếu có nghi vấn vi phạm cần xử lý riêng, chuyển sang quy trình phù hợp, không biến buổi học hỏi thành phiên xét xử.

## 2. Chọn thời điểm và mức độ đầu tư

Không cần tổ chức postmortem đầy đủ cho mọi thay đổi nhỏ. Có thể ưu tiên các quyết định có một hoặc nhiều dấu hiệu sau:

- Tác động lớn đến người dùng, doanh thu, chi phí phục vụ hoặc uy tín sản phẩm.
- Kết quả khác xa dự báo, kể cả tốt hơn nhiều so với kỳ vọng.
- Chạm ngưỡng an toàn đã thống nhất nhưng vẫn tiếp tục mở rộng.
- Tạo tranh luận kéo dài giữa các bộ phận hoặc lặp lại cùng một kiểu sai lệch.
- Khó đảo ngược, chẳng hạn đổi định vị, ngừng một tính năng hoặc cam kết lộ trình lớn.
- Có khả năng tạo bài học dùng lại cho nhiều nhóm.

Một thay đổi ít rủi ro có thể chỉ cần ghi chú ngắn trong nhật ký quyết định. Quyết định ảnh hưởng nhiều nhóm cần người điều phối, bộ bằng chứng và thời gian theo dõi hành động rõ ràng.

Chọn thời điểm sao cho người tham gia còn nhớ bối cảnh nhưng chỉ số đã có đủ thời gian phản ánh kết quả. Không kết luận về giữ chân tháng đầu khi cohort mới chỉ dùng sản phẩm vài ngày. Nếu cần, tổ chức hai mốc: xem lại sớm về cách thực thi và xem lại muộn khi kết quả dài hạn đã đủ độ chín.

Nếu tác động xấu vẫn đang diễn ra, ưu tiên bảo vệ người dùng, dừng mở rộng hoặc áp dụng biện pháp kiểm soát theo quyền hạn hiện có. Không chờ cuộc postmortem mới xử lý vấn đề đang tiếp diễn. Việc khắc phục trước mắt và việc học để tránh lặp lại cần được theo dõi riêng.

## 3. Chuẩn bị hồ sơ quyết định và bộ bằng chứng

### 3.1. Tái dựng điều đã biết tại thời điểm quyết định

Một hồ sơ quyết định hữu ích thường có:

| Thành phần | Nội dung cần tìm |
|---|---|
| Vấn đề và đối tượng | Người dùng nào gặp vấn đề gì? Mức độ và tần suất được xác nhận ra sao? |
| Mục tiêu | Kết quả người dùng và kết quả kinh doanh cần đạt; khoảng thời gian đánh giá |
| Các phương án | Phương án được chọn, phương án bị loại, phương án giữ nguyên hiện trạng |
| Giả thuyết | Nếu làm gì, nhóm người dùng nào sẽ thay đổi hành vi nào, vì sao? |
| Bằng chứng | Nghiên cứu, số liệu, thử nghiệm, phản hồi và giới hạn của từng nguồn |
| Tiêu chí quyết định | Ngưỡng thành công, chỉ số bảo vệ, điều kiện dừng hoặc mở rộng |
| Ràng buộc | Thời gian, ngân sách, năng lực kỹ thuật, cam kết thương mại, phụ thuộc |
| Quyền quyết định | Người đề xuất, người tham vấn, người phê duyệt và quyền ngoại lệ |
| Kỳ vọng và bất định | Điều nhóm dự báo; điều chưa biết; rủi ro đã chấp nhận |

Nếu chưa có hồ sơ từ trước, có thể dựng lại bằng tài liệu và trao đổi liên quan. Phải ghi rõ đâu là bản ghi có trước quyết định và đâu là phần hồi tưởng được bổ sung sau. Không viết lại lịch sử để hồ sơ trông hợp lý hơn.

Ví dụ, “nhóm cho rằng chỉ số này dự báo giữ chân” khác với “nhóm đã kiểm chứng được mối liên hệ này”. Câu đầu mô tả niềm tin; câu sau đòi hỏi bằng chứng.

### 3.2. Lập danh mục bằng chứng có thể kiểm tra

Mỗi bằng chứng nên có tên nguồn, thời điểm thu thập, nhóm người dùng, định nghĩa chỉ số, cửa sổ quan sát và hạn chế. Có thể dùng bảng:

| Mã | Bằng chứng | Có sẵn trước quyết định? | Giới hạn cần nhớ |
|---|---|---|---|
| E1 | Báo cáo nghiên cứu người dùng | Có/Không | Mẫu tuyển từ đâu; có đại diện phân khúc cần quyết định không? |
| E2 | Kết quả thử nghiệm | Có/Không | Phân nhóm, cỡ mẫu, thời gian quan sát, dữ liệu thiếu |
| E3 | Nhật ký hỗ trợ | Có/Không | Thay đổi cách gắn nhãn có làm số lượng tăng không? |
| E4 | Dự báo giá trị và chi phí | Có/Không | Giả định nào nhạy nhất với kết quả? |

Chỉ thu thập dữ liệu cần cho quyết định đang xem lại. Loại bỏ tên, thông tin liên hệ và nội dung nhận diện cá nhân nếu không cần thiết. Bản chia sẻ rộng nên dùng số liệu tổng hợp và trích dẫn đã ẩn danh; bằng chứng nhạy cảm chỉ dành cho người có quyền truy cập.

### 3.3. Kiểm tra khả năng so sánh trước khi diễn giải

Trước khi nói “chỉ số đã thay đổi”, cần xác nhận:

- Tử số và mẫu số có giữ nguyên định nghĩa không?
- Hai nhóm có cùng tiêu chí đủ điều kiện và cùng khoảng thời gian theo dõi không?
- Thay đổi cách ghi nhận sự kiện, kênh thu hút, mùa vụ hoặc chính sách có ảnh hưởng không?
- Nhóm được chọn dùng tính năng có khác nhóm không dùng từ trước không?
- Có người dùng chưa đủ thời gian quan sát hoặc bị thiếu dữ liệu không?
- Chỉ số trung bình có che khuất tác động khác nhau theo phân khúc không?

Nếu chưa xác minh được, ghi “chưa kết luận” và phân công kiểm tra. Một con số chính xác đến nhiều chữ số vẫn có thể trả lời sai câu hỏi.

## 4. Tách chất lượng quyết định khỏi kết quả

Có ba lớp cần xem riêng:

1. **Chất lượng quyết định tại thời điểm đưa ra:** vấn đề, phương án, bằng chứng, bất định và rủi ro đã được xử lý ra sao?
2. **Chất lượng thực thi:** phương án có được triển khai đúng phạm vi, đúng đối tượng, đúng cách đo và đúng cơ chế giám sát không?
3. **Kết quả quan sát được:** người dùng và hoạt động kinh doanh thực sự thay đổi thế nào sau đó?

Một quyết định tốt có thể được thực thi kém. Một phương án được thực thi đúng vẫn có thể dựa trên giả thuyết sai. Kết quả tốt cũng có thể đến từ yếu tố ngoài dự kiến.

| | Kết quả thuận lợi | Kết quả bất lợi |
|---|---|---|
| Cách quyết định có căn cứ | Giữ lại cơ chế tốt; kiểm tra điều kiện để lặp lại | Xem giới hạn kiến thức, biến động và giả định; không tự động kết luận quy trình sai |
| Cách quyết định thiếu căn cứ | Tránh hợp thức hóa may mắn; sửa điểm yếu trước khi lặp lại | Xác định những lỗ hổng có thể kiểm soát và biện pháp sửa |

Đây là khung suy nghĩ, không phải bảng chấm điểm con người. Cần dùng thông tin có sẵn lúc quyết định để đánh giá cách làm, rồi dùng thông tin xuất hiện sau đó để cập nhật hiểu biết về sản phẩm.

Hai câu hỏi nên hỏi liên tiếp:

- “Nếu không biết kết quả cuối cùng, chúng ta có thấy cách quyết định lúc đó hợp lý không?”
- “Sau khi biết kết quả, điều gì trong mô hình hiểu người dùng và thị trường cần được sửa?”

## 5. Điều phối một vòng postmortem

### Bước 1: Chốt phạm vi, câu hỏi và người tham gia

Ghi một quyết định chính, khoảng thời gian cần xem lại và những điều nằm ngoài phạm vi. Mời người có góc nhìn trực tiếp: quản lý sản phẩm, thiết kế/nghiên cứu, kỹ thuật, phân tích dữ liệu, hỗ trợ hoặc bộ phận thương mại nếu có liên quan.

Chỉ định các vai trò:

- **Người bảo trợ:** bảo đảm nhóm có quyền thực hiện các cải tiến cần thiết.
- **Người điều phối:** giữ thảo luận bám bằng chứng, không áp đặt kết luận.
- **Chủ quyết định:** giải thích bối cảnh và nhận trách nhiệm với quyết định đã đưa ra.
- **Người giữ dữ liệu:** làm rõ định nghĩa, hạn chế và khả năng kiểm tra số liệu.
- **Người ghi nhận:** tách dữ kiện, suy luận, bất đồng và hành động.

Với quyết định gây tranh luận, nên để một người không trực tiếp bảo vệ phương án điều phối. Vai trò có thể kiêm nhiệm ở nhóm nhỏ, nhưng cần được nói rõ.

### Bước 2: Thu nhận góc nhìn độc lập trước cuộc họp

Gửi câu hỏi ngắn để từng người trả lời riêng:

1. Lúc đó chúng ta tin điều gì và dựa vào đâu?
2. Tín hiệu nào khiến anh/chị tự tin hoặc lo ngại?
3. Điều gì đã diễn ra khác dự kiến?
4. Cơ chế nào nên giữ lại hoặc thay đổi?

Cách này giúp giảm việc cả nhóm chạy theo ý kiến được nói đầu tiên. Mời người ít quyền lực hơn phát biểu trước ở các điểm có bất đồng; người lãnh đạo không nên mở đầu bằng kết luận “nguyên nhân chắc chắn là…”.

### Bước 3: Dựng dòng thời gian dựa trên chứng cứ

Dòng thời gian cần thể hiện khi nào thông tin xuất hiện và khi nào nhóm hành động:

| Thời điểm | Sự kiện hoặc tín hiệu | Nhóm biết gì khi đó? | Quyết định hoặc hành động |
|---|---|---|---|
| Trước thử nghiệm | Nghiên cứu, dự báo, lựa chọn phương án | Kết luận và giới hạn có sẵn | Chọn phạm vi kiểm chứng |
| Trong thử nghiệm | Kết quả sớm, phản hồi, cảnh báo | Điều đã quan sát, điều chưa chín | Giữ, sửa hoặc dừng |
| Khi mở rộng | Phê duyệt phát hành | Các tiêu chí đã đạt/chưa đạt | Mở rộng và chấp nhận rủi ro nào |
| Sau mở rộng | Kết quả đủ thời gian theo dõi | Thông tin mới | Điều chỉnh sản phẩm và tổ chức postmortem |

Không gán thông tin đến muộn cho người ra quyết định ở thời điểm sớm hơn. Ngược lại, không gọi một cảnh báo đã có trong báo cáo là “không thể biết trước”.

### Bước 4: Phân tích cơ chế, không dừng ở nhãn nguyên nhân

“Thiếu giao tiếp” không giải thích vì sao một cảnh báo bị bỏ qua. Cần đi tiếp:

- Cảnh báo nằm ở đâu và ai có trách nhiệm xem?
- Tiêu chí phê duyệt có bắt buộc đánh giá cảnh báo đó không?
- Người ra quyết định có đủ thẩm quyền để trì hoãn không?
- Lợi ích của mở rộng có được đo dễ hơn chi phí phát sinh không?
- Nếu một người khác ở cùng điều kiện, quy trình có dẫn họ đến lựa chọn tương tự không?

Có thể nhóm các yếu tố đóng góp:

| Nhóm yếu tố | Ví dụ cần điều tra |
|---|---|
| Hiểu vấn đề | Nghiên cứu đúng người chưa; nhu cầu quan trọng hay chỉ được nói nhiều |
| Giả thuyết và phương án | Có kiểm chứng cơ chế tạo giá trị; có cân nhắc phương án đơn giản hơn |
| Đo lường | Chọn sai chỉ số đại diện; định nghĩa thay đổi; dữ liệu không đủ thời gian |
| Cơ chế quyết định | Không rõ quyền ngoại lệ; ngưỡng chỉ tồn tại trên tài liệu |
| Phối hợp và khuyến khích | Mỗi bộ phận tối ưu một mục tiêu; lịch ra mắt lấn át điều kiện mở rộng |
| Thực thi và bối cảnh | Triển khai khác thiết kế; phân khúc thay đổi; yếu tố ngoài kiểm soát |

Không ép mọi chuyện vào một “nguyên nhân gốc” duy nhất. Thường có một chuỗi điều kiện cùng tạo ra kết quả. Mỗi kết luận nên nối được: **bằng chứng → cơ chế có thể giải thích → hậu quả → thay đổi có thể thử**.

Ví dụ: “Báo cáo mở rộng chỉ có mục tiêu tăng chuyển đổi, không yêu cầu xác nhận chỉ số bảo vệ. Vì vậy, mức tăng hỗ trợ đã được nhìn thấy nhưng không trở thành điều kiện chặn phê duyệt.” Kết luận này cụ thể hơn “PM không quan tâm hỗ trợ”.

### Bước 5: Đánh dấu mức độ chắc chắn

Ghi rõ từng phát biểu thuộc loại nào:

- **Dữ kiện đã kiểm tra:** có nguồn và có thể tái kiểm tra.
- **Suy luận có cơ sở:** phù hợp với một số bằng chứng nhưng vẫn có cách giải thích khác.
- **Giả thuyết cần kiểm chứng:** chưa đủ bằng chứng để dùng làm kết luận.
- **Chưa biết:** thiếu dữ liệu hoặc không thể dựng lại đáng tin cậy.

So sánh trước và sau phát hành thường không đủ để khẳng định quan hệ nhân quả. Thử nghiệm ngẫu nhiên có thể giúp ước lượng tác động nếu phân nhóm, cách đo và điều kiện thử nghiệm được duy trì phù hợp. Dù vậy, vẫn cần xem bất định thống kê, mức tác động có ý nghĩa thực tế và khả năng áp dụng sang nhóm khác.

Không được suy từ “tỷ lệ hỗ trợ tăng” thành “tính năng gây toàn bộ mức tăng” khi cách ghi nhận ticket, thành phần người dùng hoặc các thay đổi khác chưa được loại trừ.

### Bước 6: Chọn ít hành động nhưng có thể đóng vòng

Mỗi hành động cần có:

- Vấn đề hoặc rủi ro mà nó xử lý.
- Thay đổi cụ thể trong sản phẩm hoặc cách ra quyết định.
- Một người chịu trách nhiệm chính.
- Hạn hoàn thành phù hợp với công việc tiếp theo.
- Bằng chứng nghiệm thu và mốc kiểm tra hiệu quả.
- Phạm vi áp dụng và điều kiện bỏ hoặc sửa nếu không hữu ích.

Ưu tiên theo tác động, khả năng lặp lại, mức kiểm soát và công sức. Không nhất thiết thêm một lớp phê duyệt cho mọi sai lệch. Một trường bắt buộc trong tài liệu, một thay đổi định nghĩa chỉ số hoặc một bước kiểm tra tự động có thể hiệu quả hơn một cuộc họp mới.

### Bước 7: Công bố bài học và theo dõi việc áp dụng

Chia sẻ bản tóm tắt phù hợp với từng đối tượng. Nhóm triển khai cần chi tiết hành động; lãnh đạo cần quyết định, tác động và rủi ro còn lại; các nhóm khác cần điều kiện để áp dụng bài học, không cần toàn bộ trao đổi nhạy cảm.

Đưa hành động vào nơi quản lý công việc hiện có. Đặt lịch kiểm tra ngay trong cuộc họp. Một hành động chỉ “đã xong” về mặt triển khai khi có bằng chứng nghiệm thu; chỉ “có hiệu quả” khi có kiểm tra sau áp dụng. Hai trạng thái này phải tách riêng.

### Sơ đồ đóng vòng học hỏi

```mermaid
flowchart TD
    A["Chốt một quyết định và phạm vi"] --> B["Thu hồ sơ và đánh dấu thời điểm bằng chứng"]
    B --> C{"Bằng chứng đủ để kết luận phần đang xét?"}
    C -->|Chưa| D["Ghi chưa biết và giao xác minh có hạn"]
    D --> B
    C -->|Đủ| E["Tách quyết định, thực thi và kết quả"]
    E --> F["Phân tích yếu tố đóng góp và bất đồng"]
    F --> G["Chọn cải tiến có chủ sở hữu và tiêu chí"]
    G --> H["Thực hiện và nghiệm thu thay đổi"]
    H --> I{"Đã có bằng chứng hiệu quả sau áp dụng?"}
    I -->|Chưa| J["Giữ lịch kiểm tra hoặc sửa biện pháp"]
    J --> G
    I -->|Có| K["Ghi bài học và điều kiện tái sử dụng"]
```

Nhánh thiếu bằng chứng chỉ chặn kết luận tương ứng, không buộc nhóm ngừng mọi cải tiến đã đủ căn cứ. Nhánh chưa có bằng chứng hiệu quả cũng không có nghĩa thay đổi chắc chắn vô ích; có thể chưa đến mốc quan sát hoặc chưa phát sinh quyết định phù hợp để kiểm tra.

## 6. Chương trình họp tham khảo trong 75 phút

Đây là khung tham khảo, không phải định mức bắt buộc:

| Thời lượng | Hoạt động | Kết quả cần có |
|---|---|---|
| 5 phút | Nhắc mục tiêu, phạm vi và nguyên tắc | Thống nhất đang xem quyết định nào |
| 15 phút | Xác nhận dòng thời gian và số liệu | Tách dữ kiện khỏi hồi tưởng |
| 15 phút | So sánh kỳ vọng với kết quả | Thấy khoảng lệch và điều chưa biết |
| 20 phút | Phân tích cơ chế và phương án thay thế | Một số kết luận có bằng chứng, không cần ép đồng thuận |
| 15 phút | Chọn cải tiến và chủ sở hữu | Ít hành động, đủ điều kiện nghiệm thu |
| 5 phút | Chốt bất đồng và lịch theo dõi | Danh sách điểm mở và mốc kiểm tra |

Nếu thời gian hết mà dữ liệu chưa rõ, dừng kết luận tại đó. Giao việc xác minh với hạn trả lời thay vì biểu quyết xem giả thuyết nào “có vẻ đúng”. Bất đồng có căn cứ là thông tin cần lưu lại.

## 7. Ví dụ hoàn chỉnh: postmortem quyết định mở rộng luồng kích hoạt

### 7.1. Bối cảnh và quyết định

**Toàn bộ tình huống và số liệu dưới đây là giả định để học tập.**

Một ứng dụng quản lý công việc cho nhóm nhỏ muốn giúp người dùng mới sớm tạo được bảng công việc đầu tiên. Nhóm xây luồng tự nhập danh sách mẫu và mời đồng đội ngay trong quá trình bắt đầu sử dụng.

Giả thuyết: giảm số bước ban đầu sẽ tăng tỷ lệ kích hoạt, từ đó góp phần tăng sử dụng lâu dài. “Kích hoạt” được định nghĩa là hoàn tất bảng đầu tiên và thêm ít nhất một công việc trong bảy ngày sau đăng ký.

Nhóm thiết lập thử nghiệm với 10.000 người dùng mới đủ điều kiện ở mỗi nhánh, phân bổ ngẫu nhiên theo tài khoản. Nhánh đối chứng dùng luồng cũ; nhánh thử nghiệm dùng luồng mới. Trong ví dụ này, mỗi người chỉ thuộc một nhánh, không đổi luồng trong kỳ theo dõi; cách đo giữ nguyên. Các con số sau được tổng hợp khi tất cả tài khoản đã đủ cửa sổ quan sát tương ứng, không trộn người mới vào mẫu số.

Tiêu chí đã thống nhất trước khi thử:

- Tỷ lệ kích hoạt bảy ngày tăng ít nhất 3 điểm phần trăm so với đối chứng.
- Tỷ lệ người dùng phải liên hệ hỗ trợ trong bảy ngày không vượt 1,5% ở nhánh mới.
- Giữ chân ngày 30 cần được kiểm tra riêng trước khi kết luận về giá trị dài hạn. Một người được tính giữ chân nếu có hoạt động sử dụng cốt lõi vào ngày thứ 30 sau đăng ký.

Chưa có bằng chứng trước đó xác nhận kích hoạt theo định nghĩa này là chỉ số đại diện đủ tốt cho giữ chân. Nghiên cứu khả dụng ban đầu được thực hiện với tám người tình nguyện vốn đã quen công cụ quản lý công việc; nhóm biết giới hạn tuyển mẫu này nhưng chưa kiểm chứng thêm với người mới hoàn toàn.

### 7.2. Kết quả quan sát

| Chỉ số | Luồng cũ | Luồng mới | Chênh lệch quan sát |
|---|---:|---:|---:|
| Người dùng trong mỗi nhánh | 10.000 | 10.000 | Cùng quy mô |
| Kích hoạt trong bảy ngày | 3.100/10.000 = 31,0% | 3.600/10.000 = 36,0% | +5,0 điểm phần trăm |
| Có ít nhất một liên hệ hỗ trợ trong bảy ngày | 100/10.000 = 1,0% | 220/10.000 = 2,2% | +1,2 điểm phần trăm |
| Giữ chân ngày 30 | 2.100/10.000 = 21,0% | 2.120/10.000 = 21,2% | +0,2 điểm phần trăm |

Mẫu số của chỉ số hỗ trợ là người dùng trong nhánh, không phải tổng số ticket. Một người gửi nhiều ticket vẫn chỉ được tính một lần ở chỉ số này. Số liệu trên không cho biết tổng thời gian xử lý hoặc chi phí hỗ trợ, nên chưa thể suy ra trực tiếp chi phí tăng bao nhiêu.

Tính lại một số mức thay đổi để tránh dùng nhầm:

- Kích hoạt tăng **5 điểm phần trăm**; mức tăng tương đối là `(36% - 31%) / 31% ≈ 16,1%`.
- Tỷ lệ liên hệ hỗ trợ của luồng mới vượt ngưỡng bảo vệ `2,2% - 1,5% = 0,7 điểm phần trăm`.
- Chênh lệch giữ chân quan sát là **0,2 điểm phần trăm**, chưa đủ để tự tuyên bố có cải thiện đáng tin cậy nếu chưa đánh giá bất định và ý nghĩa thực tế.

Các số đếm này không kèm phân tích thống kê đầy đủ. Chúng minh họa việc đối chiếu tiêu chí và lập luận, không thay thế báo cáo thử nghiệm. Đạt ngưỡng chênh lệch quan sát của chỉ số chính cũng chưa tự động đồng nghĩa với đủ bằng chứng để mở rộng.

### 7.3. Dòng thời gian của quyết định mở rộng

| Mốc | Thông tin có sẵn | Diễn biến |
|---|---|---|
| Trước thử nghiệm | Giả thuyết kích hoạt; nghiên cứu tám người; tiêu chí và giới hạn nêu trên | Nhóm bắt đầu thử nghiệm |
| Khi mọi người dùng hoàn tất bảy ngày quan sát | Kích hoạt 36%; hỗ trợ 2,2%; chưa có kết quả ngày 30 đầy đủ | Nhóm tập trung vào tăng kích hoạt và đề xuất mở rộng |
| Phê duyệt mở rộng | Mức vượt ngưỡng hỗ trợ đã nằm trong báo cáo | Nhóm xem tăng hỗ trợ là vấn đề tạm thời, mở luồng mới cho người đăng ký tiếp theo |
| Khi cohort thử nghiệm đã đủ 30 ngày | Giữ chân 21,2% so với 21,0% | Nhóm nhận thấy chưa có cơ sở vững để nói giá trị dài hạn tăng |
| Postmortem | Hồ sơ thử nghiệm, số liệu và biên bản phê duyệt | Xem lại quyết định mở rộng, không viết lại giả thuyết ban đầu |

Cohort thử nghiệm ban đầu vẫn giữ phân nhóm đến hết kỳ quan sát. Người đăng ký sau khi mở rộng không nằm trong bảng kết quả trên. Vì vậy không được dùng các số này để tính tổng tác động của toàn bộ đợt mở rộng.

### 7.4. Kết luận đúng mức

Những điều có thể ghi là dữ kiện trong tình huống:

- Chênh lệch kích hoạt quan sát vượt mục tiêu đã đặt.
- Chỉ số hỗ trợ ở nhánh mới vượt ngưỡng bảo vệ và đã có sẵn khi phê duyệt.
- Khi quyết định mở rộng, kết quả ngày 30 chưa đủ thời gian quan sát.
- Biên bản phê duyệt không ghi người chấp thuận ngoại lệ, thời hạn ngoại lệ hoặc điều kiện quay lại.

Những điều chỉ nên ghi là giả thuyết cần kiểm chứng:

- Mẫu có sẵn khiến người dùng hoàn tất hành vi kích hoạt nhưng chưa hiểu cách tổ chức công việc thực tế.
- Bước mời đồng đội quá sớm có thể gây nhầm lẫn cho một số người dùng.
- Nghiên cứu với người đã quen công cụ có thể bỏ sót khó khăn của người mới.

Không thể kết luận “nghiên cứu với tám người làm tính năng thất bại”. Hạn chế tuyển mẫu là một yếu tố cần sửa; cơ chế tác động đến hành vi cần được kiểm chứng bằng nghiên cứu bổ sung và dữ liệu phù hợp.

Một kết luận về **cách ra quyết định** có cơ sở hơn là:

> Nhóm đã dùng tăng kích hoạt làm lý do đủ để mở rộng, trong khi chưa kiểm chứng quan hệ với giá trị dài hạn và không thực thi ngưỡng bảo vệ đã đặt. Quy trình phê duyệt thiếu yêu cầu ghi nhận ngoại lệ và người chịu trách nhiệm với rủi ro ngoại lệ.

Kết luận này không buộc nhóm từ bỏ mọi cải tiến onboarding. Nó chỉ ra những điểm phải thay đổi trước khi tiếp tục mở rộng hoặc thử phương án mới.

### 7.5. Chuyển kết luận thành việc làm

| Hành động minh họa | Chủ sở hữu | Hạn tương đối | Bằng chứng nghiệm thu | Kiểm tra hiệu quả |
|---|---|---|---|---|
| Thêm mục xác nhận chỉ số chính, chỉ số bảo vệ, dữ liệu chưa chín và ngoại lệ vào đề xuất mở rộng | Người phụ trách vận hành sản phẩm | Trong 7 ngày sau postmortem | Mẫu được cập nhật; người phê duyệt biết cách dùng | Kiểm tra ba quyết định mở rộng tiếp theo có ghi đủ bằng chứng và xử lý ngoại lệ không |
| Phân tích nguyên nhân liên hệ hỗ trợ, đối chiếu với hành vi và nghiên cứu người mới chưa quen công cụ | PM phụ trách onboarding | Trong 14 ngày | Báo cáo tách dữ kiện, giả thuyết và đề xuất thử nghiệm | Quyết định thử tiếp dựa trên cơ chế đã kiểm chứng, không chỉ số lượng phản hồi |
| Xác định lại tiêu chí mở rộng và điều kiện dừng cho lần thử tiếp theo | PM phụ trách onboarding | Trước khi chạy thử nghiệm mới | Kế hoạch có định nghĩa chỉ số, cửa sổ quan sát, người theo dõi và quyền dừng | Trong thử nghiệm tiếp theo, cảnh báo có dẫn đến hành động đúng cam kết không |

Những hạn này chỉ là giả định minh họa. Nhóm thực tế phải chọn hạn phù hợp với mức rủi ro và năng lực thực hiện. Quyết định tiếp tục, thu hẹp hay hoàn tác luồng đang mở cần được xử lý theo dữ liệu hiện tại và quyền hạn thực tế, không suy ra máy móc từ bảng hành động.

### 7.6. Sản phẩm đầu ra: bản ghi kết luận và quy tắc nghiệm thu

Đây là **bản ghi mẫu đã điền**, tổng hợp tình huống trên; các vai trò và mốc tương đối là thiết kế minh họa, không phải xác nhận việc đã triển khai ngoài thực tế.

| Trường báo cáo | Nội dung hoàn chỉnh |
|---|---|
| Quyết định được xem lại | Mở luồng onboarding mới cho người đăng ký tiếp theo sau kết quả bảy ngày của thử nghiệm |
| Ngoài phạm vi | Đánh giá năng lực cá nhân; tính tổng chi phí hoặc tổng tác động của đợt mở rộng khi chưa có dữ liệu |
| Hồ sơ bằng chứng | Kế hoạch thử nghiệm chứa định nghĩa và ngưỡng; báo cáo bảy ngày; ghi nhận giới hạn nghiên cứu tám người; biên bản phê duyệt; kết quả ngày 30 được đánh dấu là đến sau |
| Kỳ vọng so với quan sát | Kích hoạt tăng 5 điểm phần trăm so với mục tiêu tăng ít nhất 3 điểm; hỗ trợ 2,2%, vượt trần 1,5%; giữ chân ngày 30 tăng quan sát 0,2 điểm, chưa được đánh giá đầy đủ về bất định |
| Kết luận có căn cứ | Ngưỡng bảo vệ đã biết không được thực thi; biên bản thiếu người chấp thuận ngoại lệ, thời hạn và điều kiện quay lại. Đây là lỗ hổng kiểm soát quyết định, không phải bằng chứng về thái độ của một cá nhân |
| Giả thuyết còn mở | Người dùng thao tác theo mẫu mà chưa hiểu công cụ; bước mời đồng đội gây nhầm lẫn. PM onboarding xác minh bằng quan sát tác vụ và phân loại phản hồi đã ẩn danh trong 14 ngày |
| Điều giữ lại | Duy trì phân nhóm tài khoản và định nghĩa chỉ số ổn định; không đưa người đăng ký sau mở rộng vào cohort thử nghiệm cũ |
| Thay đổi được chọn | Thêm cổng kiểm tra chỉ số bảo vệ và ngoại lệ vào đề xuất mở rộng; phân tích hỗ trợ; xác định lại tiêu chí thử tiếp theo theo bảng 7.5 |
| Quyết định sau xem lại | Chưa phê duyệt thêm một bước mở rộng dựa riêng vào tăng kích hoạt. PM onboarding chuyển tình trạng luồng đang mở cho người có quyền quyết định, kèm dữ liệu hiện tại và phương án kiểm soát; không tự coi postmortem là lệnh hoàn tác |
| Theo dõi | Người phụ trách vận hành nghiệm thu mẫu trong 7 ngày; kiểm tra việc áp dụng trên ba quyết định mở rộng phù hợp tiếp theo. Nếu chưa có đủ ba quyết định thì ghi chưa đủ quan sát, không đánh dấu hiệu quả đã xác nhận |
| Chia sẻ | Bản học hỏi dùng số liệu tổng hợp; nội dung hỗ trợ có thể nhận diện người dùng chỉ nằm trong nguồn hạn chế quyền xem |

**Bộ quy tắc nghiệm thu đề xuất** cho biểu mẫu mở rộng mới:

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: kết quả cần có |
|---|---|---|---|
| AC1 | Báo cáo có kích hoạt tăng 5 điểm nhưng hỗ trợ 2,2% vượt trần 1,5% | Nhóm trình mở rộng và chưa có ngoại lệ hợp lệ | Hồ sơ ở trạng thái bị chặn; người phê duyệt nhận lý do, không được tự động chuyển thành đã đạt |
| AC2 | Báo cáo chưa đủ cửa sổ ngày 30 | Người viết kết luận về giữ chân | Ghi dữ liệu chưa chín và mốc xem lại; không dùng tăng kích hoạt để thay cho bằng chứng giữ chân |
| AC3 | Một ngoại lệ nằm trong quyền hạn đã quy định | Người có quyền chấp thuận ngoại lệ | Ghi người chấp thuận, lý do, phạm vi, thời hạn, điều kiện dừng và người theo dõi; không sửa ngược ngưỡng gốc để biến vi phạm thành đạt |
| AC4 | Mẫu báo cáo đã cập nhật và được nghiệm thu | Nhóm đóng hành động triển khai | Có thể ghi đã triển khai, nhưng giữ kiểm tra hiệu quả mở cho đến khi xem được các quyết định áp dụng thực tế |

Ba lựa chọn thiết kế quan trọng:

1. **Lưu thời điểm bằng chứng ngay trong hồ sơ.** Cách này cho phép đánh giá quyết định bằng thông tin bảy ngày mà vẫn dùng kết quả ngày 30 để cập nhật giả thuyết, tránh thiên kiến nhìn lại.
2. **Tách cổng bảo vệ khỏi chỉ số chính.** Mức tăng kích hoạt không tự bù cho vi phạm hỗ trợ; ngoại lệ phải có người chịu trách nhiệm và giới hạn rõ, thay vì mặc nhiên hợp lệ vì lợi ích lớn.
3. **Tách nghiệm thu khỏi kiểm tra hiệu quả.** Biểu mẫu có thể đã được viết xong nhưng chưa được dùng; chỉ kiểm tra các quyết định tiếp theo mới cho biết cơ chế có thực sự thay đổi.

**Nhánh ngoại lệ:** Nếu không tìm thấy biên bản gốc, báo cáo ghi “chưa xác minh được cách phê duyệt”, không đổi thành “không ai phê duyệt”. Người điều phối giao chủ quyết định và người giữ dữ liệu tìm bản ghi trong một hạn cụ thể; lời kể hồi tưởng được đánh dấu riêng. Những dữ kiện đã kiểm tra, như tỷ lệ hỗ trợ vượt trần, vẫn có thể dùng để đề xuất cải tiến; kết luận về ai đã biết hoặc chấp thuận phải để mở. Nếu rủi ro còn diễn ra, cơ chế bảo vệ người dùng hiện có vẫn được kích hoạt theo thẩm quyền, không chờ tìm đủ hồ sơ.

## 8. Viết hành động cải tiến có chất lượng

Một bài học như “cần lắng nghe người dùng hơn” rất khó kiểm tra. Hãy chuyển nó thành một thay đổi có vị trí cụ thể trong công việc.

| Cách ghi yếu | Cách ghi có thể thực hiện |
|---|---|
| Cải thiện giao tiếp | Trước phê duyệt mở rộng, người giữ dữ liệu xác nhận các chỉ số bảo vệ; trường thiếu xác nhận phải được ghi là điểm chặn |
| Nghiên cứu kỹ hơn | Với giả thuyết ảnh hưởng người mới, kế hoạch tuyển mẫu phải bao gồm người chưa từng dùng loại công cụ đó; ghi giới hạn trước khi trình duyệt |
| Cẩn thận khi đọc số liệu | Báo cáo nêu tử số, mẫu số, cửa sổ quan sát và độ chín cohort cho từng chỉ số quyết định |
| Không chạy theo deadline | Kế hoạch ra mắt ghi rõ ai có quyền hoãn và điều kiện nào buộc phải xem lại lịch |
| Đào tạo lại toàn đội | Chỉ chọn đào tạo khi thiếu kiến thức được xác nhận; kèm thay đổi vào biểu mẫu hoặc công cụ để hành vi mới được hỗ trợ |

Ưu tiên sửa nơi quyết định được tạo ra. Nếu nhóm không có dữ liệu phù hợp, một lời nhắc “hãy đọc dữ liệu” không giải quyết được vấn đề. Nếu dữ liệu đã có nhưng ngưỡng không được thực thi, chỉ xây thêm dashboard cũng không đủ.

Giữ lại điều đã làm tốt. Ví dụ, thử nghiệm theo cohort giúp so sánh rõ ràng, hỗ trợ gắn nhãn vấn đề đều đặn, hoặc kỹ thuật giữ được khả năng quay lại phiên bản cũ. Bài học tốt cần bảo vệ những năng lực này để lần sửa quy trình không vô tình làm mất chúng.

## 9. Đưa bài học vào vận hành sản phẩm

Postmortem chỉ có ích khi kết luận đi vào các điểm ra quyết định sau này:

- **Xác định vấn đề:** điều chỉnh tiêu chí tuyển người nghiên cứu, cách phân biệt nhu cầu thường gặp với phản hồi nổi bật.
- **Kiểm chứng giả thuyết:** thêm giả định quan trọng còn bỏ ngỏ; kiểm tra chỉ số đại diện trước khi dựa vào nó.
- **Định vị:** cập nhật cách hiểu về phân khúc được hưởng lợi và phân khúc gặp khó khăn, không đổi thông điệp chỉ vì một chỉ số ngắn hạn.
- **Ưu tiên:** tính cả chi phí hỗ trợ, rủi ro và công việc phát sinh, thay vì chỉ tính tác động kỳ vọng trên chỉ số chính.
- **Lộ trình:** phân biệt điều đã cam kết với hạng mục còn phụ thuộc bằng chứng; thay đổi mốc khi điều kiện mở rộng thay đổi.
- **Ra mắt:** dùng phạm vi mở rộng theo giai đoạn, quyền dừng và tiêu chí quay lại đã thống nhất.
- **Đo lường:** sửa định nghĩa, chất lượng dữ liệu và cách diễn giải; lưu lịch sử thay đổi để so sánh đúng.

Không mặc định một bài học cục bộ áp dụng cho cả tổ chức. Ghi điều kiện áp dụng, chẳng hạn “quyết định mở rộng có chỉ số bảo vệ”, thay vì bắt mọi thay đổi câu chữ giao diện qua một hội đồng phê duyệt.

Theo dõi hiệu quả ở hai lớp:

1. **Thay đổi đã được dùng chưa?** Ví dụ, các đề xuất mở rộng tiếp theo có ghi ngoại lệ, người phê duyệt và thời hạn xử lý hay không.
2. **Thay đổi có giúp quyết định tốt hơn không?** Ví dụ, tín hiệu bất lợi có được phát hiện và xử lý sớm hơn; công việc làm lại có giảm; chi phí phối hợp tăng bao nhiêu.

Không dùng số lượng postmortem hoặc số lượng hành động đóng để tự khẳng định tổ chức học hỏi tốt. Nhiều hành động vụn có thể chỉ tạo cảm giác bận rộn. Cũng không biến “số quyết định thất bại” thành chỉ tiêu phạt, vì cách đó dễ làm nhóm né thử nghiệm hoặc giấu tín hiệu xấu.

## 10. Mẫu báo cáo có thể dùng lại

```text
Tên postmortem:
Ngày xem lại:
Quyết định được xem lại:
Phạm vi và điều nằm ngoài phạm vi:
Chủ quyết định / người điều phối:

1. Tóm tắt cho người không dự họp
- Chúng ta đã chọn gì, cho ai, với kỳ vọng nào?
- Điều gì đã diễn ra?
- Bài học và thay đổi quan trọng nhất là gì?

2. Bối cảnh tại thời điểm quyết định
- Vấn đề người dùng và mục tiêu kinh doanh:
- Phương án đã cân nhắc, kể cả giữ nguyên hiện trạng:
- Bằng chứng có trước quyết định và giới hạn:
- Giả định, bất định, ràng buộc:
- Tiêu chí thành công, chỉ số bảo vệ, quyền ngoại lệ:

3. Dòng thời gian
- Thời điểm / bằng chứng / điều nhóm biết / hành động:
- Đánh dấu phần hồi tưởng chưa xác minh:

4. Kỳ vọng và kết quả
- Định nghĩa chỉ số, tử số, mẫu số, cửa sổ quan sát:
- Kết quả theo phân khúc nếu có căn cứ:
- Độ chín dữ liệu, bất định và cách giải thích khác:

5. Phân tích
- Điều nên giữ lại:
- Yếu tố đóng góp và bằng chứng tương ứng:
- Dữ kiện / suy luận / giả thuyết / chưa biết:
- Chất lượng quyết định, thực thi và kết quả được tách riêng:
- Bất đồng còn lại và cách giải quyết:

6. Quyết định sau xem lại
- Sản phẩm cần tiếp tục, sửa, thu hẹp hay dừng điều gì?
- Cần thêm bằng chứng nào trước quyết định tiếp theo?

7. Hành động cải tiến
- Hành động / rủi ro được xử lý / chủ sở hữu / hạn:
- Bằng chứng nghiệm thu / mốc kiểm tra hiệu quả:
- Phạm vi áp dụng / điều kiện sửa hoặc bỏ:

8. Theo dõi và chia sẻ
- Mốc kiểm tra tiếp theo:
- Nơi theo dõi hành động:
- Ai được xem báo cáo; phần nào cần giới hạn truy cập:
```

Mẫu này là công cụ hỗ trợ suy nghĩ. Có thể rút gọn ở quyết định nhỏ, nhưng không nên bỏ phân biệt giữa điều biết trước và điều biết sau, giữa kết quả và cách ra quyết định, hoặc giữa hành động đã triển khai và hiệu quả đã kiểm tra.

## Lỗi thường gặp và cách sửa

| Lỗi | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Thiên kiến nhìn lại | “Điều này quá hiển nhiên, sao lúc đó không biết?” | Gán thông tin đến muộn cho quá khứ làm nhóm đánh giá sai chất lượng quyết định | Đánh dấu bằng chứng có trước/sau; sửa “phải biết ngày 30 sẽ không tăng” thành “ngày phê duyệt chưa có dữ liệu ngày 30” |
| Thiên kiến kết quả | Kết quả tốt được dùng để chứng minh mọi bước đều đúng | May mắn che lỗ hổng, khiến lần sau nhóm lặp lại cách làm rủi ro | Đánh giá cách làm độc lập với kết quả, xem cả trường hợp thành công; yêu cầu kiểm tra tiêu chí và phương án tại thời điểm lựa chọn |
| Chỉ chọn bằng chứng thuận ý | Bỏ qua cohort hoặc phản hồi không khớp câu chuyện | Cơ chế đề xuất chỉ giải thích một phần dữ liệu, dễ dẫn đến sửa nhầm vấn đề | Liệt kê bằng chứng trái chiều, giới hạn dữ liệu và cách giải thích khác ngay cạnh từng kết luận |
| Đồng thuận theo quyền lực | Mọi ý kiến lặp lại kết luận của lãnh đạo | Người khác ngại nêu tín hiệu bất lợi; sự im lặng bị coi thành đồng ý | Thu ý kiến độc lập trước họp, cho người ít quyền lực nói trước và ghi bất đồng có bằng chứng thay vì ép đồng thuận |
| Quy về một người | “Do PM”, “do dữ liệu”, “do hỗ trợ” | Nhãn cá nhân thay thế phân tích khiến nhóm không sửa quyền hạn, công cụ hoặc điều kiện phối hợp | Giữ tên chủ quyết định nhưng mô tả cơ chế: “biểu mẫu không chặn khi thiếu xác nhận chỉ số bảo vệ”; giao một người chịu trách nhiệm sửa |
| Khẳng định nhân quả quá mức | Thấy hai chỉ số cùng tăng rồi coi một cái gây ra cái kia | Chưa loại trừ thay đổi đo lường hoặc thành phần người dùng nên có thể chọn can thiệp không hiệu quả | Kiểm tra định nghĩa và phân nhóm; ghi kết luận là giả thuyết nếu chưa đủ căn cứ, thiết kế kiểm chứng phân biệt các cách giải thích |
| Sinh quá nhiều thủ tục | Mỗi bài học thêm một cuộc họp hoặc chữ ký | Chi phí phối hợp tăng mà điểm hỏng của quyết định vẫn chưa được xử lý | Chọn điểm kiểm soát nhỏ nhất xử lý được rủi ro; thử trường xác nhận bắt buộc cho quyết định mở rộng thay vì thêm hội đồng cho mọi thay đổi |
| Đóng hồ sơ sau cuộc họp | Hành động không có chủ hoặc không có ngày xem lại | Không ai kiểm tra việc áp dụng; hoàn tất tài liệu bị nhầm là cải tiến có hiệu quả | Gắn vào luồng công việc, ghi chủ/hạn/bằng chứng nghiệm thu; tách trạng thái đã triển khai khỏi đã kiểm tra hiệu quả |

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ phân loại bằng chứng đến thiết kế cải tiến. Các dữ kiện đều là giả định học tập; không cộng dồn người dùng hoặc kết quả giữa các bài.

### Bài 1. Chốt phạm vi và thời điểm bằng chứng

**Đầu vào:** Nhóm quyết định mở bộ lọc tìm kiếm mới từ 10% lên 100% người dùng vào thứ Tư. Hồ sơ có bốn mục:

- E1: Kế hoạch ghi điều kiện mở rộng và quyền phê duyệt, được lưu thứ Hai.
- E2: Báo cáo thứ Ba ghi tác vụ tìm kiếm hoàn tất nhanh hơn trong thử nghiệm; chưa đánh giá việc quay lại sử dụng.
- E3: Báo cáo hoàn tất hai tuần sau cho thấy hành vi quay lại sử dụng không đổi.
- E4: Lời kể trong cuộc postmortem rằng “hình như đã có cảnh báo”, nhưng chưa tìm được bản ghi cảnh báo.

**Đầu ra:** Viết một câu phạm vi có điều loại trừ; lập bảng bốn dòng phân loại nguồn có trước/có sau/chưa xác minh, đồng thời nêu mỗi nguồn cho phép kết luận gì. Không tự coi E4 là dữ kiện đã biết vào thứ Tư.

### Bài 2. Đọc chỉ số khi đơn vị đếm và cửa sổ khác nhau

**Đầu vào:** Thử nghiệm giữ phân nhóm và định nghĩa ổn định, mỗi nhánh có 4.000 tài khoản đủ bảy ngày. Nhánh cũ có 1.200 người kích hoạt và 60 người liên hệ hỗ trợ. Nhánh mới có 1.440 người kích hoạt, 96 người liên hệ hỗ trợ, gửi tổng cộng 150 ticket. Chỉ số bảo vệ là tỷ lệ người liên hệ hỗ trợ không vượt 2,0%. Mới 800 tài khoản ở mỗi nhánh đủ ngày 30, chưa cung cấp kết quả giữ chân.

**Đầu ra:** Lập bảng tỷ lệ kích hoạt, tỷ lệ người liên hệ hỗ trợ, chênh lệch theo điểm phần trăm và mức vượt trần của nhánh mới. Tính mức tăng kích hoạt tương đối; viết hai kết luận được phép và hai điều chưa được khẳng định. Giải thích vì sao không dùng 150 ticket thay cho số người liên hệ hỗ trợ và không lấy toàn bộ 4.000 tài khoản làm mẫu số giữ chân ngày 30 khi chưa đủ cửa sổ quan sát.

### Bài 3. Xử lý hồ sơ thiếu và rủi ro đang tiếp diễn

**Đầu vào:** Báo cáo gốc trước mở rộng xác nhận tỷ lệ liên hệ hỗ trợ 3,1%, trần đã đặt là 2,0%. Không tìm thấy biên bản phê duyệt hay bản ghi ngoại lệ. Một quản lý nói “PM cố tình phớt lờ cảnh báo”, nhưng chưa có bằng chứng về động cơ hoặc ai đã đọc báo cáo. Luồng mới vẫn hoạt động; quy trình hiện hành trao quyền dừng mở rộng và xử lý khẩn cho người phụ trách phát hành, không phải người điều phối postmortem.

**Đầu ra:** Viết hai dữ kiện và hai điều còn chưa biết; sửa câu quy lỗi thành kết luận đúng mức; đề xuất một việc bảo vệ người dùng qua đúng thẩm quyền và một hành động tìm bằng chứng có chủ sở hữu, hạn, điều kiện nghiệm thu. Nêu điều phải làm nếu hết hạn vẫn không tìm được hồ sơ.

### Bài 4. Tổng hợp bản ghi và thiết kế vòng cải tiến

Dùng tình huống giả định ở mục 7. Bạn là người điều phối postmortem cho **quyết định mở rộng luồng mới sau kết quả bảy ngày**, không phải đánh giá toàn bộ năng lực của nhóm.

Hãy tạo một bản ghi ngắn trả lời các yêu cầu:

1. Viết phạm vi quyết định trong một câu, nêu điều nằm ngoài phạm vi.
2. Tính chênh lệch kích hoạt theo điểm phần trăm và theo tỷ lệ tương đối. Tính mức vượt ngưỡng hỗ trợ.
3. Liệt kê ba thông tin đã có khi phê duyệt và một thông tin chỉ có về sau.
4. Viết một kết luận về chất lượng quyết định mà không dùng kết quả ngày 30 để quy lỗi ngược về quá khứ.
5. Nêu hai giả thuyết về hành vi người dùng cần kiểm chứng, kèm bằng chứng muốn thu thập để phân biệt chúng.
6. Đề xuất tối đa ba hành động cải tiến. Mỗi hành động phải có chủ sở hữu, hạn, điều kiện nghiệm thu và cách kiểm tra hiệu quả.
7. Nêu một điều nên giữ lại và một kết luận hiện chưa được phép khẳng định.

Không tự bổ sung chi phí hỗ trợ, mức doanh thu hoặc tổng số người bị ảnh hưởng ngoài cohort, vì đề chưa cung cấp những dữ kiện đó.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

Phạm vi: “Xem lại quyết định thứ Tư mở bộ lọc mới từ 10% lên 100% người dùng dựa trên hồ sơ khi đó; không đánh giá toàn bộ dự án hoặc hiệu suất cá nhân.” Phạm vi này khoanh đúng một lựa chọn và tránh biến mọi kết quả sau ra mắt thành lỗi của cùng một quyết định.

| Nguồn | Phân loại thời điểm | Kết luận được phép |
|---|---|---|
| E1 | Có trước | Có thể kiểm tra tiêu chí và quyền đã được quy định; chưa đủ chứng minh các bước đã được thực hiện |
| E2 | Có trước | Nhóm có tín hiệu tác vụ nhanh hơn; chưa có bằng chứng trong hồ sơ này về quay lại sử dụng |
| E3 | Có sau | Dùng để cập nhật hiểu biết về giá trị dài hạn, không coi đây là điều nhóm đã biết vào thứ Tư |
| E4 | Hồi tưởng chưa xác minh | Ghi lời kể và giao tìm nguồn, không kết luận cảnh báo chắc chắn đã có hoặc đã được đọc |

### Đáp án bài 2

| Chỉ số | Nhánh cũ | Nhánh mới | Chênh lệch mới trừ cũ |
|---|---:|---:|---:|
| Kích hoạt bảy ngày | 1.200/4.000 = 30,0% | 1.440/4.000 = 36,0% | +6,0 điểm phần trăm |
| Người liên hệ hỗ trợ bảy ngày | 60/4.000 = 1,5% | 96/4.000 = 2,4% | +0,9 điểm phần trăm |

Mức tăng kích hoạt tương đối là `(36% - 30%) / 30% = 20%`. Nhánh mới vượt trần hỗ trợ `2,4% - 2,0% = 0,4 điểm phần trăm`. Phải phân biệt mức vượt trần với mức tăng 0,9 điểm so với nhánh cũ vì chúng dùng hai mốc so sánh khác nhau.

Hai kết luận được phép: chênh lệch kích hoạt quan sát là +6 điểm; chỉ số bảo vệ quan sát của nhánh mới không đạt. Hai điều chưa được khẳng định: giữ chân ngày 30 tăng; hiệu quả dài hạn đã đủ để phê duyệt mở rộng. Chưa có phân tích bất định hoặc dữ liệu giữ chân nên các kết luận này vượt dữ kiện.

150 là số ticket, không phải số người; dùng 150/4.000 sẽ đổi chỉ số thành số ticket trên tài khoản, không phải tỷ lệ người cần hỗ trợ. Giữ chân ngày 30 cần dữ liệu hoạt động và mẫu số tài khoản đủ cửa sổ theo định nghĩa; 3.200 người chưa đủ ngày ở mỗi nhánh không được mặc định là không giữ chân. Ngay cả với 800 người đã đủ ngày, đề chưa cho tử số và chưa cho phép suy rộng sang toàn cohort.

### Đáp án bài 3

- Dữ kiện 1: báo cáo có trước mở rộng ghi hỗ trợ 3,1%, cao hơn trần 2,0% là 1,1 điểm phần trăm.
- Dữ kiện 2: trong lần rà soát hiện tại chưa tìm thấy biên bản phê duyệt hoặc ngoại lệ. Đây là kết quả tìm kiếm hồ sơ, không chứng minh chưa từng có người phê duyệt.
- Chưa biết 1: ai đã đọc báo cáo và biết mức vượt trần khi quyết định.
- Chưa biết 2: có ngoại lệ hợp lệ hoặc căn cứ khác đã được lưu ở nơi chưa kiểm tra hay không; động cơ của PM cũng chưa được xác minh.

Câu sửa: “Báo cáo trước mở rộng ghi vi phạm trần hỗ trợ; hồ sơ đang có chưa cho phép xác minh cách phê duyệt và xử lý ngoại lệ.” Câu này không giảm nhẹ dữ kiện bất lợi nhưng không gán động cơ không có chứng cứ.

Việc trước mắt: chuyển ngay báo cáo và trạng thái luồng còn hoạt động cho người phụ trách phát hành để đánh giá biện pháp kiểm soát theo quy trình hiện hành; người điều phối không tự thực hiện quyền dừng mà mình không có. Hành động tìm bằng chứng: chủ quyết định chịu trách nhiệm tìm bản phê duyệt, phối hợp người giữ dữ liệu đối chiếu thời điểm, trả kết quả trong 24 giờ theo hạn đề xuất cho tình huống. Nghiệm thu khi có nguồn kiểm tra được, hoặc có danh mục nơi đã tìm và điểm chưa xác minh nếu không tìm thấy. Hết hạn vẫn thiếu thì lưu kết luận giới hạn, báo người bảo trợ quyết định bước điều tra và sửa cơ chế lưu hồ sơ; không điền hồi tưởng thành bản ghi gốc.

### Đáp án bài 4

1. **Phạm vi:** xem lại quyết định mở rộng sau dữ liệu bảy ngày, loại trừ đánh giá thái độ cá nhân và tổng tác động ngoài cohort. Cách khoanh này gắn kết luận với đúng thời điểm và đối tượng.
2. **Tính toán:** kích hoạt tăng 5 điểm phần trăm, tương đương khoảng 16,1% so với nền 31%. Hỗ trợ vượt ngưỡng bảo vệ 0,7 điểm phần trăm, không phải 1,2 điểm; 1,2 là chênh lệch so với đối chứng.
3. **Trước/sau:** khi phê duyệt, nhóm đã biết kết quả kích hoạt, tỷ lệ hỗ trợ và giới hạn tuyển mẫu nghiên cứu. Kết quả giữ chân ngày 30 đầy đủ là thông tin đến sau nên không được gán ngược vào quyết định bảy ngày.
4. **Kết luận:** có thể phê bình việc không thực thi ngưỡng bảo vệ đã biết và không ghi nhận ngoại lệ. Không thể nói nhóm đáng lẽ phải biết trước chính xác kết quả ngày 30; điểm yếu nằm ở cách xử lý rủi ro và bất định đã biết.
5. **Giả thuyết:** người dùng hoàn tất mẫu nhưng chưa hiểu công cụ, hoặc bước mời đồng đội gây nhầm lẫn. Quan sát tác vụ tạo bảng không dựa vào mẫu giúp kiểm tra giả thuyết đầu; phân loại nội dung hỗ trợ đã ẩn danh và quan sát bước mời giúp kiểm tra giả thuyết sau. Cần phép kiểm chứng phù hợp nếu muốn khẳng định thay đổi thiết kế gây ra cải thiện, thay vì chỉ dựa vào số lượng phản hồi.
6. **Ba hành động mẫu:** bảng dưới đây thay đổi trực tiếp cách chuẩn bị hoặc phê duyệt quyết định. “Cẩn thận hơn lần sau” không có điều kiện nghiệm thu tương đương.

| Hành động | Chủ sở hữu | Hạn đề xuất | Nghiệm thu | Kiểm tra hiệu quả |
|---|---|---|---|---|
| Bắt buộc ghi chỉ số bảo vệ, dữ liệu chưa chín và ngoại lệ trong đề xuất mở rộng | Người phụ trách vận hành sản phẩm | 7 ngày sau postmortem | Mẫu có các trường, trạng thái chặn và hướng dẫn quyền ngoại lệ | Rà ba quyết định phù hợp tiếp theo xem tín hiệu vượt trần có được xử lý không |
| Kiểm chứng hai giả thuyết hành vi với người mới chưa quen công cụ | PM onboarding | 14 ngày | Có quan sát tác vụ, phân loại phản hồi và giới hạn; tách kết luận khỏi giả thuyết | Kiểm tra quyết định thử tiếp có dùng bằng chứng mới để chọn phương án không |
| Chốt ngưỡng và quyền dừng cho lần thử tiếp theo | PM onboarding | Trước thử nghiệm mới | Kế hoạch có định nghĩa, cửa sổ, người theo dõi và người được quyền dừng | Đối chiếu cảnh báo thực tế với hành động cam kết; nếu chưa có cảnh báo thì chưa kết luận khả năng phản ứng đã được kiểm chứng |

7. **Điều giữ lại và giới hạn:** giữ phân nhóm thử nghiệm và định nghĩa chỉ số thống nhất vì chúng hỗ trợ so sánh. Chưa thể khẳng định tăng kích hoạt chắc chắn làm tăng giữ chân, hoặc tổng chi phí hỗ trợ tăng đúng bằng tỷ lệ người liên hệ hỗ trợ, vì chưa có bằng chứng tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Một kết quả tốt có đủ chứng minh cách ra quyết định tốt không? Vì sao?
2. Postmortem quyết định sản phẩm khác retrospective theo chu kỳ ở đối tượng xem lại nào?
3. Vì sao phải tách “nhóm đã tin chỉ số kích hoạt dự báo giữ chân” khỏi “nhóm đã kiểm chứng quan hệ đó”?
4. Không quy lỗi cá nhân có đồng nghĩa với bỏ tên chủ quyết định và chủ hành động không?
5. Nếu bằng chứng trái chiều chưa thể giải thích trong thời gian họp thì nên ghi nhận thế nào?
6. Vì sao hành động “đã cập nhật biểu mẫu” chưa đủ để ghi “đã giảm rủi ro ra quyết định”?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không.** Kết quả tốt có thể chịu tác động của may mắn hoặc bối cảnh bên ngoài. Cần xem thông tin, phương án, bất định và cách kiểm soát rủi ro khi lựa chọn để tránh hợp thức hóa lỗ hổng.
2. **Postmortem tập trung vào một quyết định và bối cảnh của nó; retrospective tập trung vào cách cộng tác trong một chu kỳ.** Hai hoạt động có thể chia sẻ bằng chứng nhưng không nên trộn thành đánh giá mọi mặt của cả dự án.
3. **Niềm tin là giả định, còn kiểm chứng là yêu cầu có bằng chứng.** Nhầm hai trạng thái khiến nhóm dùng chỉ số đại diện để kết luận giá trị dài hạn dù cơ chế liên hệ chưa được xác nhận.
4. **Không.** Vẫn cần ghi người có quyền lựa chọn và người chịu trách nhiệm cải tiến để theo dõi cam kết. Điều cần tránh là dùng nhãn cá nhân hoặc động cơ không có chứng cứ thay cho phân tích điều kiện và cơ chế.
5. **Lưu nguồn trái chiều, giới hạn và bất đồng; giao người xác minh với hạn trả lời.** Tạm dừng kết luận liên quan thay vì biểu quyết sự thật, vì đồng thuận không thay thế bằng chứng.
6. **Đó mới là bằng chứng triển khai.** Phải quan sát biểu mẫu có được dùng và có làm tín hiệu rủi ro dẫn đến xử lý phù hợp trong các quyết định sau không; nếu chưa có cơ hội áp dụng thì trạng thái hiệu quả còn mở.

</details>

## Checklist nghiệm thu

- [ ] Báo cáo nêu đúng một quyết định chính, thời điểm, người có quyền chọn, đối tượng và điều nằm ngoài phạm vi.
- [ ] Mỗi nguồn bằng chứng được đánh dấu có trước/có sau/chưa xác minh; hồi tưởng không bị ghi thành bản gốc.
- [ ] Chỉ số quyết định ghi đủ tử số, mẫu số, đơn vị, cửa sổ quan sát và độ chín cohort; số ticket không bị thay cho số người.
- [ ] Báo cáo tách chất lượng quyết định, chất lượng thực thi và kết quả, kể cả khi kết quả thuận lợi.
- [ ] Kết luận về yếu tố đóng góp nối được với bằng chứng; giả thuyết và thông tin chưa biết không được trình bày như nhân quả đã xác nhận.
- [ ] Mọi vi phạm ngưỡng bảo vệ được nêu rõ; nếu có ngoại lệ thì có người chấp thuận đúng quyền, lý do, phạm vi, thời hạn và điều kiện dừng.
- [ ] Rủi ro đang tiếp diễn được chuyển xử lý theo thẩm quyền, không bị trì hoãn để chờ postmortem hoàn tất.
- [ ] Bất đồng và bằng chứng trái chiều được lưu; thiếu hồ sơ có người xác minh và hạn, không bị che bằng đồng thuận hoặc quy lỗi.
- [ ] Mỗi hành động có chủ sở hữu, hạn, bằng chứng nghiệm thu và mốc kiểm tra hiệu quả riêng; chưa áp dụng thì chưa ghi đã có hiệu quả.
- [ ] Bản chia sẻ loại bỏ dữ liệu nhận diện không cần thiết, giữ quyền truy cập phù hợp và nêu điều kiện tái sử dụng bài học.

## Ghi nhớ

Một postmortem tốt giúp nhóm nói rõ ba điều: **vì sao quyết định lúc đó có vẻ hợp lý, bằng chứng mới đã thay đổi hiểu biết gì, và lần tới cơ chế nào sẽ khác**. Khi ba điều này nối với hành động có chủ sở hữu và kiểm tra sau áp dụng, việc xem lại quyết định mới trở thành năng lực vận hành sản phẩm lâu dài.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu gốc của đơn vị công bố về thực hành học hỏi sau sự kiện. Bài học vận dụng nguyên tắc vào quyết định sản phẩm; không coi quy trình sự cố kỹ thuật hoặc retrospective là khuôn bắt buộc cho mọi quyết định sản phẩm.

1. [Google SRE, chương 15: Postmortem Culture — Learning from Failure](https://sre.google/sre-book/postmortem-culture/). Tra nguyên tắc không quy lỗi, tiêu chí chọn sự kiện cần xem lại và vai trò của hành động phòng ngừa trong postmortem.
2. [Google SRE Workbook, chương 10: Postmortem Culture — Learning from Failure](https://sre.google/workbook/postmortem-culture/). Tra đối chiếu báo cáo chất lượng thấp/cao và cách biến kết luận thành thực hành học hỏi; dùng để rà cách viết yếu tố đóng góp và hành động theo dõi.
3. [Atlassian Team Playbook: Sprint Retrospectives](https://www.atlassian.com/team-playbook/plays/retrospective). Tra cách thu góc nhìn, ghi điều nên giữ/cần sửa và chọn hành động cải tiến; đối chiếu để phân biệt retrospective theo chu kỳ với postmortem một quyết định.
