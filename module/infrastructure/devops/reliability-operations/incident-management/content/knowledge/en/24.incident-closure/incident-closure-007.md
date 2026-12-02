# Đặt lịch phân tích sau sự cố theo mức nghiêm trọng

Sau một sự cố dịch vụ, đội ứng trực có thể đã khôi phục checkout, giảm lỗi API, đối soát những giao dịch cần xử lý và chuẩn bị đóng Incident Command. Tuy nhiên, nếu mọi người trở lại công việc thường ngày mà không có **một lịch phân tích sau sự cố được xác nhận**, dữ liệu nhanh chóng hết hạn lưu giữ, các quyết định dưới áp lực bị quên, người tham gia đổi ca và bài học dừng ở câu “lần sau cẩn thận hơn”. Mặt khác, yêu cầu một buổi họp dài cho mọi cảnh báo nhỏ cũng làm đội kỹ thuật kiệt sức và khiến việc học tập trở thành nghi thức hành chính.

**Đặt lịch phân tích sau sự cố theo mức nghiêm trọng** là quá trình lựa chọn *hình thức và mức ưu tiên review*, xác định *mốc phải hoàn thành*, phân công *người điều phối và người sở hữu kết quả*, bảo đảm *những người cần thiết có mặt*, chuẩn bị *bằng chứng còn truy vết được* và ghi nhận *lịch hẹn có thể thực hiện*. Quyết định dựa trên **SEV, tác động thực tế, rủi ro dữ liệu và bảo mật, mức độ lặp lại, nghĩa vụ và chính sách tổ chức** — không chỉ vào số lượng lỗi HTTP.

Đây là kỹ năng của chương **Đóng sự cố** trong module `DEVOPS_INCIDENT_MANAGEMENT`. Nó nối công việc phát hiện, phân cấp mức ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục với **postmortem không đổ lỗi**, cải tiến runbook, các action items có nghiệm thu và diễn tập ứng phó. Một lịch review đúng là **điểm bàn giao từ ứng cứu sang học tập có trách nhiệm**; nó không thay thế điều kiện đóng sự cố về phục hồi người dùng và an toàn dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *incident closure*, *hotwash/debrief ngắn*, *postmortem đầy đủ*, *review chuyên môn về an ninh/dữ liệu* và *đánh giá hiệu quả action items*.
2. Xác định sự cố nào cần review theo **mức nghiêm trọng và các trigger ngoại lệ**, kể cả near miss hoặc lỗi tái diễn.
3. Chọn mốc bắt đầu đếm hạn, khung thời gian, mức ưu tiên và cách xử lý ngày nghỉ, múi giờ, thành viên đang trực hoặc vắng mặt theo **policy thực**.
4. Giao **facilitator, scribe, accountable owner**, thành phần cần tham gia và người có quyền phê duyệt kết quả.
5. Chuẩn bị bằng chứng, câu hỏi điều tra và cấu trúc cuộc họp theo nguyên tắc **blameless**, tách sự kiện khỏi giả thuyết.
6. Hoàn tất việc đặt lịch bằng **calendar invite, acknowledgement, agenda, evidence links, deadline, escalation và tracker**, không chỉ lời hứa “sẽ họp”.
7. Đánh giá việc dời lịch, đổi SEV, sự cố liên quan và hành động sau review để không bỏ sót nghĩa vụ.

## 1. Vì sao phải đặt lịch trước khi kết thúc điều phối?

Sau khi hệ thống đã ổn định, đội dễ gặp bốn vấn đề:

- **Mất bằng chứng:** metric có retention ngắn, dashboard dùng cửa sổ động, chat bị trôi, log sampling và callback đến muộn.
- **Mất bối cảnh:** người trực quên lý do chọn rollback thay vì failover, hoặc tưởng một giả thuyết đã được chứng minh.
- **Mất trách nhiệm:** ai cũng đồng ý “cần postmortem” nhưng không ai tổ chức, không có hạn hoặc người tham gia trọng yếu.
- **Mất năng lực học tập:** findings không trở thành bản sửa, cảnh báo, thay đổi runbook hoặc diễn tập được kiểm chứng.

Đặt lịch khi Incident Command còn đủ thông tin giúp **giữ chủ đề, ưu tiên, bằng chứng và owner**. Tuy nhiên, **không kéo dài ứng cứu chỉ vì chưa hoàn thành văn bản postmortem**, trừ khi chính sách đặc thù yêu cầu. Có thể đóng ứng cứu chủ động khi các *closure gates* đã đạt và việc review được chuyển giao hợp lệ.

### Ba mốc cần ghi riêng

| Mốc | Ý nghĩa | Không nên suy diễn |
|---|---|---|
| **Recovery verified** | Hành trình người dùng/dữ liệu đạt tiêu chí xác minh trong phạm vi đo | Root cause đã sửa vĩnh viễn |
| **Incident closed** | IC hoặc vai trò được ủy quyền kết thúc điều phối theo policy, có owner cho rủi ro tồn và follow-up | Postmortem đã hoàn thành |
| **Postmortem completed/approved** | Bản phân tích và action plan được review theo tiêu chuẩn tổ chức | Mọi action item đã triển khai/nghiệm thu |

Một lịch postmortem đã xác nhận cũng **chưa** phải kết quả postmortem. Cần theo dõi trạng thái `SCHEDULED → HELD → DRAFTED → REVIEWED/APPROVED → ACTIONS_TRACKED` hoặc ánh xạ sang workflow thật.

## 2. “Phân tích sau sự cố” gồm những hình thức nào?

Không phải mọi sự cố đều cần cùng một cuộc họp hay cùng tài liệu.

| Hình thức | Khi hữu ích | Đầu ra mong đợi | Giới hạn |
|---|---|---|---|
| **Hotwash / immediate debrief** | Ngay sau ứng cứu lớn, khi ký ức về bước xử lý còn mới | Tóm tắt điều phát hiện, điều chưa rõ, các rủi ro và bằng chứng cần giữ | Không thay postmortem hệ thống |
| **Lightweight incident review** | Sự cố nhỏ, ảnh hưởng thấp nhưng đáng ghi học tập | Timeline ngắn, findings có căn cứ, một vài actions rõ | Không bỏ qua trigger dữ liệu/bảo mật |
| **Full blameless postmortem** | SEV cao, tác động rộng, kéo dài, lặp lại, hoặc trigger theo policy | Timeline và impact có bằng chứng, phân tích điều kiện, contributing factors, actions và DRI/DoD | Không phải điều tra lỗi cá nhân |
| **Technical deep dive** | Cơ chế lỗi phức tạp, nhiều hệ phụ thuộc, cần tái hiện thử nghiệm | Giả thuyết, thực nghiệm, kiểm chứng cơ chế lỗi | Có thể diễn ra sau buổi đầu; không làm trễ bảo vệ người dùng |
| **Data/payment reconciliation review** | Giao dịch chưa rõ, mất/trùng event, correctness hoặc tính nhất quán | Kết quả đối soát, bất biến, hành động bù/phòng ngừa | Theo quyền và thẩm quyền domain |
| **Security/privacy investigation** | Nghi ngờ truy cập trái phép, rò rỉ, nghĩa vụ chuyên biệt | Kết luận và hành động theo quy trình chuyên môn | Không thay bằng postmortem rộng; có thể cần bí mật |
| **Cross-incident trend review** | Nhiều SEV thấp lặp lại, chuỗi near misses, pattern cảnh báo yếu | Chủ đề hệ thống, thay đổi chung, owner | Không xóa hồ sơ từng sự cố |
| **Action-effectiveness review** | Sau khi fix/runbook được áp dụng | Bằng chứng rằng biện pháp phòng ngừa đã hoạt động | Không chỉ đếm số ticket Done |

Hình thức có thể kết hợp: **hotwash sớm → postmortem đầy đủ → review tiến độ fixes**. Đây là các mốc có mục tiêu khác nhau, không nên đặt ba cuộc họp với cùng agenda rồi gọi là “đủ quy trình”.

## 3. Sử dụng SEV để quyết định mức ưu tiên và hình thức review

**SEV (severity)** thường phản ánh mức ảnh hưởng và tính khẩn cấp của sự cố. Tuy nhiên, **SEV-1 có phải nghiêm trọng hơn SEV-2, SEV-0 có tồn tại hay không, ai có quyền gán SEV, các ngưỡng là gì** đều tùy thang phân cấp của tổ chức. Không tự áp quy ước thứ tự số nếu chưa kiểm tra policy.

Khi đặt lịch, nên đọc **định nghĩa và bằng chứng của SEV** chứ không chỉ nhãn. Cùng một lượng 5xx có thể mang rủi ro khác nhau nếu đó là màn hình gợi ý so với xác thực tài khoản, thanh toán hoặc ghi dữ liệu.

### 3.1. Các yếu tố cần cân nhắc

1. **Tác động người dùng:** hành trình cốt lõi bị ngừng, hoàn tất sai, độ trễ nghiêm trọng hoặc số nhóm khách hàng chịu ảnh hưởng.
2. **Thời lượng và khả năng lan rộng:** xảy ra một lần ngắn hay kéo dài; có lan sang nhiều vùng/tenant/phụ thuộc không?
3. **Dữ liệu và an toàn:** có mất/trùng giao dịch, sai quyền, split-brain, dữ liệu cũ vượt cam kết, trạng thái chưa rõ không?
4. **Nghĩa vụ kinh doanh:** SLA, quyền lợi, cam kết khách hàng, tài chính, yêu cầu chuyên ngành.
5. **Khả năng phát hiện và phục hồi:** detection trễ, dashboard sai, runbook không đủ, mitigation rủi ro.
6. **Tính lặp lại:** sự cố gần giống tái diễn hoặc các near misses liên tục.
7. **Bằng chứng mới:** hậu quả đến muộn có thể khiến SEV/đánh giá mức rủi ro thay đổi sau closure.

### 3.2. Ma trận lựa chọn minh họa

Bảng dưới **chỉ minh họa một chính sách giả định**, không phải tiêu chuẩn ngành, cam kết SLA hay quy định thực của một công ty.

