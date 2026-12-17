# Thiết kế nhịp phản hồi, rà soát và cập nhật kế hoạch

Một kế hoạch phân tích cần cho nhóm biết khi nào phải học thêm, khi nào cần quyết định và khi nào phải thay đổi cách làm. Nếu chỉ ghi lịch phỏng vấn và hạn nộp tài liệu, kế hoạch có thể vẫn “đúng tiến độ” trong lúc những mâu thuẫn quan trọng chưa được giải quyết. Nhịp phản hồi tốt giúp phát hiện vấn đề trước quyết định khó sửa và chuyển kết quả trao đổi thành hành động có người theo dõi.

Trong chương **Lập kế hoạch phân tích** của module **BUSINESS_ANALYSIS**, phản hồi xuất hiện ở nhiều điểm: xác nhận kết quả khảo sát, rà soát BPMN, kiểm tra quy tắc DMN, đối chiếu Fit–Gap, thống nhất đặc tả và nghiệm thu, kiểm tra dữ liệu SQL hoặc đánh giá kết quả sau thay đổi. Bài học tập trung cách tổ chức những vòng này thành một cơ chế vận hành rõ ràng.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt phản hồi, rà soát, xác nhận, phê duyệt và cập nhật kế hoạch.
- Chọn nhịp theo lịch, theo mốc công việc và theo sự kiện phát sinh.
- Chuẩn bị một gói nội dung giúp người tham gia phản hồi đúng câu hỏi.
- Xử lý phản hồi thành quyết định, hành động hoặc câu hỏi cần xác minh.
- Cập nhật kế hoạch theo tác động và thông báo đúng người.

## 2. Một vòng phản hồi phải đi đến đâu?

Vòng phản hồi cần khép được đường nối sau:

```text
Câu hỏi hoặc quyết định cần làm rõ
                ↓
Nội dung và bằng chứng để xem xét
                ↓
Người phù hợp cung cấp phản hồi
                ↓
Phân loại, kiểm tra và xử lý
                ↓
Quyết định hoặc hành động có trách nhiệm
                ↓
Cập nhật nội dung, kế hoạch và thông báo
                ↓
Xác minh đã xử lý được vấn đề ban đầu
```

Một cuộc họp kết thúc chưa có nghĩa vòng đã khép. Nếu ý kiến chỉ được ghi lại mà không có người xử lý, thời điểm cần kết quả và cách kiểm tra, cùng một vấn đề có thể xuất hiện trở lại ở lần rà soát tiếp theo.

### 2.1. Phân biệt các kết quả thường bị gọi chung là “đã review”

| Hoạt động | Mục đích | Kết quả cần ghi |
|---|---|---|
| Thu phản hồi | Tìm cách hiểu, trải nghiệm, nhu cầu hoặc vấn đề từ người tham gia. | Ý kiến, tình huống, nguồn và bằng chứng. |
| Rà soát | Xem nội dung có thiếu, sai, mâu thuẫn hoặc chưa phù hợp không. | Phát hiện và việc cần xử lý. |
| Xác nhận thông tin | Kiểm tra thông tin phản ánh đúng thực tế hoặc cách hiểu trong phạm vi của người xác nhận. | Nội dung được xác nhận và giới hạn. |
| Phê duyệt | Người đủ quyền chấp nhận một nội dung hoặc lựa chọn cụ thể. | Quyết định gắn phiên bản, điều kiện và hiệu lực. |
| Cập nhật kế hoạch | Điều chỉnh việc, trình tự, người tham gia hoặc mốc theo thông tin mới. | Thay đổi, lý do, tác động và cách thông báo. |

Người dùng thích một nguyên mẫu chưa chứng minh quy tắc đã đúng. Nhóm kỹ thuật thấy phương án khả thi chưa thay thế quyền xác nhận nghiệp vụ. BA cần ghi đúng ý nghĩa của từng phản hồi để tránh mở rộng kết luận quá mức.

## 3. Thiết kế ba loại nhịp bổ sung cho nhau

### 3.1. Nhịp theo lịch

Dùng khi cần duy trì trao đổi đều đặn và phối hợp khả năng tham gia. Ví dụ: một lần mỗi tuần xem câu hỏi nghiệp vụ còn mở; một phiên kiểm tra dữ liệu đã được đặt trước với nhóm kỹ thuật.

