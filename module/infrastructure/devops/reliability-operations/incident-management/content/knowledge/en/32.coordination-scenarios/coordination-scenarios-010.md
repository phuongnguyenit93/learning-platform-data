# Yêu cầu ước tính thời gian phục hồi khi chưa đủ bằng chứng

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Tình huống phối hợp

Trong incident, người dùng, bộ phận hỗ trợ, lãnh đạo hoặc đối tác thường hỏi: “Khi nào dịch vụ hoạt động bình thường trở lại?”. Đây là câu hỏi hợp lý vì họ cần quyết định có tiếp tục giao dịch, chuyển sang quy trình dự phòng, thông báo cho khách hàng hay điều chỉnh hoạt động kinh doanh. Tuy nhiên, ở giai đoạn đầu, đội ứng phó có thể mới xác nhận được triệu chứng và phạm vi ban đầu; nguyên nhân, phương án giảm thiểu hoặc thời gian xử lý dependency vẫn chưa rõ.

Đưa ra một thời điểm chính xác khi chưa có bằng chứng có thể tạo cam kết sai, khiến người nhận trì hoãn phương án dự phòng hoặc mất niềm tin khi mốc đó bị lỡ. Từ chối trả lời hoàn toàn cũng không giúp người nhận lập kế hoạch. Cách phối hợp tốt là **nói rõ điều đã biết, điều chưa biết, mức độ tin cậy của ước tính, các điều kiện có thể làm thay đổi thời gian và mốc cập nhật tiếp theo**. Khi chưa thể ước tính thời gian phục hồi, đội vẫn có thể cam kết một checkpoint thông tin hoặc một quyết định tiếp theo.

Bài học này thuộc năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt thời gian phục hồi ước tính, thời điểm cập nhật tiếp theo và cam kết dịch vụ.
2. Nhận biết khi nào bằng chứng chưa đủ để đưa ra ETA có trách nhiệm.
3. Thu thập dữ liệu về phạm vi ảnh hưởng, công việc còn lại, dependency, phương án mitigation và điều kiện recovery.
4. Đưa ra khoảng thời gian có điều kiện cùng mức độ tin cậy khi dữ liệu hỗ trợ.
5. Nói rõ vì sao chưa thể đưa ra ETA mà vẫn giúp người nhận lập kế hoạch.
6. Điều phối yêu cầu ETA từ nhiều audience mà không tạo ra các mốc mâu thuẫn.
7. Cập nhật hoặc rút lại ước tính khi giả định thay đổi.
8. Ghi lại nguồn, giả định, người xác nhận, thời điểm và lịch sử thay đổi của estimate.
9. Dùng kịch bản thực hành và rubric để đánh giá chất lượng phối hợp.

## 2. Phân biệt các loại thời gian

Nhiều cuộc trao đổi trở nên rối vì người nói dùng từ “ETA” cho các mốc khác nhau. Cần thống nhất ý nghĩa trước khi trả lời.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Time to next update** | Thời điểm đội sẽ cung cấp thông tin tiếp theo | Cập nhật tiếp lúc 10:45 UTC |
| **Next decision checkpoint** | Thời điểm hoặc điều kiện để xem xét quyết định tiếp theo | Sau khi payment owner đối chiếu transaction state |
| **Estimated time to mitigation** | Khoảng thời gian dự kiến để áp dụng biện pháp giảm tác động | Dự kiến 20–40 phút nếu change được phê duyệt |
| **Estimated time to recovery** | Khoảng thời gian dự kiến để dịch vụ đạt tiêu chí phục hồi | Chưa thể ước tính khi chưa xác định được failure mode |
| **Service restoration target** | Mục tiêu nội bộ hoặc mục tiêu theo kế hoạch/thoả thuận | Mục tiêu khôi phục theo kế hoạch liên tục kinh doanh |
| **SLA/SLO commitment** | Cam kết hoặc mục tiêu được định nghĩa trong hợp đồng/chính sách | Mức availability theo thỏa thuận hiện hành |

Một mốc cập nhật lúc 10:45 không có nghĩa dịch vụ sẽ phục hồi lúc 10:45. Một estimate mitigation cũng không đồng nghĩa estimate recovery. Người soạn phải ghi rõ đang nói về mốc nào.

### Cách diễn đạt rõ

- “Chúng tôi sẽ cập nhật tình hình tiếp theo lúc 10:45 UTC” là cam kết thông tin.
- “Nếu kiểm tra xác nhận phương án rollback an toàn, việc áp dụng mitigation dự kiến mất khoảng 20–40 phút” là estimate có điều kiện cho mitigation.
- “Hiện chưa đủ dữ liệu để ước tính thời điểm phục hồi hoàn toàn” là trạng thái estimate.
- “Mục tiêu phục hồi nội bộ hiện là...” chỉ được dùng khi có mục tiêu đã được phê duyệt và không trình bày nó như dự báo chắc chắn.

## 3. Vì sao estimate sớm thường thiếu tin cậy?

