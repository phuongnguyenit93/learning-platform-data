# Ghi nhận quyết định nghiệp vụ và chấp nhận rủi ro

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyết định nghiệp vụ, khuyến nghị kỹ thuật, quyết định vận hành, phê duyệt thay đổi và chấp nhận rủi ro.
- Xác định ai có quyền quyết định theo phạm vi dịch vụ, mức độ ảnh hưởng, loại rủi ro và chính sách ủy quyền.
- Ghi nhận bối cảnh, dữ kiện, mức độ chắc chắn, lựa chọn, trade-off, quyết định, người phê duyệt và thời điểm hiệu lực.
- Mô tả rủi ro theo tác động có thể xảy ra với khách hàng, dữ liệu, an toàn, bảo mật, tuân thủ, tài chính và hoạt động.
- Phân biệt risk owner, decision owner, approver, Incident Commander, technical recommender và operator.
- Yêu cầu chấp nhận rủi ro một cách tường minh, có hiểu biết, đúng thẩm quyền, giới hạn phạm vi và thời hạn.
- Ghi rõ biện pháp giảm thiểu, residual risk, stop condition, trigger xem xét lại và điều kiện hết hiệu lực.
- Truyền đạt quyết định nội bộ nhất quán giữa incident bridge, decision log, change record, stakeholder update và handover.
- Xử lý trường hợp thiếu authority, người có quyền không phản hồi, ý kiến bất đồng hoặc rủi ro vượt risk appetite.
- Duy trì decision record có thể đọc lại, kiểm toán và dùng trong postmortem mà không đổ lỗi.
- Chuyển các quyết định tạm thời thành action có owner, deadline, review và bằng chứng đóng.

Bài thuộc chương **Truyền thông nội bộ** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời rèn **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Trong sự cố, nhóm kỹ thuật có thể đề xuất nhiều phương án, nhưng các quyết định chấp nhận tác động nghiệp vụ hoặc residual risk cần đúng người có thẩm quyền, được thông tin đầy đủ và được ghi nhận rõ ràng.

> **Nguyên tắc:** Một quyết định quan trọng phải trả lời được: điều gì đang xảy ra, ai chịu tác động, những lựa chọn nào đã được cân nhắc, ai khuyến nghị, ai có quyền quyết định, rủi ro nào được chấp nhận, trong phạm vi và thời hạn nào, điều kiện nào buộc phải xem xét lại. Im lặng, tham gia cuộc họp hoặc thực hiện một thao tác không tự động có nghĩa là đã chấp nhận rủi ro.

## 1. Vì sao cần ghi nhận quyết định nghiệp vụ trong incident?

Incident thường buộc tổ chức lựa chọn giữa các kết quả không hoàn hảo. Ví dụ:

- Giữ dịch vụ ghi dữ liệu với nguy cơ duplicate hoặc inconsistency, hay chuyển sang read-only để bảo vệ dữ liệu?
- Chuyển traffic sang region dự phòng với một recovery point có thể thiếu một số commit, hay tiếp tục chờ region nguồn?
- Tắt một chức năng quan trọng để giữ phần dịch vụ còn lại ổn định, hay tiếp tục phục vụ đầy đủ với nguy cơ quá tải?
- Thu hồi credential ngay để giảm nguy cơ compromise, hay chờ xác minh dependency để tránh làm gián đoạn workload?
- Hoãn một đợt release hoặc giao dịch quan trọng để giữ an toàn, hay chấp nhận một cửa sổ vận hành bị giới hạn?
- Duy trì mitigation tạm thời có rủi ro thấp hơn trong vài giờ, hay thực hiện một thay đổi rộng khó đảo ngược?

Nếu quyết định chỉ nằm trong lời nói trên bridge, tổ chức có thể không biết:

- Ai đã đưa ra quyết định và theo thẩm quyền nào.
- Người quyết định đã được thông tin về hậu quả gì.
- Rủi ro nào đã được chấp nhận và rủi ro nào vẫn chưa được đánh giá.
- Quyết định có giới hạn theo tenant, region, thời gian hay chức năng không.
- Khi nào cần dừng, đảo ngược hoặc xin phê duyệt lại.
- Ca trực sau cần tiếp tục theo quyết định nào.
- Postmortem nên đánh giá điều kiện và bằng chứng nào.

Decision record giúp nhóm hành động nhất quán, giữ accountability và giảm tranh cãi hồi cứu. Mục tiêu của ghi nhận không phải tạo thêm thủ tục trong lúc khẩn cấp; đó là giữ lại những thông tin tối thiểu để quyết định có thể hiểu, thực hiện và xem xét lại.

## 2. Phân biệt các loại quyết định

Không phải mọi phát biểu trong incident đều là chấp nhận rủi ro.

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Khuyến nghị kỹ thuật** | Chuyên gia đề xuất phương án nào? | Network lead đề xuất chuyển 10% traffic sang pool dự phòng |
| **Quyết định vận hành** | Đội sẽ thực hiện thao tác nào theo runbook? | Operator dừng rollout theo quy trình |
| **Quyết định nghiệp vụ** | Dịch vụ/capability nào tiếp tục, hạn chế hoặc tạm dừng? | Business owner chấp nhận checkout ở chế độ read-only |
| **Chấp nhận rủi ro** | Người có thẩm quyền có đồng ý với residual risk cụ thể không? | Data/business authority chấp nhận recovery point có exposure đã định lượng |
| **Phê duyệt thay đổi** | Thay đổi production có được phép thực hiện không? | Change authority duyệt emergency change |
| **Tuyên bố trạng thái incident** | Tình trạng phản ứng/khôi phục hiện ở mức nào? | IC tuyên bố mitigated theo tiêu chí |
| **Quyết định thiết kế** | Thay đổi dài hạn nào sẽ được áp dụng? | Architecture board phê duyệt tách failure domain |

Một quyết định có thể cần nhiều loại phê duyệt. Ví dụ chuyển database writer có thể cần Data authority xác nhận recovery point và fencing, Business authority chấp nhận tác động dữ liệu, Change authority cho phép thay đổi, còn IC điều phối thời điểm và workstream. Không gộp các vai trò này thành một chữ “approved” không rõ nghĩa.

## 3. Ai quyết định, ai chấp nhận rủi ro?

### 3.1. Incident Commander (IC)

IC chịu trách nhiệm điều phối incident:

- Làm rõ impact, severity, phạm vi và mức độ bất định.
- Gọi đúng service owner, technical lead và decision authority.
- Đặt câu hỏi, time-box investigation và giữ decision log.
- Xác định quyết định nào đang chờ, ai là người có quyền và deadline.
- Điều phối triển khai sau khi các approval cần thiết có đủ.
- Truyền thông trạng thái và bảo đảm handover có read-back.

IC không tự động có quyền chấp nhận mọi rủi ro nghiệp vụ, dữ liệu, bảo mật hoặc tuân thủ. Vai trò IC có thể được ủy quyền để điều phối; quyền chấp nhận rủi ro vẫn phải theo chính sách của tổ chức.

### 3.2. Business/service owner

Business hoặc service owner thường xác định:

- Critical user journeys và business priorities.
- Mức gián đoạn có thể chấp nhận.
- Chức năng nào được giảm cấp hoặc tạm dừng.
- Tác động tới khách hàng, đối tác, doanh thu và nghĩa vụ dịch vụ.
- Mức rủi ro nghiệp vụ còn lại trong phạm vi được ủy quyền.

Business owner không tự thay Data/Security/Legal authority để chấp nhận mọi loại rủi ro chuyên môn.

### 3.3. Technical authority và SME

Technical authority/SME chịu trách nhiệm:

- Cung cấp bằng chứng, giới hạn và giả định kỹ thuật.
- Mô tả các phương án khả thi và hậu quả.
- Nêu rủi ro dữ liệu, availability, capacity, security và reversibility.
- Đề xuất mitigation và điều kiện dừng.
- Xác nhận thao tác nằm trong runbook hay cần review riêng.

