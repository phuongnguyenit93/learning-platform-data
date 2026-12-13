# Ưu tiên nhóm quy tắc có độ tin cậy và tác động cao

Khi đưa kiểm tra chất lượng liên tục vào một hệ thống đã tồn tại nhiều năm, nhóm thường gặp một thực tế: bật toàn bộ rule ngay từ đầu có thể tạo ra hàng trăm hoặc hàng nghìn cảnh báo. Trong số đó có lỗi nghiêm trọng cần xử lý sớm, cảnh báo có khả năng đúng nhưng cần người xem xét, vấn đề maintainability có thể lên kế hoạch dần và cả những cảnh báo không phù hợp với ngữ cảnh của dự án. Nếu tất cả đều được hiển thị như nhau hoặc cùng chặn pipeline, developer khó nhận ra điều gì cần hành động trước.

Một cách tiếp cận thực tế là ưu tiên nhóm quy tắc có **độ tin cậy cao** và **tác động cao**. Độ tin cậy cho biết bằng chứng của rule có đủ mạnh để tin rằng finding phản ánh một vấn đề thật hay không. Tác động cho biết hậu quả có thể xảy ra nếu vấn đề tồn tại, xét theo bảo mật, tính đúng đắn, độ ổn định, dữ liệu, tuân thủ và phạm vi ảnh hưởng. Kết hợp hai chiều này giúp nhóm chọn rule để bật trước, đặt điều kiện chặn phù hợp và triển khai dần trên mã cũ mà không làm mất trọng tâm.

Ưu tiên không có nghĩa là bỏ qua các rule còn lại. Những rule có độ tin cậy thấp nhưng tác động tiềm tàng lớn vẫn cần được điều tra; những rule có độ tin cậy cao nhưng tác động thấp vẫn có ích cho cải thiện dài hạn. Điều quan trọng là chọn đúng cách phản hồi: chặn, yêu cầu review, cảnh báo hay chỉ thu thập dữ liệu.

## Vì sao cần ưu tiên rule khi áp dụng trên mã cũ?

Một repository lâu năm thường có nhiều đặc điểm cùng tồn tại:

- Nhiều module được viết ở các giai đoạn khác nhau, theo quy ước và trình độ khác nhau.
- Một số framework, thư viện hoặc phiên bản runtime đã cũ.
- Có nợ kỹ thuật tích lũy và issue tồn đọng chưa được phân loại.
- Test chưa bao phủ đồng đều; một số khu vực quan trọng khó thay đổi.
- Một finding có thể xuất hiện ở nhiều nơi hoặc bị báo lặp bởi nhiều rule.
- Nguồn lực sửa lỗi có hạn và cần ưu tiên theo rủi ro.

Nếu áp một profile quá rộng ngay từ đầu, số lượng cảnh báo có thể vượt khả năng triage. Nhóm sẽ phải chọn giữa việc tốn nhiều thời gian phân loại, tạm tắt nhiều rule hoặc bỏ qua dashboard. Cả ba đều làm giảm hiệu quả của continuous inspection.

Ưu tiên rule theo độ tin cậy và tác động giúp:

1. Phát hiện sớm những vấn đề có thể gây hậu quả nghiêm trọng.
2. Tạo tín hiệu đủ tốt để developer tin vào phản hồi tự động.
3. Đặt quality gate khả thi cho thay đổi mới.
4. Giữ lại các finding lịch sử để xử lý theo kế hoạch.
5. Giảm số cảnh báo nhiễu và thời gian triage.
6. Mở rộng dần phạm vi rule dựa trên dữ liệu thực tế.

Mục tiêu ban đầu không nhất thiết là làm cho dashboard không còn issue. Mục tiêu là bảo đảm nhóm nhìn thấy và xử lý đúng các vấn đề quan trọng trước, đồng thời ngăn thay đổi mới tiếp tục tạo thêm rủi ro.

## Phân biệt độ tin cậy, tác động, severity và mức ưu tiên

Các khái niệm này thường bị dùng thay thế cho nhau nhưng mô tả những khía cạnh khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Độ tin cậy (confidence) | Bằng chứng cho thấy finding có đúng và áp dụng trong ngữ cảnh này không? | Dataflow xác nhận dữ liệu không tin cậy đi đến truy vấn SQL mà không được tham số hóa |
| Tác động (impact) | Nếu vấn đề là thật và bị khai thác/kích hoạt, hậu quả có thể nghiêm trọng đến đâu? | Có thể lộ dữ liệu khách hàng hoặc làm gián đoạn dịch vụ |
| Severity | Rule hoặc hệ thống phân loại mức độ nghiêm trọng của finding theo taxonomy đã định nghĩa | Critical, High, Medium hoặc mức tương ứng |
| Mức ưu tiên (priority) | Nhóm nên xử lý vấn đề nào trước, xét cả rủi ro, phơi nhiễm và thời điểm? | Một lỗi High đang nằm trên endpoint công khai được ưu tiên trước một lỗi tương tự ở module không còn sử dụng |
| Effort | Cần bao nhiêu công sức và thay đổi để khắc phục? | Sửa trong một dòng hay cần refactor nhiều module |

**Confidence không phải impact.** Một rule có thể xác định rất chắc chắn rằng một hàm vượt ngưỡng complexity, nhưng tác động của finding đó thường là maintainability và có thể xử lý theo kế hoạch. Ngược lại, một cảnh báo về đường đi dữ liệu có thể dẫn đến rủi ro bảo mật nghiêm trọng nhưng scanner chỉ có bằng chứng một phần; tác động tiềm tàng cao trong khi confidence còn trung bình.

