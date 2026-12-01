# Xác định người chỉ huy, người xử lý và người cập nhật thông tin

Khi một sự cố production xảy ra, nhiều người thường cùng tham gia: người phát hiện cảnh báo, kỹ sư hiểu hệ thống, đội nền tảng, service owner, bộ phận hỗ trợ khách hàng và quản lý cần nắm tình hình. Nếu mọi người cùng điều tra nhưng không rõ ai điều phối, ai được phép thay đổi hệ thống và ai chịu trách nhiệm cập nhật thông tin, đội ứng phó dễ thực hiện các hành động trùng lặp hoặc mâu thuẫn. Kỹ sư có thể đang rollback trong khi người khác tiếp tục deploy; nhiều người gửi các thông báo khác nhau; hoặc không ai ghi lại quyết định quan trọng.

Một cấu trúc chỉ huy sự cố (incident command structure) giải quyết vấn đề bằng cách xác định rõ vai trò và quyền quyết định ngay khi sự cố được kích hoạt. Tối thiểu cần phân biệt người chỉ huy sự cố (Incident Commander), người điều phối xử lý kỹ thuật/vận hành (Technical Lead hoặc Operations Lead) và người cập nhật thông tin (Communications Lead). Với sự cố kéo dài hoặc phức tạp, có thể bổ sung người ghi chép (Scribe), các nhóm chuyên môn, liaison và người quản lý hoạt động hỗ trợ khách hàng.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, xác định người chỉ huy, người xử lý và người cập nhật thông tin là một phần của khả năng ứng phó sự cố trước khi đưa dịch vụ vào production. Module học đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố; vì vậy vai trò cần được gắn với service ownership, severity, escalation và bằng chứng vận hành. Operational Readiness Review (ORR) cần xác nhận rằng khi một alert nghiêm trọng xảy ra, mọi người biết ai đang chỉ huy, ai điều tra/thực hiện hành động, ai phát thông tin và cách chuyển giao khi ca trực thay đổi.

## 1. Vì sao cần phân vai trong incident

### 1.1. Sự cố tạo ra nhiều luồng công việc đồng thời

Một incident thường có ít nhất bốn luồng công việc:

- **Điều phối:** xác định mức độ, mục tiêu ứng phó, ưu tiên, nguồn lực và quyết định tiếp theo.
- **Điều tra và khắc phục:** thu thập evidence, kiểm chứng giả thuyết, giảm thiểu tác động và phục hồi dịch vụ.
- **Thông tin:** cập nhật cho đội nội bộ, lãnh đạo, hỗ trợ khách hàng, khách hàng bị ảnh hưởng và bên thứ ba theo chính sách.
- **Ghi nhận và hậu kiểm:** duy trì timeline, quyết định, hành động, bằng chứng và follow-up.

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng trách nhiệm vẫn phải được gọi tên. Khi số người tham gia tăng, tách vai trò giúp giảm gián đoạn cho người đang điều tra và tránh việc mọi người cùng đưa ra chỉ đạo.

### 1.2. Phân biệt người chỉ huy và người xử lý kỹ thuật

Incident Commander chịu trách nhiệm điều phối toàn bộ incident: xác định mục tiêu, phân công, quản lý ưu tiên, xử lý xung đột và quyết định escalation. Technical Lead chịu trách nhiệm hướng dẫn điều tra kỹ thuật, đề xuất biện pháp và phối hợp các nhóm thực thi.

Hai vai trò có thể trao đổi chặt chẽ nhưng không nên mặc định là một. Người giỏi nhất về database chưa chắc là người phù hợp để điều phối toàn bộ incident, cập nhật stakeholder và theo dõi nguồn lực. Tách vai trò giúp Technical Lead tập trung vào hệ thống, còn Incident Commander giữ bức tranh tổng thể.

### 1.3. Phân biệt người xử lý và người cập nhật thông tin

Người xử lý kỹ thuật cần tập trung vào telemetry, runbook, thử nghiệm giả thuyết và thay đổi có kiểm soát. Người cập nhật thông tin chuyển trạng thái kỹ thuật thành thông tin phù hợp với người nhận: điều gì đang bị ảnh hưởng, đội đang làm gì, khi nào có bản cập nhật tiếp theo và người dùng cần hành động gì.

Không nên yêu cầu kỹ sư đang thực hiện rollback đồng thời viết thông báo khách hàng. Khi không có Communications Lead riêng, Incident Commander cần chỉ định rõ người thay thế và xác nhận nội dung trước khi phát hành theo policy.

### 1.4. Giảm xung đột và hành động trùng lặp

Mọi người tham gia cần biết:

- Ai đang giữ vai trò Incident Commander.
- Ai có quyền giao việc và thay đổi mức ưu tiên.
- Ai sở hữu từng workstream hoặc thành phần kỹ thuật.
- Ai phê duyệt hành động có rủi ro cao theo runbook/change policy.
- Ai gửi cập nhật và nguồn nào là bản trạng thái chính thức.
- Ai tiếp nhận incident khi chuyển ca hoặc thay chỉ huy.

Một kênh incident chung, một timeline và một người chịu trách nhiệm phát thông tin giúp các nhóm làm việc đồng bộ.

## 2. Các vai trò cốt lõi

### 2.1. Incident Commander (IC) – người chỉ huy sự cố

Incident Commander chịu trách nhiệm về quá trình ứng phó, không nhất thiết là người trực tiếp tìm nguyên nhân kỹ thuật. Nhiệm vụ chính:

- Xác nhận incident được kích hoạt và severity ban đầu.
- Đặt mục tiêu ứng phó theo tác động người dùng và rủi ro.
- Chỉ định Technical Lead, Communications Lead, Scribe và các workstream owner.
- Giữ bức tranh tổng thể về phạm vi, trạng thái, rủi ro và nguồn lực.
- Ưu tiên giảm thiểu tác động, phục hồi dịch vụ và bảo vệ dữ liệu.
- Điều phối quyết định, xử lý bất đồng và yêu cầu approval khi cần.
- Quyết định hoặc đề xuất escalation, mở rộng đội ứng phó và liên hệ lãnh đạo.
- Bảo đảm cập nhật thông tin đúng nhịp và có người ghi nhận timeline.
- Xác nhận điều kiện kết thúc incident và chuyển sang follow-up/post-incident review.

IC cần giao nhiệm vụ có owner và kết quả mong đợi. Ví dụ: “Database lead kiểm tra connection saturation ở region-a, báo lại trong 5 phút với evidence và đề xuất giảm tải.” Cách giao việc này rõ hơn “mọi người xem database giúp”.

IC không nên tự mình phỏng đoán nguyên nhân kỹ thuật hoặc chỉ đạo chi tiết từng lệnh nếu có Technical Lead phù hợp. IC cũng không nên trở thành nút thắt khi mọi câu hỏi nhỏ đều phải chờ mình; có thể ủy quyền workstream và đặt giới hạn quyết định cho từng owner.

### 2.2. Technical Lead / Operations Lead – người điều phối kỹ thuật

Technical Lead chịu trách nhiệm tổ chức công việc kỹ thuật và vận hành để khôi phục dịch vụ. Nhiệm vụ thường gồm:

- Xác nhận triệu chứng và evidence từ metrics, logs, traces, events.
- Phân rã vấn đề thành các workstream theo component hoặc dependency.
- Giao việc cho service/database/network/platform/security specialists.
- Tổng hợp giả thuyết, kết quả kiểm chứng và trạng thái khắc phục.
- Đề xuất rollback, failover, traffic shift, scaling hoặc mitigation khác.
- Đánh giá rủi ro kỹ thuật, blast radius và điều kiện dừng.
- Phối hợp với IC để xin approval cho hành động có rủi ro cao.
- Xác minh phục hồi bằng SLI/SLO và invariant nghiệp vụ.

Technical Lead phải phân biệt evidence đã xác nhận với giả thuyết chưa kiểm chứng. Nếu có nhiều nhóm chuyên môn, mỗi nhóm báo cáo theo format thống nhất: phạm vi đã kiểm tra, evidence, kết luận tạm thời, hành động và blocker.

### 2.3. Communications Lead – người cập nhật thông tin

Communications Lead quản lý việc chuyển thông tin incident tới đúng đối tượng, đúng thời điểm và đúng mức chi tiết. Nhiệm vụ gồm:

- Duy trì trạng thái incident dễ hiểu và nhất quán.
- Soạn cập nhật nội bộ cho nhân viên, quản lý và stakeholder.
- Phối hợp với Customer Support/Customer Success để cập nhật hướng dẫn hỗ trợ.
- Chuẩn bị thông báo khách hàng hoặc status page theo chính sách và phê duyệt.
- Nêu rõ tác động đã biết, phần chưa xác định, biện pháp đang thực hiện và thời điểm cập nhật tiếp theo.
- Tránh công bố nguyên nhân chưa được xác minh hoặc hứa thời gian khôi phục thiếu cơ sở.
- Theo dõi câu hỏi từ stakeholder và chuyển câu hỏi kỹ thuật tới đúng owner.

Communications Lead không tự suy luận tình trạng kỹ thuật. Nội dung cần được xác nhận với IC/Technical Lead và tuân thủ quy trình legal, security, privacy hoặc regulatory khi áp dụng.

### 2.4. Scribe – người ghi chép

Scribe duy trì timeline và decision log để đội ứng phó không phải dựa vào trí nhớ. Có thể ghi:

- Thời điểm alert, incident declaration và thay đổi severity.
- Người tham gia, vai trò và thời điểm chuyển vai.
- Evidence quan trọng cùng link/truy vấn nguồn.
- Giả thuyết đã kiểm tra và kết quả.
- Quyết định, người quyết định, lý do và approval.
- Hành động đã thực hiện, kết quả và rollback/verification.
- Các mốc cập nhật stakeholder và thời gian cập nhật tiếp theo.
- Follow-up, owner và deadline.

Scribe cần ghi ngắn gọn, có timestamp và phân biệt sự kiện với nhận định. Không sao chép secret, credential hoặc payload nhạy cảm vào timeline. Nếu incident nhỏ, IC hoặc Communications Lead có thể giữ decision log, nhưng phải nêu rõ người chịu trách nhiệm.

### 2.5. Subject Matter Experts (SMEs) và workstream owners

SME là người hiểu một thành phần hoặc miền nghiệp vụ cụ thể: database, networking, Kubernetes, identity, payment provider, data pipeline hoặc ứng dụng. Workstream owner chịu trách nhiệm điều tra một phạm vi và báo kết quả cho Technical Lead.

Một SME có thể thực hiện hành động, nhưng cần biết giới hạn quyền và approval. Không để nhiều SME cùng thay đổi một component mà không phối hợp. Với hệ thống có nhiều dependency, Technical Lead nên chia nhóm theo failure domain và yêu cầu báo cáo có cấu trúc.

