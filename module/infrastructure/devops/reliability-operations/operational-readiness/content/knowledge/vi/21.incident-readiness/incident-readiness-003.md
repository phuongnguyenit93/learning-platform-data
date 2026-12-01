# Chuẩn bị kênh phối hợp, nhật ký thời gian và nơi ghi nhận quyết định

Khi production gặp sự cố, nhiều người cần phối hợp trong điều kiện thông tin chưa đầy đủ: người trực đang điều tra, chuyên gia dependency kiểm tra hệ thống của họ, incident commander điều phối, người phụ trách truyền thông cập nhật stakeholder và service owner đưa ra quyết định về mức độ rủi ro. Nếu mỗi nhóm trao đổi ở một nơi khác nhau, thời điểm không thống nhất và quyết định chỉ nằm trong cuộc gọi hoặc tin nhắn riêng, nhóm dễ bỏ sót hành động, lặp lại điều tra hoặc không biết ai đã phê duyệt thay đổi quan trọng.

Sẵn sàng ứng phó sự cố vì vậy cần chuẩn bị trước ba thành phần liên kết: **kênh phối hợp** để mọi người trao đổi và điều phối; **nhật ký thời gian (incident timeline)** để ghi lại sự kiện, quan sát và hành động theo thứ tự; và **decision log** để lưu quyết định, căn cứ, người chịu trách nhiệm cùng điều kiện xem xét lại. Các thành phần này cần có nguồn chính thức, quyền truy cập phù hợp, quy tắc sử dụng, phương án dự phòng và được diễn tập trước khi có incident thật.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nội dung này hỗ trợ bàn giao an toàn cho đội vận hành. Dịch vụ cần chứng minh rằng người trực biết mở đúng kênh, mời đúng vai trò, lưu được sự kiện và quyết định, giữ được mạch thông tin khi incident kéo dài hoặc đổi ca, đồng thời bảo vệ dữ liệu nhạy cảm. Operational Readiness Review (ORR) cần kiểm tra quy trình và bằng chứng thực tế, không chỉ kiểm tra xem tổ chức đã tạo một chat room hay một mẫu tài liệu hay chưa.

## Ba thành phần cần chuẩn bị trước incident

| Thành phần | Trả lời câu hỏi | Nội dung cốt lõi | Nguồn chính thức nên có |
|---|---|---|---|
| Kênh phối hợp | Mọi người trao đổi ở đâu và liên hệ ai? | Incident channel, bridge/call, role, escalation, stakeholder route, fallback | Incident platform hoặc kênh được chỉ định trong runbook |
| Incident timeline | Điều gì đã xảy ra và diễn ra khi nào? | Phát hiện, triệu chứng, quan sát, hành động, thay đổi trạng thái, cập nhật | Incident record/timeline có timestamp và actor |
| Decision log | Nhóm đã quyết định điều gì, vì sao và ai chịu trách nhiệm? | Bối cảnh, lựa chọn, rủi ro, quyết định, approver, owner, điều kiện review | Decision section trong incident record hoặc hệ thống quản lý sự cố |

Ba thành phần bổ sung cho nhau nhưng không thay thế nhau. Kênh chat giúp trao đổi nhanh, nhưng không nên là nơi duy nhất lưu quyết định. Timeline ghi sự kiện theo thời gian, nhưng không phải mọi dòng sự kiện đều là quyết định. Decision log lưu kết luận và trách nhiệm, nhưng cần tham chiếu đến bằng chứng trong timeline, dashboard, change record hoặc tài liệu liên quan.

Một incident có thể dùng nhiều công cụ: paging platform để gọi người, chat để phối hợp, bridge audio/video để thảo luận, incident management tool để ghi nhận, dashboard để quan sát và status page để cập nhật khách hàng. Điều quan trọng là chỉ rõ công cụ nào phục vụ mục đích nào và nơi nào là bản ghi chính thức.

## Thiết kế kênh phối hợp cho incident

Kênh phối hợp cần giúp nhóm tập trung thông tin, giảm trao đổi rời rạc và duy trì khả năng điều phối. Không nhất thiết mọi incident đều cần một cuộc gọi lớn. Quy mô kênh phụ thuộc severity, số team tham gia, thời gian xử lý và yêu cầu bảo mật.

### Incident channel

Incident channel là không gian trao đổi tập trung cho một sự cố. Kênh có thể là chat room, incident workspace hoặc một phần của nền tảng quản lý incident. Mỗi incident nên có một kênh định danh rõ, liên kết đến incident record và có quyền truy cập theo vai trò.

Kênh nên có:

- Incident ID và tên ngắn mô tả dịch vụ/triệu chứng.
- Severity, thời điểm mở, người điều phối và trạng thái hiện tại.
- Link đến incident record, dashboard, runbook và bridge nếu có.
- Danh sách vai trò đang tham gia: IC, technical lead, scribe, communications lead, service/domain owner.
- Quy tắc đăng cập nhật, ghi quyết định và giao action.
- Hướng dẫn bảo vệ thông tin nhạy cảm.
- Kênh dự phòng nếu công cụ chính không khả dụng.

Ví dụ tên kênh có thể theo dạng `inc-2048-orders-api-sev2`. Cấu trúc tên phải theo quy ước của tổ chức; tránh đưa tên khách hàng, email, thông tin cá nhân hoặc chi tiết nhạy cảm vào tên kênh.

### Bridge hoặc conference call

Bridge là kênh thoại/video đồng bộ để điều phối khi cần trao đổi nhanh, xử lý phức tạp hoặc có nhiều team. Không phải incident nào cũng cần bridge; một sự cố nhỏ có thể được xử lý trong incident channel với timeline rõ ràng.

Khi mở bridge, ghi link hoặc thông tin tham gia trong incident record và channel. Người mở bridge cần xác định ai điều phối, ai ghi chép và ai được mời. Nếu cuộc gọi bị ngắt hoặc nền tảng lỗi, nhóm cần có cách tạo bridge dự phòng đã được kiểm thử.