| Nhóm theo mức độ tác động | Ví dụ điều kiện | Review phù hợp | Ưu tiên lịch |
|---|---|---|---|
| **Cực kỳ nghiêm trọng** (SEV cao nhất theo policy) | Dịch vụ cốt lõi gián đoạn diện rộng, mất dữ liệu, nguy cơ an toàn nghiêm trọng | Hotwash ngắn sớm, full blameless postmortem, review chuyên môn nếu cần | Ưu tiên rất cao; chọn mốc policy cho từng bước |
| **Nghiêm trọng** | Luồng chính mất hoặc suy giảm lớn, nhiều khách hàng, rủi ro tái phát đáng kể | Full review hoặc full postmortem tùy policy | Cao; không để trôi qua nhiều vòng công việc |
| **Trung bình** | Tác động có giới hạn nhưng rõ, kéo dài, mitigation cần cải thiện | Lightweight/full tùy trigger | Theo lịch và deadline đã công bố |
| **Thấp** | Lỗi nhỏ, ít tác động, không có dấu hiệu dữ liệu/an toàn | Review bất đồng bộ hoặc ghi vào trend review nếu policy cho phép | Theo chu kỳ học tập và giá trị cải tiến |
| **Near miss / không mất SLO nhưng nguy hiểm** | Failover suýt tạo split-brain, retry suýt thu tiền trùng, cảnh báo phát hiện rủi ro lớn trước khi tác động | Review theo rủi ro, có thể tương đương SEV cao | Không tự xếp “không cần phân tích” vì 5xx = 0 |
| **Nhiều sự cố nhỏ giống nhau** | Repeated alerts/rollbacks hoặc cùng guardrail thất bại | Cross-incident review kèm liên kết từng incident | Nâng mức ưu tiên theo pattern, tránh lặp không người chịu trách nhiệm |

### 3.3. Trigger ngoại lệ phải được ghi rõ

Ngay cả khi incident được phân SEV thấp, tổ chức có thể yêu cầu **review bắt buộc** nếu có:

- Dữ liệu cá nhân, an ninh, phân quyền hoặc khả năng lộ thông tin.
- Thu tiền, hoàn tiền, hóa đơn, giao dịch không rõ kết quả hoặc sai tính đúng đắn dữ liệu.
- Vi phạm điều khoản hợp đồng, SLO/SLA hoặc yêu cầu báo cáo theo lĩnh vực áp dụng.
- Mất khả năng DR, fencing writer không chắc, backup/replication quá hạn.
- Sự cố lặp nhiều lần, near miss nguy hiểm, cảnh báo không kích hoạt hoặc khách hàng phát hiện trước.
- Sử dụng thao tác khẩn cấp có độ rủi ro cao, ví dụ sửa dữ liệu tay hoặc vô hiệu một guardrail bảo mật.
- Yêu cầu từ IC, service owner, Security/Privacy/Data/Business theo đúng thẩm quyền.

**Không dùng SEV thấp làm lý do bỏ qua những nghĩa vụ có trigger riêng.** Ngược lại, không tự nâng SEV chỉ để được họp nếu quy trình đã có cơ chế yêu cầu review theo rủi ro.

## 4. Thiết kế chính sách thời hạn mà không áp số cứng cho mọi dịch vụ

Các cụm từ như “phải có postmortem trong 24 giờ” hoặc “SEV-2 review trong ba ngày” **không có tính phổ quát**. Một đội phân tán múi giờ, sự cố bảo mật nhạy cảm, dữ liệu đối soát đến muộn hoặc một ngày lễ cần cơ chế hợp lý hơn.

Chính sách tốt phải quy định **ít nhất**:

| Thành phần | Câu hỏi cần được chính sách trả lời |
|---|---|
| **Trigger** | SEV/near miss/loại tác động nào bắt buộc review, hình thức nào? |
| **Anchor time** | Hạn được tính từ lúc declared, impact end, recovered, incident closed hay mốc khác? |
| **Clock** | Giờ liên tục hay ngày làm việc? Dùng timezone và lịch nghỉ nào? |
| **Scheduling deadline** | Chậm nhất khi nào phải có owner, lịch và lời mời được xác nhận? |
| **Meeting deadline** | Chậm nhất khi nào phải tổ chức review? |
| **Draft/review deadline** | Khi nào phải có tài liệu và vòng phản hồi? |
| **Approval/evidence** | Ai duyệt kết quả, bằng chứng hoàn tất là gì? |
| **Exceptions** | Nếu vendor chưa trả lời, người chủ chốt vắng, có legal hold hoặc còn dữ liệu pending thì sao? |
| **Escalation** | Ai được phép dời hạn và cần ghi gì? |
| **Action tracking** | Sau buổi review, khi nào phải có DRI, acceptance và nhịp theo dõi fixes? |

### Ví dụ cấu hình mức ưu tiên — giả định

Giả sử một tổ chức **tự lựa chọn** các mốc sau trong policy nội bộ:

| Loại review | Yêu cầu lập lịch minh họa | Thời điểm tổ chức minh họa | Kết quả |
|---|---|---|---|
| Full review cho mức nghiêm trọng nhất | Có facilitator và lịch sơ bộ trước khi kết thúc điều phối nếu an toàn | Buổi debrief sớm; postmortem chính trong cửa sổ làm việc ngắn theo policy | Timeline/evidence, risk review, action register |
| Full review cho SEV nghiêm trọng | Lịch và participants được xác nhận tại closure hoặc mốc bàn giao | Review trong vài ngày làm việc theo policy | Contributing factors và fixes có DoD |
| Lightweight cho SEV trung bình | Owner và deadline được xác nhận | Review ngắn/asynchronous trong cửa sổ policy | Findings/action checklist |
| Low-severity trend review | Ghi owner và đợt gom nhóm định kỳ | Review theo chu kỳ đội | Phân tích pattern, sửa guardrails |
| Security/data incident | Kích hoạt owner chuyên biệt ngay theo trigger | Theo lịch và thẩm quyền riêng, song song review chung khi được phép | Kết quả chuyên môn và xử lý nghĩa vụ |

**Đây không phải các hạn bắt buộc** và không đưa vào vận hành nếu chưa được chủ sở hữu quy trình phê duyệt. Bài học ưu tiên cách xác định, lưu và theo dõi **hạn có căn cứ** thay vì bịa một SLA.

## 5. Phân biệt “đặt lịch”, “họp”, “xuất bản” và “đóng action”

Một mốc review có thể có nhiều trạng thái:

```mermaid
stateDiagram-v2
    [*] --> TriggerIdentified
    TriggerIdentified --> OwnerPending
    OwnerPending --> OwnerAccepted: Facilitator nhận trách nhiệm
    OwnerPending --> Reassign: Không có thẩm quyền/nguồn lực
    Reassign --> OwnerPending
    OwnerAccepted --> Tentative: Đề xuất thời gian và phạm vi
    Tentative --> Scheduled: Lịch, agenda, người cần thiết được xác nhận
    Scheduled --> Prepared: Thu bằng chứng và pre-read
    Prepared --> Held: Buổi review được thực hiện
    Held --> Drafted: Có bản nháp kết luận
    Drafted --> Reviewed: Các owner chuyên môn review
    Reviewed --> Approved: Duyệt theo policy
    Approved --> ActionsTracked: Action items có DRI, hạn và DoD
    Scheduled --> RescheduleNeeded: Phát sinh trở ngại
    RescheduleNeeded --> Scheduled: Dời lịch có lý do và thông báo
```

Tên trạng thái là **mô hình minh họa**, có thể ánh xạ vào công cụ nội bộ. Quan trọng là không đổi `Tentative` thành `Scheduled` chỉ vì đã tạo calendar event mà người phải tham gia chưa xác nhận hoặc chưa thể xem pre-read.

### Tiêu chí tối thiểu của trạng thái Scheduled

- Có **incident ID**, severity/trigger và loại review.
- Có **facilitator/DRI đã chấp nhận** và người chịu trách nhiệm ghi biên bản.
- Có ngày giờ **kèm timezone**, duration, location/link hoặc phương thức async.
- Có thành phần **required vs optional**, người thay thế khi vắng.
- Có agenda, mục tiêu và mốc chuẩn bị bằng chứng.
- Có nguồn tài liệu đọc trước với **quyền truy cập phù hợp**.
- Có hạn theo policy, trạng thái xác nhận và **đường escalation** nếu cuộc họp không thể diễn ra.

Calendar invite được gửi là **bằng chứng thao tác**, chưa tự chứng minh người tham gia có thể dự và cuộc họp có đủ điều kiện.

## 6. Chọn thời điểm dựa trên độ khẩn cấp và chất lượng thông tin

### 6.1. Không đặt lúc đội vẫn đang chống sự cố nguy hiểm

Trong thời gian thanh toán có thể bị thu tiền trùng hoặc database writer có nguy cơ split-brain, **ưu tiên containment, xác minh an toàn và giảm tác động**. Có thể tạo một lịch tạm hoặc ghi owner trong tracker, nhưng không ép technical lead bỏ cuộc ứng cứu để họp hồi cứu.

Buổi debrief ngắn có thể được tổ chức sau khi **luồng chính và an toàn đang được kiểm soát**; full postmortem cần thời gian tổng hợp chứng cứ, không nên diễn ra trong trạng thái mọi kết luận đều chưa xác minh.

### 6.2. Cân bằng ký ức mới và bằng chứng đủ

**Họp quá sớm** có thể tạo ra câu chuyện “root cause” sai khi callback/ledger đến muộn và trace chưa được đối chiếu. **Họp quá muộn** khiến quyết định bị quên, bằng chứng hết hạn và các rủi ro lặp lại. Nên:

1. **Ghi ngay** timeline, quyết định, giả thuyết và link chứng cứ.
2. Làm một **hotwash ngắn** nếu ảnh hưởng lớn và cần giữ ngữ cảnh.
3. Xác định **các nguồn dữ liệu nào còn đang tới muộn** và owner chịu trách nhiệm bổ sung.
4. Đặt full review trong mốc policy, gửi pre-read đúng lúc.
5. Nếu còn thiếu dữ liệu chủ chốt, tổ chức **review giai đoạn một với uncertainty rõ**, rồi deep dive riêng, thay vì vô hạn dời buổi đầu.

