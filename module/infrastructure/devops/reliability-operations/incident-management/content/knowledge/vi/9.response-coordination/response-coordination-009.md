# Đánh giá lại tác động và nguồn lực khi tình huống thay đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết những **tín hiệu làm thay đổi bức tranh sự cố** và chủ động yêu cầu đánh giá lại, thay vì tiếp tục hành động theo giả định ban đầu.
2. Đánh giá lại **phạm vi, mức độ và xu hướng tác động** bằng dữ liệu về người dùng, dịch vụ, hành trình nghiệp vụ, SLI/SLO, tính toàn vẹn dữ liệu và rủi ro lan rộng.
3. Rà soát **nguồn lực ứng phó thực tế**: con người, vai trò, kỹ năng chuyên môn, thời gian ca trực, quyền phê duyệt, quyền truy cập, công cụ và năng lực của hệ thống đích.
4. Đề xuất tăng/giảm severity theo chính sách, điều chỉnh mục tiêu, tái ưu tiên hàng đợi, bổ sung hoặc giải phóng nguồn lực mà không làm gián đoạn các nhiệm vụ quan trọng.
5. Ghi nhận quyết định tái đánh giá, truyền thông đúng đối tượng và bàn giao khi nhiều nhóm, nhiều vùng hoặc nhiều sự cố diễn ra đồng thời.
6. Thực hành vòng **phát hiện thay đổi → đánh giá tác động và khả năng ứng phó → quyết định → phân bổ lại → xác minh → cập nhật**, với ví dụ và checklist có thể đưa vào runbook.

Bài thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực này bao quát quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời chú trọng truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Chủ đề ở đây không phải cách chấm severity một lần lúc mở sự cố, mà là **cách làm lại đánh giá khi thực tế đã khác bản tóm tắt gần nhất**.

> **Nguyên tắc:** Severity, kế hoạch xử lý và phân công người là **những đánh giá có thể thay đổi theo bằng chứng**. Giữ nguyên chúng chỉ để tránh phải thông báo lại có thể làm tình hình xấu hơn; đổi chúng quá thường xuyên mà không có căn cứ lại tạo nhiễu và gián đoạn. Incident Commander (IC) phải làm rõ **điều gì thay đổi, ảnh hưởng đến ai, có còn đủ năng lực ứng phó không và quyết định nào cần được điều chỉnh**.

## 1. Vì sao cần tái đánh giá liên tục?

Khi tuyên bố sự cố, đội trực thường chỉ biết một phần triệu chứng: error rate tăng tại một vùng, một dịch vụ hết kết nối hoặc một luồng nghiệp vụ không hoàn tất. Sau vài phút, dữ liệu mới có thể cho thấy:

- Lỗi ban đầu chỉ ở API nhưng thực tế ảnh hưởng **hành trình thanh toán end-to-end**.
- Một vùng nhìn có vẻ ổn nhưng báo cáo khách hàng cho thấy nhóm sử dụng thiết bị khác vẫn gặp lỗi.
- Thao tác giảm thiểu làm 5xx giảm, song **backlog và nguy cơ ghi trùng giao dịch** vẫn tồn tại.
- Sự cố lan từ một thành phần sang phụ thuộc dùng chung.
- Tỷ lệ lỗi không tăng thêm nhưng **hệ thống giám sát mất dữ liệu**, khiến sự ổn định không còn được xác nhận.
- Người đang giữ Ops Lead phải xử lý một sự cố thứ hai, thiếu người có quyền đổi cấu hình production, hoặc ca trực sắp hết trong lúc thao tác chưa hoàn tất.

Trong tất cả trường hợp trên, việc giữ nguyên severity, bố trí người và thứ tự hành động ban đầu có thể sai. **Đánh giá lại (reassessment)** là hoạt động có chủ đích để cập nhật bức tranh và thay đổi kế hoạch khi cần; không phải chỉ thay timestamp trên SITREP.

### 1.1. Ba tầng cần tái đánh giá cùng nhau

| Tầng | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Tác động (impact)** | Ai, chức năng nào, vùng nào đang bị ảnh hưởng; dữ liệu và rủi ro thế nào? | Checkout APAC lỗi 12% request, có nhóm giao dịch timeout nhưng backend đã commit. |
| **Nhu cầu ứng phó (response demand)** | Để xử lý tác động này, cần bao nhiêu nhánh điều tra/giảm thiểu/truyền thông và quyền quyết định nào? | Cần Payments, DB, Gateway, Security nếu có nghi vấn dữ liệu và Comms cho CS. |
| **Năng lực ứng phó (response capacity)** | Ta thực sự có người, công cụ, quyền, thời gian và độ tập trung tương ứng không? | Có 2 on-call nhưng một người đang kiêm IC/Ops, thiếu DBA được cấp quyền. |

**Tác động và nguồn lực có quan hệ hai chiều.** Tác động lan rộng làm tăng nhu cầu nhân lực; thiếu người có kỹ năng hoặc công cụ đo khiến khả năng giảm tác động chậm hơn, từ đó phải điều chỉnh mục tiêu và cách truyền thông. Đánh giá một tầng nhưng bỏ hai tầng còn lại dễ dẫn đến kế hoạch không khả thi.

### 1.2. Tái đánh giá khác gì với cập nhật tình trạng?

- **Cập nhật tình trạng:** “Tỷ lệ lỗi giảm từ 16% xuống 8%, Ops đang đo lại, cập nhật tiếp 09:30.”
- **Tái đánh giá:** “Tỷ lệ lỗi giảm nhưng callback backlog tăng và chưa chứng minh transaction integrity. Chưa đủ điều kiện khôi phục; giữ nhiệm vụ đối soát P0, gọi thêm queue-oncall và hoãn replay.”
- **Đổi kế hoạch:** “Vì phạm vi ảnh hưởng đã lan sang EU, bổ sung workstream Gateway EU, xem lại severity và chuyển 1 SME từ điều tra nguyên nhân sang xác minh ảnh hưởng người dùng.”

Một SITREP tốt là đầu vào và đầu ra của quá trình tái đánh giá. Không phải mọi dữ kiện mới đều cần đổi severity hay điều người; nhưng **mọi thay đổi quan trọng cần được xem xét và ghi kết luận**.

## 2. Khi nào phải kích hoạt đánh giá lại?

IC có thể tái đánh giá theo nhịp định kỳ của runbook, nhưng **không chờ lịch khi có tín hiệu quan trọng**.

### 2.1. Những trigger theo tác động và rủi ro

| Tín hiệu | Vì sao cần xem lại? | Hành động khởi đầu |
| --- | --- | --- |
| Lỗi xuất hiện ở **vùng, dịch vụ hoặc luồng người dùng mới** | Blast radius lớn hơn giả định, có thể thay severity và người cần gọi | Xác nhận nguồn/phạm vi, cập nhật bản đồ tác động, gọi owner phụ thuộc. |
| Mức độ thất bại hoặc độ trễ tăng nhanh | Phương án hiện tại có thể không theo kịp | Báo IC ngay, xem khả năng ngăn lan rộng/điều chỉnh cadence. |
| Phát hiện **mất, ghi trùng, lộ hoặc sai lệch dữ liệu** | Chỉ số khả dụng không phản ánh hết mức nghiêm trọng | Kích hoạt playbook liên quan, đặt guardrail, gọi quyền chuyên môn/phê duyệt. |
| SLO/SLI hoặc hành trình nghiệp vụ trọng yếu xấu đi | Một lỗi kỹ thuật nhỏ có thể gây tác động kinh doanh lớn | Đối chiếu tiêu chí severity với bằng chứng mới. |
| Monitoring/Synthetic/CS **mâu thuẫn** | Có thể hiểu sai mức độ hoặc bỏ sót nhóm người dùng | Giao kiểm chứng và ghi phạm vi chưa rõ, tránh tuyên bố recovered. |
| Phương án giảm thiểu **không hiệu quả, gây tác dụng phụ hoặc chạm điểm dừng** | Mục tiêu, rủi ro và nguồn lực cần đổi ngay | Dừng/đảo ngược theo runbook, phối hợp Ops/IC, gọi hỗ trợ cần thiết. |
| Khôi phục một phần, backlog hoặc dữ liệu vẫn chưa rõ | Có nguy cơ giảm severity/quân số quá sớm | Chuyển trọng tâm sang xác minh, giữ owner theo dõi. |
| Khôi phục được xác nhận hoặc xảy ra tái phát | Cần thay pha ứng phó, nhịp/nhân sự hoặc mở lại hành động | Đối chiếu tiêu chí runbook, công bố thay đổi phù hợp. |

### 2.2. Những trigger theo khả năng ứng phó

| Tín hiệu | Vấn đề có thể xảy ra | Cần xem xét |
| --- | --- | --- |
| Một owner giữ nhiều nhiệm vụ P0 và bắt đầu trễ `report_by` | Quá tải hoặc không đủ thời gian quan sát | Chia task, chuyển đầu mối hoặc giảm WIP. |
| Thiếu chuyên gia hoặc người có quyền phê duyệt | Phương án an toàn không thể thực hiện | Escalation theo runbook, điều chỉnh phạm vi hoặc dùng giải pháp thay thế được phép. |
| Thay ca trong lúc rollback/failover đang chạy | Khoảng trống điều phối và nguy cơ thao tác xung đột | Bàn giao có ACK, xác minh trạng thái job trước khi chuyển quyền. |
| Incident khác cùng lúc cần cùng SME hoặc công cụ | Tranh chấp nguồn lực và ưu tiên | Điều phối liên incident, gọi backup, công bố giới hạn năng lực. |
| Nhà cung cấp/phụ thuộc không phản hồi | Thời gian khôi phục và giả định phương án bị thay đổi | Gọi escalation vendor/đầu mối hợp đồng và tìm cách giảm tác động tại phía mình. |
| Chat, pager, dashboard hoặc đường vào hệ thống lỗi | Mất khả năng nhìn thấy hoặc điều phối | Dùng kênh dự phòng, ghi trạng thái “chưa xác minh”. |
| Người trực mệt hoặc có nguy cơ thao tác sai do ca kéo dài | Rủi ro vận hành tăng dù số nhân lực trên giấy không đổi | Sắp lịch thay ca, có người kiểm tra chéo cho hành động rủi ro. |

