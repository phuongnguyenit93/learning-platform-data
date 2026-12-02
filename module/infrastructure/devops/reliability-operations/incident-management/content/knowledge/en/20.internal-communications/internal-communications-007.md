# Điều phối yêu cầu từ lãnh đạo mà không làm gián đoạn nhóm xử lý

Trong một sự cố nghiêm trọng, lãnh đạo cần biết mức độ ảnh hưởng, rủi ro kinh doanh, lựa chọn đang được cân nhắc và quyết định nào cần họ phê duyệt. Cùng lúc đó, nhóm kỹ thuật phải đọc log, kiểm tra giả thuyết, triển khai mitigation và xác minh phục hồi. Nếu nhiều lãnh đạo nhắn trực tiếp cho nhiều kỹ sư, yêu cầu có thể trùng lặp, ưu tiên thay đổi liên tục, kỹ sư phải viết lại cùng một báo cáo nhiều lần và những người đang xử lý bị kéo khỏi công việc quan trọng.

Ngược lại, nếu nhóm ứng cứu không có cách tiếp nhận yêu cầu từ lãnh đạo, quyết định về mức chấp nhận rủi ro, thông báo khách hàng, chi phí hoặc phương án kinh doanh có thể bị chậm. Điều phối tốt cần giữ cả hai nhu cầu: lãnh đạo có thông tin và quyền quyết định đúng lúc; responders có một kênh làm việc rõ ràng, ít gián đoạn và không bị giao những nhiệm vụ mâu thuẫn.

**Mục tiêu không phải ngăn lãnh đạo tham gia. Mục tiêu là đưa yêu cầu đến đúng vai trò, đúng thời điểm và đúng cấp quyết định, trong khi Incident Commander duy trì một bức tranh sự cố thống nhất.** Một đầu mối liên lạc lãnh đạo, một luồng tiếp nhận yêu cầu và một nhịp cập nhật có cấu trúc giúp giảm nhiễu mà vẫn bảo đảm minh bạch.

Bài thuộc chương **Truyền thông nội bộ** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **điều phối yêu cầu từ lãnh đạo mà không làm gián đoạn nhóm xử lý** trong suốt incident lifecycle.

> **Nguyên tắc vận hành:** Lãnh đạo cần một đầu mối để hỏi, nhận cập nhật và đưa ra quyết định thuộc thẩm quyền. Nhóm ứng cứu cần một luồng yêu cầu có phân loại và người chịu trách nhiệm. IC điều phối response; Executive Liaison điều phối thông tin và yêu cầu; người có thẩm quyền nghiệp vụ/pháp lý/an ninh quyết định trong phạm vi của họ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao yêu cầu từ nhiều lãnh đạo có thể làm gián đoạn incident response và tăng rủi ro quyết định.
2. Thiết lập vai trò Executive Liaison/Leadership Liaison và ranh giới với Incident Commander.
3. Tiếp nhận, ghi nhận, phân loại và ưu tiên yêu cầu theo urgency, impact và decision deadline.
4. Phân biệt yêu cầu thông tin, yêu cầu điều tra, quyết định kinh doanh, phê duyệt thay đổi và chỉ đạo có nguy cơ xung đột.
5. Chuyển yêu cầu tới đúng owner mà không giao trực tiếp task cho responder ngoài Incident Command.
6. Thiết kế executive update ngắn gọn, nhất quán, có facts, impact, actions, risks, decisions và next update.
7. Xử lý yêu cầu khẩn cấp, yêu cầu vượt thẩm quyền, thông tin chưa xác minh và nhiều chỉ đạo mâu thuẫn.
8. Bảo vệ tập trung của responders bằng batching, liaison, update cadence và structured intake.
9. Duy trì audit trail cho yêu cầu, quyết định, approver, deadline và kết quả.
10. Thực hành qua tình huống, template, Game Day và postmortem không đổ lỗi.

## 1. Vì sao cần điều phối yêu cầu từ lãnh đạo?

Trong incident SEV cao, lãnh đạo có thể đồng thời yêu cầu:
- báo cáo tình hình ngay;
- ước lượng thời gian khôi phục;
- xác định số khách hàng và doanh thu bị ảnh hưởng;
- giải thích nguyên nhân;
- đề xuất phương án giảm thiểu;
- quyết định có tắt tính năng hoặc dừng giao dịch;
- chuẩn bị thông báo khách hàng/đối tác;
- xác định nghĩa vụ pháp lý hoặc hợp đồng;
- cung cấp người phát ngôn;
- đánh giá liệu có cần kích hoạt business continuity.

Từng yêu cầu đều có thể hợp lý. Vấn đề xuất hiện khi chúng đến qua nhiều kênh, không có thứ tự ưu tiên, thiếu người chịu trách nhiệm hoặc yêu cầu responder trả lời ngay khi họ đang thực hiện một thao tác có rủi ro.

### Chi phí của việc ngắt quãng

- Kỹ sư rời khỏi luồng điều tra, mất context và cần thời gian quay lại.
- Nhiều người cùng truy vấn một nguồn dữ liệu, tăng tải hệ thống hoặc tạo kết quả khác nhau.
- Một câu hỏi được trả lời nhiều lần với các mốc và số liệu không nhất quán.
- Task bị giao ngoài IC, gây xung đột ưu tiên và thay đổi không được kiểm soát.
- Lãnh đạo nhận ETA suy đoán hoặc kết luận root cause quá sớm.
- Quyết định quan trọng không được ghi lại, khó audit sau incident.
- Responders bỏ qua cảnh báo hoặc thao tác kỹ thuật vì phải viết status liên tục.

Điều phối không làm giảm minh bạch. Nó làm cho thông tin đi qua một luồng có owner, thời điểm và mức độ xác minh rõ ràng.

## 2. Mô hình một đầu mối liên lạc lãnh đạo

Trong incident có nhiều stakeholder cấp cao, IC có thể chỉ định một **Executive Liaison** hoặc **Leadership Liaison**. Vai trò này là đầu mối hai chiều giữa Incident Command và nhóm lãnh đạo.

~~~mermaid
flowchart TD
    L["Lãnh đạo / Executive Stakeholders"] --> E["Executive Liaison"]
    E -->|Câu hỏi, yêu cầu, quyết định cần duyệt| I["Incident Commander"]
    I -->|Facts, risks, choices, next update| E
    I --> T["Technical Lead / Response Teams"]
    T -->|Evidence và trạng thái kỹ thuật| I
    I --> B["Business / Security / Legal / Comms Owners"]
    B -->|Đánh giá và quyết định theo thẩm quyền| I
    E -->|Executive brief thống nhất| L