**Severity cũng không tự động quyết định priority.** Severity thường là phân loại chuẩn hóa do rule hoặc công cụ gán. Priority cần xem thêm bối cảnh hệ thống, khả năng tiếp cận, dữ liệu bị ảnh hưởng, owner và thời hạn khắc phục.

Effort nên được dùng để lập kế hoạch, không nên làm giảm mức rủi ro của vấn đề. Một lỗi có tác động rất cao không trở nên ít nguy hiểm chỉ vì khó sửa.

## Đánh giá độ tin cậy của một rule

Độ tin cậy thể hiện mức độ mà bằng chứng của rule hỗ trợ kết luận finding là đúng trong ngữ cảnh mã đang phân tích. Không nên đánh giá confidence chỉ dựa trên tên rule hoặc lời mô tả của nhà cung cấp. Cần xem rule hoạt động ra sao trên ngôn ngữ, framework và kiểu triển khai mà dự án thực sự sử dụng.

### Các yếu tố làm tăng confidence

- **Phân tích ngữ nghĩa:** công cụ hiểu kiểu dữ liệu, symbol, luồng gọi hàm hoặc cấu trúc chương trình thay vì chỉ tìm chuỗi ký tự.
- **Dataflow có bằng chứng:** xác định được source, các bước trung gian và sink của dữ liệu.
- **Ngữ cảnh API rõ:** nhận diện đúng API nhạy cảm và cách ứng dụng sử dụng API đó.
- **Điều kiện tái hiện được:** test, log hoặc ví dụ nhỏ chứng minh hành vi.
- **Rule đã được đối chứng:** rule phát hiện đúng các mẫu có vấn đề và không báo nhầm trên các mẫu an toàn tương ứng.
- **Lịch sử ổn định:** rule ít tạo false positive trong các lần chạy trước trên repository tương tự.
- **Vị trí chính xác:** finding trỏ đúng file, symbol và vùng mã cần kiểm tra.

### Các dấu hiệu confidence thấp

- Rule dựa chủ yếu trên regex hoặc tên biến mà không hiểu ngữ cảnh.
- Cảnh báo xuất hiện trên một API có thể an toàn tùy cách cấu hình.
- Scanner không phân giải được dependency, type hoặc framework.
- Finding thiếu source, sink, vị trí hoặc bằng chứng cụ thể.
- Rule thường báo nhầm trên negative control.
- Kết quả thay đổi mạnh giữa các lần chạy cùng điều kiện.
- Mẫu mã nằm ngoài phạm vi ngôn ngữ hoặc phiên bản được hỗ trợ đầy đủ.

### Thang confidence thực dụng

Nhóm có thể dùng ba mức để phân loại trong giai đoạn triển khai:

| Mức | Tiêu chí tham khảo | Cách phản hồi thường phù hợp |
|---|---|---|
| Cao | Bằng chứng cụ thể, rule đã được xác minh trên mẫu đại diện, vị trí rõ và ít false positive | Có thể dùng làm điều kiện chặn nếu tác động cũng cao |
| Trung bình | Có dấu hiệu đáng tin nhưng cần xem ngữ cảnh, cấu hình hoặc xác nhận thủ công | Yêu cầu review, cảnh báo có hướng dẫn hoặc kiểm tra bổ sung |
| Thấp | Heuristic rộng, thiếu ngữ cảnh hoặc tỷ lệ false positive cao | Quan sát, gom nhóm để hiệu chỉnh hoặc chưa dùng làm gate |

Đây là cách phân loại vận hành, không phải xác suất thống kê. Nếu công cụ cung cấp confidence score, cần hiểu cách tính và hiệu chỉnh theo corpus của dự án trước khi dùng làm ngưỡng.

### Confidence cần được đánh giá theo rule và ngữ cảnh

Không nên gán một mức confidence chung cho toàn bộ sản phẩm. Cùng một scanner có thể phát hiện chính xác SQL injection trong framework đã hỗ trợ tốt nhưng có độ tin cậy thấp hơn ở một framework nội bộ hoặc một ngôn ngữ mới.

Nên lưu confidence theo tổ hợp:

- Rule ID và phiên bản rule.
- Ngôn ngữ, framework và phiên bản.
- Cấu hình hoặc profile áp dụng.
- Loại bằng chứng mà analyzer cung cấp.
- Kết quả đối chứng trên bộ ví dụ chuẩn.
- Lịch sử false positive và điều chỉnh gần nhất.

Khi framework hoặc cách dùng API thay đổi, cần đánh giá lại confidence. Một rule từng chính xác có thể trở nên nhiễu nếu kiến trúc ứng dụng thay đổi.

## Đánh giá tác động của finding

Tác động mô tả hậu quả nếu finding phản ánh một vấn đề thực sự. Với mã cũ, cần đánh giá tác động trong bối cảnh hệ thống đang vận hành, không chỉ dựa vào nhãn severity mặc định.

### Các chiều tác động cần xem xét

**Bảo mật**

- Có thể truy cập hoặc khai thác từ bên ngoài không?
- Có liên quan đến xác thực, phân quyền, dữ liệu nhạy cảm hoặc ranh giới tin cậy không?
- Có thể dẫn đến đọc/sửa dữ liệu trái phép, thực thi lệnh hoặc chiếm quyền không?
- Đường đi dữ liệu có thể được kích hoạt trong cấu hình triển khai thực tế không?

**Tính đúng đắn và toàn vẹn dữ liệu**

