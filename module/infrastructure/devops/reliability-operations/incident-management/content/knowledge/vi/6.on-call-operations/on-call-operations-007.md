# Bàn giao ca trực bằng tình trạng hệ thống, rủi ro và công việc mở

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **bàn giao ca trực (on-call handover)** là một lần **chuyển quyền chịu trách nhiệm vận hành có xác nhận**, không chỉ là thay tên trên lịch.
- Tổng hợp **tình trạng hệ thống tại thời điểm giao ca** bằng dữ kiện quan sát được: dịch vụ, SLI/SLO, cảnh báo, thay đổi, phụ thuộc và diễn biến gần đây.
- Phân biệt **sự cố đang diễn ra**, **rủi ro chưa thành sự cố** và **công việc mở**; biểu diễn cả ba với mức tác động, người chịu trách nhiệm, hành động và mốc kiểm tra cụ thể.
- Thực hiện giao ca giữa primary, backup, người trực mới và Incident Commander (IC) mà không làm mất người sở hữu incident hoặc bỏ quên công việc còn tồn.
- Xử lý tình huống giao ca khi incident Sev1 chưa khôi phục, ca mới không có quyền, người giao không thể liên hệ, mất công cụ hoặc sự cố phát sinh sát mốc đổi ca.
- Thiết kế mẫu bàn giao, kiểm thử bằng diễn tập và đo chất lượng để cải tiến runbook, lịch trực và postmortem không đổ lỗi.

Bài học thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**, nơi người học xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Một ca trực có thể kết thúc trong lịch, nhưng rủi ro và các tác vụ khôi phục có thể tiếp tục nhiều giờ hoặc nhiều ngày. Bàn giao đáng tin cậy bảo đảm **trách nhiệm ứng phó liên tục qua ranh giới thời gian và con người**.

> **Nguyên tắc:** Một bản bàn giao tốt cho phép người nhận trả lời ngay: “Hệ thống đang ở trạng thái nào? Điều gì có thể xấu đi? Việc gì chưa xong? Ai đang làm từng việc? Tôi phải hành động khi nào và làm sao biết mình đã nhận trách nhiệm?”. Nếu chưa trả lời được, ca chưa được bàn giao an toàn.

## 1. Bàn giao ca là chuyển trách nhiệm, không chỉ chuyển thông tin

Lịch on-call xác định **ai sẽ nhận cảnh báo mới** từ một mốc thời gian. Bàn giao ca xác định **người nào nắm bối cảnh và trách nhiệm thực tế** với tình trạng vận hành hiện tại, incident đang mở, thay đổi tạm và công việc chưa hoàn tất.

Một thay đổi lịch tự động không bảo đảm các điều kiện sau:

- Người mới biết một thành phần đang bị suy giảm nhưng alert đã tạm im lặng.
- Người mới hiểu lý do một feature flag đang ở chế độ khẩn cấp và điều kiện quay về bình thường.
- Incident đã có IC riêng và technical responder đang xử lý xuyên ca; không ai được tự ý thay thế vai trò khi chưa có quyết định.
- Nhà cung cấp đang điều tra lỗi; có mốc cập nhật và số ticket cần theo dõi.
- Có hàng đợi tồn, dữ liệu chưa đối soát hoặc nhiệm vụ khôi phục còn mở.
- Người mới có quyền truy cập để tiếp tục thao tác an toàn và nhận được pager thực tế.

Nếu chỉ gửi “ca tới ổn nhé, hôm nay có ít alert”, người nhận dễ bỏ lỡ các **nguy cơ còn sống nhưng không phát cảnh báo mới**.

### 1.1. Ba đầu ra cốt lõi

| Đầu ra | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Tình trạng hệ thống (system state)** | Dịch vụ hiện ra sao và bằng chứng ở đâu? | Payment API đã khôi phục tỷ lệ giao dịch nhưng queue retry vẫn cao |
| **Rủi ro đang mở (open risks)** | Điều gì có thể trở nên nguy hiểm và dấu hiệu nào cần phản ứng? | Failover đang giữ tải ở vùng dự phòng; nếu độ trễ vượt ngưỡng phải gọi đội nền tảng |
| **Công việc chưa hoàn tất (open work)** | Ai cần làm gì, tới khi nào, kết quả mong đợi ra sao? | Chi kiểm tra đối soát 500 giao dịch vào 10:00 ICT, báo trong incident |

Cả ba cần đi cùng **mốc thời gian, mức chắc chắn và người chịu trách nhiệm**. Trạng thái không có timestamp có thể đã cũ; rủi ro không có trigger sẽ khó nhận biết; công việc không có owner/deadline có thể bị quên.

### 1.2. Phân biệt những loại chuyển giao

| Loại chuyển giao | Thứ được chuyển | Điều kiện kết thúc |
| --- | --- | --- |
| **Đổi người trực theo lịch** | Quyền nhận alert mới cho phạm vi dịch vụ/giờ hỗ trợ | Lịch, override và routing có hiệu lực; người mới xác minh nhận page |
| **Bàn giao trạng thái vận hành** | Bối cảnh hệ thống, rủi ro, cảnh báo, thay đổi, việc còn mở | Người nhận đọc lại/đối thoại và xác nhận những gì đang sở hữu |
| **Bàn giao đầu việc kỹ thuật** | Một nhiệm vụ cụ thể như kiểm tra queue/rollback | Người được giao xác nhận nhiệm vụ, kết quả mong đợi và mốc cập nhật |
| **Bàn giao trách nhiệm responder trong incident** | Điều tra/giảm thiểu đang thực hiện, quyền thao tác | IC hoặc đầu mối được ủy quyền chấp thuận phân công mới và người nhận ACK |
| **Bàn giao Incident Command** | Vai trò điều phối, mức severity, timeline, nhịp truyền thông và các quyết định | IC mới xác nhận nhận vai trò, công bố cho toàn bộ incident |
| **Bàn giao hậu sự cố** | Đối soát, theo dõi tái phát, ticket cải tiến, postmortem | Có chủ sở hữu riêng và kế hoạch theo dõi đến khi đóng |

**Không đồng nhất** việc lịch chuyển primary với việc IC hoặc toàn bộ responder của một incident đang mở tự động đổi người. Cần nêu rõ người tiếp tục xử lý và mốc chuyển vai trò nếu có.

## 2. Những người tham gia và ranh giới trách nhiệm

| Vai trò | Trước mốc giao ca | Tại mốc giao ca | Sau khi giao ca |
| --- | --- | --- | --- |
| **Primary ca cũ** | Chuẩn bị snapshot, rủi ro, nhiệm vụ và thay đổi đang mở | Trình bày, trả lời câu hỏi, xác nhận người mới nhận việc | Hoàn tất bàn giao; tiếp tục tham gia incident nếu được phân công rõ |
| **Primary ca mới** | Kiểm tra lịch, quyền, công cụ và tài liệu | Đọc lại trạng thái, hỏi điểm chưa rõ, xác nhận nhận ownership | Theo dõi các trigger và xử lý alert mới theo lịch |
| **Backup ca mới** | Sẵn sàng thay thế, biết phạm vi và tuyến escalation | Xác minh liên hệ, quyền và trách nhiệm khi primary không thể nhận | Nhận escalation hoặc tác vụ song song khi được giao |
| **Incident Commander** | Giữ tiến độ incident, mức severity, người phụ trách và truyền thông | Quyết định nếu cần đổi technical lead/IC, giữ mạch nhật ký | Điều phối đến khi khôi phục/đóng theo chính sách |
| **SME/đội phụ thuộc** | Duy trì đầu việc chuyên môn, cập nhật rủi ro | Xác nhận nhiệm vụ tiếp tục thuộc ai và lúc nào cập nhật | Tiếp tục điều tra/khắc phục phần được giao |
| **Người phụ trách truyền thông** | Nắm trạng thái đã xác minh và thời hạn cập nhật | Xác định ai cập nhật kế tiếp, kênh và nội dung đã duyệt | Truyền thông thống nhất, không tự suy đoán nguyên nhân |

