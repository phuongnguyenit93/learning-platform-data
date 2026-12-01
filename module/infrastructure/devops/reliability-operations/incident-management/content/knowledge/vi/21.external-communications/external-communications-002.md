# Thiết lập trách nhiệm soạn, kiểm chứng và phê duyệt thông báo

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vì sao **soạn thảo – kiểm chứng – phê duyệt – phát hành** là bốn hoạt động khác nhau trong truyền thông bên ngoài khi xảy ra incident; phân biệt **ACK nhận công việc** với **quyết định APPROVE** và **bằng chứng SENT/DELIVERED**.
2. Thiết kế **mô hình trách nhiệm rõ ràng** cho Incident Commander (IC), Communications Lead, người soạn, người xác minh kỹ thuật/nghiệp vụ, Security/Privacy/Legal, chủ quan hệ khách hàng/đối tác, người duyệt có thẩm quyền, người phát hành và Scribe.
3. Xây dựng ma trận **RACI/DRI và cơ chế ủy quyền/dự phòng** theo loại thông báo, đối tượng, kênh, mức nhạy cảm và mức độ khẩn; tránh “nhiều người cùng duyệt” nhưng không ai có quyền quyết định cuối cùng.
4. Lập bản nháp có **incident ID, audience, scope, tình trạng đã xác minh, điều chưa biết, hành động an toàn và mốc cập nhật**, không suy đoán nguyên nhân gốc, ETA, tỷ lệ khách hàng hay tình trạng giao dịch.
5. Kiểm chứng từng **khẳng định (claim)** bằng nguồn có timestamp, phạm vi và owner; phân biệt dữ kiện, ước lượng, giả thuyết, quyết định đã chốt, cam kết và nội dung bắt buộc đánh giá chuyên biệt.
6. Quản lý **phê duyệt theo phiên bản, phạm vi, kênh, ngôn ngữ và thời điểm**, chống gửi bản thảo cũ hoặc tự ý thay người nhận/nội dung sau duyệt; xử lý từ chối, yêu cầu sửa, tình huống người duyệt vắng mặt.
7. Thiết lập nhịp soạn – kiểm chứng – duyệt – phát **đáp ứng tính khẩn cấp** nhưng vẫn có guardrail về dữ liệu, pháp lý và quyền; xác định đường emergency approval hợp lệ thay vì bỏ qua kiểm soát.
8. Kiểm tra kết quả phát hành, sửa thông tin sai, duy trì lịch cập nhật tiếp theo, bàn giao trách nhiệm qua ca trực và sử dụng log để cải tiến runbook, diễn tập và postmortem không đổ lỗi.

Bài nằm trong chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Phạm vi năng lực chung gồm phát hiện, phân cấp mức ảnh hưởng và tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục; truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung **ai chịu trách nhiệm soạn, kiểm chứng, quyết định được gửi và thật sự gửi thông báo** cho người dùng/đối tác trong khi thông tin kỹ thuật còn thay đổi.

> **Nguyên tắc nền tảng:** **Một bản nháp không phải thông báo được phép phát.** Người soạn có thể làm nhanh, người kiểm chứng có thể xác nhận một phần sự thật, nhưng **chỉ người/cơ chế được ủy quyền mới phê duyệt phiên bản, đối tượng và kênh**. Sau khi duyệt, người phát hành phải gửi **đúng phiên bản đó** và ghi chứng cứ. Nếu phát hiện dữ kiện thay đổi, phải kiểm tra lại tính hợp lệ của approval trước khi gửi.

Các ID, tên tổ chức giả định, số liệu, vai trò, giờ và mẫu thông báo trong bài chỉ phục vụ **đào tạo**. Chính sách phê duyệt, nghĩa vụ hợp đồng, thời hạn pháp lý và quyền xử lý thông tin phụ thuộc từng tổ chức/ngành/khu vực; không được lấy ví dụ làm quyền hoặc deadline mặc định.

---

## 1. Vì sao trách nhiệm thông báo là một phần của ứng phó sự cố?

Một sự cố Checkout có thể được giảm lỗi tại Gateway nhưng trạng thái giao dịch vẫn chưa đối soát. Ops báo “traffic shift thành công”, DB báo “một số request timeout đã commit”, CS lại nhận cuộc gọi “tôi có nên thanh toán lại?”. Nếu một người vội đăng “Thanh toán đã hoạt động bình thường, xin thử lại”, thông báo có thể **sai về recovery** và khiến người dùng **thao tác có rủi ro ghi trùng**.

Vấn đề không chỉ nằm ở kỹ năng viết. Hệ thống truyền thông cần trả lời:

- Ai có **thẩm quyền diễn giải tình trạng** của incident và dữ kiện kỹ thuật?
- Ai kiểm tra **tác động nghiệp vụ** và lời khuyên hành động?
- Ai đánh giá **khách hàng/đối tác nào được nhận**, loại thông tin nào được phép chia sẻ?
- Ai rà **nguy cơ dữ liệu, bảo mật, hợp đồng hoặc quy định** khi cần?
- Ai là người **phê duyệt cuối** cho bản cụ thể và kênh cụ thể?
- Ai có quyền bấm phát hành hoặc cập nhật status page?
- Ai đối chiếu bản đã gửi, người nhận, mốc cập nhật tiếp theo và xử lý sai sót?

Khi những trách nhiệm này mơ hồ, có thể xảy ra hai cực đoan: **im lặng quá lâu** vì mọi người chờ nhau, hoặc **gửi quá sớm và quá mức** vì người có quyền chưa tham gia.

### 1.1. Phân biệt năm mốc không thể nhập làm một

| Mốc | Đã xảy ra điều gì? | Chưa được suy ra |
| --- | --- | --- |
| **DRAFTED** | Có nội dung do người soạn chuẩn bị | Chưa có xác minh dữ kiện hoặc quyền phát. |
| **FACT_CHECKED** | Những khẳng định trong phạm vi được giao đã được kiểm chứng/đánh dấu | Chưa chắc đáp ứng luật, hợp đồng, đối tượng và quyền công bố. |
| **APPROVED** | Người có thẩm quyền chốt **phiên bản + audience + kênh + điều kiện** | Chưa chắc bản đã được gửi hoặc vẫn còn đúng sau tình hình mới. |
| **PUBLISHED / DISPATCHED** | Người phát hành đã gửi/cập nhật kênh được chỉ định | Chưa chắc mọi người nhận thực sự nhận/đọc/hiểu. |
| **DELIVERY VERIFIED** | Đã đối chiếu kết quả hệ thống gửi, phản hồi/bounce khi có | Không chứng minh incident recovered hoặc tất cả người nhận đồng ý. |

Một lời nhắn “đã duyệt rồi” không đủ nếu không biết **duyệt bản nào, cho ai, trong phạm vi nào, tại lúc nào**.

### 1.2. Thông báo là “sản phẩm vận hành có kiểm soát”

Hãy coi mỗi lần phát hành như một thay đổi có rủi ro:

- **Đầu vào:** SITREP có thẩm quyền, bằng chứng tác động, audience plan, chính sách thông báo.
- **Người thực hiện:** drafter, technical/factual reviewer, approver, publisher.
- **Điều kiện trước:** claim có chứng cứ, recipient và nội dung đúng quyền, approval có hiệu lực.
- **Hành động:** phát đúng bản, đúng kênh; có một chủ xuất bản để tránh gửi trùng.
- **Kiểm tra sau:** message/version, timestamp, delivery, phản hồi, bản cần sửa.
- **Điều kiện dừng:** phát hiện thông tin sai, audience sai, dữ kiện mới khiến nội dung không còn đúng hoặc rủi ro dữ liệu tăng.

Cách nhìn này **không biến truyền thông thành một quy trình chậm cứng nhắc**; nó tạo sẵn mẫu, vai, cơ chế dự phòng và đường rút gọn hợp lệ để gửi nhanh khi cần.

## 2. Cấu trúc trách nhiệm: một owner cho mỗi đầu ra

Bên cạnh một Incident Commander điều phối chung, workstream External Communications thường có một **Communications Lead (Comms Lead)** chịu trách nhiệm lịch, ma trận kênh và vòng phê duyệt. Người này không nhất thiết tự viết, tự xác nhận chuyên môn, tự duyệt và tự bấm gửi.

### 2.1. Các vai trò nên xác định từ khi tuyên bố incident

| Vai trò | Trách nhiệm chính | Điểm kiểm soát |
| --- | --- | --- |
| **Incident Commander (IC)** | Giữ ảnh hưởng/severity/state, mục tiêu và ưu tiên; chốt lịch thông tin theo policy và giải quyết xung đột điều phối | Không tự có quyền kết luận pháp lý hay phê duyệt mọi thông điệp. |
| **Comms Lead / Message Owner** | Chịu trách nhiệm một bản phát hành từ brief đến kiểm tra sau gửi; phân công người soạn, reviewer và lịch | Một bản có **một DRI**; người được giao phải ACK. |
| **Drafter / Writer** | Biến brief có dữ kiện thành nội dung đúng đối tượng và kênh | Không tự suy root cause/ETA hoặc phát bản nháp. |
| **Technical Fact Checker** | Xác minh claim kỹ thuật theo logs/metrics/synthetic, phạm vi và thời điểm | Chỉ xác nhận điều có bằng chứng; không tự duyệt khía cạnh pháp lý. |
| **Business/Data Verifier** | Kiểm tra người dùng/giao dịch, backlog, an toàn hướng dẫn retry và tác động nghiệp vụ | Không suy client timeout là giao dịch thất bại. |
| **Audience/Account/Partner Owner** | Xác minh người nhận, contact, quan hệ hợp đồng và kênh phù hợp | Không tự gửi cho end users của đối tác nếu chưa có quyền. |
| **Security/Privacy/Legal Reviewer** | Đánh giá thông tin nhạy cảm, nghĩa vụ và rủi ro công bố theo playbook | Chỉ xử lý phạm vi thuộc quyền; kênh/hồ sơ có phân quyền. |
| **Authorized Approver** | Ra quyết định APPROVE/REJECT/REVISE/DEFER cho **đối tượng, kênh, nội dung, phiên bản** | Phải đúng thẩm quyền/ủy quyền, có dấu vết. |
| **Publisher / Channel Operator** | Thực thi gửi bản đã duyệt trên status page/email/portal/partner channel | Kiểm tra version và recipient trước phát; không tự biên tập sau duyệt. |
| **Scribe / Audit Keeper** | Lưu phiên bản, timestamp, người kiểm chứng, approval và delivery exceptions | Không ghi “SENT” khi mới lên lịch hoặc đã chuẩn bị. |
| **Backup / Escalation Contact** | Thay người bận/vắng mặt theo quy trình | Có quyền thực, ACK và thời điểm hiệu lực; không mượn tài khoản. |

Một tổ chức nhỏ có thể gộp một số vai nếu policy cho phép, nhưng phải **chỉ rõ mỗi hành động đang do ai thực hiện và ai có quyền chốt**. Với thông tin có rủi ro lớn, phân tách người soạn/người kiểm chứng/người duyệt là một lớp bảo vệ có ích.

### 2.2. DRI, reviewer và approver khác nhau thế nào?

**Directly Responsible Individual (DRI)** sở hữu **tiến độ và kết quả của bản phát hành**: đảm bảo nhận đủ dữ kiện, xử lý reviewer, xin approval đúng nơi và kiểm tra delivery. DRI **không nhất thiết có quyền phê duyệt nội dung**.

**Reviewer** xác minh trong phạm vi chuyên môn và ghi điều chưa chắc. Ví dụ DB owner có thể xác nhận “trong mẫu 30 requests timeout có 4 đã commit”, nhưng không được từ đó kết luận “tất cả giao dịch an toàn”.

**Approver** chốt bản có thể phát theo ma trận quyền. Với loại thông báo khác nhau, approver có thể là người khác hoặc cần **nhiều phê duyệt chuyên biệt** (kỹ thuật, Legal, Privacy, partner owner), nhưng cần **một quy tắc hoàn tất approval** được nêu rõ. Không để ba người nhận tin “please review” mà ai cũng tưởng người khác chốt.

