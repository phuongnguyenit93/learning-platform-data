# Làm rõ quyết định cần hỗ trợ và người có trách nhiệm ra quyết định

Phân tích dữ liệu trong kinh doanh không bắt đầu từ việc chọn biểu đồ, mô hình hay ngôn ngữ lập trình. Nó bắt đầu từ một câu hỏi thực tế: **Kết quả phân tích sẽ giúp ai đưa ra quyết định gì?** Nếu chưa trả lời được câu hỏi này, một báo cáo dù có nhiều số liệu vẫn có thể không dẫn đến hành động.

Trong **Data Analytics**, nhiệm vụ của nhà phân tích là chuyển nhu cầu kinh doanh thành một kế hoạch thu thập bằng chứng, khám phá dữ liệu, kiểm định giả thuyết và đưa ra khuyến nghị có căn cứ. Bước đầu tiên là xác định rõ quyết định cần hỗ trợ cùng người có trách nhiệm đưa ra quyết định đó. Các kỹ thuật Python, R, phân khúc, phân tích thử nghiệm và dự báo chỉ phát huy giá trị khi phục vụ mục tiêu đã xác định.

Sau bài học, người học có thể:

- Phân biệt mục tiêu kinh doanh, quyết định, câu hỏi phân tích và yêu cầu dữ liệu.
- Xác định người **có quyền quyết định cuối cùng**, người triển khai và các bên cần tham vấn.
- Chuyển một yêu cầu mơ hồ thành phát biểu quyết định có phương án, thời hạn và tiêu chí đánh giá.
- Xây dựng một bản tóm tắt quyết định (*decision brief*) làm cơ sở thống nhất phạm vi phân tích trước khi xử lý dữ liệu.
- Nhận diện trường hợp chưa đủ quyền hạn hoặc bằng chứng để đề xuất hành động.

## 1. Vì sao phải bắt đầu từ quyết định?

Giả sử một quản lý nói: “Tỷ lệ đặt thuê đang giảm, hãy phân tích nguyên nhân và làm dashboard”. Nhóm dữ liệu có thể tạo hàng chục biểu đồ theo ngày, nguồn truy cập, thiết bị và địa phương. Nhưng nếu không biết người quản lý sẽ **thay đổi giá, cải tiến quy trình đặt thuê hay tăng ngân sách quảng cáo**, nhóm chưa thể xác định đâu là chỉ số cần ưu tiên, mức chi tiết phù hợp hoặc loại bằng chứng đủ để hành động.

Một yêu cầu phân tích hữu ích cần làm rõ ba mắt xích:

**Quyết định → Bằng chứng cần có → Phương pháp phân tích phù hợp.**

Ví dụ, “phân khúc nào có tỷ lệ hủy cao?” có thể trả lời bằng thống kê mô tả và phân nhóm. Còn “thay đổi quy trình xác nhận có làm giảm tỷ lệ hủy hay không?” là câu hỏi về tác động nhân quả, thường cần thử nghiệm hoặc một thiết kế đánh giá thích hợp. Hai câu hỏi có thể dùng dữ liệu gần giống nhau nhưng yêu cầu bằng chứng khác nhau.

Nếu kết quả phân tích không thay đổi bất kỳ lựa chọn nào, cần xem lại mục tiêu: đó có thể là nhu cầu theo dõi định kỳ, báo cáo tuân thủ hoặc nghiên cứu khám phá. Những nhu cầu ấy vẫn hợp lệ, nhưng phải được gọi đúng tên và đặt tiêu chuẩn thành công phù hợp.

## 2. Phân biệt bốn tầng của một yêu cầu kinh doanh

| Tầng | Câu hỏi cần trả lời | Ví dụ tại nền tảng cho thuê giả định |
| --- | --- | --- |
| **Mục tiêu kinh doanh** | Tổ chức muốn cải thiện kết quả nào? | Tăng số đơn thuê hoàn tất có lợi nhuận. |
| **Quyết định** | Cần chọn hành động nào, thay vì hành động nào? | Có mở rộng tính năng nhắc nhà cung cấp xác nhận yêu cầu thuê không? |
| **Câu hỏi phân tích** | Cần biết điều gì để so sánh các lựa chọn? | Nhắc xác nhận có cải thiện tỷ lệ xác nhận trong 24 giờ, và chi phí tăng thêm là bao nhiêu? |
| **Yêu cầu dữ liệu** | Cần dữ liệu nào để trả lời đáng tin cậy? | Mã yêu cầu, thời điểm gửi/xác nhận, nhóm thử nghiệm, chi phí nhắc, khiếu nại và đơn hoàn tất. |

