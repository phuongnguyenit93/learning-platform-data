# Đối chiếu kết quả diễn tập với khoảng thiếu về công cụ, quyền và năng lực

Diễn tập ứng phó sự cố chỉ tạo ra giá trị khi tổ chức chuyển những gì đã quan sát thành quyết định cải thiện cụ thể. Một buổi tabletop có thể cho thấy người tham gia không biết ai được quyền tuyên bố incident; một bài mô phỏng kỹ thuật có thể phát hiện dashboard thiếu dữ liệu, tài khoản on-call không đọc được log hoặc nhóm trực chưa đủ kỹ năng để thực hiện failover. Nếu báo cáo chỉ ghi “diễn tập thành công” hoặc liệt kê lỗi chung chung, các khoảng thiếu đó vẫn tồn tại khi sự cố production xảy ra.

Đối chiếu kết quả diễn tập là quá trình so sánh hành vi và bằng chứng thực tế với mục tiêu, tiêu chí và năng lực đã xác định trước. Sau đó, nhóm phân loại nguyên nhân, đánh giá rủi ro, giao owner và thời hạn khắc phục, rồi kiểm chứng lại. Phân tích cần xem xét đồng thời công cụ, quyền truy cập, kỹ năng, nhân lực, quy trình, thông tin và điều kiện môi trường. Một responder thao tác chậm có thể do chưa quen công cụ, nhưng cũng có thể do dashboard không tìm được, quyền bị thiếu hoặc runbook không nêu điều kiện quyết định. Chỉ quy lỗi cho cá nhân sẽ bỏ lỡ nguyên nhân hệ thống.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kết quả diễn tập là bằng chứng để đánh giá khả năng tổ chức phát hiện, điều phối, giảm tác động và phục hồi dịch vụ. Bài học chỉ được xem là hoàn tất khi khoảng thiếu có mức độ, người chịu trách nhiệm, mốc xử lý và bằng chứng xác minh.

## 1. Mục tiêu của việc đối chiếu sau diễn tập

Việc đối chiếu cần trả lời năm câu hỏi:

1. Diễn tập đã kiểm tra mục tiêu và tình huống nào, trong phạm vi nào?
2. Người tham gia đã thực hiện điều gì, vào thời điểm nào và kết quả thực tế ra sao?
3. Kết quả nào đạt, chưa đạt hoặc chưa đủ bằng chứng để kết luận?
4. Khoảng thiếu nằm ở công cụ, quyền, kỹ năng, nhân lực, quy trình, thông tin hay môi trường?
5. Ai sẽ khắc phục, ưu tiên thế nào và bằng chứng nào chứng minh khoảng thiếu đã được đóng?

Mục tiêu không phải xếp hạng người tham gia. Mục tiêu là xác định hệ thống vận hành có hỗ trợ con người làm đúng việc trong thời gian và giới hạn an toàn hay không.

### Đầu ra cần có

Một vòng đối chiếu có chất lượng thường tạo ra:

- Hồ sơ phạm vi, mục tiêu và tiêu chí thành công của bài diễn tập.
- Timeline sự kiện, quyết định và hành động thực tế.
- Ma trận expected-versus-actual cho từng mục tiêu.
- Danh sách khoảng thiếu có bằng chứng và phân loại nguyên nhân.
- Đánh giá mức độ rủi ro và ảnh hưởng đến readiness.
- Kế hoạch corrective action có owner, deadline và tiêu chí hoàn tất.
- Kết quả retest hoặc kế hoạch kiểm chứng tiếp theo.
- Kết luận về năng lực đã được chứng minh và giới hạn còn chưa kiểm tra.

## 2. Phân biệt loại diễn tập và giới hạn kết luận

Không phải mọi loại diễn tập đều cung cấp cùng loại bằng chứng. Cần ghi rõ loại bài tập trước khi diễn giải kết quả.

| Loại diễn tập | Điều có thể kiểm tra tốt | Giới hạn thường gặp |
|---|---|---|
| Tabletop exercise | Vai trò, quyết định, escalation, thông tin và phối hợp | Không chứng minh lệnh, quyền hoặc công cụ thực sự hoạt động |
| Walkthrough | Người tham gia tìm tài liệu, giải thích thứ tự và điểm quyết định | Có thể chưa thực hiện thao tác thật |
| Functional simulation | Routing, paging, ticket, bridge, dashboard và handoff | Mức giống production phụ thuộc cấu hình mô phỏng |
| Technical drill | Lệnh, quyền, failover, restore, traffic shift hoặc recovery | Chỉ đại diện cho môi trường và tài nguyên đã thử |
| Game day | Năng lực end-to-end trong tình huống có kiểm soát | Có thể không bao phủ mọi failure mode hoặc tải thực tế |
| Live incident review | Bằng chứng từ sự cố thật | Điều kiện sự cố có thể không lặp lại và thiếu một số nhánh kiểm soát |

Ví dụ, tabletop chứng minh IC biết ai cần gọi và cách ra quyết định; nó không chứng minh tài khoản của IC có thể mở incident bridge. Một technical drill chứng minh lệnh failover chạy trong staging; nó không tự chứng minh mọi operator đều có quyền thực hiện trong production.

Kết luận phải giới hạn theo điều đã thực sự thử. Nếu một quyền hoặc công cụ chưa được sử dụng trong bài tập, ghi là “chưa xác minh”, không ghi “đạt”.

## 3. Xác định mục tiêu và tiêu chí trước khi diễn tập

Không thể đối chiếu chính xác nếu mục tiêu ban đầu mơ hồ. Trước buổi diễn tập, xác định outcome mong đợi, điều kiện ban đầu, vai trò, phạm vi, giới hạn an toàn và bằng chứng cần thu.

Mỗi mục tiêu nên có:

- Tình huống kích hoạt và tín hiệu nhận biết.
- Vai trò chịu trách nhiệm.
- Hành động hoặc quyết định cần thực hiện.
- Thời hạn hoặc cadence nếu có yêu cầu.
- Trạng thái cuối cần đạt.
- Bằng chứng xác nhận.
- Điều kiện dừng hoặc escalation.
- Phạm vi không được thử.

Ví dụ mục tiêu “đội phản ứng nhanh” không thể đo được. Mục tiêu cụ thể hơn: “On-call xác nhận alert, mở đúng runbook, phân loại mức độ, gọi IC theo escalation path và ghi nhận owner trong incident record trong thời hạn đã thống nhất.”

