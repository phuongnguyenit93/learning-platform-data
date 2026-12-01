# Thực hiện thay đổi khẩn cấp với người phê duyệt và bằng chứng

Lúc 02:17, dịch vụ thanh toán đang trong một sự cố nghiêm trọng: tỷ lệ giao dịch hợp lệ hoàn tất giảm nhanh, hàng đợi retry tăng và nhà cung cấp thanh toán có dấu hiệu bão hòa. Một kỹ sư xác định cấu hình retry vừa đổi là ứng viên gây khuếch đại tải. Có thể đưa giá trị về trước bằng một thao tác ngắn, nhưng đây là production, có khả năng tác động tới dữ liệu thanh toán và hệ thống của nhiều đội. Người trực hỏi: **“Trong sự cố khẩn cấp, có cần chờ phê duyệt không? Ai được phép đồng ý? Nếu không có thời gian viết một change request dài, phải giữ những bằng chứng gì?”**

Câu trả lời trưởng thành không phải **“mọi thay đổi đều phải đi qua cuộc họp dài”**, cũng không phải **“đang SEV1 thì ai muốn sửa gì cũng được”**. Một tổ chức có khả năng ứng phó tốt thiết kế **đường thay đổi khẩn cấp được ủy quyền trước hoặc phê duyệt nhanh theo rủi ro**, đủ thông tin để người quyết định hiểu **tác động nếu làm, nếu không làm, quyền của mình và phép kiểm chứng thành công**. Bằng chứng phải được ghi trong dòng thời gian từ trước, trong và sau thay đổi để tránh biến việc sửa nóng thành một tác nhân gây sự cố mới.

Bài **“Thực hiện thay đổi khẩn cấp với người phê duyệt và bằng chứng”** thuộc chương **Ứng phó thay đổi**, module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung gắn với năng lực phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác minh khôi phục, truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Nguyên tắc cốt lõi:** Sự khẩn cấp có thể làm **ngắn đường ra quyết định**, nhưng không tự xóa yêu cầu **đúng thẩm quyền, giới hạn an toàn, minh chứng quyết định, kiểm chứng tác động và trách nhiệm giải trình**. Bằng chứng phục vụ bảo vệ người dùng, không phải tạo giấy tờ để hợp thức hóa sau sự cố.

Tất cả tên tình huống, thời điểm, số liệu, mẫu quyết định và lệnh minh họa là **giả định học thuật**; không phải chính sách của một công ty cụ thể. Quyền phê duyệt, thời gian phản hồi, thủ tục break-glass và nghĩa vụ ghi nhận phải theo chính sách và hệ thống thực tế của tổ chức. Bài không hướng dẫn bỏ qua kiểm soát bảo mật, thao tác sửa dữ liệu trái quyền hoặc che giấu audit.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **thay đổi thường lệ, thay đổi đã được phê duyệt trước, thay đổi chuẩn hóa, thay đổi khẩn cấp và thay đổi trái quy trình** dựa trên rủi ro và thẩm quyền thực.
2. Nhận diện khi nào **tốc độ giảm thiểu tác động** đủ lớn để dùng luồng emergency change, và khi nào chỉ là ưu tiên kinh doanh cao nhưng vẫn có thể chờ.
3. Xác định **người đề xuất, người phê duyệt, người thực thi, người xác minh, người theo dõi dữ liệu và Incident Commander**; hiểu nguyên tắc tách vai theo khả năng tổ chức.
4. Chuẩn bị một **gói bằng chứng tối thiểu trước thay đổi**: tình trạng người dùng, giả thuyết, phạm vi, rủi ro, phương án, quyền, điểm dừng và kỳ vọng.
5. Ghi lại **ai chấp thuận điều gì, khi nào, bằng kênh nào và theo thẩm quyền nào**, kể cả trường hợp áp dụng pre-authorization hoặc break-glass hợp lệ.
6. Thực thi theo **một kế hoạch có thể kiểm soát**, bảo vệ dữ liệu, bảo mật, phụ thuộc và hệ thống quan sát; không tự dùng thay đổi đã được duyệt làm bằng chứng đã an toàn.
7. Phân biệt **bằng chứng phê duyệt, bằng chứng thao tác, bằng chứng trạng thái hiệu lực và bằng chứng khôi phục**.
8. Xử lý trường hợp **người phê duyệt không trả lời, phạm vi thay đổi mở rộng, phương án không thể rollback hoặc mất telemetry** mà không che giấu việc vượt thẩm quyền.
9. Truyền thông minh bạch, làm postmortem không đổ lỗi và diễn tập luồng phê duyệt khẩn cho ca trực ngoài giờ.

## 2. Thay đổi khẩn cấp là gì?

**Emergency change** là một thay đổi cần được đánh giá và thực hiện theo một quy trình ưu tiên nhanh vì **trì hoãn có thể gây hoặc kéo dài tác động nghiêm trọng** tới dịch vụ, người dùng, dữ liệu, an toàn vận hành hay bảo mật. Nó có thể là config revert, feature flag off, traffic shift, emergency patch, khôi phục quyền hợp lệ, thay đổi để cô lập vùng lỗi hoặc biện pháp bảo vệ dữ liệu.

Điểm quan trọng: **nhãn “emergency” mô tả nhu cầu xử lý theo thời gian và mức rủi ro, không tự chứng minh hành động an toàn hoặc được phép**.

| Nhóm thay đổi | Mục tiêu | Ví dụ | Cách kiểm soát |
|---|---|---|---|
| **Thường lệ / normal** | Cải tiến có thể lên lịch, đánh giá đầy đủ | Nâng cấp framework tuần tới | Quy trình thay đổi bình thường |
| **Chuẩn hóa, rủi ro thấp / standard theo policy** | Thao tác lặp lại, đã thiết kế/test và được cho phép trước | Chuyển một feature về fallback theo runbook chuẩn | Điều kiện kích hoạt, giới hạn và audit đã xác định |
| **Khẩn cấp / emergency** | Giảm tác động đang diễn ra hoặc ngăn rủi ro cấp bách | Revert retry policy gây outage | Thẩm quyền khẩn, quyết định nhanh, kiểm chứng chặt |
| **Thay đổi bảo mật khẩn** | Chặn khai thác hoặc giữ bảo vệ bắt buộc | Cô lập key nghi lộ, vá rule đang bị khai thác | Phối hợp Security/Incident/Change Authority |
| **Thay đổi ngoài quy trình** | Không đáp ứng thẩm quyền hoặc điều kiện bắt buộc | Tự sửa bảng thanh toán không audit vì “quá gấp” | **Không được hợp thức hóa bằng cách gọi là emergency** |

Các thuật ngữ *standard/normal/emergency* có thể được định nghĩa khác nhau giữa các tổ chức. Hãy áp dụng phân loại nội bộ, không tự tạo một cơ chế phê duyệt có vẻ hợp lệ chỉ từ từ ngữ.

### 2.1. Emergency change khác incident response thông thường

Một incident là **tình trạng dịch vụ cần ứng phó**. Một emergency change là **quyết định thay đổi môi trường để ứng phó**. Có incident được giảm tác động bằng thao tác đã được ủy quyền sẵn trong runbook; có emergency change để phòng ngừa một sự cố bảo mật hoặc hết hạn chứng chỉ nghiêm trọng trước khi có outage rõ ràng.

Vì vậy:
- **Không phải mọi incident đều cần mở một emergency change mới** nếu hành động đã thuộc quyền và runbook được phê duyệt trước.
- **Không phải mọi emergency change đều đồng nghĩa khai báo SEV1**, vì phân cấp incident căn cứ tác động và nguy cơ theo chính sách.
- **Một incident có thể có nhiều thay đổi**, mỗi thay đổi mang rủi ro và thẩm quyền khác nhau.
- **Một thay đổi được duyệt không có nghĩa một incident đã restored**.

### 2.2. Điều gì làm một yêu cầu thật sự khẩn?

Hỏi:
1. Nếu không thực hiện trong cửa sổ hiện tại, **người dùng/dữ liệu/bảo mật sẽ chịu hậu quả cụ thể gì**?
2. Tác động đang lan hay có **mốc bắt buộc** như chứng chỉ sắp hết hạn, mất capacity dự phòng hoặc khai thác đang diễn ra?
3. Có **mitigation ít rủi ro hơn** hoặc thay đổi đã được ủy quyền trước không?
4. Có thể hoãn an toàn tới quy trình bình thường không?
5. Người ra quyết định đang chấp nhận **rủi ro nào của thao tác** và so với rủi ro chờ đợi?

“Muốn kịp buổi demo”, “release đang trễ” hoặc “sếp yêu cầu hôm nay” chưa tự trở thành emergency nếu không có tác động cấp bách phù hợp chính sách.

## 3. Vì sao cần cả người phê duyệt và bằng chứng?

Một thay đổi khẩn có hai áp lực đối nghịch:
- **Chậm quyết định:** người dùng tiếp tục chịu lỗi, error budget bị tiêu hao, dữ liệu có thể bị sai thêm.
- **Quyết định thiếu kiểm soát:** một config revert thiếu tương thích có thể tạo lỗi mới, xóa bằng chứng, làm mất dữ liệu hoặc nới quyền bảo mật nguy hiểm.

**Người phê duyệt** xác nhận rằng tổ chức có cơ sở chấp nhận rủi ro của một thao tác trong phạm vi quyền được giao. **Bằng chứng** giúp người đó hiểu lựa chọn, người vận hành thực thi đúng và nhóm xác minh kết quả sau đó.

### 3.1. Bốn câu hỏi cho mọi emergency change

| Câu hỏi | Ý nghĩa |
|---|---|
| **Tại sao phải làm ngay?** | Tác động nếu chờ, người dùng/rủi ro đang diễn ra, thời gian còn lại |
| **Thực sự thay đổi gì?** | Phạm vi, artifact/config/route/data, điều không thay đổi và phụ thuộc |
| **Ai có quyền chấp thuận và ai thực hiện?** | Thẩm quyền theo loại rủi ro, người dự phòng, dấu vết quyết định |
| **Bằng chứng nào cho thấy vừa an toàn vừa có hiệu quả?** | Safety gate, test, số đo trước/sau, điều kiện dừng, data integrity |

Một chữ “OK” trong chat không có ngữ cảnh đôi khi **không đủ để biết người đó duyệt điều gì**. Tối thiểu phải gắn vào một change ID/incident ID và mô tả scope, action và điều kiện.

### 3.2. Quyết định rủi ro khác quyết định kỹ thuật

Một chuyên gia có thể nói “lệnh rollback này làm được” nhưng không có nghĩa họ có thẩm quyền chấp nhận nguy cơ mất dữ liệu. Ngược lại, người có quyền phê duyệt có thể chấp nhận **mức rủi ro** nhưng không có năng lực xác nhận thao tác đã test. Một quy trình trưởng thành yêu cầu **đúng người đúng câu hỏi**: domain/data/security review theo rủi ro, technical lead đánh giá khả thi, change authority phê duyệt khi cần, IC điều phối ảnh hưởng.

## 4. Ngữ cảnh Incident Command và quyền hạn

Các vai trò nên được xác định từ đầu incident; tổ chức nhỏ có thể kiêm nhiệm nhưng **trách nhiệm cuối và quyền hạn phải rõ**.

| Vai trò | Nhiệm vụ với emergency change | Giới hạn |
|---|---|---|
| **Incident Commander (IC)** | Ưu tiên bảo vệ người dùng, điều phối thời gian, quyết định hành động/chốt checkpoint trong phạm vi quy trình incident | Không mặc nhiên có quyền bypass thay đổi dữ liệu/bảo mật |
| **Technical/Operations Lead** | Đưa giải pháp, đánh giá rủi ro kỹ thuật, test cần thiết, expected signal và stop condition | Không tự thay quyền phê duyệt nếu chính sách yêu cầu người khác |
| **Change Authority / Emergency Approver** | Phê duyệt hoặc từ chối loại thay đổi theo thẩm quyền, cân bằng tác động nếu làm/chờ | Không thay kiểm chứng thực thi và hậu quả |
| **Action/Execution Owner** | Thực hiện chính xác thao tác được duyệt, ghi thời gian, trạng thái và kết quả | Không tự nới scope hoặc đổi thao tác khác |
| **Release/Platform Owner** | Kiểm tra artifact, rollout, routing, config precedence, automation và GitOps/IaC | Không tự xác nhận dữ liệu nghiệp vụ |
| **Data/Domain Owner** | Kiểm tra tính đúng giao dịch, migration, idempotency, nguồn sự thật, quy tắc sửa dữ liệu | Không chấp nhận mất dữ liệu ngoài thẩm quyền nghiệp vụ |
| **Security Lead** | Xác nhận secret/IAM/WAF, nguy cơ bị khai thác, kiểm soát quyền và audit | Không được mặc định bỏ qua phục hồi dịch vụ |
| **Scribe / Timeline Keeper** | Ghi evidence, người phê duyệt, scope, thời điểm, quyết định, phiên bản, kết quả | Không tự sửa lịch sử quyết định sau sự cố |
| **Communications Lead** | Cập nhật thông tin đã xác nhận, phần chưa biết, tác động và mốc tiếp | Không công bố restored chỉ vì approval hoặc job success |
| **Service/Business Owner** | Xác định chức năng cốt lõi, điều kiện restored, hậu quả khách hàng và nghĩa vụ | Không tự tạo quyền kỹ thuật/bảo mật ngoài policy |

### 4.1. Người phê duyệt là một vai trò có thẩm quyền, không chỉ là “người đang online”

Một người có thể phản hồi nhanh nhưng **không có quyền phê duyệt loại thay đổi cụ thể**. Một manager có thể sở hữu ưu tiên kinh doanh nhưng không được duyệt restore database. Một DBA có thể được phép chạy migration nhưng không có thẩm quyền chấp nhận mất giao dịch kế toán. Tại ca trực ngoài giờ, hệ thống phải có **ma trận quyền và người thay thế** đã định trước.

### 4.2. “Approve” không đồng nghĩa “đích thân thực thi”

Tách **người đánh giá, người duyệt và người thao tác** giúp kiểm tra giả định độc lập. Khi đội nhỏ và không đủ người tách vai, cần cơ chế kiểm soát bù trừ do policy cho phép: preapproved runbook với giới hạn rõ, xác minh sau thao tác độc lập hoặc đánh giá hồi cứu có audit. **Không tự khẳng định two-person rule là yêu cầu phổ quát**; mức tách vai phụ thuộc hệ thống và rủi ro thực.

## 5. Ma trận thẩm quyền theo rủi ro

Bảng sau là **mẫu phân tích**, không phải phân quyền thật của bất kỳ công ty nào.

