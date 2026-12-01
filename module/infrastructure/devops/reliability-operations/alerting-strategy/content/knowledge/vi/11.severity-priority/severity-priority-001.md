# Phân biệt mức ảnh hưởng, mức khẩn cấp và thứ tự ưu tiên

Khi hệ thống phát hiện một vấn đề, đội vận hành cần quyết định hai việc: tình huống này gây ảnh hưởng nghiêm trọng đến đâu và cần hành động sớm đến mức nào. Sau đó, đội mới xếp nó vào thứ tự xử lý cùng các công việc đang tồn tại. Ba quyết định này liên quan với nhau nhưng không đồng nghĩa.

- **Mức ảnh hưởng (severity):** mô tả mức thiệt hại hoặc suy giảm mà người dùng, nghiệp vụ hay dữ liệu đang chịu.
- **Mức khẩn cấp (urgency):** mô tả thời gian còn lại trước khi tác động tăng lên hoặc cơ hội khắc phục an toàn bị thu hẹp.
- **Thứ tự ưu tiên (priority):** quyết định công việc nào cần được xử lý trước khi so sánh với các công việc khác, dựa trên severity, urgency và chính sách vận hành.

Trong **DEVOPS_ALERTING_STRATEGY**, phân biệt đúng ba khái niệm giúp cảnh báo phản ánh tác động thực tế tới người dùng, gửi đúng mức phản ứng và hỗ trợ đội trực phân bổ nguồn lực. Một metric cao không tự động có severity cao; một vấn đề nghiêm trọng không phải lúc nào cũng cần hành động khẩn cấp ngay; và priority có thể thay đổi khi có thêm bằng chứng hoặc biện pháp giảm thiểu.

## 1. Severity: mức ảnh hưởng của tình huống

Severity trả lời câu hỏi: **Nếu tình huống này tiếp diễn, mức thiệt hại hoặc suy giảm dịch vụ là bao nhiêu?**

Khi đánh giá severity, hãy nhìn vào kết quả mà người dùng hoặc nghiệp vụ trải nghiệm, thay vì chỉ nhìn giá trị kỹ thuật. CPU cao có thể chưa gây ảnh hưởng nếu còn đủ năng lực dự phòng. Ngược lại, một lỗi ở dịch vụ xác thực có thể khiến người dùng không đăng nhập được dù CPU và bộ nhớ vẫn bình thường.

Các yếu tố thường dùng để đánh giá:

- **Phạm vi người dùng:** một người dùng, một tenant, một nhóm khách hàng, một vùng hay toàn bộ khách hàng.
- **Chức năng bị ảnh hưởng:** chức năng phụ, một phần luồng nghiệp vụ hay chức năng cốt lõi.
- **Mức suy giảm:** chậm hơn, lỗi một phần, không thể hoàn thành tác vụ hay dịch vụ ngừng hoàn toàn.
- **Tác động kinh doanh:** giao dịch thất bại, doanh thu bị ảnh hưởng, công việc nội bộ bị đình trệ hoặc cam kết với khách hàng bị vi phạm.
- **Tính toàn vẹn và an toàn:** nguy cơ mất dữ liệu, sai dữ liệu, truy cập trái phép hoặc ảnh hưởng bảo mật.
- **SLO và ngân sách lỗi:** mức suy giảm có làm tiêu thụ ngân sách lỗi nhanh hoặc đe dọa mục tiêu SLO không.

Không nhất thiết phải có đủ mọi dữ liệu mới phân loại. Khi thông tin chưa đầy đủ, hãy ghi rõ phạm vi đã xác nhận, giả định đang dùng và thời điểm cần đánh giá lại.

### Ví dụ thang severity

Tổ chức có thể dùng tên S1–S4, Critical–Low hoặc P1–P4. Ví dụ dưới đây dùng S1 là nghiêm trọng nhất:

