# Thuật ngữ, vai trò và thứ tự học để tham gia xử lý sự cố

Bạn vừa tham gia đội vận hành một dịch vụ số và được thêm vào kênh ứng phó sự cố. Màn hình có cảnh báo tỷ lệ lỗi tăng, người trực nhắc tới “SEV2”, một kỹ sư khác hỏi “ai là IC?”, nhóm hỗ trợ yêu cầu “ETA”, còn người ghi biên bản đề nghị mọi người cập nhật “timeline”. Bạn biết cách đọc log và sửa mã nguồn nhưng chưa rõ **nên làm gì trước, ai được quyết định điều gì và lúc nào được coi là dịch vụ đã phục hồi**.

Đó là khoảng trống mà bài học này giải quyết. Để tham gia xử lý incident hiệu quả, bạn không cần trở thành chuyên gia của toàn bộ hạ tầng ngay từ ngày đầu. Trước hết, bạn cần một **ngôn ngữ chung**, hiểu **ranh giới trách nhiệm** và có **thứ tự học từ quan sát đến thực hành có giám sát**, sao cho sự hỗ trợ của bạn giảm tác động tới người dùng chứ không tạo thêm thay đổi không kiểm soát.

Đây là bài thuộc chương **Tổng quan** của module **DEVOPS_INCIDENT_MANAGEMENT**. Phạm vi module bao gồm phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung dưới đây là bản đồ khái niệm và lộ trình học để bạn biết khi nào sử dụng từng năng lực ấy.

> **Mục tiêu cuối cùng của ứng phó sự cố là bảo vệ người dùng và khôi phục dịch vụ an toàn.** Tìm nguyên nhân gốc, sửa mã và tối ưu quy trình đều quan trọng, nhưng chúng phải phục vụ mục tiêu này chứ không thay thế nó.

## 1. Kết quả học tập và đối tượng phù hợp

Sau bài học, bạn có thể:

1. Giải thích các thuật ngữ phổ biến từ event, alert, incident, SEV đến mitigation, restoration, postmortem và runbook.
2. Xác định vai trò của on-call responder, Incident Commander (IC), technical lead, communications lead, scribe, service owner và các bên hỗ trợ.
3. Phân biệt **người thực hiện thao tác** với **người điều phối**, **người phê duyệt theo thẩm quyền** và **người xác nhận kết quả nghiệp vụ**.
4. Mô tả vòng đời incident và sản phẩm đầu ra tối thiểu tại mỗi giai đoạn.
5. Sắp xếp thứ tự học từ kỹ năng đọc tín hiệu, đánh giá tác động, leo thang, hỗ trợ triage tới giảm thiểu an toàn, truyền thông và học hỏi sau sự cố.
6. Tham gia một buổi ứng phó ở vai trò phù hợp với năng lực, ghi lại bằng chứng và bàn giao rõ ràng.
7. Tự đánh giá mức sẵn sàng trước khi nhận nhiệm vụ on-call hoặc tham gia thực hiện thay đổi production.

Bài phù hợp với kỹ sư mới trực, người phát triển sản phẩm bắt đầu chịu trách nhiệm vận hành, QA, người phụ trách nền tảng, support liaison và các vai trò cần phối hợp trong incident. Không có yêu cầu người học phải biết trước một công cụ cụ thể như Kubernetes, Prometheus hay hệ thống ticket nào: **quy trình và tư duy có thể chuyển sang nhiều nền tảng khác nhau**.

## 2. Bức tranh chung: xử lý sự cố là một vòng đời

Trước khi học từng thuật ngữ, hãy đặt chúng trên cùng dòng công việc:

~~~mermaid
flowchart LR
    A["Quan sát<br/>event / telemetry"] --> B["Phát hiện<br/>alert / report"]
    B --> C["Triage<br/>impact / SEV"]
    C --> D["Khai báo & chỉ huy<br/>incident / IC"]
    D --> E["Giảm thiểu<br/>mitigation"]
    E --> F["Xác minh<br/>restoration"]
    F --> G["Bàn giao & truyền thông<br/>recovery follow-up"]
    G --> H["Học hỏi<br/>postmortem / actions"]
    H -.-> A
~~~

Đây là sơ đồ học tập, không phải chuỗi tuyến tính cứng. Khi một kỹ sư điều tra nguyên nhân, communications lead có thể đã cập nhật cho người dùng; trong lúc rollback, nhóm dữ liệu có thể đang đối soát giao dịch; IC có thể thay đổi SEV khi nhận bằng chứng mới.

| Giai đoạn | Câu hỏi trọng tâm | Đầu ra hữu ích |
|---|---|---|
| **Phát hiện** | Có tín hiệu nào cho thấy dịch vụ không đáp ứng kỳ vọng? | Alert, ticket, synthetic check hoặc bằng chứng khác |
| **Triage** | Người dùng nào bị ảnh hưởng, tác động lớn tới đâu, rủi ro gì? | Impact summary, ước lượng thời điểm bắt đầu, mức độ chắc chắn |
| **Khai báo và điều phối** | Cần mở incident, phân cấp và huy động ai? | Incident ID, SEV, IC, vai trò, kênh điều phối, nhịp cập nhật |
| **Điều tra và giảm thiểu** | Hành động an toàn nào giảm tác động nhanh nhất? | Giả thuyết có chứng cứ, phương án đã đánh giá rủi ro, decision log |
| **Xác minh khôi phục** | Hành trình người dùng đã hoạt động đúng và đủ ổn định chưa? | SLI, kiểm tra đầu cuối, bằng chứng dữ liệu và trạng thái restored |
| **Bàn giao hậu quả** | Còn giao dịch, dữ liệu, ticket hoặc rủi ro nào chưa giải quyết? | Danh sách follow-up, người sở hữu, điều kiện hoàn tất |
| **Học hỏi** | Điều gì khiến lỗi phát sinh/lan rộng, và làm sao tốt hơn lần sau? | Postmortem không đổ lỗi, thay đổi có kiểm chứng, runbook và diễn tập |

Người mới nên hiểu **điều gì đang được quyết định ở từng giai đoạn** trước khi cố ghi nhớ tên mọi công cụ.

## 3. Nhóm thuật ngữ thứ nhất: tín hiệu, trạng thái và hồ sơ

### 3.1. Event, telemetry, alert và incident

| Thuật ngữ | Nghĩa thực hành | Ví dụ | Điều không nên suy ra |
|---|---|---|---|
| **Event – sự kiện** | Một điều đã xảy ra trong hệ thống hoặc quy trình | Phiên bản v2 được triển khai, node khởi động lại, kết nối provider chậm | Mọi event đều là lỗi |
| **Telemetry – dữ liệu quan sát** | Dữ liệu đo hoặc ghi nhận hoạt động: metric, log, trace, sự kiện nghiệp vụ | Tỷ lệ giao dịch thành công, trace của request checkout | Có telemetry là đã thấy hết trải nghiệm người dùng |
| **Alert – cảnh báo** | Điều kiện giám sát được kích hoạt để thu hút sự chú ý | Tỷ lệ thất bại tăng quá ngưỡng trong cửa sổ quan sát | Mọi alert đều phải là incident; mọi incident đều được alert phát hiện |
| **Incident – sự cố** | Gián đoạn, suy giảm hoặc nguy cơ đáng kể đối với dịch vụ cần ứng phó theo quy trình | Khách hàng không thanh toán được trên một vùng | Phải biết root cause mới được khai báo |
| **Incident record – hồ sơ sự cố** | Nguồn ghi trạng thái, vai trò, tác động, quyết định, mốc và liên kết | INC-2026-042 | Chỉ là ticket để “đánh dấu đã làm” |
| **Problem – vấn đề** | Nguyên nhân hoặc điều kiện có thể gây một hay nhiều incident cần được phân tích/quản lý | Retry không giới hạn gây sự cố lặp lại | Phải đóng problem mới được công bố dịch vụ restored |
| **Change – thay đổi** | Hoạt động sửa đổi dịch vụ/hệ thống có kiểm soát theo chính sách | Rollback cấu hình, phát hành hotfix | Mọi change đều gây incident hoặc mọi emergency change được bỏ qua kiểm soát |
| **Service request – yêu cầu dịch vụ** | Yêu cầu cung cấp/hỗ trợ theo quy trình đã biết | Yêu cầu cấp quyền hoặc tạo tài khoản | Là một incident nếu không có bằng chứng gián đoạn thực |

Ví dụ: deploy phiên bản mới là **event**. Sau deploy, tỷ lệ thanh toán thất bại tăng và tạo **alert**. Support cũng nhận phản ánh giống nhau; on-call đánh giá và khai báo một **incident**. Sau khi rollback giúp phục hồi, nhóm mở **problem** để tìm điều kiện dẫn tới sự cố và thực hiện **change** bổ sung canary. Những bản ghi này có thể liên kết với nhau nhưng phục vụ các mục đích khác nhau.

### 3.2. Ticket, page, acknowledge, escalation và on-call

- **Ticket:** một đơn vị công việc hoặc yêu cầu được ghi trong hệ thống hỗ trợ/vận hành. Một incident có thể liên kết nhiều ticket khách hàng và nhiều task kỹ thuật.
- **Page:** tín hiệu chủ động gọi người trực xử lý, có thể qua điện thoại, ứng dụng hoặc kênh khác. Page nên dành cho điều kiện có khả năng đòi hỏi hành động kịp thời.
- **Acknowledge (ack):** người được gọi xác nhận đã nhận và tiếp quản tín hiệu. Ack **không có nghĩa** đã tìm thấy nguyên nhân hay đã phục hồi.
- **On-call:** người hoặc nhóm được phân công sẵn sàng ứng phó theo ca. Quyền thực hiện thao tác production không tự đến từ việc có tên trong lịch on-call.
- **Escalation:** chuyển hoặc mở rộng hỗ trợ khi vượt phạm vi kỹ năng, quyền, thời gian hay mức rủi ro mà người hiện tại có thể xử lý.
- **Handoff:** bàn giao trạng thái, bằng chứng, việc đang làm, rủi ro và người chịu trách nhiệm tiếp theo giữa người/ca/đội.
- **Bridge / war room:** kênh thoại hoặc trao đổi tập trung cho incident. Nó có thể là kênh chat, cuộc gọi hoặc công cụ chuyên dụng.

