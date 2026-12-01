# Gộp vai trò trong nhóm nhỏ mà vẫn bảo đảm trách nhiệm rõ ràng

Khi chỉ có hai hoặc ba kỹ sư phản hồi một sự cố dịch vụ lúc nửa đêm, nhóm hiếm khi đủ người cho tất cả vị trí của Incident Command: Incident Commander (IC), Technical Lead (TL), người thực thi thay đổi (Operator), Communications Lead, Scribe, Timekeeper và đầu mối hỗ trợ khách hàng. **Gộp vai trò** (*dual-hatting* hoặc *role consolidation*) là cách một người giữ nhiều chức năng vận hành trong một khoảng thời gian. Đây là lựa chọn hợp lý nếu được thiết kế minh bạch, nhưng cũng dễ tạo lỗi do chuyển ngữ cảnh, quá tải, thiếu kiểm chứng và nhầm quyền.

Nguyên tắc nền tảng là **gộp người thực hiện không đồng nghĩa gộp mọi quyền hạn**. Một IC kiêm Comms có thể vừa điều phối vừa soạn thông báo theo chính sách, nhưng chức danh IC không tự cấp quyền production, quyền phê duyệt mất dữ liệu hay quyền công bố thông tin nhạy cảm. Một TL kiêm Operator có thể đề xuất rồi thao tác trong phạm vi đã được phép, nhưng không tự thay thế một người phê duyệt hoặc reviewer độc lập nếu chính sách yêu cầu.

Bài học thuộc chương **Tổ chức chỉ huy** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module rèn luyện năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài tập trung thiết kế cơ chế kiêm nhiệm cho đội ứng cứu nhỏ và cách tách vai đúng thời điểm. Mọi mẫu phân công, lịch cập nhật và mốc SEV dưới đây chỉ mang tính minh họa; quy trình thực tế phải theo chính sách, quyền ủy nhiệm và mức rủi ro của tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **vai trò**, **người được giao vai**, **thẩm quyền**, **quyền thực thi** và **kiểm soát độc lập**.
2. Thiết kế mô hình điều phối cho một, hai, ba và bốn người sẵn sàng, nhận biết vai có thể kiêm và vai cần tách.
3. Duy trì một IC rõ ràng, đầu mối kỹ thuật, owner từng nhiệm vụ, lịch checkpoint và kênh truyền thông dù thiếu người.
4. Giảm tải nhận thức khi một người vừa điều tra, vừa ghi chép hoặc vừa liên hệ stakeholder.
5. Giữ đúng cơ chế emergency change, peer check, phê duyệt rủi ro dữ liệu/bảo mật và xác minh khôi phục.
6. Xác định trigger gọi thêm nhân lực, thực hiện bàn giao vai, diễn tập và hậu kiểm không đổ lỗi.

## 1. Một người có thể giữ nhiều vai, nhưng mỗi vai vẫn cần đầu ra riêng

Một **vai trò** mô tả tập trách nhiệm; một **người** có thể nhận nhiều vai trong khoảng thời gian được công bố. Khi kiêm nhiệm, đội vẫn phải trả lời được ai chịu trách nhiệm cho từng đầu ra.

| Vai trò | Đầu ra tối thiểu | Ranh giới cần giữ |
| --- | --- | --- |
| **Incident Commander (IC)** | Mục tiêu ứng cứu, mức ưu tiên, phân công, nhịp checkpoint, escalations và trạng thái incident. | Không tự có thẩm quyền chuyên môn, quyền change hoặc quyền chấp nhận mọi rủi ro. |
| **Technical Lead (TL)** | Giả thuyết và bằng chứng, phương án giảm thiểu, điều kiện tiên quyết, guardrail, tiêu chí xác minh. | Không tự miễn phê duyệt change hoặc quyết định rủi ro dữ liệu ngoài quyền. |
| **Change Executor / Operator** | Thao tác đúng target và phạm vi, readback, kết quả thực thi, liên kết change, dừng khi điều kiện an toàn không đạt. | Không tự mở rộng target hoặc coi ý định điều phối là phê duyệt hợp lệ. |
| **Communications Lead** | Thông báo nhất quán, được kiểm chứng, phù hợp người nhận và đúng lịch. | Không tự tạo ETA, root cause, bồi thường hay công bố thông tin nhạy cảm. |
| **Scribe / Timekeeper** | Timeline, quyết định, timestamp, mốc cập nhật, nhắc checkpoint. | Không tự quyết định giải pháp, SEV hoặc đánh dấu resolved thay IC. |
| **Task Tracker** | Việc có một owner, trạng thái, blocker, mốc kiểm tra và tiêu chí hoàn thành. | Không tự đổi ưu tiên hoặc xác nhận kết quả thay người có trách nhiệm. |
| **Service Owner / Support / Business** | Giới hạn dịch vụ, phản ánh người dùng, tác động và xác nhận nghiệp vụ. | Không tự thay vai approver, DBA, Security, Legal hay IC. |

Ví dụ khi A giữ **IC+Comms+Scribe** và B giữ **TL+Operator**, số người là hai nhưng số *trách nhiệm* vẫn nhiều hơn hai. Những trách nhiệm này phải hiện diện trong incident record và lịch vận hành.

### Ba lớp phải phân biệt

- **Vận hành:** ai thực hiện một công việc như viết thông báo, thu log, chạy lệnh hay ghi timeline?
- **Quyết định:** ai có thẩm quyền chọn ưu tiên, quyết định chuyên môn, phê duyệt thay đổi hoặc chấp nhận đánh đổi nghiệp vụ?
- **Kiểm soát:** khi nào phải có reviewer, approver hay người xác minh độc lập theo policy?

Gộp vai có thể làm giảm số người **vận hành**. Nó không tự thay đổi hai lớp còn lại.

## 2. Sáu nguyên tắc gộp vai an toàn

### Nguyên tắc 1 — Công bố đúng một IC đương nhiệm

Trong phạm vi một incident, cần một đầu mối điều phối được công bố tại một thời điểm. Tên người này xuất hiện trong kênh chỉ huy và incident record. Nếu IC phải thay ca, chuyển giao có giờ và xác nhận; không để IC cũ và mới cùng ra chỉ thị trái nhau.

### Nguyên tắc 2 — Mỗi đầu ra có một owner

Không viết “A và B cùng phụ trách mọi thứ”. Hãy ghi: A/IC chịu trách nhiệm checkpoint; A/Comms chịu trách nhiệm thông báo; B/TL chịu trách nhiệm phương án; B/Operator chịu trách nhiệm thao tác đã được phép. Một người có thể là owner của hai việc, nhưng không để một việc không có ai nhận trách nhiệm.

### Nguyên tắc 3 — Tách mục tiêu ứng cứu khỏi phương án kỹ thuật

IC nói **điều gì cần ưu tiên**; TL xác định **cách xử lý có căn cứ kỹ thuật**. Nếu cùng một người giữ hai vai trong vài phút đầu, hãy gắn nhãn câu nói: “Trong vai IC, tôi ưu tiên giảm lỗi đăng nhập” khác với “Trong vai TL, tôi đánh giá rollback chưa an toàn do schema”.