Nhịp này cần có đầu vào và mục đích rõ. Nếu chưa có nội dung cần quyết định, có thể cập nhật bằng văn bản thay vì tổ chức cuộc họp chỉ để giữ lịch. Ngược lại, không đợi đúng lịch nếu có vấn đề sẽ gây sai nghiêm trọng cho công việc đang tiếp tục.

### 3.2. Nhịp theo mốc

Dùng trước khi một đầu ra trở thành căn cứ cho bước tiếp theo, chẳng hạn:

- Xác nhận kết quả khảo sát trước khi dùng làm mô hình hiện trạng.
- Rà soát BPMN và quy tắc trước khi chốt yêu cầu hành vi.
- Kiểm tra ca biên và tiêu chí chấp nhận trước khi triển khai phần liên quan.
- Xác nhận cách đo trước khi xây báo cáo hoặc so sánh trước–sau.
- Xem bằng chứng đủ điều kiện trước khi chấm điểm nhà cung cấp.

Mốc nên gắn với quyết định hoặc điều kiện chuyển bước, không chỉ với ngày một tài liệu được lưu lên thư mục.

### 3.3. Nhịp theo sự kiện

Dùng khi có thông tin làm thay đổi căn cứ hoặc rủi ro của kế hoạch:

- Phát hiện quy tắc mâu thuẫn hoặc một ngoại lệ chưa được phân tích.
- Người có quyền xác nhận không thể tham gia như dự kiến.
- Dữ liệu thiếu trường cần thiết cho chỉ số đã thống nhất.
- Đối soát phát hiện gửi trùng, sai thứ tự hoặc thất lạc sự kiện.
- Có đề nghị mở rộng phạm vi hoặc thay đổi chính sách.

Cần xác định điều gì kích hoạt trao đổi bổ sung, ai tiếp nhận và ai quyết định. Nếu chỉ ghi “liên hệ khi cần”, nhóm dễ có kỳ vọng khác nhau về độ khẩn cấp.

### 3.4. Phối hợp cả ba

Ví dụ, nhóm có phiên nghiệp vụ định kỳ mỗi tuần; đặt mốc rà soát trước phát triển; và có quy tắc mở trao đổi ngay khi phát hiện yêu cầu đang cho phép phiếu thiếu chứng từ được chọn cấp duyệt. Ba nhịp phục vụ ba nhu cầu khác nhau, không thay thế nhau.

## 4. Chọn nhịp theo quyết định, phụ thuộc và thời gian phản hồi

Các câu hỏi sau giúp chọn lịch hợp lý:

1. **Quyết định nào cần có trước công việc nào?** Câu hỏi chứng từ phải được xử lý trước khi xây chức năng tự xác nhận đủ hồ sơ.
2. **Ai có đủ thông tin và quyền để trả lời?** Không chỉ chọn người đang rảnh.
3. **Người đó cần bao lâu để chuẩn bị?** Cần gửi nội dung sớm đủ để họ đọc, tìm hồ sơ và tham vấn nội bộ.
4. **Nếu chưa có câu trả lời thì nhóm có thể làm phần độc lập nào?** Ghi rõ phần có thể tiếp tục và phần bị chặn.
5. **Khi nào thông tin đến muộn sẽ làm phát sinh sửa lại?** Đặt rà soát trước điểm cam kết đó.
6. **Nếu ý kiến mâu thuẫn thì cần thêm ai và bao lâu?** Chừa thời gian xử lý quyết định, không chỉ thời gian tổ chức cuộc họp đầu tiên.

Nhịp nhanh chỉ hữu ích khi có nội dung đủ rõ và người tham gia có thể phản hồi. Gửi bản nháp mới mỗi ngày cho một chủ quy trình chỉ có thời gian đọc mỗi tuần dễ làm các phiên bản chồng lên nhau.

## 5. Lập một ma trận phản hồi tối thiểu

Có thể dùng bảng sau trong kế hoạch BA:

| Nội dung cần xem | Câu hỏi cần giải quyết | Ai tham gia? | Khi nào? | Bằng chứng đầu vào | Đầu ra và đầu mối |
|---|---|---|---|---|---|
| Kết quả khảo sát | Đã phản ánh đúng hiện trạng chưa? | Người thực hiện và chủ quy trình. | Sau khảo sát, trước mô hình hóa chi tiết. | Ghi nhận, ví dụ và điểm chưa rõ. | Bản xác nhận hoặc câu hỏi mới; BA theo dõi. |
| Luồng và quy tắc | Thứ tự, nhánh và trách nhiệm có đúng không? | Nghiệp vụ, kiểm soát, kỹ thuật, kiểm thử. | Trước khi dùng làm căn cứ xây dựng. | BPMN, bảng quyết định và ca biên. | Phát hiện, quyết định và phiên bản cập nhật. |
| Định nghĩa đo | Chỉ số đo điều gì và dữ liệu có đủ không? | Chủ chỉ số, dữ liệu, kỹ thuật, vận hành. | Trước yêu cầu báo cáo và lập đường cơ sở. | Công thức, mẫu dữ liệu và dấu thời gian. | Định nghĩa, nguồn và giới hạn được xác nhận. |
| Nguyên mẫu | Người dùng có hiểu và thực hiện được nhiệm vụ không? | Đại diện người sử dụng thực tế. | Theo từng câu hỏi thiết kế. | Nguyên mẫu và nhiệm vụ thử. | Quan sát, điểm cần sửa và cách thử lại. |
| Kế hoạch phân tích | Có phụ thuộc, rủi ro hoặc thay đổi nào cần xử lý không? | BA và người phụ trách các phần liên quan. | Định kỳ và khi có sự kiện kích hoạt. | Việc đang làm, vấn đề mở, quyết định mới. | Kế hoạch cập nhật và bên cần thông báo. |

Nếu một cột ghi “tất cả”, cần xem lại. Một bảng càng cụ thể về câu hỏi, người trả lời và bằng chứng thì càng dễ dùng để điều phối.

## 6. Chuẩn bị gói rà soát để nhận phản hồi có chất lượng

Một gói ngắn, đúng trọng tâm thường gồm:

- Mục đích và quyết định cần có.
- Nội dung, mã hoặc phiên bản đang được xem xét.
- Bối cảnh và quy tắc đã biết.
- Ví dụ giúp nhìn thấy điểm dễ hiểu khác nhau.
- Câu hỏi còn mở, các lựa chọn và tác động.
- Người được yêu cầu phản hồi nội dung nào và thời điểm cần kết quả.

Ví dụ yêu cầu phản hồi: “Vui lòng kiểm tra ba nhánh số tiền không hợp lệ, thiếu chứng từ và đủ điều kiện; xác nhận tại 20.000.000 đồng chuyển giám đốc; chỉ rõ tiêu chí chứng từ còn thiếu. Bản này chưa đề xuất thay chính sách hạn mức.” Cách nêu đó giúp người xem biết cần tập trung vào đâu.

Không nên hỏi chung “mọi người xem có gì góp ý không?” rồi coi việc không có bình luận là bằng chứng toàn bộ nội dung đã chính xác và được phê duyệt.

## 7. Xử lý phản hồi thành các loại việc khác nhau

Một phản hồi có thể chứa nhiều nội dung. Cần tách chúng trước khi quyết định cách xử lý.

| Loại phản hồi | Ví dụ | Xử lý phù hợp |
|---|---|---|
| Sửa thông tin ghi nhận sai | Biên bản ghi “trên 20 triệu” trong khi quy tắc là “từ 20 triệu”. | Sửa, kiểm tra liên kết bị ảnh hưởng và xác nhận lại nếu cần. |
| Làm rõ cách hiểu | Chưa rõ ai đánh dấu chứng từ đủ. | Giao câu hỏi cho đúng người; cập nhật mô hình sau quyết định. |
| Phát hiện thiếu hoặc mâu thuẫn | Luồng cho phép chọn cấp trước khi kiểm tra chứng từ. | Xử lý mâu thuẫn với quy tắc đã giao; kiểm tra các phần liên quan. |
| Đề nghị cải thiện giải pháp | Đưa hướng dẫn thiếu chứng từ vào ngay thông báo. | Phân tích giá trị, phạm vi và tác động; quyết định theo thẩm quyền. |
| Đề nghị thay chính sách | Đổi ngưỡng cấp duyệt hoặc cho phép bổ sung sau. | Phân tích tác động và trình người có quyền thay chính sách. |
| Giới hạn dữ liệu | Không lưu thời điểm bắt đầu xử lý. | Điều chỉnh yêu cầu ghi nhận hoặc cách đo được chấp thuận; công bố giới hạn. |
| Sở thích cá nhân | Muốn đổi cách sắp xếp màu hoặc nhãn mà chưa có lý do nghiệp vụ. | Hỏi mục đích, xem ảnh hưởng và kiểm chứng nếu cần. |