Ở giai đoạn đầu incident, đội có thể chưa biết:

- Triệu chứng xuất hiện ở một service, một region hay nhiều thành phần.
- Lỗi bắt đầu từ deploy, dependency, capacity, dữ liệu hay một thay đổi khác.
- Mitigation nào có thể áp dụng an toàn.
- Cần approval, vendor response hoặc thao tác có cửa sổ thay đổi hay không.
- Mitigation có tạo tác dụng phụ hoặc yêu cầu rollback không.
- Backlog, transaction hoặc dữ liệu tồn đọng cần bao lâu để xử lý.
- Tiêu chí nào phải đạt trước khi tuyên bố recovery.

Một estimate chỉ dựa trên trực giác hoặc một incident cũ có thể bỏ qua khác biệt về kiến trúc, tải, dependency và điều kiện hiện tại. Nếu không nêu giả định, người nhận có thể hiểu estimate như lời hứa.

### Dấu hiệu chưa đủ bằng chứng

- Chưa xác định được failure mode hoặc phạm vi ảnh hưởng.
- Chưa biết phương án mitigation có thể thực hiện hay không.
- Chưa có owner xác nhận công việc còn lại.
- Thời gian phụ thuộc bên ngoài chưa có phản hồi.
- Telemetry stale, thiếu hoặc không đại diện.
- Chưa rõ trạng thái dữ liệu/giao dịch.
- Chưa biết điều kiện recovery và thời gian monitoring cần thiết.
- Các estimate từ các nhóm khác nhau mâu thuẫn mà chưa được đối chiếu.

Khi có một hoặc nhiều dấu hiệu trên, không nên đưa ra một thời điểm phục hồi chính xác. Hãy chuyển sang mô tả trạng thái, unknown, việc đang xác minh và checkpoint tiếp theo.

## 4. Nguyên tắc trả lời yêu cầu ETA

### 4.1. Trả lời trực tiếp câu hỏi

Không né tránh bằng những câu chung chung như “đội đang cố gắng hết sức”. Nói rõ hiện có thể hoặc chưa thể đưa ra estimate, và giải thích ngắn gọn dựa trên bằng chứng.

### 4.2. Tách facts, estimate và assumptions

- **Fact:** đã xác nhận bằng dữ liệu hoặc người có trách nhiệm.
- **Estimate:** khoảng thời gian dự kiến dựa trên công việc và dữ liệu hiện có.
- **Assumption:** điều kiện cần đúng để estimate có giá trị.
- **Unknown:** yếu tố chưa được xác minh.
- **Commitment:** việc tổ chức thực sự cam kết thực hiện, như mốc cập nhật tiếp theo.

Không trình bày assumption như fact. Không chuyển một mục tiêu nội bộ thành ETA cho khách hàng nếu chưa được duyệt.

### 4.3. Dùng khoảng thời gian khi có cơ sở

Nếu có thể ước tính nhưng còn biến động, dùng một khoảng thời gian thay vì một phút chính xác. Ghi điều kiện và mức độ tin cậy. Khoảng thời gian phải được xây dựng từ công việc còn lại và dữ liệu phù hợp, không phải một con số tùy ý để làm người nhận yên tâm.

### 4.4. Không có estimate cũng phải có bước tiếp theo

Nếu chưa thể đưa ra ETA, nói rõ dữ liệu nào đang được thu thập, ai chịu trách nhiệm và khi nào đánh giá lại. Một checkpoint thông tin cụ thể giúp người nhận lập kế hoạch tốt hơn lời hứa không có căn cứ.

### 4.5. Cập nhật sớm khi estimate mất hiệu lực

Nếu một giả định quan trọng sai, dependency không phản hồi hoặc mitigation thất bại, phải đánh dấu estimate cũ không còn hiệu lực và thông báo lại. Không chờ tới thời điểm đã hứa rồi mới giải thích rằng estimate đã thay đổi từ trước.

## 5. Quy trình đánh giá trước khi đưa ra estimate

Trước khi trả lời, IC và các owner cần thống nhất một bản tóm tắt ngắn.

### Bước 1 — Xác nhận trạng thái incident

- Incident đã được xác nhận hay mới là tín hiệu đang kiểm tra?
- Severity và phạm vi ảnh hưởng hiện tại là gì?
- Service/region/tenant nào đã được kiểm tra?
- Có thay đổi đáng kể nào kể từ lần cập nhật trước?

### Bước 2 — Xác định mốc cần ước tính

Người hỏi muốn biết:

- Khi nào có thông tin tiếp theo?
- Khi nào mitigation có thể được áp dụng?
- Khi nào chức năng chính có thể hoạt động lại?
- Khi nào backlog hoặc giao dịch tồn đọng được xử lý?
- Khi nào incident có thể đóng?

Không trả lời một mốc khác với điều người hỏi cần mà không giải thích.

### Bước 3 — Chia công việc còn lại thành các phần

Ví dụ:

1. Xác minh nguyên nhân hoặc failure mode.
2. Chọn và review phương án mitigation.
3. Xin approval hoặc phối hợp dependency.
4. Thực hiện thay đổi.
5. Kiểm tra tác động và rollback condition.
6. Theo dõi ổn định.
7. Xác minh dữ liệu, backlog hoặc giao dịch.
8. Đạt tiêu chí recovery và đóng incident.

Mỗi phần cần owner và trạng thái. Nếu chưa biết số bước còn lại hoặc dependency chính, độ tin cậy của estimate thấp.

### Bước 4 — Thu thập cơ sở thời gian

Có thể dùng:

- Thời gian thực tế từ các lần thực hiện cùng thao tác trong điều kiện tương tự.
- Estimate của owner thực hiện công việc.
- Thời gian approval hoặc phản hồi dependency đã biết.
- Thời gian rollout, validation và monitoring theo runbook.
- Số lượng backlog và throughput đo được.
- Thời gian xử lý dữ liệu hoặc reconciliation đã được xác minh.

Không lấy thời gian của một incident khác làm cơ sở duy nhất nếu điều kiện khác nhau.

### Bước 5 — Ghi giả định và yếu tố có thể làm trễ

Ví dụ:

- Approval được cấp trong checkpoint tiếp theo.
- Region đích còn đủ capacity.
- Provider trả lời trong thời gian đã thống nhất.
- Backlog tiếp tục giảm ở throughput hiện tại.
- Không phát hiện data inconsistency mới.

Nếu assumption chưa được xác nhận, phải nêu rõ.

### Bước 6 — Chọn loại phản hồi phù hợp

- Chưa đủ dữ liệu: chưa đưa ETA recovery, đưa checkpoint tiếp theo.
- Có dữ liệu nhưng còn biến động: đưa khoảng estimate, độ tin cậy và điều kiện.
- Có estimate kỹ thuật nhưng chưa phê duyệt: ghi là dự kiến kỹ thuật, chưa phải cam kết.
- Có recovery criteria đạt: thông báo recovery đã xác nhận, không tiếp tục gọi là estimate.

## 6. Mức độ tin cậy của estimate

Có thể dùng nhãn định tính để giúp người nhận hiểu mức chắc chắn. Tổ chức cần thống nhất định nghĩa; không coi nhãn là xác suất thống kê nếu không có mô hình dữ liệu hỗ trợ.

| Mức | Khi dùng | Cách diễn đạt |
|---|---|---|
| **Chưa thể ước tính** | Chưa biết failure mode, phương án hoặc dependency chính | Chưa đủ bằng chứng để đưa ra thời gian phục hồi |
| **Thấp** | Có hướng xử lý nhưng nhiều giả định chưa xác minh | Khoảng thời gian sơ bộ, có thể thay đổi đáng kể |
| **Trung bình** | Phạm vi và công việc chính đã rõ, còn một số dependency | Khoảng thời gian dự kiến với điều kiện cụ thể |
| **Cao** | Công việc còn lại đã được kiểm chứng, owner và dependency xác nhận | Estimate tương đối ổn định, vẫn cập nhật nếu điều kiện thay đổi |

### Tránh phần trăm giả chính xác

Không nói “90% sẽ phục hồi trong 30 phút” nếu không có dữ liệu lịch sử và mô hình hiệu chỉnh cho dự báo đó. Nhãn “độ tin cậy cao” cũng cần căn cứ, ví dụ thao tác đã được diễn tập, thời gian xử lý đã đo và không còn dependency chưa xác nhận.

Nếu tổ chức không có chuẩn confidence, mô tả bằng lời: “ước tính sơ bộ”, “còn phụ thuộc approval” hoặc “đã xác nhận các bước còn lại”.

## 7. Đưa ra khoảng thời gian có điều kiện

Khi có cơ sở, estimate nên có cấu trúc:

1. Mốc đang ước tính: mitigation hay recovery.
2. Khoảng thời gian.
3. Thời điểm bắt đầu tính.
4. Cơ sở dữ liệu hoặc công việc.
5. Giả định.
6. Mức độ tin cậy.
7. Điều kiện khiến estimate thay đổi.
8. Thời điểm đánh giá lại.

### Ví dụ estimate có điều kiện

“Sau khi change được phê duyệt, việc áp dụng mitigation dự kiến mất khoảng 20–40 phút. Estimate này dựa trên thời gian rollout và validation đã đo trong môi trường tương tự. Nó giả định region đích còn đủ capacity và không phát sinh lỗi mới. Đội sẽ xác nhận lại sau bước pre-check lúc 11:00 UTC. Đây là estimate cho mitigation, chưa phải thời điểm recovery hoàn toàn.”

### Không tạo khoảng giả tạo

Một khoảng quá rộng như “từ 10 phút đến vài ngày” thường không giúp quyết định. Nếu chưa thể thu hẹp khoảng, nói rõ điều gì đang ngăn estimate và khi nào có thêm dữ liệu. Đừng chọn khoảng hẹp chỉ để đáp ứng áp lực từ người hỏi.

