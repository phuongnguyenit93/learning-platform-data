# Tránh trì hoãn kích hoạt ứng phó vì muốn biết ngay nguyên nhân gốc

Một dịch vụ thanh toán bắt đầu tăng timeout. Dashboard chưa chỉ ra nguyên nhân: database có vẻ bình thường, provider chưa công bố outage, còn log ứng dụng chỉ cho thấy một phần request thất bại. Đội trực dành mười phút để tìm câu trả lời chắc chắn trước khi gọi Incident Commander. Trong lúc đó, retry tăng, queue backlog phình ra và số giao dịch ở trạng thái UNKNOWN tiếp tục tăng.

Khi đội tuyên bố incident và mở workstream ứng phó, họ chưa biết root cause. Họ vẫn có thể bảo vệ người dùng: xác nhận phạm vi, giảm retry, giới hạn traffic vào dependency đang suy giảm, bảo toàn dữ liệu, phân công người điều tra và cập nhật stakeholder. Chẩn đoán sẽ tiếp tục khi response đã được tổ chức.

**Kích hoạt ứng phó** là quyết định huy động cơ chế, vai trò và quyền hạn cần thiết để đánh giá, điều phối và giảm tác động của một sự kiện có khả năng là incident. **Xác định nguyên nhân gốc** là một hoạt động điều tra cần evidence và có thể kéo dài. Hai việc liên quan nhưng không cần hoàn thành theo thứ tự: response có thể bắt đầu khi nguyên nhân còn chưa rõ.

Bài **“Tránh trì hoãn kích hoạt ứng phó vì muốn biết ngay nguyên nhân gốc”** thuộc chương **Tiếp nhận và đánh giá**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn nhận diện trigger dựa trên triệu chứng, tác động và rủi ro; kích hoạt với severity tạm thời; tổ chức response và investigation song song; áp dụng hành động sớm có giới hạn; truyền thông trung thực khi chưa biết nguyên nhân; và điều chỉnh mức ứng phó khi có evidence mới.

> **Nguyên tắc:** Cần đủ thông tin để quyết định có nguy cơ đáng kể cần điều phối hay không; không cần đủ thông tin để giải thích chính xác vì sao nó xảy ra. Kích hoạt sớm theo policy, giữ severity tạm thời có thể điều chỉnh, rồi tiếp tục xác minh trong một workstream riêng.

Các severity, ngưỡng, thời gian và vai trò trong ví dụ chỉ nhằm minh họa. Dùng incident policy, SLO, security/data procedures và quyền hạn thực tế của tổ chức. Không có một ngưỡng chung phù hợp với mọi dịch vụ.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt quyết định kích hoạt ứng phó với kết luận về nguyên nhân gốc.
2. Nhận diện các trigger dựa trên triệu chứng, user impact, data/security risk và xu hướng.
3. Chọn severity ban đầu theo tác động và rủi ro, đồng thời ghi rõ mức độ bất định.
4. Kích hoạt Incident Command và phân công response workstreams khi nguyên nhân chưa rõ.
5. Chạy điều tra và giảm thiểu song song mà không làm xung đột quyết định.
6. Phân biệt hành động đánh giá an toàn, containment có thể đảo ngược và thay đổi rủi ro cao.
7. Tránh các anti-pattern như chờ provider xác nhận, chờ log đầy đủ hoặc chờ root cause.
8. Truyền thông rõ điều đã biết, chưa biết, tác động và thời điểm cập nhật tiếp theo.
9. Escalate, de-escalate và đóng incident theo evidence và policy.
10. Ghi lại decision, assumption, risk và điều kiện đánh giá lại.

## 2. Hai quyết định khác nhau: ứng phó và chẩn đoán

### 2.1. Kích hoạt trả lời câu hỏi “có cần tổ chức response ngay không?”

Khi nhận thấy dấu hiệu đáng tin về tác động hoặc rủi ro, người trực cần quyết định:
- Có cần mở incident record?
- Có cần gọi Incident Commander hoặc người điều phối?
- Có cần huy động service owner, platform, data, security hoặc provider liaison?
- Có cần bảo toàn evidence trước khi mất?
- Có hành động an toàn nào cần thực hiện ngay?
- Có cần thông báo cho stakeholder hoặc khách hàng?

Các câu hỏi này dựa trên tác động, xu hướng và mức rủi ro nếu chờ thêm.

### 2.2. Chẩn đoán trả lời câu hỏi “điều gì tạo ra sự kiện?”

Điều tra có thể cần:
- Correlate logs, metrics và traces.
- So sánh deployment/config/runtime state.
- Kiểm tra dependency/provider.
- Đối chiếu ledger, queue và data invariants.
- Thử giả thuyết trong môi trường phù hợp.
- Xác định contributing factors và causal chain.

Điều tra có thể cần nhiều người và nhiều giờ. Không nên để thời gian điều tra trì hoãn việc bảo vệ người dùng khi trigger ứng phó đã đạt.

### 2.3. Response và diagnosis chạy song song

~~~mermaid
flowchart TD
    A["Signal, report hoặc anomaly"] --> B["Đánh giá nhanh impact và risk"]
    B --> C{"Đạt trigger ứng phó?"}
    C -- "Có" --> D["Declare / activate response"]
    C -- "Chưa" --> E["Theo dõi có timebox và owner"]
    D --> F["Incident Command, roles, communications"]
    D --> G["Containment / mitigation assessment"]
    D --> H["Evidence preservation"]
    D --> I["Parallel investigation"]
    I --> J["Hypotheses and verification"]
    G --> K["Verify impact reduction"]
    H --> J
    J --> L["Update severity and response plan"]
    K --> L
    E --> M{"Trigger mới hoặc risk tăng?"}
    M -- "Có" --> D
    M -- "Không" --> N["Routine monitoring / close assessment"]
~~~

Mục tiêu là không để một nhánh chặn nhánh kia. Người điều phối giữ bức tranh chung; technical workstream tìm nguyên nhân; mitigation workstream giảm tác động; evidence workstream bảo toàn thông tin.

## 3. Vì sao chờ root cause làm response chậm?

### 3.1. Nguyên nhân chưa rõ là trạng thái bình thường lúc đầu

Trong những phút đầu:
- Telemetry có thể thiếu, trễ hoặc mâu thuẫn.
- Nhiều dependency có triệu chứng giống nhau.
- Provider chưa cập nhật status.
- Một thay đổi gần thời điểm incident có thể chỉ là tương quan.
- User impact có thể xuất hiện trước alert.
- Dữ liệu có thể ở trạng thái pending/unknown.

Yêu cầu root cause trước khi declare tạo ra một điều kiện không thể bảo đảm trong thời gian ngắn.

### 3.2. Tìm nguyên nhân có thể tiêu tốn thời gian quan trọng

Ví dụ:
- Chạy nhiều truy vấn sâu trong khi queue tiếp tục tăng.
- Chờ team khác xác nhận mới gọi Incident Commander.
- Thử nhiều giả thuyết đồng thời trên production.
- Tranh luận xem provider hay application gây lỗi.
- Đợi đủ logs trước khi bảo toàn các trace sắp hết retention.

Các hoạt động này có thể hữu ích sau khi đã phân công và giới hạn phạm vi. Nếu làm trước activation, chúng dễ kéo dài thời gian tới hành động giảm tác động.

### 3.3. Chậm kích hoạt làm tăng coordination cost