### 2.3. Bàn giao trách nhiệm không chuyển giao quyền mặc định

Drafter-b nhận ca thay Drafter-a có thể tiếp tục một bản nháp đã có, nhưng **không tự kế thừa** quyền gửi public status page nếu quyền chỉ cấp cho Publisher-a. Comms Lead mới phải kiểm tra danh sách draft, trạng thái approval, kênh và lịch. Nếu thay người phê duyệt, người mới cần đúng ủy quyền và scope.

## 3. Chọn mô hình phê duyệt theo loại thông báo

Không mọi tin đều cần cùng vòng review. Một cập nhật availability theo mẫu đã duyệt có thể đi qua đường nhanh hơn thông báo an ninh/dữ liệu hoặc yêu cầu đối tác điều chỉnh hoạt động tài chính.

### 3.1. Ma trận phân loại rủi ro truyền thông

| Loại thông báo | Claim/hậu quả chủ yếu | Kiểm chứng cốt lõi | Đường duyệt tham khảo |
| --- | --- | --- | --- |
| **Thông báo tác động ban đầu** | Dịch vụ/vùng đang có lỗi, chưa biết nguyên nhân | IC/technical impact + scope + audience | Comms approver theo policy; chủ khách hàng/đối tác nếu kênh riêng. |
| **Cập nhật tiến độ định kỳ** | Tình trạng đang điều tra/giảm ảnh hưởng, mốc tiếp | SITREP mới và delta có nguồn | Đường duyệt vận hành đã định nghĩa; rà thêm nếu có claim mới nhạy cảm. |
| **Hướng dẫn hành động cho khách hàng** | Retry, tạm dừng giao dịch, workaround, xử lý đơn | Service/Business/Data owner kiểm tra an toàn | Comms và chủ nghiệp vụ/người có quyền; thêm Legal/Security khi cần. |
| **Đối tác API/webhook** | Tình trạng API, retry semantics, callback backlog | Partner owner + API/Payments/SRE | Partner/Contract/Comms theo kênh và quyền. |
| **Thông báo phục hồi** | Chức năng đã hoạt động theo tiêu chí nào | Verifier xác nhận end-to-end, dữ liệu, stability window | IC/service owner và approver truyền thông theo policy. |
| **Thông báo Security/Privacy** | Sự kiện bảo mật/dữ liệu, nghĩa vụ, đối tượng và nội dung nhạy cảm | Security/Privacy/Legal xác định facts và trigger | Quy trình chuyên biệt có thẩm quyền, không tự dùng approval availability. |
| **PR/media/executive statement** | Phát ngôn công khai có thể ảnh hưởng nghĩa vụ, niềm tin và uy tín | Factual, audience, legal/compliance và chủ thương hiệu | PR/Legal/executive authority theo quy định. |
| **Thông báo bồi thường/SLA** | Quyền lợi, credit, trách nhiệm hợp đồng, cam kết | Contract/Finance/Legal và tình trạng dịch vụ | Người được phân quyền chốt điều khoản; kỹ sư không tự cam kết. |

**Quan trọng:** đây là **mẫu suy nghĩ**, không phải danh sách approver mặc định. Người học phải chuyển hóa thành ma trận quyền của tổ chức và giữ liên kết tới runbook có hiệu lực.

### 3.2. Chọn đường nhanh không đồng nghĩa bỏ qua rủi ro

Có thể chuẩn bị sẵn:

- Mẫu “đang điều tra”, “đang giảm ảnh hưởng”, “đang xác minh” với vị trí thay thế scope/time.
- Danh sách approver/backup theo service, kênh, ngôn ngữ và loại thông tin.
- Quy tắc **phần nào được giữ nguyên** khi dùng mẫu đã qua review, phần nào cần kiểm chứng mới.
- Nguồn SITREP và người có quyền thay đổi severity/impact.
- Đường escalation nếu approver không ACK theo mốc policy.
- Bước kiểm tra bản nháp **không có biến placeholder hoặc dữ kiện stale** trước phát.

Mẫu đã duyệt về **cấu trúc** không đồng nghĩa một thông điệp **có dữ kiện mới** được tự phê duyệt toàn bộ. Nếu chèn ETA, đánh giá dữ liệu cá nhân hoặc hướng dẫn retry, phải đi đúng đường xem xét của claim đó.

## 4. RACI thực hành cho một thông báo bên ngoài

**RACI** là công cụ làm rõ ai Responsible (thực hiện), Accountable (chịu trách nhiệm ra quyết định cuối), Consulted (được hỏi) và Informed (được thông tin). Nó không thay ma trận phân quyền. Người có nhãn Accountable **phải đúng người có quyền theo policy**, chứ không tự có quyền vì bảng RACI ghi vậy.

### 4.1. Bảng RACI minh họa

| Hoạt động | IC | Comms Lead | Writer | Tech/Data verifier | Legal/Privacy/Partner | Authorized approver | Publisher/Scribe |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Xác nhận impact SITREP | **A** theo incident policy | C | I | **R** | C khi cần | I | I |
| Xác định đối tượng/kênh | C | **R** | I | C | **C/R** theo quan hệ | **A** cho quyết định phát | I |
| Soạn thông báo | C | **A** về tiến độ | **R** | C | C | I | I |
| Kiểm chứng claim | C | Điều phối **R** | Sửa theo phản hồi | **A/R** trong phạm vi chuyên môn | **A/R** cho claim thuộc quyền | I | Ghi chứng cứ |
| Chốt quyền phát bản cụ thể | C | **R** xin duyệt | I | C | C/phê duyệt chuyên biệt | **A** | I |
| Phát bản được duyệt | I | **A** giám sát | I | I | I | I | **R** |
| Xác minh delivery và cập nhật log | I | **A** | I | I | C khi cần | I | **R** |
| Sửa bản đã phát sai | C | **R** điều phối | **R** bản sửa | **R** kiểm chứng lại | C/phê duyệt khi cần | **A** bản đính chính | **R** phát và lưu log |

Trong bảng, một số ô cùng có chữ **A/R theo phạm vi chuyên môn** để thể hiện **cổng xác minh chuyên biệt**, không phải nhiều người cùng có quyền phát cuối. Khi triển khai thực tế, lập **một approver final có thẩm quyền cho từng loại bản phát** và các review/approval bắt buộc tùy nội dung. Không để “tất cả cùng chịu trách nhiệm” dẫn đến không ai trả lời GO.

### 4.2. Mẫu bảng quyền thực thi hơn RACI thuần túy

| Artifact | Owner/DRI | Reviewer bắt buộc | Approver có quyền | Publisher | Fallback |
| --- | --- | --- | --- | --- | --- |
| `PUBLIC-STATUS-01` | @comms-a ACK | @tech-lead ACK | @status-approver theo policy | @status-operator | @status-approver-backup |
| `MERCHANT-EMAIL-02` | @comms-b ACK | @payments-owner, @account-owner | @customer-comms-approver | @crm-operator | @comms-lead-backup |
| `PARTNER-API-03` | @partner-comms ACK | @api-owner, @partner-manager | @partner-approver | @partner-ops | @partner-duty-backup |
| `SECURITY-RESTRICTED-04` | @security-comms ACK | @security-lead, @privacy/legal | @security-notification-authority | @restricted-publisher | Đường backup đặc thù |

Các tên người là **ví dụ**; khi một approver vắng, chỉ gọi người có **ủy quyền thực**, không tự thay bằng kỹ sư cao cấp hơn.

## 5. Luồng chuẩn từ tín hiệu đến thông báo có bằng chứng

```mermaid
flowchart TD
    A["IC/Comms xác định nhu cầu thông báo"] --> B["Tạo MESSAGE BRIEF: impact, audience, channel, deadline"]
    B --> C["Comms Lead giao writer/reviewer/approver/publisher, nhận ACK"]
    C --> D["Writer soạn draft theo SITREP và nguồn có timestamp"]
    D --> E["Technical/Business reviewers kiểm tra từng claim"]
    E --> F{"Có claim thiếu chứng cứ hoặc rủi ro dữ liệu?"}
    F -- "Có" --> G["Sửa/bỏ claim, lấy thêm evidence, đánh dấu UNKNOWN"]
    G --> E
    F -- "Không" --> H["Audience, Security/Privacy/Legal, contract review nếu cần"]
    H --> I{"Đủ điều kiện phê duyệt theo policy?"}
    I -- "Chưa" --> J["DEFER/REVISE/ESCALATE; giữ draft chưa phát"]
    J --> D
    I -- "Đủ" --> K["Approver chốt version + audience + channel + scope"]
    K --> L{"Trước giờ gửi có incident delta làm draft stale?"}
    L -- "Có" --> D
    L -- "Không" --> M["Publisher kiểm tra manifest và gửi đúng bản được duyệt"]
    M --> N["Xác minh message ID, kênh, người nhận, delivery/bounce"]
    N --> O["Scribe lưu audit; Comms hẹn update tiếp hoặc sửa sai"]
    O --> P["IC/Comms xem lại khi impact thay đổi"]
    P --> B
```

Đường vòng ở sơ đồ không đòi hỏi mọi nhóm viết lại toàn bộ thông báo sau mỗi metric thay đổi. Chỉ cần **claim thay đổi thực sự ảnh hưởng nội dung hoặc scope** được xác minh và phê duyệt lại theo chính sách. Cập nhật sự kiện nguy hiểm có thể kích hoạt thông báo nhanh đúng quyền ngoài cadence định kỳ.

### 5.1. Một message brief gọn trước khi soạn

```text
[EXTERNAL MESSAGE BRIEF] INC-20260416-0042 | MSG-EXT-03 | 02:24Z
Purpose: Cập nhật tác động Checkout APAC, chưa xác nhận hồi phục.
Audience: Merchant A/B qua contact được duyệt; public status scope APAC riêng.
Need-to-know: Có request Checkout thất bại; một số timeout có thể đã commit.
Confirmed sources: SITREP v6 <link>, Gateway 5xx <link>,
                   merchant impact report <link>, DB risk <restricted-link>.
Unknown: Unique users affected, transaction integrity toàn bộ, root cause.
Required caution: KHÔNG khuyên retry hàng loạt; không nói "mọi giao dịch lỗi".
Next update: <approved UTC time> và timezone hiển thị.
Writer: @writer-a [PENDING_ACK].
Technical/Business: @ops-verifier, @payments-owner [PENDING_ACK].
Audience: @merchant-csm [PENDING_ACK].
Approver: @customer-comms-approver theo policy.
Publisher: @crm-operator; không gửi trước APPROVED đúng version.
Owner/DRI: @comms-lead (ACK); timeline: <incident>.
```

**Message brief không phải nội dung khách hàng**; nó là hợp đồng nhiệm vụ giữa các vai. Đề bài rõ giúp writer nhanh hơn và reviewer không phải đoán.

### 5.2. Trạng thái công việc là nguồn sự thật riêng

Một work item thông báo có thể đi qua:

```text
NEEDED
  -> BRIEFED
  -> DRAFTING
  -> FACT_REVIEW
  -> SPECIALIST_REVIEW (nếu cần)
  -> PENDING_APPROVAL
  -> APPROVED
  -> SCHEDULED (nếu có)
  -> PUBLISHING
  -> SENT
  -> DELIVERY_CHECK
  -> VERIFIED / PARTIAL_DELIVERY / CORRECTION_NEEDED
```

Các nhánh khác: `REVISE_REQUIRED`, `DEFERRED`, `REJECTED`, `SUPERSEDED`, `CANCELLED`. Đây là **mô hình tham khảo**, không phải trạng thái bắt buộc của một công cụ. Trạng thái hiện hành phải có **owner, timestamp và căn cứ**, không chỉ tick trong bảng.

## 6. Soạn bản nháp: đúng loại người nhận và mức độ chắc chắn

Writer cần biết **mục đích và người đọc** trước khi viết. Một Merchant Operations cần hướng dẫn đối soát; một người mua hàng cuối cần biết chức năng có thể không hoạt động; đối tác API cần thông tin endpoint/callback và khuyến nghị kỹ thuật đã được duyệt.