Không xử lý mọi bình luận bằng cách chèn thêm câu vào đặc tả. Có phản hồi cần quyết định phạm vi, cần thử nghiệm hoặc cần cập nhật kế hoạch, thay vì sửa nội dung ngay.

### 7.1. Sổ theo dõi phản hồi tối thiểu

```text
Mã phản hồi:
Nguồn, ngày và phiên bản được nhận xét:
Nội dung cùng ví dụ:
Loại phản hồi:
Tác động và phần việc liên quan:
Người xử lý, người quyết định:
Hạn cần kết quả:
Quyết định hoặc hành động:
Bằng chứng đã xử lý và phiên bản mới:
Trạng thái:
```

Các trạng thái có thể dùng theo quy ước của nhóm: mới nhận, cần làm rõ, đang xử lý, chờ quyết định, đã xử lý chờ kiểm tra, đã đóng. Nếu từ chối hoặc hoãn một đề nghị, phải ghi lý do và người quyết định; không để phản hồi biến mất khỏi danh sách.

## 8. Cập nhật kế hoạch khi nào và cập nhật phần nào?

Không phải mọi sửa câu chữ đều cần trình lại toàn bộ kế hoạch. Cần xem tác động của thông tin mới.

| Phát hiện | Phần kế hoạch có thể cần cập nhật |
|---|---|
| Quy tắc chưa rõ nhưng sắp được dùng để phát triển | Thêm khảo sát hoặc quyết định; điều chỉnh điều kiện bắt đầu phần phụ thuộc. |
| Người xác nhận vắng mặt | Đổi lịch, xác minh người thay thế có đủ quyền hoặc chuyển cấp theo cơ chế. |
| Thiếu dữ liệu đo | Thêm kiểm tra dữ liệu, yêu cầu ghi sự kiện hoặc xác nhận cách đo thay thế. |
| Dùng thử cho thấy người gửi hiểu sai | Thêm vòng chỉnh và thử lại; đánh giá tác động đến yêu cầu và thời gian. |
| Có hệ thống hoặc đối tác mới | Bổ sung bên liên quan, hợp đồng dữ liệu và kiểm thử phối hợp. |
| Quy tắc được đề nghị đổi | Thêm phân tích tác động và điểm quyết định trước khi sửa phần có hiệu lực. |

Một bản cập nhật cần trả lời: **điều gì thay đổi, vì sao, ảnh hưởng đến ai, ai quyết định và bước tiếp theo là gì**. Cần giữ lịch sử đủ để giải thích các mốc đã thay đổi, nhưng không cần lưu nhiều bản sao khó tìm đâu là bản hiện hành.

### 8.1. Ví dụ thông báo cập nhật

```text
Thay đổi: Chuyển mốc chốt yêu cầu báo cáo sang sau kiểm tra dữ liệu
Lý do: Chưa có bằng chứng về sự kiện bắt đầu xử lý duyệt
Tác động: Phần giao diện độc lập tiếp tục; phần công thức và dữ liệu chờ xác nhận
Việc mới: Kỹ thuật cùng dữ liệu kiểm tra nguồn, BA làm rõ định nghĩa với chủ chỉ số
Quyết định cần có: Bổ sung sự kiện hoặc chấp thuận chỉ số thay thế có nghĩa phù hợp
Người nhận: Chủ quy trình, kỹ thuật, dữ liệu, kiểm thử và người điều phối kế hoạch
```

Thông báo này không tự tạo quyền chấp thuận thay đổi tiến độ; nếu tác động vượt phạm vi được giao, cần trình người có quyền theo cơ chế dự án.

## 9. Tình huống xuyên suốt: nhịp phản hồi cho phiếu chi