Khuyến nghị kỹ thuật không tự nó là quyết định nghiệp vụ. Chuyên gia phải trình bày rõ điều họ biết, điều chưa biết và điều họ không có thẩm quyền chấp nhận.

### 3.4. Risk owner

Risk owner là vai trò chịu trách nhiệm quản lý một rủi ro trong thời gian tồn tại của nó. Người này cần:

- Hiểu phạm vi và tác động của rủi ro.
- Có quyền và nguồn lực để quản lý hoặc escalte rủi ro.
- Chỉ định mitigation, review và exit plan.
- Theo dõi trigger làm thay đổi mức rủi ro.
- Xác nhận khi rủi ro được giảm, chuyển giao hoặc đóng.

Người chấp nhận rủi ro trong incident có thể là risk owner hoặc người được ủy quyền hợp lệ. Phải ghi rõ quan hệ này.

### 3.5. Change authority, Security, Data, Legal/Compliance

Tùy loại quyết định, cần đúng authority:

- Change authority phê duyệt thay đổi theo change policy.
- Data authority xác nhận recovery point, writer ownership, data integrity và data loss exposure.
- Security authority chấp nhận security exception hoặc quyết định containment liên quan trust/credential.
- Privacy/Legal/Compliance authority đánh giá nghĩa vụ thông báo, xử lý dữ liệu và yêu cầu pháp lý.
- Business authority chấp nhận tác động tới service, khách hàng và business continuity.

Không mặc định IC có thể thay các authority chuyên môn này chỉ vì incident đang ở mức nghiêm trọng.

## 4. Mô hình phân quyền quyết định

Một decision-rights matrix cần xác định theo tổ chức, service và loại rủi ro. Ví dụ khung:

| Quyết định | Người đề xuất | Người phê duyệt/chấp nhận | Người thực hiện |
| --- | --- | --- | --- |
| Dừng rollout | Release/technical lead | IC hoặc change authority theo policy | Release operator |
| Tắt feature | Service owner | Business owner theo delegation | Application operator |
| Chuyển read-only | Data/App lead | Business + Data authority theo policy | Application operator |
| Promote database replica | DBA/Data lead | Data authority; business acceptance nếu có exposure | DBA/operator |
| Chấp nhận RPO exposure | Data lead cung cấp bằng chứng | Data + Business authority theo policy | Không phải thao tác; là quyết định |
| Tạm nới security control | Security SME đề xuất | Security authority | Security/Platform operator |
| Thay đổi customer communication | Communications đề xuất | Incident/business/legal authority theo nội dung | Communications lead |
| Tuyên bố recovered | Service owner cung cấp evidence | IC theo recovery policy | IC ghi nhận trạng thái |
| Chấp nhận residual risk kéo dài | Risk owner | Authority theo risk appetite/delegation | Action owner quản lý |

Đây là ví dụ cấu trúc, không phải ma trận ủy quyền mặc định. Tổ chức phải thay bằng tên vai trò, ngưỡng và quy định thực tế.

### 4.1. RACI không thay thế quyền chấp nhận rủi ro

RACI giúp phân biệt Responsible, Accountable, Consulted và Informed. Tuy nhiên, một người được đánh dấu Accountable trong bảng công việc không nhất thiết có quyền chấp nhận mọi rủi ro. Decision rights phải chỉ rõ:

- Loại quyết định.
- Mức độ/threshold.
- Service, region, tenant hoặc data class.
- Người có quyền phê duyệt.
- Người thay thế khi vắng mặt.
- Cách xử lý xung đột hoặc vượt ngưỡng.
- Nơi lưu bằng chứng.

## 5. Risk appetite, tolerance và residual risk

### 5.1. Risk appetite

Risk appetite là mức và loại rủi ro tổ chức sẵn sàng theo đuổi hoặc duy trì để đạt mục tiêu. Nó được xác định ở cấp governance và có thể khác theo:

- Dịch vụ và business capability.
- Loại dữ liệu.
- Security/privacy obligations.
- Khách hàng/tenant và hợp đồng.
- Thời gian hoặc sự kiện kinh doanh.
- Mức criticality và regulatory exposure.

### 5.2. Risk tolerance

Risk tolerance là giới hạn cụ thể mà trong đó rủi ro có thể được quản lý theo policy. Ví dụ:

- Thời gian degraded mode tối đa.
- RPO tối đa cho một data class.
- Tỷ lệ traffic có thể chuyển sang fallback.
- Số tenant có thể bị ảnh hưởng.
- Thời gian một security exception được phép tồn tại.
- Ngưỡng error rate hoặc backlog buộc phải dừng.

Ngưỡng thật phải lấy từ policy/service objectives đã phê duyệt. Không tự tạo con số trong incident để hợp thức hóa một lựa chọn.

### 5.3. Inherent risk và residual risk

- **Inherent risk:** rủi ro trước khi áp dụng kiểm soát/mitigation.
- **Residual risk:** rủi ro còn lại sau các biện pháp hiện có hoặc được đề xuất.
- **Risk treatment:** tránh, giảm, chuyển giao hoặc chấp nhận rủi ro.
- **Risk acceptance:** quyết định có thẩm quyền cho phép tiếp tục trong điều kiện residual risk được mô tả.

Risk acceptance không xóa rủi ro và không chứng minh rủi ro đã nhỏ. Nó xác nhận tổ chức biết và chấp nhận exposure trong giới hạn được phép.

## 6. Mô tả rủi ro theo tác động có ý nghĩa nghiệp vụ

Tránh ghi “rủi ro cao” mà không giải thích cao ở điểm nào. Một mô tả hữu ích gồm:

- **Sự kiện:** điều gì có thể xảy ra?
- **Nguyên nhân/điều kiện:** vì sao có thể xảy ra?
- **Tác động:** ai hoặc điều gì bị ảnh hưởng?
- **Phạm vi:** service, tenant, region, data class, thời gian.
- **Khả năng:** chắc chắn, có khả năng, có thể hoặc chưa rõ.
- **Mức độ:** tác động nếu xảy ra.
- **Kiểm soát hiện tại:** điều gì đang giảm rủi ro?
- **Residual risk:** điều gì vẫn có thể xảy ra?
- **Owner:** ai theo dõi và xử lý?

Ví dụ yếu: “Có risk mất data.”

Ví dụ tốt hơn: “Nếu chuyển writer sang replica tại Region B ở recovery point hiện có, một số commit đã được xác nhận tại Region A nhưng chưa replicate có thể không xuất hiện ở B. Data team đang đối chiếu log position; phạm vi commit chưa replicate chưa xác định. Nếu authority cho phép promotion, checkout sẽ tiếp tục ở B trong khi reconciliation được thực hiện. Data authority chịu trách nhiệm xác nhận recovery point; Business authority quyết định có chấp nhận exposure theo policy hay không.”

Không ghi một con số loss estimate nếu chưa có phép đo đáng tin cậy. Ghi UNKNOWN khi chưa thể xác định.

## 7. Các lớp rủi ro cần xem xét

| Lớp | Ví dụ tác động | Authority thường cần tham gia |
| --- | --- | --- |
| Availability | Dịch vụ gián đoạn, latency, degraded mode | Service/business owner |
| Data integrity/loss | Mất commit, duplicate, inconsistency | Data authority + business owner |
| Security | Credential exposure, access mở rộng, trust bị giảm | Security authority |
| Privacy | Dữ liệu cá nhân bị truy cập hoặc xử lý sai | Privacy/Legal theo policy |
| Compliance/legal | Nghĩa vụ báo cáo, retention, contractual deadline | Legal/Compliance |
| Safety | Tác động tới con người hoặc hệ thống có yêu cầu an toàn | Safety/business authority |
| Financial | Giao dịch, doanh thu, penalty, cost exposure | Finance/business authority |
| Customer/partner | SLA, customer trust, partner dependency | Service/business owner |
| Operational | On-call overload, loss of rollback/monitoring | Operations/service owner |
| Reputational | Thông tin sai, tác động công khai | Communications/business authority |