- Có thể làm sai kết quả nghiệp vụ, mất dữ liệu hoặc ghi dữ liệu không nhất quán không?
- Có ảnh hưởng đến thanh toán, đơn hàng, quyền lợi khách hàng hoặc dữ liệu tài chính không?
- Lỗi có thể lan sang các module hoặc hệ thống tích hợp khác không?

**Độ ổn định và khả dụng**

- Có thể làm dịch vụ crash, deadlock, timeout hoặc cạn tài nguyên không?
- Có thể ảnh hưởng đến nhiều request hoặc toàn bộ hệ thống không?
- Có cơ chế retry, circuit breaker hoặc phục hồi giúp giảm tác động không?

**Tuân thủ và kiểm toán**

- Có vi phạm yêu cầu pháp lý, hợp đồng, chính sách dữ liệu hoặc tiêu chuẩn nội bộ không?
- Có ảnh hưởng đến khả năng truy vết, lưu log hoặc chứng minh kiểm soát không?

**Khả năng bảo trì**

- Có làm tăng rủi ro regression khi thay đổi không?
- Có khiến logic khó kiểm thử, khó review hoặc khó mở rộng không?
- Có làm tăng chi phí vận hành dài hạn?

### Bối cảnh làm thay đổi tác động

Cùng một rule có thể có tác động khác nhau tùy:

- Module có được triển khai trong production hay chỉ là công cụ nội bộ.
- Endpoint có được công khai hay chỉ truy cập qua mạng nội bộ.
- Dữ liệu có nhạy cảm hoặc có yêu cầu bảo vệ đặc biệt không.
- Chức năng còn được sử dụng hay đã ngừng hoạt động.
- Có kiểm soát bù đắp ở gateway, database, runtime hoặc tầng khác không.
- Sự cố có thể ảnh hưởng một người dùng, một tenant hay toàn bộ hệ thống.
- Có thể phát hiện và khôi phục nhanh hay không.

Không nên hạ mức tác động chỉ vì hiện tại chưa thấy sự cố. Finding là tín hiệu rủi ro; việc chưa xảy ra sự cố không chứng minh vấn đề vô hại.

## Ma trận ưu tiên confidence và impact

Kết hợp hai chiều tạo ra ma trận quyết định ban đầu. Ma trận giúp chọn cách phản hồi phù hợp, sau đó nhóm có thể điều chỉnh theo exposure, exploitability, phạm vi ảnh hưởng và chính sách.

|  | Tác động thấp/trung bình | Tác động cao/rất cao |
|---|---|---|
| **Confidence cao** | Bật cảnh báo hoặc đưa vào backlog cải thiện; có thể đặt gate cho mã mới nếu phù hợp | Ưu tiên cao nhất; xử lý sớm và cân nhắc chặn thay đổi mới |
| **Confidence trung bình/thấp** | Quan sát, hiệu chỉnh rule hoặc gom nhóm để review | Điều tra sớm, tìm bằng chứng bổ sung; không bỏ qua chỉ vì confidence thấp |

### Confidence cao, impact cao

Đây là nhóm nên được xử lý trước. Nếu finding mới xuất hiện trong PR, rule có thể trở thành điều kiện chặn merge sau khi đã kiểm chứng. Với issue tồn đọng trong mã cũ, cần xác định owner, phạm vi ảnh hưởng, thời hạn và kế hoạch khắc phục.

Ví dụ: scanner xác nhận một secret đang hoạt động được commit vào repository; hoặc dataflow chứng minh dữ liệu đầu vào không tin cậy đi tới một sink nguy hiểm trên endpoint production.

### Confidence thấp, impact cao

Không nên bỏ qua nhóm này. Tác động tiềm tàng lớn khiến finding cần được triage sớm, nhưng confidence chưa đủ để tự động chặn mọi thay đổi. Có thể yêu cầu review bảo mật, chạy test xác minh, kiểm tra cấu hình runtime hoặc dùng một công cụ độc lập để đối chứng.

Ví dụ: heuristic phát hiện một API nhạy cảm trong module xử lý dữ liệu, nhưng chưa xác định được endpoint có thể gọi API đó với dữ liệu không tin cậy hay không.

### Confidence cao, impact thấp

Nhóm này thường phù hợp với cảnh báo hoặc backlog cải thiện. Nếu rule đo được một vi phạm maintainability rõ ràng, nhóm có thể áp dụng trên mã mới mà không cần chặn toàn bộ repository. Có thể gom các finding cùng loại để xử lý theo đợt.

Ví dụ: một phương thức vượt ngưỡng Cognitive Complexity đã thống nhất nhưng không nằm trong luồng nghiệp vụ rủi ro cao.

### Confidence thấp, impact thấp

Đây là nhóm có thể để ở chế độ quan sát, điều chỉnh hoặc tắt trong phạm vi hẹp nếu rule không hữu ích. Cần ghi lý do và thời điểm đánh giá lại, tránh để các rule nhiễu tiếp tục tạo cảnh báo mà không ai xử lý.

Ví dụ: một rule style dựa trên heuristic báo tên biến không nhất quán nhưng thường xuyên nhầm với quy ước riêng của dự án.

## Thứ tự ưu tiên không chỉ dựa vào ma trận

Ma trận confidence-impact giúp phân loại, nhưng một số finding cùng ô vẫn cần sắp xếp thứ tự. Nhóm có thể xem thêm:

- **Exposure:** thành phần có thể được truy cập từ bên ngoài hay chỉ trong môi trường giới hạn.
- **Exploitability:** có điều kiện thực tế để kích hoạt vấn đề hay không.
- **Blast radius:** phạm vi người dùng, dữ liệu hoặc dịch vụ bị ảnh hưởng.
- **Data sensitivity:** dữ liệu liên quan có mức độ nhạy cảm nào.
- **Recurrence:** vấn đề có xuất hiện ở nhiều module hoặc nhiều đường gọi không.
- **Time sensitivity:** có đang nằm trong release, incident hoặc thời hạn tuân thủ không.

