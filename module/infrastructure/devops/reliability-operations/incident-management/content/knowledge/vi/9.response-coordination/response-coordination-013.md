# Bàn giao đầy đủ trạng thái, quyết định và rủi ro khi thay người

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vì sao **bàn giao trong sự cố (incident handoff)** là một **chuyển giao trách nhiệm có kiểm chứng**, không chỉ gửi bản tóm tắt hoặc nhắc tên người kế nhiệm trong chat.
2. Chuẩn bị **gói bàn giao** chứa trạng thái dịch vụ và tác động người dùng, quyết định còn hiệu lực, nhiệm vụ và hành động production đang chạy, giả thuyết, blocker, rủi ro, guardrail, kế hoạch khôi phục và các mốc truyền thông.
3. Phân biệt **trạng thái đã xác minh**, kết luận ước lượng, giả thuyết và **khoảng trống thông tin**; chuyển giao dữ liệu có timestamp, phạm vi, bằng chứng và mức độ tin cậy.
4. Thực hiện quy trình **đề xuất người nhận → kiểm tra năng lực/quyền → ACK → chốt thời điểm hiệu lực → cập nhật nguồn trạng thái → kiểm tra sau bàn giao**, đặc biệt với vai trò Incident Commander (IC), Operations, Investigation và Communications.
5. Bảo đảm **chỉ một đầu mối được phép điều phối một hành động production xung đột** và kiểm chứng trạng thái job từ nguồn có thẩm quyền trước khi đổi executor hoặc retry sau timeout.
6. Xử lý tình huống người cũ không còn liên lạc, người mới chưa ACK, thay ca gấp, công cụ điều phối lỗi, sự cố song song hoặc kênh có dữ liệu nhạy cảm.
7. Dùng mẫu bàn giao, checklist và bài diễn tập để duy trì khả năng ứng phó an toàn qua nhiều ca, đồng thời lưu dấu vết cho postmortem không đổ lỗi.

Bài thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**: quản lý sự cố dịch vụ từ phát hiện và phân cấp mức ảnh hưởng đến tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, hậu kiểm không đổ lỗi, cải tiến runbook và diễn tập. Chủ đề ở đây là **cách giữ mạch chỉ huy, thông tin và an toàn khi có thay đổi con người**, không phải quy trình nhân sự thông thường.

> **Nguyên tắc cốt lõi:** Bàn giao hoàn tất khi **người nhận có đủ ngữ cảnh và quyền phù hợp, đã xác nhận nhận trách nhiệm, và mọi người biết từ khi nào sự thay đổi có hiệu lực**. Một tin nhắn “@người-mới xử lý tiếp nhé” không xác nhận các điều kiện đó. Nếu người cũ không còn khả dụng, phải kích hoạt **đường dự phòng có thẩm quyền** thay vì giả định trách nhiệm tự động chuyển.

Các tên trạng thái, mẫu giờ và incident ID trong bài là ví dụ đào tạo; quy định về quyền phê duyệt, mức độ nghiêm trọng, yêu cầu thông báo và thời gian ca trực phải theo **chính sách của tổ chức đang vận hành**.

---

## 1. Tại sao thay người là thời điểm có rủi ro cao?

Trong một incident, kiến thức quan trọng thường không nằm ở một tài liệu duy nhất. Ops biết có một lệnh vừa chạy, Investigation biết giả thuyết nào đã bị bác bỏ, Comms biết thông điệp nào đang chờ phê duyệt, còn IC nhớ vì sao một phương án đã bị đánh dấu NO-GO.

Khi một trong những người đó rời vai trò, đội ngũ có thể mất:

- **Bức tranh hiện tại:** không biết chức năng nào còn lỗi, vùng nào đã cải thiện và số liệu mới nhất có còn đáng tin hay không.
- **Bối cảnh quyết định:** thấy quyết định “không replay” nhưng không biết rủi ro ghi trùng giao dịch phía sau.
- **Trạng thái hành động:** terminal báo timeout nhưng thay đổi production phía server có thể đã được nhận và còn chạy.
- **Giới hạn an toàn:** người mới không biết điều kiện dừng, lượng traffic tối đa, quyền được cấp hoặc nơi lưu chứng cứ nhạy cảm.
- **Quyền chịu trách nhiệm:** hai người cùng nghĩ mình có thể thao tác, hoặc cả hai đều cho rằng người kia đã nhận việc.
- **Cam kết thông tin:** bỏ lỡ lịch cập nhật khách hàng, stakeholder hoặc owner của một task P0.
- **Khả năng truy vết:** không còn ai biết vì sao dùng một workaround tạm và khi nào phải đảo lại.

### 1.1. Một cuộc chuyển ca tưởng như đơn giản

Giả sử lúc **09:56 ICT**, Ops-a đang theo dõi một thay đổi routing để giảm lỗi Checkout API. Ca Ops-a kết thúc lúc 10:00; Ops-b vừa vào và được gửi:

```text
@ops-b: Giờ tới lượt bạn nhé. Đã chuyển traffic, đang ổn hơn.
```

Thông điệp này còn thiếu ít nhất bảy điều: phạm vi nào đã chuyển; job đã thực sự hoàn tất chưa; ai có quyền đổi route tiếp; chỉ số cải thiện từ nguồn và cửa sổ nào; điều kiện dừng/đảo ngược là gì; dữ liệu giao dịch còn rủi ro không; ai chịu trách nhiệm kể từ thời điểm nào.

Nếu Ops-b nhầm “đang ổn hơn” là “đã phục hồi”, người mới có thể dừng giám sát backlog hoặc chạy lại một lệnh vừa timeout. Kết quả có thể làm xấu thêm sự cố.

**Bài học:** bàn giao phải truyền **trạng thái có chứng cứ + quyết định có lý do + rủi ro cần bảo vệ + trách nhiệm có hiệu lực**, không chỉ diễn biến tóm tắt.

## 2. Khi nào phải bàn giao và ai quyết định?

Bàn giao có thể xảy ra vì hết ca, bổ sung chuyên gia, thay IC khi severity tăng, người cũ quá tải, cần người có quyền production, thay kênh liên lạc hoặc chuyển việc giữa hai incident.

### 2.1. Các tình huống thường gặp

| Tình huống | Nguy cơ chính | Hình thức bàn giao nên dùng |
| --- | --- | --- |
| **Thay ca có kế hoạch** | Thiếu ngữ cảnh và bỏ mốc báo | Gói bàn giao bằng văn bản; trao đổi ngắn cho các quyết định rủi ro; người nhận ACK. |
| **Thay Incident Commander** | Khoảng trống chỉ huy hoặc quyết định mâu thuẫn | IC mới kiểm tra SITREP, các quyết định còn hiệu lực, owner, escalation và lịch Comms; công bố thời điểm chuyển chỉ huy. |
| **Thay Operations Lead/executor** | Hai người cùng sửa production hoặc không ai kiểm tra job | Kiểm tra trạng thái job/audit/revision, quyền, guardrail; bàn giao quyền điều phối thay đổi một cách rõ ràng. |
| **Bàn giao Investigation Lead/SME** | Mất giả thuyết đã bác bỏ, chạy lại phép thử có hại | Ghi giả thuyết, bằng chứng, độ chắc chắn, phép thử kế và điều cấm làm. |
| **Thay Communications Lead** | Gửi nhầm thông điệp hoặc bỏ lịch đã cam kết | Bàn giao bản đã gửi, bản chờ duyệt, quyền phát, đối tượng, mốc tiếp và trigger sửa thông tin. |
| **Rút một SME sang incident mới** | Task P0 cũ mất owner hoặc bỏ dở thao tác | Đánh giá WIP, chuyển đúng task, xác nhận người thay, bảo vệ các thay đổi đang chạy. |
| **Người cũ mất kết nối đột ngột** | Không thể lấy ACK bàn giao từ người cũ | Kích hoạt takeover/backup theo runbook; kiểm tra hệ thống và quyền để khôi phục một người điều phối hợp lệ. |
| **Incident chuyển sang monitoring** | Giải phóng người quá sớm, bỏ sót tái phát | Chuyển giao giám sát với tiêu chí phục hồi, trigger báo ngay và mốc kiểm tra. |

**Không phải mọi thay đổi người đều cần một cuộc họp lớn.** Với task read-only ít rủi ro, ghi chú và ACK có thể đủ. Với production change đang chạy hoặc chuyển chỉ huy của incident nghiêm trọng, trao đổi trực tiếp giữa đúng người có thể là điều kiện cần.

### 2.2. Phân biệt ba loại chuyển giao

- **Role handoff:** chuyển trách nhiệm điều phối của IC/Ops/Comms/Scribe.
- **Task handoff:** chuyển một công việc có đầu ra và thời hạn cụ thể, trong khi vai trò cấp trên giữ nguyên.
- **Authority handoff:** thay đổi ai được phép phê duyệt hoặc thao tác; cần tuân thủ quyền, chính sách truy cập và audit, không tự phát sinh từ tin nhắn.

Ví dụ Ops-b có thể **ACK nhận nhiệm vụ theo dõi** nhưng chưa có quyền **phê duyệt traffic shift tiếp theo**. Không gộp ba chuyển giao thành một câu “bạn nhận thay nhé”.

## 3. Mô hình dữ liệu tối thiểu: trạng thái, quyết định, rủi ro, công việc

Một gói bàn giao nên có bốn lớp dữ liệu:

| Lớp | Người nhận cần biết | Ví dụ câu hỏi |
| --- | --- | --- |
| **STATE / IMPACT** | Điều gì đang xảy ra với hệ thống và người dùng, theo bằng chứng nào? | Checkout còn lỗi ở vùng nào; dữ liệu mới nhất là lúc nào? |
| **DECISIONS / AUTHORITY** | Quyết định nào đang hiệu lực, ai phê duyệt, lý do, phạm vi và điều kiện chấm dứt? | Vì sao đang NO-GO replay; approval traffic shift có áp dụng vùng B không? |
| **RISKS / GUARDRAILS** | Điều gì chưa rõ, nguy cơ lớn nhất, thao tác nào bị cấm hoặc phải dừng? | Có nguy cơ ghi trùng không; khi nào phải hủy rollout? |
| **ACTIONS / OWNERSHIP** | Task nào đang chạy/chờ/bị chặn, ai đã ACK, việc tiếp, mốc và blocker? | Job đã xong chưa; ai nhận báo cáo callback trước 10:15? |