**Quan sát trạng thái chưa đủ:** bảng trực ghi có ba người “on-call” không chứng minh ba người đang khả dụng hoặc đã nhận vai trò. Cần biết họ đã ACK, có quyền, có tải công việc và có thể báo lại đúng lúc không.

## 3. Đánh giá lại tác động: đi từ tín hiệu kỹ thuật đến người dùng

Severity và nguồn lực nên dựa trên **hậu quả thực tế và rủi ro có thể dự báo hợp lý**, không chỉ một biểu đồ 5xx.

### 3.1. Sáu chiều tác động cần xem

| Chiều | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Khả dụng và chất lượng** | Luồng nào không sử dụng được, latency tăng bao nhiêu, có workaround không? | SLI, APM, synthetic end-to-end, tỷ lệ thành công nghiệp vụ. |
| **Phạm vi** | Vùng, tenant, nhóm người dùng, thiết bị, phiên bản nào bị ảnh hưởng? | Segmentation theo region/client/version, ticket CS, mẫu kiểm thử. |
| **Thời gian** | Tác động bắt đầu khi nào, kéo dài hay tái phát, cửa sổ dữ liệu còn mới không? | Timestamp có múi giờ, metrics window, lịch sử cảnh báo. |
| **Tính toàn vẹn/an ninh** | Có nguy cơ mất, sai, ghi trùng hoặc lộ dữ liệu, truy cập bất thường không? | Đối soát transaction, audit logs, bằng chứng Security theo quyền. |
| **Hậu quả nghiệp vụ/người dùng** | Hành trình trọng yếu, doanh thu, hoạt động điều hành hay nghĩa vụ nào bị ảnh hưởng? | Đơn giao dịch thất bại, hỗ trợ khách hàng, đầu mối nghiệp vụ. |
| **Khả năng lan rộng và phụ thuộc** | Có thể lan sang service, pool, vùng, nhà cung cấp nào? | Dependency map, capacity, trace, failover/queue lag. |

Cần phân biệt ba cấp phát biểu:

- **Đã xác nhận:** “Synthetic checkout thất bại 7/10 lần tại điểm kiểm thử Singapore, 09:10–09:15 ICT.”
- **Ước lượng có giới hạn:** “Khoảng 10–15% request checkout APAC có lỗi theo telemetry đang có; chưa quy đổi được thành số khách hàng.”
- **Giả thuyết/rủi ro:** “Có thể một số request timeout đã commit; đang đối soát để đánh giá nguy cơ retry.”

Không ghi “15% khách hàng bị ảnh hưởng” chỉ vì metric nói “15% request thất bại”. **Đơn vị đo, mẫu số, phạm vi và cửa sổ** phải rõ; lượng request không bằng lượng người dùng hay lượng giao dịch.

### 3.2. Xác định “blast radius” theo đồ thị phụ thuộc

Một sự cố Database không nhất thiết chỉ tác động service gắn tên DB. Hãy hỏi:

1. Những dịch vụ nào đang phụ thuộc trực tiếp hoặc gián tiếp?
2. Những hành trình người dùng nào đi qua dịch vụ đó?
3. Có vùng/tenant/nhóm traffic nào vẫn hoạt động tốt để dùng làm đối chứng?
4. Hành động giảm thiểu như chuyển traffic có đưa tải sang thành phần khác không?
5. Nếu kiểm soát lỗi ở lớp Gateway, có thể vẫn còn hậu quả ở hàng đợi hoặc dữ liệu hậu xử lý không?

Sơ đồ ví dụ:

```mermaid
flowchart LR
    U["Người dùng checkout"] --> G["API Gateway"]
    G --> P["Payments API"]
    P --> D[("Transaction DB")]
    P --> Q["Callback Queue"]
    Q --> W["Fulfilment / Reconciliation"]
    G --> A["Auth Service"]
    D -. "Saturation / timeout" .-> P
    P -. "Timeout nhưng có thể đã commit" .-> Q
```

Nếu lỗi ban đầu xuất hiện ở Gateway nhưng nguyên nhân/rủi ro liên quan DB và queue, **bản đồ tác động phải được mở rộng**. Có thể cần owner kiểm tra transaction integrity và callback backlog, kể cả khi metric Gateway đã giảm.

### 3.3. Độ tin cậy của dữ liệu cũng là dữ kiện cần đánh giá

Đội ứng phó có thể mất monitoring đúng lúc một phần hệ thống hỏng. Khi dữ liệu thiếu:

- Ghi **UNKNOWN / TELEMETRY DEGRADED** với thời điểm bắt đầu thiếu, không thay bằng “không có lỗi”.
- Dùng synthetic, customer reports hoặc metrics của phụ thuộc làm bằng chứng bổ sung, nêu giới hạn.
- Phân công owner khôi phục khả năng đo nếu việc đó làm thay đổi quyết định hiện tại.
- Giữ guardrail, mức cảnh giác và thông báo về bất định, thay vì hạ cấp sự cố chỉ vì biểu đồ ngừng phát lỗi.

Bằng chứng mâu thuẫn không nhất thiết nghĩa một bên sai: Gateway 5xx có thể giảm trong khi hành trình checkout vẫn thất bại do bước hậu xử lý. Cần **kiểm tra phạm vi đo**, không lấy trung bình các con số khác đơn vị.

## 4. Cập nhật severity theo chính sách, không theo cảm tính

Severity là công cụ huy động và ưu tiên ứng phó. Nó thường phản ánh **mức tác động và tính khẩn cấp**, nhưng định nghĩa, quyền quyết định và nghĩa vụ thông báo **thuộc chính sách tổ chức**.

### 4.1. Nguyên tắc đánh giá lại severity

1. **Tập hợp dữ kiện mới:** phạm vi, chức năng, dữ liệu, an toàn, thời gian và khả năng lan rộng.
2. **Đối chiếu bảng severity hiện hành:** áp dụng tiêu chí nội bộ; không tự dùng ngưỡng số phần trăm minh họa của bài học.
3. **Nhận biết khoảng trống bằng chứng:** có thể chọn cách ứng phó thận trọng khi rủi ro cao dù chưa đủ số liệu; ghi lý do và người xem lại.
4. **Xác định người có quyền chốt:** IC hoặc vai trò được chính sách giao; Security/Privacy/Business tham gia nếu cần.
5. **Ghi severity cũ → mới, thời điểm hiệu lực, căn cứ và trách nhiệm mới.**
6. **Kích hoạt tác động vận hành:** gọi thêm vai trò, đổi cadence, yêu cầu truyền thông và phê duyệt phù hợp.
7. **Công bố cho đúng người:** Comms xử lý nội bộ/đối ngoại theo quy trình, tránh ba nhóm dùng ba mức độ khác nhau.

Không đợi mọi giả thuyết kỹ thuật được giải quyết mới đánh giá lại severity nếu ảnh hưởng thực đã rõ. Ngược lại, **không tự động hạ severity ngay sau một phép đo tích cực**, khi backlog và tính toàn vẹn dữ liệu còn chưa được xác minh.

### 4.2. Tình huống minh họa: đổi cấp

| Dữ kiện mới | Câu hỏi cần cân nhắc | Quyết định có thể hợp lý |
| --- | --- | --- |
| Một vùng có tỷ lệ lỗi tăng, chức năng chính ảnh hưởng | Có đủ ngưỡng của mức hiện tại? Phạm vi nào đã xác minh? | Duy trì severity tạm, ưu tiên giảm thiểu. |
| Tác động lan sang nhiều vùng hoặc kênh nghiệp vụ trọng yếu | Có vượt tiêu chí mức cao hơn? Có cần thêm IC/Comms/Ops? | Đề xuất nâng severity theo policy, huy động backup. |
| Có dấu hiệu giao dịch có nguy cơ ghi trùng | Chính sách dữ liệu/an ninh có trigger riêng? | Thận trọng bảo vệ dữ liệu, gọi chuyên gia, xem xét nâng cấp. |
| 5xx giảm sau rollback nhưng synthetic một vùng vẫn lỗi | Có đạt điều kiện khôi phục và rủi ro đã đóng chưa? | Chưa hạ cấp chỉ dựa vào một metric. |
| Các vùng hoạt động ổn định, đối soát đạt điều kiện runbook | Cần tiếp tục response khẩn hay chuyển theo dõi? | Xem xét hạ nhịp/giải phóng nguồn lực và xác nhận phục hồi đúng quy trình. |

Đây không phải bảng ánh xạ cố định từ tình huống sang SEV-1/SEV-2/SEV-3. Tổ chức có thể định nghĩa severity theo doanh thu, phạm vi người dùng, SLO, dữ liệu, nghĩa vụ thông báo hoặc kết hợp nhiều yếu tố.

### 4.3. Mẫu quyết định đổi severity

```text
[IMPACT / SEVERITY REVIEW] INC-20260416-0042 | 09:24 ICT
Current severity: SEV-2 (tạm) | Proposed: SEV-1
New evidence: Synthetic checkout lỗi tại APAC và một nhóm người dùng EU;
              mẫu đối soát cho thấy request timeout có thể đã commit.
Known impact: Một phần thanh toán không hoàn tất; phạm vi người dùng chính
              xác và tính toàn vẹn giao dịch chưa xác minh.
Policy mapping: <tiêu chí severity nội bộ được dùng>
Decision authority: <người/role có quyền theo policy>
Decision: <chốt hoặc giữ chờ, nêu lý do>
Operational consequences:
  - Gọi thêm owner Gateway EU, DB/reconciliation và Comms dự phòng.
  - Cập nhật cadence, SITREP, action board và runbook escalation.
Next reassessment: 09:34 ICT hoặc NGAY khi có rủi ro mới.
Evidence/timeline: <link>
```