### 2.6. Liaison và stakeholder representatives

Với incident lớn, có thể chỉ định liaison để làm đầu mối với nhà cung cấp, cloud provider, security team hoặc nhóm nghiệp vụ. Người này thu thập thông tin và chuyển tới IC/Technical Lead, tránh nhiều người liên hệ cùng một bên với thông điệp khác nhau.

Stakeholder representative giúp đánh giá tác động nghiệp vụ, ưu tiên khách hàng hoặc quyết định workaround. Họ không nên chỉ đạo trực tiếp kỹ sư nếu chưa được IC phân quyền.

## 3. Mô hình chỉ huy theo quy mô incident

### 3.1. Incident nhỏ

Với incident phạm vi hẹp, ít người và hành động ít rủi ro, một người có thể kiêm IC và Technical Lead; Communications Lead/Scribe có thể do người khác đảm nhiệm hoặc được gộp nếu thông tin đơn giản. Dù kiêm nhiệm, cần ghi rõ ai đang giữ từng trách nhiệm.

### 3.2. Incident trung bình

Khi cần nhiều chuyên gia hoặc có tác động tới một số nhóm người dùng, nên tách IC khỏi Technical Lead. Communications Lead có thể phụ trách cập nhật nội bộ và phối hợp Support; Scribe duy trì timeline. Technical Lead phân chia workstream và báo cáo tiến độ theo chu kỳ.

### 3.3. Incident lớn hoặc kéo dài

Với incident nghiêm trọng, nhiều region, nhiều dependency hoặc có rủi ro bảo mật/dữ liệu, nên dùng cấu trúc rõ hơn:

```text
Incident Commander
├── Technical / Operations Lead
│   ├── Application workstream
│   ├── Platform / Infrastructure workstream
│   ├── Database / Data workstream
│   └── Network / Dependency workstream
├── Communications Lead
│   ├── Internal stakeholder updates
│   └── Customer Support coordination
├── Scribe / Timeline owner
└── Liaison / Security / Business representatives
```

Sơ đồ chỉ là mẫu. Tổ chức có thể gộp hoặc đổi tên vai trò, nhưng phải giữ được trách nhiệm điều phối, kỹ thuật, truyền thông và ghi nhận.

### 3.4. Mở rộng và thu hẹp cấu trúc

Khi incident mở rộng, IC bổ sung vai trò theo nhu cầu và chỉ định người thay thế. Khi tình hình ổn định, có thể giảm số workstream và chuyển một số việc sang problem management hoặc follow-up. Không giữ một cấu trúc quá cồng kềnh cho incident nhỏ, cũng không để một người ôm mọi việc trong incident lớn.

### 3.5. Role stacking – kiêm nhiệm có kiểm soát

Một người có thể kiêm vai trò khi:

- Quy mô incident nhỏ và ít stakeholder.
- Các trách nhiệm không xung đột về thời gian.
- Người đó đủ năng lực và có thể duy trì decision log.
- Có người dự phòng nếu tải công việc tăng.

Tránh để IC đồng thời là người duy nhất thực hiện thao tác kỹ thuật rủi ro cao và là người duy nhất phát thông báo khách hàng trong incident lớn. Nếu bắt buộc kiêm nhiệm tạm thời, ghi rõ giới hạn và điều kiện tách vai trò.

## 4. Quyền quyết định và ranh giới trách nhiệm

### 4.1. IC điều phối, owner quyết định chuyên môn trong phạm vi

IC có quyền điều phối công việc và ưu tiên trong incident. Technical Lead đề xuất phương án kỹ thuật; service owner hoặc domain owner xác nhận tác động và tính hợp lệ nghiệp vụ; approver thực hiện phê duyệt theo policy đối với hành động cần kiểm soát. Mỗi tổ chức cần định nghĩa ranh giới cụ thể để tránh tranh luận trong lúc sự cố.

Ví dụ, IC có thể yêu cầu đánh giá rollback ngay, nhưng thao tác rollback production vẫn phải tuân theo change/incident policy, quyền truy cập và điều kiện an toàn đã định nghĩa. Nếu runbook cho phép hành động tự động trong một severity cụ thể, quyền đó cần được phê duyệt trước trong quy trình readiness.

### 4.2. Ma trận trách nhiệm mẫu

| Hoạt động | Incident Commander | Technical Lead | Communications Lead | Scribe | SME/Owner |
|---|---|---|---|---|---|
| Kích hoạt và severity | Chịu trách nhiệm | Cung cấp evidence | Được thông báo | Ghi timeline | Cung cấp impact |
| Mục tiêu ứng phó | Quyết định/điều phối | Đề xuất kỹ thuật | Truyền đạt | Ghi nhận | Tư vấn chuyên môn |
| Điều tra kỹ thuật | Theo dõi | Điều phối | Không trực tiếp | Ghi evidence ref | Thực hiện |
| Mitigation | Điều phối/approval theo policy | Đề xuất và giám sát | Chuẩn bị thông tin | Ghi quyết định | Thực thi theo quyền |
| Cập nhật stakeholder | Xác nhận trạng thái | Cung cấp facts | Soạn và phát hành | Ghi thời điểm | Xác minh nội dung chuyên môn |
| Escalation | Quyết định | Đề xuất nhu cầu | Thông báo | Ghi nhận | Nêu blocker |
| Kết thúc incident | Quyết định | Xác minh kỹ thuật | Gửi thông báo cuối | Hoàn thiện timeline | Xác nhận component |
| Post-incident review | Chỉ định owner | Phân tích kỹ thuật | Tổng hợp comms impact | Chuẩn bị timeline | Thực hiện follow-up |

