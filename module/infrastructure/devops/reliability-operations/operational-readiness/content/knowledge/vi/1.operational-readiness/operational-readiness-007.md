# Thời điểm đánh giá từ thiết kế đến phát hành và sau bàn giao

Operational Readiness là quá trình xác nhận một dịch vụ có thể được triển khai, vận hành, hỗ trợ và khôi phục an toàn trong môi trường production. Việc đánh giá cần bắt đầu từ giai đoạn thiết kế, tiếp tục qua xây dựng và kiểm thử, tập trung trước khi phát hành, rồi được lặp lại sau bàn giao khi dịch vụ đi vào vận hành ổn định.

Một buổi Operational Readiness Review (ORR) ở sát ngày phát hành không thể bù đắp những quyết định thiết kế thiếu sót đã tồn tại nhiều tháng. Ngược lại, chỉ đánh giá ở giai đoạn thiết kế cũng chưa đủ: các cam kết về cảnh báo, năng lực, khôi phục hay quy trình ứng phó phải được kiểm chứng bằng hệ thống và bằng chứng thực tế. Vì vậy, mỗi mốc trong vòng đời cần có mục tiêu, bằng chứng và quyết định phù hợp với mức độ rủi ro của dịch vụ.

## Nguyên tắc chọn thời điểm đánh giá

**Đánh giá sớm, xác minh dần.** Ở đầu vòng đời, nhóm xác định yêu cầu vận hành và các giả định quan trọng. Khi có bản triển khai chạy được, nhóm kiểm chứng các giả định bằng thử nghiệm. Trước phát hành, nhóm xác nhận các kiểm soát quan trọng hoạt động trong môi trường gần production. Sau bàn giao, nhóm kiểm tra dịch vụ có tiếp tục đáp ứng mục tiêu khi tải và điều kiện thực tế thay đổi hay không.

**Đánh giá theo rủi ro và mức độ thay đổi.** Dịch vụ xử lý giao dịch quan trọng, dữ liệu nhạy cảm hoặc có yêu cầu sẵn sàng cao cần bằng chứng sâu hơn và nhiều lần diễn tập hơn một công cụ nội bộ ít ảnh hưởng. Một thay đổi nhỏ về giao diện có thể không cần ORR đầy đủ; thay đổi vùng triển khai, cơ sở dữ liệu, mô hình xác thực, nhà cung cấp thiết yếu hoặc cơ chế khôi phục có thể làm mất hiệu lực kết quả đánh giá trước đó.

**Dùng bằng chứng có thể kiểm tra.** Một ô checklist được đánh dấu hoàn thành chưa chứng minh hệ thống sẵn sàng. Bằng chứng có thể là dashboard, truy vấn telemetry, kết quả kiểm thử tải, bản ghi diễn tập khôi phục, cấu hình cảnh báo, lịch trực, runbook đã được thực hành hoặc kết quả triển khai thử. Mỗi bằng chứng cần chỉ rõ phiên bản, thời điểm, người chịu trách nhiệm và giới hạn còn tồn tại.

**Quyết định phải có người chịu trách nhiệm.** Kết quả ORR cần nêu rõ ai chấp nhận rủi ro còn lại, ai xử lý từng việc tồn đọng, thời hạn hoàn thành và điều kiện phải dừng hoặc quay lui. Không dùng điểm tổng hợp để che khuất một thiếu sót nghiêm trọng như không có người trực, không thể khôi phục dữ liệu hoặc không thể phát hiện lỗi ảnh hưởng người dùng.

## Các mốc đánh giá trong vòng đời dịch vụ

