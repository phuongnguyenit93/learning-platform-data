# Quản lý sự cố mới xuất hiện trong khi đang xử lý sự cố hiện tại

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết một tín hiệu mới trong lúc đang ứng phó và **triage riêng tác động của tín hiệu đó**, thay vì mặc định đây là triệu chứng của sự cố đã mở.
2. Phân biệt **cảnh báo trùng**, **diễn biến mở rộng của cùng sự cố**, **sự cố có quan hệ nhân quả hoặc phụ thuộc**, và **sự cố độc lập diễn ra đồng thời**; bảo vệ lịch sử bằng incident ID và liên kết phù hợp.
3. Chọn cơ chế Incident Command cho hai hoặc nhiều sự cố: người chỉ huy, đầu mối liên lạc, kênh, bản tóm tắt, quyền quyết định và cơ chế escalation.
4. Phân bổ lại **người, thời gian, chuyên môn, quyền truy cập và tài nguyên hạ tầng dùng chung** theo ảnh hưởng thực tế, rủi ro và nhiệm vụ cần thực hiện; không giao hai việc khẩn toàn thời gian cho một người mà không có kế hoạch.
5. Phát hiện thay đổi production từ sự cố A có thể gây hại hoặc làm nhiễu điều tra của sự cố B, rồi áp dụng hàng đợi hành động, thứ tự thay đổi và kiểm soát đồng thời.
6. Giữ **truyền thông, timeline, trạng thái khôi phục và postmortem** nhất quán cho từng sự cố dù có một nguyên nhân chung hoặc một bộ phận chịu ảnh hưởng giống nhau.
7. Thực hành tình huống hai sự cố phát sinh gần nhau, xác minh mối liên hệ, bố trí owner đã ACK, đưa ra quyết định và bàn giao không làm đứt quãng việc ứng phó.

Bài thuộc chương **Điều phối ứng phó** trong năng lực **DEVOPS_INCIDENT_MANAGEMENT**: phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Phạm vi bài là **điều phối khi có một tình huống mới trong lúc tình huống cũ chưa khép lại**. Một số quy tắc severity, quyền phê duyệt, thời hạn liên lạc và tiêu chí gộp/tách sự cố phải tra chính sách nội bộ, không thể suy ra từ một ví dụ chung.

> **Nguyên tắc:** Một cảnh báo mới cần được **đánh giá theo tác động và rủi ro của chính nó**. Không tự gộp vào incident đang mở chỉ vì trùng thời gian, cũng không mở hàng loạt incident độc lập chỉ vì có nhiều alert. Quan trọng hơn, **không bỏ mặc việc đang chạy trên production** khi chuyển người sang xử lý tình huống mới.

## 1. Tình huống đặt ra

Lúc 09:10, Payments API ở APAC tăng timeout và checkout thất bại. Một Incident Commander (IC) đã tuyên bố `INC-20260416-0042`, Ops chuẩn bị chuyển traffic khỏi pool có lỗi, nhóm database đang kiểm tra rủi ro giao dịch ghi trùng và Communications Lead (Comms) đã hẹn cập nhật cho CS.

Lúc 09:22, dashboard lại báo lỗi đăng nhập tăng ở EU. On-call Auth Service cho rằng “hệ thống đang lỗi lớn, chắc chung nguyên nhân”. Một kỹ sư khác nghi đây là một rollout Auth riêng. Cùng lúc, người có quyền thay đổi Gateway đang phục vụ incident Payments.

Trong tình huống này, IC không nên chỉ chọn một trong hai phản xạ:

- **“Gộp hết vào incident Payments vì đang có phòng xử lý sẵn.”** Điều này có thể che khuất quyền sở hữu, severity, mốc khôi phục và tác động khách hàng của Auth.
- **“Mở incident Auth mới, gọi toàn bộ người cũ bỏ hết việc hiện tại.”** Điều này có thể để các production change dang dở hoặc bỏ rơi việc xác minh dữ liệu Payments.

Cách đúng là tạo **điểm triage có owner và thời hạn báo**, xác định ảnh hưởng riêng của tín hiệu mới, làm rõ mối quan hệ với sự cố cũ, rồi phân bổ điều phối và nguồn lực dựa trên rủi ro thực tế.

### 1.1. Những câu hỏi IC phải trả lời ngay

1. Tín hiệu mới có phải **tác động dịch vụ/người dùng đã được xác nhận**, hay chỉ là alert trùng/telemetry lỗi?
2. Có **cùng triệu chứng, cùng nhóm người dùng, cùng hành trình hoặc cùng cửa sổ** với incident hiện tại không?
3. Có bằng chứng về **phụ thuộc chung, thay đổi chung hoặc ảnh hưởng dây chuyền** chưa?
4. Nếu đây là sự cố mới, **ai đang giữ trách nhiệm triage**, ai có quyền tuyên bố và chốt severity?
5. Sự cố cũ có **thao tác production đang chạy, rủi ro dữ liệu hoặc mốc báo cáo gần đến** không?
6. Hai sự cố cần **cùng chuyên gia, quyền phê duyệt, pipeline, database, route hoặc capacity** không?
7. Nếu thiếu nguồn lực, **nhiệm vụ nào có nguy cơ cao nhất khi bị trì hoãn**?
8. Người dùng, CS, quản lý và nhóm kỹ thuật cần **nhận những thông điệp riêng nào**?

Một quyết định tốt cần có người chốt, bằng chứng, giới hạn và thời điểm xem lại; không phải kết luận nguyên nhân trong vài câu chat đầu.

## 2. Phân loại tín hiệu mới: alert trùng, diễn biến cùng sự cố hay incident khác?

Khi một sự cố đang mở, nhiều alert có thể cùng phát từ một lỗi gốc; ngược lại, hai lỗi độc lập cũng có thể xảy ra sát nhau. **Tương quan thời gian không chứng minh quan hệ nhân quả.**

### 2.1. Bốn loại cần phân biệt

| Phân loại | Dấu hiệu điển hình | Cách quản lý ban đầu |
| --- | --- | --- |
| **Duplicate signal** — tín hiệu trùng | Nhiều alert cùng service/triệu chứng/điểm đo, không có tác động mới | Liên kết alert về incident hiện hành; không tạo thêm command chain chỉ vì cùng cảnh báo lặp. |
| **Scope expansion / additional symptom** — cùng sự cố mở rộng | Lỗi đã biết lan sang vùng/endpoint mới và thuộc cùng hành trình hoặc failure mode đã được xác minh | Cập nhật impact, severity, workstream và Comms của incident hiện tại; xem cần thêm owner vùng mới không. |
| **Related but distinguishable incident** — sự cố liên quan nhưng cần theo dõi riêng | Dùng chung dependency hoặc một mitigation gây ra tác động mới; có mục tiêu, owner hoặc điều kiện khôi phục khác | Tạo/liên kết record theo policy, điều phối tài nguyên chung; không xóa ranh giới quyết định và timeline. |
| **Independent incident** — sự cố độc lập | Bằng chứng cho thấy thành phần, thay đổi hoặc hành trình khác; không có cơ sở chung dù cùng thời điểm | Mở kênh, IC, impact/severity, task board và Comms riêng theo runbook. |

Đây là **mô hình tư duy**, không phải trạng thái bắt buộc trong incident-management tool. Chính sách nội bộ có thể dùng `parent/child`, `related`, `duplicate`, `major incident` hoặc các cấu trúc khác. Dù dùng cấu trúc nào, cần duy trì truy vết cho từng phạm vi tác động và quyết định.

### 2.2. Ví dụ dễ nhầm

**Ví dụ A — Alert trùng:** Gateway checkout lỗi, sau đó metrics latency, error rate và synthetic cùng báo hỏng checkout trên đúng tuyến. Không nhất thiết có ba incident; các tín hiệu có thể là bằng chứng của cùng tình trạng.

**Ví dụ B — Cùng lỗi lan rộng:** Payments API APAC lỗi, sau đó EU thất bại do cùng dependency đang suy giảm được trace xác nhận. Tác động có thể được mở rộng trong cùng incident, đồng thời xem lại severity và lực lượng.

**Ví dụ C — Liên quan nhưng hậu quả khác:** Để xử lý Payments, Ops chuyển traffic sang cụm B; cụm B dùng chung quota với Auth và gây lỗi đăng nhập. Tác động Auth mới phát sinh do hành động liên quan Payments. Có thể cần record riêng để theo dõi khách hàng, quyền quyết định và recovery của Auth, hoặc một record hợp nhất với các workstream rõ theo policy.

**Ví dụ D — Sự cố độc lập:** Auth EU lỗi do một rollout Auth riêng, còn Payments APAC lỗi do pool thanh toán. Hai sự cố diễn ra cùng giờ nhưng không đủ căn cứ gộp.

### 2.3. Khi chưa biết nên gộp hay tách

Trong các phút đầu, **không cần chắc chắn root cause**. Cần tránh hai lỗi: mất dấu sự cố thứ hai và tạo quyết định trùng lặp.

Cách thực hành:

1. Ghi nhận **tín hiệu mới và owner triage** ngay trong nguồn điều phối.
2. Nếu điều kiện tuyên bố incident đã đạt theo policy, **tạo định danh có thể truy vết**, không chờ xác định quan hệ nhân quả.
3. Đánh dấu quan hệ **“chưa xác minh”**; liên kết bản ghi hoặc đặt liaison nếu cần, tránh tuyên bố “cùng nguyên nhân”.
4. Giao phép kiểm tra phân biệt giả thuyết: dependency map, trace, release/change history, region/route, thời gian lỗi và ảnh hưởng người dùng.
5. Tại mốc xem lại, chọn tiếp tục hai record, liên kết parent/related, hoặc xử lý duplicate/merge theo công cụ và chính sách.
6. Khi gộp/tách, **giữ lịch sử, liên kết ID cũ, quyết định, timestamp và thông điệp đã phát**.

Không xóa record hoặc chỉnh lại timeline để “làm sạch” sau khi hiểu rõ nguyên nhân; chính quá trình nhận biết và điều chỉnh là dữ liệu quan trọng cho hậu kiểm.

## 3. Phát hiện và triage tình huống mới mà không bỏ sự cố cũ

Một tín hiệu mới có thể đến từ alert, synthetic, support ticket, người dùng, vendor, security monitoring hoặc kết quả của mitigation. Nguồn nào cũng có thể sai, thiếu hoặc bị trễ; triage tập trung **xác nhận tác động và rủi ro**.