Không giả định nội dung cuộc gọi tự động trở thành bằng chứng. Nếu nền tảng ghi âm hoặc transcript, phải tuân thủ policy về thông báo, quyền truy cập, dữ liệu cá nhân và retention. Dù có recording, các quyết định và action quan trọng vẫn phải được ghi thành văn bản để dễ tìm kiếm và bàn giao.

### Kênh cập nhật stakeholder và khách hàng

Kênh điều phối kỹ thuật thường có nhiều giả thuyết, log và chi tiết chưa xác minh. Nội dung này không nên được sao chép nguyên trạng sang kênh khách hàng hoặc lãnh đạo. Cần một vai trò chịu trách nhiệm chuyển thông tin đã được xác nhận thành cập nhật rõ ràng, đúng phạm vi và đúng thẩm quyền.

Có thể phân biệt:

- **Technical incident channel:** điều tra, giả thuyết, bằng chứng, thao tác và phối hợp nội bộ.
- **Internal stakeholder update:** ảnh hưởng, trạng thái, kế hoạch tiếp theo và nhu cầu nguồn lực.
- **Customer/status communication:** phạm vi ảnh hưởng đã xác nhận, dịch vụ bị tác động, workaround và thời điểm cập nhật tiếp theo.
- **Security/legal communication:** thông tin được xử lý theo quy trình bảo mật, quyền riêng tư, hợp đồng và thẩm quyền phê duyệt.

Không đưa dữ liệu cá nhân, secret, token, thông tin lỗ hổng chưa được phép chia sẻ hoặc chi tiết hạ tầng nhạy cảm vào kênh không phù hợp. Communications lead phối hợp với Legal/Privacy/Security khi nội dung có thể kích hoạt nghĩa vụ thông báo.

### Một kênh chính, nhiều kênh hỗ trợ

Nhóm cần chọn nơi lưu trạng thái và quyết định chính thức. Chat và bridge là phương tiện giao tiếp; incident record là nơi lưu thông tin có cấu trúc và có thể truy xuất. Nếu công cụ chat hỗ trợ incident workspace tích hợp, cần xác định phần nào được đồng bộ và kiểm tra khi integration lỗi.

Nguyên tắc thực tế:

- Mọi người biết link đến incident record từ channel đầu tiên.
- Quyết định quan trọng được ghi vào decision log, dù đã thảo luận trong call.
- Hành động có owner và deadline được ghi thành action item.
- Timeline giữ mốc sự kiện và liên kết bằng chứng, không chỉ là bản chép chat.
- Cập nhật stakeholder được phát qua kênh đã phê duyệt và liên kết về incident ID.
- Khi incident đóng, channel được lưu trữ theo policy nhưng record vẫn truy cập được.

## Phân vai và quy tắc giao tiếp

Kênh tốt vẫn có thể trở nên hỗn loạn nếu không rõ ai điều phối và ai được quyết định. Incident cần vai trò rõ ràng; ở incident nhỏ một người có thể đảm nhiệm nhiều vai trò, nhưng khi mức độ tăng cần tách nhiệm vụ.

| Vai trò | Trách nhiệm trong phối hợp | Nội dung cần ghi |
|---|---|---|
| Incident Commander (IC) | Điều phối tổng thể, xác định ưu tiên, phân công và quyết định escalation theo thẩm quyền | Severity, mục tiêu, quyết định, owner, checkpoint |
| Technical Lead | Điều phối điều tra kỹ thuật và đề xuất biện pháp khắc phục | Giả thuyết, bằng chứng, thao tác, rủi ro kỹ thuật |
| Scribe/Incident Recorder | Duy trì timeline, decision log và action list | Timestamp, actor, sự kiện, kết quả, liên kết evidence |
| Communications Lead | Chuẩn bị và phát cập nhật cho stakeholder/khách hàng theo policy | Nội dung đã xác minh, audience, thời điểm gửi và next update |
| Service Owner | Cung cấp ngữ cảnh dịch vụ, SLO, dependency và chấp nhận quyết định thuộc thẩm quyền | Tác động, trade-off, risk acceptance và xác nhận phục hồi |
| Domain Specialist | Điều tra thành phần chuyên môn như database, network, security hoặc cloud | Kết quả kiểm tra, giới hạn, đề xuất và owner action |
| Operations/On-call | Tiếp nhận page, mở kênh, thực hiện runbook và giữ liên lạc | Acknowledge, bước đầu, escalation và trạng thái xử lý |

### Quy tắc trao đổi trong incident channel

- Ghi rõ đang nêu **fact**, **hypothesis**, **question** hay **decision**.
- Nêu service/component, môi trường, region và khoảng thời gian liên quan.
- Khi báo kết quả, ghi truy vấn/dashboard/trace hoặc nguồn đã kiểm tra.
- Không khẳng định nguyên nhân gốc khi mới có tương quan.
- Mỗi action cần một owner cụ thể và thời điểm cập nhật tiếp theo.
- Tránh giao việc mơ hồ cho “team” mà không chỉ định người nhận.
- Không tạo nhiều channel song song mà không có link và người điều phối chung.
- Không tranh luận kéo dài trong channel làm chậm hành động; IC xác định cách xử lý bất đồng.
- Nếu một quyết định được thay đổi, ghi quyết định mới và lý do thay đổi, không xóa lịch sử cũ.

Một cách viết cập nhật ngắn:

```text
[FACT] orders-api / region-a: tỷ lệ 5xx tăng từ 10:14 UTC; checkout success giảm.
[EVIDENCE] Dashboard: <link>; query window 10:10-10:20 UTC.
[HYPOTHESIS] Có thể liên quan release 2026.12.3; chưa xác nhận.
[ACTION] Minh kiểm tra deployment và error trace; cập nhật trước 10:30 UTC.
[OWNER] Technical Lead: Lan.
```

Tên người và link trong ví dụ là placeholder. Không dùng dấu ngoặc placeholder trong incident thật; thay bằng liên kết nội bộ đã kiểm tra quyền truy cập.