| Mốc | Câu hỏi chính | Nội dung cần đánh giá | Kết quả mong đợi |
|---|---|---|---|
| Ý tưởng và yêu cầu | Dịch vụ sẽ được ai vận hành và mức độ quan trọng ra sao? | Chủ sở hữu, người dùng và hành trình quan trọng, phân loại dữ liệu, mức độ ảnh hưởng khi gián đoạn, giờ hỗ trợ, phụ thuộc bên ngoài, yêu cầu phục hồi | Phạm vi vận hành ban đầu, mức độ quan trọng, các yêu cầu SLI/SLO và hỗ trợ cần được làm rõ |
| Thiết kế kiến trúc | Thiết kế có thể vận hành và chịu lỗi theo yêu cầu không? | SLI/SLO dự kiến, mô hình phụ thuộc, giới hạn năng lực, vùng lỗi, bảo mật, sao lưu, khôi phục thảm họa, quan sát hệ thống, triển khai và quay lui | Quyết định thiết kế có ghi nhận rủi ro, giả định, chủ sở hữu và cách kiểm chứng |
| Xây dựng và tích hợp | Các cơ chế vận hành đã được hiện thực chưa? | Instrumentation, log/metric/trace, dashboard, cảnh báo, phân quyền, quản lý bí mật, kiểm thử tự động, runbook, kiểm thử lỗi và tải | Bằng chứng ban đầu cho thấy các cơ chế đã được tích hợp và có thể kiểm thử |
| Kiểm thử tiền production | Hệ thống có hoạt động đúng trong điều kiện gần production không? | Tải và giới hạn tài nguyên, hành vi khi phụ thuộc lỗi, backup/restore, failover, bảo mật, cảnh báo và định tuyến thông báo, quy trình triển khai/quay lui | Kết quả kiểm thử có thể lặp lại; các lỗi nghiêm trọng được xử lý hoặc có quyết định chấp nhận rủi ro rõ ràng |
| Trước phát hành | Có đủ điều kiện để đưa phiên bản cụ thể vào production không? | ORR trên release candidate, lịch trực, liên hệ khẩn cấp, SLO và dashboard, runbook đã xác minh, kế hoạch phát hành, rollback, hỗ trợ người dùng, rủi ro còn lại | Quyết định go/no-go có căn cứ, phạm vi phát hành và điều kiện dừng rõ ràng |
| Sau phát hành và bàn giao | Dịch vụ có vận hành đúng như dự kiến khi có lưu lượng thật không? | Sức khỏe dịch vụ, SLO/error budget, cảnh báo thực tế, sự cố, năng lực, phản hồi hỗ trợ, quyền truy cập và các việc tồn đọng | Bàn giao được xác nhận; giai đoạn theo dõi tăng cường kết thúc khi tiêu chí ổn định đạt được |
| Vận hành thường xuyên | Dịch vụ còn sẵn sàng khi hệ thống và tổ chức thay đổi không? | Xu hướng SLI/SLO, chất lượng cảnh báo, năng lực, chi phí, lỗ hổng, độ mới của runbook, kết quả diễn tập khôi phục, thay đổi nhân sự và phụ thuộc | Kế hoạch cải tiến và lịch đánh giá tiếp theo dựa trên rủi ro thực tế |

### 1. Giai đoạn ý tưởng và xác định yêu cầu

Đây là thời điểm xác định trách nhiệm vận hành trước khi nhóm cam kết một kiến trúc hoặc lịch phát hành. Cần chỉ ra service owner, nhóm phát triển, nhóm vận hành hoặc SRE, đầu mối hỗ trợ người dùng và bên chịu trách nhiệm với từng phụ thuộc quan trọng. Nếu chưa có một nhóm trực tiếp nhận trách nhiệm sau phát hành, đó là khoảng trống cần giải quyết ngay từ đầu.

Nhóm cũng cần mô tả dịch vụ quan trọng với ai, chức năng nào không được phép gián đoạn lâu, hậu quả khi dữ liệu mất hoặc sai lệch, và thời gian có thể chấp nhận để khôi phục. Từ đó mới xác định được mức độ quan trọng, yêu cầu hỗ trợ, mục tiêu SLO, RTO (Recovery Time Objective) và RPO (Recovery Point Objective) phù hợp. Không nên tự đặt một con số SLO hoặc RTO/RPO chỉ vì con số đó phổ biến; các mục tiêu phải xuất phát từ nhu cầu người dùng, tác động kinh doanh, khả năng kỹ thuật và chi phí.

**Cổng đánh giá ở giai đoạn này:** phạm vi dịch vụ, chủ sở hữu, mức độ quan trọng, nhóm người dùng, dữ liệu và phụ thuộc chính đã được nhận diện. Những câu hỏi chưa có câu trả lời được ghi thành giả định hoặc quyết định cần hoàn thành ở giai đoạn thiết kế.

### 2. Giai đoạn thiết kế kiến trúc

Khi kiến trúc còn có thể điều chỉnh, nhóm thực hiện một lượt đánh giá khả năng vận hành. Hãy xem xét điều gì xảy ra khi một instance, vùng triển khai, cơ sở dữ liệu, hàng đợi hoặc dịch vụ bên thứ ba ngừng hoạt động; hệ thống phát hiện lỗi bằng tín hiệu nào; ai nhận cảnh báo; và dịch vụ phục hồi theo cách nào.