### 6.3. Ngày làm việc, ca trực và nghỉ lễ

Phân biệt **elapsed time** và **business time**. Ví dụ chính sách nói “ba ngày làm việc từ khi đóng sự cố”: thời điểm đóng vào chiều thứ Sáu sẽ không cho cùng hạn với “72 giờ liên tục”. Thời gian cần được tính theo lịch làm việc, ngày lễ và múi giờ **do policy chọn**.

Nếu nhóm có thành viên ở nhiều quốc gia, phải chốt:

- Một timezone chuẩn cho hồ sơ, ví dụ UTC với ISO 8601 có offset.
- Thời gian hiển thị theo lịch địa phương của người tham gia.
- Ngày lễ/giờ làm việc của nhóm giữ thẩm quyền, không tự suy cả thế giới có cùng lịch.
- Thành phần tham gia phải được báo **giờ tương ứng và ngày có thể khác nhau** nếu cuộc họp sát nửa đêm.
- Nếu giờ trùng trực/on-call chính, có người thay thế hoặc đổi lịch không làm giảm an toàn dịch vụ.

## 7. Chọn người tham gia để phân tích hệ thống thay vì tìm lỗi cá nhân

Không mời toàn bộ công ty để “đủ người”, cũng không chỉ mời người quản lý chưa trực tiếp biết hệ thống. Thành phần phải đủ **chuyên môn, bối cảnh, quyền quyết định và sự an toàn tâm lý**.

| Vai trò | Trách nhiệm | Điều cần tránh |
|---|---|---|
| **Facilitator** | Điều phối trung lập, giữ phạm vi và nguyên tắc không đổ lỗi, bảo đảm các góc nhìn được nghe | Biến review thành hỏi cung người trực |
| **Incident Commander** | Cung cấp quyết định, giới hạn thông tin lúc ứng cứu, quyền điều phối và handoff | Dùng quyền lực để chốt root cause khi bằng chứng chưa đủ |
| **Scribe/record owner** | Ghi timeline, giả thuyết, findings, câu hỏi chưa rõ, decisions và action IDs | Chép toàn bộ hội thoại không có cấu trúc |
| **Technical/Service owner** | Đường lỗi, deployment, retry, capacity, SLI và các lựa chọn kỹ thuật | Đẩy trách nhiệm cho một cá nhân deploy |
| **SRE/On-call/Observability** | Phát hiện, alert, incident process, mitigation, hạn chế telemetry | Chỉ báo cáo CPU/pod, bỏ user outcomes |
| **Data/DB/Payment owner** | Correctness, reconciliation, replication và nghĩa vụ dữ liệu | Bỏ qua trạng thái unknown hoặc callback muộn |
| **Product/Business owner** | Hành trình người dùng, cam kết, tác động nghiệp vụ và ưu tiên | Quy mức nghiêm trọng chỉ theo doanh thu tức thời |
| **Customer Support/Comms** | Phản ánh khách hàng, mốc thông báo, hướng dẫn và ảnh hưởng ngoài telemetry | Công bố nhận định chưa được xác minh |
| **Security/Privacy/Legal khi cần** | Quy trình riêng cho thông tin nhạy cảm, nghĩa vụ và rủi ro | Đưa raw security evidence vào review rộng |
| **Action DRI/Approver** | Có thể chấp thuận scope, ưu tiên và nghiệm thu cải tiến | Giao action cho người vắng mặt/chưa nhận trách nhiệm |

Không phải mọi vai trò phải ngồi trong một cuộc họp 90 phút. **Required attendees** là những người nếu vắng sẽ không thể đạt mục tiêu review hoặc không thể phê duyệt kết luận thuộc thẩm quyền; **optional/consulted** có thể trả lời async.

### 7.1. Trung lập và xung đột lợi ích

Với sự cố nhạy cảm, facilitator có thể là người **không trực tiếp ra quyết định kỹ thuật trọng yếu** để giảm thiên lệch. Điều này không có nghĩa người ứng trực bị loại khỏi review — trải nghiệm của họ là bằng chứng quan trọng. Facilitator nên thiết lập:

- Mục tiêu là **hiểu điều kiện hệ thống** và cải thiện khả năng phòng ngừa.
- Không ép người tham gia nhận trách nhiệm cá nhân cho kết quả hệ thống phức tạp.
- Tách **điều đã quan sát, giả thuyết và các lựa chọn khi thiếu thông tin**.
- Không ghi kết luận “ai gây sự cố” khi chỉ có thứ tự thời gian deploy và lỗi.
- Dữ liệu nhân sự và đánh giá hiệu suất được xử lý ở **quy trình riêng**, không biến blameless postmortem thành buổi xử lý kỷ luật trá hình.

## 8. Ai có trách nhiệm đặt lịch, ai chịu trách nhiệm hoàn thành?

### 8.1. Một đầu mối accountable

Ở thời điểm closure, IC hoặc vai trò được policy giao phải xác định **một accountable owner** cho kết quả postmortem — thường là facilitator được chỉ định, SRE/Incident Program Owner hoặc service owner. Người này **cần chấp nhận việc** và chịu trách nhiệm huy động nguồn lực, giữ hạn, escalations nếu blocked và bảo đảm đầu ra hoàn thành.

Người thực hiện các phần có thể khác:

- **Scheduler/Coordinator:** gửi lịch, kiểm tra attendee, room/link và quyền truy cập.
- **Scribe:** chuẩn bị timeline và tài liệu.
- **Evidence owners:** cung cấp metrics, ledger, audit, SLI và những phần chưa chắc chắn.
- **Facilitator:** tổ chức buổi review hiệu quả, duy trì blameless.
- **Review approvers:** phê duyệt findings/action plan theo policy.
- **Action item DRIs:** triển khai và nghiệm thu cải tiến sau buổi review.

**Người gửi lịch không tự động là người chịu trách nhiệm cuối cùng về chất lượng review**. Và một owner mới chỉ được gán tên chưa đồng nghĩa đã nhận việc.

### 8.2. Bàn giao hai chiều

Một tin nhắn xác nhận phù hợp:

> “Tôi nhận vai trò postmortem DRI cho INC-EXAMPLE-2407, mức ưu tiên theo SEV và trigger dữ liệu đã xác nhận. Tôi sẽ tổ chức full review trong cửa sổ policy, thu timeline/evidence từ Checkout, Data và SRE; phiên phân tích ban đầu sẽ đánh dấu những giao dịch chưa đối soát là UNKNOWN. Tôi đã có link hồ sơ, cần Data Owner phê duyệt phạm vi chia sẻ; nếu evidence hết retention hoặc thiếu người có thẩm quyền, tôi sẽ escalate trước mốc review đã chốt.”

Nếu người được đề xuất vắng, không có quyền hoặc bị quá tải, trạng thái phải là `OWNER_PENDING` và có người điều phối lại, **không âm thầm đánh dấu đã giao xong**.

## 9. Thiết kế agenda để dùng đúng thời lượng

Một agenda tốt giúp rút kinh nghiệm **không đi quá sâu vào truyện kể từng lệnh** nhưng cũng không vội kết luận.

### Ví dụ buổi full review 75 phút — minh họa, không bắt buộc

| Phần | Phút | Câu hỏi/đầu ra |
|---|---:|---|
| Mục tiêu và nguyên tắc blameless | 5 | Phạm vi, bảo mật, tiêu chí thảo luận |
| User impact và timeline từ bằng chứng | 15 | Onset/detect/declare/mitigate/recover; uncertainty |
| Cơ chế lỗi và contributing factors | 20 | Điều kiện kỹ thuật, tổ chức, monitoring, trade-offs; giả thuyết |
| Đánh giá detection và incident response | 10 | Điều giúp ích, điều cản trở, chất lượng runbook |
| Rủi ro còn tồn và phương án phòng ngừa | 15 | Action candidates, priority, kiểm soát ngắn hạn |
| Chốt việc, owner và câu hỏi mở | 10 | DRI, acceptance criteria, deadline/review và người xác minh |
| **Tổng** | **75** | Có draft và quyết định bước tiếp |

Với sự cố dữ liệu phức tạp, cần phiên kỹ thuật riêng cho ledger/replication hoặc sâu hơn. Với SEV thấp, lightweight review ngắn hoặc async có thể đủ. **Thời lượng là công cụ điều phối, không phải chất lượng được chứng nhận theo số phút họp.**

### 9.1. Những câu hỏi blameless có giá trị

- Người dùng thực sự trải nghiệm điều gì, bằng nguồn nào?
- Hệ thống và người trực biết những gì **tại thời điểm** quyết định?
- Alert nào kích hoạt, alert nào không, điều gì làm detection chậm?
- Vì sao một thay đổi được cho là an toàn? Test/guardrail nào chưa bao phủ?
- Retry, timeout, dependency, capacity và dữ liệu tác động qua lại thế nào?
- Vì sao rollback/failover/load shedding được chọn? Nó tạo tác dụng phụ gì?
- Điều gì đã giúp phục hồi nhanh hơn, và điều gì làm rủi ro tăng?
- Nếu xảy ra lại với tải/region/tenant khác, những bảo vệ nào sẽ hiệu quả?
- Bằng chứng nào còn thiếu, ai có thể xác minh với chi phí hợp lý?
- Action nào có thể **đo được hiệu quả**, thay vì chỉ nhắc “cẩn thận hơn”?

### 9.2. Không ép tìm một “root cause” duy nhất

Một sự cố có thể do nhiều điều kiện tương tác: deployment, policy retry, connection pool, shared database, alert chậm, lưu lượng khuyến mãi. Sau buổi review, có thể ghi **contributing factors** và các giả thuyết cần kiểm chứng nếu chưa đủ bằng chứng; không tự tuyên bố một commit “gây ra mọi thứ” chỉ vì rollback trùng thời điểm đồ thị xanh.