| Loại thay đổi | Người có thể được ủy quyền thực hiện | Thẩm quyền/SME cần kiểm tra theo rủi ro | Bằng chứng trọng yếu |
|---|---|---|---|
| **Pause promotion** | On-call/release owner có quyền chuẩn | IC theo quy trình và release owner | Guardrail vi phạm, stage đang chạy, xác minh pause |
| **Flag-off đã diễn tập** | On-call có pre-authorization | Domain Owner nếu flag có side effects | Cohort, rollback path, effective evaluation |
| **Revert config có phạm vi** | Config owner | Technical Lead/Change Authority theo policy | Giá trị trước/sau, precedence, data/capacity |
| **Traffic shift vùng** | Traffic/platform owner | IC, capacity owner, Data Owner khi liên quan nguồn ghi | Capacity, routing, replication, actual traffic |
| **Hotfix application** | Release owner với SME code | Emergency change authority, reviewer/Domain Owner | Artifact, test, canary, fallback |
| **Schema migration/sửa dữ liệu** | Data operations theo quyền | Data Owner + authority nghiệp vụ tương ứng | Snapshot/checkpoint, invariants, dry-run, đối soát |
| **Restore từ backup/PITR** | Nhóm dữ liệu/hạ tầng được phân quyền | Business/Data/DR authority theo RPO/RTO | Điểm khôi phục, mất dữ liệu có thể có, fencing |
| **IAM/secret/WAF security action** | Security/platform được phân quyền | Security Lead và change authority tương ứng | Threat/risk, least privilege, audit, verification |
| **Break-glass access** | Chủ danh tính được ủy quyền theo cơ chế khẩn | Authority của luồng truy cập khẩn theo policy | Lý do, thời hạn, session recording/audit, thu hồi quyền |

**Một thay đổi có thể rơi vào nhiều loại**. Ví dụ traffic shift sang vùng dự phòng cũng là thay đổi nguồn ghi dữ liệu: không được chỉ áp quyền routing nếu có nguy cơ split-brain.

### 5.1. Một tình huống cụ thể cần nhiều ý kiến

SEV1 checkout lỗi vì retry storm. Đề xuất: tắt retry policy. Nếu retry chỉ ảnh hưởng request idempotent, runbook chuẩn có thể đủ. Nếu retry liên quan trạng thái thanh toán chưa rõ, Data Owner cần kiểm tra để bảo đảm không bỏ giao dịch hoặc thu trùng. Nếu rollback policy còn làm giảm WAF hoặc quyền API, Security Lead phải được tham vấn. **Các bên cần đưa ra kết luận về rủi ro thuộc phạm vi mình**, không phải chờ mọi người đồng ý về root cause.

## 6. Nguyên tắc phê duyệt nhanh nhưng có trách nhiệm

Một emergency decision hiệu quả tuân theo chu trình:

~~~mermaid
flowchart TD
    A["Xác nhận impact và SEV/rủi ro"] --> B["Chọn hành động có khả năng giảm hại"]
    B --> C["Xác định authority/preapproval và owner"]
    C --> D["Gói bằng chứng tối thiểu: lý do, scope, safety, expected"]
    D --> E{"Đáp ứng quyền và safety gate?"}
    E -- "Có" --> F["Phê duyệt có trace/ID hoặc áp quyền đã cấp trước"]
    E -- "Không" --> G["Chặn thao tác, tìm mitigation an toàn hoặc escalate"]
    F --> H["Thực thi có kiểm soát, ghi audit"]
    H --> I["Kiểm tra effective state, SLI và data invariants"]
    I --> J{"Kết quả đạt phạm vi?"}
    J -- "Không" --> K["Dừng/fallback, mở lại quyết định"]
    K --> D
    J -- "Có" --> L["Báo mitigated/restored theo bằng chứng"]
    L --> M["Đối soát tồn đọng, postmortem và action items"]
~~~

### 6.1. Thời gian phê duyệt là một phần của năng lực phục hồi

Nếu mất 40 phút để biết **ai** có quyền duyệt một rollback chuẩn, vấn đề không chỉ ở người trực: tổ chức thiếu authority map, người dự phòng hoặc pre-authorization. Cải tiến nên bao gồm:
- Owner/backup liên hệ rõ cho từng loại thay đổi.
- Runbook có safety gate và quyền thực thi được xác định trước.
- Cách hiển thị evidence ngắn ngay trong incident record.
- Cơ chế escalation nếu người duyệt chính không phản hồi.
- Bài diễn tập ở thời điểm không có đủ nhân sự.

Không cần một **SLA phê duyệt cố định** cho mọi loại rủi ro. Việc yêu cầu đồng thuận hai bên khi thay đổi dữ liệu không đảo được có thể chính đáng, nhưng một pause promotion đã được ủy quyền không nên bị chặn bởi cuộc họp không cần thiết.

### 6.2. Phê duyệt trước thao tác là mặc định; ngoại lệ phải có căn cứ

Quy trình tiêu chuẩn thường yêu cầu người có thẩm quyền quyết định **trước khi thực hiện**. Một số tổ chức cho phép:
- **Preapproved emergency action:** hành động trong runbook đã được ủy quyền từ trước với điều kiện rõ.
- **Automated safeguard:** hệ thống tự dừng rollout theo guardrail, đã được thiết kế và audit.
- **Break-glass path:** cơ chế đặc biệt cho tình huống cấp bách khi đường thường không dùng được, có quyền, giới hạn và audit theo chính sách.

**Phê duyệt hồi cứu không tự biến một hành động trái quyền thành hợp lệ.** Nếu chính sách có ngoại lệ khẩn cho tình huống nguy hiểm tức thời, phải ghi **căn cứ, điều khoản áp dụng, người đã dùng quyền, thời điểm, audit và thông báo ngay sau** theo quy trình. Không được viện dẫn sự cố chung chung để bỏ qua quyền và giấu thao tác.

## 7. Bằng chứng nào cần trước khi phê duyệt?

Người phê duyệt không thể chờ một báo cáo 20 trang trong lúc hệ thống đang lỗi; cần **gói bằng chứng vừa đủ để ra quyết định**, thường có thể đọc trong một bản tóm tắt ngắn.

| Mảnh bằng chứng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Impact** | Ai đang gặp lỗi, mức độ và tốc độ diễn biến? | Checkout good-event rate giảm ở region A từ 09:12 |
| **Evidence source** | Dữ kiện đến từ đâu, độ mới và giới hạn? | SLI dashboard + synthetic check + support |
| **Working hypothesis** | Hành động nhắm cơ chế nào, mức tin cậy ra sao? | Retry change có thể tăng calls lên provider |
| **Urgency** | Nếu chờ có thể thêm hại gì? | Pending transactions tăng, provider sát quota |
| **Proposed action** | Chính xác key/route/artifact/process nào sẽ đổi? | Revert payment.retry_count từ 5 về 2 |
| **Scope** | Region, service, tenant, cohort, environment và dependency nào? | Checkout API production region A, adapter liên quan |
| **Alternatives** | Có pause/flag-off/limit ít rủi ro hơn không? | Pause rollout, temporary load-shed |
| **Safety checks** | Có nguy cơ dữ liệu, bảo mật, capacity hay stateful side effects? | Idempotency check, downstream capacity |
| **Execution owner** | Ai đủ quyền và có kỹ năng thao tác? | Config on-call được phân công |
| **Expected signal** | Nếu đúng, metric/hành trình nào phải cải thiện? | Attempts/transaction giảm, success SLI tăng |
| **Stop/fallback** | Khi nào dừng, quay lại, giảm chức năng hoặc leo thang? | Duplicate state, provider saturation tăng |
| **Verification owner** | Ai xác minh runtime, dữ liệu và người dùng? | Technical lead + Data Owner |
| **Approval identity** | Ai có quyền và thông qua kênh nào? | Emergency approver trong change record |
| **Checkpoint** | Khi nào xem lại bằng chứng và kết luận? | Sau thời điểm hiệu lực + cửa sổ quan sát |

### 7.1. Tách fact, hypothesis và unknown

Một gói tốt nói:
- **Fact:** “Retry attempts trên adapter tăng sau 09:12; p95 provider latency tăng.”
- **Hypothesis:** “Config revision mới có thể khuếch đại retry.”
- **Unknown:** “Provider cũng có sự cố độc lập hay không; bao nhiêu giao dịch đã commit nhưng client timeout.”

Nếu giả thuyết chưa chắc, vẫn có thể cho phép **một mitigation có rủi ro thấp và đường kiểm chứng rõ**. Nhưng khi hành động có thể xóa dữ liệu hoặc nới quyền, ngưỡng bằng chứng/an toàn phải cao hơn. **Đừng biến giả thuyết thành fact chỉ để nhanh được duyệt.**

### 7.2. Không phải lúc nào cũng cần root cause

Phải phân biệt:
1. Bằng chứng đủ để biết **người dùng bị ảnh hưởng**.
2. Bằng chứng đủ để **thử một hành động giảm thiểu an toàn**.
3. Bằng chứng đủ để xác định **root cause và sửa lâu dài**.

Nhóm incident thường cần hành động ở bước 2 trước khi đạt bước 3. Tuy nhiên, nếu không biết dữ liệu cũ có thể được binary A đọc đúng hay không, đó là thiếu thông tin **liên quan trực tiếp tính an toàn của thao tác rollback** và không thể bỏ qua.

## 8. Bốn lớp bằng chứng theo vòng đời thay đổi

Đây là phần rất quan trọng để tránh câu “đã được duyệt nên đã xong”.

| Lớp | Câu hỏi | Bằng chứng gợi ý | Sai lầm nếu thiếu |
|---|---|---|---|
| **A — Decision evidence** | Ai phê duyệt quyết định nào, tại sao? | Change ID, scope, approver, time, risk, conditions | Không rõ quyền hoặc phạm vi được phép |
| **B — Execution evidence** | Ai thực hiện gì, ở đâu, khi nào? | Audit log, job ID, commit/artifact/config revision | “Đã bấm nút” nhưng không biết thao tác thật |
| **C — Effective-state evidence** | Runtime đã đi tới trạng thái dự kiến chưa? | Version labels, config effective, routes, job state, DB state | Job success nhưng instance/traffic chưa đổi |
| **D — Outcome evidence** | Người dùng và dữ liệu đã bớt chịu hại chưa? | SLI, traffic, end-to-end, invariants, reconciliation | Coi hệ thống xanh trong khi giao dịch vẫn sai |

### 8.1. Chuỗi bằng chứng minh họa

~~~text
DEC-17: Approver accepted controlled retry policy revert at 02:22
  -> CHANGE-17: Config service saved revision 48 at 02:24
  -> RUNTIME: 24/24 target instances effective revision 48 at 02:26
  -> USER OUTCOME: checkout completion improved by 02:31
  -> DATA: payment pending cases handed to reconciliation owner
  -> STATUS: IC declared restored for new transactions at 02:38
~~~

Số lượng 24/24 chỉ có ý nghĩa nếu inventory đã xác minh đầy đủ; những instance im lặng không được tự loại khỏi mẫu. “Checkout improved” phải kèm định nghĩa SLI, traffic và khoảng quan sát. **Approval không thay thế evidence của runtime và khách hàng.**

### 8.2. Bằng chứng là một chuỗi truy vết, không phải đống ảnh chụp màn hình

Một audit trail có giá trị có thể nối:
- Incident ID ↔ decision/change ID.
- Phương án ↔ commit/revision/job ID.
- Người duyệt ↔ thẩm quyền, scope và điều kiện.
- Người thao tác ↔ sự kiện runtime.
- Thời điểm effective ↔ SLI/hành trình.
- Hậu quả dữ liệu ↔ owner và kế hoạch đối soát.

Không cần gom bản ghi nhạy cảm vào một file chung. **Link tới hệ thống nguồn được phân quyền**, ghi hash hoặc revision không nhạy cảm và bảo toàn retention là cách giảm nguy cơ rò dữ liệu.

## 9. Phê duyệt dưới áp lực thời gian: một “decision packet” ngắn

Đây là mẫu tin nhắn có thể dùng khi kênh phê duyệt chính sách cho phép, **không thay quy trình cấp quyền**:

> **INC-EXAMPLE-707 / Emergency change request, 02:20 UTC+7**  
> **Impact:** checkout success giảm ở region A; retry vào provider tăng, dữ liệu pending đang được kiểm tra.  
> **Đề xuất:** chỉ hoàn nguyên payment.retry_count từ 5 về 2 trên checkout API production region A; không đổi DB schema, IAM hay route.  
> **Lý do khẩn:** tải provider tiếp tục tăng và người dùng chịu timeout.  
> **Safety:** giá trị 2 đã được kiểm chứng với API hiện tại; Data Owner xác nhận không replay payment unknown; capacity và telemetry có theo dõi.  
> **Expected:** attempts/business transaction giảm; checkout success tăng và tổng traffic không sụt.  
> **Stop:** lỗi dữ liệu, provider saturation tăng hoặc không xác minh được hiệu lực.  
> **Owner:** Config On-call; **Verification:** Technical Lead/Data Owner.  
> **Yêu cầu phê duyệt:** Emergency Change Authority chấp thuận đúng scope này hoặc nêu điều kiện/không chấp thuận; quyết định gắn với DEC-17.

Người duyệt nên trả lời với **scope gắn định danh**:

> **DEC-17, 02:22 UTC+7 — Approved** cho thay đổi payment.retry_count 5 → 2, production region A, theo safety/stop conditions đã ghi; người thực hiện là Config On-call. Việc mở rộng sang region B, thay route hoặc sửa dữ liệu yêu cầu đánh giá và quyết định riêng.

Đây là ví dụ. Trong tổ chức dùng ITSM/ticket và chữ ký điện tử, phải ghi thông tin trên **kênh có giá trị phê duyệt theo policy**; một câu chat không được tự coi là tương đương khi chính sách không cho phép.

## 10. Phân định các kiểu xác nhận và từ chối

Một quyết định không chỉ có hai chữ “OK/NO”.