Các nội dung cần làm rõ gồm:

- **SLI/SLO:** chọn các chỉ số phản ánh trải nghiệm người dùng, chẳng hạn tỷ lệ yêu cầu thành công, độ trễ hoặc khả năng hoàn thành một luồng nghiệp vụ. Xác định cách đo, cửa sổ đo, mục tiêu và nguồn dữ liệu.
- **Năng lực:** ghi lại giả định về lưu lượng, tăng trưởng, kích thước dữ liệu, giới hạn kết nối, thông lượng phụ thuộc và cách mở rộng. Nêu điểm nghẽn có thể xuất hiện khi tải tăng.
- **Khả năng chịu lỗi:** xác định phạm vi lỗi, hành vi timeout/retry, giới hạn retry, circuit breaker nếu phù hợp, xử lý hàng đợi và nguy cơ một lỗi lan truyền sang thành phần khác.
- **Khả năng quan sát:** xác định log, metric, trace, định danh tương quan và các dashboard cần có để trả lời câu hỏi dịch vụ đang lỗi ở đâu, ảnh hưởng ai và bắt đầu từ khi nào.
- **Bảo mật và dữ liệu:** xác định ranh giới tin cậy, danh tính dịch vụ, quyền tối thiểu, cách lưu và luân chuyển bí mật, lưu giữ dữ liệu, kiểm toán và yêu cầu tuân thủ liên quan.
- **Sao lưu và khôi phục:** xác định dữ liệu nào cần sao lưu, tần suất, nơi lưu, quyền truy cập, cách kiểm tra tính toàn vẹn và cách phục hồi trong giới hạn RTO/RPO.
- **Phát hành:** mô tả chiến lược triển khai, tương thích phiên bản, migration dữ liệu, khả năng canary hoặc rollout theo đợt, và cách quay lui khi phiên bản mới gây lỗi.

Ở mốc này, một số bằng chứng vẫn là thiết kế, sơ đồ hoặc kế hoạch thử nghiệm. Điều quan trọng là mỗi giả định có cách kiểm chứng và người phụ trách trước khi phát hành. Ví dụ, nếu kiến trúc dựa vào khả năng phục hồi của bản sao lưu, kế hoạch phải nêu khi nào sẽ thực hiện một lần restore thực tế.

### 3. Giai đoạn xây dựng và tích hợp

Khi thành phần đã được triển khai trong môi trường phát triển hoặc tích hợp, đánh giá chuyển từ câu hỏi “đã thiết kế chưa?” sang “đã được hiện thực và quan sát được chưa?”. Nhóm kiểm tra ứng dụng có phát ra các tín hiệu đã cam kết, dashboard có thể phân biệt lỗi ứng dụng với lỗi phụ thuộc, và cảnh báo có đủ ngữ cảnh để người trực bắt đầu xử lý hay không.

Runbook nên được viết cùng lúc với chức năng vận hành, thay vì đợi đến ngày phát hành. Với mỗi tình huống thường gặp, runbook cần nêu dấu hiệu nhận biết, mức độ ảnh hưởng, bước chẩn đoán, hành động giảm thiểu, điều kiện rollback hoặc escalation và cách xác minh dịch vụ đã phục hồi. Các lệnh thao tác phải phù hợp với quyền được cấp; thao tác có tác động lớn cần có bước kiểm tra và cơ chế phê duyệt theo quy trình của tổ chức.

Ở giai đoạn tích hợp, nhóm có thể kiểm tra định tuyến cảnh báo trong môi trường thử nghiệm, xác nhận log không làm lộ bí mật, thử các tình huống timeout hoặc mất kết nối, và kiểm tra quy trình triển khai tự động. Nếu chỉ có dashboard nhưng không có cảnh báo đến đúng người, hoặc cảnh báo không có hướng xử lý, cơ chế vận hành vẫn chưa hoàn chỉnh.

### 4. Giai đoạn kiểm thử tiền production

Đây là mốc kiểm chứng các giả định quan trọng bằng môi trường và cấu hình gần với production nhất có thể. Phạm vi kiểm thử phụ thuộc vào rủi ro, nhưng thường cần xem xét tải bình thường, tải đỉnh dự kiến, hành vi khi tải vượt dự kiến, lỗi phụ thuộc, khởi động lại, mất kết nối, failover và khôi phục dữ liệu.