### Nguyên tắc 4 — Không gộp kiểm soát độc lập bắt buộc

Nếu quy định yêu cầu approver không phải người thực thi, một người không được tự duyệt cho mình bằng cách chuyển “mũ” từ Operator sang Approver. Nếu cần DBA/Data Owner, Security Lead, hai người kiểm tra hoặc người chấp nhận rủi ro nghiệp vụ, hãy gọi đúng đầu mối từ xa hoặc áp dụng quy trình emergency được ủy quyền trước.

### Nguyên tắc 5 — Giảm số việc đồng thời

Một người đang thao tác production rủi ro cao không nên đồng thời phải viết status page, giải thích ETA cho lãnh đạo và ghi từng tin nhắn. Giới hạn *work in progress* (WIP), sử dụng checkpoint, bảo vệ người thực thi khỏi ngắt quãng không cần thiết và chuyển việc truyền thông cho người khác khi có thể.

### Nguyên tắc 6 — Đặt trigger tách vai ngay từ đầu

Vai gộp phải có điều kiện kết thúc: sự cố tăng cấp, nhiều nhánh điều tra, quá nhiều stakeholder, thay đổi dữ liệu rủi ro cao, người trực mệt mỏi hoặc phải chuyển ca. Gọi thêm người **trước khi quá tải gây sai sót**, không chờ một người nói rằng họ không xoay xở được nữa.

## 3. Ma trận các cặp vai: gộp được đến đâu?

| Cặp vai | Thường có thể gộp khi | Rủi ro đáng chú ý | Kiểm soát và mốc tách |
| --- | --- | --- | --- |
| **IC + Comms** | Sự cố ít người nhận thông báo, có template và quy trình duyệt sẵn. | IC mất nhịp điều phối vì trả lời liên tục. | Đặt giờ cập nhật, sử dụng thông điệp được duyệt; tách khi đối tượng nhận tăng. |
| **IC + Scribe/Timekeeper** | Triage ngắn, timeline ít sự kiện. | Bỏ mốc và quên quyết định khi IC đang điều phối. | Ghi quyết định tối thiểu; tách khi nhiều nhánh/biến động cao. |
| **Comms + Scribe** | Một người dễ lấy dữ kiện từ timeline để soạn tin. | Giả thuyết nội bộ lọt sang thông báo công khai. | Gắn nhãn fact/hypothesis; phê duyệt nội dung đúng policy. |
| **TL + Operator** | Biện pháp quen thuộc, người đó đủ quyền, không thiếu reviewer/approver bắt buộc. | Người đề xuất tự thực thi; thiếu kiểm tra chéo. | Readback, kiểm tra mục tiêu, approval độc lập khi cần; tách với change nguy cơ cao. |
| **TL + Service Owner** | Người phụ trách hiểu sâu kiến trúc và runbook. | Thiên lệch vào sức khỏe thành phần, bỏ sót nghiệp vụ. | Bổ sung xác minh từ Support/Business hoặc synthetic transaction. |
| **IC + TL** | Giai đoạn phát hiện ngắn hoặc sự cố nhỏ có playbook rõ. | Điều phối bị thay bằng debug, không còn bức tranh tổng thể. | Chỉ là cấu trúc tạm; tách khi cần chuyên môn sâu hoặc nhiều nhóm. |
| **Operator + Scribe** | Ghi chú đơn giản trước/sau thao tác, không đồng thời với thay đổi nguy hiểm. | Phân tâm terminal, mất dấu tiến độ bất đồng bộ. | Ghi sau bước an toàn hoặc giao người khác ghi trong lúc thao tác. |
| **Comms + Support** | Mẫu FAQ và kênh phản ánh đã chuẩn hóa. | Ticket chiếm hết lịch cập nhật stakeholder. | Phân luồng câu hỏi, chủ động tách Comms khi lượng ticket tăng. |
| **Approver + Operator** | Chỉ khi policy minh thị cho phép tự phê duyệt với loại thao tác đó. | Không còn *separation of duties* khi quy định đòi hỏi độc lập. | Không được gộp khi yêu cầu approver độc lập; phải chuyển cấp. |
| **Người thay đổi dữ liệu + người tự xác minh mọi hậu quả** | Không phù hợp nếu policy hoặc mức rủi ro cần kiểm chứng tách biệt. | Mất dữ liệu hay ghi trùng không được nhận ra. | Mời Data Owner/DBA/Payments hoặc verifier được ủy quyền. |

“Có thể gộp” không có nghĩa “nên gộp lâu dài”. Chức năng có thể gộp trong vài phút đầu nhưng phải điều chỉnh theo rủi ro và sự tập trung thực tế.

## 4. Khi chỉ có một người: triage và gọi tăng viện, không phải tự làm tất cả

Một on-call có thể là người duy nhất nhận cảnh báo ban đầu. Cấu trúc này nên là **trạng thái tạm thời**, nhất là với sự cố nghiêm trọng.

Người trực nên ưu tiên:

1. Xác minh triệu chứng và phạm vi ban đầu bằng telemetry có nguồn.
2. Tạo incident record ngắn hoặc mở quy trình tuyên bố sự cố trong quyền được giao.
3. Gọi IC/người dự phòng/SME theo lịch trực và ngưỡng chuyển cấp.
4. Chỉ làm bước quan sát và giảm thiểu **được phép, có điều kiện an toàn rõ** trong runbook.
5. Ghi thời điểm phát hiện, việc đã làm, ai đang được gọi, điểm chưa rõ và checkpoint tiếp theo.
6. Không tự hứa ETA hoặc khẳng định root cause vì chưa có thông tin.

Nếu cần failover có nguy cơ mất dữ liệu hoặc sửa trực tiếp database mà policy đòi phê duyệt độc lập, **sự đơn độc không phải ngoại lệ hợp lệ**. Người trực phải ghi blocker, gọi đúng cấp và cân nhắc phương án an toàn đã được cho phép.

### Mẫu thông điệp một người trong mười phút đầu

~~~text
01:32 ICT | INC-052 | IC tạm thời và người kỹ thuật đang phản hồi: A
Tác động đã biết: đăng nhập mobile suy giảm; phạm vi web đang xác minh.
Đã làm: kiểm tra alert và log read-only; chưa thay đổi production.
Đang gọi: on-call dự phòng B và chủ dịch vụ xác thực.
Mục tiêu: giới hạn tác động người dùng, bảo vệ trạng thái xác thực.
Checkpoint tiếp: 01:40 ICT.
Điều chưa xác minh: nguyên nhân, ảnh hưởng toàn bộ người dùng, ETA.
~~~

Khi B tham gia, A bàn giao rõ vai kỹ thuật/Operator hoặc vai chỉ huy tùy năng lực và quyền của hai người, không chỉ nhắn “B đã vào call”.

