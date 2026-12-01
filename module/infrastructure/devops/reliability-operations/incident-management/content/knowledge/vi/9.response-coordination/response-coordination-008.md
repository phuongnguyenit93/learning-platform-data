# Tổng hợp tiến độ mà không kéo mọi người vào một cuộc họp kéo dài

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích tại sao **tổng hợp tiến độ liên tục** cần thiết trong ứng phó sự cố, nhưng một cuộc họp kéo dài với toàn bộ kỹ sư thường không phải cách hiệu quả nhất để thực hiện.
2. Thiết kế quy trình **báo cáo bất đồng bộ có cấu trúc** để Incident Commander (IC) và Scribe nắm được tác động, thay đổi mới, tiến độ các luồng, blocker, rủi ro và quyết định đang chờ.
3. Tạo **bản tổng hợp dựa trên thay đổi** (delta-based update) thay vì yêu cầu từng người thuật lại toàn bộ những việc đã làm.
4. Xác định **khi nào nên dùng chat/task board**, khi nào cần một cuộc đồng bộ ngắn với đúng người, và khi nào bridge thời gian thực là cần thiết vì mức rủi ro hoặc nhịp quyết định.
5. Giữ thông tin nhất quán giữa nhiệm vụ, các luồng điều tra/giảm thiểu/truyền thông, SITREP, nhật ký quyết định và thông báo cho stakeholder.
6. Xử lý báo cáo chậm, dữ kiện mâu thuẫn, công cụ mất kết nối, thay đổi ca trực và tình huống nhiều đội cùng tham gia mà không làm mất trách nhiệm hoặc kéo dài ảnh hưởng.
7. Đánh giá chất lượng điều phối bằng **khả năng ra quyết định và bảo vệ thời gian xử lý**, không chỉ số cuộc họp hoặc số tin nhắn.

Bài học thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu lớn của năng lực này là quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài này tập trung vào câu hỏi thực tế: **làm sao để IC nhìn thấy toàn cảnh mà các chuyên gia vẫn có thời gian khắc phục sự cố?**

> **Nguyên tắc cốt lõi:** **Không cần mọi người cùng có mặt để mọi người cùng có thông tin.** Mỗi đầu mối gửi bản cập nhật ngắn, có thể hành động vào một nguồn chung; IC/Scribe tổng hợp và chỉ triệu tập người cần thiết khi thật sự có quyết định, rủi ro hoặc phụ thuộc không thể giải quyết bất đồng bộ.

## 1. Vì sao cuộc họp cập nhật kéo dài có thể làm chậm khôi phục?

Trong sự cố phức tạp, có nhiều việc quan trọng diễn ra cùng lúc:

- Investigation kiểm tra log, trace và giả thuyết lỗi.
- Operations đánh giá rollback, cô lập thành phần, chuyển traffic hoặc phương án giảm thiểu khác.
- Nhóm database kiểm tra tính toàn vẹn giao dịch và backlog.
- Communications chuẩn bị bản tin cho CS, quản lý, khách hàng hoặc đối tác.
- IC sắp thứ tự ưu tiên, xử lý phụ thuộc và điều phối quyết định.

Một phản xạ phổ biến là yêu cầu **mọi người ở lại bridge và lần lượt báo cáo**. Phương án này có ích khi nhóm phải ra quyết định nhanh trong một tình huống đang biến động, nhưng thường tạo ra chi phí không cần thiết khi phần lớn công việc là kiểm tra độc lập.

### 1.1. Các chi phí dễ bị bỏ qua

| Vấn đề | Biểu hiện trong cuộc họp | Ảnh hưởng đến ứng phó |
| --- | --- | --- |
| **Chuyển ngữ cảnh** | Kỹ sư phải ngừng phân tích trace để nghe báo cáo của năm nhóm khác | Chậm hoàn tất phép thử và giảm chất lượng tập trung. |
| **Thông tin lặp** | Mỗi người kể lại từ đầu những gì đã nói ở cuộc họp trước | Tốn thời gian, dễ làm lệch các mốc sự kiện. |
| **Nhiều người chờ một người** | Tất cả ngồi nghe khi một SME đang mở dashboard hoặc chờ query | Tạo hàng chờ giữa những công việc vốn có thể song song. |
| **Không có đầu ra rõ** | Cuộc họp kết thúc nhưng chưa chốt owner, quyết định hoặc mốc báo | Cảm giác đã đồng bộ nhưng tiến độ thực chất không tăng. |
| **Thông tin chỉ tồn tại trong lời nói** | Một quyết định quan trọng nằm trong hội thoại thoại | Người đến muộn không biết gì; timeline thiếu căn cứ. |
| **Quá tải người chỉ huy** | IC vừa chủ trì, vừa hỏi từng người, vừa viết ghi chú và debug | Mất khả năng quan sát toàn bộ hệ thống và xử lý ưu tiên. |
| **Trì hoãn thông tin khẩn** | Một kỹ sư chờ tới lượt báo cáo mới nói rủi ro dữ liệu | Làm chậm quyết định dừng/đảo ngược hành động nguy hiểm. |

Vấn đề **không phải “họp luôn xấu”**. Vấn đề là dùng cuộc họp chung để làm việc mà **một bản cập nhật có cấu trúc hoặc một trao đổi nhỏ với đúng người** sẽ làm tốt hơn.

### 1.2. Thay đổi câu hỏi điều phối

Thay vì hỏi tuần tự: “Từng người đã làm gì từ nãy đến giờ?”, IC nên hỏi:

1. **Tác động người dùng đã thay đổi chưa?** Ở đâu, khi nào, nguồn nào xác minh?
2. **Phát hiện mới nào làm đổi mục tiêu hoặc phương án?**
3. **Có thao tác production đang chạy hoặc rủi ro mới phải xử lý ngay không?**
4. **Việc nào bị chặn, ai cần quyết định hoặc cung cấp nguồn lực?**
5. **Lần kiểm tra tiếp theo khi nào? Ai chịu trách nhiệm?**

Năm câu hỏi định hướng **quyết định và kết quả**. Chúng có thể được trả lời từ một bảng tiến độ đã cập nhật và một bản SITREP ngắn mà không buộc tất cả dừng việc.

## 2. Chọn đúng cơ chế: bất đồng bộ, đồng bộ ngắn hay bridge liên tục?

**Bất đồng bộ (asynchronous)** nghĩa là người thực hiện gửi cập nhật vào kênh hoặc bản ghi mà người khác có thể đọc và xử lý không cần cùng có mặt trong một thời điểm. **Đồng bộ (synchronous)** nghĩa là các vai trò tương tác trực tiếp qua cuộc gọi hoặc trao đổi thời gian thực để giải quyết việc đang cần phối hợp tức thì.

Không nên coi bất đồng bộ là mục tiêu tuyệt đối. Chọn cách phù hợp theo **thời gian cần quyết định, mức độ phụ thuộc và nguy cơ nếu chậm**.

| Tình huống | Cách phù hợp thường gặp | Vì sao? |
| --- | --- | --- |
| Kiểm tra giả thuyết bằng truy vấn log chỉ đọc | Task board và báo kết quả bất đồng bộ | Một chuyên gia có thể làm liên tục, báo kết quả khi đủ dữ liệu. |
| Kiểm tra backlog hoặc synthetic sau mitigation | Báo trạng thái theo mốc và thông báo ngay khi xấu đi | Có thời gian quan sát, không cần họp liên tục. |
| Hai người đang định thay đổi cùng tài nguyên production | Đồng bộ trực tiếp ngắn giữa Ops/owner/IC hoặc người có thẩm quyền | Cần chốt thứ tự, trách nhiệm và điều kiện dừng trước khi thực thi. |
| Nghi ngờ mất dữ liệu hoặc lộ thông tin nhạy cảm đang diễn ra | Báo khẩn và tập hợp ngay vai trò có thẩm quyền qua kênh phù hợp | Chờ đến bản tổng hợp định kỳ có thể nguy hiểm. |
| IC cần chọn giữa rollback và failover với rủi ro trái chiều | Cuộc quyết định ngắn, đúng SME và người phê duyệt | Có phụ thuộc cần so sánh ngay, không nên tổ chức họp toàn công ty. |
| Comms chuẩn bị cập nhật CS theo SITREP đã xác minh | Phối hợp bất đồng bộ, xin duyệt theo quy trình | Không cần kéo cả nhóm debug vào việc biên tập nội dung. |
| Sự cố có nhiều nhánh thao tác liên tục gây rủi ro chồng chéo | Bridge thời gian thực cho nhóm thực sự điều phối thao tác | Cần liên lạc tức thì; vẫn phải có Scribe ghi quyết định. |
| Giao ca sau khi hệ thống ổn định hơn | Handoff có văn bản, ACK và trao đổi ngắn nếu cần | Giữ ngữ cảnh mà không bắt toàn bộ đội nghe bàn giao. |