**Ví dụ đúng:** “Đã ack alert lúc 09:07; đang xác minh liệu lỗi chỉ ở vùng A hay cả vùng B. Nếu sau bước kiểm tra đầu tiên có rủi ro giao dịch chưa rõ trạng thái, sẽ gọi SME thanh toán và báo IC.”

**Ví dụ dễ gây hiểu nhầm:** “Đã ack, xử lý xong rồi” khi mới chỉ bấm nút nhận cảnh báo.

### 3.3. Signal, symptom, hypothesis và root cause

Người tham gia cần dùng ngôn ngữ tách biệt:

- **Signal – tín hiệu:** phép đo hoặc báo cáo làm đội chú ý, ví dụ synthetic checkout thất bại.
- **Symptom – triệu chứng:** hiện tượng quan sát được, ví dụ khách hàng nhận timeout.
- **Hypothesis – giả thuyết:** lời giải thích đang kiểm tra, ví dụ timeout cấu hình quá ngắn.
- **Evidence – bằng chứng:** dữ liệu hoặc kết quả kiểm tra có liên quan, ví dụ trace của luồng giao dịch.
- **Contributing condition – điều kiện góp phần:** yếu tố khiến cơ chế lỗi có thể xuất hiện hoặc lan rộng, ví dụ thiếu canary theo vùng.
- **Root cause – nguyên nhân gốc:** cách gọi phổ biến cho lời giải thích nền; trong hệ thống phức tạp **có thể không tồn tại một nguyên nhân đơn nhất đủ giải thích mọi hậu quả**.

Khi nói trên incident bridge, nên dùng cấu trúc **“đã quan sát…; giả thuyết là…; sẽ kiểm chứng bằng…”** để không biến suy đoán thành sự thật.

## 4. Nhóm thuật ngữ thứ hai: tác động và mức độ khẩn cấp

### 4.1. Impact, urgency, severity và priority

| Thuật ngữ | Trả lời điều gì? | Minh họa |
|---|---|---|
| **Impact – tác động** | Ai bị ảnh hưởng, phạm vi và hậu quả cụ thể là gì? | 20% thanh toán tại vùng A không hoàn tất, một số trạng thái chưa rõ |
| **Urgency – tính cấp bách** | Cần hành động sớm tới mức nào trước khi thiệt hại tăng hoặc lỡ hạn quan trọng? | Nguy cơ giao dịch trùng ngay khi người dùng thử lại |
| **Severity / SEV – mức nghiêm trọng** | Incident cần mức điều phối, huy động và phản ứng nào theo tiêu chí tổ chức? | SEV1 huy động liên nhóm và cập nhật thường xuyên |
| **Priority – mức ưu tiên công việc** | Việc nào cần được thực hiện trước so với các việc khác? | Đối soát giao dịch chưa rõ kết quả trước khi tối ưu dashboard |
| **Blast radius – phạm vi lan rộng** | Số dịch vụ, nhóm khách hàng hoặc khu vực có thể chịu ảnh hưởng từ lỗi/thao tác? | Thay đổi cấu hình toàn bộ khu vực thay vì một canary |

**SEV và priority không phải một.** SEV mô tả mức nghiêm trọng của incident để tổ chức ứng phó; priority có thể là mức ưu tiên của một task, bug, yêu cầu hỗ trợ hoặc hành động sau sự cố.

Một incident SEV1 có thể có nhiều công việc: xác minh dữ liệu giao dịch (ưu tiên rất cao), chuẩn bị rollback (ưu tiên cao) và làm lại dashboard đẹp hơn (thường có thể chờ). Một ticket ưu tiên cao của một khách hàng quan trọng không tự động chứng minh cả dịch vụ đang SEV1.

### 4.2. Minh họa phân cấp SEV

Bảng dưới là **ví dụ đào tạo**, không phải tiêu chí chung bắt buộc:

| Mức | Dấu hiệu điển hình | Cách ứng phó |
|---|---|---|
| **SEV1 – nghiêm trọng nhất trong mô hình ví dụ** | Chức năng thiết yếu mất khả năng phục vụ trên diện rộng hoặc nguy cơ lớn về dữ liệu | Kích hoạt IC, technical lead, communications, huy động nhóm liên quan và nhịp cập nhật cao |
| **SEV2 – nghiêm trọng** | Luồng quan trọng suy giảm đáng kể, phạm vi giới hạn hơn hoặc có workaround đã xác minh | Chỉ định người điều phối, giám sát tác động và mốc leo thang |
| **SEV3 – giới hạn** | Tác động hẹp, ít cấp bách, có người sở hữu rõ | Theo dõi theo quy trình on-call; nâng cấp nếu tác động thay đổi |

Các doanh nghiệp có thể có SEV0, SEV4 hoặc mô hình khác. **Không được suy SEV chỉ từ CPU, một alert hoặc burn rate**: cần xét trải nghiệm người dùng, quy mô, chức năng trọng yếu, dữ liệu, xu hướng và nghĩa vụ nghiệp vụ. Nên khai báo sớm theo tiêu chí khi tác động rõ, rồi điều chỉnh khi có bằng chứng mới, thay vì chờ nguyên nhân gốc.

### 4.3. Những thời điểm phải ghi riêng

| Mốc | Ý nghĩa |
|---|---|
| **Impact start** | Thời điểm tác động người dùng thực sự bắt đầu, có thể chỉ ước lượng |
| **Detected at** | Thời điểm hệ thống hoặc con người phát hiện tín hiệu |
| **Acknowledged at** | Thời điểm người trực xác nhận tiếp nhận |
| **Declared at** | Thời điểm khai báo incident chính thức |
| **Mitigated at** | Mốc tác động đã giảm đáng kể theo tiêu chí được xác nhận |
| **Restored at** | Mốc chức năng đạt tiêu chí phục vụ và ổn định theo phạm vi công bố |
| **Closed at** | Mốc đóng hồ sơ incident theo chính sách, có thể sau khi bàn giao follow-up |

Việc này giúp tránh câu “phát hiện lúc 10:00 nên downtime bắt đầu lúc 10:00” khi ảnh hưởng thực đã bắt đầu từ 09:43. Khi chưa biết chính xác, ghi **ước lượng và độ tin cậy**.

## 5. Nhóm thuật ngữ thứ ba: đo lường độ tin cậy

Để hiểu mức tác động và xác nhận khôi phục, người mới cần phân biệt tín hiệu người dùng với tín hiệu hạ tầng.

| Thuật ngữ | Ý nghĩa | Ví dụ và lưu ý |
|---|---|---|
| **Metric** | Số đo theo thời gian | Tỷ lệ lỗi, số yêu cầu, độ trễ |
| **Log** | Bản ghi sự kiện và ngữ cảnh | Lỗi timeout với mã tham chiếu; tránh sao chép bí mật |
| **Trace** | Dấu vết một luồng xử lý qua các thành phần | Xác định chặng nào mất nhiều thời gian |
| **SLI** | Chỉ số đo chất lượng phục vụ người dùng | Tỷ lệ giao dịch hợp lệ hoàn tất đúng trong thời gian yêu cầu |
| **SLO** | Mục tiêu của SLI trong một cửa sổ đo | Ít nhất 99,9% giao dịch hợp lệ thành công trong 30 ngày |
| **Error budget** | Dung sai so với SLO trong cùng cửa sổ và mẫu đo | SLO 99,9% cho phép tối đa phần lỗi tương ứng 0,1% |
| **Burn rate** | Tốc độ tiêu hao ngân sách lỗi so với mức phân bổ | Tỷ lệ bad 2% so với mức cho phép 0,1% → 20× |
| **SLA** | Thỏa thuận mức dịch vụ với khách hàng/đối tác | Có thể liên quan cam kết hỗ trợ và nghĩa vụ cụ thể; không tự đồng nhất với SLO |
| **Synthetic check** | Kiểm tra chủ động một hành trình được mô phỏng | Thử đăng nhập/thanh toán mẫu an toàn từ một khu vực |
| **RTO / RPO** | Mục tiêu thời gian khôi phục / điểm khôi phục dữ liệu | Thuộc hoạch định phục hồi, không phải bằng chứng rằng hệ thống thực đã đáp ứng |

**Cách đọc đúng:** nếu 100.000 giao dịch hợp lệ có 99.800 giao dịch đáp ứng điều kiện tốt, SLI thành công là 99,8%. Nếu SLO là 99,9% trên đúng tập dữ liệu và khoảng đo đó, chất lượng thực **thấp hơn mục tiêu**. Nhưng không vì thế tự kết luận SEV1 nếu chưa biết tác động thực tại thời điểm ứng phó.

Nếu không có giao dịch nào trong mẫu đo, tỷ lệ thành công **không có căn cứ để kết luận 100%**. Khi nghi ngờ traffic drop hoặc mất telemetry, cần kiểm tra client, ingress hoặc synthetic check.

### 5.1. Nên học chỉ số nào trước?

Với người mới, thứ tự hữu ích là:

1. **Người dùng đang cố làm gì?** Chọn một hành trình cốt lõi.
2. **Good/bad được tính thế nào?** Xác định eligible events và điều kiện thành công.
3. **Số đo có đủ tin cậy không?** Xem lưu lượng, phân đoạn, độ mới dữ liệu và nguồn thu thập.
4. **SLO mang lại bối cảnh gì?** So với mục tiêu trong cửa sổ đã định nghĩa.
5. **Kết hợp bằng chứng nào để ra quyết định?** Ticket, synthetic checks, dữ liệu nghiệp vụ, phụ thuộc và rủi ro.

Không bắt đầu bằng việc thuộc công thức burn rate rồi bỏ qua người dùng. Một SLI tổng hợp toàn hệ thống có thể “xanh” trong khi 100% người dùng ở một tenant không đăng nhập được.

## 6. Nhóm thuật ngữ thứ tư: ứng phó, phục hồi và học hỏi

### 6.1. Triage, mitigation, restoration, recovery và permanent fix

| Thuật ngữ | Câu hỏi | Ví dụ |
|---|---|---|
| **Triage** | Điều gì đang xảy ra, ảnh hưởng đến ai, cần huy động mức nào? | Phân tích checkout lỗi theo vùng, xác định nguy cơ thanh toán trùng |
| **Mitigation – giảm thiểu** | Có thể giảm tác hại đang diễn ra bằng gì? | Tắt tính năng gây lỗi, rollback hoặc giới hạn retry |
| **Workaround – giải pháp tạm** | Có cách an toàn nào giúp người dùng tiếp tục công việc dù chưa sửa nguyên nhân? | Cho tra cứu trạng thái đơn khi tạm khóa tạo đơn mới |
| **Restoration – khôi phục dịch vụ** | Hành trình quan trọng có hoạt động đúng trở lại theo tiêu chí không? | Giao dịch mới xử lý đúng, SLI cải thiện, kiểm tra đầu cuối đạt |
| **Recovery – phục hồi hậu quả** | Việc tồn đọng, dữ liệu và trường hợp khách hàng còn bị ảnh hưởng đã được xử lý chưa? | Đối soát giao dịch pending và khôi phục job còn lỗi |
| **Permanent fix – khắc phục lâu dài** | Điều kiện gây lỗi/tái diễn đã được sửa và kiểm chứng chưa? | Sửa retry, thêm test và canary, phát hành có kiểm soát |

Từ *recovery* và *restored* có thể được tổ chức định nghĩa khác nhau. Khi giao tiếp, hãy **nêu rõ phạm vi và bằng chứng**. Ví dụ: “Từ 10:45, giao dịch mới tại tất cả vùng kiểm tra đã hoạt động bình thường; 48 giao dịch phát sinh trước đó đang được đối soát” chính xác hơn “đã xử lý xong toàn bộ”.

### 6.2. Rollback, failover, replay và idempotency

- **Rollback:** đưa một thay đổi về trạng thái trước đó, ví dụ mã ứng dụng hoặc cấu hình. Phải kiểm tra tương thích dữ liệu và phụ thuộc; không phải rollback nào cũng vô hại.
- **Failover:** chuyển khả năng phục vụ sang thành phần/vùng dự phòng. Phải xem dữ liệu, năng lực dự phòng, định tuyến và nguy cơ hai nguồn cùng ghi.
- **Failback:** chuyển trở lại môi trường được chọn làm chính sau khi ổn định; là thay đổi riêng có rủi ro đồng bộ.
- **Retry:** thử lại thao tác sau thất bại hoặc timeout. Cần giới hạn, backoff và hiểu tính an toàn.
- **Idempotency:** cơ chế để việc xử lý lại cùng một yêu cầu, trong phạm vi thiết kế, không tạo thêm tác dụng phụ ngoài ý muốn. Đặc biệt quan trọng với thanh toán và tạo đơn.
- **Replay:** phát lại message hoặc yêu cầu đã tồn đọng. Không thực hiện mù quáng khi trạng thái xử lý trước đó chưa rõ.
- **Blast radius:** phạm vi hậu quả tiềm tàng của một lỗi hoặc biện pháp.

**Ví dụ nguy hiểm:** client timeout không chứng minh nhà cung cấp thanh toán chưa trừ tiền. Yêu cầu “mọi người bấm thanh toán lại” có thể gây giao dịch trùng. Người mới nên **ghi nhận nguy cơ, gọi đúng SME và tránh thao tác có side effect** ngoài quyền hoặc chưa được kiểm chứng.

### 6.3. Runbook, playbook, postmortem và action item

| Thuật ngữ | Dùng khi nào? | Thành phần quan trọng |
|---|---|---|
| **Runbook** | Thực hiện một quy trình kỹ thuật đã biết hoặc ứng cứu có hướng dẫn | Điều kiện áp dụng, bước làm, quyền, rủi ro, điểm dừng, kiểm chứng, hoàn tác |
| **Playbook** | Phối hợp ứng phó một loại tình huống có nhiều nhánh hoặc vai trò | Ai làm gì, điều kiện kích hoạt, escalation, decision points, truyền thông |
| **Postmortem / incident review** | Sau phục hồi, học từ sự cố | Tác động, timeline, điều kiện góp phần, điểm mạnh/yếu, hành động kiểm chứng được |
| **Blameless** | Nguyên tắc điều tra tập trung vào cơ chế hệ thống thay vì truy lỗi cá nhân | Tái dựng hoàn cảnh quyết định, không công khai làm nhục, vẫn ghi trách nhiệm và sự thật |
| **Action item** | Công việc cải tiến sau incident | Người sở hữu, mức ưu tiên, hạn, kết quả mong đợi và bằng chứng hoàn thành |
| **Game day / tabletop** | Diễn tập ứng phó, kiểm tra giả định, con người và quy trình | Kịch bản, vai trò, điều kiện dừng, quan sát và bài học |

Một runbook mới viết chưa chắc dùng được; phải diễn tập với người thực hiện. Một postmortem có 20 action items nhưng không có owner và test cũng chưa thể coi là cải tiến.

## 7. Ai làm gì trong Incident Command?

Khi có nhiều người cùng xử lý, **vai trò rõ ràng quan trọng hơn chức danh**. Tùy quy mô công ty, một người có thể kiêm nhiệm; nhưng một vai trò cần có người nhận trách nhiệm rõ và giới hạn thẩm quyền phù hợp.

| Vai trò | Mục tiêu chính | Câu hỏi họ giữ trong đầu | Đầu ra tiêu biểu |
|---|---|---|---|
| **Incident Commander (IC)** | Điều phối tổng thể | Ai bị ảnh hưởng, ưu tiên nào trước, ai đang xử lý, điểm quyết định tiếp là gì? | SEV, phân vai, quyết định, nhịp cập nhật và xác nhận trạng thái |
| **Technical/Operations Lead** | Điều phối kỹ thuật và giảm thiểu | Giả thuyết nào có chứng cứ, biện pháp nào giảm tác động an toàn? | Kế hoạch triage/mitigation và bằng chứng sau thao tác |
| **On-call / First Responder** | Nhận tín hiệu và ứng phó đầu tiên | Alert có thực không, người dùng bị ảnh hưởng ra sao, khi nào cần escalation? | Ack, triage đầu, gọi đúng người, ghi dữ kiện |
| **Subject Matter Expert (SME)** | Cung cấp chuyên môn sâu về một phụ thuộc | Hệ thống của tôi hoạt động thế nào và rủi ro của thao tác là gì? | Chẩn đoán chuyên biệt, điều kiện an toàn và giải pháp |
| **Scribe / Timeline Keeper** | Giữ bức tranh diễn biến đáng tin | Sự kiện, quyết định, người thao tác và thời gian được ghi rõ chưa? | Timeline, decision log, link bằng chứng |
| **Communications Lead** | Cập nhật thống nhất cho bên liên quan | Người dùng/bên liên quan cần biết gì ngay, điều gì chưa chắc chắn? | Bản cập nhật, hướng dẫn an toàn, lịch cập nhật tiếp |
| **Support/Customer Liaison** | Kết nối phản ánh người dùng với đội kỹ thuật | Còn ai bị ảnh hưởng, ticket nào cần gắn incident, ai cần hỗ trợ riêng? | Mẫu triệu chứng, ticket liên kết, follow-up khách hàng |
| **Service Owner** | Chịu trách nhiệm về chất lượng và nghĩa vụ của dịch vụ | Điều kiện phục hồi nào là đủ, hậu quả nghiệp vụ nào còn tồn? | Tiêu chí dịch vụ, ưu tiên và công việc dài hạn |
| **Data/Security/Change Authority** | Giữ các điều kiện chuyên môn và quyền quyết định nhất định | Thao tác này có an toàn cho dữ liệu, bảo mật và đúng quyền không? | Điều kiện cho phép, phê duyệt hoặc yêu cầu dừng theo chính sách |

Vai trò **on-call** không tự động là **IC**; IC không mặc nhiên là người hiểu mã nguồn nhất; người giữ IC cũng không mặc nhiên có quyền thực hiện mọi thay đổi cơ sở dữ liệu. Những khác biệt này phải được công bố trong chính sách và trong incident.

### 7.1. Ví dụ phân vai ở đội nhỏ

Một nhóm chỉ có bốn người có thể tổ chức:

- Người A: IC và scribe tạm thời, nếu khối lượng còn kiểm soát được.
- Người B: technical lead và người thực hiện thay đổi trên ứng dụng.
- Người C: SME về database/queue, kiểm tra rủi ro dữ liệu.
- Người D: communications lead và đầu mối support.

Khi sự cố tăng mức nghiêm trọng, A nên chuyển việc ghi timeline cho người khác nếu điều phối bị quá tải. Việc kiêm vai **chỉ hợp lý khi từng vai vẫn có khả năng hoàn thành mục tiêu**, không phải vì sơ đồ tổ chức không có tên chức danh riêng.