Có thể dùng một **handoff packet** duy nhất liên kết SITREP, action board, decision log, change log và các dashboard. Không cần sao chép toàn bộ dữ liệu thô vào một tin dài; quan trọng là **người nhận tìm được nguồn có thẩm quyền** và biết dữ kiện nào phải kiểm tra ngay.

### 3.1. Các mốc thời gian phải phân biệt

- `observed_at`: khi tín hiệu được quan sát; có thể khác thời điểm sự kiện xảy ra.
- `as_of`: bản tóm tắt phản ánh trạng thái tại mốc nào.
- `published_at`: khi thông điệp được phát hành thực sự.
- `job_started_at` / `job_finished_at`: trạng thái thao tác được chứng minh từ công cụ.
- `report_by`: chủ task phải báo lại khi nào.
- `next_sitrep_at` và `next_customer_update_at`: cam kết thông tin tiếp theo.
- `handoff_proposed_at`: lúc đề xuất chuyển trách nhiệm.
- `handoff_ack_at`: lúc người nhận xác nhận.
- `effective_at`: lúc người có thẩm quyền công bố trách nhiệm mới có hiệu lực.

Không đồng nhất `ack_at` với `effective_at`: một người có thể đọc và ACK thông tin lúc 09:56 nhưng chỉ tiếp nhận vai chính thức từ 10:00, sau khi kiểm tra job và quyền.

Trong môi trường đa múi giờ, dùng timestamp có offset hoặc UTC, ví dụ `2026-04-16T10:00:00+07:00`; đừng chỉ ghi “10 giờ” khi người nhận ở nơi khác. Mốc cập nhật tiếp **không phải ETA khôi phục**.

### 3.2. Gắn nhãn mức độ chắc chắn

| Nhãn | Có thể công bố điều gì? | Cảnh báo |
| --- | --- | --- |
| **CONFIRMED** | Bằng chứng đã kiểm tra trong phạm vi và thời gian xác định | Không suy từ một vùng/mẫu nhỏ thành toàn hệ thống. |
| **ESTIMATED** | Ước lượng có phương pháp, độ lệch và giới hạn | Ghi rõ request ≠ người dùng ≠ giao dịch. |
| **HYPOTHESIS** | Giả thuyết đang kiểm tra, bằng chứng ủng hộ/bác bỏ | Không ghi thành root cause đã xác minh. |
| **UNKNOWN** | Chưa đủ dữ kiện hoặc nguồn đo không khả dụng | Không thay bằng “không có lỗi”. |
| **PENDING_DECISION** | Có đề xuất nhưng người có quyền chưa chốt | Không nhầm thành APPROVED. |

**Bàn giao bất định là hành động đúng.** Người mới cần biết **chưa biết gì và phải kiểm tra như thế nào**, không phải nhận một bản tường thuật giả vờ mọi vấn đề đã rõ.

## 4. Phần STATE: truyền bức tranh người dùng và dịch vụ

Một SITREP dùng cho bàn giao phải ưu tiên tình trạng người dùng, không chỉ số liệu CPU hoặc tin nhắn “có vẻ ổn”.

### 4.1. Checklist STATE

- Incident ID chuẩn, severity/state chính thức theo nguồn có quyền.
- Thời điểm tuyên bố, nguồn phát hiện và thời gian tác động ước lượng nếu có.
- Dịch vụ/hành trình người dùng ảnh hưởng và phần còn hoạt động.
- Region, tenant, client, phiên bản, dependency hoặc đối tác liên quan.
- Xu hướng gần nhất: xấu đi, ổn định, cải thiện hay chưa đủ đo.
- Metric có nguồn, đơn vị, mẫu số và cửa sổ đo, ví dụ `Gateway 5xx = 5% request Checkout APAC trong 09:50–09:54 ICT`.
- Synthetic end-to-end và phản hồi CS/khách hàng, nếu có.
- Tình trạng dữ liệu: transaction, backlog, queue lag, replication, idempotency hoặc rủi ro an ninh có liên quan.
- Độ tin cậy nguồn đo, các vùng/nhóm chưa kiểm chứng.
- Tiêu chí recovery chưa đạt và việc cần xác minh tiếp.

Ví dụ bàn giao không nên viết: “Lỗi đã hết.” Thay bằng:

```text
[STATE] INC-20260416-0042 | as of 09:56 ICT
Severity/state: theo incident record, SEV-2 / VERIFYING.
Confirmed: Gateway Checkout APAC 5xx giảm ~16% (09:12–09:17)
           xuống ~5% (09:51–09:55), theo request metrics.
Still affected: Synthetic Checkout Singapore lỗi 1/5 lần trong mẫu gần nhất.
Unknown: Callback backlog và các client timeout đã commit chưa đối soát hết.
Telemetry gap: Metric pool B có độ trễ khoảng vài phút; không tự kết luận khỏe.
Recovery: CHƯA xác nhận; cần end-to-end, data integrity và stability window
          theo runbook trước khi thông báo resolved.
Sources: <incident-record> <gateway-metrics> <synthetic> <db-tasks>.
```

Số liệu và mốc trong bài đều là **kịch bản giả lập**. Không tự suy từ “5% request lỗi” thành “5% khách hàng bị ảnh hưởng”.

### 4.2. Nếu nguồn quan sát mâu thuẫn

Khi Gateway 5xx đã giảm nhưng synthetic Checkout thất bại, người cũ không được tổng hợp thành “đã hồi phục” để người mới khỏi lo. Ghi rõ:

```text
[CONFLICTING EVIDENCE] as of 09:56 ICT
Gateway 5xx cải thiện trong cửa sổ đo đã nêu.
Synthetic Checkout ở Singapore vẫn lỗi; hai nguồn đo các lớp khác nhau.
Chưa kết luận user journey phục hồi.
Verifier @ops-verifier (ACK) kiểm tra route/client và telemetry lag;
report_by 10:06 ICT. Báo ngay nếu phạm vi lỗi mở rộng.
```

Nếu monitoring bị mất, ghi `TELEMETRY DEGRADED` và owner khôi phục khả năng quan sát. **Không có dữ liệu không phải không có lỗi.**

## 5. Phần DECISIONS: chuyển đúng điều đã được chốt và lý do

Quyết định có thể bị hiểu sai khi chỉ ghi “rollback không được làm” hoặc “traffic shift đã duyệt”.

Mỗi quyết định quan trọng nên có:

1. **Decision ID** và liên kết nguồn có thẩm quyền.
2. **Vấn đề cần giải quyết** cùng lựa chọn đã cân nhắc.
3. **Kết luận hiện hành**: GO/NO-GO/DEFER, phạm vi và điều kiện.
4. **Bằng chứng và giả định** dùng khi quyết định.
5. **Người có quyền chốt** theo runbook/policy, thời điểm hiệu lực.
6. **Tác động tới các task**: việc nào phải dừng, việc nào có thể tiếp tục.
7. **Điều kiện xem lại hoặc hủy bỏ**, người cần tham gia.
8. **Quan hệ với quyết định trước**: có thay thế/supersede quyết định nào không?

### 5.1. Mẫu tóm tắt decision log khi bàn giao

| Quyết định | Kết luận | Lý do và phạm vi | Hiệu lực / điểm xem lại |
| --- | --- | --- | --- |
| `D-04` | GO traffic shift từng phần | Capacity pool B đủ trong phạm vi được duyệt, có guardrail; không phê duyệt chuyển toàn vùng | Đang VERIFYING; kiểm tra pool B và synthetic trước mở rộng. |
| `D-05` | NO-GO callback replay | Một số request timeout đã commit; idempotency chưa xác minh | Giữ BLOCKED đến khi DB/Payments đối soát và người có quyền chốt lại. |
| `D-06` | DEFER rollback Gateway | Pipeline/route change khác còn chạy; có nguy cơ xung đột | Chỉ xem lại sau xác minh job và revision. |
| `D-07` | Giữ severity hiện tại tạm thời | Dữ liệu ảnh hưởng chưa đủ cho đổi cấp; rủi ro transaction chưa đóng | IC đánh giá lại khi có kết quả DB hoặc tác động mới. |

**NO-GO và DEFER là thông tin quan trọng**, không phải “chưa có quyết định”. Người mới không được tự động mở lại thao tác chỉ vì không biết vì sao nó bị chặn.

### 5.2. Quyết định và approval không tự chuyển theo con người

Nếu Ops-a nhận approval để thao tác một resource trong phạm vi nhất định, Ops-b **không mặc nhiên có cùng quyền kỹ thuật hoặc quyền phê duyệt**, dù đã ACK bàn giao. Cần kiểm tra:

- Approval còn hiệu lực cho đúng hành động, phiên bản và phạm vi không?
- Approval có gắn vào executor, môi trường hay time window không?
- Người mới có đúng quyền kỹ thuật, được phép sử dụng workflow và có audit trail không?
- Có yêu cầu phê duyệt lại khi đổi người hoặc điều kiện hệ thống đổi không?

Bảo vệ quyền tối thiểu: **không chia sẻ secret, tài khoản hoặc token** trong bản bàn giao. Dẫn tới quy trình truy cập và người cấp quyền phù hợp.

## 6. Phần ACTIONS: bảo vệ công việc và thay đổi production đang chạy

Đây là phần phải kiểm chứng kỹ nhất khi chuyển Ops Lead hoặc executor. Một câu “Job đã chạy” có thể mang ít nhất bốn nghĩa: đã được gửi, đã được nhận, đang chạy, hoặc đã hoàn tất. Nếu công cụ trả timeout, không thể suy ra kết quả chỉ từ terminal của người cũ.

### 6.1. Trạng thái task và trạng thái thực thi không giống nhau

| Trạng thái | Điều đã biết | Việc người nhận phải làm |
| --- | --- | --- |
| `PROPOSED` | Có phương án nhưng chưa có approval | Xem guardrail, người có quyền, điều kiện GO. |
| `PENDING_APPROVAL` | Đã xin duyệt, chưa có GO hợp lệ | Không tự thực thi, theo dõi escalation. |
| `READY` | Đã đủ điều kiện để chuẩn bị theo runbook | Kiểm tra điều kiện mới trước khi thực hiện. |
| `EXECUTING` | Job/command đang chạy được nguồn có thẩm quyền xác nhận | Không retry hoặc chạy thay đổi xung đột; theo dõi job và điểm dừng. |
| `UNKNOWN_EXECUTION_STATE` | Client mất kết nối, chưa biết server có nhận lệnh không | Tra job/audit/revision phía server, giữ thay đổi xung đột BLOCKED. |
| `VERIFYING` | Thao tác có thể đã hoàn tất nhưng hiệu quả/rủi ro chưa được xác minh | Đo trước/sau, synthetic, dữ liệu, các guardrail. |
| `DONE` của task | Đầu ra cụ thể đã hoàn thành | Không suy ra toàn incident RESOLVED. |
| `BLOCKED` | Không được hoặc không thể thực hiện vì điều kiện rõ | Kiểm tra owner gỡ blocker, quyền và thời điểm xem lại. |