### 9.1. Quy tắc bắt buộc

Dùng dữ liệu giả lập với thứ tự sau:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

### 9.2. Lịch giả định để lập kế hoạch

Chỉ cho tình huống học tập này, giả sử có một đợt phân tích gồm mười ngày làm việc, ký hiệu D1 đến D10. Chủ quy trình tham gia được D3 và D8; nhóm dữ liệu tham gia D5; đại diện người gửi có thể thử nguyên mẫu D6. Đây là lịch khả dụng giả lập, không phải cam kết mọi phần việc chắc chắn hoàn thành trong mười ngày.

| Thời điểm | Việc và câu hỏi | Đầu ra dùng cho bước tiếp theo |
|---|---|---|
| D1–D2 | Quan sát hiện trạng, tập hợp mẫu và câu hỏi. | Gói rà soát gửi trước D3; các giả định được ghi rõ. |
| D3 | Xác nhận thứ tự quy tắc, tiêu chí chứng từ và quyền xác nhận. | Quyết định hoặc danh sách phần còn mở; điều kiện cho mô hình. |
| D4 | Cập nhật luồng, bảng quyết định và ca biên. | Phiên bản sẵn để kỹ thuật, kiểm thử xem xét. |
| D5 | Kiểm tra dữ liệu về hàng chờ, bắt đầu xử lý và cấp thực tế. | Bằng chứng dữ liệu có/thiếu và việc cần bổ sung. |
| D6 | Thử nguyên mẫu trả lại bổ sung với người gửi. | Quan sát cách hiểu và thay đổi cần kiểm chứng. |
| D7 | Xử lý phản hồi, phân tích tác động và cập nhật kế hoạch. | Gói quyết định cho D8; phần độc lập và phần bị chặn tách rõ. |
| D8 | Chủ quy trình xem phần đã sửa và quyết định các câu hỏi thuộc thẩm quyền. | Nội dung được chấp thuận theo phạm vi; điều kiện chưa giải quyết. |
| D9–D10 | Hoàn tất xử lý, kiểm tra liên kết và bàn giao phần đủ điều kiện. | Nội dung hiện hành, quyết định, giới hạn và việc tiếp theo. |

Lịch còn phải phản ánh thời gian chuẩn bị và xử lý sau mỗi phiên. Nếu D3 chưa chốt được tiêu chí chứng từ, kế hoạch D4 không thể coi bước tự kiểm tra chứng từ đã sẵn sàng. BA cần điều chỉnh đúng phần phụ thuộc, trong khi vẫn có thể làm rõ ca số tiền và ngưỡng đã biết.

### 9.3. Phản hồi không được tự thay quy tắc

Nếu D6 người dùng đề nghị phiếu 25 triệu đồng thiếu chứng từ được chuyển giám đốc trước, đó là đề nghị thay hành vi nghiệp vụ. BA ghi nhận mục đích và tác động, trình đúng người. Chưa có quyết định mới thì phiếu vẫn trả lại bổ sung và chưa chọn cấp. Kết quả thử nguyên mẫu không tự tạo hiệu lực thay chính sách.

## 10. Rà soát dữ liệu đo trước khi đánh giá giá trị

Có thể đề xuất định nghĩa để chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Phiên rà soát cần xác định giờ làm việc hay giờ liên tục, lượt gửi lại, nguồn sự kiện và cách báo cáo phiếu còn chờ. Phiếu thiếu điều kiện vẫn bị định tuyến phải được theo dõi riêng như vi phạm tiếp nhận. Bản ghi thiếu cấp thực tế không được âm thầm loại bỏ rồi coi phần còn lại đại diện cho mọi phiếu.

Nếu D5 phát hiện chỉ có thời điểm gửi lần đầu và quyết định cuối, nhóm chưa tính được thời gian chờ theo công thức trên. Có thể cần bổ sung sự kiện hoặc thống nhất một chỉ số khác với tên gọi phù hợp. Cần đưa quyết định này vào D8 hoặc mốc sớm hơn nếu nó đang chặn công việc.

Sau triển khai, nhịp phản hồi tiếp tục bằng quan sát vận hành, đối soát và đánh giá kết quả. Chức năng được nghiệm thu là một loại bằng chứng; dữ liệu người dùng thực sự sử dụng và kết quả trước–sau là loại bằng chứng khác.