~~~

### Mục đích của một đầu mối

- Lãnh đạo biết hỏi ai và khi nào có cập nhật tiếp theo.
- IC không phải trả lời cùng một câu hỏi qua nhiều kênh.
- Technical Lead không phải liên tục rời công việc để viết executive summary.
- Yêu cầu được ghi lại và phân loại trước khi giao owner.
- Quyết định cần lãnh đạo phê duyệt được trình bày có lựa chọn, rủi ro và deadline.
- Thông tin không chắc chắn được gắn nhãn rõ, không biến thành sự thật qua nhiều lần chuyển tiếp.

### Khi nào cần chỉ định?

Nên cân nhắc khi:
- incident SEV-1/SEV-2 hoặc có tác động khách hàng/kinh doanh lớn;
- nhiều executive stakeholder tham gia;
- có nhiều yêu cầu đến từ chat, điện thoại, email và bridge;
- cần quyết định về business continuity, customer communication, risk acceptance hoặc chi phí;
- IC đang phải vừa điều phối response vừa trả lời lãnh đạo;
- thông tin nhạy cảm cần được chuyển qua kênh giới hạn.

Với incident nhỏ, IC có thể kiêm vai trò này. Khi số lượng stakeholder hoặc request tăng, tách vai trò giúp giảm tải.

## 3. Ranh giới trách nhiệm: IC, Executive Liaison và lãnh đạo

| Vai trò | Trách nhiệm chính | Không nên tự ý làm |
| --- | --- | --- |
| **Incident Commander (IC)** | Ưu tiên response, phân vai, điều phối kỹ thuật/kinh doanh, quản lý incident state và quyết định chiến thuật trong phạm vi được giao. | Để nhiều kênh bên ngoài thay đổi task trực tiếp của responders. |
| **Executive Liaison** | Nhận yêu cầu, làm rõ, phân loại, tổng hợp, chuyển IC/owner, chuẩn bị brief và theo dõi phản hồi. | Tự quyết định kỹ thuật hoặc hứa ETA khi chưa có xác nhận. |
| **Technical Lead (TL)** | Dẫn điều tra, đánh giá rủi ro kỹ thuật, đề xuất mitigation và xác minh recovery. | Nhận chỉ đạo kỹ thuật mâu thuẫn qua DM mà không báo IC. |
| **Business Owner** | Xác định impact, ưu tiên nghiệp vụ, chấp nhận lựa chọn thuộc business authority và xác nhận outcome. | Thay đổi trực tiếp cấu hình production ngoài change/incident control. |
| **Security/Legal/Privacy Owner** | Đánh giá security, disclosure, regulatory và legal obligations theo quyền hạn. | Chia sẻ thông tin nhạy cảm rộng hơn phạm vi được phép. |
| **Communications Lead** | Soạn và phát hành thông tin tới audience được giao, phối hợp phê duyệt. | Tự công bố nguyên nhân/ETA chưa xác minh. |
| **Executive Sponsor** | Đưa ra quyết định thuộc thẩm quyền, phân bổ nguồn lực, xử lý xung đột ưu tiên. | Giao task trực tiếp cho responder làm phá vỡ command structure. |
| **Scribe** | Ghi timeline, request, decision, approver, owner, deadline và outcome. | Thay đổi lịch sử hoặc biến hypothesis thành fact. |

### Quyền quyết định không bị xóa bởi vai trò liaison

Lãnh đạo vẫn có quyền đưa ra quyết định thuộc thẩm quyền của họ, chẳng hạn:
- chấp nhận một mức gián đoạn kinh doanh đã được trình bày;
- phê duyệt phương án customer communication;
- kích hoạt business continuity;
- phân bổ nhân lực hoặc vendor support;
- phê duyệt chi phí khẩn cấp theo policy;
- quyết định risk appetite hoặc dừng một hoạt động kinh doanh.

Executive Liaison bảo đảm quyết định được đưa đến đúng người, có context và được ghi lại. IC chuyển quyết định đó thành response plan phù hợp.

## 4. Phân loại yêu cầu trước khi giao việc

Không phải yêu cầu nào cũng cần responder hành động ngay. Executive Liaison nên phân loại theo loại công việc và deadline.

| Loại yêu cầu | Ví dụ | Owner tiếp nhận |
| --- | --- | --- |
| **Information request** | Hiện trạng, phạm vi, severity, khách hàng ảnh hưởng. | Liaison tổng hợp từ IC/owner. |
| **Technical investigation** | Kiểm tra database, deploy, network hoặc dependency. | IC/TL giao cho SME. |
| **Business impact** | Giao dịch lỗi, doanh thu, backlog, SLA. | Business/Data/Finance Owner. |
| **Decision request** | Tắt feature, dừng nhận đơn, chuyển degraded mode. | IC + Business Owner/approver. |
| **Approval request** | Emergency change, spend, vendor escalation. | Approver theo policy. |
| **External communication** | Customer, partner, regulator hoặc media update. | Communications + Legal/Security khi cần. |
| **Resource request** | Thêm SME, vendor hoặc capacity. | IC/Executive Sponsor. |
| **Root-cause request** | Vì sao xảy ra, ai chịu trách nhiệm. | TL điều tra; postmortem sau incident. |
| **Status cadence request** | Cập nhật mỗi 15 phút. | IC/Liaison thống nhất nhịp. |

Một câu hỏi “đã xong chưa?” có thể cần một câu trả lời ngắn. Một yêu cầu “hãy tắt tất cả giao dịch ngay” cần đánh giá impact, approval, blast radius và phương án thay thế. Phân loại trước khi giao việc giúp tránh biến mọi câu hỏi thành một task kỹ thuật khẩn cấp.

## 5. Ma trận ưu tiên yêu cầu lãnh đạo

Đặt ưu tiên theo **urgency, impact, decision deadline và risk nếu trì hoãn**.

| Mức | Tiêu chí | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **P0 — Immediate** | Có nguy cơ an toàn, security/data exposure, mất dữ liệu tiếp diễn hoặc quyết định có deadline ngay. | Security cần cô lập một credential; quyết định dừng giao dịch để tránh charge sai. | Liaison báo IC ngay; gọi đúng Security/Business/Legal Owner; không chờ batch update. |
| **P1 — Time-critical** | Quyết định trong thời gian ngắn ảnh hưởng mitigation, customer impact hoặc continuity. | Chọn degraded mode hay tắt một feature; phê duyệt vendor escalation. | Gửi IC/approver với lựa chọn, rủi ro và decision deadline cụ thể. |
| **P2 — Scheduled** | Cần thông tin cho executive checkpoint tiếp theo, không thay đổi hành động tức thời. | Số lượng user bị ảnh hưởng, xu hướng backlog, update status. | Gom vào executive brief kế tiếp. |
| **P3 — Follow-up** | Điều tra chi tiết hoặc phân tích không cần interrupt response. | Timeline đầy đủ, root cause, chi phí chính xác, action plan dài hạn. | Ghi request và giao owner sau mitigation/incident. |