### 6.1. Cấu trúc thông báo sự cố bên ngoài

1. **What:** chức năng nào bị ảnh hưởng, tránh ngôn ngữ hạ tầng khó hiểu.
2. **Who/where:** phạm vi nhóm người dùng, vùng, tenant/đối tác nếu phù hợp và được phép.
3. **When:** cửa sổ tác động đã xác minh hoặc thời điểm phát hiện, nêu múi giờ.
4. **Current status:** đang điều tra, giảm thiểu, xác minh hay đã hồi phục theo tiêu chí.
5. **Safe action:** nếu có hướng dẫn người nhận thực hiện, phải được chủ nghiệp vụ/kỹ thuật kiểm chứng.
6. **Uncertainty:** điều chưa xác minh, không gán nguyên nhân hoặc ETA khi chưa có căn cứ.
7. **Next update/contact:** thời điểm cập nhật tiếp và kênh hỗ trợ chính thức.
8. **Approval/metadata nội bộ:** phiên bản, người duyệt và nguồn, **không đưa thông tin nội bộ nhạy cảm vào bản phát công khai**.

### 6.2. Cách diễn đạt sai và cách chỉnh

| Bản nháp dễ sai | Rủi ro | Sửa theo bằng chứng |
| --- | --- | --- |
| “18% khách hàng bị lỗi” từ chart 18% request | Đổi sai mẫu số, làm sai tác động | “Khoảng 18% request Checkout qua route A thất bại trong cửa sổ đã đo”; cần dịch sang ngôn ngữ khách hàng phù hợp khi phát. |
| “Tất cả giao dịch timeout đều thất bại” | Có thể đã commit, retry gây trùng | “Một số yêu cầu chưa có kết quả rõ; chúng tôi đang đối soát trạng thái giao dịch.” |
| “Nguyên nhân do nhà cung cấp X” khi chỉ trùng giờ vendor lỗi | Quy kết chưa có bằng chứng, tác động quan hệ hợp đồng | “Chúng tôi đang điều tra một thành phần phụ thuộc”, nếu người có quyền cho phép. |
| “Dịch vụ đã khôi phục” vì rollout job thành công | Lẫn execution với customer recovery | “Một biện pháp giảm ảnh hưởng đã hoàn tất; đang kiểm tra hành trình và dữ liệu.” |
| “Dự kiến hết lỗi lúc 10:00” vì có SITREP 10:00 | ETA không có cơ sở | “Chúng tôi sẽ cập nhật tình hình tiếp theo vào 10:00 [timezone].” |
| “Không có ảnh hưởng bảo mật” khi chỉ chưa thấy alert | Có thể vượt phạm vi xác minh | Không đưa tuyên bố an ninh nếu chưa có xác minh/duyệt chuyên biệt. |
| “Tất cả khách ở châu Á” khi chỉ route APAC subset | Scope quá rộng | Xác định phạm vi phù hợp evidence; nếu không đủ dữ kiện, nói “một số yêu cầu trong khu vực…”. |
| “Hãy thử thanh toán lại ngay” khi idempotency chưa rõ | Có thể tạo lệnh trùng | Chỉ hướng dẫn check status hoặc liên hệ hỗ trợ theo cách đã được Payments/Comms duyệt. |

### 6.3. Mẫu bản nháp trung tính khi chưa có root cause

```text
[DRAFT — CUSTOMER STATUS, NOT APPROVED]
Title: Gián đoạn một phần yêu cầu Checkout tại APAC
Chúng tôi đang điều tra tình trạng một số yêu cầu thanh toán
không hoàn tất như mong đợi tại khu vực APAC.
Đội ngũ đang triển khai các biện pháp giảm ảnh hưởng và xác minh
trạng thái những yêu cầu có kết quả chưa rõ.
Thông tin về nguyên nhân và phạm vi người dùng vẫn đang được kiểm chứng.
Chúng tôi sẽ cung cấp bản cập nhật tiếp theo vào <UTC timestamp
và giờ địa phương nếu cần> tại <kênh chính thức>.
```

Đây là **mẫu học tập**, không phải bản được duyệt. Chỉ phát sau khi xác nhận source, audience, contact, các rủi ro và quyền theo quy trình.

## 7. Kiểm chứng từng claim: chống truyền nhầm giả thuyết thành sự thật

**Fact checking** là kiểm tra từng câu khẳng định quan trọng bằng bằng chứng có thẩm quyền. Không đủ nếu reviewer chỉ nhắn “đọc thấy ổn”.

### 7.1. Claim ledger: từng câu phải có nguồn

| Claim trong bản dự kiến | Phân loại | Nguồn kiểm chứng | Trạng thái |
| --- | --- | --- | --- |
| “Checkout APAC đang có lỗi một phần” | Impact fact | Synthetic + Gateway metrics có scope/time | `VERIFIED_IN_SCOPE` |
| “Lỗi bắt đầu lúc 02:10Z” | Temporal claim | Detection/observability timeline, clock/source | `ESTIMATED_START` nếu chưa xác minh chính xác |
| “Merchant A/B có yêu cầu lỗi” | Tenant fact | Impact report và owner được phép | `VERIFIED_IN_SCOPE`; chỉ trong targeted notice |
| “Mọi yêu cầu timeout đều thất bại” | Transaction claim | DB đối soát cho thấy có commit | `REJECTED` |
| “Đã hoàn tất traffic shift” | Execution fact | Change job/control plane | `VERIFIED_EXECUTION_ONLY` |
| “Dịch vụ đã phục hồi” | Recovery claim | User journey, data/backlog, stability window | `NOT_YET_VERIFIED` |
| “Có thể thử lại an toàn” | Advice/action claim | Payments idempotency/runbook và quyền duyệt | `PENDING_BUSINESS_REVIEW` |
| “Sẽ cập nhật vào 03:00Z” | Commitment | Comms schedule/owner đã ACK | `READY_AFTER_APPROVAL` |

Một claim có thể **đúng trong một mẫu nhỏ nhưng không đủ để phát ở phạm vi rộng**. Ví dụ 10/10 synthetic EU đạt không chứng minh Checkout APAC đã phục hồi.

### 7.2. Thực hành đánh dấu mức chắc chắn

- **CONFIRMED:** có nguồn đã kiểm chứng với cửa sổ và phạm vi.
- **ESTIMATED:** ước lượng hợp lý có phương pháp và hạn chế.
- **HYPOTHESIS:** giả thuyết, chưa được phát như kết luận root cause.
- **UNKNOWN:** chưa biết hoặc monitoring thiếu; không tự chuyển thành phủ định.
- **CONFLICTING:** các nguồn khác phạm vi/cửa sổ hoặc có lỗi đo; cần giải quyết.
- **SUPERSEDED:** dữ kiện đúng ở bản cũ nhưng đã bị bản mới thay thế.

Reviewer phải nêu rõ **“xác minh điều gì, không xác minh điều gì”**, không chỉ một dấu duyệt.

### 7.3. Mẫu kiểm chứng nội bộ

```text
[FACT REVIEW] INC-20260416-0042 | MSG-EXT-03 v4 | 02:31Z
Reviewer: @technical-lead (ACK)
Claim 1 "Một số Checkout APAC bị lỗi": VERIFIED_IN_SCOPE
  Source: <synthetic> <gateway-metrics>, window 02:20–02:30Z.
Claim 2 "Traffic shift đang giảm lỗi": VERIFIED_TREND_ONLY
  Source: <before-after>; chưa đủ end-to-end/data checks.
Claim 3 "Dịch vụ đã khôi phục": REJECT — chưa đạt recovery criteria.
Claim 4 "Khách có thể retry": BLOCK — idempotency/reconciliation chưa rõ.
Claim 5 "Next update 03:00Z": cần Comms owner xác nhận lịch.
Result: REVISE_REQUIRED, chưa đủ điều kiện approval; xin writer sửa v5.
Notes: Không đưa tenant IDs hoặc transaction details vào public version.
```

### 7.4. Trạng thái verification phụ thuộc thời điểm

Giả sử lúc 02:31Z claim “chỉ APAC bị ảnh hưởng” được xác minh trong dữ liệu hiện có, nhưng 02:33Z synthetic EU bắt đầu lỗi. Trước khi gửi lúc 02:35Z, Publisher/Comms phải chạy **freshness check**. Approval cho bản cũ có thể không còn hợp lệ; **không gửi nội dung sai vì đã duyệt một phút trước**.

Một bản đã phát đúng tại thời điểm cũ không cần bị xóa khỏi lịch sử. Nếu tình hình đổi, phát bản tiếp theo có `as_of` mới; nếu bản cũ thực sự sai, thực hiện quy trình đính chính.

## 8. Technical review khác với review hành động người dùng

Đội kỹ thuật có thể chứng minh 5xx giảm, nhưng lời khuyên “nên bấm thanh toán lại” còn phụ thuộc nghiệp vụ, trạng thái giao dịch, SDK retry/idempotency và nghĩa vụ hợp đồng.

### 8.1. Ba lớp đánh giá

| Lớp | Câu hỏi | Người nên tham gia |
| --- | --- | --- |
| **Technical facts** | Endpoint/region nào lỗi; change nào đã chạy; metric có cửa sổ nào? | Ops/SRE/Service Owner. |
| **Customer/business effects** | Người dùng/tenant nào thất bại; transaction đã commit chưa; backlog còn gì? | Product/Payments/DB/Impact Owner. |
| **Permitted customer instruction** | Có được yêu cầu retry, chuyển kênh, dừng xử lý hoặc liên hệ ai? | Business/Data/Partner owners, Comms và người có quyền tương ứng. |

Một thông điệp chỉ nói trạng thái ảnh hưởng có thể không cần xác nhận mọi chi tiết retry. Nhưng khi **đưa khuyến nghị thao tác**, phải kiểm tra rủi ro hậu quả.

### 8.2. Phân biệt thực thi mitigation với recovery

- **Change APPROVED:** mới có quyền làm trong scope.
- **Job EXECUTED:** công cụ xác nhận đã thực hiện.
- **Metrics IMPROVING:** một số tín hiệu giảm lỗi.
- **User journey VERIFIED:** hành trình người dùng đạt điều kiện trong phạm vi đo.
- **Data integrity VERIFIED:** dữ liệu/backlog/transaction được xác nhận theo tiêu chí liên quan.
- **INCIDENT RECOVERED/RESOLVED:** người có thẩm quyền chốt theo policy.

Không bỏ qua các bước giữa chỉ vì muốn dùng chữ “đã khôi phục” trên status page. Với nhiều vùng/tenant, phục hồi có thể **không đồng thời**; thông báo cần chỉ đúng phân đoạn.

## 9. Specialist review: Legal, Privacy, Security và hợp đồng

Một thông báo availability thông thường và một thông báo sự kiện dữ liệu **không cùng cơ chế phê duyệt**. Khi có dấu hiệu nhạy cảm, Comms cần huy động người có quyền **đúng lúc**, không chờ root cause hoàn chỉnh mới hỏi.

### 9.1. Khi nào phải đưa nội dung sang review chuyên biệt?

- Có giả thuyết hoặc bằng chứng liên quan tới **truy cập trái phép, thông tin cá nhân, secrets, dữ liệu giao dịch**.
- Đề xuất nêu danh tính khách hàng/tenant hoặc nhà cung cấp có thể gây lộ thông tin hợp đồng.
- Cần phát ngôn về **nghĩa vụ thông báo**, vi phạm, số bản ghi bị ảnh hưởng hoặc trách nhiệm pháp lý.
- Muốn nêu hoặc hứa **SLA credit, hoàn tiền, bồi thường, xử lý hợp đồng**.
- Đối tác phải điều chỉnh xử lý tài chính, retry hoặc dữ liệu theo hướng dẫn.
- Thông báo có thể đến người ở nhiều khu vực pháp lý khác nhau.
- Phải báo cơ quan quản lý hoặc người nhận được pháp luật/hợp đồng chỉ định.

**Không tự đặt một thời hạn luật chung** cho mọi incident. Chính sách và tư vấn có thẩm quyền quyết định trigger, thời điểm, người nhận, ngôn ngữ, hình thức và lưu hồ sơ.

