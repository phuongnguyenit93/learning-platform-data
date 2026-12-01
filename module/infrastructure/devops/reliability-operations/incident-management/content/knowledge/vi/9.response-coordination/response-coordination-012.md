# Chuyển cấp khi không có tiến triển hoặc vượt thẩm quyền

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **chuyển cấp (escalation)** với việc nhắc tiến độ, giao lại nhiệm vụ, nâng mức nghiêm trọng (severity) hoặc thông báo cho quản lý; xác định kết quả thực tế mong đợi của một lần chuyển cấp.
2. Nhận ra tình huống **không có tiến triển đủ để ra quyết định**, bao gồm điều tra bế tắc, mitigation không cải thiện, blocker kéo dài, không có người nhận việc, telemetry thiếu và phụ thuộc bên ngoài chưa phản hồi.
3. Xác định các tình huống **vượt quyền thao tác hoặc quyền quyết định**, trong đó Incident Commander (IC) phải huy động đúng người có thẩm quyền thay vì tự cho phép thao tác ngoài runbook.
4. Chọn đúng **đường chuyển cấp kỹ thuật, vận hành, nguồn lực, phê duyệt thay đổi, an ninh/dữ liệu, nhà cung cấp hoặc quản trị sự cố**, cùng mốc cần ACK và đường dự phòng theo chính sách.
5. Soạn **yêu cầu hỗ trợ có thể hành động**: incident ID, impact, những gì đã thử, blocker, rủi ro chờ đợi, quyết định cần, lựa chọn đề xuất, người nhận, mốc phản hồi và phương án giữ an toàn.
6. Giữ trách nhiệm, guardrail, hàng đợi hành động, nhịp SITREP và truyền thông liên tục trong thời gian chờ chuyển cấp; xác nhận việc chuyển giao hoặc quyền phê duyệt **đã có hiệu lực** trước khi thực hiện.
7. Thực hành hai kịch bản điều phối khi sự cố không có tiến triển và khi phương án giảm thiểu vượt thẩm quyền; ghi dữ liệu phục vụ postmortem không đổ lỗi và cải tiến runbook.

Bài thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực chung hướng tới quản lý sự cố dịch vụ từ phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời bao gồm truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào việc **làm cho một tình huống bị chặn hoặc vượt quyền có người đủ khả năng và thẩm quyền giải quyết**, không đơn thuần chuyển tiếp cảnh báo.

> **Nguyên tắc:** Chuyển cấp là **một quyết định điều phối để mở khóa tiến độ hoặc bảo vệ an toàn**. Chuyển cấp đúng nghĩa khi người nhận biết **cần quyết định/hỗ trợ điều gì**, đã xác nhận tiếp nhận, và người chỉ huy vẫn biết **ai đang chịu trách nhiệm cho đến khi vấn đề được giải quyết**.

---

## 1. Hiểu đúng về chuyển cấp trong ứng phó sự cố

Khi dịch vụ đang suy giảm, kỹ sư có thể dành nhiều thời gian phân tích, nhưng không tìm ra nguyên nhân. Một phương án giảm thiểu khác có thể đã sẵn sàng, nhưng cần quyền thay đổi production mà người trực không có. Hoặc có thể một service phụ thuộc thuộc nhà cung cấp bên ngoài, không ai trong phòng có khả năng truy cập để sửa.

**Escalation** là việc đưa một nhu cầu, rủi ro, quyết định hoặc nhiệm vụ chưa thể giải quyết ở cấp hiện tại đến **đúng người, vai trò hoặc cơ chế có năng lực/quyền hạn** để tiếp tục xử lý. Nó có thể diễn ra **ngang cấp chuyên môn** (gọi đúng SME) hoặc **lên cấp quản trị/thẩm quyền** (xin phê duyệt, phân bổ nhân lực, quyết định rủi ro), không nhất thiết là báo cáo “lên sếp”.

### 1.1. Chuyển cấp khác gì các hành động gần giống?

| Hoạt động | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Nhắc tiến độ** | Nhắc người đang sở hữu việc báo lại đúng mốc | “`INV-03` vui lòng cập nhật theo `report_by 09:25`.” |
| **Chuyển giao (handoff)** | Thay người chịu trách nhiệm có ACK và bối cảnh đầy đủ | Ops-a bàn giao job cho Ops-b khi hết ca. |
| **Chuyển cấp kỹ thuật** | Gọi người có kiến thức, quyền hoặc công cụ còn thiếu | Cần DBA hiểu cơ chế commit khi client timeout. |
| **Chuyển cấp quyền quyết định** | Đưa yêu cầu GO/NO-GO tới đúng người được ủy quyền | Xin duyệt emergency traffic shift vượt phạm vi operator. |
| **Chuyển cấp nguồn lực** | Giải quyết thiếu năng lực, xung đột lịch trực hoặc nhiều incident | Hai SEV lớn cùng cần một Gateway SME; yêu cầu phân bổ backup. |
| **Nâng severity** | Đổi phân cấp mức ảnh hưởng theo chính sách | Tác động lan sang nhiều vùng, người có quyền chốt severity mới. |
| **Thông báo quản lý** | Cung cấp tình hình theo quy tắc quản trị hoặc nghĩa vụ | Lãnh đạo được cập nhật tác động, nhưng không phải lúc nào cũng là approver. |

Một sự cố có thể **giữ nguyên severity nhưng vẫn cần chuyển cấp ngay**: ví dụ thiếu người có quyền phê duyệt hành động cần thiết. Ngược lại, nâng severity có thể **kích hoạt các yêu cầu escalation bổ sung** theo runbook, nhưng không tự trao quyền thao tác mới cho IC hoặc engineer.

### 1.2. Dấu hiệu của một escalation tốt

Một yêu cầu chuyển cấp hữu ích trả lời được:

- **Vì sao gọi ngay bây giờ?** Tác động nào đang tiếp diễn, rủi ro nào đang tăng hoặc mốc nào bị chặn?
- **Cần gì từ người nhận?** Kiến thức, quyền truy cập, phê duyệt, quyết định, nguồn lực hay hỗ trợ vendor?
- **Đã biết và đã thử gì?** Bằng chứng có nguồn, giả thuyết đã bác bỏ, mitigation đã áp dụng, giới hạn hiện tại.
- **Không được làm gì trong lúc chờ?** Guardrail nào đang bảo vệ dữ liệu và người dùng?
- **Khi nào cần xác nhận nhận việc hoặc ra quyết định?** Mốc theo policy và tình hình thật, có người dự phòng nếu không phản hồi.
- **Ai giữ ownership hiện tại?** IC, task owner và người nhận mới khác nhau thế nào?
- **Kết quả sẽ được ghi ở đâu?** Incident record, decision log, action board và SITREP.

Một thông điệp “Lỗi to quá, ai vào giúp?” chưa đủ vì **không xác định đầu ra hoặc người có khả năng giải quyết nút thắt**.

### 1.3. Chuyển cấp không phải thất bại của người trực

Một hệ thống phức tạp khó có thể do một người biết hết. Quyền thay đổi dữ liệu, phê duyệt rủi ro, quyền truy cập bảo mật và năng lực hạ tầng thường được phân tách có chủ đích. **Gọi hỗ trợ đúng lúc là kỹ năng vận hành**.

Trong postmortem không đổ lỗi, nên hỏi vì sao đường hỗ trợ bị chậm hoặc khó tìm, thay vì coi việc cần escalation là biểu hiện yếu kém cá nhân.

## 2. Nhận diện “không có tiến triển” bằng kết quả và quyết định

**Không có tiến triển** không đồng nghĩa “không có thông điệp mới trong vài phút”. Một đội có thể đang chạy phép thử cần thời gian. Ngược lại, rất nhiều tin nhắn “đang kiểm tra” có thể che việc **chưa thu được bằng chứng mới, chưa giảm ảnh hưởng và chưa có đường quyết định**.

Đánh giá tiến triển phải đặt cạnh **mục tiêu và thời hạn báo đã giao**.

### 2.1. Phân biệt bốn loại bế tắc

| Tình huống | Dấu hiệu có thể xác minh | Vì sao cần chuyển cấp hoặc đổi kế hoạch? |
| --- | --- | --- |
| **Investigation stall** | Nhiều phép thử không phân biệt được giả thuyết; thiếu quyền, kỹ năng hoặc dữ liệu | Cần chuyên gia, nguồn dữ liệu khác, thu hẹp câu hỏi hoặc chuyển trọng tâm sang mitigation có thể làm an toàn. |
| **Mitigation stall** | Thao tác đã làm nhưng impact không cải thiện hoặc làm xấu đi; phương án tiếp bị chặn | Cần đánh giá lại phương án, quyền quyết định, tài nguyên hoặc bảo đảm rollback. |
| **Coordination stall** | Nhiệm vụ chưa có ACK, hai nhóm đưa thay đổi xung đột, không ai chốt thứ tự | Cần IC/change coordinator/owner mới và đường phê duyệt. |
| **External dependency stall** | Nhà cung cấp, hệ thống dùng chung hoặc nhóm khác chưa phản hồi; đội hiện tại không điều khiển được | Cần đầu mối escalation chính thức, biện pháp giảm tác động tại phía mình và lịch liên lạc riêng. |

Một khoảng thời gian chờ có thể hợp lý nếu phép đo cần cửa sổ quan sát đủ dài. Điều quan trọng là **có giả thuyết cụ thể, ai chịu trách nhiệm, khi nào có kết quả có ích và kết quả nào sẽ thay đổi quyết định**.

### 2.2. Các tín hiệu cần đánh giá sớm

- Task P0 đã tới `report_by` nhưng không có thông tin, owner im lặng hoặc không thể liên lạc.
- Sau một vòng điều tra, đội chưa thể trả lời **phép thử nào tiếp theo có khả năng thay đổi GO/NO-GO**.
- Một giải pháp vừa thực thi **không giảm tác động** theo phép đo phù hợp; tăng số lần chạy lại không có căn cứ.
- Vùng/nhóm người dùng mới bị ảnh hưởng, severity hoặc rủi ro dữ liệu tăng.
- Dashboard, log, tracing, quyền truy vấn hoặc pipeline không hoạt động, làm mất năng lực xác minh.
- Cần emergency change, quyết định về dữ liệu, Security/Privacy hoặc tài nguyên mà nhóm hiện tại **không có thẩm quyền**.
- Nhân lực phải kiêm nhiều vai, có hai incident cùng cần một SME, hoặc ca trực đã đến điểm cần bàn giao.
- Một blocker được nêu nhiều lần nhưng **không có owner chịu trách nhiệm tháo**.
- Những giả thuyết chính đã được kiểm tra mà vẫn không có phương án; tác động người dùng tiếp tục tăng.

**Không đợi mốc báo định kỳ** khi có dấu hiệu mất dữ liệu, vi phạm guardrail, ảnh hưởng nghiêm trọng lan rộng hoặc thay đổi production không an toàn. Những trường hợp đó cần báo ngay theo playbook.

### 2.3. Timebox dùng để mở quyết định, không ép hành động mù

Runbook có thể quy định mốc kiểm tra tiến độ và đường paging/escalation. Nếu chưa có con số chuẩn, IC đặt **điểm xem lại có căn cứ theo severity, tốc độ diễn biến và loại phép thử**.

Ví dụ:

```text
[PROGRESS REVIEW] INC-20260416-0042 | 09:18 ICT
Mục tiêu: Xác định có thể cô lập route lỗi an toàn không.
Owner: @gateway-sme (ACK)
Cần trước 09:25 ICT: capacity pool dự phòng, trạng thái controller,
                      rủi ro đối với giao dịch và phương án đảo ngược.
Không yêu cầu trước 09:25: kết luận nguyên nhân gốc hoàn chỉnh.
Nếu thiếu dữ liệu: báo blocker, đề xuất chuyên gia/quyền cần thiết.
Báo NGAY nếu phát hiện rủi ro giao dịch hoặc thay đổi xung đột.
IC review: 09:25 để chọn GO / DEFER / NO-GO / ESCALATE.
```

