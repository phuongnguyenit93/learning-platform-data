# Thống nhất ý nghĩa các mức độ giữa các đội

Khi một sự cố ảnh hưởng tới nhiều dịch vụ, mỗi đội có thể dùng một cách hiểu khác nhau về mức độ nghiêm trọng. Đội ứng dụng gọi lỗi ở một endpoint là P1 vì giao dịch không hoàn tất; đội nền tảng lại gọi đó là P3 vì cụm máy chủ vẫn hoạt động; đội hỗ trợ khách hàng đánh giá là nghiêm trọng vì người dùng không có cách thay thế. Nếu không có một thang mức độ chung, việc chuyển giao và phối hợp sẽ chậm, người nhận khó biết cần phản ứng ngay hay xử lý theo kế hoạch.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, các đội cần thống nhất ý nghĩa của severity dựa trên tác động tới người dùng, dịch vụ và hoạt động kinh doanh. Mỗi đội vẫn có thể dùng metric, ngưỡng và runbook riêng, nhưng kết quả đánh giá phải ánh xạ được về cùng một ngôn ngữ mức độ. Thang chung giúp định tuyến, ưu tiên nguồn lực, escalation và truyền đạt tình trạng sự cố nhất quán.

Sau bài học này, bạn có thể:

- Phân biệt severity, priority, alert urgency và mức độ kỹ thuật của một thành phần.
- Xây dựng thang severity chung có tiêu chí quan sát được.
- Đánh giá tác động theo phạm vi người dùng, hành trình quan trọng, thời gian, workaround và rủi ro dữ liệu.
- Ánh xạ tín hiệu riêng của từng đội vào taxonomy chung.
- Xác định ai có quyền gán, thay đổi và xác nhận severity.
- Dùng ví dụ liên dịch vụ để hiệu chỉnh cách hiểu giữa các đội.
- Truyền đạt severity cùng bằng chứng và hành động cần thiết trong thông báo cảnh báo.

## 1. Vì sao cần một ngôn ngữ severity chung?

Một sự cố thường đi qua nhiều ranh giới sở hữu. API thanh toán có thể phụ thuộc vào database, gateway, mạng, hệ thống xác thực và nền tảng triển khai. Mỗi đội nhìn thấy một phần của vấn đề và có thể dùng các thang cảnh báo riêng.

Nếu các đội không thống nhất mức độ, có thể xảy ra:

- Đội sở hữu ứng dụng page ngay, trong khi đội phụ thuộc chỉ tạo ticket.
- Một sự cố lan rộng bị chia thành nhiều cảnh báo mức thấp và không ai nhận vai trò điều phối.
- Người trực không biết khi nào cần gọi incident commander hoặc mở rộng người nhận.
- Dashboard và báo cáo tổng hợp không so sánh được giữa các dịch vụ.
- Một sự cố được báo là “critical” ở đội này nhưng “minor” ở đội khác mà không có lý do rõ ràng.
- Việc chuyển giao giữa ca trực làm mất ngữ cảnh về tác động thực tế.

Một taxonomy chung không yêu cầu mọi đội dùng cùng một metric. Đội database có thể theo dõi connection saturation, đội mạng theo dõi packet loss, đội ứng dụng theo dõi error ratio và latency. Mỗi đội đánh giá tác động từ tín hiệu của mình rồi ánh xạ sang định nghĩa severity chung.

Nguyên tắc quan trọng là: **severity mô tả mức độ tác động của sự cố, không mô tả độ lớn của một metric riêng lẻ hoặc mức độ khó của công việc kỹ thuật.**

CPU 98% không tự động là sự cố nghiêm trọng nếu dịch vụ vẫn đáp ứng SLO và có đủ headroom. Ngược lại, một lỗi xác thực chỉ xảy ra ở một hành trình quan trọng có thể gây tác động rất lớn dù CPU và bộ nhớ đều bình thường.

## 2. Phân biệt severity, priority và urgency