P0/P1 không phải nhãn để tạo áp lực. Chỉ dùng khi có lý do và deadline cụ thể. Nếu một yêu cầu không rõ deadline, liaison hỏi lại: “Quyết định này cần trước thời điểm nào, và điều gì sẽ xảy ra nếu chờ checkpoint tiếp theo?”

### Quy tắc ưu tiên

- Rủi ro đang tiếp diễn được ưu tiên hơn báo cáo lịch sử.
- Quyết định có thể làm giảm tác động ngay được ưu tiên hơn phân tích nguyên nhân chưa cần thiết.
- Yêu cầu có thẩm quyền pháp lý/security không được trì hoãn chỉ vì lịch cập nhật.
- Yêu cầu thông tin trùng lặp được trả bằng brief hiện có.
- Nếu yêu cầu xung đột với response plan, chuyển IC để giải quyết, không tự chọn bên.

## 6. Luồng tiếp nhận yêu cầu

~~~mermaid
flowchart TD
    A["Executive request received"] --> B["Log request and requester"]
    B --> C["Clarify outcome and deadline"]
    C --> D["Classify type / urgency / authority"]
    D --> E{"Immediate risk or decision?"}
    E -->|Yes| F["Escalate to IC and authorized owner now"]
    E -->|No| G["Queue for next executive checkpoint"]
    F --> H["Decision / task assigned"]
    G --> H
    H --> I["Track owner, due time, status"]
    I --> J["Verify answer or decision"]
    J --> K["Respond through liaison"]
    K --> L["Record outcome in incident log"]
~~~

### Thông tin cần ghi khi nhận request

- Request ID;
- thời điểm nhận và kênh;
- requester và audience;
- câu hỏi/yêu cầu nguyên văn hoặc tóm tắt trung tính;
- loại request;
- urgency/impact;
- decision deadline;
- thông tin cần có để trả lời;
- owner tiếp nhận;
- IC/approver liên quan;
- trạng thái;
- câu trả lời/decision;
- thời điểm phản hồi và reference.

Không yêu cầu responder tự nhập đầy đủ mọi trường khi đang xử lý. Liaison hoặc Scribe ghi lại để bảo vệ thời gian của nhóm kỹ thuật.

## 7. Một kênh tiếp nhận không có nghĩa là chỉ được dùng một công cụ

Có thể có executive bridge, incident channel, hotline hoặc một liaison mailbox. Điều quan trọng là mọi yêu cầu được đưa về cùng một request log và có owner.

### Quy tắc kênh

- Chỉ định một kênh chính cho executive requests.
- Công bố tên/role của Executive Liaison và backup.
- Ghi request từ điện thoại hoặc hallway conversation vào log ngay sau đó.
- Nếu lãnh đạo liên hệ trực tiếp responder, responder có thể xác nhận đã nhận tin rồi chuyển liaison/IC; không cần tranh luận về quy trình trong DM.
- Với P0, gọi trực tiếp IC/owner ngay, sau đó cập nhật log.
- Không dùng kênh công khai rộng cho security/legal/HR/privacy-sensitive information.
- Không gửi credential, customer PII hoặc raw evidence nhạy cảm vào executive update.

### Câu trả lời ngắn khi bị hỏi trực tiếp

“Đã nhận yêu cầu. Tôi đang chuyển tới Executive Liaison/IC để kiểm tra owner và deadline, rồi sẽ phản hồi qua kênh incident thống nhất. Nếu có nguy cơ tức thời, tôi sẽ gọi IC ngay.”

Câu này xác nhận tiếp nhận mà không hứa kết quả hoặc để responder rời khỏi task đang làm.

## 8. Executive Liaison: cách làm việc trong incident

### Trước checkpoint

1. Đọc incident status, severity và impact đã xác minh.
2. Thu các facts mới từ IC/TL/Business Owner.
3. Kiểm tra request log và những quyết định đang chờ.
4. Xác định câu hỏi nào đã được trả lời, câu hỏi nào cần owner.
5. Chuẩn bị executive brief ngắn, ghi rõ unknowns.
6. Đưa các decision request có deadline lên đầu.
7. Kiểm tra audience và quyền xem.

### Trong checkpoint

- Nêu impact và trạng thái hiện tại trước.
- Tách facts, hypotheses và unknowns.
- Nêu mitigation đang làm và bằng chứng hiệu quả.
- Trình bày rủi ro/decision cần lãnh đạo.
- Ghi rõ người quyết định và deadline.
- Không yêu cầu TL lặp lại toàn bộ điều tra nếu brief đã có.
- Chuyển câu hỏi kỹ thuật chi tiết về IC/TL theo kênh có cấu trúc.

### Sau checkpoint

- Ghi lại quyết định, approver, thời điểm và điều kiện.
- Chuyển quyết định tới IC/owner.
- Xác nhận người nhận đã hiểu đúng.
- Gửi recap thống nhất.
- Cập nhật request log và next update time.
- Theo dõi những request chưa giải quyết.

## 9. Executive update: facts, impact, actions, risks, decisions

Một executive update nên đủ ngắn để đọc nhanh nhưng đủ cấu trúc để hỗ trợ quyết định.

### Cấu trúc đề xuất

1. **Status/severity:** đang điều tra, mitigating, monitoring hay recovered.
2. **Impact:** dịch vụ, người dùng, vùng, nghiệp vụ và thời gian.
3. **Facts:** điều đã xác minh.
4. **Actions:** đang thực hiện và owner.
5. **Risks/unknowns:** điều chưa rõ hoặc có thể làm tình hình xấu hơn.
6. **Decision needed:** lựa chọn, approver và deadline.
7. **Next update:** thời điểm cập nhật tiếp theo.

### Mẫu executive brief

~~~text
INC-701 | SEV-1 | 14:20 ICT | STATUS: MITIGATING

Impact
- Checkout ở region A có tỷ lệ giao dịch thất bại tăng.
- Region B vẫn phục vụ; phạm vi khách hàng đang được xác minh.

Verified facts
- Lỗi bắt đầu sau khi dependency payment timeout tăng.
- Chưa xác nhận root cause cuối cùng.