**Người giao không được rời một incident quan trọng khi chưa có người nhận đủ điều kiện.** Ngược lại, người giao không nên bị giữ vô hạn vì lịch trực thiếu năng lực dự phòng: cần gọi IC/backup/quản lý trực để tổ chức thay thế và nghỉ phục hồi.

### 2.1. “Chủ sở hữu” nào phải được chỉ rõ?

Một incident có thể có nhiều owner khác nhau:

- **Service owner:** đội chịu trách nhiệm đối với dịch vụ và tác động khách hàng.
- **Incident Commander:** người điều phối chung, phân vai và phê duyệt nhịp cập nhật theo policy.
- **Technical action owner:** người chịu trách nhiệm một thao tác/kiểm tra cụ thể.
- **Risk owner:** người giám sát một nguy cơ và quyết định/kích hoạt hành động khi trigger xuất hiện.
- **Communication owner:** người giữ nhịp cập nhật stakeholder.
- **Open-work owner:** người hoàn tất việc tồn, có thể không trùng người trực ca sau.

Khi bàn giao, không viết đơn giản “chuyển toàn bộ cho An”. Cần tách **An sẽ nhận alert mới** khỏi **Bình đang điều tra database cho incident** và **Chi vẫn chủ trì đối soát giao dịch**.

## 3. Chuẩn bị dữ liệu tình trạng hệ thống (system snapshot)

Một snapshot cần đủ ngắn để đọc nhanh, nhưng đủ chính xác để hành động. Người giao không nên chỉ copy ảnh dashboard mà bỏ qua ý nghĩa và phạm vi của số liệu.

### 3.1. Tối thiểu gồm những gì?

| Nhóm | Dữ liệu cần ghi | Cách xác minh |
| --- | --- | --- |
| **Thời gian và phạm vi** | Thời điểm snapshot, múi giờ, dịch vụ, region, môi trường | Timestamp thống nhất; service catalog |
| **Sức khỏe dịch vụ** | SLI/SLO liên quan, tỷ lệ lỗi, độ trễ, kiểm tra đầu-cuối, xu hướng | Dashboard/monitoring có khoảng thời gian và link |
| **Cảnh báo** | Alert đang bắn, cảnh báo đã ACK, alert bị silence/inhibit, cảnh báo nhiễu cần theo dõi | Trang alert và chính sách im lặng có chủ sở hữu |
| **Incident và severity** | Incident ID, trạng thái, mức tác động, IC, responder, cập nhật kế tiếp | Incident record/bridge/timeline |
| **Thay đổi triển khai** | Bản phát hành, migration, feature flag, rollout, freeze, rollback khả dụng | Change log và trạng thái thực tế |
| **Năng lực và phụ thuộc** | Database, queue, external provider, region dự phòng, dung lượng còn lại | Dashboard và thông tin đầu mối chủ sở hữu |
| **Dữ liệu tồn** | Backlog, retry, dead-letter queue, giao dịch chưa đối soát, yêu cầu khách hàng chưa xử lý | Log/ticket/báo cáo nghiệp vụ phù hợp quyền |
| **Công cụ/giới hạn** | Mất quyền production, dashboard lỗi, pager chậm, runbook không còn đúng | Test truy cập, ticket vận hành |
| **Mức chắc chắn** | Điều gì đã xác minh, điều gì mới là giả thuyết | Dẫn nguồn và ghi “chưa rõ” khi cần |

### 3.2. Phân biệt trạng thái, đánh giá và giả thuyết

Một dòng bàn giao hữu ích nên có:

- **Quan sát:** “Tỷ lệ thanh toán thành công 98,7% trong 15 phút gần nhất tại region A, dashboard X lúc 08:45 ICT.”
- **Đánh giá:** “Đã vượt ngưỡng khôi phục tạm theo runbook, nhưng chưa đạt đủ thời gian quan sát để đóng incident.”
- **Chưa xác minh:** “Nghi lỗi xuất phát từ nhà cung cấp; chưa có xác nhận của vendor.”
- **Hành động:** “Nếu tỷ lệ giảm dưới ngưỡng incident đã quy định, gọi IC và đội tích hợp; người giám sát là primary ca mới.”

Đừng ghi “payment ổn” nếu vẫn có **hàng đợi tồn hoặc dữ liệu giao dịch chưa xác minh**. Sức khỏe hệ thống tại thời điểm bàn giao có thể khác sức khỏe nghiệp vụ sau khi tác động đã giảm.

### 3.3. Bảng snapshot minh họa

Giả sử dịch vụ Payment API đang chạy trên hai vùng. Các thông số dưới đây **giả định để thực hành**:

| Hạng mục | Trạng thái tại **08:45 ICT** | Bằng chứng / hành động |
| --- | --- | --- |
| Payment API production | Tỷ lệ thành công 98,7%/15 phút; còn dưới SLO thường lệ của dịch vụ | Dashboard thanh toán; giám sát theo runbook |
| Region A | Đang phục vụ khoảng 40% traffic sau khi chuyển tải | Theo dõi latency và 5xx, không tăng tải khi chưa xác minh |
| Region B | Đang gánh 60%; dung lượng dự phòng giảm | Alert saturation đã đặt ngưỡng; gọi nền tảng nếu tăng |
| Payment queue | Còn 500 yêu cầu retry đang chờ xử lý | Job đối soát chưa hoàn tất; có owner |
| External provider | Vendor ticket chưa phản hồi kết luận | Mốc vendor cập nhật 10:00 ICT |
| Incident INC-EXAMPLE-52 | Sev1 đã giảm ảnh hưởng nhưng chưa xác minh khôi phục đầy đủ | IC vẫn giữ điều phối, cập nhật tiếp lúc 09:00 ICT |
| Feature flag | Chế độ dự phòng đang bật | Chỉ tắt theo quyết định của technical lead/IC và điều kiện rollback |

Tuy là ví dụ, bảng cho thấy snapshot cần thể hiện cả **cấu hình tạm thời và rủi ro dẫn xuất**, không chỉ một con số trung bình.

## 4. Lập sổ rủi ro đang mở (risk register)

Rủi ro là **điều có thể trở thành vấn đề hoặc làm nặng thêm sự cố** dù chưa phát ra alert. Bản bàn giao chỉ viết “có rủi ro về database” sẽ khiến người mới không biết cần quan sát hay làm gì.

### 4.1. Một rủi ro cần những thuộc tính nào?

| Trường | Ý nghĩa |
| --- | --- |
| **Risk ID và phạm vi** | Rủi ro gắn với dịch vụ/region/incident/change nào |
| **Mô tả cụ thể** | Điều gì có thể xảy ra; tác động dự kiến đến người dùng, dữ liệu, vận hành |
| **Điều kiện kích hoạt (trigger)** | Chỉ số, sự kiện hoặc mốc thời gian báo cần hành động |
| **Khả năng và mức tác động** | Đánh giá định tính, có thể nêu độ chắc chắn; không bịa xác suất |
| **Biện pháp đang áp dụng** | Workaround, giới hạn tải, quan sát, kiểm soát phòng ngừa |
| **Hành động khi trigger xảy ra** | Gọi ai, dùng runbook nào, mở/tăng severity khi nào, quyết định nào cần duyệt |
| **Owner** | Một người/nhóm chính theo dõi và xác nhận trách nhiệm |
| **Mốc rà soát và điều kiện đóng** | Khi nào xem lại, bằng chứng nào đủ để loại khỏi bản bàn giao |

### 4.2. Ví dụ sổ rủi ro