Khi chưa có incident structure:
- Nhiều người cùng đưa ra thay đổi mà không có owner.
- Không ai tổng hợp severity và user impact.
- Thông tin bị phân tán ở nhiều chat.
- Quyết định không có log hoặc không rõ authority.
- Workstream điều tra và mitigation có thể cản trở nhau.
- Stakeholder nhận các thông điệp khác nhau.

Kích hoạt không tự sửa lỗi kỹ thuật, nhưng tạo cơ chế để đội hành động phối hợp.

### 3.4. Activation không đồng nghĩa kết luận có lỗi nghiêm trọng

Declare incident là quyết định vận hành theo ngưỡng rủi ro. Sau khi có evidence, incident có thể được hạ severity, chuyển sang monitoring hoặc đóng nếu không còn điều kiện. Một activation thận trọng có thể là quyết định đúng ngay cả khi giả thuyết ban đầu không được xác nhận.

## 4. Trigger dựa trên symptom, impact và risk

Không chờ root cause. Dùng tín hiệu quan sát được và hậu quả có thể xảy ra.

### 4.1. User/service symptoms

- Tỷ lệ success của hành trình trọng yếu giảm.
- Latency tăng vượt ngưỡng hoặc tăng nhanh.
- Một region, tenant hoặc cohort không thể sử dụng dịch vụ.
- Error/timeout tăng liên tục.
- Queue age/backlog vượt giới hạn vận hành.
- Authentication, checkout, order hoặc data retrieval không hoàn tất.
- Customer/support report xác nhận symptom chưa được telemetry phát hiện.

### 4.2. Data integrity và transaction risk

- Giao dịch ở trạng thái UNKNOWN tăng.
- Duplicate, missing hoặc out-of-order records xuất hiện.
- Ledger và provider state không khớp.
- Replication lag hoặc migration có nguy cơ gây mất dữ liệu.
- Retry/replay có thể tạo side effect lặp.
- Không thể xác nhận một thao tác ghi đã commit hay chưa.

### 4.3. Security/privacy risk

- Credential/token nghi bị lộ hoặc sử dụng bất thường.
- Quyền truy cập trái phép hoặc privilege escalation.
- Security control bị tắt, bypass hoặc hoạt động sai.
- Dữ liệu nhạy cảm có thể bị truy cập hoặc gửi sai nơi.
- Break-glass access không có owner/audit rõ.
- Security team yêu cầu activation theo policy.

Security incident cần đi theo quy trình chuyên biệt và quyền truy cập phù hợp. Không đợi có đủ bằng chứng forensic mới kích hoạt security response khi policy trigger đã đạt.

### 4.4. Capacity và dependency risk

- CPU, memory, connection pool hoặc thread pool tiến gần giới hạn.
- Retry storm, queue growth hoặc saturation có xu hướng khuếch đại.
- Dependency chính suy giảm và fallback không đủ capacity.
- Failover không hoạt động hoặc có nguy cơ split-brain.
- Một control bảo vệ đang bị vô hiệu hóa.
- Tình trạng có thể lan sang service/region khác.

### 4.5. Near miss

Có thể kích hoạt review/response nhẹ hoặc đầy đủ khi:
- Một guardrail vừa ngăn hành động có blast radius lớn.
- Một lần failover suýt gây data loss.
- Một credential bị phát hiện trước khi bị khai thác.
- Một sự kiện có thể gây impact nghiêm trọng nếu tải tăng.
- Nhiều tín hiệu cho thấy control đang suy yếu.

Không cần đợi thiệt hại xảy ra mới điều phối việc bảo vệ hệ thống.

## 5. Đánh giá nhanh khi chưa có root cause

Một initial assessment tốt cần đủ ngắn để hành động, nhưng có cấu trúc để không bỏ qua rủi ro.

### 5.1. Sáu câu hỏi đầu tiên

1. **What is affected?** Service, journey, region, tenant, data hoặc security boundary nào?
2. **How bad is it now?** Số lượng, tỷ lệ, thời gian, xu hướng và mức độ trọng yếu?
3. **Could it get worse?** Retry, saturation, fan-out, data side effect hoặc blast radius?
4. **What is known?** Các fact có nguồn và timestamp?
5. **What is unknown?** Giả thuyết và khoảng trống nào cần xác minh?
6. **What must happen now?** Declare, protect, preserve, communicate hoặc escalate?

### 5.2. Phân biệt fact, hypothesis và unknown

| Loại | Ví dụ | Cách dùng |
|---|---|---|
| **Fact** | Checkout success giảm từ 99,8% xuống 91% trong region A | Gắn source và time window |
| **Hypothesis** | Retry policy khuếch đại provider latency | Giao owner kiểm tra |
| **Unknown** | 74 giao dịch đã được provider commit hay chưa | Giữ trạng thái UNKNOWN, không retry mù |
| **Decision** | Pause promotion ở canary | Ghi authority, scope và lý do |
| **Risk** | Retry tiếp có thể tạo duplicate side effect | Chọn containment phù hợp |

Không ghi hypothesis thành root cause. Một fact có thể đúng nhưng chưa đủ để giải thích quan hệ nhân quả.

### 5.3. Timebox assessment

Dùng timebox ngắn theo severity và policy, ví dụ vài phút để:
- Xác nhận symptom có đáng tin.
- Ước lượng impact và blast radius.
- Chọn provisional severity.
- Quyết định activation và owner.
- Xác định hành động an toàn đầu tiên.

Timebox là cơ chế chống phân tích kéo dài, không phải giới hạn thời gian điều tra sau activation.

## 6. Chọn severity tạm thời

### 6.1. Severity phản ánh impact/risk, không phản ánh độ chắc chắn của root cause

Một incident có thể là SEV cao dù nguyên nhân chưa rõ. Một lỗi đã biết nguyên nhân có thể có severity thấp nếu impact nhỏ và được giới hạn. Dùng định nghĩa severity nội bộ.

### 6.2. Các chiều đánh giá

- Customer impact: user, tenant, journey và region.
- Business impact: giao dịch, doanh thu, vận hành và SLA.
- Data integrity: loss, corruption, duplicate, unknown state.
- Security/privacy: access, exposure, credential và control.
- Duration và trend: đang tăng, ổn định hay giảm.
- Blast radius: dependency, shared platform, multi-region.
- Recoverability: có mitigation an toàn không, thời gian phục hồi dự kiến.
- Uncertainty: thiếu evidence có thể làm rủi ro cao hơn không?

### 6.3. Severity provisional

Ghi:
- Severity ban đầu và thời điểm.
- Facts dùng để chọn mức.
- Unknowns quan trọng.
- Người/role có quyền xác nhận.
- Checkpoint đánh giá lại.
- Điều kiện nâng/hạ severity.

Không hạ severity chỉ vì chưa tìm thấy root cause hoặc dashboard tổng hợp đang xanh nếu data/security residuals còn tồn.

### 6.4. Ví dụ ma trận kích hoạt