### Expected result phải có nguồn

Kết quả mong đợi có thể lấy từ:

- Incident response policy đã phê duyệt.
- SLO, service tier và yêu cầu khôi phục.
- Runbook và service ownership map.
- On-call schedule và escalation policy.
- Access control matrix.
- Recovery objective như RTO/RPO nếu áp dụng.
- Tiêu chí an toàn của game day.
- Yêu cầu hợp đồng hoặc quy định nội bộ.

Không đặt mục tiêu sau khi đã nhìn thấy kết quả để hợp thức hóa một lần diễn tập không đạt. Nếu tiêu chí ban đầu thiếu, ghi nhận đó là khoảng thiếu trong thiết kế exercise hoặc governance.

## 4. Thu thập bằng chứng thực tế trong buổi diễn tập

Bằng chứng phải đủ để người không tham gia có thể hiểu điều gì đã xảy ra và tại sao kết luận được đưa ra.

### Timeline

Ghi các mốc như:

- Thời điểm inject hoặc tín hiệu đầu tiên xuất hiện.
- Thời điểm alert được nhận và xác nhận.
- Thời điểm incident được tuyên bố.
- Thời điểm IC, technical lead và các SME tham gia.
- Thời điểm xác định phạm vi và tác động.
- Thời điểm chọn mitigation và phê duyệt.
- Thời điểm thao tác bắt đầu/kết thúc.
- Thời điểm xác minh phục hồi.
- Thời điểm chuyển sang monitoring và kết thúc diễn tập.

Dùng một timezone thống nhất và lưu cả timestamp nguồn nếu các hệ thống khác nhau. Không suy ra thời gian từ trí nhớ sau buổi diễn tập nếu log hoặc event record có thể cung cấp chính xác hơn.

### Ghi nhận hành vi và quyết định

Với mỗi bước quan trọng, ghi:

- Ai thực hiện hoặc đưa ra quyết định theo vai trò.
- Họ đã xem tín hiệu hoặc tài liệu nào.
- Hành động đã làm và kết quả.
- Thời gian chờ hoặc điểm bị chặn.
- Thông tin còn thiếu.
- Có cần trợ giúp hay workaround không.
- Quyết định nào đã được ghi vào incident record.
- Có vi phạm phạm vi hoặc điều kiện dừng không.

Ghi nhận quan sát cụ thể. “Nhóm phối hợp kém” không phải bằng chứng. “Support chuyển ticket đến Platform queue lúc 10:12 nhưng không có người nhận; đến 10:27 IC mới gọi được primary on-call từ contact list cũ” là một quan sát có thể điều tra.

### Nguồn bằng chứng

Có thể dùng:

- Pager/notification delivery record.
- Ticket và incident timeline.
- Incident bridge attendance và decision log.
- Audit log của IAM hoặc privileged access.
- Dashboard, alert history, logs và traces.
- Command output đã làm sạch.
- Runbook revision và link được mở.
- Recording hoặc observer notes theo policy.
- Kết quả synthetic transaction, restore verification hoặc failover check.

Chỉ thu thập dữ liệu cần thiết. Không đưa credential, token hoặc dữ liệu khách hàng thật vào report diễn tập.

## 5. So sánh expected với actual

Dùng một ma trận chung để tránh kết luận dựa trên cảm nhận.

| Thành phần | Expected | Actual | Bằng chứng | Kết luận |
|---|---|---|---|---|
| Phát hiện | Alert đến đúng primary on-call trong thời hạn | Alert đến chậm hoặc không đến | Pager event và timestamp | Đạt / một phần / không đạt / chưa thử |
| Tuyên bố incident | Đúng vai trò kích hoạt theo policy | Người tham gia chờ manager không có trong quy trình | Incident timeline | ... |
| Công cụ | Bridge và dashboard mở được | Dashboard thiếu quyền hoặc dữ liệu | Screenshot đã làm sạch, access log | ... |
| Quyền | Operator có quyền tối thiểu để thực hiện bước được giao | Permission denied ở bước xác minh | IAM audit, role mapping | ... |
| Kỹ năng | Responder thực hiện triage theo runbook | Không nhận ra dấu hiệu dependency saturation | Observer note, runbook step | ... |
| Phục hồi | Xác minh chức năng và SLI sau mitigation | Chỉ kiểm tra process health | Synthetic check và metric | ... |

### Bốn trạng thái kết luận

- **Đạt:** tiêu chí được đáp ứng và có bằng chứng phù hợp.
- **Đạt một phần:** một phần outcome đạt, nhưng còn điều kiện hoặc bước chưa hoàn tất.
- **Không đạt:** actual không đáp ứng expected hoặc có hành vi không an toàn.
- **Chưa xác minh:** thiếu dữ liệu, chưa thử hoặc môi trường không hỗ trợ kết luận.

Không gộp “chưa xác minh” vào “đạt”. Cũng không kết luận “không đạt” nếu nguyên nhân thực tế là exercise controller không inject đúng tình huống hoặc môi trường test bị lỗi ngoài phạm vi; hãy ghi đúng loại blocker.

## 6. Phân loại khoảng thiếu

Một khoảng thiếu (gap) là chênh lệch có ý nghĩa giữa năng lực cần có và năng lực đã chứng minh. Phân loại ban đầu giúp tìm đúng owner và chọn cách khắc phục.

| Nhóm gap | Dấu hiệu | Ví dụ |
|---|---|---|
| Công cụ | Công cụ thiếu, lỗi, khó tìm hoặc không tích hợp | Paging không đến, dashboard thiếu service, bridge không có quyền truy cập |
| Quyền truy cập | Role, scope, approval hoặc credential không đáp ứng | On-call đọc được log nhưng không xem được deployment history |
| Kỹ năng/năng lực | Người thực hiện chưa có kiến thức hoặc kinh nghiệm cần thiết | Không phân biệt được lỗi dependency với lỗi ứng dụng |
| Nhân lực/coverage | Thiếu người, thiếu vai trò thay thế hoặc tải đồng thời vượt khả năng | Một SME duy nhất xử lý nhiều service cùng lúc |
| Quy trình/điều phối | Ownership, decision right, escalation hoặc handoff không rõ | Không ai được chỉ định làm IC ngoài giờ |
| Thông tin/tài liệu | Runbook, contact list, topology hoặc tiêu chí không đầy đủ | Runbook trỏ đến dashboard cũ |
| Môi trường/độ trung thực | Môi trường thử không giống điều kiện cần kiểm tra | Staging không có IAM policy hoặc dependency tương đương |
| Phụ thuộc bên ngoài | Vendor hoặc nhóm khác không đáp ứng đường hỗ trợ | Không có kênh escalation khẩn cấp với provider |