### 9.2. Review có quyền hạn, không phát tán chứng cứ

Khi Security điều tra, Comms có thể được biết:

```text
[SECURITY RESTRICTION FOR COMMS] INC-20260416-0042
Một nhánh Security/Privacy đang triage dấu hiệu chưa xác minh.
Không công bố kết luận vi phạm dữ liệu hoặc "không có ảnh hưởng bảo mật".
Thông tin được phép dùng cho availability notice: impact Checkout đã xác minh.
Claim cần Security/Privacy/Legal phê duyệt riêng: mọi phát ngôn về dữ liệu,
nguyên nhân an ninh, số bản ghi, nghĩa vụ và đối tượng thông báo.
Restricted evidence location: <approved restricted source>.
Liaison: @security-comms; request review ID <ref>.
```

Nội dung nhạy cảm được giữ trong hệ thống có phân quyền; không copy PII, token hay audit thô vào kênh thông cáo rộng để “mọi người cùng duyệt”.

### 9.3. Hai loại quyết định không nên trộn

**Quyết định cho phép phát cập nhật availability:** “Checkout APAC đang ảnh hưởng một số request; đang giảm thiểu; lần cập nhật tiếp theo…”.

**Quyết định thông báo dữ liệu/an ninh:** “Sự kiện đã được xác nhận thuộc loại nào, nhóm nhận và thời hạn nào, thông tin gì bắt buộc/được phép”. Điều thứ hai phải theo đường Security/Privacy/Legal và quyền thực tế. Không được dùng approval status page làm approval thông báo dữ liệu.

### 9.4. Đối tác B2B và trách nhiệm chuyển tiếp

Đối tác tích hợp có thể cần thông điệp kỹ thuật, trong khi người dùng cuối của họ nhận tin qua chính đối tác. Chủ quan hệ hợp đồng phải kiểm tra **ai có trách nhiệm thông báo downstream**. Người có quyền không nên tự gửi cho end users lấy từ logs của merchant/partner. Việc chọn audience và quyền dùng dữ liệu liên hệ là cổng kiểm soát **bên cạnh** kiểm chứng nội dung.

## 10. Approval là quyết định có phạm vi, không phải câu “OK”

Một approval đầy đủ phải xác định:

- **message_id / version / digest** của nội dung.
- **incident_id** và mục đích phát.
- **audience version**, tập người nhận và phạm vi hiển thị.
- **channel**, ngôn ngữ và khu vực có thể công bố.
- **review facts** hoặc claim ledger version dùng làm căn cứ.
- **approver** có quyền, mốc và quyết định.
- **constraints:** không thêm ETA, không công bố nguyên nhân, không tự mở rộng người nhận.
- **validity/freshness:** mốc gửi hoặc điều kiện bản phải được xem lại nếu incident thay đổi.
- **publisher** được chỉ định và mốc phát/kiểm tra.
- **link audit** cho reviewer, người chốt, version và time.

### 10.1. Các kết quả phê duyệt phải rõ

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **APPROVED** | Có quyền phát đúng version/scope/kênh và điều kiện | Publisher kiểm tra lại freshness trước gửi. |
| **REVISE_REQUIRED** | Có lỗi claim, cách diễn đạt, audience hoặc thiếu bằng chứng | Writer tạo version mới; reviewer xét phần thay đổi, xin approval lại. |
| **DEFERRED** | Chưa thể quyết định vì thiếu điều kiện, người nhận hoặc quyền | Giao blocker có owner/report-by và điều kiện xem lại. |
| **REJECTED / NO-GO** | Không được phát bản đó trong phạm vi nêu | Giữ log lý do, tìm bản hoặc phương án khác được phép. |
| **EXPIRED / SUPERSEDED** | Approval không còn áp dụng vì phiên bản, thời gian, scope hoặc dữ kiện đổi | Không gửi; đánh giá lại và xin duyệt phù hợp. |

**ACK review** khác **approval**. Một reviewer nói “đã nhận, sẽ xem” chỉ giải quyết bước nhận công việc. Nếu người phê duyệt nói “OK, nhưng nhớ sửa một câu”, đó thường là **REVISE_REQUIRED**, không nên tự coi bản sửa là đã được duyệt trừ khi policy có cơ chế chấp thuận rõ cho chỉnh sửa đó.

### 10.2. Một approval không tự mở rộng

```text
[EXTERNAL COMMS APPROVAL] INC-20260416-0042 | MSG-EXT-03 v5
Decision: APPROVED
Approver: <authorized customer-comms approver>
Approved_at: 2026-04-16T02:33:00Z
Audience: Merchant A/B operations contacts, audience-plan v2 ONLY.
Channel: Enterprise incident email.
Language: vi.
Content artifact: <versioned-message-v5> | digest <checksum/ref>.
Verified claims: <claim-ledger-v5>.
Conditions:
- Không thêm "đã khôi phục", root cause, ETA hoặc lời khuyên retry.
- Nếu impact mở sang EU hoặc transaction state đổi, hold và xem lại.
- Publisher @crm-operator gửi trong khung đã duyệt, ghi message ID/delivery.
- Comms @comms-lead giữ lịch cập nhật tiếp theo 03:00Z.
Approval record: <link>.
```

Bản duyệt trên **không cho phép** gửi tới tất cả merchant khác, đăng nguyên văn lên public status page hoặc tạo bản tiếng Anh với claim khác mà không qua quy trình phù hợp.

### 10.3. Tránh “approval shopping”

Nếu Approver A từ chối vì thông tin chưa chắc, không gọi ngẫu nhiên Approver B để tìm một câu “GO” thuận tiện. Escalate **đúng chain có thẩm quyền**, cung cấp bằng chứng và lý do cần chốt. Nếu policy có quyền tái xét, ghi ai đã **thay thế** quyết định nào và vì sao.

### 10.4. Phân tách nhiệm vụ có ích ở đâu?

Đối với bản tin có hậu quả cao, tránh để một người vừa tự kết luận dữ liệu, vừa tự duyệt và phát nếu policy yêu cầu kiểm soát độc lập. Trong đội nhỏ hoặc incident ngoài giờ, có thể dùng **đường phê duyệt khẩn đã ủy quyền**, reviewer backup hoặc mẫu đã phê duyệt trước; không tự sáng tạo quyền bỏ kiểm soát.

## 11. Quản lý phiên bản, freshness và đóng băng trước khi gửi

Một incident thay đổi nhanh: lúc 02:30Z status “đang điều tra”, 02:34Z Gateway 5xx giảm, 02:35Z DB phát hiện rủi ro ghi trùng. Nếu người phát dùng bản draft từ 02:25Z, dù ngôn ngữ đẹp, thông tin có thể đã sai hoặc thiếu rủi ro quan trọng.

### 11.1. Mỗi artifact nên có phiên bản

- `SITREP v8` phản ánh tác động lúc `as_of 02:30Z`.
- `AUDIENCE v3` phản ánh nhóm nhận đã quyết định và các coverage gaps.
- `CLAIMS v5` ghi danh sách câu đã được kiểm chứng.
- `MESSAGE v6` là bản sẽ được duyệt/phát.
- `APPROVAL D-12` chỉ tới MESSAGE v6 + AUDIENCE v3 + CHANNEL + điều kiện.
- `DISPATCH R-27` xác nhận bản nào đã gửi, lúc nào, qua kênh nào.

Khi một bản thay đổi, **approval cũ có thể không còn hiệu lực**. Không dùng nhãn `final.docx` hay `latest-message` mà không có revision cụ thể.

### 11.2. Mốc thời gian cần phân biệt

| Mốc | Ý nghĩa |
| --- | --- |
| `incident_event_at` | Khi tác động hoặc sự kiện thực xảy ra theo nguồn. |
| `observed_at` | Khi metric/đầu mối quan sát được. |
| `sitrep_as_of` | Bức tranh tình trạng được xác nhận đến thời điểm này. |
| `reviewed_at` | Reviewer đánh giá claim tại thời điểm đó. |
| `approved_at` | Người có quyền phê duyệt phiên bản cụ thể. |
| `scheduled_at` | Hệ thống được đặt để gửi, chưa phải đã gửi. |
| `sent_at` / `published_at` | Khi thực sự phát qua kênh. |
| `delivered_at` / `acknowledged_at` | Kênh báo đến nơi hoặc đối tác xác nhận, nếu có. |
| `next_update_at` | Mốc thông tin tiếp theo, **không phải ETA recovery**. |

Dùng timestamp có offset hoặc UTC, thêm timezone IANA khi hiển thị lịch cho vùng khác nhau. Ví dụ `2026-04-16T02:30:00Z` là `09:30 ICT` ở Việt Nam; không chỉ viết “9:30” nếu đối tác ở múi giờ khác.

### 11.3. “Send gate” ngay trước phát

Publisher/Comms Lead tự kiểm tra:

1. Có approval **APPROVED** cho đúng message version, audience, channel, ngôn ngữ?
2. Có bản SITREP hoặc event update **mới hơn** làm claim, scope hoặc lời khuyên không còn đúng?
3. Có placeholder, TODO, internal link, secret, PII, tên tenant khác, dữ liệu hạn chế quyền trong bản gửi không?
4. Có nguy cơ gửi nhầm To/CC, list sai, kênh không hoạt động hoặc trạng thái subscription sai?
5. Ai đang giữ quyền phát? Có một publisher được giao và ACK?
6. Hệ thống gửi có đang chờ một job tương tự, có thể gây duplicate không?
7. Có kế hoạch xác minh gửi và mốc cập nhật tiếp theo?

Nếu một điều kiện thiết yếu chưa đạt, **HOLD** và gọi đúng owner/approver. Đã hứa giờ cập nhật không cho phép gửi một bản có nội dung sai.

## 12. Khi không đủ thời gian duyệt: đường khẩn nhưng không tùy tiện

Thời gian trong incident có giá trị. Một nhánh Comms bị chặn vì approver vắng mặt cần được **chuyển cấp có yêu cầu cụ thể**.

### 12.1. Phân biệt thiếu người với thiếu quyền

| Blocker | Hành động phù hợp |
| --- | --- |
| Writer chưa ACK | Giao writer backup, giữ brief và mốc. |
| Technical reviewer đang giữ production job | Gọi reviewer dự phòng có năng lực/quyền; không rút operator giữa lệnh rủi ro. |
| Reviewer không thể xác minh root cause | Bỏ claim root cause hoặc ghi UNKNOWN, vẫn đánh giá tác động đã xác minh. |
| Approver không ACK | Theo paging/backup escalation chain; giữ trạng thái PENDING_APPROVAL. |
| Người phản hồi không có thẩm quyền | Định tuyến tới đúng authority, không coi câu “đồng ý” là approval hợp lệ. |
| Legal/Privacy cần xét trigger | Dùng playbook chuyên biệt; không gửi data/security conclusion từ bản availability. |
| Status page tool gặp sự cố | Dùng kênh dự phòng đã được phê duyệt; không tự đăng bằng tài khoản cá nhân. |
| Bản mới vừa làm approval cũ stale | Sửa scope/nội dung và phê duyệt lại theo policy. |

### 12.2. Mẫu escalation có thể hành động

```text
[ESCALATION — EXTERNAL NOTICE APPROVAL] INC-20260416-0042
Message: MSG-EXT-03 v5 | audience-plan v2 | channel enterprise email.
Impact: Merchant A/B đang chịu lỗi Checkout APAC đã xác minh.
Due: <mốc update theo policy/commitment, UTC>.
Blocker: Approver hiện hành chưa ACK; approval còn PENDING.
Facts verified: <claim-ledger-v5>, không nêu root cause/ETA.
Safety: Chưa gửi, không hướng dẫn retry thiếu duyệt.
ASK: Approver backup có thẩm quyền ACK và chốt
     APPROVE / REVISE / NO-GO cho bản/recipient cụ thể.
Owner: @comms-lead (ACK), reviewer @payments-owner (ACK).
If no response: thực hiện đường tiếp theo của runbook, giữ deadline visible.
Record: <incident> <message> <approval-audit>.
```