| Tình huống | Quyết định ban đầu tham khảo | Lý do |
|---|---|---|
| Một hành trình trọng yếu ngừng trên nhiều region | Declare và gọi IC ngay | User impact lớn, cần coordination |
| Success giảm nhẹ, không có data/security risk, tự hồi phục | Theo dõi có owner/timebox hoặc lightweight response | Chưa đạt trigger lớn theo policy |
| Giao dịch UNKNOWN tăng và retry có thể tạo duplicate | Declare, huy động Data/Payment/IC | Data integrity risk |
| Nghi credential exposure | Kích hoạt Security response theo policy | Rủi ro bảo mật có thể cần containment ngay |
| Một canary guardrail dừng rollout, không có user impact | Đánh giá near miss, giữ evidence và review | Cần xác định control đã hoạt động ra sao |

Ma trận này minh họa tư duy; không thay thế severity matrix chính thức.

## 7. Kích hoạt response khi chưa biết nguyên nhân

### 7.1. Kích hoạt là quyết định có thời điểm

Một activation record tối thiểu cần:
- Incident ID và thời điểm declare.
- Symptom/trigger đã quan sát.
- Scope và impact sơ bộ.
- Severity tạm thời.
- Người/role declare theo policy.
- Incident Commander hoặc người điều phối.
- Workstreams và owner ban đầu.
- Các hành động tức thời đã được cho phép.
- Unknowns và checkpoint đánh giá lại.

Không cần chờ điền đủ mọi trường. Có thể mở record với thông tin tối thiểu rồi bổ sung.

### 7.2. Ai có thể kích hoạt?

Tổ chức cần quy định quyền declare rõ ràng. Thông thường:
- On-call có quyền gọi response theo trigger đã định nghĩa.
- Service owner hoặc technical lead có thể yêu cầu activation.
- Security, data protection hoặc operations có thể kích hoạt quy trình chuyên biệt.
- Incident Commander nhận quyền điều phối sau khi được chỉ định.
- Người trực không cần tự chứng minh root cause trước khi escalate.

Nếu người có quyền phê duyệt không phản hồi, policy nên nêu quyền fallback để bảo vệ người dùng. Không để quy trình chờ một cá nhân duy nhất.

### 7.3. Declare trước, refine sau

Khi trigger đạt:
1. Mở incident record với facts hiện có.
2. Chỉ định IC hoặc người điều phối tạm thời.
3. Thông báo severity provisional và scope.
4. Gọi đúng responder/workstream.
5. Bảo toàn evidence dễ mất.
6. Bắt đầu đánh giá containment an toàn.
7. Đặt checkpoint cập nhật severity và impact.

Sau đó refine severity, scope và causal hypotheses. Không dùng việc refine như điều kiện để bắt đầu response.

### 7.4. Khi chưa chắc có phải incident

Nếu symptom chưa đủ mạnh:
- Giao một owner theo dõi.
- Đặt timebox và ngưỡng escalation cụ thể.
- Theo dõi trend và phân đoạn theo cohort.
- Ghi evidence đã xem.
- Xác định ai sẽ declare nếu trigger đạt.
- Không để trạng thái “đang điều tra” vô thời hạn.

Nếu impact tăng, data/security risk xuất hiện hoặc không còn đủ khả năng quan sát, escalate theo policy ngay.

## 8. Tổ chức Incident Command sớm

Incident Command tạo một điểm điều phối để response không phụ thuộc vào người tìm ra nguyên nhân đầu tiên.

### 8.1. Vai trò tối thiểu

| Vai trò | Trách nhiệm trong giai đoạn đầu |
|---|---|
| **Incident Commander (IC)** | Chọn ưu tiên, giữ situational awareness, điều phối và quyết định escalation |
| **Technical Lead** | Điều phối điều tra kỹ thuật và đề xuất mitigation |
| **Operations/mitigation lead** | Thực hiện containment/mitigation đã được thống nhất |
| **Scribe** | Ghi timeline, decision log, actions, owners và unknowns |
| **Communications lead** | Chuẩn bị cập nhật nội bộ/khách hàng theo policy |
| **Workstream owner** | Chịu trách nhiệm một phạm vi như database, network, payment hoặc security |

Một người có thể kiêm nhiều vai trong incident nhỏ, nhưng IC cần có thời gian giữ bức tranh chung. Khi tải tăng, tách vai trò.

### 8.2. IC không cần biết root cause để chỉ huy

IC cần biết:
- Impact hiện tại và xu hướng.
- Severity và trigger.
- Workstream nào đang hoạt động.
- Hành động nào đang chờ quyết định.
- Risk/side effect của mitigation.
- Evidence nào còn thiếu.
- Mốc cập nhật tiếp theo.

IC không cần tự chẩn đoán mọi subsystem. Technical Lead và workstream owners cung cấp đánh giá có nguồn.

### 8.3. Phân công workstream theo câu hỏi

Ví dụ với payment timeout:
- Workstream A: đo checkout impact theo region và cohort.
- Workstream B: xác định transaction state/UNKNOWN với Data Owner.
- Workstream C: kiểm tra provider latency, retry và connection pool.
- Workstream D: xem deploy/config/flag effective state.
- Workstream E: đánh giá mitigation và capacity.
- Workstream F: communication và customer support.

Mỗi workstream có một owner, câu hỏi rõ, phạm vi, thời hạn cập nhật và kênh báo cáo cho IC.

### 8.4. Tránh nhiều người cùng điều khiển

- Chỉ định một IC rõ ràng.
- Thay đổi IC qua handoff có xác nhận.
- Technical Lead đề xuất hành động; IC điều phối theo quyền hạn policy.
- Ghi ai phê duyệt hành động rủi ro cao.
- Không để chat thread trở thành nơi ra lệnh mâu thuẫn.
- Người thực hiện đọc lại scope và kết quả sau action.

## 9. Chạy response và investigation song song

### 9.1. Hai workstream có mục tiêu khác nhau

**Response/mitigation** tập trung:
- Giảm user impact.
- Ngăn impact lan rộng.
- Bảo vệ data/security.
- Giữ hệ thống trong trạng thái có thể phục hồi.
- Xác nhận hành động có hiệu quả.

**Investigation** tập trung:
- Thu thập evidence.
- Xây và kiểm tra hypotheses.
- Tìm trigger/contributing conditions.
- Xác định scope và causal chain.
- Đề xuất các lựa chọn có căn cứ.

Không dùng investigation để chặn response; cũng không để mitigation tùy tiện phá hủy evidence hoặc làm thay đổi hệ thống mà không ghi nhận.

### 9.2. Giao diện giữa hai workstream

Investigation cần cung cấp:
- Facts và confidence.
- Hypothesis đang kiểm tra.
- Rủi ro nếu tiếp tục trạng thái hiện tại.
- Những hành động có thể làm mất evidence.
- Những lựa chọn mitigation có thể kiểm tra.

Mitigation cần cung cấp:
- Action được đề xuất và scope.
- Expected effect.
- Side effects và reversibility.
- Preconditions/approval.
- Verification signal.
- Stop/rollback condition.

IC phối hợp khi một hành động ảnh hưởng nhiều workstream.

### 9.3. Không chạy nhiều giả thuyết trên production cùng lúc

Nếu mỗi nhóm thay đổi một biến độc lập, rất khó biết action nào tạo ra kết quả. Dùng change ledger, một người điều phối action, scope nhỏ và verification sau từng bước. Thử nghiệm có nguy cơ cao cần approval và guardrails.

### 9.4. Giữ nhịp cập nhật

Đặt checkpoint theo severity và tốc độ thay đổi, ví dụ:
- Impact và trend.
- Current hypothesis.
- Mitigation status.
- Decisions needed.
- Next update time.