## Incident timeline: ghi lại điều gì đã xảy ra

Timeline là bản ghi theo trình tự thời gian về các sự kiện có ý nghĩa trong incident. Nó giúp nhóm hiểu diễn biến, dựng lại thứ tự, xác định độ trễ phát hiện/phản ứng và bàn giao khi người tham gia thay đổi.

Timeline không phải nhật ký mọi tin nhắn. Chỉ ghi các mốc có giá trị: phát hiện, page, acknowledge, xác nhận impact, mở incident, thay đổi severity, hành động, kết quả, quyết định, escalation, cập nhật stakeholder, phục hồi và đóng incident.

### Các mốc thường cần ghi

| Loại mốc | Ví dụ | Ý nghĩa |
|---|---|---|
| Detection | Alert firing, customer report, synthetic check fail | Khi tổ chức lần đầu có tín hiệu |
| Acknowledgement | Primary nhận page | Khi có người tiếp nhận trách nhiệm |
| Incident declaration | Incident ID/severity được xác lập | Khi quy trình incident chính thức bắt đầu |
| Impact assessment | Xác định endpoint, tenant, region hoặc dữ liệu bị ảnh hưởng | Phạm vi tác động đã biết tại thời điểm đó |
| Role assignment | Chỉ định IC, technical lead, scribe, communications lead | Ai chịu trách nhiệm từng phần |
| Investigation finding | Xác nhận hoặc loại bỏ một giả thuyết | Tiến triển điều tra có bằng chứng |
| Action started | Pause rollout, failover, scale, disable flag | Hành động đã bắt đầu và ai thực hiện |
| Action result | Kết quả quan sát sau hành động | Hành động có tác dụng hay tạo rủi ro mới |
| Decision | Chọn rollback, failover, maintenance hoặc giới hạn chức năng | Quyết định và người có thẩm quyền |
| Escalation | Gọi domain owner, vendor, security hoặc management | Mở rộng nguồn lực và trách nhiệm |
| Communication | Cập nhật stakeholder/khách hàng | Thời điểm, audience và nội dung đã gửi |
| Recovery validation | SLI/SLO, business flow và data integrity đạt | Bằng chứng phục hồi |
| Resolution/closure | Incident được hạ mức, resolved hoặc đóng | Mốc kết thúc theo định nghĩa của tổ chức |

### Phân biệt thời điểm xảy ra và thời điểm ghi nhận

Trong incident, người ghi có thể biết một sự kiện xảy ra lúc 10:14 nhưng chỉ ghi vào timeline lúc 10:22. Cần phân biệt:

- `occurred_at`: thời điểm sự kiện thực tế xảy ra hoặc được hệ thống ghi nhận.
- `recorded_at`: thời điểm người hoặc hệ thống thêm sự kiện vào timeline.
- `source_timestamp`: timestamp nguyên gốc từ alert, log, deployment hoặc hệ thống ngoài nếu khác.

Không sửa `occurred_at` thành thời điểm hiện tại chỉ để timeline có vẻ liên tục. Nếu thời điểm chỉ ước lượng, ghi `approximate` hoặc nêu khoảng thời gian và nguồn suy luận. Giữ timestamp gốc để phục vụ điều tra.

### Chuẩn thời gian và timezone

Nên lưu timestamp máy theo ISO 8601 và UTC, ví dụ `2026-12-01T10:14:32Z`. Nếu sự kiện đến từ hệ thống dùng timezone khác, giữ giá trị gốc hoặc metadata timezone khi cần và chuẩn hóa một trường để sắp xếp. Giao diện có thể hiển thị giờ địa phương nhưng phải nêu timezone.

Các hệ thống cần đồng bộ đồng hồ bằng NTP hoặc cơ chế chuẩn của nền tảng. Nếu clock drift đáng kể, ghi nhận giới hạn và không suy ra thứ tự chính xác chỉ từ timestamp. Với sự kiện có quan hệ nhân quả rõ, lưu correlation ID, trace ID hoặc sequence để bổ sung.

Không trộn giờ máy UTC, giờ địa phương và thời gian tương đối như “5 phút trước” mà không ghi rõ. Trong handover xuyên múi giờ, UTC là tham chiếu chung; người nhận có thể xem giờ địa phương theo timezone định danh.

### Ghi fact, hypothesis và unknown

Timeline cần giữ độ tin cậy của thông tin. Một dòng “database là nguyên nhân” khi chưa kiểm chứng có thể dẫn cả nhóm đi sai hướng. Dùng nhãn rõ:

- `FACT`: đã quan sát hoặc xác nhận bằng nguồn cụ thể.
- `HYPOTHESIS`: giải thích có thể đúng, cần kiểm tra.
- `UNKNOWN`: thông tin chưa có hoặc chưa thể xác minh.
- `DECISION`: kết luận đã được người có thẩm quyền đưa ra.
- `ACTION`: công việc đang hoặc sẽ được thực hiện.

Khi hypothesis bị bác bỏ, ghi kết quả và evidence; không xóa dòng cũ. Việc lưu cả giả thuyết sai giúp post-incident review hiểu vì sao nhóm đã chọn một hướng điều tra.

## Decision log: lưu quyết định và căn cứ

Decision log ghi lại những quyết định có ảnh hưởng đến cách ứng phó, phạm vi tác động, rủi ro, dữ liệu, khách hàng hoặc nguồn lực. Nó cần trả lời: quyết định gì, ai đưa ra, dựa trên thông tin nào, có lựa chọn nào được cân nhắc, rủi ro nào được chấp nhận và khi nào cần xem xét lại.

### Khi nào cần ghi decision?

Nên ghi riêng các quyết định như:

- Nâng/hạ severity hoặc tuyên bố incident.
- Kích hoạt incident commander hoặc mở rộng nhóm phản ứng.
- Pause/continue/rollback release.
- Failover region, chuyển traffic hoặc bật chế độ degraded.
- Tắt feature, giới hạn chức năng hoặc từ chối traffic.
- Dừng worker/consumer, quarantine message hoặc ngừng một luồng ghi dữ liệu.
- Thực hiện restore, data correction hoặc compensation.
- Kích hoạt break-glass hoặc thay đổi quyền production.
- Gọi vendor, security response hoặc management escalation.
- Phát hành thông báo cho khách hàng/stakeholder.
- Xác nhận phục hồi, hạ mức hoặc đóng incident.

Không cần tạo decision record riêng cho mọi thao tác nhỏ trong runbook. Tuy nhiên, nếu thao tác có rủi ro đáng kể, thay đổi trạng thái production, chấp nhận mất dữ liệu hoặc ảnh hưởng khách hàng, cần ghi rõ quyết định và người phê duyệt.

### Cấu trúc một decision record

Một bản ghi tốt gồm:

1. Decision ID và timestamp.
2. Bối cảnh và vấn đề cần giải quyết.
3. Facts/evidence có tại thời điểm quyết định.
4. Các lựa chọn đã cân nhắc, kể cả không hành động nếu phù hợp.
5. Quyết định được chọn và lý do.
6. Tác động, rủi ro, trade-off và giả định.
7. Người quyết định, người phê duyệt và vai trò tham vấn.
8. Owner thực hiện, deadline và tiêu chí thành công.
9. Điều kiện review/reversal hoặc checkpoint.
10. Kết quả thực tế sau khi thực hiện.

Decision log phải thể hiện bối cảnh tại thời điểm đó, không viết lại lịch sử bằng hiểu biết có được sau incident. Nếu quyết định thay đổi, tạo record mới tham chiếu quyết định trước và giải thích điều gì đã thay đổi.

### Quyền quyết định và escalation

IC thường điều phối và có thể quyết định các hành động trong phạm vi thẩm quyền đã giao. Một số quyết định cần service owner, data owner, security, business owner hoặc management approval, đặc biệt khi liên quan đến dữ liệu, bảo mật, giao dịch tài chính, thông báo khách hàng hoặc chấp nhận downtime.

Runbook cần xác định ai có quyền phê duyệt loại quyết định nào. Khi không thể liên hệ người có thẩm quyền trong thời gian cần thiết, quy trình emergency decision phải nêu người thay thế và cách ghi nhận. Không để kỹ sư on-call tự quyết định nghĩa vụ pháp lý hoặc hợp đồng nếu đó không thuộc thẩm quyền.

## Action log: chuyển quyết định thành việc có người chịu trách nhiệm

Decision log trả lời nhóm đã chọn gì; action log trả lời ai làm gì và khi nào. Một quyết định không có owner hoặc checkpoint thường không được thực thi nhất quán.

Mỗi action nên có:

- Action ID và liên kết incident/decision.
- Mô tả cụ thể bằng động từ có thể kiểm chứng.
- Một owner chịu trách nhiệm chính.
- Người hỗ trợ hoặc team liên quan.
- Deadline hoặc thời điểm cập nhật tiếp theo.
- Trạng thái: open, in progress, blocked, done, cancelled.
- Điều kiện hoàn thành và bằng chứng.
- Rủi ro hoặc dependency cần biết.

Tránh giao action như “điều tra database” mà không nêu câu hỏi cần trả lời. Một action tốt hơn là “DBA kiểm tra connection saturation và lock wait của orders-db trong cửa sổ 10:00–10:20 UTC; cập nhật kết quả và đề xuất trước 10:30 UTC”.

Nếu action bị blocked, ghi nguyên nhân và người cần escalation. Khi owner thay đổi trong handover, cập nhật action record; không chỉ nhắc trong chat.

## Nơi ghi nhận chính thức và liên kết bằng chứng

Tổ chức cần chọn nơi lưu incident record, timeline, decision log và action log. Công cụ có thể là incident management platform, ticketing system hoặc một workspace nội bộ có audit và quyền truy cập phù hợp. Không có một sản phẩm bắt buộc; yêu cầu là record có thể truy xuất, có lịch sử thay đổi và tồn tại sau khi chat room bị archive.

### Tiêu chí chọn nơi lưu

- Có định danh incident ổn định và liên kết giữa channel, page, ticket, change và release.
- Ghi được timestamp, actor, role và lịch sử sửa đổi.
- Hỗ trợ timeline, decision, action, owner và trạng thái.
- Có quyền truy cập theo nhóm/role và khả năng thu hồi.
- Tìm kiếm được theo service, incident ID, thời gian và severity.
- Có thể lưu link đến dashboard, log, trace, deployment, runbook và evidence.
- Có export hoặc API phù hợp cho post-incident review và audit.
- Có retention, archive, legal hold và deletion theo policy.
- Có phương án hoạt động khi công cụ chính bị outage.

### Không dùng chat history làm nguồn duy nhất

Chat history hữu ích để tìm trao đổi, nhưng có thể bị xóa, giới hạn retention, mất quyền truy cập hoặc khó lọc ra quyết định cuối cùng. Người tham gia mới cũng khó phân biệt câu hỏi, giả thuyết và quyết định. Vì vậy, hãy chuyển các mốc quan trọng sang incident record ngay trong lúc sự cố diễn ra.

Nếu nền tảng có chức năng pin, topic, canvas hoặc incident summary, dùng chúng như chỉ mục nhanh; vẫn phải xác định record chính thức và cách export/retention. Một file ghi chú cục bộ của người trực không phải nguồn chung nếu không có quyền truy cập và backup phù hợp.

### Liên kết evidence thay vì sao chép dữ liệu

Timeline nên tham chiếu đến dashboard snapshot, query, trace, deployment event, config diff hoặc audit record. Hạn chế sao chép log thô chứa token, PII, dữ liệu khách hàng hoặc thông tin bảo mật vào incident record. Nếu evidence cần giới hạn quyền, incident record chỉ lưu reference và mô tả đã làm sạch.

Mỗi evidence link cần:

- Có quyền truy cập cho người tham gia cần thiết.
- Giữ được phạm vi thời gian và bộ lọc liên quan.
- Có timestamp hoặc version để người khác xem cùng dữ liệu.
- Không phụ thuộc vào session cá nhân hoặc link tạm hết hạn quá nhanh.
- Được lưu theo retention phù hợp và không bị sửa sai lệch.

## Quy tắc cập nhật và nhịp giao tiếp

Incident channel cần có nhịp cập nhật rõ. Nếu không có cập nhật, stakeholder không biết nhóm đang điều tra hay đã mất liên lạc. Nếu cập nhật quá nhiều nhưng không có nội dung mới, người nhận sẽ bỏ qua.

### Update cadence

IC hoặc communications lead xác định tần suất theo severity, impact và policy. Có thể dùng nhịp ngắn trong giai đoạn thay đổi nhanh và giãn ra khi tình hình ổn định. Mỗi cập nhật nên nói:

- Trạng thái hiện tại và thời điểm cập nhật.
- Ảnh hưởng đã xác nhận và phần chưa rõ.
- Hành động đang thực hiện và kết quả mới.
- Rủi ro hoặc blocker cần quyết định.
- Thời điểm cập nhật tiếp theo.

Không chờ có root cause mới cập nhật. Có thể nói rõ “đang điều tra, phạm vi ảnh hưởng hiện xác định là…, chưa xác nhận nguyên nhân; cập nhật tiếp theo lúc…”. Trung thực về điều chưa biết giúp tránh thông tin sai và giữ niềm tin.

### Một mẫu status update

```text
Incident: INC-2048 | Severity: SEV-2 | Service: orders-api
Updated: 2026-12-01T10:30:00Z
Status: Investigating / Mitigating / Monitoring / Resolved
Impact: Checkout requests in region-a have elevated latency; scope is still being verified.
Confirmed: p95 latency and timeout rate increased after 10:14 UTC.
Unknown: Root cause has not been confirmed.
Actions: Rollout paused; database and application teams are checking connection saturation.
Next update: 10:45 UTC, or earlier if impact changes.
```

Ví dụ chỉ minh họa cấu trúc. Trong thông báo khách hàng, bỏ chi tiết nội bộ không phù hợp và chỉ nêu thông tin đã được phê duyệt. Không đưa suy đoán về nguyên nhân thành fact.

## Handover và continuity khi incident kéo dài

Incident có thể kéo dài qua nhiều ca, nhiều múi giờ hoặc nhiều team. Kênh phối hợp, timeline và decision log phải giúp người mới tiếp quản mà không cần nghe lại toàn bộ cuộc gọi.

Handover nên bao gồm:

- Incident ID, severity, IC hiện tại và trạng thái.
- Tác động đã xác nhận, phạm vi chưa rõ và SLI/SLO liên quan.
- Mốc timeline quan trọng và lần cập nhật gần nhất.
- Quyết định đang có hiệu lực và quyết định nào cần xem xét lại.
- Action đang mở, owner, deadline và blocker.
- Giả thuyết đã kiểm tra, kết quả và việc chưa kiểm chứng.
- Link đến channel, bridge, dashboard, runbook và evidence.
- Stakeholder đã được thông báo và thời điểm cập nhật tiếp theo.
- Người tiếp quản xác nhận trách nhiệm và quyền truy cập.

Người giao ca không chỉ gửi note; người nhận phải xác nhận takeover. IC cần công bố thay đổi người điều phối và bảo đảm các action không bị bỏ owner. Nếu incident có quyết định rủi ro cao đang chờ phê duyệt, ghi rõ trạng thái và người có thẩm quyền tiếp theo.

## Kênh dự phòng và xử lý khi công cụ phối hợp bị lỗi

Một incident có thể làm hỏng chính hệ thống dùng để phối hợp: SSO không đăng nhập được, chat provider outage, incident platform không truy cập được, DNS hoặc network lỗi, hoặc paging provider bị gián đoạn. Runbook phải có đường dự phòng không phụ thuộc hoàn toàn vào thành phần đang gặp sự cố.

### Xây dựng fallback plan

Fallback cần xác định:

- Kênh liên hệ thay thế được phê duyệt (voice bridge, phone tree, alternate collaboration service hoặc quy trình offline).
- Ai có quyền mở kênh dự phòng và cách xác minh người tham gia.
- Nơi ghi timeline/decision tạm thời nếu incident platform không hoạt động.
- Cách đồng bộ lại dữ liệu vào record chính sau khi phục hồi.
- Quy tắc bảo vệ thông tin khi dùng kênh thay thế.
- Người chịu trách nhiệm xác nhận fallback đã được kích hoạt và đóng.

Không dùng tài khoản cá nhân, nhóm chat không được phê duyệt hoặc email công khai làm fallback mặc định. Nếu buộc phải dùng phương án khẩn cấp theo policy, cần giới hạn thông tin, ghi nhận người tham gia và chuyển nội dung cần lưu về hệ thống chính sau đó.

### Sổ ghi tạm khi incident tool không khả dụng

Có thể chuẩn bị một mẫu ghi tạm trong kho được phê duyệt, có quyền truy cập và mã hóa phù hợp. Mẫu cần có incident ID, timestamp UTC, actor, event/decision/action, evidence reference và người ghi. Sau khi công cụ chính phục hồi, scribe nhập lại record, giữ timestamp gốc và ghi ai đã chuyển dữ liệu.

Không ghi tạm trên giấy hoặc file cá nhân nếu thông tin có thể chứa dữ liệu nhạy cảm và không có quy trình bảo vệ. Nếu phải dùng bản ghi offline, cần custody, lưu trữ và tiêu hủy theo policy.

## Bảo mật, quyền riêng tư và retention của incident record

Incident record có thể chứa thông tin về lỗ hổng, cấu hình, khách hàng, địa chỉ IP, user identifier, dữ liệu giao dịch, thông tin nhân sự và quyết định quản lý. Không phải tất cả người tham gia đều cần xem mọi chi tiết.

Các nguyên tắc cần áp dụng:

- Cấp quyền theo vai trò và nhu cầu biết; giới hạn external/vendor participant.
- Không ghi password, API key, access token, private key hoặc secret.
- Redact PII và payload người dùng nếu không cần để xử lý incident.
- Dùng evidence store có kiểm soát cho log/packet dump nhạy cảm; incident record lưu reference.
- Ghi audit cho truy cập, export, thay đổi và xóa record nếu nền tảng hỗ trợ.
- Tách nội dung kỹ thuật nội bộ khỏi thông báo khách hàng hoặc public status.
- Áp dụng retention, legal hold và deletion theo policy/nguồn nghĩa vụ đã được xác nhận.
- Giữ nguyên lịch sử quyết định và sửa đổi; không xóa dấu vết vì nội dung ban đầu sai.

Nếu incident liên quan đến security hoặc privacy, dùng workspace có quyền hạn chế và phối hợp với Security/Privacy/Legal owner. Không đưa chi tiết điều tra nhạy cảm vào kênh chung chỉ vì tất cả người trực đều đang ở đó.

## Quy trình phối hợp từ lúc mở đến khi đóng incident

Quy trình dưới đây mô tả một luồng tham khảo; tổ chức cần điều chỉnh theo incident policy và công cụ thực tế.

```mermaid
flowchart TD
    A[Page hoặc báo cáo sự cố] --> B[Primary acknowledge và mở incident record]
    B --> C[Tạo incident channel, bridge nếu cần]
    C --> D[Chỉ định IC, technical lead, scribe và communications lead]
    D --> E[Ghi impact, facts, hypotheses và mốc timeline]
    E --> F[Đề xuất và ghi decision, owner, action]
    F --> G[Thực hiện, cập nhật kết quả và evidence]
    G --> H{Impact đã được kiểm soát?}
    H -- Chưa --> E
    H -- Rồi --> I[Validate recovery và cập nhật stakeholder]
    I --> J[Handover nếu còn action hoặc cần monitoring]
    J --> K[Đóng incident theo tiêu chí]
    K --> L[Archive record, review và follow-up]
```

### Mở incident và thiết lập không gian phối hợp

Primary hoặc người được chỉ định tạo incident record, lấy ID, xác định service/severity ban đầu và mở channel theo quy ước. Link record, dashboard, runbook và bridge được ghim hoặc đặt trong phần thông tin đầu kênh. IC và scribe được chỉ định theo severity; nếu chưa có IC, primary giữ vai trò điều phối ban đầu cho đến khi có người tiếp quản.

### Thiết lập bức tranh chung

Ghi triệu chứng, phạm vi, thời điểm phát hiện, nguồn tín hiệu và phần chưa rõ. Technical lead phân công điều tra theo component. Scribe cập nhật timeline và action. IC xác định mục tiêu ngắn hạn, ví dụ giảm impact, bảo vệ dữ liệu hoặc khôi phục hành trình quan trọng.

### Ghi quyết định và theo dõi hành động

Mỗi quyết định ảnh hưởng production cần ghi người quyết định, căn cứ, rủi ro và điều kiện xem xét lại. Action có một owner và checkpoint. Nếu hành động không đạt, ghi kết quả, cập nhật giả thuyết và quyết định tiếp theo; không chỉ sửa nội dung cũ để trông như kế hoạch ban đầu đã đúng.

### Cập nhật stakeholder và chuyển trạng thái

Communications lead phát update theo cadence đã định. Khi impact thay đổi, severity được xem xét lại và ghi lý do. Khi dịch vụ phục hồi, nhóm xác minh SLI/SLO, business flow và data integrity theo tiêu chí. Có thể chuyển sang monitoring trước khi resolved nếu cần quan sát thêm.

### Đóng và lưu record

Trước khi đóng, kiểm tra timeline, decision log, action owner, stakeholder update và link evidence. Các action chưa hoàn tất được chuyển sang problem/change/backlog record với owner và deadline. Incident record được archive theo policy, không xóa channel trước khi thông tin cần thiết được lưu.

## Mẫu cấu trúc incident record

YAML sau minh họa một incident record tổng hợp. Đây không phải schema bắt buộc của một sản phẩm cụ thể; tổ chức có thể ánh xạ sang incident management tool.

```yaml
incident:
  id: INC-2048
  title: "orders-api checkout latency elevated"
  service: orders-api
  severity: SEV-2
  status: investigating
  opened_at: "2026-12-01T10:16:00Z"
  commander: "ic-oncall"
  technical_lead: "orders-tech-lead"
  scribe: "incident-recorder"
  communications_lead: "customer-comms"
  collaboration:
    channel: "incident-channel-reference"
    bridge: "approved-bridge-reference"
    primary_record: "incident-record-reference"
    fallback: "voice-tree-reference"
  links:
    dashboard: "dashboard-reference"
    runbook: "runbook-reference"
    release: "release-record-reference"
  next_update_at: "2026-12-01T10:45:00Z"
```

Các ID, thời điểm, tên vai trò và đường dẫn trong ví dụ là placeholder. Trong incident thật, dùng reference có quyền truy cập, timezone rõ và người chịu trách nhiệm đang được phân công.

## Mẫu timeline, decision log và action log

### Timeline entry

```yaml
timeline:
  - id: TL-001
    occurred_at: "2026-12-01T10:14:32Z"
    recorded_at: "2026-12-01T10:17:05Z"
    type: detection
    classification: FACT
    actor: "monitoring-platform"
    summary: "Checkout 5xx alert fired for region-a"
    evidence: "alert-event-reference"
  - id: TL-002
    occurred_at: "2026-12-01T10:18:00Z"
    recorded_at: "2026-12-01T10:18:00Z"
    type: investigation
    classification: HYPOTHESIS
    actor: "technical-lead"
    summary: "Recent release may be related; not confirmed"
    evidence: "deployment-and-trace-reference"
```

Giữ `occurred_at` và `recorded_at` riêng để không làm sai thứ tự khi ghi trễ. Nếu nguồn không cung cấp timestamp đáng tin, nêu rõ độ chính xác hoặc khoảng ước lượng.