| Mức | Mô tả tác động | Ví dụ |
|---|---|---|
| **S1 – Critical** | Chức năng cốt lõi ngừng hoạt động trên phạm vi rộng; có nguy cơ mất hoặc sai dữ liệu nghiêm trọng; nhiều khách hàng không thể sử dụng dịch vụ chính | Hầu hết giao dịch thanh toán thất bại; hệ thống xác thực diện rộng ngừng hoạt động |
| **S2 – High** | Một chức năng quan trọng suy giảm đáng kể; nhiều người dùng hoặc một phân vùng lớn bị ảnh hưởng; có biện pháp thay thế hạn chế | Một vùng không thể tạo đơn hàng; độ trễ cao làm nhiều khách hàng bỏ dở thao tác |
| **S3 – Moderate** | Tác động giới hạn ở một nhóm, một tenant hoặc chức năng phụ; dịch vụ chính vẫn sử dụng được | Một nhóm báo cáo cập nhật chậm nhưng giao dịch chính vẫn hoạt động |
| **S4 – Low** | Tác động nhỏ, chưa có ảnh hưởng đáng kể tới người dùng hoặc nghiệp vụ; chủ yếu là dấu hiệu cần theo dõi | Một worker dự phòng có CPU cao nhưng hàng đợi vẫn được xử lý đúng hạn |

Các ngưỡng về số người dùng, tỷ lệ giao dịch hoặc thời lượng cần được định nghĩa theo dịch vụ. Không dùng một con số chung cho mọi sản phẩm. Một tenant duy nhất có thể đại diện cho khách hàng chiến lược hoặc một quy trình thiết yếu; khi đó phạm vi nhỏ không có nghĩa severity thấp.

## 2. Urgency: còn bao lâu trước khi cần hành động?

Urgency trả lời câu hỏi: **Nếu chưa xử lý ngay, tác động sẽ tăng lên nhanh đến đâu và còn bao nhiêu thời gian để can thiệp an toàn?**

Urgency phụ thuộc vào tốc độ diễn biến và thời gian chịu đựng của hệ thống hoặc nghiệp vụ. Một sự cố có thể có severity cao nhưng urgency thấp hơn nếu đã được cô lập và có biện pháp thay thế ổn định. Một vấn đề có severity trung bình nhưng urgency rất cao nếu nó đang lan rộng và sắp vượt giới hạn không thể phục hồi.

Hãy xem xét:

- Tác động đang ổn định, tăng dần hay tăng theo cấp số nhân?
- Ngân sách lỗi còn lại sẽ bị tiêu thụ hết trong bao lâu nếu xu hướng tiếp tục?
- Có deadline nghiệp vụ hoặc thời điểm xử lý không thể bỏ lỡ không?
- Có cửa sổ bảo trì, bản sao dự phòng hoặc biện pháp giảm thiểu tạm thời không?
- Nếu chờ thêm 15 phút hoặc một giờ, điều gì sẽ xấu đi?
- Hành động sớm có làm giảm đáng kể thiệt hại không?

### Ví dụ thang urgency

| Mức | Ý nghĩa | Phản ứng tham khảo |
|---|---|---|
| **U1 – Immediate** | Cần hành động ngay; trì hoãn vài phút có thể làm tác động tăng mạnh hoặc mất cơ hội khôi phục | Paging và xác nhận tiếp nhận ngay |
| **U2 – Soon** | Cần xử lý sớm trong khoảng thời gian ngắn; có thể chờ một bước xác minh hoặc điều phối ngắn | Giao cho đội phụ trách với thời hạn rõ |
| **U3 – Planned** | Có thể lên kế hoạch trong ca làm việc hoặc chu kỳ bảo trì tiếp theo mà không làm tác động tăng đáng kể | Ticket hoặc backlog có deadline |

Thời hạn cụ thể phải theo chính sách trực và đặc điểm dịch vụ. Không nên tự gán “U1 = 5 phút” cho mọi tổ chức nếu chưa thống nhất mục tiêu phản ứng.

## 3. Priority: quyết định thứ tự xử lý

Priority kết hợp severity và urgency để quyết định công việc nào được xử lý trước. Priority còn có thể xét các yếu tố như:

- Độ tin cậy của bằng chứng và mức độ chưa chắc chắn.
- Có biện pháp giảm thiểu tạm thời hay không.
- Phụ thuộc giữa các dịch vụ và khả năng lan rộng.
- Nguồn lực cần thiết, kỹ năng chuyên môn và khả năng điều phối.
- Cam kết với khách hàng hoặc deadline nghiệp vụ.

Priority là quyết định phân bổ nguồn lực. Hai vấn đề có cùng severity vẫn có thể có priority khác nhau nếu một vấn đề cần hành động ngay còn vấn đề kia có thể chờ. Ngược lại, một vấn đề có severity thấp hơn có thể được ưu tiên trước nếu có deadline gần hoặc là nguyên nhân chặn nhiều dịch vụ khác.

### Ma trận severity và urgency