Mốc phản hồi và thứ tự escalation **do chính sách, severity và nghĩa vụ thực tế quyết định**. Không tự bịa “sau 5 phút mọi người được quyền gửi”.

### 12.3. Lựa chọn khi một số claim chưa thể xác minh

Thay vì trì hoãn mọi thông tin đến khi biết root cause, có thể:

- Gửi **bản impact-only** theo mẫu/kênh đã được duyệt, không thêm nguyên nhân.
- Nêu “đang xác minh” và **mốc cập nhật tiếp**, không bịa ETA.
- Giảm phạm vi người nhận nếu chưa có cơ sở gửi rộng, miễn không bỏ nghĩa vụ cần rà.
- Phân tách **thông báo availability** khỏi **thông báo Security/Privacy** chuyên biệt.
- Để khuyến nghị retry/chuyển tiền sang bản riêng sau khi chủ nghiệp vụ xác minh.
- Chuyển quyết định audience, pháp lý hoặc kênh sang người có thẩm quyền.

Lựa chọn này phải **được duyệt**, không phải writer tự ý “rút gọn nên chắc không cần duyệt”.

## 13. Kiểm soát phát hành: đã duyệt rồi vẫn có thể gửi sai

Một thông báo có nội dung chính xác nhưng gửi sai người/đối tác hoặc sai ngôn ngữ cũng là sự cố truyền thông.

### 13.1. Publisher phải xác minh cả bốn khớp nối

| Khớp nối | Câu hỏi |
| --- | --- |
| **Message ↔ Approval** | Nội dung checksum/revision có đúng bản được duyệt? |
| **Audience ↔ Approval** | Danh sách/segment/tenant và contact có đúng scope được duyệt? |
| **Channel ↔ Approval** | Đúng status page, email, partner portal, webhook hay kênh hạn chế quyền? |
| **Time ↔ Facts** | Dữ kiện/phiên bản tại thời điểm gửi còn đủ mới? |

Cần lưu `message_id`, `approval_id`, `audience_version`, `channel`, `publisher` và `sent_at`. Nếu công cụ hỗ trợ, dùng một **publish manifest** để người phát hành có thể kiểm tra trước gửi.

### 13.2. Mẫu publish manifest

```yaml
incident_id: INC-20260416-0042
message_id: MSG-EXT-03
message_version: 5
message_artifact: "<approved-content-v5>"
audience_plan_version: 2
audience_scope: "merchants-route-a-apac"
channel: enterprise_incident_email
language: vi
approval:
  decision: APPROVED
  authority: "<authorized-approver>"
  approval_id: D-COMMS-12
  approved_at: "2026-04-16T02:33:00Z"
  approval_record_url: "<approval>"
  restrictions:
    - "Không thêm ETA, root cause hoặc hướng dẫn retry"
    - "Không gửi ngoài Merchant A/B"
publish:
  owner: crm-operator
  owner_ack: true
  status: READY
  planned_at: "2026-04-16T02:36:00Z"
  sent_at: null
  provider_message_id: null
  delivery_state: NOT_SENT
  next_customer_update_at: "2026-04-16T03:00:00Z"
sources:
  sitrep_version: 6
  claims_version: 5
  audience_decision_log: "<audience-log>"
```

Đây là **YAML vận hành minh họa**, không phải schema bắt buộc của phần mềm hay metadata bài học. Ở trạng thái trên, **chưa được ghi SENT** vì `sent_at: null`.

### 13.3. Đối soát khi gửi một batch

Với email targeted:

1. Chọn đúng recipient list đã được phê duyệt, lưu version và tổng số ở cấp phù hợp.
2. Chạy validation tránh trùng contact/tenant và hạn chế lộ danh tính qua To/CC.
3. Gửi qua công cụ và tài khoản có quyền, không mượn credentials.
4. Lưu provider message ID, request ID, timestamp và version.
5. Kiểm tra hard bounce, reject, partial delivery, kênh dự phòng.
6. Cập nhật từng segment có ngoại lệ; không đánh dấu toàn bộ là “đã thông báo” khi có nhóm chưa đến.
7. Đảm bảo lịch Comms tiếp theo đã có owner nhận trách nhiệm.

**DISPATCHED ≠ DELIVERED ≠ READ ≠ ACKNOWLEDGED.** Với đối tác được yêu cầu làm thao tác kỹ thuật, cần ACK theo hợp đồng/kênh, không dựa vào email-open tracking như chứng cứ duy nhất.

### 13.4. Gửi đúng nội dung nhưng kênh chính hỏng

Nếu status page hoặc hệ thống email gặp lỗi cùng lúc incident, Comms Lead dùng **kênh dự phòng đã được duyệt** với audience, nội dung và quyền tương ứng. Không tự dùng email cá nhân, social account chưa được cấp hoặc công cụ không có audit vì “khẩn quá”.

## 14. Khi nào thông báo đã duyệt phải dừng hoặc sửa?

Một bản vừa được duyệt có thể stale **trước khi bấm gửi**, hoặc phát ra rồi mới phát hiện sai.

### 14.1. Trigger tạm dừng trước phát

- Tác động lan sang region/tenant mới, bản nói “chỉ APAC” không còn đúng.
- Bản nói “đang giảm ảnh hưởng”, nhưng rollback thất bại hoặc sự cố tái phát.
- Bản nói “đã phục hồi”, nhưng synthetic/backlog/data integrity chưa đạt.
- Security/Privacy xuất hiện dấu hiệu làm thay đổi nội dung hoặc đối tượng được phép.
- Audience list/contract/contact đã được thay đổi hoặc có nguy cơ gửi sai tenant.
- Claim được xác minh bằng metric đã stale sau production change quan trọng.
- Publisher phát hiện bản draft có nội dung khác revision đã duyệt.
- Bản status page của một incident khác bị trộn nhầm vào tin hiện tại.

Khi gặp trigger: **đánh dấu HOLD / APPROVAL_REVIEW**, báo Comms Lead và người có quyền, làm mới nguồn và tạo version nếu cần. Không tự sửa vài chữ trong bản đã được duyệt và giữ nguyên approval như không có gì xảy ra.

### 14.2. Quy trình đính chính sau phát

1. Ghi rõ bản đã phát, audience, channel, timestamp, claim sai hoặc thiếu.
2. Đánh giá tác động của thông tin sai: người nhận có thể **thử lại giao dịch, ngừng dịch vụ hoặc hiểu sai nghĩa vụ** không?
3. Báo IC, Comms Lead và reviewer/Legal/Security theo phạm vi.
4. Soạn bản đính chính **có dẫn chiếu rõ** tới thông tin trước, không xóa lịch sử.
5. Xác minh sự thật và audience tương ứng; approval mới cho correction.
6. Phát qua kênh phù hợp, ưu tiên đúng nhóm đã nhận bản lỗi; kiểm tra delivery.
7. Ghi timeline, thông tin đã sửa, ai chốt, khi nào và action items hậu kiểm.

Không phải mọi typo đều cần quá trình giống một sai sót dữ liệu có thể khiến khách hàng thao tác nguy hiểm; **mức kiểm soát theo hậu quả**, nhưng vẫn cần audit và người có quyền.

### 14.3. Mẫu đính chính trung tính

```text
[DRAFT — CORRECTION, NOT APPROVED]
Trong bản cập nhật trước lúc <timestamp>, chúng tôi đã mô tả
<phần thông tin cần sửa>. Sau khi kiểm tra thêm, thông tin được xác minh
tại thời điểm <as_of> là <kết luận đúng và phạm vi>.
Chúng tôi đang <hành động thực tế đã xác minh> và sẽ cập nhật tiếp
vào <mốc có timezone>. Nếu cần hỗ trợ về <hành trình liên quan>,
vui lòng dùng <kênh chính thức được duyệt>.
```

Cách viết nên thừa nhận thay đổi có căn cứ, không dựng một nguyên nhân chưa rõ hoặc lặng lẽ sửa status page mà không lưu lịch sử.

## 15. Bàn giao giữa ca khi vòng review/phê duyệt còn dở

Một thông báo có thể **dừng ở PENDING_APPROVAL** đúng lúc Communications Lead hoặc approver chuyển ca. Người mới cần hiểu **quyền và cam kết**, không chỉ thấy bản nháp.

### 15.1. Gói handoff tối thiểu

- Incident ID, severity/state từ nguồn chính thức, SITREP version và `as_of`.
- Audience, channel, language và **nghĩa vụ/đầu mối hợp đồng** nếu có.
- Message ID/version/draft link, claim ledger và reviewer đã ACK/xác minh gì.
- Approval đang ở trạng thái nào, người có thẩm quyền nào được gọi và backup.
- Quyết định đã có: APPROVED/REVISE/DEFER/NO-GO và restrictions.
- Bản nào đã thực sự phát, mốc phát, trạng thái delivery, bản sửa nếu có.
- Mốc cập nhật đã hứa và trigger báo ngay khi incident thay đổi.
- Contact registry/channel nào được phép dùng, nguồn nào bị hạn chế quyền.
- Người nhận mới có quyền, đã đọc bản, đã ACK và mốc chuyển trách nhiệm.
- Nếu publisher/job đang gửi, trạng thái batch thực tế và rủi ro gửi trùng.

### 15.2. Mẫu handoff

```text
[COMMS HANDOFF PROPOSED] INC-20260416-0042 | 02:52Z
Outgoing @comms-a -> incoming @comms-b, proposed effective 03:00Z.
Current SITREP: v7 as_of 02:50Z, Checkout APAC VERIFYING.
MSG-EXT-03 v5 Merchant A/B: APPROVED and SENT 02:36Z,
  Merchant B email hard bounce -> @merchant-csm xử lý backup.
MSG-EXT-04 v2 Partner P1: FACT_REVIEW completed,
  audience/contract review PENDING; chưa được gửi.
D-COMMS-12 chỉ áp dụng MSG-EXT-03 v5 audience v2/channel email.
Restrictions: Không nói recovered, không hướng dẫn retry khi data chưa rõ.
Customer update 03:00Z; Partner P1 review 03:05Z.
Evidence: <incident> <messages> <approvals> <delivery-log>.
@comms-b: xác minh quyền, nguồn và mốc, gửi [ACK COMMS HANDOFF].

[ACK COMMS HANDOFF] Tôi đã xem approval scope, draft, bounce và deadlines.
Nhận workstream từ thời điểm được công bố; chưa tự phát Partner P1 notice.
```

Khi không có ACK, không tự coi handoff xong; gọi backup theo policy. Nếu người cũ mất kết nối, người có quyền điều phối tiếp nhận phải kiểm tra **trạng thái batch gửi thật** để tránh gửi trùng.

## 16. Kịch bản xuyên suốt: Checkout APAC và thông báo cho Merchant

Tình huống sau hoàn toàn **mô phỏng**. Service gồm Checkout API, Gateway, Payments DB và Callback Queue. Có khách hàng merchant B2B và người dùng cuối qua ứng dụng của merchant. Một phần request Checkout APAC lỗi; một số client timeout có thể đã commit.

### 16.1. Bối cảnh và phân vai

- **IC:** @ic-oncall, sở hữu impact/state và nhịp điều phối, không mặc nhiên duyệt hợp đồng.
- **Comms Lead:** @comms-a, DRI cho thông báo Merchant/Status.
- **Writer:** @writer-a, chuẩn bị bản theo brief.
- **Technical Verifier:** @gateway-sme, kiểm tra tác động API, vùng và trạng thái mitigation.
- **Business/Data Verifier:** @payments-owner, xác minh claim an toàn giao dịch/retry.
- **Audience Reviewer:** @merchant-csm, kiểm tra Merchant A/B, contact và nghĩa vụ.
- **Approver:** @customer-comms-approver theo chính sách giả định.
- **Publisher:** @crm-operator gửi email; @status-operator cập nhật public status.
- **Scribe:** @scribe-a ghi phiên bản, approval và delivery.

Người học cần phân biệt rõ **người đã xem bản nháp** với **người được quyền phê duyệt**.

### 16.2. Dữ kiện vào 09:20 ICT