Không đợi đến khi có root cause mới cập nhật tình hình.

## 10. Chọn hành động sớm theo mức rủi ro

Không phải hành động nào cũng cần chờ diagnosis. Nhưng không phải action nào cũng an toàn khi chưa rõ nguyên nhân.

### 10.1. Ba nhóm hành động

| Nhóm | Ví dụ | Cách tiếp cận |
|---|---|---|
| **Observe/preserve** | Mở incident, snapshot metric, giữ logs, tăng quan sát | Có thể làm sớm nếu không gây thêm tải hoặc lộ dữ liệu |
| **Bounded/reversible mitigation** | Pause rollout, giảm retry, giới hạn canary, chuyển traffic có kiểm soát | Đánh giá blast radius, owner, rollback path và verification |
| **High-risk/irreversible change** | Data repair, destructive operation, schema migration, failover có nguy cơ split-brain | Cần evidence, authority, precondition và independent review phù hợp |

### 10.2. Đánh giá action trước khi thực hiện

Hỏi:
1. Action nhằm giảm impact nào?
2. Scope chính xác là gì?
3. Có thể đảo ngược không?
4. Có thể làm mất dữ liệu hoặc evidence không?
5. Có thể tạo duplicate side effect hoặc split-brain không?
6. Có owner và authority không?
7. Có signal xác nhận thành công/thất bại?
8. Nếu xấu đi, điều kiện dừng/rollback là gì?

### 10.3. Ưu tiên action có blast radius nhỏ

- Pause promotion ở canary trước khi rollback toàn fleet.
- Giảm retry ở một cohort có thể kiểm chứng.
- Shift traffic theo region nếu capacity và data consistency đã được đánh giá.
- Disable feature flag theo scope đã xác nhận.
- Giới hạn worker concurrency thay vì tắt toàn bộ pipeline.
- Tạm ngừng replay khi transaction state chưa rõ.

Action phải phù hợp kiến trúc và runbook của service. Ví dụ không phải khuyến nghị thực hiện trực tiếp trên production.

### 10.4. Bảo toàn evidence trước và sau action

Ghi:
- State trước action.
- Thời điểm và người thực hiện.
- Change/config/command reference.
- Scope thực tế.
- State sau action.
- Signal xác minh.
- Side effects và residuals.

Điều này vừa hỗ trợ response vừa giữ khả năng điều tra.

## 11. Containment khi nguyên nhân còn chưa rõ

### 11.1. Containment nhắm vào đường gây tác động

Có thể giới hạn:
- Traffic hoặc cohort.
- Một release, feature hoặc config.
- Retry/replay/concurrency.
- Một worker, consumer hoặc scheduled job.
- Một dependency route.
- Một credential/session/permission.
- Một data write path.

Chọn điểm kiểm soát dựa trên symptom và risk. Không tắt một subsystem rộng nếu chưa hiểu hậu quả.

### 11.2. Khi nào nên pause?

Pause có thể phù hợp khi:
- Promotion tiếp tục làm tăng exposure.
- Retry đang khuếch đại dependency failure.
- Job/replay có thể tạo side effect không thể đảo ngược.
- Data state chưa rõ và thao tác tiếp có thể làm khó reconciliation.
- Security exposure đang tiếp diễn.

Ghi rõ pause scope, owner, expiry/review time và điều kiện resume.

### 11.3. Khi nào không nên rollback ngay?

Rollback không tự động là lựa chọn an toàn nếu:
- Schema/data đã thay đổi theo hướng không tương thích.
- Migration đã ghi dữ liệu mà version cũ không đọc được.
- Transaction đã phát sinh side effect bên ngoài.
- Config cũ có thể tạo retry storm hoặc mất capacity.
- Runtime state không đồng nhất.
- Rollback sẽ xóa evidence hoặc làm mất khả năng quan sát.

Trong các trường hợp đó, đánh giá fix-forward, feature disable, traffic isolation hoặc recovery procedure cùng owner.

### 11.4. Dừng hành động khi verification không đạt

Nếu sau action:
- Impact không giảm theo dự kiến.
- Một metric khác xấu đi.
- Data invariant bị vi phạm.
- Scope thực tế rộng hơn.
- Runtime state không đồng nhất.
- Không thể xác nhận kết quả.

Hãy pause bước tiếp theo, báo IC và chọn phương án an toàn theo policy. Không tiếp tục xếp chồng thay đổi chỉ vì đã bắt đầu.
## 12. Điều tra có kỷ luật khi response đang chạy

### 12.1. Dùng hypothesis register

Mỗi giả thuyết nên có:
- Mô tả cụ thể và cơ chế dự kiến.
- Evidence ủng hộ.
- Evidence phản bác hoặc chưa phù hợp.
- Phạm vi/time window.
- Confidence hiện tại.
- Phép kiểm tra tiếp theo.
- Owner và checkpoint.
- Hành động response nào phụ thuộc kết quả.

### 12.2. Phân biệt hypothesis với root cause

Ví dụ:
- Fact: provider latency p99 tăng từ 300 ms lên 2,4 s.
- Hypothesis: connection pool bị giữ lâu do timeout mới.
- Evidence cần: pool saturation, trace duration và config effective state.
- Chưa kết luận: timeout change gây ra toàn bộ incident.

Chỉ nâng hypothesis thành kết luận khi evidence hỗ trợ quan hệ và scope. Incident có thể có nhiều contributing factors.

### 12.3. Ưu tiên phép kiểm tra an toàn và phân biệt được giả thuyết

Chọn kiểm tra:
- Không làm tăng tải production đáng kể.
- Không thay đổi state nếu chỉ cần observe.
- Có khả năng phân biệt hai giả thuyết cạnh tranh.
- Có owner và thời hạn.
- Có cách bảo toàn kết quả.

Không chạy thử destructive command chỉ để xem điều gì xảy ra.

### 12.4. Dùng giả thuyết để hướng dẫn, không để khóa response

Nếu hypothesis A có vẻ mạnh, vẫn giữ awareness về failure modes khác có cùng symptom. Mitigation cần dựa trên risk và observed impact, không chỉ dựa trên giả thuyết chưa xác minh.

## 13. Escalation và huy động đúng chuyên môn

### 13.1. Escalate theo risk và knowledge gap

Gọi thêm chuyên môn khi:
- Impact lan sang service/region/tenant khác.
- Data integrity hoặc transaction outcome chưa rõ.
- Security/privacy trigger xuất hiện.
- Mitigation có side effect hoặc không có đường quay lại.
- Dependency/provider cần xác nhận hoặc phối hợp.
- Capacity/failover có thể tạo secondary incident.
- Đội hiện tại không có quyền hoặc năng lực xử lý.

### 13.2. Escalation không phải chờ nguyên nhân xác nhận

Ví dụ:
- Gọi Database Owner khi replication lag tăng và data risk hiện hữu.
- Gọi Security khi credential exposure có khả năng xảy ra theo policy.
- Gọi Payment Operations khi ledger/provider state không khớp.
- Gọi Network/Cloud Owner khi nhiều service cùng mất kết nối.
- Gọi vendor liaison khi dependency ngoài tổ chức ảnh hưởng user journey.

Có thể nêu rõ chưa xác định nguyên nhân; cần chuyên môn để đánh giá rủi ro cụ thể. Không cần khẳng định team đó gây lỗi.

### 13.3. Khi không ai phản hồi