Một gap có thể thuộc nhiều nhóm. Ví dụ operator không thể chạy failover vì thiếu quyền, nhưng quy trình cũng không nói ai phê duyệt. Ghi cả hai nguyên nhân và tách action nếu cần owner khác nhau.

## 7. Đối chiếu khoảng thiếu về công cụ

Công cụ ứng phó sự cố gồm hệ thống paging, incident management, chat/bridge, observability, deployment, feature flag, backup/restore, access broker, ticketing và communication channel.

### Những câu hỏi cần kiểm tra

- Alert có đến đúng người, đúng lịch và có fallback không?
- Người trực có mở được dashboard, log, trace và service catalog không?
- Các dashboard có đúng service, environment, region và version không?
- Có thể tìm bằng request ID, trace ID, incident ID hoặc correlation ID không?
- Incident bridge có thể mở và mời đúng responder không?
- Ticket/incident tool có ghi owner, severity, timeline và decision không?
- Tool triển khai, rollback, failover hoặc restore có sẵn và hoạt động không?
- Có thể xác minh kết quả sau thao tác bằng telemetry độc lập không?
- Khi một tool lỗi, có phương án dự phòng và người quản lý không?

### Phân biệt thiếu công cụ và thiếu khả năng sử dụng

Nếu tool không có tính năng cần thiết, đó là capability gap của tool. Nếu tính năng có nhưng người dùng không biết vị trí hoặc cách sử dụng, có thể là usability hoặc training gap. Nếu tool hoạt động nhưng account không có quyền, phân loại vào access gap. Những nhóm này có thể cùng tồn tại nhưng cách xử lý khác nhau.

### Đánh giá mức độ quan trọng

Không phải công cụ nào cũng phải được thay thế ngay. Ưu tiên tool có ảnh hưởng đến phát hiện, quyết định an toàn, khôi phục và xác minh. Một dashboard trang trí có thể là cải tiến thấp; pager không có fallback cho SEV-1 là khoảng thiếu nghiêm trọng.

## 8. Đối chiếu khoảng thiếu về quyền truy cập

Quyền phải cho phép người được giao hoàn thành nhiệm vụ trong phạm vi an toàn. Có quá ít quyền khiến response bị chặn; có quá nhiều quyền làm tăng blast radius và rủi ro lạm dụng.

### Kiểm tra theo từng thao tác

Với mỗi bước, ghi:

- Vai trò thực hiện.
- Resource và environment đích.
- Hành động cần quyền: read, acknowledge, execute, approve, deploy, failover, restore hay export.
- Role/group hiện có.
- Kết quả kiểm tra quyền trong diễn tập.
- Cơ chế cấp quyền JIT hoặc break-glass.
- Approver và audit requirement.
- Cách thu hồi hoặc hết hạn quyền.

Ví dụ, operator cần xem deployment history và pod events để triage nhưng bị từ chối. Đây có thể là read permission gap, không phải lý do để cấp cluster-admin. Hãy xác định đúng resource và action tối thiểu cần thiết.

### Các câu hỏi kiểm chứng

- Quyền có được cấp trước khi bắt đầu ca trực hoặc có thể lấy kịp thời không?
- Người trực có dùng danh tính cá nhân hay tài khoản dùng chung?
- Quyền có khác nhau giữa staging và production không?
- Quyền khẩn cấp có owner, approval, audit và expiry không?
- Có người phê duyệt sẵn sàng ngoài giờ không?
- Có thể thực hiện thao tác an toàn mà không cần quyền rộng hơn yêu cầu không?
- Quyền đã cấp có được review và thu hồi sau incident không?

### Không xử lý gap bằng cách cấp quyền rộng

Nếu một thao tác bị chặn, trước tiên xác định policy và role design. Có thể cần một permission cụ thể, workflow approval nhanh hơn hoặc một operator chuyên trách. Cấp quyền admin lâu dài để tránh chậm trong diễn tập có thể tạo ra rủi ro lớn hơn chính khoảng thiếu ban đầu.

## 9. Đối chiếu kỹ năng và năng lực chuyên môn

Kỹ năng cần thiết không chỉ là biết chạy lệnh. Incident response đòi hỏi nhận diện tín hiệu, xây dựng giả thuyết, ra quyết định trong điều kiện thiếu thông tin, phối hợp và xác minh kết quả.

### Nhóm năng lực thường cần

- Phân loại alert và đánh giá mức độ tác động.
- Đọc metric, log, trace và liên hệ các tín hiệu.
- Hiểu kiến trúc, dependency và failure mode của service.
- Sử dụng runbook và nhận ra điều kiện dừng.
- Thực hiện mitigation, rollback, failover hoặc restore theo quyền.
- Kiểm tra tính toàn vẹn dữ liệu và duplicate side effect.
- Điều phối incident, ghi decision log và handoff.
- Giao tiếp trạng thái rõ ràng với support, business và người dùng.
- Nhận diện security/privacy signal và chuyển đúng quy trình.
- Xác minh phục hồi và theo dõi sau mitigation.

### Phân biệt kỹ năng cá nhân với thiếu tài liệu

Nếu nhiều người có kinh nghiệm tương đương cùng mắc một lỗi tại một bước, khả năng cao có vấn đề trong công cụ, quy trình hoặc tài liệu. Nếu một nhóm người mới gặp khó nhưng người đã được đào tạo thực hiện tốt, có thể cần onboarding hoặc mentoring. Tuy nhiên, không kết luận training gap trước khi kiểm tra runbook, quyền và độ rõ của tình huống.

### Skill matrix

Có thể dùng mức năng lực thống nhất, ví dụ:

| Mức | Mô tả |
|---|---|
| 0 – Chưa được đào tạo | Chưa được giới thiệu nhiệm vụ hoặc chưa có quyền thực hiện |
| 1 – Nhận biết | Hiểu mục tiêu, nhận diện tín hiệu và biết gọi đúng owner |
| 2 – Có hướng dẫn | Thực hiện được theo runbook với hỗ trợ |
| 3 – Độc lập | Thực hiện đúng nhiệm vụ và xác minh kết quả |
| 4 – Hướng dẫn/điều phối | Có thể xử lý tình huống phức tạp, hướng dẫn người khác hoặc chỉ huy theo vai trò |

Skill matrix cần gắn với nhiệm vụ cụ thể, không gắn nhãn chung chung cho một cá nhân. Một người có thể độc lập xử lý application rollback nhưng chưa đủ năng lực thực hiện database failover.

## 10. Đối chiếu nhân lực, coverage và khả năng xử lý đồng thời

Một buổi diễn tập với một incident đơn lẻ có thể che giấu vấn đề thiếu nhân lực. Trong production, nhiều alert có thể đến cùng lúc, một SME có thể đã tham gia incident khác và ca trực có thể kéo dài qua nhiều giờ.

Kiểm tra:

- Primary và secondary on-call có hoạt động không?
- Có người thay thế cho vai trò IC, technical lead và communications không?
- Một người có đang nắm quá nhiều service hoặc quyền quyết định không?
- Có thể xử lý hai incident độc lập đồng thời không?
- Có người chịu trách nhiệm support/user communication trong khi kỹ sư điều tra không?
- Ca trực kéo dài có kế hoạch relief và handoff không?
- SME và vendor có coverage ngoài giờ không?
- Có thể duy trì response nếu một người không liên lạc được không?

### Single point of failure về con người

Nếu chỉ một cá nhân biết cách restore database hoặc truy cập hệ thống legacy, đây là bus-factor risk. Ghi rõ kỹ năng, quyền hoặc tri thức nào chỉ tập trung ở người đó; action có thể gồm cross-training, runbook, quyền thay thế và diễn tập với người thứ hai.

### Kiểm thử tải phối hợp

Có thể inject hai tình huống có mức độ khác nhau để quan sát ưu tiên và phân công. Không nhất thiết tạo sự cố thật; có thể dùng tabletop hoặc simulation. Cần xem nhóm có giữ được incident owner, cập nhật người dùng và ghi quyết định khi responder bị chia tải không.

## 11. Đối chiếu quy trình, ownership và quyền quyết định

Nhiều thất bại trong diễn tập không phải lỗi kỹ thuật. Người tham gia có thể chờ phê duyệt vì không rõ ai được quyền rollback, ai tuyên bố SEV-1 hoặc ai quyết định failover.

Kiểm tra:

- Ai được tuyên bố và nâng/hạ severity?
- Ai kích hoạt incident bridge và gọi thêm responder?
- Ai phê duyệt hành động có blast radius lớn?
- Ai quyết định dừng rollout, chuyển traffic hoặc failover?
- Ai giữ ownership khi ticket chuyển nhóm?
- Ai phát hành thông báo người dùng?
- Ai quyết định incident chuyển sang monitoring/resolved?
- Ai theo dõi corrective action sau diễn tập?

### Decision latency

Đo thời gian từ lúc có đủ thông tin để ra quyết định đến lúc quyết định được đưa ra. Nếu chậm, phân tích lý do: thiếu dữ kiện, quyền quyết định không rõ, approver không sẵn sàng hay công cụ không hỗ trợ.

Không phải quyết định nào cũng cần thêm approval. Một số hành động khẩn cấp có thể được pre-authorize trong runbook với giới hạn cụ thể. Cần xác định rõ hành động nào được phép tự thực hiện và hành động nào cần phê duyệt.

## 12. Đối chiếu runbook, contact map và thông tin vận hành

Thông tin sai hoặc không tìm thấy có thể làm vô hiệu một quy trình dù công cụ và người thực hiện đều sẵn sàng.

Kiểm tra:

- Runbook có đúng service, version và môi trường không?
- Link dashboard, alert và ticket template còn hoạt động không?
- Contact tree và on-call schedule có đúng người không?
- Service ownership và dependency map có cập nhật không?
- Threshold, command, placeholder và output mong đợi có rõ không?
- Có nhánh xử lý khi tool hoặc dependency không sẵn sàng không?
- Có tiêu chí xác minh phục hồi, RTO/RPO và data reconciliation không?
- Tài liệu có phân biệt known facts, hypotheses và assumptions không?

Nếu người tham gia tìm sai runbook vì search result hiển thị nhiều bản cũ, đây là vấn đề quản lý tài liệu và discoverability. Nếu runbook không có nhánh escalation khi primary on-call không phản hồi, đó là quy trình thiếu.

## 13. Đối chiếu môi trường và độ trung thực của diễn tập

Môi trường mô phỏng có thể không phản ánh đầy đủ production. Một bài tập thành công trong staging có thể chưa kiểm tra được IAM, network segmentation, dữ liệu, tải, quota hoặc dependency thực tế.

Ghi rõ khác biệt giữa môi trường diễn tập và production:

- IAM role và approval path.
- Network route, firewall, DNS và certificate.
- Số lượng node, replica, partition và capacity.
- Data volume, schema version và traffic profile.
- Monitoring, alert routing và retention.
- Vendor integration và rate limit.
- Deployment/rollback mechanism.
- Backup storage, restore target và encryption key.
- Quy trình change freeze hoặc maintenance window.

### Đánh dấu giới hạn bằng chứng

Nếu không thể dùng production permission, có thể kiểm tra role mapping trong staging và review policy. Nhưng kết luận phải ghi rõ production execution chưa được thử. Nếu vendor không tham gia, ghi vendor escalation chưa được diễn tập. Không nâng mức readiness chỉ dựa trên một môi trường dễ hơn đáng kể.

## 14. Phân biệt gap hệ thống với lỗi thiết kế bài tập

Không phải mọi điểm vướng đều chứng minh dịch vụ thiếu năng lực. Có thể exercise được thiết kế sai hoặc inject không phù hợp.

Ví dụ:

- Alert không được gửi vì controller quên bật notification test.
- Người tham gia không thể truy cập dashboard vì test account bị cấu hình sai ngoài role được giao.
- Scenario cung cấp hai dữ kiện mâu thuẫn không có trong failure mode thực tế.
- Exercise dừng trước bước recovery nên chưa có cơ hội kiểm tra xác minh.
- Mục tiêu yêu cầu một SLA chưa được tổ chức phê duyệt.
- Một dependency bị mô phỏng theo cách không đại diện cho production.

