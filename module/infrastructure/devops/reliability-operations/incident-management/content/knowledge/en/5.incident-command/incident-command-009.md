# Chuyển giao người chỉ huy khi sự cố kéo dài

Một sự cố dịch vụ có thể kéo dài qua nhiều ca trực, múi giờ hoặc nhóm phụ trách. Trong những giờ đầu, Incident Commander (IC) thường nắm rõ quyết định và đầu mối. Nhưng sau nhiều checkpoint, lượng thông tin tăng, người chỉ huy cần nghỉ, có thêm dịch vụ bị ảnh hưởng hoặc sự cố được nâng cấp thành major incident. Khi đó, **chuyển giao người chỉ huy** (*Incident Command handoff / transfer of command*) là thao tác vận hành quan trọng, không đơn giản là mời người mới vào cuộc gọi.

Mục tiêu của handoff là **đổi người chịu trách nhiệm điều phối mà không mất bức tranh tác động, lý do các quyết định, quyền đang áp dụng, thay đổi chưa hoàn tất và lời hứa với bên liên quan**. Handoff tốt giữ nguyên nguyên tắc **một IC đương nhiệm tại một thời điểm**, cho phép IC mới đưa ra quyết định dựa trên dữ kiện hiện tại, đồng thời giúp IC cũ nghỉ hoặc tiếp tục hỗ trợ trong vai khác được xác định.

Bài học thuộc chương **Tổ chức chỉ huy** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung tập trung vào **chuẩn bị, thực hiện, xác nhận và kiểm chứng bàn giao quyền điều phối** khi sự cố kéo dài. Những ngưỡng, vai trò và giờ trong ví dụ chỉ mang tính tham khảo; thẩm quyền thực tế phải theo chính sách và ủy quyền của tổ chức.

> **Nguyên tắc cốt lõi:** Bàn giao chỉ hoàn tất khi **IC mới xác nhận đã nhận trách nhiệm, kênh chung được cập nhật và mọi người biết thời điểm chuyển quyền có hiệu lực**. Có mặt trong bridge không có nghĩa đã trở thành IC.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bàn giao **IC** với bàn giao Technical Lead, Operator, Communications Lead, Scribe hoặc toàn bộ ca trực.
2. Nhận biết dấu hiệu cần thay IC chủ động và phương án dự phòng khi IC mất liên lạc.
3. Chuẩn bị **handoff packet** chứa tác động, quyết định, ưu tiên, giả thuyết, bằng chứng, rủi ro, owner, blocker, change và mốc thời gian.
4. Thực hiện vòng **chuẩn bị → briefing → readback → công bố → kiểm chứng sau chuyển**, duy trì một IC rõ ràng.
5. Bàn giao an toàn khi rollback, failover, migration, thay đổi quyền hoặc thao tác không dễ hoàn tác vẫn đang chạy.
6. Chuyển tiếp các cam kết truyền thông, giờ theo múi giờ, nghĩa vụ với khách hàng và điều kiện xác nhận recovered/resolved.
7. Tái dựng handoff từ timeline và cải tiến runbook bằng diễn tập, hậu kiểm không đổ lỗi.

## 1. Chuyển giao IC là chuyển điều gì?

IC chịu trách nhiệm **điều phối toàn cục**: mục tiêu, mức ưu tiên, phạm vi incident, phân vai, nhịp checkpoint, escalations, trạng thái ứng cứu và phối hợp stakeholder. Khi chuyển IC, trách nhiệm này **chuyển từ người cũ sang người mới** trong phạm vi quyền hạn được tổ chức trao.

| Phần trách nhiệm | Nội dung phải chuyển | Dấu hiệu đã nhận đúng |
| --- | --- | --- |
| **Bức tranh tác động** | Dịch vụ, nhóm người dùng, vùng, SEV, trạng thái, mốc và độ tin cậy số liệu. | IC mới diễn giải được tác động hiện tại và điều chưa biết. |
| **Mục tiêu và ưu tiên** | Việc cần đạt trước, giới hạn an toàn, quyết định đang chờ, đường găng. | IC mới chỉ ra được điều cần ưu tiên và vì sao. |
| **Người và quyền** | TL, trưởng nhánh, Operator, Comms, Scribe, Support, approver, người dự phòng. | Các nhánh biết ai điều phối, ai vẫn giữ vai khác. |
| **Cam kết thời gian** | Checkpoint, bản cập nhật khách hàng, hạn owner, escalation trigger. | Không có lời hứa nào mất khi đổi ca. |
| **Hồ sơ và rủi ro** | Timeline, decision log, change-in-flight, blocker, fallback, rủi ro tồn đọng. | IC mới có nguồn chứng cứ để tiếp tục hoặc đổi hướng. |

### Những quyền không tự chuyển theo IC

- **Quyền chuyên môn:** TL, DBA, Security Lead, Service Owner vẫn chịu trách nhiệm về đánh giá kỹ thuật trong phạm vi của mình.
- **Quyền thực thi:** IC mới không tự được cấp tài khoản production, quyền chạy lệnh hoặc sở hữu phiên terminal của Operator.
- **Phê duyệt change và chấp nhận rủi ro:** emergency change approver, Data Owner, Business/Risk Owner vẫn quyết định trong quyền được ủy quyền.
- **Quyền phát ngôn:** bản công khai nhạy cảm có thể cần Communications, Security, Privacy/Legal và người phát ngôn được chỉ định.
- **Ownership sau sự cố:** giao dịch tồn, tài liệu runbook, action cải tiến vẫn thuộc owner được giao, không tự chuyển cho IC mới.

Vì vậy, **handoff quyền chỉ huy** không phải “đổi toàn bộ đội” và cũng không trao một người quyền thay thế các chuyên gia. Nếu muốn thay TL, Operator hoặc Comms, mỗi thay đổi vai cần được công bố và bàn giao riêng.

## 2. Vì sao handoff trong sự cố kéo dài dễ thất bại?

Sau nhiều giờ, đội ứng cứu hình thành nhiều “tri thức truyền miệng”: tại sao rollback từng bị bác, người nào đang chờ approval, thay đổi nào có thể làm nhiễu kết quả đo, nhóm nào đang hẹn khách hàng giờ phản hồi. Khi IC đổi ca, phần chưa được ghi có nguy cơ biến mất.