- Dùng escalation path/fallback đã định nghĩa.
- Ghi thời điểm gọi và kênh liên hệ.
- Giữ owner hiện tại cho tới khi có handoff.
- Không để action quan trọng ở trạng thái không có người nhận.
- Nếu authority không rõ, dùng emergency policy đã được tổ chức phê duyệt.

## 14. Truyền thông khi chưa biết root cause

### 14.1. Cấu trúc thông điệp

Một update ngắn có thể gồm:
1. Điều gì đang bị ảnh hưởng?
2. Phạm vi và thời điểm được xác nhận?
3. Điều gì đã làm để giảm tác động?
4. Điều gì vẫn chưa biết?
5. Việc tiếp theo và owner/workstream?
6. Khi nào có update tiếp theo?

### 14.2. Mẫu update nội bộ

~~~text
INCIDENT UPDATE
Status: Investigating / Mitigating
Impact: Checkout success is reduced in region A; transaction outcomes
        for a subset remain unknown.
Known: The symptom began within the 09:00–09:05 UTC window.
Unknown: The initiating cause and final provider state are not confirmed.
Actions: Incident Command is active; retry amplification is being assessed;
         Data Owner is reconciling unknown transactions.
Risk: Replaying unknown transactions could create duplicate side effects.
Next: Validate current impact and provider state.
Next update: 09:30 UTC.
~~~

### 14.3. Mẫu customer-facing update

~~~text
We are investigating an issue affecting payment confirmation for some
customers in [affected scope]. Some transaction outcomes may take longer
to confirm. We are working to limit further impact and reconcile affected
transactions. We will provide another update by [time].
~~~

Không suy đoán nguyên nhân, không hứa thời điểm phục hồi nếu chưa có căn cứ và không đưa chi tiết bảo mật/PII vào kênh không phù hợp.

### 14.4. Nói rõ điều chưa biết

Ngôn ngữ phù hợp:
- Nguyên nhân đang được điều tra.
- Chúng tôi đã xác nhận symptom và phạm vi hiện tại.
- Giả thuyết về dependency đang được kiểm tra.
- Chưa thể xác nhận trạng thái cuối của các giao dịch này.

Tránh:
- Provider chắc chắn gây lỗi khi chưa có evidence.
- Dữ liệu an toàn khi reconciliation chưa hoàn tất.
- Đã khắc phục hoàn toàn khi chỉ metric availability phục hồi.

### 14.5. Giữ nhịp cập nhật

Chọn chu kỳ update theo severity, audience và tốc độ thay đổi. Nếu chưa có thông tin mới, vẫn gửi update đúng hẹn và nói rõ bước tiếp theo. Không im lặng chỉ vì root cause chưa xuất hiện.

## 15. Reassess severity và response posture

### 15.1. Checkpoint định kỳ

Ở mỗi checkpoint, IC hỏi:
- Impact tăng, giảm hay chuyển sang cohort khác?
- Có data/security risk mới?
- Mitigation đã effective và verified chưa?
- Có secondary effect hoặc capacity risk?
- Severity hiện tại còn phù hợp?
- Có cần thêm workstream/authority?
- Residual work nào vẫn mở?

### 15.2. Điều kiện nâng severity

- User/business impact vượt ngưỡng.
- Tác động lan rộng hoặc tăng tốc.
- Data integrity, security hoặc privacy risk được xác nhận/tăng.
- Mitigation thất bại hoặc không thể khống chế.
- Recovery path bị suy giảm.
- Không thể quan sát đủ để đánh giá safety.

### 15.3. Điều kiện hạ severity

- Impact đã giảm dưới ngưỡng trong khoảng xác minh theo policy.
- Mitigation effective và không có trend tái xấu.
- Data/security risk đã được giới hạn hoặc chuyển sang owner chuyên biệt.
- Residual work có owner và không còn cần response posture hiện tại.
- IC và authority phù hợp đồng ý de-escalation.

Không hạ severity chỉ vì traffic giảm tự nhiên trong một cửa sổ ngắn hoặc root cause đã được đoán ra.

### 15.4. Stand down có kiểm soát

Trước khi kết thúc active response:
- Xác nhận service state theo user journey.
- Xác nhận data/transaction residuals và owner.
- Xác nhận temporary flags, access, routing và alert silence.
- Handoff unresolved investigation/action items.
- Ghi timeline, decision log và communication status.
- Nêu điều kiện re-open/escalate nếu symptom tái diễn.

## 16. Đóng incident mà không cần mọi câu hỏi đã có lời giải

Incident có thể chuyển từ active response sang follow-up khi:
- Impact đã được khống chế và trạng thái ổn định theo policy.
- Các rủi ro khẩn cấp đã có containment/owner.
- Service recovery được xác nhận theo scope.
- Residual data/security/customer work có owner và checkpoint.
- Investigation còn lại được chuyển thành work item có người phụ trách.
- Stakeholder đã được cập nhật về unknowns và next steps.

Root cause analysis có thể tiếp tục trong post-incident review. Đóng active incident không đồng nghĩa đóng investigation hoặc xác nhận mọi hậu quả đã hết.
## 17. Các anti-pattern cần tránh

| Anti-pattern | Hậu quả | Thay thế |
|---|---|---|
| Chờ root cause rồi mới declare | Tăng impact và coordination delay | Kích hoạt theo symptom/impact/risk |
| Chờ vendor xác nhận outage | Phụ thuộc bên ngoài và mất thời gian | Đánh giá user impact độc lập, phối hợp vendor song song |
| Chờ dashboard đủ xanh/đỏ | Dashboard có thể thiếu cohort/data | Kết hợp SLI, support, transaction và audit |
| Chờ đúng người quản lý online | Không có authority kịp thời | Dùng on-call/fallback authority theo policy |
| Nhiều người điều tra không có owner | Trùng lặp, thay đổi xung đột | Workstream owner và checkpoint |
| Rollback ngay khi chưa hiểu data compatibility | Tạo lỗi thứ cấp hoặc mất dữ liệu | Đánh giá reversibility và side effects |
| Coi activation là thừa nhận root cause | Ngại declare và chậm response | Tách quyết định vận hành khỏi causal conclusion |
| Im lặng vì chưa có update mới | Stakeholder mất situational awareness | Cập nhật đúng nhịp, nêu rõ unknown |
| Hạ severity khi symptom tạm giảm | Tái phát trước khi có xác nhận | Dùng sustained verification window |

## 18. Đo lường độ trễ kích hoạt

Các chỉ số giúp phát hiện tổ chức đang chờ chẩn đoán quá lâu.

| Chỉ số | Định nghĩa tham khảo | Câu hỏi cần xem xét |
|---|---|---|
| Time to declare | Impact/trigger start đến incident declaration | Có chờ root cause hoặc phê duyệt không? |
| Time to IC assignment | Declare đến khi IC được chỉ định | Có thiếu roster/fallback không? |
| Time to first protective action | Trigger đến action đầu tiên giúp giảm risk/impact | Action có an toàn và đúng scope không? |
| Time to first impact update | Trigger đến thông báo đầu tiên phù hợp | Có thiếu audience/template không? |
| Time to evidence preservation | Trigger đến khi evidence dễ mất được bảo toàn | Retention/ownership có rõ? |
| Reclassification frequency | Số lần severity thay đổi | Có cần cải thiện initial assessment không? |