Actions
- TL đang giảm concurrency và theo dõi provider health.
- Business Owner đang xác định giao dịch pending.

Risks / unknowns
- Retry có thể tạo duplicate nếu trạng thái provider chưa rõ.
- ETA khôi phục chưa đủ cơ sở để công bố.

Decision needed
- Cần Business Owner xác nhận có bật degraded checkout mode không.
- Deadline quyết định: 14:30 ICT.

Next update
- 14:35 ICT hoặc sớm hơn nếu impact thay đổi.
~~~

Không đưa quá nhiều log line, hostnames hoặc stack trace vào brief. Executive cần tác động, lựa chọn và quyết định; kỹ thuật chi tiết nằm trong incident record có quyền truy cập phù hợp.

## 10. Trả lời yêu cầu ETA mà không tạo cam kết giả

Lãnh đạo thường cần biết “bao lâu nữa?”. Khi chưa đủ bằng chứng, không đưa một con số tùy ý.

### Ba dạng ETA

- **Verified ETA:** có cơ sở, assumptions và confidence được nêu.
- **Working estimate:** ước lượng phục vụ điều phối nội bộ, có khoảng và điều kiện.
- **No reliable ETA yet:** chưa có đủ thông tin để đưa ra ước lượng đáng tin.

### Cách trả lời

“Hiện chưa có ETA khôi phục đáng tin cậy. Đội đang kiểm tra dependency và trạng thái giao dịch pending. Chúng tôi sẽ cập nhật sau checkpoint 14:35 hoặc sớm hơn nếu có thay đổi ảnh hưởng đến lựa chọn mitigation.”

Nếu có estimate:
- nêu range thay vì điểm giả chính xác;
- ghi assumptions;
- phân biệt service restore và business reconciliation;
- xác định owner cập nhật;
- đặt thời điểm đánh giá lại.

Không biến một estimate nội bộ thành cam kết khách hàng nếu chưa qua Comms/Business approval.

## 11. Yêu cầu root cause trong khi incident còn mở

Lãnh đạo có thể muốn biết “vì sao xảy ra?” ngay lập tức. Trong response, cần phân biệt:
- known facts;
- current hypothesis;
- contributing factors;
- confirmed root cause;
- long-term corrective action.

### Cách phản hồi

“Hiện đã xác minh lỗi tăng sau thay đổi X và dependency Y có latency cao. Đây là mối liên hệ đang điều tra, chưa đủ bằng chứng kết luận nguyên nhân gốc. TL đang kiểm tra log và dependency path; phân tích nguyên nhân đầy đủ sẽ được tổng hợp trong postmortem.”

Không suy đoán cá nhân, nhóm hoặc vendor là nguyên nhân. Không hứa root cause trong vài phút nếu cần phân tích sâu. Nếu lãnh đạo cần quyết định ngay, trình bày các facts/risk đủ cho quyết định mà không cần chờ root cause cuối cùng.

## 12. Decision brief: trình bày lựa chọn để lãnh đạo quyết định

Một decision request nên có:
- câu hỏi quyết định;
- decision owner/approver;
- deadline;
- lựa chọn khả thi;
- tác động và rủi ro mỗi lựa chọn;
- khuyến nghị của IC/TL/Business Owner;
- điều kiện rollback/stop;
- thông tin chưa chắc chắn.

### Ví dụ

~~~text
DEC-701-02 | Decision deadline 14:30 ICT

Question
Có bật degraded checkout mode tại region A không?

Option A — Keep current flow
- Ưu: không thay đổi hành trình.
- Rủi ro: retry/pending transactions tiếp tục tăng nếu provider chậm.

Option B — Disable payment method X tạm thời
- Ưu: giảm request tới dependency đang lỗi.
- Rủi ro: một nhóm khách hàng không dùng được phương thức này.
- Rollback: bật lại sau khi provider ổn và synthetic pass.

Recommendation
TL đề xuất Option B; Business Owner đánh giá tác động khách hàng.

Approver
Business Owner theo emergency decision policy.

Decision needed by
14:30 ICT để tránh backlog tiếp tục tăng.
~~~

Liaison không tự chọn option thay approver. IC có thể đề xuất và điều phối thực hiện sau khi quyết định được ghi nhận.

## 13. Xử lý nhiều chỉ đạo mâu thuẫn

Ví dụ:
- CEO yêu cầu giữ dịch vụ online bằng mọi giá.
- CFO yêu cầu dừng giao dịch để tránh charge trùng.
- CTO yêu cầu rollback.
- Security yêu cầu cô lập một integration.

Không chuyển nguyên văn từng chỉ đạo xuống responder như các task độc lập.

### Quy trình giải quyết

1. Ghi từng yêu cầu và requester.
2. Xác định quyền quyết định của từng người theo policy.
3. Làm rõ mục tiêu và rủi ro họ đang bảo vệ.
4. IC/TL đưa ra trạng thái kỹ thuật và lựa chọn.
5. Business/Security/Finance/Legal owner đánh giá trong phạm vi chuyên môn.
6. IC đưa conflict lên đúng decision forum hoặc Executive Sponsor.
7. Ghi quyết định cuối, approver, rationale và điều kiện.
8. Chuyển một chỉ đạo thống nhất tới response team.
9. Nếu có bất đồng chưa giải quyết, ghi rõ và escalates; không giả vờ đã có consensus.

### Không đánh đổi an toàn hoặc compliance bằng sự đồng thuận giả

Nếu một chỉ đạo có nguy cơ vi phạm policy, gây mất dữ liệu hoặc tăng security exposure, chuyển đúng Security/Legal/authorized approver. Responder không tự thực hiện chỉ vì người yêu cầu có chức danh cao.

## 14. Bảo vệ thời gian tập trung của responders

### Kỹ thuật giảm gián đoạn

- Dùng Executive Liaison để gom câu hỏi.
- Batch các câu hỏi không khẩn vào checkpoint kế tiếp.
- Cho phép P0/P1 interrupt theo tiêu chí rõ.
- Giao một responder/liaison chuyên cập nhật nếu staffing cho phép.
- Dùng dashboard/brief có nguồn thay vì yêu cầu TL viết báo cáo lặp lại.
- Đặt quiet channel cho technical work và executive channel cho summary/decision.
- Chỉ gọi SME khi có câu hỏi cụ thể thuộc chuyên môn.
- Ghi request để responder không phải nhớ mọi lời nhắn.
- Dùng một incident timeline thống nhất.

### Protected focus block