| Dấu hiệu | Hậu quả có thể xảy ra | Kiểm soát |
| --- | --- | --- |
| IC cũ rời call ngay khi người mới vào. | IC mới hỏi lại từ đầu, bỏ lỡ quyết định quan trọng. | Briefing có cấu trúc, readback và mốc hiệu lực. |
| Hai IC cùng đưa chỉ thị sau chuyển. | Ưu tiên xung đột; nhóm kỹ thuật không biết nghe ai. | Một lời công bố tại kênh chính, xác định vai IC cũ sau chuyển. |
| Người mới thấy dashboard xanh và đóng incident. | Backlog/giao dịch tồn vẫn lỗi. | Bàn giao tiêu chí phục hồi kỹ thuật và nghiệp vụ. |
| Không ghi change đang chạy. | Lệnh bị lặp hoặc thao tác mới xung đột. | Register change-in-flight và xác nhận với Operator. |
| Lời hẹn status page bị quên. | Khách hàng nhận tin cũ, hỗ trợ phải trả lời lại. | Bàn giao mốc Comms cùng owner. |
| Phương án bị bác do nguy cơ dữ liệu không được nhắc. | IC mới lại yêu cầu thao tác nguy hiểm. | Decision log lưu bằng chứng và điều kiện thay đổi quyết định. |
| IC mới chưa đúng mức ủy quyền. | Quyền chỉ huy chưa hợp lệ, chậm escalations. | Kiểm tra người kế nhiệm và policy trước bàn giao. |

Một handoff yếu có thể **tạo sự cố thứ hai** do hành động dựa trên bối cảnh sai.

## 3. Khi nào cần thay IC?

Đừng chờ người chỉ huy kiệt sức hoặc mất mạng. Ngay khi mở incident có khả năng kéo dài, nên xác định **IC dự phòng** và đường liên lạc.

### Bàn giao có kế hoạch

Các trường hợp thường gặp:

- Incident vượt ca trực hoặc thời lượng trực an toàn; IC cần nghỉ, ăn, hồi phục.
- Nhóm vùng giờ khác sẽ tiếp nhận điều phối trong khung trực tiếp theo.
- Sự cố mở rộng từ một dịch vụ sang nhiều hệ thống và cần Major Incident Commander.
- IC hiện tại đang kiêm TL/Comms nên không còn giữ được bức tranh tổng thể.
- Quy trình của tổ chức yêu cầu người có thẩm quyền khác khi SEV thay đổi.
- Người có kinh nghiệm điều phối hơn đã sẵn sàng tiếp quản.

Handoff có kế hoạch nên có **cửa sổ chồng lắp** để IC cũ và mới trao đổi, nhưng không có một số phút cố định phù hợp mọi sự cố.

### Bàn giao bất ngờ

Ví dụ: IC mất kết nối, gặp vấn đề sức khỏe hoặc buộc rời ca. Trong tình huống này không thể chờ người cũ readback. Cần kích hoạt **command succession** theo chính sách, thu thập dữ kiện từ Scribe, TL, Operator, Comms và record. IC mới ghi rõ dữ kiện nào chưa đủ nguồn; không giả vờ đã biết mọi điều.

### Khi nào nên hoãn chuyển theo kế hoạch?

Nếu đang có migration/failover không thể dừng an toàn và người mới chưa hiểu rủi ro, IC cũ có thể duy trì điều phối tới mốc an toàn, hoặc chuyển IC với brief bắt buộc về thao tác. **Không tự ngắt thay đổi đang chạy chỉ để đổi ca**; TL và Operator phải xác định cửa sổ bàn giao phù hợp với runbook.

## 4. Chuẩn bị từ lúc mở incident

Một handoff tốt phải dựa trên tài liệu sống, không chỉ trí nhớ.

1. **Role roster:** IC, IC dự phòng, TL, Operator, Communications Lead, Scribe/Timekeeper, Support, người duyệt change.
2. **Incident record:** ID, SEV, trạng thái, tác động, kênh chỉ huy, link metric, timeline, decision log và task board.
3. **Mục tiêu ưu tiên:** tác động cần giảm và các giới hạn dữ liệu/bảo mật không được vượt.
4. **Workstream:** mỗi nhánh có owner, câu hỏi kiểm chứng, blocker và thời điểm báo kết quả.
5. **Change-in-flight:** tài nguyên đang thay, operator, approval, bước hiện tại, điều kiện dừng và kết quả đo.
6. **Lịch truyền thông:** bản đã gửi, nhóm nhận, giờ tiếp theo, approver và thông tin chưa được khẳng định.
7. **Kế hoạch chuyển quyền:** ai có quyền kế nhiệm, cách công bố và khi nào cần gọi tăng viện.

### Role roster minh họa

~~~text
INCIDENT: INC-2026-091 | SEV-2 tạm thời | Trạng thái: mitigating
IC: A | IC dự phòng: D
TL tổng hợp: B | Operator: C
Communications Lead: E | Scribe/Timekeeper: F
Payments Owner: G | Change approver: theo roster trực
Kênh command: [link] | Record: [link]
Checkpoint kỹ thuật: 14:30 ICT
Cập nhật stakeholder: 14:40 ICT
Đánh giá khả năng chuyển IC: trước cuối ca hoặc sớm hơn khi quá tải
~~~

“Đánh giá khả năng chuyển IC” không có nghĩa ép đổi đúng một giờ bất chấp rủi ro. Nếu đang có thay đổi nhạy cảm, phải xác định cửa sổ an toàn.

## 5. Quy trình năm bước: prepare → brief → readback → declare → monitor

~~~mermaid
flowchart TD
    A["Chọn IC kế nhiệm, kiểm tra quyền"] --> B["Prepare: snapshot + decision log + change-in-flight"]
    B --> C["Brief: IC cũ, TL, Operator và Comms cập nhật"]
    C --> D{"IC mới đã hiểu và chấp nhận?"}
    D -- "Chưa" --> E["Làm rõ, tìm người có quyền hoặc hoãn có kiểm soát"]
    E --> C
    D -- "Rồi" --> F["Readback: ưu tiên, rủi ro, owner, giờ"]
    F --> G["Declare: công bố IC mới, mốc hiệu lực"]
    G --> H["Cập nhật roster, timeline, pager, kênh nhánh"]
    H --> I["Monitor: checkpoint đầu sau chuyển"]
~~~

### Bước 1 — Prepare

IC cũ cùng Scribe chuẩn bị **snapshot tại mốc giờ cụ thể**, gồm điều đã biết, chưa biết, đang chờ quyết định và ai có chứng cứ. Snapshot là bản tóm tắt; liên kết tới nguồn chi tiết thay vì sao chép log nhạy cảm.

### Bước 2 — Brief