```text
[COMMAND SITREP] INC-20260416-0042 | 09:20 ICT
Impact: Checkout API APAC tăng timeout/5xx trên route A.
Confirmed: Synthetic Checkout thất bại trong một phần thử nghiệm;
           Merchant A/B có attempts lỗi trong cửa sổ đã đo.
Data risk: Một số request timeout vẫn có thể đã commit.
Unknown: Unique users affected, root cause cuối, toàn bộ transaction states.
Mitigation: Ops đánh giá/chạy theo approval riêng, chưa chứng minh recovered.
Next technical review: 09:28 ICT.
Comms goal: Cung cấp thông tin ảnh hưởng chính xác cho Merchant A/B,
            không khuyến nghị retry khi chưa được Payments xác nhận.
```

Ở đây chỉ có **bản nguồn nội bộ**. Nó chưa xác định câu cuối cùng sẽ dùng cho khách hàng hoặc có được phát cho người dùng cuối của merchant hay không.

### 16.3. Timeline soạn – kiểm chứng – duyệt – gửi

| Giờ ICT | Hoạt động | Trách nhiệm/điểm kiểm soát |
| --- | --- | --- |
| **09:10** | Synthetic và Gateway ghi nhận lỗi | IC tuyên bố incident theo policy; chưa cần biết root cause để triage thông tin. |
| **09:18** | Impact report xác định Merchant A/B có attempts lỗi | Impact/Audience Owner chuẩn bị nhóm nhận; không suy số unique users. |
| **09:20** | DB phát hiện timeout có thể đã commit | Payments báo guardrail, không phát hướng dẫn retry mù. |
| **09:22** | Comms lập brief `MSG-EXT-03`, phân công owner/reviewer/approver | Mỗi vai ACK; xác định audience và kênh email có quyền. |
| **09:24** | Writer soạn v1: “Hãy thử thanh toán lại” | Business reviewer BLOCK vì idempotency chưa rõ. |
| **09:26** | Writer sửa v2 bỏ retry, không nêu root cause | Technical reviewer xác nhận claim Checkout APAC có nguồn. |
| **09:28** | Merchant CSM xác minh Merchant A/B và contact | Audience v2; hợp đồng khác cần review riêng nếu có. |
| **09:30** | Comms gửi v3 xin approval | Reviewer đính kèm claim ledger, bản chưa được phát. |
| **09:32** | Approver yêu cầu rõ “mốc cập nhật” và bỏ câu “sẽ khôi phục trong 30 phút” | `REVISE_REQUIRED`, không dùng approval cho v3. |
| **09:34** | Writer sửa v4; review claim/thời điểm | Approver phê duyệt **v4 + audience v2 + email**. |
| **09:36** | Publisher kiểm tra nội dung/source và phát | Ghi `sent_at`, provider IDs; Comms giữ lịch update tiếp. |
| **09:37** | Merchant B contact hard bounce | Delivery exception; không đánh dấu Merchant B đã nhận. |
| **09:39** | Partner P1 callback trễ được xác minh | Mở **MSG-EXT-04** riêng; không tự gửi cùng bản merchant. |
| **09:45** | Gateway 5xx giảm nhưng DB backlog còn | Không gửi “recovered” cho tất cả; tiếp tục review. |
| **10:00** | Comms cập nhật theo mốc đã hứa | Dùng SITREP mới, audience delta và approval đúng bản. |

Các thời điểm chỉ để diễn tập **luồng trách nhiệm**, không phải SLA hoặc thời hạn thông báo chuẩn.

### 16.4. Một vòng review có phản hồi cụ thể

```text
09:22 [MESSAGE ASSIGNMENT] MSG-EXT-03
@writer-a ACK soạn v1. @gateway-sme kiểm kỹ thuật, @payments-owner
kiểm lời khuyên giao dịch, @merchant-csm kiểm audience/contact.
@comms-a DRI, cần bản fact-reviewed để xin duyệt 09:30 ICT.

09:24 [FACT REVIEW: REVISE_REQUIRED] @payments-owner
Câu "mọi timeout đã thất bại, hãy thử lại ngay" không có căn cứ.
Trong mẫu có request timeout đã commit. Xóa lời khuyên retry.
Không đưa transaction IDs vào email.

09:26 [FACT REVIEW: PASS IN SCOPE] @gateway-sme
Có 5xx và synthetic lỗi ở Checkout APAC route A trong cửa sổ đã đo.
Không xác nhận root cause; không xác nhận recovered.

09:28 [AUDIENCE CHECK] @merchant-csm
Merchant A/B có attempts lỗi và contact operations hợp lệ.
Audience v2 đã được rà. Merchant C chưa có evidence đủ để targeted.
Cần kênh merchant email đã được duyệt; không gửi tới end users trực tiếp.

09:32 [APPROVAL: REVISE_REQUIRED] @customer-comms-approver
Không chấp thuận ETA "sẽ khôi phục sau 30 phút".
Thay bằng next update 10:00 ICT. Xin gửi lại đúng bản và audience v2.

09:34 [APPROVED] MSG-EXT-03 v4, audience v2, enterprise email,
điều kiện: không root cause, không retry advice, không mở rộng recipient.
Approval audit: <link>.

09:36 [DISPATCH] MSG-EXT-03 v4
Publisher @crm-operator đã phát qua hệ thống được duyệt, message IDs <links>.
Merchant A accepted; Merchant B còn chờ delivery result.

09:37 [DELIVERY EXCEPTION]
Merchant B hard bounce; @merchant-csm ACK tìm contact backup.
Comms log = PARTIAL_DELIVERY, không ghi ALL_NOTIFIED.
```

### 16.5. Vì sao không “gửi cho nhanh” bản lúc 09:24?

Thông báo nhanh nhưng sai có thể khiến người dùng **thử lại giao dịch đã commit**, gia tăng rủi ro nghiệp vụ. Quy trình review không chỉ bảo vệ thương hiệu mà còn bảo vệ **hành động người nhận**.

Nếu mức độ nghiêm trọng khiến phải thông báo cực sớm, IC/Comms cần kích hoạt **đường duyệt khẩn hợp lệ** cho một bản impact-only không chứa hướng dẫn rủi ro, đồng thời giải quyết claim chi tiết sau. Không được tự phát bản có thông tin sai.

### 16.6. Khi đến giờ recovery notice

Giả sử lúc 10:05 ICT, Gateway 5xx gần bình thường nhưng Callback Queue còn backlog và DB vẫn đối soát. Technical reviewer chỉ có thể xác nhận **một số metric cải thiện**. Việc phê duyệt thông báo `RECOVERED` phải chờ:

- Checkout end-to-end trong phạm vi nhận tin đạt tiêu chí runbook.
- Tình trạng transaction/backlog và các rủi ro dữ liệu được người có quyền xác nhận.
- Cửa sổ ổn định và khả năng tái phát được xem xét.
- Các segment/đối tác có recovery khác nhau được phân biệt.
- IC/service owner chốt trạng thái recovery và Comms approver duyệt bản/kênh phù hợp.

Một thông báo giảm ảnh hưởng và một thông báo khôi phục có **claim và gate khác nhau**, không tự dùng lại approval trước đó.

## 17. Kịch bản thứ hai: Auth EU và nghi vấn an ninh

Giả sử Auth Service EU gặp login timeout; Security sau đó phát hiện một alert truy cập bất thường. Alert **chưa chứng minh có xâm nhập hoặc lộ dữ liệu**. Đồng thời, bộ phận hỗ trợ cần thông báo người dùng rằng đăng nhập đang gián đoạn.

### 17.1. Hai work item khác nhau

**Availability notice (`AUTH-STATUS-01`):**

- Facts: Login EU có lỗi trong phạm vi synthetic/support đã kiểm chứng.
- Reviewer: Auth/SRE, Comms, owner audience.
- Nội dung: chức năng/region bị ảnh hưởng, đang điều tra, mốc tiếp.
- Không có claim về data breach, danh tính kẻ tấn công hoặc root cause.

**Restricted Security/Privacy review (`SEC-NOTICE-02`):**

- Facts: alert đã quan sát, điều đang được xác minh, chứng cứ có quyền.
- Reviewer/approver: Security/Privacy/Legal theo playbook.
- Câu hỏi: có trigger thông báo nào áp dụng, ai nhận, thời hạn/kênh nào?
- Không tự phát như thông báo công khai chỉ vì availability incident đang SEV cao.

### 17.2. Thông điệp điều phối hợp lệ

```text
[EXTERNAL COMMS SPLIT] INC-20260416-0081 | 14:22Z
AUTH-STATUS-01:
  Impact-only draft cho Login EU, technical review đang hoàn tất.
  Không nêu root cause/an ninh.
  Owner @comms-auth, approver @availability-approver theo policy.
SEC-NOTICE-02:
  Security triage chưa kết luận breach.
  Bằng chứng chi tiết ở kênh restricted <link>.
  Owner @security-comms, Legal/Privacy authority đánh giá trigger.
Shared guardrail:
  Không phát ngôn "dữ liệu đã bị lộ" hoặc "không có ảnh hưởng bảo mật"
  khi chưa có kết luận được phép.
Next decisions: <mốc theo playbook>; update availability không chờ RCA.
```

Hai luồng có thể diễn ra song song nhưng **không được lấy quyền duyệt của luồng này cho luồng kia**.

## 18. Tình huống biên và cách xử lý

### 18.1. IC yêu cầu gửi nhưng approver chưa duyệt

IC có trách nhiệm điều phối tính khẩn nhưng không tự có mọi quyền công bố. Comms Lead xác nhận yêu cầu, nêu phạm vi đang chờ và kích hoạt approver/backup theo policy. Trong lúc chờ, chuẩn bị bản impact-only hợp lệ, không tự chuyển PENDING_APPROVAL sang SENT.

### 18.2. Người duyệt nói “được” trong một cuộc gọi không ghi log

Scribe/Comms xác minh người đó có thẩm quyền và yêu cầu **ghi lại quyết định, phiên bản, audience/kênh và điều kiện** trên nguồn chính thức hoặc đường emergency audit cho phép. Không tự suy một câu nói chung là approval cho tất cả các bản.

### 18.3. Technical reviewer và Legal bất đồng

Reviewer kỹ thuật có thể thấy claim đúng về metric, nhưng Legal cho rằng cách công bố gây nghĩa vụ hoặc rò rỉ thông tin. Comms không lấy vote đa số. Ghi xung đột, scope hai đánh giá, đưa tới **người có thẩm quyền giải quyết**; cân nhắc bỏ claim gây tranh chấp hoặc phát bản khác được phép.

### 18.4. Một bản đã duyệt được dịch sang ngôn ngữ khác

Bản dịch có thể làm đổi mức chắc chắn, phủ định hoặc ý nghĩa hướng dẫn hành động. Cần kiểm tra translation review và quyền duyệt theo policy; **không tự suy approval bản tiếng Việt bao trùm bản tiếng Anh**, đặc biệt với thông báo pháp lý hoặc hành động tài chính.

### 18.5. Lịch gửi tự động chạy sau khi nội dung đã stale

Nếu hệ thống có scheduled publish, Comms cần cơ chế **freeze/cancel/review freshness** trước mốc. Khi impact đổi, hủy bản cũ theo quyền, lưu audit và lập version mới. Không để bot tiếp tục gửi chỉ vì hàng đợi đã đặt từ trước.

### 18.6. Comms Lead mất kết nối giữa lúc một batch email đang gửi

Kiểm tra provider job/message IDs; không giả định đã gửi hay chưa chỉ từ giao diện timeout. Người thay nhận ACK và quyền theo policy, tra trạng thái batch thực tế, tránh retry gây duplicate. Ghi recipient nào đã nhận, pending hoặc failed.

### 18.7. Một khách hàng đã nhận nhiều kênh

Status page và targeted email có thể bổ sung nhau. Xác định các kênh có mục đích khác nhau và tránh phát hai thông điệp mâu thuẫn; nếu phải có nhiều thông báo, dùng **cùng source facts** và nêu cùng trạng thái tại thời điểm `as_of`.

### 18.8. Người duyệt chính không online theo múi giờ