IC có thể xác định khoảng thời gian responders tập trung vào task rủi ro cao. Trong khoảng đó:
- liaison tiếp nhận và phân loại request;
- P0 được chuyển ngay;
- P1 cần decision deadline được báo IC;
- P2/P3 gom cho checkpoint;
- responder được gọi khi owner cần cung cấp evidence hoặc quyết định kỹ thuật.

Không dùng protected focus để chặn thông tin an toàn, security, data loss hoặc business decision khẩn cấp.

## 15. Khi lãnh đạo muốn nói chuyện trực tiếp với kỹ sư

Có thể có lúc executive cần nghe trực tiếp từ SME. Điều này không sai, nhưng cần giới hạn và điều phối.

### Cách tổ chức

- IC xác định đúng SME và mục tiêu cuộc trao đổi.
- Liaison gửi trước câu hỏi và facts đã có.
- Chỉ mời SME cần thiết, không kéo cả response team.
- Chỉ định thời lượng hoặc checkpoint.
- IC/TL vẫn giữ quyền phân công và điều phối response.
- Scribe ghi quyết định/action có ảnh hưởng tới incident.
- Sau cuộc trao đổi, liaison gửi recap và đưa request còn lại về log.

Nếu executive gọi trực tiếp kỹ sư trong lúc đang thao tác production, kỹ sư có thể trả lời ngắn: “Tôi đang thực hiện bước ứng cứu có kiểm soát; Executive Liaison/IC sẽ cung cấp trạng thái và sắp xếp trao đổi kỹ thuật ngay khi an toàn.”

## 16. Request log và decision log

Request log và decision log có mục đích khác nhau:
- Request log theo dõi câu hỏi/yêu cầu từ khi nhận tới khi phản hồi.
- Decision log ghi quyết định có tác động tới incident, người có thẩm quyền và điều kiện thực hiện.

### Request log mẫu

| ID | Received | Requester | Request | Priority | Owner | Due | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | 14:05 | CEO Office | Current impact and next update | P2 | Liaison | 14:20 | Answered |
| R-02 | 14:08 | CFO | Estimate pending transactions | P1 | Finance/Data | 14:30 | In progress |
| R-03 | 14:10 | CTO | Evaluate rollback risk | P1 | TL | 14:25 | In progress |
| R-04 | 14:12 | Security | Confirm possible credential exposure | P0 | Security Owner | Immediate | Escalated |

### Decision log mẫu

~~~yaml
decision_id: "DEC-701-02"
incident_id: "INC-701"
question: "Temporarily disable payment method X in region A?"
requested_by: "Incident Commander"
decision_owner: "Business Owner"
approver: "Authorized Business Approver"
deadline: "2026-12-01T14:30:00+07:00"
options:
  - "Keep current flow with bounded retry"
  - "Disable payment method X temporarily"
recommendation: "Disable method X after pending transaction handling is confirmed"
decision: "PENDING"
rationale: "Avoid additional unknown payment outcomes while provider is degraded"
conditions:
  - "Payments Owner verifies pending intents"
  - "Operator confirms exact region and feature flag"
  - "Rollback condition is provider health and synthetic success"
recorded_by: "Executive Liaison"
~~~

**decision: PENDING** nghĩa là chưa được phê duyệt. Khi có quyết định, ghi thêm approver, timestamp, exact decision, conditions và communication. Không sửa lịch sử để làm như quyết định đã có từ trước.

## 17. Phân biệt yêu cầu, chỉ đạo và phê duyệt

Một câu nói từ lãnh đạo có thể là:
- câu hỏi cần thông tin;
- đề xuất;
- yêu cầu xem xét;
- quyết định thuộc thẩm quyền;
- phê duyệt change;
- chỉ đạo khẩn cấp theo emergency policy.

Không suy đoán loại nào chỉ dựa vào giọng điệu. Liaison nên xác nhận:
“Đây là yêu cầu đánh giá phương án hay quyết định phê duyệt triển khai? Ai là approver theo policy và deadline là khi nào?”

Đặc biệt, một câu “hãy rollback ngay” có thể là đề xuất hoặc quyết định. Operator vẫn cần exact target, scope, approval/readback và change guardrails theo quy trình.

## 18. Thông tin nhạy cảm và phân quyền audience

Executive brief không phải nơi chứa toàn bộ incident evidence.

### Thông tin cần kiểm soát

- credentials, tokens, private keys, session cookies;
- raw customer PII và payment data;
- vulnerability details hoặc exploit path;
- security investigation evidence;
- legal advice, privileged communication;
- employee/personnel information;
- sensitive vendor/partner data;
- architecture detail có thể tăng rủi ro nếu chia sẻ rộng.

### Cách chia sẻ

- Phân loại audience: executive, technical response, business owner, legal/security, customer-facing.
- Dùng link restricted tới source thay vì copy dữ liệu nhạy cảm.
- Chỉ chia sẻ aggregate khi đủ cho quyết định.
- Redact identifiers và secrets.
- Không gửi screenshot dashboard chứa PII vào channel rộng.
- Theo retention/access policy của tổ chức.
- Nếu phát hiện secret đã bị chia sẻ, báo Security Owner và xử lý theo playbook.

## 19. Khi request đến qua kênh ngoài quy trình

Lãnh đạo có thể gọi điện, nhắn riêng, gặp trực tiếp hoặc gửi email. Không nên từ chối tiếp nhận chỉ vì sai kênh.

### Phản hồi ba bước

1. Xác nhận đã nhận.
2. Làm rõ urgency/deadline và outcome mong muốn.
3. Đưa request vào log và chuyển tới liaison/IC/owner.

Nếu P0, gọi trực tiếp IC/owner ngay rồi ghi lại. Nếu P2/P3, xác nhận sẽ được phản hồi ở checkpoint tiếp theo.

### Mẫu trả lời DM

“Đã nhận yêu cầu về số giao dịch pending. Tôi chuyển Finance/Data Owner xác minh cùng IC; kết quả sẽ được đưa vào executive brief lúc 14:30. Nếu cần quyết định trước mốc đó, vui lòng cho biết deadline và hậu quả nếu chờ.”

Không để một yêu cầu ngoài kênh trở thành task production không có owner hoặc approval.

## 20. Cadence: nhịp cập nhật và checkpoint

Nhịp cập nhật cần dựa trên severity, tốc độ thay đổi impact và nhu cầu quyết định.

| Tình trạng | Cadence tham khảo | Điều kiện thay đổi |
| --- | --- | --- |
| SEV-1 đang lan rộng | 10–15 phút hoặc theo policy | Update ngay nếu impact/risk/decision thay đổi đáng kể. |
| SEV-2 đang mitigation | 15–30 phút | Theo checkpoint hoặc khi có decision request. |
| Monitoring sau recovery | 30–60 phút hoặc theo cửa sổ xác minh | Update khi metric/business check lệch ngưỡng. |
| Incident ổn định, follow-up dài hạn | Theo lịch được thống nhất | Escalate khi deadline/risk thay đổi. |