IC cũ trình bày tác động, ưu tiên, blocker và rủi ro. **TL** xác nhận kỹ thuật, **Operator** xác nhận trạng thái change, **Comms** xác nhận mốc thông báo, **Support/Business** nêu tác động người dùng quan trọng. Tránh để IC cũ kể lại bằng trí nhớ thay cho nguồn chuyên môn.

### Bước 3 — Readback

IC mới tự nói lại mục tiêu, ba rủi ro quan trọng, change chưa hoàn tất, ai chịu trách nhiệm và các mốc tiếp. Nếu có khoảng trống, nêu “chưa xác minh”, giao owner bổ sung. Người nhận không cần nhớ mọi chi tiết kỹ thuật; phải hiểu đủ để điều phối.

### Bước 4 — Declare

Khi đúng policy và IC mới chấp nhận, **công bố rõ mốc hiệu lực** trên kênh command:

> “Từ 15:00 ICT, D nhận vai IC của INC-2026-091. A kết thúc vai IC và hỗ trợ trong phạm vi được giao. B vẫn là TL, C vẫn điều khiển CH-091, E vẫn giữ Comms. Checkpoint tiếp: 15:10 ICT.”

Scribe ghi vào timeline và cập nhật roster. Từ thời điểm này **chỉ D là IC**.

### Bước 5 — Monitor

Ở checkpoint đầu, D xác nhận không nhánh nào còn chờ chỉ đạo A, không có thao tác production bị bỏ quên và lời hẹn thông tin vẫn có owner. A có thể hỗ trợ theo vai được giao nhưng không tiếp tục điều phối song song.

## 6. Handoff packet: tài liệu tối thiểu để người mới làm việc

| Nhóm thông tin | Bắt buộc ghi | Câu hỏi dành cho IC mới |
| --- | --- | --- |
| Định danh | Incident ID, trạng thái, SEV, timestamp snapshot, múi giờ. | “Tôi đang nhận sự cố nào?” |
| Tác động | Dịch vụ, vùng, khách hàng, xu hướng và giới hạn dữ liệu. | “Ai bị ảnh hưởng, điều nào chưa biết?” |
| Timeline | Mốc phát hiện, mitigation, kiểm chứng, link bằng chứng. | “Điều gì đã thay đổi?” |
| Decision log | Phương án chọn/loại, lý do, ai phê duyệt, khi nào xét lại. | “Có điều gì không được làm nếu thiếu chứng cứ mới?” |
| Ưu tiên | Mục tiêu ngắn hạn, nguy cơ không thể chấp nhận, đường găng. | “Tôi cần quyết định việc gì trước?” |
| Workstream | Owner, trạng thái, blocker, DoD, checkpoint. | “Ai làm gì, đang đợi ai?” |
| Change-in-flight | Target, operator, approval, trạng thái, guardrail, fallback. | “Có lệnh nào không được chạy lặp hoặc đổi đích?” |
| Escalations | Data/Security/Business/Legal/vendor cần gọi trong điều kiện nào. | “Có rủi ro cần nâng cấp ngay?” |
| Communications | Bản đã gửi, người duyệt, thời điểm cập nhật kế tiếp. | “Lời hứa nào sắp tới hạn?” |
| Recovery | Tiêu chí kỹ thuật và nghiệp vụ; tác động tồn, owner hậu xử lý. | “Khi nào có thể chuyển monitoring/resolved?” |

### Mẫu packet có thể sử dụng

~~~text
HANDOFF: INC-2026-091 | Snapshot: 2026-12-01T14:55:00+07:00
IC cũ: A | IC mới dự kiến: D | Mốc nhận quyền: 15:00 ICT
SEV/trạng thái: SEV-2 / mitigating
Tác động: Checkout vùng A có giao dịch lỗi, 5xx đã giảm;
          một số giao dịch cũ chưa rõ trạng thái.
Chưa biết: Root cause; số người dùng duy nhất bị ảnh hưởng;
           kết quả cuối của giao dịch chờ đối soát.
Ưu tiên: Kiểm chứng checkout mới và tính đúng đắn giao dịch.
Quyết định đã có:
  DEC-11: Chưa rollback r42 do nguy cơ schema.
  DEC-12: Flag F vùng A đã được duyệt và tắt theo CH-091.
Change-in-flight:
  Operator C; thao tác flag đã hoàn tất; verification pending.
  Không mở rộng sang vùng B hoặc replay queue nếu thiếu quyết định mới.
Workstream:
  TL B kiểm tra transaction success và metric 15:05.
  Payments G đối soát giao dịch tồn 15:15.
  Platform Lead giám sát traffic 15:10.
Rủi ro: Nếu thấy ghi trùng/mất dữ liệu -> báo IC và Data Owner ngay.
Comms: E đã cập nhật 14:40, hẹn bản tiếp 15:10.
Tiêu chí phục hồi: metric + giao dịch mới + backlog, có owner phần tồn.
Nguồn: incident record / timeline / decision log / CH-091 / dashboard [link].
~~~

Nếu thông tin thiếu, ghi **“chưa xác minh + owner + mốc bổ sung”**, không tự tạo câu trả lời để packet trông đầy đủ.

## 7. Briefing ngắn và closed-loop readback

Một mẫu dễ nhớ cho briefing là **S-A-F-E-R** (*quy ước gợi nhớ của bài học*, không phải tiêu chuẩn bắt buộc):

- **S — Situation:** tác động, SEV, tình trạng và mức chắc chắn.
- **A — Actions:** các quyết định, thay đổi đã/đang thực hiện.
- **F — Foreseeable risks:** rủi ro, giả thuyết chưa chứng minh, điều cần tránh.
- **E — Escalations and owners:** ai làm gì, blocker và approver.
- **R — Rhythm and recovery:** checkpoint, lịch Comms, tiêu chí recovery.

### Ví dụ hội thoại

~~~text
A (IC cũ): Checkout vùng A đã giảm 5xx, nhưng giao dịch cũ còn đối soát.
          Chúng ta ưu tiên kiểm chứng transaction success và backlog.
D (IC mới): Change nào còn chạy? Phương án nào đã bị loại?
B (TL): CH-091 tắt flag F đã chạy xong, vẫn theo dõi tác động.
        Chưa rollback r42 vì DBA chưa xác nhận schema tương thích.