Tổ chức có thể dùng tên trạng thái khác; điểm quan trọng là **không đánh đồng trạng thái trong task board với trạng thái job hệ thống**.

### 6.2. Handoff một thay đổi production: những trường tối thiểu

- Action ID, incident ID, mục tiêu, resource ID và môi trường.
- Executor hiện tại, người điều phối thay đổi và người xác minh.
- Change approval: người duyệt, scope, hạn và đường dẫn.
- Thời điểm bắt đầu và **job ID/operation ID** nếu công cụ hỗ trợ.
- Revision/config version và tình trạng controller/GitOps/pipeline.
- Trạng thái từ nguồn có thẩm quyền, không chỉ lời nhớ của operator.
- Guardrail, điều kiện dừng/rollback, phương án an toàn khi không rõ state.
- Metric baseline và nguồn đo sau thao tác.
- Action khác đang chờ hoặc có thể xung đột.
- Ai được phép tiếp tục, từ thời điểm nào, mốc báo kết quả và người dự phòng.

### 6.3. Mẫu bàn giao Ops an toàn

```text
[OPS ACTION HANDOFF] INC-20260416-0042 | MIT-07 | as of 09:57 ICT
Change: Shift có giới hạn Checkout traffic route A -> pool B.
Approval: D-04, scope APAC subset; <approval-link>.
Old executor: @ops-a; proposed new executor/verifier: @ops-b.
Authoritative job: <job-MIT-07>, state = VERIFYING theo control plane.
Config revision: <revision-id>, đã đối chiếu với intended weight.
Other writers: GitOps/pipeline đã kiểm tra <link>; rollback Gateway đang BLOCKED.
Baseline: Gateway 5xx ~16%, synthetic Checkout lỗi (cửa sổ trước change).
Latest: Gateway 5xx ~5%; synthetic 1 vùng chưa đạt.
Guardrail: Không tăng thêm weight khi pool B thiếu headroom;
           không retry nếu trạng thái job chưa rõ; không replay callback.
Rollback: <approved-plan>, cần chốt theo quyền nếu safety gate thay đổi.
Pending: @db-oncall đối soát timeout/commit; report_by 10:12 ICT.
Receiver checks: job state, revision, quyền, baseline, guardrail và mốc.
Xin [ACK OPS MIT-07] sau kiểm tra; IC công bố thời điểm hiệu lực.
```

Nếu trạng thái job vẫn là `UNKNOWN_EXECUTION_STATE`, **không viết `VERIFYING` chỉ để dễ bàn giao**. Thay vào đó ghi chưa biết, xác định phép kiểm tra phía server, người chịu trách nhiệm tạm và chặn retry/xung đột.

### 6.4. Vì sao cần kiểm soát đồng thời?

Trong môi trường nhiều controller và người thao tác, đổi owner trên bảng **không khóa kỹ thuật** tài nguyên. Hai người có thể đồng thời patch Gateway, GitOps controller có thể khôi phục cấu hình cũ hoặc một script retry tiếp tục chạy.

Nguyên tắc thực hành:

1. Có **một change coordinator** cho tập resource xung đột.
2. Ghi action nào `ACTIVE` và action nào `BLOCKED`, có owner ACK.
3. Dùng cơ chế kỹ thuật nếu hệ thống hỗ trợ: phiên bản/CAS, pipeline serialization, lock/lease có bảo vệ, job ID và idempotency.
4. Trước khi đổi executor, **xác minh job cũ không còn thao tác nguy hiểm đang chạy** hoặc cơ chế takeover có kiểm soát.
5. Không coi terminal timeout = action thất bại; xác minh phía server.
6. Không tự chạy lại action có side effect dữ liệu khi chưa chứng minh an toàn retry.
7. Khi quyền điều phối chuyển, công bố thời điểm và kiểm tra khả năng writer cũ tiếp tục tác động.

Đối với thao tác tài chính, dữ liệu hoặc an ninh, quyền truy cập và cơ chế bảo vệ bắt buộc phải tuân theo playbook chuyên biệt.

## 7. Phần RISKS: chuyển cả những điều chưa giải quyết

Bàn giao tốt không chỉ kể “đã làm được gì” mà còn truyền **những điều nếu bị quên có thể khiến sự cố nặng hơn**.

### 7.1. Risk register gọn cho ca tiếp theo

| Rủi ro | Bằng chứng / độ chắc chắn | Guardrail | Owner / trigger |
| --- | --- | --- | --- |
| Client timeout nhưng transaction đã commit | Có trong mẫu đối soát; chưa suy ra toàn bộ giao dịch | Không replay khi chưa xác minh idempotency và được duyệt | DB/Payments; báo ngay nếu phát hiện ghi trùng. |
| Pool B có thể cạn capacity | Headroom còn hạn chế; metric bị trễ vài phút | Không mở rộng traffic shift trước kiểm tra capacity | Ops Verifier; báo khi saturation/latency vượt ngưỡng runbook. |
| Synthetic Checkout vẫn thất bại tại một vùng | Đã xác minh qua bộ test end-to-end | Không tuyên bố khôi phục toàn bộ | Ops/Service Owner; báo khi lỗi lan rộng. |
| Một approval có thể hết hiệu lực khi đổi người | Chưa đối chiếu phạm vi executor và thời gian | Không dùng approval cũ ngoài scope | Change coordinator; kiểm tra trước action mới. |
| Dữ kiện Security cần bảo toàn | Nhánh triage riêng, mức chi tiết hạn chế | Không xóa log hoặc chạy cleanup trên tài nguyên liên quan nếu chưa phối hợp | Security liaison; dùng kênh hạn chế. |

Rủi ro nên có **điều kiện kích hoạt hành động**, không chỉ nhãn “cao”. Ví dụ “Nếu synthetic Checkout thất bại trở lại, Ops báo IC ngay và xem lại traffic shift theo runbook” hữu ích hơn “nguy cơ tái phát”.

### 7.2. Những giả thuyết đã bác bỏ cũng đáng bàn giao

Nếu Investigation đã kiểm tra giả thuyết DNS không phù hợp với trace và bỏ qua, ghi lại:

```text
[INVESTIGATION HANDOFF][INV-04]
Confirmed: Route A có latency pool cao trong 09:14–09:19 ICT.
Hypothesis downgraded: DNS resolution là nguyên nhân trực tiếp;
                       trace trong mẫu không ủng hộ, chưa loại trừ mọi trường hợp.
Unknown: connection pool leak hay saturation do traffic mix.
Next discriminating test: so sánh pool metrics với revision và load window.
Guardrail: chỉ kiểm tra read-only; không restart pool khi MIT-07 đang VERIFYING.
Owner đề xuất: @gateway-sme-b | report_by: 10:15 ICT | evidence: <link>.
```

Nhờ vậy người kế nhiệm không phải **lặp lại thí nghiệm** hay diễn đạt “giả thuyết bị bác bỏ trong mẫu” thành “đã chắc chắn không phải DNS”.

### 7.3. Dữ liệu nhạy cảm không đi qua gói bàn giao rộng

Gói bàn giao chính chỉ nên nêu **ràng buộc điều phối**. Log chứa token, PII, dữ liệu giao dịch hoặc chứng cứ an ninh phải nằm trong nguồn có quyền phù hợp. Người mới cần được cấp truy cập theo nguyên tắc tối thiểu qua quy trình; không gửi secret dưới dạng văn bản “cho tiện bàn giao”.

## 8. Vai trò nào bàn giao những gì?

Một sự cố có thể thay một vai trò hoặc nhiều vai trò cùng lúc. Mỗi vai có một bộ thông tin đặc thù.

### 8.1. Bàn giao Incident Commander

**Mục tiêu:** bảo toàn sự thống nhất của quyết định, ưu tiên, trách nhiệm và truyền thông.

IC cũ cần bàn giao:

1. Incident ID, severity/state chính thức, thời điểm và bằng chứng tác động mới nhất.
2. **1–3 mục tiêu ứng phó trước mắt** và điều kiện thành công.
3. Các workstream Investigation, Mitigation, Communications, Security/Data nếu có, lead đã ACK.
4. Quyết định quan trọng, người có quyền chốt, hiệu lực và phương án đang bị NO-GO/DEFER.
5. Action queue, production changes đang chạy, blocker/escalation và tài nguyên dùng chung.
6. Guardrail lớn và tình huống phải báo ngay trước mốc SITREP.
7. Cam kết thông tin nội bộ/đối ngoại, owner và thời điểm tới.
8. Các điều chưa biết làm thay đổi severity hoặc phương án.
9. Nguồn trạng thái chuẩn, timeline, bản SITREP và backup.
10. Thời điểm chuyển chỉ huy, ai giữ quyền nếu IC kế nhiệm chưa ACK.

IC mới cần **đọc lại các điểm quyết định**, xác nhận quyền/khả năng điều phối và công bố một bản `[IC TRANSFER]`. Người nhận không tự thay severity hoặc cam kết khôi phục chỉ vì được bàn giao.

### 8.2. Bàn giao Operations Lead / executor

Ưu tiên trạng thái **job thực tế, target resource, approval, guardrail, change conflict, rollback plan và verifier**. Người nhận phải có quyền đúng scope và xác minh với hệ thống. Handoff này có thể cần một cuộc trao đổi trực tiếp ngắn và checklist thao tác trước khi đổi người thực hiện.

Nếu Ops-a đang thực thi hành động nguy hiểm, **không ép kết thúc bàn giao vào đúng giờ ca** bằng cách để một lệnh chạy vô chủ. IC cần bố trí takeover/handover an toàn theo quy định hoặc dừng hành động theo runbook khi được phép.

### 8.3. Bàn giao Investigation Lead và SME

Ưu tiên:

- Những phát hiện đã xác nhận và giới hạn dữ kiện.
- Danh sách giả thuyết đang mở, bị hạ độ tin cậy hoặc bác bỏ trong phạm vi test.
- Bằng chứng/log/traces và quyền truy cập cần có.
- Phép thử kế tiếp có thể **làm đổi GO/NO-GO**, đầu ra và mốc báo.
- Ràng buộc không được can thiệp production, không làm hỏng chứng cứ.
- Các câu hỏi cần phối hợp với Ops/DB/Security.
- Điều tra root cause sâu nào tạm hoãn cho giai đoạn sau khi đã giảm tác động.

### 8.4. Bàn giao Communications Lead

**Mục tiêu:** không sai trạng thái, không lỡ lời hứa và không phát hai phiên bản mâu thuẫn.

| Hạng mục | Người kế nhiệm phải xác nhận |
| --- | --- |
| **Đối tượng** | Nội bộ kỹ thuật, CS, lãnh đạo, đối tác, khách hàng; nhóm nào có lịch riêng. |
| **Bản đã phát** | Link, thời điểm thực phát, phạm vi và nội dung đã được phê duyệt. |
| **Bản đang soạn** | Draft nào chờ số liệu/duyệt, ai là approver; không tự phát bản cũ. |
| **Dữ kiện mới nhất** | SITREP `as_of` nào đang được dùng; có event update phá giả định cũ không. |
| **Cam kết** | `next_update_at` cho từng kênh, có múi giờ và người dự phòng. |
| **Quyền công bố** | Ai có quyền phát, kênh bảo mật, loại thông tin không được chia sẻ. |
| **Trigger báo ngay** | Severity đổi, ảnh hưởng lan rộng, rủi ro dữ liệu, khôi phục hoặc tái phát. |

Một bản cập nhật khẩn không tự xóa mốc thông tin định kỳ đã cam kết. Người nhận ca mới phải biết **deadline nào còn hiệu lực**.

### 8.5. Bàn giao Scribe / Timeline Keeper

Người nhận kiểm tra incident record, phiên bản SITREP, action board, decision log, backlog ghi chép và các tài liệu bảo mật được phân quyền. Nếu có ghi chú tạm trên bridge khi công cụ hỏng, cần phân biệt **thời gian sự kiện** với **thời điểm nhập bổ sung**. Không xóa quyết định cũ để timeline “gọn hơn”.

### 8.6. Bàn giao Security/Data hoặc sự cố có yêu cầu đặc thù

Bàn giao qua kênh có quyền phù hợp, với danh sách evidence, bảo toàn chứng cứ, chain of custody nếu policy yêu cầu, quyền xử lý, phạm vi truy cập và điều kiện phối hợp Ops. IC ở kênh chính chỉ cần biết guardrail và quyết định nào phải chờ, không cần được chia sẻ toàn bộ log nhạy cảm.

## 9. Quy trình bàn giao có xác nhận và thời điểm hiệu lực

Có thể mô hình hóa bàn giao thành **hai pha được kiểm soát**: (A) chuẩn bị và người nhận xác nhận khả năng, (B) chuyển trách nhiệm có hiệu lực và kiểm tra lại.

### 9.1. Pha A — Chuẩn bị và xác minh khả năng nhận

1. **Đề xuất thay người:** chỉ rõ vai trò/task, lý do, người cũ, người mới và mốc dự kiến.
2. **Chốt trạng thái tại `as_of`:** lấy SITREP, quyết định, action board, job state, lịch Comms và risk register từ nguồn chuẩn.
3. **Kiểm tra quyền/công cụ:** người mới có quyền xem dashboard, kênh, pipeline, incident tool, thông tin đã được phép, có khả năng nhận ca và không đang giữ nhiệm vụ xung đột.
4. **Duyệt gói bàn giao:** hỏi trực tiếp về các rủi ro sống còn: job nào đang chạy, điều gì tuyệt đối không làm, ai cần phê duyệt, mốc nào sắp đến.
5. **Người nhận ACK có nội dung:** xác nhận hiểu trách nhiệm, nguồn trạng thái, hạn báo và guardrail; có thể từ chối nếu không đủ quyền/thời gian.

Một ACK chỉ nói “OK” mà chưa biết job ID hoặc điều kiện dừng **không đủ** cho handoff thay đổi production rủi ro cao.

### 9.2. Pha B — Chuyển vai và xác minh

6. Người có trách nhiệm điều phối **công bố `effective_at`** và vai trò được chuyển, không để người khác tự suy ra.
7. Cập nhật incident record/task board/on-call ownership, các đường paging/nhắc việc liên quan theo policy.
8. Xác định **old owner không tiếp tục phát hành lệnh xung đột** kể từ khi quyền thực thi chuyển; kiểm tra automation/job đang chạy.
9. Người mới **xác nhận sau chuyển giao**: có quyền và khả năng giám sát; job state, dashboard, task, deadline và điều kiện báo khẩn khớp nguồn chuẩn.
10. Nếu phát hiện sai lệch, IC xử lý ngay: sửa ownership, kích hoạt backup, đưa action nguy hiểm về trạng thái chờ hoặc chuyển quyền theo quy trình được phép.

Chỉ lúc các bước thiết yếu hoàn tất mới coi bàn giao **COMPLETED**. Với thay đổi chỉ là nhiệm vụ read-only, kiểm tra có thể gọn; với executor production, phải kỹ hơn.

### 9.3. Sơ đồ vòng bàn giao

```mermaid
flowchart TD
    A["Phát sinh nhu cầu đổi người/ca"] --> B["Lấy SITREP, decision, risk, task và job state hiện hành"]
    B --> C["Đề xuất owner kế nhiệm và mốc chuyển"]
    C --> D{"Người mới có kỹ năng, quyền và khả năng nhận?"}
    D -- "Không" --> E["Gọi backup / escalation, bảo vệ trách nhiệm tạm"]
    E --> C
    D -- "Có" --> F["Người mới kiểm tra nguồn và ACK vai trò, guardrail, deadline"]
    F --> G{"Đã xác minh thao tác đang chạy và xung đột?"}
    G -- "Chưa" --> H["Giữ action BLOCKED, kiểm tra server-side job/audit/revision"]
    H --> G
    G -- "Rồi" --> I["IC/role được quyền công bố thời điểm hiệu lực"]
    I --> J["Cập nhật owner/kênh/pager/timeline; chặn writer cũ xung đột"]
    J --> K["Người mới kiểm tra sau bàn giao, phát hiện bất nhất?"]
    K -- "Có" --> L["Escalate, khôi phục nguồn trạng thái/điều phối hợp lệ"]
    L --> J
    K -- "Không" --> M["Handoff hoàn tất, tiếp tục SITREP và hành động"]
```

**Lưu ý:** Nếu người cũ mất liên lạc, không thể yêu cầu ACK từ họ. Đường takeover phải do người có quyền theo runbook điều phối; trước khi đổi executor, kiểm tra nguồn hệ thống và vô hiệu hóa hoặc cô lập writer cũ nếu quy trình cho phép. Không giả vờ đã có bàn giao hai bên.

### 9.4. Mẫu xác nhận của người nhận

```text
[ACK HANDOFF] INC-20260416-0042 | role=Operations Lead | 09:59 ICT
Tôi @ops-b nhận đề xuất vai Ops từ 10:00 ICT.
Đã xem SITREP as_of 09:56, action board, quyết định D-04/D-05 và risk register.
Đã kiểm tra MIT-07 job/revision tại nguồn có thẩm quyền;
trạng thái hiện tại VERIFYING, không có quyền replay callback.
Đã có quyền cần thiết để giám sát và thực hiện trong scope được cấp;
nếu muốn mở rộng traffic shift phải kiểm tra lại approval và safety gate.
Cam kết báo Ops trước 10:12 ICT; sẽ báo IC ngay nếu synthetic xấu đi,
pool B thiếu capacity hoặc phát hiện bất nhất dữ liệu.
Xin IC xác nhận giờ hiệu lực và cập nhật owner/đường nhắc việc.
```

Có thể thay định dạng bằng trường trong công cụ, nhưng ý nghĩa ACK phải đủ rõ để người khác kiểm chứng.

## 10. Gói bàn giao tổng thể: biểu mẫu dùng ngay

Mẫu dưới đây dành cho thay IC hoặc một role quan trọng trong incident đang ảnh hưởng người dùng. Khi chỉ thay một task nhỏ, dùng tập con cần thiết.

```text
[INCIDENT HANDOFF PACKET] INC-20260416-0042
Prepared: 2026-04-16T09:56:00+07:00 | as_of: 09:56 ICT
Transfer: Incident Commander @ic-a -> proposed @ic-b
Proposed effective_at: 10:00 ICT (CHƯA hiệu lực cho tới xác nhận)

1. CURRENT STATE / IMPACT
- Severity/state: theo record hiện hành SEV-2 / VERIFYING.
- Impact: Một phần Checkout APAC còn thất bại; chưa resolved.
- Trend: Gateway 5xx giảm ~16% -> ~5% (cửa sổ trong metrics link).
- Unknown: Synthetic 1 vùng chưa đạt; timeout/commit và backlog chưa đối soát.
- Sources: <incident> <metrics> <synthetic> <customer-signals>.

2. OBJECTIVES & ROLES
- O1: Xác minh checkout end-to-end @ops-verifier (ACK).
- O2: Xác minh transaction integrity @db-oncall (ACK).
- O3: Giữ CS update @comms-oncall (ACK).
- Ops @ops-b dự kiến nhận ca sau ACK; Scribe @scribe-a (ACK).

3. DECISIONS / AUTHORITY
- D-04 GO traffic shift từng phần, chỉ scope APAC subset; <approval>.
- D-05 NO-GO callback replay khi chưa chứng minh an toàn; <decision>.
- D-06 rollback Gateway đang DEFER chờ job/revision; <decision>.
- Severity chỉ đổi theo incident policy; không tự suy trạng thái.

4. IN-FLIGHT ACTIONS
- MIT-07 traffic shift: VERIFYING, job <id>, revision <id>.
- MIT-08 Gateway rollback: BLOCKED, chưa được phép chạy.
- Tool/controller status: <pipeline> <GitOps reconciliation>.

5. RISKS & GUARDRAILS
- Pool B headroom hạn chế: theo dõi synthetic/latency, không tăng weight tự phát.
- Transaction timeout có thể đã commit: không replay/sửa dữ liệu.
- Unknown metrics pool B lag; phải dùng thêm synthetic/nguồn độc lập.
- Trigger báo ngay: 5xx tăng lại, rủi ro data, job state bất thường.

6. BLOCKERS / ESCALATIONS
- INV-DB-03 chờ callback read access, @queue-oncall đang được gọi.
- ESC-07 approval mở rộng route: đang WAITING_ON_EVIDENCE, chưa GO.

7. NEXT ACTIONS / UPDATES
- Ops verification @ops-verifier report_by 10:12 ICT.
- DB reconciliation @db-oncall report_by 10:15 ICT.
- Next SITREP 10:10 ICT; Comms CS update trước 10:20 ICT.
- Recovery: cần user journey, backlog/data checks và stability window theo runbook.

8. EVIDENCE & BACKUPS
- SITREP <link>; action board <link>; decision log <link>.
- Change/audit/job <links>; monitoring <links>.
- IC backup <person>; Ops backup <person>; fallback channel <approved>.

9. ACCEPTANCE
- @ic-b kiểm tra nguồn, quyền, mốc và phản hồi [ACK IC HANDOFF].
- Sau ACK, người có quyền công bố effective_at + role update.
- Nếu chưa ACK: kích hoạt backup theo policy, không tuyên bố bàn giao xong.
```