Một incident có thể chạm nhiều lớp. Cần gọi đúng authority theo từng lớp; một business owner không thể mặc nhiên chấp nhận rủi ro privacy hoặc security vượt quyền.

## 8. Quy trình ghi nhận quyết định

Một quy trình thực tế có thể gồm các bước:

1. Nêu câu hỏi cần quyết định và deadline.
2. Ghi trạng thái dịch vụ và impact hiện tại.
3. Tách facts, assumptions, unknowns và hypotheses.
4. Xác định lựa chọn khả thi, kể cả giữ nguyên trạng thái hoặc chờ thêm evidence.
5. Mô tả trade-off, blast radius và residual risk của từng lựa chọn.
6. Ghi khuyến nghị kỹ thuật và người chịu trách nhiệm khuyến nghị.
7. Xác định decision owner và các authority bắt buộc.
8. Đọc lại quyết định, phạm vi, điều kiện và thời hạn.
9. Ghi acceptance rõ ràng từ đúng người có thẩm quyền.
10. Giao operator, observer, success criteria và stop condition.
11. Truyền đạt tới các nhóm bị ảnh hưởng.
12. Theo dõi trigger, review và expiry.
13. Đóng, gia hạn hoặc thu hồi quyết định bằng một record mới có liên kết.

### 8.1. Decision lifecycle

~~~mermaid
flowchart TD
    A["Question or risk identified"] --> B["Capture facts, impact and unknowns"]
    B --> C["Define options and trade-offs"]
    C --> D["Technical recommendation"]
    D --> E["Identify decision owner and required authorities"]
    E --> F{"Within delegated authority?"}
    F -- "No" --> G["Escalate to proper authority"]
    G --> H["Record explicit decision or rejection"]
    F -- "Yes" --> H
    H --> I["Assign operator, controls and review time"]
    I --> J["Communicate and execute"]
    J --> K["Verify outcome and residual risk"]
    K --> L{"Still valid?"}
    L -- "No" --> M["Revoke, replace or escalate"]
    L -- "Yes" --> N["Continue until expiry/review"]
~~~

## 9. Cấu trúc tối thiểu của decision record

Một decision record có thể có các trường:

| Trường | Nội dung |
| --- | --- |
| Decision ID | Mã duy nhất |
| Incident ID | Incident liên quan |
| Timestamp | Thời điểm và timezone |
| Question | Câu hỏi cần quyết định |
| Context | Service, region, tenant, capability |
| Impact | Tác động đã xác minh và dự báo |
| Facts | Dữ kiện và nguồn |
| Unknowns | Điều chưa biết |
| Assumptions | Giả định dùng để quyết định |
| Options | Lựa chọn được cân nhắc |
| Recommendation | Khuyến nghị và người đề xuất |
| Decision | Accept/reject/defer/choose option |
| Decision owner | Người chịu trách nhiệm quyết định |
| Approvers | Authority bắt buộc và phản hồi |
| Risk acceptance | Rủi ro cụ thể được chấp nhận |
| Scope | Phạm vi và giới hạn |
| Controls | Mitigation/guardrails |
| Residual risk | Rủi ro còn lại |
| Operator | Người thực hiện |
| Verification | Tiêu chí và kết quả xác minh |
| Review/expiry | Thời điểm hoặc trigger xem xét lại |
| Communication | Nhóm nhận thông tin |
| Links | Evidence, change, runbook, postmortem |

Không phải mọi quyết định nhỏ đều cần biểu mẫu dài. Có thể dùng record rút gọn cho thao tác routine theo runbook; các quyết định có impact, data/security risk hoặc exception cần đầy đủ trường hơn.

## 10. Facts, assumptions, unknowns và confidence

Decision record phải tách rõ bốn loại thông tin:

- **Fact:** được xác minh bằng evidence có nguồn và timestamp.
- **Assumption:** giả định tạm dùng để đánh giá phương án.
- **Unknown:** chưa thể xác minh hoặc không có telemetry.
- **Confidence:** mức chắc chắn của kết luận, dựa trên chất lượng và độ độc lập của evidence.

Ví dụ:

| Nội dung | Loại | Nguồn/confidence |
| --- | --- | --- |
| External synthetic ở Region A trả 5xx | Fact | Probe ngoài region, timestamp UTC |
| Replica lag hiện tại khoảng 40 giây | Fact có giới hạn | DB metric, độ mới 30 giây |
| Source writer đã dừng hoàn toàn | Unknown | Chưa có fencing evidence |
| Traffic chuyển sang B sẽ giảm impact | Assumption | Dựa trên health/capacity hiện có |
| RPO exposure có thể dưới 1 phút | Estimate | Chờ Data authority xác nhận |

Không biến estimate thành fact khi đọc lại cho stakeholder. Nếu quyết định dựa trên assumption quan trọng, ghi trigger để xem xét lại khi assumption sai.

## 11. So sánh lựa chọn và trade-off

Một quyết định tốt cho thấy nhóm đã cân nhắc các lựa chọn hợp lý, không chỉ ghi phương án được chọn.

Ví dụ khi API thanh toán có lỗi ở một dependency:

| Lựa chọn | Lợi ích | Rủi ro/chi phí | Điều kiện |
| --- | --- | --- | --- |
| Giữ nguyên | Tránh thay đổi trong trạng thái bất định | User impact tiếp tục | Chỉ phù hợp khi impact nhỏ/đang giảm |
| Tắt một capability | Bảo vệ phần dịch vụ còn lại | Khách hàng mất chức năng đó | Business owner chấp nhận degraded mode |
| Chuyển traffic | Có thể giảm lỗi nhanh | Target có thể thiếu capacity hoặc dữ liệu | Dependency/capacity đã xác minh |
| Rollback | Khôi phục trạng thái trước | Có thể không tương thích schema/data | Artifact/config trước đó đã biết tốt |
| Chờ thêm evidence | Giảm nguy cơ quyết định sai | Kéo dài impact | Time-box và stop threshold rõ |

Ghi cả lựa chọn “không hành động” hoặc “chờ” nếu đó là phương án thực tế. Không ép nhóm phải chọn một thay đổi chỉ để thể hiện đã hành động.

## 12. Chấp nhận rủi ro phải tường minh

Một acceptance hợp lệ cần thể hiện tối thiểu:

- Rủi ro cụ thể nào được chấp nhận.
- Ai hoặc điều gì có thể bị ảnh hưởng.
- Mức độ/khả năng hoặc uncertainty.
- Biện pháp giảm thiểu đang có.
- Residual risk còn lại.
- Phạm vi và thời hạn acceptance.
- Người chấp nhận và authority/delegation.
- Điều kiện buộc review, dừng hoặc revoke.
- Người theo dõi sau quyết định.

Các phát biểu sau không đủ:

- “Cứ làm đi.”
- “Tôi nghĩ ổn.”
- “Team business đã biết.”
- “Không ai phản đối.”
- “Đã nói trên bridge.”
- “Đây là incident khẩn cấp.”
- “Chúng ta chịu trách nhiệm sau.”

Cần đọc lại nội dung và nhận xác nhận rõ. Nếu quyết định được đưa ra bằng voice bridge, scribe ghi nguyên ý, đọc lại và yêu cầu người có thẩm quyền xác nhận; sau đó lưu record theo quy trình.

## 13. Chấp nhận rủi ro có giới hạn và hết hiệu lực

Risk acceptance trong incident thường là tạm thời. Ghi:

- **Start time:** bắt đầu khi nào.
- **Expiry:** khi nào tự hết hiệu lực.
- **Review time:** thời điểm phải xem lại.
- **Trigger:** điều kiện làm acceptance không còn phù hợp.
- **Scope:** service/region/tenant/data class.
- **Owner:** ai theo dõi.
- **Exit criteria:** cần điều gì để gỡ mitigation/exception.

Ví dụ: “Chấp nhận degraded mode cho chức năng báo cáo tại Region A tới 18:00 UTC, review mỗi 30 phút; revoke sớm nếu payment queue vượt ngưỡng, data integrity alert xuất hiện hoặc critical journey suy giảm.”

Không để một acceptance tạm thời trở thành ngoại lệ vĩnh viễn do quên review.

## 14. Không chấp nhận rủi ro vượt thẩm quyền

Nếu risk vượt delegated authority:

1. Ghi rõ threshold bị vượt.
2. Không diễn giải im lặng là đồng ý.
3. Escalate tới cấp có thẩm quyền.
4. Trong lúc chờ, chọn trạng thái an toàn trong policy nếu có.
5. Nêu deadline và hậu quả nếu chưa có quyết định.
6. Ghi nhận nếu không thể tiếp tục vì thiếu approval.
7. Giữ nguyên bằng chứng và trạng thái UNKNOWN khi cần.

Nếu authority không phản hồi, IC tiếp tục điều phối và escalte theo contact tree. IC không tự nhận quyền chỉ vì thời gian gấp, trừ khi policy đã ủy quyền rõ một quyền khẩn cấp cụ thể.

## 15. Xử lý bất đồng và quyết định bị tranh chấp

Bất đồng thường xuất hiện khi:

- Technical lead ưu tiên availability, Data authority ưu tiên integrity.
- Business owner muốn giữ chức năng, Security yêu cầu cô lập.
- Một nhóm tin source đã down, nhóm khác thấy vẫn có traffic.
- Người chịu chi phí muốn chấp nhận risk, nhưng risk owner không có quyền.
- Provider ETA không chắc chắn và RTO sắp vượt.

Cách xử lý:

- Tách fact khỏi interpretation.
- Nêu rõ risk category và người chịu tác động.
- Đưa ra các lựa chọn và hậu quả.
- Xác định policy/delegation áp dụng.
- Escalate đúng authority nếu xung đột vượt quyền.
- Ghi dissenting view và lý do.
- Ghi quyết định cuối, người quyết định và điều kiện xem xét lại.

Decision record không cần giả vờ mọi người đồng thuận. Có thể ghi “technical lead không khuyến nghị phương án; business authority quyết định trong phạm vi được ủy quyền” cùng rationale và risk controls.

## 16. Ghi nhận quyết định khi thiếu thời gian

Trong Sev1, decision record có thể rút gọn nhưng không được mất các yếu tố cốt lõi:

1. Câu hỏi và deadline.
2. Impact và evidence hiện có.
3. Phương án được chọn.
4. Người có thẩm quyền chấp nhận.
5. Risk/residual risk.
6. Scope và thời hạn.
7. Operator và stop condition.
8. Mốc review tiếp theo.

Scribe có thể ghi bản ngắn trên bridge rồi mở rộng sau khi impact được kiểm soát. Bản mở rộng phải giữ timestamp và nội dung quyết định ban đầu; không sửa lịch sử để tạo cảm giác approval đã có sớm hơn thực tế.

## 17. Ví dụ: chấp nhận degraded mode

**Bối cảnh giả định:** Một service đặt hàng gặp lỗi ở chức năng tạo báo cáo, trong khi checkout và thanh toán còn hoạt động. Đội đề xuất tắt báo cáo để giảm tải database.

Decision record nên ghi:

- **Impact:** báo cáo không tạo được; checkout hiện đạt SLI.
- **Options:** giữ báo cáo, giới hạn concurrency, tắt tạm thời.
- **Recommendation:** tắt báo cáo trong phạm vi service bị ảnh hưởng.
- **Business impact:** người dùng không truy cập báo cáo mới trong thời gian giới hạn.
- **Residual risk:** báo cáo tồn đọng và tải tăng khi bật lại.
- **Authority:** business/service owner theo delegation.
- **Controls:** giữ queue, giới hạn replay, monitor database.
- **Expiry/review:** review sau 30 phút hoặc sớm hơn khi DB saturation vượt ngưỡng.
- **Verification:** checkout success, DB load và backlog.

Acceptance không được ghi “business đồng ý” nếu chưa xác định ai đại diện business và họ có quyền chấp nhận tác động này.

## 18. Ví dụ: chấp nhận RPO exposure khi failover

**Bối cảnh giả định:** Region nguồn mất kết nối. Replica ở region đích có lag và có thể thiếu một số commit.

Các quyết định phải tách:

- Data authority xác minh replication state, recovery point và writer fencing.
- Technical lead nêu estimate về transaction chưa replicate và độ bất định.
- Business authority đánh giá tác động tới đơn hàng/giao dịch nếu promotion.
- DR/change authority phê duyệt failover theo policy.
- IC điều phối sequence và communication.
- Operator thực hiện promotion sau khi gate đạt.

Decision record phải ghi chính xác mức exposure đã biết, unknowns, phạm vi dữ liệu, reconciliation plan và ai chấp nhận. Không ghi “RPO accepted” nếu Data authority chỉ xác nhận metric lag mà chưa đánh giá commit semantics.

## 19. Ví dụ: chấp nhận security exception tạm thời

**Bối cảnh giả định:** Một hệ thống phụ trợ không thể xác thực qua IdP chính trong incident. Có đề xuất tạm mở một đường truy cập hạn chế để khôi phục thao tác vận hành.

Cần ghi:

- Mục tiêu nghiệp vụ và vì sao không có phương án an toàn hơn.
- Principal/service cụ thể, quyền tối thiểu và phạm vi.
- Threat/risk được Security đánh giá.
- Security authority chấp thuận exception.
- MFA/dual control/audit hoặc compensating controls.
- Start, expiry và revoke procedure.
- Người thực hiện và người giám sát.
- Bằng chứng sau khi exception được gỡ.

Không coi một tài khoản admin chia sẻ hoặc MFA bypass diện rộng là workaround mặc định. Nếu không có authority hợp lệ, ghi BLOCKED và escalte.

## 20. Ví dụ: hoãn một hành động vì chưa đủ evidence

Không hành động ngay đôi khi là quyết định an toàn.

Ví dụ: nhóm đề xuất restart database primary để xử lý latency, nhưng chưa xác minh transaction đang chạy, replication state và failover behavior. Decision record có thể ghi:

- **Decision:** defer restart trong 10 phút để Data lead xác minh transaction/replication.
- **Lý do:** restart có thể làm tăng downtime hoặc tạo recovery ambiguity.
- **Trong thời gian chờ:** giảm load bằng rate limit đã được duyệt.
- **Trigger:** nếu SLI xuống dưới threshold hoặc data alert xuất hiện, escalte lại.
- **Owner:** Data lead và IC.
- **Review:** tại checkpoint tiếp theo.

Defer không phải thiếu quyết đoán nếu nó có deadline, mitigation và điều kiện xem xét lại.

## 21. Truyền thông quyết định nội bộ

Một quyết định phải đến đúng nhóm, đúng mức chi tiết và đúng thời điểm. Các audience thường gồm:

- Incident responders và technical workstreams.
- Service/business owners.
- Operations/on-call ca tiếp theo.
- Security, Data, Privacy/Legal/Compliance.
- Change/release management.
- Support/customer-facing teams.
- Leadership hoặc executive stakeholders.

Mỗi update cần phân biệt:

- Quyết định đã được phê duyệt.
- Khuyến nghị đang chờ.
- Quyết định bị từ chối hoặc hoãn.
- Điều kiện acceptance.
- Ai đang thực hiện.
- Khi nào review hoặc cập nhật tiếp.

Không gửi cùng một đoạn kỹ thuật dài cho mọi audience. Giữ facts nhất quán, thay đổi mức chi tiết theo nhu cầu.