### 7.2. RACI giúp tránh “tưởng người khác đang làm”

RACI là cách xác định:

- **R – Responsible:** người trực tiếp thực hiện.
- **A – Accountable:** người chịu trách nhiệm cuối cùng về một quyết định/kết quả cụ thể.
- **C – Consulted:** người cần được tham vấn.
- **I – Informed:** người cần nhận thông tin.

Ví dụ minh họa:

| Công việc | A | R | C | I |
|---|---|---|---|---|
| Đánh giá và công bố SEV theo quy trình incident | IC | IC/on-call | Technical lead, support | Các nhóm liên quan |
| Triển khai rollback đã được cho phép | Thẩm quyền thay đổi theo chính sách | Kỹ sư được phân công | Technical lead, data owner nếu có rủi ro | IC, scribe, comms |
| Xác minh hành trình sau rollback | IC cho quyết định trạng thái incident | Technical lead / người thử nghiệm | Service owner, support | Communications |
| Gửi bản cập nhật bên ngoài | IC hoặc chủ trách nhiệm thông tin theo chính sách | Communications lead | Technical/service owner | Các nhóm xử lý |

Bảng không phải cấu trúc bắt buộc. Nên tách một hoạt động quá rộng thành các quyết định nhỏ để có **một người A rõ ràng cho từng quyết định**, nhất là thay đổi dữ liệu, an ninh hoặc trách nhiệm pháp lý.

## 8. Bản đồ giao tiếp: ai nói với ai và qua kênh nào?

~~~mermaid
flowchart TD
    ALERT["Alert / người dùng / support"] --> ON["On-call responder"]
    ON --> IC["Incident Commander"]
    IC --> TL["Technical Lead"]
    TL --> SME["SMEs và người thực hiện"]
    IC --> COM["Communications Lead"]
    COM --> EXT["Khách hàng / stakeholders"]
    IC --> SCR["Scribe / incident record"]
    ON --> SCR
    TL --> SCR
    SME --> TL
    SUP["Support liaison"] --> IC
    SUP --> COM
    EXT -. "Phản ánh" .-> SUP
~~~

Sơ đồ thể hiện **luồng phối hợp thông thường**, không có nghĩa mọi thông tin phải qua IC mới được chia sẻ. Chẳng hạn, SME có thể trao đổi trực tiếp với technical lead; support chuyển tình huống khách hàng cho người được phân công. Điểm cần giữ là:

1. **Một nguồn trạng thái chung** cho sự kiện, tác động, vai trò, quyết định và thời điểm cập nhật.
2. **Một người điều phối** nắm được hành động ảnh hưởng production.
3. **Một đầu mối thông điệp bên ngoài** để tránh các lời hứa hoặc chỉ dẫn trái nhau.
4. **Đường escalation rõ** khi người hiện tại không đủ quyền, thông tin hoặc chuyên môn.

### 8.1. Giao tiếp tốt là ngắn, chính xác, có hành động tiếp theo

**Thông điệp chưa hữu ích:** “Hệ thống đang lạ lắm, em thử restart xem sao.”

**Thông điệp hữu ích hơn:** “09:14, checkout success SLI vùng A giảm còn 82% trên 5 phút; vùng B bình thường, synthetic test vùng A cũng lỗi. Chưa rõ nguyên nhân. Tôi đang đối chiếu với deployment lúc 09:08, chưa thực hiện thay đổi production. Đề nghị technical lead xác nhận phương án triage tiếp.”

Thông điệp tốt phân biệt **quan sát, giả thuyết, hành động đã làm và đề nghị hỗ trợ**. Nó cũng tránh đưa thông tin khách hàng nhạy cảm vào kênh chat chung.

### 8.2. Những câu nên nói khi chưa chắc chắn

- “Tôi chưa xác minh được nguồn dữ liệu; dashboard này cập nhật chậm khoảng 10 phút.”
- “Tôi mới thấy tương quan với deployment, chưa có bằng chứng đủ để kết luận nguyên nhân.”
- “Thao tác replay có thể tạo side effect trùng; cần hỏi data owner trước.”
- “Tôi có thể thu thập log và tạo timeline, nhưng chưa đủ quyền thực hiện failover.”
- “Phần việc tôi nhận là kiểm tra queue age và báo kết quả trước mốc cập nhật tiếp.”

Nêu giới hạn một cách rõ ràng là **đóng góp tích cực**, không phải dấu hiệu thiếu năng lực.

## 9. Thứ tự học: từ ngôn ngữ chung đến ứng phó có giám sát

Lộ trình hợp lý đi từ **biết dịch vụ và người dùng** tới **đọc tín hiệu**, sau đó **hợp tác và ra quyết định**, cuối cùng mới **thực hiện thay đổi có rủi ro**. Việc học không cần hoàn thành tất cả lý thuyết trước khi tham dự buổi diễn tập hoặc quan sát incident.

### Giai đoạn 0 – Hiểu sản phẩm và ranh giới trách nhiệm

**Cần biết:**

- Dịch vụ phục vụ ai, ba hành trình người dùng quan trọng nhất là gì.
- Ai là service owner, ca on-call, SME cho database, networking, payment và support.
- Những môi trường nào là production, staging, sandbox; quyền của bản thân ở từng môi trường.
- Các kênh incident, trạng thái dịch vụ, escalation và quy định về dữ liệu nhạy cảm.

**Bài thực hành:** vẽ một đường đi “người dùng → gateway → dịch vụ → database/nhà cung cấp → kết quả nghiệp vụ”. Chỉ ra hai điểm lỗi có thể ảnh hưởng người dùng và người cần gọi nếu lỗi xảy ra.

**Tiêu chí đạt:** có thể giải thích dịch vụ cho người ngoài nhóm kỹ thuật và biết **mình chưa được phép thao tác gì**.

### Giai đoạn 1 – Nhận biết tín hiệu và tác động

**Cần biết:**

- Event/alert/incident, metric/log/trace, synthetic check.
- SLI và hành trình người dùng; khác biệt giữa metric hạ tầng và tác động thực.
- Cách đọc dashboard theo vùng, tenant, phiên bản và độ mới dữ liệu.
- Cách xác nhận một alert mà không tự động kết luận SEV.

**Bài thực hành:** nhận một bộ dữ liệu giả định có API 5xx bình thường nhưng synthetic checkout lỗi tại một vùng; viết impact summary ba câu và nêu hai nguồn bằng chứng độc lập cần kiểm tra.

**Tiêu chí đạt:** không nhầm “alert resolved” với “khách hàng đã hết ảnh hưởng”.

### Giai đoạn 2 – Triage, khai báo và escalation

**Cần biết:**

- Impact, urgency, SEV, priority, blast radius.
- Điều kiện khai báo incident, cơ chế on-call/backup và đường gọi SME.
- Mốc impact start, detected, acknowledged, declared.
- Quy tắc khai báo khi rủi ro lớn nhưng chưa rõ nguyên nhân.

**Bài thực hành:** với ba kịch bản lỗi có mức ảnh hưởng khác nhau, quyết định khi nào tự xử lý theo runbook, khi nào mở incident và khi nào gọi IC/data owner. Viết lý do thay vì đoán theo số lượng alert.

**Tiêu chí đạt:** nêu được quyết định và mức không chắc chắn; biết tăng SEV khi bằng chứng mới nghiêm trọng hơn.

### Giai đoạn 3 – Vai trò, điều phối và ghi bằng chứng

**Cần biết:**

- IC, technical lead, communications, scribe, support liaison, SME.
- Cách ghi timeline và decision log tách dữ kiện khỏi giả thuyết.
- Quy tắc một đầu mối điều phối thao tác production và một nguồn trạng thái chung.
- Cách bàn giao việc khi đổi ca hoặc đổi người xử lý.

**Bài thực hành:** đóng vai scribe trong tabletop 20–30 phút; ghi các mốc, lựa chọn và kết quả, tạo handoff có người chịu trách nhiệm.

**Tiêu chí đạt:** người nhận bàn giao đọc log của bạn và biết chính xác **dịch vụ đang ra sao, ai làm gì tiếp, rủi ro nào chưa giải quyết**.

### Giai đoạn 4 – Giảm thiểu có kiểm soát

**Cần biết:**

- Sự khác nhau giữa mitigation, rollback, feature flag, failover, retry và replay.
- Blast radius, quyền thay đổi, tính tương thích dữ liệu và khả năng hoàn tác.
- Rủi ro side effect với thanh toán, đơn hàng, dữ liệu và queue.
- Các trường trong runbook: điều kiện áp dụng, bước thao tác, điểm dừng và cách kiểm chứng.

**Bài thực hành:** trên môi trường giả lập hoặc được phép, thực hiện rollback một cấu hình ít rủi ro **theo giám sát**, ghi SLI trước/sau và giả định nếu không đạt kỳ vọng. Với cơ sở dữ liệu hoặc giao dịch, chỉ làm trong phạm vi đã được phê duyệt và có phương án an toàn rõ.

**Tiêu chí đạt:** có thể giải thích trước thao tác “điều gì sẽ thay đổi, người dùng chịu rủi ro gì, khi nào dừng và làm sao biết đã tốt hơn”.

### Giai đoạn 5 – Xác minh khôi phục và truyền thông

**Cần biết:**

- Good/bad events, SLI/SLO và những điểm mù của telemetry.
- Kiểm tra end-to-end, backlog, queue age, pending transaction.
- Sự khác nhau giữa mitigated, restored, recovery follow-up, permanent fix.
- Cách cập nhật bên liên quan mà không suy đoán nguyên nhân hoặc hứa ETA chưa có cơ sở.