Ghi riêng exercise defect và operational gap. Nếu bài tập không đủ điều kiện kiểm tra một mục tiêu, kết luận là chưa xác minh và thiết kế lại bài tập. Không dùng lỗi của exercise để kết luận operator yếu hoặc service không sẵn sàng.

## 15. Đánh giá chất lượng bằng chứng

Mỗi gap nên có bằng chứng có thể kiểm tra lại. Mức độ tin cậy của kết luận phụ thuộc chất lượng nguồn.

| Mức bằng chứng | Đặc điểm | Ví dụ |
|---|---|---|
| Mạnh | Log/audit/timestamp hoặc kết quả đo trực tiếp, có thể tái dựng | IAM audit ghi AccessDenied lúc thực hiện bước runbook |
| Khá | Observer note chi tiết, có timestamp và người xác nhận | Ghi nhận IC không tìm được escalation contact trong 6 phút |
| Hạn chế | Hồi tưởng sau buổi tập hoặc nhận định chung | “Có vẻ mọi người không rõ vai trò” |
| Chưa đủ | Không có dữ liệu hoặc nguồn mâu thuẫn | Không biết alert có đến hay người nhận bỏ lỡ |

Một finding quan trọng không nên chỉ dựa trên nhận xét chung. Bổ sung log, event, screenshot đã làm sạch hoặc lần thử lặp lại khi phù hợp.

### Bảo vệ bằng chứng

- Ghi nguồn, thời gian, môi trường và phiên bản.
- Giữ liên kết đến artifact trong nơi có kiểm soát quyền.
- Redact secret và dữ liệu cá nhân.
- Không sửa log gốc để làm báo cáo đẹp hơn.
- Phân biệt dữ kiện, diễn giải và giả thuyết.
- Ghi rõ nếu có khoảng trống hoặc sai lệch timestamp.

## 16. Phân tích nguyên nhân gốc của khoảng thiếu

Không dừng ở mô tả triệu chứng. Hỏi vì sao khoảng thiếu xuất hiện và điều kiện nào khiến nó không được phát hiện trước diễn tập.

Một chuỗi phân tích đơn giản:

1. **Observed:** điều gì đã xảy ra?
2. **Expected:** điều gì đáng lẽ phải xảy ra?
3. **Immediate cause:** điều gì trực tiếp ngăn outcome?
4. **Contributing conditions:** công cụ, quyền, thông tin hoặc phối hợp nào góp phần?
5. **Systemic cause:** vì sao thiết kế, review hoặc vận hành hiện tại cho phép gap tồn tại?
6. **Detection opportunity:** vì sao các kiểm tra trước đây không phát hiện?
7. **Corrective action:** thay đổi nào ngăn tái diễn và cách chứng minh?

Ví dụ: responder không thể mở dashboard. Nguyên nhân trực tiếp là AccessDenied. Phân tích sâu hơn cho thấy role on-call được tạo từ template cũ, quyền dashboard không nằm trong access review, và onboarding chỉ kiểm tra đăng nhập pager. Action không nên chỉ là “nhắc responder đăng nhập trước”; cần sửa role template, kiểm thử quyền và thêm dashboard access vào readiness checklist.

### Tránh quy lỗi cá nhân

Câu hỏi “ai làm sai?” thường không giúp tìm nguyên nhân hệ thống. Hãy hỏi “điều kiện nào khiến hành động đó trở thành lựa chọn hợp lý tại thời điểm ấy?” Nếu người trực phải tự đoán vì runbook thiếu nhánh, cần sửa runbook và cơ chế review.

## 17. Phân loại mức độ nghiêm trọng và ảnh hưởng đến readiness

Không phải gap nào cũng có cùng tác động. Đánh giá theo khả năng gây thất bại trong response và mức độ hậu quả.

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Critical | Có thể khiến incident nghiêm trọng không được phát hiện/khống chế, gây mất dữ liệu hoặc hành động nguy hiểm | Không có ai nhận SEV-1 ngoài giờ; không thể khôi phục backup quan trọng |
| High | Có thể làm response chậm đáng kể hoặc ngăn một capability quan trọng | Primary/secondary paging không hoạt động; không có quyền thực hiện mitigation đã phê duyệt |
| Medium | Gây chậm, nhầm lẫn hoặc cần workaround nhưng vẫn có đường xử lý an toàn | Dashboard thiếu bộ lọc; handoff template thiếu một trường |
| Low | Tác động nhỏ, không ảnh hưởng mục tiêu trọng yếu | Nhãn hoặc định dạng báo cáo chưa nhất quán |

### Xem xét các chiều rủi ro

- Mức độ ảnh hưởng nếu gap xuất hiện trong production.
- Khả năng xảy ra trong điều kiện vận hành bình thường.
- Thời gian phát hiện và thời gian khắc phục.
- Có workaround an toàn hay không.
- Phạm vi service, tenant, region hoặc dữ liệu.
- Mức độ phụ thuộc vào một cá nhân hoặc nhà cung cấp.
- Chất lượng bằng chứng và độ tin cậy của kết luận.

Không dùng một điểm tổng hợp duy nhất để che lấp một gap Critical. Một capability thiết yếu chưa được chứng minh có thể chặn readiness dù các mục khác đạt.

### Liên kết với quyết định go-live

- Gap Critical thường yêu cầu dừng go-live hoặc giới hạn rollout cho đến khi có biện pháp đã được kiểm chứng.
- Gap High cần được khắc phục trước go-live hoặc có quyết định chấp nhận rủi ro đúng thẩm quyền, kèm guardrail và thời hạn.
- Gap Medium/Low có thể đưa vào kế hoạch sau go-live nếu có owner, deadline và cách theo dõi.
- “Chưa xác minh” ở capability trọng yếu cần được xử lý như bất định có rủi ro, không tự động xem là pass.

Quyết định cuối thuộc authority của tổ chức. Báo cáo diễn tập cung cấp bằng chứng và khuyến nghị, không tự thay thế người có quyền chấp nhận rủi ro.

## 18. Ưu tiên corrective action

Một action tốt xử lý nguyên nhân và có thể kiểm chứng. “Cải thiện đào tạo” hoặc “cập nhật dashboard” quá chung nếu không nói rõ đối tượng, kết quả và bằng chứng.