### 3.1. Thông điệp nhận tín hiệu ban đầu

```text
[NEW SIGNAL WHILE ACTIVE] 2026-04-16 09:22 ICT
Existing incident: INC-20260416-0042 — Payments checkout APAC, MITIGATING.
New symptom: Auth login EU error rate tăng; synthetic login có thất bại.
Evidence: <auth-dashboard>, observed 09:19–09:22 ICT.
Confirmed: Đang có lỗi trong mẫu kiểm thử; phạm vi người dùng chưa rõ.
Unknown: Có cùng dependency/change với Payments hay không.
Triage owner: @auth-oncall — xin [ACK TRIAGE].
Immediate risk: Login thất bại; chưa thấy bằng chứng liên quan dữ liệu nhạy cảm.
Existing work protection: MIT-07 Payments đang VERIFYING, @ops-payments
giữ owner và guardrail; không chuyển người khi chưa bàn giao.
Next triage report: 09:27 ICT hoặc ngay nếu ảnh hưởng/rủi ro tăng.
```

Trong ví dụ, **chưa có kết luận** “Auth có incident độc lập” hay “cùng nguyên nhân”. Tin báo chỉ đặt một owner và đường phân biệt rõ ràng.

### 3.2. Triage riêng theo tác động

| Điều cần biết | Câu hỏi cần đặt | Dữ liệu/đầu mối có thể giúp |
| --- | --- | --- |
| **Chức năng ảnh hưởng** | Auth login, token refresh hay chỉ health check? | Synthetic hành trình đăng nhập, metric theo endpoint. |
| **Phạm vi** | EU toàn vùng hay một nhóm client/tenant/version? | Segmentation, CS, kiểm thử từ điểm khác nhau. |
| **Xu hướng và thời gian** | Lỗi tăng từ khi nào; có tương quan với change nào? | Window có múi giờ, rollout log, dependency telemetry. |
| **Tính nghiêm trọng** | Có đường vòng, hệ thống cốt lõi ngừng, dữ liệu/an ninh có nguy cơ? | Chủ dịch vụ, nghiệp vụ, Security nếu cần. |
| **Quan hệ với incident cũ** | Có dependency, route, shared quota hay thay đổi chung? | Trace, topology, change log, kết quả mitigation. |
| **Năng lực hiện tại** | Ai có thể xác minh mà không làm gián đoạn tác vụ P0 cũ? | On-call/backup, action board và chủ nguồn lực. |
| **Quyền quyết định** | Ai được tuyên bố, đánh severity, phê duyệt hành động? | Incident policy và runbook hiện hành. |

**Không đánh đồng tín hiệu quan sát với số người dùng bị ảnh hưởng.** Một tỷ lệ 30% synthetic login thất bại ở vài điểm kiểm thử không chứng minh 30% khách hàng EU gặp lỗi; ghi mẫu, phạm vi và giới hạn kết luận.

### 3.3. Bảo vệ việc đang chạy ở incident cũ

Trước khi gọi một người đang tham gia incident cũ sang tình huống mới, IC/Ops phải hỏi:

- Người đó đang **thao tác production, giữ thay đổi có xung đột hoặc theo dõi guardrail** không?
- Có ai đang phải xác minh **dữ liệu, backlog hoặc recovery** mà người này là owner duy nhất không?
- Người thay thế có quyền, đã đọc trạng thái job và **ACK bàn giao** chưa?
- Việc chuyển người khiến một mốc cập nhật CS/status page bị bỏ lỡ không?
- Có thể giao **triage mới cho on-call/backup khác trước** rồi điều phối lại sau không?

Một người vừa bắt đầu failover không thể bị “rút khỏi incident Payments” chỉ vì Auth alert mới tới, nếu không ai biết job đang chạy và điều kiện dừng.

## 4. Quy trình ra quyết định cho hai sự cố đồng thời

```mermaid
flowchart TD
    A["Incident A đang xử lý"] --> B["Tín hiệu mới từ service/khách hàng/monitoring"]
    B --> C["Giao owner triage và xác minh tác động mới"]
    C --> D{"Chỉ là alert trùng có cùng ảnh hưởng đã biết?"}
    D -- "Có bằng chứng" --> E["Liên kết alert vào A, cập nhật SITREP nếu cần"]
    D -- "Không/chưa rõ" --> F{"Đạt điều kiện tuyên bố incident theo policy?"}
    F -- "Chưa" --> G["Giữ tín hiệu theo dõi với owner và mốc báo"]
    F -- "Có" --> H["Tạo/giữ incident B có ID, severity, IC tạm và nguồn chuẩn"]
    H --> I["Kiểm tra quan hệ: independent, related, cascade hay chưa rõ"]
    I --> J["Rà nguồn lực và production changes dùng chung"]
    J --> K{"Có xung đột hoặc thiếu người/approval?"}
    K -- "Có" --> L["Escalate, phân lại owner, tuần tự hóa hành động"]
    K -- "Không" --> M["Chạy workstream độc lập có liaison"]
    L --> M
    M --> N["Cập nhật SITREP, Comms và trạng thái riêng từng incident"]
    N --> O["Xác minh tác động/quan hệ mới, đánh giá gộp/tách theo policy"]
    O --> P["Recovery và kết thúc từng phạm vi theo bằng chứng"]
    G --> C
    E --> A
```

Sơ đồ mô tả lựa chọn tổ chức, **không tự động áp tiêu chí severity hoặc trạng thái**. Nếu sự kiện có nguy cơ mất dữ liệu/an ninh đang diễn ra, dùng đường báo khẩn và người có thẩm quyền ngay, không phải chờ triage định kỳ.

### 4.1. Vòng điều phối thực hành

**Bước 1 — Bảo đảm tín hiệu được nhận.** Người nhận cảnh báo ghi incident đang hoạt động, triệu chứng mới, nguồn và owner triage đã ACK. Nếu chưa có owner, gọi backup theo runbook.

**Bước 2 — Xác nhận impact của tín hiệu mới.** Xem chức năng người dùng, phạm vi, thời điểm, xu hướng, tính toàn vẹn và sự khác biệt với tác động cũ.

**Bước 3 — Quyết định mở record/đổi phạm vi.** Người có thẩm quyền theo policy tuyên bố và chốt severity tạm/chính thức; không đợi root cause nếu đã có tác động đáng kể.

**Bước 4 — Kiểm tra mối quan hệ kỹ thuật.** Ghi bằng chứng hỗ trợ hoặc bác bỏ cùng nguyên nhân, không suy từ trùng timestamp. Nếu liên quan, thêm liên kết và đầu mối giữa hai incident.

**Bước 5 — Rà nguồn lực và xung đột thay đổi.** Ai đã ACK, ai đang bận thay đổi có rủi ro, tài nguyên nào dùng chung, approver nào cần?

**Bước 6 — Chốt ownership và ưu tiên.** Giữ người đang làm bước không thể bỏ; gọi backup hoặc người có quyền; nếu chuyển owner, có bàn giao rõ.

**Bước 7 — Đồng bộ chỉ những điểm chung.** Cross-incident liaison/chỉ huy liên quan cập nhật thay đổi shared dependency, production change, rủi ro và quyết định ảnh hưởng cả hai.

**Bước 8 — Theo dõi riêng và đánh giá lại.** Mỗi incident có SITREP, task board, Comms, recovery criteria và thời điểm cập nhật; khi có bằng chứng mới thì điều chỉnh quan hệ/priority.

## 5. Incident ID, kênh, timeline và liên kết quan hệ

Một nguyên tắc quan trọng là **không để sự cố thứ hai biến thành một thread lạc trong kênh cũ**. Nếu có hai incident theo policy, nên có hai bản ghi chính thức, dù cùng một nhóm kỹ thuật hỗ trợ.

### 5.1. Những thứ nên tách và những thứ có thể dùng chung

| Thành phần | Nên tách theo từng incident | Có thể dùng chung có kiểm soát |
| --- | --- | --- |
| **Incident ID / severity / state** | Có — mỗi incident có lịch sử tác động và trạng thái riêng | Liên kết `related/parent/child/duplicate` với ý nghĩa rõ. |
| **Impact và recovery criteria** | Có — Checkout và Login có tiêu chí người dùng khác nhau | Shared dashboard/dependency evidence có phạm vi và timestamp rõ. |
| **IC và trách nhiệm quyết định** | Cần xác định riêng; có thể cùng người nếu policy và tải cho phép | Liaison/đầu mối điều phối nguồn lực chung. |
| **Task board / decision log** | Có task ID và quyết định riêng, có thể cross-reference | Một hàng đợi change chung cho tài nguyên production dùng chung. |
| **Kênh kỹ thuật** | Nên có điểm điều phối rõ để tránh lẫn hành động | Bridge/nhánh debug dependency chung khi cần. |
| **Comms và mốc cập nhật** | Tác động, người nhận và cam kết riêng nếu là hai incident | Bản thông báo tổng hợp có chỉ rõ ID/phạm vi, theo quyền duyệt. |
| **Timeline và postmortem** | Giữ chuỗi thời gian cho từng impact và quyết định | Có thể phân tích một nguyên nhân góp phần chung và link hai hồ sơ. |

Không có quy tắc cứng rằng mọi tín hiệu mới phải mở kênh mới. **Nếu xác nhận chỉ là symptom mới của cùng incident**, cập nhật record hiện hành phù hợp hơn. Nhưng việc tiết kiệm kênh chat **không phải lý do** để che hai impact độc lập.

### 5.2. Mẫu liên kết hai incident khi quan hệ chưa rõ

```text
[CROSS-INCIDENT LINK] as of 09:28 ICT
INC-20260416-0042: Checkout APAC, MITIGATING.
INC-20260416-0043: Login EU, INVESTIGATING.
Relationship: SUSPECTED_SHARED_DEPENDENCY — CHƯA XÁC MINH.
Evidence: Cả hai đi qua Gateway; chưa chứng minh cùng lỗi hoặc cùng change.
Test: @gateway-sme so sánh trace, route, timeline và pool/quota.
Liaison: @reliability-lead, đã ACK; báo lại 09:36 ICT.
Guardrail: Không đổi shared Gateway khi một action chưa kết thúc.
Records: <link-0042> | <link-0043>
```

Quan hệ ở đây là **giả thuyết có owner và phép kiểm tra**, không phải kết luận để công bố cho khách hàng.

### 5.3. Nếu về sau phát hiện duplicate hoặc cần gộp