Effort và độ phức tạp của sửa chữa cần được ghi riêng để lập kế hoạch. Không nên đưa effort vào phép tính rủi ro theo cách làm cho vấn đề khó sửa tự động bị xếp thấp.

### Ví dụ thang điểm hỗ trợ triage

Nếu cần một cách xếp thứ tự nhất quán, nhóm có thể chấm từng chiều từ 1 đến 5:

- Impact: 1 là không đáng kể, 5 là hậu quả rất nghiêm trọng.
- Confidence: 1 là bằng chứng yếu, 5 là bằng chứng đã được xác minh.
- Exposure: 1 là khó tiếp cận, 5 là có thể tiếp cận rộng.

Có thể dùng điểm tổng hợp tham khảo:

\[
P = I \times C \times E
\]

Trong đó \(I\) là impact, \(C\) là confidence và \(E\) là exposure. Điểm này chỉ là công cụ sắp xếp nội bộ trên thang thứ bậc, không phải xác suất xảy ra hay mức rủi ro định lượng đã được hiệu chuẩn. Không dùng điểm tổng để bỏ qua một finding có impact rất cao nhưng confidence thấp; nhóm đó vẫn cần triage sớm.

Ví dụ:

| Finding | Impact | Confidence | Exposure | Điểm tham khảo | Cách xử lý |
|---|---:|---:|---:|---:|---|
| Secret production được xác nhận trong repository | 5 | 5 | 5 | 125 | Xử lý khẩn cấp, thu hồi/rotate secret và kiểm tra lịch sử |
| Dataflow nghi vấn trên endpoint công khai | 5 | 2 | 5 | 50 | Triage bảo mật sớm, xác minh source/sink |
| Method vượt ngưỡng complexity | 2 | 5 | 2 | 20 | Tạo backlog hoặc xử lý khi sửa khu vực đó |
| Rule style heuristic báo sai quy ước nội bộ | 1 | 1 | 1 | 1 | Hiệu chỉnh hoặc tắt trong phạm vi phù hợp |

Điểm số không thay thế đánh giá chuyên môn. Với một finding quan trọng, người có thẩm quyền vẫn cần xem bằng chứng, bối cảnh và các kiểm soát hiện có.

## Chọn nhóm rule để bật trước

Khi xây dựng profile cho hệ thống cũ, nên chọn rule theo cả loại rủi ro và chất lượng tín hiệu. Không nhất thiết bật mọi rule có severity cao nếu rule đó chưa được xác minh trên công nghệ của dự án.

### Nhóm thường phù hợp để ưu tiên

**Vấn đề bảo mật có bằng chứng mạnh**

- Secret hoặc credential đã được xác nhận.
- Luồng dữ liệu không tin cậy đến sink nhạy cảm mà không có biện pháp bảo vệ.
- Kiểm soát truy cập bị thiếu trong đường xử lý quan trọng.
- Sử dụng API mật mã không an toàn trong ngữ cảnh đã xác minh.
- Dependency có advisory nghiêm trọng và phiên bản thực tế nằm trong phạm vi ảnh hưởng.

**Bug có khả năng gây lỗi thực tế**

- Null dereference có thể xảy ra theo luồng thực thi đã xác định.
- Resource không được đóng trong đường chạy có thể lặp lại.
- Sai sót xử lý exception làm mất trạng thái hoặc che lỗi.
- Lỗi so sánh, chuyển kiểu hoặc biên dữ liệu có thể làm sai kết quả.
- Điều kiện logic khiến một nhánh quan trọng không thể thực thi.

**Rủi ro độ tin cậy và dữ liệu**

- Ghi dữ liệu không nhất quán hoặc thiếu transaction ở thao tác quan trọng.
- Xử lý file/path có thể truy cập ngoài thư mục cho phép.
- Sử dụng tài nguyên không giới hạn có thể gây cạn bộ nhớ hoặc kết nối.
- Lỗi đồng bộ hoặc concurrency đã được chứng minh có thể gây race condition.

### Nhóm nên triển khai sau khi hiệu chỉnh

- Rule maintainability dựa trên heuristic rộng.
- Rule naming/style phụ thuộc quy ước nội bộ.
- Rule complexity hoặc duplication có ngưỡng cần thống nhất.
- Rule kiến trúc cần hiểu cấu trúc module và dependency của dự án.
- Rule framework-specific chưa được kiểm tra trên phiên bản đang sử dụng.

Những rule này vẫn có giá trị. Tuy nhiên, chúng thường phù hợp hơn với giai đoạn quan sát, cảnh báo hoặc áp dụng dần trên mã mới sau khi nhóm xác nhận độ chính xác và mức độ hữu ích.

## Ví dụ phân loại một số rule

Bảng dưới đây là ví dụ để minh họa cách đánh giá. Confidence và impact thực tế phải được xác minh theo scanner, rule version, framework và cấu hình của repository.