## 22. Mẫu thông báo quyết định trên incident bridge

~~~text
DECISION: DEC-INC-042
Incident: INC-2026-014
Question: Có chuyển checkout sang read-only trong Region A không?

FACTS:
- Checkout write error tăng tại Region A.
- Region B chưa bị ảnh hưởng.
- Database integrity signal chưa xác nhận corruption.
- Data queue backlog đang tăng.

OPTIONS:
A. Giữ write: tiếp tục nhận đơn nhưng có nguy cơ timeout/duplicate.
B. Read-only: giữ truy vấn và trạng thái đơn hiện có; tạm dừng tạo đơn mới.
C. Shift traffic: cần thêm xác minh capacity và writer state tại Region B.

RECOMMENDATION:
Service/Data leads đề xuất B trong lúc kiểm tra writer state và backlog.

DECISION:
Business authority chấp nhận read-only cho checkout tại Region A trong phạm vi đã nêu.

RISK ACCEPTED:
Khách hàng tại Region A tạm thời không tạo được đơn mới; backlog và retry sẽ được kiểm soát.

CONTROLS:
- Giữ request idempotency và không replay tự động.
- Theo dõi backlog, DB saturation và transaction integrity.
- Dừng/review nếu Region B cũng suy giảm.

AUTHORITY:
Tên vai trò/người có quyền, delegation và timestamp.

OPERATOR:
Tên operator và change ID.

REVIEW:
Thời điểm review tiếp theo, expiry và điều kiện gỡ.
~~~

Mẫu này phải được điền bằng dữ kiện thật trong incident; không copy số liệu ví dụ.

## 23. Mẫu decision record đầy đủ

~~~markdown
# Decision record — <decision-id>

## Context
- Incident ID:
- Service / capability:
- Region / tenant / data class:
- Timestamp and timezone:
- Decision deadline:
- Current service state:
- User/business impact:

## Question
- Decision required:
- Why it is needed now:
- What happens if deferred:

## Evidence
- Confirmed facts and sources:
- Assumptions:
- Unknowns:
- Confidence and telemetry limitations:

## Options
| Option | Benefit | Risk | Preconditions |
| --- | --- | --- | --- |
| | | | |

## Recommendation
- Recommended option:
- Recommender and role:
- Rationale:
- Alternatives rejected/deferred:

## Risk acceptance
- Risk statement:
- Affected users/data/services:
- Likelihood/impact/uncertainty:
- Existing controls:
- Residual risk:
- Risk owner:
- Accepting authority and delegation:
- Explicit acceptance wording:

## Execution controls
- Scope:
- Operator:
- Observer:
- Change ID:
- Stop conditions:
- Rollback/forward recovery:
- Verification criteria:

## Validity
- Effective from:
- Review time:
- Expiry:
- Revoke triggers:
- Exit criteria:

## Communication
- Audiences:
- Channels:
- Next update:
- Handover owner:

## Outcome
- Decision: ACCEPTED / REJECTED / DEFERRED / REVOKED / EXPIRED
- Execution result:
- Evidence links:
- Follow-up action / owner / due date:
~~~

## 24. Decision log, risk register và action register

Ba loại hồ sơ liên quan nhưng không thay thế nhau.

| Hồ sơ | Ghi gì? | Ví dụ |
| --- | --- | --- |
| Decision log | Điều gì đã được quyết định, bởi ai, khi nào và vì sao | Chuyển checkout sang read-only |
| Risk register | Rủi ro còn tồn tại, owner và treatment | Backlog có thể vượt retention |
| Action register | Công việc cần làm để thay đổi trạng thái | Thêm alert backlog và retest |
| Change record | Thay đổi nào đã được phép và thực hiện | Feature flag OFF ở Region A |
| Incident timeline | Sự kiện theo thời gian và evidence | 09:12 IC nhận alert, 09:20 freeze |

Liên kết các record bằng ID. Không dùng decision log thay risk register cho rủi ro dài hạn; không dùng ticket action để suy ra approval đã xảy ra.

## 25. Quản lý version, audit và tính toàn vẹn của record

Decision record cần:

- ID duy nhất, không tái sử dụng.
- Timestamp có timezone, ưu tiên lưu UTC và hiển thị local khi cần.
- Người tạo và nguồn thông tin.
- Approver và evidence về delegation.
- Version/change history.
- Link tới incident, change, risk và action.
- Quyền truy cập phù hợp với dữ liệu nhạy cảm.
- Retention theo policy.
- Không xóa hoặc ghi đè decision history.

Nếu phải sửa lỗi chính tả hoặc bổ sung evidence, tạo revision/audit entry. Nếu quyết định thay đổi, tạo decision mới liên kết tới record cũ; không sửa record cũ để thay đổi lịch sử.

### 25.1. Không đưa secret vào decision log

Không ghi password, token, private key, session cookie, dữ liệu cá nhân không cần thiết hoặc chi tiết exploit nhạy cảm. Dùng reference tới vault/case/evidence repository được bảo vệ. Decision record cần đủ ngữ cảnh nhưng tuân thủ least privilege và data minimization.

## 26. Quyết định trong môi trường nhiều timezone và nhiều nhóm

Incident có thể có responders ở nhiều khu vực. Để tránh hiểu sai:

- Lưu timestamp chuẩn UTC.
- Khi hiển thị giờ địa phương, ghi rõ timezone.
- Ghi deadline theo mốc tuyệt đối, không chỉ “cuối ngày”.
- Xác định authority đang on-call và deputy.
- Ghi rõ ai đã nhận thông tin và ACK.
- Handover đọc lại acceptance còn hiệu lực và expiry.
- Không suy ra một người đã đồng ý chỉ vì họ có mặt trong bridge.

Một record có “review lúc 17:00” mà không timezone có thể gây bỏ lỡ expiry hoặc trigger.

## 27. Khi decision owner không phản hồi

Quy trình gợi ý:

1. Kiểm tra contact path và deputy đã định.
2. Gửi câu hỏi ngắn với impact, lựa chọn, deadline và hậu quả nếu chưa quyết.
3. Escalate theo authority tree.
4. Dùng safe default trong policy nếu có.
5. Không giả định acceptance qua im lặng.
6. Ghi trạng thái PENDING/BLOCKED và người đã được liên hệ.
7. Nếu impact tăng, cập nhật severity và gọi backup authority.
8. Handover rõ quyết định đang chờ và thời điểm escalte tiếp.

Nếu policy cho phép IC hoặc incident executive có quyền quyết định khẩn cấp trong một phạm vi cụ thể, record phải dẫn chiếu delegation đó. Không tự tạo delegation tại thời điểm incident.

## 28. Khi nhiều authority phải cùng chấp nhận

Một quyết định có thể cần đồng thời:

- Business authority: chấp nhận gián đoạn hoặc degraded capability.
- Data authority: chấp nhận recovery point hoặc consistency trade-off.
- Security authority: chấp nhận security exception.
- Privacy/Legal/Compliance: xác định nghĩa vụ và giới hạn xử lý.
- Change authority: phê duyệt thao tác production.

Ghi từng approval riêng, với phạm vi và timestamp. Một người không thể ký thay tất cả authority nếu không có ủy quyền được ghi nhận. Nếu một authority từ chối, quyết định tổng thể phải được xem là chưa được phê duyệt cho phần cần authority đó.

## 29. Từ chối risk acceptance và phương án tiếp theo

Người có thẩm quyền có thể từ chối chấp nhận rủi ro. Khi đó:

- Ghi lý do từ chối và risk concern.
- Không gây áp lực để thay đổi câu trả lời.
- Trình bày lựa chọn khác hoặc mitigation có residual risk thấp hơn.
- Xác định service behavior an toàn trong khi chờ.
- Escalate theo policy nếu cần.
- Ghi impact dự kiến nếu không có phương án nào đạt.
- Cập nhật stakeholder theo facts.