**Quy tắc quyết định:** Nếu người nhận có thể đọc một thông điệp, thực hiện nhiệm vụ và báo kết quả mà không ảnh hưởng an toàn hay chậm quyết định trọng yếu, **ưu tiên bất đồng bộ**. Nếu phải thương lượng thứ tự thao tác, phê duyệt, chốt rủi ro hoặc ra quyết định trong thời gian rất ngắn, **dùng đồng bộ có mục tiêu rõ**.

## 3. Điều kiện tiên quyết để tổng hợp bất đồng bộ có hiệu quả

Một nhóm chỉ có thể giảm họp khi **thông tin đủ dễ tìm và đáng tin**. Nếu thiếu bản ghi chuẩn, mọi người lại phải gọi nhau để biết tình hình.

### 3.1. Một nguồn trạng thái chung

Tối thiểu cần có:

- **Incident ID chuẩn:** liên kết tất cả hành động, phát hiện, quyết định và thông báo tới cùng một sự cố.
- **Kênh Incident Command:** nơi phát hành các quyết định và thay đổi ảnh hưởng quan trọng.
- **Incident record / timeline:** nơi giữ lịch sử bền vững với timestamp, người thao tác và liên kết bằng chứng.
- **SITREP hiện hành:** bức tranh tóm tắt tác động, severity, state, điều đã biết/chưa biết, mục tiêu và lần cập nhật tiếp theo.
- **Action board:** nhiệm vụ có owner đã ACK, đầu ra cần báo, `report_by`, trạng thái, phụ thuộc và blocker.
- **Danh sách vai trò:** IC, Ops, Investigation, Comms, Scribe/Timeline Keeper, các SME và người dự phòng.
- **Quy tắc khẩn:** trigger nào phải thông báo ngay dù chưa đến lịch.

Sự khác nhau giữa các thành phần:

| Thành phần | Là nguồn chuẩn cho điều gì? | Không nên dùng thay cho |
| --- | --- | --- |
| Incident record | ID, severity/state chính thức, timeline, liên kết | Chat làm lịch sử duy nhất. |
| Action board | Ai đang làm gì, task nào chờ, báo lại khi nào | Một chuỗi @mention không có ACK. |
| SITREP | Tình hình hiện tại và mục tiêu ứng phó | Mọi dòng log hoặc cuộc họp kéo dài. |
| Decision log | Quyết định, căn cứ, thẩm quyền, người thực hiện | Tin “đã thống nhất” không có điều kiện và timestamp. |
| Kênh điều phối | Trao đổi cần phối hợp, cảnh báo khẩn, công bố bản tóm tắt | Các thread debug riêng lẻ không có điểm quy về. |
| Kênh truyền thông | Thông điệp đã duyệt cho từng nhóm nhận | Kênh kỹ thuật chứa giả thuyết hoặc thông tin nhạy cảm. |

**Một nguồn sự thật không có nghĩa một màn hình duy nhất.** Có thể dùng công cụ quản lý incident, ticket, chat và dashboard, miễn mỗi loại thông tin có nơi có thẩm quyền và được liên kết rõ. Nếu nhiều công cụ có thể sửa severity hoặc trạng thái, cần thống nhất nguồn nào quyết định cuối cùng.

### 3.2. Một đầu mối cho mỗi workstream

Các nhánh Investigation, Mitigation, Communications và chuyên gia phụ thuộc có thể có nhiều người. Nhưng IC chỉ cần **một người tổng hợp kết quả cho mỗi nhánh**.

Ví dụ:

- Investigation Lead lấy kết quả từ SRE, Backend, DB và báo một câu kết luận có bằng chứng.
- Operations Lead tổng hợp phương án, thao tác đã thực thi, hiệu quả và rủi ro.
- Communications Lead nhận SITREP đã thống nhất để phát thông tin đúng người.
- Scribe cập nhật timeline và tổng hợp thay đổi cho IC.

Không yêu cầu mười kỹ sư cùng trả lời lần lượt trong kênh chính nếu đã có một owner tổng hợp. Các SME vẫn báo **ngay** khi phát hiện rủi ro hoặc bằng chứng thay đổi quyết định, không đợi đầu mối tổng hợp nếu sự chậm trễ gây nguy hiểm.

### 3.3. ACK người chịu trách nhiệm

“Đã tag” hoặc “đã đưa tên lên bảng” không chứng minh một đầu mối đã nhận việc. Giao trách nhiệm tổng hợp như một task:

```text
[ASSIGN PROGRESS OWNER] INC-20260416-0042 | 09:16 ICT
@investigation-lead: Tổng hợp phát hiện của Gateway, Payments và DB.
Đầu ra: thay đổi mới về tác động/giả thuyết, bằng chứng, blocker,
        câu hỏi cần IC/Ops quyết định.
Báo lại: 09:23 ICT hoặc NGAY nếu phát hiện nguy cơ mất/ghi trùng dữ liệu.
Xin [ACK INVESTIGATION PROGRESS] hoặc [DECLINE].
```

Người nhận cần phản hồi. Nếu chưa ACK, ghi `PENDING_ACK` và gọi backup hoặc chỉ định người tạm theo runbook. **Không giảm họp khi chẳng ai chịu trách nhiệm truyền thông tin giữa các nhóm.**

## 4. Mẫu cập nhật tối thiểu: chỉ báo điều có ích cho quyết định

Mỗi owner nên gửi một thông điệp đủ ngắn để đọc nhanh, nhưng đủ chi tiết để người khác không phải gọi hỏi lại. Một mẫu thực dụng là **DELTA – IMPACT – NEXT – HELP**:

1. **DELTA:** từ lần trước đã thay đổi điều gì?
2. **IMPACT:** thay đổi đó ảnh hưởng mục tiêu, người dùng hoặc rủi ro ra sao?
3. **NEXT:** đang làm gì tiếp, đầu ra nào cần kiểm chứng và khi nào báo lại?
4. **HELP:** đang bị chặn, cần người/approval/quyết định nào?

Kèm các trường định danh và mức chắc chắn để tránh nhầm:

- Incident ID, task ID/workstream, owner và `as_of` có múi giờ.
- **State:** IN_PROGRESS, BLOCKED, VERIFYING, DONE hoặc trạng thái công cụ tương đương.
- **Evidence:** link dashboard/timeline/query đã được kiểm soát quyền; cửa sổ dữ liệu và mẫu số khi dùng metric.
- **Confidence:** phân biệt CONFIRMED / ESTIMATED / HYPOTHESIS / UNKNOWN.
- `report_by` hoặc mốc kiểm tra tiếp, cùng trigger báo ngay.

### 4.1. Một thông điệp tốt

```text
[PROGRESS][INV-03] INC-20260416-0042 | as of 09:23 ICT
Owner: @db-oncall | State: IN_PROGRESS
DELTA: Đối soát 40 request timeout APAC; 6 request đã commit ở backend.
IMPACT: Retry/replay thiếu kiểm soát có thể gây ghi trùng; chưa khẳng định
        có giao dịch bị ghi trùng trong toàn bộ tập khách hàng.
EVIDENCE: <đường dẫn kiểm tra có quyền>, mẫu 09:09–09:16 ICT.
NEXT: Kiểm tra idempotency và callback backlog; báo lại trước 09:33.
HELP: Cần @queue-oncall cấp dữ liệu callback theo quy trình được phép.
URGENT: Báo IC/Ops ngay nếu thấy dấu hiệu ghi trùng hoặc mất dữ liệu.
```

IC đọc trong một lượt để biết phải **giữ guardrail không replay**, ai đang làm rõ và blocker cần xử lý. Không cần gọi cả nhóm DB vào bridge chỉ để nghe lại các con số.

### 4.2. Một thông điệp không hữu ích

```text
09:23 @db-oncall: Vẫn đang xem DB, chưa có gì mới.
```

Tin này có thể đúng nhưng chưa giúp ra quyết định: không rõ đã xem gì, còn blocker nào, rủi ro nào chưa giải quyết hay lúc nào có tin tiếp. Có thể sửa thành:

```text
[PROGRESS][INV-03] INC-20260416-0042 | 09:23 ICT
DELTA: Chưa có kết luận mới đã xác minh kể từ 09:18.
Đã làm: Thu thập mẫu timeout; đang chờ đối soát với backend transaction.
Blocker: Quyền callback log chưa có; @queue-oncall đang xử lý.
Guardrail giữ nguyên: chưa replay khi idempotency chưa xác minh.
Báo lại: 09:33 ICT; báo ngay nếu phát hiện bất nhất dữ liệu.
```

**Không có kết luận mới** vẫn là một trạng thái có giá trị nếu gắn với hành động, rào cản và mốc tiếp theo.

### 4.3. Không yêu cầu mọi người viết nhật ký hoạt động

Một bản tổng hợp tiến độ không cần mọi bước như “mở dashboard”, “đọc 20 dòng log”, “gõ lệnh grep”. Chỉ đưa lên khi bước đó thay đổi **mức chắc chắn, kết quả, rủi ro, blocker hoặc hành động**. Chi tiết kỹ thuật nằm ở ghi chú điều tra hoặc log công cụ, có thể liên kết.