| Nhóm rule | Confidence thường có thể đạt | Impact có thể gặp | Cách triển khai ban đầu |
|---|---|---|---|
| Secret đã xác minh | Cao khi có fingerprint/validation phù hợp | Rất cao | Chặn thay đổi mới và xử lý secret ngay |
| SQL injection có dataflow source-to-sink rõ | Cao nếu framework được hỗ trợ tốt | Cao/rất cao | Gate cho finding mới sau khi đối chứng |
| SQL API heuristic chỉ dựa trên chuỗi | Trung bình/thấp | Có thể cao | Review bổ sung, không tự động chặn nếu chưa xác minh |
| Dependency vulnerability có package/version/advisory khớp | Cao khi dependency graph chính xác | Tùy mức độ và exposure | Gate theo policy bảo mật, xác minh reachability khi cần |
| Null dereference theo luồng đã phân tích | Trung bình/cao | Tùy đường gọi và hậu quả | Ưu tiên bug có thể kích hoạt; review trường hợp còn lại |
| Resource leak trong vòng lặp hoặc đường chạy lặp | Trung bình/cao | Trung bình/cao | Bật cảnh báo, gate nếu rule đã được xác minh |
| Complexity vượt ngưỡng | Cao về phép đo nếu metric ổn định | Thường thấp/trung bình | Theo dõi, cảnh báo và áp dụng cho mã mới |
| Duplication vượt ngưỡng | Cao về phép đo nếu scope/threshold rõ | Thường thấp/trung bình | Backlog cải thiện, tránh chặn merge diện rộng |
| Naming/style theo heuristic | Có thể thấp nếu khác quy ước dự án | Thấp | Quan sát hoặc hiệu chỉnh profile |

Không nên suy luận rằng mọi finding thuộc một nhóm đều có cùng confidence. Một dependency alert có thể rất đáng tin nếu package và version được resolve chính xác, nhưng kém tin cậy nếu lockfile không được đọc hoặc dependency path thiếu. Tương tự, rule bảo mật có thể có impact cao nhưng cần xác minh khả năng khai thác.

## Đối chứng rule trước khi đưa vào quality gate

Trước khi dùng một rule để chặn merge, nhóm nên kiểm tra nó trên bộ ví dụ đã biết và một tập mã đại diện của dự án.

### Chuẩn bị mẫu có nhãn

Nên có:

- Positive cases: ví dụ có vấn đề đã được xác nhận.
- Negative controls: ví dụ an toàn nhưng có cấu trúc gần giống.
- Boundary cases: ví dụ ở gần điều kiện hoặc ngưỡng của rule.
- Regression cases: ví dụ từng gây false positive hoặc false negative.

Với mỗi case, ghi rule family, ngôn ngữ/framework, vị trí kỳ vọng, bằng chứng và kết luận review. Không dùng output của chính scanner làm ground truth duy nhất.

### Đánh giá tín hiệu

Có thể theo dõi:

- Precision: trong các finding được báo, bao nhiêu finding là đúng?
- Recall: trong các vấn đề đã biết, bao nhiêu vấn đề được phát hiện?
- Location accuracy: file, symbol và vùng mã có đúng không?
- Severity calibration: mức độ có phù hợp với policy không?
- Remediation usefulness: hướng sửa có giúp xử lý nguyên nhân không?
- Stability: cùng commit và điều kiện có tạo kết quả nhất quán không?

Một rule có precision thấp có thể vẫn hữu ích để điều tra rủi ro cao, nhưng không nên dùng làm hard gate cho đến khi được hiệu chỉnh hoặc có bước xác minh bổ sung.

### Phân biệt rule fail với pipeline fail

Nếu scanner không phân tích được module, thiếu bytecode hoặc không đọc được report, không thể coi việc không có finding là bằng chứng an toàn. Trước khi đánh giá rule, xác nhận analysis run hoàn tất và phạm vi cần thiết đã được quét.

## Chiến lược áp dụng trên mã cũ

Ưu tiên rule cần đi cùng cách xử lý backlog lịch sử. Nếu bật rule trên toàn bộ repository và lập tức chặn mọi issue cũ, nhóm có thể không merge được các thay đổi cần thiết dù PR không tạo thêm rủi ro.

### Bước 1: Chụp baseline hiện trạng

Chạy phân tích ban đầu trên nhánh chính với phạm vi và cấu hình được ghi nhận. Lưu:

- Commit SHA và thời điểm phân tích.
- Scanner/analyzer version và quality profile.
- Module/file đã phân tích và exclusions.
- Finding theo rule, severity, confidence và vị trí.
- Coverage, duplication, complexity và trạng thái report.
- Các module bị thiếu dữ liệu hoặc phân tích partial.

Baseline giúp phân biệt issue tồn tại trước khi bắt đầu áp dụng chính sách với issue mới do thay đổi sau đó tạo ra.

### Bước 2: Phân loại backlog

Không nên xử lý mọi finding theo thứ tự scanner trả về. Hãy nhóm theo:

- Confidence và impact.
- Loại vấn đề: security, bug, reliability, maintainability.
- Module và business owner.
- Mức độ exposure và dữ liệu liên quan.
- Khả năng tái hiện hoặc bằng chứng bổ sung cần có.
- Effort và phụ thuộc của việc khắc phục.

Những finding high-confidence/high-impact cần được đưa vào luồng xử lý ưu tiên. Finding confidence thấp nhưng impact cao cần owner điều tra, không nên tự động đóng hoặc bỏ qua.

### Bước 3: Áp dụng nguyên tắc new code first

Một cách triển khai thường dùng là giữ backlog cũ ở chế độ theo dõi, đồng thời yêu cầu mã mới đáp ứng tiêu chí đã thống nhất. Điều này giúp chất lượng không tiếp tục giảm trong khi nhóm xử lý dần nợ lịch sử.

Với các rule có confidence và impact cao, có thể áp dụng gate cho finding mới ngay sau khi đã kiểm chứng. Với issue cũ, tạo backlog có owner và thời hạn theo rủi ro. Không thay baseline chỉ để làm số issue mới giảm.