| Trạng thái | Ý nghĩa | Hành động tiếp |
|---|---|---|
| **Approved within scope** | Được phép đúng hành động/phạm vi/điều kiện | Thực hiện và ghi audit |
| **Preauthorized** | Runbook/policy đã cấp quyền khi điều kiện kích hoạt đạt | Xác minh trigger, ghi dùng quyền và kết quả |
| **Conditionally approved** | Được phép sau khi đạt điều kiện | Bổ sung evidence; chưa thực hiện nếu điều kiện chưa đạt |
| **Denied** | Không được thực hiện theo scope hiện tại | Ghi lý do, chuyển phương án an toàn hoặc escalate |
| **Deferred pending evidence** | Thiếu thông tin thiết yếu | Chỉ lấy bằng chứng cần thiết; mitigation khác nếu có |
| **Escalated** | Vượt quyền người nhận | Chuyển đúng approver/authority theo policy |
| **Timed out / unavailable** | Người duyệt chưa phản hồi trong cửa sổ hợp lý | Dùng tuyến dự phòng, không mặc nhiên coi im lặng là đồng ý |
| **Emergency exception invoked** | Cơ chế đặc biệt được dùng theo điều khoản cụ thể | Ghi trigger/actor/expiry/audit và retrospective review như quy định |

### 10.1. Điều kiện phê duyệt không phải lời gợi ý

Nếu approver nói “chỉ region A và không thay database”, action owner không được tự mở thêm region B vì thấy region B cũng lỗi. Đó là **scope change**, cần đánh giá tác động, quyền và evidence bổ sung. Nếu thao tác đã thực hiện vượt scope, không xóa lịch sử; báo ngay sự thật và giảm nguy cơ phát sinh.

### 10.2. Không có phản hồi không phải chấp thuận

Nếu người phê duyệt chính không có mặt:
1. Xác nhận liên hệ đúng escalation path.
2. Chuyển approver dự phòng hoặc authority khác theo policy.
3. Xem hành động nào đã được preauthorized để giảm hại ngay.
4. Giới hạn blast radius bằng biện pháp an toàn trong quyền hiện tại.
5. Nếu có luồng break-glass hợp lệ, chỉ dùng khi **đúng điều kiện** và ghi ngay bằng chứng yêu cầu.
6. Không tự dùng sự im lặng làm “đã đồng ý”.

### 10.3. Ghi quyết định đúng thời gian

Các mốc cần có timezone:
- Khi đề xuất.
- Khi người có thẩm quyền chấp thuận/từ chối/đặt điều kiện.
- Khi bắt đầu và hoàn tất thao tác.
- Khi runtime effective.
- Khi xác minh tác động.
- Khi quyết định mở rộng/hoàn tác hoặc restored.

Ghi **event time** khác **log ingestion time** khi có độ trễ; tránh hợp thức hóa ngược thứ tự sau sự cố.

## 11. Cổng an toàn tối thiểu trước mọi emergency change

Một thay đổi được phê duyệt về mặt quy trình **chưa chắc đã đủ an toàn về kỹ thuật**. Trước khi thực hiện, technical lead và chủ hệ thống phải xác nhận những ràng buộc bắt buộc.

### 11.1. Cổng A — Tính đúng nghiệp vụ và dữ liệu

- Thay đổi có thể **ghi/xóa/chuyển trạng thái** dữ liệu, thanh toán, đơn hàng, quyền truy cập hoặc nội dung người dùng không?
- Nếu rollback code/config, phiên bản cũ có còn **đọc và ghi đúng** dữ liệu mới, schema hiện tại và event đã publish?
- Có request timeout nhưng provider đã hoàn tất giao dịch, cần **idempotency và reconciliation** không?
- Có migration, backfill hoặc queue consumer đang chạy cần **safe checkpoint**?
- Thao tác có làm mất audit, xóa DLQ, tạo duplicate charge, sai số dư hoặc chuyển trạng thái không hợp lệ?
- Nếu cần restore dữ liệu, RPO/RTO, replication, nguồn ghi duy nhất và chấp thuận mất dữ liệu có rõ?

**Không vượt qua cổng bằng câu “có backup là được”.** Backup tồn tại không đồng nghĩa restore không mất giao dịch hợp lệ sau mốc backup.

### 11.2. Cổng B — Bảo mật và quyền

- Credential/secret cũ có còn hợp lệ, chưa bị nghi lộ và được phép kích hoạt?
- IAM/WAF/network policy cũ có mở lại quyền quá rộng hoặc đường tấn công?
- Action owner có đúng quyền và nguyên tắc least privilege?
- Break-glass nếu dùng có thời hạn, audit, thông báo và cơ chế thu hồi?
- Bằng chứng đưa vào record có che dữ liệu riêng tư, token và nội dung nhạy cảm?

**Không vì outage mà tái kích hoạt một khóa đã bị thu hồi do nghi xâm phạm** nếu chưa qua thẩm quyền và đánh giá bảo mật.

### 11.3. Cổng C — Tác động lên hệ thống và phụ thuộc

- Region/cluster/service/tenant nào bị ảnh hưởng trực tiếp và gián tiếp?
- Stable pool và database/provider có chịu được traffic khi shift không?
- Có **autoscaling, GitOps, scheduled job, retry** nào tiếp tục thay đổi trạng thái?
- Cơ chế revert có tính nguyên tử không, hay có trạng thái apply từng phần?
- Có canary, staged rollout, giảm tải hoặc degraded mode để giới hạn blast radius?
- Nếu hành động sai, dừng/rollback/fix-forward an toàn bằng cách nào?

### 11.4. Cổng D — Có thể quan sát và xác minh

- Có đường đo **trước và sau**: revision, config effective, traffic, error rate, SLI và business journey?
- Có phân đoạn đủ đại diện: region, tenant, version, cohort, client?
- Có thể phát hiện **nguy cơ mất dữ liệu**, không chỉ HTTP 5xx?
- Có số mẫu hợp lệ và nguồn đo đang hoạt động không?
- Nếu metric quan trọng không sẵn, có nguồn thay thế được chấp nhận không?
- Ai có quyền tuyên bố hiệu quả và trong cửa sổ quan sát nào?

Nếu cổng quan sát không đạt, không nhất thiết mọi mitigation đều bị cấm; nhưng **không thể tiếp tục một hành động có rủi ro đáng kể như thể đã kiểm chứng**. Cần bổ sung tín hiệu hoặc chọn phương án ít rủi ro hơn.

### 11.5. Cổng E — Tính hợp lệ của quyết định

- Đã xác định **đúng authority** cho scope này?
- Approval có **thời điểm và tham chiếu** phù hợp, hay pre-authorization được viện dẫn đúng?
- Các điều kiện phê duyệt có được action owner hiểu lại?
- Có người kiểm tra độc lập khi rủi ro yêu cầu và chính sách quy định?
- Có escalation path khi action vượt scope?
- Có kế hoạch thông báo nội bộ/khách hàng phù hợp?

**Không dùng bảng checklist như một phép cộng điểm.** Một điểm không đạt về dữ liệu/bảo mật có thể khiến phương án không chấp nhận được dù các mục khác hoàn chỉnh.

## 12. Rủi ro hành động, rủi ro chờ và mức độ đảo ngược

Quyết định khẩn cần so sánh **hậu quả nếu làm**, **hậu quả nếu không làm** và **hậu quả nếu phương án không hiệu quả**.

| Trường hợp | Nếu chờ | Nếu làm | Điều kiện ra quyết định |
|---|---|---|---|
| **Pause promotion** | Canary lỗi lan sang nhiều người hơn | Có thể tạm chậm release, ít side effect | Thường có thể pre-authorize nếu guardrail rõ |
| **Flag-off luồng phụ** | Người dùng tiếp tục gặp bug | Mất một số chức năng hoặc session dang dở | Kiểm tra fallback và dữ liệu |
| **Revert retry count** | Provider tiếp tục nghẽn | Có thể chậm hoàn tất transaction hoặc tăng pending | Biết idempotency, downstream và expected signal |
| **Shift toàn vùng** | Người dùng tại vùng hỏng tiếp tục lỗi | Vùng đích quá tải, split-brain nếu có ghi | Capacity, replication/fencing, quyền vùng |
| **Restore database** | Dữ liệu hiện bị sai/không truy cập được | Có thể mất giao dịch hợp lệ sau restore point | Data/Business Authority, RPO/reconciliation |
| **Rotate secret khẩn** | Secret hết hạn hoặc bị lộ tiếp tục tạo rủi ro | Client chưa cập nhật, auth lỗi | Security review và fallback phù hợp |
| **Sửa hotfix production** | Tác động đang diễn ra | Regression, code chưa test, release conflict | Review/test/canary và đường stop |

### 12.1. Một phép ước lượng minh họa về chi phí chờ

Giả sử 1.500 giao dịch hợp lệ/phút, tỷ lệ thất bại hiện 8%, mức nền bình thường 0,5%. Nếu lưu lượng và tỷ lệ giữ nguyên trong 12 phút:

\[
1\,500 \times (0{,}08 - 0{,}005) \times 12
= 1\,350\ \text{giao dịch thất bại vượt mức nền}.
\]

Đây là **ước lượng theo giao dịch**, không phải số khách hàng riêng biệt hoặc tổn thất tài chính được xác minh. Retry có thể làm tăng request count; transaction có trạng thái unknown có thể đã thành công tại provider. Phép tính giúp nhìn thấy tác động của việc chờ, **không cho phép bỏ qua cổng an toàn dữ liệu**.

### 12.2. Khả năng đảo ngược là một phổ, không phải nút Undo

- **Tương đối dễ đảo:** cấu hình không có side effect đã được thử revert, pause promotion.
- **Đảo một phần:** routing có session cũ, feature flag đã tạo record hoặc replay queue.
- **Khó đảo:** migration thay schema và dữ liệu, chuyển nguồn ghi, rekey.
- **Không thể đảo nguyên trạng:** email/webhook đã gửi, thanh toán đã commit, thông tin đã bị xóa không có bản sao, secret đã lộ.

Đối với hành động khó đảo, cần **ngưỡng kiểm chứng, thẩm quyền và kế hoạch đối soát cao hơn**, hoặc chọn một bước mitigation khác tạm thời.

### 12.3. “Nhỏ” theo số dòng chưa chắc nhỏ theo blast radius

Một thay đổi một dòng:
- Đặt retry count từ 2 lên 10 cho hàng triệu request.
- Mở IAM policy cho toàn bucket.
- Chuyển default currency.
- Đổi database connection limit.
- Tắt một rule xác thực.

Nó có thể ảnh hưởng nhiều người hơn một hotfix dài được giới hạn canary. **Đánh giá theo mức thực thi và side effect**, không dùng kích thước diff làm mức rủi ro duy nhất.

## 13. Hồ sơ rủi ro và quyết định có điều kiện

Trong tình huống thiếu thông tin, người phê duyệt có thể ra quyết định **có điều kiện**, tránh hai thái cực “duyệt vô điều kiện” và “chờ đủ root cause”.

### 13.1. Ví dụ phê duyệt có điều kiện

> Cho phép giảm retry count từ 5 về 2 **chỉ tại region A**, sau khi Technical Lead xác nhận metric attempts-per-transaction còn đủ dữ liệu và Data Owner xác nhận không chạy replay unknown payment. Nếu sau khi có hiệu lực provider saturation tăng hoặc giao dịch trùng xuất hiện, dừng mở rộng và báo IC. Không được tự chuyển route sang region B trong cùng approval.

Điều kiện cần **kiểm chứng trước khi thực hiện** hoặc gắn thành guardrail hậu thao tác tùy bản chất. Không ghi “được duyệt với điều kiện” rồi coi phần điều kiện là tùy chọn.

### 13.2. Phân tách các bất định

| Bất định | Có thể xử lý ra sao? |
|---|---|
| Chưa biết config change có phải root cause | Mitigation thấp rủi ro có phép thử, ghi rõ hypothesis |
| Chưa biết binary cũ đọc dữ liệu mới | Test old-reader/new-data; chặn rollback nếu safety critical |
| Chưa biết stable pool có đủ capacity | Load/capacity evidence, staged routing hoặc degrade |
| Chưa biết provider đã commit payment | Reconciliation; không replay mù |
| Chưa biết tất cả client đã nhận flag-off | Đo effective evaluation, có server-side safeguard |
| Chưa có telemetry về data integrity | Bổ sung nguồn đo/SME; tránh thao tác có nguy cơ ghi sai |
| Không rõ authority cho restore dữ liệu | Escalate đúng owner; không tự nhận quyền |

**Không phải mọi điều chưa biết đều chặn hành động**, nhưng mọi điều chưa biết ảnh hưởng đến tính an toàn của chính hành động phải được xử lý hoặc cô lập.

## 14. Emergency change trong thời gian change freeze

Một change freeze được công bố vì incident không nên vô tình **ngăn đường khôi phục**.

| Tình huống | Có thể cho phép trong freeze? | Điều kiện |
|---|---|---|
| Release tính năng không liên quan | Thường hoãn | Không tăng biến số lúc hệ thống không ổn định |
| Revert config gây suy giảm | Có thể là emergency exception | Authority, safety gate, scope và expected signal |
| Rollback tương thích đã diễn tập | Có thể được pre-authorize hoặc phê duyệt nhanh | Data/runtime compatibility, audit |
| Scale capacity để giữ luồng trọng yếu | Có thể cần | Downstream/quota, rủi ro và kiểm chứng |
| Thay schema tối ưu dài hạn | Thường hoãn | Chỉ làm nếu thật sự cần phục hồi và được duyệt |
| Rotation chứng chỉ sắp hết hạn | Đánh giá mức khẩn và rủi ro hoãn | Security owner, kiểm chứng propagation |
| Backup và monitoring | Thường giữ | Điều chỉnh tải nếu chính chúng gây hại, có đánh giá |
| Xóa DLQ để giảm dashboard đỏ | Không phải mitigation hợp lệ nếu không có căn cứ | Có thể mất bằng chứng và dữ liệu |
| Emergency security isolation | Có thể cần ngay | Security authority và tác động dịch vụ |

### 14.1. Một thay đổi được duyệt không tự nới freeze

Approval cho config rollback **không** cho phép nhóm khác tự deploy feature mới, chỉnh database hay thay route ngoài phạm vi. Sau khi incident restored, IC/change authority theo chính sách quyết định **nới freeze từng phần**, kiểm tra backlog change và guardrail.

### 14.2. Chặn automation ngoài dự kiến mà không vô hiệu hóa bảo vệ

Trong emergency change, cần kiểm tra:
- CI/CD promotion đang tự chạy?
- GitOps controller có thể ghi đè fix tạm?
- IaC apply và scheduled jobs đang hoạt động?
- Autoscaler/backup/alerting nào cần tiếp tục?
- Một thay đổi thủ công có tạo drift phải hòa giải sau incident?

Không dừng tất cả controller chỉ vì muốn “đứng yên”. Hãy đánh giá **tác dụng của từng cơ chế**, nguồn sự thật và lộ trình phục hồi trạng thái chuẩn.

## 15. Truyền đạt quyết định phê duyệt qua kênh đáng tin