## 10. Chuẩn bị pre-read và bằng chứng trước buổi review

Việc đặt lịch phải đi kèm **một mốc chuẩn bị**, để người tham gia không dành cả buổi chờ mở dashboard.

### 10.1. Bộ pre-read cơ bản

| Tài liệu | Nội dung | Owner cung cấp |
|---|---|---|
| Incident summary | ID, service, SEV, scope, trạng thái tại closure, rủi ro | IC/Scribe |
| Timeline | Onset, detect, SEV/declare, mitigation applied/effective, recovery, closure | Incident recorder |
| User-impact data | Success/failed/pending/rejected theo logical operation/tenant/region | Service/Product/Data owner |
| Detection/response | Alert history, page, handoff, communication timestamps | SRE/Comms |
| Technical evidence | Traces, logs, deploy/config revisions, saturation, queue và dependency | Technical Lead/Observability |
| Data safety | Reconciliation, unknown transactions, replication, writer ownership | Domain/Data owner |
| Mitigation/risk inventory | Flag/route/worker còn active, điều kiện gỡ, guardrails | On-call/Operations |
| Existing actions | Fix tickets, owner/DoD, rủi ro, mốc review và dependencies | Service/Action DRIs |

**Lưu mốc thời gian tuyệt đối và query version.** Một link dashboard mặc định “Last 15m” thường không còn hữu dụng vào ngày họp. Với log/transaction có dữ liệu nhạy cảm, cung cấp **bản tổng hợp hoặc link restricted**, không gửi raw export tới calendar invite có quá nhiều người.

### 10.2. Khi dữ liệu chưa hoàn chỉnh

Không biến chỗ trống thành kết luận:

- `CONFIRMED`: đã có nguồn đáng tin trực tiếp và phạm vi rõ.
- `ESTIMATED`: suy từ bucket/sampling/hai mốc quan sát; có sai số.
- `UNKNOWN`: chưa đủ dữ liệu hoặc nguồn mâu thuẫn.
- `HYPOTHESIS`: giải thích nhân quả còn cần kiểm chứng.

Một buổi review vẫn có thể tổ chức nếu agenda ghi rõ **“chưa đủ đối soát payment; Data Owner sẽ báo cáo sau”**. Với thông tin chưa có nhưng **có thể làm thay đổi nghĩa vụ pháp lý, tính an toàn hoặc mức SEV**, phải theo quy trình riêng và có người quyết định phạm vi được bàn thảo.

### 10.3. Giữ bằng chứng trước khi hết retention

Đặt lịch sau ba ngày nhưng logs chỉ giữ một ngày là mâu thuẫn quy trình. Khi policy cho phép, owner thu **metadata và snapshot được duyệt** ngay sau sự cố, gồm source, query, time range, labels, sampling, export time và classification. Nếu không được phép lưu raw data, lưu bản tổng hợp/định nghĩa truy vấn hợp lệ, ghi giới hạn tái dựng.

**Không chặn containment để có bản ghi đẹp.** Trong incident đang gây hại, ưu tiên bảo vệ người dùng và dữ liệu; giao scribe/evidence owner thực hiện phần lưu giữ an toàn.

## 11. Quản lý lịch theo múi giờ và mức ưu tiên

### 11.1. Timezone phải là thuộc tính của lịch, không phải giả định

Ví dụ `2026-11-23T09:30:00Z` tương ứng `2026-11-23T16:30:00+07:00` tại Việt Nam. Ghi timestamp có offset trong hồ sơ và dùng calendar với timezone IANA phù hợp (ví dụ `Asia/Ho_Chi_Minh`), thay vì chỉ viết “9:30”.

Nếu có người ở vùng đổi giờ mùa (DST), **không cố định chênh lệch giờ quanh năm**. Dùng timezone của lịch chuyên dụng và kiểm tra người tham gia thật sự nhận đúng thời điểm; một thay đổi DST có thể khiến lịch địa phương trượt một giờ.

### 11.2. Có thể vừa cấp bách vừa không thể họp ngay

Sự cố SEV cao không có nghĩa phải kéo toàn bộ người đã trực qua đêm vào một buổi review ngay khi họ vừa bàn giao. **Hạn policy và sức khỏe/khả năng tập trung của đội** đều quan trọng. Cách xử lý:

1. Giữ bằng chứng và một bản debrief ngắn nếu an toàn.
2. Xác nhận facilitator/owner trước khi chuyển ca.
3. Đặt thời gian full review theo policy với nghỉ ngơi và coverage on-call thích hợp.
4. Nếu phải họp sớm về dữ liệu đang gây hại, **đó có thể vẫn là hoạt động ứng cứu/chuyên môn**, không thay buổi postmortem đầy đủ.

### 11.3. Chia phiên khi participants trải rộng

Nếu Data Owner ở múi giờ khác không dự trực tiếp được, có thể thu nhận xét và bằng chứng async, tổ chức technical deep dive riêng rồi đưa kết quả vào review chính. Điều kiện là **người sở hữu bất biến dữ liệu phải được tham vấn/duyệt** theo policy; một chỗ trống trên calendar không chứng minh họ đã xác nhận tính đúng đắn.

## 12. Một tình huống xuyên suốt: checkout outage xảy ra chiều thứ Sáu

**Bối cảnh giả định:** Thứ Sáu, ngày 20/11/2026, bản triển khai Checkout v2 gây retry amplification khi Inventory chậm. Checkout tại region A timeout, đồng thời report worker tranh database connections. IC rollback và giảm concurrency, luồng đặt hàng chính phục hồi nhưng còn payment operations chờ đối soát và backlog báo cáo.

Các mốc sau là **ví dụ học tập**. Giả sử policy nội bộ của đội này:

- Bất cứ sự cố ảnh hưởng checkout nghiêm trọng hoặc có rủi ro dữ liệu cần **full blameless review**.
- Lịch review phải có DRI, người tham gia cần thiết và thời điểm **được xác nhận trước hoặc tại bàn giao closure**.
- Full review được tổ chức **trong ba ngày làm việc từ mốc closure**, không tính cuối tuần, theo lịch làm việc doanh nghiệp được phê duyệt.
- Phần payment cần đối soát có **domain review riêng** nếu chưa đủ nguồn tại buổi review chính.
- Thời hạn bản nháp/action plan được quy định riêng và ghi trong tracker.

Các quy định trên **không phải tiêu chuẩn chung**; tổ chức thật phải dùng policy của họ.

### 12.1. Timeline sự cố minh họa (UTC)

| Mốc | Thời gian | Bằng chứng |
|---|---|---|
| Impact onset | Khoảng 09:02–09:04 | Edge SLI, trace; mức ước tính |
| Detection | 09:06 | Alert firing |
| Incident declared | 09:09 | IC/SEV record |
| Rollback approved/applied | 09:12–09:13 | Decision và deployment audit |
| Route effective | 09:18–09:19 | RPS theo revision |
| Core recovery verified | 09:24–09:26 | Valid checkout completions, DB guardrails |
| Payment reconciliation snapshot | 10:05 | Ledger/vendor statuses, có phạm vi |
| Closure/handoff decision | 10:20 | IC approval theo các closure gates |

Các mốc 09:24 và 10:20 **không đồng nghĩa nhau**: người dùng phục hồi trước khi quyết định đóng điều phối. Buổi review phải có quyền xem **bằng chứng tại các mốc thật**, không chỉ kết quả dashboard mới nhất.

### 12.2. Vì sao chọn full review?

Không chỉ vì nhãn SEV, mà vì:

1. Checkout là hành trình quan trọng, ảnh hưởng đến giao dịch.
2. Retry và shared database tạo khả năng lỗi lan rộng sang job nền.
3. Payment callbacks đến muộn, cần phân biệt timeout với kết quả cuối.
4. Mitigations như rollback và worker limit còn liên quan rủi ro tái phát.
5. Có bài học về detection, runbook, idempotency và capacity isolation.

### 12.3. Đặt lịch theo chính sách giả định

Theo giả định **ba ngày làm việc từ closure ngày thứ Sáu 20/11/2026** và **không có ngày nghỉ bổ sung**, các ngày làm việc kế tiếp là thứ Hai 23/11, thứ Ba 24/11 và thứ Tư 25/11. Đội chọn buổi review vào **thứ Ba 24/11/2026**, lúc `09:30Z` (tức `16:30+07:00`), trước hạn giả định.

Để lịch đủ điều kiện:

- Facilitator được chỉ định và **acknowledge**.
- Checkout, SRE, Data/Payment, Reporting, Product/Support tham gia theo mức cần thiết.
- Đội on-call có coverage cho dịch vụ trong giờ họp.
- Scribe chuẩn bị timeline, scope và liên kết evidence trước buổi review.
- Payment Owner có thể trình bày kết quả đã xác minh, phần chưa rõ được ghi thành câu hỏi/việc riêng.
- Calendar invite có timezone, agenda, link tài liệu và kênh xử lý trường hợp không tham dự.
- Tracker ghi hạn review theo policy, người xác minh và đường escalation.

**Không** chờ đến thứ Ba mới bắt đầu bảo vệ dữ liệu nếu payment risk đang tiếp tục gây hại; điều đó phải nằm trong ứng cứu hoặc luồng chuyên môn sớm hơn.

### 12.4. Agenda cụ thể cho tình huống

| Chủ đề | Câu hỏi cần giải quyết |
|---|---|
| User impact | Valid checkout completion trên request gốc thế nào? Region/tenant nào bị ảnh hưởng? |
| Retry | Vì sao các tầng cùng retry? Có deadline, jitter, budget và idempotency không? |
| Shared capacity | Report workers làm DB pool bị bão hòa thế nào? Bulkhead/quota nào thiếu? |
| Detection | Alert nào phát hiện sớm, vì sao customer experience có thể xấu trước alert? |
| Mitigation | Rollback và worker limit hiệu quả sau bao lâu? Có tác dụng phụ queue/TTL không? |
| Data | Timeout checkout có thể đã commit payment? Ledger và webhook đối soát gì? |
| Runbook | Có điều kiện dừng, xác minh dữ liệu và hướng dẫn handoff không? |
| Prevention | Fix/observability/drill nào đo được hiệu quả, ai là DRI? |