Các thuật ngữ này thường bị dùng thay thế cho nhau, nhưng chúng trả lời những câu hỏi khác nhau.

| Khái niệm | Ý nghĩa | Câu hỏi |
|---|---|---|
| Severity | Mức độ tác động hoặc rủi ro do sự cố gây ra | Người dùng, dịch vụ hoặc dữ liệu bị ảnh hưởng nghiêm trọng đến đâu? |
| Priority | Thứ tự cần xử lý so với công việc khác | Đội nên dành nguồn lực cho việc nào trước? |
| Urgency | Mức độ cần phản ứng nhanh | Nếu chờ thêm, tác động có tăng hoặc cơ hội khắc phục có mất đi không? |
| Technical condition | Trạng thái kỹ thuật của thành phần | CPU, queue, database hoặc network đang ở tình trạng nào? |

Severity thường là đầu vào quan trọng để quyết định priority, nhưng priority còn phụ thuộc thời hạn, nguồn lực, nghĩa vụ và các công việc cạnh tranh. Urgency có thể tăng khi sự cố kéo dài hoặc ngân sách lỗi sắp cạn, dù phạm vi ảnh hưởng chưa thay đổi.

Ví dụ:

- Một lỗi nhỏ trên môi trường staging có severity thấp nhưng có thể có priority cao nếu đang chặn buổi phát hành bắt đầu sau một giờ.
- Một sự cố production ảnh hưởng ít người dùng có thể có severity trung bình nhưng urgency cao nếu sắp vượt ngưỡng dữ liệu hoặc thời hạn khôi phục.
- Một node CPU cao nhưng không ảnh hưởng người dùng có thể là tín hiệu kỹ thuật cần theo dõi, chưa phải incident severity cao.

Không nên dùng severity để biểu diễn mức khó xử lý, số người đang tham gia hoặc số cảnh báo được phát ra.

## 3. Xây dựng thang severity dùng chung

Một tổ chức có thể chọn tên SEV-1 đến SEV-4, Critical/High/Medium/Low hoặc một quy ước khác. Điều quan trọng là định nghĩa phải thống nhất, có thể kiểm chứng và được sử dụng xuyên suốt các đội. Bảng sau là ví dụ tham khảo; tổ chức cần hiệu chỉnh theo dịch vụ, nghĩa vụ và thời gian phản ứng thực tế.

| Mức chung | Ý nghĩa | Ví dụ tác động | Phản ứng gợi ý |
|---|---|---|---|
| SEV-1 — Critical | Hành trình cốt lõi ngừng hoạt động trên diện rộng, có nguy cơ mất dữ liệu nghiêm trọng hoặc rủi ro an toàn/bảo mật cần xử lý khẩn cấp | Hầu hết giao dịch thanh toán không thể hoàn tất; dữ liệu bị hỏng; sự cố bảo mật đang diễn ra | Page ngay, kích hoạt quy trình incident nghiêm trọng, chỉ định incident commander và phối hợp liên đội |
| SEV-2 — High | Chức năng quan trọng suy giảm đáng kể, nhiều người dùng bị ảnh hưởng hoặc SLO có nguy cơ vi phạm nghiêm trọng | Tỷ lệ lỗi cao ở một region lớn; độ trễ khiến phần lớn yêu cầu không đáp ứng kỳ vọng; workaround hạn chế | Page đội sở hữu và các đội phụ thuộc cần thiết; theo dõi liên tục và cập nhật định kỳ |
| SEV-3 — Moderate | Ảnh hưởng giới hạn, một phần chức năng hoặc nhóm người dùng bị tác động, còn workaround hoặc tác động chưa lan rộng | Một route phụ bị lỗi; một số job chậm nhưng backlog còn kiểm soát được | Tạo ticket hoặc thông báo đội sở hữu; xử lý theo thời hạn đã thống nhất, nâng mức nếu tác động tăng |
| SEV-4 — Low | Suy giảm nhỏ, rủi ro tiềm ẩn hoặc tín hiệu chẩn đoán chưa gây ảnh hưởng đáng kể | Một instance có lỗi retry nhưng traffic được phục vụ bình thường; cảnh báo capacity sớm còn nhiều headroom | Theo dõi dashboard, tạo công việc bảo trì hoặc xử lý trong kế hoạch |