Ma trận dưới đây là ví dụ để tổ chức xây dựng quy ước priority:

| Severity \ Urgency | U1 – Immediate | U2 – Soon | U3 – Planned |
|---|---|---|---|
| **S1 – Critical** | P1 | P1 | P2 |
| **S2 – High** | P1 | P2 | P3 |
| **S3 – Moderate** | P2 | P3 | P4 |
| **S4 – Low** | P3 | P4 | P4 |

Trong ví dụ, P1 là ưu tiên cao nhất và P4 thấp nhất. Đây không phải chuẩn phổ quát. Một tổ chức có thể quyết định mọi S1 đều là P1, bất kể urgency; tổ chức khác có thể dùng ma trận chi tiết hơn. Hãy công bố tiêu chí, người có quyền thay đổi priority và thời điểm phải đánh giá lại.

Không nên biến ma trận thành phép tính máy móc. Nếu có nguy cơ mất dữ liệu hoặc vi phạm an toàn, chính sách có thể yêu cầu nâng priority ngay cả khi số người dùng bị ảnh hưởng còn nhỏ. Nếu một cảnh báo đã được giảm thiểu, priority có thể hạ xuống nhưng cần ghi lại lý do và bằng chứng.

## 4. Phân biệt ba khái niệm qua tình huống

### Tình huống A: thanh toán diện rộng bị gián đoạn

Hầu hết khách hàng không thể hoàn tất thanh toán. Tác động rất lớn nên severity là S1. Nếu lỗi đang diễn ra và mỗi phút có thêm giao dịch thất bại, urgency là U1. Theo ma trận minh họa, priority là P1 và cần paging ngay, đồng thời xem xét khai báo incident.

### Tình huống B: báo cáo của một tenant cập nhật chậm

Một tenant không xem được báo cáo trong giờ làm việc, nhưng các giao dịch chính vẫn hoạt động và dữ liệu chưa bị mất. Severity có thể là S3. Nếu có thể chạy lại báo cáo trước deadline cuối ngày, urgency có thể là U2 hoặc U3 tùy thời gian còn lại. Priority có thể là P3, xử lý sớm trong giờ làm việc.

### Tình huống C: CPU của worker dự phòng tăng cao

CPU tăng lên 95% trong vài phút, nhưng worker vẫn khỏe, queue không tăng và tác vụ hoàn tất đúng hạn. Severity có thể là S4. Nếu chưa có dấu hiệu lan rộng, urgency là U3. Đây có thể là cảnh báo theo dõi hoặc ticket P4, không cần paging.

### Tình huống D: chứng chỉ sắp hết hạn

Chứng chỉ của một endpoint quan trọng sẽ hết hạn trong 36 giờ. Hiện tại dịch vụ vẫn hoạt động nên severity hiện tại có thể thấp hoặc trung bình. Tuy nhiên, nếu chưa có người xử lý và không thể gia hạn tự động, urgency tăng vì thời gian còn lại ngắn. Priority cần được nâng để hoàn thành trước hạn, dù chưa có outage.

| Tình huống | Severity | Urgency | Priority minh họa |
|---|---|---|---|
| Thanh toán diện rộng gián đoạn | S1 | U1 | P1 |
| Báo cáo một tenant chậm | S3 | U2/U3 | P3 |
| CPU worker dự phòng cao, không tác động | S4 | U3 | P4 |
| Chứng chỉ quan trọng sắp hết hạn | S3 hoặc S2 theo phạm vi | U1/U2 theo thời gian còn lại | P2 |

Các mức trong bảng cần được xác nhận theo chính sách của tổ chức và tác động thực tế.

## 5. Severity của alert và priority của incident không luôn giống nhau

Một alert rule có thể gắn severity dự kiến dựa trên điều kiện đã định nghĩa. Nhưng khi người trực xác minh, phạm vi và tác động thực tế có thể khác dự đoán ban đầu.

Ví dụ, rule phát hiện độ trễ p95 tăng cao có thể mang nhãn `severity: warning`. Sau khi điều tra, đội phát hiện toàn bộ người dùng ở một vùng không thể hoàn tất giao dịch; incident có thể được phân loại S1 và P1. Ngược lại, một cảnh báo `critical` có thể được xác minh là lỗi của probe thử nghiệm, không có người dùng thật bị ảnh hưởng; incident không nhất thiết phải giữ mức ưu tiên cao.

Hãy phân biệt:

- **Alert severity:** phân loại tĩnh hoặc bán tĩnh của điều kiện cảnh báo, dùng để định tuyến và chọn kênh phản ứng ban đầu.
- **Incident severity:** mức tác động đã xác minh hoặc đang được ước tính trong quá trình ứng phó.
- **Incident priority:** thứ tự và tốc độ xử lý được điều phối dựa trên severity, urgency và chính sách.

Metadata alert có thể dùng các giá trị như `info`, `warning`, `page` hoặc `critical`, miễn là tổ chức định nghĩa rõ ý nghĩa và mapping. Trong hệ thống quản lý incident, có thể dùng S1–S4 cho severity và P1–P4 cho priority. Tránh dùng cùng một trường để biểu diễn cả hai khái niệm.

## 6. Tác động và urgency phải được đánh giá lại trong suốt sự cố

Severity và urgency không phải nhãn gắn một lần rồi giữ nguyên. Chúng có thể thay đổi khi phạm vi được xác minh, tác động lan rộng hoặc biện pháp giảm thiểu có hiệu lực.

Các thời điểm nên đánh giá lại:

- Khi có thêm bằng chứng về số người dùng, tenant hoặc vùng bị ảnh hưởng.
- Khi SLI/SLO tiếp tục suy giảm hoặc ngân sách lỗi bị tiêu thụ nhanh hơn.
- Khi phát hiện mất dữ liệu, sai dữ liệu hoặc nguy cơ bảo mật.
- Khi rollback, failover hoặc biện pháp thay thế làm giảm tác động.
- Khi một phụ thuộc mới được xác định là nguyên nhân chung.
- Khi thời gian còn lại trước deadline hoặc thời điểm hết hạn thay đổi.

Mỗi lần thay đổi mức nên ghi lại người quyết định, thời điểm, bằng chứng và lý do. Điều này giúp đội sau ca hiểu vì sao incident được nâng hoặc hạ mức.

### Không hạ mức chỉ vì biểu đồ vừa phục hồi

Một chỉ số có thể trở lại bình thường trong khi hàng đợi vẫn còn backlog, giao dịch thất bại cần đối soát hoặc dữ liệu cần kiểm tra. Trước khi hạ severity hoặc đóng incident, hãy xác nhận:

1. Chức năng người dùng quan trọng đã hoạt động lại.
2. Tác vụ tồn đọng đã được xử lý hoặc có kế hoạch rõ ràng.
3. Không còn lỗi mới phát sinh ở tốc độ bất thường.
4. SLI/SLO đã ổn định đủ lâu theo tiêu chí phục hồi.
5. Các rủi ro còn lại đã có owner và deadline.

## 7. Mapping priority sang phản ứng và định tuyến

Priority chỉ có ích nếu nó dẫn tới hành động vận hành rõ ràng. Một chính sách có thể ánh xạ P1–P4 như sau:

| Priority | Phản ứng | Kênh và điều phối |
|---|---|---|
| **P1** | Phản ứng ngay, xác nhận tiếp nhận và điều phối incident | Paging đội trực; chỉ định incident commander nếu cần nhiều đội |
| **P2** | Xử lý khẩn trong ca trực hoặc thời hạn ngắn đã quy định | Paging hoặc thông báo ưu tiên cao; có owner và deadline |
| **P3** | Xử lý trong giờ làm việc hoặc chu kỳ gần nhất | Ticket có người nhận và ngày đến hạn |
| **P4** | Lên kế hoạch, theo dõi hoặc gom vào công việc định kỳ | Backlog hoặc dashboard; rà soát theo lịch |

Thời gian phản hồi và thời gian khắc phục là hai mục tiêu khác nhau. Acknowledgement xác nhận đã có người nhận; nó không chứng minh vấn đề đã được xử lý. Với P1, có thể yêu cầu acknowledgement trong vài phút nhưng thời gian khôi phục phụ thuộc loại sự cố và runbook.

Khi định tuyến alert:

- Dùng `team` hoặc service owner để chọn đội chịu trách nhiệm.
- Dùng severity của alert để chọn kênh phản ứng ban đầu.
- Dùng incident priority sau triage để điều phối nguồn lực và deadline.
- Dùng escalation nếu không có người xác nhận trong thời hạn.
- Có route dự phòng cho cảnh báo thiếu owner hoặc metadata không hợp lệ.