Những kiểm tra có giá trị cao gồm:

- Chạy kiểm thử tải đủ lâu để phát hiện giới hạn tài nguyên, tăng trưởng bộ nhớ, nghẽn kết nối hoặc suy giảm theo thời gian; so sánh kết quả với giả định thiết kế và dự báo lưu lượng.
- Làm hỏng có kiểm soát một phụ thuộc hoặc instance để xác minh timeout, retry, chuyển hướng lưu lượng và cảnh báo hoạt động như dự kiến.
- Thực hiện restore từ bản sao lưu theo quy trình thực tế; đo thời gian phục hồi và xác minh dữ liệu sau phục hồi, thay vì chỉ kiểm tra rằng job backup đã chạy thành công.
- Thử triển khai phiên bản mới và quay lui; kiểm tra cả tương thích schema, migration và dữ liệu đã được ghi trong thời gian triển khai.
- Kích hoạt cảnh báo thử nghiệm để xác nhận đúng người hoặc đúng ca trực nhận được thông báo, có đủ thông tin và biết nơi tìm runbook.
- Xác minh quyền truy cập, cấu hình, bí mật và các kiểm soát bảo mật trên môi trường tương ứng với production.

Không phải mọi thử nghiệm đều cần chạy trên production. Thử nghiệm gây gián đoạn hoặc làm thay đổi dữ liệu phải có môi trường, phạm vi, người giám sát và điều kiện dừng phù hợp. Kết quả cần ghi rõ khác biệt giữa môi trường thử nghiệm và production để người ra quyết định hiểu giới hạn của bằng chứng.

### 5. Trước phát hành: Operational Readiness Review và go/no-go

Trước khi phát hành một release candidate cụ thể, nhóm tổ chức ORR để xem xét trạng thái thực tế của các yêu cầu vận hành. Đây là lúc xác nhận bằng chứng thuộc đúng phiên bản dự kiến phát hành, các đầu mối hỗ trợ đã sẵn sàng và mọi rủi ro còn lại đã được đưa ra trước người có thẩm quyền quyết định.

Một ORR thực tế thường có sự tham gia của service owner, technical lead, đại diện SRE/operations, security, support và release manager khi các vai trò này tồn tại. Người trình bày nên đưa ra bằng chứng và giải thích ngoại lệ; người đánh giá đặt câu hỏi về các tình huống thất bại; người có thẩm quyền quyết định kết quả và điều kiện đi kèm.

Các câu hỏi cốt lõi trước go/no-go:

1. Ai chịu trách nhiệm dịch vụ trong giờ làm việc và ngoài giờ? Lịch trực, escalation và kênh liên lạc đã được xác nhận chưa?
2. SLI/SLO có thể đo được trên production không? Dashboard có thể cho biết mức độ ảnh hưởng và xu hướng tiêu thụ error budget không?
3. Cảnh báo quan trọng có ngưỡng hợp lý, có người nhận và có hành động tiếp theo không? Có cảnh báo nào gây nhiễu hoặc thiếu cảnh báo cho tình huống nghiêm trọng không?
4. Runbook cho các sự cố có khả năng xảy ra đã được người khác ngoài tác giả kiểm tra hoặc thực hành chưa?
5. Kết quả kiểm thử tải, bảo mật, backup/restore và failover có đáp ứng yêu cầu đã thống nhất không? Ngoại lệ có được chấp nhận đúng thẩm quyền không?
6. Kế hoạch phát hành có nêu thứ tự triển khai, cách theo dõi, tiêu chí dừng, người ra quyết định và cách rollback không?
7. Bộ phận hỗ trợ có biết thay đổi nào sắp diễn ra, ảnh hưởng người dùng ra sao và chuyển sự cố đến đâu không?

Kết quả cần được ghi thành quyết định có thể truy vết. Có thể dùng ba trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Ready | Các yêu cầu quan trọng có bằng chứng đạt; chủ sở hữu, hỗ trợ, giám sát và khôi phục đã sẵn sàng | Cho phép phát hành trong phạm vi đã xem xét, tiếp tục theo dõi các điều kiện vận hành |
| Conditionally ready | Còn rủi ro hoặc việc tồn đọng nhưng đã được đánh giá, có người chấp nhận, biện pháp giảm thiểu, thời hạn và điều kiện kiểm soát | Chỉ phát hành theo giới hạn đã thống nhất, ví dụ rollout từng phần hoặc tăng cường giám sát; dừng nếu điều kiện không còn đúng |
| Not ready | Thiếu kiểm soát thiết yếu, bằng chứng không đạt hoặc không có người chịu trách nhiệm cho rủi ro nghiêm trọng | Hoãn phát hành cho đến khi khắc phục và đánh giá lại |