## 5. Mẫu hai người: một người điều phối, một người dẫn kỹ thuật

Đây là cấu hình hay gặp khi một kỹ sư ứng dụng và một SRE cùng phản hồi.

| Người | Các vai kiêm nhiệm | Trách nhiệm thực tế |
| --- | --- | --- |
| **A** | IC + Comms + Scribe/Timekeeper nhẹ | Tuyên bố sự cố, đặt mục tiêu, điều phối approval/escalation, nhắc checkpoint, ghi quyết định quan trọng, phát thông báo đã duyệt. |
| **B** | TL + Operator nếu đủ quyền | Kiểm chứng dữ kiện, phân tích phương án, readback target, thực thi trong quyền và cung cấp kết quả trước–sau. |

**Điều kiện không thể bỏ:**

- A làm IC **không tự động** được phê duyệt change.
- B làm TL **không tự động** được tự phê duyệt hoặc bỏ reviewer độc lập khi làm Operator.
- A không được giả làm peer reviewer chuyên môn khi bản thân không hiểu rủi ro; khi cần, gọi DBA/SME/peer có năng lực.
- Nếu B đang thực thi thay đổi có rủi ro, A giữ kênh chỉ huy và hạn chế câu hỏi lặp lại; B chỉ cần báo khi có blocker, vi phạm guardrail hoặc tới checkpoint.
- Về phục hồi nghiệp vụ, có thể gọi Service Owner/Support/Payments để xác minh từ xa, dù họ không trực liên tục trong bridge.

### Role roster lúc mở sự cố

~~~text
INCIDENT: INC-052 | SEV-2 tạm thời | 02:10 ICT
IC + Comms + Scribe: A
TL + Operator: B (chỉ khi đủ quyền, approval và preflight)
Incident record: [link] | Dashboard: [link]
Mục tiêu: giảm lỗi checkout mà không ghi trùng giao dịch.
Checkpoint kỹ thuật: 02:20 ICT.
Cập nhật stakeholder: 02:25 ICT.
Approver change: [vai trò / đầu mối trong roster].
Người dự phòng: [liên hệ theo escalation].
Trigger tăng viện: cần DBA/Security, failover, nghi mất dữ liệu,
                    nhiều vùng lỗi, ticket tăng hoặc thao tác kéo dài.
~~~

Cấu hình hai người là cách **giữ nhịp khởi đầu**, không phải bảo đảm rằng mọi loại sự cố đều đủ kiểm soát với chỉ hai người.

## 6. Mẫu ba người: tách chỉ huy khỏi chuyên môn và thao tác

Một mô hình tham khảo:

| Người | Vai chính/kiêm nhiệm | Đầu ra |
| --- | --- | --- |
| **A** | IC + Comms | Mục tiêu, trạng thái chung, escalations, thông điệp đã được xác minh. |
| **B** | TL + Service Owner hoặc người tổng hợp chuyên môn | Phương án và đánh giá rủi ro, nguồn đo, guardrail, tiêu chí phục hồi. |
| **C** | Operator + Scribe/Task Tracker ở giai đoạn không thao tác | Thực thi đã được phép, ghi tình trạng thay đổi và task board. |

Khi C đang thao tác production, **A hoặc công cụ phù hợp ghi timeline thay C**. Không nên bắt C viết biên bản trong lúc xác nhận đúng cluster hoặc theo dõi một lệnh bất đồng bộ.

Nếu sự cố nhiều khách hàng nhưng change nhỏ, có thể dùng biến thể: A giữ IC, B giữ TL+Operator, C giữ Comms+CS/Scribe. Việc chọn biến thể cần dựa vào **điểm nghẽn hiện tại**, không theo công thức cứng.

**Reviewer hay approver bắt buộc vẫn có thể ở ngoài ba người.** Việc có ba người trong bridge không chứng minh đã đáp ứng điều kiện hai người kiểm tra độc lập đối với database hoặc Security.

## 7. Mẫu bốn người: tách chức năng có xung đột chú ý cao

| Người | Vai | Điểm tập trung |
| --- | --- | --- |
| **A** | IC | Phân công, ưu tiên, checkpoint, chuyển cấp, trạng thái incident. |
| **B** | TL / Service Owner | Điều tra, đề xuất kỹ thuật, rủi ro và tiêu chí xác minh. |
| **C** | Operator | Preflight, readback, thực thi trong quyền, kết quả và guardrail. |
| **D** | Communications Lead + Scribe/Timekeeper | Thông báo, timeline, nhắc giờ, action tracker. |

Cấu hình này giúp Operator ít bị phân tâm và IC không bị kéo sâu vào từng lệnh. Tuy vậy, vẫn có thể thiếu **DBA, Data Owner, Security, Privacy/Legal hoặc người có quyền chấp nhận đánh đổi nghiệp vụ**. Mọi thay đổi quan trọng phải xác định đúng approver, không suy quyền từ số người tham gia.

### Chọn mô hình theo rủi ro, không chỉ theo quân số

~~~mermaid
flowchart TD
    A["Phát hiện và đánh giá tác động"] --> B{"Có IC và TL rõ?"}
    B -- "Chưa" --> C["Tạm phân vai, gọi người dự phòng"]
    B -- "Rồi" --> D{"Có change nguy cơ cao hoặc review độc lập bắt buộc?"}
    C --> D
    D -- "Có" --> E["Gọi approver/SME/peer phù hợp; không tự bỏ kiểm soát"]
    D -- "Không" --> F["Gộp vai theo WIP và năng lực hiện có"]
    E --> G["Công bố vai, owner, phạm vi, checkpoint"]
    F --> G
    G --> H{"Tác động hoặc tải nhận thức tăng?"}
    H -- "Có" --> I["Tách vai, thêm chuyên gia, readback handoff"]
    H -- "Chưa" --> J["Tiếp tục vòng điều phối và kiểm chứng"]
    J --> H
    I --> J
~~~

## 8. Quyền điều phối, chuyên môn, phê duyệt và thực thi không được trộn

Trong đội nhỏ cần phân biệt câu **“A đã đồng ý”** thuộc loại quyền nào. Một lời đồng ý của IC về ưu tiên không tự biến thành sự phê duyệt rollback production, sửa dữ liệu hay thông báo pháp lý.

| Loại quyết định | Ví dụ | Người phải xác nhận |
| --- | --- | --- |
| **Điều phối** | “Ưu tiên bảo vệ checkout, TL đánh giá rollback trước 02:20.” | IC trong thẩm quyền điều phối. |
| **Đánh giá chuyên môn** | “Rollback r41 chưa an toàn vì migration không tương thích.” | TL cùng DBA/Service Owner phù hợp. |
| **Phê duyệt change** | “Cho phép tắt flag F chỉ tại vùng A theo điều kiện cụ thể.” | Approver được tổ chức ủy quyền hoặc runbook phê duyệt trước có hiệu lực. |
| **Thực thi** | “Tôi sẽ tắt đúng flag F tại vùng A và theo dõi lỗi giao dịch.” | Operator có quyền, thực hiện preflight/readback và ghi audit. |
| **Chấp nhận rủi ro** | “Chấp nhận tạm ngừng nhận đơn để tránh lỗi ghi trùng.” | Business/Risk/Data Owner đúng phạm vi ủy quyền. |
| **Công bố** | “Dịch vụ đang suy giảm, chưa có ETA xác minh.” | Communications Lead và người duyệt nội dung nếu policy yêu cầu. |
| **Xác nhận khôi phục** | “Lỗi, latency và giao dịch mới đạt tiêu chí.” | TL/Service Owner/Business cung cấp bằng chứng; IC chuyển trạng thái theo policy. |