Đây là bốn tầng liên quan nhưng không thể thay thế nhau:

- “Tăng doanh thu 10%” là **mục tiêu**, chưa phải quyết định về cách thực hiện.
- “Cho tôi biểu đồ tỷ lệ chuyển đổi theo tuần” là **yêu cầu đầu ra**, chưa nói người xem sẽ làm gì nếu số liệu tăng hoặc giảm.
- “Khách hàng rời đi vì giá quá cao?” là **giả thuyết**, chưa phải kết luận; cũng chưa nêu phương án hành động nếu giả thuyết đúng.
- “Có nên giảm phí dịch vụ cho nhóm khách mới trong quý tới?” mới là **câu hỏi ra quyết định** nếu đã xác định được người có quyền duyệt, các phương án và điều kiện lựa chọn.

Một KPI giúp đo trạng thái hoặc kết quả; **KPI tự nó không chỉ ra hành động nên làm**. Tương tự, tương quan giữa hai biến chưa chứng minh rằng thay đổi một biến sẽ gây ra thay đổi ở biến kia.

## 3. Cấu trúc của một phát biểu quyết định tốt

Một quyết định đủ rõ để lập kế hoạch phân tích cần có các thành phần sau:

| Thành phần | Điều cần chốt | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Người quyết định** | Một cá nhân hoặc vai trò được ủy quyền phê duyệt lựa chọn cuối cùng. | Ai có quyền nói “triển khai”, “không triển khai” hoặc “dừng”? |
| **Hành động và phương án** | Các lựa chọn thực tế, kể cả giữ nguyên hiện trạng. | Có ít nhất hai phương án có thể thực hiện không? |
| **Đối tượng và phạm vi** | Sản phẩm, phân khúc, khu vực, quy trình áp dụng. | Kết luận này sẽ áp dụng cho ai và ở đâu? |
| **Mục tiêu và tiêu chí** | Kết quả chính, chỉ số bảo vệ, chi phí, rủi ro. | Thế nào là đủ tốt để lựa chọn một phương án? |
| **Thời điểm** | Hạn ra quyết định và khoảng thời gian quan sát. | Khi nào phải chốt? Có đủ thời gian thu thập dữ liệu không? |
| **Nguồn lực và ràng buộc** | Ngân sách, nhân sự, vận hành, pháp lý, quyền truy cập dữ liệu. | Có phương án nào thực tế không thể triển khai? |
| **Độ bất định chấp nhận được** | Mức thiếu chắc chắn có thể chịu đựng và hành động khi kết quả chưa rõ. | Nếu bằng chứng yếu, sẽ thử thêm, giới hạn triển khai hay giữ nguyên? |
| **Cách sử dụng kết quả** | Hình thức trình bày, cuộc họp, quy trình phê duyệt. | Ai đọc kết quả và hành động tiếp theo là gì? |

Có thể diễn đạt thành một câu:

> Trước **[thời hạn]**, **[người có quyền quyết định]** sẽ chọn **[phương án A/B/C]** cho **[đối tượng/phạm vi]** nhằm **[kết quả kinh doanh]**, dựa trên **[chỉ số, ngưỡng, chi phí, rủi ro]** và các giới hạn **[ràng buộc]**.

Mẫu này không yêu cầu mọi ngưỡng phải có ngay từ buổi gặp đầu tiên. Tuy nhiên, **những ô chưa chốt phải được ghi nhận rõ**, cùng người chịu trách nhiệm xác nhận, trước khi nhóm dùng chúng để đưa ra khuyến nghị.

### Quyết định phải có phương án khả thi

Đặt câu hỏi “Có nên tăng trưởng nhanh hơn không?” thường không hữu ích vì câu trả lời hiển nhiên là “có”, nếu không xét chi phí. Câu hỏi tốt hơn là “Với ngân sách hiện có, nên ưu tiên cải thiện luồng đăng ký hay tăng quảng cáo tìm kiếm trong sáu tuần tới?”. Khi đó, nhà phân tích có thể làm rõ chi phí cơ hội, ảnh hưởng dự kiến và mức độ tin cậy của mỗi lựa chọn.