**Bài thực hành:** xem một tình huống rollback làm 5xx về 0 nhưng traffic giảm 90%; chỉ ra vì sao chưa thể công bố restored. Viết thông điệp cho khách hàng với thời điểm cập nhật tiếp và giới hạn còn lại.

**Tiêu chí đạt:** có thể nói “đã restored ở phạm vi X vì bằng chứng Y; hậu quả Z còn người sở hữu W”.

### Giai đoạn 6 – Postmortem, cải tiến và diễn tập

**Cần biết:**

- Blameless, điều kiện góp phần, khác biệt trigger và nguyên nhân nền.
- Action items có owner, hạn và bằng chứng kiểm chứng.
- Cách cập nhật runbook, alert, kiểm thử, guardrail và thực hành game day.
- Phân biệt trách nhiệm giải trình với việc quy lỗi một cá nhân.

**Bài thực hành:** viết postmortem ngắn cho tình huống giả định, đề xuất ba cải tiến ở ba lớp khác nhau (phòng ngừa, phát hiện, phục hồi) và mô tả cách diễn tập kiểm tra chúng.

**Tiêu chí đạt:** không kết thúc báo cáo ở câu “người trực phải cẩn thận hơn”.

## 10. Lộ trình học gợi ý theo bốn chặng

Thứ tự học **quan trọng hơn số tuần**. Bảng dưới là ví dụ để người mới và mentor sắp xếp hoạt động, không phải yêu cầu bắt buộc hoặc bảo đảm đủ điều kiện trực production sau bốn tuần.

| Chặng | Trọng tâm | Việc thực hành gợi ý | Bằng chứng năng lực |
|---|---|---|---|
| **Chặng 1 – Quan sát** | Kiến trúc, hành trình người dùng, thuật ngữ, quy định truy cập | Xem dashboard, theo dõi một incident đã kết thúc, đọc runbook có giám sát | Giải thích impact summary và chỉ được đúng người cần gọi |
| **Chặng 2 – Triage** | Alert, SLI, SEV, escalation, viết timeline | Thực hành alert giả lập, tra log/trace chỉ đọc, đóng vai scribe | Phân biệt dữ kiện/giả thuyết; gọi đúng người và đúng nhịp |
| **Chặng 3 – Thực hành an toàn** | Decision log, rollback/feature flag theo runbook, xác minh | Diễn tập trên môi trường phù hợp, làm cùng mentor, thử stop condition | Mô tả rủi ro, thao tác được giám sát và chứng minh hiệu quả |
| **Chặng 4 – Phối hợp và học hỏi** | Incident Command, truyền thông, hậu quả dữ liệu, postmortem | Tabletop nhiều vai, viết bản cập nhật, review action items | Bàn giao rõ và thiết kế được một cải tiến có phép thử |

Nếu một người đã có kinh nghiệm SRE, có thể đi nhanh hơn phần quan sát; nếu chưa quen hệ thống thanh toán, nên dành thêm thời gian cho tính đúng đắn dữ liệu và idempotency trước khi nhận thao tác nhạy cảm. **Không được dùng việc hoàn thành lộ trình trên giấy thay thế đánh giá quyền truy cập và năng lực thực tế**.

### 10.1. Học theo vòng xoắn thay vì học một lần

Cùng một tình huống checkout có thể được dùng ở nhiều mức:

1. Người mới chỉ **nhận biết** dấu hiệu lỗi và thuật ngữ.
2. Người triage **đánh giá** tác động và lựa chọn escalation.
3. Người thực hiện **đề xuất** giảm thiểu với rủi ro rõ.
4. Người điều phối **phân vai, ưu tiên và truyền thông**.
5. Sau khôi phục, cả đội **phân tích và cải tiến hệ thống**.

Học lặp cùng tình huống với trách nhiệm tăng dần giúp người học hiểu sự kết nối, tránh rời rạc giữa phần lý thuyết và ca trực.

## 11. Checklist trước khi tham gia một ca trực hoặc incident bridge

Không nên mở đầu bằng quyền sửa production. Trước khi tham gia chính thức, xác nhận:

- [ ] Tôi biết **những hành trình người dùng chính**, dịch vụ phụ thuộc và chủ sở hữu.
- [ ] Tôi có quyền **đọc** dashboard, log, trace, runbook và incident record cần thiết.
- [ ] Tôi biết hệ thống nào chứa dữ liệu nhạy cảm và cách tránh sao chép bí mật.
- [ ] Tôi biết lịch on-call, người dự phòng, cách page, đường escalation và hỗ trợ khi không nhận phản hồi.
- [ ] Tôi biết cách xác định incident đang mở để không tạo trùng hồ sơ.
- [ ] Tôi phân biệt quyền **quan sát**, **đề xuất** và **thực hiện thay đổi production**.
- [ ] Tôi đã xem một runbook điển hình, nhận diện điều kiện áp dụng, stop condition và rollback plan.
- [ ] Tôi biết nơi ghi timeline, quyết định, link dashboard và trạng thái follow-up.
- [ ] Tôi có mentor hoặc người giám sát khi được giao thao tác chưa từng thực hành.
- [ ] Tôi biết cách nói “chưa đủ bằng chứng/quyền” và yêu cầu trợ giúp đúng lúc.

Nếu thiếu quyền truy cập thiết yếu hoặc kênh escalation, cần xử lý trước khi nhận ca. Nếu incident đã diễn ra, **không tự ý vượt quyền để “giúp cho nhanh”**; thông báo giới hạn và nhận nhiệm vụ phù hợp như thu thập dữ kiện, đối chiếu ticket hoặc ghi timeline.

## 12. Khi cảnh báo đầu tiên xuất hiện: hướng dẫn thực hành cho người mới

Khung dưới đây dành cho **phản ứng ban đầu**, không phải lịch cứng “phút 0–5” áp dụng mọi tình huống. Với sự cố có dấu hiệu mất dữ liệu hoặc ảnh hưởng nghiêm trọng, cần escalation ngay theo chính sách thay vì đợi hoàn tất toàn bộ checklist.

### Bước 1 – Nhận tín hiệu và xem bối cảnh

- Xác nhận alert hoặc yêu cầu đã được tiếp nhận theo quy trình; ghi thời điểm.
- Kiểm tra dịch vụ, môi trường, phân đoạn, điều kiện kích hoạt và các incident liên quan.
- Mở dashboard/SLI chính của **hành trình người dùng**, không chỉ tài nguyên máy chủ.
- Đối chiếu synthetic checks, tình trạng ingress/client và phản ánh support nếu có.
- Kiểm tra metric có mới và đủ mẫu không; không coi dashboard thiếu dữ liệu là trạng thái khỏe.

### Bước 2 – Tóm tắt tác động trước khi giải thích nguyên nhân

Viết một đoạn ngắn:

> “Từ khoảng 09:05, giao dịch checkout hợp lệ tại vùng A tăng timeout; tỷ lệ giao dịch thành công trong cửa sổ quan sát giảm đáng kể. Chưa rõ trạng thái của một số giao dịch đã gửi. Đang kiểm tra phạm vi và liên hệ on-call thanh toán.”

Đây là **impact summary** hữu ích ngay cả khi chưa biết nguyên nhân. Không viết “do đội X deploy sai” nếu chỉ có tương quan thời gian.

### Bước 3 – Đánh giá khai báo và gọi người hỗ trợ

- Dùng tiêu chí SEV hiện hành dựa trên tác động, độ khẩn và rủi ro.
- Gọi IC hoặc người trực chính nếu vượt phạm vi, có dấu hiệu dữ liệu sai, chức năng cốt lõi gián đoạn hoặc cần nhiều nhóm.
- Đưa bằng chứng và mức chưa chắc chắn cho người quyết định.
- Xác định nhiệm vụ **mình thực hiện được theo quyền**; ghi người chịu trách nhiệm từng việc.

### Bước 4 – Ghi trạng thái và tránh thay đổi chồng chéo

- Ghi mốc, query hoặc dashboard, giả thuyết và câu hỏi cần kiểm tra.
- Kiểm tra technical lead/IC có đang điều phối một thao tác production khác không.
- Không restart, rollback, failover, xóa queue hay replay giao dịch chỉ vì “có vẻ sẽ hết lỗi” nếu chưa được cho phép và xác minh điều kiện an toàn.
- Nếu có một workaround an toàn đã được duyệt, sử dụng theo runbook và ghi lại kết quả.

### Bước 5 – Quan sát sau thay đổi và bàn giao

- So sánh tín hiệu trước/sau theo cùng phạm vi và hành trình.
- Báo ngay nếu tác động tăng, dữ liệu có nguy cơ hoặc không thể kiểm chứng kết quả.
- Đưa vào timeline việc đã làm, giả thuyết mới, điều chưa biết và bước tiếp theo.
- Khi đổi ca, bàn giao người chịu trách nhiệm, mốc cập nhật và những tác vụ cần theo dõi.

### 12.1. Luồng quyết định đơn giản

~~~mermaid
flowchart TD
    A["Nhận alert hoặc phản ánh"] --> B["Xác minh nguồn, dịch vụ, người dùng"]
    B --> C{"Có tác động/rủi ro đáng kể?"}
    C -- "Không rõ" --> D["Kiểm tra dữ liệu đo, synthetic check, hỏi support"]
    D --> C
    C -- "Có" --> E["Escalate/declare theo tiêu chí, phân vai"]
    C -- "Chưa" --> F["Theo dõi hoặc tạo task phù hợp, có owner"]
    E --> G{"Tôi có quyền, năng lực và runbook phù hợp?"}
    G -- "Không" --> H["Nhận việc chỉ đọc, ghi timeline, gọi SME"]
    G -- "Có" --> I["Xác định rủi ro, phương án, stop condition với lead"]
    H --> I
    I --> J["Thực hiện theo điều phối nếu được giao"]
    J --> K["Kiểm tra SLI, hành trình và dữ liệu"]
    K --> L["Cập nhật IC, incident record và bàn giao"]