### 12.5. Kết quả mong đợi sau review

Những action candidates như sau **chỉ trở thành action đã cam kết khi owner chấp nhận và người có quyền duyệt**:

| Item | Outcome | Owner dự kiến | Bằng chứng nghiệm thu |
|---|---|---|---|
| FIX-RETRY | Retry có ngân sách, deadline và không khuếch đại tải | Checkout Technical Owner | Failure injection, attempts/original và canary production |
| DATA-RECON | Payment pending được phân loại đúng, không duplicate | Payment Domain Owner | Ledger/vendor reconciliation |
| CAP-ISOLATE | Report work không làm nghẽn pool phục vụ checkout | DB/Reporting Owners theo deliverables | Load test, DB saturation và user SLI |
| OBS-COMPLETE | Alert theo business completion và retry amplification | Observability Owner | Test firing, route on-call, runbook |
| RUNBOOK-ROLLBACK | Rollback có bước data validation và guardrails | SRE Operations Owner | Peer review và diễn tập |
| DRILL-CHAOS | Xác minh giới hạn retry khi phụ thuộc mất ổn định | Reliability Owner | Exercise report, user/data safety |

Nếu một item chưa có DRI/DoD, review chưa đạt mục tiêu theo dõi action dù buổi họp đã diễn ra đúng lịch.

## 13. Khi severity được nâng hoặc hạ sau closure

### 13.1. Hậu quả muộn nâng mức rủi ro

Giả sử checkout đã phục hồi và review dạng lightweight được lên lịch. Hai ngày sau đối soát phát hiện một nhóm giao dịch **bị thu tiền trùng**. Hành động đúng:

1. **Đánh giá tác hại đang tiếp diễn**; containment/escalation hoặc mở lại incident theo policy, không chỉ sửa lịch họp.
2. Yêu cầu domain owner và IC/người có thẩm quyền đánh giá lại SEV/trigger.
3. **Nâng hình thức review** hoặc thêm cuộc đánh giá Payment/Data chuyên biệt nếu policy yêu cầu.
4. Cập nhật DRI, thành phần, phạm vi evidence và hạn tương ứng; ghi lý do/version.
5. Điều chỉnh truyền thông và nghĩa vụ khách hàng theo quy trình thích hợp.

**Severity ban đầu không khóa việc học tập.** Đừng giữ lịch nhẹ chỉ vì incident ticket đã đóng ở SEV thấp, khi bằng chứng mới cho thấy tác động nặng.

### 13.2. Hạ severity không đồng nghĩa hủy mọi review

Một alert ban đầu bị xếp nghiêm trọng nhưng sau điều tra thấy traffic gần như không ảnh hưởng người dùng. Có thể review mức nhẹ hơn **nếu policy cho phép và không có trigger khác**. Tuy nhiên, nếu phát hiện guardrail backup bị vô hiệu, near miss nguy hiểm hoặc cảnh báo đã không phát hiện lỗi thật, review vẫn có giá trị và có thể bắt buộc.

Thay đổi phải được ghi **ai phê duyệt, vì sao, bằng chứng nào, lịch mới/hình thức mới**. Không hạ SEV nhằm né postmortem hoặc làm đẹp chỉ số.

### 13.3. SEV thay đổi thì hạn tính lại thế nào?

**Không tự động reset deadline từ ngày đổi nhãn** nếu policy không quy định. Cần tham chiếu:

- Mốc anchor ban đầu theo policy.
- Mức mới và trigger liên quan.
- Ngoại lệ đã được phê duyệt hay chưa.
- Rủi ro do trì hoãn việc review.
- Quyền quyết định thời hạn mới và việc thông báo cho các bên.

Nếu chưa có quy định rõ, escalate tới incident program owner; ghi giải pháp được chấp thuận thay vì tự tính một hạn thuận tiện.

## 14. Near miss và sự cố tái diễn: không phụ thuộc hoàn toàn vào SEV

### 14.1. Near miss cần review khi học tập có giá trị

Ví dụ database failover suýt tạo hai writer nhưng fencing chặn kịp; người dùng chưa thấy lỗi. Không có outage **không** có nghĩa không có bài học. Một review có thể tập trung:

- Điều kiện nào khiến split-brain gần xảy ra?
- Fencing và audit có bằng chứng hoạt động đúng?
- Những kịch bản nào chưa được thử?
- Runbook có thể khiến ai đó đảo route không an toàn khi đổi ca?
- Có cần bổ sung kiểm tra/bảo vệ tự động trước failback?

Đặt lịch dựa trên **hậu quả tiềm tàng và tín hiệu phòng ngừa**, không chỉ “0 phút gián đoạn”.

### 14.2. Nhiều SEV thấp lặp lại

Năm lần timeout nhẹ trong một tháng có thể là một vấn đề hệ thống. Có thể tổ chức **trend review** để xem cùng pattern retry, quota hoặc alert. Tuy nhiên:

- Mỗi incident vẫn giữ ID/timeline/impact riêng.
- Review tổng hợp có link tới tất cả incident và các khác biệt.
- Không gộp hậu quả dữ liệu chưa xử lý vào một “trend” trừ khi đã được bảo vệ.
- Một DRI chịu trách nhiệm kết quả review tổng hợp và action owners cụ thể.

### 14.3. Các incident liên quan nhưng không đồng nhất

Nếu sự cố thứ hai xuất hiện trong khi đang chuẩn bị postmortem thứ nhất, không nhất thiết hủy lịch đầu. Xem có cần **mở rộng phạm vi** hoặc tổ chức hai cuộc:

- **Một full review chung:** khi cơ chế, cohort và contributors chồng lấn lớn, có thể so sánh đầy đủ.
- **Hai review liên kết:** khi dữ liệu nhạy cảm, đội chuyên môn hoặc nghĩa vụ khác nhau, vẫn có tổng hợp bài học chung.

Quyết định ghi rõ theo ID và bằng chứng, tránh dùng “chúng giống nhau” khi chưa kiểm chứng.

## 15. Các trường hợp cần review chuyên biệt, không công khai bằng chứng rộng

### 15.1. Thanh toán và dữ liệu

Với transaction state, cần người có chuyên môn và quyền truy cập ledger/vendor. Hạn review có thể chịu ràng buộc từ **đối soát, customer impact và nguy cơ duplicate**, không chỉ nhịp họp kỹ thuật. Có thể có:

1. Incident review chung: detection, mitigations, communications, runbook và quy trình.
2. Data reconciliation review: tình trạng từng tập giao dịch, bất biến và audit trong kênh phân quyền.
3. Action review: idempotency, retry policy, alert và nghiệm thu.

Không dùng một câu “0 duplicate trong logs app” khi vendor callbacks chưa đến đủ. Phải ghi phạm vi bằng chứng và owner của phần unknown.

### 15.2. Security/privacy

Với truy cập trái phép hoặc dữ liệu cá nhân, Security/Privacy/Legal có thể đặt **quy trình điều tra, thời hạn, phạm vi lưu chứng cứ và kênh thông báo riêng**. Postmortem kỹ thuật không thay nghĩa vụ đó. Chỉ mời người **cần biết**, lưu tài liệu nhạy cảm ở kho có phân quyền và cho bản chia sẻ rộng ở mức đã được phê duyệt.

Không suy ra một thời hạn pháp lý phổ quát; người có thẩm quyền chuyên môn phải xác nhận luật, hợp đồng và chính sách áp dụng.

### 15.3. Sự cố với rủi ro vận hành chưa chấm dứt

Nếu queue sắp hết TTL, backup/CDC đang ngừng hoặc DR chưa có vùng dự phòng an toàn, **đặt lịch review không phải kế hoạch xử lý rủi ro**. DRI phải tiếp tục monitoring, containment và escalation theo policy. Postmortem giúp phòng ngừa, không phải lý do trì hoãn công việc đang bảo vệ dữ liệu.

## 16. Dời lịch, vắng mặt và blocker: phải có đường xử lý

Một lịch review có thể cần đổi vì các lý do chính đáng: người ứng trực cần nghỉ, Data Owner đang containment, vendor không có dữ liệu, môi trường thử nghiệm chưa sẵn sàng hoặc ngày nghỉ.

### 16.1. Quy tắc dời lịch có trách nhiệm

| Tình huống | Hành động | Trạng thái cần ghi |
|---|---|---|
| Người cần phê duyệt không thể tham gia | Thu phản hồi async hoặc tìm người thay thế đúng quyền | Required attendee/approval pending |
| Facilitator vắng đột xuất | Chỉ định người thay, handoff agenda và evidence | Owner reassignment acknowledged |
| Data reconciliation chưa đủ | Họp phần có bằng chứng, deep dive sau; đánh dấu unknown | Split review with follow-up date |
| Vendor chưa trả lời | Internal DRI vẫn theo dõi, có case/escalation | Blocked by vendor, owner và mốc kiểm |
| Buổi họp trùng ca trực chính | Bảo đảm service coverage hoặc đổi giờ | New slot + on-call coverage |
| Deadline policy có nguy cơ trễ | Báo trước, xin phê duyệt ngoại lệ đúng quyền | Exception reason, approver, revised due |
| Incident tái phát | Ưu tiên ứng cứu; kiểm phạm vi review mới | Response reactivated; schedule reevaluated |

### 16.2. Không dời lịch vô hạn vì “chưa xác định root cause”

Postmortem là nơi **học từ điều đã biết và điều chưa biết**. Có thể tổ chức buổi đầu để:

- Chốt timeline và impact đã quan sát.
- Liệt kê các giả thuyết và cách kiểm chứng.
- Xem lại detection/mitigation decisions.
- Phân công nghiên cứu/deep dive với owner và hạn.
- Chốt những cải tiến không phụ thuộc root cause cuối cùng, ví dụ alert và runbook.

Chỉ trì hoãn buổi review nếu điều đó **thực sự cần thiết** cho an toàn, người có thẩm quyền hoặc nghĩa vụ; ghi lý do và phương án.