### Readback khi B kiêm TL+Operator

~~~text
A (IC): Mục tiêu là giảm lỗi checkout vùng A và giữ đúng dữ liệu giao dịch.
B (TL): Tắt flag F có rủi ro thấp hơn rollback r41, nhưng cần approval.
A (IC): Tôi ưu tiên phương án đó. Tôi sẽ gọi change approver.
B (Operator): Tôi chưa chạy khi approval chưa có.
[Approver xác nhận phạm vi qua quy trình chính thức]
B (Operator): Tôi sẽ tắt flag F chỉ ở vùng A, không chạm vùng B.
              Nếu lỗi giao dịch tăng, tôi dừng mở rộng và báo ngay.
A (IC): Tôi đã nghe đúng target, phạm vi và guardrail. Báo khi có số liệu.
B (TL): Sau thao tác cần theo dõi 5xx, latency, transaction success, queue lag.
~~~

A nhắc lại phạm vi với tư cách IC; việc này **không thay một peer review kỹ thuật độc lập** nếu policy yêu cầu.

## 9. Giữ nguyên separation of duties với đội ít người

Một số công việc đòi hỏi kiểm soát riêng vì hậu quả có thể khó đảo ngược:

- Sửa trực tiếp dữ liệu, xóa message, replay giao dịch, migration hoặc thao tác có thể tạo đơn trùng.
- Chuyển primary database, failover khi replication lag chưa rõ hoặc rủi ro split-brain.
- Thay đổi quyền truy cập, vô hiệu hóa log/audit, dùng cơ chế break-glass.
- Nghi vấn xâm nhập, mất dữ liệu hoặc rò rỉ thông tin cần Security/Privacy/Legal.
- Chấp nhận ảnh hưởng hợp đồng, tài chính hoặc tạm đóng chức năng kinh doanh quan trọng.

### Các cách giữ kiểm soát khi người duyệt không ở trong bridge

1. **Approver từ xa:** gọi đúng người từ roster, ghi approval, target, thời gian, điều kiện và liên kết ticket.
2. **Peer review phù hợp:** người độc lập có chuyên môn cần thiết xem kế hoạch, lệnh, phạm vi và khả năng hoàn tác qua kênh có kiểm soát.
3. **Runbook đã được ủy quyền trước:** chỉ áp dụng trong phạm vi và điều kiện được ghi; không suy rộng cho tình huống khác.
4. **Break-glass có kiểm soát:** tuân theo cơ chế của tổ chức về xác thực, thời hạn, audit và hậu kiểm; không chia sẻ credential.
5. **Giảm blast radius:** canary, một phân đoạn lưu lượng hoặc một vùng nếu hệ thống cho phép và dữ liệu vẫn an toàn.
6. **Tạm dừng và chuyển cấp:** khi thiếu người có quyền, ghi blocker và chọn biện pháp an toàn trong quyền thay vì tự tạo ngoại lệ.

**Hai người có mặt không tự động đồng nghĩa đã có “four-eyes review”.** Người thứ hai phải có **đúng năng lực, quyền và dữ kiện** mà kiểm soát yêu cầu.

### Những dấu hiệu cần dừng mở rộng thay đổi

- Terminal đang nhắm sai account, cluster, region, namespace hoặc revision.
- Approval thiếu, hết hiệu lực hoặc không khớp phạm vi đã duyệt.
- Điều kiện preflight thay đổi, như schema hoặc replication lag không còn như kế hoạch.
- Lệnh bất đồng bộ chưa biết đã kết thúc chưa, hoặc chạy lại có thể không idempotent.
- Xuất hiện lỗi dữ liệu, giao dịch trùng, tác động tăng hoặc mất khả năng quan sát.

Người thực thi phải áp dụng **điều kiện dừng an toàn của runbook**, báo TL/IC và không tự ngắt một quy trình có tính nguyên tử khi điều đó có thể tạo thêm rủi ro.

## 10. Bảo vệ sự tập trung của người kiêm nhiệm

Một người vừa suy luận trace, vừa nhận cuộc gọi lãnh đạo, vừa chạy lệnh có nhiều cơ hội sai sót hơn người được dành thời gian cho một bước có rủi ro. Để giảm chi phí chuyển ngữ cảnh:

- **Giới hạn WIP** cho mỗi người, đặc biệt không đặt hai thay đổi production nguy hiểm đồng thời lên cùng Operator.
- **Giao tiếp theo checkpoint** thay vì hỏi ETA mỗi hai phút.
- **Công bố trạng thái đang thao tác**, target và thời điểm có thể báo kết quả.
- **Mẫu hóa bản cập nhật:** tác động, đã xác minh, đang làm, rủi ro, owner, giờ tiếp.
- **Ghi quyết định tối thiểu** ngay sau checkpoint, không cố chép đầy đủ từng câu nói.
- **Chủ động nói quá tải** và gọi người nhận vai khác nếu không còn duy trì kiểm soát.
- **Sử dụng checklist preflight** bất kể người thực thi đã quen với dịch vụ.

Ví dụ khi B chuẩn bị thao tác:

~~~text
02:19 ICT | B đang thực hiện change CH-052 đã được phê duyệt.
Phạm vi: checkout vùng A; người điều khiển thao tác: B.
A giữ vai IC và kênh trao đổi với stakeholder.
Checkpoint kiểm tra kết quả: 02:25 ICT.
Chỉ escalations khẩn về dữ liệu/bảo mật/sai target/guardrail mới
cần ngắt B trước mốc, theo quy trình của đội.
~~~

Đây là biện pháp giảm phân tâm, không phải cấm thông báo rủi ro cấp bách.

## 11. Vòng Incident Command tinh gọn trong 15 phút đầu

Một nhóm ít người không cần họp dài để khởi động. Vòng điều phối tối thiểu gồm:

1. **Xác nhận tác động:** triệu chứng, phạm vi, thời điểm, nguồn dữ liệu, điều chưa biết.
2. **Công bố vai:** một IC, TL, operator nếu cần, Comms và người giữ timeline.
3. **Chốt mục tiêu đầu:** bảo vệ người dùng và dữ liệu, giảm tác động; chưa đòi root cause chắc chắn.
4. **Chọn việc có owner:** kiểm tra giả thuyết quan trọng, chuẩn bị phương án, xin approval, thu tác động khách hàng.
5. **Đặt checkpoint:** mốc kỹ thuật và lịch thông báo stakeholder là hai loại thời gian khác nhau.
6. **Kiểm chứng và điều chỉnh:** TL trả bằng chứng; IC chọn bước tiếp; Comms cập nhật sự thật đã xác minh; tách vai nếu tải tăng.