**Giữ nguyên hiện trạng** thường là một phương án cần được so sánh. Nếu bỏ phương án này, báo cáo có thể mặc nhiên coi triển khai là bắt buộc, dù lợi ích tăng thêm không đủ bù chi phí và rủi ro.

## 4. Xác định đúng người chịu trách nhiệm ra quyết định

Người gửi yêu cầu phân tích, người sử dụng dashboard và người có quyền quyết định cuối cùng có thể là ba người khác nhau. Cần xác minh ai có thẩm quyền đối với **nguồn lực và hành động** đang bàn: ngân sách, thay đổi sản phẩm, điều chỉnh quy trình hay chấp thuận rủi ro.

Một cách phân vai đơn giản là mô hình **DACI**:

| Vai trò | Trách nhiệm thực tế | Ví dụ minh họa |
| --- | --- | --- |
| **Driver – Người điều phối** | Đưa vấn đề tiến triển, tổng hợp đầu vào, đặt lịch chốt. | Quản lý dự án cải tiến xác nhận đặt thuê. |
| **Approver/Decider – Người quyết định** | Có thẩm quyền chọn phương án và chịu trách nhiệm về quyết định. | Trưởng bộ phận Vận hành được ủy quyền duyệt mở rộng tính năng. |
| **Contributors – Người đóng góp** | Cung cấp phân tích, nhận định chuyên môn và ràng buộc. | Nhà phân tích dữ liệu, kỹ sư, tài chính, chăm sóc khách hàng. |
| **Informed – Người được thông báo** | Nhận quyết định và hệ quả cần biết. | Các nhóm vận hành ở khu vực liên quan. |

DACI là công cụ phân định trách nhiệm, không phải một quy định tổ chức bắt buộc. Với mỗi quyết định, nên có **một đầu mối có quyền chốt rõ ràng**. Nếu quy định nội bộ yêu cầu nhiều cấp phê duyệt, phải ghi cụ thể cấp nào quyết định nội dung, cấp nào phê duyệt ngân sách hoặc kiểm soát bắt buộc; không giả định rằng một cuộc họp đông người tự tạo ra người chịu trách nhiệm.

Để xác định đúng người quyết định, hãy hỏi:

1. Ai có quyền cấp ngân sách hoặc điều chuyển nguồn lực cho phương án được chọn?
2. Ai có thể phê duyệt triển khai, trì hoãn hoặc dừng phương án?
3. Ai chịu trách nhiệm về kết quả sau triển khai, và người đó có quyền thực hiện hành động tương ứng không?
4. Nếu các bên bất đồng, ai giải quyết và theo cơ chế nào?
5. Người quyết định có tham gia chốt tiêu chí trước khi nhận báo cáo không?

**Người phân tích chịu trách nhiệm về chất lượng bằng chứng và giới hạn của suy luận**, không mặc nhiên trở thành người phê duyệt quyết định kinh doanh. Ngược lại, người ra quyết định có trách nhiệm cân nhắc cả những yếu tố dữ liệu không phản ánh đầy đủ, như nghĩa vụ hợp đồng, trải nghiệm người dùng hoặc khả năng vận hành.

Nếu chưa xác định được thẩm quyền, trạng thái đúng của yêu cầu là **“chờ xác nhận người quyết định”**. Có thể tiếp tục khám phá sơ bộ để hiểu vấn đề, nhưng không nên trình bày khuyến nghị triển khai như thể đã có người chịu trách nhiệm phê duyệt.

## 5. Quy trình làm rõ qua một cuộc trao đổi ngắn

Mục đích của buổi trao đổi đầu tiên không phải thu thập tất cả yêu cầu cho một dashboard. Mục đích là đạt được một định nghĩa chung về quyết định và phạm vi bằng chứng cần thiết.

### Bước 1 — Làm rõ hành động sẽ thay đổi