### Decision entry

```yaml
decisions:
  - id: DEC-001
    timestamp: "2026-12-01T10:24:00Z"
    topic: "pause rollout"
    context: "Checkout error ratio is elevated after the latest release"
    evidence:
      - "slo-dashboard-reference"
      - "deployment-event-reference"
    options:
      - "continue rollout while investigating"
      - "pause rollout and isolate the new version"
    chosen: "pause rollout"
    rationale: "Limit additional exposure while impact is assessed"
    risks:
      - "Recovery may take longer if the release is unrelated"
    decided_by: "incident-commander"
    approved_by: "service-owner"
    owner: "release-operator"
    review_condition: "Reassess after canary and dependency checks"
```

### Action entry

```yaml
actions:
  - id: ACT-001
    description: "Compare database connection saturation before and after release"
    owner: "database-oncall"
    status: in_progress
    due_at: "2026-12-01T10:35:00Z"
    related_decision: DEC-001
    completion_criteria: "Attach query result and state whether saturation correlates with impact"
    evidence: null
```

Các ví dụ chỉ minh họa cấu trúc. Hệ thống thật cần xác định schema, quyền sửa, audit và cách liên kết ID. Không dùng `null` cho owner hoặc deadline của action khẩn cấp; nếu chưa biết, phải ghi người điều phối đang chịu trách nhiệm tìm owner và thời điểm cập nhật.

## Ví dụ vận hành: incident kéo dài qua hai ca trực

Một dịch vụ giao dịch có latency tăng ở một region sau release. Primary nhận page lúc 10:14 UTC, mở incident record và channel. IC được chỉ định; technical lead điều phối nhóm ứng dụng và database; scribe ghi timeline; communications lead chuẩn bị cập nhật nội bộ.

Ban đầu, nhóm có giả thuyết release mới gây connection pool exhaustion. Scribe ghi đây là hypothesis, liên kết deployment event và dashboard. IC quyết định pause rollout để giới hạn blast radius; decision log ghi lựa chọn, căn cứ, owner và điều kiện xem xét lại. Sau khi kiểm tra, nhóm phát hiện database failover đã làm tăng connection churn; giả thuyết ban đầu được cập nhật thành chưa được xác nhận, không xóa khỏi timeline.

Nhóm chuyển traffic theo runbook và theo dõi checkout success. Khi latency trở lại phạm vi chấp nhận, incident chuyển sang monitoring. Ca trực sắp kết thúc nhưng queue reconciliation còn action mở. Primary ghi handover note, cập nhật action owner và next checkpoint. Người nhận ca sau tham gia channel, đọc incident record, xác nhận takeover và IC công bố người điều phối tiếp theo. Action không bị để lại trong chat riêng của người giao ca.

Ví dụ cho thấy timeline bảo toàn diễn biến, decision log giải thích vì sao nhóm pause rollout và chuyển traffic, còn action log bảo đảm việc đối soát queue có người tiếp tục sau khi đổi ca.

## Kiểm thử kênh, timeline và decision log

Không đợi incident thật mới kiểm tra công cụ. Tabletop, game day hoặc test incident có kiểm soát cần xác minh toàn bộ đường phối hợp.

| Kịch bản | Điều cần kiểm chứng | Bằng chứng |
|---|---|---|
| Mở incident mới | Tạo được record, ID, channel và link đúng | Incident record và channel reference |
| Page đến primary | Người trực nhận, acknowledge và vào đúng channel | Paging event và acknowledgement |
| Thêm secondary/specialist | Đúng người có quyền được mời, không mở rộng quá mức | Participant list và access audit |
| Mở bridge | Người cần thiết tham gia được; có fallback nếu bridge lỗi | Bridge test record |
| Ghi timeline | Timestamp UTC, actor, fact/hypothesis và evidence link rõ | Timeline sample |
| Ghi quyết định | Có rationale, approver, owner, risk và review condition | Decision record |
| Giao action | Mỗi action có owner, deadline và completion criteria | Action log và status change |
| Đổi ca | Người mới hiểu trạng thái và xác nhận takeover | Handover record |
| Tool outage | Kênh và nơi ghi tạm hoạt động; dữ liệu được đồng bộ lại | Fallback exercise report |
| Security/privacy incident | Quyền truy cập và nội dung phù hợp; evidence được bảo vệ | Restricted workspace test |
| Đóng incident | Timeline/decision/action đủ, follow-up được chuyển owner | Closure checklist |

Diễn tập cần có người đóng vai primary, IC, scribe, technical lead và communications lead. Sau test, hỏi người tham gia có tìm được record, phân biệt fact/hypothesis, biết ai quyết định và xác định được action tiếp theo hay không. Một kênh được tạo thành công nhưng không ai dùng đúng quy tắc chưa chứng minh readiness.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh dịch vụ có thể phối hợp và lưu dấu vết trong incident, kể cả khi sự cố kéo dài hoặc công cụ chính bị gián đoạn. Người đánh giá nên kiểm tra:

1. Có quy ước mở incident channel, bridge và incident record không?
2. Nguồn chính thức để lưu timeline, decision log và action log đã được chỉ định chưa?
3. Vai trò IC, technical lead, scribe, communications lead và service owner có được phân công theo severity không?
4. Quy tắc phân biệt fact, hypothesis, unknown, decision và action có được dùng không?
5. Timestamp được chuẩn hóa theo UTC/ISO 8601 và có phân biệt occurred_at với recorded_at không?
6. Decision record có bối cảnh, evidence, lựa chọn, rationale, risk, approver, owner và review condition không?
7. Action có owner, deadline, trạng thái và tiêu chí hoàn thành không?
8. Handover giữa ca có xác nhận takeover và chuyển owner của action/decision không?
9. Kênh stakeholder/khách hàng được tách khỏi trao đổi kỹ thuật và có approver phù hợp không?
10. Quyền truy cập, retention, audit và bảo vệ dữ liệu nhạy cảm của incident record đã được xác định chưa?
11. Có fallback khi chat, bridge, SSO hoặc incident platform không khả dụng không?
12. Đã diễn tập mở incident, ghi timeline/decision, giao action, handover và tool outage chưa?