Ma trận cần được điều chỉnh theo policy. Nó không thay thế quy định phê duyệt thay đổi, quyền truy cập production hoặc trách nhiệm pháp lý.

### 4.3. Xử lý bất đồng

Khi có nhiều phương án mitigation, Technical Lead trình bày lợi ích, rủi ro, blast radius, thời gian và cách rollback. IC quyết định thứ tự ưu tiên trong phạm vi thẩm quyền; domain/security owner tham gia khi quyết định ảnh hưởng dữ liệu, an toàn hoặc nghĩa vụ bên ngoài.

Nếu chưa đủ evidence, có thể chọn bước chẩn đoán ít rủi ro hoặc biện pháp giảm thiểu có thể đảo ngược. Ghi nhận bất đồng quan trọng và lý do chọn phương án. Không để tranh luận kéo dài làm mất thời gian nếu có nguy cơ tác động tăng; dùng escalation path đã định nghĩa.

### 4.4. Quyền dừng hành động

Bất kỳ người tham gia nào phát hiện hành động có thể gây mất dữ liệu, mở rộng outage, phá hủy evidence hoặc vi phạm security policy cần báo ngay cho IC/Technical Lead. IC có thể tạm dừng workstream để đánh giá lại. Runbook nên nêu stop condition cho hành động rủi ro cao.

## 5. Kích hoạt incident và chỉ định vai trò

### 5.1. Trigger từ alert hoặc báo cáo

Incident có thể được kích hoạt từ paging alert, người dùng báo lỗi, service desk, security detection, provider notice hoặc phát hiện nội bộ. Alert không phải lúc nào cũng tương ứng với incident; cần quy tắc xác nhận dựa trên tác động, severity và nguy cơ.

### 5.2. Xác định IC đầu tiên

Thông thường, on-call primary hoặc incident lead theo lịch sẽ nhận trách nhiệm điều phối ban đầu. Nếu người đó không phản hồi trong thời gian quy định, escalation chuyển tới secondary hoặc manager/on-call lead. Danh sách này phải được cập nhật và kiểm tra trước production.

### 5.3. Gọi vai trò theo nhu cầu

Khi incident được khai báo:

1. Xác nhận incident ID, severity tạm thời và service bị ảnh hưởng.
2. Chỉ định IC và mở incident channel/bridge.
3. Chỉ định Technical Lead hoặc người chịu trách nhiệm kỹ thuật.
4. Chỉ định Communications Lead và Scribe khi quy mô yêu cầu.
5. Gọi SME/owner theo dependency và failure domain.
6. Xác định stakeholder cần được thông báo.
7. Nêu mục tiêu ngắn hạn và thời điểm cập nhật tiếp theo.

Không cần chờ đủ mọi vai trò mới bắt đầu giảm thiểu tác động. IC có thể kiêm nhiệm tạm thời và bổ sung người khi họ tham gia.

### 5.4. Ghi vai trò tại một nơi chính thức

Incident record hoặc channel header nên thể hiện tên người, vai trò, thời điểm nhận vai và cách liên hệ. Khi thay đổi vai trò, cập nhật ngay để tránh chỉ đạo từ người đã bàn giao.

## 6. Điều phối workstream và cập nhật trạng thái

### 6.1. Giao việc có đầu ra cụ thể

Một task trong incident nên có:

- Owner duy nhất chịu trách nhiệm báo kết quả.
- Phạm vi và câu hỏi cần trả lời.
- Mức ưu tiên và deadline/checkpoint.
- Hành động được phép và giới hạn an toàn.
- Evidence cần cung cấp.
- Người nhận kết quả.

Ví dụ: “Network SME kiểm tra lỗi kết nối từ gateway tới order-api ở region-a trong 10 phút gần nhất; trả về probe, flow log và kết luận có/không có packet loss; không thay đổi route khi chưa trao đổi với Technical Lead.”

### 6.2. Nhịp cập nhật nội bộ

IC có thể đặt nhịp checkpoint theo severity và diễn biến, ví dụ vài phút một lần trong incident nghiêm trọng hoặc theo mốc công việc trong incident nhỏ. Không cần gửi cập nhật khi chưa có thông tin mới, nhưng phải thông báo rõ thời điểm cập nhật kế tiếp.

Technical Lead báo cáo ngắn: trạng thái, evidence mới, giả thuyết đang được kiểm chứng, hành động tiếp theo và blocker. Communications Lead chuyển nội dung này thành thông tin phù hợp stakeholder.

### 6.3. Một nguồn trạng thái chính thức

Incident record là nơi lưu severity, impact, owner, timeline, decisions và action items. Chat/bridge hỗ trợ trao đổi thời gian thực nhưng không nên là nơi duy nhất chứa quyết định quan trọng. Communications Lead và Scribe phải bảo đảm thông tin cần thiết được ghi vào record.

### 6.4. Phân biệt trạng thái kỹ thuật và trạng thái dịch vụ

Một component có thể đã phục hồi nhưng dịch vụ vẫn còn backlog hoặc dữ liệu chưa được đối soát. Cập nhật cần phân biệt:

- Mitigation đã áp dụng.
- Traffic hoặc chức năng đã phục hồi một phần/toàn phần.
- SLI/SLO đã trở lại ngưỡng.
- Queue/backlog và dữ liệu downstream đã được xử lý.
- Còn rủi ro, workaround hoặc follow-up nào.