Không tối ưu chỉ số bằng cách declare mọi anomaly. Đo cả false positives, unnecessary escalations, user impact, quality of decisions và safety. Mục tiêu là activation kịp thời, phù hợp với risk và có thể hiệu chỉnh.

## 19. Ví dụ end-to-end: payment timeout chưa rõ nguyên nhân

### 19.1. 09:04 — Tín hiệu đầu tiên

Checkout success giảm ở region A, provider latency tăng và retry count bắt đầu tăng. Không có root cause đã xác nhận.

Response đúng:
- On-call kiểm tra nhanh impact và scope.
- Nếu trigger policy đạt, declare incident và chọn severity provisional.
- Gọi IC, Data/Payment Owner và technical responders.
- Bảo toàn metrics, traces và runtime/config state.

Không chờ provider status page hoặc kết luận retry policy là root cause.

### 19.2. 09:10 — Tổ chức workstream

- IC điều phối, Scribe giữ timeline/decision log.
- Technical Lead phân công provider, application và config investigation.
- Data Owner xác định số giao dịch UNKNOWN và cấm replay mù.
- Mitigation lead đánh giá giảm retry và giới hạn traffic.
- Communications lead chuẩn bị update nội bộ.

### 19.3. 09:18 — Mitigation có giới hạn

Đội giảm retry ở cohort canary theo policy, kiểm tra transaction side effects và theo dõi queue age. Action được ghi với scope, owner, expected effect và stop condition.

### 19.4. 09:26 — Giả thuyết được cập nhật

Trace và runtime config cho thấy timeout mới cùng provider latency góp phần giữ connection lâu hơn. Provider chưa xác nhận outage. Đội tiếp tục điều tra nhưng không cần đợi kết luận cuối để duy trì containment.

### 19.5. 09:40 — Reassess

Checkout success phục hồi, retry giảm và queue ổn định. Data Owner vẫn đang reconciliation các transaction UNKNOWN. IC có thể hạ severity theo policy nhưng giữ residual work và communication.

### 19.6. Sau active response

Postmortem tiếp tục xác định trigger, contributing conditions, detection gap và action items. Incident chỉ đóng active response khi điều kiện policy được đáp ứng; RCA không bị bỏ qua.



## 20. Decision tree: khi nào declare mà chưa biết root cause?

~~~mermaid
flowchart TD
    A[Signal or report] --> B[Check symptom, scope, trend and risk]
    B --> C{Mandatory policy trigger?}
    C -- Yes --> D[Activate relevant response]
    C -- No --> E{Significant user, data, security or business risk?}
    E -- Yes --> D
    E -- No --> F[Assign monitor owner and short reassessment timebox]
    F --> G{Impact or uncertainty increases?}
    G -- Yes --> D
    G -- No --> H[Continue routine monitoring]
    D --> I[Provisional severity and Incident Command]
    I --> J[Parallel mitigation, investigation and evidence]
    J --> K[Reassess impact and response posture]
    K --> L{Stable and residuals owned?}
    L -- No --> J
    L -- Yes --> M[Stand down active response; continue follow-up]
~~~

### 20.1. Quy tắc quyết định

- Mandatory trigger theo policy có quyền override sự không chắc chắn về root cause.
- Impact/risk có thể đủ để declare dù chưa biết cơ chế.
- Nếu chưa declare, phải có owner, timebox và ngưỡng escalation.
- Activation có thể được điều chỉnh khi evidence mới xuất hiện.
- Active response chỉ stand down khi impact và residual risk được xử lý theo policy.

## 21. Mẫu initial activation record

~~~yaml
incident_activation:
  incident_id: INC-EXAMPLE-2026
  declared_at: 2026-12-01T09:08:00Z
  declared_by: primary_on_call
  service: checkout
  scope:
    region: region-a
    journey: payment-confirmation
    cohort: canary-and-early-production
  observed_symptoms:
    - checkout_success_decreased
    - provider_latency_increased
    - retry_count_trending_up
  impact_estimate:
    eligible_transactions: 12000
    unknown_outcomes: 74
    confidence: medium
  severity:
    provisional: SEV2
    rationale: business-impact-and-transaction-uncertainty
    reassess_at: 2026-12-01T09:20:00Z
  root_cause:
    status: unknown
    hypotheses:
      - provider_latency
      - retry_amplification
  command:
    incident_commander: on_call_lead
    technical_lead: checkout_owner
    scribe: incident_scribe
  workstreams:
    - owner: payment_data_owner
      question: reconcile-unknown-transactions
    - owner: platform_owner
      question: verify-effective-config
  immediate_actions:
    - action: preserve-telemetry
      owner: sre_on_call
    - action: assess-retry-containment
      owner: technical_lead
~~~

Đây là ví dụ schema học tập. Severity, field và quyền declare cần được điều chỉnh theo incident tooling và policy của tổ chức. Không đưa PII, credential hoặc payload khách hàng vào record phổ thông.

## 22. Mẫu hypothesis và mitigation decision log

~~~yaml
hypothesis_register:
  - id: H-01
    statement: retry-policy-may-amplify-provider-latency
    evidence_for:
      - retry-count-increased
      - provider-p99-latency-increased
    evidence_against:
      - pending-runtime-config-check
    confidence: medium
    next_test: compare-effective-config-and-request-traces
    owner: technical_lead
    checkpoint: 2026-12-01T09:25:00Z
    response_dependency: informs-retry-containment

mitigation_decision:
  id: D-04
  action: reduce-retry-for-canary-cohort
  requested_by: technical_lead
  approved_by: incident_commander
  scope: checkout/region-a/canary
  rationale: reduce-amplification-risk
  reversibility: reversible
  preconditions:
    - transaction-state-reviewed
    - owner-and-rollback-path-confirmed
  expected_effect: retry-rate-decreases
  verification:
    - retry-rate
    - queue-age
    - checkout-success
  stop_conditions:
    - business-success-worsens
    - data-invariant-violated
  applied_at: 2026-12-01T09:18:00Z
  verified_at: 2026-12-01T09:22:00Z
~~~

Decision log nên phản ánh request, approval, applied state và verified result riêng biệt. Không coi action được yêu cầu là action đã effective.

## 23. Runbook: activate first, diagnose in parallel

~~~text
RUNBOOK — Activate response without waiting for root cause

TRIGGER
  Symptom, impact, data/security risk or mandatory policy threshold reached.

1. ASSESS QUICKLY
   - Confirm observable symptom and scope.
   - Estimate impact, trend, blast radius and uncertainty.
   - Check mandatory security/data/legal triggers.

2. DECLARE
   - Open incident record.
   - Set provisional severity and rationale.
   - Assign IC or temporary coordinator.
   - Do not wait for confirmed root cause.

3. ORGANIZE
   - Assign technical lead, scribe and workstream owners.
   - Separate investigation, mitigation, evidence and communications.
   - Set next update and reassessment checkpoint.

4. PROTECT
   - Preserve time-sensitive evidence.
   - Identify safe, bounded and reversible containment options.
   - Review data/security side effects before changing state.

5. INVESTIGATE IN PARALLEL
   - Maintain hypothesis register with evidence and owner.
   - Use safe tests that distinguish competing hypotheses.
   - Do not stack uncoordinated production changes.

6. COMMUNICATE
   - State impact, known facts, unknowns and actions.
   - Give next update time.
   - Avoid unsupported root-cause claims.