Hỏi: “Nếu ngày mai có câu trả lời đủ tin cậy, anh/chị sẽ làm điều gì khác đi?”. Yêu cầu nêu các phương án cụ thể. Nếu câu trả lời chỉ là “hiểu tình hình”, hãy xác nhận rằng đây là phân tích khám phá hoặc giám sát và xác định khi nào kết quả có thể dẫn đến một quyết định sau đó.

### Bước 2 — Xác định người có quyền chốt

Hỏi: “Ai là người phê duyệt phương án và nguồn lực?”, rồi ghi rõ vai trò và cơ chế leo thang nếu có tranh chấp. Mời người quyết định hoặc đại diện được ủy quyền xác nhận phát biểu quyết định trước khi đầu tư phân tích lớn.

### Bước 3 — Chốt phạm vi, thời hạn và đường cơ sở

Xác định đối tượng tác động, khu vực, khoảng thời gian, nhóm so sánh và trạng thái hiện tại. Chẳng hạn, “tỷ lệ xác nhận” cần chỉ rõ mẫu số là **số yêu cầu hợp lệ** hay **toàn bộ lượt gửi yêu cầu**; “xác nhận trong 24 giờ” đo từ thời điểm nào; xử lý đơn bị hủy hoặc sự kiện trùng lặp ra sao.

### Bước 4 — Chốt tiêu chí lựa chọn và rủi ro

Phân biệt **chỉ số mục tiêu** (điều muốn cải thiện), **chỉ số bảo vệ** (*guardrail*, điều không được làm xấu quá mức) và **chi phí triển khai**. Nêu mức cải thiện có ý nghĩa kinh doanh, cách đánh đổi giữa lợi ích và rủi ro, cùng cách xử lý nếu kết quả chưa chắc chắn. Mức cải thiện đáng giá về kinh doanh **không đồng nghĩa** với mức hiệu ứng tối thiểu phát hiện được về mặt thống kê.

### Bước 5 — Kiểm tra khả năng có bằng chứng trước hạn

Liệt kê nguồn dữ liệu, đơn vị phân tích, thời gian cập nhật, quyền truy cập, mức độ đầy đủ và khả năng xác định tác động. Nếu câu hỏi là nhân quả nhưng chỉ có quan sát trước–sau, phải cảnh báo về mùa vụ, thay đổi thành phần khách hàng và yếu tố gây nhiễu. Có thể đề xuất thử nghiệm ngẫu nhiên, phương pháp bán thực nghiệm phù hợp hoặc một quyết định triển khai giới hạn khi không thể chờ thêm.

### Bước 6 — Xác nhận văn bản và cơ chế bàn giao

Gửi lại một bản tóm tắt ngắn: ai quyết định, về việc gì, hạn nào, dựa trên tiêu chí nào, ai cung cấp dữ liệu và khi nào sẽ rà soát. Mọi thay đổi về phạm vi hoặc ngưỡng sau đó cần được ghi vào nhật ký quyết định để tránh “đổi tiêu chí khi đã nhìn thấy kết quả”.

## 6. Ví dụ xuyên suốt: Mở rộng tính năng nhắc xác nhận đơn thuê

*Đây là tình huống hư cấu dùng để luyện cách đặt bài toán. Các con số và ngưỡng sau đây là giả định minh họa, không phải dữ liệu thực của doanh nghiệp.*

### 6.1. Yêu cầu ban đầu

> “Nhà cung cấp thường xác nhận chậm. Hãy xem dữ liệu và đề xuất giải pháp.”

Yêu cầu này chưa đủ vì chưa rõ “chậm” nghĩa là gì, đang cân nhắc giải pháp nào, ai chốt và cần bằng chứng mạnh đến đâu.

Sau buổi trao đổi, nhóm thống nhất bản phát biểu:

> **Trước ngày 30/06/2027**, **Trưởng bộ phận Vận hành** sẽ quyết định **giữ nguyên quy trình**, **mở rộng nhắc xác nhận tự động cho nhóm nhà cung cấp có trên 20 yêu cầu hợp lệ/tháng**, hoặc **mở rộng cho toàn bộ nhà cung cấp**. Mục tiêu là tăng tỷ lệ yêu cầu được xác nhận trong 24 giờ, đồng thời kiểm soát khiếu nại, chất lượng đơn thuê và chi phí nhắc.