Chỉ người có quyền và công cụ phù hợp mới thực hiện gộp/deduplicate theo policy. Trước khi thao tác:

1. Xác nhận tác động, nguyên nhân/chỉ báo và phạm vi có thực sự trùng.
2. Kiểm tra đã có **hai bản tin khách hàng hoặc hai cam kết cập nhật** chưa.
3. Chọn record chính và cách bảo toàn ID cũ: alias, related record hoặc merge history.
4. Di chuyển/liên kết task đang mở, owner, approval và decision log mà không làm mất trạng thái.
5. Thông báo thay đổi kênh chính và mốc hiệu lực cho các đầu mối; chủ việc cần ACK nhiệm vụ mới.
6. Xác minh không để automation/pager tiếp tục xử lý trên record đã superseded theo cách gây trùng thao tác.

Ngược lại, nếu một incident lớn cần **tách thành hai impact có recovery khác nhau**, tạo cơ chế liên kết và phân vai trước, rồi thông báo cho các nhóm đã nhận incident ID cũ. Không làm lại timeline như thể việc tách đã tồn tại từ đầu.

## 6. Cấu trúc chỉ huy khi có nhiều incident

Có thể cần **hai chuỗi chỉ huy** hoặc **một điều phối liên incident** tùy mức ảnh hưởng và năng lực. Điều cốt lõi là **mỗi quyết định quan trọng có đúng người chịu trách nhiệm**.

### 6.1. Các mô hình tổ chức

| Mô hình | Phù hợp khi | Điều kiện để an toàn |
| --- | --- | --- |
| **Một IC kiêm hai incident** | Hai incident nhỏ, ít thao tác và tổ chức cho phép | IC công khai vai trò kiêm, có Scribe/backup, đủ khả năng giữ hai trạng thái và mốc cập nhật. |
| **Hai IC, một liaison chung** | Hai incident có tác động/đội xử lý riêng nhưng cùng phụ thuộc hoặc nguồn lực | Mỗi IC chốt việc trong phạm vi mình; liaison điều phối shared resources, không tự cấp quyền vượt policy. |
| **Điều phối cấp cao cho nhiều incident** | Nhiều sự cố lớn cạnh tranh nguồn lực hoặc cùng sự kiện hạ tầng nghiêm trọng | Có quyền/ủy nhiệm rõ về ưu tiên nguồn lực, đường escalation và truyền quyết định; không làm mờ ownership từng incident. |
| **Một incident đa workstream** | Đã có bằng chứng một sự cố chính lan nhiều vùng/dịch vụ, chính sách cho phép một record | Một IC, các workstream lead theo dịch vụ/region, impact và recovery được theo dõi đủ chi tiết. |

Không nên tự mặc định hai IC cho mọi alert, cũng không nên mặc định một IC có thể gánh hai incident nghiêm trọng. **Tải quyết định, rủi ro thay đổi và lịch trực** quan trọng hơn số người đang online.

### 6.2. Điều mỗi IC cần bảo vệ

IC của Payments phải tiếp tục biết:

- Traffic shift/rollback nào đang chạy, owner và điều kiện dừng.
- Rủi ro transaction integrity và backlog còn mở.
- Tiêu chí xác minh checkout và mốc Comms đã cam kết.
- Người nào đã bị điều sang incident khác và ai đã ACK thay thế.

IC của Auth phải biết:

- Tác động Login EU thực sự ra sao, severity theo policy nào.
- Phụ thuộc nào đang dùng chung với Payments.
- Có hành động Auth nào bị khóa do shared Gateway đang thay đổi.
- Đầu mối cung cấp bằng chứng, quyền phê duyệt và mốc cập nhật.

Một liaison liên incident cần trả lời: **“Một quyết định của A có thể làm tình hình B thay đổi không?”** Chỉ báo cáo những phụ thuộc, nguồn lực và xung đột chung; không thay IC giải quyết mọi chi tiết trong từng nhánh.

### 6.3. Ma trận trách nhiệm minh họa

| Quyết định / hoạt động | Incident A IC | Incident B IC | Liaison / Change coordinator |
| --- | --- | --- | --- |
| Xác định severity/impact của A | Chủ trì theo policy | Nhận thông tin khi có phụ thuộc | Không tự chốt thay A nếu không được ủy quyền. |
| Xác định severity/impact của B | Nhận thông tin khi có phụ thuộc | Chủ trì theo policy | Chuyển dữ kiện chung đúng kênh. |
| Phân bổ SME duy nhất giữa A và B | Đưa tác động/nhu cầu A | Đưa tác động/nhu cầu B | Tổ chức quyết định của người có quyền phân bổ/escalation. |
| Thay đổi Gateway dùng chung | Nêu nhu cầu, rủi ro A | Nêu nhu cầu, rủi ro B | Kiểm tra xung đột, sequence, approval và job state. |
| Công bố khôi phục A | Dựa trên recovery criteria A | Không tự suy ra B đã khôi phục | Chuyển tác động shared dependency nếu có. |
| Công bố khôi phục B | Không tự suy ra A đã khôi phục | Dựa trên recovery criteria B | Ghi lại sự liên hệ nếu thay đổi chung. |

Nếu hai IC có ý kiến khác về thay đổi shared resource, **không để cả hai tự phát GO**. Escalate đến vai trò có thẩm quyền theo quy trình thay đổi và ưu tiên; giữ trạng thái chờ cho đến khi quyền/phạm vi rõ, trừ hành động bảo vệ an toàn được runbook cho phép.

## 7. Phân bổ nguồn lực: khả dụng thực tế quan trọng hơn danh sách trực

Một incident mới thường làm lộ nút thắt: cùng một SRE có quyền vào Gateway, cùng DBA đối soát giao dịch, cùng approver emergency change hoặc cùng Comms Lead.

### 7.1. Lập resource board trong bối cảnh hai incident

| Nguồn lực | Đang làm cho A | B yêu cầu | Năng lực / quyết định |
| --- | --- | --- | --- |
| `@ops-a` | Executor traffic shift, đang giữ change job | Kiểm tra routing Auth | **Không ngắt thao tác**; gọi Gateway backup hoặc chuyên gia có quyền quan sát. |
| `@db-a` | Đối soát timeout/commit, rủi ro ghi trùng | Kiểm tra DB session Auth | Xem khả năng hỗ trợ đọc dữ liệu hạn chế; nếu tranh chấp, ICs/escalation quyết định. |
| `@gateway-sme` | Xác minh route A Payments | Kiểm tra shared quota Auth | Có thể làm **liaison điều tra**, nhưng không nhận hai task production xung đột. |
| `@comms-a` | Hẹn cập nhật CS Payments | Cần bản tin Auth | Gọi Comms backup, phân lịch và người phê duyệt từng tin. |
| `@approver` | Duyệt thay đổi Payments | Auth cần failover | Đặt queue quyết định với tác động từng incident; không suy ra phê duyệt A áp dụng cho B. |
| `@scribe` | Timeline A | Timeline B | Có thể kiêm nếu tải cho phép; khi nhiều quyết định, phân Scribe riêng. |

Resource board cần thêm **trạng thái ACK, thời điểm hết ca, quyền truy cập, WIP và nhiệm vụ đang chạy**. “Đã page” không bằng “có nhân lực”: người được gọi cần phản hồi nhận task hoặc từ chối rõ.

### 7.2. Nguyên tắc ưu tiên khi thiếu người

Không tự ưu tiên sự cố có ID nhỏ hơn, người nhắn gấp hơn hoặc người có chức vụ cao hơn. Cân nhắc:

1. **Tác động người dùng và chức năng trọng yếu** của từng incident.
2. **Rủi ro an toàn, bảo mật và tính toàn vẹn dữ liệu**; một sự cố ít 5xx nhưng có nguy cơ giao dịch sai có thể rất khẩn.
3. **Xu hướng lan rộng và chi phí trì hoãn** biện pháp giảm thiểu.
4. **Trạng thái hành động đang chạy**: không bỏ operator đang giữ thay đổi khó đảo ngược.
5. **Khả năng thay thế**: có backup, runbook, người có quyền hay phương án làm song song an toàn không.
6. **Phụ thuộc có thể mở khóa nhiều việc**: một phép kiểm tra shared capacity có thể phục vụ cả hai incident.
7. **Cam kết truyền thông và phê duyệt** phải duy trì trong khi điều động người.

Quyết định cuối cùng theo policy và người được ủy quyền. Không có một công thức số điểm duy nhất áp dụng cho tất cả.

### 7.3. Mẫu yêu cầu điều phối nguồn lực

```text
[CROSS-INCIDENT RESOURCE REQUEST] 09:29 ICT
Incident A: INC-20260416-0042 / Payments checkout APAC / MITIGATING.
Incident B: INC-20260416-0043 / Auth login EU / INVESTIGATING.
Shared need: Gateway SME có quyền xem routing và shared quota.
A task: MIT-07 đang VERIFYING; owner @ops-a không thể bỏ theo dõi.
B task: INV-AUTH-02 cần phân vùng lỗi và xác định shared dependency.
Requested allocation:
  - Giữ @ops-a cho MIT-07 đến khi bàn giao có ACK.
  - Gọi @gateway-backup cho INV-AUTH-02, mốc báo trước 09:36 ICT.
  - @gateway-sme làm liaison kết quả từ hai nguồn nếu có khả năng.
Decision owner: <vai trò điều phối nguồn lực có thẩm quyền>.
Constraints: Không có hai writer thay đổi Gateway đồng thời.
Next review: 09:36 ICT hoặc ngay nếu tác động mở rộng.
```

Một lời gọi bổ sung phải có **nhiệm vụ, mục tiêu, phạm vi và điểm báo**; mời một người vào hai kênh mà không rõ vai trò không tạo thêm năng lực.

### 7.4. Giới hạn WIP và bảo vệ sự tập trung

**Work in progress (WIP)** là công việc đang thực hiện. Khi một SME được giao hai task P0 ở hai incident, thời gian chuyển ngữ cảnh và nguy cơ bỏ sót guardrail tăng. Có thể:

- Chuyển một task quan sát cho SME khác và giữ người có quyền tập trung thao tác.
- Thu hẹp phạm vi task để một người có thể báo một phát hiện nhanh có ích cho cả hai.
- Tạo liaison tổng hợp phát hiện chung, thay vì mỗi IC liên tục gọi riêng.
- Tạm hoãn deep-dive root cause của incident đã giảm tác động để ưu tiên xác minh rủi ro đang phát sinh.
- Gọi backup/đội thứ hai và phân ca trước khi đội ban đầu quá tải.