Đến mốc mà chưa có kết luận, IC **không tự động cho phép rollback**. Cần phân biệt điều chưa biết có nguy hiểm cho hành động không, rồi tiếp tục kiểm tra điều kiện an toàn, chọn phương án khác hoặc chuyển cấp đúng người.

### 2.4. Đánh giá tiến triển qua câu hỏi quyết định

Với từng workstream, đặt một câu hỏi:

| Luồng | “Tiến triển” là gì? | Điều cần chuyển cấp nếu bị chặn |
| --- | --- | --- |
| **Điều tra** | Có bằng chứng ủng hộ/bác bỏ giả thuyết quan trọng, hoặc xác định chính xác điều chưa thể biết | Thiếu chuyên môn, quyền, telemetry hoặc cách phân biệt giả thuyết. |
| **Giảm thiểu** | Có phương án được đánh giá an toàn, thực thi đúng phạm vi và đo kết quả | Thiếu approval, executor, capacity hoặc phương án đảo ngược. |
| **Xác minh** | Đánh giá end-to-end, dữ liệu, backlog và ổn định theo runbook | Không có nguồn đo/tính toàn vẹn, người xác nhận hoặc quyền truy vấn. |
| **Truyền thông** | Thông tin đã xác minh/duyệt đến đúng đối tượng đúng mốc | Chưa có owner/approver hoặc dữ kiện kỹ thuật không đủ để mô tả chính xác. |
| **Điều phối** | Các mục tiêu có owner ACK, thứ tự hành động rõ, blocker được tháo | Tranh nguồn lực, hai IC/nhóm cùng muốn ghi tài nguyên hoặc không ai có quyền chốt. |

**Tiến triển không nhất thiết là “đã sửa được lỗi”.** Một kết quả **NO-GO có chứng cứ** cho một replay nguy hiểm có thể là tiến triển quan trọng vì giúp tránh làm hỏng dữ liệu.

## 3. Nhận diện đúng “vượt thẩm quyền”

IC thường có quyền **điều phối ưu tiên, phân vai và hướng xử lý**, nhưng **không mặc nhiên có quyền** thay đổi mọi production resource, phê duyệt ngoại lệ an ninh, quyết định tác động dữ liệu hoặc công bố mọi thông tin.

Vượt thẩm quyền xảy ra khi phương án hoặc yêu cầu ra quyết định nằm **ngoài quyền đã được cấp** cho owner hiện tại theo chính sách tổ chức.

### 3.1. Ma trận quyền hạn cần kiểm tra

| Loại quyết định / thao tác | Ai có thể cần tham gia* | Không được suy diễn |
| --- | --- | --- |
| Đổi severity và huy động lực lượng | IC/incident manager theo policy, người điều phối escalation nếu cần | Kỹ sư phát hiện alert có quyền tự chốt mọi severity. |
| Rollback, failover, traffic shift lớn | Change authority, SRE/Ops được ủy quyền, chủ dịch vụ, approver theo runbook | IC nói “cứ làm” đồng nghĩa phê duyệt hợp lệ. |
| Thay đổi dữ liệu, replay, backfill, xóa bảng | Chủ dữ liệu, DBA/Payments, người phê duyệt có quyền, Security/Privacy nếu liên quan | Có quyền chạy query đọc nghĩa là được phép sửa dữ liệu. |
| Emergency access / quyền quản trị | Quy trình truy cập khẩn và người cấp quyền có thẩm quyền | Vì đang SEV-1 có thể dùng tài khoản người khác hoặc bỏ audit. |
| Chuyển traffic sang vùng/nhà cung cấp khác | Chủ hạ tầng/DR authority, dữ liệu và nghiệp vụ khi cần | Phương án failover kỹ thuật đồng nghĩa đúng về quyền dữ liệu, địa lý hay hợp đồng. |
| Tạm dừng một chức năng kinh doanh trọng yếu | Người chịu trách nhiệm nghiệp vụ/rủi ro được phân quyền, IC/Ops theo policy | Engineer được toàn quyền quyết định ảnh hưởng kinh doanh. |
| Công bố khách hàng, báo cơ quan quản lý, kết luận lộ dữ liệu | Communications, Legal/Privacy/Security và người có quyền theo quy định | Một tin chat nội bộ là đủ cho thông báo công khai hoặc pháp lý. |
| Phân bổ một SME giữa hai incident lớn | Các IC và vai trò điều phối nguồn lực có thẩm quyền | Incident tạo trước hoặc ai nhắn nhiều hơn thì được ưu tiên. |

\* Tên vai trò và ma trận ủy quyền **phụ thuộc tổ chức**. Đây là khung học tập, không phải giấy phép thay đổi hệ thống hoặc một chuẩn pháp lý chung.

### 3.2. Các câu hỏi để xác định đúng cấp phê duyệt

1. **Ai là người trực tiếp thao tác?** Người đó có đúng quyền kỹ thuật không?
2. **Ai được phép quyết định rủi ro?** Có cần approver khác operator hoặc chủ dữ liệu?
3. **Phạm vi quyền hiện tại là gì?** Phê duyệt cho region A không tự động áp dụng region B.
4. **Runbook có emergency change path không?** Nếu có, các điều kiện, audit và quyền theo đó là gì?
5. **Có nghĩa vụ an ninh/dữ liệu/khách hàng đặc thù không?** Quyền quyết định được phân tách ra sao?
6. **Có ai chịu trách nhiệm kiểm chứng và dừng khi vượt guardrail không?**
7. **Nếu người có thẩm quyền vắng mặt, đường dự phòng và điều kiện tạm hoãn là gì?**

Việc người có quyền **không phản hồi** không làm mất đi yêu cầu phê duyệt. Chỉ những hành động thực sự được runbook và chính sách cho phép ở quyền hiện hành mới được tiếp tục trong lúc chờ.

### 3.3. “Escalate” và “request approval” liên quan thế nào?

Một yêu cầu phê duyệt có thể là **nội dung** của escalation. Nếu người có quyền chưa ACK hoặc mức rủi ro vượt hạn mức của họ, IC phải **leo đúng chuỗi thẩm quyền**, không broadcast yêu cầu GO tới nhiều người rồi chọn người trả lời “đồng ý” nhanh nhất.

Tách rõ:

- **Đề xuất (`PROPOSED`):** Ops đã chuẩn bị phương án, nhưng chưa có quyền chạy.
- **Đang chờ phê duyệt (`PENDING_APPROVAL`):** người có thẩm quyền đã được gọi, quyết định chưa có.
- **Được phê duyệt (`APPROVED`):** căn cứ và phạm vi được ghi rõ theo policy.
- **Đang thực thi (`EXECUTING`):** executor đã ACK, điều kiện vào và tài nguyên đã kiểm tra.
- **Đang xác minh (`VERIFYING`):** thao tác có thể đã xong nhưng chưa kết luận ảnh hưởng.
- **Hoàn tất task (`DONE`):** đầu ra task đạt điều kiện, không tự đồng nghĩa incident recovered.

Không chuyển `PENDING_APPROVAL` thành `EXECUTING` chỉ vì người đề xuất đã gõ lệnh.

## 4. Các đường chuyển cấp và cách chọn đúng người

Chuyển cấp không nhất thiết theo thứ bậc một chiều. Có thể **song song gọi SME và approver** nếu hai nhu cầu khác nhau, nhưng phải giữ một nơi điều phối quyết định để tránh chỉ đạo mâu thuẫn.

### 4.1. Sáu nhóm escalation thường gặp

| Nhóm | Trigger | Người nhận/cơ chế phù hợp | Đầu ra mong đợi |
| --- | --- | --- | --- |
| **Kỹ thuật/chuyên môn** | Không thể phân biệt giả thuyết, cần hiểu dependency mới | Service owner, SME, DBA, SRE/Platform on-call | Chẩn đoán có bằng chứng, phương án hoặc phép kiểm tra khả thi. |
| **Vận hành và nguồn lực** | Thiếu owner ACK, on-call quá tải, nhiều incident tranh người | Backup, incident manager, người điều phối trực/nhân lực | Người nhận mới, lịch trực, phân ưu tiên và handoff có ACK. |
| **Thẩm quyền thay đổi** | Phương án cần approval hoặc quyền ngoài phạm vi | Change authority, operator được cấp quyền, chủ hệ thống | GO/NO-GO có phạm vi, guardrail và người thực hiện hợp lệ. |
| **An ninh, dữ liệu, riêng tư** | Nghi vấn mất/ghi trùng/lộ dữ liệu, bảo toàn chứng cứ | Security/Privacy/Data owners và đầu mối chính sách tương ứng | Quyết định xử lý an toàn, quyền/chứng cứ và nghĩa vụ thông tin. |
| **Nhà cung cấp/phụ thuộc ngoài** | Không thể điều khiển service của vendor, cần escalation hợp đồng | Vendor on-call/support và liaison nội bộ | Ticket được tiếp nhận, tình hình/đường hỗ trợ, hành động phía mình. |
| **Quản trị/kinh doanh/truyền thông** | Cần chọn mức tác động nghiệp vụ, ngoại lệ có thẩm quyền hoặc phát thông tin công khai | Người được ủy quyền trong nghiệp vụ, Comms, Legal và lãnh đạo liên quan | Quyết định ưu tiên, chấp nhận rủi ro hợp lệ hoặc thông điệp đã duyệt. |

Đừng chuyển cấp sang **mọi kênh cùng lúc** khiến nhiều người tưởng mình có quyền chỉ huy. Một người tổng hợp nhu cầu với incident ID và người nhận được chỉ rõ là hiệu quả hơn.

### 4.2. Escalation ngang cấp: giải quyết thiếu kiến thức

Ví dụ Ops biết gateway timeout nhưng không giải thích được vì sao transaction đã commit. Gọi Payments/DB SME để trả lời:

- Trong kiến trúc này, timeout phía client có xảy ra sau commit không?
- Dữ kiện nào xác nhận giao dịch đã xử lý?
- Retry/replay có yêu cầu idempotency key và đối soát không?
- Cần quyền gì và ai được phép đọc log/giao dịch?

Đây là **chuyển cấp chuyên môn**, không giao quyền cho SME tự replay production.

### 4.3. Escalation thẩm quyền: giải quyết thiếu quyền

Ví dụ Ops đề xuất traffic shift sang vùng dự phòng; mức tải, sự khác biệt dữ liệu hoặc quy tắc DR khiến phương án vượt quyền người trực. Bản escalation cần **phương án, phạm vi, rủi ro, đường lui, tiêu chí thành công và thời điểm quyết định cần thiết**.

Nếu approver từ chối, không tìm một người khác “dễ đồng ý hơn” để lách chính sách. Ghi lý do NO-GO, xem phương án hợp lệ khác và leo chuỗi chính thức nếu chính sách cho phép tái xét.

### 4.4. Escalation để lấy năng lực, không phải chỉ thêm người nghe

Nếu IC phải vừa chạy lệnh vừa viết SITREP và duyệt Comms, có thể thiếu **khả năng điều phối**, dù kỹ sư khác đang online. Nên gọi người đủ khả năng làm Ops Lead/Scribe/Comms backup, giao nhiệm vụ có ACK, thay vì bắt thêm 15 người tham gia bridge mà không có đầu ra.

### 4.5. Khi nguyên nhân còn nằm ngoài hệ thống mình kiểm soát

Với vendor hoặc dependency không thuộc tổ chức, escalation cần:

- Ticket/incident reference của vendor.
- Tác động đã xác minh ở phía mình và dịch vụ/phạm vi liên quan.
- Thời gian quan sát, nguồn log/metric được phép chia sẻ.
- Loại hỗ trợ cần: kiểm tra sự cố vùng, ưu tiên xử lý, hỗ trợ workaround.
- Ai là liaison và lịch cập nhật/tái escalation theo điều khoản thực tế.
- Phương án giảm tác động phía mình, không thụ động đợi nhà cung cấp.

Một “ETA của vendor” chưa xác nhận **không trở thành cam kết khôi phục cho khách hàng**. Nếu trạng thái vendor không rõ, Comms nêu đang xử lý phụ thuộc mà không suy đoán thời gian.

## 5. Quy trình chuyển cấp từ phát hiện đến xác minh kết quả