## 8. Khi chưa thể đưa ra ETA: cách trả lời hữu ích

Một câu trả lời tốt có bốn phần:

- Xác nhận đã hiểu nhu cầu của người hỏi.
- Nói rõ hiện chưa có cơ sở đáng tin để ước tính thời gian phục hồi.
- Nêu điều đang được xác minh và vì sao nó quyết định thời gian.
- Cam kết mốc cập nhật tiếp theo hoặc checkpoint quyết định.

### Mẫu ngắn

“Hiện chúng tôi chưa có đủ bằng chứng để đưa ra thời gian phục hồi đáng tin cậy. Đội đang xác định phạm vi ảnh hưởng và xác minh phương án xử lý an toàn. Chúng tôi sẽ cập nhật lại lúc 11:00 UTC, kể cả khi chưa có ETA mới.”

### Mẫu có thêm bối cảnh

“Chúng tôi đã xác nhận checkout đang bị timeout tại region A. Nguyên nhân và trạng thái một số giao dịch vẫn đang được kiểm tra, nên hiện chưa thể đưa ra ETA recovery có cơ sở. Payment owner đang đối chiếu transaction state và Technical Lead đang đánh giá phương án mitigation. Chúng tôi sẽ đánh giá lại sau checkpoint 11:00 UTC và cập nhật tình hình tiếp theo lúc 11:15 UTC.”

### Điều cần tránh

- “Sắp xong rồi” khi chưa biết công việc còn lại.
- “Chắc khoảng 15 phút” chỉ vì người hỏi cần một con số.
- “Không có ETA” rồi kết thúc mà không có next update.
- “Đang xử lý” nhưng không nói điều gì đang được xác minh.
- Hứa cập nhật lúc một thời điểm nhưng không có owner chịu trách nhiệm.

## 9. Phân biệt ETA kỹ thuật, mitigation và recovery

Một incident có thể có nhiều mốc thời gian khác nhau. Nên theo dõi riêng để tránh đánh đồng.

| Mốc | Điều kiện hoàn tất | Người thường xác nhận |
|---|---|---|
| **Diagnosis checkpoint** | Đủ bằng chứng để chọn hoặc loại một giả thuyết | Technical Lead / SME |
| **Mitigation start** | Approval và preconditions đã đạt, action bắt đầu | Action owner / IC |
| **Mitigation applied** | Thay đổi đã được thực hiện và trạng thái được xác nhận | Technical owner |
| **Service recovery** | SLI, synthetic và phạm vi cần thiết đạt tiêu chí | Service owner / IC |
| **Backlog/data recovery** | Queue, transaction hoặc dữ liệu tồn đọng được xử lý/đối soát | Data/business owner |
| **Incident closure** | Điều kiện đóng theo policy đạt, follow-up được giao | IC |

Ví dụ, API có thể phục hồi trước khi backlog được xử lý hết. Thông báo cần nói rõ chức năng đã hoạt động trở lại nhưng một số giao dịch đang được đối soát, nếu điều đó đã được xác nhận.

## 10. Điều phối khi nhiều bên yêu cầu ETA

Trong incident nghiêm trọng, các nhóm có nhu cầu khác nhau:

- Leadership cần biết ảnh hưởng tới hoạt động kinh doanh và quyết định cần đưa ra.
- Support cần câu trả lời để xử lý ticket.
- Khách hàng cần biết có thể tiếp tục sử dụng dịch vụ hay cần workaround.
- Engineering cần thời gian để điều tra và kiểm chứng.
- Đối tác cần mốc phối hợp hoặc thông tin về dependency.

Communications Lead nên duy trì một nguồn thông tin chuẩn được IC xác nhận. Không để mỗi nhóm tự đưa ra một ETA riêng.

### Ma trận phối hợp

| Audience | Điều họ cần | Cách phản hồi |
|---|---|---|
| IC / incident team | Estimate kỹ thuật, giả định, blocker và next decision | Chi tiết, có owner và evidence |
| Leadership | Impact, mức độ tin cậy, lựa chọn và quyết định cần hỗ trợ | Tóm tắt rủi ro, range nếu có căn cứ |
| Support | Nội dung đã duyệt và hướng dẫn người dùng | Câu trả lời chuẩn, next update |
| Customer/user | Ảnh hưởng, workaround an toàn, thời điểm thông tin tiếp | Ngôn ngữ rõ, tránh chi tiết nội bộ |
| Vendor/partner | Dữ liệu cần phản hồi, dependency và mốc phối hợp | Câu hỏi cụ thể, deadline phản hồi nếu được thống nhất |

### Một nguồn estimate chuẩn

Incident log nên ghi:

- Estimate hiện tại và loại mốc.
- Mức độ tin cậy.
- Assumptions.
- Người cung cấp estimate.
- Người xác nhận hoặc phê duyệt.
- Thời điểm tạo và cập nhật.
- Điều kiện khiến estimate hết hiệu lực.
- Next update time.