### 16.3. Một blocker không làm biến mất accountable owner

Nếu buổi review phụ thuộc vendor response, vendor **không** trở thành người chịu trách nhiệm tổ chức postmortem. DRI nội bộ phải chủ động theo dõi, cập nhật hạn, đánh giá nội dung có thể review trước và escalations khi nguồn trễ.

## 17. Các thông tin phải có trong calendar invitation

**Mẫu lời mời** có thể viết ngắn nhưng không mơ hồ:

> **Tiêu đề:** Postmortem — INC-EXAMPLE-2407 — Checkout/Inventory — SEV theo policy.
>
> **Thời gian:** 24/11/2026, 09:30–10:45 UTC (16:30–17:45 giờ Việt Nam), dạng online; calendar hiển thị theo múi giờ người nhận.
>
> **Mục tiêu:** Dựng lại user impact và timeline, phân tích retry/shared DB/detection/mitigation, xác định những thay đổi phòng ngừa có DRI và DoD. Đây là review **không đổ lỗi**.
>
> **Đọc trước:** Incident summary [link nội bộ], timeline [link], evidence manifest [link phân quyền], mitigation/risk register [link]. Phần Payment chi tiết chỉ trong kênh phù hợp.
>
> **Required:** Facilitator, IC, Checkout, Inventory, SRE, Data/Payment; Product/Support theo phạm vi. **Optional/async:** nhóm liên quan khác.
>
> **Chuẩn bị:** Ghi sự kiện cần bổ sung, giả thuyết và bằng chứng; xác nhận tham dự hoặc cử người có quyền thay thế trước mốc pre-read.
>
> **Owner:** Postmortem DRI đã nhận việc; **Scribe:** người được phân công; **Escalation:** Incident Program Owner nếu thiếu người bắt buộc hoặc deadline có nguy cơ trễ.

Lời mời thật nên dẫn URL an toàn do công cụ cấp, không đính kèm raw secrets hay danh sách giao dịch. Tên và quyền người tham gia phải lấy từ phân công đã xác nhận, không tự tạo.

## 18. Mẫu runbook YAML: đặt lịch theo severity và trigger

Mẫu sau là **khung metadata/điều phối minh họa**, không phải công cụ gửi lịch tự động và không phải chính sách của một doanh nghiệp. Các mốc và giá trị `PENDING` phải được điền theo policy thật. **Không tự cho rằng mẫu đã đặt lịch chỉ vì đã lưu YAML.**

```yaml
incident:
  id: "INC-EXAMPLE-2407"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Đóng sự cố"
  subject: "Đặt lịch phân tích sau sự cố theo mức nghiêm trọng"
  service: "checkout-platform"
  environment: "production"
  severity:
    initial: "SEV theo policy khi declared"
    current: "SEV được xác nhận tại thời điểm lập lịch"
    policy_revision: "Severity policy ID/version thực tế"
    assigned_by: "Incident Commander hoặc role được ủy quyền"
    reassessment_needed: false
  closure:
    core_recovered_at: "2026-11-20T09:24:00Z..09:26:00Z"
    decision_at: "2026-11-20T10:20:00Z"
    status: "Theo quyết định IC và closure gates"

review_policy:
  policy_reference: "Link post-incident-review policy đã được duyệt"
  trigger:
    severity_required: true
    additional:
      - "Checkout critical user impact"
      - "Payment transactions pending reconciliation"
      - "Retry/capacity coupling và nguy cơ tái phát"
  required_review_type: "FULL_BLAMELESS_REVIEW"
  time_anchor: "CLOSURE_APPROVED_AT"
  time_unit: "BUSINESS_DAYS_PER_POLICY"
  review_due: "Hạn thực tế tính theo policy và lịch nghỉ"
  schedule_confirmation_due: "Mốc phải xác nhận owner/calendar"
  exceptions_authority: "Incident Program Owner hoặc role theo policy"

review:
  id: "PM-INC-EXAMPLE-2407"
  state: "SCHEDULED_ONLY_AFTER_CONFIRMATION"
  accountable_owner:
    role: "Postmortem facilitator/DRI"
    name: "Tên người được phân công thật"
    acknowledged: false
    acknowledgment_evidence: "Link xác nhận của DRI"
  facilitator: "Người đã nhận nhiệm vụ"
  scribe: "Người ghi biên bản được phân công"
  approver: "Vai trò có quyền phê duyệt findings/action plan"
  planned_session:
    local_time: "2026-11-24T16:30:00+07:00"
    utc_time: "2026-11-24T09:30:00Z"
    timezone: "Asia/Ho_Chi_Minh"
    duration_minutes: 75
    venue_or_meeting_link: "Link từ lịch được cấp thật"
    calendar_event_id: "PENDING"
    calendar_invite_sent_at: "PENDING"
    attendee_confirmation: "PENDING"
  attendees:
    required_roles:
      - "Incident Commander"
      - "Checkout/Inventory Technical Owners"
      - "SRE/On-call"
      - "Data/Payment Owner"
    consulted_roles:
      - "Product"
      - "Customer Support/Communications"
    security_privacy: "Theo trigger/quyền; không tự công khai dữ liệu"
  preparation:
    pre_read_due: "Mốc trước buổi review theo policy"
    summary_link: "Link incident summary"
    timeline_link: "Link timeline có timestamp và confidence"
    evidence_manifest_link: "Link với ACL thích hợp"
    impact_query_link: "Link saved query với absolute time range"
    mitigation_risk_link: "Link tracker FIX/MIT/RISK"
    unknowns:
      - "Những payment callbacks có thể đến muộn"
      - "Hiệu quả dưới peak cần thử nghiệm"
  agenda:
    - "Blameless expectations và phạm vi"
    - "User impact, chronology và uncertainty"
    - "Contributing factors và giả thuyết cần kiểm chứng"
    - "Detection/Incident Command/mitigation/communications"
    - "Nguy cơ và hành động ngắn hạn"
    - "Cải tiến với DRI, DoD, hạn và review"

workflow:
  hotwash:
    required: "Theo SEV/trigger policy"
    status: "PENDING_OR_NOT_APPLICABLE"
    owner: "IC/Facilitator"
  full_review:
    status: "SCHEDULED_PENDING_INVITE_EVIDENCE"
    result_due: "Theo review/publish policy"
    facilitator: "Postmortem DRI"
  technical_deep_dive:
    required: "Theo gaps và safety/risk"
    owner: "Technical/Data Owner"
    due: "Theo điều kiện/vấn đề cụ thể"
  action_review:
    scheduled_by: "Postmortem DRI/Action program owner"
    done_definition: "ACTIONS_HAVE_DRI_DUE_ACCEPTANCE_AND_EVIDENCE"
    tracker_link: "Link issue tracker"

scheduling_safety:
  oncall_coverage_verified: false
  timezones_verified: false
  required_attendee_availability_verified: false
  evidence_access_verified: false
  sensitive_sources_restricted: true
  no_active_harm_replaced_by_review: true

delay_or_reschedule:
  reason: "Để trống cho tới khi cần"
  approval: "Chỉ ghi khi có người có thẩm quyền"
  previous_slot: "Giữ lịch sử nếu đổi"
  new_slot: "Mốc được phê duyệt"
  people_notified: "Theo ma trận liên quan"
  trigger_for_escalation: "Review có nguy cơ vượt hạn hoặc không có DRI"

validation:
  calendar_invite_link: "PENDING"
  owner_acknowledgment: "PENDING"
  time_and_timezone: "PENDING"
  agenda_and_pre_read: "PENDING"
  required_attendees: "PENDING"
  review_policy_deadline_check: "PENDING"
  closure_handoff_reference: "Link quyết định IC"
  postmortem_status: "NOT_YET_HELD"
  next_review: "Mốc cập nhật thực"
```

**Ý nghĩa của mẫu:** field `no_active_harm_replaced_by_review` nhắc rằng lịch postmortem **không thay thế containment**; `PENDING` không được tự nâng lên `CONFIRMED` khi chưa có evidence. Một tổ chức có thể dùng nhiều loại workflow khác, nhưng vẫn nên giữ **trigger → policy → owner → lịch → pre-read → buổi review → approval → action tracking**.

## 19. Mã giả tính hạn theo lịch làm việc và kiểm tra hồ sơ

Việc tính hạn tự động **không nên mặc định** có cùng weekend/ngày lễ cho mọi team. Ví dụ Python sau sử dụng một tập ngày nghỉ *được nhập từ policy* và thứ Hai–thứ Sáu làm ngày làm việc **chỉ trong mô hình minh họa**.

```python
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

def add_business_days(anchor_date, count, holiday_dates):
    """Ví dụ: không tính ngày gốc, bỏ cuối tuần và ngày nghỉ được khai báo."""
    if count < 0:
        raise ValueError("count must be non-negative")

    day = anchor_date
    added = 0
    while added < count:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in holiday_dates:
            added += 1
    return day


def review_deadline_date(closure_iso, days, policy_timezone, holidays):
    closed = datetime.fromisoformat(
        closure_iso.replace("Z", "+00:00")
    )
    if closed.tzinfo is None:
        raise ValueError("closure timestamp needs timezone")

    local_date = closed.astimezone(ZoneInfo(policy_timezone)).date()
    return add_business_days(local_date, days, holidays)


# Giả định policy đếm 3 ngày làm việc SAU ngày closure.
# Ngày lễ doanh nghiệp phải đến từ policy thật, không tự bịa là rỗng.
example_holidays = set()
due_date = review_deadline_date(
    "2026-11-20T10:20:00Z",
    3,
    "Asia/Ho_Chi_Minh",
    example_holidays,
)
print(due_date)  # 2026-11-25 nếu không có ngày nghỉ bổ sung
```

**Giới hạn quan trọng:** Đây là minh họa **ngày**, không giải quyết cutoff theo giờ, ngày làm việc rút ngắn, đổi SEV, business-hours SLA, timezone của nhiều người hay lịch nghỉ thực tế. Nếu policy bắt đầu đếm ngay ngày closure, định nghĩa khác sẽ cho hạn khác. **Không dùng kết quả ví dụ làm hạn pháp lý hoặc cam kết tổ chức.**