```mermaid
flowchart TD
    A["Phát hiện stall, blocker hoặc nhu cầu vượt thẩm quyền"] --> B["Xác minh tác động, nhiệm vụ, bằng chứng và guardrail"]
    B --> C{"Có rủi ro cấp bách: dữ liệu/an ninh/lan rộng?"}
    C -- "Có" --> D["Báo ngay theo playbook, bảo vệ an toàn"]
    C -- "Không" --> E["Đánh giá tại mốc report_by / decision review"]
    D --> F["Xác định loại hỗ trợ và vai trò có quyền"]
    E --> F
    F --> G["Gửi ESCALATION có yêu cầu cụ thể và mốc ACK"]
    G --> H{"Người nhận đã ACK đúng trách nhiệm?"}
    H -- "Chưa/DECLINE" --> I["Gọi backup hoặc cấp tiếp theo theo policy"]
    I --> G
    H -- "Có" --> J{"Đã có quyết định/nguồn lực/quyền cần thiết?"}
    J -- "Chưa" --> K["Giữ owner, guardrail, mốc báo và tìm phương án hợp lệ"]
    K --> J
    J -- "Có" --> L["Ghi quyết định, scope, executor, approval, checkpoint"]
    L --> M["Thực hiện trong quyền được duyệt; quan sát tác dụng phụ"]
    M --> N{"Kết quả đáp ứng mục tiêu và an toàn?"}
    N -- "Chưa" --> O["Báo lại, đánh giá mới, STOP/rollback theo runbook"]
    O --> B
    N -- "Có" --> P["Xác minh, cập nhật SITREP, kết thúc escalation"]
```

Sơ đồ là luồng **điều phối**, không tự phê duyệt lệnh production. Chuyển cấp có thể giải quyết một blocker nhưng **không đồng nghĩa incident khôi phục**.

### 5.1. Bước 1 — Đóng khung nút thắt

Viết một câu có thể hành động:

> “`MIT-07` không thể chuyển traffic vì pool dự phòng chưa được xác minh capacity, và owner hiện tại không có quyền phê duyệt DR failover.”

So với “Ops đang stuck”, câu trên xác định **việc nào bị chặn, thiếu điều kiện nào và ai có khả năng tháo**.

### 5.2. Bước 2 — Xác định khẩn cấp và đường gọi

Tác động nghiêm trọng, rủi ro dữ liệu hoặc hành động đang chạy vượt guardrail cần **báo ngay**. Với blocker không có nguy cơ tức thời, theo `report_by` hoặc mốc xem lại do IC đã công bố. Thời gian ACK/escalation kế tiếp dùng **runbook, severity policy, lịch trực và nghĩa vụ thông báo** của tổ chức; không có con số một phút, năm phút hay mười lăm phút áp dụng cho mọi hệ thống.

### 5.3. Bước 3 — Xác định người nhận thật sự có thẩm quyền

Trước khi page:

- Tra đúng on-call/backup của service và vai trò cần.
- Đảm bảo incident ID và kênh/record chuẩn.
- Kiểm tra người đang được gọi có xử lý một incident khác hoặc giữ production change không.
- Nếu đây là approval, biết rõ **người có thể phê duyệt phạm vi đề xuất**.
- Nếu thông tin nhạy cảm, dùng kênh/phân quyền phù hợp.

Nếu người được gọi không có quyền, họ có thể **giúp tìm đúng approver**, nhưng không được phép tự đồng ý thay.

### 5.4. Bước 4 — Gửi yêu cầu và xác nhận ACK

```text
[ESCALATION REQUEST][MIT-07] INC-20260416-0042 | 09:23 ICT
To: @dr-change-authority (theo runbook)
Severity/state: SEV-2 (tạm) / MITIGATING
Impact: Checkout APAC còn lỗi, Gateway 5xx ~16% trong cửa sổ 09:17–09:22.
Blocker: Cần duyệt chuyển traffic từng phần sang pool dự phòng;
         Ops hiện tại không có quyền chốt phạm vi này.
Đã kiểm tra: pool B capacity theo <link>; synthetic baseline <link>.
Đề xuất: chuyển một phần traffic, kiểm tra từng bước, có đường quay lại.
Risks: pool B quá tải, tác dụng phụ lên transaction/callback.
Guardrail: Chưa thực hiện thay đổi, không replay giao dịch.
Decision needed: GO/NO-GO/phạm vi và điều kiện từ người có quyền.
Decision review: 09:28 ICT hoặc ngay nếu rủi ro tăng.
Owner điều phối: @ic-oncall; executor dự kiến @ops-a (đã ACK phần chuẩn bị).
Xin phản hồi [ACK ESC MIT-07] hoặc [DECLINE/UNAVAILABLE] để gọi backup.
Record/decision log: <link>
```

Người nhận chỉ phản hồi “đã thấy page” chưa đủ để coi **đã nhận vai trò phê duyệt hoặc nhận nhiệm vụ hỗ trợ**. Cần ACK cụ thể về trách nhiệm và khả năng đáp ứng; phê duyệt GO là **một hành động khác**.

### 5.5. Bước 5 — Giữ trạng thái trong khi chờ

Nếu chưa có quyết định:

- Task ở `PENDING_APPROVAL`, `BLOCKED` hoặc trạng thái tương đương.
- Owner ban đầu **vẫn báo tiến độ** và theo dõi guardrail.
- Ops có thể **chuẩn bị** baseline, plan, impact scope, phương án thay thế mà không chạm production ngoài quyền.
- IC bảo vệ việc dữ liệu/an ninh đang mở và giữ cadence cho Comms.
- Scribe ghi người đã page, ACK, mốc, blocker và các quyết định tạm.

**Không bỏ qua yêu cầu phê duyệt** chỉ vì chờ lâu. Nếu quy trình có đường emergency exception, sử dụng đúng người có quyền, điều kiện và audit trail của đường đó.

### 5.6. Bước 6 — Chốt, thực thi và đóng vòng

Sau khi có quyết định:

1. Ghi **người chốt, quyết định, phạm vi, thời điểm, căn cứ và đường dẫn approval**.
2. Người thực thi ACK **phạm vi mới** và kiểm tra change conflict với công việc khác.
3. Thực thi trong quyền được cấp, giữ điểm dừng/rollback và người xác minh.
4. Báo kết quả với **before/after** và rủi ro phụ, không chỉ “đã chạy lệnh”.
5. IC quyết định task tiếp, mức impact và nội dung Comms.
6. Đóng escalation nếu **blocker cụ thể đã được tháo hoặc quyết định đã có**, dù incident vẫn còn mở; nếu không, chuyển cấp thêm theo lý do thực.

Một escalation “đã được ai đó đọc” nhưng không có quyết định hoặc owner tiếp tục xử lý **chưa đóng vòng**.

## 6. Bộ dữ liệu tối thiểu trong một escalation

Mẫu gọn có thể nhớ bằng **IMPACT – BLOCKER – ASK – GUARDRAIL – ACK – NEXT**.

| Trường | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Incident / severity / `as_of`** | Đây là sự cố nào, bối cảnh hiện hành ra sao? | `INC-20260416-0042`, `SEV-2` tạm, 09:23 ICT. |
| **IMPACT** | Người dùng hoặc dữ liệu đang chịu tác động gì? | Checkout APAC lỗi, tỷ lệ có nguồn, vùng và cửa sổ. |
| **BLOCKER / EVIDENCE** | Vì sao nhóm chưa tiến được và điều gì đã kiểm tra? | Quyền DR failover thiếu; metric capacity và thử nghiệm có link. |
| **ASK** | Cần người nhận làm đúng việc gì? | Đánh giá GO/NO-GO với phạm vi traffic shift. |
| **OPTIONS** | Những lựa chọn, lợi ích, rủi ro và đường lui? | Chuyển từng phần, tiếp tục chờ, hoặc load shedding an toàn. |
| **GUARDRAIL** | Trong lúc chờ tuyệt đối chưa được tự làm gì? | Chưa failover, không replay khi idempotency chưa rõ. |
| **ACK / OWNER** | Ai nhận trách nhiệm và ai giữ công việc ban đầu? | Approver ACK yêu cầu; Ops vẫn owner task chuẩn bị. |
| **NEXT / ESCALATE_ON** | Điểm kiểm tra, đường backup và trigger báo ngay? | Review mốc hẹn, gọi backup nếu không ACK theo runbook. |
| **SOURCE / RECORD** | Bằng chứng và quyết định được lưu đâu? | Timeline, task, change record. |

### 6.1. Phân biệt dữ kiện, giả thuyết và yêu cầu quyết định

```text
[ESCALATION STATUS] INC-20260416-0042 | 09:24 ICT
CONFIRMED: 5xx tăng ở Gateway checkout; synthetic thất bại APAC.
HYPOTHESIS: pool connection regression có thể liên quan rollout gần đây.
UNKNOWN: root cause chính xác; tính toàn vẹn của request timeout.
BLOCKER: Không có approver cho traffic shift trong phạm vi đề xuất.
ASK: Đề nghị change authority đánh giá quyền/guardrail GO/NO-GO.
CANNOT DO: Không replay/sửa transaction và không đổi route khi thiếu approval.
OWNER/NEXT: @ops-lead tiếp tục chuẩn bị; @ic-oncall kiểm tra ACK 09:27.
```

Không cần biết root cause cuối cùng để **xin phê duyệt phương án**; nhưng phương án có thể bị NO-GO nếu thiếu bằng chứng an toàn thiết yếu.

### 6.2. Gửi đủ dữ kiện nhưng không gây “bão log”

Người nhận escalation cần **bản tóm tắt hành động được**. Đính kèm đường dẫn dashboard/ticket có quyền phù hợp, không paste hàng ngàn dòng log hay thông tin cá nhân vào kênh đông người. Đối với sự cố bảo mật, dùng kênh/phân quyền do playbook quy định.

### 6.3. Các mẫu thông điệp ngắn

**Chuyển cấp thiếu SME:**

```text
[ESCALATE TECHNICAL] INC-20260416-0042 | INV-DB-03
Tác động: Request checkout timeout; chưa thể loại trừ rủi ro ghi trùng.
Đã làm: Đối soát 40 request trong phạm vi được phép, 6 đã commit.
Blocker: Thiếu quyền/cấu trúc callback logs để đánh giá retry.
Cần: @queue-oncall ACK hỗ trợ đọc và kết luận về callback/idempotency;
     không cấp quyền sửa/replay.
Báo lại: 09:35 ICT hoặc ngay khi có rủi ro dữ liệu.
Điểm liên lạc: @db-oncall / timeline <link>.
```

**Chuyển cấp nguồn lực:**

```text
[ESCALATE CAPACITY] INC-20260416-0042 | 09:26 ICT
Ops Lead đang giữ MIT-07 production change và VER-02; không thể
tiếp nhận đồng thời incident Auth EU mới.
Cần: Ops backup có quyền read-only triage Auth; một người theo dõi MIT-07.
Không chuyển MIT-07 cho người chưa ACK hoặc chưa xác minh job state.
Quyết định cần: phân công backup/đầu mối theo policy.
Owner điều phối: @ic-oncall | Xem lại <mốc cụ thể>.
```

**Chuyển cấp Comms/phê duyệt:**

```text
[ESCALATE COMMUNICATION APPROVAL] INC-20260416-0042
Cam kết cập nhật khách hàng: trước 09:40 ICT.
Đã có: SITREP as_of 09:30, thông tin tác động đã xác minh.
Blocker: Chưa có người có quyền duyệt bản tin hiện hành.
Cần: Comms approver hoặc backup theo policy ACK và quyết định nội dung.
Không công bố root cause/ETA chưa xác minh.
Comms owner: @comms-oncall | Kênh phê duyệt: <link>.
```

## 7. ACK, chuỗi chuyển cấp và các điểm thất bại thường gặp

Quy trình tốt phải trả lời **“nếu người nhận đầu không phản hồi thì sao?”**.

### 7.1. Phân biệt bốn trạng thái phản hồi