C (Operator): Không có lệnh còn chạy; thay đổi khác cần scope/approval mới.
E (Comms): Bản cuối 14:40; status page hẹn cập nhật 15:10 ICT.
G (Payments): Tôi phụ trách đối soát giao dịch tồn, cập nhật 15:15.
D (readback): Ưu tiên giao dịch mới + backlog, chưa rollback.
             B báo 15:05, E cập nhật 15:10, G đối soát 15:15.
             Nghi trùng giao dịch phải báo IC/Data Owner ngay.
A: Xác nhận. D nhận vai IC từ 15:00 ICT.
Scribe: Đã ghi mốc, cập nhật roster và thông báo kênh command.
~~~

Readback không nhằm bắt người mới “thi thuộc bài” mà để phát hiện **một giả định sai trước khi nó trở thành hành động**.

## 8. Chống tình trạng hai IC cùng chỉ huy

**Trước mốc chuyển:** A vẫn giữ quyền điều phối, D tìm hiểu và chuẩn bị nhưng không tự đưa mệnh lệnh như IC đương nhiệm.

**Đúng mốc hiệu lực:** một thông báo cho tất cả nhánh, update roster/timeline và người nhận trách nhiệm.

**Sau mốc chuyển:** D điều phối; A chỉ hỗ trợ tư vấn hoặc vai khác được xác định. A có thể báo tín hiệu nguy cơ khẩn, nhưng không tự giao ưu tiên mới cho các nhóm.

**Khi có chỉ thị mâu thuẫn:** người nhận phải kiểm tra với IC đương nhiệm và approver chuyên môn; không chạy thay đổi rủi ro chỉ vì tin nhắn xuất phát từ IC cũ.

~~~mermaid
stateDiagram-v2
    [*] --> IC_A: A điều phối
    IC_A --> Preparing: D được chọn kế nhiệm
    Preparing --> Briefing: Packet và cập nhật đa vai
    Briefing --> Readback: D xác nhận ưu tiên/rủi ro/mốc
    Readback --> IC_D: Công bố D nhận quyền tại T
    IC_D --> Verified: Checkpoint đầu sau chuyển
    Verified --> [*]
    Preparing --> IC_A: Hoãn nếu không đủ điều kiện
    Briefing --> IC_A: Chưa thể chấp nhận
~~~

Sơ đồ áp dụng cho bàn giao có kế hoạch; handoff khẩn dùng cơ chế kế nhiệm riêng.

## 9. Bàn giao khi đang có rollback, failover hoặc migration

Đây thường là tình huống rủi ro cao nhất. **Handoff IC không phải handoff Operator** và không cấp một phê duyệt change mới.

### Change-in-flight register

| Trường | Ý nghĩa |
| --- | --- |
| Change ID / decision ID | Link ticket, căn cứ và loại thao tác. |
| TL và Operator | Ai thiết kế phương án, ai điều khiển việc thực thi. |
| Target | Môi trường, cluster, region, service, version, flag hoặc dữ liệu. |
| Approval | Người duyệt, giới hạn phạm vi, điều kiện, thời điểm hiệu lực. |
| Trạng thái bước | Chưa chạy/đang chạy/chờ bất đồng bộ/đã hoàn tất/chờ xác minh. |
| Guardrail | Tín hiệu cần dừng mở rộng, yêu cầu gọi TL/IC hoặc fallback. |
| Phụ thuộc | Nhánh khác đang giữ nguyên routing/schema hoặc đối soát. |
| Checkpoint | Khi nào ai báo kết quả, DoD thao tác và recovery. |

Ba rủi ro cần tránh:

1. **Retry vì không thấy kết quả:** lệnh bất đồng bộ hoặc không idempotent có thể gây lỗi/trùng dữ liệu. Operator phải xác minh trạng thái trước khi chạy lại.
2. **Ngắt nửa chừng để đổi ca:** migration/failover có thể không an toàn nếu dừng tùy tiện. TL/Operator quyết định cửa sổ và cách dừng theo runbook.
3. **Suy rộng approval:** rollback vùng A được duyệt không có nghĩa chuyển traffic vùng B hoặc xóa queue cũng được duyệt.

### Mẫu báo cáo khi rollback xong nhưng chưa recovered

~~~text
Change CH-104: triển khai rollback đã hoàn tất theo công cụ lúc 16:12.
Operator: C. Target: checkout vùng A. Approval: [link].
Trạng thái hệ thống: đang kiểm chứng, KHÔNG phải resolved.
B/TL kiểm tra 5xx, p95 và giao dịch mới trước 16:20.
Payments G kiểm tra backlog và giao dịch cũ trước 16:30.
Không chạy lại rollback hoặc replay queue nếu chưa xác minh trạng thái.
~~~

Đây là thông tin thiết yếu khi IC mới có thể bị thuyết phục bởi một dashboard đang xanh.

## 10. Chuyển tiếp các cam kết truyền thông

Lời hứa cập nhật của ca trước **vẫn có hiệu lực** sau khi đổi IC. Một lần handoff không tự gia hạn ETA, SLA hay thời hạn thông báo.

| Người nhận | Bản gần nhất | Hẹn tiếp | Owner |
| --- | --- | --- | --- |
| Kênh incident | 14:50 — đang kiểm chứng mitigation | Checkpoint 15:05 | IC mới/TL |
| Status page | 14:40 — đang khôi phục | 15:10 ICT | Comms E |
| Support | FAQ v3 14:45 | Rà soát 15:10 | Support Lead/Comms |
| Khách hàng doanh nghiệp | Email theo hợp đồng | Theo lịch đã hứa | Account Owner và người duyệt |
| Lãnh đạo | Báo cáo 14:30 | 15:15 | IC mới/Business |

IC mới nên hỏi: **Ai đã nhận thông tin gì? Họ được hẹn lúc nào? Có điều nào không được khẳng định?**

Mốc cập nhật **khác ETA khôi phục**. Nếu chưa có thời gian phục hồi đáng tin cậy, Comms vẫn cập nhật trạng thái đã xác minh và lịch lần tiếp.

### Thông báo thay IC trong kênh nội bộ

~~~text
INC-2026-091 | 15:00 ICT | CHUYỂN GIAO CHỈ HUY
D là IC đương nhiệm từ 15:00 ICT, thay A.
TL B, Operator C, Communications Lead E vẫn giữ vai.
Mục tiêu: xác minh giao dịch mới và rủi ro dữ liệu tồn.
CH-091 đã thực thi, còn kiểm chứng; không chạy lại khi chưa rõ điều kiện.
Checkpoint kỹ thuật: 15:05; cập nhật stakeholder: 15:10.
Nguồn trạng thái: [incident record].
~~~