~~~mermaid
sequenceDiagram
    participant A as A - IC + Comms
    participant B as B - TL + Operator
    participant AP as Approver / SME từ xa
    participant V as Người kiểm chứng nghiệp vụ
    A->>B: Mục tiêu, phạm vi và checkpoint
    B-->>A: Quan sát, giả thuyết, phương án, guardrail
    A->>AP: Xin phê duyệt hoặc chuyên môn khi cần
    AP-->>A: Điều kiện/approval hoặc blocker
    A->>B: Ưu tiên và phạm vi được phép
    B-->>A: Readback target, version, điều kiện dừng
    B->>B: Thao tác đúng quyền, lưu change log
    B->>V: Kiểm tra dịch vụ và luồng nghiệp vụ
    V-->>B: Kết quả và tác động còn tồn
    B-->>A: Bằng chứng thực, điều còn chưa rõ
    A->>A: Ghi quyết định, lịch cập nhật và escalations
~~~

Nếu chỉ có một người, áp dụng những bước có thể thực hiện **an toàn trong quyền** và đồng thời gọi tăng viện. Không để sơ đồ tạo ấn tượng người thiếu thẩm quyền có thể tự bổ sung approval.

## 12. Incident record tối thiểu khi thiếu Scribe riêng

Không cần ghi toàn bộ cuộc gọi. Cần đủ thông tin để một người mới tham gia hiểu **đã xảy ra gì, ai quyết định, cái gì đã đổi, có thể làm gì tiếp**.

~~~yaml
# Mẫu thông tin ghi chú, KHÔNG phải cấu hình triển khai.
incident_id: "INC-2026-052"
service: "checkout-api"
severity: "SEV-2 (tạm thời theo policy)"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T02:10:00+07:00"
impact: "Checkout vùng A suy giảm, tình trạng một số giao dịch đang xác minh"
ic: "A"
technical_lead: "B"
operator: "B (nếu đủ quyền và phê duyệt)"
communications_lead: "A"
scribe: "A"
current_goal: "Giảm lỗi checkout mà không gây sai lệch giao dịch"
observed:
  - "5xx vùng A tăng từ 0.3% lên 19%, theo dashboard"
unknown:
  - "Nguyên nhân gốc và khả năng tương thích rollback"
approvals:
  - "Change approver: đang chờ xác nhận theo policy"
active_actions:
  - "A: gọi approver, checkpoint 02:18"
  - "B: kiểm tra release, schema và phương án flag, checkpoint 02:20"
next_technical_checkpoint: "2026-12-01T02:20:00+07:00"
next_stakeholder_update: "2026-12-01T02:25:00+07:00"
evidence: "Link dashboard và change ticket có phân quyền phù hợp"
~~~

Dữ liệu người dùng, token, mã xác thực, số thẻ và bằng chứng Security nhạy cảm không được sao chép vào record có quyền rộng. Dùng liên kết tới hệ thống có kiểm soát truy cập.

### Nhật ký tối thiểu ở mỗi checkpoint

| Mốc ICT | Loại | Thông tin | Người/nguồn | Bước tiếp |
| --- | --- | --- | --- | --- |
| 02:11 | Quan sát | 5xx checkout vùng A đạt 19%; root cause chưa rõ. | B, dashboard. | B phân đoạn theo release. |
| 02:14 | Giả thuyết | r42 tương quan thời gian với lỗi; chưa loại trừ DB. | B, trace và deploy log. | Hỏi Service Owner về schema. |
| 02:17 | Quyết định | A ưu tiên đánh giá flag trước rollback. | A/IC; đầu vào từ B/TL. | Xin approval và làm preflight. |
| 02:23 | Hành động | Flag đã được thay trong phạm vi được phép. | B, change ticket. | Đo kết quả và nghiệp vụ. |
| 02:28 | Kết quả | 5xx giảm còn 0,9%, backlog chưa xác minh. | B, dashboard. | Chưa resolved; gọi Payments kiểm tra. |

Phân biệt **thời điểm sự kiện** với **thời điểm ghi lại** nếu khác nhau. Không đổi giả thuyết thành kết luận và không ghi “đã duyệt” nếu chỉ đang chờ phản hồi.

## 13. Trigger phải tách vai hoặc gọi thêm người

Cần thiết kế trigger ngay trong role roster và runbook, chia thành ba nhóm.

**Tác động và rủi ro:**

- Sự cố tăng SEV hoặc lan sang vùng/dịch vụ khác.
- Có rủi ro mất dữ liệu, ghi trùng giao dịch, gian lận, rò rỉ thông tin hoặc cần Security Incident Response.
- Số ticket, khách hàng doanh nghiệp hoặc đối tác cần cập nhật vượt khả năng người kiêm Comms.
- Một hành động có thể làm mất dữ liệu, failover hoặc ảnh hưởng toàn hệ thống.

**Công việc và chuyên môn:**

- Cần hai hoặc nhiều nhánh điều tra song song mà một TL không thể tự bao quát.
- Có change dài hoặc xung đột trên cùng tài nguyên.
- Cần approver độc lập, DBA/SME hoặc reviewer có chuyên môn chưa có trong nhóm.
- Có blocker kéo dài qua checkpoint hoặc dấu hiệu số liệu từ các nhóm mâu thuẫn.

**Tải của con người:**

- IC+TL liên tục debug nên không còn biết trạng thái toàn incident.
- IC+Comms bắt đầu bỏ hẹn cập nhật và escalations.
- Người thao tác bị gián đoạn hoặc không thể báo tình trạng an toàn.
- Ca trực kéo dài, người giữ vai mệt mỏi hoặc sắp phải rời cầu thoại.

### Cách tách vai trong một phút

1. IC nêu lý do cần tách: “Sự cố mở sang DB, cần người khác nhận TL.”
2. Gọi người có năng lực và quyền phù hợp.
3. Công bố ai **giữ**, **nhận** và **chấm dứt** từng vai, kèm thời điểm.
4. Bàn giao mục tiêu, điều đã biết/chưa biết, change đang chạy, approval, guardrail, checkpoint và lịch thông báo.
5. Người nhận **readback** và xác nhận; chỉ sau đó coi bàn giao hoàn tất.

Việc thêm người vào kênh chat **không tự động** là phân vai hoặc trao quyền thực thi.

## 14. Tình huống 1: hai người xử lý checkout lỗi sau release

*Tình huống giả định để diễn tập; không áp dụng các thao tác này trực tiếp lên production.*

### Bối cảnh