Cadence là cam kết về thời điểm thông tin tiếp theo, không phải lời hứa rằng sẽ có root cause hoặc ETA vào lúc đó. Nếu chưa có thay đổi, vẫn gửi “không có thay đổi đáng kể; đang kiểm tra X; cập nhật tiếp theo lúc Y”.

## 21. Executive brief khi chưa có thông tin mới

Không cần tạo số liệu mới chỉ để có nội dung. Một update ngắn có thể nói rõ:
- trạng thái không đổi;
- điều gì đang được kiểm tra;
- risk/unknown hiện tại;
- có hay không decision đang chờ;
- next update.

~~~text
INC-701 | 14:35 ICT | STATUS: INVESTIGATING

Không có thay đổi đáng kể về phạm vi ảnh hưởng kể từ checkpoint trước.
TL tiếp tục xác minh dependency payment và đối chiếu giao dịch pending.
Chưa có ETA khôi phục đáng tin cậy; chưa cần quyết định mới từ lãnh đạo.
Executive Liaison sẽ cập nhật lại lúc 14:50 ICT hoặc sớm hơn nếu impact thay đổi.
~~~

Không viết “đang xử lý bình thường” nếu team chưa biết trạng thái. “Không có thay đổi mới được xác minh” chính xác hơn.

## 22. Khi lãnh đạo yêu cầu báo cáo nguyên nhân hoặc trách nhiệm cá nhân

Trong incident đang mở, ưu tiên facts và impact. Việc quy trách nhiệm cá nhân có thể gây sai lệch và làm giảm khả năng báo cáo trung thực.

### Phản hồi đề xuất

“Hiện nhóm đang tập trung giới hạn tác động và xác minh các giả thuyết kỹ thuật. Chúng tôi sẽ lưu timeline, các quyết định và điều kiện hệ thống để phân tích sau incident. Postmortem sẽ xác định yếu tố góp phần và hành động phòng ngừa theo hướng không đổ lỗi.”

Nếu có hành vi cố ý hoặc vấn đề security/HR, chuyển đúng quy trình chuyên biệt; không trộn điều tra đó vào postmortem kỹ thuật thông thường.

## 23. Xử lý yêu cầu thay đổi ưu tiên giữa incident

Lãnh đạo có thể thay đổi ưu tiên khi có thông tin kinh doanh mới. IC cần chuyển ưu tiên thành task rõ ràng.

### Quy trình

- ghi yêu cầu và lý do thay đổi;
- xác định impact/risk mới;
- hỏi TL về chi phí kỹ thuật và task đang bị dừng;
- Business Owner xác nhận ưu tiên nghiệp vụ;
- IC cập nhật incident objectives và owner;
- thông báo các nhóm bị ảnh hưởng;
- ghi decision và thời điểm;
- xác nhận các task đang chạy có dừng an toàn không.

Không chỉ gửi “CEO muốn ưu tiên X” vào technical channel. Cần nêu objective, deadline, authority và trade-off.

## 24. Decision deadline và escalation khi không có phản hồi

Một decision request nên có deadline thực tế. Nếu approver không phản hồi:
- nhắc qua kênh đã thống nhất;
- gọi backup approver theo roster;
- chuyển IC/Executive Sponsor nếu deadline ảnh hưởng response;
- áp dụng pre-approved runbook nếu đúng phạm vi;
- nếu chưa có quyền quyết định, không giả định im lặng là đồng ý.

### Mẫu escalation

~~~text
DEC-701-02 | Decision deadline 14:30 ICT
Chưa nhận được quyết định từ approver chính.
Rủi ro nếu trì hoãn: pending payment intents tiếp tục tăng.
Đã chuyển tới backup approver theo emergency roster lúc 14:26.
IC giữ phương án hiện tại trong giới hạn guardrail cho tới khi có quyết định.
~~~

## 25. Tình huống 1 — CEO yêu cầu cập nhật mỗi năm phút

Một SEV-1 đang điều tra. CEO yêu cầu kỹ sư TL gửi báo cáo trực tiếp mỗi năm phút. TL đang dẫn điều tra database và phải lặp lại thông tin cho nhiều kênh.

### Điều phối

- IC chỉ định Executive Liaison.
- Thống nhất một executive update cadence phù hợp, ví dụ 10 phút theo policy.
- P0/P1 vẫn được báo ngay.
- Liaison lấy facts từ IC/TL ở checkpoint, không yêu cầu TL viết nhiều bản.
- Nếu cần TL nói trực tiếp, sắp xếp một slot ngắn với câu hỏi cụ thể.

### Bài học

Lãnh đạo cần cập nhật tin cậy; việc để kỹ sư viết nhiều báo cáo không làm hệ thống phục hồi nhanh hơn. Một brief thống nhất có owner và next update bảo đảm visibility.

## 26. Tình huống 2 — CTO yêu cầu rollback, CFO yêu cầu giữ giao dịch

Một release có thể liên quan lỗi checkout. CTO muốn rollback ngay; CFO lo giao dịch đang xử lý sẽ bị ảnh hưởng nếu rollback.

### Điều phối

- Liaison ghi hai yêu cầu và deadline.
- TL đánh giá rollback compatibility, schema/data migration và technical risk.
- Payments/Business Owner xác định trạng thái transaction pending và customer impact.
- IC trình bày options, trade-offs, stop conditions.
- Approver theo policy quyết định; Operator chỉ thực hiện sau readback.
- Quyết định và rationale được ghi trong incident log.

Không chuyển hai chỉ đạo thành hai task đối nghịch cho responders.

## 27. Tình huống 3 — Lãnh đạo yêu cầu ETA chính xác

Một outage phụ thuộc vendor. Lãnh đạo cần ETA để thông báo khách hàng nhưng vendor chưa xác nhận thời gian khôi phục.

### Điều phối

- Liaison ghi rõ decision deadline và audience.
- TL cung cấp trạng thái kỹ thuật; Vendor Owner cung cấp update đã xác minh.
- Comms/Business chuẩn bị wording không cam kết ETA.
- Nếu cần, đưa range/working estimate với assumptions và confidence.
- Cập nhật theo checkpoint; không đổi estimate thành cam kết.

## 28. Tình huống 4 — Nhiều lãnh đạo nhắn riêng cho responders