~~~

Người mới phải biết **không thực hiện thao tác** cũng có thể là quyết định đúng khi thiếu quyền hoặc điều kiện an toàn; nhiệm vụ thay thế có thể rất giá trị như đối chiếu triệu chứng, cập nhật timeline hoặc kiểm tra khả năng truy cập của khách hàng.

## 13. Những mẫu câu và bản ghi có thể tái sử dụng

### 13.1. Mẫu báo cáo triage cho IC

~~~text
TRIAGE UPDATE
Time: 09:14 UTC+7
Service / journey: checkout / payment confirmation
Scope: region A; region B not yet confirmed
Impact: success SLI degraded; user reports timeout
Started: approximately 09:05 (confidence: medium)
Known facts: synthetic check failed in A; alert acknowledged
Hypotheses: config rollout, provider latency (not confirmed)
Unknowns: status of timed-out payments; full affected population
Actions so far: read-only checks; no production change
Request: IC/technical lead to confirm SEV and assign payment SME
Next check: inspect per-region SLI and provider status
~~~

Các số liệu chỉ để minh họa định dạng. Trong incident thật, phải dùng **dữ kiện đã kiểm chứng**, nêu nếu nguồn đo có độ trễ.

### 13.2. Mẫu decision log ngắn

~~~yaml
# Ví dụ học tập; không phải schema chính thức của công cụ.
incident_id: INC-EXAMPLE-042
decision_at: "2026-12-01T09:20:00+07:00"
commander: ic-on-duty
action_owner: checkout-technical-lead
observed_impact: "payment failure increase in region A"
known_facts:
  - "synthetic checkout fails in region A"
  - "release marker precedes the observed degradation"
hypotheses:
  - "new timeout contributes to failures"
unknowns:
  - "status of pending transactions"
proposed_action: "disable risky retry and evaluate configuration rollback"
safety_constraints:
  - "do not replay unverified payments"
  - "confirm data compatibility before rollback"
expected_evidence:
  - "end-to-end checkout succeeds"
  - "success SLI recovers in affected region"
stop_conditions:
  - "new duplicate transactions"
  - "unexpected data incompatibility"
next_review: "after change and appropriate observation window"
~~~

Một bản ghi quyết định có giá trị khi người đến sau hiểu **tại sao hành động được chọn, điều gì phải đúng để tiếp tục và phải kiểm tra kết quả bằng gì**.

### 13.3. Mẫu thông điệp bên ngoài

> **09:25 (UTC+7) — Đang xử lý.** Chúng tôi đã xác nhận một số người dùng tại vùng A gặp lỗi khi hoàn tất thanh toán từ khoảng 09:05. Đội kỹ thuật đang giảm ảnh hưởng và kiểm tra các giao dịch chưa hiển thị kết quả rõ ràng. Nếu giao dịch của bạn đang ở trạng thái “đang xử lý”, vui lòng kiểm tra trạng thái hoặc liên hệ hỗ trợ trước khi gửi lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp lúc **09:40 (UTC+7)**.

Thông điệp chỉ mang tính mẫu. Hướng dẫn retry cần được đội nghiệp vụ xác nhận phù hợp với tính idempotent và ngữ nghĩa thanh toán của sản phẩm thực tế. Không đưa nguyên nhân chưa được kiểm chứng hoặc ETA khôi phục chưa có căn cứ.

### 13.4. Mẫu bàn giao giữa ca

~~~text
HANDOFF – INC-EXAMPLE-042 – 10:10 UTC+7
State: new payments restored in regions tested; pending transactions remain
SEV / IC: SEV2 / ic-on-duty
Impact: 09:05–09:58, final scope still under review
Last action: config rollback at 09:42; end-to-end tests passed
Evidence: SLI dashboard A/B; synthetic check; deployment record
Risks: 48 pending payment states need provider reconciliation
Owners:
  - Payment operations: reconcile transactions, update by 11:00
  - On-call: monitor SLI/queue, notify IC if degradation returns
  - Support: update affected tickets when status verified
Next public update: 10:30 UTC+7
Do not do: bulk replay pending payments without reconciliation approval
~~~

Handoff tốt giúp người nhận **không phải điều tra lại từ đầu** và tránh vô tình lặp một thao tác có rủi ro.

## 14. Bài học tình huống: từ người quan sát tới người đóng góp

**Kịch bản giả định:** Sau deployment lúc 14:00, lỗi checkout tăng ở vùng A. Client đôi lúc nhận timeout, còn một số thanh toán có trạng thái chưa rõ. Một bạn kỹ sư mới tên “Người học” lần đầu tham gia incident bridge cùng mentor.

### 14.1. Timeline theo vai trò

| Mốc (UTC+7) | Bằng chứng/diễn biến | Vai trò chịu trách nhiệm | Phần việc phù hợp với người học |
|---|---|---|---|
| **14:00** | Deployment được ghi nhận | Release/technical team | Ghi mã phiên bản vào timeline |
| **14:05** | Checkout SLI vùng A suy giảm, synthetic check lỗi | Monitoring/on-call | Kiểm tra dashboard chỉ đọc, ghi phạm vi và thời điểm |
| **14:08** | Support nhận phản ánh cùng triệu chứng | Support liaison | Liên kết ticket vào incident record, không sao chép dữ liệu nhạy cảm |
| **14:10** | IC khai báo incident và phân vai | IC | Xác nhận mình đang làm scribe dưới giám sát |
| **14:15** | Technical lead điều tra config và provider | Technical lead/SME | Tập hợp bằng chứng deployment, không tự rollback |
| **14:22** | Quyết định tắt retry không an toàn và rollback config đã xác minh tương thích | Technical lead, thẩm quyền theo chính sách | Ghi decision log và thời điểm; theo dõi SLI theo phân công |
| **14:29** | Lỗi giảm nhưng cần quan sát | Technical lead/IC | So sánh SLI trước/sau, kiểm tra traffic không giảm bất thường |
| **14:40** | Luồng thanh toán mới đạt tiêu chí restored | IC sau xác nhận kỹ thuật | Ghi bằng chứng, phần việc còn tồn và mốc thông báo |
| **15:00** | Giao dịch pending được bàn giao đối soát | Payment operations/support | Cập nhật owner và trạng thái follow-up |
| **Sau đó** | Postmortem không đổ lỗi | Các nhóm liên quan | Đối chiếu timeline và đề xuất cải tiến runbook |

Mọi thời điểm và diễn biến là **minh họa**, không đại diện cho hệ thống thực tế.

### 14.2. Người mới đóng góp được gì mà không cần sửa production?

- Ghi timeline nhất quán với timestamp và nguồn chứng cứ.
- Kiểm tra xem các đường dẫn dashboard/ticket còn hoạt động.
- So sánh số đo theo các phân đoạn bị ảnh hưởng, chú ý thiếu dữ liệu.
- Cung cấp correlation ID đã được làm sạch phù hợp cho SME.
- Thu thập phản hồi từ support ở dạng tổng hợp.
- Theo dõi deadline cập nhật và nhắc IC khi tới mốc.
- Kiểm tra đã có chủ sở hữu cho phần backlog/giao dịch pending chưa.

Những công việc này giảm **gánh nặng nhận thức** cho người điều phối và giúp chuyên gia tập trung vào phục hồi, miễn mọi việc được giao rõ và dữ liệu được xử lý đúng quyền.

### 14.3. Những hành động cần tránh

- Tự restart service khi technical lead đang rollback, tạo hai thay đổi chồng chéo.
- Gửi cho khách hàng một ETA chỉ vì nghe ai đó nói “chắc 5 phút nữa”.
- Chia sẻ token hoặc dữ liệu thanh toán từ log vào kênh incident chung.
- Gọi tất cả request timeout là “thanh toán thất bại” khi provider có thể đã ghi nhận.
- Tuyên bố restored chỉ vì CPU và HTTP 5xx về bình thường.
- Thay đổi SEV hoặc đóng incident record khi chưa được phân quyền.

Khi phân vân, cách tốt nhất thường là **báo điều chưa chắc chắn và hỏi người giữ quyền quyết định**, không hành động âm thầm.

## 15. Năng lực nền theo từng vai trò

Không phải ai cũng cần học cùng độ sâu về mọi hệ thống. Có thể phân chia:

| Vai trò mong muốn | Cần thành thạo trước | Nên học tiếp |
|---|---|---|
| **Observer / scribe** | Thuật ngữ, timeline, impact summary, ghi nguồn bằng chứng, bảo mật thông tin | Quy trình SEV, decision log, handoff |
| **First responder / on-call phụ** | SLI của dịch vụ, cảnh báo, triage, escalation, runbook chỉ đọc, phân biệt môi trường | Mitigation có giám sát, kiểm chứng phục hồi, nhận diện tác động dữ liệu |
| **On-call chính / technical responder** | Triage và vận hành an toàn, rollback/feature flag, guardrail, telemetry, phân vai | Điều phối kỹ thuật, failover, sự cố liên dịch vụ, thiết kế runbook |
| **Technical lead** | Chẩn đoán liên hệ phụ thuộc, quản lý rủi ro thay đổi, giao nhiệm vụ, expected signal | Kỹ năng phản biện và ra quyết định trong bất định, huấn luyện người trực |
| **Incident Commander** | Đánh giá tác động/SEV, nhịp điều phối, quyết định, phân vai, truyền thông | Điều phối major incident, đổi ca/chuyển giao, tình huống BCP/DR |
| **Communications / support** | Phạm vi ảnh hưởng, ngôn ngữ mức chắc chắn, mẫu cập nhật và hướng dẫn an toàn | Phối hợp với khách hàng quan trọng, thông điệp theo tình huống dữ liệu |
| **Service owner** | Hành trình quan trọng, SLO, phụ thuộc, trách nhiệm dữ liệu, tiêu chí phục hồi | BIA, RTO/RPO, quản trị rủi ro và phân bổ nguồn lực cải tiến |