Không cần công khai danh tính người chỉ huy trong status page nếu người dùng chỉ cần tình trạng dịch vụ. Thông báo ra bên ngoài phải theo quy trình duyệt phù hợp.

## 11. Nếu SEV tăng hoặc cấu trúc Incident Command thay đổi

Thay IC vì hết ca và **nâng SEV** là hai quyết định riêng. Khi sự cố mở rộng sang nhiều dịch vụ hoặc được nâng thành major incident:

- Xác minh phạm vi mới và tiêu chí SEV theo policy, ghi riêng mốc tăng/giảm cấp.
- Chọn IC mới **có quyền phù hợp** nếu cấp độ sự cố yêu cầu.
- TL tổng hợp các nhánh App/DB/Platform/Security, mỗi nhánh có owner và checkpoint.
- Xác định lại đường phê duyệt về dữ liệu, bảo mật, tài chính hoặc đối tác.
- Giữ một kênh trạng thái chính, tránh các nhóm công bố root cause/ETA khác nhau.
- Nếu có nhiều incident độc lập, mỗi incident có IC riêng và quan hệ báo cáo rõ; không để hai IC không phân ranh giới cùng chỉ huy một incident.

Trong tình huống tăng cấp, IC mới có thể **đổi mục tiêu** dựa trên dữ kiện mới, nhưng cần ghi nguyên nhân, người chịu trách nhiệm và thông báo các nhánh liên quan.

## 12. Khi IC cũ mất liên lạc

*Đây là mô hình kế nhiệm an toàn mang tính tham khảo, không thay thế policy thực tế.*

1. Người giữ liên lạc hoặc Scribe xác nhận IC cũ không thể phản hồi qua kênh dự phòng đã quy định.
2. Kích hoạt **IC dự phòng được ủy quyền**, hoặc chuyển cấp nếu người dự phòng không đủ quyền.
3. TL, Operator, Comms và Scribe cung cấp snapshot từ nhiều nguồn.
4. Đánh dấu quyết định chưa xác minh, approval chưa rõ và change có trạng thái bất định.
5. IC mới **công bố nhận quyền có timestamp và nguồn thẩm quyền**.
6. Đặt checkpoint ngắn để xác minh an toàn thay đổi đang chạy và tác động người dùng.
7. Khi IC cũ trở lại, **không tự động chuyển quyền về**; chỉ đổi lại theo handoff hoặc policy.

### Thông báo kế nhiệm khẩn cấp

~~~text
INC-2026-091 | 15:03 ICT | KẾ NHIỆM CHỈ HUY
IC A hiện chưa thể liên lạc qua các kênh đã kiểm tra.
D nhận vai IC theo cơ chế kế nhiệm đã được chỉ định, hiệu lực 15:03.
B/TL và C/Operator giữ vai; không có thay đổi quyền production.
Ưu tiên ngay: xác minh CH-091, tác động checkout và blocker.
Checkpoint khẩn: 15:08 ICT.
Các thông tin chưa xác minh được Scribe ghi rõ trong incident record.
~~~

Không cần phổ biến nguyên nhân cá nhân khiến IC cũ vắng mặt cho những người không cần biết.

## 13. Handoff qua múi giờ và nhiều ca liên tiếp

Sự cố dài ngày thường đi qua các nhóm ở nhiều khu vực. Rủi ro gồm **nhầm múi giờ, dữ liệu metric trễ và mất bối cảnh khi lặp nhiều lần**.

- Dùng ISO 8601 có offset, ví dụ 2026-12-01T15:00:00+07:00, hoặc UTC thống nhất.
- Tách **occurred_at** (sự kiện xảy ra), **recorded_at** (ghi vào tài liệu), **handoff_effective_at** (chuyển quyền).
- Không ghi “10 giờ sáng” nếu người nhận ở nước khác mà thiếu múi giờ.
- Nếu dashboard tổng hợp theo cửa sổ, ghi thời điểm ước lượng và nguồn, không bịa giây chính xác.
- Mỗi ca cập nhật snapshot, decision log, cam kết Comms, workstream và change-in-flight.
- Các rủi ro chưa giải quyết và “không được thực hiện cho đến khi…” phải nằm trong packet.
- Người nhận cần đọc lại **mốc giờ theo múi giờ chung** trước khi tuyên bố nhận quyền.

Một khoảng chồng lắp giúp chất lượng handoff tốt hơn, nhưng **thành công được đo bằng độ rõ và khả năng tiếp tục ứng cứu**, không phải số phút có mặt cùng cuộc gọi.

## 14. Decision log và handoff log

Timeline ghi diễn biến; decision log ghi **vì sao chọn phương án**; handoff log ghi **ai giữ quyền điều phối ở thời điểm nào**. Cả ba cần liên kết.

### Mẫu handoff record

~~~yaml
# Dữ liệu minh họa, không phải cấu hình sản xuất.
incident_id: "INC-2026-091"
handoff_id: "HO-003"
prepared_at: "2026-12-01T14:55:00+07:00"
effective_at: "2026-12-01T15:00:00+07:00"
from_ic: "A"
to_ic: "D"
type: "planned"
accepted: "D readback; A xác nhận; kênh command đã công bố"
state: "mitigating"
severity: "SEV-2"
priority: "Kiểm chứng checkout mới và bảo vệ dữ liệu"
change:
  id: "CH-091"
  operator: "C"
  state: "đã thực thi, đang xác minh"
  scope: "flag F vùng A"
  guardrail: "không mở rộng vùng B khi chưa được đánh giá"
checkpoints:
  technical: "2026-12-01T15:05:00+07:00"
  stakeholder: "2026-12-01T15:10:00+07:00"
risks:
  - "Giao dịch cũ đang đối soát"
unknowns:
  - "Nguyên nhân gốc chưa được xác nhận"
links:
  incident_record: "[link]"
  decision_log: "[link]"
  change_ticket: "[link]"
scribe: "F"
~~~

Không xóa hoặc ghi đè lịch sử quan trọng khi có đính chính. Nếu cần sửa timestamp, ghi nguồn xác minh mới, người sửa và thời điểm đính chính theo hệ thống audit.

### Ví dụ các mốc timeline

| Giờ ICT | Loại | Bản ghi | Nguồn |
| --- | --- | --- | --- |
| 14:55 | Prepare | HO-003: snapshot, ưu tiên, change, hẹn Comms 15:10. | A/F, incident record. |
| 14:58 | Readback | D xác nhận guardrail, owner và checkpoint. | D/B/C/E. |
| 15:00 | Transfer | D nhận IC, A kết thúc vai IC; TL/Operator/Comms giữ nguyên. | Kênh chỉ huy. |
| 15:05 | Verify | D chủ trì checkpoint đầu, yêu cầu xác minh giao dịch. | D/B, dashboard. |
| 15:10 | Communication | E cập nhật theo cam kết. | E, status page log. |