## 11. Áp dụng nhịp phản hồi cho các bài thực hành khác

Mỗi tình huống cần mốc xem xét phù hợp, không cần sao chép cùng một lịch họp:

| Tình huống | Mốc phản hồi có giá trị |
|---|---|
| Hai phương án CRM trong Fit–Gap | Xác nhận nhu cầu trước so sánh; kiểm chứng phần đáp ứng và phần thiếu bằng cùng tình huống; rà soát đánh đổi trước đề xuất. |
| Ba hồ sơ lựa chọn nhà cung cấp độc lập với Fit–Gap | Xác nhận bằng chứng điều kiện bắt buộc trước chấm điểm; loại bên chưa chứng minh đủ điều kiện, sau đó mới đánh giá nhóm đủ điều kiện. |
| Hoàn tiền 900.000 đồng với hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng | Rà soát cách nhận diện yêu cầu trước triển khai; kiểm tra bản trùng không tạo lần hoàn mới; đối soát sau xử lý. Nếu hai lần hợp lệ hoàn tất, tổng hoàn 500.000 đồng, còn 400.000 đồng. |
| API giao hàng có sự kiện sai thứ tự, trùng hoặc thất lạc | Xác nhận quy tắc và trách nhiệm bằng bộ ví dụ bất thường; đối soát theo mã vận đơn, mã sự kiện và nguồn kỳ vọng; mở vòng xử lý khi vượt điều kiện chờ đã thống nhất. |

Bảng chỉ chỉ ra mục đích các mốc, không gộp dữ liệu của các bài độc lập. Với API, chưa nhìn thấy một sự kiện tại thời điểm kiểm tra chưa đủ để kết luận thất lạc nếu chưa biết sự kiện kỳ vọng và thời hạn chờ.

## 12. Bài thực hành: xử lý một vòng phản hồi chưa khép

### 12.1. Đề bài

Dùng lịch giả định D1–D10 và quy tắc phiếu chi ở mục 9. Sau các phiên làm việc, nhóm có thông tin:

- D3 chủ quy trình xác nhận thứ tự kiểm tra và ngưỡng, nhưng tiêu chí chứng từ còn một câu hỏi phải hỏi bộ phận kiểm soát.
- D5 nhóm dữ liệu xác nhận có thời điểm vào hàng chờ và cấp thực tế; chưa lưu thời điểm bắt đầu xử lý.
- D6 hai người gửi hiểu thông báo trả lại theo hai cách khác nhau.
- Một lập trình viên đề nghị vẫn chốt toàn bộ yêu cầu để giữ mốc, rồi “sửa sau nếu cần”.
- Chủ quy trình vẫn chỉ có lịch D8 theo giả định; chưa có căn cứ về người thay thế được ủy quyền.

Bốn phiếu dùng kiểm tra logic:

| Mã | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| F01 | -100 | Đủ |
| F02 | 25.000.000 | Thiếu |
| F03 | 19.999.999 | Đủ |
| F04 | 20.000.000 | Đủ |

Yêu cầu:

1. Phân loại từng thông tin phản hồi: điều đã xác nhận, câu hỏi mở, giới hạn dữ liệu hoặc vấn đề cách dùng.
2. Viết ba mục theo dõi với đầu mối, người quyết định, hạn cần và bằng chứng đóng.
3. Cập nhật kế hoạch D7–D10: phần nào tiếp tục, phần nào chờ và quyết định nào cần D8?
4. Soạn gói câu hỏi ngắn gửi chủ quy trình trước D8.
5. Xác định kết quả bốn phiếu và nêu vì sao chưa đủ dữ liệu tính thời gian chờ duyệt.

### 12.2. Tự đối chiếu

Thứ tự kiểm tra và ngưỡng là phần đã xác nhận. Tiêu chí chứng từ là câu hỏi mở cần kiểm soát cung cấp thông tin và chủ quy trình xác nhận theo quyền. Thiếu sự kiện bắt đầu xử lý là giới hạn dữ liệu đã được phát hiện. Hai cách hiểu thông báo là vấn đề cần phân tích và thử lại. Đề nghị chốt để giữ mốc chưa phải căn cứ cho phép coi mọi phần đã đủ điều kiện.