Vai trò có thể chuyển đổi trong sự nghiệp. Một người học làm scribe trước khi làm on-call chính không phải “bước lùi”: đó là cách rèn **nhận thức toàn hệ thống** và kỹ năng phối hợp.

### 15.1. Mức năng lực nên được đánh giá bằng hành vi

| Mức | Mô tả hành vi | Giới hạn phù hợp |
|---|---|---|
| **Nhận biết** | Giải thích thuật ngữ và tìm đúng nơi tra cứu | Quan sát và hỗ trợ chỉ đọc |
| **Có giám sát** | Thực hiện triage, cập nhật timeline, theo runbook cùng mentor | Không tự quyết định thay đổi rủi ro cao |
| **Tự chủ trong phạm vi** | Đưa đánh giá có chứng cứ, thực hiện thao tác đã chuẩn hóa theo quyền, xác minh và bàn giao | Escalate khi rủi ro vượt phạm vi |
| **Điều phối/huấn luyện** | Dẫn dắt quyết định, phân vai, hỗ trợ người khác, điều chỉnh runbook | Vẫn tuân thủ quyền dữ liệu, thay đổi và bảo mật |

“Tự chủ” không có nghĩa biết hoặc làm mọi thứ. Một responder tốt **biết rõ giới hạn và gọi đúng người**.

## 16. Những nhầm lẫn người mới dễ gặp

| Hiểu lầm | Vì sao sai hoặc thiếu | Cách hiểu phù hợp |
|---|---|---|
| “Alert đỏ là incident” | Một cảnh báo có thể sai, trùng hoặc không có tác động | Xác minh ngữ cảnh và triage theo tác động/rủi ro |
| “Chưa biết root cause thì chưa mở incident” | Chờ điều tra đầy đủ có thể làm tăng thiệt hại | Khai báo theo tiêu chí ảnh hưởng rồi điều tra song song |
| “Ack nghĩa là đã giải quyết” | Ack chỉ xác nhận đã nhận tín hiệu | Phân biệt acknowledge, mitigate, restore và close |
| “Người on-call phải tự làm mọi thứ” | Có thể thiếu quyền và chuyên môn | Escalation và phối hợp là kỹ năng cốt lõi |
| “IC là người debug giỏi nhất” | IC chịu trách nhiệm điều phối, không nhất thiết điều tra sâu | Phân vai IC và technical lead phù hợp |
| “SEV1 nghĩa là luôn failover” | Có SEV1 chỉ cần rollback cấu hình an toàn | Chọn biện pháp theo tác động và rủi ro |
| “Khi 5xx về 0 thì restored” | Có thể còn lỗi nghiệp vụ, traffic mất, dữ liệu sai | Kiểm tra hành trình, SLI, backlog và dữ liệu |
| “Đóng incident là mọi việc đã xong” | Follow-up dữ liệu và permanent fix có thể còn mở | Bàn giao có chủ sở hữu, phạm vi và deadline |
| “Postmortem là tìm người gây lỗi” | Quy lỗi cá nhân che điều kiện hệ thống | Học hỏi không đổ lỗi, vẫn có trách nhiệm và bằng chứng |
| “Chưa được quyền sửa production thì không giúp được” | Ghi timeline, xác minh ảnh hưởng, hỗ trợ truyền thông rất có giá trị | Nhận nhiệm vụ phù hợp năng lực và phân quyền |
| “RTO là ETA chắc chắn” | RTO là mục tiêu kế hoạch, không phải lời hứa thực tế | Giao tiếp theo tiến độ đã xác minh |
| “Càng nhiều log càng tốt” | Có thể thêm tải, lộ dữ liệu hoặc gây nhiễu | Thu bằng chứng liên quan, giới hạn và có quyền |

## 17. Bài tập ứng dụng có đáp án tham khảo

### Bài A – Chọn đúng thuật ngữ

Hệ thống vừa deploy, rồi một cảnh báo tỷ lệ timeout tăng. Người trực bấm xác nhận đã nhận cảnh báo; 10 phút sau mới quyết định mở incident.

**Câu hỏi:** Deploy, cảnh báo, bấm xác nhận và mở incident gọi là gì?

**Gợi ý:** Deploy là **event/change**; cảnh báo là **alert**; xác nhận là **acknowledge**; quyết định mở hồ sơ là **incident declaration**. Bốn hành động là những mốc khác nhau.

### Bài B – Severity và priority

Một incident ảnh hưởng rộng đến thanh toán đã được gán SEV1. Nhóm có các việc: đối soát giao dịch chưa rõ; đổi màu dashboard; đánh giá rollback cấu hình.

**Câu hỏi:** Có phải mọi việc đều cùng mức ưu tiên chỉ vì incident SEV1?

**Gợi ý:** Không. **SEV1** mô tả mức nghiêm trọng của incident. Các task phải được ưu tiên theo tác động, rủi ro và quan hệ phụ thuộc: bảo vệ giao dịch và phục hồi thường cấp bách hơn chỉnh màu dashboard.

### Bài C – Đọc SLI có điểm mù

SLI tại backend báo 100% yêu cầu thành công, nhưng không có request tới backend trong 15 phút; khách hàng báo không truy cập được.

**Câu hỏi:** Có thể kết luận dịch vụ khỏe không?

**Gợi ý:** Không. Mẫu số bằng 0 không chứng minh thành công; có thể lỗi DNS/ingress/client hoặc telemetry. Kiểm tra traffic, synthetic check, nguồn đo khác và phản ánh khách hàng.

### Bài D – Giao nhiệm vụ cho người mới

Bạn mới trực tuần đầu. IC cần người theo dõi queue age, còn technical lead đang chuẩn bị failover database.

**Câu hỏi:** Bạn nên làm gì?

**Gợi ý:** Nhận việc **đọc và báo queue age** nếu có quyền, ghi timestamp và nguồn dashboard. Không tự failover, không xóa queue hoặc replay job. Nếu thấy dữ liệu bất thường, báo IC/technical lead với bằng chứng.

### Bài E – Ai quyết định thông điệp khách hàng?

Một SME nói trên kênh kỹ thuật “chắc khoảng 10 phút nữa xong”. Bạn đang giúp support và định gửi ngay câu “sẽ phục hồi sau 10 phút”.

**Câu hỏi:** Hành động phù hợp?

**Gợi ý:** Không dùng ước lượng chưa được xác minh như lời hứa. Chuyển thông tin cho communications lead/IC; chỉ công bố điều đã xác nhận, hướng dẫn an toàn và thời điểm cập nhật tiếp.

### Bài F – Phân biệt mitigated và restored

Rollback giảm lỗi từ 30% xuống 2%, nhưng một số khu vực vẫn không thanh toán được; queue có backlog lớn.

**Câu hỏi:** Đã phục hồi chưa?

**Gợi ý:** Có cơ sở nói **đã giảm thiểu đáng kể**. Chưa đủ khẳng định restored toàn bộ; cần kiểm tra phạm vi còn lỗi, mục tiêu SLI và backlog/dữ liệu. Trạng thái thông báo phải nêu giới hạn.

### Bài G – Timeout có nghĩa giao dịch thất bại?

Client checkout timeout nhưng provider có thể đã nhận thanh toán. Một người đề nghị replay tất cả yêu cầu.

**Câu hỏi:** Bạn cần nêu nguy cơ gì và gọi ai?

**Gợi ý:** Nguy cơ tạo giao dịch trùng. Cần kiểm tra trạng thái từ nguồn có thẩm quyền, idempotency và quy trình đối soát; liên hệ technical lead/SME thanh toán/data owner theo quy định trước khi replay.

### Bài H – Incident bridge không có người điều phối

Ba nhóm cùng restart, rollback và tăng replica; không ai ghi timeline, kết quả không rõ thay đổi nào mang lại.

**Câu hỏi:** Cần sửa về tổ chức ứng phó?

**Gợi ý:** Chỉ định IC, technical lead, scribe, công bố phân quyền, ghi quyết định và thao tác production trong một nguồn chung; lần lượt kiểm chứng kết quả và tránh thay đổi chồng chéo.

### Bài I – Postmortem có lỗi lập luận

Sau incident, báo cáo kết luận “lỗi do người triển khai thiếu cẩn thận; yêu cầu họ chú ý hơn”.

**Câu hỏi:** Cần đào sâu những gì?

**Gợi ý:** Cấu hình nguy hiểm vì sao qua review/test, canary và alert có đủ không, runbook và quyền thao tác phù hợp chưa, điều kiện làm lỗi lan rộng là gì, làm sao tạo guardrail và phép thử có thể chứng minh.

### Bài J – Handoff còn thiếu

Một người bàn giao: “Lỗi gần xong rồi, cứ theo dõi giúp”.

**Câu hỏi:** Những thông tin thiết yếu còn thiếu?

**Gợi ý:** Impact và phạm vi hiện tại, SEV/IC, hành động đã làm với timestamp, tín hiệu xác minh, giả thuyết/điều chưa biết, rủi ro, backlog, người sở hữu việc tiếp theo, mốc cập nhật và điều kiện escalation.

## 18. Mô phỏng buổi tabletop cho người mới

Một buổi diễn tập ngắn có thể tổ chức trên **kịch bản giả định**, không cần đụng production.