Các tiêu chí chặn phát hành thường bao gồm không có service owner hoặc đầu mối trực, không thể phát hiện lỗi nghiêm trọng, không có cách giảm thiểu hoặc quay lui khi release thất bại, không thể phục hồi dữ liệu quan trọng theo yêu cầu, hoặc còn lỗ hổng nghiêm trọng chưa có biện pháp xử lý được chấp nhận. Danh sách cụ thể phải được xác định theo mức độ quan trọng và chính sách của tổ chức.

Conditional readiness không nên trở thành cách hợp thức hóa mọi thiếu sót. Mỗi ngoại lệ phải có người chấp nhận rủi ro, phạm vi ảnh hưởng, biện pháp bù đắp, ngày hết hạn và tiêu chí đóng. Nếu rủi ro vượt thẩm quyền của nhóm phát hành, quyết định phải được chuyển đến cấp có thẩm quyền. Một quyết định go không làm mất nghĩa vụ xử lý các việc đã cam kết.

### 6. Sau phát hành và trong quá trình bàn giao

Ngay sau phát hành, nhóm cần theo dõi hành vi production để xác nhận các giả định trước đó đúng trong điều kiện thật. Trong giai đoạn này, có thể duy trì một khoảng hypercare với mức theo dõi và khả năng phản hồi cao hơn vận hành thông thường. Thời lượng không cố định; nó phụ thuộc mức độ rủi ro, lưu lượng, độ phức tạp và mức độ ổn định quan sát được.

Nhóm nên kiểm tra tỷ lệ lỗi, độ trễ, lưu lượng, saturation, lỗi phụ thuộc, hàng đợi, SLO và error budget; đồng thời xem cảnh báo có đến đúng người và có tạo ra hành động hữu ích không. Theo dõi cả phản hồi từ bộ phận hỗ trợ và người dùng, vì một hệ thống có metric kỹ thuật bình thường vẫn có thể gặp lỗi nghiệp vụ mà telemetry chưa phản ánh.

Bàn giao chỉ hoàn tất khi bên nhận đã xác nhận quyền truy cập, lịch trực, kênh escalation, dashboard, cảnh báo, runbook, lịch bảo trì, danh sách phụ thuộc và các rủi ro còn tồn tại. Người bàn giao cần nêu rõ những gì đã thay đổi, các thao tác đặc biệt, giới hạn đã biết và các công việc còn mở. Bên nhận phải biết cách thực hiện các tác vụ thiết yếu hoặc biết liên hệ ai khi cần trợ giúp.

Một số điều kiện kết thúc hypercare có thể gồm: không còn lỗi phát hành nghiêm trọng chưa xử lý; các chỉ số chính ổn định trong khoảng quan sát đã thống nhất; cảnh báo và trực vận hành hoạt động; các vấn đề còn lại đã có chủ sở hữu và thời hạn; service owner và nhóm vận hành xác nhận tiếp nhận. Nếu điều kiện xấu đi, nhóm cần kéo dài theo dõi, giảm phạm vi rollout hoặc kích hoạt phương án rollback theo kế hoạch.

### 7. Đánh giá định kỳ khi dịch vụ đã vận hành

Readiness thay đổi theo thời gian. Lưu lượng tăng, kiến trúc thay đổi, nhà cung cấp ngừng hỗ trợ, nhân sự trực thay đổi hoặc runbook trở nên lỗi thời đều có thể khiến một dịch vụ từng sẵn sàng trở nên khó vận hành. Vì vậy, ORR hoặc một lượt kiểm tra tương đương cần được lặp lại theo chu kỳ phù hợp với mức độ quan trọng và tốc độ thay đổi của dịch vụ.

Trong đánh giá định kỳ, nhóm xem lại xu hướng SLI/SLO và error budget, các sự cố và near miss, chất lượng và số lượng cảnh báo, mức sử dụng tài nguyên, dự báo năng lực, lỗ hổng và bản vá, quyền truy cập, trạng thái phụ thuộc, kết quả backup/restore và mức độ cập nhật của runbook. Các phát hiện nên chuyển thành hành động cải tiến có chủ sở hữu, mức ưu tiên và thời hạn.