Không công bố “đã khắc phục hoàn toàn” chỉ vì một pod đã healthy hoặc alert đã resolve.

## 7. Vai trò Communications Lead và mẫu cập nhật

### 7.1. Nguyên tắc truyền thông

Thông tin incident cần:

- Chính xác và dựa trên facts đã được xác nhận.
- Nêu tác động, phạm vi và dịch vụ liên quan.
- Phân biệt điều đã biết, đang điều tra và chưa xác định.
- Tránh suy đoán root cause hoặc đưa ra cam kết phục hồi thiếu cơ sở.
- Nêu workaround/hướng dẫn người dùng nếu đã được phê duyệt.
- Có thời điểm cập nhật tiếp theo hoặc điều kiện cập nhật.
- Dùng ngôn ngữ phù hợp đối tượng nhận, không làm lộ thông tin bảo mật.

### 7.2. Cập nhật nội bộ

Thông báo nội bộ có thể bao gồm incident ID, severity, dịch vụ, impact, trạng thái điều tra, nhóm đang xử lý, quyết định cần hỗ trợ và thời điểm cập nhật tiếp theo. Thông tin chi tiết kỹ thuật chỉ chia sẻ trong nhóm có quyền phù hợp.

### 7.3. Cập nhật khách hàng

Thông báo khách hàng nên tập trung vào chức năng bị ảnh hưởng, nhóm/khu vực liên quan nếu xác định được, thời điểm bắt đầu ước tính, biện pháp tạm thời và thời điểm cập nhật tiếp theo. Không đưa tên host nội bộ, IP quản trị, cấu hình bảo mật, log raw hoặc thông tin cá nhân.

Việc phát hành status page hoặc thông báo khách hàng phải theo policy phê duyệt của tổ chức. Communications Lead soạn và điều phối; IC/Service Owner xác nhận facts; legal/security/privacy hoặc customer communications owner tham gia khi sự cố thuộc phạm vi cần xem xét đặc biệt.

### 7.4. Mẫu cập nhật incident

```text
Incident: <incident-id>
Status: Investigating | Identified | Mitigating | Monitoring | Resolved
Severity: <severity>
Service/feature: <affected-service-or-feature>
Impact: <what-users-observe-and-who-is-affected>
Started: <time-with-timezone-or-estimate>
Current update: <confirmed-facts-and-actions-underway>
Workaround: <approved-user-guidance-or-none>
Next update: <time-or-condition>
Owner/contact: <approved-contact-channel>
```

Mẫu trên là cấu trúc tham khảo. Không điền nguyên nhân nếu chưa xác minh; ghi “đang điều tra” khi evidence chưa đủ.

### 7.5. Truyền thông khi có sự cố bảo mật hoặc dữ liệu

Khi incident có thể liên quan tới truy cập trái phép, secret exposure hoặc dữ liệu cá nhân, Communications Lead phải phối hợp security/privacy/legal owner. Giới hạn chi tiết trong kênh được phép; không chia sẻ indicator, dữ liệu người dùng hoặc biện pháp containment có thể làm tăng rủi ro. Tuân thủ quy trình thông báo và thời hạn áp dụng của tổ chức.

## 8. Ghi chép, decision log và incident timeline

### 8.1. Timeline

Timeline là chuỗi sự kiện có timestamp, ví dụ alert fired, incident declared, IC assigned, deployment paused, mitigation started, SLI recovered và incident resolved. Dùng timezone nhất quán và ghi nguồn cho mốc quan trọng.

### 8.2. Decision log

Mỗi quyết định đáng kể nên có:

- Thời điểm và người quyết định.
- Bối cảnh/evidence tại thời điểm quyết định.
- Các phương án đã cân nhắc.
- Lý do chọn phương án và rủi ro chấp nhận.
- Approval cần thiết và người phê duyệt.
- Điều kiện đánh giá lại hoặc rollback.
- Kết quả quan sát sau hành động.

Ví dụ:

| Time (UTC) | Decision | Owner | Rationale/evidence | Review condition |
|---|---|---|---|---|
| 10:12 | Tạm dừng rollout region-a | IC sau khi trao đổi Technical Lead | 5xx tăng tập trung ở revision mới sau rollout | Đánh giá lại sau khi error rate ổn định |
| 10:18 | Chuyển traffic theo runbook đã duyệt | Service owner/approver | Dependency ở region-a chưa phục hồi | Theo dõi SLI và data consistency |

Các dòng chỉ minh họa cách ghi. Incident thực tế cần ghi đúng người, thời gian và evidence.

### 8.3. Phân biệt fact, hypothesis và decision

Ghi “DB connection acquisition p95 tăng lên 2 giây” là quan sát nếu có nguồn đo. Ghi “connection leak có thể là nguyên nhân” là giả thuyết. Ghi “tạm dừng rollout” là quyết định. Trộn ba loại thông tin khiến người đọc sau incident khó biết điều gì đã được xác nhận.

### 8.4. Bảo vệ dữ liệu trong incident record

Không đưa password, token, private key, cookie, payload cá nhân hoặc dữ liệu thanh toán vào timeline/chat. Dùng evidence reference có quyền truy cập và redaction. Giới hạn người xem incident record theo severity và loại dữ liệu; audit việc export/chia sẻ nếu policy yêu cầu.

## 9. Escalation và liên hệ các nhóm phụ thuộc

### 9.1. Khi nào cần escalation

Escalate khi:

- Severity hoặc tác động vượt quyền/khả năng của nhóm trực.
- Có nguy cơ mất dữ liệu, giao dịch sai hoặc vi phạm invariant.
- Có dấu hiệu security/privacy hoặc cần bảo toàn evidence đặc biệt.
- Cần quyền khẩn cấp hoặc thay đổi vượt runbook.
- Dependency/provider cần hỗ trợ ngoài tổ chức.
- Incident kéo dài, thiếu nguồn lực hoặc không đạt mốc phục hồi.
- Có quyết định nghiệp vụ/khách hàng cần người có thẩm quyền.

### 9.2. Escalation path

Danh sách liên hệ cần có primary/secondary, múi giờ, kênh liên lạc, thời gian phản hồi mục tiêu và điều kiện chuyển cấp. Kiểm tra danh sách trước production và sau thay đổi tổ chức. Không chỉ dựa vào một nhóm chat mà không có người chịu trách nhiệm nhận escalation.

### 9.3. Liaison với nhà cung cấp

Chỉ định một đầu mối làm việc với provider để tránh nhiều người mở case trùng. Chuẩn bị service/account reference, thời điểm, region, error code và evidence đã làm sạch. Không gửi secret, dữ liệu khách hàng hoặc log thô ngoài kênh được phép.

### 9.4. Thay đổi severity

IC xem xét severity khi phạm vi, thời gian, SLO burn hoặc rủi ro thay đổi. Communications Lead cập nhật stakeholder theo severity mới; Scribe ghi thời điểm và lý do. Không hạ severity chỉ vì alert tạm hết firing nếu backlog hoặc data risk vẫn còn.

## 10. Chuyển giao vai trò và duy trì chỉ huy

### 10.1. Khi IC đổi ca hoặc không thể tiếp tục

Người nhận vai trò cần được brief trực tiếp về:

- Severity, impact và trạng thái hiện tại.
- Mục tiêu ứng phó và quyết định đang có hiệu lực.
- Evidence, giả thuyết đã kiểm tra và phần chưa biết.
- Workstream owner và công việc đang chạy.
- Quyền/approval đang chờ và rủi ro của hành động tiếp theo.
- Lịch cập nhật stakeholder và thời điểm checkpoint.

Người nhận xác nhận tiếp quản; sau đó cập nhật incident record và channel header. Không để hai người cùng nghĩ mình đang chỉ huy.

### 10.2. Chuyển giao Technical Lead

Technical Lead mới cần nhận danh sách workstream, trạng thái từng nhóm, hành động đang thực hiện, thay đổi production đã áp dụng và cách xác minh/rollback. Các lệnh đang chạy hoặc deployment đang tiến hành cần có owner rõ.

### 10.3. Chuyển giao Communications Lead

Người nhận cần biết thông báo nào đã phát, facts nào đã được xác nhận, stakeholder nào đang chờ, thời điểm cập nhật tiếp theo và ai phê duyệt nội dung. Không phát lại thông tin cũ như một cập nhật mới nếu không có thay đổi.

### 10.4. Giảm mệt mỏi và quản lý thời gian

Incident kéo dài cần luân phiên người chỉ huy, kỹ sư và người ghi chép. IC theo dõi tải công việc và yêu cầu bổ sung nhân sự trước khi chất lượng quyết định giảm. Handover ngắn, có cấu trúc giúp duy trì liên tục mà không buộc một người trực quá lâu.

## 11. Kết thúc incident và chuyển sang post-incident work

### 11.1. Điều kiện kết thúc

IC chỉ kết thúc incident khi tiêu chí được xác định đã đạt, ví dụ:

- User-facing service đã phục hồi và SLI ổn định trong cửa sổ quan sát phù hợp.
- Mitigation không còn tạo rủi ro mới.
- Queue/backlog và tác vụ trễ đã được xử lý hoặc có kế hoạch owner rõ.
- Dữ liệu quan trọng đã được đối soát hoặc có incident follow-up riêng.
- Stakeholder đã nhận thông báo trạng thái cuối theo policy.
- Các workstream đã bàn giao việc còn lại cho owner.

Không cần đợi mọi action item dài hạn hoàn thành mới đóng incident, nhưng phải chuyển chúng sang problem/post-incident tracking với owner và deadline.

### 11.2. Post-incident review

Sau incident, IC hoặc service owner tổ chức review theo mức độ. Dùng timeline, decision log, metrics, logs, traces và change history để hiểu điều gì xảy ra, yếu tố nào làm tăng tác động và kiểm soát nào cần cải thiện. Tập trung vào hệ thống và quy trình, không đổ lỗi cá nhân.

### 11.3. Action items

Mỗi action item cần mô tả vấn đề, kết quả mong đợi, owner, priority, due date và cách xác minh. Ví dụ: thêm alert cho oldest queue age, cải thiện runbook failover, bổ sung approval backup hoặc diễn tập handoff. Theo dõi đến khi đóng và kiểm tra hiệu quả sau triển khai.

## 12. Ví dụ: incident Order API tăng lỗi ở một region

Giả sử Order API ở region-a có tỷ lệ HTTP 5xx tăng và p95 latency vượt SLO. Region-b vẫn hoạt động. Alert được gửi tới on-call primary.

**Kích hoạt:** on-call primary xác nhận tác động, tạo incident record và nhận vai trò IC. IC chỉ định một kỹ sư ứng dụng làm Technical Lead, một người từ observability/database làm workstream owner và một Communications Lead để cập nhật Support cùng stakeholder nội bộ. Scribe ghi timeline.