## 15. Khi handoff không thể hoàn tất theo kế hoạch

| Trở ngại | Phản ứng phù hợp |
| --- | --- |
| IC mới không có thẩm quyền ở mức SEV hiện tại. | Gọi người được ủy quyền; không giả vờ chuyển. |
| Thiếu trạng thái của change đang chạy. | TL/Operator xác minh trạng thái, điều kiện dừng và quyền; hoãn mốc chuyển nếu cần và có thể. |
| Packet thiếu rủi ro dữ liệu. | Ghi “chưa xác minh”, gọi Data Owner, đặt checkpoint bổ sung. |
| IC cũ phải rời ngay nhưng chưa có người đủ điều kiện. | Kích hoạt succession/escalation khẩn, không để sự cố vô chủ. |
| Hai người đều tuyên bố mình là IC. | Tìm cấp có thẩm quyền phân xử, xác nhận một IC và công bố mốc. |
| Status page đến hạn đúng lúc chuyển. | Comms giữ nhịp, dùng nội dung được duyệt; đừng bỏ cam kết. |

Nếu một dữ kiện còn trống, nói rõ **chưa biết + ai xác minh + khi nào có kết quả**. Không đánh dấu “đã xử lý” để hồ sơ trông đẹp hơn.

## 16. Tình huống xuyên suốt: checkout kéo dài qua ba ca

*Tình huống giả định để luyện kỹ năng, không phải ngưỡng SEV hay quy trình production áp dụng máy móc.*

### Bối cảnh

Nền tảng thương mại điện tử có checkout-api, database đơn hàng, queue và nhà cung cấp thanh toán. Lúc **09:05 ICT**, lỗi checkout 5xx tăng từ 0,4% lên 23% tại vùng A. Một số khách hàng phản ánh bị trừ tiền nhưng chưa thấy đơn; chưa đủ bằng chứng khẳng định mất hoặc ghi trùng giao dịch.

IC A được chỉ định lúc **09:10**, TL B điều tra, Operator C chuẩn bị change, Comms E quản lý thông báo. Release r42 xuất hiện gần thời điểm lỗi nhưng chưa có kết luận root cause.

### Ca đầu — điều tra, giảm thiểu, chuẩn bị bàn giao

| Giờ ICT | Diễn biến | Bằng chứng cần giữ cho ca sau |
| --- | --- | --- |
| 09:10 | A tuyên bố SEV-2 tạm thời, ưu tiên checkout và tính toàn vẹn dữ liệu. | SEV, mục tiêu, vai trò. |
| 09:25 | TL thấy lỗi tập trung ở r42; DBA nói rollback chưa rõ tương thích schema. | Giả thuyết và lý do chưa rollback. |
| 09:40 | Approver cho phép tắt flag chỉ vùng A. | Ticket, người duyệt, phạm vi, guardrail. |
| 09:45 | C thực thi change; 5xx giảm còn 1,1%. | Thao tác xong nhưng chưa recovered. |
| 10:00 | E thông báo cải thiện, còn kiểm chứng. | Bản đã gửi và lịch cập nhật tiếp. |
| 11:00 | Payments nhận owner đối soát giao dịch cũ. | Ticket, DoD, mốc và rủi ro chưa giải quyết. |

A chuẩn bị packet, không để những điều ca đầu đã biết chỉ nằm trong trí nhớ. Scribe ghi tại sao rollback bị hoãn và trạng thái change.

### Bàn giao A → D

Tại **12:50**, A và D briefing. D readback:

- Checkout mới cải thiện nhưng chưa đủ cơ sở nói đã phục hồi hoàn toàn.
- Rủi ro schema khiến rollback chưa được chọn.
- B là TL, C là Operator, E là Comms; Payments chịu đối soát.
- Mốc tiếp gồm metric, thông báo stakeholder và xác minh giao dịch.

A xác nhận và **13:00 ICT** công bố D nhận IC; A chuyển sang hỗ trợ nếu cần, sau đó nghỉ. Handoff log ghi HO-001 và cập nhật roster.

### D ra quyết định dựa trên sự kiện mới

Lúc **13:08**, Payments báo một nhóm giao dịch có nguy cơ xử lý trùng khi khách thử lại. D phải:

1. Xác nhận dữ liệu và yêu cầu Data Owner/Payments đánh giá.
2. Ưu tiên bảo vệ giao dịch, giao TL đánh giá biện pháp ít rủi ro.
3. Không tự chỉ thị xóa/replay queue hoặc bỏ approval.
4. Phối hợp Comms và Support về hướng dẫn đã xác minh.
5. Ghi owner, checkpoint và thay đổi mức ảnh hưởng nếu có căn cứ.

D **không cần IC A cũ phê duyệt điều phối** khi đã nhận quyền hợp lệ, nhưng vẫn phải tôn trọng quyền chuyên môn, dữ liệu và change.

### Bàn giao D → H khi dịch vụ đã cải thiện

Đến **18:30 ICT**, giao dịch mới đã đạt một số tiêu chí ổn định, nhưng còn 60 ticket cần đối soát. D bàn giao H với trọng tâm:

- Phần dịch vụ đã phục hồi **khác** phần khách hàng tồn đọng.
- Ai chịu trách nhiệm giải quyết 60 trường hợp và khi nào báo khách.
- Feature flag tạm tắt khi nào có thể bật lại, ai duyệt.
- Thời điểm cập nhật stakeholder và người chịu trách nhiệm.
- Điều kiện resolved theo policy, không đánh đồng monitoring với hết việc.

H có thể xem xét resolved khi tiêu chí kỹ thuật/nghiệp vụ đạt, tác động tồn có owner và rủi ro được chấp nhận đúng quyền. Không có quy tắc chung buộc mọi ticket phải đóng trước; nhưng đóng incident **không xóa trách nhiệm hậu xử lý**.

## 17. Tình huống rủi ro cao: handoff khi failover dữ liệu đang được xem xét

Primary database không phản hồi; replica vùng B chậm khoảng **90 giây**. TL đề xuất failover; DBA cảnh báo mất dữ liệu hoặc split-brain nếu làm sai điều kiện. IC A đến hạn đổi ca, IC D đến nhận.

IC mới phải hỏi:

1. Replica lag đã được đo như thế nào, nguồn nào và ảnh hưởng tới giao dịch đã được xác nhận?
2. Failover chỉ là phương án **đang đánh giá** hay đã được phê duyệt?
3. Ai có quyền chấp nhận rủi ro dữ liệu, ai là Operator và điều kiện dừng?
4. Có phương án tạm thời đã được cho phép như giới hạn ghi/read-only không?
5. Thao tác nào đã bắt đầu, bước nào không được chạy lặp?
6. Chỉ số và luồng nghiệp vụ nào xác nhận kết quả an toàn?

Không được suy từ “A muốn failover” thành “D buộc phải failover”, hoặc từ chức danh IC thành quyền chấp nhận mất dữ liệu. Nếu failover đang chạy, **Operator vẫn điều khiển** theo runbook; handoff IC chỉ chuyển trách nhiệm điều phối.

## 18. Handoff khẩn: IC mất liên lạc trong sự cố nhiều nhánh

Một outage đăng nhập ảnh hưởng App, Identity Provider và Network. IC A đột ngột mất kết nối lúc **21:07 ICT**, TL B, Scribe F và Comms E còn trong bridge. D là IC dự phòng theo policy.

1. F xác nhận sự vắng mặt qua kênh dự phòng và gọi D.
2. D đọc snapshot, hỏi B về kỹ thuật, Operator về change, E về lịch thông báo.
3. D ghi những quyết định chưa có bằng chứng và giới hạn approval.
4. D công bố **21:12 ICT** nhận IC theo cơ chế kế nhiệm.
5. D đặt checkpoint khẩn **21:17 ICT**, yêu cầu các nhánh xác minh tác động và blocker.
6. Khi A trở lại **21:25 ICT**, A nghe cập nhật, không tự giành lại IC. Nếu cần đổi, làm handoff mới.

Chất lượng xử lý khẩn được đo bằng **duy trì một nguồn điều phối hợp lệ và trung thực về khoảng trống thông tin**, không phải giả vờ mọi thứ đã được A xác nhận.

## 19. Checklist theo vai

### IC cũ

- [ ] Người kế nhiệm có quyền, sẵn sàng và có liên hệ dự phòng.
- [ ] Packet có tác động, SEV, mục tiêu, quyết định, blocker, mốc và nguồn chứng cứ.
- [ ] Phương án đã bác cùng lý do và điều kiện xem xét lại được ghi.
- [ ] Change-in-flight có operator, target, approval, trạng thái, guardrail.
- [ ] Cam kết truyền thông có owner, kênh và timestamp.
- [ ] IC mới đã readback và xác nhận mốc hiệu lực.
- [ ] Sau chuyển, tôi không tiếp tục chỉ huy song song.

### IC mới

- [ ] Tôi biết điều gì đã xác minh, chưa biết và mức ảnh hưởng hiện tại.
- [ ] Tôi biết ưu tiên ngắn hạn, ba rủi ro lớn nhất và blocker đường găng.
- [ ] Tôi biết TL, Operator, Comms, Scribe, approver, Business/Support và đường escalations.
- [ ] Tôi hiểu change nào đang chạy, phạm vi và việc không được tự làm.
- [ ] Tôi đọc lại checkpoint kỹ thuật, lịch stakeholder và mốc approval.
- [ ] Tôi có thẩm quyền nhận vai ở mức SEV này và đã công bố hiệu lực.
- [ ] Tôi kiểm tra vòng điều phối đầu sau chuyển để không bỏ lỡ tín hiệu mới.

### TL và Operator

- [ ] Bằng chứng, giả thuyết, rủi ro, phương án dự phòng và tiêu chí recovery đã được cập nhật.
- [ ] Thao tác đang chạy có trạng thái thực, link change và operator duy nhất.
- [ ] Approval không được suy rộng; các bước không idempotent được cảnh báo.
- [ ] Điều kiện dừng/guardrail và giờ xác minh được đọc lại với IC mới.

### Comms và Scribe

- [ ] Role roster, timeline và handoff log có timestamp, người nhận và người bàn giao.
- [ ] Lời hẹn stakeholder có owner và giờ chính xác theo múi giờ.
- [ ] Trạng thái thông điệp đã duyệt/chưa duyệt rõ ràng.
- [ ] Mọi đính chính hoặc dữ kiện chưa xác minh được gắn nhãn và lưu vết.

## 20. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách sửa |
| --- | --- | --- |
| Coi “tham gia call” là “nhận vai IC”. | Mất hoặc trùng chỉ huy. | Readback và tuyên bố mốc hiệu lực. |
| IC cũ vẫn giao chỉ thị sau chuyển. | Hai ưu tiên xung đột. | Chuyển IC cũ sang vai hỗ trợ rõ ràng. |
| Không ghi lý do loại rollback. | Ca mới lặp biện pháp có rủi ro dữ liệu. | Decision log có căn cứ và giới hạn. |
| Quên Operator/change đang chạy. | Retry sai, thay đổi trùng, mất audit. | Register change-in-flight. |
| Xem handoff IC là chuyển quyền production. | Vượt quyền truy cập/change. | Tách IC, TL, approver và Operator. |
| Quên giờ status page. | Trễ cam kết, thông tin cũ. | Handoff ma trận truyền thông. |
| Nhầm mitigated với resolved. | Đóng sớm, khách vẫn lỗi. | Bàn giao tiêu chí và bằng chứng recovery. |
| Handoff xuyên múi giờ không có offset. | Hẹn sai giờ và timeline mâu thuẫn. | ISO 8601 hoặc UTC nhất quán. |
| Bịa xác nhận từ IC mất kết nối. | Hồ sơ sai, quyết định thiếu nguồn. | Ghi cơ chế kế nhiệm và khoảng trống cần kiểm chứng. |
| Đổ lỗi cá nhân vì bàn giao thiếu dữ kiện. | Không sửa được công cụ, roster, quy trình. | Postmortem không đổ lỗi và hành động cụ thể. |

## 21. Bài tập và diễn tập

### Bài tập A — Viết packet 10 dòng

Checkout đã lỗi 5 giờ. 5xx giảm sau khi tắt flag; giao dịch cũ còn đối soát; status page hẹn 16:00. A sắp rời ca, D nhận. Viết packet ngắn chỉ ra **mục tiêu, rủi ro, owner, approval, change, checkpoint và lịch Comms**.

*Gợi ý:* Tách “dịch vụ giao dịch mới cải thiện” khỏi “giao dịch cũ chưa rõ”. Ghi điều kiện bật lại flag, owner Payments, thời gian cập nhật và điểm chưa được phép khẳng định.