Ưu tiên theo:

- Mức độ hậu quả nếu gap xuất hiện.
- Khả năng xảy ra và tần suất điều kiện liên quan.
- Capability có phải critical path của incident không.
- Có workaround an toàn không.
- Số service hoặc nhóm phụ thuộc vào gap.
- Thời gian cần để khắc phục.
- Mức độ tin cậy của bằng chứng.

### Thứ tự xử lý thường dùng

1. Khắc phục rủi ro an toàn và điểm có thể gây mất dữ liệu hoặc thao tác sai.
2. Khôi phục khả năng phát hiện, paging, ownership và incident command.
3. Bổ sung quyền tối thiểu và công cụ cần cho mitigation/recovery.
4. Cập nhật runbook, contact map và decision path.
5. Đào tạo, cross-training và tăng coverage.
6. Cải thiện dashboard, automation và usability.
7. Chuẩn hóa báo cáo, tài liệu và các cải tiến ít ảnh hưởng.

Thứ tự thực tế phụ thuộc risk assessment; một thiếu hụt kỹ năng ở bước restore có thể nghiêm trọng hơn một thiếu hụt dashboard.

## 19. Lập corrective action register

Mỗi gap cần có một record để theo dõi từ phát hiện đến đóng.

Các trường khuyến nghị:

| Trường | Ý nghĩa |
|---|---|
| Gap ID | Mã duy nhất để tham chiếu |
| Exercise/scenario | Bài diễn tập và nhánh đã phát hiện |
| Expected/actual | Chênh lệch quan sát được |
| Evidence | Log, audit, note hoặc artifact |
| Category | Tool, access, skill, staffing, process, information, environment, vendor |
| Severity | Critical/High/Medium/Low |
| Root cause | Nguyên nhân trực tiếp và nguyên nhân hệ thống |
| Risk/impact | Hậu quả nếu chưa khắc phục |
| Action | Thay đổi cụ thể cần thực hiện |
| Owner | Một cá nhân/vai trò chịu trách nhiệm |
| Due date | Thời hạn và mốc trung gian |
| Dependency | Nhóm, vendor hoặc thay đổi cần phối hợp |
| Acceptance criteria | Bằng chứng nào chứng minh action hoàn tất |
| Retest plan | Kịch bản và người xác minh |
| Status | Open, in progress, blocked, ready for retest, verified, accepted risk |
| Risk approver | Người có thẩm quyền nếu chấp nhận rủi ro |

### Ví dụ action có thể kiểm chứng

- Mơ hồ: “Cải thiện quyền cho on-call.”
- Cụ thể: “IAM owner cập nhật role OnCall-OrderService để cho phép read-only access đến deployment history và pod events của namespace được chỉ định; không cấp quyền sửa resource. Acceptance: hai tài khoản primary/secondary thử truy cập trong staging, audit ghi đúng principal và thao tác, sau đó reviewer xác nhận policy scope.”

Một action có thể chia thành nhiều task, nhưng cần một owner accountable và một acceptance criterion rõ.

## 20. Theo dõi owner, deadline và dependency

Action register chỉ có tác dụng khi được review định kỳ. Mỗi action cần owner có quyền điều phối nguồn lực và deadline phù hợp với risk.

Quy tắc vận hành:

- Một action có một accountable owner; có thể có nhiều contributor.
- Deadline gắn với ngày go-live hoặc thời hạn chấp nhận rủi ro.
- Action bị block phải nêu blocker, owner phụ thuộc và quyết định cần có.
- Thay đổi deadline cần lý do và người phê duyệt.
- Gap Critical/High phải được đưa vào readiness review cho đến khi đóng hoặc có quyết định rủi ro hợp lệ.
- Action quá hạn phải được escalation theo governance.
- Bằng chứng hoàn tất phải được gắn vào đúng Gap ID.
- Không đóng action chỉ vì task ticket ở trạng thái Done nếu acceptance chưa được kiểm tra.

### Khi chấp nhận rủi ro

Risk acceptance cần ghi:

- Mô tả gap và hậu quả có thể xảy ra.
- Lý do chưa khắc phục trước go-live.
- Workaround hoặc guardrail tạm thời.
- Phạm vi service/tenant/region bị ảnh hưởng.
- Thời hạn chấp nhận và ngày review lại.
- Người có thẩm quyền chấp nhận.
- Trigger buộc phải dừng rollout hoặc kích hoạt biện pháp bổ sung.

Chấp nhận rủi ro không làm gap biến mất. Nó chỉ ghi nhận quyết định có trách nhiệm trong một khoảng thời gian và phạm vi cụ thể.

## 21. Kiểm chứng lại sau khắc phục

Action chỉ được đóng khi có bằng chứng rằng nguyên nhân đã được xử lý và outcome mong đợi đã đạt.

### Chọn mức retest

- **Targeted retest:** phù hợp với thay đổi nhỏ, phạm vi rõ, ví dụ sửa role permission hoặc link dashboard.
- **Partial scenario rerun:** dùng khi thay đổi ảnh hưởng một đoạn quy trình, ví dụ paging-to-incident handoff.
- **Full exercise rerun:** cần khi thay đổi lớn, thay đổi decision path, incident command hoặc nhiều capability phụ thuộc nhau.
- **Regression exercise:** kiểm tra action mới không làm hỏng capability đã đạt trước đó.

Người retest nên độc lập với owner thực hiện thay đổi khi rủi ro yêu cầu. Cần thử đúng role, môi trường và điều kiện liên quan.

### Acceptance criteria

Ví dụ cho gap paging:

- Alert được gửi đến primary theo lịch thử.
- Nếu primary không acknowledge trong khoảng thời gian policy quy định, secondary được gọi.
- Người nhận có thể mở đúng incident record.
- Audit và timestamp khớp với expected.
- Không có notification bị gửi nhầm đến người không liên quan.
- Test được lặp lại với primary unavailable.

Ví dụ cho gap quyền:

- Role được cấp đúng resource/action cần thiết.
- Người dùng được phép thực hiện thao tác read-only cần thiết.
- Hành động ngoài scope bị từ chối.
- JIT/break-glass có expiry và audit.
- Không phát sinh quyền rộng không cần thiết.

### Kết quả retest

Ghi rõ:

- Phiên bản tool, role, runbook hoặc cấu hình mới.
- Người thực hiện và người quan sát.
- Scenario và phạm vi.
- Kết quả từng acceptance criterion.
- Evidence link.
- Finding còn mở hoặc regression mới.
- Kết luận verified/partial/failed.

Nếu retest không đạt, mở lại action hoặc tạo gap liên quan. Không ghi verified chỉ vì thay đổi đã được triển khai.

## 22. Đánh giá năng lực theo mức độ chứng minh

Một readiness report hữu ích phân biệt những gì đã chứng minh với những gì chỉ được giả định.

Có thể dùng các trạng thái cho từng capability:

- **Not defined:** chưa có yêu cầu hoặc owner.
- **Defined:** đã có policy, quy trình hoặc thiết kế.
- **Available:** tool, quyền hoặc nhân lực đã được cấu hình.
- **Exercised:** đã thực hiện trong một kịch bản có kiểm soát.
- **Verified:** kết quả đạt acceptance criteria và có bằng chứng.
- **Sustained:** đã được kiểm tra lặp lại hoặc vận hành ổn định qua nhiều ca/điều kiện.

Không phải mọi capability đều cần cùng mức. Ví dụ, contact list có thể được verified bằng cách gọi thử; kỹ năng restore dữ liệu có thể cần technical drill; năng lực duy trì on-call có thể cần xem lịch trực, backup coverage và diễn tập đồng thời.

Không coi “Defined” là “Verified”. Một tài liệu tồn tại không chứng minh operator có thể sử dụng; một role được khai báo không chứng minh access thực tế hoạt động.

## 23. Ví dụ: diễn tập queue backlog phát hiện thiếu công cụ, quyền và kỹ năng

Một dịch vụ xử lý đơn hàng có queue event. Kịch bản diễn tập: consumer processing rate giảm, oldest message age tăng và một dependency database bắt đầu throttling. Mục tiêu là phát hiện, điều phối, giảm tác động và xác minh phục hồi.

### Kết quả quan sát

- Alert đến primary on-call nhưng dashboard link mở ra trang tổng quan không có filter theo consumer group.
- Secondary nhận paging sau escalation nhưng không có quyền đọc deployment history.
- Responder tăng concurrency trước khi kiểm tra database connection pool, làm throttling nặng hơn trong môi trường test.
- Support không biết incident đã được tuyên bố và tiếp tục mở các case riêng.
- IC được chỉ định nhưng không có người ghi decision log.
- Sau khi dependency phục hồi, nhóm chỉ kiểm tra consumer process Ready, không kiểm tra queue age và business transaction.

### Ma trận gap

| Gap | Nhóm | Severity | Nguyên nhân hệ thống |
|---|---|---|---|
| Dashboard thiếu filter và link từ alert sai | Tool/information | Medium | Dashboard ownership và review chưa bao phủ on-call workflow |
| Secondary thiếu read permission | Access | High | Role template không được kiểm tra với task thực tế |
| Tăng concurrency khi dependency bị throttling | Skill/runbook | High | Runbook thiếu pre-check và training không có nhánh dependency saturation |
| Support không liên kết case vào incident | Process/tool | Medium | Không có incident notification/handoff contract |
| Không có decision log | Staffing/process | Medium | Vai trò scribe chưa được gán trong incident model |
| Chỉ kiểm tra process Ready | Verification skill/runbook | High | Tiêu chí recovery chưa gắn SLI và business check |

### Kế hoạch khắc phục

1. Observability owner cập nhật dashboard theo consumer group và sửa alert link; acceptance là primary/secondary mở đúng dashboard từ alert test.
2. IAM owner bổ sung read-only permission tối thiểu cho deployment history và pod events; negative test xác nhận không có quyền sửa.
3. Service owner cập nhật runbook với pre-check database latency, connection pool và dependency saturation; thêm nhánh giảm concurrency/circuit breaker.
4. Support lead bổ sung hướng dẫn liên kết case vào incident chung và test notification.
5. Incident manager thêm scribe vào role checklist và diễn tập decision log.
6. SRE bổ sung recovery criteria gồm processing rate, oldest message age, error rate và synthetic order flow.

### Retest và kết luận

Một nhóm trực khác thực hiện lại kịch bản với secondary làm primary. Họ mở đúng dashboard, kiểm tra dependency trước khi chọn mitigation, support liên kết các case vào incident, scribe ghi decision và nhóm xác minh cả queue metrics lẫn giao dịch test. Negative access test xác nhận quyền chỉ đọc.

Những action có acceptance đạt được chuyển sang verified. Nếu một action chỉ mới sửa dashboard nhưng chưa retest từ alert, trạng thái vẫn là ready for retest. Kết luận ORR ghi rõ các capability đã chứng minh, gap còn lại và mọi giới hạn của môi trường test.

## 24. Báo cáo kết quả diễn tập

Báo cáo nên giúp service owner và ORR reviewer hiểu mức độ sẵn sàng mà không cần đọc toàn bộ ghi chú của observer.

Cấu trúc khuyến nghị:

1. Executive outcome: mục tiêu đạt/chưa đạt và ảnh hưởng readiness.
2. Scope: scenario, service, environment, participants và loại exercise.
3. Expected outcomes: tiêu chí đã xác định trước.
4. Actual timeline: sự kiện, quyết định và hành động.
5. Evidence: nguồn, link, timestamp và giới hạn.
6. Gap summary: phân loại, severity và root cause.
7. Corrective action: owner, due date, dependency và acceptance.
8. Retest plan/status: cách xác minh và kết quả hiện có.
9. Readiness recommendation: go, conditional go hoặc no-go theo policy.
10. Residual risk: gap chưa đóng, approver và ngày review.

### Không che lấp gap bằng điểm trung bình

Một điểm số tổng hợp có thể hữu ích để theo dõi xu hướng, nhưng không nên che một capability critical chưa đạt. Báo cáo phải nêu riêng gap Critical/High, các mục chưa xác minh và điều kiện chấp nhận rủi ro. Nếu dùng score, công bố cách tính và không dùng nó thay thế đánh giá theo risk.

## 25. Đưa kết quả vào Operational Readiness Review

ORR sử dụng kết quả diễn tập để trả lời liệu đội vận hành có thể phản ứng trong điều kiện thực tế. Reviewer nên kiểm tra không chỉ danh sách action mà cả chất lượng bằng chứng và tính hiệu lực của retest.