Không nên gửi mọi cảnh báo P3/P4 qua paging. Nếu mọi bất thường đều đánh thức người trực, kênh khẩn cấp mất ý nghĩa và alert fatigue tăng.

## 8. Ví dụ metadata và quy trình phân loại

Một alert về tỷ lệ lỗi checkout có thể mang metadata ban đầu:

~~~yaml
labels:
  service: checkout
  team: payments
  environment: production
  severity: page
  runbook_id: OPS-RUN-042
annotations:
  summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
  description: "Tỷ lệ HTTP 5xx vượt 2% trong 5 phút."
  runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-042"
~~~

Đây là phân loại ban đầu của alert rule. Khi nhận thông báo, người trực cần:

1. Xác minh tỷ lệ lỗi, tổng volume và thời điểm bắt đầu.
2. Kiểm tra giao dịch thành công và phạm vi người dùng bị ảnh hưởng.
3. Đối chiếu SLO, burn rate và ngân sách lỗi còn lại.
4. Xác định severity thực tế và urgency.
5. Gán hoặc xác nhận incident priority.
6. Thực hiện runbook, điều phối đội liên quan và cập nhật mức khi có bằng chứng mới.

Nếu chỉ một tenant thử nghiệm bị ảnh hưởng và không có giao dịch thật, incident có thể hạ mức sau xác minh. Nếu nhiều vùng cùng lỗi và ngân sách lỗi cạn nhanh, cần nâng severity và priority.

Không đưa priority thay đổi liên tục vào labels của alert nếu điều đó làm thay đổi danh tính alert instance ở mỗi lần cập nhật. Priority thường phù hợp hơn trong hồ sơ incident hoặc hệ thống điều phối công việc. Nếu tổ chức cần gửi priority qua alert, hãy xác định rõ nguồn dữ liệu, thời điểm cập nhật và tác động tới grouping/deduplication.

## 9. Quy trình triage: từ tín hiệu tới quyết định ưu tiên

Khi một cảnh báo mới tới, có thể áp dụng trình tự:

1. **Xác nhận tính hợp lệ:** kiểm tra truy vấn, dữ liệu, thời gian và trạng thái firing/resolved.
2. **Xác định phạm vi:** service, environment, region, tenant và chức năng bị ảnh hưởng.
3. **Đánh giá tác động:** người dùng có thể hoàn tất tác vụ không; dữ liệu có an toàn không; SLO nào bị đe dọa?
4. **Gán severity:** chọn mức dựa trên tác động đã biết và ghi rõ điều chưa chắc chắn.
5. **Đánh giá urgency:** xác định tốc độ diễn biến, thời gian tới deadline hoặc thời điểm thiệt hại tăng mạnh.
6. **Gán priority:** áp dụng ma trận và các ngoại lệ đã công bố.
7. **Định tuyến và phân công:** xác nhận owner, người điều phối và các đội cần hỗ trợ.
8. **Đặt thời điểm đánh giá lại:** đặc biệt khi thông tin ban đầu chưa đầy đủ hoặc biện pháp giảm thiểu đang được thử.

Nếu chưa rõ severity, đừng mặc định mức thấp chỉ vì thiếu dữ liệu. Có thể dùng mức tạm thời theo rủi ro lớn nhất hợp lý, đồng thời đặt thời hạn ngắn để xác minh. Cũng không nên luôn mặc định mọi cảnh báo là nghiêm trọng nhất; cần dùng tín hiệu độc lập và tiêu chí cụ thể để xác nhận.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Severity chỉ dựa trên CPU, memory hoặc số lỗi | Không phản ánh tác động tới người dùng | Liên kết tín hiệu kỹ thuật với SLI, chức năng và phạm vi |
| Severity và urgency dùng thay thế nhau | Khó phân biệt vấn đề nghiêm trọng nhưng có thể chờ với vấn đề cần hành động ngay | Ghi nhận hai đánh giá riêng |
| Priority được gán cố định trong alert rule | Không phản ánh triage và thay đổi tác động | Dùng alert severity làm đầu vào, xác định incident priority sau xác minh |
| Không có tiêu chí S1–S4 hoặc P1–P4 | Mỗi đội phân loại khác nhau | Công bố ma trận và ví dụ theo dịch vụ |
| Không đánh giá lại sau mitigation | Incident giữ mức cao dù tác động đã giảm hoặc hạ quá sớm khi backlog còn | Đặt thời điểm và tiêu chí reassessment |
| Acknowledgement bị coi là khắc phục | Incident có thể bị bỏ quên sau khi nhận | Theo dõi riêng acknowledgement, mitigation và recovery |
| Mọi P2/P3 đều paging | Người trực bị quá tải | Ánh xạ priority sang kênh và deadline rõ |
| Không có owner hoặc escalation | Cảnh báo đúng nhưng không ai hành động | Kiểm tra owner và route dự phòng |