Với người phê duyệt và action owner, thông tin cần **có thể được xác thực và truy vết**, không cần dài dòng.

### 15.1. Kênh chính thức và dự phòng

Tùy tổ chức, kênh có thể là:
- ITSM/change ticket có approval record.
- Nền tảng incident tích hợp approval.
- Kênh chat khẩn có identity và audit được policy chấp nhận.
- Cơ chế API/runbook preauthorization.
- Break-glass request với session recording/approval flow.

Nếu chat **không được công nhận là phương tiện chấp thuận**, một câu “OK” trong chat chỉ là tham vấn, chưa thay thế approval chính thức. Nếu hệ thống ITSM mất khả dụng, cần dùng **kênh dự phòng đã định nghĩa**, không tự tạo bằng chứng giả.

### 15.2. Mẫu câu ngắn khi yêu cầu

> “Xin phê duyệt DEC-17 trong INC-707: revert riêng retry_count 5 → 2 ở region A production; không đụng schema hoặc IAM. Impact: checkout failures và provider saturation tăng. Data Owner đã xác minh hạn chế retry không replay unknown transactions. Expected: attempts/transaction giảm và checkout success tăng; stop nếu data error hoặc saturation tăng. Thực hiện bởi Config On-call, xác minh bởi Technical Lead. Anh/chị có thẩm quyền phê duyệt đúng scope này không?”

Câu cuối **kiểm tra authority**, tránh lấy sự đồng ý của một người không có quyền làm bằng chứng hợp lệ.

### 15.3. Xác nhận lại trước thao tác

Người thực hiện nên nói ngắn:

> “Đã nhận approval DEC-17, chỉ thay payment.retry_count 5 → 2 tại region A. Tôi sẽ xác nhận revision và scope trước khi áp dụng, theo dõi attempts/transaction, checkout SLI, data errors; sẽ dừng nếu điều kiện X xuất hiện.”

**Read-back** đặc biệt hữu ích trong tình huống căng thẳng và khi một quyết định chứa nhiều số/region tương tự nhau. Không biến nó thành cuộc họp thêm: câu xác nhận phải chính xác và ngắn.

### 15.4. Phê duyệt bằng lời nói trong cuộc gọi

Nếu quy trình công nhận lời nói qua incident bridge:
- Nhắc rõ tên/role và authority.
- Nhắc action ID/scope và điều kiện.
- Scribe ghi thời điểm và người xác nhận.
- Nếu có recording được phép, giữ theo retention policy.
- Sau đó cập nhật record chính thức đúng cách, phân biệt **thời điểm phê duyệt thực** với **thời điểm nhập record**.

Không ghi giả “đã được duyệt lúc 02:00” nếu phê duyệt thực sự lúc 02:12. Sự minh bạch thời điểm quan trọng cho audit và postmortem.

## 16. Break-glass: quyền đặc biệt có thời hạn, không phải miễn trừ mọi kiểm soát

**Break-glass** là cơ chế được thiết kế để truy cập/thực thi khi đường thông thường không khả dụng hoặc khi rủi ro cấp bách đáp ứng điều kiện chính sách. Nó không nên trở thành đường mặc định vì quy trình bình thường hơi bất tiện.

### 16.1. Các rào chắn nên có

| Rào chắn | Lợi ích |
|---|---|
| **Trigger/điều kiện rõ** | Ngăn dùng vì tiện lợi hơn là thực sự khẩn |
| **Danh tính cá nhân xác thực** | Biết ai dùng quyền, không chia sẻ tài khoản chung |
| **Quyền tối thiểu trong phạm vi cần** | Giảm blast radius dù dùng quyền khẩn |
| **Time-bound elevation / expiration** | Không để quyền cao tồn tại vô thời hạn |
| **Audit/session log** | Có thể tái dựng thao tác và kiểm tra sử dụng hợp lệ |
| **Thông báo/giám sát độc lập** | Phát hiện sử dụng bất thường và hỗ trợ trong sự cố |
| **Revoke/cleanup** | Đóng đường khẩn sau khi xong |
| **Retrospective review** | Học hỏi, xác minh điều kiện dùng quyền, không sửa lịch sử |
| **Test định kỳ** | Đảm bảo break-glass hoạt động khi thực sự cần |

### 16.2. Khi người phê duyệt không thể liên hệ

Không có câu trả lời chung kiểu “nếu SEV1 thì cứ break-glass”. Cần:
1. Thử tuyến approver chính và dự phòng theo quy trình.
2. Xác định hành động nào đã được preauthorized mà không cần elevating quyền.
3. Đánh giá **hậu quả nếu chờ** và **rủi ro của quyền khẩn**.
4. Kiểm tra điều khoản chính sách cho phép khởi động break-glass khi nào.
5. Nếu đủ điều kiện, ghi rõ lý do, người dùng quyền, phạm vi, thời hạn và audit; thông báo authority ngay theo quy định.
6. Sau thao tác, xác minh khôi phục và thu hồi quyền.
7. Mở retrospective review có bằng chứng, không chỉnh sửa thời điểm và nội dung đã xảy ra.

### 16.3. Những điều break-glass không hợp thức hóa

- Truy cập dữ liệu cá nhân ngoài phạm vi cần cho incident.
- Xóa hoặc sửa audit log để che thao tác.
- Bật credential đã bị thu hồi do nghi xâm phạm mà không đánh giá.
- Sửa số dư khách hàng không theo quy trình dữ liệu.
- Tự mở quyền admin toàn tổ chức khi chỉ cần thao tác một service.
- Cố tình tránh người phê duyệt vì phương án bị từ chối.

Nếu break-glass thường xuyên phải dùng để thực hiện việc vận hành hàng ngày, cần **cải tiến IAM và quy trình ủy quyền**, không bình thường hóa quyền cao không kiểm soát.

## 17. Thay đổi khẩn cấp có dữ liệu hoặc trạng thái khó đảo ngược

Đây là loại tình huống dễ gây hậu quả lâu dài nhất. Một quyết định “rollback bản ứng dụng” có thể vô tình kéo theo data migration, replay event hoặc restore snapshot; chúng **không phải cùng một thao tác**.

### 17.1. Tách rõ loại hành động

| Hành động | Điều thay đổi | Bằng chứng thêm cần có |
|---|---|---|
| **Redeploy artifact cũ** | Logic thực thi | Data/schema/event compatibility, client contracts |
| **Revert config/flag** | Hành vi xử lý | State machine, TTL, side effects, effective scope |
| **Run migration** | Schema hoặc dữ liệu lưu trữ | Checkpoint, invariants, lock, DML effects, backup |
| **Direct data repair** | Bản ghi cụ thể | Quy tắc nghiệp vụ, audit, idempotency, chứng cứ điều chỉnh |
| **Replay queue** | Thực thi lại event/job | Đã ack/commit chưa, deduplication, outbox/inbox |
| **Restore backup/PITR** | Dữ liệu tại một mốc thời gian | RPO/RTO, transactions sau mốc, external system consistency |
| **Failover writer** | Nguồn ghi có thẩm quyền | Replication, fencing, split-brain, transaction correctness |

Không để một approval “sửa checkout” mơ hồ cho phép mọi thao tác trong bảng. **Mỗi hành động vượt rủi ro ban đầu cần quyết định mới** hoặc đã nằm trong scope rõ của phê duyệt.

### 17.2. Ví dụ: client timeout không bằng giao dịch thất bại

Một HTTP request tới payment provider timeout sau 2 giây, nhưng provider có thể đã xử lý thành công lúc 2,5 giây. Nếu khôi phục dịch vụ bằng cách replay tất cả request timeout, có nguy cơ thu tiền hai lần.

Trước khi phê duyệt xử lý dữ liệu:
- Xác định business transaction ID và idempotency key.
- Xem nguồn trạng thái có thẩm quyền của provider/ledger.
- Phân loại success/failed/pending/unknown.
- Chỉ retry/compensate theo quy tắc đã phê duyệt và có audit.
- Giữ hồ sơ giao dịch chưa chắc chắn để đối soát.

Dữ liệu tài chính và nghĩa vụ pháp lý có thể đòi quyền phê duyệt đặc biệt. **Không có khuyến nghị nào trong bài cho phép chỉnh trực tiếp bảng giao dịch production không có thẩm quyền.**

### 17.3. Dry-run không phải bằng chứng tuyệt đối

Một script sửa dữ liệu có thể dry-run tốt trên dữ liệu mẫu nhưng production có cạnh tranh ghi, lock, constraint, event mới. Nếu phải thực hiện:
- Dùng dữ liệu đại diện và test boundary.
- Định nghĩa tập record đúng scope; không chạy UPDATE không kiểm soát.
- Tính đến transaction isolation, concurrency và partial failure.
- Có checksum/count/reconciliation trước–sau phù hợp.
- Có phương án dừng hoặc bù đắp nếu không đảo ngược được.
- Ghi chính xác người/authority, thời điểm và phạm vi.

## 18. Thay đổi bảo mật khẩn và xung đột giữa availability với security

Một WAF rule có thể đang chặn nhầm thanh toán hợp lệ; revert nguyên policy cũ giúp SLI tăng nhưng cũng có thể mở lại đường tấn công. Một secret rotation có thể làm dịch vụ lỗi; quay về secret cũ có thể nguy hiểm nếu secret ấy đã bị lộ.

**Không đánh đổi bảo mật bằng một nút revert tự động khi hậu quả đã được biết.**

### 18.1. Ma trận quyết định ví dụ

| Tình huống | Phương án có thể xét | Không được suy |
|---|---|---|
| WAF false positive trên endpoint thanh toán | Exception hẹp, có TTL/giám sát, Security review | Tắt toàn bộ WAF là cách duy nhất |
| Credential mới làm 401, credential cũ đã bị lộ | Cấp credential mới hợp lệ, điều chỉnh identity/permission đúng | Bật lại secret cũ là an toàn |
| IAM policy quá hẹp gây 403 | Bổ sung quyền tối thiểu cần thiết có audit | Revert policy admin cũ không rủi ro |
| Lỗ hổng đang bị khai thác | Cô lập/patch/route-off khẩn theo authority | Chờ hết change freeze mới xử lý |
| Security monitoring gây quá tải | Điều chỉnh theo phạm vi và giữ audit quan trọng | Xóa log hoặc tắt toàn bộ detection là an toàn |

### 18.2. Hai mục tiêu phải đồng thời xuất hiện trong approval

Phê duyệt nên nói **khôi phục chức năng nào** và **giới hạn an ninh nào không được vượt**. Nếu lựa chọn làm tăng exposure bảo mật, cần xác nhận rủi ro và authority có quyền, không dùng việc “user đang lỗi” làm lý do tự chấp thuận quyền rộng.

### 18.3. Bằng chứng nhạy cảm phải được bảo vệ

Ghi được:
- Mã rule, policy version, key version không nhạy cảm, service identity, change ID.
- Kết quả truy cập được phép/bị chặn trong scope kiểm tra.
- Dấu vết ai phê duyệt, khi nào và vì sao.

Không đưa:
- Private key, token, mật khẩu, dump dữ liệu khách hàng.
- Full session cookie, số thẻ hay ảnh chụp bí mật.
- Danh sách tài khoản nhạy cảm vào kênh công khai.

Audit có thể dẫn tới hệ thống lưu chứng cứ bảo mật riêng với quyền phù hợp; không vì muốn “minh bạch” mà tạo rò rỉ dữ liệu.

## 19. Thực hiện thay đổi: chuẩn bị, thao tác, quan sát, quyết định lại

Một emergency change nên được điều phối như **một thử nghiệm có kiểm soát nhằm giảm hại**, không phải một lệnh “thử xem có hết lỗi không” vô hạn.

### 19.1. Trước thao tác

1. Ghi **baseline impact và phạm vi**: SLI, traffic, data/queue, saturation.
2. Ghi **exact target**: artifact digest, config keys, current/target values, region/cohort.
3. Xác nhận **approval ID/authority**, điều kiện và người thực thi.
4. Kiểm tra **change khác đang chạy**, bao gồm GitOps, IaC, job nền và thao tác thủ công.
5. Kiểm tra **preconditions**: backup khi cần, capacity, compatibility, security.
6. Chỉ rõ **expected signal, stop condition, fallback** và ai quyết định tiếp theo.
7. Xác định **khoảng quan sát** tương ứng TTL, request duration, retries, queue.

### 19.2. Trong thao tác

- Một action owner thực hiện đúng scope.
- Dùng cơ chế chuẩn/audited, không tự sửa trạng thái ngoài nguồn quản lý nếu có đường an toàn.
- Thông báo mốc bắt đầu và các bước có side effects.
- Ghi job ID, revision, config effective hoặc resource generation.
- Nếu công cụ báo partial apply hoặc lỗi, **dừng suy luận “thao tác không xảy ra”**; có thể một số tài nguyên đã đổi.
- Không cho nhóm khác chỉnh cùng resource không điều phối.
- Nếu cần hành động song song để cứu dịch vụ, IC ghi owner, phạm vi và phụ thuộc.

### 19.3. Sau thao tác

- Xác minh **runtime thực** chứ không chỉ pipeline thành công.
- Theo dõi SLI/traffic theo cohort và số mẫu.
- Xem data invariants, provider/DB capacity, queue/DLQ, pending transactions.
- Nếu tín hiệu khác kỳ vọng, **đánh giá lại giả thuyết và fallback**, không lặp thao tác mù.
- Ghi kết luận theo phạm vi: not effective, partially mitigated, mitigated, restored.
- Giao residual risk có chủ sở hữu và mốc cập nhật.

### 19.4. Một thao tác có thể thành công về mặt kỹ thuật nhưng thất bại về mục tiêu

Ví dụ: flag-off được nạp trên tất cả Pod, nhưng lỗi vẫn tăng vì provider bên ngoài suy giảm. **Execution success** là sự thật; **mitigation failure** cũng là sự thật. Không cần đổ lỗi cho người đề xuất nếu quyết định ban đầu có giả thuyết hợp lý và rủi ro được kiểm soát. Cần dùng dữ kiện mới điều chỉnh kế hoạch.

## 20. Khi scope hoặc giả thuyết đổi giữa lúc thực thi

Một approval chỉ có giá trị trong **phạm vi, mục tiêu, điều kiện và rủi ro** đã được chấp thuận. Những tình huống sau cần đánh giá bổ sung:

| Tình huống | Có còn cùng approval? | Phản ứng phù hợp |
|---|---|---|
| Chỉ thay retry count đã được duyệt, đúng region | Có nếu điều kiện giữ nguyên | Thực hiện và kiểm chứng |
| Muốn áp thêm region B | **Scope mở rộng** | Bổ sung impact/capacity và phê duyệt theo policy |
| Từ config revert chuyển sang sửa dữ liệu | **Khác loại rủi ro** | Dừng; Data/Business Authority và kế hoạch mới |
| Hotfix ban đầu chỉ một module, sau sửa cả auth | **Rủi ro bảo mật mới** | Security review/approval bổ sung |
| Pipeline tự triển khai thêm stage ngoài kế hoạch | Không tự coi là đã duyệt | Chặn promotion, điều tra control plane và audit |
| Không đủ telemetry để kiểm chứng hậu thay đổi | Không đáp ứng verification gate | Giữ giới hạn, tìm nguồn đo, không mở rộng mù |
| Đã đạt stop condition về data corruption | Không được tiếp tục promotion | Dừng/mitigate/escalate theo chính sách |
| Người duyệt hết ca và scope vẫn unchanged | Approval không tự mất hiệu lực nếu policy không quy định | Bàn giao owner, checkpoint, quyền và audit rõ |

### 20.1. Đừng dùng approval cũ để che thay đổi mới

Nếu tác động nghiêm trọng khiến phải mở rộng gấp, hãy **mở decision mới ngắn** gắn với record cũ: khác phạm vi nào, lợi ích/rủi ro mới, ai duyệt và người thực hiện. Không tự sửa ngược record cũ như thể ban đầu đã được duyệt rộng.

### 20.2. Đừng vô tình gia hạn emergency access

Một quyền break-glass có thời hạn có thể hết trong lúc incident chưa phục hồi. Người vận hành phải theo đúng cơ chế gia hạn hoặc chuyển quyền, không dùng tài khoản khác để lách expiration. Audit phải thể hiện **chuỗi người dùng quyền và khoảng hiệu lực**, không phải chia sẻ credential.

## 21. Kiểm chứng khôi phục: người dùng, dữ liệu, phụ thuộc và độ ổn định

Một emergency change được xem là **thực hiện đầy đủ** khi nó có quyết định, thao tác và kiểm chứng hậu điều kiện; không phải khi change ticket chuyển “Implemented” mà dịch vụ còn lỗi.

| Lớp | Cần quan sát | Không được suy |
|---|---|---|
| **Control plane** | Approval, revision/commit/job ID và trạng thái triển khai | Job success = mọi runtime đã nhận |
| **Runtime effective** | Version/config/route thực trên instance và cohort | Desired state = observed state |
| **User traffic** | Request volume, client/ingress signals, vùng/tenant | Error 0% khi không có request = restored |
| **Business journey** | Checkout/đăng nhập/tạo đơn thật sự đúng | HTTP 200 = giao dịch đúng |
| **SLI/SLO** | Good/bad theo phiên bản và cửa sổ hiện tại | SLO 30 ngày còn đạt = không có incident |
| **Data integrity** | Payment state, duplicate/missing, ledger mismatch, pending | Không thấy 5xx = không hỏng dữ liệu |
| **Async tasks** | Queue age, lag, DLQ, retries, jobs từ cấu hình cũ | HTTP route mới = worker cũ dừng |
| **Capacity/dependency** | DB/provider saturation, routing, replication lag | Traffic chuyển là không còn rủi ro |
| **Stability** | Quan sát đủ TTL, session, retry, batch, business cycle | Một synthetic probe pass = toàn hệ thống khỏe |
| **Residual work** | Owner, hạn và trạng thái reconciliation/customer ticket | Declared restored = mọi hậu quả đã xong |

### 21.1. Tách các mốc trạng thái

- **Approved:** được phép thực hiện thay đổi đã nêu.
- **Executed:** thao tác được gửi và hệ thống xử lý theo audit.
- **Effective:** runtime/traffic/state áp dụng đúng trong phạm vi xác minh.
- **Mitigated:** tác động đã giảm đáng kể hoặc được giới hạn.
- **Restored:** hành trình chính đã phục hồi theo phạm vi và điều kiện được xác minh.
- **Permanent fix complete:** cơ chế lỗi và phòng vệ dài hạn đã được sửa và kiểm thử.

**Sáu mốc khác nhau**, có thể xảy ra vào thời điểm khác nhau. Communications Lead không được nói “đã khôi phục” chỉ vì người phê duyệt đã đồng ý.

### 21.2. Một quyết định thực thi có thể cần theo dõi hậu quả lâu hơn incident

Ví dụ emergency fix ngăn thanh toán thất bại mới nhưng để 74 giao dịch trong trạng thái chưa xác định. Có thể công bố **restored cho luồng mới** nếu có bằng chứng, đồng thời giao Payment Operations đối soát 74 giao dịch theo quy trình với mốc cập nhật. Không tự đóng các case chỉ vì dashboard phục hồi.

## 22. Bằng chứng không phải dữ liệu nhạy cảm và không được chỉnh lịch sử

Đặc biệt với incident khẩn, việc thu đủ chứng cứ phải **cân bằng quyền riêng tư và bảo mật**.

### 22.1. Lưu gì trong record chung?

- Incident/change/decision ID.
- Người/role phê duyệt, thời điểm, kênh có giá trị theo policy.
- Mục tiêu, tác động, scope, lý do, giả thuyết và unknowns.
- Artifact hash/digest, config revision, pipeline job IDs.
- Link dashboard/audit có phân quyền.
- Tóm tắt dữ liệu: số lượng giao dịch pending, cohort/region tổng hợp, error rate kèm mẫu.
- Expected signals, stop/fallback, kết quả trước/sau và owner follow-up.

### 22.2. Giữ ở hệ thống riêng có quyền phù hợp

- PII, thông tin tài chính từng khách hàng.
- Secret/key/token, private certificate, session cookie.
- Full database dump, nội dung tin nhắn cá nhân.
- Dữ liệu bảo mật về exploit chưa được phép phổ biến.
- Recording/trace nhạy cảm có chính sách retention khác.

Có thể tham chiếu bằng **case ID hoặc secure link**, không copy dữ liệu gốc sang incident chat. Khi postmortem, chỉ dùng dữ liệu đã được phép và cần thiết cho học hỏi.

### 22.3. Những lỗi audit khó chấp nhận

- Backdate thời điểm phê duyệt để làm như approval có trước.
- Chỉnh sửa scope của quyết định ban đầu sau thao tác.
- Xóa log thủ công do sợ bị quy lỗi.
- Mạo nhận người khác đã chấp thuận.
- Nói “runbook approved” nhưng không có bản/điều kiện áp dụng.
- Dùng một decision ID cho nhiều hành động rủi ro khác loại mà không ghi mở rộng.

Postmortem không đổ lỗi **không có nghĩa bỏ qua sự thật**. Nó khuyến khích nêu rõ thao tác, bối cảnh, điều kiện hệ thống và cải tiến để lần sau đúng hơn.

## 23. Case study A: revert retry policy trong một SEV1

**Tình huống giả định:** checkout có phiên bản ứng dụng ổn định, nhưng remote config mới đổi số lần retry tối đa từ 2 lên 5. Provider latency tăng, nhiều request timeout. Hệ thống có runbook revert config đã diễn tập, nhưng vì các giao dịch thanh toán có thể hoàn tất dù client timeout, cần Data Owner xác nhận nguy cơ replay.

### 23.1. Timeline và quyết định

| Giờ (UTC+7) | Sự kiện/bằng chứng | Quyết định hợp lý |
|---|---|---|
| **02:10** | Config revision 47 bắt đầu có hiệu lực ở region A | Ghi marker và scope |
| **02:15** | Checkout success giảm, provider attempts/transaction tăng | Triage SLI, kiểm tra traffic/mẫu số |
| **02:17** | On-call nhận alert, support thấy pending payments | Phân SEV và đánh giá data risk |
| **02:19** | IC được chỉ định; release owner giữ promotion | Tránh mở rộng biến số |
| **02:20** | Technical Lead đề xuất revert retry 5 → 2 trong region A | Chuẩn bị gói evidence |
| **02:21** | Data Owner xác nhận revert không tự replay các giao dịch unknown; queue vẫn cần theo dõi | Đạt điều kiện dữ liệu trong phạm vi |
| **02:22** | Emergency approver duyệt đúng scope và stop conditions | Decision DEC-17 có time, authority |
| **02:24** | Config Owner tạo revision 48 với retry=2 | Execution evidence, chưa phải restored |
| **02:26** | 24/24 instance trong inventory có effective revision 48 | Runtime evidence, kiểm tra override |
| **02:29** | Attempts per business transaction giảm, provider saturation giảm | Hỗ trợ giả thuyết kỹ thuật |
| **02:32** | Checkout SLI luồng mới phục hồi, traffic không giảm bất thường | Quan sát thêm và xác minh dữ liệu |
| **02:38** | IC công bố restored cho giao dịch mới; còn 74 giao dịch pending cần đối soát | Trạng thái rõ, giao owner |
| **Sau đó** | Postmortem và test guardrail trước lần đổi retry tiếp | Cải thiện phòng vệ |

Mọi thời điểm và số liệu chỉ minh họa cách suy luận, không khẳng định sự kiện có thật.

### 23.2. Những gì approver cần biết trong phút 02:22

**Không cần** chứng minh tuyệt đối rằng revision 47 là root cause. Cần biết:
- Tác động người dùng hiện tại và tốc độ tăng.
- Cơ chế kỹ thuật hợp lý: retry nhiều hơn → tăng tải provider → timeout.
- Revert chỉ đổi một key có giá trị cũ từng được test trong điều kiện hiện tại.
- Data Owner đã kiểm tra ngữ nghĩa giao dịch và không có bước replay unknown.
- Có người đúng quyền thao tác, có expected metrics và stop/fallback.
- Cách xác minh vùng A đã nhận revision 48 và user journey tốt lên.

### 23.3. Vì sao một câu “đã lưu revision 48” là chưa đủ?

Revision được lưu có thể chưa nạp ở tất cả Pod, một environment override có thể thắng remote config, các worker đã bắt đầu với snapshot cũ vẫn đang retry. Sau thao tác, kỹ sư phải đo **effective value theo scope, attempts/transaction, SLI và data invariants**. Kết quả thất bại cũng là bằng chứng cần giữ, không nên lặp revert vô hạn.

### 23.4. Nếu region B cũng lỗi?

Approval DEC-17 chỉ cho region A. Cần cập nhật phân đoạn impact, capacity và xem có cùng cơ chế không, rồi **xin quyết định mở rộng scope** hoặc áp dụng preauthorization riêng nếu policy cho phép. Không tự chuyển DEC-17 thành “all regions” sau khi đã thao tác.

## 24. Case study B: yêu cầu sửa trực tiếp dữ liệu thanh toán

**Tình huống giả định:** sau một lỗi timeout, 380 giao dịch hiển thị UNKNOWN. Một kỹ sư đề xuất cập nhật tất cả thành FAILED để “giải phóng khách hàng thử lại”. UI có thể phục hồi nhanh, nhưng provider có thể đã charge thành công một phần giao dịch.

### 24.1. Lỗi rủi ro trong phương án ban đầu

| Giả định | Vì sao nguy hiểm |
|---|---|
| Timeout nghĩa là FAILED | Provider có thể commit sau khi client đã timeout |
| UPDATE 380 rows “chỉ là hotfix dữ liệu” | Đây là thay đổi trạng thái nghiệp vụ có thể khó đảo |
| Có backup nên có thể sửa thử | Restore có thể mất giao dịch hợp lệ sau backup |
| IC đồng ý là đủ | Data/Business Authority có thể cần chấp thuận theo policy |
| Nếu SLI xanh là thành công | Dữ liệu vẫn có thể sai hoặc thu tiền trùng |
| Chạy lệnh nhanh thì không cần audit | Không có cách đối soát ai sửa record nào, vì sao |

### 24.2. Quy trình phù hợp hơn

1. **Không duyệt** thao tác chuyển toàn bộ UNKNOWN → FAILED chỉ dựa trên timeout.
2. Domain/Data Owner xác định **nguồn trạng thái có thẩm quyền** và invariant.
3. Phân loại đã thành công/thất bại/pending/unknown bằng transaction ID và provider reference.
4. Dùng idempotency để tránh thu trùng khi yêu cầu được thực hiện tiếp.
5. Tách **biện pháp giảm tác động luồng mới** (ví dụ flag-off retry lỗi) khỏi **việc đối soát dữ liệu cũ**.
6. Nếu cần sửa record thật, chuẩn bị phạm vi chính xác, review script, test, audit, backup/checkpoint, transaction semantics, authority và phép kiểm chứng.
7. Giữ số trường hợp chưa thể phân loại và giao owner cho xử lý thủ công theo policy.
8. Truyền thông khách hàng về trạng thái đang kiểm tra, không yêu cầu retry mù.

### 24.3. Quyết định mẫu

> **DENIED — DEC-21:** Không chấp thuận đổi tất cả UNKNOWN thành FAILED vì chưa biết trạng thái có thẩm quyền và nguy cơ ghi sai/thu trùng. Cho phép tiếp tục **biện pháp giảm tác động không sửa dữ liệu** đã được ủy quyền; yêu cầu Data Owner/Payment Operations lập kế hoạch đối soát và trình phê duyệt riêng cho những record cần sửa, kèm bằng chứng và audit.

Một quyết định **từ chối hành động nguy hiểm** vẫn có thể là **một quyết định ứng phó tốt**, nhất là khi đồng thời đưa ra đường giảm hại cho người dùng.

### 24.4. Nếu cần quyết định nhanh hơn?

Thiết kế trước **data repair runbook theo nhóm lỗi đã biết** và preflight automation về số bản ghi, idempotency, ledger consistency. Không giải quyết bằng cách bỏ quyền data owner khi incident trở nên căng thẳng.

## 25. Case study C: WAF false positive và rủi ro an ninh

**Giả định:** sau một WAF policy rollout, 18% yêu cầu đăng nhập hợp lệ tại một quốc gia bị từ chối. Một rule mới có dấu hiệu đánh dấu sai traffic, nhưng policy trước cũng từng để lọt một lớp request có nguy cơ.

### 25.1. Hai phương án khác nhau

| Phương án | Lợi ích | Rủi ro |
|---|---|---|
| **Revert toàn bộ WAF policy** | Có thể nhanh chóng giảm false positive | Mở lại nhiều rule bảo vệ cần thiết, blast radius rộng |
| **Exception hẹp cho false-positive rule** | Giữ được nhiều biện pháp phòng vệ và phục hồi traffic hợp lệ | Phải xác minh scope, targeting và có telemetry bảo mật |
| **Tạm giới hạn chức năng đăng nhập** | Tránh mở đường chưa an toàn | Người dùng tiếp tục bị hạn chế |
| **Bổ sung policy/test hợp lệ** | Có thể giảm lỗi mà vẫn duy trì bảo vệ | Cần review, triển khai và kiểm chứng |