Phần `Decision` phải được người có quyền thực sự điền; template không thay thế phê duyệt. Nếu chưa chốt, severity hiện hành vẫn cần được hiển thị rõ cùng mức cảnh giác/điều kiện báo ngay.

## 5. Đánh giá nguồn lực: đếm người chưa đủ

Nguồn lực ứng phó không chỉ là số người online. Cần xem **tải việc, kỹ năng, quyền, công cụ, thời gian và khả năng phối hợp**.

### 5.1. Bảng rà soát năng lực thực tế

| Nhóm nguồn lực | Cần kiểm tra | Dấu hiệu thiếu hụt |
| --- | --- | --- |
| **Chỉ huy/điều phối** | IC đã ACK, có người thay thế, có Scribe và nhịp cập nhật? | IC tự debug trong lúc nhiều quyết định chờ, không ai giữ timeline. |
| **Điều tra** | Có SME đúng dependency, công cụ/log, quyền đọc và đầu mối tổng hợp? | Nhiều giả thuyết không có người kiểm tra, mỗi nhóm nhìn một nguồn mâu thuẫn. |
| **Giảm thiểu/khôi phục** | Có Ops Lead, executor, verifier, quyền đổi production và rollback plan? | Người có quyền phê duyệt vắng, task READY nhưng không ai thực thi an toàn. |
| **Truyền thông** | Comms/backup ACK, có quyền phát và quy trình duyệt không? | CS hỏi riêng kỹ sư, mốc status page sắp trễ, thông tin mâu thuẫn. |
| **Hạ tầng/công cụ** | Metrics, logs, traces, pager, chat, incident tool, bridge, automation còn hoạt động? | Không thể đánh giá hiệu quả hoặc gửi lệnh, mất đường liên lạc. |
| **Thời gian và sự tập trung** | Ca trực còn bao lâu, mỗi người đang giữ bao nhiêu task, có incident khác? | Owner liên tục trễ report_by, thao tác khẩn bị ngắt bởi họp/nhắc. |
| **Nhà cung cấp/phụ thuộc ngoài** | Có đầu mối hỗ trợ và cơ chế escalation cần thiết không? | Phụ thuộc suy giảm kéo dài nhưng không có xác nhận từ vendor. |
| **Quyền và quy định** | Có approver, Security/Privacy/Legal khi loại sự cố yêu cầu? | Phương án khả thi về kỹ thuật nhưng không được phép thực hiện. |

Một đội có năm người nhưng chỉ một người biết xử lý DB và người đó đã giữ ba việc P0 có thể **thiếu năng lực hơn đội ba người với trách nhiệm phù hợp**. Tái đánh giá cần dựa vào **nút thắt thực tế**, không quy kết “đội ngũ không cố gắng”.

### 5.2. Phân biệt khả dụng, được giao và đang gánh việc

| Trạng thái người | Có nên tính là năng lực sẵn dùng? | Cần làm gì? |
| --- | --- | --- |
| Được liệt kê trong lịch trực nhưng chưa phản hồi page | **Chưa** | Gọi backup/escalation theo runbook. |
| Đã ACK vai trò nhưng đang xử lý incident khác | **Chỉ theo năng lực còn lại đã xác nhận** | Thống nhất ưu tiên liên incident, tìm người khác nếu tải lớn. |
| Có kỹ năng nhưng thiếu quyền production/approval | **Có thể hỗ trợ chuẩn bị/điều tra**, chưa chắc thực thi | Gọi người có quyền, không tự vượt chính sách. |
| Đang thao tác production bất đồng bộ | **Đã bận với việc rủi ro**, không giao thêm việc xung đột | Theo dõi job, bảo vệ tập trung và chuẩn bị backup. |
| Sắp hết ca và có người kế nhiệm ACK | **Có thể chuyển giao có kiểm soát** | Handoff trạng thái, quyền, rủi ro và thời điểm hiệu lực. |
| Đã hoàn tất việc và không còn rủi ro liên quan | **Có thể tái phân công/giải phóng** | IC cập nhật board và vai trò, không giữ trong bridge vô thời hạn. |

Ghi rõ **khả năng nhận thêm việc**, không chỉ trạng thái “online”. Một chuyên gia được gọi đến để tư vấn trong 10 phút không mặc nhiên là owner của toàn bộ workstream.

### 5.3. Theo dõi WIP, bottleneck và phụ thuộc

**Work in progress (WIP)** là số công việc đang được làm dở. Khi WIP quá nhiều so với năng lực, thời gian chuyển ngữ cảnh tăng và những việc quan trọng nhất có thể không tiến triển.

IC/Ops nên hỏi:

- Mỗi owner đang gánh bao nhiêu việc **cần quyết định trong vòng tới**?
- Task nào không tiến triển vì một người/đầu vào/phê duyệt?
- Có việc ít ưu tiên nhưng đang tiêu tốn kỹ sư cần cho vấn đề P0?
- Những thao tác nào có thể hoãn để bảo vệ một thay đổi production quan trọng?
- Có thể dùng báo cáo bất đồng bộ và đầu mối luồng thay vì buộc mọi người vào bridge?

Ví dụ, `DB-01` đối soát dữ liệu và `MIT-04` xem xét replay phụ thuộc vào cùng một DBA. Thay vì giao thêm năm nhiệm vụ, IC có thể bảo vệ thời gian DBA cho đối soát; tạm giữ replay ở trạng thái BLOCKED và giao một SME khác theo dõi dashboard.

## 6. Quy trình tái đánh giá có cấu trúc

Một vòng tái đánh giá có thể ngắn nếu dữ kiện rõ, hoặc sâu hơn khi ảnh hưởng lan rộng. Giữ nguyên một khuôn hỏi giúp tránh quên rủi ro và trách nhiệm.

```mermaid
flowchart TD
    A["Trigger: tác động, rủi ro hoặc năng lực thay đổi"] --> B["Xác minh bằng chứng mới và khoảng trống dữ liệu"]
    B --> C["Đánh giá lại phạm vi, severity và khả năng lan rộng"]
    C --> D["Rà nguồn lực: owner, WIP, kỹ năng, quyền, công cụ, ca trực"]
    D --> E{"Kế hoạch hiện tại còn đủ và an toàn?"}
    E -- "Có" --> F["Giữ kế hoạch; ghi lý do và mốc xem lại"]
    E -- "Không" --> G["IC/role có thẩm quyền chốt ưu tiên, escalations và guardrails"]
    G --> H["Phân bổ lại task, người, phạm vi và cadence"]
    H --> I["Owner ACK, xác nhận hành động đang chạy và phụ thuộc"]
    I --> J["Cập nhật SITREP, action board, decision log và Comms"]
    F --> J
    J --> K["Xác minh sau thay đổi; quay lại quan sát trigger"]
    K --> A
```

### Bước 1 — Nhận trigger, không chờ cuộc họp kế

Bất cứ owner nào phát hiện lỗi lan rộng, rủi ro dữ liệu, thiếu người giữ việc nguy hiểm hoặc công cụ quan sát lỗi phải báo đúng đường khẩn. Tin đầu tiên tối thiểu có:

- Incident ID và thời điểm.
- Điều đã quan sát/nguồn/cửa sổ; phân biệt giả thuyết.
- Tác động/rủi ro mới so với SITREP gần nhất.
- Việc đang chạy có cần dừng hoặc bảo vệ không.
- Ai cần tham gia quyết định ngay.

### Bước 2 — Lập “ảnh trước và sau”

Tái đánh giá phải trả lời **điều gì thay đổi so với lúc kế hoạch được chốt**:

| Thuộc tính | Trước | Sau / mới biết | Chênh lệch cần hành động |
| --- | --- | --- | --- |
| Phạm vi | Chỉ APAC | Có thêm báo cáo EU, chưa đối chiếu hoàn toàn | Gọi chủ dịch vụ EU, xác minh vùng. |
| Tính chất lỗi | Checkout thất bại | Một số timeout đã commit | Giữ guardrail không replay, gọi DB. |
| Xu hướng | 5xx tăng | 5xx giảm sau mitigation nhưng synthetic còn lỗi | Chuyển một phần nguồn lực sang xác minh end-to-end. |
| Năng lực | Ops có 2 owner | Một owner sang incident khác | Phân lại task và gọi backup đã ACK. |
| Công cụ | Dashboard còn đủ dữ liệu | Telemetry pool B trễ 10 phút | Không kết luận khỏe; dùng synthetic/nguồn phụ. |

Cột “sau” có thể ghi **chưa xác minh**. Đừng trì hoãn mọi quyết định chỉ vì chưa thể hoàn thiện toàn bộ bảng; chọn biện pháp thận trọng trong quyền hạn.

### Bước 3 — Chốt tác động đến mục tiêu và severity

IC xác định mục tiêu trước mắt có cần thay đổi không:

- Từ “tìm nguyên nhân checkout 5xx” sang “bảo vệ tính toàn vẹn giao dịch và ngăn ảnh hưởng lan rộng”.
- Từ “triển khai rollback” sang “xác minh traffic shift và tránh thay đổi xung đột”.
- Từ “giảm lỗi nhanh” sang “kiểm tra ổn định, backlog và giao dịch trước khi tuyên bố recovered”.

Nếu dữ kiện phù hợp tiêu chí nâng/hạ severity, người được phân quyền chốt và ghi nhận. Các phương án giảm thiểu **không tự trao quyền** chạy lệnh mới hoặc bỏ phê duyệt chỉ vì đã tăng severity.

### Bước 4 — Đo “năng lực so với nhu cầu” và tìm nút thắt

Không cần công thức nhân lực giả chính xác; dùng câu hỏi vận hành:

- Có **đúng người có năng lực và quyền** để xử lý tác động trọng yếu ngay bây giờ?
- Với nhịp hiện tại, các task P0 có thể báo kết quả trong vòng quyết định tiếp không?
- Có task bị chặn do thiếu người/phê duyệt hoặc có người bị đặt vào hai nhiệm vụ xung đột?
- Có cần tách IC khỏi việc debug, tăng Scribe/Comms hoặc thêm SME cho phụ thuộc mới?
- Nếu gọi thêm người, họ có nhiệm vụ cụ thể hay chỉ làm tăng tiếng ồn?

Chỉ bổ sung người **đúng vai và đúng mục tiêu**. Mời 30 kỹ sư vào kênh nhưng không có owner/đầu ra có thể khiến IC quá tải hơn.

### Bước 5 — Ra quyết định phân bổ lại

Các lựa chọn có thể là:

- Gọi **backup/on-call bổ sung** cho một workstream.
- Đặt một người làm **lead** tổng hợp nhánh mới, giảm số báo cáo trực tiếp lên IC.
- Chuyển một SME từ kiểm tra root cause chưa cấp bách sang xác minh rủi ro dữ liệu.
- Dừng task không còn giá trị, hoặc hoãn các thay đổi xung đột trong action queue.
- Kéo một approver/Security/Privacy/Business liaison vào **đúng quyết định**.
- Chia thời gian trực thành ca có bàn giao, tránh người giữ production change kiệt sức.
- Giảm mức độ họp toàn đội và bảo vệ thời gian cho Ops/Investigation.
- Khi tác động đã ổn định: thu hẹp war room, trả người về lịch trực nhưng giữ owner monitoring.

Tất cả việc phân lại trách nhiệm phải có **người nhận mới ACK và mốc chuyển giao**; không để hai người cùng tin người kia đang điều hành.

### Bước 6 — Công bố và kiểm tra lại sau quyết định

Quyết định cần tạo ra **thay đổi cụ thể** trong incident record, SITREP, action board, danh sách vai trò và Comms. Sau đó xem việc thêm người/đổi ưu tiên **thực sự giải quyết nút thắt** hay chỉ làm board dài hơn.

## 7. Mẫu tái đánh giá dùng trong Incident Command

### 7.1. Mẫu “Reassessment Card”

```text
[REASSESSMENT] INC-20260416-0042 | as of 09:28 ICT (UTC+07:00)
Trigger: checkout error lan sang vùng EU; DB thấy timeout đã commit.
Severity hiện tại: SEV-2 (tạm); đánh giá cấp mới: đang đối chiếu policy.
Impact CONFIRMED: APAC checkout lỗi; synthetic EU có thất bại trong mẫu mới.
Impact UNKNOWN: số khách hàng thực, có ghi trùng transaction không.
Data/source: <dashboard> 09:23–09:27; <synthetic> 09:26–09:28.
Risk/guardrail: Không replay callback; không tuyên bố hồi phục.
Objectives:
  O1 — bảo vệ transaction integrity (P0), owner @db-oncall.
  O2 — giảm checkout lỗi theo vùng (P0), owner @ops-lead.
  O3 — xác minh EU và thông báo phù hợp (P1), owner @eu-oncall.
Response capacity:
  IC: @ic-oncall (ACK); Ops: @ops-lead (ACK, đang gánh 2 action).
  DB: @db-oncall (ACK, cần queue-oncall hỗ trợ).
  EU: @eu-oncall (CHỜ ACK).
  Comms: @comms-primary (ACK); backup: @comms-secondary.
  Approval/tool blocker: <nếu có>.
Decision requested:
  1. Gọi EU backup nếu primary không ACK theo runbook.
  2. Giữ replay BLOCKED, dồn nguồn lực vào đối soát.
  3. Xem severity/cadence theo policy khi EU impact được xác nhận.
Next review: 09:38 ICT, hoặc NGAY nếu phát hiện mất/ghi trùng dữ liệu.
Record/timeline: <link>
```

Mẫu nhắc rõ **điều biết và chưa biết**, rồi nêu nhu cầu nhân lực tương ứng. Không dùng trạng thái “CHỜ ACK” như một người đã nhận việc; IC phải bố trí đầu mối tạm hoặc backup.

### 7.2. Mẫu quyết định tái phân bổ nguồn lực

```text
[RESOURCE / PRIORITY DECISION] INC-20260416-0042 | D-07 | 09:30 ICT
Bằng chứng: synthetic EU cho thấy lỗi mới; transaction retry chưa đủ an toàn.
Mục tiêu ưu tiên: bảo vệ dữ liệu trước replay; giảm ảnh hưởng đa vùng.
Quyết định:
- INV-ROOTCAUSE-04: giảm ưu tiên, giữ owner nhưng hoãn phép thử production.
- INV-DB-02: tiếp tục đối soát, owner @db-oncall; gọi @queue-oncall hỗ trợ.
- INV-EU-01: giao @eu-oncall, yêu cầu ACK và báo lại trước 09:36.
- MIT-REPLAY-03: tiếp tục BLOCKED, không được tự khởi chạy.
- Comms: chuẩn bị cập nhật phạm vi mới, chỉ nêu dữ kiện đã xác minh.
Ràng buộc: mọi production change phải theo approval/guardrail hiện hành.
Người chốt: <IC/vai trò được ủy quyền theo chính sách>
Scribe: cập nhật board, timeline và SITREP; next review 09:38.
```

Một quyết định tốt thể hiện **việc nào dừng, việc nào tiếp tục, ai thực sự nhận và khi nào đánh giá lại**. “Gọi thêm đội EU” mà không có đầu ra rõ ràng chỉ tạo thêm người tham gia, chưa tăng khả năng khôi phục.

### 7.3. Mẫu chuyển ưu tiên khi giảm tác động nhưng còn rủi ro

```text
[PHASE / RESOURCE REVIEW] INC-20260416-0042 | 10:05 ICT
Tình trạng: Gateway 5xx đã cải thiện, synthetic các vùng đạt cửa sổ quan sát
             theo runbook. Backlog/callback vẫn đang đối soát.
Đã xác minh: biện pháp giảm thiểu hoạt động trong phạm vi kiểm tra.
Chưa xác minh: xử lý giao dịch tồn đọng và khả năng retry an toàn.
Quyết định:
- Giữ @db-oncall + @queue-oncall chịu trách nhiệm đối soát.
- Ops chuyển trọng tâm từ triển khai sang VERIFYING/MONITORING.
- Giải phóng SME không còn task mở sau khi họ ACK kết thúc.
- IC công bố nhịp cập nhật thưa hơn theo policy, giữ trigger tái phát.
- Comms cập nhật “đang theo dõi”, chưa tự tuyên bố RESOLVED.
Điểm xem lại: <mốc cụ thể có múi giờ>.
```

## 8. Escalation khi yêu cầu vượt năng lực hiện tại

**Escalation** có thể nhằm nhận thêm kỹ năng, quyền phê duyệt, nguồn lực, quyết định liên tổ chức hoặc hỗ trợ đối tác. Nó không nhất thiết có nghĩa “đổ trách nhiệm lên cấp trên”.

### 8.1. Chọn đúng kiểu escalation

| Nút thắt | Hướng escalation | Thông tin cần chuẩn bị |
| --- | --- | --- |
| Không có owner kỹ thuật | Backup on-call, chủ dịch vụ, điều phối ca trực | ID, ảnh hưởng, kỹ năng cần, mốc cần phản hồi, task cụ thể. |
| Thiếu quyền production hoặc phê duyệt | Approver/emergency change authority theo policy | Phương án, lợi ích, rủi ro, blast radius, rollback, bằng chứng. |
| Nghi vấn dữ liệu/an ninh | Security/Privacy/DB/Legal theo playbook tương ứng | Dữ kiện phù hợp quyền, phạm vi, nhu cầu bảo toàn chứng cứ, điều kiện dừng. |
| Nhiều nhóm tranh chấp cùng SME | IC các incident và người điều phối nguồn lực có thẩm quyền | Tác động/ưu tiên từng incident, WIP, đường thay thế và nguy cơ nếu trì hoãn. |
| Phụ thuộc nhà cung cấp | Vendor support/đầu mối hợp đồng và liaison nội bộ | Ticket, mức ảnh hưởng, vùng, thời điểm, thông tin kỹ thuật được phép chia sẻ. |
| Lỗi công cụ điều phối/quan sát | Owner hệ thống công cụ và kênh dự phòng | Phạm vi lỗi, khả năng mất trạng thái, cách ghi timeline tạm. |
| Sự cố kéo dài, đội trực quá tải | Quản lý vận hành/đầu mối staffing theo quy trình | Lịch trực, nhiệm vụ đang chạy, cần bàn giao gì và khi nào. |

### 8.2. Thông điệp gọi hỗ trợ tốt

```text
[ESCALATION — RESOURCE NEEDED] INC-20260416-0042 | 09:31 ICT
Mức độ hiện hành: SEV-2 (đang được đánh giá lại theo policy)
Tác động: Checkout APAC lỗi; nghi vấn lan đến EU; transaction integrity chưa rõ.
Cần: 1 SME queue có quyền truy vấn callback và khả năng đối soát an toàn.
Việc cụ thể: INV-DB-02 hỗ trợ kiểm tra backlog/idempotency, chỉ đọc.
Tại sao khẩn: quyết định replay/khôi phục phụ thuộc kết quả này.
Guardrail: Không replay/sửa dữ liệu khi chưa được phê duyệt.
Báo lại mong muốn: <theo runbook/escalation>;
                    phản hồi ACK/DECLINE để IC phân việc.
Kênh/record: <incident link> | Đầu mối: @ic-oncall
```

Không gửi toàn bộ log nhạy cảm hoặc PII trong tin gọi hỗ trợ. Cung cấp đường dẫn được cấp quyền khi người nhận thực sự cần chứng cứ.

### 8.3. Nếu người được gọi vẫn không khả dụng