| Nhóm bằng chứng | Cần xem | Câu hỏi review |
|---|---|---|
| Exercise charter | Mục tiêu, scenario, scope, constraints và pass criteria | Bài tập có kiểm tra đúng capability trọng yếu không? |
| Timeline/decision log | Timestamp, owner, decision, handoff và action | Có thể tái dựng response không? |
| Tool evidence | Pager, dashboard, bridge, ticket, recovery tooling | Tool có hoạt động từ góc nhìn operator không? |
| Access evidence | Role, scope, approval, audit và expiry | Quyền vừa đủ có sẵn đúng lúc không? |
| Capability evidence | Skill matrix, training, cross-training và observer notes | Có đủ người làm nhiệm vụ độc lập và thay thế không? |
| Gap register | Category, severity, root cause và evidence | Gap có được phân loại và đánh giá rủi ro đúng không? |
| Action plan | Owner, due date, dependency và acceptance criteria | Có người chịu trách nhiệm và cách đóng rõ không? |
| Retest evidence | Scenario, tester, version, result và regression check | Khắc phục đã được kiểm chứng chưa? |
| Residual risk | Workaround, scope, approver và expiry | Rủi ro còn lại có được chấp nhận đúng thẩm quyền không? |
| Readiness decision | Go/no-go/conditional go và điều kiện | Quyết định có phản ánh gap critical và uncertainty không? |

### Câu hỏi review trước go-live

- Mục tiêu và tiêu chí diễn tập đã được xác định trước và gắn với failure mode quan trọng chưa?
- Báo cáo phân biệt tabletop, simulation và technical drill chưa?
- Expected và actual có được đối chiếu bằng bằng chứng không?
- Gap được phân loại riêng theo tool, access, skill, staffing, process, information, environment và vendor chưa?
- Các finding có phân biệt operational gap với lỗi thiết kế exercise không?
- Có phân tích nguyên nhân hệ thống thay vì chỉ quy lỗi cho người tham gia không?
- Gap Critical/High có owner, deadline và acceptance criteria chưa?
- Quyền thiếu có được khắc phục theo least privilege và có negative test không?
- Skill gap có kế hoạch thực hành, cross-training hoặc coverage phù hợp không?
- Action đã triển khai có được retest bởi người phù hợp không?
- Mục chưa xác minh có được nêu rõ trong readiness report không?
- Risk acceptance có approver, scope, guardrail và expiry không?
- ORR decision có phản ánh đầy đủ gap còn mở và giới hạn bằng chứng không?

## 26. Những sai lầm thường gặp

- **Chỉ ghi “diễn tập thành công”:** không chỉ ra mục tiêu nào đạt và bằng chứng nào hỗ trợ kết luận.
- **Chỉ ghi lỗi người tham gia:** bỏ qua công cụ, quyền, quy trình và thông tin gây ra hành vi đó.
- **Đánh đồng tabletop với technical validation:** thảo luận đúng không chứng minh quyền hoặc lệnh hoạt động.
- **Coi chưa thử là đã đạt:** tạo cảm giác readiness sai.
- **Gộp mọi gap vào một nhóm training:** không xử lý nguyên nhân thực sự.
- **Cấp quyền admin để vượt blocker:** tạo blast radius lớn và không giải quyết role design.
- **Chỉ sửa dashboard mà không test từ alert:** operator vẫn có thể không tìm được dashboard đúng.
- **Đóng action khi đã deploy:** triển khai thay đổi không đồng nghĩa acceptance đạt.
- **Không có owner hoặc deadline:** finding bị quên sau buổi họp.
- **Chỉ dùng điểm tổng:** một điểm cao có thể che một gap critical.
- **Không retest với người khác:** không biết năng lực có phụ thuộc vào một cá nhân hay không.
- **Không kiểm tra tải đồng thời:** bài diễn tập đơn lẻ có thể che thiếu coverage.
- **Không ghi giới hạn môi trường:** kết luận bị áp dụng rộng hơn bằng chứng.
- **Để risk acceptance vô thời hạn:** workaround tạm thời trở thành trạng thái mặc định.
- **Không theo dõi regression:** khắc phục một gap có thể làm hỏng capability khác.

## 27. Checklist đối chiếu kết quả diễn tập trước go-live

1. Exercise có mục tiêu, scope, vai trò, điều kiện ban đầu và pass criteria rõ không?
2. Loại diễn tập và giới hạn bằng chứng có được ghi lại không?
3. Timeline, decision, action và handoff có timestamp và owner không?
4. Expected-versus-actual có được lập cho từng mục tiêu không?
5. Kết luận phân biệt đạt, đạt một phần, không đạt và chưa xác minh không?
6. Gap có được phân loại theo tool, access, skill, staffing, process, information, environment và vendor không?
7. Có tách operational gap khỏi exercise design defect không?
8. Bằng chứng có nguồn, phiên bản, môi trường và quyền truy cập phù hợp không?
9. Root cause có xem xét điều kiện hệ thống và khả năng phát hiện trước đó không?
10. Severity phản ánh tác động, likelihood, workaround và capability critical không?
11. Mỗi corrective action có một owner, deadline, dependency và acceptance criteria không?
12. Quyền được sửa theo least privilege, có audit, expiry và negative test không?
13. Skill gap có kế hoạch thực hành, cross-training và người thay thế không?
14. Tool/runbook/contact map đã được cập nhật và kiểm tra từ luồng operator thực tế chưa?
15. Retest có người phù hợp, scenario, version và evidence rõ ràng không?
16. Regression và capability phụ thuộc đã được kiểm tra chưa?
17. Gap còn mở có risk approver, guardrail và expiry không?
18. ORR report nêu rõ capability đã chứng minh, mục chưa xác minh và khuyến nghị go/no-go không?

Đối chiếu kết quả diễn tập với khoảng thiếu về công cụ, quyền và năng lực biến quan sát thành cải tiến có thể chịu trách nhiệm và kiểm chứng. Khi expected và actual được so sánh bằng bằng chứng, nguyên nhân được phân loại đúng, corrective action có owner và retest xác nhận kết quả, tổ chức có cơ sở đáng tin cậy hơn để đánh giá khả năng ứng phó sự cố trước khi đưa dịch vụ vào production.