Không cần đợi đến kỳ đánh giá tiếp theo nếu có sự kiện làm thay đổi rủi ro. Hãy kích hoạt đánh giá lại khi có một trong các thay đổi sau:

- Thay đổi kiến trúc lớn, nền tảng triển khai, vùng địa lý, cơ sở dữ liệu hoặc luồng dữ liệu.
- Thay đổi đáng kể về lưu lượng, mô hình sử dụng, SLO, RTO/RPO hoặc mức độ quan trọng của dịch vụ.
- Thêm, thay thế hoặc loại bỏ một phụ thuộc quan trọng hay nhà cung cấp bên ngoài.
- Thay đổi cơ chế xác thực, phân quyền, mã hóa, lưu giữ dữ liệu hoặc yêu cầu tuân thủ.
- Thay đổi cách trực, nhóm hỗ trợ, chủ sở hữu dịch vụ hoặc quy trình escalation.
- Sự cố nghiêm trọng, lỗi lặp lại, diễn tập thất bại hoặc phát hiện cho thấy kiểm soát hiện tại không hiệu quả.

Đánh giá lại không nhất thiết phải lặp toàn bộ ORR. Phạm vi cần tương ứng với phần thay đổi và các rủi ro bị ảnh hưởng. Tuy nhiên, nếu thay đổi làm mất hiệu lực nhiều bằng chứng cũ, nhóm phải kiểm chứng lại các nội dung liên quan trước khi tiếp tục mở rộng phạm vi phát hành.

## Ví dụ: lập lịch đánh giá cho một dịch vụ API mới

Giả sử một nhóm chuẩn bị phát hành API phục vụ một luồng nghiệp vụ quan trọng. Lịch dưới đây minh họa cách phân bổ đánh giá; các mốc thời gian cần điều chỉnh theo quy mô và quy trình phát hành thực tế.

| Thời điểm minh họa | Hoạt động | Bằng chứng hoặc quyết định |
|---|---|---|
| Khi xác định yêu cầu | Chỉ định service owner, nhóm hỗ trợ, mức độ quan trọng, SLI/SLO và yêu cầu phục hồi | Tài liệu yêu cầu vận hành và danh sách phụ thuộc có chủ sở hữu |
| Khi duyệt kiến trúc | Rà soát vùng lỗi, năng lực, telemetry, bảo mật, backup/restore và chiến lược phát hành | Quyết định kiến trúc, giả định cần kiểm chứng và kế hoạch thử nghiệm |
| Trong quá trình tích hợp | Kiểm tra metric, log, trace, cảnh báo, dashboard và runbook | Bằng chứng tín hiệu được phát ra, cảnh báo được định tuyến và runbook có thể làm theo |
| Trước phát hành khoảng một đến hai tuần | Kiểm thử tải, lỗi phụ thuộc, restore, failover và rollback trên môi trường phù hợp | Kết quả thử nghiệm, sai khác với production và các rủi ro cần xử lý |
| Trước ngày phát hành | Tổ chức ORR cho release candidate; xác nhận lịch trực, hỗ trợ và tiêu chí go/no-go | Biên bản ORR, quyết định, người chấp nhận ngoại lệ và điều kiện dừng |
| Trong và ngay sau rollout | Phát hành theo đợt nếu phù hợp; theo dõi lỗi, độ trễ, SLO và phản hồi hỗ trợ | Quyết định tiếp tục, tạm dừng hoặc rollback dựa trên tín hiệu đã thống nhất |
| Sau giai đoạn hypercare | Xác nhận bàn giao và chuyển việc tồn đọng vào backlog vận hành | Xác nhận tiếp nhận, chủ sở hữu việc tồn đọng và lịch đánh giá tiếp theo |

Ví dụ, nếu sau đợt rollout đầu tiên độ trễ tăng và error budget bị tiêu thụ nhanh hơn ngưỡng đã thống nhất, nhóm không nên tiếp tục mở rộng chỉ vì checklist trước phát hành đã đạt. Release manager phối hợp với service owner và người trực để tạm dừng rollout, xác định nguyên nhân, giảm thiểu hoặc rollback theo kế hoạch. Kết quả thực tế này trở thành đầu vào cho lượt đánh giá tiếp theo.