| Nên đưa vào kênh chính | Có thể giữ trong nhánh kỹ thuật |
| --- | --- |
| Tác động mới được xác minh hoặc mở rộng | Toàn bộ log thô, trace dài, query thử nghiệm |
| Giả thuyết đã bị bác bỏ, dữ kiện mới chọn phương án | Danh sách mọi ý tưởng chưa kiểm tra |
| Quyết định có thẩm quyền và điều kiện dừng | Tranh luận nhỏ về câu lệnh chưa được giao thực hiện |
| Thao tác production, phạm vi, kết quả trước/sau | Từng dòng tiến trình của script nếu đã có job link |
| Blocker cần IC/Ops xử lý | Chi tiết làm việc riêng không ảnh hưởng quyết định |
| Phát hiện an ninh/dữ liệu theo đường phù hợp | Bằng chứng nhạy cảm trong kênh hạn chế riêng |

## 5. Tổng hợp theo tầng: chuyên gia → đầu mối luồng → IC → Communications

Để tránh IC nhận hàng trăm thông điệp, dùng **tổng hợp phân tầng**. Mỗi tầng chỉ nâng thông tin **có ích cho tầng kế tiếp**.

```mermaid
flowchart TD
    A1["SME Gateway: error rate / routing"] --> I["Investigation Lead: phát hiện có chứng cứ"]
    A2["SME DB: transaction integrity"] --> I
    A3["SME Payments: retry / version"] --> I
    B1["Operator: thay đổi production"] --> O["Operations Lead: hành động và kết quả"]
    B2["Verifier: synthetic / backlog"] --> O
    I --> S["Scribe: timeline, action board, delta digest"]
    O --> S
    S --> IC["Incident Commander: mục tiêu, quyết định, SITREP"]
    IC --> C["Communications Lead: thông tin đã xác minh và duyệt"]
    C --> D["CS / stakeholder / status page"]
    D -->|"Phản ánh người dùng có giá trị"| IC
    IC -->|"Ưu tiên, quyết định, blocker"| I
    IC -->|"Phương án và giới hạn"| O
```

### 5.1. Quy trình tổng hợp một vòng

**Bước 1 — Thu bản cập nhật tại điểm báo của từng owner.** Không phát lời gọi “mọi người report” vào toàn kênh. Dùng task board, thông điệp tự động nhắc đúng owner hoặc các thread theo nhánh. Mỗi owner gửi **delta**, kết quả và blocker.

**Bước 2 — Scribe hoặc người tổng hợp rà soát.** Đọc các cập nhật có timestamp, kiểm tra nguồn, loại bỏ lặp, đối chiếu task ID, đánh dấu báo cáo chưa tới và vấn đề cần hỏi lại. Scribe không tự biến giả thuyết thành kết luận.

**Bước 3 — Lập bản tóm tắt ngắn cho IC.** Gộp tình hình theo mục tiêu, không theo tên người phát biểu: tác động, phát hiện mới, mitigation đang chạy, mức hiệu quả, quyết định chờ, rủi ro và lần cập nhật tiếp theo.

**Bước 4 — IC xác nhận ưu tiên và quyết định.** IC trả lời việc nào tiếp tục, việc nào dừng, ai nhận blocker, có cần cuộc đồng bộ ngắn hoặc escalation không. Nếu không có quyết định mới, IC xác nhận giữ hướng đi.

**Bước 5 — Cập nhật SITREP và timeline.** Bản tổng hợp có `as_of`, bản cũ được lưu, quyết định có người chốt và đường dẫn. Các action owner nhận điều chỉnh qua cùng nguồn.

**Bước 6 — Comms lấy phần đã được xác minh.** Tin cho CS, quản lý và khách hàng được soạn theo mức chi tiết, quyền và lịch đã cam kết. Không chuyển nguyên giả thuyết debug ra bên ngoài.

### 5.2. Tổng hợp theo “ngoại lệ và quyết định” (management by exception)

Nếu một nhánh đang tiến triển bình thường theo kế hoạch, IC không cần nghe mọi bước trung gian. Đầu mối chủ động báo khi có:

- Tác động hoặc severity thay đổi.
- Dữ kiện làm đổi giả thuyết, mục tiêu hoặc phương án.
- Rủi ro mới, điều kiện dừng hoặc yêu cầu hỗ trợ.
- Task trễ, thiếu owner, phụ thuộc bị chặn hoặc xung đột thao tác.
- Thao tác production đã thực hiện và kết quả đo khác dự kiến.
- Tiêu chí khôi phục đạt/chưa đạt với bằng chứng.

**Quản lý theo ngoại lệ không đồng nghĩa bỏ báo cáo định kỳ.** Owner vẫn báo tại `report_by`, kể cả không có thay đổi quan trọng; chỉ cần báo ngắn thay vì thuật lại toàn bộ công việc.

### 5.3. Scribe không phải người quyết định kỹ thuật

Scribe có thể gộp:

```text
[DIGEST DRAFT] INC-20260416-0042 | as of 09:25 ICT
Impact: Checkout APAC vẫn lỗi, chưa xác minh khôi phục.
Investigation:
  - Confirmed: Gateway 5xx ~16% request (09:19–09:23); synthetic lỗi.
  - New: Một số timeout đã commit, chưa biết tỷ lệ toàn bộ.
Mitigation:
  - Dừng rollout đã hoàn tất; đang đánh giá traffic shift.
  - Chưa có hành động được duyệt để replay callback.
Blockers:
  - INV-03 cần queue-oncall truy xuất callback theo quyền.
Decisions needed:
  - D-04: có cho chuyển traffic từng phần không, sau khi kiểm tra capacity?
Next:
  - Ops báo trước 09:28; DB báo trước 09:33.
  - SITREP kế tiếp 09:35.
Nguồn: <action board> <timeline> <metrics>
```

Sau đó IC kiểm chứng phần liên quan và công bố bản chính thức. **Một bản nháp tổng hợp không được tự động xem là quyết định hoặc xác nhận đã phục hồi**.

## 6. Một bản tổng hợp tiến độ cần chứa gì?

Một bản **progress digest** hữu ích cho Incident Command có thể nằm trong 8–15 dòng, tùy độ phức tạp:

| Mục | Mục đích | Câu hỏi phải trả lời |
| --- | --- | --- |
| **Incident ID / `as_of`** | Tránh nhầm bản hoặc dùng dữ liệu cũ | Bản nào, hiệu lực lúc nào? |
| **Severity / state** | Biết mức ưu tiên và pha ứng phó | Có đổi cấp hoặc trạng thái không? |
| **Impact / trend** | Giữ trọng tâm người dùng | Hệ thống đang xấu đi, ổn định hay cải thiện theo bằng chứng? |
| **Delta since last digest** | Giảm thông tin lặp | Có điểm gì mới thật sự ảnh hưởng quyết định? |
| **Active objectives** | Không lạc vào hàng chục việc | Mục tiêu 1–3 quan trọng nhất hiện tại là gì? |
| **Workstream status** | Theo dõi Investigation, Ops, Comms | Ai nhận, tiến độ hoặc kết quả đến đâu? |
| **Blockers / decisions** | Xác định việc IC cần làm | Ai có quyền hoặc nguồn lực giải quyết? |
| **Risks / guardrails** | Ngăn thao tác không an toàn | Điều gì phải dừng hoặc không được tự làm? |
| **Next actions / owners / times** | Biến thông tin thành hành động | Ai báo lại khi nào, theo nguồn đo gì? |
| **Links** | Truy vết không kéo dài bản tin | Timeline, decision log, dashboard, action board ở đâu? |

### 6.1. Mẫu tổng hợp hiện trạng ngắn

```text
[COMMAND DIGEST] INC-20260416-0042 | 09:30 ICT
Severity: SEV-2 | State: MITIGATING
Impact: Checkout APAC lỗi; 5xx giảm nhưng synthetic còn thất bại.
DELTA:
  - Route A có pool saturation cao, chưa xác minh root cause.
  - Sau traffic shift có kiểm soát, Gateway 5xx giảm ~16% -> ~5%.
  - DB thấy một số timeout đã commit; replay vẫn bị chặn.
OBJECTIVES:
  1. Giảm ảnh hưởng checkout mà không ghi trùng giao dịch.
  2. Xác minh luồng thanh toán end-to-end và backlog.
WORKSTREAMS:
  - Investigation @inv-lead: kiểm tra transaction/idempotency; 09:35.
  - Ops @ops-lead: đo hiệu quả và khả năng phục hồi; 09:38.
  - Comms @comms-oncall: cập nhật CS theo dữ kiện đã duyệt; 09:40.
BLOCKER: cần queue-oncall cung cấp callback logs có quyền.
DECISION: chưa mở replay; không tuyên bố RECOVERED.
NEXT SITREP: 09:40 ICT | Evidence: <board> <timeline> <dashboard>
```

Mẫu sử dụng các mốc và giá trị **minh họa**, không phải dữ liệu của một sự cố thật. Trong thực tế mỗi số liệu cần cửa sổ, phạm vi, đơn vị và nguồn ở bản ghi liên kết.

### 6.2. Bản tổng hợp dành cho người đến muộn