Các mức phải có định nghĩa rõ về tác động, thời gian phản ứng, yêu cầu cập nhật và quyền escalation. Không nên chỉ công bố tên mức mà không giải thích hành động đi kèm.

### Không mặc định số SEV càng lớn càng nghiêm trọng

Trong ví dụ này SEV-1 là nghiêm trọng nhất và SEV-4 là thấp nhất. Một số tổ chức dùng quy ước P1 là ưu tiên cao nhất. Hãy ghi rõ chiều tăng/giảm của thang trong tài liệu và giao diện để tránh nhầm lẫn.

Không trộn hai cách đặt tên trong cùng hệ thống mà không có bảng ánh xạ. Nếu đội A dùng P1 là cao nhất còn đội B dùng SEV-1 là cao nhất, cần một taxonomy chung làm nguồn chuẩn.

## 4. Đánh giá severity theo nhiều chiều tác động

Không nên gán severity chỉ dựa trên một ngưỡng metric. Hãy đánh giá các chiều sau:

1. **Phạm vi người dùng:** bao nhiêu người dùng, tenant, giao dịch hoặc khu vực bị ảnh hưởng?
2. **Tính quan trọng của hành trình:** đăng nhập, thanh toán, ghi nhận dữ liệu hay một chức năng phụ?
3. **Mức suy giảm:** hoàn toàn không sử dụng được, lỗi một phần, chậm hay chỉ giảm dự phòng?
4. **Thời gian:** sự cố kéo dài bao lâu và có xu hướng lan rộng không?
5. **Workaround:** người dùng hoặc đội vận hành có cách thay thế an toàn không?
6. **Tính toàn vẹn dữ liệu:** có mất, sai, trùng lặp hoặc chậm ghi dữ liệu không?
7. **Rủi ro bảo mật và an toàn:** có truy cập trái phép, lộ dữ liệu hoặc nguy cơ gây hại không?
8. **Khả năng phục hồi:** có thể rollback, failover hoặc khôi phục nhanh không?
9. **Mục tiêu độ tin cậy:** SLI/SLO hoặc error budget đang bị ảnh hưởng đến mức nào?
10. **Phạm vi liên dịch vụ:** sự cố chỉ ở một component hay làm gián đoạn nhiều hành trình phụ thuộc?

Không phải mọi chiều đều cần có trọng số số học. Một rủi ro dữ liệu hoặc bảo mật nghiêm trọng có thể yêu cầu mức cao ngay cả khi số người dùng trực tiếp bị ảnh hưởng chưa lớn. Ngược lại, một spike metric rộng nhưng không làm suy giảm dịch vụ có thể không cần nâng severity.

### Dùng bằng chứng thay cho cảm nhận

Khi đánh giá mức độ, ghi lại:

- SLI nào bị ảnh hưởng và giá trị hiện tại.
- Số request, giao dịch hoặc người dùng bị ảnh hưởng nếu có dữ liệu đáng tin.
- Region, route hoặc thành phần liên quan.
- Thời điểm bắt đầu và xu hướng.
- Workaround đang có và giới hạn của nó.
- Rủi ro còn lại nếu tiếp tục chờ.

Nếu chưa có đủ dữ liệu, hãy gán mức tạm thời theo rủi ro hợp lý và ghi rõ điều gì chưa xác minh. Không trì hoãn việc gọi người trực chỉ vì chưa tính được chính xác số người dùng bị ảnh hưởng.

## 5. Tách severity của incident khỏi severity của alert

Alert và incident liên quan nhưng không phải cùng một đối tượng.