### Bước 4: Mở rộng theo từng nhóm rule

Sau giai đoạn đầu, nhóm có thể thêm rule maintainability, duplication, complexity và framework-specific. Trước mỗi lần mở rộng:

1. Đánh giá độ tin cậy trên mẫu đại diện.
2. Ước lượng số finding và năng lực triage.
3. Chọn phạm vi module thử nghiệm.
4. Xác định cách phản hồi và owner.
5. Theo dõi false positive và thời gian xử lý.
6. Chỉ chuyển sang gate khi tín hiệu đủ tốt.

## Các chế độ thực thi rule

Không phải rule nào cũng cần chặn merge. Có thể phân loại cách thực thi:

| Chế độ | Hành vi | Khi nào dùng |
|---|---|---|
| Block | Làm quality gate fail hoặc ngăn merge khi điều kiện vi phạm | Rule đã được xác minh, tác động cao và có chính sách rõ |
| Require review | Yêu cầu người có trách nhiệm xác nhận trước khi tích hợp | Tác động cao nhưng confidence chưa đủ để tự động kết luận |
| Warn | Hiển thị cảnh báo và hướng khắc phục, không chặn merge | Rule có ích nhưng tác động trung bình hoặc đang trong giai đoạn áp dụng |
| Observe | Thu thập kết quả để đo false positive, volume và xu hướng | Rule mới, confidence thấp hoặc chưa đủ dữ liệu |
| Disabled with rationale | Không chạy rule trong phạm vi cụ thể, có lý do và thời điểm xem xét lại | Rule không áp dụng hoặc gây nhiễu đã được xác nhận |

Disabled không nên là trạng thái mặc định cho mọi rule khó xử lý. Nếu một rule không phù hợp với một module, hãy giới hạn exclusion vào module hoặc pattern cụ thể, ghi lý do và đánh giá lại khi kiến trúc thay đổi.

### Quy tắc chuyển chế độ

Một rule có thể đi qua các giai đoạn:

1. Observe để thu thập kết quả trên repository.
2. Review mẫu false positive và false negative.
3. Tune tham số, profile hoặc exclusions.
4. Warn để developer làm quen và nhóm đo effort triage.
5. Require review hoặc Block trên mã mới khi đủ điều kiện.
6. Rà soát định kỳ để xác nhận rule vẫn phù hợp.

Với một rủi ro đã được xác minh và có tác động khẩn cấp, nhóm có thể áp dụng kiểm soát chặn sớm theo chính sách. Tuy nhiên, cần có owner, bằng chứng và hướng xử lý rõ ràng để tránh chặn nhầm hoặc tạo bypass không kiểm soát.

## Ví dụ policy YAML cho nhóm rule

Đoạn dưới đây minh họa cách ghi policy nội bộ. Đây không phải schema cấu hình của một scanner cụ thể.

~~~yaml
rule_policy:
  - rule_family: confirmed-secret
    confidence: high
    impact: critical
    rollout: block-new-findings
    owner: security-team
    evidence_required:
      - source-fingerprint
      - repository-location
    response:
      - prevent-merge
      - revoke-or-rotate-credential

  - rule_family: tainted-data-to-sensitive-sink
    confidence: high
    impact: high
    rollout: block-new-findings
    owner: application-security
    evidence_required:
      - source
      - sink
      - dataflow

  - rule_family: suspicious-sensitive-api
    confidence: medium
    impact: high
    rollout: require-review
    owner: security-champion
    evidence_required:
      - call-site
      - usage-context

  - rule_family: complexity-threshold
    confidence: high
    impact: medium
    rollout: warn-new-code
    owner: code-quality
    parameters:
      metric: cognitive-complexity
      threshold: project-defined

  - rule_family: naming-convention
    confidence: medium
    impact: low
    rollout: observe
    owner: language-maintainer
~~~

Policy cần được quản lý phiên bản và review như code. Trường confidence/impact là phân loại nội bộ; cần ghi tiêu chí đánh giá để các nhóm không tự gán mức tùy ý.

## Ví dụ triển khai trong một hệ thống legacy

Giả sử một hệ thống quản lý đơn hàng đã tồn tại nhiều năm, gồm API công khai, dịch vụ xử lý thanh toán, module báo cáo và một số batch job. Lần phân tích đầu tiên tạo ra:

- 8 finding liên quan đến secret hoặc credential, trong đó 2 finding đã xác nhận là credential còn hiệu lực.
- 14 finding nghi vấn về dữ liệu đầu vào đến truy vấn SQL, một số có dataflow rõ, một số chỉ là heuristic.
- 37 finding về null dereference hoặc resource handling.
- 120 finding complexity và duplication.
- 240 finding style và naming.

Nhóm không nên áp cùng một hành vi cho tất cả:

1. Hai credential đã xác nhận được xử lý khẩn cấp: thu hồi/rotate, kiểm tra lịch sử và ngăn tái xuất hiện.
2. Các finding SQL có dataflow rõ trên API công khai được giao cho owner bảo mật triage và sửa ưu tiên.
3. Các finding SQL chỉ có heuristic được giữ ở chế độ review cho đến khi xác minh.
4. Bug reliability được phân loại theo đường gọi, khả năng tái hiện và hậu quả.
5. Complexity/duplication được đưa vào backlog theo module, ưu tiên khu vực thường xuyên thay đổi.
6. Style/naming được quan sát hoặc hiệu chỉnh profile để tránh tạo nhiễu.