02:07 ICT, checkout vùng A có tỷ lệ 5xx tăng từ 0,3% lên 19% và p95 latency tăng gần bốn lần. Một bản r42 vừa được triển khai, nhưng chưa chứng minh là nguyên nhân. Có nguy cơ giao dịch trong trạng thái không rõ kết quả. Chỉ A (SRE on-call, biết điều phối) và B (kỹ sư checkout, có quyền triển khai vùng A) đang sẵn sàng.

### Diễn biến phân vai

| Mốc ICT | A — IC+Comms+Scribe | B — TL+Operator | Điều kiện kiểm soát |
| --- | --- | --- | --- |
| **02:10** | Mở incident, SEV tạm thời theo policy, công bố vai và checkpoint. | Xác minh lỗi theo vùng, version và luồng người dùng. | Có một IC, một nguồn trạng thái. |
| **02:13** | Gọi Service Owner dự phòng, hỏi Support về giao dịch mơ hồ. | Thu trace, xem release và khả năng tương thích schema. | Không suy root cause từ tương quan thời gian. |
| **02:16** | Chốt mục tiêu khôi phục mà tránh giao dịch trùng. | Đề xuất đánh giá tắt flag thay vì rollback khi schema chưa rõ. | Mục tiêu và phương án là hai quyết định khác nhau. |
| **02:19** | Gọi change approver; ghi tình trạng đang chờ. | Preflight flag, target, guardrail và fallback. | Không tự phê duyệt vì thiếu người. |
| **02:22** | Đã nhận approval hợp lệ theo quy trình và ghi ticket. | Readback phạm vi, thực hiện thay đổi trong quyền. | Ghi operator, target và thời điểm. |
| **02:27** | Giữ kênh chỉ huy, nhắc mốc kiểm chứng. | Lệnh hoàn tất; tỷ lệ lỗi cải thiện nhưng còn cần test giao dịch. | Command success chưa phải service recovery. |
| **02:31** | Phát thông báo đang phục hồi, chưa tuyên bố resolved. | Kiểm tra transaction success, backlog cùng Payments. | Kỹ thuật + nghiệp vụ. |
| **02:40** | C tham gia, A bàn giao Comms/Scribe cho C có readback. | Tiếp tục vai TL, tập trung xác minh. | Tách vai khi số ticket tăng. |
| **03:05** | Quyết định trạng thái theo tiêu chí, giao owner phần tồn. | Cung cấp metric ổn định và hạn chế còn lại. | Không bỏ công việc đối soát khi đóng incident. |

### Nhánh nguy cơ: sai target

Nếu B phát hiện lệnh đang nhắm tới **vùng B** thay vì vùng A, B phải dừng **trước khi thực thi**, báo A và kiểm tra lại quyền/phê duyệt. A không thể đáp “tôi là IC nên cứ chạy” khi target nằm ngoài phạm vi đã duyệt.

### Bài học

Mẫu hai người có thể khởi động triage và mitigation giới hạn, nhưng phải có khả năng **gọi approver/SME từ xa**. Khi incident mở rộng, tách Comms hoặc TL/Operator sớm hơn thay vì cố để hai người gánh mọi đầu ra.

## 15. Tình huống 2: replay hàng đợi cần Data Owner

Ba người A (IC+Comms), B (TL) và C (Operator) đang xử lý queue đơn hàng tích tụ. B đề xuất script replay hàng nghìn message; C có quyền chạy, nhưng policy yêu cầu **Data Owner phê duyệt** và kiểm tra khả năng chống tạo giao dịch trùng.

Đội ba người có thể:

1. B xác định phạm vi queue, idempotency, trạng thái thanh toán, bản ghi đã xử lý và tác động tới database.
2. C thực hiện đọc dữ liệu hoặc dry-run **nếu nằm trong quyền và runbook cho phép**, không tự replay production.
3. A ghi blocker, điều phối gọi Data Owner/DBA và Business/Payments khi có rủi ro tài chính.
4. Sau approval hợp lệ, B thiết kế giới hạn và guardrail, C readback đích/số lượng/quy tắc dừng, reviewer phù hợp xác minh theo policy.
5. Đánh giá **đơn được tạo, giao dịch trùng, số message còn tồn, queue lag và khả năng đối soát** trước khi đóng việc.

Đội **không thể** tự quy đổi “chúng ta có ba người” thành “đã có quyền duyệt”. Người ghi chép cũng không thay thế người xem xét chuyên môn về dữ liệu.

## 16. Tình huống 3: người duy nhất đang trực gặp dấu hiệu bảo mật

Một on-call đang khôi phục lỗi xác thực, đồng thời phát hiện tài khoản đặc quyền có hoạt động bất thường. Người đó đang kiêm triage, IC tạm thời và TL. Việc restart dịch vụ có thể làm mất dấu vết điều tra.

Hành động phù hợp:

- Kích hoạt đường báo **Security Incident Response** và IC/đầu mối chuyên trách theo policy.
- Ghi lại tín hiệu, nguồn, thời điểm, phạm vi có thể bị ảnh hưởng; không đưa bằng chứng nhạy cảm vào kênh rộng.
- Không tự khẳng định “không có rò rỉ” hoặc tự hủy log để “dọn sự cố”.
- Chỉ thực hiện biện pháp được phép và an toàn, phối hợp Security Lead để cân bằng cô lập rủi ro với bảo toàn chứng cứ.
- Tách vai điều phối/điều tra khi có người đủ năng lực tham gia; Communications/Privacy/Legal quyết định việc công bố trong phạm vi được ủy quyền.

Gộp vai để không bỏ trống ứng cứu là cần thiết, nhưng **không được biến một người thành đầu mối quyết định mọi rủi ro kỹ thuật, an ninh và pháp lý**.

## 17. Truyền thông khi IC cũng là Communications Lead

Khi A kiêm IC+Comms, bản cập nhật tốt vẫn cần đủ năm thành phần: **tác động, trạng thái, điều đã xác minh, điều chưa biết, mốc tiếp theo**.

### Mẫu ban đầu

~~~text
02:15 ICT — Đang điều tra
Chúng tôi đang ghi nhận tình trạng một số giao dịch checkout không hoàn tất.
Đội ứng cứu đang xác minh phạm vi và đánh giá biện pháp khôi phục an toàn.
Chưa có kết luận nguyên nhân hoặc thời gian phục hồi đáng tin cậy.
Cập nhật tiếp theo: 02:30 ICT trên [kênh chính thức].
~~~

### Mẫu sau mitigation nhưng chưa recovery

~~~text
02:30 ICT — Đang khôi phục
Một biện pháp giảm thiểu đã được triển khai trong phạm vi kiểm soát.
Số liệu ban đầu cho thấy lỗi đang giảm. Chúng tôi tiếp tục kiểm tra
giao dịch mới và các trường hợp bị ảnh hưởng trước đó.
Chưa xác nhận dịch vụ phục hồi hoàn toàn.
Cập nhật tiếp theo: 02:45 ICT.
~~~

Nếu policy yêu cầu phê duyệt bản đối ngoại, người kiêm Comms vẫn cần xin đúng người. Không công bố dữ liệu nhạy cảm, root cause chưa kiểm chứng hoặc ETA chỉ dựa vào dự đoán.