| Phản hồi | Ý nghĩa | Hành động đúng |
| --- | --- | --- |
| Không phản hồi hoặc chỉ hiện đã xem | **Chưa có người nhận thực tế** | Theo đường backup/on-call escalation, ghi `PENDING_ACK`. |
| `ACK ESC` nhận yêu cầu | Người nhận đã xác nhận xử lý nhu cầu | Vẫn có thể **chưa có quyết định hoặc approval**. |
| `DECLINE / UNAVAILABLE` | Không thể nhận hoặc không có quyền | Chuyển đúng backup/role khác, không để task treo. |
| `DECISION GO/NO-GO` có thẩm quyền | Có quyết định với phạm vi/rủi ro được chốt | Ghi người chốt và điều kiện; executor thực thi sau kiểm tra. |

**ACK không phải GO.** Khi người có quyền nhận yêu cầu, họ có thể cần thêm bằng chứng hoặc tuyên bố NO-GO. Không được chuyển `ACK` thành permission.

### 7.2. Dùng đường escalation có định tuyến rõ

Một ví dụ khái niệm:

```text
Service on-call / task owner
    -> backup service on-call / đúng SME
    -> team lead hoặc incident escalation role được ủy quyền
    -> nhóm change / Security / Data / Vendor tùy nhu cầu quyền
    -> người phân bổ nguồn lực / executive incident role nếu policy yêu cầu
```

Đây **không phải chuỗi cố định**. Với mất dữ liệu hoặc an ninh, đường Security/Privacy có thể cần được gọi **song song ngay**. Với production change, người có quyền phê duyệt cụ thể mới là đích; gọi một cấp quản lý không có quyền không giải quyết được blocker.

### 7.3. Khi không có ACK

1. Xác nhận gửi đúng người trực và đúng kênh/pager, không nhầm người đã hết ca.
2. Kiểm tra sự cố có thể làm hỏng cả hệ thống paging/chat không.
3. Dùng backup hoặc cấp tiếp theo theo **mốc severity policy**, không tự bịa timeout.
4. Giữ task ở trạng thái chờ; giao đầu mối tạm để theo dõi rủi ro nếu cần.
5. Công bố rõ ai đang xử lý trong lúc chờ; tránh nhiều người giả định người khác đã nhận.
6. Ghi timestamp, kênh và phản hồi để cải tiến lịch trực sau sự cố.

Không tăng tần suất ping không giới hạn. **Escalate có cơ chế** hiệu quả hơn hàng chục @mention trùng.

### 7.4. Khi người nhận ACK nhưng không tháo được blocker

Ví dụ người có quyền nói: “Đã nhận, nhưng tôi chưa thể duyệt traffic shift vì replica ở vùng đích chưa đồng bộ.” Đây là **phản hồi có giá trị**. Ghi điều kiện còn thiếu và giao chủ việc bổ sung dữ kiện; có thể cần chuyển cấp sang owner replication để kiểm tra, thay vì tiếp tục page approver.

```text
[ESCALATION FOLLOW-UP] INC-20260416-0042 | 09:29 ICT
Request: MIT-07 traffic shift approval.
Approver: @change-authority ACK 09:26, decision = DEFER.
Reason: Chưa có bằng chứng replication/capacity vùng đích đáp ứng guardrail.
Owner new check: @dr-sme (ACK), report_by 09:34.
Ops: giữ MIT-07 BLOCKED; chuẩn bị phương án giảm tải ít rủi ro hơn.
IC review: 09:35 hoặc ngay nếu checkout/data risk mở rộng.
```

Một escalation đã chuyển sang **công việc mới có owner và tiêu chí**, không còn là sự chờ đợi vô định.

## 8. Chuyển cấp khi không biết root cause: không đợi điều tra mãi

Trường hợp khó là Investigation Lead báo nhiều lần “chưa biết nguyên nhân”, trong khi người dùng tiếp tục chịu ảnh hưởng.

### 8.1. Hỏi về giá trị của phép thử tiếp

IC nên hỏi:

- Giả thuyết quan trọng nhất hiện nay là gì, bằng chứng nào ủng hộ/bác bỏ?
- Phép thử tiếp theo có **thay đổi lựa chọn mitigation hoặc điều kiện an toàn** không?
- Nếu không thể kiểm chứng nhanh, có **biện pháp ngăn lan rộng/giảm ảnh hưởng** được runbook cho phép không?
- Điều kiện nào làm phương án giảm thiểu nguy hiểm, cần SME/approval nào để kiểm chứng?
- Đã có đủ bằng chứng để **NO-GO** một hành động không an toàn chưa?
- Có chuyên gia khác có thể rút ngắn phép kiểm tra quyết định thay vì tiếp tục deep dive không?

Chuyển cấp ở đây có thể là **huy động chuyên gia** hoặc **yêu cầu IC quyết định chuyển nguồn lực từ điều tra nguyên nhân gốc sang giảm thiểu an toàn**. Hai việc có thể song song.

### 8.2. Mẫu “không tiến triển có cấu trúc”

```text
[INVESTIGATION STALL / ESCALATION] INC-20260416-0042 | 09:24 ICT
Owner: @investigation-lead
Impact: Checkout APAC vẫn tăng timeout; tác động người dùng tiếp diễn.
Đã kiểm tra:
- Giả thuyết lỗi DNS: thiếu bằng chứng ủng hộ trong trace đã thu.
- Giả thuyết pool saturation: có dấu hiệu nhưng chưa chứng minh nhân quả.
Chưa làm được: Đối chiếu commit/callback vì thiếu quyền truy cập.
Quyết định bị chặn: Không được replay; rollback có rủi ro schema chưa đánh giá.
Đề xuất:
1. Gọi @db-oncall và @schema-owner để kiểm tra điều kiện an toàn.
2. Ops đánh giá tạm dừng rollout và phương án cô lập route.
3. IC xem có hoãn deep dive không cấp thiết để giảm ảnh hưởng trước.
Cần ACK/decision: trước 09:29 ICT hoặc sớm hơn nếu rủi ro dữ liệu tăng.
Next evidence: <link>, timeline <link>.
```

Nhóm tránh “điều tra vô hạn” nhưng cũng không dùng escalation làm lý do chạy một thay đổi có nguy cơ dữ liệu chưa được chấp thuận.

### 8.3. Khi mitigation đã thử mà không hiệu quả

Một action có thể chạy thành công ở công cụ nhưng **không giảm tác động người dùng**. Cần chuyển cấp nếu:

- Không có phương án khác được chủ dịch vụ/runbook đánh giá.
- Phương án hiện tại đang gây thêm lỗi hoặc đụng điều kiện dừng.
- Thiếu người có thể đánh giá side effect và rollback.
- Cần quyết định chấp nhận rủi ro vượt quyền IC/Ops.

Khi đó ghi **before/after** và điều chưa biết; gọi đúng chủ hệ thống, change authority hoặc chuyên gia. Không lặp lại thao tác như restart/rollback nhiều lần chỉ vì “chưa thấy lỗi giảm”.

## 9. Chuyển cấp khi thay đổi production vượt quyền

Đây là trường hợp phải **tách vai trò kỹ thuật, phê duyệt và chỉ huy**.

### 9.1. Chu trình an toàn

1. **Ops đề xuất** phương án và rủi ro: giải thích vì sao có thể giảm ảnh hưởng, blast radius, compatibility và khả năng hoàn nguyên.
2. **Investigation cung cấp** bằng chứng đủ cho quyết định, nhất là tính toàn vẹn dữ liệu.
3. **IC ưu tiên** và xác định nhu cầu escalation, giúp tìm đúng người.
4. **Approver có thẩm quyền** GO/NO-GO/phạm vi theo policy; có thể yêu cầu thêm điều kiện.
5. **Executor** đã ACK và có quyền kỹ thuật, thực thi trong phạm vi duyệt.
6. **Verifier** đánh giá hệ thống, user journey, backlog/dữ liệu, tác dụng phụ.
7. **Scribe** ghi mọi mốc vào decision log.
8. **Comms** chỉ công bố điều đã xác minh cho đúng nhóm.

Một người có thể kiêm vai tùy quy mô và ủy quyền, nhưng không bỏ qua bước phê duyệt chỉ vì **cùng một người đang làm IC**.

### 9.2. Những “đường tắt” không chấp nhận

- Dùng tài khoản của một kỹ sư khác hoặc chia sẻ token để tránh chờ emergency access.
- Dùng approval cho test/staging để chạy production.
- Coi việc nâng `SEV-1` là quyền sửa dữ liệu hoặc bỏ kiểm toán.
- Chia hành động lớn thành nhiều action nhỏ chỉ để tránh cấp phê duyệt bắt buộc.
- Cố chạy một lệnh khi approver đã NO-GO, hoặc tìm người phê duyệt khác không có thẩm quyền.
- Tuyên bố “có deadline rồi nên không cần kiểm tra” khi rollback có nguy cơ schema/data.
- Trả lời khách hàng “đã khôi phục” chỉ vì có quyết định GO.

Nếu quy trình cho phép **break-glass/emergency change**, dùng đúng điều kiện, ghi audit, owner và hậu kiểm. Không tự phát minh một đường ngoại lệ cho mọi sự cố.

### 9.3. Quyết định NO-GO vẫn có giá trị

```text
[APPROVAL DECISION — NO-GO] INC-20260416-0042 | D-09 | 09:31 ICT
Proposal: Replay callback backlog để giảm queue age.
Authority: <data/change approver theo policy>.
Decision: NO-GO tại thời điểm này.
Reason: Một số client timeout đã commit; idempotency/đối soát chưa rõ.
Action: Giữ replay BLOCKED; không tự sửa transaction.
New tasks:
  - @db-oncall xác minh commit/retry semantics, báo 09:39.
  - @payments-sme đánh giá biện pháp ngăn backlog tăng an toàn, báo 09:36.
Review: 09:40 ICT hoặc ngay nếu phát hiện dấu hiệu mất/ghi trùng dữ liệu.
Evidence/approval: <link>.
```

Đây không phải sự chậm trễ “vô ích”; một **NO-GO có lý do và đường xử lý tiếp** bảo vệ người dùng tốt hơn hành động thiếu kiểm soát.

## 10. Quản lý nguồn lực và nhiều incident khi phải chuyển cấp

Khi một sự cố mới xuất hiện hoặc ca trực thiếu người, nút thắt có thể không nằm ở kỹ thuật mà ở **khả năng nhận thêm nhiệm vụ**.

### 10.1. Không coi có tên trong lịch trực là có năng lực sẵn dùng

| Trường hợp | Trạng thái khả dụng thực tế | Cách chuyển cấp |
| --- | --- | --- |
| Owner được page nhưng chưa phản hồi | Chưa ACK; không thể tính là người thực thi | Gọi backup hoặc escalation chain. |
| SME đang vận hành một production change rủi ro cao | Không thể rời job mà không có handoff | Gọi SME khác, giữ người theo dõi/guardrail. |
| Người có kỹ năng nhưng thiếu quyền dữ liệu | Có thể chuẩn bị phân tích, không thể sửa dữ liệu | Gọi owner/approver có quyền hoặc emergency access hợp lệ. |
| IC vừa điều phối, vừa debug, vừa viết thông báo | Rủi ro quá tải quyết định | Escalate gọi Ops/Scribe/Comms backup có vai trò rõ. |
| Hai incident cùng tranh một DB operator | Nhu cầu vượt khả năng một người | Các IC và người có quyền phân bổ quyết định theo tác động/rủi ro. |
| Người trực sắp hết ca mà chưa có kế nhiệm | Chưa đảm bảo liên tục | Escalate staffing/backup, bàn giao có ACK và trạng thái job. |

### 10.2. Ưu tiên theo tác động, không theo áp lực tiếng nói

Với hai incident cần cùng một SME, xem:

- Severity và tác động người dùng đã xác minh của từng incident theo policy.
- Rủi ro dữ liệu/an ninh, khả năng lan rộng và chi phí chờ.
- Việc nào đang có **thao tác production không thể bỏ giữa chừng**.
- Việc nào có backup, workaround hoặc đầu ra có thể tách.
- Việc nào mở khóa một quyết định khẩn quan trọng.
- Khả năng bàn giao có ACK và quyền phù hợp.