Lựa chọn này ảnh hưởng trực tiếp đến chi phí hệ thống và vận hành, vì vậy Trưởng bộ phận Vận hành cần được xác nhận là người có quyền phê duyệt. Nhóm Sản phẩm và Kỹ thuật chịu trách nhiệm triển khai theo phạm vi được duyệt; nhóm Dữ liệu chịu trách nhiệm về phân tích và độ tin cậy của kết quả.

### 6.2. Bản tóm tắt quyết định

| Mục | Nội dung được thống nhất cho ví dụ |
| --- | --- |
| Người quyết định | Trưởng bộ phận Vận hành, theo thẩm quyền được giao. |
| Phương án A | Giữ quy trình hiện tại. |
| Phương án B | Mở rộng nhắc tự động cho nhà cung cấp có trên 20 yêu cầu hợp lệ/tháng. |
| Phương án C | Mở rộng nhắc tự động cho tất cả nhà cung cấp đủ điều kiện. |
| Đơn vị đánh giá | Yêu cầu thuê hợp lệ; cần quy tắc thống nhất về yêu cầu lặp, yêu cầu hủy và múi giờ. |
| Chỉ số chính | Tỷ lệ xác nhận trong 24 giờ = số yêu cầu hợp lệ được xác nhận trong 24 giờ / tổng số yêu cầu hợp lệ. |
| Chỉ số bảo vệ | Tỷ lệ khiếu nại, tỷ lệ đơn thực sự hoàn tất sau xác nhận, tỷ lệ gửi nhắc lỗi. |
| Chi phí | Chi phí nhắc tăng thêm trên mỗi yêu cầu được xác nhận thêm do tính năng tạo ra. |
| Thời hạn chốt | 30/06/2027; lịch đánh giá phải bảo đảm dữ liệu thử nghiệm đã đủ thời gian hoàn tất. |
| Chủ sở hữu triển khai | Nhóm Sản phẩm và Vận hành theo phân công được phê duyệt. |

Giả sử các bên **đề xuất trước khi nhìn dữ liệu kết quả** tiêu chí ban đầu cho mở rộng: tỷ lệ xác nhận 24 giờ tăng ít nhất **5 điểm phần trăm**, tỷ lệ khiếu nại không tăng quá **0,5 điểm phần trăm**, và chi phí tăng thêm không quá **20.000 đồng trên mỗi xác nhận tăng thêm**. Đây là các ngưỡng cần được người quyết định và tài chính phê duyệt; chúng không phải những con số phổ quát.

Để tránh tối ưu một chỉ số trung gian gây hại cho doanh nghiệp, còn cần kiểm tra rằng số đơn hoàn tất và chất lượng phục vụ không xấu đi. Nếu chỉ tăng xác nhận nhưng đơn hủy sau đó nhiều hơn, mở rộng tính năng có thể không đạt mục tiêu kinh doanh thật sự.

### 6.3. Chuyển thành câu hỏi phân tích và yêu cầu dữ liệu

Các câu hỏi phục vụ trực tiếp quyết định gồm:

1. Tỷ lệ xác nhận trong 24 giờ hiện tại là bao nhiêu, và khác nhau theo quy mô nhà cung cấp, khu vực, thời điểm như thế nào?
2. Tính năng nhắc có **gây ra** thay đổi tỷ lệ xác nhận so với không nhắc, hay chỉ xuất hiện cùng với các nhóm nhà cung cấp vốn đã hoạt động tốt?
3. Hiệu quả ở nhóm trên 20 yêu cầu/tháng có khác các nhóm còn lại đủ lớn để ưu tiên phương án B không?
4. Mỗi xác nhận tăng thêm tốn bao nhiêu chi phí? Có ảnh hưởng không mong muốn đến khiếu nại hoặc đơn hoàn tất không?
5. Mức bất định của các ước lượng có cho phép ra quyết định trước hạn không?

Để trả lời, nhóm cần kiểm tra ít nhất: mã yêu cầu thuê, mã nhà cung cấp, thời điểm tạo và xác nhận, trạng thái hợp lệ, trạng thái đơn sau xác nhận, phân nhóm thử nghiệm/đối chứng (nếu có), sự kiện gửi nhắc và chi phí, khiếu nại liên quan. Các trường dữ liệu phải dùng cùng định nghĩa trong toàn bộ quá trình đo lường.