| ID | Rủi ro và tác động | Trigger / hành động | Owner / rà soát |
| --- | --- | --- | --- |
| **R-01** | Region B đang phục vụ tải cao sau failover; khả năng suy giảm độ trễ | Khi saturation vượt ngưỡng dashboard/runbook: gọi Platform, đánh giá chia tải | Primary ca mới / 09:15 ICT |
| **R-02** | 500 yêu cầu thanh toán chờ retry; nguy cơ giao dịch trùng hoặc cần đối soát | Khi backlog không giảm hoặc đối soát phát hiện lệch: gọi Data & Payment, giữ incident mở theo tiêu chí | Chi / 10:00 ICT |
| **R-03** | Feature flag dự phòng bật ngoài cấu hình thông thường; có thể phát sinh chi phí | Không tự tắt; cần decision của IC/owner theo điều kiện rollback | Technical lead / 09:30 ICT |
| **R-04** | Vendor chưa xác nhận nguyên nhân; vấn đề có thể tái diễn | Nếu error rate tăng theo tín hiệu đã định: liên hệ vendor và cập nhật incident | Đội tích hợp / 10:00 ICT |

**Trigger phải gắn một hành động cụ thể.** Rủi ro không có owner và mốc rà soát có thể tồn tại vô thời hạn, đặc biệt nếu silence/feature flag đã che triệu chứng.

### 4.3. Rủi ro về bảo mật, dữ liệu và quyền truy cập

Thông tin phải đủ cho người trực phản hồi nhưng vẫn bảo vệ bí mật:

- Nếu có dấu hiệu xâm nhập, bàn giao **incident ID, mức nghiêm trọng, đội Security và quy trình bảo toàn chứng cứ**, không dán token hay dữ liệu cá nhân vào tài liệu chung.
- Với giao dịch hoặc dữ liệu nhạy cảm, nêu **phạm vi chưa đối soát, chủ sở hữu và tiêu chí xác minh**; không đưa chi tiết định danh khách hàng vào kênh không được phép.
- Nếu người nhận thiếu quyền truy cập, đó là **rủi ro vận hành phải giải quyết trước khi trao quyền trực độc lập**, không phải chú thích có thể bỏ qua.

## 5. Theo dõi công việc mở thành nhiệm vụ có thể tiếp quản

**Open work** bao gồm mọi hành động chưa hoàn tất và cần tiếp tục sau mốc giao ca: incident, vendor ticket, xác minh dữ liệu, dọn backlog, rollback tạm, thay đổi alert, cập nhật stakeholder, sửa runbook hoặc postmortem.

### 5.1. Định dạng một nhiệm vụ tốt

Một nhiệm vụ mở cần tối thiểu:

1. **ID hoặc link** đến incident/ticket/change để chống trùng.
2. **Kết quả mong đợi (definition of done)**, không chỉ mô tả hoạt động.
3. **Người chịu trách nhiệm chính**, thêm người hỗ trợ nếu cần.
4. **Trạng thái hiện tại** và bằng chứng tiến độ.
5. **Bước tiếp theo rõ ràng**, phụ thuộc hoặc phê duyệt đang chờ.
6. **Hạn hoặc mốc kiểm tra lại**, kèm múi giờ.
7. **Độ ưu tiên theo tác động**, trigger phải page nếu tình hình xấu.
8. **Điều kiện đóng/bàn giao** và nơi lưu bằng chứng.

Ví dụ câu yếu: “Nhớ kiểm tra queue”. Câu có thể hành động: “TASK-15: Chi kiểm tra queue retry của Payment API lúc 10:00 ICT; xác nhận backlog về ngưỡng runbook và đối soát không phát hiện giao dịch trùng; nếu tồn đọng tăng hoặc phát hiện sai lệch, gọi IC/Data Platform; cập nhật ticket trước 10:15 ICT.”

### 5.2. Danh sách công việc mở minh họa

| ID / liên kết | Trạng thái | Bước tiếp theo và tiêu chí hoàn tất | Owner | Mốc theo dõi |
| --- | --- | --- | --- | --- |
| **INC-EXAMPLE-52** | Incident Sev1 đã giảm tác động, chưa đóng | Xác minh SLI, giao dịch đầu-cuối, queue, dữ liệu trước khi IC xác nhận khôi phục | IC và technical lead | 09:00 ICT |
| **TASK-15** | Chưa đối soát 500 yêu cầu retry | Đối soát hoàn tất, không còn sai lệch chưa có owner | Chi | 10:00 ICT |
| **CHG-08** | Failover flag còn bật | Đánh giá điều kiện trở về cấu hình chuẩn, người có thẩm quyền quyết định | Technical lead | 09:30 ICT |
| **VENDOR-21** | Đang chờ phản hồi | Lấy cập nhật từ nhà cung cấp, ghi vào incident và đánh giá impact | Đội tích hợp | 10:00 ICT |
| **OPS-33** | Silence alert trong cửa sổ có kiểm soát | Kiểm tra hạn hết, bỏ silence khi an toàn; xác nhận alert tự hoạt động lại | Primary mới | 09:20 ICT |

Tất cả ID, con số và mốc giờ ở đây **chỉ để minh họa**. Trong vận hành thật, link tới nguồn dữ liệu chính thức và cập nhật tình trạng ở **một nơi có người sở hữu**. Một ghi chú bàn giao không nên trở thành danh sách song song, khiến ticket đã đóng nhưng người trực vẫn tưởng đang mở.

### 5.3. Phân biệt loại việc theo tính khẩn cấp

| Loại | Ví dụ | Cách chuyển |
| --- | --- | --- |
| **Phải tiếp tục ngay** | Sev1 còn tác động, thay đổi đang triển khai, dữ liệu có nguy cơ mất | Bàn giao đồng bộ có người xác nhận; IC điều phối |
| **Phải theo dõi theo trigger** | Hệ thống vừa failover, headroom thấp, cảnh báo vừa silence | Risk register + dashboard/runbook + người theo dõi |
| **Có mốc rõ trong ca** | Vendor callback, đối soát queue, hết hạn chứng chỉ gần kề | Ticket có owner và mốc kiểm tra |
| **Cải tiến không khẩn cấp** | Tối ưu alert, bổ sung dashboard, chỉnh runbook | Backlog chủ sở hữu; không cần page ngoài giờ nếu không có tác động |
| **Hậu sự cố** | Postmortem, cập nhật status page, phân tích chi phí | Giao cho vai trò thích hợp, theo quy trình hậu sự cố |

Không dùng pager để nhắc một tác vụ backlog bình thường; đồng thời đừng chuyển một rủi ro dữ liệu nghiêm trọng thành “việc mai làm” chỉ vì ca sắp hết.

## 6. Quy trình bàn giao chuẩn từ chuẩn bị đến xác nhận

### 6.1. Thời điểm chuẩn bị

Có thể thực hiện trong một **khoảng chồng lấn giao ca đã thống nhất**, ví dụ 10–15 phút với dịch vụ quan trọng; đây là số liệu minh họa, không phải chuẩn bắt buộc.

~~~mermaid
flowchart TD
    A["Người giao tổng hợp trạng thái hệ thống"] --> B["Rà soát rủi ro và công việc mở"]
    B --> C["Xác minh owner, thời hạn, quyền và lịch"]
    C --> D["Trao đổi đồng bộ / gửi handover có cấu trúc"]
    D --> E{"Người nhận hiểu và xác nhận nhận ca?"}
    E -- "Chưa" --> F["Làm rõ, bổ sung nguồn lực / gọi backup hoặc IC"]
    F --> D
    E -- "Đã xác nhận" --> G["Ghi mốc giao nhận + kiểm tra pager routing"]
    G --> H["Theo dõi đầu ca và xử lý điểm tồn"]
~~~

### 6.2. Từng bước