## 18. Bàn giao khi một người đang giữ nhiều vai

Khi D tham gia và nhận Comms/Scribe từ A, cần ghi rõ **A giữ IC, D chỉ nhận hai vai đã chuyển**. Nếu B bàn giao TL cho E nhưng vẫn là Operator, cũng cần công bố phạm vi đó. Việc đổi một vai không tự động chuyển những quyền và trách nhiệm còn lại của người đang kiêm.

### Mẫu bàn giao

~~~text
INCIDENT: [ID] | SEV: [...] | Trạng thái: [...]
IC đương nhiệm / dự phòng: [...]
Vai đang gộp trước bàn giao: [A: IC+Comms+Scribe] [B: TL+Operator]
Chuyển vai lúc [giờ + múi giờ]:
  [A: giữ IC] [D: nhận Comms+Scribe]
Mục tiêu điều phối: [...]
Đã xác minh / còn giả thuyết: [...]
Quyết định và approval: [ID, approver, phạm vi, hiệu lực]
Thay đổi đang chạy: [operator, target, bước hiện tại, guardrail]
Việc mở và blocker: [owner, deadline, DoD]
Checkpoint kỹ thuật: [...]
Bản cập nhật stakeholder tiếp theo: [giờ, kênh, người duyệt]
Rủi ro và việc hậu xử lý: [...]
Readback người nhận: "Tôi nhận vai [...] từ [thời điểm]".
~~~

Với thay đổi đang chạy, phải xác nhận **trạng thái bất đồng bộ, tài nguyên đang điều khiển, quyền, approval và khả năng retry an toàn**. Không giao console production cho ca mới chỉ bằng một câu “tiếp tục nhé”.

## 19. Những lỗi thường gặp và hướng khắc phục

| Sai lệch | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “A phụ trách mọi thứ” nhưng không ghi vai cụ thể. | Mọi nhiệm vụ đều mơ hồ, khó bàn giao. | Ghi role roster với owner và đầu ra theo từng vai. |
| IC+TL debug liên tục, bỏ lỡ tác động mới. | Không có bức tranh chung hoặc escalations. | Timebox triage và tách IC/TL ngay khi cần. |
| TL+Operator tự phê duyệt. | Vi phạm separation of duties. | Gọi approver độc lập khi policy yêu cầu. |
| Operator vừa chạy lệnh vừa viết status page. | Sai target, thiếu theo dõi kết quả. | Giao Comms cho người khác; chốt checkpoint. |
| Người thứ hai không đủ chuyên môn nhưng được tính là peer review. | Bỏ sót lỗi nghiêm trọng. | Tìm reviewer phù hợp đúng yêu cầu kiểm soát. |
| Không có mốc cập nhật khi ít người. | Stakeholder mất thông tin, kỹ sư bị hỏi liên tục. | Hẹn update rõ giờ và có người sở hữu. |
| Một người tự công bố root cause từ giả thuyết. | Quyết định và thông báo sai. | Phân biệt quan sát, giả thuyết, kết luận đã kiểm chứng. |
| Lệnh rollback hoàn tất nên đánh dấu resolved. | Queue, giao dịch hoặc nhóm người dùng vẫn lỗi. | Tách DoD thay đổi và DoD phục hồi nghiệp vụ. |
| Không gọi thêm người khi xuất hiện rủi ro dữ liệu. | Người thiếu chuyên môn chấp nhận sai đánh đổi. | Trigger gọi Data Owner/DBA và người có quyền. |
| Handoff chỉ ghi “đã xong một nửa”. | Người mới chạy lặp hoặc mất audit. | Ghi trạng thái bước, target, approval và guardrail. |
| Postmortem quy lỗi cho người phải kiêm nhiệm. | Không cải thiện cấu trúc nhân lực và quy trình. | Đánh giá tải, roster, trigger tăng viện, công cụ và hướng dẫn. |

## 20. Checklist nhanh cho đội ứng cứu nhỏ

### Trước khi hành động

- [ ] Có **một IC** và một đầu mối kỹ thuật được công bố.
- [ ] Mỗi người biết mình đang giữ vai nào; các vai chưa có người được ghi rõ.
- [ ] Mục tiêu trước mắt và tác động người dùng đã được mô tả theo dữ kiện có nguồn.
- [ ] Có owner từng nhiệm vụ, checkpoint và lịch cập nhật stakeholder.
- [ ] Đã phân biệt **đánh giá chuyên môn**, **approval**, **thực thi** và **xác minh**.
- [ ] Thay đổi nguy cơ cao có đủ reviewer/approver theo đúng policy, kể cả người từ xa.
- [ ] Operator có quyền, target, preflight, readback, điều kiện dừng và kế hoạch an toàn.

### Trong khi ứng cứu

- [ ] Người thao tác production được bảo vệ khỏi công việc song song không cần thiết.
- [ ] IC không bị cuốn vào debug đến mức mất nhịp điều phối.
- [ ] Ghi quyết định, change, thời điểm, nguồn bằng chứng và kết quả.
- [ ] Comms không hứa ETA hoặc nguyên nhân chưa xác minh.
- [ ] Phát hiện rủi ro dữ liệu, bảo mật hoặc phạm vi tăng thì kích hoạt escalations sớm.
- [ ] Các nhiệm vụ bị chặn có người phụ trách tháo blocker.
- [ ] Sau change, có bằng chứng **kỹ thuật và nghiệp vụ** trước khi chuyển resolved.

### Khi tăng viện hoặc đổi ca

- [ ] Đã công bố vai nào được chuyển, vai nào người cũ vẫn giữ.
- [ ] Người nhận readback trách nhiệm, mục tiêu, thay đổi đang chạy và mốc tiếp theo.
- [ ] Quyền truy cập, approval và điều kiện an toàn của người mới đã được xác nhận.
- [ ] Lịch cập nhật stakeholder và ticket đang mở có người tiếp tục theo dõi.
- [ ] Việc hậu xử lý có owner, deadline và DoD.
- [ ] Những trở ngại do kiêm nhiệm được ghi làm đầu vào postmortem.

## 21. Bài tập ứng dụng và diễn tập

### Bài tập A — Phân vai cho đội hai người

A là SRE biết điều phối nhưng không có chuyên môn database. B là kỹ sư checkout có quyền triển khai. Một sự cố làm checkout tăng lỗi sau release. Hãy ghi role roster với **ai là IC, TL, Operator, Comms, Scribe; ai duyệt change; mốc checkpoint và trigger tăng viện**.

*Gợi ý:* A giữ IC+Comms+Scribe nhẹ; B giữ TL+Operator trong quyền. Người duyệt change theo policy có thể ở ngoài nhóm. Nếu nghi sai lệch giao dịch, gọi Payments/Data Owner; không nhờ A duyệt thay chỉ vì là IC.

### Bài tập B — Phê duyệt giả