Bằng chứng có thể gồm incident template, channel convention, role matrix, timeline sample, decision/action record, test page, bridge exercise, fallback plan, handover record, access policy và kết quả tabletop. Bằng chứng cần gắn với service, môi trường, công cụ và phiên bản quy trình thực tế.

Nếu nhóm chỉ có chat room nhưng không có nơi lưu quyết định, hoặc timeline không có actor/timestamp, khả năng điều tra và bàn giao chưa được chứng minh. Nếu decision log không nêu người phê duyệt hoặc action không có owner, nhóm có thể không thực hiện được quyết định đã đưa ra. Các gap này cần có owner, deadline và điều kiện đóng trước khi ORR chấp nhận readiness hoặc phải được chấp nhận rủi ro theo thẩm quyền.

## Checklist chuẩn bị phối hợp và ghi nhận

- [ ] Có quy ước incident channel, tên kênh, link record và bridge khi cần.
- [ ] Có một nguồn chính thức lưu incident status, timeline, decisions và actions.
- [ ] Có vai trò IC, technical lead, scribe, communications lead và owner phù hợp severity.
- [ ] Primary/secondary biết cách mở kênh, mời người và escalation.
- [ ] Kênh kỹ thuật được tách khỏi stakeholder/customer/security communication theo policy.
- [ ] Người tham gia có quyền truy cập đúng phạm vi; vendor/external participant được kiểm soát.
- [ ] Timeline ghi event có ý nghĩa, actor, occurred_at, recorded_at và evidence reference.
- [ ] Timestamp dùng UTC/ISO 8601; timezone nguồn và clock drift được xử lý rõ.
- [ ] Fact, hypothesis, unknown, decision và action được phân biệt.
- [ ] Decision log ghi context, evidence, options, rationale, risk, decision-maker, approver và review condition.
- [ ] Action log có một owner, deadline, status, dependency và completion criteria.
- [ ] Handover chuyển incident owner, action và checkpoint với xác nhận takeover.
- [ ] Update cadence và mẫu status update được định nghĩa theo severity.
- [ ] Có fallback channel và nơi ghi tạm khi incident platform không khả dụng.
- [ ] Record/evidence có retention, access control, audit và xử lý dữ liệu nhạy cảm.
- [ ] Có diễn tập end-to-end cho page, channel, bridge, timeline, decision, action và handover.
- [ ] Finding từ diễn tập có owner, deadline và kết quả kiểm thử lại.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng từ công cụ hoặc diễn tập. Không đánh dấu đạt chỉ vì đã tạo channel template; phải chứng minh người trực mở được, người cần thiết tham gia được, quyết định được ghi nhận và người nhận ca sau tiếp quản được.

## Những sai lầm thường gặp

- **Dùng chat làm nơi lưu duy nhất:** lịch sử khó tìm, có thể hết retention và không phân biệt quyết định cuối. Chuyển mốc quan trọng sang incident record.
- **Không chỉ định IC hoặc scribe:** mọi người trao đổi nhưng không ai duy trì bức tranh chung hoặc timeline. Gán vai trò rõ theo severity.
- **Tạo nhiều channel không liên kết:** thông tin phân tán và quyết định bị mất. Chọn một channel chính và ghi link các kênh hỗ trợ.
- **Đưa giả thuyết thành sự thật:** nhóm chốt nguyên nhân quá sớm. Gắn nhãn fact/hypothesis và lưu evidence.
- **Chỉ ghi thời điểm nhập, không ghi thời điểm xảy ra:** timeline sai khi ghi trễ. Lưu occurred_at và recorded_at riêng.
- **Trộn timezone:** người ở vùng khác hiểu sai thứ tự. Dùng UTC làm chuẩn và hiển thị timezone rõ.
- **Ghi quyết định không có căn cứ hoặc approver:** không thể giải thích vì sao chọn hành động rủi ro. Lưu context, evidence, risk và authority.
- **Action không có owner hoặc deadline:** công việc bị bỏ lại sau cuộc gọi. Mỗi action cần một người chịu trách nhiệm và checkpoint.
- **Chỉnh sửa/xóa quyết định cũ:** mất lịch sử và khó hiểu vì sao phương án thay đổi. Tạo decision mới và tham chiếu record trước.
- **Không có kênh dự phòng:** sự cố của chat/SSO làm nhóm mất khả năng phối hợp. Diễn tập fallback độc lập.
- **Sao chép log nhạy cảm vào channel rộng:** mở rộng rủi ro dữ liệu. Lưu evidence ở kho hạn chế và chỉ chia sẻ reference.
- **Coi recording thay cho decision log:** người xem phải nghe lại toàn bộ cuộc gọi và vẫn khó xác định người phê duyệt. Ghi quyết định thành văn bản.
- **Handover chỉ gửi một đoạn chat:** người nhận không biết action nào còn mở và ai đang sở hữu. Dùng incident record và xác nhận takeover.
- **Không lưu evidence link có thể truy cập:** người điều tra sau không thể tái hiện kết quả. Kiểm tra quyền, retention và timestamp của reference.
- **Đóng incident trước khi chuyển follow-up:** action quan trọng bị mất khi channel archive. Chuyển sang ticket/problem record với owner và deadline.

Kênh phối hợp, incident timeline và decision log tạo nên trí nhớ chung của nhóm trong lúc ứng phó sự cố. Khi kênh có mục đích và owner rõ, sự kiện được ghi theo thời gian có thể kiểm chứng, quyết định có căn cứ và action có người chịu trách nhiệm, nhóm có thể phối hợp xuyên ca và xuyên team mà không phụ thuộc vào trí nhớ của một cá nhân. Đây là một phần bằng chứng thiết yếu để xác nhận dịch vụ sẵn sàng được vận hành và phục hồi an toàn trong production.