Không dùng “incident tạo trước”, “nhóm nào nhắn nhiều” hay “người có chức vụ cao” làm thuật toán ưu tiên duy nhất.

### 10.3. Escalation liên incident có thẩm quyền

```text
[RESOURCE ESCALATION — TWO ACTIVE INCIDENTS] 09:35 ICT
A: INC-20260416-0042, Payments APAC, transaction integrity đang kiểm tra.
B: INC-20260416-0043, Auth EU, login đang thất bại.
Shared person: @gateway-sme đang giữ MIT-PAY-07 VERIFYING cho A.
Risk: B cần đánh giá routing; nếu chuyển người ngay, A mất verifier.
Request:
  1. Bố trí Gateway backup cho B (chỉ đọc/triage trước).
  2. Giữ @gateway-sme cho A tới khi handoff có ACK.
  3. Chỉ định change coordinator nếu hai incident cùng muốn sửa Gateway.
Decision authority: <resource coordinator theo policy>.
Các IC: <IC-A> <IC-B> | Next review: 09:42 ICT.
```

Một escalation không nên lặng lẽ **thay owner của incident cũ**. Đổi người phải có thông báo, ACK, trạng thái job thực và thời điểm hiệu lực.

## 11. An ninh, dữ liệu và pháp lý: chuyển cấp đúng kênh

Các sự cố availability có thể đồng thời phát hiện vấn đề dữ liệu/an ninh. **Không phải mọi bằng chứng đều phù hợp kênh chỉ huy rộng.**

### 11.1. Khi nào cần đường chuyên biệt?

- Nghi vấn truy cập trái phép, lộ thông tin, credential compromise.
- Có dấu hiệu mất/ghi trùng/sai lệch dữ liệu nhạy cảm.
- Phương án cần xóa/sửa transaction hoặc thực hiện thay đổi khó đảo ngược.
- Việc thu thập bằng chứng có yêu cầu bảo toàn và hạn chế truy cập.
- Cần quyết định công bố hoặc nghĩa vụ thông báo theo hợp đồng/pháp luật.
- Mitigation thường dùng có thể làm hỏng bằng chứng của quá trình điều tra an ninh.

Kích hoạt Security/Privacy/Data/Legal **theo playbook và quyền thực tế**, không tự kết luận đã xảy ra vi phạm hay tuyên bố nghĩa vụ pháp lý khi chưa có người được ủy quyền xác minh.

### 11.2. Chỉ đưa vào kênh chung điều cần phối hợp

```text
[SECURITY/DATA ESCALATION — COORDINATION ONLY]
INC-20260416-0042 | as of 09:38 ICT
Một nhánh Data/Security triage đã được kích hoạt theo policy.
Không công bố thông tin nhạy cảm hoặc kết luận vi phạm chưa xác minh.
Guardrail cho Ops: Không xóa log, replay hoặc sửa trạng thái dữ liệu
                    trên tập tài nguyên liên quan khi chưa phối hợp owner.
Security liaison: <đầu mối có quyền và kênh hạn chế>.
IC cần quyết định: <mục tiêu/phạm vi phối hợp, không chứa bí mật>.
Mốc xem lại: <theo playbook> hoặc ngay nếu rủi ro gia tăng.
```

Dữ kiện chi tiết và PII/token nằm ở **kho và kênh có quyền phù hợp**. Việc chuyển cấp không phải lý do chuyển chứng cứ bảo mật qua email nhóm hoặc chat công khai.

### 11.3. Chuyển cấp không được làm mất chứng cứ

Một đề xuất “restart để lỗi hết” có thể xóa trạng thái cần thiết để điều tra; điều này quan trọng nếu có nghi vấn an ninh. Trước thao tác có thể phá bằng chứng, hỏi đúng người có thẩm quyền về **cân bằng giảm tác động và bảo toàn chứng cứ**. Nếu có đường khẩn được phê duyệt, ghi rõ phạm vi và hậu quả đã chấp nhận theo policy.

## 12. Duy trì sự an toàn trong thời gian chờ escalation

**Thời gian chờ người có quyền** có thể là một phần đáng kể của incident. Đội ứng phó không nên tê liệt hoàn toàn, nhưng cũng không được tự bước qua safety gate.

### 12.1. Công việc có thể tiếp tục an toàn

- Phân vùng lỗi theo service/region/client và kiểm tra synthetic.
- Thu thập metrics, log/traces trong quyền được cấp; bảo toàn chứng cứ nếu được yêu cầu.
- Chuẩn bị kế hoạch thao tác, phạm vi, phương án đảo ngược và baseline.
- Kiểm tra capacity/phụ thuộc bằng phép đọc không gây tác động đáng kể.
- Giao nhiệm vụ xác minh cho owner đã ACK, xử lý blocker không cần quyền production mới.
- Rà thứ tự thay đổi, trạng thái GitOps/controller và job đang chạy.
- Soạn thông điệp Comms dựa trên dữ kiện hiện có, chờ duyệt trước khi phát.
- Xem một **phương án giảm tác động khác** đã có runbook/quyền phù hợp, nếu an toàn trong bối cảnh hiện tại.

### 12.2. Những việc không thể “làm trước, xin phép sau”

- Replay/backfill hoặc sửa dữ liệu khi chưa có kiểm soát idempotency/approval.
- Thay đổi production ngoài quyền hoặc trái quyết định NO-GO đang hiệu lực.
- Ghi đè thay đổi của owner khác mà không biết job đang chạy.
- Mượn tài khoản/secret hoặc tắt audit để vượt quyền.
- Phát thông báo khách hàng kết luận root cause, data breach hay ETA thiếu căn cứ.
- Tuyên bố resolved khi chưa kiểm tra end-to-end, dữ liệu và ổn định theo runbook.

### 12.3. Bảng theo dõi khi chờ

| Task | Owner | Blocker / người nhận escalation | Việc an toàn trong lúc chờ | Mốc và trạng thái |
| --- | --- | --- | --- | --- |
| `MIT-07` traffic shift | @ops-lead, ACK | Chờ DR change authority chốt phạm vi | Kiểm tra capacity và phương án đảo ngược | `PENDING_APPROVAL`, review 09:28 |
| `INV-03` đối soát transaction | @db-oncall, ACK | Thiếu queue-oncall có quyền đọc callback | Kiểm tra mẫu đã được cấp quyền | `BLOCKED` một phần, report 09:35 |
| `VER-02` xác minh Checkout | @ops-verifier, ACK | Chờ mitigation phù hợp | Chuẩn bị synthetic, nguồn dữ liệu trước/sau | `READY`, review khi action hoàn tất |
| `COM-01` cập nhật CS | @comms-oncall, ACK | Chờ content approver | Soạn tác động đã xác minh, mốc tiếp | `PENDING_APPROVAL`, send theo policy |

Một bảng như vậy thể hiện **không ai đang tự thực thi task chờ phê duyệt**, đồng thời team vẫn tiến hành những phần an toàn.

## 13. Tình huống xuyên suốt: Checkout lỗi, điều tra không tiến và cần quyền giảm thiểu

Tình huống này **mô phỏng cho học tập**, không phải sự cố thực tế hay quy định severity của bất kỳ tổ chức nào. Các mốc, con số và vai trò chỉ là ví dụ.

Một nền tảng thương mại điện tử có Gateway, Checkout API, Payments Service, Transaction DB và Callback Queue. Checkout APAC lỗi tăng; `INC-20260416-0042` được tuyên bố `SEV-2` tạm theo chính sách giả định của diễn tập. IC, Ops, DB và Comms đã ACK.

### 13.1. Bản hiện trạng đầu

```text
[SITREP] INC-20260416-0042 | as of 09:15 ICT
Impact: Checkout APAC 5xx ~16% request, cửa sổ 09:10–09:14.
Synthetic checkout: thất bại trong một phần thử nghiệm.
Unknown: root cause, số khách hàng bị ảnh hưởng, transaction integrity.
Active objectives:
  O1: Giảm lỗi và ngăn lan rộng — @ops-lead.
  O2: Xác minh dữ liệu khi client timeout — @db-oncall.
  O3: Thông tin CS dựa trên ảnh hưởng đã xác minh — @comms-oncall.
Next SITREP: 09:25 ICT | Timeline: <link>
```

Tại 09:15, đội có nhiều giả thuyết nhưng chưa có phương án đảm bảo phù hợp, nên tiếp tục phép thử quyết định.

### 13.2. Timeline khi hai loại blocker xuất hiện

| Giờ ICT | Phát hiện | Nút thắt | Quyết định/đường chuyển cấp |
| --- | --- | --- | --- |
| **09:15** | 5xx tăng, synthetic lỗi; vừa có rollout gần thời điểm lỗi | Chưa biết sự liên hệ nhân quả | Investigation kiểm tra theo route/version, Ops chuẩn bị phương án dừng rollout an toàn. |
| **09:19** | Dữ kiện chỉ về pool A saturation, pool B có thể còn capacity | Cần đánh giá traffic shift và trạng thái controller | Gateway SME kiểm tra capacity, báo trước 09:23. |
| **09:21** | DB tìm thấy trong mẫu một số client timeout đã commit | Replay có thể không an toàn | DB báo IC ngay, đặt guardrail không replay; gọi Payments SME đánh giá idempotency. |
| **09:23** | Phương án traffic shift đã chuẩn bị nhưng vượt quyền Ops trực | **Authority blocker** | IC gửi `[ESCALATION REQUEST]` tới DR/change authority, yêu cầu GO/NO-GO và giới hạn. |
| **09:25** | Điều tra nguyên nhân chưa có kết luận, nhưng chưa có phép thử mới làm đổi phương án traffic shift | **Decision/progress stall** | IC cho tạm hoãn deep dive, tập trung bằng chứng safety gate và mitigation. |
| **09:27** | Người được gọi phê duyệt chưa ACK; một kênh chat cũng chậm | **Escalation ACK stall** | Gọi backup theo runbook; Scribe giữ `PENDING_APPROVAL`, Ops không chạy lệnh. |
| **09:29** | Approver backup ACK, yêu cầu thêm kết quả replication/capacity | **Điều kiện an toàn còn thiếu** | Giao DR SME phép kiểm tra có đầu ra, giữ phương án chưa chạy. |
| **09:34** | DR SME xác minh điều kiện cho phạm vi chuyển từng phần; approver chốt GO trong phạm vi cụ thể | Đã tháo blocker quyết định | Ops executor ACK, kiểm tra change conflict, triển khai theo runbook. |
| **09:39** | Traffic shift hoàn tất, 5xx giảm khoảng 16% → 5% nhưng synthetic một vùng vẫn lỗi | Chưa hoàn tất recovery | Chuyển task sang VERIFYING, giữ owner DB kiểm tra transaction/backlog. |
| **09:45** | Backlog chưa đủ kiểm chứng, Comms đến mốc cập nhật | Thiếu kết quả toàn diện | Comms phát “đang cải thiện/đang kiểm tra”, không tuyên bố resolved. |
| **10:05** | Synthetic và đối soát dữ liệu đạt điều kiện runbook giả định | Có bằng chứng xét khôi phục | Người có quyền xác nhận recovery; lên kế hoạch hậu kiểm. |

Trong thực tế, không có ngưỡng cố định “5% là ổn”, “đợi 6 phút để gọi backup” hay “SEV-2 cho phép mọi traffic shift”. Tất cả phụ thuộc policy/runbook và mức ảnh hưởng.

### 13.3. Một chuỗi thông điệp điều phối đúng