**Điều tra:** Technical Lead giao việc kiểm tra deployment revision, database connection pool và gateway health. Các nhóm gửi evidence về một incident channel; IC giữ mục tiêu là phục hồi write path ở region-a và bảo vệ trạng thái đơn hàng. Không ai tự ý rollback hoặc chuyển traffic ngoài phạm vi runbook/approval.

**Quyết định:** sau khi evidence cho thấy lỗi tập trung ở revision mới và service owner xác nhận rollback an toàn, IC điều phối rollback theo quy trình. Scribe ghi người phê duyệt, evidence và thời điểm. Technical Lead theo dõi error rate, latency, queue và downstream events.

**Thông tin:** Communications Lead phát cập nhật nội bộ: Order API write flow ở region-a bị ảnh hưởng, region-b chưa ghi nhận cùng triệu chứng, đội đang thực hiện mitigation và sẽ cập nhật ở mốc tiếp theo. Thông báo khách hàng chỉ được phát qua kênh được phê duyệt sau khi facts và phạm vi được xác nhận.

**Xác minh:** SLI trở lại ngưỡng, nhưng IC yêu cầu kiểm tra queue backlog và trạng thái đơn hàng trước khi kết thúc. Sau khi service owner xác nhận invariant và các công việc còn lại có owner, IC chuyển incident sang monitoring rồi resolved theo tiêu chí.

**Hậu kiểm:** timeline và decision log được dùng trong post-incident review. Action items gồm kiểm thử rollback, cảnh báo sớm cho connection acquisition và cập nhật runbook. Ví dụ cho thấy mỗi vai trò có trách nhiệm riêng nhưng dùng chung một nguồn trạng thái.

## 13. Mẫu cấu trúc incident và phân vai

Có thể dùng mẫu sau để chuẩn hóa incident record hoặc header của incident channel:

```yaml
incident:
  id: <incident-id>
  service: <service-name>
  severity: <severity>
  status: investigating
  impact: <user-and-business-impact>
  declared_at: <timestamp-with-timezone>
  roles:
    incident_commander:
      name: <person>
      assigned_at: <timestamp>
    technical_lead:
      name: <person>
      assigned_at: <timestamp>
    communications_lead:
      name: <person>
      assigned_at: <timestamp>
    scribe:
      name: <person>
      assigned_at: <timestamp>
  workstreams:
    - name: <component-or-domain>
      owner: <person-or-team>
      objective: <question-or-outcome>
      status: active
      next_update: <timestamp>
  communications:
    audience: <internal-or-customer>
    last_update_at: <timestamp>
    next_update_at: <timestamp>
  decisions:
    - id: D1
      owner: <decision-maker>
      evidence: <evidence-reference>
      decision: <decision-summary>
      review_condition: <condition>
```

Đây là mẫu khái niệm; điều chỉnh theo incident management platform. Không ghi dữ liệu cá nhân hoặc secret không cần thiết vào trường tự do.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Role definition | Mô tả IC, Technical Lead, Communications Lead, Scribe và SMEs | Người tham gia tabletop giải thích được trách nhiệm của mình |
| Ownership/coverage | On-call schedule, primary/secondary và escalation contacts | Diễn tập alert ngoài giờ và xác minh người nhận |
| Authority | Quyền quyết định, approval boundary và stop condition | Tabletop tình huống rollback/traffic shift có rủi ro |
| Incident record | Template, channel, timeline và decision log | Tạo incident thử và kiểm tra trường bắt buộc |
| Communications | Mẫu internal/customer update, approver và cadence | Soạn cập nhật từ facts giả lập và review nội dung |
| Workstream model | Cách chia nhóm, owner và checkpoint | Diễn tập nhiều dependency cùng lúc |
| Handoff | Quy trình chuyển IC/Technical/Comms Lead | Mô phỏng chuyển ca giữa incident đang mở |
| Evidence handling | Redaction, access, retention và evidence references | Kiểm tra record không chứa secret/payload nhạy cảm |
| Closure | Tiêu chí resolved, monitoring và post-incident action | Diễn tập xác minh SLI và bàn giao follow-up |
| Training | Đào tạo, tabletop và lịch diễn tập | Người trực mới thực hiện được vai trò không cần tác giả hướng dẫn |

### 14.1. Tiêu chí sẵn sàng

Cấu trúc chỉ huy incident có thể được xem là sẵn sàng khi:

- Vai trò IC, Technical Lead, Communications Lead và Scribe được định nghĩa rõ.
- Có người primary/secondary và escalation path theo lịch trực.
- Người chỉ huy có quyền điều phối và biết ranh giới approval.
- Technical Lead có thể phân công workstream và tổng hợp evidence.
- Communications Lead có kênh, mẫu và quy trình xác nhận thông tin.
- Incident record có timeline, decision log, owner và trạng thái thống nhất.
- Có cách kiêm nhiệm cho incident nhỏ và tách vai trò cho incident lớn.
- Có quy trình handoff khi đổi ca hoặc người chỉ huy không thể tiếp tục.
- Có tiêu chí kết thúc, post-incident review và action tracking.
- Đã diễn tập ít nhất một kịch bản đa nhóm và lưu bằng chứng.

Nếu đội ngũ chỉ biết tên vai trò nhưng không biết ai được quyền quyết định, ai gửi thông tin hoặc ai chịu trách nhiệm ghi nhận, readiness chưa đạt.

## 15. Checklist chuẩn bị trước production

### Vai trò và ownership