Nếu có thể phân nhóm thử nghiệm ngẫu nhiên phù hợp, nhóm đo mức chênh lệch giữa nhóm được nhắc và đối chứng, kèm khoảng tin cậy, kiểm tra tính cân bằng và chỉ số bảo vệ. Nếu chỉ có dữ liệu quan sát, nhóm có thể mô tả chênh lệch và kiểm soát một số yếu tố gây nhiễu, nhưng phải ghi rõ giới hạn đối với kết luận nhân quả. Không thể lấy một mức tăng sau khi triển khai rồi mặc nhiên quy toàn bộ mức tăng cho tính năng.

### 6.4. Diễn giải kết quả để lựa chọn hành động

Giả sử sau phân tích thu được các tình huống sau. Đây vẫn là **kịch bản minh họa cách ra quyết định**, không phải kết quả thử nghiệm thật.

| Tình huống bằng chứng | Hướng thảo luận với người quyết định |
| --- | --- |
| Nhóm nhà cung cấp quy mô lớn cải thiện rõ; nhóm nhỏ chưa thấy lợi ích; chi phí và chỉ số bảo vệ đạt ngưỡng. | Cân nhắc phương án B, kèm kế hoạch theo dõi sau mở rộng. |
| Hầu hết phân khúc cùng cải thiện đủ lớn; chi phí và chỉ số bảo vệ đạt ngưỡng. | Cân nhắc phương án C nếu năng lực triển khai cho phép. |
| Tăng xác nhận nhưng khiếu nại tăng quá mức chấp nhận hoặc đơn hoàn tất giảm. | Không mở rộng theo tiêu chí hiện tại; điều tra tác động bất lợi hoặc điều chỉnh giải pháp. |
| Ước lượng có độ bất định lớn, dữ liệu thiếu hoặc thiết kế không cho phép kết luận nhân quả. | Chưa khẳng định hiệu quả; cân nhắc kéo dài thử nghiệm, thử phạm vi hẹp hoặc giữ nguyên theo chi phí của việc chờ đợi. |

Nhà phân tích có thể khuyến nghị một phương án có điều kiện, nhưng **người quyết định** vẫn cần chốt mức rủi ro chấp nhận, nguồn lực, lịch triển khai và người chịu trách nhiệm theo dõi hậu kiểm. Khi ra quyết định, lưu lại bằng chứng, giả định và lý do chọn phương án để có thể đánh giá lại sau này.

## 7. Chọn bằng chứng phù hợp với bản chất quyết định

Không phải yêu cầu nào cũng cần một thử nghiệm A/B hoặc mô hình dự báo phức tạp. Phương pháp phải theo câu hỏi ra quyết định:

| Loại quyết định | Ví dụ | Phân tích thường phù hợp | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| **Mô tả và ưu tiên** | Nhóm người dùng nào đang gặp lỗi nhiều nhất để ưu tiên điều tra? | Thống kê mô tả, phân khúc, phân tích phễu. | Nhóm có tỷ lệ lỗi cao chưa chắc chịu tác động mạnh nhất khi can thiệp. |
| **Kiểm định tác động** | Thay đổi giao diện có làm tăng chuyển đổi? | A/B test, thiết kế nhân quả hoặc bán thực nghiệm. | Không suy ra tác động chỉ từ so sánh trước–sau thiếu nhóm đối chứng. |
| **Dự báo và phân bổ** | Cần bao nhiêu nhân sự hỗ trợ trong tháng tới? | Phân tích chuỗi thời gian, dự báo, kịch bản công suất. | Dự báo có sai số và phụ thuộc vào giả định nhu cầu. |
| **Lựa chọn dưới ràng buộc** | Chọn khu vực mở rộng khi ngân sách có hạn? | Phân tích chi phí–lợi ích, phân khúc, tối ưu hóa theo ràng buộc. | Phải nêu rõ yếu tố chưa đo được và sự đánh đổi giữa mục tiêu. |

Những phương pháp trên có thể triển khai bằng Python, R, SQL hoặc các công cụ khác. Việc chọn công cụ đến **sau** khi xác định quyết định, loại bằng chứng, mức độ chính xác cần thiết và giới hạn dữ liệu.