- **Alert severity hoặc urgency:** hướng dẫn hệ thống định tuyến cách phản ứng với một điều kiện cụ thể, ví dụ page hoặc ticket.
- **Incident severity:** đánh giá tổng thể tác động của sự cố, có thể bao gồm nhiều alert, dịch vụ và đội.

Ví dụ, một alert DatabaseConnectionPoolExhausted có thể được cấu hình severity=page để gọi đội database. Sau khi điều tra, incident commander xác nhận chỉ một workload thử nghiệm bị ảnh hưởng, không có người dùng production nào bị tác động. Incident có thể được xếp SEV-3 hoặc chỉ là operational event theo taxonomy nội bộ.

Ngược lại, nhiều alert warning riêng lẻ từ gateway, database và worker có thể cùng chỉ ra một sự cố thanh toán diện rộng. Incident tổng thể có thể là SEV-1 dù mỗi alert ban đầu không mang nhãn critical.

Vì vậy:

- Alert rule nên mô tả điều kiện kỹ thuật và hành động cần thực hiện.
- Incident severity nên phản ánh tác động tổng thể đã đánh giá.
- Incident management nên liên kết nhiều alert về một incident ID.
- Khi incident severity thay đổi, thông báo cần nêu lý do và phạm vi thay đổi.

Không nên giả định giá trị severity trên một alert luôn là severity cuối cùng của incident.

## 6. Ánh xạ tín hiệu riêng của từng đội vào thang chung

Mỗi đội có thể có ngưỡng kỹ thuật và cách quan sát riêng. Để thống nhất, hãy xây dựng bảng ánh xạ từ tín hiệu cục bộ sang tác động và severity chung.

| Đội | Tín hiệu cục bộ | Câu hỏi về tác động | Ánh xạ severity minh họa |
|---|---|---|---|
| Ứng dụng | Error ratio, p95/p99 latency, request rate | Hành trình người dùng nào lỗi, tỷ lệ giao dịch bị ảnh hưởng bao nhiêu? | SEV-1 nếu hành trình cốt lõi ngừng trên diện rộng; SEV-2 nếu suy giảm đáng kể |
| Database | Connection saturation, query latency, replication lag | Ghi/đọc nghiệp vụ có thất bại hoặc dữ liệu có bị chậm/sai không? | SEV-1 nếu ghi dữ liệu cốt lõi bị mất hoặc sai; SEV-2 nếu nhiều workload bị chặn |
| Nền tảng | Node pressure, pod unavailable, scheduling failure | Các dịch vụ production nào mất năng lực hoặc dự phòng? | SEV-2 nếu nhiều service bị suy giảm; SEV-3 nếu một workload còn workaround |
| Mạng | Packet loss, routing failure, latency | Region hoặc đường truyền nào không thể phục vụ người dùng? | SEV-1 nếu diện rộng mất kết nối tới hành trình cốt lõi; SEV-2 nếu một vùng lớn bị ảnh hưởng |
| Queue/worker | Backlog, oldest message age, processing error | Công việc nghiệp vụ có trễ quá hạn hoặc bị mất không? | SEV-1 nếu giao dịch không thể hoàn tất hoặc dữ liệu bị mất; SEV-2 nếu backlog đe dọa thời hạn |
| Bảo mật | Unauthorized access, credential exposure, suspicious activity | Có dữ liệu hoặc tài khoản bị xâm phạm, rủi ro còn đang diễn ra không? | Theo quy trình security incident; có thể là SEV-1 dù phạm vi người dùng chưa rõ |

Bảng này chỉ là ví dụ. Mỗi đội cần định nghĩa metric và ngưỡng cục bộ, nhưng phải ánh xạ bằng tiêu chí tác động chung. Một tín hiệu kỹ thuật có thể ánh xạ tới nhiều mức khác nhau tùy môi trường, workload và ảnh hưởng thực tế.

### Không ánh xạ một metric sang một severity cố định

Ví dụ CPU trên 90%:

- Một node staging chạy batch có thể chỉ cần ticket.
- Một node production còn nhiều capacity dự phòng có thể cần cảnh báo theo dõi.
- Toàn bộ node phục vụ API thanh toán bị throttling, làm p95 và error ratio tăng, có thể là SEV-2 hoặc SEV-1 tùy phạm vi.

Cùng một metric có thể có ý nghĩa khác nhau. Severity cần dựa trên ngữ cảnh dịch vụ và tác động, không chỉ giá trị ngưỡng.

## 7. Quy trình gán và thay đổi severity

Một quy trình chung giúp tránh tranh luận kéo dài khi sự cố đang diễn ra:

1. **Phát hiện:** alert hoặc báo cáo người dùng tạo tín hiệu ban đầu.
2. **Đánh giá nhanh:** đội trực xác định service, phạm vi, SLI và hành trình bị ảnh hưởng.
3. **Gán mức tạm thời:** chọn mức theo bằng chứng hiện có và ghi rõ điểm chưa chắc chắn.
4. **Chỉ định owner:** đội sở hữu dịch vụ chịu trách nhiệm điều tra; incident commander điều phối khi cần nhiều đội.
5. **Mở rộng điều tra:** kiểm tra các phụ thuộc và xác minh ảnh hưởng liên dịch vụ.
6. **Hiệu chỉnh severity:** tăng hoặc giảm mức khi có bằng chứng mới, ghi rõ lý do và thời điểm.
7. **Cập nhật người nhận:** thông báo cho các đội liên quan theo ma trận định tuyến.
8. **Xác nhận phục hồi:** kiểm tra SLI, dữ liệu mới và phạm vi đã ổn định.
9. **Kết thúc incident:** đóng theo quy trình sau khi các công việc cần thiết hoàn tất.

Severity ban đầu là ước lượng có trách nhiệm, không phải cam kết bất biến. Cần cho phép nâng mức nhanh khi có dấu hiệu tác động lớn hơn và hạ mức khi bằng chứng xác nhận rủi ro đã giảm.

### Ai có quyền quyết định?

Một mô hình trách nhiệm tham khảo:

| Vai trò | Trách nhiệm |
|---|---|
| Primary on-call | Phản ứng ban đầu, xác minh tín hiệu và gán mức tạm thời theo playbook |
| Service owner | Cung cấp ngữ cảnh SLO, hành trình và mức ảnh hưởng của dịch vụ |
| Incident commander | Điều phối nhiều đội, xác nhận severity incident và quyết định escalation |
| Subject matter expert | Đánh giá tín hiệu kỹ thuật và rủi ro của thành phần phụ trách |
| Communications lead | Đảm bảo thông báo nhất quán với severity và trạng thái incident |
| Incident review owner | Rà soát sau sự cố, đề xuất thay đổi tiêu chí nếu có bất đồng |

Tổ chức cần chỉ rõ ai là người có quyền quyết định cuối cùng khi các đội bất đồng. Trong sự cố đang diễn ra, nên có một người điều phối chịu trách nhiệm quyết định tạm thời; không để nhiều đội chờ nhau thống nhất thuật ngữ trong khi tác động tiếp tục tăng.

## 8. Escalation giữa các đội

Escalation không chỉ là gửi thêm một notification. Nó phải làm rõ trách nhiệm và hành động tiếp theo.

Các tình huống nên xem xét escalation:

- Tác động lan sang nhiều region hoặc dịch vụ.
- Hành trình cốt lõi bắt đầu thất bại.
- Error budget đang bị tiêu thụ nhanh hoặc SLO có nguy cơ vi phạm.
- Workaround không còn hiệu quả.
- Có nguy cơ mất hoặc sai dữ liệu.
- Không có owner nhận trách nhiệm trong thời hạn.
- Đội phụ thuộc không thể khôi phục thành phần của mình trong thời gian cho phép.

Ví dụ:

| Điều kiện | Hành động | Người nhận |
|---|---|---|
| SEV-3 chỉ ảnh hưởng một chức năng phụ | Tạo ticket, đội service xử lý | Service owner |
| SEV-2 ảnh hưởng một hành trình quan trọng | Page đội trực và thông báo dependency owner | Primary on-call và đội phụ thuộc |
| SEV-1 ảnh hưởng diện rộng hoặc dữ liệu nghiêm trọng | Kích hoạt incident process, lập bridge và phân công chỉ huy | Incident commander, service owners, các vai trò cần thiết |
| Mức độ tăng do lan vùng | Cập nhật severity và mở rộng phạm vi phối hợp | Các đội region/platform/network liên quan |
| Chưa có người acknowledge | Chuyển cấp theo lịch trực | Secondary on-call hoặc manager on-call |

Thời gian acknowledge và escalation phải được định nghĩa trong chính sách của tổ chức. Không nên sao chép một mốc thời gian từ nơi khác mà không xét khả năng trực, múi giờ và mức khẩn cấp.

## 9. Thống nhất nội dung thông báo và nhãn

Taxonomy chung cần xuất hiện trong alert, incident record, dashboard và notification. Tuy nhiên, không phải mọi hệ thống đều cần dùng cùng một trường label.

Có thể chuẩn hóa các trường như:

- severity: mức alert hoặc mức incident theo định nghĩa được ghi rõ.
- priority: thứ tự xử lý nếu hệ thống có khái niệm riêng.
- service: dịch vụ chịu ảnh hưởng.
- team: đội sở hữu hoặc đội trực nhận.
- environment: production, staging hoặc môi trường khác.
- region: phạm vi địa lý hoặc vùng triển khai.
- incident_id: định danh ổn định do hệ thống incident quản lý.

Ví dụ alert rule có nhãn định tuyến:

    labels:
      severity: page
      service: checkout
      team: checkout-oncall
      environment: production

Trong ví dụ này severity=page mô tả hành động định tuyến của alert. Nó không nhất thiết là SEV-1 của incident. Nếu hệ thống dùng một label chung cho cả hai khái niệm, cần định nghĩa rõ để không nhầm giữa mức khẩn cấp của alert và mức tác động tổng thể.

Thông báo incident nên nêu:

- Severity hiện tại và mức trước đó nếu có thay đổi.
- Bằng chứng tác động và phạm vi.
- Dịch vụ và đội chịu trách nhiệm.
- Hành động tiếp theo.
- Người điều phối hoặc incident ID.
- Thời điểm cập nhật và link dashboard/runbook.

Không gán nhãn critical chỉ vì một metric vượt ngưỡng cao. Hãy để metric mô tả điều kiện; taxonomy severity mô tả tác động và phản ứng.

## 10. Ví dụ hiệu chỉnh giữa các đội: sự cố thanh toán

Một API thanh toán bắt đầu trả 5xx tăng. Đội ứng dụng thấy error ratio 4% trong một region và gán mức SEV-2 tạm thời vì hành trình thanh toán bị suy giảm. Đội database thấy connection pool gần đầy nhưng chưa có lỗi ghi dữ liệu; đội nền tảng thấy node còn đủ capacity. Nếu mỗi đội chỉ dùng mức cục bộ, database có thể xếp cảnh báo medium, platform xếp low và ứng dụng xếp high.

Khi áp dụng rubric chung:

1. **Tác động người dùng:** 4% yêu cầu thanh toán thất bại tại một region.
2. **Hành trình:** thanh toán là chức năng quan trọng.
3. **Phạm vi:** một region, chưa lan rộng.
4. **Workaround:** người dùng có thể thử lại, nhưng chưa có xác nhận tỷ lệ thành công sau retry.
5. **Dữ liệu:** chưa có bằng chứng giao dịch bị mất hoặc ghi sai.
6. **Xu hướng:** connection pool tiếp tục tăng và error budget tiêu thụ nhanh.