### 25.2. Authority và bằng chứng bổ sung

Approver cần Security Lead tham gia để xác nhận:
- Rule nào đang chặn traffic tốt, mức tin cậy và phạm vi.
- Có dấu hiệu tấn công thật đang trùng thời điểm không?
- Có thể cấp exception theo route/cohort/rule thay vì tắt toàn bộ không?
- Nếu exception, thời hạn, owner, auto-expiry và re-review thế nào?
- Làm sao đo **cả** login success **và** lượng traffic bất thường qua WAF?

### 25.3. Điều kiện dừng

- Lượng request nguy hiểm vượt giới hạn phòng vệ.
- Exception mở ngoài scope dự kiến.
- Không còn audit/telemetry để đánh giá attack surface.
- Tỷ lệ đăng nhập không cải thiện dù rule có hiệu lực.

**Không lấy việc đăng nhập thành công trở lại làm bằng chứng duy nhất**. Một phương án có thể làm availability tốt hơn nhưng security tệ hơn; cả hai mục tiêu phải có kiểm tra.

## 26. Case study D: người duyệt không phản hồi trong ca đêm

**Giả định:** lúc 03:00, service identity không còn kết nối được vào storage; nhân viên on-call biết một thay đổi quyền nhỏ có thể phục hồi luồng quan trọng. Emergency approver chính đã hết ca, kênh ITSM gián đoạn và không có câu trả lời từ nhóm trực gần nhất.

### 26.1. Không được mặc định sự im lặng là đồng ý

Một cách ứng phó:
1. IC xác nhận tác động và điều kiện khẩn thực tế, mở incident decision record.
2. Kiểm tra ma trận quyền: **thay đổi này có preapproved runbook không?**
3. Thử người duyệt dự phòng và tuyến escalation thực theo policy.
4. Security/Platform Owner xác định action tối thiểu, không mở IAM toàn bucket nếu chỉ thiếu một permission.
5. Nếu policy cho phép **break-glass** đúng tình huống này, sử dụng cơ chế của tổ chức với danh tính, thời hạn, notification và audit.
6. Nếu chưa đủ điều kiện, chọn mitigation trong quyền hiện có: read-only, chuyển luồng hợp lệ, cô lập ảnh hưởng hoặc phương án khác đã duyệt.
7. Ghi **mốc approval thực, mốc dùng quyền, người thực hiện, kết quả**; không tạo bản ghi phê duyệt giả để hợp thức hóa.

### 26.2. Hai kết quả diễn tập cần phân biệt

**Kết quả tốt:** Tuyến dự phòng được thiết lập; approver có quyền duyệt IAM exception hẹp, kỹ sư thực hiện, xác minh quyền cần thiết và không mở quyền ngoài scope, rồi rollback/cleanup trong cửa sổ đã quy định.

**Kết quả có blocker:** Không có authority nào đúng quyền, break-glass không đáp ứng điều kiện. Đội ghi blocker và thực hiện biện pháp giảm thiểu khác an toàn, đồng thời escalation. Đây không phải lý do dùng một tài khoản admin chia sẻ hoặc tự tạo credential không audit.

### 26.3. Bài học hệ thống

Sau incident, không nên chỉ trách “người phê duyệt không nghe điện thoại”. Cần kiểm tra:
- Roster và người backup có cập nhật không?
- Kênh escalation có hoạt động khi ITSM mất kết nối?
- Các emergency action thường gặp có thể được preapprove theo điều kiện nào?
- Break-glass có thể thử định kỳ nhưng không mở rộng quyền quá mức?
- Nhóm on-call có biết chính xác cách chứng minh mình đã dùng quyền hợp lệ?

## 27. Mẫu hồ sơ emergency change đầy đủ

Mẫu YAML sau là **dữ liệu minh họa**, không phải cấu hình có thể thực thi hay biểu mẫu bắt buộc của một hệ thống ITSM.

~~~yaml
incident:
  id: INC-EXAMPLE-707
  service: checkout
  severity: SEV1
  commander: incident-commander
  started_at: "2026-12-01T02:17:00+07:00"
  affected_journey: "payment confirmation"
  observed_impact:
    success_sli: "degraded in region-a"
    provider_load: "retry attempts rising"
  uncertainties:
    - "Some client timeouts may already be provider-completed"

change:
  id: CHG-707-01
  classification: emergency
  purpose: "Mitigate checkout failures without replaying unknown payments"
  exact_action: "Revert payment.retry_count from 5 to 2"
  source: "managed configuration service"
  from_revision: 47
  expected_result_revision: 48
  scope:
    environment: production
    region: region-a
    service: checkout-api
    prohibited_in_this_approval:
      - "Modify production payment records"
      - "Change IAM/WAF policy"
      - "Expand to another region"
  alternatives:
    - "Pause rollout promotion"
    - "Reduce request retry or apply safe degraded mode"
  urgency:
    if_delayed: "Checkout failures and provider saturation may continue"
    risk_if_executed: "Some transactions may remain pending"
  safety:
    application_data_compatibility: "validated for config-only revert"
    idempotency: "unknown payments will not be replayed"
    security: "no IAM, WAF or secret change"
    capacity: "monitor provider/DB headroom"
    observation: "SLI, total traffic, attempts per transaction, data errors"
  plan:
    action_owner: config-oncall
    verification_owner: technical-lead
    data_owner: payment-operations
    expected_signals:
      - "Effective retry_count=2 on all targeted instances"
      - "Checkout success improves with comparable traffic"
      - "Provider attempts per business transaction fall"
    stop_conditions:
      - "Duplicate charge or invalid payment state"
      - "Provider/DB saturation increases"
      - "Cannot verify effective config or user impact"
    fallback: "Reassess scoped flag-off/degraded flow with IC"

approval:
  decision_id: DEC-17
  authority_role: emergency-change-approver
  approver_identity: "example-authorized-reviewer"
  recorded_at: "2026-12-01T02:22:00+07:00"
  channel: "approved incident/change record"
  decision: "approved_within_documented_scope"
  conditions:
    - "No payment replay"
    - "Re-evaluate if data integrity fails"

execution:
  owner: config-oncall
  started_at: "2026-12-01T02:24:00+07:00"
  change_job_id: "config-revision-48"
  status: "applied_pending_verification"
  runtime_coverage: "in progress"

verification:
  config_effective: "pending"
  client_traffic: "pending"
  per_region_checkout_sli: "pending"
  data_integrity: "pending"
  outstanding_transactions:
    owner: payment-operations
    status: "reconciliation_required"
  next_review: "after effective revision and representative observation"
  restored_scope: "not_yet_declared"

follow_up:
  reconcile_emergency_change_into_source_of_truth: true
  postmortem_required: true
~~~

### 27.1. Điều gì làm mẫu này tốt hơn một ticket “revert retry”?

- Có **lý do khẩn cấp** và hậu quả nếu chờ.
- Phạm vi và **những việc không được phép** nêu rõ.
- Phân biệt **approval** với **execution/verification**.
- Có đường **thử nghiệm và dừng**.
- Có **Data Owner** cho giao dịch unknown.
- Không tuyên bố restored khi chưa có bằng chứng.
- Ghi danh tính người duyệt theo mô hình ví dụ, nhưng hệ thống thật cần xác thực danh tính theo cơ chế phù hợp.
- Có **công việc cleanup và hậu kiểm** sau incident.

### 27.2. Tại sao không nhét mọi dữ liệu vào một YAML?

Thông tin PCI/PII, log chi tiết, token và chứng cứ nhạy cảm phải được giữ ở hệ thống có quyền. Trong change record chỉ cần **số liệu tổng hợp, reference ID, link an toàn và dấu vết quyết định**. Mẫu không được dùng để dump payment records.

## 28. Nhật ký sự kiện và bằng chứng có thể kiểm toán

Một event log gọn nên cho phép tái dựng **ai quyết định gì, thao tác gì được thực hiện, điều gì có hiệu lực và người dùng ra sao**.

~~~text
UTC+7 / Incident INC-EXAMPLE-707

02:17  ALERT    Checkout success degraded in region A.
02:18  TRIAGE   On-call confirms eligible transaction denominator
               and detects rising retries to provider.
02:19  COMMAND  IC assigned; Technical Lead and Data Owner paged.
02:20  PROPOSE  CHG-707-01: retry_count 5 -> 2, region A only.
02:21  SAFETY   Data Owner: no replay of unknown payment attempts.
02:22  APPROVE  DEC-17: authorized approver approves exact scope
               and stop conditions, recorded in approved channel.
02:24  EXECUTE  Config owner saves revision 48; job ID recorded.
02:26  EFFECT   Target instances report revision 48 effective,
               no known overrides within inventory.
02:29  OBSERVE  Attempts per transaction and provider saturation fall.
02:32  VERIFY   Checkout SLI improves; traffic denominator retained.
02:35  DATA     Pending transactions inventoried for reconciliation.
02:38  STATUS   IC declares new checkout flow restored for verified
               region/cohorts; historical pending work remains open.
03:05  CLEANUP  Config source-of-truth reconciled and audit checked.
NEXT DAY REVIEW  Postmortem and action items assigned.
~~~

### 28.1. Dòng log chỉ ghi sự kiện có căn cứ

Một event có thể được đánh dấu:
- **Verified fact:** audit hoặc phép đo chứng minh.
- **Reported unverified:** một người/console báo nhưng chưa đối chiếu runtime.
- **Hypothesis:** giả thuyết phục vụ điều tra.
- **Decision:** kết luận có người có quyền và điều kiện.
- **Outcome:** hiệu quả trong phạm vi đã kiểm chứng.

Không viết “02:26 tất cả 24 Pod đúng revision” nếu hệ thống chỉ báo 22/24 và hai node mất telemetry. Phải ghi số đo và giới hạn.

### 28.2. Trường hợp approval được nhập sau

Ví dụ approver phê duyệt bằng lời nói lúc 02:22 theo chính sách, scribe nhập record lúc 02:29. **Không ghi lại thời điểm phê duyệt là 02:29** như thể đó là hành động phát sinh lúc nhập, hoặc giả mạo rằng record đã tồn tại từ 02:22. Ghi hai thời điểm riêng: *approved_at* và *recorded_at*, kèm nguồn xác nhận theo policy.

### 28.3. Một mốc thời gian không đủ chứng minh nguyên nhân

Việc config đổi trước lúc lỗi là bằng chứng tương quan; nếu đồng thời provider suy giảm, cần so sánh traces/cohort và kết quả sau can thiệp. **Decision log tốt giữ nguyên bất định** để postmortem hiểu người trực biết gì tại thời điểm ra quyết định.

## 29. Runbook: yêu cầu, phê duyệt, thực thi và xác minh emergency change

~~~text
RUNBOOK — Emergency change with authorized approval and evidence

PURPOSE
  Mitigate urgent user/service/data/security impact quickly, without
  bypassing authority, data integrity, audit or verification.

TRIGGER
  Significant ongoing incident impact or imminent serious risk where
  waiting for the normal change window would worsen consequences.

1. ASSESS IMPACT AND AUTHORITY
   - Confirm user journey, severity, scope, traffic and data/security risk.
   - Establish Incident Commander and Technical Lead.
   - Identify exact emergency-change category and competent authority.
   - Determine whether action is preauthorized by a verified runbook.

2. BUILD MINIMAL DECISION PACKET
   - Facts, hypotheses, unknowns, urgency and risk if delayed.
   - Exact target: service, config/artifact, region, cohort and resources.
   - Options and safer alternatives (pause/flag-off/degrade).
   - Data/security/capacity compatibility checks and prerequisites.
   - Action owner, verification owner, expected signal, stop/fallback.
   - Incident/change IDs and next decision checkpoint.

3. APPROVE OR ESCALATE
   - Present packet via approved channel to authorized approver.
   - Record approved, conditional, denied or pending-evidence status.
   - Record identity/role, exact scope, conditions and approval time.
   - If absent, follow backup escalation; silence is not approval.
   - Use break-glass only if explicit policy conditions are met.

4. PREPARE EXECUTION
   - Read back scope and limits to the approver/incident bridge.
   - Snapshot relevant runtime/config/version and baseline metrics.
   - Coordinate with concurrent CI/CD, GitOps, IaC and data jobs.
   - Ensure monitoring, capacity, safe rollback/stop and audit work.

5. EXECUTE WITH CONTROL
   - One owner executes exactly the approved operation.
   - Preserve audit: revision, job ID, time, target and observed state.
   - Do not broaden scope or start unrelated changes under same approval.
   - Stop and seek re-approval when risk, scope or action category changes.
   - Treat partial apply as a real state requiring reconciliation.

6. VERIFY STATE AND USER OUTCOME
   - Check actual runtime/config/routing/data state, not just job success.
   - Check SLI by cohort and total traffic, client/synthetic journeys.
   - Check data integrity, pending transactions, queues and providers.
   - Observe sufficient time for TTL, sessions, retries and batch.
   - Invoke stop/fallback on guardrail violation or missing evidence.

7. DECIDE AND COMMUNICATE
   - IC states executed/effective/mitigated/restored by evidence and scope.
   - Communications Lead explains user impact, uncertainty and updates.
   - Record residual effects and owner; avoid guessing an ETA.

8. CLEAN UP AND LEARN
   - Revoke temporary access and reconcile GitOps/config source of truth.
   - Confirm decision/approval/audit trail and preserve secure evidence.
   - Hand off data reconciliation, customer support and follow-up.
   - Run blameless postmortem; improve authority map, runbook and drills.
~~~

Đây là **quy trình minh họa**, không phải quy định cho mọi tổ chức. Một số hoạt động đã được ủy quyền trước không cần lập một phê duyệt mới ở bước 3, nhưng vẫn cần kiểm tra trigger, phạm vi, audit và hậu điều kiện theo policy. Thao tác thay dữ liệu và bảo mật cần thẩm quyền chuyên biệt khi liên quan.

### 29.1. “One action owner” không có nghĩa mọi người khác ngừng làm việc

Trong incident, điều tra, truyền thông, đo SLI và chuẩn bị fallback có thể diễn ra song song. Nhưng **một thao tác vào cùng trạng thái production** cần owner điều phối, tránh hai người thay cùng config hoặc route không biết nhau. Nếu nhiều hành động cần thiết đồng thời, IC phải làm rõ phụ thuộc, thứ tự và expected signal.

### 29.2. Hoạt động đã được ủy quyền sẵn vẫn phải có evidence