| Mục theo dõi | Hành động và đầu mối | Quyết định, hạn và bằng chứng đóng |
|---|---|---|
| FB01 – Tiêu chí chứng từ | BA tập hợp ví dụ và làm việc với kiểm soát. | Trình chủ quy trình D8 nếu đủ đầu vào; đóng khi tiêu chí được xác nhận và mô hình cập nhật nhất quán. |
| FB02 – Thiếu dấu thời gian | Dữ liệu và kỹ thuật đánh giá bổ sung sự kiện; BA làm rõ ý nghĩa đo. | Chủ chỉ số quyết định cách đo phù hợp; việc bổ sung dữ liệu chỉ đóng khi có bằng chứng ghi nhận và kiểm tra. |
| FB03 – Thông báo khó hiểu | BA phối hợp thiết kế và nghiệp vụ sửa nội dung, chuẩn bị nhiệm vụ thử lại. | Đóng khi người dùng thực hiện đúng nhiệm vụ theo tiêu chí đã thống nhất; nếu chưa thể thử trước D8 thì ghi rõ lịch tiếp theo. |

D7 có thể hoàn thiện ca số tiền và ngưỡng, xử lý mô hình phần đã xác nhận và chuẩn bị gói quyết định. Không tự coi phần tự kiểm tra chứng từ đã sẵn sàng nếu tiêu chí còn ảnh hưởng hành vi. Không chốt cách tính thời gian chờ theo dữ liệu chưa có.

D8 nên trình: câu trả lời về tiêu chí chứng từ cùng ví dụ; phương án ghi nhận hoặc cách đo thay thế với giới hạn; và kết quả phân tích thông báo. Chủ quy trình xác nhận phần thuộc quyền. Nếu một phần còn thiếu bằng chứng hoặc vượt quyền, cần ghi quyết định hoãn hoặc chuyển cấp cùng kế hoạch tiếp theo. D9–D10 cập nhật phần đã quyết định, kiểm tra liên kết và bàn giao đúng phạm vi đủ điều kiện.

Gói câu hỏi có thể viết: “Xin xác nhận tiêu chí chứng từ theo các hồ sơ mẫu và chỉ rõ người có quyền đánh dấu đủ. Với thời gian chờ, hệ thống hiện thiếu sự kiện bắt đầu xử lý; vui lòng xem hai lựa chọn bổ sung sự kiện hoặc dùng chỉ số thay thế có nghĩa khác. Phần thứ tự điều kiện và ngưỡng đã xác nhận không thay đổi. Phản hồi nguyên mẫu đang được xử lý; nội dung nào chưa được thử lại sẽ được ghi là còn mở.”

| Phiếu | Kết quả đúng |
|---|---|
| F01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| F02 | Trả lại bổ sung chứng từ; chưa chọn cấp duyệt. |
| F03 | Chuyển trưởng bộ phận. |
| F04 | Chuyển giám đốc. |

Chưa có thời điểm bắt đầu xử lý nên chưa tính được thời gian chờ theo định nghĩa mục 10. Kết quả đúng của bảng quyết định cũng chưa cho phép tính tỷ lệ sai cấp thực tế nếu chưa có đủ dữ liệu về các lần định tuyến thật.

## 13. Kiểm tra chất lượng nhịp phản hồi

Có thể tự kiểm tra bằng những câu hỏi sau:

- Mỗi phiên có một câu hỏi hoặc quyết định rõ không?
- Nội dung được gửi đủ sớm và đúng phiên bản không?
- Người trực tiếp làm việc và người có quyền xác nhận có tham gia đúng phần không?
- Phản hồi đã có kết quả xử lý, hay chỉ mới được ghi nhận?
- Phát hiện mới có được phản ánh vào kế hoạch và những liên kết bị ảnh hưởng không?
- Những phần chưa đủ căn cứ có được thể hiện rõ khi bàn giao không?

Trong hồ sơ năng lực BA, có thể lưu ma trận phản hồi, một ví dụ gói rà soát, sổ xử lý ý kiến và bản cập nhật kế hoạch. Những sản phẩm này cần thể hiện bạn đã dùng phản hồi để giải quyết bất định và giúp công việc tiếp tục có căn cứ như thế nào.