- Theo dõi chuỗi page/ACK/DECLINE và mốc chuyển cấp của runbook.
- Đặt task ở **PENDING_ACK/BLOCKED** nếu chưa có owner; không giả vờ đang thực hiện.
- Tìm phương án giảm ảnh hưởng an toàn khác trong quyền cho phép, ghi giới hạn.
- Cập nhật mức bất định và ETA nếu có đánh giá đáng tin; **không hứa khôi phục vì đã gửi escalation**.
- Nếu sự cố liên quan nghĩa vụ khẩn cấp, sử dụng đường xử lý ưu tiên theo chính sách; thiếu chuyên gia không cho phép bỏ guardrail.

## 9. Điều phối nguồn lực giữa nhiều incident

Một on-call có thể đồng thời nhận cảnh báo của hai sự cố; một dependency chung (ví dụ Database) có thể khiến nhiều incident tranh chấp người hoặc khả năng triển khai.

### 9.1. Không quyết định ưu tiên bằng việc ai nhắn nhiều hơn

Khi tranh nguồn lực, hai IC hoặc đầu mối điều phối có thẩm quyền cần trao đổi bằng dữ kiện:

- Impact và rủi ro dữ liệu/người dùng của từng incident.
- Severity theo chính sách và mức khẩn của quyết định đang chờ.
- Kỹ năng/quyền mà chỉ một người có, khả năng thay bằng backup.
- Hành động nào sẽ bị trì hoãn và rủi ro của sự chậm trễ.
- Có thể đưa một chuyên gia vào vai trò tư vấn ngắn thay vì kiêm owner hai incident?
- Có nguy cơ hai nhóm cùng thay đổi tài nguyên dùng chung không?

Ví dụ:

| Nguồn lực | Incident A | Incident B | Cách xử lý phù hợp |
| --- | --- | --- | --- |
| DBA duy nhất có quyền thay đổi schema | Đang đối soát transaction có nguy cơ ghi trùng | Đang phân tích một lỗi báo cáo ít ảnh hưởng | Điều phối ưu tiên theo tác động/rủi ro, tìm SME đọc log thay cho B. |
| Gateway executor | Đang chuyển traffic checkout | Incident khác định rollback ingress chung | Đặt change coordinator và thứ tự thao tác, không cho hai nơi cùng ghi. |
| Communications Lead | Hai incident đều có cập nhật khách hàng | Nhịp cập nhật trùng nhau | Gọi backup, tách owner lịch, giữ thông điệp và incident ID riêng. |

Giữ **incident ID, timeline và quyết định riêng** trừ khi chính sách xác định hai báo cáo thực sự là cùng một sự cố. Nếu phụ thuộc chung, đặt liaison và liên kết bản ghi; không tự gộp vì thời gian trùng.

### 9.2. Tránh “chiếm” tài nguyên bằng quyền sở hữu cũ

Khi IC quyết định chuyển một SME sang incident ưu tiên cao hơn:

1. Xác định có task hoặc production change đang chạy dở không.
2. Bàn giao task theo mẫu, xác nhận người mới **ACK**, chốt thời điểm hiệu lực.
3. Ghi những guardrail và quyết định còn tác dụng, không để automation cũ tự chạy.
4. Cập nhật owner/task board ở cả hai incident tương ứng với công việc thực tế.
5. Thông báo nhịp báo cáo mới cho các bên phụ thuộc.

Một người rời bridge không đồng nghĩa mọi job họ đã kích hoạt đã dừng; xác minh trạng thái hệ thống và cơ chế kiểm soát đồng thời trước khi trao quyền thao tác cho người mới.

## 10. Bàn giao và chăm sóc tính bền vững của ca trực

Sự cố có thể kéo dài hơn thời gian một người có thể tập trung an toàn. Khi tái đánh giá nguồn lực, cần phân biệt **năng lực lý thuyết** với **năng lực duy trì theo ca**.

### 10.1. Những rủi ro khi kéo dài ứng phó

- IC giữ vai trò liên tục và không còn đủ khả năng theo dõi bức tranh rộng.
- Một executor liên tục đổi cấu hình mà không có người kiểm tra chéo các guardrail.
- Người mới nhận ca chưa có quyền vào dashboard, pipeline, kho dữ liệu hoặc kênh.
- Owner cũ đã rời nhưng bản tin `report_by` vẫn gắn người đó.
- Nhân sự bị giữ ở bridge dù không còn có nhiệm vụ, làm giảm lực lượng trực cho sự cố mới.

Cách xử lý không phải áp một thời lượng ca mặc định cho mọi tổ chức, mà là dùng chính sách trực/phúc lợi hiện hành, **bố trí kế nhiệm sớm trước khi người cũ mất khả năng điều phối**.

### 10.2. Handoff theo rủi ro thay vì kể toàn bộ lịch sử

```text
[REASSESSMENT / SHIFT HANDOFF] INC-20260416-0042 | 10:00 ICT
Vai trò chuyển: Operations Lead @ops-a -> @ops-b (đề xuất)
Severity/state: SEV-2 / MITIGATING (theo incident record)
Impact hiện tại: Checkout APAC đang cải thiện; backlog chưa xác minh.
Mục tiêu: Xác minh end-to-end và transaction integrity trước khi resolved.
Action đang chạy: MIT-07 đã đổi route; VER-03 đang đo synthetic.
Guardrail: Không replay callback nếu chưa có đối soát và approval.
Rủi ro: Pool B còn ít headroom; cần quan sát khi traffic tăng.
Blocker: INV-DB-02 chờ queue-oncall; liên kết <task board>.
Decision còn mở: Có mở rộng traffic shift sau cửa sổ đo không?
Mốc báo lại: Ops 10:12, DB 10:15, Comms 10:20 ICT.
Nguồn: <SITREP> <change log> <timeline>
@ops-b xin [ACK OPS HANDOFF] sau khi kiểm tra job, dashboard và quyền.

[ACK OPS HANDOFF] Tôi nhận Ops từ 10:00 ICT;
đã kiểm tra trạng thái job, guardrail và các nhiệm vụ đang mở.

[ROLE UPDATE] Ops @ops-a -> @ops-b hiệu lực 10:00 ICT.
```

Không ghi bàn giao đã hoàn tất khi người kế nhiệm chưa ACK. Nếu ca cũ không thể tiếp tục, IC dùng đường dự phòng theo runbook và ghi người đang giữ trách nhiệm tạm, ưu tiên an toàn của thay đổi đang thực thi.

### 10.3. Khi nào giải phóng nguồn lực?

Có thể cân nhắc trả SME không còn nhiệm vụ khi:

- Ảnh hưởng đã được kiểm soát trong phạm vi phù hợp; không còn quyết định phụ thuộc ngay vào SME đó.
- Task của họ DONE, CANCELLED hoặc được bàn giao rõ.
- Guardrail, quyền thao tác và job production đã về trạng thái an toàn.
- Có đầu mối monitoring/verification, backup và trigger gọi lại.
- Comms vẫn biết ai sẽ nhận thông tin và khi nào cập nhật.

**Giải phóng người không phải kết thúc incident.** Có thể chuyển từ đội phản ứng lớn sang nhóm theo dõi gọn khi vẫn còn cần xác minh khôi phục và đối soát.

## 11. Case study: checkout lỗi lan vùng trong lúc thiếu người có quyền dữ liệu

Tình huống sau là **mô phỏng học tập**, không phải sự cố thật. Mã, thời điểm, chỉ số và ngưỡng chỉ để minh họa cách quyết định; **tiêu chí severity và quyền phải dùng theo policy tổ chức thực tế**.

Một nền tảng thương mại điện tử có Gateway, Payments API, Transaction DB và Callback Queue. Checkout APAC bắt đầu lỗi; on-call tuyên bố `INC-20260416-0042` lúc **09:12 ICT**, severity tạm `SEV-2`. IC và Ops đã ACK; DBA đang giữ một nhiệm vụ đối soát; Comms chuẩn bị cập nhật cho CS.

### 11.1. Bức tranh ban đầu

```text
[SITREP #1] INC-20260416-0042 | as of 09:16 ICT
Severity: SEV-2 (tạm) | State: INVESTIGATING
Impact confirmed: Checkout APAC lỗi tăng; Gateway 5xx khoảng 16%
                  request trong cửa sổ 09:11–09:15.
Unknown: số khách hàng, root cause, trạng thái giao dịch timeout.
Objectives:
  - O1: ngăn lỗi lan rộng, owner @ops-lead.
  - O2: bảo vệ tính toàn vẹn giao dịch, owner @db-oncall.
Resources:
  - IC @ic-a (ACK), Ops @ops-a (ACK), DB @db-a (ACK), Comms @comms-a (ACK).
Next update: 09:26 ICT | Evidence: <dashboard> <timeline>
```

Bản đầu chỉ biết một vùng và chưa có rủi ro dữ liệu được chứng minh. Nhóm ưu tiên dừng rollout và phân tích routing, đồng thời kiểm tra an toàn giao dịch.

### 11.2. Dòng sự kiện làm thay đổi nhu cầu ứng phó