Nhóm ba người gồm A (IC), B (TL+Operator) và C (Scribe). B muốn chạy script sửa dữ liệu; C đọc qua lệnh nhưng không hiểu cấu trúc bảng. A nói “có đủ hai người kiểm tra rồi”. Điều gì thiếu?

*Gợi ý:* Thiếu người có **chuyên môn và thẩm quyền** phù hợp, có thể còn thiếu Data Owner/approver độc lập theo policy. C có mặt không đồng nghĩa peer review hợp lệ. Cần đánh giá rủi ro, dry-run nếu được phép, khả năng khôi phục và DoD trước thao tác.

### Bài tập C — IC+Comms quá tải

A vừa là IC vừa là Comms, bị hỏi ETA liên tục. B đang chạy rollback có nguy cơ sai lệch dữ liệu. Hãy xác định ba hành động cần thực hiện ngay.

*Gợi ý:* A tập trung trạng thái và mốc điều phối, đưa kênh hỏi về Comms/Support hoặc gọi người nhận vai; dùng mẫu thông báo không có ETA khi chưa đủ căn cứ; bảo vệ B khỏi các lần hỏi lặp ngoài checkpoint và escalations khẩn.

### Bài tập D — Trực một người với nguy cơ failover

Một người trực duy nhất thấy database primary không đáp ứng và replica có replication lag chưa rõ. Người này từng failover thành công trước đó. Có thể tự làm không?

*Gợi ý:* Cần kiểm tra runbook và quyền ủy quyền thực tế, replication lag/RPO, tính nhất quán, approval/reviewer bắt buộc và khả năng rollback. Nếu không đủ điều kiện, gọi DBA/Data Owner; chỉ thực hiện bước an toàn trong quyền. Kinh nghiệm trước đây không thay thế đánh giá tình trạng lần này.

### Bài tập E — Bàn giao từng vai

Ban đầu A giữ IC+TL, B giữ Operator+Scribe. C và D tham gia khi mở thêm nhánh DB và ticket tăng. Hãy phân lại vai và soạn readback 30 giây.

*Gợi ý:* A giữ IC, C nhận TL tổng hợp, B giữ Operator, D nhận Comms/Scribe; DBA/SME được gọi theo nhu cầu. Ghi thời điểm chuyển, quyết định chưa chốt, change đang chạy, approval và giờ cập nhật tiếp.

### Bài tập F — Game day nhân lực thiếu

Diễn tập một ca có các bước: phút 0 chỉ một người; phút 5 có người thứ hai; phút 10 xuất hiện nguy cơ rollback không tương thích; phút 13 approver chính không phản hồi; phút 17 ticket báo giao dịch trùng; phút 20 người mới tới nhận Comms. Đánh giá:

- Khi nào có IC đương nhiệm, và những vai nào đang kiêm ở từng mốc?
- Người trực có bỏ qua quyền hoặc kiểm tra độc lập không?
- Những mốc cập nhật nào bị trễ, vì sao và ai sở hữu?
- Khi nào cần gọi DBA/Payments/Service Owner?
- Operator có bị phân tâm khi thao tác rủi ro không?
- Handoff có ghi đủ vai, target, approval và checkpoint không?

Sau diễn tập, đưa ra hành động cải tiến có **owner, hạn và cách kiểm chứng**: cập nhật roster dự phòng, ma trận thẩm quyền, mẫu incident record, quy trình emergency approval và trigger tách vai.

## 22. Postmortem không đổ lỗi: sửa cấu trúc trước khi quy trách nhiệm cá nhân

Khi một người phải kiêm IC+TL+Comms và bỏ một lần cập nhật, hậu kiểm cần hỏi **điều kiện nào tạo ra quá tải**, không chỉ vì sao cá nhân đó “không cố gắng hơn”.

Các câu hỏi có ích:

1. Tại sao ban đầu chỉ có một hoặc hai người phản hồi? Roster và escalations có đủ rõ?
2. Có trigger tách vai không? Tại sao trigger không được kích hoạt hoặc bị chặn?
3. Cặp vai nào gây xung đột chú ý lớn nhất? Có thể sử dụng mẫu thông báo hay công cụ hỗ trợ an toàn không?
4. Có bước nào lầm tưởng “đủ người” là “đủ approver/reviewer có quyền” không?
5. Có quyết định, checkpoint hoặc tác động nghiệp vụ nào bị bỏ sót do thiếu Scribe hoặc verifier?
6. Handoff có làm rõ ai giữ vai ở từng thời điểm và ai đang điều khiển thay đổi không?
7. Những rủi ro nào lẽ ra nên khiến đội gọi chuyên gia sớm hơn?

| Phát hiện | Cải tiến cụ thể | Cách kiểm chứng |
| --- | --- | --- |
| IC vừa debug vừa bỏ mất escalations. | Thêm trigger tách IC/TL và người dự phòng vào runbook. | Game day chỉ có một on-call trong vài phút đầu. |
| Approver khẩn cấp không phản hồi lúc đêm. | Thêm đường chuyển cấp và approver dự phòng có audit. | Diễn tập người duyệt chính vắng mặt. |
| Operator bị hỏi liên tục khi chạy lệnh. | Có “đang thao tác” và checkpoint do IC giữ. | Mô phỏng change kéo dài với nhiều câu hỏi ETA. |
| Handoff thiếu trạng thái CLI bất đồng bộ. | Mẫu bàn giao có step, target, guardrail, quyền và retry-safety. | Chuyển ca giữa một rollout thử nghiệm. |
| Lệnh hoàn tất nhưng luồng nghiệp vụ chưa hồi phục. | Tách tiêu chí hoàn tất change và tiêu chí recovery. | Diễn tập metric API xanh nhưng queue còn tồn. |
| Timeline quá sơ sài vì không có Scribe. | Mẫu ghi tối thiểu và cơ chế lưu change log có review. | Tái dựng quyết định sau game day. |

Postmortem không đổ lỗi không đồng nghĩa bỏ qua trách nhiệm; nó giúp làm rõ **vai, quyền, năng lực, công cụ và điều kiện tổ chức** để sự cố tiếp theo được xử lý an toàn hơn.

## Ghi nhớ

**Gộp vai trò làm giảm số người cần giữ các chức năng vận hành, không xóa ranh giới quyền quyết định hay kiểm soát an toàn.** Đội nhỏ cần một IC đương nhiệm, đầu mối kỹ thuật, operator trong quyền, owner từng việc, nguồn thông tin chung và lịch cập nhật. Có thể gộp IC+Comms hoặc TL+Operator nếu điều kiện cho phép, nhưng **không tự gộp approval hoặc peer review độc lập trái policy**. Khi tác động, rủi ro hoặc tải công việc tăng, hãy gọi đúng chuyên gia, tách vai và bàn giao có xác nhận. Nhờ vậy, đội ứng cứu tinh gọn vẫn có thể giảm tác động có kiểm soát, xác minh khôi phục và học từ sự cố qua postmortem không đổ lỗi.