## Cách tổ chức một lượt ORR có thể hành động

Một lượt ORR nên bắt đầu bằng việc xác định phiên bản, phạm vi phát hành, môi trường, mức độ quan trọng và các thay đổi kể từ lần đánh giá trước. Sau đó, người phụ trách từng lĩnh vực trình bày bằng chứng và các ngoại lệ. Nhóm đánh giá tập trung vào những tình huống có thể gây ảnh hưởng lớn, kiểm tra xem biện pháp kiểm soát có hoạt động và người trực có thể sử dụng chúng hay không.

Biên bản nên đủ ngắn để dễ cập nhật nhưng đủ thông tin để truy vết quyết định. Có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Dịch vụ và phiên bản | Tên dịch vụ, release candidate, môi trường và phạm vi triển khai |
| Thời điểm đánh giá | Ngày đánh giá, người tham gia và vai trò quyết định |
| Yêu cầu | Yêu cầu vận hành hoặc rủi ro đang được xem xét |
| Bằng chứng | Liên kết dashboard, kết quả thử nghiệm, runbook, lịch trực hoặc tài liệu liên quan; ghi phiên bản và thời điểm |
| Kết quả | Đạt, chưa đạt hoặc chưa có đủ bằng chứng; nêu giới hạn nếu có |
| Việc cần làm | Hành động cụ thể, một người chịu trách nhiệm và thời hạn |
| Ngoại lệ | Rủi ro, phạm vi ảnh hưởng, biện pháp giảm thiểu, người chấp nhận và ngày hết hạn |
| Quyết định | Ready, Conditionally ready hoặc Not ready; điều kiện tiếp tục, dừng và đánh giá lại |

Sau cuộc họp, service owner theo dõi các việc đã cam kết và bảo đảm các thay đổi quan trọng được phản ánh vào runbook, dashboard, cảnh báo và tài liệu bàn giao. Nếu một điều kiện phát hành không còn đúng trước thời điểm rollout, quyết định phải được xem xét lại. ORR là một điểm kiểm soát trong vòng đời dịch vụ; trách nhiệm duy trì khả năng vận hành tiếp tục thuộc về đội ngũ sở hữu dịch vụ sau khi cuộc họp kết thúc.

## Những sai lầm thường gặp về thời điểm đánh giá

- **Chỉ làm ORR sát ngày phát hành:** các vấn đề kiến trúc, quyền sở hữu hoặc khôi phục xuất hiện quá muộn, khiến việc sửa chữa tốn kém và dễ làm trễ phát hành. Hãy đưa câu hỏi vận hành vào lúc xác định yêu cầu và duyệt thiết kế.
- **Đánh giá một lần rồi coi là hoàn tất:** bằng chứng có thể lỗi thời sau thay đổi kiến trúc, nhân sự, lưu lượng hoặc phụ thuộc. Cần có đánh giá định kỳ và đánh giá kích hoạt bởi thay đổi.
- **Đồng nhất tài liệu với năng lực thực tế:** có runbook hoặc kế hoạch backup không chứng minh người trực có thể xử lý hoặc dữ liệu có thể phục hồi. Cần thực hành, diễn tập và lưu kết quả.
- **Dùng checklist giống nhau cho mọi dịch vụ:** cách này tạo nhiều thủ tục cho dịch vụ ít rủi ro và có thể bỏ sót yêu cầu riêng của dịch vụ quan trọng. Điều chỉnh độ sâu theo tác động, dữ liệu và mức độ phức tạp.
- **Chấp nhận ngoại lệ không có thời hạn:** rủi ro không có chủ sở hữu hoặc ngày hết hạn thường bị quên sau phát hành. Mọi ngoại lệ cần có người chịu trách nhiệm, biện pháp bù đắp và điều kiện đóng.
- **Kết thúc đánh giá ngay khi triển khai thành công:** một lần deploy thành công chưa chứng minh dịch vụ ổn định hoặc đã được bàn giao. Cần theo dõi production và xác nhận tiếp nhận vận hành.

Đánh giá đúng thời điểm giúp nhóm phát hiện vấn đề khi còn dễ sửa, kiểm chứng năng lực bằng bằng chứng thực tế và đưa ra quyết định phát hành có trách nhiệm. Chu trình chỉ hoàn chỉnh khi kết quả vận hành sau bàn giao quay trở lại cải thiện yêu cầu, thiết kế, kiểm thử và lần đánh giá kế tiếp.