1. **Chụp trạng thái có timestamp:** người giao xem dashboard, alert, incident, change log, các phụ thuộc và queue. Ghi rõ mốc dữ liệu.
2. **Tập hợp rủi ro:** xác định trạng thái tạm, chỉ số bất thường, các biện pháp bảo vệ đang bật và điều kiện cần hành động.
3. **Rà soát tất cả công việc mở:** lọc từ incident/ticket/change/vendor theo phạm vi, giao owner và mốc kiểm tra, tránh trùng lặp.
4. **Kiểm tra lịch và năng lực nhận ca:** người mới có mặt, đúng primary/backup, có quyền và phương tiện nhận page.
5. **Trao đổi bằng văn bản và đồng bộ khi cần:** ưu tiên truyền đạt trực tiếp phần Sev1/Sev2 còn mở, thao tác rủi ro cao, rollback, silence và dữ liệu chưa đối soát.
6. **Người nhận nhắc lại các điểm quan trọng:** hệ thống khỏe đến đâu, ba rủi ro chính, việc cần làm ngay, ai đang giữ incident/IC, khi nào gọi hỗ trợ.
7. **Xác nhận nhận trách nhiệm:** mốc giờ, tên người giao/nhận, phạm vi dịch vụ, ngoại lệ và owner của việc chưa hoàn tất.
8. **Kiểm tra sau chuyển ca:** xác nhận alert mới thực sự route đúng người; nhiệm vụ trọng yếu không bị mất theo ca.

Ở bước 3, danh sách truy vấn từ nguồn chính thức có thể gồm những ticket được nhóm sở hữu đánh dấu theo ca; **không cần chép toàn bộ backlog nhiều tháng**, chỉ đưa những việc ảnh hưởng khả năng trực an toàn hoặc có hành động trong khung tiếp theo.

### 6.3. Mẫu xác nhận của người nhận

> **09:00 ICT – Xác nhận nhận primary Payment API production.** Tôi đã kiểm tra pager, dashboard và quyền đọc production. Nhận theo dõi Region B headroom, silence OPS-33 hết hạn lúc 09:20 và cập nhật tình trạng tới IC theo yêu cầu. INC-EXAMPLE-52 vẫn do IC hiện tại điều phối; technical lead đang tiếp tục xử lý và chưa bàn giao vai trò đó. TASK-15 do Chi đối soát lúc 10:00. Tôi sẽ gọi backup/IC nếu trigger đã mô tả xuất hiện hoặc không thể theo dõi.

Nội dung xác nhận **nói rõ điều đã nhận và điều chưa nhận**. Tên người trong lịch không tự động thay thế các owner chuyên trách.

## 7. Bàn giao khi incident chưa khôi phục

Đây là tình huống có rủi ro cao nhất vì người mới vừa học bối cảnh vừa phải phản hồi dưới áp lực.

### 7.1. Những điểm bắt buộc trong handover incident

| Nhóm | Thông tin phải nêu |
| --- | --- |
| **Incident ID / severity** | Mức ảnh hưởng, thời điểm bắt đầu, người dùng/dịch vụ/region bị tác động |
| **Vai trò** | IC hiện tại, technical lead, SMEs, người truyền thông, scribe và owner công việc |
| **Mục tiêu ứng phó** | Đang cố giảm tác động nào, phương án chính/phụ, điều kiện dừng |
| **Timeline quan trọng** | Các mốc triển khai, phát hiện, triệu chứng, quyết định và kết quả |
| **Đã thử** | Chẩn đoán, runbook, rollback/feature flag, thay đổi production và kết quả, tránh lặp hành động rủi ro |
| **Chưa biết** | Giả thuyết còn mở, dấu hiệu mâu thuẫn, phép thử cần làm tiếp |
| **Rủi ro và guardrail** | Nguy cơ dữ liệu, tải còn lại, thay đổi cần phê duyệt, mốc rollback |
| **Truyền thông** | Thông báo cuối, sự thật được phép chia sẻ, thời điểm cập nhật tiếp |
| **Xác minh phục hồi** | SLI, synthetic/end-to-end, dữ liệu, backlog và thời gian quan sát cần thiết |
| **Chủ sở hữu mới** | Ai tiếp tục điều tra và ai giữ IC; mốc từng người nhận trách nhiệm |

### 7.2. Lựa chọn mô hình bàn giao xuyên ca

**Phương án A — IC và technical lead hiện tại tiếp tục** đến khi ổn định: người trực mới nhận pager và hỗ trợ việc khác. Cần bảo đảm lịch nghỉ, sức khỏe và khả năng huy động người thay thế.

**Phương án B — Chuyển technical lead/responder, IC giữ nguyên:** thường phù hợp khi ca kỹ thuật hết giờ nhưng IC vẫn có thể điều phối. Người mới cần handover trực tiếp các thay đổi, runbook, giả thuyết và tác vụ trong tiến trình.

**Phương án C — Chuyển IC:** cần một lần giao trách nhiệm điều phối riêng, nêu tất cả responder, incident bridge, nhịp cập nhật, quyết định đang chờ và stakeholder; IC mới xác nhận và công bố trong kênh chung.

Không nên chuyển đồng thời mọi vai trò chỉ vì đồng hồ đã đến mốc nếu đang thực hiện thay đổi production nguy cơ cao. IC cân nhắc **điểm chuyển an toàn** và mức mệt mỏi của người trực cũ, huy động đủ người để duy trì liên tục.

### 7.3. Không đóng incident chỉ vì biểu đồ xanh

Khi workaround đã giảm lỗi nhưng còn dữ liệu chưa đối soát, backlog, retry hoặc nghĩa vụ khách hàng, handover phải nêu:

- Khả năng phục vụ hiện tại và dữ liệu chứng minh.
- Phạm vi người dùng còn ảnh hưởng và dấu hiệu tái phát.
- Việc dữ liệu nào chưa xác minh, ai kiểm tra, cách phát hiện giao dịch trùng/mất.
- Mốc quan sát và tiêu chí để IC/người được ủy quyền xác nhận khôi phục.
- Ai gửi cập nhật tới khách hàng, vendor và stakeholder.

**Khôi phục kỹ thuật** và **hoàn tất ảnh hưởng nghiệp vụ** có thể ở những thời điểm khác nhau; bàn giao cần bảo toàn cả hai đường trách nhiệm.

## 8. Bàn giao thay đổi tạm, silence và điều kiện rollback

Một trong những lỗi nguy hiểm là người trực mới không biết hệ thống đang khác cấu hình chuẩn.

### 8.1. Những thay đổi cần ghi rõ

- **Feature flag/circuit breaker:** đang ở trạng thái nào, ai bật, vì sao, điều kiện tắt hoặc giữ.
- **Traffic shifting/failover:** vùng nào đang nhận tải, headroom còn lại, cơ chế rollback.
- **Config hoặc hotfix:** phiên bản, phạm vi, liên kết change, cảnh báo phát sinh.
- **Migration/schema/job:** bước nào đã hoàn tất, còn tiến trình nào đang chạy, dấu hiệu dừng.
- **Alert silence/inhibition:** ID, lý do, owner, phạm vi, thời hạn hết, cách đảm bảo alert sau khi mở lại.
- **Security controls:** ngoại lệ tạm, người phê duyệt, giới hạn thời gian, yêu cầu rà soát.
- **Maintenance window:** giờ bắt đầu/kết thúc, quy tắc paging khi có tác động ngoài dự kiến.

### 8.2. Mẫu ghi thay đổi tạm

| Trường | Ví dụ |
| --- | --- |
| Thay đổi | `CHG-08: payment-provider-fallback = enabled` |
| Nguyên nhân | Nhà cung cấp chính lỗi, workaround giảm tác động |
| Hiệu lực | 08:10 ICT, theo quyết định incident |
| Chủ sở hữu | Technical lead Core Payment |
| Rủi ro | Chi phí cao hơn, vùng B gánh tải |
| Theo dõi | Payment success, region B latency/saturation, backlog retry |
| Trigger đánh giá lại | Tác động tăng, giới hạn tải bị chạm hoặc vendor phục hồi được xác minh |
| Trả về cấu hình chuẩn | Theo quyết định IC/người có thẩm quyền và runbook rollback |
| Người chịu trách nhiệm kiểm tra | Technical lead lúc 09:30 ICT |