Dùng danh sách backup/ủy quyền có hiệu lực và lịch trực đã xác minh. Ghi UTC cho mốc quyết định, timezone IANA cho lịch làm việc theo vùng. Không để “đang là 09:00 ở đây” khiến người nhận ở nơi khác bỏ lỡ ngày/giờ.

### 18.9. Vendor muốn viết một bản thay cho tổ chức

Vendor có thể cung cấp facts hoặc draft, nhưng tổ chức vẫn chịu trách nhiệm **kiểm chứng tác động của mình**, contract, audience và approval. Không sao chép một ETA từ vendor chưa chắc thành lời hứa phục hồi.

### 18.10. Marketing muốn thêm lời khuyên hoặc thông điệp thương hiệu

Trong incident, nội dung phải ưu tiên tác động, thông tin an toàn và mốc tiếp; claim quảng bá có thể làm loãng hoặc không phù hợp. Mọi thêm/bớt có ảnh hưởng nội dung phải được kiểm chứng/duyệt đúng version.

### 18.11. Thông báo bị phát nhầm tenant hoặc chứa dữ liệu của tenant khác

Đây có thể là **sự cố thông tin riêng** ngoài incident availability. Dừng gửi tiếp, báo Security/Privacy/Legal/Comms theo playbook, giữ audit và đánh giá remediation/correction hợp lệ. Không âm thầm xóa dấu vết hoặc gửi một bản sửa vội không được duyệt.

### 18.12. Có nhiều incident đồng thời trên cùng status page

Mỗi message có incident ID, component/region, phiên bản và owner. Nếu soạn thông báo tổng hợp, phải giữ trạng thái riêng của từng service; **incident A recovered không đồng nghĩa B recovered**. Không dùng quyết định approval của A để gửi claim về B.

### 18.13. Không có gì mới trước giờ update đã hứa

Vẫn có thể cần phát bản “đang tiếp tục xử lý, chưa có cập nhật xác nhận mới, mốc tới…” theo policy và sự thật mới nhất. Phần **không thay đổi** cũng cần kiểm chứng freshness, không tái phát một bản cũ chỉ để đúng giờ.

### 18.14. Người dùng yêu cầu ETA hoặc khoản bồi thường

Không tự hứa thời gian khôi phục, hoàn tiền hoặc credit khi chưa có dữ kiện/quyền. Dùng câu trả lời trung tính và chuyển yêu cầu đến Account/Legal/Finance theo chính sách, đồng thời giữ cập nhật tác động có ích.

## 19. Audit, dữ liệu có cấu trúc và khả năng truy vết

Một log tốt giúp trả lời không chỉ “đã gửi tin chưa?” mà còn:

- **Tin nào**, trong **phiên bản** nào, bằng **ngôn ngữ** nào?
- **Nguồn facts** lúc duyệt là gì, có stale không?
- **Ai** kiểm chứng từng loại claim, có điều kiện nào còn mở?
- **Ai có quyền APPROVE**, approval có phạm vi recipient/kênh nào?
- **Ai phát** và hệ thống trả kết quả gì, có batch đang chạy hoặc gửi trùng không?
- **Ai chưa nhận được** do bounce/reject, cần follow-up nào?
- Có ai **sửa bản đã gửi** hoặc phát bản correction/recovery theo evidence nào?
- Mốc tiếp theo và **owner được ACK** là ai?

### 19.1. Mô hình một message record

```yaml
incident_id: INC-20260416-0042
message_id: MSG-EXT-03
version: 5
as_of: "2026-04-16T02:33:00Z"
status: APPROVED
purpose: "Merchant impact update"
audience:
  plan_version: 2
  segment: merchants-route-a-apac
  recipient_source: "<approved-registry>"
  sensitivity: restricted_to_recipient_group
  owner: merchant-csm
  owner_ack: true
channel:
  type: enterprise_incident_email
  language: vi
  backup: account_owner_call
draft:
  content_url: "<versioned-content-v5>"
  writer: writer-a
  writer_ack: true
  drafted_at: "2026-04-16T02:30:00Z"
verification:
  sitrep_version: 6
  claim_ledger_url: "<claims-v5>"
  technical_reviewer: gateway-sme
  technical_result: VERIFIED_IN_SCOPE
  business_reviewer: payments-owner
  business_result: VERIFIED_WITH_NO_RETRY_GUARDRAIL
  specialist_reviews:
    - area: contract_contact_scope
      reviewer: merchant-csm
      result: CHECKED
approval:
  decision: APPROVED
  approver: customer-comms-authority
  decision_at: "2026-04-16T02:33:00Z"
  approval_url: "<record>"
  restrictions:
    - "Không thêm ETA/root cause/retry recommendation"
    - "Không gửi ngoài audience-plan v2"
publication:
  operator: crm-operator
  operator_ack: true
  scheduled_at: "2026-04-16T02:36:00Z"
  sent_at: null
  provider_job_id: null
  delivery_state: NOT_SENT
  delivery_exceptions: []
next_update_at: "2026-04-16T03:00:00Z"
audit:
  incident_record_url: "<incident>"
  decision_log_url: "<decisions>"
  message_history_url: "<revisions>"
```

Đây là **YAML ví dụ vận hành**, không được thêm các trường này vào YAML metadata của bài học. Một hệ thống có thể dùng database/issue tracker thay thế. Điều quan trọng là **đúng nghĩa từng trạng thái**: `APPROVED` chưa phải `SENT` và `SENT` chưa phải `DELIVERED`.

### 19.2. Kiểm soát thay đổi trong record

Nếu một người sửa `version: 5` thành `version: 6` nhưng không thay approval/review, công cụ nên cảnh báo bản chưa được duyệt. Nếu hệ thống hỗ trợ versioning, dùng checksum/reference bất biến của nội dung đã duyệt, approval ID, người cập nhật và thời điểm.

Ghi event/phiên bản mới thay vì **ghi đè lặng lẽ** bản cũ, nhất là khi đối tác hỏi “tại sao lúc đầu chúng tôi được thông báo khác với sau?”. Lịch sử thay đổi thông tin trong áp lực incident là đầu vào quan trọng cho hậu kiểm.

## 20. Đánh giá chất lượng quy trình và postmortem không đổ lỗi

Chỉ đếm “đã gửi bao nhiêu tin” không đủ để biết quy trình tốt. Cần đo **đúng, kịp, có quyền, đến đúng người và có thể sửa khi tình hình đổi**.

| Chỉ số / câu hỏi | Điều giúp đánh giá | Cách tránh diễn giải sai |
| --- | --- | --- |
| Tỷ lệ message có DRI/writer/reviewer/approver/publisher được chỉ định và ACK | Trách nhiệm rõ, không để bản nháp vô chủ | Có tên trên bảng chưa chắc có quyền/thời gian thực. |
| Thời gian từ impact xác nhận tới bản đầu tiên được phê duyệt | Độ hiệu quả vòng chuẩn bị | Gửi nhanh nhưng sai audience/claim là thất bại khác. |
| Thời gian review theo loại claim | Nút thắt technical/business/specialist | Không ép rút thời gian khi data/legal cần kiểm chứng. |
| Số lần approval phải sửa vì source stale/claim sai | Chất lượng brief và freshness gate | Không quy kết người báo sớm với thông tin chưa đầy đủ. |
| Tỷ lệ approval có scope/version/audience/kênh và người có quyền | Khả năng chống phát nhầm hoặc mở rộng trái phép | Dấu APPROVED không đủ nếu không kiểm tra thẩm quyền. |
| Tỷ lệ bản gửi khớp revision được duyệt | Kiểm soát tác vụ publisher | Lỗi công cụ mapping version cũng cần điều tra. |
| Tỷ lệ email/webhook không tới hoặc gửi trùng | Chất lượng kênh và contact registry | Delivered không chứng minh người nhận đã hiểu. |
| Tỷ lệ lịch update có owner và được giữ | Tính liên tục/độ tin cậy | Đúng giờ nhưng lặp tin stale không được coi đạt. |
| Số correction do thông tin sai có tác động đến người nhận | Khả năng kiểm soát claim và sửa sai | Phân biệt correction do thông tin mới với lỗi công bố. |
| Số thông báo recovery khi chưa đủ tiêu chí | Khả năng phân biệt mitigation và recovery | Cần kiểm tra dashboard, runbook, owner, không đổ lỗi cá nhân. |
| Thời gian từ incident delta nguy hiểm tới Comms biết | Khả năng event-driven update | Phân biệt event time và lúc phát hiện/ghi nhận. |
| Số lần duyệt bị chặn vì thiếu backup/ủy quyền | Khả năng vận hành 24/7 | Ưu tiên cải tiến routing và lịch trực hơn “nhắc nhanh hơn”. |

### 20.1. Câu hỏi hậu kiểm

- Một claim sai đến từ **nguồn dữ liệu thiếu**, sai mẫu số, thông tin stale hay thiếu reviewer?
- Vì sao approved content và sent content lệch nhau — công cụ, quy trình hay người không thấy đúng version?
- Người có quyền duyệt có dễ tìm và có backup thực sự không?
- Chúng ta có **mẫu impact-only** an toàn cho giai đoạn chưa biết root cause không?
- Đã có ai buộc gửi một thông điệp có rủi ro vì áp lực deadline mà không có emergency approval path?
- Cơ chế thông báo event mới có chạm tới Comms trước khi bấm gửi không?
- Audience registry, contract obligations và chính sách privacy có sẵn trong giờ trực không?
- Khi công cụ gửi lỗi, vì sao có duplicate hoặc nhóm chưa được thông báo?
- Approval Security/Privacy có được tách khỏi availability notice phù hợp không?
- Bàn giao Comms giữa ca có giữ được draft, decision, delivery exception và lịch update không?

**Postmortem không đổ lỗi** cần tìm hệ thống tạo điều kiện sai: mô hình quyền thiếu rõ, đứt nguồn sự thật, lịch trực không có backup, UI không gắn version, thiếu mẫu an toàn hoặc workflow gửi không kiểm tra. Các action items phải có owner, tiêu chí nghiệm thu và mốc xem lại, ví dụ “không cho Publish nếu approval tham chiếu version khác”.

## 21. Checklist tác nghiệp

**Trước khi soạn:**

- [ ] Incident ID, severity/state, SITREP và `as_of` có nguồn chuẩn.
- [ ] Nhu cầu thông báo, đối tượng, kênh, mục tiêu và mốc theo policy đã rõ.
- [ ] Comms Lead/DRI, writer, technical/business reviewer, specialist và approver đã được chỉ định và ACK.
- [ ] Người có quyền gửi và backup được xác định, không dùng tài khoản không được phép.
- [ ] Các giới hạn Security/Privacy/Contract được ghi cho người soạn.
- [ ] Một message ID/version và nơi lưu lịch sử được mở.

**Trong khi soạn và kiểm chứng:**

- [ ] Claim có evidence/time/window/scope, không suy từ request thành unique user.
- [ ] Root cause và ETA chưa xác minh được lược bỏ hoặc ghi bất định phù hợp.
- [ ] Lời khuyên retry, workaround, dữ liệu và giao dịch được chủ nghiệp vụ kiểm tra an toàn.
- [ ] Nội dung phản ánh user impact, không chỉ trạng thái job infrastructure.
- [ ] Danh sách recipient/contact và quyền dùng dữ liệu được kiểm tra riêng.
- [ ] Reviewer ghi PASS/REVISE/BLOCK đúng phạm vi, không chỉ “OK”.
- [ ] Nội dung có thời điểm cập nhật tiếp, kênh và múi giờ không mơ hồ.
- [ ] Không dán token, PII, dữ liệu transaction hoặc evidence restricted vào bản công khai.

**Trước khi phê duyệt/phát:**

- [ ] Approval chốt message version, audience version, channel, language, scope và restrictions.
- [ ] Approver đúng thẩm quyền; reviewer ACK không bị hiểu thành GO.
- [ ] Nếu REVISE/DEFER/NO-GO, bản chưa được phát và có blocker owner/report-by.
- [ ] Tin được đối chiếu SITREP/event mới nhất, không còn stale claim.
- [ ] Không có placeholder, lỗi To/CC, tenant lẫn nhau hoặc draft nhầm.
- [ ] Publisher ACK, hệ thống gửi hoạt động và không có job trùng đang chạy.
- [ ] Có kế hoạch đối soát delivery và mốc thông báo tiếp.