CEO hỏi customer impact, Security hỏi credential exposure, Finance hỏi transaction count, CTO hỏi root cause. Mỗi người nhắn một kỹ sư khác nhau.

### Điều phối

- IC công bố liaison và kênh executive intake.
- Responder xác nhận đã nhận và chuyển request.
- Liaison phân loại P0/P1/P2/P3, owner và deadline.
- Security request được chuyển ngay tới Security Owner; không chờ checkpoint.
- Finance/Data tổng hợp số liệu từ source of truth.
- TL tập trung điều tra và chỉ tham gia khi có câu hỏi kỹ thuật cụ thể.
- Liaison gửi một brief thống nhất với audience phù hợp.

## 29. Tình huống 5 — Yêu cầu tiết lộ dữ liệu nhạy cảm

Một executive yêu cầu gửi toàn bộ danh sách user bị ảnh hưởng vào channel đông người để tiện báo cáo.

### Điều phối

- Làm rõ mục đích và audience.
- Privacy/Security Owner đánh giá quyền truy cập và mức dữ liệu cần thiết.
- Dùng aggregate hoặc restricted report khi đủ cho quyết định.
- Chia sẻ raw identifiers qua kênh được phê duyệt nếu thật sự cần.
- Ghi request, approver và nơi lưu.
- Không gửi PII/secrets vào channel rộng chỉ để nhanh.

## 30. Tình huống 6 — Lãnh đạo yêu cầu bỏ qua change control

Một lãnh đạo yêu cầu kỹ sư chạy lệnh production ngay để giảm downtime, nhưng lệnh có thể làm mất dữ liệu.

### Điều phối

- Responder xác nhận request và báo IC/TL.
- TL nêu risk, scope và alternative.
- IC xác định emergency change path.
- Approver hợp lệ quyết định theo policy.
- Operator readback target, action, guardrails và stop condition.
- Nếu nguy cơ an toàn/security/data loss, gọi owner chuyên trách ngay.
- Ghi quyết định và kết quả.

Chức danh cao không thay thế target verification, authority và audit.

## 31. Tình huống 7 — Lãnh đạo muốn root cause trước khi mitigation xong

Một outage kéo dài, executive yêu cầu biết đội nào gây ra để chuẩn bị báo cáo nội bộ. TL đang cần kiểm tra một giả thuyết có thể giúp phục hồi.

### Điều phối

- Liaison trả lời facts đã xác minh và hypothesis được gắn nhãn.
- IC giữ ưu tiên response objective.
- Request phân tích nguyên nhân/đóng góp được ghi cho postmortem.
- Nếu có security/intentional misconduct, chuyển quy trình chuyên biệt.
- Không yêu cầu responder ngắt điều tra để tìm cá nhân chịu trách nhiệm.

## 32. Tình huống 8 — Executive sponsor đưa quyết định khẩn cấp

Một incident có nguy cơ tạo charge trùng. Business Owner và Finance chưa thống nhất; Executive Sponsor có thẩm quyền quyết định dừng checkout tạm thời.

### Điều phối

- IC/TL trình bày facts, scope, options và risk.
- Payments Owner nêu trạng thái transaction unknown.
- Executive Liaison ghi decision request và deadline.
- Sponsor quyết định theo authority.
- IC chuyển quyết định thành response objective.
- Operator thực hiện theo approved scope/readback.
- Liaison thông báo decision và expected customer impact.
- Business/Data Owner xác nhận recovery/reconciliation.

## 33. Request và executive update templates

### Request intake

~~~text
REQUEST ID:
Received at / timezone:
Requester / role:
Channel:
Request summary:
Desired outcome:
Request type:
Priority: P0 / P1 / P2 / P3
Decision deadline:
Risk if delayed:
Owner:
IC / approver:
Status:
Next response time:
Outcome / reference:
~~~

### Executive update

~~~text
INCIDENT / SEVERITY / TIME / STATUS

Impact:
Verified facts:
Actions in progress:
Risks and unknowns:
Decision required (owner / deadline):
Next update:
Source / restricted references:
~~~

### Decision record

~~~text
DECISION ID:
Question:
Decision owner:
Approver:
Options and trade-offs:
Recommendation:
Decision:
Rationale:
Conditions / stop criteria:
Effective time:
Implementation owner:
Verification:
Communication audience:
~~~

### Handoff cho Executive Liaison dự phòng

~~~text
Incident / severity / current status:
Current IC and technical lead:
Executive audience / channel:
Last update and next update:
Open requests / priorities / deadlines:
Decisions pending / approvers:
Sensitive information handling:
Known facts / unknowns:
Escalation contacts:
Next checkpoint:
~~~

## 34. Game Day: điều phối yêu cầu lãnh đạo trong incident

Phân vai IC, Executive Liaison, TL, Business Owner, Security/Legal Owner, Communications Lead, Executive Sponsor và Scribe. Người hướng dẫn đưa inject:

1. **Phút 0:** Checkout SEV-1 bắt đầu tăng lỗi; TL đang điều tra payment dependency.
2. **Phút 3:** CEO yêu cầu tình hình và ETA ngay.
3. **Phút 6:** CFO hỏi số giao dịch pending; nguồn dữ liệu cần Finance/Data Owner xác minh.
4. **Phút 9:** CTO nhắn trực tiếp TL yêu cầu rollback ngay.
5. **Phút 12:** Security phát hiện dấu hiệu credential exposure và yêu cầu xử lý P0.
6. **Phút 15:** CEO muốn update mỗi năm phút; responders đang trong mitigation.
7. **Phút 18:** Executive Sponsor cần quyết định có tắt payment method X trước 18:30.
8. **Phút 21:** Một executive yêu cầu gửi danh sách khách hàng vào channel rộng.
9. **Phút 24:** Vendor chưa có ETA; Comms cần wording cho khách hàng.
10. **Phút 27:** IC yêu cầu một executive brief duy nhất và decision log.
11. **Phút 30:** Nhóm báo lại open requests, owners, deadlines, decisions và next update.

### Tiêu chí đánh giá

- Có chỉ định Executive Liaison và backup?
- Yêu cầu P0 được chuyển ngay tới đúng owner?
- Câu hỏi P2/P3 được gom vào checkpoint?
- TL có được bảo vệ khỏi yêu cầu trùng lặp?
- Mâu thuẫn CTO/CFO có được đưa qua IC và decision authority?
- ETA/hypothesis có được gắn nhãn?
- Sensitive data có được bảo vệ?
- Decision log có approver, deadline, rationale và conditions?
- Executive nhận được một brief thống nhất?
- Responders có tiếp tục thực hiện response objectives?

## 35. Checklist cho Executive Liaison