**Không tự ý hoàn nguyên một thay đổi tạm chỉ vì ca trước đã kết thúc.** Người nhận cần biết quyền quyết định và điều kiện kiểm tra trước khi thay đổi trạng thái.

## 9. Bàn giao rủi ro và công việc từ nhiều đội phụ thuộc

Một incident có thể ảnh hưởng Payment API, database, network và nhà cung cấp thanh toán. Nếu mỗi đội chỉ bàn giao riêng mà không đồng bộ, sẽ xảy ra “đã giao cho đội khác” nhưng không ai theo dõi tác động chung.

### 9.1. Mô hình ownership theo hạng mục

| Phạm vi | Đội chịu trách nhiệm | Việc đang thực hiện | Đầu mối xác minh kết quả |
| --- | --- | --- | --- |
| Payment API / trải nghiệm thanh toán | Core Payment | Giám sát SLI và rollback ở ứng dụng | Technical lead Payment |
| Database dùng chung | Data Platform | Điều tra pool/replica và xác minh tính nhất quán | Data Platform responder |
| Nhà cung cấp thanh toán | Đội tích hợp/vendor contact | Theo dõi ticket và phản hồi từ vendor | Integrations owner |
| Incident xuyên nhiều đội | IC | Phân vai, mốc cập nhật, quyết định chung | IC hiện tại hoặc IC mới có ACK |
| Dữ liệu nghiệp vụ | Data/Finance owner được ủy quyền | Đối soát, xử lý giao dịch trùng/thiếu | Người sở hữu đối soát |

Từng đội có thể đổi người trực ở thời điểm khác nhau. **IC cần duy trì cùng một trạng thái chung**, có đầu mối mới được cập nhật kịp thời. Nếu một đội chưa xác nhận người nhận, IC và đội liên quan tiếp tục escalation theo chính sách, tránh bỏ trống trách nhiệm của phần việc.

### 9.2. Quy tắc bàn giao đa đội

1. Mỗi nhiệm vụ phụ thuộc có **đội và người nhận cụ thể**, trạng thái và mốc cập nhật.
2. Mọi thay đổi quan trọng trong vùng phụ thuộc được ghi về **incident timeline chính**.
3. Đội sản phẩm vẫn chịu trách nhiệm kiểm tra hành trình người dùng, dù lỗi nằm ở hạ tầng.
4. Khi ca của SME thay đổi, giao đầu việc chuyên môn **có xác nhận**; không tự xóa trách nhiệm kỹ thuật ở bản ghi incident.
5. Khi có quyết định kinh doanh/quản lý, ghi người có thẩm quyền, phạm vi và điều kiện thực thi.
6. Kết quả giảm thiểu và tiêu chí khôi phục phải được các bên liên quan kiểm tra trước khi đóng.

## 10. Mẫu Markdown bàn giao ca có thể dùng ngay

Mẫu sau là **ví dụ cấu trúc**, cần thay giá trị bằng dữ liệu thật và liên kết tới nguồn được kiểm soát. Không điền mật khẩu, token, số điện thoại cá nhân hoặc dữ liệu khách hàng nhạy cảm vào tài liệu chia sẻ rộng.

~~~markdown
# ON-CALL HANDOVER — <service / phạm vi>

## 1. Thông tin ca
- Snapshot lúc: <YYYY-MM-DD HH:mm TZ>
- Dịch vụ / môi trường / region:
- Giờ ca cũ kết thúc, ca mới bắt đầu:
- Người giao primary / backup:
- Người nhận primary / backup:
- Lịch chính thức, pager policy, kênh liên hệ dự phòng:
- Trạng thái xác nhận: DRAFT / ACCEPTED / ESCALATED
- Mốc xác nhận nhận ca:

## 2. Tình trạng hệ thống
- Tổng quan: HEALTHY / DEGRADED / ACTIVE INCIDENT / UNKNOWN
- SLI/SLO, xu hướng và khoảng quan sát:
- Dashboard / logs / traces / synthetic checks:
- Alert đang hoạt động, ACK, silence/inhibition:
- Deployment, thay đổi cấu hình, feature flags, failover:
- Trạng thái database, queue, nhà cung cấp và phụ thuộc:
- Điều chưa chắc chắn, dữ liệu còn thiếu:

## 3. Incident đang mở
| ID | Severity / tác động | IC / responder | Hiện trạng | Hành động tiếp / cập nhật |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## 4. Rủi ro đang mở
| ID | Nguy cơ / tác động | Trigger / hành động | Owner | Mốc xem lại |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## 5. Công việc chưa hoàn tất
| Ticket / change | Kết quả cần đạt | Owner | Trạng thái và bước tiếp | Hạn / dependency |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## 6. Thay đổi tạm và điều kiện rollback
- Thay đổi, phiên bản, lý do:
- Ai phê duyệt và ai thực thi:
- Rủi ro / điều kiện dừng:
- Khi nào / ai được quay về trạng thái chuẩn:
- Mốc kiểm tra kế tiếp:

## 7. Các mốc phải chú ý trong ca tới
- <HH:mm TZ> — <Việc gì> — <Ai nhận> — <Trigger nếu xấu>
- <HH:mm TZ> — <Việc gì> — <Ai nhận> — <Kênh cập nhật>

## 8. Xác nhận nhận ca
- Người nhận đã kiểm tra pager, dashboard, quyền và runbook: YES / NO
- Các rủi ro/nhiệm vụ được nhận:
- Các nhiệm vụ vẫn thuộc owner ca trước / SME / IC:
- Điều còn vướng và tuyến escalation:
- Người nhận xác nhận lúc:
- Người giao xác nhận hoàn tất lúc:
~~~

**Nguồn sự thật:** bản handover là “cửa vào” giúp tổng hợp thông tin, còn status cuối của incident, ticket, change và lịch trực cần được cập nhật tại hệ thống chính thức tương ứng. Dùng liên kết và timestamp để tránh hai bản ghi mâu thuẫn.

### 10.1. Chất lượng bản bàn giao: so sánh yếu và tốt

| Bàn giao yếu | Bàn giao có thể hành động |
| --- | --- |
| “DB hơi chậm.” | “DB cluster A P95 query latency tăng trong 20 phút, chưa vượt ngưỡng incident; xem dashboard X, nếu vượt trigger trong runbook Y gọi Data Platform.” |
| “Chưa xong vụ thanh toán.” | “INC-EXAMPLE-52 Sev1 còn mở; IC hiện tại là Bình, technical lead Chi; 09:00 cập nhật, còn kiểm tra queue và giao dịch trùng.” |
| “Sắp hết silence.” | “OPS-33 silence alert X hết hạn 09:20 ICT; An ca mới kiểm tra alert hoạt động lại, không kéo dài nếu thiếu phê duyệt.” |
| “Đã nhờ vendor.” | “VENDOR-21 chờ vendor trả lời 10:00 ICT; đội Integrations sở hữu, cập nhật kết quả vào INC-EXAMPLE-52; quá hạn gọi tuyến hỗ trợ hợp đồng.” |
| “Hệ thống đang ổn.” | “SLI trong ngưỡng giảm thiểu nhưng chưa đủ thời gian quan sát; region B đang gánh tải, theo dõi headroom và các trigger R-01.” |

## 11. Case study: sự cố thanh toán kéo dài qua mốc đổi ca