Không **tự hạ severity** chỉ vì thiếu người; severity phản ánh tác động/rủi ro theo policy, còn thiếu nguồn lực là lý do escalation và thay đổi kế hoạch.

## 8. Điều phối thay đổi production khi hai incident dùng chung tài nguyên

Đây là nơi lỗi điều phối có thể **biến một sự cố thành hai hoặc khiến cả hai xấu hơn**. Hai IC có thể có các phương án đúng theo mục tiêu riêng nhưng lại **trái chiều trên shared dependency**.

### 8.1. Các vùng xung đột hay gặp

| Tài nguyên chung | Incident A định làm | Incident B định làm | Xung đột |
| --- | --- | --- | --- |
| Gateway routing | Chuyển traffic tránh pool A | Rollback Gateway release phục vụ Auth | Rollback có thể ghi đè route mới; không biết biện pháp nào gây tác động. |
| Database cluster | Giảm connection pool/restart một thành phần | Tăng connections để xử lý login timeout | Có thể vượt capacity hoặc làm lỗi lan rộng. |
| Shared queue / event bus | Tạm dừng replay để bảo vệ transaction | Drain queue để giảm backlog của service khác | Có nguy cơ side effect, nghẽn hoặc xử lý sai thứ tự. |
| Kubernetes / GitOps | Patch trực tiếp một Deployment | Controller/pipeline tự reconcile | Phương án A bị ghi đè dù hai nhóm không cùng kênh. |
| Shared cache | Xóa cache cho checkout | Auth dựa vào cùng dữ liệu session | Có thể tạo lỗi đăng nhập hoặc tăng tải backend. |
| Capacity vùng dự phòng | Failover Payments sang vùng B | Auth cũng cần failover sang B | Cả hai cùng đẩy tải vượt quota/capacity. |

**Không giới hạn kiểm tra xung đột ở tên resource.** Hai deployment khác nhau có thể tiêu thụ cùng pool/quota hoặc ảnh hưởng dữ liệu chung. Một thay đổi nhỏ của A có thể làm phép đo ở B không còn đại diện.

### 8.2. Quy tắc “một thay đổi có thẩm quyền trên tài nguyên xung đột”

Với resource có nguy cơ va chạm, cần:

1. **Một change coordinator** được xác nhận cho tài nguyên hoặc tập tài nguyên.
2. **Một hành động active có owner** tại mỗi thời điểm xung đột, các hành động khác `BLOCKED`/chờ.
3. **Phê duyệt đúng phạm vi** theo runbook/emergency change, không tái dùng approval của incident A cho task B khi không hợp lệ.
4. **Kiểm tra writer khác**: automation, controller, pipeline, người thao tác từ incident khác.
5. **Cơ chế kỹ thuật phù hợp** nếu hệ thống hỗ trợ: serialization, revision/CAS, lock/lease có bảo vệ, idempotency.
6. **Giới hạn và điều kiện dừng** dựa trên tác động của cả A và B, không chỉ metric bên ra lệnh.
7. **Kiểm chứng sau thay đổi** cho các dịch vụ liên quan và ghi kết quả vào cả hai record khi cần.

Tin nhắn chat “tôi đã khóa” chỉ là dấu hiệu điều phối, **không tạo ra khóa kỹ thuật**. Nếu operator bị timeout, cần kiểm tra job/audit/revision phía server trước khi retry. Đối với hành động có side effect dữ liệu, retry mù có thể gây hậu quả không đảo ngược.

### 8.3. Bảng hành động dùng chung có liên kết hai incident

| Ưu tiên theo quyết định | Action | Incident sở hữu | Resource | Tình trạng |
| --- | --- | --- | --- | --- |
| P0 | `MIT-PAY-07` chuyển traffic có giới hạn | `INC-0042` | Shared Gateway route | `EXECUTING`, owner @ops-a |
| P0 | `INV-AUTH-02` đối chiếu trace/quota chỉ đọc | `INC-0043` | Gateway metrics | `IN_PROGRESS`, owner @auth-sme |
| P1 | `MIT-AUTH-03` rollback Auth/Gateway | `INC-0043` | Gateway config liên quan | `BLOCKED`, chờ MIT-PAY-07 và đánh giá rủi ro |
| P0 | `VER-PAY-04` xác minh checkout end-to-end | `INC-0042` | Synthetic + transaction | `IN_PROGRESS`, owner @ops-verifier |
| P1 | `COM-AUTH-01` cập nhật CS về Login | `INC-0043` | SITREP Auth | `IN_PROGRESS`, owner @comms-b |

Mã `INC-0042`/`INC-0043` trong bảng là cách viết ngắn để dễ đọc; **incident record thật phải dùng ID chính thức không mơ hồ**. Đầu ra của hành động shared có thể được liên kết vào hai timeline, nhưng chỉ nên có **một executor/thao tác thực sự** cho action được phép chạy.

### 8.4. Mẫu quyết định về tài nguyên dùng chung

```text
[SHARED CHANGE DECISION] D-CROSS-01 | 09:32 ICT
Related incidents:
  A: INC-20260416-0042 — Checkout APAC, traffic shift đang VERIFYING.
  B: INC-20260416-0043 — Login EU, đang INVESTIGATING.
Shared resource: gateway/routing-control-plane.
Conflict: B đề xuất rollback Gateway khi thay đổi A chưa đo xong.
Evidence: <job-A> <route-revision> <auth-traces> <capacity-dashboard>.
Decision: NO-GO rollback Gateway tại thời điểm này; giữ B task BLOCKED.
Alternative: Auth team tiếp tục phân tích chỉ đọc, đánh giá biện pháp
             cô lập riêng không đụng route dùng chung nếu có.
Authority: <người có quyền change theo policy>.
Coordinator: @change-lead (ACK).
Conditions to reopen:
  - Job A hoàn tất, trạng thái route/revision đã xác minh.
  - Có đánh giá ảnh hưởng A và B, compatibility, guardrail và approval.
Review: 09:39 ICT hoặc báo ngay nếu Login/Checkout xấu đi.
Links: <timeline-A> <timeline-B> <change-record>
```

Một quyết định **NO-GO** có căn cứ cũng là tiến độ, không phải “không làm gì”. Quan trọng là **biện pháp thay thế, người nhận và điểm xem lại**.

## 9. Giữ nhịp cập nhật riêng nhưng thông tin liên incident nhất quán

Khi có hai incident, Communications Lead không thể dùng một bản tin mơ hồ “Hệ thống đang lỗi” rồi để khách hàng tự suy ra chức năng nào ảnh hưởng. Người liên quan cần biết **mức tác động và trạng thái riêng từng dịch vụ**.

### 9.1. Ba loại cập nhật

| Cấp cập nhật | Nội dung | Tránh |
| --- | --- | --- |
| **SITREP A** | Checkout APAC: impact, việc đang chạy, rủi ro transaction, recovery criteria và `next_update_at` riêng | Bỏ việc Payments khi đội chuyển chú ý sang Auth. |
| **SITREP B** | Login EU: impact, triage, severity, giả thuyết quan hệ và mốc cập nhật riêng | Tự nhận đã biết nguyên nhân chung chưa có bằng chứng. |
| **Cross-incident digest** | Shared dependency, tranh chấp nguồn lực, action đang khóa, quyết định ảnh hưởng cả hai | Dùng digest chung thay thế hoàn toàn hai record và timeline. |

Comms có thể phát một **thông điệp tổng hợp** nếu chính sách/trải nghiệm khách hàng phù hợp, nhưng phải phân biệt rõ dịch vụ, phạm vi, trạng thái, điều đã biết và mốc cập nhật. Nếu cần thông báo riêng theo hợp đồng/đối tượng, vẫn duy trì lịch đó.

### 9.2. Mẫu digest cho chỉ huy

```text
[CROSS-INCIDENT COMMAND DIGEST] as of 09:34 ICT
A — INC-20260416-0042 (Payments)
  Severity/state: theo record A, MITIGATING/VERIFYING.
  Impact: Checkout APAC vẫn lỗi; 5xx đang cải thiện, transaction chưa xong.
  Active: @ops-a đo traffic shift; @db-a đối soát, không replay.
  Next SITREP A: 09:40 ICT.

B — INC-20260416-0043 (Auth)
  Severity/state: theo record B, INVESTIGATING.
  Impact: Một phần Login EU thất bại; phạm vi người dùng chưa định lượng.
  Active: @auth-sme phân vùng trace; @auth-ops đánh giá workaround.
  Next SITREP B: 09:42 ICT.

Shared:
  - Gateway route có thể ảnh hưởng cả hai; quan hệ nhân quả CHƯA XÁC MINH.
  - MIT-AUTH-03 rollback shared Gateway đang BLOCKED do change A.
  - Liaison @change-lead, next review 09:39 ICT.
  - Comms A và Comms B đã ACK lịch riêng.
  - Báo NGAY khi một thay đổi gây rủi ro cho incident còn lại.
Records: <A> <B> <cross-change-log>
```

Cập nhật rõ như vậy giúp điều phối cấp trên xác định **điểm xung đột chung** mà không phải gọi tất cả chuyên gia vào một cuộc họp kéo dài.

### 9.3. Mẫu thông báo nội bộ theo đối tượng

```text
[INTERNAL SERVICE UPDATE] 09:35 ICT
Chúng tôi đang ứng phó hai vấn đề dịch vụ:
- Checkout/Payments tại APAC: một phần thanh toán chưa hoàn tất;
  các biện pháp giảm ảnh hưởng đang được kiểm tra, chưa xác nhận khôi phục.
- Login/Auth tại EU: đang điều tra lỗi đăng nhập trong một số luồng;
  phạm vi người dùng và mối liên hệ kỹ thuật với Checkout chưa xác nhận.

Đội ngũ đang điều phối các phụ thuộc dùng chung để tránh can thiệp xung đột.
Bản cập nhật tiếp theo: Checkout <mốc A>, Login <mốc B>.
Hỗ trợ khách hàng: chuyển báo cáo theo dịch vụ và incident ID tương ứng.
```

Bản tin khách hàng phải qua quyền/phê duyệt theo chính sách. Không lộ ID kênh nội bộ, token, giả thuyết bảo mật hoặc dữ liệu riêng tư; không nói hai sự cố chung nguyên nhân chỉ vì tổ chức muốn một câu trả lời đơn giản.

### 9.4. Nghĩa vụ thông báo và tình huống nhạy cảm