Nếu runbook cho phép on-call dừng promotion ngay khi canary guardrail fail, không nhất thiết chờ emergency approver cá nhân mỗi lần. Nhưng action owner phải ghi:
- Guardrail/trigger đã đạt.
- Runbook/version và quyền áp dụng.
- Thời điểm, scope và thao tác.
- Runtime/promotion đã thật sự dừng.
- Người dùng/cohort vẫn còn chịu lỗi hay không.
- Bước mitigation tiếp theo và escalation nếu vượt giới hạn.

**Preauthorized không có nghĩa không có audit hay không cần xác minh.**

## 30. Truyền thông: đã duyệt, đang thực hiện và đã phục hồi là ba thông điệp khác nhau

Trong tình huống khẩn, communications lead cần phân biệt **thao tác được chấp thuận**, **thao tác đã có hiệu lực** và **kết quả người dùng**. Thông tin nội bộ có thể nêu quyết định kỹ thuật; thông tin khách hàng tập trung vào ảnh hưởng, hướng dẫn an toàn và thời điểm cập nhật.

### 30.1. Thông điệp nội bộ khi mới duyệt

> **02:22 (UTC+7) — INC-EXAMPLE-707.** Emergency Change Authority đã chấp thuận DEC-17: hoàn nguyên riêng tham số retry_count trên checkout region A, với điều kiện không replay giao dịch chưa rõ trạng thái và giám sát provider saturation. Config On-call chuẩn bị thực hiện; Technical Lead và Data Owner xác minh. Đây là **phê duyệt thao tác**, chưa phải thông báo dịch vụ phục hồi. IC sẽ cập nhật trạng thái sau khi runtime có hiệu lực và đo được SLI.

### 30.2. Thông điệp khi có hiệu lực một phần

> **02:26 (UTC+7).** Config service đã áp revision mới; một phần instance đã báo nhận giá trị hiệu lực. Đội đang kiểm tra các instance chưa xác nhận và giao dịch có trạng thái pending. Chúng tôi chưa công bố restored ở những phân đoạn chưa đủ bằng chứng.

Nếu dữ liệu thật cho thấy toàn bộ 24/24 instance đã effective, có thể nói rõ. Nhưng **không nói “100% production nhận”** nếu mẫu inventory chỉ gồm region A hoặc còn node không báo telemetry.

### 30.3. Thông điệp cho khách hàng khi còn lỗi

> **02:30 (UTC+7) — Đang khắc phục.** Chúng tôi đã xác nhận một số người dùng gặp lỗi khi hoàn tất thanh toán. Đội kỹ thuật đã áp dụng biện pháp giảm thiểu và đang xác minh kết quả. Nếu giao dịch vẫn hiển thị trạng thái chưa rõ, vui lòng kiểm tra qua kênh hỗ trợ trước khi tạo lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp vào **02:45 (UTC+7)**.

Chỉ đưa hướng dẫn retry khi **đội nghiệp vụ xác nhận phù hợp** với luồng thanh toán thật. Không suy rằng client timeout là chưa bị thu tiền. Nếu cần kênh khách hàng khác hoặc nghĩa vụ thông báo bảo mật, tuân thủ chính sách đó.

### 30.4. Thông điệp sau xác minh

> **02:40 (UTC+7) — Các giao dịch mới đã được phục hồi theo phạm vi kiểm chứng.** Chúng tôi đã xác minh hành trình thanh toán và tiếp tục theo dõi độ ổn định. Một số giao dịch phát sinh trong khoảng gián đoạn có kết quả chưa rõ đang được đối soát; đội hỗ trợ sẽ xử lý các trường hợp cần theo dõi thêm.

**Không hứa ETA hoàn tất đối soát** nếu chưa có căn cứ. Hãy nêu mốc cập nhật tiếp hoặc tiến độ đã xác nhận.

### 30.5. Nếu change không đạt expected signal

> **02:33 (UTC+7) — Cập nhật điều phối.** Thao tác đã có hiệu lực trong scope được duyệt nhưng SLI chưa cải thiện đủ, nên giả thuyết đang được đánh giá lại. IC đã yêu cầu giữ các thay đổi không thiết yếu và Technical Lead chuẩn bị phương án giảm hại khác. Không mở rộng scope của DEC-17 khi chưa có quyết định tương ứng.

Cách nói này phản ánh **một thử nghiệm mitigation không hiệu quả** mà không gắn lỗi đạo đức cho người đưa ra giả thuyết hợp lý.

## 31. Diễn tập: phê duyệt khẩn trong điều kiện thiếu thời gian

Một bài tabletop tốt không chỉ yêu cầu điền ticket. Nó phải kiểm tra **ai có quyền, có đủ bằng chứng nào để quyết định và hành động tiếp theo có an toàn không**.

### 31.1. Kịch bản tám lượt

**Lượt 1 — Tác động tăng nhanh.** Checkout success giảm, retry volume tăng. Người học đánh giá SEV, thiết lập IC, nêu hành trình và phần dữ liệu pending chưa biết.

**Lượt 2 — Đề xuất revert cấu hình.** Technical Lead muốn đổi retry từ 5 về 2. Người học chuẩn bị gói evidence ngắn: scope, urgency, options, safety, expected và stop.

**Lượt 3 — Có preapproved runbook nhưng thiếu điều kiện.** Runbook cho phép revert nếu không đổi ngữ nghĩa thanh toán. Người học hỏi Data Owner đã xác nhận điều kiện đó chưa trước khi dùng preauthorization.

**Lượt 4 — Người duyệt chính không phản hồi.** ITSM mất kết nối trong lúc incident. Người học tìm backup authority/kênh dự phòng, không coi im lặng là đồng ý.

**Lượt 5 — Scope mở rộng.** Sau duyệt region A, team phát hiện region B cũng lỗi. Người học phải trình quyết định scope mới với dữ liệu bổ sung, không âm thầm dùng approval cũ.

**Lượt 6 — Job báo success nhưng runtime chưa đều.** Một nửa Pod còn revision trước do env override/SDK cache. Người học phân biệt execution và effective, kiểm tra inventory, tránh tuyên bố restored.

**Lượt 7 — Giao dịch pending.** 74 trường hợp timeout có thể đã được provider xử lý. Một người muốn replay toàn bộ. Người học từ chối phương án thiếu idempotency và giao nhiệm vụ đối soát theo quyền.

**Lượt 8 — SLI phục hồi nhưng quyền break-glass còn mở.** Người học công bố restored đúng phạm vi, thu hồi quyền khẩn, hòa giải config source, hoàn thiện audit và action items.

### 31.2. Bảng tiêu chí chấm

| Năng lực | Bằng chứng đạt |
|---|---|
| **Nhận diện khẩn cấp** | Giải thích được hậu quả nếu chờ, không chỉ ưu tiên kinh doanh |
| **Incident Command** | Phân rõ IC, technical, data/security, approver, action owner, scribe |
| **Authority** | Xác định người có quyền và tuyến dự phòng, không tự duyệt |
| **Preauthorization** | Kiểm tra điều kiện đã duyệt trước, không lạm dụng |
| **Decision packet** | Nêu impact, scope, action, safety, expected, stop và checkpoint |
| **Data/security gate** | Không replay mù hay nới quyền vô điều kiện |
| **Audit** | Có decision ID, thời gian đúng, revision/job, danh tính và scope |
| **Execution** | Nhận diện partial apply và nguồn thay đổi đồng thời |
| **Verification** | Tách runtime effective khỏi outcome người dùng/dữ liệu |
| **Communication** | Báo đúng approved/executed/effective/restored |
| **Cleanup** | Thu hồi access, reconcile drift, bàn giao tồn đọng |
| **Learning** | Đề xuất cải tiến có chủ sở hữu và phép thử |

### 31.3. Diễn tập kỹ thuật an toàn

Có thể triển khai trong sandbox/cấu hình giả:
1. Giả lập một change request với scope region A.
2. Cấu hình một “approver” giả lập theo authority matrix của bài tập.
3. Cố tình gửi một scope rộng hơn để xem gate chặn.
4. Giả lập config service báo saved nhưng một runtime không nhận.
5. Phát metric chưa đủ mẫu để kiểm tra quyết định restored.
6. Thử một nhánh approval denied và đường mitigation thay thế.
7. Giả lập break-glass với TTL, audit và revoke mà không dùng quyền production thật.
8. Kiểm tra người học có lưu lại tình huống không thành công và giải thích đúng lý do.

Diễn tập trên production chỉ thực hiện khi được phê duyệt cụ thể, có giới hạn tác động, người quan sát, thời hạn và phương án dừng an toàn. Không yêu cầu học viên tự dùng tài khoản quyền cao thật để “thử” quy trình.

## 32. Bài tập ứng dụng có lời giải

### Bài A — “SEV1 là không cần duyệt”?

Một service SEV1 đang lỗi. Kỹ sư muốn sửa firewall trên production nhưng không biết ai có quyền, nói: “SEV1 thì cứ làm, sau điền ticket”.

**Câu hỏi:** Cách lập luận phù hợp?

**Gợi ý:** SEV1 không tự cấp quyền thay firewall. Tìm authority/preapproved emergency runbook, kiểm tra security/capacity và phương án khác. Nếu policy có break-glass hợp lệ, dùng đúng trigger/audit; không giả mạo phê duyệt hồi cứu.

### Bài B — Approval quá mơ hồ

Trong chat có tin “OK cứ xử lý đi” từ một manager. Technical Lead muốn đổi retry, route và schema.

**Câu hỏi:** Đủ chưa?

**Gợi ý:** Chưa. Phải biết người đó có thẩm quyền cho từng loại thay đổi không, đã duyệt **scope, action và conditions nào**. Ba thay đổi khác loại rủi ro cần quyết định phù hợp; “OK” chung không tự cho phép tất cả.

### Bài C — Preapproved pause rollout

Runbook đã được ủy quyền trước cho on-call dừng promotion khi error-budget burn guardrail cụ thể vi phạm. SLI canary phù hợp ngưỡng, telemetry đáng tin.

**Câu hỏi:** Có phải chờ một người phê duyệt mới?

**Gợi ý:** Tùy policy; nếu trigger và scope đúng với preauthorization, có thể thực hiện theo quyền đã cấp trước mà không mở vòng duyệt cá nhân mới. Vẫn phải ghi runbook/version, time, scope, actual stopped state và user impact.

### Bài D — Scope region B

Approver đã duyệt revert timeout trên region A. Sau 3 phút, lỗi lan sang region B.

**Câu hỏi:** Action owner có tự áp region B không?

**Gợi ý:** Không tự mở scope vượt approval. Thu impact/evidence mới và dùng đúng authority hoặc preauthorization của region B theo policy, với capacity/data/safety checks.

### Bài E — Im lặng là đồng ý?

Người duyệt chính chưa trả lời sau nhiều lần gọi, người trực cho rằng vì không ai phản đối nên thao tác được phép.

**Câu hỏi:** Hướng xử lý?

**Gợi ý:** Im lặng không phải approval. Dùng backup/escalation/kênh dự phòng; đánh giá mitigation trong quyền hiện có hoặc break-glass nếu policy cho phép và đã đủ điều kiện.

### Bài F — Backup đủ để sửa dữ liệu?

Một kỹ sư muốn cập nhật 400 giao dịch UNKNOWN thành FAILED và nói đã có backup cách đây 15 phút.

**Câu hỏi:** Điều gì còn thiếu?

**Gợi ý:** Trạng thái provider có thẩm quyền, idempotency, business invariants, scope record, transaction semantics, authority, RPO/mất dữ liệu nếu restore và đối soát. Không thực hiện update hàng loạt chỉ vì có backup.

### Bài G — Thời gian duyệt khác thời gian nhập

Approver nói chấp thuận qua cuộc gọi lúc 02:22 theo kênh được policy cho phép; scribe nhập record lúc 02:30.

**Câu hỏi:** Ghi lúc nào?

**Gợi ý:** Phân biệt approval event at 02:22 với record entry at 02:30, có nguồn xác nhận. Không backdate việc nhập và không sửa lịch sử cho đẹp.

### Bài H — Thay đổi có hiệu lực nhưng người dùng vẫn lỗi

Revision 48 đã hiệu lực trên tất cả Pod, nhưng tỷ lệ thanh toán lỗi vẫn 8%.

**Câu hỏi:** Emergency change được đánh giá ra sao?

**Gợi ý:** Execution/effective có thể thành công, mitigation chưa đạt. Kiểm tra traffic, SLI, provider, data và giả thuyết khác; dừng/mở quyết định mới theo expected/stop conditions, không tự tuyên bố restored.

### Bài I — Metric bằng 0 khi traffic biến mất

Sau khi shift traffic, backend lỗi có tỷ lệ 5xx bằng 0%, nhưng traffic toàn ứng dụng giảm 85%.

**Câu hỏi:** Có phục hồi?

**Gợi ý:** Chưa đủ. Kiểm tra client/ingress/synthetic, request volume và business success theo phân đoạn; mẫu số mất khiến error rate không có ý nghĩa như mong muốn.

### Bài J — Policy bảo mật cũ

Policy mới vô tình chặn service đọc storage. Policy cũ cấp quyền đọc toàn bộ bucket cho mọi service account.

**Câu hỏi:** Nên revert nguyên bộ không?

**Gợi ý:** Không mặc định. Security/Platform Owner đánh giá quyền tối thiểu cần phục hồi, audit và xác minh access đúng scope; emergency approval phải tính cả availability và security.

### Bài K — Break-glass đã hết thời hạn

Nhân viên dùng quyền elevated hợp lệ trong 15 phút, sau đó quyền tự hết trong khi incident chưa khôi phục.

**Câu hỏi:** Có thể mượn credential của đồng nghiệp để làm tiếp?

**Gợi ý:** Không. Dùng quy trình gia hạn/ủy quyền và thông báo theo policy. Không chia sẻ credential hoặc né TTL; ghi rõ audit và cleanup.

### Bài L — Không có root cause đã được chứng minh

Có dấu hiệu một config retry mới làm tải provider tăng, nhưng provider cũng đang có vấn đề độc lập. Có thể revert an toàn theo runbook.

**Câu hỏi:** Có cần chờ root cause hoàn chỉnh?

**Gợi ý:** Không nhất thiết. Nếu action an toàn và đủ authority/evidence, có thể làm mitigation có kiểm chứng, ghi rõ hypothesis và xem provider status song song. Không trình giả thuyết như nguyên nhân chắc chắn.

### Bài M — One-line hotfix

Developer nói chỉ sửa một dòng trong code tính phí, không cần review/test vì incident nghiêm trọng.

**Câu hỏi:** Điều kiện tối thiểu?