Các đội thống nhất SEV-2 tạm thời. Đội ứng dụng giữ vai trò service owner, database điều tra connection pool, platform xác minh capacity và incident commander điều phối. Khi lỗi lan sang region thứ hai và giao dịch không còn workaround, incident commander nâng lên SEV-1, nêu rõ bằng chứng mới và mở rộng người nhận.

Sau khi rollback và database phục hồi, error ratio, latency và giao dịch tổng hợp ổn định qua cửa sổ xác nhận. Severity được hạ theo chính sách; incident vẫn ở trạng thái monitoring cho đến khi backlog được xử lý và các kiểm tra nghiệp vụ hoàn tất.

Điều quan trọng là tất cả đội dùng cùng tiêu chí tác động, dù mỗi đội nhìn thấy một tín hiệu kỹ thuật khác nhau.

## 11. Hiệu chỉnh severity định kỳ giữa các đội

Một taxonomy chỉ có giá trị khi các đội hiểu và áp dụng giống nhau. Nên tổ chức hiệu chỉnh định kỳ bằng các tình huống thực tế hoặc kịch bản mô phỏng.

Quy trình hiệu chỉnh:

1. Chọn một số incident đại diện cho các mức khác nhau.
2. Ẩn severity cuối cùng và yêu cầu đại diện các đội đánh giá độc lập từ bằng chứng.
3. So sánh kết quả, ghi lại tiêu chí gây bất đồng.
4. Xác định định nghĩa nào mơ hồ hoặc thiếu ví dụ.
5. Cập nhật ma trận ánh xạ và playbook.
6. Kiểm tra lại các alert rule, notification và dashboard có dùng taxonomy đó.
7. Đào tạo đội trực mới và kiểm tra lại sau thay đổi tổ chức hoặc dịch vụ.

Có thể theo dõi các chỉ số vận hành:

- Tỷ lệ incident được nâng hoặc hạ severity sau khi có thêm bằng chứng.
- Tỷ lệ bất đồng giữa đội phát hiện và incident commander.
- Thời gian từ alert đầu tiên tới khi có severity thống nhất.
- Thời gian acknowledge và thời gian gọi đúng đội phụ thuộc.
- Số lần escalation không cần thiết hoặc escalation bị bỏ lỡ.
- Tỷ lệ notification thiếu impact, owner hoặc next action.

Các chỉ số này dùng để cải thiện quy trình, không nên biến thành mục tiêu khiến đội ngũ ngại nâng severity khi rủi ro thật sự tăng.

## 12. Kiểm thử taxonomy và quy trình phối hợp

Trước khi áp dụng thang chung, hãy kiểm tra bằng các tình huống:

| Tình huống | Câu hỏi cần thống nhất | Kết quả mong đợi |
|---|---|---|
| CPU cao nhưng SLI bình thường | Có phải incident severity cao không? | Không tự động nâng severity chỉ vì metric cao |
| Một route phụ lỗi, có workaround | Mức độ và cách phản ứng? | Đánh giá theo phạm vi, hành trình và workaround |
| Thanh toán lỗi ở nhiều region | Khi nào nâng mức? | Có tiêu chí chung về phạm vi và tỷ lệ giao dịch |
| Database lag nhưng chưa có lỗi người dùng | Tín hiệu cảnh báo hay incident? | Phân biệt rủi ro sớm với tác động đã xảy ra |
| Có nguy cơ mất dữ liệu | Metric người dùng hiện tại có đủ để quyết định không? | Đánh giá rủi ro dữ liệu theo quy trình chuyên trách |
| Alert từ nhiều đội cùng một nguyên nhân | Ai sở hữu incident? | Liên kết alert vào một incident và chỉ định commander |
| Severity thay đổi | Ai quyết định và ai nhận thông báo? | Quy trình cập nhật, lý do và người nhận rõ |
| Các đội bất đồng | Ai có quyền quyết định tạm thời? | Có incident commander hoặc vai trò được chỉ định |
| Sự cố phục hồi một phần | Có thể đóng incident không? | Chỉ hạ mức theo phạm vi đã xác minh; tiếp tục theo dõi phần còn lỗi |