### Kiểm tra cấu trúc bản ghi lịch — minh họa

```python
def validate_review_schedule(record):
    blockers = []

    if not record.get("incident_id"):
        blockers.append("Missing incident ID")
    if not record.get("policy_reference"):
        blockers.append("Missing severity/review policy reference")
    if not record.get("trigger"):
        blockers.append("Missing review trigger")
    if not record.get("time_anchor"):
        blockers.append("Missing deadline anchor")
    if not record.get("review_type"):
        blockers.append("Missing review format")
    if not record.get("review_dri"):
        blockers.append("Missing accountable DRI")
    if not record.get("dri_acknowledged"):
        blockers.append("DRI has not accepted ownership")
    if not record.get("calendar_event_id"):
        blockers.append("Meeting/event is not confirmed")
    if not record.get("start_at_with_timezone"):
        blockers.append("Missing timezone-aware start time")
    if not record.get("agenda"):
        blockers.append("Agenda/pre-read not prepared")
    if not record.get("required_people_covered"):
        blockers.append("Required expertise or approver unavailable")
    if not record.get("oncall_coverage"):
        blockers.append("No safe on-call coverage during review")
    if not record.get("followup_tracking_link"):
        blockers.append("No post-review action tracking")

    return {
        "ready_for_human_check": not blockers,
        "blockers": blockers,
    }
```

Ngay cả khi `ready_for_human_check=true`, bản ghi có thể sai SEV, calendar không gửi được, người nhận không thật sự chấp nhận hoặc bằng chứng vi phạm quyền truy cập. **Quyết định schedule/closure vẫn cần người có thẩm quyền kiểm tra**, không phải boolean của một đoạn mã.

## 20. Lịch review là một phần của hồ sơ closure

Trước khi chốt incident, một hồ sơ hợp lý nên có:

| Trường | Nội dung cần lưu |
|---|---|
| Incident/SEV ID | ID và severity/trigger tại thời điểm chốt, version policy |
| Required review? | Có/không, lý do và người phê duyệt ngoại lệ |
| Review type | Hotwash, lightweight, full, chuyên môn hoặc trend |
| Anchor/due | Mốc bắt đầu đếm hạn, deadline, timezone, đơn vị lịch |
| Owner & roles | DRI, facilitator, scribe, required/optional và approver |
| Calendar | Ngày giờ với offset, duration, link/event ID, trạng thái xác nhận |
| Pre-read | Evidence manifest, timeline, impact, quyết định và gaps |
| Safety & confidentiality | Access, phân quyền nguồn nhạy cảm, coverage on-call |
| Delay/escalation | Nếu chưa đặt được lịch hoặc deadline bị chặn, ai xử lý |
| Deliverables | Draft, review approval, action items có DRI/DoD và deadline |
| Current state | `SCHEDULED`, `HELD`, `APPROVED` hoặc `PENDING` tại `as_of` |
| Links | Incident record, postmortem, issue tracker, phiên bản agenda |

Lưu **snapshot tại closure** nhưng giữ nơi theo dõi sống cho tình trạng review và actions. Nếu buổi họp dời hoặc owner đổi, update tracker/calendar với timestamp và lý do; không sửa âm thầm lịch sử như thể chưa từng có hạn cũ.

### Hoàn tất việc đặt lịch có nghĩa gì?

**Không** chỉ:

> “PM sẽ họp tuần sau.”

Mà phải có:

> “Postmortem cho INC-EXAMPLE-2407 được yêu cầu bởi severity và trigger giao dịch. DRI đã xác nhận, buổi full review đã có calendar event ngày 24/11/2026 lúc 09:30 UTC, agenda và evidence pre-read có link phân quyền, các vai trò bắt buộc xác nhận hoặc có người thay thế, on-call coverage phù hợp. Hạn review đã được đối chiếu với policy, và issue tracker sẽ tiếp nhận action items.”

Nếu chưa đủ, ghi `PENDING` cùng blocker, owner và mốc escalation thay vì tuyên bố PASS.

## 21. Từ cuộc họp đến hành động cải tiến có thể kiểm chứng

Một review có thể diễn ra đúng hạn nhưng vẫn thất bại nếu kết thúc chỉ bằng:

- “Tăng cường giao tiếp.”
- “Nhắc đội nhớ viết test.”
- “Cẩn thận khi deploy.”
- “Cập nhật tài liệu khi có thời gian.”

**Blameless** không đồng nghĩa **không có trách nhiệm**: cần thay đổi hệ thống, tín hiệu, quyền quyết định và quy trình một cách đo được.

### Action item chất lượng cần gì?

| Trường | Ví dụ |
|---|---|
| **Finding** | Retry lồng nhau giữa Checkout và Inventory tạo tải khuếch đại |
| **Outcome** | Retry budget/deadline hoạt động an toàn khi downstream chậm |
| **DRI đã nhận** | Checkout Technical Owner |
| **Phối hợp** | Inventory, SRE, Data nếu có side effects |
| **DoD** | Failure injection + canary, attempts/original trong ngưỡng, valid completion không suy giảm |
| **Hạn/review** | Theo mức rủi ro và change plan được phê duyệt |
| **Bằng chứng** | Test logs có nguồn, dashboard, deploy digest, reconciliation |
| **Escalation** | Nếu rủi ro tái phát hoặc gỡ workaround không an toàn |

Một báo cáo có 15 action items không tự động tốt hơn báo cáo có 3 action quan trọng và được thực thi hiệu quả. Review cần ưu tiên theo **mức giảm rủi ro, khả năng nghiệm thu và nguồn lực thực**.

### Tách các mốc

```mermaid
flowchart LR
    A["Review được lên lịch"] --> B["Review diễn ra"]
    B --> C["Findings có evidence và uncertainty"]
    C --> D["Actions có DRI, DoD, hạn và chấp thuận"]
    D --> E["Fix/runbook/alert/drill được triển khai"]
    E --> F["Nghiệm thu production và guardrails"]
    F --> G["Đánh giá hiệu quả qua thời gian"]
    G --> H["Cập nhật postmortem và lesson library"]
```

Không ghi `COMPLETE` cho toàn bộ quá trình chỉ vì calendar event đã kết thúc hoặc postmortem document đã được publish. Nếu một action đặc biệt quan trọng chưa xong, tracker phải tiếp tục hiển thị rủi ro và người chịu trách nhiệm.

## 22. Những sai lầm thường gặp khi lên lịch

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| **Chỉ nhìn nhãn SEV, bỏ near miss/dữ liệu** | Bỏ qua rủi ro nghiêm trọng không tạo 5xx | Trigger phụ theo safety, correctness, recurrence và policy |
| **Tự áp “mọi SEV họp trong 24 giờ”** | Lịch không khả thi, không phù hợp nghĩa vụ | Dùng chính sách thật, anchor và loại thời gian rõ |
| **Đóng incident rồi mới nghĩ ai chủ trì** | Không ai thực hiện, ký ức/bằng chứng mất | Có DRI accepted trước hoặc tại closure |
| **Calendar invite gửi = lịch xác nhận** | Required participants vắng hoặc không có quyền đọc | Kiểm availability, acknowledge, backup và pre-read |
| **Họp ngay khi vừa trực thâu đêm** | Kiệt sức, kết luận thiếu cân nhắc | Hotwash phù hợp, full review trong cửa sổ an toàn |
| **Chờ root cause rõ 100% rồi mới họp** | Evidence hết retention, review bị dời vô hạn | Họp theo phần đã biết, ghi unknown và deep dive |
| **Không có timezone** | Người vùng khác tới lệch giờ, deadline sai | ISO 8601 offset và timezone lịch |
| **Đếm ba ngày làm việc thành 72 giờ** | Trễ hoặc tưởng trễ sai | Ghi rõ anchor, clock, holiday và policy |
| **Không bảo đảm on-call coverage** | Buổi review làm dịch vụ không ai trực | Sắp ca hoặc có người thay thế |
| **Mời mọi người xem raw payment logs** | Rò rỉ dữ liệu, vi phạm quyền | Pre-read đã phân loại, link restricted, summary |
| **Facilitator biến buổi review thành tìm lỗi cá nhân** | Mọi người che giấu thông tin, mất bài học | Blameless framing, hỏi về điều kiện/decision context |
| **Dùng báo cáo “root cause” không có evidence** | Fix sai chỗ, rủi ro tái phát | Facts, hypotheses, validation plan |
| **Mọi action gán cho cả team** | Không ai chịu trách nhiệm nghiệm thu | Một DRI cho deliverable, reviewers riêng |
| **Hủy review khi hạ severity** | Mất trigger khác hoặc bài học hệ thống | Xem lại trigger/authority và ghi quyết định |
| **Đổi SEV rồi tự reset hạn** | Né nghĩa vụ review theo policy | Tham chiếu anchor và xin quyết định mới |
| **Dời lịch không có người phê duyệt** | Deadline không ai quản, trách nhiệm trôi | Reason, approver, new due, notification, escalation |
| **Đếm số buổi họp thành chỉ số cải tiến** | Postmortem nhiều nhưng fixes không có nghiệm thu | Đo chất lượng actions, guardrail và hiệu quả |
| **Đưa vấn đề đang gây hại sang postmortem** | Dữ liệu/người dùng tiếp tục bị ảnh hưởng | Containment/incident response trước, learning review sau |

## 23. Bài tập tình huống

**Tình huống A — Nhãn thấp, rủi ro lớn.** Một lỗi failover không gây outage vì fencing kịp chặn writer thứ hai. Incident được gắn SEV thấp theo thời lượng mất phục vụ, nhưng log cho thấy một thao tác sai có thể tạo split-brain.

*Gợi ý:* Xem trigger near miss và hậu quả tiềm tàng. Review chuyên sâu về DR/fencing có thể bắt buộc, không dựa hoàn toàn “0 phút 5xx”. Giữ bằng chứng và người có thẩm quyền.