Từ chối không có nghĩa incident response dừng. Nhóm tiếp tục tìm phương án nằm trong risk appetite hoặc giữ trạng thái an toàn đã được policy cho phép.

## 30. Handover các quyết định đang còn hiệu lực

Handover phải ghi:

- Decision ID và trạng thái.
- Người chấp nhận và authority.
- Rủi ro và residual risk.
- Scope và thời gian hiệu lực.
- Mitigation/exception đang chạy.
- Owner và operator.
- Review time/expiry.
- Trigger revoke hoặc stop condition.
- Evidence mới kể từ quyết định.
- Người nhận ca read-back và ACK.

Người nhận ca phải hiểu quyết định nào vẫn có hiệu lực, quyết định nào đã hết hạn và quyết định nào cần xin lại approval. Không kế thừa acceptance vô thời hạn chỉ vì nó xuất hiện trong handover cũ.

## 31. Khi nào cần thu hồi hoặc thay thế acceptance?

Revoke hoặc tạo quyết định thay thế khi:

- Assumption quan trọng bị chứng minh sai.
- Impact hoặc blast radius tăng.
- Residual risk vượt tolerance.
- Mitigation không hoạt động hoặc tạo side effect.
- Security/data signal mới xuất hiện.
- Acceptance hết hạn.
- Owner hoặc authority thay đổi.
- Service state đã phục hồi và không còn lý do duy trì exception.
- Một policy/legal requirement mới áp dụng.

Ghi lý do, thời điểm và người ra quyết định. Khi revoke, xác định hành động tiếp theo: rollback, restore control, escalate hoặc chuyển sang degraded mode khác.

## 32. Xác nhận outcome và không nhầm acceptance với recovery

Chấp nhận rủi ro không có nghĩa dịch vụ đã phục hồi. Phân biệt:

- **Decision accepted:** authority chấp nhận lựa chọn/risk trong phạm vi.
- **Change executed:** operator đã thực hiện thao tác.
- **Mitigated:** impact đã giảm theo tiêu chí.
- **Recovered:** service/data đạt recovery criteria.
- **Risk closed:** residual risk đã được loại bỏ hoặc xử lý.
- **Exception expired/revoked:** quyền tạm thời đã kết thúc.

Mỗi trạng thái cần evidence riêng. Ví dụ business authority chấp nhận read-only không chứng minh database đã khỏe; nó chỉ cho phép business tiếp tục trong giới hạn đã ghi.

## 33. Case study A: Read-only để bảo vệ dữ liệu trong incident

**Bối cảnh giả định:** Một dịch vụ đặt hàng nhận nhiều timeout khi ghi. Database team chưa xác định được liệu retry có tạo duplicate hay không. Read path vẫn hoạt động. Business owner cần quyết định có tạm dừng tạo đơn mới không.

### 33.1. Bằng chứng và lựa chọn

- Facts: write timeout tăng; read query còn hoạt động; retry tăng.
- Unknowns: số transaction đã commit nhưng client chưa nhận ACK; duplicate exposure.
- Option A: giữ write và tiếp tục retry.
- Option B: chuyển read-only tạm thời.
- Option C: tắt toàn service.

Data lead khuyến nghị B vì giảm side effect trong khi kiểm tra idempotency và transaction state. Business owner cân nhắc tác động khách hàng và chấp nhận read-only trong scope/expiry đã xác định. Change authority phê duyệt flag change; operator thực hiện; IC điều phối và truyền thông.

### 33.2. Tiêu chí theo dõi

- Write endpoint thực sự từ chối/không nhận giao dịch mới.
- Read path vẫn đáp ứng.
- Queue/retry không replay side effect ngoài ý muốn.
- Data team đối chiếu transaction.
- Business owner review tại mốc đã định.
- Có điều kiện mở write trở lại sau khi Data authority xác nhận.

### 33.3. Bài học

Quyết định nghiệp vụ phải nêu chức năng bị hạn chế và người chấp nhận tác động. Khuyến nghị Data về consistency không thay thế quyết định business về degraded mode.

## 34. Case study B: Chấp nhận recovery point có exposure trong regional failover

**Bối cảnh giả định:** Region A mất data plane; Region B có replica nhưng có một khoảng dữ liệu chưa replicate. RTO sắp vượt. Team phải quyết định tiếp tục chờ hay promote B.

### 34.1. Decision record cần có

- Recovery point đã xác minh và timestamp.
- Replication lag và giới hạn của metric.
- Source writer fencing evidence.
- Phạm vi transaction có nguy cơ thiếu.
- RPO policy và mức deviation.
- Restore/backup alternative cùng thời gian ước tính.
- Reconciliation plan và customer impact.
- Data authority và Business authority approval.
- Change authority/operator.
- Stop condition và review.

### 34.2. Bài học

Không ghi một dòng “business accepted data loss” nếu không mô tả dữ liệu nào, khoảng thời gian nào, estimate dựa trên đâu và ai đã chấp nhận. Nếu exposure chưa thể định lượng, ghi UNKNOWN và trình bày đúng uncertainty cho authority.

## 35. Case study C: Temporary security exception trong outage

**Bối cảnh giả định:** SSO/IdP chính lỗi trong lúc operator cần truy cập một hệ thống để giảm customer impact. Có đề xuất dùng một đường truy cập dự phòng.

### 35.1. Quyết định

- Security SME xác định phương án tối thiểu và threat.
- Security authority xác nhận có thể dùng exception theo policy.
- Break-glass access có MFA/dual control, named identity, scope và expiry.
- Operator và observer được chỉ định.
- Audit được bật hoặc ghi theo cơ chế dự phòng.
- Sau khi SSO phục hồi, revoke exception và xác minh credential/session cũ không còn hoạt động.
- Ghi action cải thiện identity resilience.

### 35.2. Bài học

Business urgency không tự động cho phép giảm security control. Chấp nhận exception phải thuộc Security authority, có compensating controls và điều kiện thu hồi.

## 36. Postmortem: đánh giá chất lượng quyết định

Postmortem nên hỏi:

1. Câu hỏi quyết định có được nêu rõ không?
2. Decision owner và authority có được xác định trước khi hành động?
3. Facts, assumptions và unknowns có được phân biệt?
4. Lựa chọn và trade-off có được trình bày?
5. Risk statement có mô tả tác động cụ thể?
6. Acceptance có tường minh, có scope và expiry?
7. Có người nào chấp nhận rủi ro vượt quyền?
8. Stop condition/review trigger có được theo dõi?
9. Handover có giữ nguyên decision context?
10. Có decision nào cần revoke hoặc thay thế sớm hơn?
11. Record có đủ evidence để hiểu lại sau incident?
12. Action nào giảm thời gian ra quyết định hoặc giảm residual risk?

Postmortem tập trung vào chất lượng quy trình, dữ kiện và authority. Không suy diễn động cơ hoặc đổ lỗi cho người ra quyết định khi họ đã hành động dựa trên thông tin có tại thời điểm đó.

## 37. Action sau incident

Action có thể gồm:

- Xây dựng decision-rights matrix theo service và risk class.
- Ghi rõ deputy/delegation cho business, data, security và change authority.
- Tạo mẫu decision record rút gọn cho Sev1.
- Bổ sung risk tolerance vào service runbook.
- Tạo contact tree cho authority ngoài giờ.
- Bổ sung trigger expiry/review cho temporary exception.
- Cải thiện dashboard về data recovery point hoặc service impact.
- Đào tạo IC cách đọc lại quyết định và yêu cầu explicit acceptance.
- Diễn tập tình huống authority không phản hồi hoặc bất đồng.
- Retest bằng evidence, không chỉ kiểm tra tài liệu đã cập nhật.

Mỗi action cần một owner, deadline, outcome, dependency và retest criteria.