**Sau khi phát:**

- [ ] Ghi `sent_at`, message/provider ID, version, channel và audience.
- [ ] Theo dõi bounce/partial delivery/duplicate, có owner xử lý.
- [ ] Chỉ đánh dấu DELIVERED/ACK khi có bằng chứng tương ứng.
- [ ] Khi impact đổi, tạo delta/new version; không sửa ngược lịch sử.
- [ ] Khi phát hiện sai, kích hoạt correction được xác minh/duyệt.
- [ ] Không tuyên bố recovered chỉ vì job thành công hoặc metric giảm.
- [ ] Handoff ca có ACK, approval/draft/delivery exception/next update.
- [ ] Dữ liệu hậu kiểm giúp cải tiến quyền, mẫu, công cụ và diễn tập.

## 22. Bài tập thực hành và đáp án gợi ý

### Bài tập A — Tách người xem khỏi người được quyền duyệt

Một kỹ sư SRE và một nhân viên CS cùng nhắn “looks good” cho bản thông báo Checkout. Người được ghi trong ma trận quyền là Customer Communications Approver chưa phản hồi.

**Yêu cầu:** Bản đã được phép phát chưa? Ghi trạng thái và hành động tiếp.

*Gợi ý đáp án:* Chưa. Hai lời phản hồi có thể là review trong phạm vi tương ứng nhưng không thay approval. Giữ `PENDING_APPROVAL`, liên hệ đúng approver/backup theo policy với version, audience, channel, deadline và căn cứ. Chỉ ghi APPROVED khi có quyết định hợp lệ.

### Bài tập B — Claim “đã khôi phục” dựa trên job thành công

Ops gửi ảnh CI/CD pipeline “traffic shift completed” và writer viết “Thanh toán đã khôi phục toàn bộ”. Synthetic APAC còn thất bại, Callback Queue chưa đối soát.

**Yêu cầu:** Lập claim ledger cho câu đó và đề xuất bản sửa.

*Gợi ý đáp án:* Claim recovery = `NOT_VERIFIED`; job execution đã xong không chứng minh end-to-end/dữ liệu khỏe. Sửa thành “đã thực hiện một biện pháp giảm ảnh hưởng và đang tiếp tục xác minh”, nếu có source/approval; cần Verifier/Payments/IC chốt recovery criteria trước tin resolved.

### Bài tập C — Người duyệt yêu cầu sửa ETA

Draft v3 ghi “sẽ khôi phục lúc 10:00”. Approver nói “bỏ ETA, sửa thành cập nhật tiếp lúc 10:00 nhé”. Writer sửa thành v4 rồi Publisher muốn gửi ngay.

**Yêu cầu:** Cần làm gì trước phát?

*Gợi ý đáp án:* Quyết định dành cho v3 là `REVISE_REQUIRED` nếu approver chưa chốt v4; phải kiểm tra bản v4 và approval rõ theo policy. Xác nhận 10:00 là mốc thông tin có owner, không phải ETA; ghi version/audience/channel và không gửi khi còn thiếu approval.

### Bài tập D — Email đã gửi nhưng contact hard bounce

Merchant B nằm trong nhóm audience được duyệt; batch email được công cụ báo “success” nhưng địa chỉ Merchant B hard bounce. CS hỏi có thể báo “đã thông báo tất cả merchant” không.

**Yêu cầu:** Ghi delivery state và kế hoạch.

*Gợi ý đáp án:* Không. Batch có thể `PARTIAL_DELIVERY`, Merchant B `DELIVERY_FAILED`. Giao Account/Contact Owner tìm kênh dự phòng hợp lệ, bảo toàn message version và audit. Nếu có nghĩa vụ thời gian, escalate theo policy; không tự dùng email không được phép.

### Bài tập E — Hai nhóm review không thống nhất

Technical verifier xác nhận tỷ lệ lỗi ở Checkout API, nhưng Payments Owner chưa duyệt câu “nếu timeout, hãy thử lại”. Comms muốn phát cho Merchant càng sớm càng tốt.

**Yêu cầu:** Đề xuất cách phát một bản an toàn hơn mà vẫn giữ tốc độ.

*Gợi ý đáp án:* Không chứa hướng dẫn retry chưa an toàn. Có thể tạo bản impact-only dùng facts đã xác minh, ghi trạng thái đối soát và next update; xin approval đúng audience/kênh. Phần retry/workaround được xử lý riêng khi Payments xác minh. Không để Comms tự suy dữ liệu timeout.

### Bài tập F — Dịch thông báo sang tiếng khác

Một thông báo tiếng Việt được duyệt cho Merchant A/B; nhóm US dịch sang tiếng Anh và muốn gửi cho toàn bộ đối tác quốc tế.

**Yêu cầu:** Nêu hai scope đã thay đổi và những review cần làm.

*Gợi ý đáp án:* Thay **ngôn ngữ/ý nghĩa** và **audience/quan hệ hợp đồng**, có thể cả region/kênh. Cần review dịch chính xác, nguồn facts áp dụng quốc tế, audience/contact, hợp đồng/Legal nếu cần và approval mới theo scope. Không coi duyệt bản tiếng Việt cho A/B là phép phát bản tiếng Anh cho mọi đối tác.

### Bài tập G — Approver vắng mặt trong sự cố nghiêm trọng

Comms có bản impact-only, technical claims đã kiểm chứng, deadline khách hàng sắp tới nhưng approver chưa ACK; người quản lý kỹ thuật nói “cứ gửi trước”.

**Yêu cầu:** Viết `[ESCALATION]` ngắn và phương án trong lúc chờ.

*Gợi ý đáp án:* Nêu message/version, audience/channel, impact, deadline có nguồn, facts, blocker chính là thiếu approval, người có quyền/backup cần chốt và guardrail “chưa gửi”. Kích hoạt emergency approval path được policy ủy quyền nếu có; không tự dùng lời quản lý kỹ thuật không có quyền làm GO. Chuẩn bị bản và kênh để gửi ngay sau approval.

### Bài tập H — Bản đã duyệt trở nên stale trước giờ gửi

Lúc 09:30 approved notice ghi chỉ APAC ảnh hưởng. Lúc 09:32 synthetic EU lỗi; lúc 09:33 Publisher chuẩn bị gửi bản cũ.

**Yêu cầu:** Trạng thái phải đổi thế nào? Cách ghi lịch sử ra sao?

*Gợi ý đáp án:* HOLD bản cũ, đánh dấu `APPROVAL_REVIEW / STALE`; triage scope EU và nguồn/độ chắc chắn; Comms sửa version/khẳng định phù hợp, kiểm chứng và xin approval lại. Giữ approval cũ và lý do supersede trong log; không tự sửa nó thành “đã biết EU” từ 09:30.

### Bài tập I — Diễn tập vòng truyền thông khẩn

Chia nhóm thành IC, Comms Lead, Writer, SRE/Verifier, Payments/Data Owner, Account/Partner Owner, Authorized Approver, Publisher và Scribe. Người hướng dẫn đưa các lượt:

1. Checkout APAC tăng 18% **request errors**; chưa rõ số unique users. Cần tin trạng thái ban đầu.
2. Writer đưa câu “18% khách bị lỗi”; fact checker phát hiện sai mẫu số.
3. DB phát hiện một số timeout đã commit; writer đang định khuyên retry.
4. Approver chính chưa ACK, backup có quyền theo policy; giờ cập nhật gần đến.
5. Bản v3 được duyệt cho Merchant A/B, nhưng Publisher chuẩn bị gửi v2 với audience rộng.
6. Khi đổi thành v4, Merchant B contact hard bounce; Partner P1 phát sinh callback delay.
7. Gateway cải thiện nhưng transaction/backlog chưa kiểm chứng; có người đề nghị recovery notice.
8. Comms đổi ca; Security xuất hiện tín hiệu chưa xác minh cần kênh review hạn chế.

Ở mỗi lượt, nhóm cần:

- Giữ một message brief có **owner và mốc**.
- Ghi claim ledger với nguồn, độ chắc chắn và quyết định reviewer.
- Xác định audience/channel, approver và backup có quyền.
- Kiểm tra tính đúng version trước gửi, phân biệt ACK/APPROVE/SENT/DELIVERED.
- Xử lý xung đột facts/Legal, escalation khi thiếu người.
- Duy trì SITREP/current facts và mốc cập nhật, không hứa ETA thiếu căn cứ.
- Khi phát hành, ghi provider ID và delivery exceptions.
- Handoff có ACK với draft, approval, restrictions và lịch còn mở.
- Sau diễn tập, tạo action item cải thiện runbook hoặc công cụ với tiêu chí nghiệm thu.

**Tiêu chí đánh giá:** Người vắng cuộc gọi có thể xem log và trả lời: **Ai đang sở hữu bản nào? Claim nào đã được xác minh? Ai có quyền duyệt? Đã duyệt version/audience/kênh nào? Ai thật sự phát và gửi có đến nơi? Khi nào và ai chịu trách nhiệm cập nhật tiếp?**

## 23. Câu hỏi ôn tập

1. Vì sao một bản nháp được reviewer nhận xét tốt vẫn có thể chưa được phép phát?
2. Sự khác biệt giữa Comms Lead/DRI, Writer, Technical Fact Checker, Authorized Approver và Publisher?
3. IC có thể chốt severity/ưu tiên mà không có quyền công bố mọi thông tin vì sao?
4. Ma trận RACI hỗ trợ điều phối như thế nào, và nó có tự cấp quyền phê duyệt không?
5. Vì sao Technical Fact Check không tự chứng minh an toàn cho lời khuyên retry?
6. Thế nào là một claim có nguồn, cửa sổ, scope và mức chắc chắn?
7. Khẳng định “job mitigation thành công” khác “người dùng đã phục hồi” thế nào?
8. Khi có alert Security/Privacy, vì sao thông báo availability và thông báo dữ liệu cần đường review khác nhau?
9. Một approval cần gắn tối thiểu những thông tin nào để chống gửi nhầm?
10. Khi người duyệt nói “đồng ý nhưng sửa thêm”, trạng thái bản nên là gì?
11. Vì sao người có quyền duyệt bản tiếng Việt cho Merchant A/B không tự cho phép gửi bản tiếng Anh tới toàn bộ đối tác?
12. Những tình huống nào khiến bản đã được APPROVED trở nên stale trước khi PUBLISHED?
13. Làm sao giữ lịch cập nhật khi approver vắng mặt mà không bỏ qua chính sách?
14. DISPATCHED, DELIVERED, READ và ACK khác nhau thế nào?
15. Khi có hard bounce hoặc provider timeout, Publisher/Comms cần kiểm tra gì trước khi gửi lại?
16. Khi phát hiện thông báo sai đã phát, cần quy trình sửa và bảo toàn lịch sử nào?
17. Vì sao việc thay người Comms giữa ca cần ACK và các quyết định còn hiệu lực?
18. Những chỉ số nào giúp cải tiến tốc độ mà không khuyến khích gửi sai/thiếu kiểm chứng?
19. Postmortem không đổ lỗi nên hỏi gì khi approval không đúng version?
20. Nếu impact lan vùng trong lúc chờ gửi, trách nhiệm nào phải kích hoạt trước khi bấm Publish?

**Kết quả mong đợi:** Người học có thể thiết lập **trách nhiệm soạn, kiểm chứng và phê duyệt thông báo** thành một workflow có DRI, reviewer, approver, publisher, backup, nguồn facts, version và kiểm soát gửi. Khi sự cố thay đổi nhanh, đội vẫn có thể thông tin kịp thời cho đúng người bằng các phát ngôn đã được kiểm chứng và có quyền, tránh lời khuyên gây hại, phạm vi công bố sai hoặc bản cũ lọt ra ngoài; đồng thời duy trì lịch thông báo, dấu vết phục vụ hậu kiểm không đổ lỗi và cải tiến runbook, diễn tập ứng phó lâu dài.