Một người vừa vào kênh thường hỏi “tóm tắt giúp từ đầu”. Nếu bản ghim có **bản SITREP mới nhất**, bảng owner, các quyết định đang mở và liên kết timeline, người đó có thể tự đọc trước. Điều này giảm nhu cầu tổ chức thêm một cuộc gọi “onboarding người mới” cho cả nhóm.

Thông điệp vào ca:

```text
[JOINING INCIDENT] INC-20260416-0042
1) Xem SITREP hiện hành: <link>
2) Xem task board và owner: <link>
3) Quyết định và guardrails: <link>
4) Nếu được giao việc, ACK task cụ thể trong kênh hoặc công cụ.
5) Báo IC/Scribe khi gặp dữ kiện làm thay đổi ảnh hưởng/rủi ro.
Không yêu cầu toàn bộ team kể lại diễn biến trừ khi có quyết định khẩn.
```

Đừng lạm dụng “tự đọc tài liệu” khi người mới cần làm một thao tác nguy hiểm ngay; lúc đó **handoff trực tiếp** và xác nhận hiểu guardrail là cần thiết.

## 7. Chỉ triệu tập cuộc đồng bộ khi có quyết định cần giải quyết

Giảm họp không có nghĩa **không được gặp nhau**. Một cuộc gọi ngắn là đúng nếu nó **giải quyết một trở ngại mà thông điệp bất đồng bộ không giải quyết đủ nhanh**.

### 7.1. Ngưỡng cần đồng bộ

Cân nhắc triệu tập ngay khi:

- Hai hoặc nhiều phương án giảm thiểu xung đột về tài nguyên, thứ tự hoặc quyền phê duyệt.
- Có nguy cơ mất dữ liệu, mất an toàn, lan rộng nhanh hoặc phải ra quyết định với nhiều SME đồng thời.
- Có thay đổi production đang thực thi cần phối hợp chặt giữa executor và verifier.
- Dữ kiện mâu thuẫn và mỗi nhóm đưa ra một quyết định khác nhau từ chúng.
- Một blocker không thể giải quyết qua một lời nhắn rõ ràng và ảnh hưởng ngay đến khôi phục.
- Bàn giao giữa hai IC/Operations Lead có quyết định nguy hiểm đang dang dở.
- Kênh chat bị lỗi hoặc trễ không đáp ứng yêu cầu điều phối.

Không triệu tập toàn bộ danh sách chỉ vì một SME chưa gửi cập nhật. Gọi đúng owner, backup hoặc người quyết định, theo chuỗi escalation đã quy định.

### 7.2. Mẫu lời mời đồng bộ có mục tiêu

```text
[DECISION SYNC] INC-20260416-0042 | 09:26 ICT
Vấn đề cần chốt: có chuyển traffic khỏi pool A trước rollback không?
Cần tham gia: IC, Ops Lead, Gateway SME, Payments SME và approver theo runbook.
Scribe: @scribe-oncall.
Dữ liệu để quyết định: <dashboard>, <proposal MIT-07>, <risk INV-03>.
Đầu ra bắt buộc:
  1. GO/NO-GO và người có quyền chấp thuận.
  2. Executor, phạm vi và guardrails.
  3. Điều kiện dừng/rollback và người xác minh.
  4. Điểm báo lại.
Người không liên quan tiếp tục task đã ACK; kết luận sẽ đăng kênh chính.
```

Nên định một **timebox phù hợp với độ khẩn và độ phức tạp**, nhưng không áp giới hạn cứng cho thảo luận an toàn còn chưa kết thúc. Thước đo kết thúc cuộc gọi là **đã có quyết định/hành động rõ, hoặc đã chỉ ra chính xác điều kiện còn thiếu**, không phải “đã họp đủ phút”.

### 7.3. Điều hành cuộc đồng bộ ngắn

1. IC nêu **một vấn đề phải chốt**, mục tiêu người dùng và rủi ro cần giữ.
2. Người liên quan đưa dữ kiện mới nhất, phân biệt sự thật với giả thuyết.
3. Ops trình bày lựa chọn, tác động, khả năng đảo ngược và nguồn lực.
4. Người có quyền chốt quyết định theo chính sách; IC điều phối ưu tiên.
5. Scribe ghi **quyết định – căn cứ – người duyệt – executor – guardrail – điểm kiểm tra**.
6. IC công bố kết luận tại kênh chính và **giải phóng người không còn cần có mặt**.

Nếu chưa chốt được, ghi rõ **blocker/owner/điều kiện cần** và chuyển lại bất đồng bộ khi an toàn. Tránh giữ tất cả mọi người chờ một truy vấn có thể mất lâu hoặc chờ quyền truy cập.

### 7.4. Không dùng “silent bridge” thay cho khả năng quan sát

Đôi khi tổ chức giữ bridge mở để ai có vấn đề có thể nói ngay. Điều đó có thể phù hợp với incident nghiêm trọng, nhiều thao tác đồng thời. Tuy nhiên:

- Người không cần theo dõi liên tục có thể rời bridge và tiếp tục task.
- Các quyết định từ bridge phải xuất hiện trong kênh và timeline.
- Nếu có nhánh phụ, mỗi nhánh cử đầu mối tổng hợp thay vì kéo toàn bộ nhóm.
- Không yêu cầu một chuyên gia bật mic hoặc ở trong call chỉ để chứng minh đang làm việc.
- Cần đường paging/call khẩn để gọi lại khi quyết định mới phát sinh.

Một bridge mở **không thay thế bản tổng hợp**, vì người đến muộn vẫn cần biết kết luận mà không phải nghe lại cuộc gọi.

## 8. Quản lý nhịp cập nhật mà không tạo bão thông báo

Nhịp cập nhật phải dựa vào **severity, diễn biến thực tế, độ bất định, giai đoạn và chính sách của tổ chức**, không có một khoảng cách chuẩn cho mọi sự cố.

Phân biệt ba mốc:

- **`report_by` của từng owner:** lúc phải báo tình trạng kể cả chưa hoàn thành.
- **`next_sitrep_at` của IC:** lúc công bố bản tổng hợp trạng thái tiếp theo.
- **`next_stakeholder_update_at` của Comms:** lúc thông báo cho nhóm nhận đã được cam kết.

Các mốc có thể khác nhau để IC có thời gian đối chiếu và Comms có thời gian kiểm chứng/duyệt thông tin. **Không suy ra ETA khôi phục từ bất kỳ mốc báo cáo nào.**

### 8.1. Quy tắc báo khẩn không chờ lịch

Dù đang tổng hợp bất đồng bộ, owner phải báo ngay khi:

- Ảnh hưởng mở rộng, severity tăng hoặc luồng quan trọng ngừng hoạt động.
- Có dấu hiệu mất/ghi trùng/lộ dữ liệu hay vi phạm an toàn.
- Phương án giảm thiểu gây lỗi mới hoặc chạm điều kiện dừng.
- Thay đổi production đang bị thực thi xung đột.
- Một giả thuyết quan trọng bị bác bỏ và khiến phương án hiện tại trở nên nguy hiểm.
- Có bằng chứng xác nhận khôi phục hoặc tái phát.
- Chủ việc/đường liên lạc mất khả dụng trong khi hành động đang chạy.

**Nhịp định kỳ không phải giới hạn tốc độ truyền sự kiện khẩn.** Đường báo ngay phải được công bố trước cho mọi người được giao task.

### 8.2. Ví dụ lịch tổng hợp không gián đoạn

| Mốc minh họa | Người thực hiện | Công việc | Ai cần dừng việc? |
| --- | --- | --- | --- |
| 09:21 | Investigation Lead | Gửi delta và bằng chứng cho action board | Chỉ đầu mối luồng. |
| 09:23 | Operations Lead | Gửi kết quả action, rủi ro, quyết định chờ | Chỉ đầu mối Ops. |
| 09:24 | Scribe | Gộp hai nguồn, đối chiếu trạng thái/ID, đưa bản nháp cho IC | Scribe; có thể hỏi đúng SME khi cần. |
| 09:25 | IC | Chốt SITREP, quyết định và owner | IC; người có quyết định cần tham gia nếu có. |
| 09:27 | Comms | Soạn, duyệt và gửi cập nhật CS theo cam kết | Comms và người duyệt. |
| Trước mọi mốc | Bất kỳ owner | Báo ngay rủi ro tác động lớn | Đúng người có thẩm quyền, không chờ nhịp. |

Các con số chỉ minh họa **thứ tự lấy dữ kiện**. Nhịp và thời hạn thực tế phải theo runbook, severity và tốc độ diễn biến; không có quy tắc “mọi incident phải báo sau 5 phút”.

### 8.3. Khi không có cập nhật đúng giờ

Nếu owner chưa gửi bản trạng thái, Scribe/IC không tự kết luận “không có thay đổi”. Cần ghi rõ:

```text
[STATUS GAP] INC-20260416-0042 | 09:25 ICT
INV-03: chưa nhận báo cáo đã hẹn 09:23 từ @db-oncall.
Trạng thái cuối được xác nhận: IN_PROGRESS lúc 09:18.
Đang làm: gọi owner qua kênh trực, backup theo runbook nếu cần.
Rủi ro: chưa thể xác minh transaction integrity; guardrail không replay giữ nguyên.
Next check: 09:29 ICT hoặc ngay khi có dữ kiện.
```

Đây là **khoảng trống thông tin**, không phải bằng chứng rằng đội DB không làm việc. Điều tra lý do qua kênh phù hợp: người đang thao tác khẩn, không có quyền, công cụ chat lỗi hoặc tín hiệu paging bị mất. Huy động dự phòng nếu cần và ghi sự thật, không dựng số liệu cho bản tổng hợp nhìn “đầy đủ”.

## 9. Tình huống xuyên suốt: sự cố checkout có bốn nhóm kỹ thuật

Tình huống sau chỉ dùng cho học tập: một nền tảng thương mại điện tử gặp tăng lỗi checkout tại APAC, có Payments API, Gateway, DB và hàng đợi callback. Mốc thời gian, metric, người và tên ID là **dữ liệu mô phỏng**; không phải một incident thực tế hoặc ngưỡng tiêu chuẩn.

Sự cố `INC-20260416-0042` được tuyên bố vào **09:12 ICT**, severity tạm `SEV-2`. IC nhận trách nhiệm, kênh chính được kích hoạt, các luồng có owner ACK. Có bốn nhóm muốn giúp: Gateway, Payments, DB và SRE Observability.

### 9.1. Cách điều phối dễ gây nghẽn

IC mở bridge với 12 người, yêu cầu họ ở lại toàn thời gian. Mỗi lượt đồng bộ, người của bốn nhóm nói lại dashboard đã xem, một số người nhắc giả thuyết deploy, một người đang chờ quyền truy vấn nên chưa có gì mới. Trong lúc đó:

- Ops chờ chốt chuyển traffic vì thiếu capacity check và approval.
- DB tiếp tục cần đối soát giao dịch nhưng bị ngắt để nghe báo cáo Gateway.
- Comms không có bản tình trạng đã duyệt, phải hỏi riêng từng người.
- Quyết định “tạm chưa replay” chỉ nói trên call, không xuất hiện trong timeline.

Cuộc họp dài hơn không nhất thiết tăng khả năng khôi phục. Cần **chuyển nhiệm vụ có thể làm độc lập sang báo cáo bất đồng bộ**, giữ các điểm giao nhau cho quyết định.

### 9.2. Chia trách nhiệm và mốc báo

| Người/nhóm | Nhiệm vụ và đầu ra | Báo lại | Báo khẩn khi |
| --- | --- | --- | --- |
| **Gateway SME** | So sánh error rate, routing và capacity theo pool/region | 09:21 ICT | Thấy lỗi lan sang pool/region khác. |
| **Payments SME** | Đối chiếu timeout theo version/route, đề xuất phép xác minh | 09:22 ICT | Có dấu hiệu tác động dữ liệu hoặc thao tác mới nguy hiểm. |
| **DB on-call** | Kiểm tra timeout đã commit và điều kiện idempotency | 09:23 ICT | Có bằng chứng ghi trùng/mất dữ liệu. |
| **Ops Lead** | Tổng hợp phương án giảm thiểu, approval, guardrail, kết quả đo | 09:24 ICT | Mitigation xấu đi hoặc chạm điều kiện dừng. |
| **Investigation Lead** | Gộp Gateway/Payments/DB thành phát hiện có mức chắc chắn | 09:24 ICT | Bằng chứng làm đổi phương án. |
| **Scribe** | Thu delta, timeline và decision log, chuẩn bị bản tổng hợp | 09:25 ICT | Phát hiện quyết định chưa có owner hoặc trạng thái mâu thuẫn. |
| **IC** | Chốt mục tiêu, hướng giảm thiểu và SITREP | 09:26 ICT | Rủi ro cao hoặc xung đột phải chốt ngay. |
| **Comms** | Soạn bản tin CS theo SITREP, duyệt và phát đúng hẹn | 09:30 ICT | Tác động người dùng đổi lớn hoặc cần hướng dẫn an toàn. |

Đây là lịch **minh họa**. Trong tình huống thật, owner có thể đổi và `report_by` có thể sớm/muộn theo quy định; không đặt mốc “chạy đua” nếu các phép đo cần cửa sổ dài để kết luận.

### 9.3. Dòng sự kiện không cần họp toàn bộ

| Thời điểm ICT | Điều diễn ra | Cách tổng hợp |
| --- | --- | --- |
| **09:12** | Incident được tuyên bố và mở kênh. | Ghim ID, IC, severity, tác động và nguồn trạng thái. |
| **09:16** | IC giao việc cho ba luồng, yêu cầu ACK. | Action board có owner, đầu ra và mốc báo. |
| **09:21** | Gateway thấy 5xx tập trung ở pool A, pool B còn capacity giới hạn. | `[FINDING]` ngắn, có cửa sổ dữ liệu và link, Investigation tổng hợp. |
| **09:22** | Payments thấy timeout tăng theo route A, chưa đủ bằng chứng quy nguyên nhân. | `[PROGRESS]` ghi CONFIRMED và HYPOTHESIS riêng. |
| **09:23** | DB thấy một số request timeout nhưng backend đã commit. | Báo **ngay** rủi ro replay; IC giữ guardrail không replay. |
| **09:24** | Ops đề xuất chuyển traffic từng phần khỏi pool A, cần approval. | `[DECISION NEEDED]` với phạm vi, đường lui, nguồn đo. |
| **09:26** | IC cần so sánh chuyển traffic với rollback. | **Chỉ họp ngắn** với IC, Ops, Gateway, Payments và approver; Scribe ghi quyết định. |
| **09:28** | Phương án chuyển traffic được thực thi trong phạm vi được duyệt. | Ops/Executor báo `[CHANGE ACTIVE]` và link job. |
| **09:33** | 5xx giảm từ khoảng 16% còn 5%, synthetic còn lỗi một vùng. | Ops gửi `[RESULT]`; IC/Scribe cập nhật digest “đang cải thiện, chưa hồi phục”. |
| **09:40** | Comms gửi bản tin theo dữ kiện đã duyệt; DB tiếp tục kiểm tra backlog. | Tin nội bộ không khẳng định đã khôi phục. |
| **09:52** | Synthetic/transaction checks đạt tiêu chí của runbook giả định. | IC xem xét xác nhận khôi phục, Comms công bố theo quyền; chuyển việc hậu kiểm sang ticket. |

Từng chuyên gia vẫn có thời gian làm việc; IC chỉ cần một phiên đồng bộ ngắn cho quyết định có phụ thuộc thực sự. Nếu phát hiện an ninh hoặc lỗi lan rộng trong bất kỳ mốc nào, kênh khẩn phải được kích hoạt ngay.

### 9.4. Trích đoạn trao đổi bất đồng bộ

```text
09:21 [PROGRESS][INV-GW-01] @gateway-sme
CONFIRMED: 5xx chủ yếu ở pool A, APAC, 09:17–09:20 ICT.
Pool B capacity đã kiểm tra một phần; cần Ops quyết định phạm vi an toàn.
Bằng chứng: <dashboard> | Báo tiếp 09:27.

09:22 [PROGRESS][INV-PAY-02] @payments-sme
CONFIRMED: timeout tăng trên route A.
HYPOTHESIS: thay đổi routing có thể liên quan; chưa xác minh nhân quả.
Đang đối chiếu theo version/trace | Báo tiếp 09:30.

09:23 [EARLY RISK][INV-DB-03] @db-oncall
Một số request timeout đã commit backend.
Chưa biết có ghi trùng trên toàn bộ dữ liệu hay không.
YÊU CẦU: không replay batch cho đến khi xác minh idempotency.
Đang tiếp tục đối soát; báo tiếp 09:33.

09:24 [DECISION NEEDED][MIT-04] @ops-lead
Đề xuất chuyển traffic từng phần để giảm 5xx, có đường lui.
Cần approval và thống nhất thứ tự với rollback.
Xin IC chốt với các SME liên quan; không cần toàn bộ team vào call.

09:27 [DECISION] @ic-oncall
Theo approval D-04: tiến hành traffic shift trong phạm vi được duyệt.
Executor @ops-a, verifier @ops-b. Stop nếu pool B quá tải.
Replay vẫn BLOCKED. Scribe ghi vào timeline.

09:33 [RESULT][MIT-04] @ops-lead
5xx giảm nhưng synthetic còn lỗi ở một vùng.
Không đề xuất đóng incident; tiếp tục xác minh end-to-end/backlog.
```

Một thành viên đến muộn có thể đọc chuỗi này và digest mới nhất, **không cần yêu cầu 12 người giải thích lại lịch sử**.

### 9.5. Một bản tổng hợp sau thay đổi