### Bài tập B — Phát hiện chỉ huy kép

D nhận IC từ 15:00, nhưng A vẫn gửi lệnh cho Platform chuyển traffic. Bạn là Scribe và Operator hỏi nghe ai.

*Gợi ý:* Nhắc kênh chính D là IC đương nhiệm, báo D xác nhận ưu tiên, yêu cầu approval chuyên môn nếu có change. Ghi sự kiện vào timeline, không tự phê duyệt.

### Bài tập C — Failover chưa được duyệt

Replica DB trễ 90 giây. IC cũ muốn đánh giá failover, nhưng Data Owner chưa phê duyệt. IC mới có thể yêu cầu chạy ngay không?

*Gợi ý:* Không mặc nhiên. Cần hỏi RPO/lag, split-brain, điều kiện an toàn, scope approval, owner thực thi và phương án giảm thiểu ít rủi ro.

### Bài tập D — IC mất kết nối

A mất mạng lúc 22:10, chưa rõ approval của một change. D là dự phòng. Thiết kế cách kích hoạt kế nhiệm, công bố mốc, xác minh change, xử lý dữ kiện chưa có nguồn và lịch status page.

*Gợi ý:* D dùng policy kế nhiệm, hỏi TL/Operator và ticket; không bịa A đã duyệt, không tự chạy change rủi ro nếu thiếu phê duyệt.

### Bài tập E — Chuyển vùng giờ

Ca ở Việt Nam bàn giao ca ở châu Âu. Handoff nói “cập nhật lúc 10:00” mà không có múi giờ. Hãy sửa hồ sơ, chỉ ra sự khác nhau giữa thời điểm sự kiện, thời điểm ghi và thời điểm nhận quyền.

*Gợi ý:* Ghi ISO 8601/offset, nguồn giờ, nhóm người nhận, owner và kênh, không suy ra thời gian từ một lời nói mơ hồ.

### Bài tập F — Game day 30 phút

Dùng các vai A/IC cũ, D/IC mới, B/TL, C/Operator, E/Comms, F/Scribe và G/Payments. Kịch bản:

1. Phút 0: checkout 5xx tăng, một số giao dịch mơ hồ.
2. Phút 5: rollback bị bác vì schema.
3. Phút 10: change đã duyệt, Operator thực hiện.
4. Phút 13: IC cũ phải chuyển ca.
5. Phút 15: IC mới readback, công bố nhận quyền.
6. Phút 18: phát hiện change còn bất đồng bộ.
7. Phút 21: Comms đến hạn update, chưa có recovery chắc chắn.
8. Phút 25: Payments báo rủi ro giao dịch trùng.
9. Phút 30: đánh giá chuyển monitoring và owner tồn đọng.

Chấm theo: Có một IC tại mọi thời điểm? Packet chuyển đủ rủi ro, change, approval và giờ cập nhật? Có chạy trùng lệnh không? Chuyển cấp nguy cơ dữ liệu đúng người không? Việc sau sự cố có owner không?

## 22. Postmortem không đổ lỗi và cải tiến runbook bàn giao

Hậu kiểm không nên chỉ hỏi “mất mấy phút để chuyển IC”, mà cần xem **chất lượng quyết định và mức độ bảo toàn bối cảnh**.

Những câu hỏi có ích:

- Có chọn IC dự phòng từ sớm không? Roster và quyền có cập nhật không?
- Quyết định nào chỉ nằm trong trí nhớ người cũ, không có ở decision log?
- Người mới có biết change đang chạy, điều kiện dừng và lệnh không được retry không?
- Có giai đoạn hai IC cùng giao việc hoặc không ai nhận điều phối không?
- Cam kết stakeholder có được chuyển cùng owner và giờ không?
- Có nhầm command success, mitigation, recovery và resolved không?
- Readback phát hiện được giả định sai nào? Điều gì khiến người nhận ngại hỏi?
- Cơ chế succession có giúp khi IC cũ mất liên lạc không?
- Nền tảng record và quyền truy cập có hoạt động khi đổi vùng giờ không?
- IC cũ có thể nghỉ sau bàn giao, hay vẫn bị kéo lại vì tri thức chưa lưu?

| Phát hiện | Hành động cải tiến | Kiểm chứng |
| --- | --- | --- |
| IC mới không biết rollback đã bị bác vì sao. | Thêm “phương án không chọn + lý do” vào packet. | Game day có giả thuyết sai. |
| Status page trễ khi đổi IC. | Thêm ma trận cam kết truyền thông. | Diễn tập chuyển trước giờ thông báo. |
| Hai IC ra lệnh sau handoff. | Chuẩn hóa câu công bố và cập nhật roster. | Giả lập chỉ thị từ IC cũ. |
| Change đang chạy bị lặp. | Bắt buộc readback trạng thái bất đồng bộ. | Diễn tập thao tác không idempotent. |
| Không gọi được IC dự phòng. | Roster succession và kênh escalations có kiểm thử. | Game day IC mất liên lạc. |
| Nhầm múi giờ trong packet. | Chuẩn hóa timestamp ISO 8601. | Diễn tập giữa hai vùng giờ. |
| API xanh nhưng giao dịch tồn chưa xử lý. | Bàn giao DoD recovery kỹ thuật và nghiệp vụ. | Game day backlog còn cao. |

Mỗi cải tiến cần **một owner, thời hạn và tiêu chí hoàn thành**. Tránh kết luận “IC mới phải cẩn thận hơn” nếu vấn đề nằm ở thiếu record, thiếu người dự phòng hoặc quy trình bàn giao chưa được diễn tập.

## Ghi nhớ

**Chuyển giao IC là chuyển quyền điều phối có xác nhận, không phải chuyển mọi quyền chuyên môn và thực thi.** Handoff tốt bảo toàn **tác động, mục tiêu, quyết định, change-in-flight, owner, rủi ro, lịch truyền thông và tiêu chí recovery**. IC mới phải đọc lại điểm trọng yếu, nhận trách nhiệm và công bố thời điểm hiệu lực; sau đó chỉ một IC đương nhiệm tiếp tục điều phối. Với sự cố kéo dài, hãy chuẩn bị người kế nhiệm sớm, lưu bằng chứng có nguồn, quản lý thời gian theo múi giờ và diễn tập cả kịch bản IC mất liên lạc. Nhờ vậy ứng cứu được duy trì liên tục, an toàn và đủ dữ kiện để học từ sự cố qua **postmortem không đổ lỗi**.