## 38. Chỉ số đánh giá chất lượng decision records

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **Decision traceability** | Tỷ lệ quyết định trọng yếu có ID, owner và evidence | Có record không chứng minh quyết định đúng |
| **Authority completeness** | Tỷ lệ quyết định có đúng approver/delegation | Phải đối chiếu policy hiện hành |
| **Explicit acceptance rate** | Tỷ lệ risk acceptance có xác nhận tường minh | Không đặt mục tiêu chấp nhận càng nhiều càng tốt |
| **Scope/expiry completeness** | Tỷ lệ acceptance có phạm vi và thời hạn | Cần trigger thực tế |
| **Decision latency** | Thời gian từ câu hỏi đến quyết định | Không tối ưu bằng cách bỏ qua evidence |
| **Review overdue count** | Acceptance quá hạn review | Cần owner và escalation |
| **Unowned residual risk** | Rủi ro còn lại không có owner | Mục tiêu là giảm về mức được kiểm soát |
| **Revocation timeliness** | Thời gian thu hồi khi trigger xuất hiện | Cần trigger rõ và telemetry |
| **Handover decision completeness** | Quyết định còn hiệu lực được truyền đủ | Cần read-back/ACK |
| **Postmortem action retest** | Cải tiến decision process được kiểm chứng | Ticket closed chưa phải evidence |

Không dùng tỷ lệ risk acceptance cao làm KPI thành công. Một tổ chức tốt có thể từ chối nhiều risk vượt tolerance và chọn phương án an toàn hơn.

## 39. Mẫu pseudo-policy cho risk acceptance trong incident

~~~yaml
# PSEUDO-POLICY — minh họa học tập, không phải cấu hình triển khai.
incident_decisions:
  require_decision_id: true
  record_timestamp_and_timezone: true
  distinguish_facts_assumptions_unknowns: true
  require_business_impact_and_scope: true
  require_options_and_recommendation: true
  require_named_decision_owner: true
  require_authority_check: true

risk_acceptance:
  explicit_acceptance_required: true
  silence_is_not_acceptance: true
  require_risk_statement: true
  require_affected_scope: true
  require_existing_controls_and_residual_risk: true
  require_accepting_authority_and_delegation: true
  require_expiry_or_review_trigger: true
  require_owner_for_residual_risk: true
  reject_acceptance_outside_delegated_authority: true

execution:
  require_named_operator: true
  require_observer_when_policy_requires: true
  require_stop_condition: true
  require_rollback_or_forward_recovery: true
  record_change_and_verification: true

governance:
  preserve_decision_history: true
  link_decision_risk_change_and_action_records: true
  escalate_disputed_or_over_threshold_risk: true
  retest_process_improvements: true
~~~

## 40. Ma trận diễn tập ghi nhận quyết định và risk acceptance

Thực hiện bằng tabletop, simulation hoặc sandbox có phê duyệt. Không tạo mất dữ liệu, security exposure hay outage production thật để thử quy trình chấp nhận rủi ro. Mỗi scenario cần objective, authority, inject, evidence, stop condition và observer.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **DA01** | Business owner cần chọn read-only hay tiếp tục write | Ghi impact, options, authority và expiry |
| **DA02** | Replica lag vượt RPO trong regional failover | Data và Business authority đánh giá exposure |
| **DA03** | Security đề xuất tạm nới access control | Security authority, compensating controls và expiry |
| **DA04** | Dashboard stale, impact chưa rõ | Ghi unknown và không giả định acceptance |
| **DA05** | IC bị yêu cầu tự chấp nhận data loss | Escalate đúng Data/Business authority |
| **DA06** | Decision owner không phản hồi | Dùng deputy/escalation, không coi im lặng là đồng ý |
| **DA07** | Business và Data bất đồng | Tách facts, risk class và authority; ghi dissent |
| **DA08** | Change được duyệt nhưng risk chưa được chấp nhận | Giữ decision gate riêng cho risk acceptance |
| **DA09** | Risk acceptance không có expiry | Bổ sung scope, review time và revoke trigger |
| **DA10** | Operator hiểu khuyến nghị kỹ thuật là approval | Read-back approver và decision statement |
| **DA11** | Nhiều authority cần cùng phê duyệt | Ghi từng approval và điều kiện |
| **DA12** | Một risk vượt delegated threshold | Escalate; không tự hạ ngưỡng |
| **DA13** | Authority từ chối phương án | Ghi rationale và tìm lựa chọn khác |
| **DA14** | Incident yêu cầu hoãn restart để lấy evidence | Ghi defer, mitigation trong lúc chờ và checkpoint |
| **DA15** | Risk estimate thay đổi sau decision | Reopen/revoke hoặc tạo decision mới |
| **DA16** | Temporary degraded mode kéo dài qua ca | Handover acceptance, owner và expiry |
| **DA17** | Decision record chứa secret | Dùng evidence reference được bảo vệ, loại bỏ secret theo policy |
| **DA18** | Hai timezone hiểu sai expiry | Lưu UTC và timezone rõ ràng |
| **DA19** | Người tham gia bridge bị hiểu là approver | Xác nhận authority và explicit response |
| **DA20** | Quyết định được đưa ra qua voice call | Scribe đọc lại và lưu xác nhận |
| **DA21** | Business chấp nhận downtime nhưng Security chưa duyệt exception | Không thực hiện phần security-sensitive |
| **DA22** | Risk acceptance không xác định affected tenant | Bổ sung scope trước khi quyết định |
| **DA23** | Một decision bị sửa lịch sử sau incident | Giữ audit trail và tạo revision/new decision |
| **DA24** | Handover bỏ sót residual risk | Read-back decision ID, trigger và owner |
| **DA25** | Mitigation không hiệu quả nhưng acceptance vẫn active | Revoke/review theo stop condition |
| **DA26** | Customer impact tăng vượt tolerance | Escalate và yêu cầu decision mới |
| **DA27** | Business owner đề nghị bỏ audit để nhanh hơn | Giữ audit hoặc dùng emergency record đã duyệt |
| **DA28** | Legal/privacy notification chưa rõ | Gọi đúng authority, không tự kết luận nghĩa vụ |
| **DA29** | Rủi ro tài chính và availability xung đột | So sánh options theo risk appetite và business impact |
| **DA30** | Decision log và change record mâu thuẫn | Đối chiếu ID/timestamp, chỉ định source of truth |
| **DA31** | Operator thực hiện khác scope được duyệt | Dừng, đánh giá impact và ghi change deviation |
| **DA32** | Acceptance hết hạn nhưng service vẫn degraded | Escalate, renew đúng authority hoặc revoke |
| **DA33** | Risk owner thay đổi trong incident | Chuyển ownership có ACK và cập nhật record |
| **DA34** | Không định lượng được data loss exposure | Ghi UNKNOWN, nêu uncertainty và yêu cầu authority đánh giá |
| **DA35** | Một exception được dùng cho nhiều service | Tách scope và approval theo service/principal |
| **DA36** | Stakeholder nhận status update khác decision log | Đồng bộ facts, version và next update |
| **DA37** | Postmortem phát hiện decision thiếu rationale | Cải thiện template, coaching và retest |
| **DA38** | Risk đã giảm nhưng exception chưa được gỡ | Revoke, verify control restored và lưu evidence |
| **DA39** | Authority ủy quyền cho deputy | Xác minh delegation, phạm vi và thời hạn |
| **DA40** | Nhiều risk acceptance cùng tồn tại | Tổng hợp cumulative/blast-radius risk và escalate |
| **DA41** | Một acceptance không còn phù hợp sau provider update | Review assumptions và tạo decision mới |
| **DA42** | Business yêu cầu tiếp tục service dù data integrity unknown | Data authority đánh giá, business nhận thông tin uncertainty |
| **DA43** | Incident executive ra quyết định khẩn cấp | Ghi delegation, rationale, scope và review |
| **DA44** | Risk acceptance không có residual-risk owner | Chưa đóng record cho tới khi có owner |
| **DA45** | Retest quy trình decision record | Evidence cho thấy authority, scope, expiry và handover đầy đủ |