Sau khi có baseline, nhóm bật gate cho finding mới thuộc các rule đã kiểm chứng. Những finding lịch sử vẫn được theo dõi với owner và kế hoạch riêng. Khi developer sửa một module, nhóm có thể yêu cầu xử lý thêm finding cũ liên quan nếu việc sửa đó có chi phí hợp lý và không làm tăng rủi ro regression.

## Gắn owner và thời hạn cho nhóm rule

Một rule được bật nhưng không có người chịu trách nhiệm sẽ dễ trở thành nguồn cảnh báo không được xử lý. Mỗi nhóm rule cần có owner quản trị:

- Owner ngôn ngữ/framework xác nhận rule có phù hợp với công nghệ không.
- Owner bảo mật đánh giá finding có tác động bảo mật và xác nhận ngoại lệ.
- Owner module triage finding và lập kế hoạch khắc phục.
- Owner CI đảm bảo scanner, report và quality gate hoạt động đúng.
- Owner chất lượng theo dõi profile, metric và hiệu quả của rule.

Thời hạn nên dựa trên mức tác động và chính sách tổ chức. Finding nghiêm trọng cần xử lý nhanh; finding maintainability có thể đi theo kế hoạch sprint hoặc khi khu vực mã được sửa. Không nên đặt một SLA giống nhau cho mọi loại finding.

## Quản lý false positive và ngoại lệ

Khi một rule báo sai, cần xác minh nguyên nhân trước khi tắt rule:

- Rule có hiểu đúng framework/API không?
- Finding có thiếu ngữ cảnh do build hoặc dependency metadata không?
- Source/sink hoặc điều kiện thực thi có được nhận diện đầy đủ không?
- Rule parameter có quá rộng không?
- Có thể sửa code để rõ ràng và an toàn hơn không?
- Có thể tạo exclusion hẹp cho một pattern đã được xác nhận không?

Nếu xác nhận false positive, ghi lại evidence, người xác minh, phạm vi và lý do. Nếu chấp nhận rủi ro thay vì false positive, phải phân biệt rõ hai quyết định này.

Ngoại lệ nên có:

- Finding hoặc rule cụ thể được áp dụng.
- Repository/module/file hoặc phạm vi hẹp.
- Lý do và bằng chứng.
- Owner chịu trách nhiệm.
- Approver có thẩm quyền.
- Biện pháp bù đắp nếu cần.
- Ngày hết hạn và điều kiện xem xét lại.

Không nên dùng một suppression rộng cho toàn repository chỉ để làm pipeline xanh. Ngoại lệ hết hạn cần được mở lại để đánh giá; không tự động trở thành miễn trừ vĩnh viễn.

## Theo dõi hiệu quả của chiến lược ưu tiên

Sau khi bật rule, nhóm cần đo xem tín hiệu có hữu ích và workload có nằm trong khả năng xử lý không.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Precision theo rule | Tỷ lệ finding được review xác nhận là đúng | Xác định rule nào đủ tin cậy để nâng chế độ |
| False-positive rate | Tỷ lệ cảnh báo bị xác nhận là không đúng/ngữ cảnh không áp dụng | Tìm rule cần hiệu chỉnh hoặc thu hẹp scope |
| High-impact findings open | Số finding tác động cao còn mở | Theo dõi rủi ro quan trọng chưa được xử lý |
| Time to triage | Thời gian từ phát hiện đến khi phân loại và giao owner | Đánh giá khả năng xử lý cảnh báo |
| Time to remediate | Thời gian từ xác nhận đến khi khắc phục được kiểm chứng | Theo dõi hiệu quả xử lý |
| New issue rate | Số finding mới theo commit/PR hoặc kỳ đo | Xem chất lượng thay đổi mới |
| Gate failure rate by rule | Tỷ lệ PR bị chặn bởi từng nhóm rule | Phát hiện rule gây cản trở bất thường |
| Exception count and age | Số ngoại lệ và thời gian tồn tại | Phát hiện suppression kéo dài |
| Reopened/reintroduced rate | Tỷ lệ finding đã đóng nhưng xuất hiện lại | Kiểm tra chất lượng sửa và tính ổn định |
| Rule adoption coverage | Tỷ lệ module áp dụng profile/rule cần thiết | Phát hiện vùng chưa được bảo vệ |

Không nên tối ưu bằng cách giảm số cảnh báo bằng mọi giá. Nếu false-positive rate giảm vì nhóm tắt toàn bộ rule khó, rủi ro có thể tăng. Cần xem đồng thời precision, recall trên bộ mẫu, issue quan trọng còn mở và phạm vi module được kiểm tra.

## Rà soát lại mức ưu tiên theo thời gian

Mức ưu tiên có thể thay đổi khi hệ thống hoặc bối cảnh thay đổi:

- Module được đưa ra Internet hoặc chuyển sang xử lý dữ liệu nhạy cảm.
- Một chức năng được dùng nhiều hơn hoặc trở thành thành phần trọng yếu.
- Dependency mới có advisory hoặc exploit được công bố.
- Framework được nâng phiên bản và rule trở nên chính xác hơn.
- Một rule được cải thiện dataflow và giảm false positive.
- Kiến trúc thay đổi khiến một đường gọi không còn tồn tại.
- Finding tái xuất hiện sau khi đã xử lý.

Do đó, profile và ma trận ưu tiên cần được rà soát định kỳ, đặc biệt sau khi nâng analyzer, thay đổi framework, thay đổi exposure hoặc có incident. Mỗi thay đổi policy cần có lịch sử và lý do để giải thích vì sao rule chuyển từ Observe sang Warn hoặc Block.