| Giờ ICT | Dữ kiện hoặc biến động | Ý nghĩa cần tái đánh giá |
| --- | --- | --- |
| **09:18** | DB phát hiện một số request timeout đã được ghi thành công backend. | Rủi ro retry/replay chưa rõ; thêm guardrail và ưu tiên đối soát. |
| **09:21** | CS nhận phản ánh khách hàng EU; synthetic EU thất bại 4/10 mẫu. | Có thể mở rộng blast radius; chưa quy đổi thành toàn bộ EU bị ảnh hưởng. |
| **09:23** | Ops đề xuất chuyển traffic có kiểm soát khỏi pool A, nhưng pool B headroom hạn chế. | Cần phân công capacity verifier/approver, không chạy đổi traffic thiếu kiểm tra. |
| **09:25** | DBA đang điều tra nhưng không có quyền đọc callback logs; backup DBA đang xử lý incident khác. | Năng lực ứng phó thiếu dù “có hai DBA trong lịch trực”; cần escalation đúng quyền. |
| **09:28** | IC chốt điều phối bổ sung EU owner và queue-oncall; xem severity theo chính sách. | Phân công mới phải ACK, thay action queue và cadence. |
| **09:34** | Người phụ trách EU xác nhận lỗi tập trung nhóm traffic đi route A; hỗ trợ capacity check. | Củng cố phương án giảm thiểu theo phạm vi, vẫn chưa kết luận root cause. |
| **09:39** | Traffic shift có phê duyệt giảm 5xx còn khoảng 5%, synthetic một vùng vẫn lỗi. | Giảm ảnh hưởng một phần; chuyển người sang VERIFYING, chưa tuyên bố recovered. |
| **09:48** | Ops-a phải xử lý một vấn đề khác; Ops-b ACK bàn giao. | Ghi trạng thái job, guardrail và điểm theo dõi; tránh hai executor cùng sửa route. |
| **10:05** | Synthetic và đối soát giao dịch đáp ứng điều kiện khôi phục của runbook giả định. | IC xem xét chuyển pha, thông báo và giải phóng nhân lực theo tiêu chí. |

Mọi số liệu đều là ví dụ. Tỷ lệ 5xx giảm không chứng minh checkout đã phục hồi toàn bộ; một số nguồn telemetry hoặc hành trình end-to-end có thể vẫn chưa đạt điều kiện.

### 11.3. Ma trận “trước/sau” ở mốc 09:28

| Khía cạnh | Giả định lúc 09:16 | Dữ kiện mới 09:28 | Điều chỉnh |
| --- | --- | --- | --- |
| Phạm vi | APAC | Có tín hiệu EU, mức độ cần xác minh | Gọi owner EU, chia metrics theo region. |
| Rủi ro dữ liệu | Chưa rõ | Timeout có thể đã commit | Không replay, ưu tiên đối soát/idempotency. |
| Mục tiêu | Giảm 5xx | Giảm lỗi **và** tránh side effect dữ liệu | Guardrail và cách đo mới. |
| Nhân lực | Một DBA có thể làm đủ | DBA thiếu quyền callback, backup đang bận | Gọi queue-oncall, xem xét chia nhiệm vụ. |
| Thay đổi production | Có thể chuyển traffic | Pool đích có giới hạn capacity | Đánh giá headroom, phê duyệt, thực hiện từng phần. |
| Severity | SEV-2 tạm | Tác động có thể đa vùng và rủi ro dữ liệu | Người có thẩm quyền đánh giá theo policy; không tự chốt bằng cảm tính. |
| Truyền thông | CS biết APAC | Có khả năng ảnh hưởng vùng mới | Comms kiểm tra và cập nhật phạm vi đã xác minh, giữ mốc thông tin. |

Đây là **lý do tổ chức lại nguồn lực**, không chỉ thêm một dòng trong SITREP. Nếu không có owner EU hoặc người có quyền queue, hành động kiểm chứng sẽ tiếp tục bị chặn dù nhóm có nhiều kỹ sư Gateway.

### 11.4. Mẫu trao đổi trong kênh chỉ huy

```text
09:21 [EARLY IMPACT ALERT] INC-20260416-0042
Synthetic EU thất bại 4/10 lượt 09:18–09:21; CS có phản ánh tương ứng.
Chưa xác nhận phạm vi EU thực tế. Đề nghị IC rà severity và gọi EU owner.

09:25 [RESOURCE GAP] INC-20260416-0042 | INV-DB-02
@db-a ACK và đang đối soát; thiếu quyền callback logs.
@db-backup đang xử lý incident khác, chưa thể nhận thêm.
Cần queue-oncall hoặc người có quyền đọc theo quy trình.
Guardrail: Không replay. Báo lại 09:35.

09:28 [IC REASSESSMENT]
Giữ mục tiêu bảo vệ dữ liệu và giảm ảnh hưởng. Đặt INV-EU-01
chờ @eu-oncall ACK, gọi queue-oncall hỗ trợ INV-DB-02.
Ops chuẩn bị traffic shift từng phần nhưng chưa chạy nếu chưa đủ approval.
Severity đánh giá lại theo policy; Comms xác nhận ảnh hưởng trước khi phát.
Cập nhật tiếp 09:38 hoặc ngay khi ảnh hưởng/rủi ro đổi.

09:34 [ACK/RESULT INV-EU-01]
@eu-oncall nhận trách nhiệm; synthetic EU lỗi tập trung nhóm route A.
Đã phân vùng dữ kiện; cần Ops xét phạm vi traffic shift theo capacity.

09:39 [MITIGATION RESULT]
Traffic shift trong phạm vi đã duyệt; 5xx cải thiện.
Synthetic một vùng chưa đạt, backlog còn phải đối soát.
KHÔNG kết luận phục hồi; owner verification @ops-verifier báo 09:48.
```

Người đọc thấy **vì sao thêm người, ai phải ACK và kết quả làm đổi phương án thế nào**. Nếu IC chuyển severity, cần thêm bản ghi quyết định chính thức với policy mapping và giờ hiệu lực; không coi việc “đang đánh giá” là đã chuyển cấp.

### 11.5. Từ tăng lực lượng sang giảm lực lượng có kiểm soát

Lúc 09:28, sự cố cần nhiều chuyên môn hơn: EU, queue, DB, capacity, Comms. Sau khi mitigation ổn định, giữ mọi SME trong bridge có thể không còn cần thiết. IC thực hiện:

1. Xác định task nào DONE và không còn phụ thuộc vào chuyên gia đó.
2. Chuyển Ops sang VERIFYING/MONITORING, vẫn có owner theo dõi, mốc kiểm tra và đường gọi lại.
3. Giữ DB/queue đến khi kiểm chứng dữ liệu, **không hạ ưu tiên chỉ vì 5xx giảm**.
4. Bàn giao cho Ops-b đã ACK, xác minh không có pipeline/job từ Ops-a còn chạy và không có hai người cùng sửa routing.
5. Công bố lịch cập nhật mới theo mức rủi ro/chính sách, giữ cam kết đã phát cho CS.
6. Khi đủ tiêu chí, người có thẩm quyền chốt recovered/resolved, Comms truyền thông và chuyển action items hậu kiểm sang owner riêng.

**Thêm người đúng lúc và giải phóng đúng lúc** đều là quyết định nguồn lực. Cả hai cần dựa trên trạng thái việc và rủi ro thực, không theo cảm giác “đông người thì an toàn hơn”.

## 12. Các trường hợp đặc biệt

### 12.1. Tình hình “xanh” nhưng người dùng vẫn báo lỗi

Đừng hạ mức độ chỉ vì dashboard đạt baseline. Kiểm tra cửa sổ/sampling, synthetic theo hành trình, vùng bị ảnh hưởng, backlog, báo cáo CS và trạng thái dữ liệu. Tái đánh giá có thể kết luận cần **chuyển kỹ sư từ quan sát metric sang xác minh trải nghiệm người dùng**, không cần mở thêm cuộc điều tra root cause rộng.

### 12.2. Alert tăng do telemetry lỗi, chưa chứng minh dịch vụ lỗi

Không vội tăng severity chỉ dựa vào một chuỗi cảnh báo không tin cậy; đồng thời không giả định dịch vụ khỏe. Đánh giá nguồn độc lập, kiểm tra tính toàn vẹn của monitoring và tạo một task khôi phục quan sát. Nếu không đủ dữ liệu để loại trừ ảnh hưởng nghiêm trọng, áp dụng quy tắc thận trọng và escalation của tổ chức.

### 12.3. Có nguy cơ bảo mật hoặc dữ liệu nhạy cảm

Một incident khả dụng có thể chuyển thành hoặc liên quan sự cố an ninh. IC phải tuân theo playbook an ninh/riêng tư, hạn chế quyền xem chứng cứ, xác định vai trò được phép quyết định và nghĩa vụ thông báo. Không đăng token/PII/log giao dịch nhạy cảm vào kênh rộng. Việc tăng Security/Privacy Lead là **bổ sung luồng chuyên môn**, không phải tự động kết luận có vi phạm dữ liệu.

### 12.4. Tăng nguồn lực quá nhanh gây loạn kênh

Một đợt page lớn có thể khiến hàng chục người cùng đưa giả thuyết và đề xuất thao tác. IC chỉ định **lead theo nhánh**, nhiệm vụ/đầu ra cho từng người, cơ chế ACK, hàng đợi hành động và kênh phụ phù hợp. Giữ một kênh chỉ huy và timeline chuẩn; cho người không có việc quan trọng rời bridge.

### 12.5. Nguồn lực có kỹ năng nhưng không có quyền

Không trao tài khoản hoặc chia sẻ thông tin xác thực chỉ để “chạy nhanh”. Gọi người có thẩm quyền, dùng quy trình emergency access đã ban hành nếu có, ghi audit trail. Trong lúc chờ, người có kỹ năng có thể chuẩn bị phương án, rủi ro, điều kiện rollback và phép đo mà không vượt quyền.

### 12.6. Nhà cung cấp đang suy giảm, ETA chưa đáng tin

Có thể cần liaison làm việc với vendor, nhưng không chuyển toàn bộ đội điều tra thành người đợi câu trả lời. Tìm biện pháp giảm ảnh hưởng an toàn ở phía mình; cập nhật rõ **phần phụ thuộc bên ngoài, điều đã biết, blocker và lần cập nhật tiếp**. Không lấy ETA chưa xác nhận từ vendor làm cam kết khôi phục với khách hàng.

### 12.7. Nhiều incident liên quan nhưng chưa rõ nên gộp