**Một gói tốt có thể được đọc trong vài phút nhưng dẫn đến các bằng chứng chi tiết khi cần.** Đừng biến nó thành hàng trăm dòng log không phân loại, cũng đừng rút gọn đến mức mất guardrail và ownership.

## 11. Bàn giao theo nhịp mà không kéo cả đội vào cuộc họp

Cách bàn giao tùy mức rủi ro:

- **Task read-only thông thường:** owner cũ cập nhật task với evidence, next và `report_by`; người mới ACK, IC/lead xác nhận thay đổi.
- **Vai trò Comms:** dùng checklist bản đã gửi/chờ duyệt, mốc hẹn và người có quyền; trao đổi ngắn nếu có thông điệp nhạy cảm hoặc đang đến deadline.
- **IC đang điều phối nhiều nhóm:** nên có một cuộc chuyển giao ngắn giữa IC cũ/mới và Scribe, tập trung vào quyết định, rủi ro, nguồn lực và các mốc.
- **Ops với production action đang chạy:** trao đổi trực tiếp đúng người cùng change coordinator/verifier khi cần; xác minh job thực tế trước đổi quyền.

Một cuộc bàn giao tốt không phải “mọi người thuật lại toàn bộ timeline”. Người mới **đọc SITREP và action board trước**, sau đó hỏi về **các ngoại lệ và quyết định chưa thể suy từ tài liệu**. Người không có vai trò trong quyết định tiếp tục làm task đang ACK.

### 11.1. Mẫu agenda ngắn theo mục tiêu

```text
[HANDOFF SYNC] INC-20260416-0042 | IC @ic-a -> @ic-b
Cần: IC cũ/mới, Scribe; Ops Lead nếu có production action rủi ro.
Nguồn đọc trước: <current-SITREP> <decision-log> <action-board>.
Mục tiêu cuộc trao đổi:
1) Tác động và điều chưa biết quan trọng nhất.
2) Quyết định/guardrail còn hiệu lực; action đang chạy.
3) Blocker cần người mới chốt trong vòng tới.
4) Người/backup ACK và mốc Comms/SITREP còn hứa.
5) Đọc lại thời điểm hiệu lực; công bố transfer trên kênh chính.
Không yêu cầu cả nhóm Investigation/Ops tham gia nếu không cần quyết định.
```

**Timebox là công cụ tránh lan man, không phải lý do bỏ kiểm tra an toàn**. Nếu job đang ở trạng thái không rõ, phải giải quyết hoặc đặt guardrail/owner tạm thay vì kết thúc handoff chỉ vì hết thời gian.

## 12. Tình huống xuyên suốt: Checkout APAC, đổi IC và Ops trong lúc xác minh

Tình huống sau là **mô phỏng học tập**. Tên ID, mức severity, số liệu và giờ chỉ để luyện quy trình; không phải ngưỡng tiêu chuẩn hay hồ sơ sự cố thực.

### 12.1. Bối cảnh trước bàn giao

Một nền tảng thương mại điện tử có Checkout API, Gateway, Payments Service, Transaction DB và Callback Queue.

- **09:12 ICT:** `INC-20260416-0042` được tuyên bố do Checkout APAC tăng lỗi, severity tạm `SEV-2` theo policy giả định.
- **09:22:** DB phát hiện một số request timeout đã commit, chưa chứng minh có ghi trùng. IC ghi `D-05: NO-GO replay`.
- **09:30:** Ops được phê duyệt chuyển traffic từng phần khỏi pool A, scope giới hạn; `D-04` ghi guardrail không làm quá tải pool B.
- **09:38:** Metrics Gateway cải thiện nhưng synthetic Singapore còn lỗi; backlog chưa đối soát. Không tuyên bố recovery.
- **09:50:** Comms phát tình trạng “đang cải thiện và tiếp tục xác minh”, hứa cập nhật trước 10:20.
- **09:55:** Ops-a và IC-a chuẩn bị hết ca; Ops-b và IC-b được gọi thay.

### 12.2. Timeline bàn giao an toàn

| Mốc ICT | Hoạt động | Điều phải xác nhận |
| --- | --- | --- |
| **09:54** | Scribe chốt SITREP bản mới nhất và liên kết board/decision log | `as_of`, nguồn, trạng thái chưa rõ được đánh dấu. |
| **09:56** | Ops-a đưa `MIT-07` sang đề xuất handoff | Kiểm tra job/revision, approval D-04, controller, guardrail và verifier. |
| **09:57** | IC-a gửi handoff packet, đề xuất IC-b | Quyết định D-04/D-05, blocker DB, Comms deadline, người có quyền. |
| **09:58** | Ops-b kiểm tra control plane và metrics | Xác minh không có job route xung đột; kiểm tra quyền thao tác. |
| **09:59** | Ops-b và IC-b ACK với các giới hạn đã đọc | ACK không tự mở rộng approval hoặc khẳng định khôi phục. |
| **10:00** | Điều phối có quyền công bố role transfer | Mốc hiệu lực rõ; bảng owner/pager/timeline cập nhật. |
| **10:03** | IC-b kiểm tra tình hình sau nhận trách nhiệm | Các task P0 có owner, rủi ro dữ liệu vẫn được theo dõi. |
| **10:07** | Synthetic Singapore còn không ổn định | Không giải phóng task verification hoặc báo resolved. |
| **10:10** | IC-b phát SITREP theo mốc | Tác động, thay đổi mới, blocker và mốc tiếp có nguồn. |
| **10:12** | Ops-b báo kết quả kiểm tra routing | Giữ phạm vi D-04; không mở rộng nếu guardrail chưa đạt. |
| **10:15** | DB báo tiến độ đối soát | Cập nhật tính toàn vẹn và cần hỗ trợ queue nếu vẫn blocked. |
| **10:20** | Comms cập nhật theo cam kết | Chỉ nêu trạng thái đã kiểm chứng, không bịa ETA. |

Một mốc như `10:20` chỉ là **lịch cập nhật**, không có nghĩa Checkout sẽ hồi phục đúng lúc đó.

### 12.3. Trích đoạn hội thoại

```text
09:57 [IC HANDOFF PROPOSED] @ic-a
Đề xuất @ic-b nhận chỉ huy lúc 10:00 ICT.
SITREP <link>, decision log <link>, action board <link>.
D-04 chỉ cho traffic shift giới hạn; D-05 replay NO-GO.
Synthetic còn lỗi một vùng, DB đang đối soát timeout/commit.
Comms đã hứa update 10:20; chưa đủ điều kiện resolved.
Xin ACK sau khi xem evidence/owner và các mốc.

09:58 [OPS HANDOFF PROPOSED] @ops-a
MIT-07 ở VERIFYING, job <id>, config revision <id>.
Không còn lệnh route từ tôi sau effective transfer;
phải kiểm tra GitOps/controller trước thay đổi tiếp.
Guardrail pool B capacity và synthetic vẫn có hiệu lực.
@ops-b xin xác minh job/revision + ACK.

09:59 [ACK OPS HANDOFF] @ops-b
Đã xác minh job/revision và quyền. Tôi nhận giám sát MIT-07
từ 10:00 ICT; không suy D-04 cho phép mở rộng route.

09:59 [ACK IC HANDOFF] @ic-b
Đã đọc SITREP, D-04/D-05, các task P0, blocker và lịch Comms.
Tôi nhận IC từ 10:00 ICT, giữ guardrail không replay,
đánh giá lại khi synthetic hoặc dữ liệu đổi.

10:00 [ROLE TRANSFER CONFIRMED] @ic-a / Scribe
INC-20260416-0042: IC @ic-a -> @ic-b; Ops @ops-a -> @ops-b.
Hiệu lực 10:00 ICT. Bảng owner/pager và incident record đã cập nhật.
Mọi quyết định hiện hành giữ nguyên cho tới khi có quyết định mới có quyền.

10:03 [POST-HANDOFF CHECK] @ic-b
SITREP nguồn <link>; task Ops/DB/Comms đều có owner ACK.
MIT-07 VERIFYING; D-05 replay vẫn NO-GO.
Next SITREP 10:10; CS update 10:20 ICT.
Báo ngay nếu Checkout xấu đi hoặc rủi ro giao dịch tăng.
```

**Điểm quan trọng:** Người nhận không chỉ nhắn “đã nhận”. Họ **xác nhận những giới hạn sống còn**, điều kiện sản xuất và cam kết thông tin, rồi người có thẩm quyền công bố thay đổi vai trò.

### 12.4. Nếu Ops-a bị mất kết nối lúc 09:58?

Không thể nhận lời bàn giao cuối từ Ops-a. Giả sử console Ops-a timeout đúng lúc job đang áp dụng routing:

1. IC đánh dấu `MIT-07: UNKNOWN_EXECUTION_STATE` nếu nguồn chưa xác minh được.
2. Giữ rollback hoặc traffic shift mới ở trạng thái `BLOCKED`, không tự retry.
3. Gọi change coordinator và Ops backup đủ quyền; kiểm tra **server-side job, control plane, audit và revision**.
4. Theo chính sách, xác nhận executor cũ không còn quyền ghi gây xung đột hoặc dùng cơ chế takeover/fencing được hỗ trợ.
5. Người mới ACK vai và guardrail sau khi kiểm tra hiện trạng; IC/role có quyền công bố effective transfer.
6. Scribe ghi **mất kết nối và cơ chế takeover**, không dựng một ACK giả của Ops-a.
7. Nếu job vẫn chạy, bố trí người theo dõi và phương án dừng/đảo ngược theo runbook; không khởi chạy thêm action trùng.