```text
09:23 [ESCALATION REQUEST][MIT-07] INC-20260416-0042
Cần change authority quyết định traffic shift từng phần.
Phạm vi/guardrail/phương án đảo ngược: <link>.
Ops chưa thực thi; owner vẫn @ops-lead, report 09:28.
Xin ACK phê duyệt hoặc DECLINE để gọi backup.

09:25 [IC PRIORITY REVIEW]
Root-cause deep dive chưa tạo dữ kiện làm đổi phương án MIT-07.
Tạm hoãn deep dive, giữ DB kiểm tra integrity và Ops chuẩn bị validation.
MIT-07 vẫn PENDING_APPROVAL, không được chạy tự phát.
Scribe ghi mốc, Comms giữ lịch cập nhật.

09:27 [ESCALATION FOLLOW-UP]
Approver chính chưa ACK theo đường paging đã kiểm tra.
Escalate tới backup theo chính sách; giữ hiện trạng production.
Ops chuẩn bị synthetic/baseline và capacity report.

09:29 [ACK ESC MIT-07] @change-backup
Tôi nhận đánh giá nhưng CHƯA GO.
Cần xác minh replication và capacity pool B, rồi mới chốt quyết định.

09:34 [DECISION D-05] @authorized-approver
GO traffic shift có giới hạn theo phạm vi <link>, không replay.
Executor @ops-a, verifier @ops-b. Stop nếu pool B quá tải,
synthetic xấu đi hoặc có rủi ro dữ liệu mới.
Review 09:39; quyết định có hiệu lực trong phạm vi đã ghi.

09:39 [MITIGATION RESULT]
Traffic shift đã hoàn tất trong phạm vi duyệt; Gateway 5xx cải thiện,
synthetic còn lỗi một vùng, backlog chưa xác minh.
Incident chưa recovered; giữ VER-02 và INV-03 mở.
```

**Bài học:** Hai loại chuyển cấp khác nhau diễn ra: **(1) đổi ưu tiên khi điều tra bế tắc**, và **(2) tìm người có thẩm quyền phê duyệt hành động**. Chỉ sau khi có approval hợp lệ mới chạy thay đổi; có kết quả mitigation cũng chưa đủ xác nhận khôi phục.

### 13.4. Nếu approver vẫn không thể phản hồi?

IC không nên **đứng chờ mà không có kế hoạch**:

- Tiếp tục escalation theo runbook, ghi đường đã gọi và trạng thái ACK.
- Tìm một biện pháp **được phép và ít rủi ro** trong quyền hiện tại, như dừng rollout khi runbook cho phép.
- Bảo vệ dữ liệu và những chức năng còn hoạt động; kiểm tra có thể ngăn lỗi lan rộng không.
- Xác định liệu cần gọi người có thẩm quyền cấp khác, vendor hay chủ nghiệp vụ.
- Cập nhật SITREP: “phương án giảm thiểu phụ thuộc phê duyệt, chưa thực thi; đang đánh giá lựa chọn khác”.
- Comms công bố ảnh hưởng và lần cập nhật tiếp, **không bịa ETA** dựa trên thời điểm đã page.

Không dùng “thiếu approver” làm lý do mượn tài khoản quản trị hoặc tự thực hiện hành động khó đảo ngược.

## 14. Tình huống thứ hai: Auth API không tiến triển và cần hỗ trợ chuyên sâu

Giả sử Auth API ở EU tăng login timeout sau một thay đổi dịch vụ. Kỹ sư trực đã xem error rate, logs và traces nhưng vẫn chưa biết liệu token/session từ phiên bản mới có tương thích với phiên bản cũ. Team đề xuất rollback toàn bộ để giảm lỗi nhanh.

### 14.1. Ba vấn đề phải giải quyết

1. **Investigation blocker:** kỹ sư trực thiếu kiến thức về session encoding và token validation.
2. **Safety gate:** rollback có thể làm session cũ/mới không tương thích hoặc gián đoạn người dùng đang đăng nhập.
3. **Authority:** rollback diện rộng có thể yêu cầu phê duyệt riêng, không chỉ lệnh của engineer.

Chuyển cấp phù hợp **hai đầu mối song song** nếu policy cho phép: Auth/session SME để kiểm tra compatibility và người có quyền phê duyệt để đánh giá lựa chọn. Trong lúc chờ, Ops có thể chuẩn bị phép đo/synthetic, đánh giá route isolation an toàn hơn, nhưng không rollback thiếu điều kiện.

### 14.2. Mẫu kết luận ở điểm review

```text
[REVIEW + ESCALATION] INC-20260416-0081 | 14:22 ICT
Impact: Login EU còn timeout; synthetic thất bại ở một nhóm client.
Current state: INVESTIGATING, root cause chưa xác minh.
Stall: Không có bằng chứng về token/session compatibility khi rollback.
Technical ASK: @auth-session-sme xác minh compatibility và giới hạn dữ liệu.
Authority ASK: @change-authority xem quyền/guardrail cho phương án.
Immediate decision: NO-GO rollback diện rộng cho đến khi điều kiện an toàn rõ.
Alternative: Ops đánh giá cô lập route/version ổn định nếu capacity và quyền đủ.
Owner: @ops-lead; review 14:30 ICT hoặc ngay nếu login/data risk mở rộng.
```

Đây không phải thái độ bảo thủ: đội **chuyển nút thắt thành hai yêu cầu cụ thể**, đồng thời chuẩn bị phương án giảm thiểu hợp lệ. Nếu SME trả lời dữ liệu không tương thích, NO-GO trở thành kết quả kiểm chứng hữu ích.

### 14.3. Một tình huống cần Security/Privacy song song

Trong khi Auth đang bị timeout, Security phát hiện dấu hiệu token bị sử dụng bất thường. Không tự kết luận bị xâm nhập; kích hoạt triage phù hợp. Một kế hoạch restart/delete logs có thể ảnh hưởng chứng cứ, nên IC phối hợp Security về những guardrail cần tuân thủ. Những thông tin nhạy cảm được giới hạn quyền, Comms chỉ dùng dữ kiện đã được phê duyệt.

## 15. Escalation trong lúc có nhiều kênh và nhiều quyết định

Một khó khăn phổ biến là escalation được thực hiện qua nhiều chat, cuộc gọi và ticket mà không ai ghi **kết luận chuẩn**.

### 15.1. Một request ID và một nơi trạng thái chuẩn

Mỗi escalation trọng yếu nên có:

- Incident ID và action/task ID liên quan.
- Mã escalation hoặc liên kết request chính (ví dụ `ESC-07`).
- Chủ yêu cầu và người nhận hiện hành, timestamp, ACK/DECLINE.
- Loại trợ giúp và quyết định/đầu ra cần.
- Trạng thái: `PENDING_ACK`, `ACKNOWLEDGED`, `WAITING_ON_EVIDENCE`, `DECIDED`, `CLOSED`.
- Mốc xem lại, đường backup và guardrail.
- Link approval/decision log, bằng chứng và thông tin liên quan.

Một escalation có thể **được ACK** nhưng vẫn `WAITING_ON_EVIDENCE`; không đánh dấu `CLOSED` cho đến khi nhu cầu cụ thể được giải quyết hoặc có lý do chuyển sang phương án khác.

### 15.2. Không để escalation tạo quyết định mâu thuẫn

Nếu có hai người cùng trả lời GO/NO-GO khác nhau, IC/Ops phải xác minh **ai có thẩm quyền và phạm vi quyết định nào đang hiệu lực**. Không chọn câu trả lời thuận tiện nhất.

Với thay đổi tài nguyên dùng chung:

- Có một change coordinator/đầu mối quản lý thứ tự.
- Các writer/automation và job đang thực thi được kiểm tra.
- Quyền phê duyệt rõ cho đúng tài nguyên/incident.
- Nếu cần, dùng cơ chế kỹ thuật version check/serialization/lock phù hợp.
- Ghi quyết định nào thay thế quyết định cũ, thời điểm và người chịu trách nhiệm.

**Tin chat “đã khóa” không tự tạo khóa kỹ thuật.** Nếu command timeout, kiểm tra job phía server trước khi retry, đặc biệt với thao tác dữ liệu có side effect.

### 15.3. Tránh đẩy toàn bộ đội vào một cuộc họp

Một escalation có thể giải quyết bằng **một cuộc gọi ngắn với đúng người**: IC, Ops, SME liên quan và approver. Nêu trước **câu hỏi phải chốt, bằng chứng, lựa chọn, guardrail và đầu ra**.

Người khác tiếp tục task đã ACK và báo bất đồng bộ. Scribe đăng kết luận sau cuộc gọi để đội không tham gia vẫn nắm tình hình. Khi cần war room thời gian thực vì sự cố biến động nhanh, vẫn phải giữ timeline, owner và mốc báo; cuộc họp không thay thế bản ghi.

## 16. Truyền thông khi tiến độ chậm hoặc đang chờ phê duyệt

Khách hàng và các bên liên quan cần **thông tin có trách nhiệm**, không phải chi tiết về mọi trở ngại tổ chức nội bộ. Comms phải dùng SITREP đã xác minh để thông báo:

- Chức năng/vùng bị ảnh hưởng và trạng thái đang điều tra/giảm thiểu.
- Những gì đã được thực hiện thực tế (không nhầm “đã duyệt” với “đã triển khai”).
- Tính bất định còn lại, không kết luận root cause hay ETA thiếu cơ sở.
- Hướng dẫn an toàn cho khách hàng nếu đã được chấp thuận.
- **Lần cập nhật tiếp theo** theo lịch đã hứa, kể cả khi chưa có tiến triển.

### 16.1. Mẫu nội bộ

```text
[INTERNAL SITREP] INC-20260416-0042 | as of 09:30 ICT
Impact: Checkout APAC vẫn bị ảnh hưởng; scope chưa mở rộng đã xác minh.
Progress: Đang đánh giá mitigation traffic shift; chưa thực thi.
Blocker: Cần xác nhận replication/capacity và approval đúng phạm vi.
Risk: Transaction integrity chưa đối soát đủ; guardrail không replay giữ nguyên.
Action: @dr-sme kiểm tra điều kiện, @ops-lead chuẩn bị validation,
        @ic-oncall theo dõi đường phê duyệt và backup.
Next update: 09:40 ICT hoặc sớm hơn khi tác động/rủi ro đổi.
```

### 16.2. Mẫu thông báo khách hàng

```text
Chúng tôi đang xử lý tình trạng một số yêu cầu thanh toán không hoàn tất.
Đội ngũ đang điều tra và đánh giá các biện pháp giảm ảnh hưởng, đồng thời
kiểm tra để tránh tác dụng phụ đối với giao dịch.
Chúng tôi sẽ cung cấp bản cập nhật tiếp theo vào <thời điểm đã công bố>.
```

Mẫu chỉ được phát hành **sau quy trình phê duyệt của tổ chức**. Không cần tiết lộ “approver vắng” hoặc mâu thuẫn nội bộ, nhưng không được biến tình trạng “đang chờ phê duyệt” thành “đã triển khai biện pháp”.

### 16.3. Chờ quá mốc đã hứa

Nếu Comms không có dữ kiện mới ở mốc đã hứa, vẫn có thể gửi một bản cập nhật ngắn với **tình trạng đã xác minh, việc đang làm, phần chưa biết và mốc tiếp**. Nếu không thể gửi đúng lịch, báo người nhận về thay đổi thời gian theo quyền và quy định; không âm thầm dời lịch hoặc sửa timestamp.

## 17. Bàn giao escalation giữa ca trực và nhiều incident

Một escalation có thể tồn tại lâu hơn ca làm việc. Chủ yêu cầu và người phê duyệt được gọi có thể thay đổi. **Mọi lời hứa ACK, quyết định còn chờ và guardrail** phải được bàn giao.

### 17.1. Bản bàn giao cần gì?

- Incident ID, severity/state và tác động mới nhất.
- Task/escalation ID, loại chuyển cấp, người nhận hiện hành và trạng thái ACK.
- Điều đã biết/đã thử, bằng chứng, lý do blocker và tác động chờ.
- Quyết định đã có, approval phạm vi nào, quyết định nào còn thiếu.
- Production action đang chạy, job ID, quyền, guardrail và mốc theo dõi.
- Những người/role backup được phép gọi và lịch gọi theo policy.
- Mốc `report_by`, SITREP/Comms và trigger báo ngay.
- Người kế nhiệm **ACK** sau khi xem record và có quyền phù hợp.

### 17.2. Mẫu handoff