**Bối cảnh giả định:** Payment API production có một Sev1 vừa được giảm tác động bằng chuyển lưu lượng. Ca cũ từ 21:00 đến **09:00 ICT** do **Bình primary, Dũng backup**. Ca mới từ 09:00 do **An primary, Chi backup**. IC hiện tại là **Hà**, không trùng primary. Sự cố còn queue retry và kiểm tra dữ liệu.

### 11.1. Trước giao ca

| Giờ ICT | Sự kiện | Ý nghĩa bàn giao |
| --- | --- | --- |
| **08:20** | Tỷ lệ thanh toán thành công tăng sau khi chuyển lưu lượng; failover đang hoạt động | Đã giảm tác động nhưng chưa được khẳng định khôi phục hoàn toàn |
| **08:35** | Database không còn lỗi lớn; queue vẫn còn 500 yêu cầu retry | Có nhiệm vụ đối soát và giám sát backlog |
| **08:43** | Bình tổng hợp dashboard, incident ID, thay đổi tạm, các rủi ro | Snapshot có timestamp |
| **08:47** | Chi (technical lead) xác nhận tiếp tục xử lý việc dữ liệu; Hà tiếp tục IC | Không đổi mọi vai trò theo lịch |
| **08:50** | Bình trao đổi với An và Dũng/Chi, nhấn rủi ro region B và silence | Người nhận đặt câu hỏi và nhắc lại |
| **08:57** | An kiểm tra pager, dashboard, quyền và tuyến backup | Sẵn sàng nhận alert mới |
| **09:00** | An xác nhận nhận primary trên lịch và các mục theo dõi R-01/OPS-33 | Có mốc ownership rõ |
| **09:05** | Hà cập nhật incident: IC vẫn là Hà, Chi vẫn technical lead, An theo dõi alert mới và headroom | Tránh hiểu lầm ca mới tự thành IC |
| **09:20** | An kiểm tra silence OPS-33 hết hạn và cảnh báo hoạt động lại | Một công việc mở được xác minh |
| **10:00** | Chi kiểm tra queue, dữ liệu và vendor callback | Mốc xác minh trước khi đóng incident |

### 11.2. Điều An phải hiểu ở 09:00

- **Trạng thái:** giao dịch mới đang phục vụ tốt hơn nhưng chưa có xác nhận khôi phục hoàn toàn; traffic đang phân bổ khác bình thường.
- **Rủi ro:** region B thiếu dư địa; nếu saturation/latency vượt ngưỡng đã định, phải gọi đội Platform và IC; không tự ý tăng tải.
- **Công việc:** silence hết hạn 09:20 do An theo dõi; đối soát 500 yêu cầu do Chi sở hữu; vendor update 10:00 do đội tích hợp theo dõi.
- **Ownership:** Hà vẫn IC; Chi tiếp tục lead xử lý kỹ thuật; An nhận pager và theo dõi rủi ro theo phạm vi, có Chi là backup ca mới.
- **Hành động cấm làm tùy tiện:** tắt failover flag hoặc kết luận đã phục hồi hoàn toàn khi chưa đánh giá dữ liệu và quyết định theo runbook/policy.
- **Liên lạc:** một kênh incident chính, nhịp cập nhật đã được Hà công bố.

### 11.3. Nếu An nhận thêm một Sev2 lúc 09:02

An là primary **đã nhận lịch** nên tiếp nhận cảnh báo mới, triage và mở ticket/incident theo tác động. Với Sev1 đang có người kỹ thuật và IC theo dõi, An cần thông báo tải mới và có thể nhờ Chi/đội khác hỗ trợ nếu quá năng lực. Không mặc nhiên gộp Sev2 vào Sev1 cũ chỉ vì thời gian gần nhau; cần bằng chứng liên hệ cùng nguyên nhân.

### 11.4. Nếu Bình phải rời đi trước khi An xác nhận

Dũng/backup hoặc tuyến cuối theo policy cần tiếp nhận tạm, có mốc ghi nhận và thông báo IC. Handover chưa được hoàn thành chỉ vì bản Markdown đã gửi. Người điều phối phải **tìm người nhận có khả năng**, kiểm tra pager routing và tránh khoảng hở coverage.

### 11.5. Nếu ca mới không có quyền xem dữ liệu đối soát

Không mượn tài khoản của Bình. An ghi rõ hạn chế, gọi Chi/đội có quyền phù hợp, yêu cầu cấp quyền theo thủ tục nếu cần và phân công tạm có xác nhận. Đây là rủi ro liên quan năng lực tiếp nhận, phải giải quyết ngay khi phát hiện.

### 11.6. Nếu biểu đồ xanh nhưng queue chưa được xác minh

IC không tuyên bố khôi phục toàn diện chỉ vì tỷ lệ lỗi thấp. Cần xác minh **giao dịch end-to-end, backlog, dữ liệu trùng/mất và tiêu chí theo dõi ổn định**. Nếu vẫn còn việc hậu sự cố nhưng tác động khẩn cấp đã kết thúc, IC có thể đóng incident theo policy và chuyển phần việc thành ticket có owner/mốc rõ. Quyết định này phải có bằng chứng và thông báo, không được chỉ “để ca sau tự biết”.

Tên và thời điểm trong tình huống đều **giả định cho đào tạo**.

## 12. Ngoại lệ: khi không thể bàn giao theo quy trình bình thường

### 12.1. Người nhận không phản hồi

Không có ACK của người nhận thì **bàn giao chưa hoàn tất**. Người giao hoặc điều phối viên:

1. Kiểm tra lịch và liên hệ bằng kênh chính.
2. Khi quá ngưỡng đã quy định, gọi **backup/tuyến escalation**.
3. Nếu cần, chỉ định người nhận tạm đã đủ năng lực và cập nhật lịch chính thức.
4. Ghi ca có khoảng trống hay không, ai đang giữ trách nhiệm trong thời gian chờ.
5. Sau đó kiểm tra vấn đề căn nguyên: lịch, nghỉ phép, thiếu nhân lực, pager hoặc kênh liên lạc.

Nếu người giao gặp tình huống sức khỏe/không thể tiếp tục, tổ chức phải dùng cơ chế trực dự phòng, không yêu cầu người đó trực vô hạn.

### 12.2. Sự cố bùng phát đúng lúc giao ca

Nếu một Sev1 xuất hiện sát mốc 09:00:

- **Bảo đảm một responder nhận và bắt đầu ứng phó ngay** theo routing thực tế.
- Xác định **mốc nào schedule có hiệu lực** và người nào thực sự đã ACK.
- Khi có IC, IC công bố ai giữ technical lead trong lúc bàn giao; không tự thay người giữa một thao tác production đang chạy.
- Người giao trao bối cảnh cần thiết, người nhận xác nhận hiểu và có khả năng thực thi.
- Ghi thời gian chuyển trách nhiệm và đường liên hệ, tránh hai người đồng thời thay đổi cấu hình.

Thời điểm đổi ca có thể được chọn linh hoạt theo rủi ro, nhưng **một người chịu trách nhiệm hợp lệ phải luôn hiện diện** trong giờ cam kết.

### 12.3. Không có mạng, dashboard hoặc hệ thống ticket

Bàn giao có thể dùng kênh dự phòng đã duyệt để truyền những dữ kiện tối thiểu: incident/severity, người chịu trách nhiệm, tác động, rủi ro, việc cần làm ngay, mốc tiếp theo và cách liên hệ. Khi công cụ chính phục hồi, **đối soát nội dung về nguồn chính thức**. Không gửi dữ liệu nhạy cảm qua kênh không được phép.

### 12.4. Múi giờ, ca đêm và follow-the-sun