Đầu tiên giữ ID và owner riêng để không mất lịch sử. Tái đánh giá mối liên hệ bằng chứng kỹ thuật và tác động. Nếu chính sách quyết định gộp, phải xác định bản ghi chính, alias/liên kết, severity, kênh chỉ huy và chủ việc còn mở; không xóa timeline hoặc giả định hai sự cố cùng nguyên nhân chỉ vì trùng thời gian.

## 13. Mẫu dữ liệu có cấu trúc cho một lần tái đánh giá

Ví dụ YAML dưới đây là **hồ sơ vận hành minh họa**, không phải metadata của bài học và không yêu cầu mọi incident tool có cùng schema:

```yaml
incident_id: INC-20260416-0042
reassessment_id: R-03
as_of: "2026-04-16T09:28:00+07:00"
trigger:
  type: impact_expansion_and_resource_gap
  summary: "Synthetic EU lỗi; thiếu quyền đọc callback"
current:
  severity: SEV-2
  state: INVESTIGATING
  severity_review_status: pending_authorized_decision
impact:
  confirmed:
    - "Checkout APAC tăng lỗi"
    - "Một số request timeout trong mẫu đã commit backend"
  estimated:
    - "Chưa định lượng số khách hàng ảnh hưởng"
  unconfirmed:
    - "Phạm vi ảnh hưởng EU"
    - "Nguy cơ ghi trùng sau retry"
  evidence:
    - source: "<gateway-dashboard>"
      window: "2026-04-16T09:23:00+07:00/2026-04-16T09:27:00+07:00"
    - source: "<synthetic-eu>"
      window: "2026-04-16T09:26:00+07:00/2026-04-16T09:28:00+07:00"
resources:
  command:
    owner: ic-oncall
    acknowledged: true
  operations:
    owner: ops-lead
    acknowledged: true
    risk: "Đang giữ nhiều production changes"
  transaction_integrity:
    owner: db-oncall
    acknowledged: true
    blocker: "Thiếu callback read access"
  eu_investigation:
    proposed_owner: eu-oncall
    acknowledged: false
  communications:
    owner: comms-oncall
    acknowledged: true
actions:
  - task: INV-DB-02
    decision: continue
    guardrail: "Không replay trước khi đối soát và phê duyệt"
  - task: INV-EU-01
    decision: assign_and_request_ack
    report_by: "2026-04-16T09:36:00+07:00"
  - task: MIT-REPLAY-03
    decision: keep_blocked
  - task: MIT-TRAFFIC-04
    decision: require_capacity_and_approval
next_reassessment_at: "2026-04-16T09:38:00+07:00"
incident_record_url: "<incident-record>"
decision_log_url: "<timeline>"
```

Công cụ triển khai thật nên có **nguồn trạng thái chuẩn, dấu vết phiên bản, quyền và timestamp thực tế**. Nếu tự động lấy số liệu và đề xuất severity, cần người có thẩm quyền xác nhận quyết định; bot không nên tự nâng/hạ mức độ hoặc coi người được đề xuất là đã ACK khi chưa có xác nhận.

### 13.1. Kiểm tra tính nhất quán của một bản tái đánh giá

- Severity hiện tại khớp incident record; severity đề xuất và severity đã chốt được phân biệt.
- Mỗi con số có **đơn vị, nguồn, cửa sổ đo và phạm vi**.
- Dữ kiện mới được gắn nhãn xác nhận/ước lượng/giả thuyết.
- Bản đồ phụ thuộc và nguồn lực phản ánh các vùng/service mới bị ảnh hưởng.
- Không gắn owner mới là “đang làm” khi chưa ACK.
- Có người xử lý từng blocker, thời điểm báo lại và đường escalation.
- Hành động production có quyền duyệt và giới hạn; không sinh hai executor xung đột.
- Các mốc SITREP/Comms đã hứa được giữ hoặc công bố sửa lịch rõ ràng.
- Kết luận “đã cải thiện” và “đã khôi phục” có bằng chứng/tình trạng riêng.
- Thông tin nhạy cảm ở nơi có quyền phù hợp; timeline giữ quyết định và đường dẫn chứng cứ.

## 14. Đo chất lượng tái đánh giá và cải tiến runbook

Không đánh giá hiệu quả tái phân bổ bằng “đã page bao nhiêu người”. Chỉ số hữu ích cần trả lời **bằng chứng thay đổi có dẫn tới quyết định và nguồn lực phù hợp đúng lúc không**.

| Chỉ số / câu hỏi | Giá trị cải tiến | Cần tránh diễn giải sai |
| --- | --- | --- |
| Thời gian từ tín hiệu tác động mới tới IC nhận biết | Chất lượng đường báo khẩn | Phân biệt lúc sự kiện xảy ra, lúc phát hiện và lúc báo. |
| Thời gian từ xác nhận cần SME tới owner ACK | Hiệu quả lịch trực, backup và escalation | ACK nhanh không bảo đảm có đủ quyền/khả năng. |
| Tỷ lệ task P0 có owner, guardrail và `report_by` | Khả năng thực thi và theo dõi ưu tiên | Điền đủ trường chưa có nghĩa đã giảm ảnh hưởng. |
| Số task bị chặn vì quyền hoặc tool | Khả năng chuẩn bị runbook/quyền truy cập | Đánh giá theo bối cảnh bảo mật, không khuyến khích bỏ quyền. |
| Số lần chuyển severity có căn cứ và timeline | Tính nhất quán với chính sách | Không nên tối ưu “càng ít đổi cấp càng tốt” khi tác động thực đổi. |
| Tải công việc đồng thời của từng owner | Phát hiện nút thắt và rủi ro chuyển ngữ cảnh | Không biến WIP thành chỉ số đánh giá cá nhân độc lập. |
| Tỷ lệ bàn giao có ACK và trạng thái job được kiểm chứng | Giảm khoảng trống trách nhiệm | Cần xét chất lượng bàn giao, không chỉ có tin nhắn. |
| Thời gian giữ chuyên gia sau khi hết nhu cầu | Khả năng giải phóng nguồn lực và bảo vệ lịch trực | Không giải phóng quá sớm khi còn kiểm chứng quan trọng. |
| Tỷ lệ phát hiện rủi ro mới làm đổi guardrail kịp thời | Hiệu quả học từ bằng chứng trong lúc ứng phó | Không khuyến khích ra quyết định vội từ dữ liệu chưa đủ. |

Trong **postmortem không đổ lỗi**, nên tìm nguyên nhân hệ thống: vì sao thiếu người đúng kỹ năng, lịch trực không có backup, quyền truy cập gây blocker, công cụ che dấu vùng lỗi, hay action board giữ owner cũ. Chuyển kết quả thành **cải tiến runbook, lịch trực, đào tạo chéo, quan sát và diễn tập**, có người chịu trách nhiệm và điểm kiểm tra.

### 14.1. Những phản mẫu thường gặp

| Phản mẫu | Rủi ro | Cách điều chỉnh |
| --- | --- | --- |
| “Đã chấm SEV-2 lúc đầu thì giữ nguyên tới cuối.” | Không phản ánh ảnh hưởng hoặc nguy cơ lan rộng | Đánh giá lại khi có trigger, chốt theo policy và ghi lý do. |
| “5xx đã giảm, cắt hết quân số.” | Bỏ sót backlog, transaction integrity hoặc tái phát | Giữ owner xác minh và monitoring theo tiêu chí runbook. |
| “Thêm tất cả mọi người vào war room.” | Quá tải IC, xung đột thao tác, gián đoạn | Mời theo kỹ năng/nhiệm vụ, chỉ định lead và ACK. |
| “Có tên trong lịch trực nghĩa là có nguồn lực.” | Chủ việc chưa nhận hoặc bị kéo sang incident khác | Xác nhận availability, quyền, WIP và ACK. |
| “Thiếu DBA thì cứ chạy replay để giảm backlog.” | Có thể làm ghi trùng hoặc hỏng dữ liệu | Giữ guardrail, escalation đúng quyền, tìm giảm thiểu khác. |
| “Hạ severity vì biểu đồ im lặng.” | Telemetry có thể đang mất dữ liệu | Ghi trạng thái quan sát, kiểm tra nguồn độc lập. |
| “Chỉ đổi owner trên bảng, không handoff.” | Khoảng trống và thao tác production xung đột | Bàn giao có ACK, kiểm tra trạng thái job và mốc hiệu lực. |
| “Vendor nói sắp xong nên báo ETA chắc chắn.” | Tạo lời hứa thiếu cơ sở | Ghi mức tin cậy, cam kết mốc cập nhật thay vì ETA. |
| “Một SME có thể làm IC, Ops, DB và Comms cả ca.” | Nút thắt, giảm quan sát tổng thể, mệt mỏi | Tách vai khi tải tăng, gọi backup và bảo vệ năng lực điều phối. |
| “Đánh giá lại mỗi phút dù không có tín hiệu mới.” | Nhiễu, tiêu tốn thời gian, thay đổi ưu tiên liên tục | Dùng trigger và cadence phù hợp, giữ kế hoạch khi còn an toàn. |

## 15. Checklist tái đánh giá dùng trong ca trực

**Khi xuất hiện thay đổi:**

- [ ] Có incident ID, `as_of` và trigger rõ, đã báo IC ngay nếu tác động/rủi ro nghiêm trọng.
- [ ] Phân biệt điều đã xác nhận, ước lượng, giả thuyết và điều chưa biết.
- [ ] Đã so sánh phạm vi, chức năng, người dùng và phụ thuộc trước/sau.
- [ ] Dữ liệu có nguồn, cửa sổ, đơn vị và đánh giá độ mới/độ tin cậy.
- [ ] Đã kiểm tra an ninh, dữ liệu, tài chính/nghiệp vụ và khả năng lan rộng.
- [ ] Xem severity theo policy, chưa gắn thay đổi cấp khi người có quyền chưa chốt.

**Khi đánh giá nguồn lực:**