Sau diễn tập, mỗi đội phải có thể giải thích vì sao một tình huống được xếp ở mức đó và hành động tương ứng là gì. Nếu hai đội có cùng bằng chứng nhưng gán mức rất khác nhau, định nghĩa chung chưa đủ rõ.

## 13. Những sai lầm thường gặp

- **Dùng cùng một từ nhưng khác định nghĩa.** “Critical” của đội này có thể chỉ là metric cao, còn đội khác dùng cho mất dịch vụ trên diện rộng.
- **Nhầm severity với priority.** Công việc cần làm trước không nhất thiết có mức tác động lớn nhất.
- **Gán severity theo metric đơn lẻ.** CPU, memory hoặc số alert không trực tiếp cho biết trải nghiệm người dùng.
- **Đồng nhất alert severity với incident severity.** Một alert cục bộ không đại diện toàn bộ sự cố.
- **Không có người quyết định khi bất đồng.** Các đội tranh luận làm chậm phản ứng.
- **Không cho phép thay đổi mức.** Severity ban đầu bị xem như cố định dù tác động thay đổi.
- **Hạ severity chỉ vì một metric đã tốt hơn.** Có thể còn region, queue hoặc hành trình nghiệp vụ chưa phục hồi.
- **Không nêu bằng chứng.** Mức độ trở thành ý kiến chủ quan và khó hậu kiểm.
- **Không hiệu chỉnh giữa các đội.** Taxonomy trên tài liệu không phản ánh cách trực vận hành thực tế.
- **Dùng escalation như gửi thêm người nhận.** Escalation cần có trách nhiệm và hành động rõ, không chỉ thêm notification.

## 14. Tự kiểm tra

1. Severity khác priority và urgency như thế nào?
2. Vì sao các đội có thể dùng metric riêng nhưng vẫn cần một taxonomy severity chung?
3. Những chiều tác động nào cần xem xét khi gán severity?
4. Alert severity khác incident severity ở điểm nào?
5. Một node CPU 98% nhưng SLI vẫn khỏe có tự động là SEV-1 không? Vì sao?
6. Ai nên có quyền quyết định khi các đội bất đồng về severity?
7. Khi nào cần nâng severity và bằng chứng nào nên xuất hiện trong thông báo?
8. Vì sao cần hiệu chỉnh taxonomy định kỳ bằng incident thực tế?

**Gợi ý trả lời:** Severity mô tả mức tác động, priority là thứ tự xử lý, urgency là mức cần phản ứng nhanh. Các đội có thể quan sát tín hiệu kỹ thuật riêng nhưng cần chung tiêu chí về ảnh hưởng người dùng và dịch vụ để phối hợp. Cần xem phạm vi, hành trình, mức suy giảm, thời gian, workaround, dữ liệu, bảo mật và SLO. Alert severity hướng dẫn phản ứng với điều kiện kỹ thuật; incident severity đánh giá tác động tổng thể. CPU cao không tự động là SEV-1 nếu chưa có ảnh hưởng hoặc rủi ro nghiêm trọng. Cần chỉ định incident commander hoặc vai trò quyết định tạm thời. Nâng mức khi phạm vi, tác động hoặc rủi ro tăng và ghi rõ bằng chứng. Hiệu chỉnh định kỳ giúp phát hiện định nghĩa mơ hồ và giảm khác biệt giữa các đội.

Một thang severity chung giúp các đội chuyển từ cách nhìn metric cục bộ sang đánh giá tác động thống nhất. Khi tiêu chí, quyền quyết định, ánh xạ tín hiệu và cách escalation được ghi rõ, các đội có thể phối hợp nhanh hơn, truyền đạt mức độ chính xác hơn và tập trung nguồn lực vào những sự cố gây ảnh hưởng lớn nhất.