### Tiêu chí đủ để hành động khác với “có ý nghĩa thống kê”

Một hiệu ứng có thể có ý nghĩa thống kê nhưng quá nhỏ để bù chi phí, hoặc có vẻ lớn nhưng ước lượng chưa đủ chính xác để quyết định mở rộng. Vì vậy, báo cáo nên thể hiện **quy mô tác động**, **độ bất định**, **chi phí**, **rủi ro** và **điều kiện để khuyến nghị còn đúng**. Không dùng riêng một giá trị p để quyết định thay cho người có trách nhiệm kinh doanh.

## 8. Các dấu hiệu bài toán chưa được làm rõ

| Dấu hiệu | Rủi ro | Cách xử lý |
| --- | --- | --- |
| “Làm tất cả các biểu đồ có thể.” | Phạm vi không kiểm soát, ít kết quả có thể hành động. | Hỏi quyết định hoặc nhóm vấn đề ưu tiên; thống nhất bộ đầu ra tối thiểu. |
| “Ai cũng có quyền quyết định.” | Không ai chốt phương án khi ý kiến trái chiều. | Xác minh thẩm quyền và quy tắc phê duyệt; ghi tên vai trò chốt. |
| “Cứ tăng KPI là tốt.” | Tối ưu KPI phụ và làm xấu lợi nhuận hay trải nghiệm. | Bổ sung chỉ số bảo vệ và ràng buộc chi phí. |
| “Đợi có kết quả rồi chọn ngưỡng.” | Điều chỉnh tiêu chí theo kết quả quan sát, gây thiên lệch. | Thống nhất tiêu chí trước khi xem kết quả; ghi rõ thay đổi nếu phát sinh. |
| “Sau triển khai tăng 8%, vậy tính năng tạo ra 8%.” | Nhầm tương quan với tác động nhân quả. | Xem lại nhóm đối chứng, mùa vụ và các thay đổi đồng thời. |
| “Hạn quyết định là ngày mai nhưng cần thử nghiệm bốn tuần.” | Bằng chứng không thể sẵn sàng đúng hạn. | Đề xuất phương án tạm thời, thử nghiệm giới hạn hoặc thay đổi hạn chốt. |
| “Phân tích xong là dự án hoàn thành.” | Không có người hành động hoặc theo dõi hiệu quả. | Chỉ định người triển khai, ngày rà soát và điều kiện dừng/điều chỉnh. |

Khi các bên không thể thống nhất ngưỡng hoặc thời hạn, không nên tự điền bằng những con số có vẻ hợp lý. Ghi chúng thành **giả định cần xác nhận** và giải thích chúng có thể làm thay đổi lựa chọn như thế nào.

## 9. Mẫu *decision brief* dùng trước khi bắt đầu phân tích

Một trang thông tin được xác nhận sớm thường tiết kiệm nhiều vòng làm lại. Có thể sao chép mẫu sau cho yêu cầu mới:

```text
Tên vấn đề / quyết định:
Mục tiêu kinh doanh:

Người có quyền quyết định cuối cùng (vai trò, thẩm quyền):
Người điều phối / người triển khai:
Các bên tham vấn và được thông báo:

Quyết định cần đưa ra trước ngày:
Các phương án khả thi (bao gồm giữ nguyên hiện trạng):
Đối tượng, phạm vi áp dụng và ngoại lệ:
Ràng buộc nguồn lực, ngân sách, vận hành hoặc chính sách:

Chỉ số kết quả chính (định nghĩa tử số, mẫu số, thời gian):
Đường cơ sở / nhóm so sánh:
Mức cải thiện đủ giá trị kinh doanh:
Chỉ số bảo vệ và giới hạn chi phí, rủi ro:
Độ bất định chấp nhận được / cách xử lý kết quả chưa rõ:

Câu hỏi phân tích cần trả lời:
Dữ liệu cần có, chủ sở hữu dữ liệu, chất lượng và khả năng truy cập:
Phương pháp hoặc thiết kế đánh giá dự kiến:
Hạn chốt dữ liệu, hạn báo cáo, lịch họp ra quyết định:

Đầu ra phục vụ quyết định (khuyến nghị, kịch bản, dashboard...):
Người thực hiện hành động sau quyết định:
Ngày đánh giá lại và tiêu chí điều chỉnh hoặc dừng:

Giả định chưa xác nhận / rủi ro còn mở:
Ngày và người xác nhận bản tóm tắt:
```