## Những sai lầm thường gặp

- **Bật tất cả rule ở chế độ chặn ngay lập tức:** backlog legacy làm pipeline không thể sử dụng.
- **Chỉ dựa vào severity do scanner gán:** bỏ qua confidence và bối cảnh triển khai.
- **Coi confidence thấp là không quan trọng:** bỏ sót rủi ro có tác động tiềm tàng lớn cần điều tra.
- **Coi confidence cao là luôn phải chặn:** rule có thể đo chính xác một vấn đề tác động thấp.
- **Dùng effort để hạ priority rủi ro:** vấn đề khó sửa vẫn có thể rất nguy hiểm.
- **Đánh giá confidence chung cho cả sản phẩm:** bỏ qua khác biệt ngôn ngữ, framework và rule version.
- **Không đối chứng negative controls:** không biết rule có báo nhầm trên code an toàn.
- **Tắt rule trên toàn repository vì một false positive:** tạo khoảng trống kiểm soát không cần thiết.
- **Đổi baseline để giảm số issue mới:** che giấu nợ kỹ thuật thay vì giải quyết nó.
- **Không phân biệt issue lịch sử và issue mới:** chặn PR vì vấn đề không do thay đổi hiện tại tạo ra.
- **Không có owner cho nhóm rule:** finding không được triage hoặc khắc phục.
- **Không ghi thời hạn ngoại lệ:** suppression tồn tại vô thời hạn.
- **Chỉ đo số finding đã đóng:** bỏ qua false positive, issue tái xuất hiện và module chưa được phân tích.
- **Không đánh giá lại sau khi nâng scanner:** bỏ lỡ thay đổi confidence và hành vi rule.

## Quy trình ưu tiên rule theo bằng chứng

Nhóm có thể áp dụng quy trình sau:

1. **Kiểm kê rule:** liệt kê rule theo ngôn ngữ, category, severity, profile và module áp dụng.
2. **Đánh giá confidence:** xem bằng chứng analyzer, lịch sử false positive và kết quả trên corpus.
3. **Đánh giá impact:** xem hậu quả, exposure, dữ liệu, blast radius và yêu cầu tuân thủ.
4. **Xác định chế độ thực thi:** Block, Require review, Warn, Observe hoặc Disabled có lý do.
5. **Chụp baseline:** lưu finding lịch sử, scope và commit của lần phân tích đầy đủ.
6. **Phân nhóm backlog:** gán owner, priority và kế hoạch cho finding cũ.
7. **Bật gate cho mã mới:** bắt đầu với rule high-confidence/high-impact đã xác minh.
8. **Pilot nhóm rule tiếp theo:** đo cảnh báo, false positive và effort triage.
9. **Hiệu chỉnh profile:** sửa tham số, mapping, exclusions hẹp và tài liệu remediation.
10. **Theo dõi metric:** precision, recall, time to triage, issue rate và exception age.
11. **Rà soát định kỳ:** điều chỉnh mức ưu tiên khi bối cảnh hoặc công cụ thay đổi.
12. **Ghi nhận quyết định:** lưu lý do, owner, approver, phiên bản profile và thời điểm hiệu lực.

## Checklist trước khi bật rule

- [ ] Rule có mục tiêu và loại vấn đề được mô tả rõ.
- [ ] Đã xác minh rule hỗ trợ đúng ngôn ngữ, framework và phiên bản.
- [ ] Confidence được đánh giá từ bằng chứng và corpus, không chỉ từ tên rule.
- [ ] Impact được đánh giá theo hậu quả và bối cảnh triển khai.
- [ ] Severity, confidence, impact, priority và effort được phân biệt.
- [ ] Có positive case và negative control phù hợp.
- [ ] Vị trí finding và remediation đủ rõ để developer hành động.
- [ ] Đã xác định rule nên Block, Require review, Warn hay Observe.
- [ ] Baseline mã cũ và định nghĩa new code được ghi nhận.
- [ ] Finding lịch sử có owner và kế hoạch xử lý theo rủi ro.
- [ ] Gate mới không chặn PR vì issue cũ ngoài phạm vi policy.
- [ ] Ngoại lệ có phạm vi hẹp, lý do, owner, approver và expiry.
- [ ] Có metric theo dõi precision, false positive và thời gian triage.
- [ ] Có lịch rà soát profile và rule sau nâng cấp hoặc thay đổi kiến trúc.

## Kết luận

Khi áp dụng continuous inspection trên mã cũ, nhóm nên bắt đầu với các rule có bằng chứng đáng tin và hậu quả đáng kể. Confidence cho biết mức chắc chắn của finding; impact cho biết hậu quả nếu vấn đề tồn tại; severity là phân loại của rule; còn priority quyết định thứ tự hành động trong bối cảnh dự án. Ma trận confidence-impact giúp chọn cách phản hồi: chặn các finding mới đã được xác minh và có tác động cao, yêu cầu review với cảnh báo tác động lớn nhưng bằng chứng chưa đầy đủ, cảnh báo hoặc đưa vào backlog với vấn đề maintainability, và quan sát/hiệu chỉnh các rule nhiễu. Baseline giúp tách nợ lịch sử khỏi vấn đề mới; quality gate cho mã mới ngăn chất lượng tiếp tục suy giảm trong khi backlog cũ được xử lý theo kế hoạch. Khi rule được đối chứng, có owner, có thời hạn ngoại lệ và được theo dõi bằng precision, false positive cùng thời gian xử lý, nhóm có thể mở rộng kiểm tra dần mà vẫn giữ tín hiệu hữu ích và tập trung vào rủi ro quan trọng.