## 11. Kiểm tra chính sách severity và priority

Trước khi đưa quy tắc vào vận hành, đội cần thống nhất:

- Có định nghĩa severity theo tác động người dùng, dữ liệu và nghiệp vụ không?
- Có tiêu chí urgency dựa trên thời gian và tốc độ diễn biến không?
- Ma trận priority có được công bố và nhất quán giữa các đội không?
- Có nêu rõ ai được quyền nâng hoặc hạ severity/priority không?
- Alert severity được ánh xạ sang kênh nào?
- Incident priority có thể thay đổi sau khi triage không?
- Có thời hạn acknowledgement, escalation và reassessment không?
- Có runbook và owner phù hợp cho từng mức không?
- Có ví dụ cho tình huống ít người dùng nhưng tác động lớn không?
- Có rà soát các cảnh báo đã paging nhưng không cần hành động không?

Hãy kiểm tra chính sách bằng các tình huống mô phỏng: outage diện rộng, lỗi một tenant, cảnh báo tài nguyên không có tác động, deadline sắp tới, dữ liệu có nguy cơ mất và sự cố đã được giảm thiểu. Nếu hai đội phân loại khác nhau, cần làm rõ tiêu chí trước khi tự động hóa routing.

## 12. Bài tập tự kiểm tra

Một nền tảng có ba vấn đề đồng thời:

- **A:** Hầu hết khách hàng không thể đăng nhập; lỗi bắt đầu 3 phút trước và đang lan sang các vùng khác.
- **B:** Một báo cáo của một tenant bị chậm; có thể chạy lại trước cuối ngày và không ảnh hưởng giao dịch.
- **C:** Một worker dự phòng có CPU 92%, nhưng queue không tăng, heartbeat bình thường và tác vụ hoàn tất đúng hạn.

**Câu hỏi 1:** Hãy phân biệt severity và urgency của A, B, C.

**Đáp án gợi ý:** A có severity S1 vì chức năng cốt lõi bị ảnh hưởng diện rộng và urgency U1 vì vấn đề đang lan rộng. B có severity S3 và urgency U2 hoặc U3 tùy thời gian còn lại trước deadline. C có severity S4 và urgency U3 nếu không có dấu hiệu ảnh hưởng.

**Câu hỏi 2:** Theo ma trận minh họa, priority nào phù hợp?

**Đáp án gợi ý:** A là P1; B thường là P3; C thường là P4 hoặc chỉ theo dõi. Cần điều chỉnh theo chính sách và bằng chứng thực tế.

**Câu hỏi 3:** Nếu A đã được failover và người dùng đăng nhập lại được nhưng còn một số tác vụ chưa đồng bộ, có nên đóng incident ngay không?

**Đáp án gợi ý:** Không. Cần xác nhận tác vụ tồn đọng đã được xử lý, dữ liệu nhất quán và không còn lỗi mới. Severity hoặc priority có thể hạ sau mitigation, nhưng incident chỉ đóng khi tiêu chí phục hồi được đáp ứng.

**Câu hỏi 4:** Nếu C tăng lên 99% và queue bắt đầu tăng nhanh, điều gì cần thay đổi?

**Đáp án gợi ý:** Bằng chứng mới cho thấy nguy cơ ảnh hưởng dịch vụ. Cần đánh giá lại severity và urgency, kiểm tra backlog/deadline và nâng priority nếu thời gian xử lý trở nên cấp bách.

## Ghi nhớ

Severity mô tả mức ảnh hưởng; urgency mô tả thời gian còn lại trước khi cần hành động; priority quyết định thứ tự xử lý. Hãy đánh giá severity theo người dùng, chức năng, dữ liệu và SLO; đánh giá urgency theo tốc độ diễn biến, deadline và cơ hội giảm thiệt hại; rồi áp dụng ma trận priority đã công bố. Alert severity chỉ là phân loại ban đầu. Incident severity và priority cần được xác minh, cập nhật khi có bằng chứng hoặc mitigation, và gắn với owner, kênh phản ứng, escalation cùng runbook rõ ràng.