Nếu B là nghi vấn an ninh/riêng tư, có thể cần **kênh hạn chế, playbook và người phê duyệt khác**. Chỉ đưa thông tin cần thiết cho phối hợp dùng chung ở mức được phép, ví dụ “không thực hiện thao tác xóa log trên dependency X” mà không công bố bằng chứng bảo mật cho toàn bộ kênh A. Nghĩa vụ thông báo và thời hạn phụ thuộc pháp luật/hợp đồng và hướng dẫn tổ chức, không tự suy từ bài học.

## 10. Khi nào cần chuyển cấp điều phối?

Một IC có thể giải quyết nhiều việc, nhưng khi hai sự cố đều nghiêm trọng hoặc tranh cùng người/quyền, cần **đường escalation có quyền ra quyết định**.

### 10.1. Trigger chuyển cấp

- Hai incident cùng đe dọa chức năng trọng yếu và không đủ người trực đã ACK.
- Một operator hoặc approver là **điểm nghẽn duy nhất** cho hai hành động khẩn có rủi ro.
- Hai IC đưa ra kế hoạch thay đổi xung đột trên một dependency.
- Có dấu hiệu dữ liệu/an ninh làm thay đổi thứ tự ưu tiên hoặc quyền truy cập.
- Một incident phải bỏ mốc cập nhật/điều kiện monitoring do chuyển người sang incident khác.
- Hệ thống điều phối/quan sát mất khả dụng, không biết action nào đang chạy.
- Sự cố cũ tái phát đúng lúc sự cố mới tăng severity.

### 10.2. Mẫu escalation theo nhu cầu cụ thể

```text
[ESCALATION — MULTIPLE ACTIVE INCIDENTS] 09:30 ICT
Incidents: INC-20260416-0042 Payments APAC;
           INC-20260416-0043 Auth EU.
Impact: Cả checkout và login có lỗi đã quan sát;
        mức nghiêm trọng của từng incident xem trong record chính thức.
Critical resource conflict: 1 người có quyền thay đổi shared Gateway;
                            job Payments chưa được xác minh hoàn tất.
Risk if delayed:
  A: Có thể bỏ lỡ guardrail và kiểm tra transaction.
  B: Tác động login đang kéo dài, chưa có phương án thay thế được duyệt.
Need:
  1. Điều phối backup có quyền/skills cho Auth.
  2. Chốt thứ tự shared change và người có thẩm quyền phê duyệt.
  3. Bảo đảm IC/Scribe/Comms có owner riêng theo tải thực.
Decision required by: <mốc theo policy> hoặc NGAY nếu tác động mở rộng.
Owners/links: <IC-A> <IC-B> <change-coordinator> <records>
```

Escalation không phải báo “có quá nhiều incident” chung chung. Nêu **tác động, quyết định cần, giới hạn nguồn lực và rủi ro trì hoãn**, để người nhận biết phải cung cấp điều gì.

## 11. Bảo đảm incident cũ không bị quên khi ưu tiên incident mới

Một lỗi thường gặp là **chuyển toàn bộ ánh nhìn sang alert mới** vì nó tạo tiếng ồn, để sự cố cũ âm thầm mất owner. Có thể 5xx ở A đã giảm nhưng backlog/giao dịch vẫn chưa xác minh.

### 11.1. Danh sách bảo vệ trước khi chuyển người

- [ ] Những **production action đang EXECUTING/VERIFYING** có executor, verifier, job ID và điều kiện dừng rõ.
- [ ] Việc dữ liệu/an ninh còn mở không mất owner hoặc quyền cần thiết.
- [ ] Task bị hoãn/hủy được báo và người đang làm ACK ngừng, tránh chạy kế hoạch cũ.
- [ ] Các `report_by` của A còn có người chịu trách nhiệm, kể cả khi IC A được chuyển.
- [ ] Mốc cập nhật CS/status page A vẫn được giữ hoặc công bố đổi lịch.
- [ ] Monitoring và trigger tái phát A có owner được xác nhận.
- [ ] Nếu bàn giao, người mới có quyền, đã đọc SITREP và kiểm tra trạng thái job thực tế.
- [ ] Severity/state của A chỉ đổi theo bằng chứng và policy, không đổi chỉ vì incident B xuất hiện.

Đây là **điều kiện trước khi thu hẹp nguồn lực của A**, không phải yêu cầu giữ mọi SME trong bridge.

### 11.2. Bàn giao một nhiệm vụ đang chạy

```text
[HANDOFF PROPOSED] INC-20260416-0042 | MIT-PAY-07 | 09:36 ICT
Owner cũ: @ops-a -> đề xuất @ops-pay-backup.
State: VERIFYING, traffic shift đã được gửi; đang kiểm tra phiên bản route,
       gateway error rate, synthetic và pool B capacity.
Decision/approval: D-04 <link>.
Guardrails: Dừng/đảo nếu pool B quá tải; không replay giao dịch.
Không được phép: chạy rollback Gateway xung đột khi chưa phối hợp với Auth.
Evidence: <job> <dashboard> <timeline>.
Next report A: 09:42 ICT.
@ops-pay-backup vui lòng xác minh job/revision, quyền và ACK nhận việc.

[ACK HANDOFF MIT-PAY-07] Tôi đã xác minh trạng thái hệ thống và guardrail;
nhận nhiệm vụ từ 09:38 ICT, giữ mốc báo 09:42.

[OWNER UPDATE] Chuyển quyền theo dõi MIT-PAY-07 lúc 09:38 ICT;
change coordinator của shared Gateway đã nhận thông báo.
```

Không tự ghi `DONE` hoặc chuyển owner khi chưa có ACK. Nếu operator cũ mất kết nối, phải kiểm tra trạng thái phía server trước khi người mới phát thay đổi; không coi terminal timeout là lệnh thất bại.

## 12. Tình huống xuyên suốt: Payments APAC và Auth EU xuất hiện cách nhau vài phút

Tình huống sau **hoàn toàn mô phỏng**. Các mốc, số liệu, severity và hệ thống dùng để thực hành ra quyết định; không phải ngưỡng chuẩn hay nguồn tin sự cố thực tế.

### 12.1. Điều kiện đầu vào

- **09:10 ICT:** Checkout APAC tăng 5xx; Payments timeout, synthetic checkout thất bại. Incident `INC-20260416-0042` được tuyên bố theo policy giả định.
- **09:16:** Ops chuẩn bị chuyển traffic khỏi Payments pool A; DB đang kiểm tra một số client timeout có thể đã commit; Comms hẹn cập nhật CS lúc 09:30.
- **09:21:** Synthetic login EU thất bại; Auth dashboard cho thấy latency và 5xx tăng. Chưa có bằng chứng đây là tác động của Payments.
- **09:22:** Team Auth muốn rollback một cấu hình Gateway; Ops Payments đang đánh giá dùng cùng Gateway để chuyển route.

Có hai mục tiêu khác nhau: **Checkout hoàn tất an toàn, không ghi trùng** và **Login hoạt động ổn định cho nhóm người dùng bị ảnh hưởng**. Một thay đổi có thể giúp mục tiêu A nhưng làm hại B.

### 12.2. Triage incident thứ hai

```text
[TRIAGE NEW INCIDENT] 09:23 ICT
Existing: INC-20260416-0042 — Payments APAC.
New candidate: Auth login EU.
Evidence: synthetic login EU thất bại 6/10 lượt 09:19–09:22;
          Auth p95 latency tăng; chưa định lượng người dùng thực.
Relation to A: UNKNOWN; cả hai dùng shared Gateway nhưng chưa chứng minh chung.
Triage owner: @auth-oncall (ACK).
Runbook criterion: <tiêu chí tuyên bố Auth theo policy>.
Decision: <người có quyền chốt incident B / severity>.
Interim protection: MIT-PAY-07 vẫn có owner; không can thiệp Gateway xung đột.
Next review: 09:27 ICT hoặc ngay nếu lỗi lan rộng.
```

Nếu người có quyền xác nhận đã đạt điều kiện incident theo policy, **mở record B**. Trong tình huống này giả sử incident mới `INC-20260416-0043` được mở với IC/đầu mối Auth được ACK.

### 12.3. Timeline hai luồng

| Giờ ICT | Incident A — Payments | Incident B — Auth | Quyết định liên incident |
| --- | --- | --- | --- |
| **09:10** | Checkout APAC lỗi, tạo A. | Chưa có tín hiệu B. | IC A mở kênh và giao việc theo rủi ro. |
| **09:16** | Dừng rollout, đánh giá route change; DB kiểm tra giao dịch. | Chưa có impact được xác minh. | Giữ guardrail không replay. |
| **09:21** | Vẫn đang điều tra transaction integrity. | Login EU tăng lỗi; alert/synthetic cần triage. | Không mặc định B là symptom A. |
| **09:23** | MIT-PAY-07 chuẩn bị safety gate. | Auth on-call ACK; impact có tín hiệu đủ để xét tuyên bố B. | Rà resource/Gateway conflict. |
| **09:25** | Change A có owner và approval đang chờ. | Record B được mở theo giả định policy; IC B nhận vai. | Gọi liaison, đòi hỏi không chạy rollback Gateway của B khi A đang tác động. |
| **09:28** | Traffic shift A bắt đầu có kiểm soát. | Auth tiếp tục phân tích chỉ đọc theo region/route. | Shared change coordinator theo dõi job A và rủi ro B. |
| **09:32** | Gateway checkout 5xx giảm, synthetic chưa đủ. | Auth login vẫn thất bại một phần. | Không suy A cải thiện nghĩa là B phục hồi. |
| **09:35** | DB báo backlog còn tồn tại, cần đối soát. | Trace Auth chỉ ra lỗi liên quan một rollout Auth riêng *(mô phỏng phát hiện)*. | Bằng chứng làm giảm giả thuyết shared cause; hai incident tiếp tục có mục tiêu riêng. |
| **09:40** | Ops xác minh A đã đạt bước mitigation, chưa recovered. | B có phương án rollback riêng được đánh giá compatibility. | Chỉ cho thay đổi B GO khi không xung đột và được phê duyệt. |
| **09:49** | A vẫn đang xác minh transaction integrity. | Synthetic Auth hồi phục theo runbook giả định. | IC B xác nhận phạm vi B; Comms B phát tin theo quyền, A còn mở. |
| **10:05** | Đối soát transaction và checkout end-to-end đạt tiêu chí recovery theo runbook giả định. | B đã chuyển theo dõi/kết thúc theo policy. | IC A xác nhận A độc lập, cập nhật Comms A và action items. |