Thông báo cho các audience có thể khác cách diễn đạt, nhưng không được khác facts hoặc đưa ra mốc mâu thuẫn.

## 11. Khi lãnh đạo yêu cầu một con số ngay lập tức

Áp lực cần một con số không làm tăng chất lượng dữ liệu. IC hoặc Communications Lead cần phản hồi ngắn gọn, trực tiếp và đưa ra lựa chọn có ích.

### Cách xử lý

1. Hỏi lãnh đạo cần mốc mitigation, recovery hay mốc ra quyết định.
2. Nêu dữ kiện hiện có và điều chưa biết.
3. Nếu có estimate sơ bộ, trình bày range, confidence và assumptions.
4. Nếu chưa có estimate, nói rõ lý do và thời điểm có thể đánh giá lại.
5. Nêu quyết định hoặc hỗ trợ cần từ lãnh đạo, ví dụ phê duyệt nguồn lực hoặc escalation.
6. Ghi lại estimate và nội dung đã trao đổi để các nhóm dùng cùng một nguồn.

### Mẫu phản hồi nội bộ

“Hiện chưa có cơ sở để cam kết thời gian phục hồi. Chúng tôi đã xác nhận ảnh hưởng tại region A, nhưng transaction state và phương án mitigation vẫn đang được kiểm tra. Technical Lead sẽ cung cấp đánh giá sau khi hoàn tất pre-check; checkpoint quyết định tiếp theo là 11:00 UTC. Nếu cần, chúng tôi đề nghị kích hoạt thêm payment/data owner để rút ngắn bước đối soát.”

Không dùng “lãnh đạo cần con số” làm lý do biến một giả định thành cam kết.

## 12. Khi khách hàng yêu cầu ETA hoặc có SLA

Cần phân biệt dự báo kỹ thuật với nghĩa vụ hợp đồng hoặc mục tiêu dịch vụ. Nếu có SLA, BCP hoặc chính sách thông báo đã được phê duyệt, người có trách nhiệm cần xác nhận cách diễn đạt.

- Không tự diễn giải SLA từ một dashboard hoặc mục tiêu SLO.
- Không hứa bồi thường, tín dụng dịch vụ hoặc kết quả pháp lý nếu không có thẩm quyền.
- Không biến mục tiêu phục hồi nội bộ thành cam kết với khách hàng.
- Nếu chưa có ETA, cung cấp trạng thái và mốc cập nhật tiếp theo.
- Nếu có workaround đã được kiểm thử và phê duyệt, mô tả rõ điều kiện sử dụng.
- Nếu người dùng có giao dịch chưa rõ, hướng dẫn họ qua kênh hỗ trợ được duyệt và tránh thao tác có thể gây trùng lặp.

### Mẫu phản hồi khách hàng

“Hiện chúng tôi chưa thể cung cấp thời gian phục hồi chính xác vì đội kỹ thuật vẫn đang xác minh nguyên nhân và trạng thái xử lý giao dịch. Chúng tôi đang ưu tiên khôi phục chức năng thanh toán an toàn và sẽ cập nhật lại lúc 11:15 UTC. Nếu giao dịch của bạn đang ở trạng thái chưa rõ, vui lòng liên hệ bộ phận hỗ trợ trước khi thử thanh toán lại.”

## 13. Cập nhật estimate khi có dữ kiện mới

Estimate là một đánh giá có thời điểm, không phải lời hứa bất biến. Khi evidence thay đổi, cần cập nhật rõ.

### Khi estimate được thu hẹp

- Nêu dữ kiện mới cho phép thu hẹp khoảng.
- Nêu phần công việc còn lại.
- Giữ nguyên điều kiện chưa được xác minh.
- Không nâng confidence chỉ vì thời gian đã trôi qua.

### Khi estimate bị kéo dài

- Thông báo sớm khi biết giả định đã sai.
- Nêu blocker hoặc dependency mới.
- Đánh giá lại impact và mitigation tạm thời.
- Đưa ra range mới nếu có căn cứ; nếu chưa, đưa checkpoint tiếp.
- Đánh dấu estimate cũ là superseded hoặc no longer valid trong incident log.

### Khi không còn cần ETA

Nếu recovery đã được xác nhận, chuyển thông điệp sang trạng thái resolved. Nếu một phần dịch vụ đã phục hồi nhưng backlog còn tồn đọng, nói rõ phần nào đã hoạt động và phần nào còn xử lý.

### Không âm thầm thay đổi estimate

Giữ lịch sử:

- Estimate cũ.
- Thời điểm và lý do thay đổi.
- Dữ kiện mới.
- Người cập nhật và người xác nhận.
- Estimate mới hoặc trạng thái chưa thể ước tính.
- Audience đã được thông báo.

## 14. Scenario planning khi chưa thể dự báo một thời điểm

Khi có nhiều đường đi khả dĩ, có thể mô tả các kịch bản thay vì chọn một ETA duy nhất.