Không nhất thiết mọi dự án đều cần một tài liệu dài. Với yêu cầu nhỏ, có thể viết tóm tắt trong ticket hoặc biên bản họp. Điều cốt lõi là **các bên dùng cùng định nghĩa** và có dấu vết về điều đã được thống nhất.

## 10. Bài tập tự kiểm tra

**Tình huống:** Trưởng nhóm Marketing yêu cầu: “Làm dashboard hằng ngày cho chiến dịch tìm kiếm để biết kênh nào hiệu quả”. Ngân sách chiến dịch do Giám đốc Marketing phê duyệt. Dữ liệu hiện có gồm lượt nhấp, chi tiêu và số lượt đăng ký; số giao dịch hoàn tất chỉ được cập nhật sau bảy ngày.

Hãy tự trả lời trước khi xem gợi ý:

1. Đâu là các thông tin còn thiếu để biến yêu cầu này thành một quyết định có thể phân tích?
2. Ai có khả năng là người quyết định cuối cùng về việc phân bổ ngân sách? Cần xác minh điều gì?
3. Vì sao chỉ xếp hạng kênh theo số lượt đăng ký hoặc chi phí mỗi lượt đăng ký có thể dẫn đến lựa chọn sai?
4. Nếu ngày mai phải điều chỉnh ngân sách, nhóm dữ liệu nên nêu hạn chế nào về dữ liệu giao dịch?

### Gợi ý tự đối chiếu

1. Cần làm rõ **sẽ tăng, giảm hay giữ ngân sách kênh nào**, tổng ngân sách có cố định không, thời hạn quyết định, đối tượng chiến dịch, mục tiêu thực chất (đăng ký hay giao dịch có lợi nhuận), các chỉ số bảo vệ và ngưỡng chi phí được chấp nhận.
2. **Giám đốc Marketing** là ứng viên có thẩm quyền vì được nêu là người phê duyệt ngân sách, nhưng cần xác nhận có ủy quyền điều chỉnh hằng ngày cho Trưởng nhóm Marketing hay không và giới hạn ủy quyền là bao nhiêu.
3. Nhiều đăng ký chưa chắc tạo ra nhiều giao dịch hoặc lợi nhuận. Chất lượng người đăng ký, sự khác biệt về thời gian chuyển đổi và cách ghi nhận kênh có thể làm sai kết luận.
4. Dữ liệu giao dịch có độ trễ bảy ngày nên các chiến dịch gần đây chưa có kết quả hoàn chỉnh. Có thể báo cáo chỉ số sớm như tín hiệu tạm thời, kèm cảnh báo và khuyến nghị điều chỉnh thận trọng; không khẳng định ngay kênh có hiệu quả kinh doanh cao nhất.

## 11. Danh sách kiểm tra trước khi bắt đầu phân tích

- [ ] Viết được **một câu quyết định** với hành động, phương án và thời hạn.
- [ ] Xác định được **người có quyền chốt** và người chịu trách nhiệm triển khai.
- [ ] Chốt phạm vi, đối tượng và đường cơ sở so sánh.
- [ ] Thống nhất chỉ số kết quả, chỉ số bảo vệ, chi phí và ngưỡng có ý nghĩa kinh doanh.
- [ ] Xác định loại bằng chứng cần có: mô tả, nhân quả, dự báo hay so sánh phương án.
- [ ] Kiểm tra dữ liệu, thời gian quan sát và mức bất định có phù hợp hạn ra quyết định.
- [ ] Ghi rõ giả định chưa xác nhận, đầu ra và cách sử dụng kết quả.
- [ ] Có người nhận kết quả, cơ chế phê duyệt và lịch theo dõi sau quyết định.

**Nguyên tắc áp dụng:** Một yêu cầu phân tích sẵn sàng triển khai khi nhóm hiểu rõ **ai sẽ chọn hành động nào, dựa trên bằng chứng gì, trước thời điểm nào**. Nhờ vậy, việc khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hoặc dự báo đều có tiêu điểm và có thể chuyển thành khuyến nghị đáng tin cậy.