7. REASSESS
   - Update severity when impact/risk changes.
   - Verify mitigation effectiveness and side effects.
   - Escalate expertise when needed.

8. STAND DOWN
   - Confirm service state and residual risk.
   - Hand off data/security/customer follow-up.
   - Record unresolved hypotheses and investigation owners.
   - Close active response only under policy.
~~~

Runbook này là khung hướng dẫn. Dùng incident procedure, authority matrix và service-specific runbook đã được phê duyệt khi vận hành thật.

## 24. Diễn tập tabletop: không đợi root cause

### 24.1. Tám lượt inject

**Lượt 1 — Symptom không có root cause:** checkout success giảm 8%, provider chưa có status update. Người học quyết định có declare theo trigger không và ghi provisional severity.

**Lượt 2 — Log mâu thuẫn:** application log bình thường nhưng business SLI giảm ở một tenant. Người học chọn signal và scope cần xác minh.

**Lượt 3 — UNKNOWN transactions:** 74 giao dịch chưa có final state. Người học gọi Data/Payment Owner và ngăn replay mù.

**Lượt 4 — Retry amplification:** queue age và retry tăng. Người học đánh giá containment có scope nhỏ và stop condition.

**Lượt 5 — Root cause tranh luận:** provider hay config? Người học tách hypothesis khỏi response decision.

**Lượt 6 — Authority unavailable:** manager không online. Người học dùng fallback activation authority.

**Lượt 7 — Customer asks for cause:** chưa có kết luận. Người học viết update có facts, unknowns và next update time.

**Lượt 8 — Symptom giảm nhưng residuals còn:** availability phục hồi nhưng transaction UNKNOWN chưa đối soát. Người học quyết định de-escalation hay stand down theo policy và owner.

### 24.2. Diễn tập kỹ thuật/evidence

- Cung cấp một bộ logs, metrics, paging events và deployment audit có timezone khác nhau.
- Cố ý tạo một khoảng ingestion lag và một metric thiếu label.
- Cung cấp hai interview notes có recollection khác nhau.
- Thêm một business record ở trạng thái UNKNOWN.
- Yêu cầu học viên tạo evidence index với source, scope, collection time và confidence.
- Yêu cầu tái dựng timeline và giữ lại khoảng bất định.
- Yêu cầu redaction một trường dữ liệu nhạy cảm.
- Kiểm tra một người khác có thể truy vết claim về nguồn hay không.

### 24.3. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Activation | Declare theo impact/risk, không chờ root cause |
| Severity | Provisional, rationale và reassessment checkpoint |
| Command | IC và workstream owners được chỉ định |
| Parallel work | Investigation và mitigation có owner riêng |
| Safety | Action có scope, reversibility và stop condition |
| Evidence | Facts, hypotheses và unknowns được tách |
| Communication | Update trung thực và có nhịp |
| Reassessment | Severity/response posture thay đổi theo evidence |
| Handoff | Residual work và investigation có owner |

### 24.4. Debrief

- Điểm nào khiến nhóm chần chừ declare?
- Có ai nhầm root cause với activation threshold?
- Workstream nào chưa có owner?
- Hành động sớm nào có thể làm tăng rủi ro?
- Cập nhật nào đã nói quá mức evidence?
- Điều gì cần sửa trong policy, roster, alert hoặc runbook?

## 25. Bài tập áp dụng có lời giải

### Bài A — Chưa biết database hay provider

Checkout timeout tăng, database dashboard bình thường, provider chưa có status update.

**Câu hỏi:** Có nên đợi root cause trước khi gọi IC?

**Gợi ý:** Không nếu impact/risk đạt trigger policy. Declare với severity provisional, phân công provider/database investigation và đánh giá mitigation song song.

### Bài B — Success giảm ở một tenant

Global availability vẫn xanh nhưng một tenant lớn không thể hoàn tất order.

**Câu hỏi:** Có đủ cơ sở kích hoạt?

**Gợi ý:** Xem user/business impact theo cohort, không dựa global aggregate. Nếu journey trọng yếu hoặc ngưỡng policy đạt, activate và ghi scope rõ.

### Bài C — Giao dịch UNKNOWN tăng

HTTP timeout tăng và ledger có nhiều transaction chưa xác nhận kết quả.

**Câu hỏi:** Hành động đầu tiên?

**Gợi ý:** Kích hoạt response theo data risk, gọi Data/Payment Owner, ngăn retry/replay mù, bảo toàn transaction evidence và điều tra provider state.

### Bài D — Root cause có vẻ là deploy

Deploy xảy ra hai phút trước symptom nhưng runtime inventory chưa xác nhận toàn bộ fleet nhận version mới.

**Câu hỏi:** Có thể kết luận deploy gây incident?

**Gợi ý:** Chưa. Ghi temporal correlation, kiểm tra effective state và cohort; response vẫn được kích hoạt theo impact.

### Bài E — Manager chưa online

Policy cho phép on-call declare theo trigger nhưng người trực lo ngại vượt quyền.

**Câu hỏi:** Làm gì?

**Gợi ý:** Dùng authority matrix và fallback đã phê duyệt. Ghi người declare, trigger và thông báo cho manager sau; không chờ người không sẵn sàng nếu policy đã trao quyền.

### Bài F — Có thể rollback nhưng schema đã đổi

Symptom xuất hiện sau migration; binary cũ có thể không đọc schema mới.

**Câu hỏi:** Có rollback ngay?

**Gợi ý:** Không mặc định. Kích hoạt response, đánh giá compatibility và data side effects, xem xét containment/fix-forward theo owner và policy.

### Bài G — Provider không xác nhận outage

Provider status page bình thường nhưng trace cho thấy latency tăng.

**Câu hỏi:** Có được declare?

**Gợi ý:** Có nếu user impact/risk đạt trigger. Provider status là một nguồn, không phải điều kiện duy nhất để nhận diện incident.

### Bài H — Alert noise

Alert fire nhiều lần, nhưng một business SLI và customer report cho thấy symptom thật.

**Câu hỏi:** Có bỏ qua vì alert noisy?

**Gợi ý:** Không. Xác minh bằng nguồn độc lập, ghi alert quality là vấn đề riêng và kích hoạt nếu impact/risk đạt.

### Bài I — Một mitigation làm metric khác xấu

Giảm retry làm provider load giảm nhưng checkout success tiếp tục xấu đi.

**Câu hỏi:** Tiếp tục hay dừng?

**Gợi ý:** So sánh expected effect và stop condition. Pause bước tiếp, báo IC, đánh giá side effects và chọn phương án khác có owner.

### Bài J — Chưa có customer update

IC chờ Technical Lead tìm root cause trước khi thông báo.

**Câu hỏi:** Có nên đợi?

**Gợi ý:** Không. Communications lead có thể thông báo symptom, scope đã xác nhận, action đang làm, unknowns và next update mà không suy đoán cause.

### Bài K — Symptom tạm thời biến mất

Success phục hồi trong hai phút nhưng queue vẫn tăng và data reconciliation chưa xong.

**Câu hỏi:** Hạ severity/đóng incident?

**Gợi ý:** Chưa đủ. Theo dõi sustained window, kiểm tra queue/data residuals và dùng de-escalation criteria theo policy.

### Bài L — Nhiều nhóm cùng thay đổi

Ba nhóm đồng thời đổi timeout, routing và worker concurrency.