| Kịch bản | Điều kiện | Hướng xử lý | Cách truyền thông |
|---|---|---|---|
| **Best supported path** | Mitigation hiện tại có tác dụng và dependency đáp ứng | Tiếp tục validation và monitoring | Nêu khoảng dự kiến có điều kiện |
| **Dependency delay** | Chờ provider hoặc nhóm khác xác nhận | Escalate, dùng mitigation tạm thời nếu an toàn | Nêu dependency và checkpoint |
| **Mitigation ineffective** | SLI không cải thiện hoặc tác dụng phụ xuất hiện | Dừng, quay lại điều tra hoặc chọn phương án khác | Rút estimate cũ và thông báo đang đánh giá lại |
| **Impact expands** | Phát hiện region/tenant khác bị ảnh hưởng | Nâng điều phối, bổ sung owner và capacity | Cập nhật phạm vi, không giữ estimate cũ |
| **Data recovery required** | Service hoạt động nhưng transaction/backlog chưa ổn định | Đối soát và xử lý theo quy trình dữ liệu | Tách service restoration khỏi completion of data recovery |

Không cần đưa mọi kịch bản nội bộ ra thông báo công khai. Chọn thông tin giúp audience lập kế hoạch và tránh suy đoán.

## 15. Tình huống thực hành xuyên suốt: checkout timeout

### Dữ kiện ban đầu

Lúc 10:02 UTC, alert checkout 5xx firing tại region A. Synthetic checkout thất bại ba lần. Trace mẫu có downstream timeout. Chưa xác định provider hay adapter là nguyên nhân. Một số giao dịch có trạng thái chưa rõ.

Lãnh đạo hỏi IC: “Bao giờ checkout phục hồi? Tôi cần một con số để cập nhật bộ phận kinh doanh.”

### Phản hồi không phù hợp

“Khoảng 15 phút nữa sẽ xong.”

Vấn đề:

- Chưa xác định nguyên nhân hoặc phương án.
- Không biết transaction reconciliation có cần thiết không.
- Không có owner xác nhận thời gian.
- Không nêu confidence hoặc assumption.
- Người nghe có thể hiểu đây là cam kết.

### Phản hồi phù hợp ở thời điểm đầu

“Hiện chúng tôi chưa có đủ bằng chứng để đưa ra ETA recovery đáng tin cậy. Đã xác nhận checkout bị ảnh hưởng tại region A; nguyên nhân và trạng thái một số giao dịch đang được kiểm tra. Payment owner sẽ đối chiếu transaction state, còn Technical Lead đang đánh giá phương án mitigation an toàn. Chúng tôi sẽ đưa ra đánh giá lại tại checkpoint 10:30 UTC và cập nhật thông tin tiếp theo lúc 10:45 UTC.”

Câu trả lời đáp ứng nhu cầu thông tin và nêu rõ khi nào có thể đánh giá lại.

### Dữ kiện mới tại 10:30 UTC

- Region B chưa ghi nhận dấu hiệu tương tự trong các kiểm tra hiện có.
- Payment owner xác nhận cần tiếp tục đối chiếu một nhóm giao dịch.
- Technical Lead xác định có thể áp dụng concurrency limit theo runbook, nhưng cần pre-check capacity.
- Pre-check dự kiến hoàn tất trong 10–15 phút; thời gian áp dụng và validation chưa được xác nhận.

Lúc này có thể đưa ra estimate cho bước pre-check, không phải recovery.

**Cập nhật nội bộ:**

“Pre-check capacity dự kiến mất 10–15 phút theo owner. Nếu capacity đạt và approval được cấp, mitigation có thể bắt đầu sau đó. Chưa có estimate recovery vì còn phụ thuộc kết quả mitigation và đối soát transaction. Checkpoint tiếp theo là 10:45 UTC.”

**Cập nhật người dùng:**

“Đội ngũ đang kiểm tra một biện pháp giảm ảnh hưởng đối với chức năng thanh toán tại khu vực A. Chúng tôi chưa thể xác nhận thời gian phục hồi, nhưng sẽ cập nhật tình hình tiếp theo lúc 10:45 UTC.”

### Dữ kiện mới tại 10:45 UTC

Pre-check đạt, approval được cấp và concurrency limit đã áp dụng. Error rate giảm nhưng chưa về baseline; backlog vẫn đang được kiểm tra.

Có thể nói mitigation đã được áp dụng và ghi nhận cải thiện. Không được gọi đây là recovery. Nếu chưa có đủ dữ liệu về throughput và backlog, chưa nên dự báo thời gian phục hồi hoàn toàn.

### Dữ kiện mới tại 11:15 UTC

Error rate và latency ổn định trong cửa sổ xác nhận; synthetic checkout thành công tại các region thuộc phạm vi; payment/data owner xác nhận nhóm giao dịch cần đối soát đã được xử lý theo quy trình. IC xác nhận recovery criteria đạt.

Lúc này không cần tiếp tục đưa ETA recovery. Thông báo trạng thái đã phục hồi, nêu phạm vi và phần follow-up còn lại nếu có.