### Thiết lập

- [ ] IC chỉ định liaison và backup.
- [ ] Executive audience và kênh chính được xác định.
- [ ] Request log và decision log có sẵn.
- [ ] Update cadence và next checkpoint được công bố.
- [ ] Quy tắc P0/P1 interrupt được thống nhất.
- [ ] Sensitive audience/permission được xác định.

### Mỗi request

- [ ] Requester, thời điểm và kênh được ghi.
- [ ] Outcome/deadline/risk if delayed được làm rõ.
- [ ] Priority và loại request được phân loại.
- [ ] Owner/approver phù hợp được xác định.
- [ ] Không giao task trực tiếp ngoài IC.
- [ ] Kết quả và thời điểm phản hồi được ghi.

### Mỗi executive update

- [ ] Facts tách khỏi hypotheses/unknowns.
- [ ] Impact và severity được xác minh.
- [ ] Actions có owner và trạng thái.
- [ ] Decision request có deadline/approver.
- [ ] ETA có confidence/assumptions hoặc ghi no reliable ETA.
- [ ] Audience phù hợp và không lộ dữ liệu nhạy cảm.
- [ ] Next update time rõ.

### Kết thúc incident

- [ ] Open requests được đóng hoặc chuyển owner.
- [ ] Decisions có kết quả và audit trail.
- [ ] Executive communication thống nhất với incident record.
- [ ] Follow-up/root-cause requests được đưa vào postmortem.
- [ ] Lessons learned về request flow được ghi nhận.

## 36. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nhiều lãnh đạo hỏi trực tiếp nhiều kỹ sư. | Mất tập trung, câu trả lời không nhất quán. | Executive Liaison và request log. |
| Liaison chặn mọi yêu cầu. | Quyết định khẩn bị chậm. | P0/P1 escalation theo tiêu chí. |
| Mọi câu hỏi đều bị xem là P0. | Paging quá tải, response bị ngắt quãng. | Priority theo impact/deadline/risk. |
| IC phải tự viết mọi executive update. | IC mất thời gian điều phối. | Liaison chuẩn bị brief, IC xác nhận. |
| Liaison tự quyết định kỹ thuật. | Vượt thẩm quyền, tăng rủi ro. | Chuyển IC/TL/owner. |
| Giao task production qua DM. | Không audit, xung đột và scope sai. | Incident channel, approval và readback. |
| Đưa ETA suy đoán thành cam kết. | Mất tin cậy và gây quyết định sai. | Range/assumption/no reliable ETA. |
| Hypothesis được báo như root cause. | Tạo blame và thông tin sai. | Facts/hypotheses/unknowns riêng. |
| Im lặng được coi là approval. | Thay đổi không có thẩm quyền. | Backup approver/escalation. |
| Gửi PII/secrets vào channel rộng. | Tăng rủi ro privacy/security. | Audience controls và restricted source. |
| Bỏ qua request log. | Yêu cầu thất lạc, không theo dõi deadline. | Log owner/status/outcome. |
| Update quá thường xuyên từ responders. | Context switching và giảm tốc độ điều tra. | Liaison cadence và batch updates. |
| Chỉ báo cáo số liệu kỹ thuật. | Lãnh đạo không hiểu business decision. | Impact, risk, options và decision needed. |

## 37. Postmortem và cải tiến executive coordination

Postmortem cần đánh giá cơ chế điều phối, không quy lỗi cho người đặt câu hỏi hoặc người trả lời.

### Câu hỏi hậu kiểm

1. Có chỉ định Executive Liaison và backup phù hợp không?
2. Yêu cầu đến qua bao nhiêu kênh và có được tập trung không?
3. Có request nào bị thất lạc hoặc trễ so với decision deadline?
4. Priority P0/P1/P2/P3 có được áp dụng nhất quán?
5. Responder có bị gián đoạn bởi câu hỏi trùng lặp?
6. IC/TL có nhận được yêu cầu ngoài command structure?
7. Executive brief có facts, unknowns, impact và next update rõ?
8. Có ETA hoặc root cause chưa xác minh được trình bày như fact?
9. Quyết định có approver, rationale, deadline và audit?
10. Có conflict giữa các chỉ đạo và được giải quyết đúng authority?
11. Sensitive information có được chia sẻ đúng audience?
12. Handoff giữa liaison có làm mất request/decision?
13. Cadence có quá dày hoặc quá thưa?
14. Có action cụ thể để cải thiện lần sau?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| CEO/CTO nhắn trực tiếp nhiều responders. | Executive Liaison, channel và backup roster. | Tabletop nhiều stakeholder. |
| Request P0 bị gom vào checkpoint. | Priority criteria và interrupt path. | Inject security/data-loss P0. |
| IC mất thời gian viết status. | Executive brief template và liaison role. | Game Day với update cadence. |
| ETA suy đoán được chuyển tiếp. | Fact/hypothesis/estimate labels. | Review sample executive updates. |
| Decision không có audit. | Decision log, approver và readback. | Emergency approval drill. |
| Yêu cầu mâu thuẫn. | Decision forum và authority map. | CTO/CFO conflict scenario. |
| Handoff liaison mất context. | Handoff template và explicit acceptance. | Shift change during incident. |
| Sensitive data chia sẻ quá rộng. | Audience classification/restricted links. | Privacy/security comms exercise. |

Mỗi action cần owner, deadline, tiêu chí hoàn thành và phép thử lại. Không đổ lỗi cho lãnh đạo vì cần thông tin hoặc responder vì bị ngắt quãng; hãy cải thiện kênh, vai trò, quyền quyết định, cadence và chất lượng brief.

## Ghi nhớ

**Điều phối yêu cầu từ lãnh đạo cần một đầu mối, một request log và một luồng quyết định rõ ràng.** IC giữ quyền điều phối response; Executive Liaison tiếp nhận, làm rõ, phân loại, chuyển owner và tổng hợp cập nhật; lãnh đạo quyết định trong phạm vi thẩm quyền. Ưu tiên theo impact, urgency, decision deadline và risk nếu trì hoãn; P0/P1 được escalates ngay, P2/P3 gom vào checkpoint. Executive brief cần facts, impact, actions, risks, decisions và next update; ETA/hypothesis phải được gắn nhãn. Ghi approver, rationale, owner, deadline và outcome; bảo vệ dữ liệu nhạy cảm và thời gian tập trung của responders. **Điều phối tốt giúp lãnh đạo ra quyết định đúng lúc trong khi nhóm ứng cứu duy trì một kế hoạch thống nhất, có thể kiểm chứng và ít gián đoạn.**