```text
[ESCALATION HANDOFF PROPOSED] INC-20260416-0042 | ESC-07 | 10:00 ICT
Owner cũ: @ic-a -> đề xuất @ic-b.
Purpose: Phê duyệt traffic shift theo DR runbook.
Status: ACKNOWLEDGED by @change-authority, WAITING_ON_EVIDENCE.
Chưa có GO; Ops chưa thực thi thay đổi.
Blocker: cần DR SME xác minh dữ liệu vùng đích.
Đã có: baseline, capacity report và phương án rollback <links>.
Guardrails: không chuyển traffic/replay nếu chưa đủ quyền và điều kiện.
Decision review: 10:12 ICT; Comms update: 10:20 ICT.
Links: <incident> <escalation> <decision-log>.
@ic-b vui lòng [ACK ESC HANDOFF] sau khi xác minh người phê duyệt,
trạng thái job và mốc cập nhật.

[ACK ESC HANDOFF] Tôi nhận ESC-07 từ 10:00 ICT,
đã đọc tình trạng approval, các giới hạn và kênh backup.

[OWNER UPDATE] ESC-07: @ic-a -> @ic-b, hiệu lực 10:00 ICT.
```

Nếu người mới chưa ACK, không coi escalation đã được bàn giao. Người cũ hoặc đầu mối tạm theo runbook vẫn phải bảo vệ mốc/guardrail; nếu không thể tiếp tục, gọi backup được chỉ định.

## 18. Dữ liệu có cấu trúc để theo dõi escalation

Mẫu YAML bên dưới là **ví dụ dữ liệu vận hành**, không phải metadata bài học và không bắt buộc mọi hệ thống dùng cùng trường:

```yaml
incident_id: INC-20260416-0042
escalation_id: ESC-07
as_of: "2026-04-16T09:29:00+07:00"
reason:
  category: authority_and_progress_blocker
  summary: "MIT-07 cần phê duyệt DR; một phần safety gate chưa xác minh"
impact:
  service: Checkout
  region: APAC
  observed: "Gateway 5xx tăng; synthetic checkout lỗi"
  evidence_window: "2026-04-16T09:17:00+07:00/2026-04-16T09:22:00+07:00"
  evidence_url: "<metrics>"
severity:
  current: SEV-2
  source: "<official-incident-record>"
request:
  ask: "Đánh giá GO/NO-GO cho traffic shift từng phần"
  options:
    - "Chuyển traffic có kiểm soát nếu safety gate đạt"
    - "Giữ nguyên, thực hiện biện pháp giảm tải hợp lệ khác"
  authority_required: DR_CHANGE_APPROVER
  recipient: change-authority
  acknowledged_at: "2026-04-16T09:26:00+07:00"
  decision: DEFER
  decision_reason: "Thiếu chứng cứ replication vùng đích"
  approval_url: "<decision-log>"
follow_up:
  required_evidence: "Replication/capacity checks"
  task_id: DR-VERIFY-02
  task_owner: dr-sme
  task_owner_ack: true
  report_by: "2026-04-16T09:34:00+07:00"
  review_at: "2026-04-16T09:35:00+07:00"
guardrails:
  - "Không thực hiện traffic shift khi chưa có approval"
  - "Không replay callback trước khi xác minh idempotency"
coordination:
  incident_commander: ic-oncall
  operations_owner: ops-lead
  communications_owner: comms-oncall
  incident_record_url: "<incident>"
  task_board_url: "<board>"
  escalation_status: WAITING_ON_EVIDENCE
```

Trong công cụ thật, phải bảo toàn lịch sử từng quyết định; không để bản ghi `DEFER` bị sửa thành `GO` mà không có người chốt, timestamp, phạm vi và lý do. Khi bot tạo escalation, **không tự coi người được @mention là đã ACK**.

### 18.1. Bộ trạng thái tham khảo

| Trạng thái | Định nghĩa | Điều kiện để chuyển tiếp |
| --- | --- | --- |
| `PROPOSED` | Đã xác định nhu cầu nhưng chưa gửi | IC/owner xác định đúng người và mức khẩn. |
| `PENDING_ACK` | Đã gửi, chưa được người nhận xác nhận | ACK/DECLINE hoặc gọi backup. |
| `ACKNOWLEDGED` | Người nhận đồng ý xử lý yêu cầu | Cần có quyết định/đầu ra, chưa tự có GO. |
| `WAITING_ON_EVIDENCE` | Thiếu điều kiện làm rõ để chốt | Giao owner kiểm tra và report_by. |
| `DECIDED` | Có kết luận GO/NO-GO/DEFER hoặc phân nguồn lực có quyền | Ghi task thực thi và mốc kiểm chứng. |
| `CLOSED` | Blocker/nhu cầu escalation đã được giải quyết hoặc thay bằng quyết định khác rõ ràng | Ghi kết quả và timeline, giữ incident nếu còn impact. |
| `CANCELLED/SUPERSEDED` | Nhu cầu không còn phù hợp | Ghi lý do, thông báo người nhận, bảo vệ task đang chạy. |

Đừng tự động đánh dấu `CLOSED` khi chỉ nhận ACK. Một yêu cầu phê duyệt đã giải quyết nhưng incident chưa phục hồi hoàn toàn là chuyện bình thường.

## 19. Các phản mẫu thường gặp

| Phản mẫu | Hậu quả | Thay bằng |
| --- | --- | --- |
| “Cứ điều tra tới khi biết root cause mới gọi người khác.” | Cost-of-delay tăng, bỏ lỡ phương án giảm tác động sớm | Timebox dựa trên câu hỏi quyết định; gọi đúng SME khi bế tắc. |
| “Chuyển cấp = gửi email sếp.” | Người nhận có thể không có quyền/kiến thức tháo blocker | Định tuyến theo loại nhu cầu và ma trận thẩm quyền. |
| “Đã gọi mà họ không phản hồi thì cứ chờ.” | Task không có người nhận, mất deadline | Dùng backup/escalation chain và ownership tạm theo policy. |
| “Approver ACK nghĩa là được làm.” | Thay đổi production chưa có GO hợp lệ | Phân biệt ACK, DEFER, GO/NO-GO và phạm vi cụ thể. |
| “Tăng SEV thì mọi thao tác tự được phép.” | Bỏ kiểm soát quyền/an toàn | Chỉ dùng đường emergency được policy ủy quyền. |
| “Không tiến triển nghĩa là phải thử restart.” | Có thể làm lỗi lan rộng hoặc xóa bằng chứng | Chọn phương án bằng đánh giá rủi ro, tính đảo ngược và phép đo. |
| “NO-GO tức không có tiến triển.” | Khuyến khích can thiệp rủi ro | Ghi kết quả NO-GO, điều kiện bổ sung và phương án thay thế. |
| “Đã có 10 người được page nên đủ lực lượng.” | Chưa có ACK, kỹ năng hoặc quyền | Rà availability, WIP, quyền và cam kết người nhận. |
| “Đẩy toàn bộ log vào kênh đông người.” | Nhiễu, rủi ro lộ dữ liệu và khó quyết định | Tóm tắt ASK + link chứng cứ theo quyền. |
| “Vendor báo sẽ sửa nên hứa ETA cho khách.” | Lời hứa không có cơ sở | Giữ mốc cập nhật, nói rõ bất định và workaround. |
| “Đổi ca thì người mới tự hiểu.” | Khoảng trống escalation/approval, quyết định stale | Handoff có ACK, status, guardrail và mốc. |
| “Đã duyệt là incident resolved.” | Bỏ xác minh end-to-end và dữ liệu | Tách quyết định, thực thi, verifying và recovery. |

Các phản mẫu nên được xử lý qua **đào tạo, thiết kế luồng escalation, công cụ, lịch trực và runbook**, không chỉ nhắc một cá nhân “phải khẩn trương hơn”.

## 20. Đo hiệu quả chuyển cấp và học từ hậu kiểm

Một hệ thống escalation tốt giúp **gỡ đúng blocker trước khi rủi ro tăng**, mà không tạo thêm tiếng ồn hoặc lệnh mâu thuẫn.

| Chỉ số/câu hỏi | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Thời gian từ phát hiện blocker đến khi escalation được gửi đúng người | Khả năng nhận biết điều vượt năng lực | Phân biệt lúc blocker xuất hiện với lúc được phát hiện. |
| Thời gian từ page tới **ACK trách nhiệm thực sự** | Chất lượng lịch trực, backup và định tuyến | ACK không đồng nghĩa quyết định hay có quyền. |
| Thời gian từ ACK tới quyết định/đầu ra có ích | Phát hiện nút thắt approval, bằng chứng hoặc nguồn lực | NO-GO có căn cứ vẫn là kết quả có ích. |
| Tỷ lệ escalation có ASK, impact, evidence, guardrail và owner | Mức độ thông điệp có thể hành động | Điền đủ trường không chứng minh đã giảm ảnh hưởng. |
| Số lần yêu cầu chuyển sang nhầm vai trò/phạm vi quyền | Cải tiến ma trận thẩm quyền và runbook | Xem bối cảnh hệ thống, tránh quy lỗi cá nhân. |
| Số task chờ approval nhưng bị chạy trước | Kiểm soát an toàn trong thay đổi production | Cần kiểm tra cả automation/controller, không chỉ thao tác tay. |
| Số lần sự cố bị bỏ lỡ nhịp cập nhật khi chờ escalation | Tính liên tục IC/Comms | Đúng giờ nhưng nội dung sai vẫn có rủi ro. |
| Số handoff không có ACK hoặc trạng thái job không rõ | Nút thắt ca trực và trách nhiệm | Cải thiện cách kiểm tra trạng thái thực. |
| Tỷ lệ escalations có quyết định cuối và timeline | Tính truy vết và học tập | Không ép đóng request chỉ để tăng tỷ lệ. |

### 20.1. Câu hỏi postmortem không đổ lỗi

- Trigger nào cho thấy **đã đến lúc chuyển cấp**, có ai nhận ra nhưng không có đường gọi rõ?
- Runbook có nêu **đúng người có quyền và backup** hay phải dò tìm trong lúc khẩn?
- Vì sao người được page không ACK — lịch trực sai, alert không đến, đang giữ incident khác hay hạ tầng thông báo lỗi?
- Những dữ kiện nào approver còn thiếu, lẽ ra có thể chuẩn bị từ trước?
- Có ai hiểu nhầm ACK thành GO hoặc severity thành quyền thao tác không? Giao diện/công cụ góp phần thế nào?
- Việc bảo toàn chứng cứ, data integrity và quy trình duyệt đã hỗ trợ hay cản trở ra quyết định ra sao?
- Có thể chuẩn hóa request, auto-link timeline, hiển thị trạng thái và diễn tập đường backup nào?
- Khi vendor hoặc approval chậm, nhóm có phương án giảm tác động **được phép** đủ rõ không?

Từ câu trả lời, tạo action items có owner, tiêu chí nghiệm thu và mốc kiểm tra: ví dụ rà ma trận authority, diễn tập ACK failover, nâng độ tin cậy paging, chuẩn hóa safety gate hoặc bổ sung quyền truy vấn chỉ đọc theo nguyên tắc tối thiểu.

## 21. Checklist dùng ngay trong ca trực

**Khi phát hiện bế tắc hoặc vượt quyền:**

- [ ] Có incident ID, severity/state chính thức, impact có nguồn và cửa sổ.
- [ ] Đã xác định rõ task/mục tiêu nào bị chặn, vì sao và chi phí chờ.
- [ ] Đã phân biệt stall điều tra, stall mitigation, thiếu owner, thiếu quyền hoặc phụ thuộc vendor.
- [ ] Có trigger phải báo ngay nếu rủi ro dữ liệu/an ninh/ảnh hưởng lan rộng.
- [ ] Đã kiểm tra thời điểm `report_by` và mốc decision review theo policy.
- [ ] Không nhầm yêu cầu approval với lời nhắc tiến độ hoặc nâng severity.

**Trước khi gửi escalation:**

- [ ] Biết đúng người/vai trò có kỹ năng và **quyền cần thiết**, cùng backup.
- [ ] Thông điệp có IMPACT, BLOCKER, EVIDENCE, ASK, OPTIONS và GUARDRAIL.
- [ ] Có request owner, mốc cần ACK, đầu ra dự kiến và đường escalation tiếp.
- [ ] Thông tin nhạy cảm được phân quyền; link evidence thay vì dán secrets/PII.
- [ ] Các action production có rủi ro chưa được tự thực hiện ngoài phạm vi cho phép.