Mốc trên minh họa **phép kiểm tra quan hệ phát hiện hai sự cố độc lập**. Nếu bằng chứng tại 09:35 cho thấy cùng một Gateway regression thay vì rollout Auth riêng, hai IC phải đánh giá lại cấu trúc record và phương án phối hợp theo policy, không cố giữ giả thuyết ban đầu.

### 12.4. Hai quyết định không được nhập làm một

**Quyết định A:** Có được chuyển traffic Payments khỏi pool A không? Cần biết capacity pool B, session/transaction effects, approver, guardrail và kết quả checkout.

**Quyết định B:** Có rollback Auth không? Cần kiểm tra version/data compatibility, tác động login, trạng thái shared Gateway và quyền chốt. **Approval traffic shift A không cấp phép rollback B**.

Một bản decision log xuyên incident:

```text
[CROSS-INCIDENT DECISION] D-CROSS-02 | 09:27 ICT
A: INC-20260416-0042 — MIT-PAY-07 đang được thực thi theo phạm vi A.
B: INC-20260416-0043 — MIT-AUTH-03 mới ở PROPOSED.
Conflict: hai thay đổi có thể cùng ảnh hưởng routing Gateway.
Decision: B không chạy rollback cho tới khi job A và revision được xác minh;
          Auth tiếp tục phép thử an toàn không can thiệp.
Authority: <change authority theo policy>.
Owner coordination: @gateway-change-lead (ACK).
Review: 09:35 ICT; báo ngay nếu tình hình Login lan rộng.
Evidence: <job-A> <routing-revision> <auth-traces>.
```

### 12.5. Không kết thúc A khi B đã hồi phục

Khi Auth login trở lại bình thường, DB Payments vẫn có thể còn backlog hoặc rủi ro dữ liệu. IC A vẫn cần:

- Kiểm chứng checkout end-to-end ở APAC.
- Đối soát giao dịch timeout, kiểm tra idempotency/backlog theo quyền.
- Xác nhận traffic shift không tạo tác dụng phụ.
- Hoàn thành mốc Comms đã hứa và ghi quyết định về A.
- Chỉ chốt recovered/resolved theo criteria của A.

Ngược lại, B không được giữ trạng thái “đang lỗi” chỉ vì A còn mở, nếu B đã đáp ứng tiêu chí khôi phục riêng và chính sách cho phép kết thúc.

## 13. Tình huống thứ hai: sự cố mới là hậu quả của biện pháp giảm thiểu

Không phải mọi incident B đều độc lập. Giả sử A là Payments APAC bị quá tải, Ops chuyển traffic sang pool B để giảm lỗi. Pool B lại dùng chung connection quota với Auth Service. Sau chuyển traffic, Auth login bắt đầu timeout; trace và connection metrics cho thấy saturation ở shared dependency.

### 13.1. Những gì thay đổi

- **Tác động mới:** Login Auth thất bại là rủi ro người dùng thực, dù không phải lỗi ban đầu của A.
- **Quan hệ kỹ thuật:** có bằng chứng thời gian + shared quota + trace phù hợp với giả thuyết traffic shift làm ảnh hưởng Auth; vẫn cần kiểm chứng trước kết luận nhân quả mạnh.
- **Guardrail A phải cập nhật:** không tiếp tục mở rộng traffic shift chỉ dựa trên Checkout error rate.
- **Nguồn lực:** cần Ops của cả hai dịch vụ và chủ shared dependency.
- **Truyền thông:** khách hàng Auth cần tình trạng Login, khách hàng Payments cần biết checkout và tác động của thay đổi theo quyền công bố.

### 13.2. Quyết định điều phối

```text
[CROSS-INCIDENT RISK] 09:32 ICT
INC-A Payments: traffic shift đã giảm 5xx checkout theo phạm vi đo.
INC-B Auth: synthetic login mới thất bại sau traffic shift.
Shared: pool B/connection quota có dấu hiệu saturation.
CONFIRMED: Auth latency tăng và quota utilization cao trong cửa sổ tương ứng.
HYPOTHESIS: Traffic shift A góp phần gây Auth timeout; cần kiểm chứng.
Immediate action: Báo IC A/B và change coordinator; dừng mở rộng shift
                  cho tới khi người có thẩm quyền rà guardrail.
Options: giảm tải có giới hạn, chuyển lại một phần theo kế hoạch được duyệt,
         bổ sung capacity nếu an toàn, hoặc phương án khác theo runbook.
Required: đánh giá tác động cả Checkout và Login, rollback/stop conditions.
Decision owner: <vai trò có quyền theo policy>.
Next review: <thời điểm cụ thể>; báo ngay nếu rủi ro dữ liệu xuất hiện.
```

**Bảo vệ một dịch vụ không cho phép gây hại không kiểm soát cho dịch vụ khác.** Khi mitigation của A làm B xấu đi, **tác động toàn cục** cần được đánh giá. Điều này có thể khiến IC thay đổi mục tiêu, severity, kế hoạch và cách tổ chức incident. Hành động chưa phê duyệt không được chạy chỉ vì muốn “gỡ” hậu quả của hành động trước.

### 13.3. Một incident hay hai incident trong trường hợp dây chuyền?

Có thể quản lý như **một major incident với nhiều workstream** nếu policy xác định đây là cùng sự cố liên thông và có một cơ chế chỉ huy đủ rõ. Hoặc giữ **hai incident có liên kết causality/related** nếu tác động, nhóm khách hàng, quyền thông báo, nghĩa vụ và recovery cần theo dõi khác.

Không chọn mô hình chỉ theo “số lượng record ít nhất”. Điều phải giữ là **không mất chủ sở hữu, dữ liệu, timeline và trách nhiệm khôi phục từng chức năng**. Nếu gộp record, giữ alias ID để người từng nhận thông báo B còn tìm được lịch sử.

## 14. Tình huống thứ ba: incident thứ hai là nghi vấn an ninh

Giả sử đang xử lý lỗi checkout thì Security phát hiện dấu hiệu truy cập bất thường tới kho dữ liệu liên quan. Đây có thể là một tình huống **khác loại với suy giảm khả dụng**, có yêu cầu bảo toàn bằng chứng, quyền xem và thông báo đặc thù.

Cách ứng phó:

1. **Không mặc định** đây là cùng incident checkout hoặc là một cuộc tấn công đã xác nhận.
2. Kích hoạt quy trình triage Security và người có thẩm quyền theo playbook.
3. Bảo vệ dữ liệu nhạy cảm trong kênh hạn chế; chỉ chuyển **ràng buộc cần biết** cho IC/Ops chung.
4. Nếu Ops checkout chuẩn bị restart, xóa log, rotate credential hoặc rollback có thể ảnh hưởng chứng cứ, phải **phối hợp với Security** trước theo policy.
5. Mọi production action cần cả đánh giá khả dụng và yêu cầu bảo toàn bằng chứng nếu có.
6. Comms không tự kết luận “rò rỉ dữ liệu” hoặc phát thông báo pháp lý từ một alert chưa xác minh; dùng quy trình được ủy quyền.
7. Giữ task/record và timeline phù hợp quyền truy cập, không gom chứng cứ nhạy cảm vào kênh incident đông người.

Một tin phối hợp ở mức đủ dùng:

```text
[RESTRICTED COORDINATION NOTICE] INC-20260416-0042 | 09:38 ICT
Đang có một nhánh Security triage liên quan hệ thống phụ thuộc.
Không công bố chi tiết/chưa xác nhận vi phạm dữ liệu.
Guardrail cho Ops: chưa thực hiện thao tác xóa log/đổi trạng thái chứng cứ
                    trên tài nguyên X nếu chưa phối hợp đầu mối Security.
Security liaison: <approved contact>, ACK theo playbook.
Việc còn được phép: tiếp tục các biện pháp availability đã duyệt
                  không làm ảnh hưởng bằng chứng/giới hạn liên quan.
Next decision: <mốc/kênh được ủy quyền>.
```

Bản thông báo như vậy **không tiết lộ bằng chứng** nhưng giúp đội khả dụng tránh vô tình làm khó quá trình điều tra bảo mật.

## 15. Bàn giao ca và kiểm soát độ liên tục khi có nhiều incident

Khi có hai incident, bàn giao “sự cố vẫn đang xử lý” là không đủ. Một người mới cần biết **hai bức tranh và các điểm giao nhau**.

### 15.1. Handoff theo hai tầng

**Tầng từng incident:**

- ID, severity, state, tác động đã xác minh, điều chưa rõ.
- Mục tiêu, task P0, owner, `report_by`, blocker.
- Production actions, quyền phê duyệt, guardrail, việc xác minh còn mở.
- SITREP/Comms đã gửi và lần cập nhật tiếp.
- Điều kiện khôi phục/đóng riêng.

**Tầng liên incident:**

- Shared dependency, resource, pipeline hoặc vendor.
- Các giả thuyết quan hệ, bằng chứng đang kiểm tra và liaison.
- Change lock/queue, owner thực thi và các hành động xung đột bị chặn.
- Người đang kiêm hai vai trò, backup và giới hạn tải thực tế.
- Quyết định liên incident còn mở, người có quyền và mốc chốt.

### 15.2. Mẫu bàn giao điều phối

```text
[CROSS-INCIDENT HANDOFF PROPOSED] 10:00 ICT
Outgoing liaison: @liaison-a -> incoming @liaison-b.
A: INC-20260416-0042, Checkout APAC, VERIFYING; data integrity open.
B: INC-20260416-0043, Login EU, MITIGATING; synthetic đang quan sát.
Relationship: SUSPECTED_SHARED_GATEWAY; chưa xác nhận cùng root cause.
Shared Gateway:
  - Job MIT-PAY-07 đã kết thúc theo control plane, revision <id>.
  - MIT-AUTH-03 đang BLOCKED chờ decision D-CROSS-02.
  - Owner change coordinator @gateway-change-lead (ACK).
Resource issue: @db-a đang đối soát A, không nhận task B mới.
Updates: SITREP A <mốc A>, SITREP B <mốc B>; Comms A/B đã ACK.
Evidence: <records-A-B> <cross-log> <job> <dashboard>.
Please [ACK CROSS-INCIDENT HANDOFF] sau khi xác minh quyền và trạng thái.

[ACK CROSS-INCIDENT HANDOFF]
Tôi đã xem hai SITREP, shared change status, guardrails và mốc báo.
Nhận liaison từ 10:00 ICT; chưa cấp quyền thay đổi mới ngoài quyết định đã duyệt.
```