```text
[COMMAND DIGEST] INC-20260416-0042 | as of 09:35 ICT
Impact: Checkout APAC đang cải thiện, chưa xác minh phục hồi hoàn toàn.
Đã xác minh: 5xx giảm sau traffic shift, synthetic một vùng vẫn thất bại.
Điều chưa rõ: backlog/callback và phạm vi transaction timeout đã commit.
Investigation: DB đối soát thêm, Payments phân tích retry; báo 09:43.
Mitigation: Ops theo dõi pool B và synthetic; không replay khi chưa an toàn.
Communications: CS nhận tình trạng "đang cải thiện"; mốc tiếp 09:40.
Decision/guardrail: D-04 có hiệu lực; không chạy rollback xung đột.
Blocker: cần queue-oncall xác nhận dữ liệu callback.
Next SITREP: 09:45 ICT | Timeline: <link>
```

Trong thực tế, dùng **trạng thái và mốc được ghi trong incident record**, không dùng bản mô phỏng làm nguồn sự thật.

## 10. Trường hợp đặc biệt làm tổng hợp khó hơn

### 10.1. Có hai nguồn dữ liệu mâu thuẫn

Ví dụ Gateway metrics giảm lỗi nhưng synthetic checkout còn thất bại. Người tổng hợp không được lấy trung bình hoặc tự chọn nguồn “đẹp hơn”. Bản tin nên nói:

```text
[CONFLICTING EVIDENCE] INC-20260416-0042 | 09:36 ICT
Gateway 5xx giảm theo 09:31–09:35; synthetic Singapore vẫn lỗi 4/5 lần.
Chưa kết luận khôi phục. Có thể hai nguồn đo các lớp khác nhau.
Owner @ops-verifier: kiểm tra route, client journey và telemetry lag.
Báo lại 09:41; báo ngay nếu phát hiện ảnh hưởng mở rộng.
```

Đó là **nhiệm vụ xác minh**, không mặc định là lý do kéo tất cả SME vào cuộc họp. Chỉ đồng bộ trực tiếp khi dữ kiện mâu thuẫn dẫn đến **quyết định sản xuất rủi ro** hoặc cần phối hợp khẩn.

### 10.2. Một báo cáo bị lặp lại trên nhiều kênh

Nhóm có thể đăng cùng tiến độ trong chat, ticket, bridge và email. Scribe nên dùng **task ID + timestamp + version/link nguồn** để nhận biết nội dung trùng. Trong bản tổng hợp, đưa kết quả một lần và liên kết nguồn. Không coi số lượng tin nhắn là số bước tiến.

Nếu có chỉnh sửa kết luận, phát **bản cập nhật mới có thời điểm** và nêu điều được sửa; tránh âm thầm sửa bản cũ khiến timeline không thể tái dựng hiểu biết tại từng thời điểm.

### 10.3. Một SME không báo đúng mốc

Đầu mối luồng/IC nhắc đúng người qua kênh đã định; nếu task quan trọng và quá hạn theo runbook, gọi backup/escalation. Trong digest ghi rõ “chưa nhận báo cáo” thay vì suy đoán “không có tiến triển”. Nếu SME đang thực thi một thay đổi nguy hiểm, ưu tiên kiểm tra trạng thái job và quyền thao tác trước khi phân người mới.

Cải tiến sau sự cố nên xem nguyên nhân: thời hạn báo bất khả thi, owner không ACK, quyền truy cập lỗi hay quá nhiều nhiệm vụ song song? Không đánh giá đạo đức cá nhân từ một lần báo chậm.

### 10.4. Có tới hàng chục nhóm tham gia

Khi sự cố đa dịch vụ, việc gửi cập nhật trực tiếp từ mọi kỹ sư lên IC tạo quá tải. Thiết lập **đầu mối theo workstream hoặc hệ thống**, với hợp đồng báo cáo giống nhau:

- Một owner nhận trách nhiệm tổng hợp.
- Một danh sách task/phụ thuộc có thể tra cứu.
- Các dữ kiện đã xác minh và giả thuyết được tách riêng.
- Một điểm báo lại và trigger báo ngay.
- Những vấn đề liên luồng được đưa lên IC thay vì giải quyết bằng mệnh lệnh xung đột.

IC có thể tạo **nhóm đồng bộ nhỏ** để xử lý một phụ thuộc, không nhất thiết kéo tất cả nhóm vào một bridge chung. Nếu cần command bridge liên tục, vẫn giữ bản digest bất đồng bộ để người khác theo dõi.

### 10.5. Nhiều incident cùng thời điểm

Mỗi incident phải có ID, kênh, SITREP và action board riêng. Một SME có thể hỗ trợ cả hai nhưng phải khai báo giới hạn và ưu tiên, không ngầm nhận hai task toàn thời gian. Nếu phát hiện chung một phụ thuộc, ghi liên kết giữa incident records và đặt liaison; không gộp các bản tiến độ vào một dòng khiến severity hoặc nguồn dữ liệu bị nhầm.

### 10.6. Công cụ chat hoặc incident-management bị lỗi

Dùng đường dự phòng được duyệt (bridge thoại, pager, kênh chat khác hoặc nhật ký tạm có quyền phù hợp). IC công bố **kênh tạm, ai ghi tiến độ và khi nào cập nhật tiếp**:

```text
[FALLBACK COORDINATION] INC-20260416-0042 | 09:38 ICT
Kênh chính tạm không khả dụng; điều phối qua <bridge dự phòng>.
IC: @ic-oncall | Scribe: @scribe-backup (đã ACK).
Các owner báo tiến độ theo đầu mối qua bridge; những quyết định quan trọng
được ghi vào nhật ký tạm có kiểm soát.
Không đổi incident ID. Khi công cụ trở lại, sẽ nhập mốc sự kiện thực tế
và công bố nơi tiếp tục điều phối.
Next status: 09:45 ICT hoặc ngay khi có thay đổi nguy hiểm.
```

Khi phục hồi công cụ, Scribe nhập lại **thời gian xảy ra sự kiện**, phân biệt thời điểm nhập bổ sung nếu cần, liên kết chứng cứ và thông báo nguồn trạng thái chuẩn trở lại. Không dùng khoảng trống chat làm căn cứ kết luận không có tiến triển.

### 10.7. Thay đổi ca trực

Người nhận mới có thể đọc SITREP/action board trước, sau đó một cuộc bàn giao **ngắn với đúng người** cho các quyết định, rủi ro hoặc hành động đang chạy. Bản bàn giao cần:

- Incident ID, severity/state, tác động và xu hướng có chứng cứ.
- Mục tiêu hiện tại, task mở, owner, blocker và điểm báo.
- Quyết định còn hiệu lực, hành động production đang chạy và guardrail.
- Những cam kết cập nhật nội bộ/đối ngoại còn mở.
- Người mới đã **ACK**, có quyền xem công cụ, biết kênh và điều kiện báo khẩn.

Không coi việc chuyển ca xong chỉ bằng một @mention. Nếu có thao tác nguy hiểm đang thực thi, cần xác nhận trạng thái thực ở công cụ trước khi chuyển quyền.

### 10.8. Có nghi vấn an ninh hoặc dữ liệu nhạy cảm

Sự minh bạch điều phối **không đồng nghĩa công bố tất cả bằng chứng trong kênh đông người**. Trong digest, ghi mức tác động và rủi ro cần quyết định ở độ chi tiết được phép, dẫn tới kho chứng cứ riêng có quyền phù hợp. Security/Privacy Lead điều phối theo playbook; Comms không suy ra nguyên nhân hay nghĩa vụ pháp lý khi chưa được xác minh và duyệt.

## 11. Dùng công cụ và tự động hóa để giảm công việc tổng hợp thủ công

Một bot hoặc incident-management tool có thể:

- Nhắc đúng owner gửi `[PROGRESS]` theo `report_by`.
- Thu trạng thái task có ACK, thời gian và link bằng chứng.
- Gợi ý bản “what changed” giữa hai mốc SITREP.
- Hiển thị blocker, quyết định chờ và owner chưa phản hồi.
- Liên kết bản tin tới incident ID, timeline, action board và change job.
- Nhắc Comms về mốc cập nhật đã cam kết cho từng nhóm nhận tin.

Nhưng **tự động hóa không có quyền tự biến một giả thuyết thành sự thật, tự chốt khôi phục hoặc tự cấp quyền production**. Số liệu tổng hợp phải được so với nguồn có thẩm quyền; các quyết định có rủi ro cần người/role được quy định xác nhận.

### 11.1. Ví dụ dữ liệu tổng hợp vận hành

Mẫu dưới đây là **YAML vận hành minh họa**, không phải metadata của bài học và không bắt buộc mọi công cụ dùng đúng schema:

```yaml
incident_id: INC-20260416-0042
digest_version: 4
as_of: "2026-04-16T09:35:00+07:00"
severity: SEV-2
state: MITIGATING
commander: ic-oncall
impact:
  summary: "Một phần checkout APAC còn thất bại"
  trend: improving
  confidence: confirmed_for_gateway_only
  evidence_window: "2026-04-16T09:31:00+07:00/2026-04-16T09:34:00+07:00"
  evidence_url: "<metrics-link>"
workstreams:
  - id: investigation
    owner: investigation-lead
    acknowledged: true
    state: IN_PROGRESS
    delta: "Một số client timeout đã commit ở backend"
    confidence: confirmed_in_sample
    risk: "Replay khi chưa chứng minh idempotency"
    report_by: "2026-04-16T09:43:00+07:00"
  - id: mitigation
    owner: ops-lead
    acknowledged: true
    state: VERIFYING
    delta: "Traffic shift giảm 5xx; synthetic còn lỗi một vùng"
    evidence_url: "<change-and-dashboard>"
    report_by: "2026-04-16T09:40:00+07:00"
  - id: communications
    owner: comms-oncall
    acknowledged: true
    state: IN_PROGRESS
    delta: "Đang chuẩn bị thông báo CS dựa trên SITREP hiện hành"
    next_update_at: "2026-04-16T09:40:00+07:00"
blockers:
  - owner: queue-oncall
    description: "Callback logs cần quyền đọc"
decisions:
  - id: D-04
    outcome: "Không replay cho đến khi xác minh an toàn"
    timeline_url: "<decision-log>"
next_sitrep_at: "2026-04-16T09:45:00+07:00"
action_board_url: "<task-board>"
source_of_truth: "<incident-record>"
```

Việc tự động gộp task phải kiểm soát **phiên bản và độ mới**: không lấy trạng thái `DONE` từ một job không liên quan, không gắn nhầm incident ID và không ghi đè báo cáo mới bằng dữ liệu stale. Khi task được sửa ở hai nơi, cần xác định nơi nào là trạng thái chuẩn và có thể áp dụng kiểm tra phiên bản khi công cụ hỗ trợ.

### 11.2. “AI-generated digest” cần được kiểm chứng như bản nháp

Nếu tổ chức dùng hệ thống hỗ trợ tự tóm tắt chat, người chịu trách nhiệm cần kiểm tra tối thiểu:

- **Không suy đoán:** chỉ nêu sự thật đã có nguồn; các giả thuyết giữ nhãn rõ.
- **Đúng incident:** không trộn thông điệp từ các sự cố hoặc môi trường khác.
- **Đúng thời điểm:** mỗi số liệu/tác động có `as_of` hoặc cửa sổ đo.
- **Đúng owner:** ai đã ACK và ai chỉ mới được gọi.
- **Đúng quyền:** không sao chép token, thông tin cá nhân, log nhạy cảm sang bản tin rộng.
- **Đúng quyết định:** bản tóm tắt không tự phê duyệt rollback hoặc tuyên bố phục hồi.
- **Có chỗ kiểm chứng:** link tới nguồn và người xác nhận bản chính thức.

Tự động tóm tắt chỉ có ích nếu giảm tải mà **không thêm sai lệch quyết định**. Dưới áp lực khẩn cấp, nên dùng biểu mẫu ngắn và nguồn rõ hơn là một đoạn văn bóng bẩy nhưng không thể truy vết.

## 12. Đo chất lượng tổng hợp và cải tiến cách làm

Không nên dùng **số tin nhắn, số lần họp hoặc thời lượng họp** làm thước đo thành công duy nhất. Mục tiêu là nhóm xử lý nhanh và an toàn, người điều phối có đủ dữ kiện và người dùng nhận thông tin đáng tin.

| Chỉ số / câu hỏi | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| **Thời gian owner dành cho cuộc họp không cần thiết** | Cho thấy khả năng bảo vệ thời gian điều tra/giảm thiểu | Không cắt cuộc đồng bộ quan trọng chỉ để tối ưu chỉ số. |
| **Tỷ lệ task có ACK, owner, report_by và kết quả** | Khả năng truy vết trách nhiệm và tiến độ | Điền đủ trường chưa bảo đảm hiệu quả kỹ thuật. |
| **Độ trễ từ phát hiện rủi ro đến IC biết** | Kiểm tra đường báo khẩn hoạt động không | Cần phân biệt thời gian phát hiện và thời gian sự kiện thật. |
| **Tỷ lệ digest có delta, impact, blocker, quyết định, mốc kế** | Chất lượng tổng hợp phục vụ hành động | Một bản dài vẫn có thể thiếu điểm quyết định. |
| **Số lần phải hỏi lại trạng thái đã có trong board** | Tính dễ tìm, rõ ràng và khả dụng cho người đến muộn | Có thể do quyền truy cập hoặc onboarding kém. |
| **Số quyết định từ bridge được ghi vào timeline** | Khả năng tái dựng và bàn giao | Cần xét chất lượng căn cứ, không chỉ số lượng dòng. |
| **Độ trễ Comms sau SITREP chính thức** | Sự phối hợp giữa kỹ thuật/chỉ huy/truyền thông | Bản tin cần đúng quy trình duyệt, không chỉ nhanh. |
| **Tỷ lệ bản tổng hợp phải sửa do dùng dữ liệu cũ hoặc suy đoán** | Giúp cải tiến nguồn dữ liệu, kiểm tra và tóm tắt | Phân tích lỗi hệ thống, không quy trách nhiệm cá nhân máy móc. |

Sau sự cố, một **postmortem không đổ lỗi** có thể đặt câu hỏi:

- Tại sao những bản cập nhật cần thiết không đến kịp IC?
- Có owner nào được giao nhưng chưa ACK, hoặc thiếu cơ chế dự phòng?
- Vì sao một quyết định chỉ nằm trên call mà không có trong timeline?
- Công cụ nào làm dữ liệu phân mảnh hoặc khiến mọi người phải hỏi lại?
- Ta có kéo quá nhiều người vào bridge do thiếu bản tóm tắt hoặc do nhu cầu phối hợp thật?
- Cần thay đổi runbook, mẫu báo cáo, quyền truy cập, nhắc việc hoặc cách diễn tập nào?

Những cải tiến hướng vào **điều kiện tổ chức, quy trình và công cụ**, thay vì chỉ yêu cầu mọi người “cố gắng báo cáo nhiều hơn”.

### 12.1. Các phản mẫu thường gặp

| Phản mẫu | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| “Mọi người lên bridge cho đến khi hết sự cố.” | Người không cần tham gia bị gián đoạn liên tục | Chỉ giữ vai trò cần đồng bộ, cho người khác báo bất đồng bộ. |
| “Mỗi người kể mọi việc đã làm từ đầu.” | Lặp và tăng tải nhận thức | Dùng delta, kết quả, blocker, quyết định và mốc tiếp. |
| “Không cần Scribe vì đã có cuộc gọi.” | Mất quyết định khi đổi ca hoặc người đến muộn | Ghi decision log và SITREP vào nguồn bền vững. |
| “Chỉ cần gửi trạng thái xanh/vàng/đỏ.” | IC không biết vì sao, cần ai hoặc khi nào kiểm tra | Gắn bằng chứng, rủi ro, next action/owner và báo ngay khi đổi. |
| “Không có tin mới nên im lặng.” | Mất cam kết và tạo nhiều câu hỏi | Báo ngắn đúng `report_by` với công việc đang làm và blocker. |
| “Bot bảo đã khôi phục vì lỗi giảm.” | Bỏ qua synthetic, backlog, dữ liệu và trạng thái chưa xác nhận | Người có thẩm quyền kiểm chứng theo runbook. |
| “Cuộc họp xong là đã có quyết định.” | Không rõ ai thực thi và điều kiện an toàn | Ghi decision, approval, executor, guardrail và review point. |
| “Tất cả thông tin đều lên kênh lớn.” | Nhiễu và có nguy cơ lộ dữ liệu | Chỉ đẩy kết luận cần điều phối, dữ liệu nhạy cảm theo quyền. |
| “Nghĩ người được tag đã nhận việc.” | Khoảng trống owner | ACK cụ thể, backup và escalation theo runbook. |
| “Dùng một digest cho khách hàng và kỹ sư.” | Quá nhiều kỹ thuật hoặc thiếu thông tin khách hàng cần | Comms dẫn xuất bản tin phù hợp đối tượng từ dữ kiện đã duyệt. |

## 13. Checklist điều phối tiến độ không họp kéo dài

**Trước vòng tổng hợp:**

- [ ] Incident có ID, IC đã nhận vai, kênh chính, SITREP và timeline có thể tra cứu.
- [ ] Các workstream có owner đã ACK, mỗi task có mục tiêu/đầu ra và `report_by`.
- [ ] Đã xác định dữ kiện nào cần báo ngay và vai trò nào có quyền chốt.
- [ ] Có Scribe/người tổng hợp và người thay thế khi cần.
- [ ] Biết nguồn trạng thái chuẩn để tránh nhiều bảng và tin mâu thuẫn.

**Khi thu tiến độ:**

- [ ] Owner chỉ báo **điều thay đổi, ảnh hưởng, bước tiếp, blocker** và bằng chứng.
- [ ] Số liệu có nguồn, cửa sổ đo, đơn vị và phạm vi.
- [ ] Giả thuyết, ước lượng và sự thật đã xác minh được phân biệt.
- [ ] Báo cáo thiếu được đánh dấu rõ, không suy ra “không có thay đổi”.
- [ ] Các thao tác production và quyết định quan trọng có owner, approval và timeline.
- [ ] Scribe tổng hợp theo mục tiêu/luồng, không chép nguyên toàn bộ chat.