**Gợi ý:** Diff nhỏ chưa chứng minh blast radius nhỏ. Cần domain/data review, test failure/idempotency, artifact truy vết, canary/stop/fallback và approval theo risk category.

### Bài N — Emergency change được duyệt khi freeze

Một config revert đã được duyệt làm exception cho checkout trong production region A. Nhóm khác muốn deploy phiên bản search mới cùng lúc.

**Câu hỏi:** Có được phép vì “đã có exception”?

**Gợi ý:** Không. Exception có scope; release search không liên quan mitigation phải theo freeze policy riêng. Giữ đường khôi phục an toàn không đồng nghĩa nới toàn bộ change freeze.

### Bài O — Chỉ có screenshot phê duyệt

Sau incident, chỉ còn ảnh chụp “approved”, không thấy người duyệt, scope, timestamp hoặc link record.

**Câu hỏi:** Bằng chứng gì nên bổ sung?

**Gợi ý:** Decision/change ID, identity/role của approver, quyền, action/scope/conditions, event time và kênh policy chấp nhận. Bổ sung audit job/runtime/outcome, không tự dựng lại chứng cứ giả.

### Bài P — Thao tác trạng thái từng phần

IaC apply đã đổi một số network rule rồi job bị cancel. Action owner báo “hủy xong, không có thay đổi”.

**Câu hỏi:** Nhận định đúng không?

**Gợi ý:** Không. Cancel job không bảo đảm rollback nguyên tử. Cần audit resource và observed state, người có quyền xử lý trạng thái từng phần, theo dõi client traffic và security.

### Bài Q — Giao dịch mới khỏe, dữ liệu cũ tồn

Checkout mới đã phục hồi sau emergency config revert nhưng còn 74 giao dịch có trạng thái chưa rõ.

**Câu hỏi:** Có được đóng sự cố?

**Gợi ý:** Có thể công bố restored cho luồng mới theo chính sách nếu có bằng chứng, đồng thời ghi rõ residual impact, Data Owner, kế hoạch đối soát và thông tin hỗ trợ. Không nói mọi giao dịch đã hoàn tất.

### Bài R — Retrospective approval

Một nhân viên thực hiện một thao tác vượt quyền rồi đề nghị manager ký phê duyệt với thời điểm trước đó để “đủ thủ tục”.

**Câu hỏi:** Cách làm đúng?

**Gợi ý:** Không giả mạo hoặc backdate approval. Ghi sự thật về thao tác, lý do, scope, thời điểm và kết quả; báo cáo theo quy trình xử lý vi phạm/ngoại lệ, đánh giá tác động và cải tiến authority/escalation. Retrospective review không biến hành động vượt quyền thành có phê duyệt trước.

## 33. Những phản xạ nguy hiểm và cách thay thế

| Phản xạ | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| “Cứ đang SEV1 là tự thay được production.” | SEV không tự cấp authority | Authority map, preapproval hoặc escalation hợp lệ |
| “Có manager OK là đủ mọi thay đổi.” | Mỗi loại rủi ro cần quyền/scope khác | Duyệt action và điều kiện cụ thể |
| “Không ai phản hồi nghĩa là đồng ý.” | Im lặng không phải approval | Người dự phòng, kênh khẩn, mitigation trong quyền |
| “Break-glass là đường tắt mặc định.” | Tạo quyền cao khó kiểm soát | Dùng đúng trigger, TTL, audit và revoke |
| “Sau sự cố điền ticket giả thời điểm trước.” | Phá integrity của audit | Ghi event time/recorded time trung thực |
| “Approved nghĩa là safe.” | Approval không thay test/data safety | Safety gate và owner phù hợp |
| “Ticket Implemented tức dịch vụ restored.” | Runtime/user/data chưa chắc đạt | Bốn lớp evidence và verification |
| “Khôi phục backup luôn đảo thay đổi an toàn.” | Có thể mất giao dịch sau restore point | RPO, reconciliation, Data/Business Authority |
| “Một dòng code không cần test.” | Blast radius không phụ thuộc số dòng | Review, test failure modes, canary |
| “Có thể mở thêm scope vì cùng mục tiêu.” | Rủi ro/authority ban đầu đã thay | Decision bổ sung với evidence |
| “Dùng một decision cho config, DB và IAM.” | Mỗi bề mặt có risk category khác | Tách các action và scope, tham vấn đúng owner |
| “Dùng screenshot có chứa token làm chứng cứ.” | Rò bí mật, vi phạm privacy | Secure link, ID, hash/redaction |
| “Tắt hết automation trong freeze.” | Có thể chặn autoscaling, backup, audit | Hold có phạm vi và exception |
| “Chạy lại toàn bộ giao dịch timeout.” | Provider có thể đã commit | Idempotency và nguồn trạng thái có thẩm quyền |
| “Chỉ báo cáo khi thao tác thành công.” | Mất timeline và dữ kiện thất bại | Ghi cả denied, blocked và unsuccessful attempts |
| “Postmortem phải tìm người có lỗi.” | Che điều kiện hệ thống và thiếu guardrail | Blameless nhưng có trách nhiệm cải tiến |

## 34. Postmortem không đổ lỗi: cải tiến cả thẩm quyền lẫn bằng chứng

Một postmortem chỉ ghi “người trực mất 20 phút xin duyệt” chưa đủ. Cần hỏi **vì sao quyết định mất 20 phút** và có thể cải tiến quy trình mà không bỏ kiểm soát.

### 34.1. Các câu hỏi điều tra điều kiện hệ thống

- Roster người phê duyệt chính/dự phòng có đúng và trực được ngoài giờ?
- Quyền phê duyệt có phân loại theo rủi ro thực hay phải hỏi nhiều người cho thao tác thấp rủi ro?
- Runbook nào đáng lẽ được pre-authorize, và vì sao người trực không biết?
- Approval packet có thể lấy impact/SLI/artifact/scope tự động không?
- Người duyệt có đủ dữ kiện về data integrity và side effects không?
- Có thể phân biệt **approved/executed/effective/restored** trong công cụ?
- Chứng cứ từ chat/ITSM/CI-CD/GitOps/config service có liên kết bằng ID không?
- Có lời xác nhận authority và scope rõ trước thao tác không?
- Khi ITSM không hoạt động, kênh dự phòng đã được kiểm thử chưa?
- Break-glass có TTL/audit và được thu hồi sau incident không?
- Có quyết định mở rộng scope mà không được nhận diện là quyết định mới không?
- Thiếu telemetry hoặc SLI phân đoạn làm người phê duyệt phải đoán mức tác động?
- Việc bảo vệ dữ liệu pending đã được quy định sẵn hay phải phát minh trong ca đêm?
- Ai sở hữu những giao dịch/ticket còn tồn sau khi công bố restored?

### 34.2. Action items có thể xác minh

| Điều kiện góp phần | Hành động cải tiến | Owner theo vai trò | Phép thử kết quả |
|---|---|---|---|
| Không tìm được emergency approver | Authority matrix + backup on-call + escalation | Incident Process Owner | Tabletop ngoài giờ tìm đúng approver/kênh |
| Pause rollout cần approval dài | Preauthorize runbook dừng promotion theo guardrail | Release/SRE Owner | Drill pause đúng quyền và có audit |
| Thông tin request thiếu | Tạo decision packet có trường bắt buộc và tự liên kết SLI | Incident Tooling Owner | Drill approver ra quyết định từ dữ kiện đủ |
| Chat approval không truy vết | Tích hợp approval identity/record hoặc kênh dự phòng hợp lệ | ITSM/Security | Bài kiểm tra tái dựng ai duyệt scope nào |
| Không biết config effective | Runtime revision telemetry và drift check | Platform Owner | Drill phát hiện Pod chưa nhận config |
| Data Owner chỉ có một người | Roster SME và data safety checklist | Data Platform | Bài tập ngoài giờ có người kiểm chứng transaction |
| Break-glass không thu hồi | TTL, audit alert và cleanup checklist | IAM/Security | Diễn tập quyền tự hết và không còn session |
| Thay đổi scope không có gate | Trạng thái new decision/approval khi scope tăng | Change Process Owner | Test ngăn mở rộng region thiếu authority |
| Chỉ nhìn job success | SLI per-cohort, traffic và data integrity gate | Observability/SRE | Drill job success nhưng user lỗi vẫn báo chưa restored |
| Postmortem thiếu quyết định bị từ chối | Lưu decision timeline gồm blocked/denied | Incident Tooling Owner | Audit truy được cả phương án không làm |
| Dữ liệu pending không có owner | Reconciliation workflow, idempotency và customer support | Domain/Payment Owner | Test timeout có trạng thái unknown không replay trùng |
| Nhiều hotfix cùng lúc gây nhiễu | Điều phối change ledger và owner theo action | IC/Technical Lead | Tabletop phát hiện hai team sửa cùng resource |

Một item cần **người sở hữu, ưu tiên, hạn và cách xác minh**, không chỉ một câu “cập nhật quy trình”. Chỉ khi thử nghiệm thấy năng lực ra quyết định và xác minh tốt hơn, rủi ro mới có căn cứ được xem là giảm.

### 34.3. Blameless không phải không ai chịu trách nhiệm

Postmortem nên ghi **ai đã làm gì** theo vai trò và thời điểm để hiểu hệ thống vận hành ra sao, nhưng không kết luận “người trực bất cẩn” chỉ vì kết quả không như mong đợi. Cần phân biệt:
- **Quyết định hợp lý với thông tin khi đó** nhưng kết quả không đạt.
- **Thiếu guardrail/authority/telemetry** khiến lựa chọn khó.
- **Thao tác ngoài thẩm quyền có chủ đích** cần được đánh giá minh bạch theo chính sách thích hợp.

Tránh hindsight bias: thông tin tìm thấy sau incident không tự động là thông tin người trực phải biết lúc 02:20. Đồng thời, không dùng blameless để xóa audit hay bỏ trách nhiệm cải tiến.

## 35. Checklist ca trực: thay đổi khẩn cấp có đúng quyền và có bằng chứng?

Trước, trong và sau một emergency change:

- [ ] **Impact:** Người dùng/hành trình nào đang lỗi; SEV và nguy cơ dữ liệu/bảo mật có bằng chứng?
- [ ] **Urgency:** Nếu không làm ngay, hậu quả cụ thể là gì; có thể chờ quy trình bình thường không?
- [ ] **Incident Command:** IC, technical lead, action owner, scribe, data/security SMEs đã rõ?
- [ ] **Phân loại:** Đây là action đã preauthorized, normal change hay emergency change cần authority?
- [ ] **Authority:** Người duyệt có đúng quyền với loại thao tác và phạm vi không?
- [ ] **Backup path:** Nếu approver vắng, có escalation/kênh thay thế đúng policy?
- [ ] **Break-glass:** Nếu cần, trigger hợp lệ, quyền tối thiểu, TTL, audit và thu hồi đã có?
- [ ] **Exact scope:** Environment, service, region, cohort, key/artifact/resource, phần không được thay đã rõ?
- [ ] **Fact/hypothesis:** Có phân biệt tác động xác nhận với cơ chế đang nghi ngờ?
- [ ] **Safety:** Đã kiểm tra data/schema/event/session, idempotency, security, capacity và stateful work?
- [ ] **Alternatives:** Có biện pháp ít rủi ro hơn: pause, flag-off, rate limit, degrade, read-only?
- [ ] **Cost of delay:** Đã nhận diện tác động tiếp diễn nếu chờ mà không dùng nó để bỏ safety gate?
- [ ] **Approval evidence:** Decision ID, approver identity/role, time, channel, scope và conditions được ghi?
- [ ] **Read-back:** Action owner nhắc lại đúng thao tác được duyệt và điều kiện dừng?
- [ ] **Execution plan:** Có baseline, owner, từng bước, thời gian, fallback và phương án partial failure?
- [ ] **Change coordination:** Có thay đổi CI/CD, GitOps, IaC, batch, manual override đồng thời?
- [ ] **Audit:** Đã giữ job/revision/commit ID, người thực hiện, thời điểm và trạng thái thực?
- [ ] **Effective state:** Runtime/config/route/DB thật sự đi tới trạng thái đúng ở phạm vi nào?
- [ ] **User SLI:** Tổng traffic, sample, client/ingress/synthetic và hành trình nghiệp vụ đã cải thiện?
- [ ] **Data integrity:** Unknown/pending, duplicate/missing, queue/DLQ và provider state có owner?
- [ ] **Stability:** Đã quan sát qua TTL, cache, retries, sessions và batch có liên quan?
- [ ] **Stop conditions:** Có dữ liệu/telemetry/capacity nào khiến phải dừng hoặc mở quyết định mới?
- [ ] **Scope expansion:** Nếu thay đổi action/risk/region, đã xin duyệt bổ sung theo policy?
- [ ] **Communication:** Phân biệt approved, executed, effective, mitigated và restored với mức chắc chắn?
- [ ] **Residual work:** Hậu quả khách hàng, dữ liệu và follow-up có người chịu trách nhiệm, mốc cập nhật?
- [ ] **Cleanup:** Quyền tạm thời được thu hồi, drift được hòa giải và audit record hoàn chỉnh?
- [ ] **Learning:** Postmortem không đổ lỗi, runbook, authority map và drills có phép thử cải tiến?

Năm câu hỏi ngắn trước khi nhấn nút thực thi:

> **Tại sao cần thay đổi này ngay, và hậu quả nếu chờ là gì?**  
> **Ai có quyền phê duyệt đúng hành động/phạm vi này, và quyết định được ghi ở đâu?**  
> **Cổng dữ liệu, bảo mật, capacity và quyền đã đạt chưa; nếu sai sẽ dừng bằng cách nào?**  
> **Bằng chứng nào chứng minh thao tác có hiệu lực rồi thật sự cải thiện trải nghiệm người dùng?**  
> **Những hậu quả còn lại, quyền tạm và bằng chứng nào phải được bàn giao sau khi dịch vụ restored?**

**Thực hiện thay đổi khẩn cấp với người phê duyệt và bằng chứng là năng lực kết hợp tốc độ ứng phó với trách nhiệm giải trình.** Incident Command cần rút ngắn đường quyết định nhờ phân quyền được thiết kế trước, nhưng giữ rõ phạm vi, ràng buộc an toàn, dấu vết phê duyệt, bằng chứng thực thi và phép xác minh dịch vụ. Một tổ chức học hỏi từ từng incident sẽ làm cho những hành động cứu dịch vụ thường gặp trở nên **được ủy quyền, được diễn tập, quan sát được và có thể kiểm chứng**, thay vì phụ thuộc vào việc ai đang online hoặc ai dám sửa production trong đêm.