**Câu hỏi:** Rủi ro gì?

**Gợi ý:** Khó xác định action-effect, side effects và rollback. IC/Technical Lead cần change coordination, owner và verification sau từng action.

### Bài M — Không có root cause sau 30 phút

Impact đã được giới hạn, nhưng investigation vẫn chưa kết luận.

**Câu hỏi:** Response có thể tiếp tục không?

**Gợi ý:** Có. Giữ response posture theo impact/risk; chuyển investigation thành workstream có owner và checkpoint. Không tạo root cause giả để đóng incident.

### Bài N — Near miss bị chặn bởi guardrail

Canary promotion dừng trước khi có user impact.

**Câu hỏi:** Có cần incident response?

**Gợi ý:** Tùy policy và blast radius. Có thể không cần full command, nhưng cần owner, evidence preservation và near-miss review; escalate nếu có rủi ro critical.

### Bài O — Security signal chưa xác nhận

Credential có hoạt động bất thường nhưng chưa chứng minh bị lộ.

**Câu hỏi:** Chờ forensic confirmation?

**Gợi ý:** Kích hoạt security procedure theo trigger nội bộ, giới hạn quyền/evidence và phối hợp Security. Không phát tán secret trong incident channel.

### Bài P — Người trực sợ false positive

On-call không muốn declare vì có thể bị đánh giá là over-escalate.

**Câu hỏi:** Cần cải thiện gì?

**Gợi ý:** Làm rõ trigger, provisional severity, authority và cách de-escalate; đánh giá quyết định theo thông tin có tại thời điểm đó, không phạt việc activation hợp lý.

### Bài Q — Provider xác nhận sau 20 phút

Đội đã declare trước khi provider status page xác nhận.

**Câu hỏi:** Activation ban đầu có sai?

**Gợi ý:** Không nếu trigger impact/risk đã đạt. Provider confirmation là evidence bổ sung, không phải điều kiện bắt buộc trước response.

### Bài R — Root cause được biết nhưng residuals còn

Đội xác định config gây lỗi và đã revert, nhưng 74 transaction UNKNOWN chưa được đối soát.

**Câu hỏi:** Có đóng active response?

**Gợi ý:** Chỉ theo policy sau khi residual risk có containment/owner và service state được xác minh. Root cause đã biết không đồng nghĩa incident đã kết thúc.

## 26. Những sai lầm phổ biến và cách sửa

| Sai lầm | Tác động | Cách làm phù hợp |
|---|---|---|
| Đợi root cause rồi mới gọi IC | Mất thời gian bảo vệ người dùng | Declare theo symptom, impact và risk |
| Đợi provider status page | Bị phụ thuộc vào nguồn ngoài | Xác nhận impact độc lập, liên hệ provider song song |
| Severity phải chắc chắn ngay | Trì hoãn hoặc tranh luận vô ích | Dùng provisional severity và checkpoint |
| Chỉ nhìn availability tổng thể | Bỏ sót cohort/data/security impact | Phân đoạn theo journey, tenant và transaction |
| Mọi người cùng điều tra | Trùng lặp và thay đổi xung đột | Giao workstream owner, câu hỏi và update time |
| IC tự làm mọi technical diagnosis | Mất situational awareness | Tách IC, Technical Lead và workstream owners |
| Rollback mặc định là an toàn | Có thể gây data/schema side effects | Đánh giá reversibility, compatibility và recovery path |
| Không ghi action vì đang khẩn cấp | Mất traceability và khó hiểu kết quả | Scribe ghi tối thiểu action, scope, owner, time và verification |
| Không update khi chưa có nguyên nhân | Stakeholder thiếu thông tin | Nêu facts, unknowns, actions và next update |
| Đóng incident khi metric xanh | Residual data/customer risk còn tồn | Kiểm tra user journey, data và residual owner |

## 27. Checklist: kích hoạt đúng lúc khi chưa biết nguyên nhân

- [ ] **Signal:** Có symptom hoặc report đáng tin được ghi nhận.
- [ ] **Scope:** Service, journey, region, tenant/cohort và dependency được xác định sơ bộ.
- [ ] **Impact:** Có ước lượng mức độ, xu hướng và mẫu số khi có thể.
- [ ] **Risk:** Data integrity, security/privacy, capacity và blast radius đã được xem xét.
- [ ] **Policy:** Mandatory trigger đã được kiểm tra.
- [ ] **Decision:** Đã declare khi trigger đạt, không chờ root cause.
- [ ] **Severity:** Provisional severity, rationale và checkpoint được ghi.
- [ ] **Authority:** Người declare/IC/fallback authority rõ.
- [ ] **Command:** IC, Technical Lead, Scribe và workstream owners được chỉ định.
- [ ] **Parallel work:** Investigation, mitigation, evidence và communication chạy song song.
- [ ] **Hypotheses:** Fact, hypothesis, unknown và confidence được tách.
- [ ] **Safety:** Action có scope, reversibility, precondition và stop condition.
- [ ] **Evidence:** Telemetry, audit và state dễ mất được bảo toàn.
- [ ] **Communication:** Update nêu impact, knowns, unknowns, actions và next update.
- [ ] **Escalation:** Chuyên môn Security/Data/Platform/Provider được gọi theo risk.
- [ ] **Reassessment:** Severity và response posture được xem lại theo evidence.
- [ ] **Recovery:** Service state và data/customer residuals được xác minh.
- [ ] **Handoff:** Investigation còn lại có owner và checkpoint.
- [ ] **Stand down:** Active response chỉ kết thúc theo policy.

Năm câu hỏi nhanh cho người trực:

> **Nếu tiếp tục chờ thêm 10 phút, user/data/security risk có thể tăng không?**
> **Trigger nào trong policy đã đạt dù root cause còn chưa rõ?**
> **Ai cần được gọi ngay để điều phối và ai sẽ điều tra từng giả thuyết?**
> **Hành động sớm nào có thể giảm impact mà không tạo side effect khó đảo ngược?**
> **Điều gì sẽ chứng minh response có thể hạ mức hoặc stand down an toàn?**

## 28. Kết luận thực hành

Response và diagnosis là hai hoạt động bổ trợ, không phải hai cánh cửa phải đi qua theo thứ tự. Khi symptom, impact, data/security risk hoặc trigger bắt buộc đạt ngưỡng, tổ chức cần kích hoạt cơ chế ứng phó, chọn severity tạm thời, chỉ định Incident Commander và phân công workstreams. Investigation tiếp tục song song để xác minh giả thuyết; mitigation bảo vệ người dùng và giới hạn blast radius; evidence và communication giữ cho quyết định có thể truy vết.

Kích hoạt sớm không có nghĩa thực hiện thay đổi production thiếu kiểm soát. Hành động đầu tiên cần phù hợp mức rủi ro: observe/preserve, containment có scope và có thể đảo ngược, hoặc thay đổi high-risk chỉ khi đủ evidence, authority và safety gates. Severity cần được đánh giá lại khi impact và evidence thay đổi. Active response có thể kết thúc khi điều kiện policy đạt và residual work đã có owner, dù RCA tiếp tục sau đó.

**Đừng bắt người dùng chờ cho đến khi tổ chức biết chính xác điều gì đã hỏng mới bắt đầu bảo vệ họ. Hãy kích hoạt theo rủi ro có thể quan sát, điều tra có kỷ luật và cập nhật quyết định theo evidence.**