Đến khi có ACK, đầu mối cũ hoặc người được phân công theo chính sách tiếp tục chịu trách nhiệm tạm. Không chuyển quyền thao tác production bằng một dòng đổi tên trên bảng khi trạng thái job chưa rõ.

## 16. Dữ liệu có cấu trúc để quản lý nhiều incident

Ví dụ dưới đây là **YAML vận hành minh họa**, không phải định dạng metadata của bài học hay schema bắt buộc của một hệ thống. Mục tiêu là thể hiện **hai nguồn trạng thái và một liên kết chung**:

```yaml
coordination_id: CROSS-20260416-01
as_of: "2026-04-16T09:34:00+07:00"
coordination_owner: reliability-lead
coordination_owner_ack: true
active_incidents:
  - incident_id: INC-20260416-0042
    service: Payments
    impact: "Checkout APAC còn lỗi; giao dịch đang đối soát"
    severity_source: "<incident-A>"
    state: MITIGATING
    ic: ic-payments
    sitrep_url: "<sitrep-A>"
    next_update_at: "2026-04-16T09:40:00+07:00"
    open_tasks:
      - MIT-PAY-07
      - VER-PAY-04
  - incident_id: INC-20260416-0043
    service: Auth
    impact: "Một phần Login EU thất bại"
    severity_source: "<incident-B>"
    state: INVESTIGATING
    ic: ic-auth
    sitrep_url: "<sitrep-B>"
    next_update_at: "2026-04-16T09:42:00+07:00"
    open_tasks:
      - INV-AUTH-02
      - MIT-AUTH-03
relationship:
  type: suspected_shared_dependency
  confidence: unconfirmed
  evidence_url: "<gateway-traces>"
  test_owner: gateway-sme
  report_by: "2026-04-16T09:36:00+07:00"
shared_resources:
  - resource: "production/gateway/routing"
    change_coordinator: gateway-change-lead
    coordinator_ack: true
    active_action: MIT-PAY-07
    blocked_actions:
      - MIT-AUTH-03
    approval_source: "<change-authority-record>"
    next_review_at: "2026-04-16T09:39:00+07:00"
resource_constraints:
  - person: db-oncall
    assigned_to: INC-20260416-0042
    work: "Transaction integrity"
    additional_capacity: unavailable
escalations:
  - issue: "Auth cần Gateway backup để không gián đoạn change A"
    owner: staffing-oncall
    status: pending_ack
cross_decision_log_url: "<cross-incident-decisions>"
```

Khi áp dụng vào công cụ thật:

- Trạng thái/severity chính thức của từng incident phải đến từ **record có thẩm quyền**, không chỉ bản digest.
- Bảng liên kết không được **tự đổi owner/ACK** của một incident dựa trên một @mention.
- Các action chung có **một đầu mối thực thi**, còn link chứng cứ có thể xuất hiện ở cả hai record.
- Bản tin/kết quả có **timestamp và version**, tránh nội dung cũ ghi đè trạng thái mới.
- Hạn chế quyền xem dữ liệu an ninh/riêng tư; không đưa toàn bộ evidence vào digest rộng.

## 17. Những tình huống khó và cách ứng xử

### 17.1. Một đợt alert storm sau lỗi dependency

Một dependency lỗi gây hàng chục cảnh báo từ các downstream service. Không tự tạo hàng chục incident chỉ vì số alert tăng; triage **cụm tác động** và liên kết các triệu chứng đã xác minh. Nếu một downstream có hậu quả dữ liệu hoặc recovery riêng, vẫn cần workstream/record với owner rõ theo policy.

### 17.2. Một incident hết cảnh báo ngay lúc incident khác tăng lỗi

Đừng tự đóng A vì sự chú ý chuyển sang B. Phải kiểm chứng **user journey, dữ liệu, backlog và cửa sổ ổn định** của A, giữ owner monitoring. Nếu A đã đủ điều kiện khôi phục, người có quyền xác nhận và Comms cập nhật độc lập với tình trạng B.

### 17.3. Hai incident cần cùng một DBA nhưng tác động khác nhau

DBA đang bảo vệ tính toàn vẹn thanh toán, trong khi Auth cần một truy vấn chỉ đọc để tìm lỗi. Cân nhắc gọi DBA backup hoặc cho SME khác thực hiện phép đọc được phép, giữ DBA cho task dữ liệu trọng yếu; không yêu cầu DBA bỏ cuộc đối soát để nghe cuộc họp dài của B. Nếu cả hai có rủi ro dữ liệu cao, escalate phân bổ theo thẩm quyền.

### 17.4. Tín hiệu mới có vẻ trùng nhưng thực ra do monitoring hỏng

Hai dashboard cùng không nhận dữ liệu không chứng minh hai dịch vụ cùng ngừng. Kiểm tra pipeline telemetry, synthetic và tín hiệu khách hàng. Ghi `TELEMETRY DEGRADED`, không đồng nhất “không có dữ liệu” với “không có lỗi”, cũng không tự nâng số lượng incident nếu chưa đủ bằng chứng/điều kiện policy.

### 17.5. Comms vừa gửi tin A thì phát hiện B có liên quan

Comms không âm thầm sửa lịch sử. Gửi bản mới theo quy trình, nêu thông tin đã xác minh và thay đổi trong cách hiểu; giữ những lời hứa cập nhật đã công bố hoặc đổi mốc rõ. Không phát “hai incident đã được giải quyết” khi chỉ một bên đạt tiêu chí recovery.

### 17.6. Nhiều incident chung một vendor

Vendor có thể là dependency chung nhưng mỗi dịch vụ có khác biệt về cơ chế fallback và khách hàng bị ảnh hưởng. Tạo liaison với vendor, link ticket, dùng thông tin được phép chia sẻ. Không tự coi ETA vendor chưa xác nhận là ETA khôi phục cho tất cả incident.

### 17.7. Mất kênh điều phối giữa chừng

Dùng kênh/bridge dự phòng theo runbook, công bố **incident ID, chủ điều phối và vị trí log tạm** cho từng sự cố. Nếu cần một bridge chung, nhắc rõ khi báo “A” hay “B”; Scribe ghi theo ID. Sau khi công cụ phục hồi, nhập lại sự kiện kèm thời điểm thực và liên kết nguồn, tránh làm mất nhịp truyền thông.

### 17.8. Một nguyên nhân gốc nhưng hai thời điểm khôi phục

Cùng một lỗi hạ tầng có thể khiến Checkout và Login đều ảnh hưởng, nhưng phục hồi không đồng thời do cache, queue và user journey khác nhau. Dù tổ chức chọn một hay nhiều record, **không đánh đồng “dependency đã khỏe” với “mọi chức năng đã khỏe”**. Mỗi impact/workstream cần phép đo và tiêu chí recovery riêng.

## 18. Đo chất lượng điều phối và cải tiến sau sự cố

Để cải tiến runbook, không chỉ đếm “có bao nhiêu incident đồng thời”. Các chỉ số và câu hỏi sau liên quan trực tiếp đến an toàn, khả năng quyết định và trách nhiệm.

| Quan sát | Điều giúp đánh giá | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Thời gian từ tín hiệu mới đến khi có owner triage ACK | Khả năng không bỏ sót ảnh hưởng mới | ACK nhanh không thay cho xác minh tác động. |
| Tỷ lệ các tín hiệu mới được phân loại/ghi quan hệ có căn cứ | Giảm gộp sai hoặc nhân bản không cần thiết | Quan hệ có thể thay đổi khi có dữ liệu mới. |
| Thời gian từ phát hiện resource conflict đến khi có quyết định | Khả năng điều phối WIP và quyền | NO-GO đúng có thể an toàn hơn GO vội. |
| Số production action xung đột giữa incident | Chất lượng change coordination và kiểm soát kỹ thuật | Phải xem controller/automation và điều kiện công cụ, không chỉ cá nhân. |
| Tỷ lệ task trọng yếu của incident cũ giữ owner sau điều động | Bảo đảm không bỏ rơi recovery/data verification | Task có owner nhưng thiếu quyền vẫn chưa đủ. |
| Tỷ lệ các mốc Comms theo từng incident được giữ | Tính liên tục và sự rõ ràng cho người nhận | Đúng giờ nhưng thông tin sai/mơ hồ vẫn không đạt. |
| Tỷ lệ handoff có ACK và trạng thái job được xác minh | Kiểm soát rủi ro khi chuyển ca | Đánh giá chất lượng nội dung bàn giao, không chỉ dấu ACK. |
| Số quyết định liên incident được ghi đủ căn cứ/authority | Khả năng truy vết khi xem lại hai timeline | Không tối ưu số quyết định; tối ưu quyết định cần thiết và an toàn. |
| Số incident bị gộp/tách sai và tác động đến Comms/task | Chất lượng tiêu chí phân loại và công cụ | Không dùng số lần sửa phân loại làm lỗi cá nhân khi dữ liệu ban đầu bất định. |

Trong **postmortem không đổ lỗi**, thay vì hỏi “Ai mở nhầm incident?”, hãy hỏi:

- Những tín hiệu nào khiến quan hệ hai sự cố bị hiểu sai? Dashboard/trace thiếu gì?
- Có runbook rõ cho triage sự cố mới khi đang có một active incident không?
- Lịch trực/backup có giả định một SME có thể làm hai việc P0 cùng lúc?
- Hàng đợi change có nhìn xuyên incident không, hay mỗi IC chỉ thấy bảng của mình?
- Quy trình merge/link có làm mất task/decision/timeline hay không?
- Comms đã có nguồn tình hình riêng cho từng nhóm khách hàng chưa?
- Những phần nào cần tự động cảnh báo conflict, tạo liaison hoặc diễn tập lại?

Action items hậu kiểm nên có owner, tiêu chí nghiệm thu, mốc xem lại và liên kết tới incident records thích hợp. Cải tiến hệ thống quan sát, topology, quyền truy cập, lịch trực, kênh và change controls giúp giảm khả năng lặp lại sự cố chồng chéo.

## 19. Checklist sử dụng ngay khi sự cố B xuất hiện

**Nhận tín hiệu và triage:**