- [ ] Có mô tả trách nhiệm cho Incident Commander.
- [ ] Có Technical/Operations Lead và SMEs theo dependency quan trọng.
- [ ] Có Communications Lead và Scribe hoặc người kiêm nhiệm được chỉ định.
- [ ] Có primary/secondary, lịch trực và escalation contacts.
- [ ] Có quy tắc role stacking và điều kiện tách vai trò.

### Quyền quyết định và điều phối

- [ ] Có severity model và trigger kích hoạt incident.
- [ ] Có authority/approval boundary cho rollback, failover và hành động rủi ro.
- [ ] Có stop condition và đường escalation.
- [ ] Workstream có owner, objective, checkpoint và output rõ.
- [ ] Có một incident record làm nguồn trạng thái chính thức.

### Truyền thông và ghi nhận

- [ ] Có mẫu cập nhật nội bộ và khách hàng.
- [ ] Có approver cho status page/customer communication.
- [ ] Có cadence hoặc thời điểm cập nhật tiếp theo.
- [ ] Có timeline, decision log và cách ghi evidence.
- [ ] Có quy tắc redaction và quyền truy cập incident record.

### Handoff và hậu kiểm

- [ ] Có quy trình chuyển giao IC/Technical/Communications Lead.
- [ ] Có tiêu chí monitoring/resolved và xác minh SLI/SLO.
- [ ] Có post-incident review và action item tracking.
- [ ] Đã diễn tập incident có nhiều workstream và stakeholder.
- [ ] Người tham gia biết cách liên hệ owner và provider.

## 16. Những sai lầm thường gặp

**Không chỉ định IC.** Mọi người cùng làm nhưng không ai giữ bức tranh tổng thể. Chỉ định IC ngay khi incident được kích hoạt và ghi rõ trong record.

**IC đồng thời tự điều tra mọi thứ.** Điều phối bị gián đoạn và quyết định chậm. Giao Technical Lead và workstream owner khi có đủ người.

**Kỹ sư tự phát thông báo khách hàng.** Nội dung có thể thiếu facts hoặc vi phạm policy. Dùng Communications Lead và quy trình phê duyệt.

**Không có Scribe hoặc decision log.** Timeline và lý do quyết định bị mất. Chỉ định người ghi hoặc quy định ai kiêm nhiệm.

**Nhiều người ra chỉ đạo trái ngược.** Người thực thi không biết nghe ai. IC là đầu mối điều phối; workstream owner chịu trách nhiệm trong phạm vi được giao.

**Giao việc không có đầu ra.** Nhóm báo “đang kiểm tra” nhưng không tạo được quyết định. Nêu câu hỏi, evidence, deadline và người nhận kết quả.

**Cập nhật chỉ nói “đang xử lý”.** Stakeholder không hiểu tác động hoặc thời điểm tiếp theo. Nêu facts, impact, action và next update.

**Đóng incident khi alert vừa xanh.** Queue, dữ liệu hoặc dependency có thể chưa phục hồi. Kiểm tra SLI, backlog và invariant trước khi kết thúc.

**Không bàn giao vai trò.** Hai người có thể cùng nghĩ mình đang chỉ huy hoặc không ai chịu trách nhiệm. Thực hiện handoff có xác nhận và cập nhật record.

**Chỉ diễn tập kỹ thuật.** Đội có thể khắc phục lỗi nhưng không điều phối hoặc thông tin được. Tabletop phải kiểm tra cả role, authority, communications và scribe.

## 17. Duy trì năng lực chỉ huy và phối hợp sự cố

Vai trò và contact thay đổi khi tổ chức, kiến trúc hoặc lịch trực thay đổi. Service owner cần rà soát primary/secondary, SME, approver, communications owner và người thay thế. Khi thêm region, dependency hoặc kênh khách hàng mới, cập nhật workstream map, escalation path và mẫu thông tin.

Định kỳ diễn tập theo các kịch bản có tác động khác nhau: outage một region, database degradation, queue backlog, data inconsistency và security incident. Tabletop nên đưa ra evidence theo từng mốc để người tham gia phải xác định severity, phân vai, giao việc, cập nhật thông tin và bàn giao. Sau diễn tập, đo thời gian chỉ định IC, thời gian mở bridge, độ trễ cập nhật, chất lượng timeline và số quyết định không có owner.

Sau incident thật, xem lại liệu vai trò có phù hợp quy mô, workstream có rõ, thông tin có nhất quán và handoff có đầy đủ không. Nếu một người phải kiêm quá nhiều vai trò hoặc approval làm chậm mitigation, cập nhật mô hình coverage và policy. Action item cần có owner, deadline và cách xác minh.

Service owner chịu trách nhiệm về ownership và mức độ tác động; Incident Commander điều phối incident; Technical Lead dẫn dắt điều tra/khắc phục; Communications Lead quản lý thông tin; Scribe duy trì timeline/decision log; platform, security, data và business SMEs cung cấp chuyên môn. Người nhận bàn giao cần biết danh sách vai trò hiện tại và nơi xem trạng thái chính thức.

Một incident được điều phối tốt không phụ thuộc vào việc mọi người có mặt cùng lúc hoặc đã từng xử lý đúng sự cố đó. Nó dựa trên vai trò rõ, quyền quyết định được hiểu, công việc có owner, thông tin có người chịu trách nhiệm và evidence được ghi lại. Khi các điều kiện này được định nghĩa và diễn tập trước production, đội ngũ có thể phối hợp nhanh hơn, giảm hành động mâu thuẫn và duy trì niềm tin của stakeholder trong suốt quá trình ứng phó.