## 16. Mẫu cập nhật nội bộ và người dùng

### Mẫu nội bộ khi chưa đủ bằng chứng

~~~text
[INCIDENT-ID] Yêu cầu ETA — chưa đủ cơ sở ước tính recovery

Trạng thái hiện tại:
- Incident state:
- Severity:
- Impact đã xác nhận:
- Phạm vi chưa xác minh:

Estimate:
- Recovery ETA: Chưa thể ước tính đáng tin cậy.
- Lý do: [failure mode / dependency / transaction state / phương án chưa xác minh]
- Mốc có thể đánh giá lại: [checkpoint]
- Cập nhật tiếp theo: [time + timezone]

Việc đang thực hiện:
- [Action] — Owner — trạng thái
- [Action] — Owner — trạng thái

Điều kiện ảnh hưởng estimate:
- [Assumption/dependency]
- [Stop condition hoặc rủi ro]

Người xác nhận:
- Technical Lead:
- IC:
- Communications Lead:
~~~

### Mẫu nội bộ khi có range có điều kiện

~~~text
[INCIDENT-ID] Estimate mitigation — sơ bộ

Mốc đang ước tính: Mitigation applied
Khoảng dự kiến: [range]
Bắt đầu tính từ: [time + timezone]
Cơ sở: [owner estimate / measured rollout / runbook]
Độ tin cậy: [low / medium / high]
Giả định:
- [Assumption 1]
- [Assumption 2]

Không bao gồm:
- Monitoring sau mitigation
- Data reconciliation hoặc backlog recovery nếu chưa nằm trong estimate

Điều kiện cập nhật lại:
- [Trigger]
Checkpoint tiếp theo: [time]
Estimate owner: [role]
~~~

### Mẫu người dùng khi chưa thể đưa ETA

~~~text
Cập nhật sự cố [dịch vụ/chức năng]

Chúng tôi đã xác nhận [ảnh hưởng đã xác nhận] và đang tiếp tục điều tra.

Hiện chưa đủ thông tin để đưa ra thời gian phục hồi đáng tin cậy. Đội ngũ đang [mô tả ngắn việc đang làm hoặc biện pháp đã áp dụng].

Chúng tôi sẽ cập nhật tiếp theo lúc [time + timezone], kể cả khi chưa có ETA mới.

Nếu bạn gặp [triệu chứng], vui lòng [hướng dẫn đã được phê duyệt].
~~~

### Mẫu người dùng khi có khoảng dự kiến

~~~text
Cập nhật sự cố [dịch vụ/chức năng]

Đội ngũ đã xác định phương án xử lý và đang triển khai. Nếu các bước kiểm tra hiện tại đạt yêu cầu, chúng tôi dự kiến hoàn tất biện pháp giảm ảnh hưởng trong khoảng [range].

Đây là thời gian dự kiến cho bước [mitigation/validation], chưa phải xác nhận dịch vụ đã phục hồi hoàn toàn. Chúng tôi sẽ cập nhật lại lúc [time + timezone] hoặc sớm hơn nếu có thay đổi quan trọng.
~~~

Không dùng mẫu có range nếu chưa có owner, cơ sở estimate và approval phù hợp.

## 17. Mẫu ghi nhận estimate và lịch sử thay đổi

~~~yaml
incident_id: INC-EXAMPLE-010
estimate_record:
  estimate_id: EST-001
  requested_by: "Business lead"
  requested_at: "2026-12-01T10:20:00Z"
  milestone: "service_recovery"
  status: "not_estimable"
  range:
    earliest: null
    latest: null
    unit: "minutes"
  confidence: "not_assessed"
  reason:
    - "Failure mode chưa xác nhận"
    - "Transaction state đang được đối chiếu"
  assumptions: []
  dependencies:
    - owner: "Payment owner"
      item: "Transaction reconciliation"
      status: "in_progress"
  next_assessment:
    at: "2026-12-01T10:45:00Z"
    owner: "Incident Commander"
  next_communication:
    at: "2026-12-01T10:45:00Z"
    owner: "Communications Lead"
  supplied_by: "Technical Lead"
  approved_by: "Incident Commander"
history:
  - at: "2026-12-01T10:20:00Z"
    status: "not_estimable"
    reason: "Insufficient evidence"
  - at: "2026-12-01T10:45:00Z"
    status: "reassess"
    reason: "Pre-check completed; mitigation estimate under review"
~~~

Các timestamp là dữ liệu giả lập. Trong hệ thống thực, dùng schema và timezone chuẩn. Không ghi null như một ETA bằng zero; trạng thái not_estimable phải được thể hiện riêng.

## 18. Những lỗi thường gặp khi xử lý yêu cầu ETA