**Trong thời gian chờ:**

- [ ] Escalation ở trạng thái thực `PENDING_ACK/ACKNOWLEDGED/WAITING_ON_EVIDENCE`.
- [ ] Nếu không ACK, theo backup/chuỗi escalation chứ không chờ vô hạn.
- [ ] Owner cũ vẫn chịu trách nhiệm theo dõi task/rủi ro cho đến khi bàn giao rõ.
- [ ] Những phần an toàn có thể chuẩn bị/kiểm chứng được giao tiếp tục.
- [ ] Không dùng quyền/tài khoản người khác, không tự bỏ approval hoặc guardrail.
- [ ] SITREP/Comms giữ mốc, không biến “chờ approval” thành “đã khắc phục”.
- [ ] Nếu có incident khác, rà resource contention và shared production changes.

**Sau khi có phản hồi:**

- [ ] Phân biệt ACK với GO/NO-GO/DEFER và quyền phê duyệt thực.
- [ ] Decision log ghi người chốt, phạm vi, thời điểm, bằng chứng và điều kiện dừng.
- [ ] Executor và verifier đã ACK trước khi can thiệp, conflict check đã hoàn tất.
- [ ] Có đo trước/sau, xác minh user journey, dữ liệu và side effect khi áp dụng.
- [ ] Đóng escalation theo kết quả; incident chỉ được đóng theo recovery criteria.
- [ ] Việc chuyển ca có ACK, trạng thái job thực và mốc cập nhật tiếp theo.
- [ ] Bài học chuyển thành cải tiến runbook/lịch trực/diễn tập không đổ lỗi.

## 22. Bài tập thực hành và đáp án gợi ý

### Bài tập A — Nhắc tiến độ hay chuyển cấp?

Một task điều tra đã ACK, `report_by` 09:25. Lúc 09:25, owner báo đang kiểm tra trace của một batch chạy lâu và cần thêm một cửa sổ đo phù hợp. Còn một nhánh có thể kiểm tra song song bằng dữ liệu đã có.

**Yêu cầu:** Có cần escalation ngay không? Soạn bản phản hồi của IC với owner, đầu ra và mốc review. Nêu dấu hiệu nào khiến phải chuyển cấp.

*Gợi ý đáp án:* Chưa đủ cơ sở kết luận “không tiến triển” chỉ vì chưa hoàn tất trong một mốc. IC yêu cầu cập nhật kết quả đã quan sát, phạm vi còn thiếu, độ dài phép đo có căn cứ và phân công nhánh song song nếu có giá trị quyết định. Escalate nếu không có owner, không có đường lấy dữ liệu, rủi ro tăng hoặc kết quả không thể có trong thời gian cần quyết định. Không áp timebox mù cho phép đo phải chờ đủ mẫu.

### Bài tập B — Vượt quyền dù incident rất nghiêm trọng

Sự cố Checkout được chốt SEV cao theo policy. Ops có phương án replay hàng loạt callback để giảm backlog. Một số client timeout đã commit; chưa có đối soát và người trực chỉ có quyền xem metric.

**Yêu cầu:** Viết `[ESCALATION REQUEST]` đến đúng loại vai trò, gồm tác động, rủi ro, điều kiện NO-GO, phép kiểm tra cần thiết và một cách làm an toàn song song.

*Gợi ý đáp án:* Gọi chủ dữ liệu/DB/Payments và change authority theo policy để đánh giá tính toàn vẹn/idempotency và phê duyệt; **NO-GO replay** khi chưa đủ điều kiện. Giao phép đối soát chỉ đọc theo quyền, tìm biện pháp ngăn backlog tăng hợp lệ, giữ Comms/SITREP; không dùng severity làm lý do vượt quyền.

### Bài tập C — Người nhận ACK nhưng chưa GO

Approver nhận page lúc 14:12 và phản hồi “ACK, tôi cần kiểm tra khả năng rollback trước khi duyệt”. Một kỹ sư nói “approver đã phản hồi rồi nên chạy”.

**Yêu cầu:** Chỉ ra sai lầm, trạng thái task hợp lệ và thông điệp tiếp theo.

*Gợi ý đáp án:* ACK chỉ xác nhận tiếp nhận; chưa có quyết định GO. Giữ `PENDING_APPROVAL` hoặc `WAITING_ON_EVIDENCE`, xác định owner thu thêm bằng chứng về rollback/compatibility, mốc và người chốt; không thực thi cho đến khi điều kiện và approval hợp lệ.

### Bài tập D — Không ai ACK đúng lúc

Một Gateway SME được page qua kênh chính nhưng chưa phản hồi, trong khi lỗi lan sang vùng mới và IC đang cân nhắc chuyển traffic. Hệ thống chat có dấu hiệu trễ.

**Yêu cầu:** Nêu chuỗi hành động trước khi quyết định GO/NO-GO.

*Gợi ý đáp án:* Báo IC về ảnh hưởng mới; xác nhận paging và dùng backup/kênh dự phòng theo runbook. Không tính SME chưa ACK là đang kiểm tra. Đặt task PENDING_ACK, giao người tạm giám sát, giữ guardrail và approval. Nếu có người thay, yêu cầu ACK và quyền phù hợp; đánh giá trạng thái controller/job trước thao tác mới.

### Bài tập E — Escalation tới nhầm người

Ops cần người phê duyệt failover sang vùng dự phòng. Một quản lý nhóm phần mềm phản hồi “làm đi”, nhưng runbook quy định một DR authority riêng phải phê duyệt phạm vi đó.

**Yêu cầu:** Chọn quyết định tại thời điểm này, cách phản hồi và đường tiếp tục.

*Gợi ý đáp án:* Không coi lời nói từ người không có quyền là approval hợp lệ; giữ `PENDING_APPROVAL`, tìm đúng DR authority/backup. Tóm tắt rủi ro capacity/replication/data, phương án đảo ngược và ảnh hưởng chờ. Nếu người quản lý có thể hỗ trợ điều phối, ghi vai trò hỗ trợ chứ không gán quyền approval. Không chạy thay đổi trước khi được phê duyệt.

### Bài tập F — Vendor chậm, khách hàng hỏi ETA

Một dependency của nhà cung cấp bị suy giảm. Vendor ticket đã được mở nhưng chưa có ETA đáng tin. CS yêu cầu “cho khách hàng một giờ khôi phục cụ thể”.

**Yêu cầu:** Viết hai đoạn ngắn: escalation tới vendor và bản cập nhật khách hàng.

*Gợi ý đáp án:* Vendor: ticket ID, vùng/service/tác động, cửa sổ metric, hỗ trợ cần, đầu mối và mốc follow-up theo hợp đồng. Khách hàng: xác nhận chức năng bị ảnh hưởng, đang phối hợp xử lý với đơn vị liên quan, các biện pháp đã thực hiện thực tế và **thời gian cập nhật tiếp theo**; không hứa ETA thiếu căn cứ hoặc đổ lỗi chưa xác minh.

### Bài tập G — Hai incident tranh một operator

Incident A đang traffic shift production; Incident B mới xuất hiện với Auth login lỗi và cũng cần thay đổi Gateway. Chỉ một operator đủ quyền, chưa có handoff, hai IC đều page cùng người.

**Yêu cầu:** Đề xuất cách escalation nguồn lực và change conflict.

*Gợi ý đáp án:* Bảo vệ hành động A đang chạy, kiểm tra job/guardrail, không chuyển operator khi chưa bàn giao. Gọi backup cho B, tạo liaison/change coordinator, yêu cầu người có quyền phân bổ nguồn lực chốt theo impact/risk của hai incident. Những thay đổi xung đột phải tuần tự hóa, có approval riêng và kết quả xác minh cho từng dịch vụ.

### Bài tập H — Diễn tập quy trình escalation toàn vòng

Chia nhóm thành IC, Investigation Lead, Operations Lead, DBA/Payments SME, Change Approver, Communications Lead và Scribe. Người hướng dẫn lần lượt phát các thẻ tình huống:

1. Checkout 5xx tăng; Investigation chưa phân biệt được ba giả thuyết, nhưng một phép thử có đầu ra an toàn.
2. Xuất hiện timeout đã commit, replay trở nên rủi ro; owner dữ liệu đang bận một incident khác.
3. Ops đề xuất traffic shift, cần approver; approver đầu không ACK.
4. Backup approver ACK nhưng yêu cầu thêm kiểm tra capacity; action chưa GO.
5. Có approval hợp lệ; mitigation giảm 5xx nhưng synthetic còn thất bại và backlog chưa đối soát.
6. Ca trực kết thúc, cần bàn giao escalation và các task VERIFYING.

Mỗi vòng, nhóm phải:

- Viết `[PROGRESS/ESCALATION]` có impact, blocker, ASK, guardrail, owner và mốc.
- Chọn đúng loại chuyển cấp, người có quyền và backup; phân biệt ACK với GO.
- Cập nhật task board, decision log và SITREP; không bắt Comms dựa vào phỏng đoán.
- Giữ ranh giới tác vụ đang chuẩn bị, chờ duyệt, đang chạy và đang xác minh.
- Giao việc có ACK, chỉ họp ngắn với đúng người cần chốt.
- Bảo vệ dữ liệu và production resources khi người có quyền chưa phản hồi.
- Sau mitigation, giải thích vì sao sự cố chưa được coi là resolved.
- Bàn giao có ACK và ghi kết quả để hậu kiểm không đổ lỗi.

**Tiêu chí đánh giá:** Một người mới tham gia có thể đọc bản ghi và trả lời: **Vấn đề đang bị chặn là gì? Rủi ro chờ đợi ra sao? Ai được gọi, đã ACK hay GO? Có điều gì tuyệt đối chưa được làm? Ai chịu trách nhiệm tới mốc tiếp? Phương án nào đã thực sự được triển khai và tác động được xác minh đến đâu?**

## 23. Câu hỏi ôn tập

1. Chuyển cấp khác nhắc tiến độ, bàn giao nhiệm vụ và nâng severity như thế nào?
2. Vì sao nhiều tin nhắn “đang kiểm tra” vẫn có thể là dấu hiệu không có tiến triển?
3. Những kết quả nào của một phép thử được coi là tiến triển dù chưa biết root cause?
4. Khi nào cần chuyển cấp ngay mà không chờ `report_by`?
5. Sự khác nhau giữa chuyển cấp kỹ thuật và chuyển cấp quyền quyết định là gì?
6. Incident Commander có mặc nhiên quyền phê duyệt mọi production change khi severity tăng không?
7. `ACK ESC` xác nhận điều gì, và nó chưa xác nhận điều gì?
8. Một yêu cầu chuyển cấp cần dữ liệu gì để approver ra GO/NO-GO?
9. Vì sao phản hồi NO-GO có căn cứ không phải thất bại của escalation?
10. Nếu approver vắng mặt, những việc nào vẫn có thể làm an toàn và những việc nào phải chờ?
11. Việc chờ hỗ trợ vendor có cho phép công bố ETA khôi phục chưa được xác minh không?
12. Khi cần chuyển operator đang làm incident A sang incident B, phải bảo vệ điều gì?
13. Làm sao ghi nhận và xử lý hai quyết định GO/NO-GO mâu thuẫn từ các kênh khác nhau?
14. Khi nào một escalation được coi là đóng vòng, và vì sao incident vẫn có thể mở sau đó?
15. Những dữ kiện nào cần giữ để postmortem phân tích vì sao chuyển cấp chậm mà không đổ lỗi cá nhân?

**Kết quả mong đợi:** Người học có thể chủ động **nhận diện bế tắc và ranh giới quyền hạn**, chuyển cấp đến đúng người/cơ chế với yêu cầu quyết định rõ, giữ an toàn trong lúc chờ và xác minh rằng blocker thật sự được tháo. Nhờ đó Incident Command tránh cả hai cực đoan — điều tra hoặc chờ phê duyệt vô hạn, và hành động vội vượt quyền — đồng thời duy trì tiến độ khôi phục, truyền thông đáng tin và lịch sử đủ tốt để cải tiến runbook, lịch trực và diễn tập sau sự cố.