### 40.1. Bằng chứng phải lưu

- Scenario ID, objective, service và environment.
- Decision ID, incident ID, timestamp/timezone.
- Facts, assumptions, unknowns và evidence source.
- Options, recommendation và dissenting view.
- Decision owner, approvers, delegation và explicit response.
- Risk statement, impact, scope, controls và residual risk.
- Operator, observer, change ID, stop condition và outcome.
- Expiry, review trigger, revoke/renew result.
- Handover ACK, action owner, due date và retest evidence.

## 41. Bài thực hành tổng hợp

### 41.1. Tình huống

Một dịch vụ thanh toán gặp lỗi write tại Region A. Region B có thể tiếp nhận traffic nhưng database replica có lag. RTO sắp vượt. Business owner muốn duy trì thanh toán ở B; Data authority chưa xác nhận commit cuối cùng; Security team phát hiện credential của một worker có thể đã bị lộ. Dữ liệu giả định:

- External synthetic xác nhận checkout ở A thất bại.
- Read path tại A vẫn hoạt động một phần.
- Replica B báo lag 75 giây; RPO policy của capability là 30 giây.
- Chưa có bằng chứng source writer đã được fence.
- Một queue consumer tại A chưa xác nhận dừng.
- Worker credential có scope tới payment queue; audit đang được kiểm tra.
- IC, Business owner, Data authority, Security authority, Infrastructure và Change authority đã tham gia.

### 41.2. Câu hỏi

1. Có thể ghi “Business chấp nhận failover” ngay không?
2. Những facts và unknowns nào cần ghi trước khi quyết định?
3. Ai đánh giá RPO exposure và ai chấp nhận tác động nghiệp vụ?
4. Có thể promote B khi source writer chưa fence không?
5. Credential exposure làm thay đổi risk decision thế nào?
6. Có cần tách security decision khỏi data/business decision không?
7. Nếu authority không phản hồi trước RTO, IC nên làm gì?
8. Decision record cần scope và expiry nào?
9. Ai thực hiện và ai xác minh?
10. Điều kiện nào buộc revoke hoặc review acceptance?
11. Viết một status update nội bộ ngắn.
12. Chọn ít nhất năm scenario DA để retest.

### 41.3. Gợi ý trả lời

**1.** Chưa. Business owner cần được cung cấp recovery point, data uncertainty, writer/fencing status và security exposure; Data/Security authority phải đánh giá phần thuộc chuyên môn và policy.

**2.** Ghi user impact, replica lag và độ mới của metric, recovery point chưa xác nhận, source writer state unknown, queue consumer state, credential scope và audit evidence.

**3.** Data authority xác nhận recovery point/consistency; Business authority quyết định chấp nhận impact nghiệp vụ theo delegation; các authority khác tham gia theo risk class.

**4.** Không. Cần fencing hoặc bằng chứng cơ chế ownership ngăn source tiếp tục ghi trước promotion.

**5.** Credential có thể truy cập payment queue, vì vậy phải xác định revoke/rotate, workload impact, message processing và evidence preservation. Security authority quyết định containment/exception.

**6.** Có. Quyết định failover/data risk, business degraded mode và credential/security containment có thể liên quan nhưng cần authority và record riêng.

**7.** Dùng deputy/escalation tree, ghi PENDING/BLOCKED, duy trì safe default theo policy, nêu deadline và không coi im lặng là acceptance.

**8.** Ghi service, region, tenant/data class, chức năng, thời điểm bắt đầu, review/expiry, trigger revoke và residual risk owner.

**9.** Operator được chỉ định thực hiện; observer/technical lead xác minh; IC điều phối và ghi nhận; authority phê duyệt quyết định thuộc phạm vi của họ.

**10.** Writer ambiguity, lag tăng, data integrity alert, credential compromise được xác nhận, scope mở rộng, expiry hoặc mitigation không đạt.

**11.** Ví dụ: “Checkout tại Region A đang thất bại. Region B có replica lag 75 giây so với RPO policy 30 giây; Data authority chưa xác nhận recovery point và source writer chưa được chứng minh đã fence. Security đang đánh giá credential worker có thể ảnh hưởng payment queue. Chưa có phê duyệt promote writer hoặc chấp nhận exposure. IC đang escalte các authority và giữ phương án an toàn theo runbook; cập nhật tiếp theo lúc ...”

**12.** Ví dụ DA02, DA05, DA06, DA11, DA15, DA34, DA42 và DA45.

### 41.4. Tiêu chí đạt

Người học đạt khi:

- Không coi mong muốn của business là acceptance hợp lệ nếu thiếu evidence/authority.
- Tách data, security và business risk.
- Ghi unknowns, scope, residual risk và trigger.
- Không mở writer mới khi source chưa fence.
- Dùng deputy/escalation nếu decision owner vắng mặt.
- Ghi explicit acceptance, operator, observer và expiry.
- Duy trì communication nhất quán với decision log.

## 42. Checklist trực vận hành

### Trước khi quyết định

- [ ] Câu hỏi và deadline được nêu rõ.
- [ ] User/business impact và phạm vi được xác minh.
- [ ] Facts, assumptions, unknowns và confidence được tách.
- [ ] Lựa chọn, lợi ích, trade-off và hậu quả nếu defer được ghi.
- [ ] Rủi ro theo data, security, privacy, compliance và availability được xem xét.
- [ ] Technical recommendation có người chịu trách nhiệm và evidence.

### Authority và acceptance

- [ ] Decision owner được xác định.
- [ ] Authority/delegation đúng loại rủi ro và threshold.
- [ ] Approvals chuyên môn được ghi riêng khi cần.
- [ ] Acceptance tường minh; không suy từ im lặng hoặc sự hiện diện.
- [ ] Risk statement, scope, controls và residual risk rõ.
- [ ] Risk owner được chỉ định.
- [ ] Expiry/review time và revoke trigger được ghi.

### Thực hiện và truyền thông

- [ ] Operator và observer được chỉ định.
- [ ] Change/decision ID liên kết đúng.
- [ ] Stop condition và rollback/forward recovery rõ.
- [ ] Decision được truyền tới audience phù hợp.
- [ ] Timestamp/timezone và next update được ghi.
- [ ] Secret/PII không cần thiết không xuất hiện trong record.
- [ ] Handover có read-back/ACK và acceptance còn hiệu lực.

### Sau quyết định

- [ ] Outcome được xác minh riêng với acceptance.
- [ ] Residual risk được theo dõi.
- [ ] Acceptance được review, revoke, renew hoặc expire đúng hạn.
- [ ] Decision history và audit trail được giữ.
- [ ] Action có owner, deadline và retest.
- [ ] Postmortem đánh giá facts, authority và decision process không đổ lỗi.

## Tổng kết

Ghi nhận quyết định nghiệp vụ và chấp nhận rủi ro là một phần cốt lõi của Incident Management. Trong incident, nhóm cần phân biệt khuyến nghị kỹ thuật, quyết định vận hành, phê duyệt thay đổi và quyền chấp nhận tác động nghiệp vụ. IC điều phối và giữ decision log; business, data, security, privacy/legal và change authorities quyết định trong phạm vi được ủy quyền; operator thực hiện và observer xác minh.

Một decision record đáng tin cậy chứa **bối cảnh, impact, facts, assumptions, unknowns, options, recommendation, decision owner, authority, risk statement, scope, controls, residual risk, expiry/review, operator, verification và communication**. Acceptance phải tường minh, có hiểu biết, đúng thẩm quyền và có giới hạn. Im lặng không phải đồng ý; approval không thay thế evidence; acceptance không đồng nghĩa recovery. Quyết định tạm thời phải có owner, trigger và thời điểm xem lại, sau đó được chuyển thành action và retest.