- [ ] IC/Ops/Investigation/Comms/Scribe có người nhận thực sự, không chỉ được tag.
- [ ] Biết ai đang kiêm nhiều việc, WIP, task P0, phụ thuộc và mốc báo lại.
- [ ] Có kỹ năng, quyền, approver, công cụ và capacity hệ thống cho phương án.
- [ ] Đã kiểm tra nhu cầu từ incident khác, ca sắp đổi và khả năng nhà cung cấp.
- [ ] Task bị chặn có người giải quyết và đường chuyển cấp theo runbook.
- [ ] Không huy động người chỉ để tăng số lượng, mỗi người thêm có nhiệm vụ/đầu ra.

**Sau quyết định:**

- [ ] Công bố điều gì đổi và vì sao: severity, mục tiêu, priority, resource, cadence, guardrail.
- [ ] Mọi nhiệm vụ mới/chuyển người có owner ACK và `report_by`.
- [ ] Việc bị hủy/hoãn được báo để owner không tiếp tục thao tác cũ.
- [ ] Các production changes xung đột được kiểm soát, quyền/approval vẫn đúng.
- [ ] SITREP, action board, timeline và Comms dùng cùng phiên bản tình hình.
- [ ] Có mốc đánh giá lại hoặc trigger theo sự kiện; kết quả phân bổ mới được kiểm chứng.
- [ ] Khi ổn định, giải phóng nguồn lực có kiểm soát, giữ owner theo dõi và nhiệm vụ hậu kiểm.

## 16. Bài tập thực hành và tự đánh giá

### Bài tập A — Đổi tác động, đổi người hay đổi mục tiêu?

Incident `INC-20260416-0081` được tuyên bố cho Auth API tại EU. Ban đầu synthetic login thất bại một phần, severity tạm đã được chốt theo policy giả định. Sau 12 phút, CS nhận phản ánh từ khu vực khác; metrics tại khu vực đó bị trễ 8 phút.

**Yêu cầu:** Viết một bản `[REASSESSMENT]` tối đa 12 dòng, có trigger, dữ kiện xác nhận/chưa xác nhận, ảnh hưởng mới cần đo, mục tiêu, chuyên gia cần gọi và thời điểm đánh giá tiếp. Không tự kết luận toàn bộ người dùng vùng mới bị ảnh hưởng.

*Gợi ý đáp án:* Nêu phản ánh CS là tín hiệu thực cần xác minh; telemetry trễ làm giảm độ tin cậy của kết luận “vùng mới khỏe”. Giao owner xác minh synthetic/client segmentation, rà dependency và review severity theo policy; giữ các guardrail, cam kết SITREP tiếp theo. Owner mới cần ACK.

### Bài tập B — Tác động giảm nhưng nguồn lực chưa thể giảm

Sau rollback, 5xx của Payments giảm về ngưỡng vận hành, nhưng backlog callback chưa đối soát, một số client timeout đã commit. IC đề xuất giải phóng toàn bộ DBA vì “đã hết lỗi”.

**Yêu cầu:** Nêu quyết định khác với lý do dựa trên dữ kiện, và chỉ ra khi nào có thể giải phóng DBA.

*Gợi ý đáp án:* Giữ đầu mối DB/reconciliation cho tới khi kiểm tra transaction integrity, retry/idempotency và backlog đạt điều kiện an toàn theo runbook. Có thể thu hẹp nhân lực điều tra không còn cần, nhưng giữ task có owner và mốc. Giải phóng DBA khi đầu ra được xác nhận hoặc đã bàn giao có ACK tới người có quyền phù hợp.

### Bài tập C — Ba việc P0, một chuyên gia

Một SRE duy nhất vừa giữ Ops Lead, vừa phải duyệt emergency change, vừa phân tích routing; cùng lúc có incident thứ hai ở Auth. Mỗi cuộc họp đều gọi người này.

**Yêu cầu:** Đề xuất kế hoạch phân lại việc, quản lý WIP và chuỗi escalation.

*Gợi ý đáp án:* Xác định quyết định nào cần thẩm quyền SRE, công việc nào SME khác có thể chuẩn bị; tách IC/Ops nếu policy và nhân lực cho phép, gọi backup/phê duyệt thay thế phù hợp, hoãn điều tra root cause không trọng yếu, giữ một đầu mối điều phối thay đổi production và bàn giao những task chuyển người. Điều phối ưu tiên liên incident theo tác động/rủi ro, không theo nhóm nào nhắn nhiều hơn.

### Bài tập D — Nâng severity khi chưa có đủ dữ liệu

Tỷ lệ checkout lỗi tại APAC tăng; synthetic EU vừa bắt đầu thất bại nhưng sample nhỏ. Có dấu hiệu rủi ro ghi trùng, chưa chứng minh có giao dịch đã ghi trùng. Một người nói “nâng SEV-1 ngay”, người khác nói “không đủ bằng chứng nên cứ SEV-3”.

**Yêu cầu:** Thiết kế cách ra quyết định an toàn mà không tự phát minh ngưỡng severity.

*Gợi ý đáp án:* Trước hết rà policy chính thức: tác động nghiệp vụ, nguy cơ dữ liệu, khả năng lan rộng và tiêu chí xác nhận. Gọi người có quyền chốt, ghi bằng chứng/giới hạn, bảo vệ dữ liệu trong lúc điều tra và dùng mức ưu tiên ứng phó thận trọng theo quy định. Công bố severity thực đã được chốt, người phải huy động và thời điểm xem lại; không đổi cấp chỉ dựa cảm xúc hoặc một biểu đồ đơn lẻ.

### Bài tập E — Owner rời ca khi production change chưa hoàn tất

Ops-a đã gửi yêu cầu chuyển traffic. Terminal timeout nên chưa rõ server đã thực thi hay chưa. Ops-a sắp hết ca; Ops-b đang được gọi nhưng chưa ACK.

**Yêu cầu:** Viết quy trình bàn giao để không có hai executor cùng thao tác.

*Gợi ý đáp án:* Đặt kết quả thao tác là “chưa xác minh”, kiểm tra server-side job ID/audit/revision trước khi retry; giữ guardrail và không phát thay đổi xung đột. Gọi Ops-b, yêu cầu kiểm tra quyền/công cụ và ACK, ghi giờ chuyển giao; nếu chưa có ACK, IC giữ người điều phối tạm theo runbook. Không suy terminal timeout là lệnh thất bại.

### Bài tập F — Diễn tập thích ứng nguồn lực

Chia nhóm thành IC, Ops, Investigation, DB/Queue, Communications, Scribe và người điều phối nguồn lực. Người hướng dẫn phát lần lượt bốn gói dữ kiện:

1. Checkout APAC lỗi tăng, phạm vi chưa rõ.
2. Xuất hiện phản ánh EU và nghi vấn dữ liệu timeout đã commit.
3. DB on-call thiếu quyền, Ops đang gánh hai hành động và incident khác xuất hiện.
4. Sau mitigation, 5xx cải thiện nhưng backlog còn tồn tại; đến điểm đổi ca.

Ở mỗi vòng, nhóm phải:

- Cập nhật **impact matrix**: confirmed/estimated/unknown, phạm vi và xu hướng.
- Rà severity theo policy giả định đã được người hướng dẫn cung cấp; nêu ai có quyền chốt.
- Rà **resource matrix**: ai ACK, WIP, skills/quyền, blocker và năng lực còn lại.
- Đề xuất tối đa ba quyết định quan trọng: thêm người, đổi priority, giữ guardrail, escalation, hoặc giải phóng nguồn lực.
- Phát hành một bản `[REASSESSMENT]`, cập nhật task board/SITREP và mốc báo tiếp.
- Bàn giao ít nhất một task có ACK, kiểm tra trạng thái thao tác trước khi đổi executor.

Quan sát viên đánh giá xem người đến muộn có thể trả lời: **Tác động hiện tại khác lúc bắt đầu ở đâu? Rủi ro mới là gì? Severity có được chốt theo policy chưa? Ai đủ quyền và thực sự đang chịu trách nhiệm? Nút thắt nào cản khôi phục? Mốc xem lại khi nào?**

### Câu hỏi tự kiểm tra

1. Vì sao giảm 5xx chưa đủ để kết luận có thể hạ severity hoặc giải phóng nguồn lực?
2. Ba tầng “impact – response demand – response capacity” liên hệ với nhau như thế nào?
3. Một người có tên trong lịch trực đã được tính là nguồn lực sẵn dùng chưa? Cần xác nhận gì?
4. Khi hai nguồn metric và báo cáo khách hàng mâu thuẫn, IC nên làm gì trước khi đổi kế hoạch?
5. Những trigger nào buộc đánh giá lại ngay thay vì chờ SITREP định kỳ?
6. Tại sao tăng số người trong kênh có thể làm hiệu suất ứng phó giảm?
7. Khi thiếu approver hoặc quyền dữ liệu, có nên tự vượt quy trình để khôi phục nhanh không?
8. Khi có hai incident tranh cùng SME, những dữ kiện nào cần dùng để phân ưu tiên?
9. Sự khác nhau giữa thay đổi severity, chuyển sang monitoring và xác nhận resolved là gì?
10. Tại sao việc chuyển owner cần ACK và xác minh trạng thái job nếu có can thiệp production?
11. Những bằng chứng nào nên giữ trong timeline để giải thích quyết định phân lại nguồn lực ở postmortem?
12. Khi nào nên gọi thêm người và khi nào nên trả người về lịch trực?

**Kết quả mong đợi:** Người học có thể chủ động nhận biết khi giả định cũ không còn đúng, đánh giá lại **tác động đối với người dùng và năng lực ứng phó thực tế**, rồi điều chỉnh severity, mục tiêu, nhân lực, quyền, thứ tự hành động và truyền thông bằng quyết định có căn cứ. Nhờ đó Incident Command vừa huy động đúng nguồn lực khi tình huống xấu đi, vừa thu hẹp đội ứng phó an toàn khi hệ thống ổn định, không đánh đổi tính toàn vẹn dữ liệu hay khả năng truy vết.