| Lỗi | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Đưa con số để làm người hỏi yên tâm | Tạo cam kết sai và làm giảm niềm tin | Nêu rõ chưa đủ evidence và checkpoint |
| Nhầm mitigation với recovery | Người dùng tưởng dịch vụ đã hoạt động bình thường | Tách từng milestone |
| Nhầm next update với ETA | Người nhận hiểu sai cam kết | Ghi rõ loại mốc và timezone |
| Đưa range không có cơ sở | Tạo cảm giác chính xác giả | Nêu owner, dữ liệu, assumptions và confidence |
| Không nói lý do chưa thể ước tính | Người nhận nghĩ đội né tránh | Nêu unknown đang chặn estimate |
| Mỗi nhóm đưa ra một ETA | Thông tin mâu thuẫn | Duy trì một estimate record chuẩn |
| Giữ estimate cũ sau khi assumption sai | Người nhận tiếp tục lập kế hoạch sai | Rút estimate và cập nhật sớm |
| Hứa thời gian từ SLA/SLO không đúng | Sai nghĩa vụ hoặc gây hiểu nhầm | Để owner có thẩm quyền xác nhận |
| Không có owner cho checkpoint | Mốc cập nhật bị lỡ | Giao Communications Lead và estimate owner |
| Tiếp tục nói ETA sau khi đã resolved | Trạng thái truyền thông không rõ | Chuyển sang thông báo recovery và follow-up |

## 19. Bài tập tự kiểm tra

**Câu 1.** Incident vừa được phát hiện, chỉ có một alert và chưa xác nhận impact. Lãnh đạo hỏi ETA. Nên trả lời thế nào?

**Gợi ý:** Nêu chưa đủ bằng chứng để ước tính recovery, nói rõ đang xác minh impact và nguồn dữ liệu nào, giao owner và đưa checkpoint đánh giá lại. Không đưa một con số tùy ý.

**Câu 2.** Technical Lead ước tính rollback mất 15 phút nhưng chưa tính thời gian validation và monitoring. Có thể thông báo recovery ETA 15 phút không?

**Gợi ý:** Không. Đó chỉ là estimate cho thao tác rollback. Tách thời gian thực hiện, validation, monitoring và các bước dữ liệu còn lại.

**Câu 3.** Provider chưa phản hồi, nhưng các bước nội bộ đã hoàn tất. Có thể giữ estimate cũ không?

**Gợi ý:** Chỉ khi provider response không còn là assumption hoặc dependency cho milestone đó. Nếu nó ảnh hưởng recovery, đánh dấu estimate cũ không còn đủ cơ sở và cập nhật checkpoint.

**Câu 4.** Khách hàng yêu cầu một giờ cụ thể để quyết định chuyển sang quy trình dự phòng. Đội chưa có ETA. Cần cung cấp gì?

**Gợi ý:** Nói rõ chưa thể đưa ETA đáng tin cậy, cung cấp impact đã xác nhận, workaround đã được duyệt nếu có, mốc cập nhật tiếp theo và kênh hỗ trợ. Không tạo lời hứa chỉ để đáp ứng yêu cầu.

**Câu 5.** Mitigation đã áp dụng và error rate giảm. Có thể thông báo dịch vụ sẽ phục hồi trong 10 phút không?

**Gợi ý:** Chỉ khi có cơ sở đo được cho các bước còn lại và owner xác nhận. Nếu chưa, thông báo mitigation đã có dấu hiệu cải thiện, tiếp tục monitoring và đưa checkpoint tiếp theo.

## 20. Checklist phối hợp khi được yêu cầu ETA

- [ ] Xác định người hỏi cần mốc mitigation, recovery, backlog hay next update.
- [ ] Xác nhận incident state, severity và impact hiện tại.
- [ ] Tách facts, estimates, assumptions và unknowns.
- [ ] Chia công việc còn lại thành các milestone có owner.
- [ ] Kiểm tra dependency, approval và điều kiện an toàn.
- [ ] Dùng dữ liệu hoặc kinh nghiệm phù hợp để xây dựng range.
- [ ] Ghi confidence và giới hạn của estimate.
- [ ] Nếu chưa thể ước tính, nêu lý do và checkpoint tiếp theo.
- [ ] Phân biệt next update time với recovery ETA.
- [ ] Duy trì một nguồn estimate chuẩn cho các audience.
- [ ] Có người xác nhận và người chịu trách nhiệm truyền thông.
- [ ] Cập nhật sớm khi assumption thay đổi hoặc estimate hết hiệu lực.
- [ ] Lưu lịch sử estimate và các phiên bản đã thông báo.
- [ ] Không để estimate gây áp lực bỏ qua safety, validation hoặc data recovery.
- [ ] Chuyển sang thông báo recovery khi tiêu chí phục hồi đã được xác nhận.

**Đầu ra của một phản hồi ETA có trách nhiệm** là người nhận hiểu rõ hiện trạng, mức độ chắc chắn, điều kiện còn phụ thuộc và thời điểm có thông tin tiếp theo. Khi chưa đủ bằng chứng, đội không cần tạo ra một con số giả chính xác; đội cần đưa ra cách đánh giá lại có owner và giữ thông tin nhất quán trong suốt incident.