- Ghi timestamp dạng **YYYY-MM-DD HH:mm +offset** hoặc UTC, kèm múi giờ hiển thị nếu cần.
- Trong mô hình follow-the-sun, chỉ rõ lúc nào trách nhiệm chuyển giữa khu vực và ai nhận incident đang mở.
- Chú ý thay đổi giờ mùa hè (DST) ở các khu vực áp dụng; thời gian địa phương có thể bị lặp hoặc bỏ qua.
- Lịch và công cụ paging phải phản ánh chính xác những override/ngày lễ và ca bù.
- Nhân sự vừa xử lý incident xuyên đêm cần được bàn giao để nghỉ phục hồi theo chính sách, giảm rủi ro quyết định sai do mệt mỏi.

## 13. Kiểm thử bàn giao bằng diễn tập

Một bản hướng dẫn đẹp chưa chứng minh ca sau có thể vận hành. Hãy thử bằng dữ liệu giả lập, alert thử hoặc diễn tập tabletop có người quan sát.

### 13.1. Bộ test tình huống

| ID | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **H01** | Ca bình thường, không có incident | Có snapshot, xác nhận lịch/pager, người nhận chủ động xác nhận |
| **H02** | Sev1 đang xử lý qua ca | IC, technical lead, responder và nhịp cập nhật không mất ownership |
| **H03** | Alert bị silence đến sau mốc giao ca | Có ID, owner, thời hạn, cách xác minh cảnh báo hoạt động lại |
| **H04** | Failover hoặc feature flag tạm đang bật | Người nhận hiểu rủi ro, điều kiện rollback và ai có quyền thay đổi |
| **H05** | Backlog dữ liệu chưa đối soát | Có owner và tiêu chí xác minh nghiệp vụ trước khi kết luận khôi phục |
| **H06** | Người nhận chưa có quyền production | Phát hiện trước khi nhận độc lập; bố trí người đủ quyền, không dùng tài khoản chung |
| **H07** | Người nhận không ACK handover | Backup/tuyến cuối được gọi; trách nhiệm trong khoảng chờ rõ |
| **H08** | Alert mới phát sát giờ đổi ca | Đúng người theo lịch có hiệu lực, không tạo khoảng hở hay xử lý trùng |
| **H09** | Vendor/SME đang xử lý qua hai ca | Có incident/ticket ID, người giữ follow-up và mốc cập nhật |
| **H10** | Hai incident đồng thời, người nhận quá tải | Phân phối người phụ trách, gọi backup/IC và ưu tiên theo tác động |
| **H11** | Hệ thống ticket/chat chính bị lỗi | Bàn giao qua fallback được phê duyệt, có đối soát khi phục hồi |
| **H12** | Người giao có giả thuyết sai được phát hiện sau đó | Người nhận phân biệt sự thật/giả thuyết, cập nhật trạng thái theo dữ kiện |
| **H13** | Lịch đổi đúng nhưng incident owner chưa đổi | Người nhận không tự xóa/đổi vai trò của IC/responder |
| **H14** | Risk trigger xảy ra sau khi giao ca | Người nhận gọi đúng tuyến và làm bước đã định nghĩa |
| **H15** | Dữ liệu nhạy cảm trong handover | Không phát tán qua kênh rộng; dùng liên kết/bằng chứng có phân quyền |

### 13.2. Cách đánh giá người nhận ca

Người đánh giá có thể yêu cầu người nhận **không nhìn lại người giao trong hai phút đầu** rồi trả lời:

1. Trạng thái hệ thống hiện tại là gì, dữ kiện cập nhật lúc nào?
2. Incident nào vẫn mở, ai là IC và technical lead?
3. Hai rủi ro ưu tiên là gì, trigger và hành động tương ứng?
4. Trong 30–60 phút tới, nhiệm vụ nào phải hoàn thành, ai sở hữu?
5. Feature flag, silence hay rollout nào đang khác trạng thái chuẩn?
6. Nếu người nhận không có quyền hoặc không liên hệ được SME, tuyến hỗ trợ nào được kích hoạt?
7. Điều kiện nào đủ xác nhận khôi phục, ai có quyền đóng incident?
8. Nếu một Sev1 mới xuất hiện ngay, pager có gửi đúng người đang trực không?

Đánh giá bằng **khả năng tìm đúng thông tin và quyết định an toàn**, không yêu cầu ghi nhớ toàn bộ log dài. Nếu không trả lời được, sửa mẫu, runbook, quyền truy cập hoặc bố trí thời gian overlap tốt hơn.

## 14. Đo lường chất lượng bàn giao và cải tiến

| Chỉ số | Cách đo gợi ý | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Tỷ lệ ca có xác nhận nhận** | Ca có người mới ACK handover trong khung cho phép / tổng ca cần bàn giao | Lịch không khớp, thiếu người, giao qua chat không xác nhận |
| **Handover completeness** | Tỷ lệ mục bắt buộc có đủ state/risk/work/owner/timestamp theo mẫu kiểm tra | Snapshot thiếu, công việc không có mốc hoặc owner |
| **Open-work ownership coverage** | Việc mở quan trọng có owner và mốc rõ / tổng việc quan trọng | Chuyển ticket vòng quanh, không ai nhận |
| **Rủi ro có trigger và người theo dõi** | Rủi ro còn mở có điều kiện hành động và owner / tổng rủi ro bàn giao | “Rủi ro DB” chung chung, không thể hành động |
| **Sự cố do mất bối cảnh giao ca** | Incident/alert có nguyên nhân góp phần là handover gap theo postmortem | Thiếu dữ kiện, thay đổi tạm không ghi, silence hết hạn |
| **Tỷ lệ page sai ngay sau giao ca** | Page tới sai người/tuyến hoặc chưa có responder trong cửa sổ chuyển ca | Override, cache lịch, timezone, thiết bị |
| **Chậm hành động với việc đến hạn** | Nhiệm vụ/mốc rủi ro bị lỡ do không bàn giao | Ticket chưa cập nhật, thiếu nhắc trigger |
| **Tải giao ca và mức mệt mỏi** | Thời lượng overlap, số incident xuyên ca, giờ thức xử lý | Đội thiếu năng lực, ca quá dài, không có nghỉ phục hồi |

### 14.1. Ví dụ công thức

~~~text
Open-work ownership coverage (%) =
    Số công việc mở quan trọng có owner hợp lệ và mốc theo dõi
    --------------------------------------------------------- × 100
                 Tổng số công việc mở quan trọng

Handover acknowledgment rate (%) =
    Số ca có người nhận xác nhận trong khung đã thỏa thuận
    ------------------------------------------------------ × 100
                      Tổng số ca cần bàn giao
~~~

Những chỉ số này chỉ phản ánh một phần chất lượng. Một checklist đạt 100% vẫn có thể vô ích nếu nội dung sao chép từ hôm qua hoặc không nêu rủi ro mới. Nên **lấy mẫu nội dung và diễn tập**, xem chất lượng việc nhận trách nhiệm thực tế và thời gian hành động khi trigger xảy ra.

### 14.2. Đưa phát hiện vào postmortem không đổ lỗi

Nếu giao ca góp phần kéo dài incident, thay vì hỏi “ai quên nhắc?”, nên hỏi:

- Lịch và handover có hiển thị **đúng người chịu trách nhiệm** không?
- Có đủ overlap/nguồn lực khi Sev1 kéo dài qua ca?
- Snapshot có thời điểm cập nhật, SLI và đường dẫn phù hợp?
- Risk register có trigger và owner hay chỉ là cảnh báo chung?
- Công việc mở có cùng một nguồn sự thật và thời hạn không?
- Người nhận có thể truy cập công cụ, runbook và dữ liệu cần thiết?
- Silence, feature flag và thay đổi tạm có cơ chế tự phát hiện khi gần hết hạn?
- Có thể giảm thao tác thủ công bằng template, query, bot thông báo hoặc dashboard mà không che mất trách nhiệm con người?

Đầu ra nên là **hành động có owner và tiêu chí hoàn tất**: sửa mẫu, tự điền dashboard, kiểm thử paging quanh giao ca, hoàn thiện runbook, bổ sung backup hoặc điều chỉnh mô hình ca.