- [ ] Ghi thời điểm, nguồn, triệu chứng, phạm vi và điều chưa biết của tín hiệu mới.
- [ ] Có owner triage ACK và mốc báo, trigger báo ngay khi rủi ro tăng.
- [ ] Xác định đây có thể là duplicate, scope expansion, related/cascade hay independent; không khẳng định nhân quả khi chưa có bằng chứng.
- [ ] Kiểm tra điều kiện tuyên bố incident, severity và quyền chốt theo policy.
- [ ] Nếu cần record mới, tạo ID/kênh/owner rõ; link với incident A mà không mất lịch sử.

**Bảo vệ sự cố đang mở:**

- [ ] Action production của A có owner/verifier, job state, guardrail và approval đang hiệu lực.
- [ ] Việc data/security/recovery của A không mất owner khi gọi người sang B.
- [ ] Nếu chuyển người, có bàn giao và ACK; không để hai executor cùng sửa resource.
- [ ] SITREP và mốc Comms đã hứa của A vẫn được giữ hoặc đổi lịch rõ ràng.

**Phối hợp hai incident:**

- [ ] Mỗi incident có IC hoặc đầu mối điều phối được giao rõ, severity/state/impact riêng.
- [ ] Có liaison hoặc change coordinator khi hai incident dùng chung người/tài nguyên.
- [ ] Đã rà WIP, quyền, kỹ năng, backup và người có thẩm quyền phân bổ nguồn lực.
- [ ] Shared changes được sắp thứ tự, kiểm tra controller và writer khác, không tái dùng approval sai phạm vi.
- [ ] Mỗi quyết định liên incident có căn cứ, owner, authority, guardrail và mốc xem lại.
- [ ] Comms phân biệt tác động, khách hàng, lịch và mức chắc chắn của từng incident.

**Khi kiểm chứng và kết thúc:**

- [ ] Recovery của A và B được xác minh theo chức năng/dữ liệu riêng, không suy từ dependency hay metric của bên kia.
- [ ] Nếu gộp/tách/link record, giữ ID cũ, timeline, task, quyết định và thông điệp đã phát.
- [ ] Bàn giao cả hai tầng: từng incident và cross-incident shared dependency.
- [ ] Còn task hậu kiểm nào có owner và mốc; không giữ emergency bridge vô thời hạn khi đã an toàn.
- [ ] Có dữ kiện cho postmortem không đổ lỗi và cải tiến diễn tập multi-incident.

## 20. Bài tập thực hành

### Bài tập A — Tín hiệu trùng hay incident mới?

Incident Checkout API đang mở với lỗi 5xx APAC. Lần lượt xuất hiện:

1. Một alert p95 latency Gateway APAC tăng trên cùng tuyến đã biết.
2. Synthetic checkout tại EU thất bại, trace cho thấy cùng dependency đang suy giảm.
3. Synthetic login Auth EU thất bại, và một rollout Auth riêng vừa thực hiện.

**Yêu cầu:** Phân loại sơ bộ ba tín hiệu, nêu bằng chứng còn thiếu và cách tổ chức record/owner trước khi biết root cause đầy đủ.

*Gợi ý đáp án:* (1) Có thể là triệu chứng/alert trùng của A, cần kiểm tra phạm vi. (2) Có thể là cùng incident mở rộng blast radius khi trace chứng minh quan hệ, nên rà severity/Comms và thêm owner vùng. (3) Có thể là incident độc lập B nhưng chưa kết luận chỉ từ rollout; giao Auth on-call triage, record nếu đạt policy và liên kết quan hệ “chưa xác minh” với A nếu cần. Không tự gộp cả ba vì gần thời điểm.

### Bài tập B — Một người, hai nhiệm vụ nguy hiểm

Ops-a đang thực thi traffic shift Payments, còn Auth mới mở incident cần failover qua shared Gateway. Hai IC đều muốn Ops-a làm ngay.

**Yêu cầu:** Đề xuất quyết định về nguồn lực và thứ tự thay đổi.

*Gợi ý đáp án:* Kiểm tra trạng thái job Payments và guardrail trước; không rút Ops-a giữa thao tác. Gọi backup đủ quyền cho Auth, cử change coordinator và thống nhất sequence/approval. Nếu không có người đủ quyền, escalation theo policy với dữ kiện tác động/rủi ro từng incident. Task Auth có thể tiếp tục phân tích chỉ đọc trong khi chờ; không chạy hai thay đổi xung đột đồng thời.

### Bài tập C — Một thay đổi làm thêm dịch vụ hỏng

Sau traffic shift phục vụ Payments, Auth login timeout tăng, connection quota của cụm đích cũng tăng nhanh. Checkout 5xx giảm.

**Yêu cầu:** Viết một `[CROSS-INCIDENT RISK]` có confirmed/hypothesis, guardrail, quyết định cần chốt và các phép đo của cả hai dịch vụ.

*Gợi ý đáp án:* Nêu Auth synthetic lỗi và quota cao là dữ kiện, traffic shift góp phần gây ảnh hưởng là giả thuyết cần kiểm chứng. Dừng mở rộng traffic shift, đánh giá capacity và lựa chọn đảo/giảm tải theo quyền. Đo checkout success, Auth login, shared quota, latency và transaction integrity. Không coi Checkout cải thiện là đủ để bỏ qua Auth.

### Bài tập D — B phục hồi, A chưa phục hồi

Auth đã qua synthetic login trong cửa sổ giám sát theo runbook, nhưng Payments còn giao dịch timeout chưa đối soát và callback backlog chưa ổn định.

**Yêu cầu:** Có thể đóng toàn bộ “major outage” không? Comms nên cập nhật thế nào?

*Gợi ý đáp án:* Không tự đóng cả hai. Nếu Auth đạt điều kiện recovery và người có quyền chốt, có thể cập nhật/trạng thái B phù hợp. A còn mở vì tính toàn vẹn và backlog; tiếp tục owner và nhịp Comms A. Nếu có một record đa workstream, thông báo phải phân biệt “Login đã phục hồi trong phạm vi xác minh; Checkout vẫn đang theo dõi/khắc phục”.

### Bài tập E — Gộp hai record mà không mất lịch sử

Hai incident A và B ban đầu tưởng độc lập. Phân tích trace, dependency và thay đổi chứng minh một regression Gateway tạo hai nhóm tác động. Tool hỗ trợ merge.

**Yêu cầu:** Liệt kê các bước trước và sau merge.

*Gợi ý đáp án:* Rà policy và quyền merge; xác định record chính và alias; bảo toàn severity/impact/timeline/task/decision/comms theo từng giai đoạn; thông báo kênh, owner và mốc mới; kiểm tra có task/pager/automation trùng còn chạy không; giữ phép kiểm chứng riêng cho Checkout và Login nếu điều kiện khác nhau. Không xóa lịch sử B để làm như cả nhóm biết root cause từ đầu.

### Bài tập F — Diễn tập ba vòng với sáu vai trò

Nhóm gồm IC Payments, IC Auth, Ops/change coordinator, SME Gateway, Communications Lead và Scribe; có thể thêm DBA/backup nếu đủ người. Người hướng dẫn phát:

- **Vòng 1:** A đang giảm checkout 5xx và kiểm tra transaction; B mới xuất hiện với Login EU lỗi.
- **Vòng 2:** Hai incident dùng shared Gateway; A đang đổi route, B đề xuất rollback; nguồn lực thiếu.
- **Vòng 3:** Một trong hai giả thuyết được bác bỏ; Auth đã khôi phục nhưng Payments còn backlog.

Mỗi vòng, nhóm phải:

1. Ghi **tác động mới và mức chắc chắn** cho A/B.
2. Quyết định **liên kết hay tách incident** theo bằng chứng và policy giả định.
3. Chỉ định người/role **ACK** cùng task, đầu ra và `report_by`.
4. Ghi **shared resource conflict** và GO/NO-GO có người có quyền chốt.
5. Phát SITREP và cập nhật Comms phân biệt phạm vi.
6. Bảo vệ một hành động production đang chạy, thực hiện một bàn giao có ACK.
7. Đánh giá điều kiện recovery riêng và tạo action item hậu kiểm.

Quan sát viên kiểm tra liệu một người mới vào có thể trả lời từ các record: **Sự cố nào còn mở, ai chỉ huy, hai sự cố có quan hệ thế nào, tài nguyên nào đang thay đổi, ai giữ quyền, việc nào bị chặn, khi nào có bản tin tiếp và tiêu chí kết thúc từng sự cố là gì?**

## 21. Câu hỏi ôn tập

1. Vì sao một cảnh báo mới không tự chứng minh có incident mới, và trùng thời điểm không tự chứng minh cùng nguyên nhân?
2. Những dấu hiệu nào phân biệt duplicate signal, scope expansion, related incident và independent incident?
3. Khi chưa rõ mối liên hệ, làm sao giữ được truy vết mà không vội merge hai record?
4. Một IC có thể điều phối hai incident trong tình huống nào; khi nào nên tách IC hoặc tạo liaison?
5. Tại sao một DBA hoặc operator “đang online” chưa chắc là nguồn lực có thể nhận task mới?
6. Điều gì cần xác minh trước khi chuyển executor đang thao tác production từ A sang B?
7. Vì sao có hai deployment khác nhau vẫn có thể xung đột qua shared capacity hoặc controller?
8. Khi một mitigation của A gây ảnh hưởng B, điều gì phải thay đổi trong safety gate và phép đo?
9. Comms làm thế nào công bố thông tin cho hai dịch vụ mà không suy đoán cùng root cause?
10. Vì sao recovered B không tự động có nghĩa recovered A, ngay cả khi dùng chung dependency?
11. Khi merge/tách record sau khi hiểu rõ nguyên nhân, những thành phần lịch sử nào phải giữ?
12. Những tình huống nào cần Security/Privacy playbook và hạn chế chia sẻ bằng chứng giữa các incident?
13. Những chỉ số nào giúp phát hiện điều phối multi-incident thiếu hiệu quả mà không quy lỗi cá nhân?
14. Làm sao dùng kết quả diễn tập để cải tiến lịch trực, backup, action queue và change coordination?

**Kết quả mong đợi:** Người học có thể xử lý một tình huống mới xuất hiện khi đang ứng phó bằng cách **triage tác động riêng, phân loại và liên kết có căn cứ, giữ trách nhiệm rõ ở từng incident, điều phối nguồn lực/production change dùng chung, truyền thông nhất quán và xác minh khôi phục riêng**. Nhờ vậy nhóm không bỏ rơi sự cố đang xử lý, không bỏ sót ảnh hưởng mới và có đủ dấu vết để học hỏi từ các sự cố chồng chéo mà không đổ lỗi.