Sự khác biệt nằm ở **nguồn xác minh**: từ lời thuật của người cũ chuyển sang trạng thái có thẩm quyền của hệ thống và quy trình dự phòng.

### 12.5. Nếu Comms đã gửi một bản tin lạc hậu?

Giả sử lúc 10:17, Comms-b định phát dự thảo từ 09:40 nói “Checkout gần hồi phục”, nhưng 10:15 Ops vừa xác minh lỗi tái phát. Quy trình đúng là:

- Đối chiếu bản draft với SITREP `as_of` mới nhất và event update.
- Dừng phiên bản không còn chính xác, báo IC/approver và cập nhật nội dung.
- Gửi bản tin đúng mốc hoặc công bố thay đổi lịch theo quy trình, **không dùng bản sai chỉ để đúng giờ**.
- Giữ lịch sử bản đã phát, giờ phát và quyết định sửa; không âm thầm xóa bản tin cũ.
- Nhắc lại rằng **thời điểm Comms hẹn không phải ETA khôi phục**.

## 13. Những trường hợp bàn giao khó

### 13.1. Người kế nhiệm chưa ACK

Một @mention không đảm bảo người được gọi có quyền và đang sẵn sàng. Nếu chưa ACK:

- Giữ trạng thái `HANDOFF_PROPOSED / PENDING_ACK`.
- Chủ trách nhiệm hiện hành hoặc vai trò tạm được chỉ định theo policy tiếp tục theo dõi.
- Gọi backup/escalation nếu mốc chuyển ca đến gần hoặc người cũ không thể tiếp tục.
- Không tự đổi executor production hoặc coi cả hai bên cùng có quyền.
- Bảo vệ deadline SITREP/Comms và các task P0 trong lúc giải quyết.

Nếu người cũ đã mất khả năng tiếp tục, đây là **sự cố về năng lực điều phối** cần takeover theo runbook, không phải lý do để im lặng.

### 13.2. Người nhận ACK nhưng thiếu quyền

Bàn giao chưa hoàn tất cho những nhiệm vụ cần quyền đó. Có thể để người nhận làm **đầu mối theo dõi/chuẩn bị** trong quyền hiện có, nhưng phải gọi người có quyền thực thi hoặc dùng emergency access hợp lệ. Không gửi secret/token hoặc dùng tài khoản chung để “vá” khoảng trống.

### 13.3. Hai người cùng nghĩ mình là IC hoặc executor

Cần giải quyết **split-brain ownership**:

- Công bố một record/vai trò có thẩm quyền và mốc hiệu lực.
- Xác định ai được quyền ra quyết định ngay trong thời gian tranh chấp theo policy.
- Chặn các action xung đột và xác minh job nào đang chạy.
- Cập nhật kênh, pager, bảng trách nhiệm và các nhánh liên quan.
- Ghi quyết định thay thế; không để hai chuỗi chỉ huy cùng phát GO khác nhau.

Một công cụ dùng shared lock có thể hỗ trợ chống ghi trùng nhưng **không thay thế quyền và trách nhiệm điều phối**.

### 13.4. Incident tiếp tục mở sau khi Ops chuyển sang monitoring

Khi lỗi bề mặt giảm, có thể thay đội Ops lớn bằng owner monitoring. Gói bàn giao phải có tiêu chí:

- Cửa sổ ổn định theo runbook.
- User journey/synthetic và dữ liệu đã kiểm chứng đến đâu.
- Backlog còn task nào, ai đối soát.
- Threshold/trigger tái phát và đường page lại.
- Khi nào chấm dứt workaround/traffic shift tạm, ai có quyền.
- Mốc truyền thông và người có quyền xác nhận resolved.

**Bàn giao sang monitoring không tự động là hạ severity hoặc xác nhận khôi phục.**

### 13.5. Sự cố mới xuất hiện khi đang bàn giao

Nếu `INC-B` mới xuất hiện và cần cùng Gateway SME, đừng rút người đang giữ `INC-A` ra giữa một job. Rà:

1. A đang có action/rủi ro nào không thể bỏ?
2. Có backup và handoff có ACK cho A chưa?
3. B là alert trùng, tác động mở rộng hay incident độc lập theo policy?
4. Hai kế hoạch có sửa chung resource/pool/controller không?
5. Ai có quyền phân bổ nguồn lực và thứ tự shared change?

Có thể bổ sung **cross-incident liaison** nhưng vẫn giữ incident ID, impact, timeline và mốc Comms riêng khi là hai sự cố. Không để “bàn giao người” biến thành “gộp lịch sử hai incident”.

### 13.6. Mất công cụ chat, incident-management hoặc paging

Nếu kênh chính không khả dụng, IC dùng **đường dự phòng được duyệt**, xác nhận người nhận ca qua kênh đó, duy trì nhật ký tạm có quyền phù hợp và ghi rõ khi nào quay lại nguồn chuẩn.

```text
[FALLBACK HANDOFF] INC-20260416-0042 | 10:00 ICT
Incident tool/chat đang không khả dụng; điều phối tạm qua <approved-bridge>.
IC tạm: @ic-b theo takeover policy, đã ACK qua bridge.
Scribe: @scribe-backup ghi timeline tạm tại <secure-location>.
Các action production mới xung đột giữ BLOCKED khi chưa rõ job state.
Next check: 10:10 ICT; Comms backup đã nhận lịch thông báo.
Khi công cụ phục hồi: nhập sự kiện với thời gian thực và thời gian nhập,
đồng bộ quyết định/owner, công bố kênh chính thức được khôi phục.
```

Không ghi “không có thay đổi” chỉ vì chat không có log. Sau khi đồng bộ lại, phân biệt sự kiện gốc và thao tác nhập bù.

### 13.7. Chuyển ca qua nhiều múi giờ

Ghi giờ đầy đủ với offset, ví dụ `2026-04-16T10:00:00+07:00`. Nếu nhóm Mỹ hoặc châu Âu nhận ca, chuyển múi giờ bằng công cụ chuẩn và **kiểm tra lại lịch Comms**. Không dùng “sáng mai”, “giờ địa phương” hoặc “10:00” không có offset khi trách nhiệm vượt vùng.

### 13.8. Sự cố liên quan bảo mật hoặc dữ liệu cá nhân

Gói bàn giao rộng chỉ chứa ràng buộc tác động: “không xóa log/tắt audit khi chưa được Security đồng ý”, “có nhánh triage hạn chế quyền”. Dữ liệu chi tiết, chain-of-custody, bằng chứng và nghĩa vụ thông báo phải chuyển qua kênh được ủy quyền. Không vì thay ca mà mở rộng quyền xem chứng cứ cho toàn bộ war room.

## 14. Sau bàn giao: kiểm chứng trách nhiệm và kết quả

Bàn giao không hoàn toàn kết thúc ngay khi phát `[ROLE UPDATE]`. Cần một bước **post-handoff verification** để phát hiện bất nhất:

| Kiểm tra | Cách xác minh | Nếu sai |
| --- | --- | --- |
| IC/lead mới biết bức tranh hiện hành | Người mới đọc lại impact, mục tiêu, rủi ro, next actions | Tạo SITREP mới, làm rõ nguồn hoặc gọi bàn giao bổ sung. |
| Owner task và pager đã đổi | Incident tool, task board và kênh trực có tên đúng | Sửa theo quyền và thông báo, tránh nhiệm vụ P0 không ai nhận. |
| Production change không bị bỏ vô chủ | Job/audit/revision, executor/verifier đã ACK | Giữ action khác BLOCKED, gọi change coordinator/backup. |
| Quyết định và approval còn đúng scope | Đối chiếu decision log và quyền người kế nhiệm | NO-GO thay đổi ngoài quyền; xin approval mới nếu cần. |
| Guardrail và trigger báo ngay còn được giám sát | Dashboard/synthetic, người theo dõi và đường page thử nếu policy cho phép | Giao owner có quyền hoặc escalation, không tuyên bố đã an toàn. |
| Cam kết Comms được bảo vệ | Bản đã phát, draft chờ duyệt, mốc kế và approver | Gọi backup trước deadline, không gửi bản stale. |
| Timeline ghi đúng thời điểm và trách nhiệm | Event log có chuyển vai, ACK, effective time và người xác nhận | Bổ sung minh bạch, không sửa/xóa lịch sử để che khoảng trống. |

Nếu không thể kiểm chứng một điều kiện quan trọng, **đánh dấu đúng trạng thái chưa rõ** và giao người theo dõi. Không dùng một dấu tick checklist để thay thế trạng thái production.

### 14.1. Định nghĩa hoàn thành bàn giao

Một handoff có thể coi là **hoàn thành kỹ thuật** khi:

- Người mới có khả năng/quyền phù hợp, đã ACK phạm vi vai trò.
- Chức danh/vai trò và mốc hiệu lực đã được công bố và cập nhật ở nguồn chuẩn.
- Không còn khoảng trống hoặc xung đột ownership trên task/action trọng yếu.
- Guardrail, decision và mốc thông báo quan trọng được chuyển giao.
- Trạng thái job rủi ro đã được kiểm chứng, hoặc có **owner tạm và kế hoạch an toàn rõ** nếu trạng thái vẫn chưa biết.
- Các bên liên quan biết kênh và người liên lạc mới.
- Timeline giữ chứng cứ và phương án escalation khi người kế nhiệm không đủ năng lực.

Một handoff hoàn thành **không có nghĩa** sự cố đã khôi phục, đã xác định root cause hay đã xuất bản postmortem.

## 15. Dữ liệu cấu trúc và tự động hóa hỗ trợ bàn giao

Hệ thống quản lý incident có thể tạo mẫu bàn giao, lấy trạng thái task, giữ lịch sử chuyển vai, nhắc deadline, liên kết job/approval. Nhưng không nên tự phát một lời **ACK**, tự duyệt change hoặc tự công bố recovered chỉ từ trạng thái `DONE` của một task.

### 15.1. Ví dụ YAML vận hành minh họa

Đoạn YAML sau **không phải metadata của bài học**, không phải schema chuẩn của mọi công cụ. Nó mô tả cách một record có thể giữ dữ kiện quan trọng.