## 15. Bài thực hành tổng hợp

### 15.1. Đề bài

Bạn là primary của ca mới cho Payment API, bắt đầu lúc **09:00 ICT**. Người giao gửi thông tin:

> “Đêm qua Payment API có lỗi; giờ nhìn khá ổn. Còn vài retry, vendor đang xem. Có một silence tạm. Chi đang làm việc với Data Platform. Ca mới nhận nhé.”

Biết thêm qua dashboard giả định:

- Payment success 98,7% trong 15 phút, thấp hơn ngưỡng vận hành bình thường.
- Region B đang gánh 60% tải do failover.
- Queue còn 500 yêu cầu, chưa có kết luận đối soát.
- Silence của một alert hết hạn 09:20 ICT.
- Incident Sev1 còn mở; IC tên Hà, cập nhật tiếp 09:00.
- Vendor callback hẹn 10:00; technical lead là Chi.

**Yêu cầu:**

1. Viết lại **snapshot 5–8 dòng** với timestamp, tác động, thay đổi tạm và điều chưa biết.
2. Lập **ít nhất ba rủi ro** có trigger, hành động, owner, mốc rà soát.
3. Lập **ít nhất bốn công việc mở** có kết quả mong đợi, người phụ trách và deadline.
4. Phân biệt **ai nhận pager mới**, **ai giữ IC** và **ai sở hữu đối soát dữ liệu**.
5. Viết câu xác nhận nhận ca: đã kiểm tra công cụ gì, nhận nhiệm vụ nào, chưa nhận nhiệm vụ nào?
6. Nêu hành động nếu primary mới không thể vào dashboard production hoặc người mới không ACK giao ca.

### 15.2. Gợi ý cách giải

**Snapshot:** “08:50 ICT, Payment API production đã giảm tác động sau failover, tỷ lệ giao dịch thành công 98,7%/15 phút, chưa xác nhận khôi phục hoàn toàn. Region B phục vụ khoảng 60% traffic. Queue còn 500 yêu cầu chờ đối soát; có rủi ro giao dịch trùng. Vendor chưa có kết luận, callback 10:00. Silence OPS-33 hết hạn 09:20. INC-EXAMPLE-52 Sev1 còn mở; Hà là IC, Chi technical lead.”

**Rủi ro:** R-01 headroom Region B; R-02 dữ liệu chưa đối soát; R-03 failover/feature flag đang tạm; R-04 silence sắp hết hạn. Mỗi mục cần trigger và owner. Không tự bịa ngưỡng cụ thể khi runbook chưa cung cấp: dẫn tới ngưỡng được phê duyệt và đánh dấu việc phải xác minh.

**Công việc:** xem risk R-01 đầu ca; kiểm tra silence lúc 09:20; Chi đối soát queue lúc 10:00; đội tích hợp cập nhật vendor callback; technical lead/IC quyết định điều kiện rollback. Dùng ticket/incident link để tránh tạo bản ghi song song.

**Ownership:** primary mới nhận alert mới và các mục giám sát được bàn giao; **Hà vẫn IC** và **Chi vẫn technical lead** đến khi có quyết định đổi vai trò. Trách nhiệm dữ liệu tiếp tục ở người/đội đối soát được giao.

**Xác nhận:** chỉ ghi đã nhận khi kiểm tra thực tế pager, dashboard, quyền, runbook và hiểu những trigger phải gọi hỗ trợ. Nếu thiếu quyền, tổ chức phải bố trí người đủ năng lực thay/đồng hành và giải quyết quyền theo quy trình; không mượn tài khoản của ca cũ.

### 15.3. Điều kiện đánh giá đạt

Một bài làm đạt nếu có:

- **Đúng thời điểm, đúng phạm vi và nguồn dữ kiện**; không đánh đồng quan sát với giả thuyết.
- **Ba nhóm thông tin**: state, risks, open work đều đủ.
- Mỗi việc quan trọng có **owner, hành động, điều kiện hoàn thành, mốc theo dõi**.
- Biết **phân vai IC, responder, primary/backup**; không mặc định chuyển tất cả cùng lịch.
- Nhận biết **rủi ro dữ liệu, thay đổi tạm và silence**, không đóng incident sớm.
- Có cơ chế **ACK bàn giao và escalation** khi người nhận không sẵn sàng.
- Không đưa dữ liệu nhạy cảm vào tài liệu công khai hoặc thao tác production vượt quyền.

## 16. Checklist sử dụng ngay trước khi đổi ca

### Tình trạng hệ thống

- [ ] Snapshot có timestamp/múi giờ và phạm vi service, environment, region.
- [ ] Đã kiểm tra SLI, dashboard, alerts, trạng thái incident và xu hướng gần đây.
- [ ] Ghi rõ điều đã xác minh, điều còn nghi ngờ và giới hạn dữ liệu.
- [ ] Đã nêu deployment, maintenance, failover, feature flags và silence hiện hành.
- [ ] Các dependency, vendor, queue và tình trạng dữ liệu có người theo dõi.

### Rủi ro và công việc mở

- [ ] Mỗi rủi ro quan trọng có trigger, hành động, owner, mốc rà soát và điều kiện đóng.
- [ ] Mỗi việc quan trọng có link chính thức, kết quả mong đợi, người nhận, hạn và bước tiếp.
- [ ] Có người nhận những việc tồn về dữ liệu, rollback, vendor callback và truyền thông.
- [ ] Biết nhiệm vụ nào phải tiếp tục ngay, nhiệm vụ nào theo trigger, nhiệm vụ nào chuyển backlog.
- [ ] Các thay đổi tạm không được tự ý hoàn nguyên khi chưa đủ điều kiện/phê duyệt.

### Ownership và xác nhận nhận ca

- [ ] Lịch primary/backup có hiệu lực đúng mốc, không trùng người và đủ năng lực.
- [ ] Người nhận đã thử pager, quyền truy cập, dashboard/runbook và kênh dự phòng.
- [ ] Với incident mở: IC, technical lead, SMEs, communications owner được ghi riêng.
- [ ] Người nhận đã xác nhận nhận trách nhiệm; không coi gửi tài liệu là đã hoàn tất.
- [ ] Nếu người nhận vắng hoặc thiếu quyền, có backup/escalation và người tạm phụ trách.
- [ ] Ghi mốc bàn giao và người liên quan, kiểm tra alert mới route đúng sau đổi ca.
- [ ] Có kế hoạch nghỉ phục hồi cho người xử lý incident kéo dài/xuyên đêm.

### Cải tiến sau ca

- [ ] Các mục đến hạn đã được cập nhật trong nguồn chính thức, không còn công việc “không owner”.
- [ ] Ghi lại khoảng trống handover, page sai, sai trạng thái và vấn đề quyền/công cụ.
- [ ] Cập nhật runbook/mẫu bàn giao, diễn tập và postmortem không đổ lỗi khi cần.

## Tổng kết

Bàn giao ca trực tốt phải mang theo **tình trạng hệ thống có bằng chứng, rủi ro có điều kiện hành động và công việc mở có người chịu trách nhiệm**. Mốc đổi tên trên schedule chỉ đảm bảo người nhận alert mới; các incident, thay đổi tạm và việc tồn cần được chuyển giao **có xác nhận và phân vai rõ**.

Khi ca mới hiểu **điều gì đang xảy ra, điều gì có thể xấu đi, ai làm việc gì và khi nào cần phản ứng**, quy trình Incident Command có thể tiếp tục xuyên ca mà không mất bối cảnh. Dùng snapshot, risk register, open-work tracker, diễn tập và postmortem không đổ lỗi để liên tục cải thiện giao ca, rút ngắn thời gian phát hiện đến giảm thiểu và xác minh khôi phục dịch vụ an toàn.