**Bối cảnh:** dịch vụ checkout tại vùng A đang suy giảm. Alert đến on-call, support có nhiều ticket; gần đó có một bản phát hành mới. Người điều phối lần lượt đưa thêm dữ kiện.

| Lượt | Dữ kiện mới | Nhiệm vụ người học | Điều đánh giá |
|---|---|---|---|
| **1. Alert** | Synthetic checkout thất bại vùng A | Phân biệt alert và incident; tạo impact summary | Đúng thuật ngữ và không kết luận nguyên nhân vội |
| **2. Phân cấp** | Khách hàng thanh toán bị lỗi, một số kết quả chưa rõ | Đề xuất khai báo, SEV và người cần gọi | Có xét dữ liệu và tác động, không chỉ tỷ lệ lỗi |
| **3. Phân vai** | Ba nhóm tham gia bridge | Xác định IC, technical lead, comms, scribe | Không để nhiều người cùng thao tác |
| **4. Mitigation** | Rollback có thể nhanh nhưng cần kiểm tra schema | Đề xuất kiểm chứng an toàn và stop condition | Không đánh đổi dữ liệu để rút vài phút |
| **5. Validation** | 5xx về 0 nhưng traffic giảm mạnh | Chỉ ra bằng chứng khôi phục còn thiếu | Biết điểm mù mẫu số, kiểm tra client/end-to-end |
| **6. Handoff** | Có 48 giao dịch pending | Viết bàn giao và thông điệp giới hạn | Có owner đối soát, trạng thái restored đúng phạm vi |
| **7. Learning** | Phát hiện canary/alert chưa đủ | Đề xuất action item và phép diễn tập | Không dừng ở “nhắc nhân viên cẩn thận” |

Đổi vai sau mỗi lượt để người học trải nghiệm cách IC, scribe, technical lead và communications lead suy nghĩ. Sau diễn tập, giữ lại **ba lỗi quy trình lớn nhất**, giao owner và thử lại khi cập nhật runbook.

### 18.1. Các tiêu chí đánh giá sau tabletop

Một người mới sẵn sàng tham gia dưới giám sát khi có thể:

- Tóm tắt tác động bằng ngôn ngữ người dùng.
- Tách sự thật, giả thuyết và điều chưa rõ.
- Dùng escalation đúng vai, không cố xử lý ngoài quyền.
- Đề xuất bước tiếp theo có mục tiêu kiểm chứng.
- Ghi timeline, mốc và người phụ trách đáng tin.
- Nêu rủi ro dữ liệu hoặc hậu quả trước hành động khó đảo ngược.
- Bàn giao minh bạch và không hứa ETA tùy tiện.

Đây là **chỉ báo năng lực**, không phải giấy phép tự động nhận quyền production. Tổ chức vẫn cần huấn luyện, giám sát và đánh giá phù hợp với hệ thống thực.

## 19. Từ incident thực tới năng lực học hỏi liên tục

Những bài học tốt nhất thường đến từ việc quan sát cách người trực ra quyết định trong điều kiện thông tin chưa đầy đủ. Sau mỗi lần tham gia, bạn có thể ghi một **learning note** ngắn:

~~~text
INCIDENT LEARNING NOTE
My role: observer / scribe / on-call trainee
User journey affected: checkout
Signal that revealed impact: per-region success SLI and support reports
Important terminology used: SEV2, mitigation, restored, pending
One decision I understood: rollback after verifying compatibility
One risk I noticed: payment retries could create duplicate effects
One gap in my knowledge: how pending payments are reconciled
One runbook/dashboard improvement to suggest: clearer provider-status link
Next practice: tabletop with unknown transaction states
~~~

Không chép dữ liệu khách hàng, token, log nhạy cảm hoặc thông tin nhân sự riêng tư vào ghi chú học tập. Nếu note dùng chung, phải tuân thủ quyền truy cập và cách ẩn danh theo chính sách.

### 19.1. Lộ trình đi tới trách nhiệm cao hơn

Thực hành nên theo hướng **quan sát → hỗ trợ chỉ đọc → tham gia triage có giám sát → thực hiện runbook trong phạm vi được phép → phối hợp/điều phối**, kèm đánh giá:

- **Kiến thức:** giải thích được mục tiêu và rủi ro.
- **Kỹ năng:** thu thập và diễn giải số liệu, truyền thông, thao tác có kiểm soát.
- **Thái độ vận hành:** thừa nhận bất định, báo sớm khi vượt quyền, ưu tiên người dùng.
- **Bằng chứng năng lực:** kết quả diễn tập, kiểm tra runbook và phản hồi của mentor.
- **Độ sẵn sàng hệ thống:** quyền, người dự phòng, tài liệu và công cụ thật sự hoạt động.

Nếu thiếu bất kỳ điều kiện quan trọng nào, hãy chọn nhiệm vụ tiếp theo để học hoặc cải tiến hệ thống, thay vì giả định một khóa học lý thuyết đủ để trực độc lập.

## 20. Bảng tra nhanh một trang

| Khi nghe ai đó nói… | Hãy hiểu và hỏi tiếp… |
|---|---|
| “Alert bắn rồi” | Tín hiệu gì? Ảnh hưởng người dùng đã xác minh chưa? |
| “Đã ack” | Ai nhận, đang triage gì, khi nào cập nhật? |
| “SEV2” | Tiêu chí tác động nào, ai là IC, cần huy động ai? |
| “Có deployment gần đây” | Đây là giả thuyết; có số liệu so sánh hoặc trace không? |
| “Rollback ngay” | Tương thích dữ liệu chứ, ai có quyền, stop condition và kiểm chứng ra sao? |
| “Failover” | Dữ liệu mới nhất ở đâu, có split-brain, RPO và quyền quyết định gì? |
| “SLO vẫn đạt” | Một vùng/tenant đang lỗi có bị che bởi chỉ số tổng hợp không? |
| “Burn rate 20×” | Tỷ lệ lỗi thực và số người/giao dịch chịu tác động là bao nhiêu? |
| “Mitigated rồi” | Đã giảm ảnh hưởng nào, còn luồng nào suy giảm? |
| “Restored rồi” | Bằng chứng end-to-end, SLI và dữ liệu; khoảng ổn định đã đủ chưa? |
| “Đóng incident” | Hậu quả còn lại có owner và điều kiện hoàn tất chưa? |
| “Chờ root cause” | Có biện pháp giảm thiểu an toàn nào không cần chờ không? |
| “Gửi ETA” | Đây là tiến độ có bằng chứng hay chỉ là ước lượng chưa xác minh? |
| “Viết postmortem” | Điều kiện hệ thống và rào chắn nào cần sửa, ai chứng minh cải tiến? |

## 21. Checklist cuối bài: sẵn sàng đóng góp vào một incident

Trước khi nói “tôi có thể tham gia trực”, tự kiểm tra:

- [ ] Tôi phân biệt được **event, alert, incident, problem, change và ticket**.
- [ ] Tôi biết ý nghĩa **impact, urgency, SEV, priority và escalation**.
- [ ] Tôi hiểu **SLI/SLO** đo điều gì và không đánh đồng CPU hoặc HTTP 200 với thành công nghiệp vụ.
- [ ] Tôi phân biệt **ack, mitigation, restoration, recovery và permanent fix**.
- [ ] Tôi biết IC, technical lead, scribe, communications, support, SME và service owner làm gì.
- [ ] Tôi có thể tạo **impact summary** nêu phạm vi, thời điểm, bằng chứng và điều chưa rõ.
- [ ] Tôi ghi **fact, hypothesis, action, result** tách biệt, có mốc thời gian và nguồn.
- [ ] Tôi biết tìm **runbook, dashboard, on-call roster, incident record** và đường liên hệ dự phòng.
- [ ] Tôi xác định được **quyền thao tác**, các hoạt động cần giám sát hoặc phê duyệt.
- [ ] Tôi biết rủi ro **rollback, failover, retry, replay và giao dịch chưa rõ trạng thái**.
- [ ] Tôi có thể giải thích vì sao **alert resolved chưa đủ để tuyên bố restored**.
- [ ] Tôi biết cập nhật trạng thái trung thực, nêu mức chắc chắn và **không hứa ETA vô căn cứ**.
- [ ] Tôi bàn giao được việc còn tồn với **người sở hữu và mốc kiểm tra**.
- [ ] Tôi hiểu postmortem không đổ lỗi nhưng vẫn có **trách nhiệm và cải tiến được kiểm chứng**.
- [ ] Tôi đã tham gia **diễn tập hoặc quan sát có hướng dẫn** trước khi nhận nhiệm vụ khó đảo ngược.

Hãy ghi nhớ năm câu ngắn trong ca ứng phó:

> **Người dùng đang chịu tác động gì?**  
> **Chúng ta biết chắc điều gì và còn chưa biết điều gì?**  
> **Ai đang điều phối, ai có quyền và ai thực hiện bước tiếp theo?**  
> **Biện pháp nào giảm hại an toàn, và bằng chứng nào xác nhận đã hiệu quả?**  
> **Việc gì còn tồn, ai tiếp quản và lần sau sẽ tốt hơn bằng cách nào?**

Một người tham gia incident có giá trị không phải là người thuộc nhiều thuật ngữ nhất hay đưa ra lệnh khôi phục nhanh nhất, mà là người **góp phần tạo bức tranh chung, ra quyết định đúng phạm vi, bảo vệ người dùng, ghi bằng chứng đáng tin và giúp đội học hỏi sau sự cố**. Học đúng thứ tự — hiểu dịch vụ, đọc tác động, phối hợp vai trò, giảm thiểu an toàn, xác minh khôi phục rồi cải tiến — là nền tảng để phát triển từ người quan sát thành người ứng phó đáng tin cậy trong hệ thống DevOps.