```yaml
incident_id: INC-20260416-0042
handoff_id: HF-OPS-06
as_of: "2026-04-16T09:57:00+07:00"
handoff_type: role_and_action
status: PROPOSED
role: Operations Lead
outgoing_owner: ops-a
incoming_owner: ops-b
incoming_owner_ack: false
proposed_effective_at: "2026-04-16T10:00:00+07:00"
actual_effective_at: null
incident:
  severity: SEV-2
  state: VERIFYING
  impact_summary: "Một phần Checkout APAC chưa hoàn tất"
  impact_source: "<official-sitrep>"
  recovery_confirmed: false
decisions:
  - id: D-04
    outcome: "GO limited traffic shift"
    scope: "APAC subset"
    approval_url: "<approved-change-record>"
  - id: D-05
    outcome: "NO-GO callback replay pending data checks"
    decision_url: "<decision-log>"
in_flight_actions:
  - task_id: MIT-07
    action_state: VERIFYING
    job_url: "<control-plane-job>"
    configuration_revision: "<revision>"
    executor: ops-a
    verifier: ops-verifier
    conflicting_actions:
      - MIT-08
    guardrails:
      - "Không mở rộng traffic nếu pool B thiếu headroom"
      - "Không retry nếu execution state chưa rõ"
risks:
  - category: transaction_integrity
    confidence: "Unresolved"
    owner: db-oncall
    guardrail: "Không replay khi chưa đối soát/idempotency"
    report_by: "2026-04-16T10:15:00+07:00"
next_updates:
  command_sitrep_at: "2026-04-16T10:10:00+07:00"
  customer_support_at: "2026-04-16T10:20:00+07:00"
  communications_owner: comms-oncall
evidence:
  incident_record_url: "<incident>"
  action_board_url: "<tasks>"
  decision_log_url: "<decisions>"
  dashboard_url: "<metrics>"
  audit_log_url: "<change-audit>"
handoff_validation:
  receiver_read_sources: false
  receiver_verified_job_state: false
  receiver_verified_permissions: false
  transfer_announced: false
  post_handoff_check_complete: false
fallback:
  backup_owner: ops-backup
  escalation_channel: "<approved-channel>"
```

Ở trạng thái trên, **handoff chưa được hoàn tất**, vì `incoming_owner_ack: false` và `actual_effective_at: null`. Không được để bot thấy `proposed_effective_at` rồi tự động coi Ops-b đã nhận quyền.

### 15.2. Kiểm soát phiên bản và tránh thông điệp cũ

Một bản handoff có thể được sửa nhiều lần khi sự cố thay đổi. Công cụ nên lưu:

- `packet_version` hoặc thời điểm `as_of`.
- Người xác minh dữ kiện và bản decision log tương ứng.
- Thời điểm phê duyệt/ACK, phiên bản job/revision.
- Lịch sử thay owner và lý do sửa.
- Cơ chế ngăn bản cũ ghi đè bản mới; kiểm tra version nếu hệ thống hỗ trợ.
- Thông báo **event-driven** khi dữ kiện mới làm packet trở nên stale trước giờ bàn giao.

Nếu có AI hỗ trợ tóm tắt, bản sinh ra là **nháp cần người có trách nhiệm xác minh**: không được tự bịa owner/approval, suy hypothesis thành root cause, hoặc gộp thông điệp từ incident khác.

## 16. Đo chất lượng bàn giao và cải tiến không đổ lỗi

Không đánh giá bàn giao bằng “đã có bao nhiêu lời chào cuối ca”. Cần đo **tính liên tục, an toàn, khả năng hiểu đúng và thời gian khôi phục**.

| Thước đo / câu hỏi | Dùng để cải tiến | Tránh hiểu sai |
| --- | --- | --- |
| Tỷ lệ handoff có người nhận ACK và thời điểm hiệu lực | Độ rõ ownership và phân ca | ACK không thay việc kiểm tra quyền/job thực. |
| Tỷ lệ role/task trọng yếu không bị trống owner trong thời điểm chuyển | Khả năng dự phòng và takeover | Cần xem cả năng lực thực, không chỉ tên trên bảng. |
| Số action production bị retry/chạy xung đột sau bàn giao | Chất lượng kiểm soát đồng thời và job verification | Phân tích kỹ thuật/procedure, không đổ cho “người mới không cẩn thận”. |
| Tỷ lệ handoff có decision/guardrail còn hiệu lực | Khả năng giữ điều kiện an toàn | Cần kiểm tra chất lượng và tính mới của quyết định. |
| Số lần người mới phải hỏi lại thông tin đã ghi trong record | Tính dễ tìm của SITREP, board, timeline | Có thể do quyền truy cập hoặc bản tin khó đọc. |
| Số mốc Comms bị lỡ/sai thông tin ngay sau thay người | Chất lượng lịch, approval và backup | Đúng giờ nhưng nội dung stale cũng có vấn đề. |
| Độ trễ phát hiện xấu đi sau chuyển ca | Chất lượng monitoring/guardrail và đường page | Phân biệt thời điểm xảy ra và thời điểm phát hiện. |
| Tỷ lệ takeover khi người cũ mất kết nối có chứng cứ | Khả năng phục hồi điều phối khẩn | Không yêu cầu “ACK người cũ” bất khả thi. |
| Tỷ lệ follow-up từ bàn giao được đóng theo owner | Khả năng hoàn tất verification/postmortem | Không biến việc đóng ticket thành mục tiêu thay cho an toàn. |

### 16.1. Câu hỏi postmortem không đổ lỗi

- Vì sao người mới không biết một quyết định đã NO-GO? Decision log có dễ tìm không?
- Vì sao terminal timeout khiến hai operator cùng retry? Thiếu job ID hoặc bảo vệ kỹ thuật nào?
- Có chính sách rõ cho takeover khi người cũ không khả dụng không?
- Vai trò nào bị quá tải khiến người bàn giao không thể viết packet?
- Vì sao mốc cập nhật khách hàng bị bỏ sót: không có owner, lịch không hiển thị hay approval chậm?
- Cách ghi timestamp/version có làm lẫn trạng thái cũ và mới không?
- Có training hoặc diễn tập nào kiểm tra việc truyền guardrail và quyền, không chỉ chuyển tên trên bảng?
- Những cải tiến runbook, dashboard, backup, paging, action queue hoặc hạn chế quyền nào giúp lần sau an toàn hơn?

Ghi action items với owner, kết quả mong đợi và mốc kiểm tra. Không suy lỗi đạo đức cá nhân từ một handoff trục trặc khi hệ thống giao trách nhiệm hoặc công cụ không cung cấp nguồn trạng thái đáng tin.

## 17. Những phản mẫu cần tránh

| Phản mẫu | Hậu quả | Thay bằng |
| --- | --- | --- |
| “@người-mới nhận nhé” là đã bàn giao | Có thể người mới chưa online, thiếu quyền hoặc không hiểu rủi ro | Yêu cầu ACK phạm vi, kiểm tra nguồn và công bố hiệu lực. |
| Gửi một đoạn chat kể toàn bộ lịch sử từ đầu | Nhiều chữ nhưng thiếu trạng thái/điểm quyết định | Handoff packet tập trung trạng thái, decision, risk, action, next. |
| Chỉ báo metric đã xanh | Bỏ sót synthetic, backlog, dữ liệu và telemetry gap | Tóm tắt theo người dùng, chỉ số có phạm vi và điều chưa rõ. |
| Quên quyết định NO-GO | Người mới tự làm hành động nguy hiểm | Giữ decision log và guardrail trong packet. |
| Coi timeout của terminal là job thất bại | Retry trùng, hai writer thay đổi production | Kiểm tra job/audit/revision phía server, chặn xung đột. |
| Nghĩ đổi owner trên bảng sẽ ngăn script cũ chạy | Automation/old writer vẫn có thể ghi | Kiểm soát kỹ thuật, change coordination, xác minh quyền. |
| Chuyển hết người khỏi incident sau khi 5xx giảm | Task dữ liệu và recovery không ai xử lý | Giữ owner VERIFYING/MONITORING theo criteria. |
| ACK đồng nghĩa approval GO | Thao tác vượt quyền | Phân biệt nhận trách nhiệm, quyền kỹ thuật và quyết định có thẩm quyền. |
| Copy secret/log nhạy cảm vào packet | Lộ thông tin, sai quyền truy cập | Link tới nguồn có phân quyền và quy trình access. |
| Bàn giao Comms nhưng quên draft chờ duyệt | Tin sai hoặc lỡ deadline | Bàn giao bản đã phát/chờ duyệt, approver và lịch tiếp. |
| Hai IC cùng tuyên bố nhận vai | Quyết định mâu thuẫn, resource conflict | Công bố một effective time và nguồn authority rõ ràng. |
| Xóa sự kiện cũ khi ghi timeline | Không thể tái dựng quyết định | Lưu event thực, giờ ghi bù và lý do sửa. |
| Không bàn giao incident thứ hai đang tranh SME | Incident cũ/b mới mất owner | Cross-incident resource board, liaison và ACK từng task. |
| Giao người mới mà không xác minh sau chuyển | Hỏng pager/quyền hoặc dữ liệu stale không được phát hiện | Post-handoff verification và escalation nếu còn khoảng trống. |

## 18. Checklist bàn giao dùng ngay

**Trước khi đề xuất:**

- [ ] Incident ID, severity/state theo nguồn có thẩm quyền và `as_of` hiện hành.
- [ ] Impact người dùng, trend, vùng, cửa sổ đo và hạn chế telemetry đã rõ.
- [ ] Các mục tiêu P0, task có owner/ACK, blocker và `report_by`.
- [ ] Decision log GO/NO-GO/DEFER còn hiệu lực với authority, scope, bằng chứng.
- [ ] Action production đang chạy, job ID, revision, executor, verifier và conflict.
- [ ] Guardrail dữ liệu/an ninh/capacity và trigger báo ngay đã ghi.
- [ ] Mốc SITREP/Comms, thông điệp đã phát/chờ duyệt và backup đã rõ.
- [ ] Người kế nhiệm có kỹ năng/quyền/khả năng nhận, không đang giữ task xung đột.

**Trong lúc bàn giao:**

- [ ] Người mới xem các nguồn liên quan, hỏi lại bất định và quyết định quan trọng.
- [ ] Với thao tác production, đã kiểm tra server-side job/audit/revision.
- [ ] Không chia sẻ secret, không cấp quyền ngoài quy trình.
- [ ] Người mới ACK chính xác vai trò, scope, risk, next và deadline.
- [ ] Quyền phê duyệt và trách nhiệm executor được kiểm tra riêng.
- [ ] Có người/role có thẩm quyền chốt và công bố `effective_at`.
- [ ] Bảng owner, pager, task board và timeline được cập nhật.
- [ ] Nếu ACK/kiểm tra thất bại, kích hoạt backup/takeover, không tự ghi hoàn tất.