**Tình huống B — Thứ Sáu và ba ngày làm việc.** Closure diễn ra thứ Sáu 20/11/2026; policy giả định ba ngày làm việc sau ngày closure, không có ngày nghỉ khác. Người tổ chức đặt review thứ Năm 26/11.

*Gợi ý:* Theo mô hình đó, thứ Hai 23, thứ Ba 24 và thứ Tư 25 là ba ngày làm việc. Thứ Năm 26 vượt hạn giả định; cần đưa lịch về trước hoặc xin ngoại lệ đúng quyền. Không coi 72 giờ từ thứ Sáu là ba ngày làm việc.

**Tình huống C — Họp khi payment chưa đối soát.** Checkout phục hồi nhưng có 100 giao dịch chưa rõ trạng thái. IC muốn dời full postmortem một tháng vì vendor chưa gửi callback cuối.

*Gợi ý:* Đánh giá có hại đang diễn ra để containment/escalation trước. Buổi review về detection, retry và mitigation có thể tổ chức theo policy với uncertainty, giao Data Owner deep dive có hạn; không dời vô hạn toàn bộ.

**Tình huống D — Calendar đã gửi, facilitator chưa nhận.** Scribe tạo buổi họp và gửi cho 12 người. Facilitator được ghi tên đang nghỉ phép, không có người thay thế.

*Gợi ý:* Trạng thái mới là tentative/owner pending, chưa Scheduled hợp lệ. Chỉ định DRI/facilitator có khả năng nhận việc, lấy acknowledgment, cập nhật invite và mốc escalation.

**Tình huống E — SEV giảm sau khi phân tích.** Incident ban đầu nghiêm trọng nhưng sau đối soát chỉ ảnh hưởng vài request; đang có lời mời full review. Người quản lý muốn hủy ngay.

*Gợi ý:* Xem trigger còn không: alert fail, near miss, rủi ro dữ liệu, lặp lại hay policy bắt buộc. Nếu đổi format, ghi evidence, người phê duyệt, lịch/hình thức mới; không hủy chỉ để bớt việc.

**Tình huống F — Incident tái phát trước ngày review.** Lịch full review là thứ Ba, nhưng sáng thứ Hai Checkout lại timeout và báo cáo bị dồn.

*Gợi ý:* Ưu tiên ứng cứu và bảo vệ dữ liệu, gắn incident mới/reopened theo policy; quyết định lịch có cần chuyển/cập nhật scope. Không cố họp để giữ KPI trong khi dịch vụ đang gây hại.

**Tình huống G — Lệch múi giờ.** Invite ghi “09:30” mà không chỉ timezone. Người ở Hà Nội đến lúc 09:30 ICT, người ở London hiểu 09:30 local, một người khác thấy 09:30 UTC.

*Gợi ý:* Dùng calendar timezone và timestamp kèm offset, hiển thị giờ địa phương. Trong ví dụ, 09:30 UTC tương ứng 16:30 ICT; xác nhận các required attendees dự đúng giờ.

**Tình huống H — Postmortem thành buổi quy trách nhiệm.** Facilitator hỏi “Ai đã deploy bản lỗi? Vì sao bạn không test đủ?” và chỉ ghi tên người thao tác vào finding.

*Gợi ý:* Chuyển câu hỏi sang điều kiện của hệ thống: quy trình review, tín hiệu canary, quyền rollout, test coverage, thông tin có sẵn khi quyết định. Ghi facts và contributing factors, tránh suy root cause từ thứ tự deploy.

**Tình huống I — Cần review an ninh riêng.** Sau sự cố xác thực, team kỹ thuật muốn mời toàn bộ Engineering xem raw auth logs và danh sách account trong postmortem.

*Gợi ý:* Phân loại thông tin, phối hợp Security/Privacy/Legal; review chung dùng bản tổng hợp an toàn, điều tra nhạy cảm nằm ở kênh có quyền. Không thay nghĩa vụ thông báo bằng một buổi full postmortem.

**Tình huống J — Review đúng hạn nhưng không action.** Buổi review diễn ra, biên bản kết luận “cần nâng chất lượng alert” nhưng không có tên DRI, metric hay nghiệm thu.

*Gợi ý:* Chưa có đầu ra phòng ngừa đủ dùng. Tạo action “alert business completion/retry được thử tới đúng on-call, runbook và noise budget xác nhận”, có DRI, deadline và evidence. Theo dõi sau publish.

**Tình huống K — Bốn incident tương tự trong hai tuần.** Mỗi lần chỉ lỗi nhẹ và được ghi vào issue tracker; chưa có review nào vì từng sự cố thấp hơn threshold.

*Gợi ý:* Trigger recurrence/trend có thể yêu cầu cross-incident review; giữ liên kết từng incident, phân biệt pattern chung và điểm khác, đặt owner cho nguyên nhân hệ thống và guardrails.

**Tình huống L — Người trực cần nghỉ sau ca SEV cao.** Một thành viên vừa ứng cứu xuyên đêm là người hiểu rõ mitigation nhất. Facilitator muốn họ họp ba giờ ngay sáng hôm sau.

*Gợi ý:* Cân nhắc sức khỏe và chất lượng thông tin: ghi quyết định/hotwash ngắn khi an toàn hoặc thu ý kiến async, rồi review đầy đủ trong cửa sổ policy với người đã nghỉ ngơi và on-call coverage thích hợp.

**Tình huống M — Đổi SEV sau closure.** Buổi lightweight review đã đặt. Một tuần sau phát hiện job mất do TTL, có nghĩa vụ khách hàng mới.

*Gợi ý:* Xem tác động đang diễn ra để xử lý, cập nhật mức ảnh hưởng và trigger, cân nhắc nâng sang full/data review, giữ audit lịch cũ; deadline mới phải theo policy/authority, không tự reset tiện lợi.

**Tình huống N — Một người vắng nhưng có thể review async.** Product Owner không thể dự buổi full review, nhưng có thể cung cấp impact và chấp thuận ưu tiên action bằng văn bản trước buổi.

*Gợi ý:* Xem policy có cho async participation/approval không; nếu có, ghi evidence và người nhận trách nhiệm. Nếu họ là approver bắt buộc với quyết định không thể ủy quyền, cần sắp lại mốc hợp lệ hoặc có người thay được phê duyệt.

## 24. Checklist trước khi rời giai đoạn đóng sự cố

**Phân cấp và trigger**

- [ ] SEV được xác nhận theo thang thực tế, có nguồn và người phê duyệt.
- [ ] Đã kiểm tra trigger bổ sung: dữ liệu, bảo mật, near miss, repeat, SLA/hợp đồng và DR.
- [ ] Hình thức review (hotwash/lightweight/full/chuyên môn/trend) được chọn có lý do.
- [ ] Quyết định miễn hoặc thay đổi review, nếu có, được người đúng quyền chấp thuận.

**Hạn và lịch**

- [ ] Policy ID/version, anchor time, đơn vị giờ/ngày làm việc và timezone được ghi.
- [ ] Ngày nghỉ, cuối tuần và DST được tính đúng theo lịch được phê duyệt.
- [ ] Có **due date cho việc tổ chức**, không chỉ due date cho bản tài liệu.
- [ ] Lịch có timestamp có offset, duration, link, agenda và pre-read.
- [ ] Calendar event đã được gửi và kiểm tra; required attendees xác nhận hoặc có phương án thay thế.
- [ ] On-call coverage và khả năng nghỉ ngơi sau ứng cứu được bảo vệ.

**Vai trò và chuẩn bị**

- [ ] Có một accountable postmortem DRI đã nhận việc.
- [ ] Facilitator/scribe được giao, có quyền truy cập và hiểu nguyên tắc blameless.
- [ ] Technical, Data, SRE, Product, Support, Security/Privacy được mời/tham vấn theo tác động.
- [ ] Timeline, user impact, mitigation, decision log, risks và evidence manifest đã có owner chuẩn bị.
- [ ] Metric/query có time range tuyệt đối, sampling/denominator và confidence.
- [ ] Nguồn nhạy cảm có phân quyền; bản public/internal đủ mức chi tiết, không chứa secrets.
- [ ] Các phần UNKNOWN có câu hỏi, người xác minh và mốc bổ sung; không giả làm fact.

**Bàn giao và theo dõi**

- [ ] Link review/calendar và tracker được đưa vào incident closure record.
- [ ] Đã phân biệt postmortem scheduled với postmortem completed và actions verified.
- [ ] Review bị chặn/dời lịch có reason, owner, revised deadline và thẩm quyền.
- [ ] Residual risk đang gây hại vẫn được xử lý qua on-call/Incident Command, không bị “đẩy sang họp”.
- [ ] Dự kiến action items sẽ có một DRI, DoD, deadline và bằng chứng nghiệm thu.
- [ ] Cơ chế cập nhật/đính chính khi SEV, impact hoặc root-cause evidence thay đổi được ghi.
- [ ] Có người tiếp tục theo dõi việc hoàn thành review sau khi IC giải tán.

## Ghi nhớ

**Đặt lịch phân tích sau sự cố theo mức nghiêm trọng là một quyết định vận hành có ràng buộc, không phải việc tìm một giờ trống trong calendar.** SEV giúp định mức ưu tiên, nhưng dữ liệu, an toàn, near miss và sự cố lặp lại có thể tạo nghĩa vụ review độc lập. Mốc hạn phải theo **policy, anchor time, timezone và lịch làm việc**, không tự áp một con số phổ quát.

Trước khi kết thúc Incident Command, hãy bảo đảm **review type → accountable DRI đã nhận việc → lịch được xác nhận → người/nguồn cần thiết → pre-read có bằng chứng → deadline/escalation → đầu ra và action tracker**. Buổi review phải **không đổ lỗi**, giữ rõ các giả thuyết và điểm chưa chắc chắn, rồi chuyển bài học thành bản sửa, alert, runbook và diễn tập có nghiệm thu. **Đóng sự cố không đóng lại nghĩa vụ học tập**: một hệ thống đáng tin hơn được tạo ra khi điều học được thật sự được áp dụng và kiểm chứng.