**Khi quyết định cần đồng bộ:**

- [ ] Có vấn đề cần chốt và đúng người có quyền/bằng chứng cần thiết.
- [ ] Không triệu tập người không có vai trò trong quyết định.
- [ ] Cuộc đồng bộ kết thúc bằng quyết định hoặc blocker cụ thể, có owner và review point.
- [ ] Scribe đăng kết luận vào kênh chính để người vắng mặt vẫn biết.
- [ ] Người không cần tham dự tiếp tục nhiệm vụ đã ACK.

**Sau bản tổng hợp:**

- [ ] IC xác nhận SITREP, trạng thái, mục tiêu và việc ưu tiên.
- [ ] Comms nhận phần đã duyệt để giữ thông tin nhất quán theo lịch.
- [ ] Bản tổng hợp có `as_of`, link nguồn và `next_update_at`.
- [ ] Người đến muộn hoặc nhận ca có thể tự hiểu bức tranh chung từ bản ghi.
- [ ] Khi theo dõi/hậu kiểm, các task còn mở được bàn giao có ACK; không giữ bridge khẩn vô thời hạn.
- [ ] Dữ kiện và quyết định được lưu để postmortem không đổ lỗi, cải tiến runbook/diễn tập.

## 14. Bài tập thực hành và tự đánh giá

### Bài tập A — Biến báo cáo lan man thành cập nhật hành động được

Kỹ sư A nói trong cuộc họp:

> “Tôi mở dashboard rồi xem logs, chạy vài query nhưng chưa có gì chắc chắn. Tôi thấy timeout hơi lạ, có thể do service phụ thuộc. Tôi sẽ xem thêm rồi báo.”

**Yêu cầu:** Viết lại bản `[PROGRESS]` có task ID, `as_of`, điều đã xác minh, điều chưa biết, câu hỏi đang kiểm tra, blocker (nếu có), mốc báo tiếp và trigger báo ngay. Không tự tạo một kết luận root cause.

*Gợi ý đáp án:* Nêu rõ error/timeout được quan sát ở service/region nào và cửa sổ nào; đánh dấu giả thuyết phụ thuộc chưa xác minh; giao một phép so sánh trace với dependency latency; đặt điểm báo phù hợp; báo ngay nếu dependency gây lan rộng. Nếu chưa có metric cụ thể, ghi “chưa định lượng”, không bịa số.

### Bài tập B — Có cần gọi cả nhóm vào họp không?

IC nhận ba tin:

1. DB đang đối soát 100 request timeout mẫu và sẽ báo trong kỳ tiếp.
2. Gateway chuẩn bị chuyển traffic, trong khi Release team muốn rollback cùng service.
3. Comms đang soạn thông báo CS dựa trên SITREP hiện hành.

**Yêu cầu:** Chỉ ra việc nào nên tiếp tục bất đồng bộ, việc nào cần đồng bộ ngắn và ai nên tham gia.

*Gợi ý đáp án:* DB tiếp tục đối soát và báo theo mốc, nhưng phát hiện rủi ro dữ liệu phải báo ngay. Comms làm việc bất đồng bộ với người duyệt. Gateway/Release cần IC/Ops, chủ service và người có thẩm quyền quyết định thứ tự thay đổi, guardrail và cách đo; không phải kéo DB, Comms và mọi kỹ sư vào nếu họ không cần cho quyết định đó.

### Bài tập C — Scribe phát hiện báo cáo mâu thuẫn

Gateway nói 5xx còn 3%, nhưng synthetic login tại một vùng vẫn thất bại. Một người đề nghị viết digest “dịch vụ đã khôi phục”.

**Yêu cầu:** Viết phần “impact/trend/unknown/next” chính xác và xác định việc cần giao.

*Gợi ý đáp án:* “Gateway 5xx đã giảm trong cửa sổ đo X; synthetic tại vùng Y còn thất bại; chưa xác nhận khôi phục end-to-end.” Giao Ops/Verifier kiểm tra routing, synthetic, độ trễ telemetry và người dùng thực. Không công bố recovered từ một metric. Nếu các nguồn cần quyết định thay đổi production ngay, IC có thể gọi đồng bộ nhóm liên quan.

### Bài tập D — Đến giờ tổng hợp nhưng một owner chưa báo

Task `INV-03` hẹn báo **09:23 ICT**, tới **09:25** không thấy thông điệp. Lần ACK cuối ở 09:18. IC đang chốt SITREP.

**Yêu cầu:** Viết một dòng digest trung thực và hành động gỡ khoảng trống.

*Gợi ý đáp án:* Ghi “INV-03 chưa có báo cáo đúng hẹn; trạng thái xác nhận cuối IN_PROGRESS 09:18, chưa đủ cơ sở đánh giá transaction integrity; guardrail không replay giữ nguyên”. Nhắc owner theo kênh trực, gọi backup/escalation nếu cần theo runbook và đặt mốc kiểm tra mới. Không quy lỗi cá nhân hay suy ra task đã xong.

### Bài tập E — Diễn tập hai phiên: họp toàn đội và cập nhật bất đồng bộ

Chia nhóm thành IC, Gateway, Payments, DB, Ops, Comms và Scribe. Người hướng dẫn đưa cùng một kịch bản checkout lỗi với ba phát hiện xuất hiện theo thứ tự:

1. Error rate tăng, chưa rõ nguyên nhân.
2. Timeout tập trung ở route A; DB thấy một số request timeout đã commit.
3. Traffic shift giảm 5xx, nhưng synthetic còn lỗi tại một vùng.

**Phiên 1:** Cả nhóm thử giải quyết chỉ bằng cuộc họp chung. Người quan sát ghi những lần phải chờ nhau, dữ liệu bị lặp, quyết định chưa có owner và thời gian gián đoạn.

**Phiên 2:** Dùng task board và `[PROGRESS]` theo mẫu; đầu mối luồng gửi delta; Scribe ghép digest; chỉ họp nhóm cần quyết định chuyển traffic. Ghi cùng các quan sát.

So sánh hai phiên theo **chất lượng quyết định, mức hiểu biết thống nhất, thời gian chuyên gia được tập trung, kết quả đo và khả năng người đến muộn tự nắm tình hình**. Không tự coi “ít phút họp hơn” là tốt nếu có quyết định an toàn bị bỏ qua.

### Bài tập F — Viết lời mời đồng bộ một vấn đề

Ops và Release bất đồng về thứ tự rollback với traffic shift. Một thay đổi đã được gửi lên pipeline, chưa rõ chạy xong hay chưa.

**Yêu cầu:** Viết lời mời cuộc đồng bộ chỉ với đúng người; nêu bằng chứng phải có trước khi chốt, điều kiện an toàn, người có thẩm quyền và đầu ra bắt buộc.

*Gợi ý đáp án:* Gọi IC, Ops Lead, Release owner, người có quyền duyệt và Scribe; yêu cầu trạng thái job/revision từ nguồn có thẩm quyền, blast radius và các phương án. Không chạy thêm thay đổi xung đột khi job cũ chưa rõ; cần GO/NO-GO, executor, guardrail, điều kiện dừng, verifier và mốc báo. Sau cuộc gọi, công bố kết luận vào kênh chính.

### Câu hỏi ôn tập

1. Vì sao một cuộc họp đầy đủ người không bảo đảm thông tin đã được ghi nhận và có quyết định?
2. Mẫu `DELTA – IMPACT – NEXT – HELP` giúp giải quyết bốn vấn đề gì?
3. Khi nào nhóm có thể cập nhật bất đồng bộ, và khi nào phải đồng bộ trực tiếp ngay?
4. Đầu mối của mỗi workstream nên gửi gì cho IC thay vì chuyển toàn bộ log?
5. Scribe có quyền tự sửa giả thuyết thành kết luận hoặc tự phê duyệt rollback không?
6. Vì sao `report_by` không đồng nghĩa task đã hoàn thành hay ETA khôi phục?
7. Một bản digest nên làm gì khi chưa có báo cáo từ một owner?
8. Bản tóm tắt của IC và bản tin khách hàng có cùng lượng chi tiết không? Vì sao?
9. Trong một sự cố có bridge mở liên tục, làm sao để những người không tham gia vẫn biết quyết định?
10. Những bằng chứng nào cho thấy giảm họp thực sự cải thiện ứng phó chứ không chỉ làm giảm số cuộc gọi?

**Kết quả mong đợi:** Người học có thể giữ **một bức tranh tiến độ chính xác, cập nhật và có thể hành động** mà không đòi mọi kỹ sư cùng ngồi họp liên tục. Các đầu mối báo thay đổi có ích, Scribe tổng hợp theo mục tiêu, IC chỉ triệu tập đúng người khi cần quyết định và Communications truyền thông dựa trên dữ kiện đã xác minh. Nhờ vậy, nhóm bảo vệ được thời gian khắc phục, duy trì an toàn trong thay đổi production và lưu vết đầy đủ để xác nhận khôi phục, bàn giao và cải tiến sau sự cố.