**Sau khi chuyển:**

- [ ] Người mới xác nhận trạng thái hiện hành và các task P0 vẫn có owner.
- [ ] Không có hai executor xung đột hoặc job unknown bị retry.
- [ ] Guardrail còn được quan sát, decision vẫn đúng phạm vi.
- [ ] Các lịch thông báo đã hứa tiếp tục có owner.
- [ ] Các nguồn dữ kiện mới sau packet đã được ghi/đối chiếu.
- [ ] Có trigger gọi lại người cũ/backup hoặc escalation khi sự cố xấu đi.
- [ ] Việc xác nhận recovery không bị nhầm với hoàn tất bàn giao.
- [ ] Dữ kiện handoff lưu đủ cho hậu kiểm không đổ lỗi và cải tiến runbook.

## 19. Bài tập thực hành và đáp án gợi ý

### Bài tập A — Từ một câu nói thành handoff packet

Ops-a gửi: “Đã chuyển traffic xong, lỗi giảm. Ops-b xử lý tiếp nhé.”

**Yêu cầu:** Viết lại gói handoff tối đa 15 dòng có incident/action ID, `as_of`, job/revision, bằng chứng before/after, approval, guardrail, việc chưa rõ, người nhận, `report_by` và yêu cầu ACK.

*Gợi ý đáp án:* Phải nêu job đã kết thúc theo control plane hay đang VERIFYING; 5xx giảm trong cửa sổ nào; synthetic/data còn lỗi không; traffic shift chỉ trong scope D-04; không replay; Ops-b phải kiểm tra job/quyền và ACK. Không viết “resolved” khi chưa đạt recovery criteria.

### Bài tập B — Người nhận chưa có quyền

Ops-b nhận ca đúng giờ và ACK, nhưng không truy cập được dashboard production, không có quyền xem change job. Ops-a đã rời cuộc gọi.

**Yêu cầu:** Có được ghi `HANDOFF_COMPLETED` không? Ai phải làm gì trước?

*Gợi ý đáp án:* Chưa hoàn tất bàn giao cho nhiệm vụ cần quyền/kiểm chứng đó. IC gọi người có quyền/backup hoặc kích hoạt đường truy cập khẩn hợp lệ; giữ owner tạm và chặn thao tác xung đột khi job chưa rõ. Người mới có thể hỗ trợ phần read-only trong quyền hiện có nhưng không được dùng tài khoản của người khác.

### Bài tập C — Quyết định NO-GO bị quên

Trong ca trước, IC ghi NO-GO callback replay vì có request timeout đã commit. Người mới thấy queue backlog tăng và đề xuất replay ngay.

**Yêu cầu:** Soạn một phản hồi của Scribe hoặc IC để bảo toàn quyết định và nêu điều kiện xem lại.

*Gợi ý đáp án:* Dẫn decision ID, bằng chứng timeout/commit, rủi ro ghi trùng và status NO-GO; giao DB/Payments kiểm tra idempotency và đối soát, yêu cầu approver hợp lệ nếu muốn đổi. Không xem queue depth giảm nhanh là lý do bỏ qua tính toàn vẹn dữ liệu.

### Bài tập D — Terminal timeout khi đổi executor

Ops-a khởi chạy traffic shift, terminal báo timeout. Ops-b đến nhận ca nhưng chưa biết job đã được server nhận hay chưa.

**Yêu cầu:** Đưa ra trình tự bàn giao an toàn và trạng thái cần ghi.

*Gợi ý đáp án:* Ghi `UNKNOWN_EXECUTION_STATE`, kiểm tra job ID/audit/revision/control plane và controller; giữ thay đổi xung đột BLOCKED, không retry mù. Người có quyền điều phối takeover, xác minh old writer/job, rồi Ops-b ACK scope/guardrail và nhận quyền theo effective time được công bố. Lưu timeline và phép đo trước/sau.

### Bài tập E — Comms đổi ca khi bản tin sắp gửi

Comms-a đã gửi CS lúc 09:30, hứa cập nhật tiếp 10:00. Lúc 09:52 có event mới làm tăng severity. Comms-b vào lúc 09:55, draft cũ ghi “sự cố đang ổn định”.

**Yêu cầu:** Nêu các việc cần bàn giao, xử lý bản draft và cam kết 10:00.

*Gợi ý đáp án:* Comms-b kiểm tra SITREP mới và sự kiện tăng severity, bỏ/sửa draft stale, xin phê duyệt lại theo policy; biết ai được phát và mốc 10:00. Bản tin mới cần tình trạng đã xác minh và next update, không biến severity chưa chốt hoặc root cause giả thuyết thành kết luận. Nếu không thể gửi đúng giờ, công bố đổi lịch theo quy trình, không im lặng.

### Bài tập F — IC cũ đột ngột mất liên lạc

Incident đang nghiêm trọng và IC-a không phản hồi pager trong lúc Ops chờ quyết định. IC-b là backup nhưng chưa từng tham gia kênh, Scribe có timeline đầy đủ.

**Yêu cầu:** Viết các bước takeover và thông điệp công bố IC mới.

*Gợi ý đáp án:* Kích hoạt đường backup theo incident policy; IC-b đọc SITREP, decision log, task board, risk/guardrail, mốc Comms; xác minh quyền và ACK. Người có thẩm quyền công bố IC hiệu lực, cập nhật incident tool/paging, chốt một chuỗi chỉ huy. Không bịa ACK của IC-a; các action vượt quyền vẫn phải xin approval phù hợp.

### Bài tập G — Hai incident tranh cùng người

Payments incident A đang VERIFYING transaction; Auth incident B mới xuất hiện và cần DBA duy nhất đang phục vụ A. B cũng muốn đổi shared Gateway.

**Yêu cầu:** Lập kế hoạch phân bổ nguồn lực và bàn giao một task.

*Gợi ý đáp án:* Đánh giá tác động/rủi ro A và B, giữ DBA cho kiểm chứng giao dịch trọng yếu nếu chưa có thay thế, tìm backup cho B hoặc trao đổi read-only có giới hạn. Cử cross-incident liaison/change coordinator cho Gateway, chặn thay đổi xung đột. Nếu chuyển người, người kế nhiệm A phải ACK, biết data guardrail/job status trước thời điểm hiệu lực; giữ timeline và Comms riêng.

### Bài tập H — Diễn tập bàn giao một incident có thay đổi đang chạy

Chia nhóm thành IC-a, IC-b, Ops-a, Ops-b, Investigation Lead, Comms, Scribe và Verifier. Người hướng dẫn cung cấp từng đợt dữ liệu:

1. Checkout APAC tăng lỗi, một traffic shift được phê duyệt trong phạm vi hẹp.
2. DB thấy một số client timeout đã commit, replay trở nên nguy hiểm.
3. Traffic shift chạy, terminal một người timeout; trạng thái control plane cần xác minh.
4. Ca trực sắp kết thúc, người mới chưa có đầy đủ quyền và một bản Comms sắp đến mốc.
5. Sau takeover, metrics Gateway cải thiện nhưng synthetic một vùng vẫn lỗi.

**Mỗi vòng**, người học phải:

- Ghi impact có nguồn, `as_of` và mức chắc chắn.
- Duy trì decision/approval, guardrail và điều kiện recovery.
- Xác minh job từ nguồn có thẩm quyền hoặc ghi UNKNOWN.
- Đề xuất người nhận, kiểm tra quyền/khả năng, yêu cầu ACK.
- Công bố effective transfer hoặc kích hoạt takeover theo policy.
- Cập nhật action board, SITREP, Comms deadline và timeline.
- Tạo một `[POST-HANDOFF CHECK]`, chỉ ra task nào tiếp tục và trigger báo ngay.
- Ghi một action item cải tiến runbook sau diễn tập.

Người quan sát đặt sáu câu hỏi: **Ai đang chỉ huy? Ai được thao tác production? Job thực tế đang ở trạng thái nào? Quyết định NO-GO nào còn hiệu lực? Rủi ro người dùng/dữ liệu nào chưa đóng? Ai cập nhật cho ai, vào mốc nào?** Nếu phải mở cuộc gọi để hỏi lại toàn bộ diễn biến, packet hoặc luồng sở hữu còn thiếu.

## 20. Câu hỏi ôn tập

1. Vì sao handoff là chuyển trách nhiệm có kiểm chứng chứ không chỉ thông báo?
2. `ACK`, `effective_at` và approval GO khác nhau thế nào?
3. Gói bàn giao tối thiểu có bốn lớp thông tin nào?
4. Tại sao phải ghi `as_of`, cửa sổ metric và điều chưa xác minh?
5. Khi một job báo timeout ở terminal, người mới phải làm gì trước retry?
6. Quyết định NO-GO hoặc DEFER có cần chuyển giao không, và vì sao?
7. Thay IC khác gì thay Investigation Lead hoặc Communications Lead?
8. Khi người nhận không có quyền truy cập, có thể xem bàn giao hoàn tất không?
9. Vì sao đổi owner trên bảng không tự ngăn old writer/GitOps controller thao tác?
10. Khi người cũ mất liên lạc, ai quyết định takeover và cần lưu dấu vết gì?
11. Khi nào cần trao đổi trực tiếp thay vì chỉ cập nhật bất đồng bộ?
12. Một sự cố mới xuất hiện giữa ca có thể làm rủi ro handoff tăng ra sao?
13. Bàn giao sang monitoring có tự động chứng minh recovered hoặc resolved không?
14. Làm sao Comms bảo đảm bản tin không stale ngay khi đổi ca?
15. Những dữ kiện nào giúp postmortem phân tích sự cố bàn giao theo hướng không đổ lỗi?

**Kết quả mong đợi:** Người học có thể lập và thực hiện **bàn giao đầy đủ trạng thái, quyết định và rủi ro**, giữ một nguồn sự thật rõ ràng, người có quyền và trách nhiệm đã ACK, công bố thời điểm hiệu lực và kiểm tra hành động production thực tế. Nhờ vậy, incident không bị mất chỉ huy hoặc giám sát khi đổi người; các guardrail, việc xác minh khôi phục và cam kết truyền thông tiếp tục được bảo vệ qua các ca, tạo nền tảng cho hậu kiểm và cải tiến runbook dài hạn.
