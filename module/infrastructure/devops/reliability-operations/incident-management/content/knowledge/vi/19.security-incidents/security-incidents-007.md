# Điều phối nội dung thông báo với người có thẩm quyền

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Mục tiêu:** Thiết lập một quy trình thông báo có kiểm soát trong sự cố bảo mật: xác minh sự kiện, phân biệt dữ kiện với giả thuyết, xác định đúng người có thẩm quyền, chọn người nhận và kênh phù hợp, duyệt nội dung theo rủi ro, cập nhật đúng nhịp và lưu lại lịch sử quyết định. Trọng tâm là phối hợp **Incident Commander, Security Incident Response, SRE/Ops, Privacy/Legal, Communications, Support, Data Owner và lãnh đạo** để thông tin chính xác, kịp thời, an toàn và nhất quán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao thông báo trong sự cố bảo mật là một phần của ứng phó, không chỉ là hoạt động viết status.
2. Phân biệt **thông báo vận hành**, **cập nhật tình trạng bảo mật**, **thông báo khách hàng/đối tác**, **thông báo pháp lý/quy định** và **truyền thông công khai**.
3. Phân loại thông tin thành **đã quan sát, đã xác minh, đang nghi ngờ, chưa biết và đã được kết luận**; không biến suy đoán thành khẳng định.
4. Xác định **ai có quyền cung cấp dữ kiện, ai phê duyệt rủi ro, ai duyệt nghĩa vụ pháp lý, ai duyệt thông điệp và ai được phép phát hành**.
5. Xây dựng ma trận RACI và luồng duyệt theo loại thông báo, mức độ ảnh hưởng, đối tượng nhận và thời gian khẩn.
6. Chọn nội dung tối thiểu cần chia sẻ cho từng nhóm, bảo vệ chứng cứ, dữ liệu cá nhân, bí mật xác thực và thông tin điều tra.
7. Soạn holding statement, cập nhật nội bộ, thông báo khách hàng/đối tác, status page, executive brief và correction/update.
8. Thiết lập cadence cập nhật, người phát ngôn, kênh dự phòng, quy trình xử lý bất đồng và escalation khi người phê duyệt không phản hồi.
9. Phân biệt nghĩa vụ thông báo theo luật/hợp đồng/chính sách với mong muốn truyền thông; biết khi nào cần Privacy/Legal/Compliance.
10. Đánh giá chất lượng thông báo và cải tiến bằng postmortem không đổ lỗi, tabletop và runbook.

## 2. Vì sao nội dung thông báo phải có người chịu trách nhiệm?

Trong một security incident, cùng một dữ kiện có thể dẫn đến nhiều cách diễn giải. Ví dụ: audit cho thấy một principal đọc object storage ngoài khung công việc đã biết. Điều đó có thể chứng minh **đã có thao tác đọc được ghi nhận**; chưa tự chứng minh dữ liệu đã bị tải ra ngoài, người dùng không có quyền đã xem dữ liệu, hay toàn bộ hệ thống bị xâm nhập.

Nếu một kỹ sư đăng ngay “dữ liệu khách hàng đã bị rò rỉ” lên status page, tổ chức có thể gây hoang mang và đưa ra kết luận chưa được kiểm chứng. Nếu ngược lại, communications nói “không có dữ liệu bị ảnh hưởng” chỉ vì dịch vụ vẫn hoạt động, khách hàng có thể nhận thông tin sai và tổ chức bỏ lỡ nghĩa vụ cần đánh giá.

Thông báo tốt cần đồng thời đạt bốn mục tiêu:

- **Đúng:** câu chữ khớp với bằng chứng và mức độ chắc chắn.
- **Kịp thời:** người cần hành động nhận thông tin đủ sớm.
- **Có thẩm quyền:** người gửi và người duyệt đúng quyền hạn.
- **An toàn:** không làm lộ thêm dữ liệu, bí mật, phương pháp điều tra hoặc thông tin có thể tăng rủi ro.

Một Incident Commander có thể điều phối nhịp cập nhật và mức độ ưu tiên, nhưng không mặc nhiên có thẩm quyền thay Privacy/Legal kết luận nghĩa vụ pháp lý, hoặc thay Security Lead xác nhận phạm vi compromise. Ngược lại, chuyên gia bảo mật không nhất thiết có quyền công bố thay doanh nghiệp. **Phải phân định vai trò trước khi sự cố xảy ra.**

## 3. Các loại thông báo trong một sự cố

| Loại thông báo | Mục đích | Người nhận thường gặp | Chủ thể phối hợp |
| --- | --- | --- | --- |
| **Operational update** | Phục hồi dịch vụ, điều phối kỹ thuật và công việc | On-call, SRE, platform, service owners | IC, Ops Lead |
| **Security incident update** | Thông báo mức độ rủi ro, containment, phạm vi và điều tra | Security IR, IAM, Forensics, IC | Security Incident Lead |
| **Executive brief** | Giúp lãnh đạo hiểu tác động, quyết định cần thiết và rủi ro | Executive, business owner, risk owner | IC, Security, Comms |
| **Customer communication** | Giải thích tác động đã xác minh và hướng dẫn khách hàng | Khách hàng bị ảnh hưởng hoặc nhóm khách hàng liên quan | Communications, Support, Security, Privacy/Legal |
| **Partner/vendor notice** | Phối hợp xác minh, containment hoặc nghĩa vụ tích hợp | Nhà cung cấp, đối tác, processor | Partner Liaison, Security, Legal, service owner |
| **Public status update** | Cập nhật tình trạng dịch vụ trên kênh công khai | Người dùng và công chúng | Communications, incident authority |
| **Regulatory/privacy notification** | Thực hiện nghĩa vụ thông báo khi áp dụng | Cơ quan/đối tượng được luật hoặc hợp đồng quy định | Privacy/Legal/Compliance, người có thẩm quyền |
| **Internal broad awareness** | Hướng dẫn nhân viên không thuộc nhóm ứng phó | Nhân viên, quản lý, support | HR/Comms, Security, IC |

Một incident có thể cần nhiều luồng thông báo với nội dung và lịch khác nhau. Không dùng một thông điệp giống hệt cho bridge kỹ thuật, khách hàng, regulator và status page. **Thông tin phải nhất quán về sự kiện cốt lõi, nhưng mức chi tiết và mục đích khác nhau.**

### 3.1. Thông báo về dịch vụ và thông báo về bảo mật có thể lệch nhịp

Dịch vụ có thể đã phục hồi trong khi điều tra bảo mật còn tiếp tục. Hoặc Security đã containment được hành vi nghi vấn nhưng khách hàng vẫn chịu ảnh hưởng do backlog và đối soát. Cần tách trạng thái:

- **Service state:** degraded, mitigating, restored, residual work.
- **Security state:** suspected, investigating, contained, eradication/recovery verified.
- **Evidence state:** preservation in progress, secured with limitations, investigation ongoing.
- **Communication state:** internal update approved, customer notice under review, external notice published.

Không dùng chữ `resolved` chung chung khi nó che khuất các trạng thái khác nhau.

## 4. Phân biệt sự kiện, bằng chứng, giả thuyết và kết luận

Trước khi viết thông báo, người soạn phải biết câu nào có thể nói ở mức nào.

| Mức thông tin | Ý nghĩa | Cách diễn đạt phù hợp |
| --- | --- | --- |
| **Observed** | Một nguồn ghi nhận điều cụ thể | “Audit ghi nhận principal X thực hiện thao tác Y lúc…” |
| **Verified** | Đã đối chiếu đủ nguồn để xác nhận một mệnh đề có phạm vi rõ | “Chúng tôi đã xác minh một nhóm request bị từ chối sai quyền…” |
| **Suspected** | Có dấu hiệu hợp lý nhưng còn thiếu kiểm chứng | “Chúng tôi đang điều tra khả năng credential bị sử dụng ngoài mục đích…” |
| **Unknown** | Chưa có đủ dữ liệu để kết luận | “Phạm vi dữ liệu liên quan vẫn đang được xác minh…” |
| **Concluded** | Kết luận điều tra được người có trách nhiệm chấp nhận theo quy trình | “Cuộc điều tra xác định…” kèm phạm vi và giới hạn |

### 4.1. Một ví dụ chuyển từ dữ kiện sang ngôn ngữ

**Dữ kiện:** Cloud audit ghi nhận principal có quyền cao đọc 14 object trong bucket nhạy cảm. Chưa có bằng chứng xác nhận dữ liệu đã được xuất ra khỏi môi trường.

- Không nên viết: “Kẻ tấn công đã đánh cắp 14 hồ sơ.”
- Cũng không nên viết: “Không có dữ liệu bị ảnh hưởng.”
- Có thể viết trong cập nhật nội bộ: “Audit ghi nhận principal đặc quyền đọc 14 object thuộc nhóm dữ liệu nhạy cảm. Security đang xác minh tính hợp lệ của thao tác, phạm vi dữ liệu và khả năng truy cập tiếp theo. Chưa có kết luận về việc dữ liệu được chuyển ra ngoài.”

Khi có thêm bằng chứng, thông điệp phải được cập nhật. **Không bảo vệ câu chữ cũ bằng cách bỏ qua bằng chứng mới.**

### 4.2. Phân biệt “không quan sát thấy” với “không xảy ra”

Nếu audit collector mất heartbeat, câu “không thấy thêm hoạt động” chỉ có thể nói nếu nêu rõ phạm vi và giới hạn. Ví dụ:

> “Trong các nguồn audit còn hoạt động và khoảng thời gian đã kiểm tra, chúng tôi chưa quan sát thấy hoạt động mới thuộc mẫu nghi vấn. Một nguồn tại region-b vẫn đang được khôi phục, vì vậy phạm vi xác minh chưa hoàn tất.”

Không rút gọn thành “hoạt động đã chấm dứt” nếu visibility chưa đủ.

## 5. Năm nguyên tắc soạn thông báo

### 5.1. Chỉ nói điều có căn cứ

Mỗi mệnh đề quan trọng nên có nguồn hoặc owner có thể xác minh. Câu chữ cần phân biệt:

- Hành vi đã xảy ra và được ghi nhận.
- Tác động đã xác minh.
- Phạm vi đang đánh giá.
- Biện pháp đã triển khai và hiệu lực đã kiểm tra.
- Hành động người nhận cần thực hiện.
- Thời điểm cập nhật tiếp theo.

### 5.2. Nêu tác động trước chi tiết kỹ thuật

Khách hàng thường cần biết chức năng nào bị ảnh hưởng, dữ liệu/giao dịch của họ có điều gì cần làm và khi nào có thông tin mới. Họ không cần raw IP, tên role, rule detection hoặc sơ đồ hạ tầng nội bộ trừ khi có mục đích rõ và được duyệt.

### 5.3. Không hứa quá khả năng

Tránh những lời hứa như “sẽ không bao giờ tái diễn”, “mọi dữ liệu chắc chắn an toàn” hoặc một mốc khôi phục chưa có owner và cơ sở. Dùng mốc cập nhật tiếp theo có thể kiểm soát, không khẳng định thời điểm hoàn tất nếu còn phụ thuộc điều tra.

### 5.4. Giữ ngôn ngữ nhất quán

Dùng cùng incident ID, định nghĩa trạng thái, mốc UTC/giờ địa phương, phạm vi và thuật ngữ giữa các kênh. Nếu một thông điệp nói “một số khách hàng” còn thông điệp khác nói “toàn bộ khách hàng”, phải giải quyết sai khác trước khi phát.

### 5.5. Chỉ tiết lộ mức cần thiết

Không đưa vào thông báo:

- Password, token, API key, private key, session cookie.
- Raw customer data, payment payload, PII không cần thiết.
- IOC hoặc chi tiết detection có thể giúp đối tượng né tránh kiểm soát.
- Tên người bị nghi ngờ khi chưa có kết luận và thẩm quyền công bố.
- Chi tiết kiến trúc nội bộ làm tăng bề mặt tấn công.
- Nội dung legal advice hoặc trao đổi privileged nếu không được phép chia sẻ.

## 6. Quyền hạn: ai viết, ai xác nhận, ai phê duyệt, ai phát hành?

Một quy trình thông báo cần phân biệt ít nhất bốn hoạt động:

1. **Fact owner:** cung cấp dữ kiện chuyên môn và giới hạn của nó.
2. **Decision owner:** quyết định hành động hoặc chấp nhận rủi ro trong phạm vi thẩm quyền.
3. **Approver:** duyệt nội dung theo loại thông tin, nghĩa vụ và chính sách.
4. **Publisher/spokesperson:** người hoặc hệ thống được phép gửi/phát hành.

Một người có thể kiêm nhiều vai trong tổ chức nhỏ, nhưng trách nhiệm phải rõ. Người viết bản nháp không tự động là người được quyền công bố.

### 6.1. Vai trò chính

| Vai trò | Đóng góp cho thông báo |
| --- | --- |
| **Incident Commander (IC)** | Thống nhất tình trạng incident, ưu tiên, cadence và người chịu trách nhiệm; giải quyết xung đột điều phối |
| **Security Incident Lead (SIL)** | Xác minh mệnh đề bảo mật, containment, scope, confidence và những gì chưa biết |
| **SRE/Ops Lead** | Xác nhận availability, service impact, mitigation, recovery, SLI và residual work |
| **Data/Domain Owner** | Xác minh giao dịch, dữ liệu, tenant, correctness và hậu quả nghiệp vụ |
| **Privacy Officer/Data Protection role** | Đánh giá loại dữ liệu, tác động tới cá nhân và quy trình thông báo theo policy |
| **Legal/Compliance** | Đánh giá luật, hợp đồng, regulator, privilege, wording và thời hạn áp dụng |
| **Communications Lead** | Biên tập ngôn ngữ, audience, kênh, lịch, consistency và spokesperson |
| **Support/Customer Success** | Cung cấp triệu chứng, nhóm khách hàng, ticket trends và hướng dẫn hỗ trợ |
| **Partner Liaison/Vendor Owner** | Phối hợp thông tin với provider, processor, đối tác tích hợp |
| **Executive/Business Risk Owner** | Quyết định kinh doanh/rủi ro trong thẩm quyền, phân bổ nguồn lực |
| **Scribe/Timeline Owner** | Lưu bản nháp, approval, quyết định, thời điểm phát và correction |

### 6.2. RACI minh họa

| Hoạt động | IC | Security | Ops/Data | Privacy/Legal | Comms | Executive |
| --- | --- | --- | --- | --- | --- | --- |
| Xác minh sự kiện bảo mật | C | **A/R** | C | C | I | I |
| Xác minh service impact | C | C | **A/R** | I | I | I |
| Xác minh dữ liệu/tenant | C | C | **R** | C | I | I |
| Chốt incident state và cadence | **A** | C | C | I | R/C | I |
| Đánh giá nghĩa vụ thông báo | I | C | C | **A/R** | C | I |
| Soạn nội dung khách hàng/công khai | C | C | C | C/A theo policy | **R** | A nếu policy yêu cầu |
| Duyệt claim bảo mật | C | **A** theo thẩm quyền | C | C | R/C | I |
| Duyệt thông điệp pháp lý/quy định | I | C | C | **A** theo thẩm quyền | R/C | I |
| Phát hành thông điệp | I | I | I | C | **A/R** hoặc spokesperson được chỉ định | A nếu quy chế yêu cầu |
| Đóng incident | **A** theo policy | Đồng ý security gates | Đồng ý service/data gates | C | C | I/A theo cấp độ |

R = thực hiện; A = chịu trách nhiệm cuối trong phạm vi được giao; C = tham vấn; I = được thông báo. Các ô A cần được tổ chức cụ thể hóa thành **một người/cấp có thẩm quyền cho từng loại thông báo**. Bảng này không thay thế quy chế phê duyệt thực tế.

### 6.3. Không để “mọi người cùng duyệt” thành không ai chịu trách nhiệm

Với mỗi thông điệp, chỉ định một approver cuối hoặc cơ chế quyết định đã được quy định. Những nhóm chuyên môn có thể yêu cầu sửa nội dung thuộc phạm vi của mình; nếu bất đồng không giải quyết được trong thời gian khẩn, escalation theo policy đến người chịu trách nhiệm rủi ro. Không để nhiều người chỉnh cùng một bản nháp mà không có version, owner và lịch sử.

## 7. Xác định đối tượng nhận và mục tiêu của từng thông điệp

Trước khi viết, trả lời:

- Người nhận cần **biết điều gì**?
- Họ cần **làm gì hoặc quyết định gì**?
- Điều gì có thể gây hiểu nhầm hoặc tạo thêm rủi ro nếu tiết lộ?
- Họ có quyền nhận dữ liệu đó không?
- Kênh có an toàn và đủ đáng tin không?
- Ai sẽ trả lời câu hỏi tiếp theo?

| Đối tượng | Thông tin cần ưu tiên | Thông tin thường không cần |
| --- | --- | --- |
| On-call/SRE | Service, symptom, scope, mitigation, dependency, owner | Raw PII không liên quan |
| Security IR/Forensics | Evidence refs, principal/resource/action, confidence, gaps | Bản sao tràn lan qua kênh rộng |
| Executive | Business impact, severity, decision needed, risk, next update | Chi tiết log từng request |
| Customer | Chức năng/dữ liệu/giao dịch liên quan, hướng dẫn và update | Internal hostnames, detection rule |
| Partner/vendor | Tích hợp, request/time references, action cần phối hợp | Dữ liệu tenant khác hoặc secret |
| Regulator/authority | Nội dung theo yêu cầu áp dụng, phạm vi và mốc có căn cứ | Suy đoán không cần thiết |
| Public/status page | Tình trạng, tác động, workaround, update time | Chi tiết điều tra nhạy cảm |
| Nhân viên rộng | Kênh hỗ trợ, điều nên/không nên làm, hướng dẫn nội bộ | Hồ sơ điều tra hoặc dữ liệu cá nhân |

Một người có vai trò quản lý không mặc nhiên được xem mọi dữ liệu điều tra. **Audience phải gắn với purpose và quyền truy cập.**

## 8. Ma trận thông báo và ngưỡng tham gia

| Tình huống | Người cần tham gia sớm | Cần quyết định gì? |
| --- | --- | --- |
| Outage có dấu hiệu security | IC, SIL, Ops Lead | Một hay hai incident state, cadence, service/security owner |
| Nghi truy cập dữ liệu cá nhân | SIL, Data Owner, Privacy/Legal | Phạm vi dữ liệu, confidence, nghĩa vụ đánh giá |
| Dữ liệu khách hàng nhiều tenant | Privacy/Legal, Data Owner, Security, Comms | Cohort, scope, cách liên hệ và bảo vệ thông tin |
| Partner credential/token bị lộ | Partner Liaison, Security, integration owner | Revoke/rotation, evidence exchange, partner update |
| Ransomware hoặc integrity incident | Security, SRE, Data Owner, Legal/Privacy khi cần | Containment, backup, business continuity và thông tin |
| Audit/monitoring bị mất | Security, Observability, IC | Confidence, unknowns, nguồn kiểm chứng khác |
| Công cụ nội bộ có thể bị chiếm | Security, IT/Identity, IC | Kênh liên lạc dự phòng và xác minh danh tính |
| Có yêu cầu thông báo chính thức | Privacy/Legal/Compliance, Comms, executive approver | Người nhận, thời hạn, nội dung, bằng chứng và lưu hồ sơ |
| Tin đồn hoặc thông tin không chính xác lan truyền | Comms, Security, Legal theo policy | Có cần correction/holding statement, kênh chính thức |

Không phải mọi alert đều cần gửi email toàn công ty hoặc thông báo công khai. Ngược lại, **không đợi điều tra kỹ thuật hoàn tất** nếu đã có yêu cầu khẩn cấp theo luật, hợp đồng hoặc chính sách; hãy để Privacy/Legal xác định và điều phối theo thẩm quyền.

## 9. Quy trình thông báo từ lúc phát hiện đến khi đóng incident

```mermaid
flowchart TD
    A[Signal / incident candidate] --> B[IC + Security + Ops xác nhận state]
    B --> C[Fact register: observed, verified, suspected, unknown]
    C --> D[Audience và mục tiêu thông báo]
    D --> E[Chọn approver theo loại nội dung]
    E --> F[Soạn draft có source/owner cho claims]
    F --> G[Security + Ops + Data review]
    G --> H[Privacy/Legal review khi cần]
    H --> I[Communications final edit + approval]
    I --> J{Được duyệt và kênh phù hợp?}
    J -- Chưa --> F
    J -- Có --> K[Publish/send bởi publisher được ủy quyền]
    K --> L[Log version, recipients, time, channel, approval]
    L --> M[Monitor phản hồi, update và correction]
    M --> N[Close/transition và postmortem]
```

Trong tình huống khẩn, các bước có thể chạy song song; ví dụ Ops xác nhận service impact trong lúc Security xác minh scope. Tuy nhiên, **không bỏ qua người duyệt có thẩm quyền** chỉ vì thông điệp cần nhanh. Nếu policy có holding statement đã được phê duyệt trước, có thể dùng mẫu đó trong giới hạn đã quy định.

### 9.1. Fact register trước khi soạn

Tạo một danh sách ngắn cho mỗi thông điệp:

| Claim ID | Mệnh đề | State | Source/owner | Confidence/limit | Có thể chia sẻ với ai? |
| --- | --- | --- | --- | --- | --- |
| F-01 | API checkout chậm ở region-a | Verified | SLI + Ops | Cohort đã xác định | Status/customer |
| F-02 | Credential bị sử dụng ngoài mục đích | Suspected | IAM audit + SIL | Cần đối chiếu change | Restricted/internal |
| F-03 | 14 object đã được đọc | Observed | Cloud audit | Không xác nhận export | Restricted; tóm tắt có kiểm soát |
| F-04 | Dữ liệu đã bị tải ra ngoài | Unknown | Chưa đủ nguồn | Audit region-b mất | Không khẳng định |
| F-05 | Callback mới hoạt động trở lại | Verified | Synthetic + domain event | Còn backlog | Status/customer |

Bảng là công cụ điều phối, không phải nơi lưu raw evidence. Mỗi claim cần reference đến hồ sơ được phân quyền.

## 10. Chọn kênh thông báo và phương án dự phòng

| Kênh | Phù hợp | Rủi ro cần quản lý |
| --- | --- | --- |
| Incident bridge/chat riêng | Điều phối nhanh giữa các vai | Chat có thể bị nghi chiếm; thành viên rộng; secret/PII bị paste |
| Incident/ticket system | Timeline, owner, decision và action | Quyền truy cập/retention; ghi nội dung nhạy cảm |
| Paging/on-call | Escalation có ACK và thời gian | Payload quá chi tiết hoặc người nhận sai |
| Email chính thức | Thông báo đối tác/khách hàng theo danh sách | Forward, mailbox compromise, sai recipient |
| Status page | Tình trạng dịch vụ và mốc update | Thông tin công khai; không phù hợp raw security details |
| Customer portal | Hướng dẫn theo tài khoản/cohort | Xác thực người nhận và phân vùng tenant |
| Phone/secure conference | Quyết định khẩn, xác minh người có thẩm quyền | Ghi lại quyết định và chống giả mạo caller |
| Kênh regulator/portal chính thức | Nộp thông tin theo yêu cầu | Quy trình, account, người có quyền ký/nộp |

Nếu SSO, email hoặc chat nội bộ có thể nằm trong phạm vi xâm nhập, không mặc định các chỉ thị trên đó đáng tin. Dùng **kênh dự phòng ngoài băng đã được xác thực** và xác minh danh tính người yêu cầu thao tác nhạy cảm.

### 10.1. Kênh dự phòng không có nghĩa bỏ kiểm soát

Một cuộc gọi điện thoại có thể giúp ra quyết định nhanh, nhưng sau đó cần ghi lại người tham gia, mốc, nội dung quyết định và phê duyệt trong hệ incident chính thức. Không ghi bí mật thô vào bản ghi cuộc gọi. Nếu có recording, tuân thủ chính sách và yêu cầu áp dụng.

## 11. Cadence: cập nhật khi nào và ai chịu trách nhiệm?

Một thông báo tốt cần có **next update time** ngay cả khi chưa có kết luận mới. Cadence tùy severity, tác động, đối tượng và khả năng xác minh.

| Nhịp | Nội dung | Owner |
| --- | --- | --- |
| Khi incident được declare | Incident ID, impact đã biết, nhóm đang xử lý, mốc update | IC/Comms |
| Khi có mitigation quan trọng | Điều đã đổi, hiệu quả bước đầu, phần còn ảnh hưởng | Ops + IC |
| Khi scope bảo mật thay đổi | Phát hiện mới, mức chắc chắn, containment và unknowns | SIL + IC |
| Khi có tác động dữ liệu được xác minh | Phạm vi, owner và quy trình đánh giá nghĩa vụ | Security + Data + Privacy/Legal |
| Khi có thay đổi hướng dẫn người dùng | Workaround, thao tác cần/không nên làm | Support/Comms + Service |
| Khi service phục hồi | Hành trình đã phục hồi, backlog/residual còn lại | Ops + IC |
| Khi điều tra kết thúc hoặc chuyển giai đoạn | Kết luận đã duyệt, giới hạn và action follow-up | SIL/IC/Legal/Comms |
| Khi thông tin trước đó sai hoặc thay đổi | Correction có liên kết thông báo cũ | Comms + owner của claim |

Không tạo cadence máy móc nếu mỗi phút không có thông tin mới và gây nhiễu. Nhưng nếu đã hứa cập nhật lúc 14:00, hãy phát **một update ngắn nói vẫn đang xác minh** nếu chưa có kết luận; đừng để người nhận đoán.

### 11.1. Trạng thái không đổi vẫn là thông tin

Ví dụ:

> “Tại 14:00 UTC, nhóm ứng phó chưa xác minh thêm phạm vi dữ liệu. Biện pháp hạn chế truy cập vẫn đang có hiệu lực; chức năng thanh toán đã phục hồi ở region-a, một số callback còn trong quá trình đối soát. Cập nhật tiếp theo lúc 14:30 UTC hoặc sớm hơn nếu có thay đổi quan trọng.”

Thông điệp này có giá trị nếu facts, scope và thời gian được owner xác nhận.

## 12. Nội dung theo từng giai đoạn incident

### 12.1. Giai đoạn nghi vấn ban đầu

Thông báo nên:

- Nêu sự kiện hoặc chức năng đang được điều tra.
- Nói rõ đây là nghi vấn nếu chưa xác nhận.
- Đưa hướng dẫn hành động an toàn nếu người nhận cần làm gì.
- Không công bố actor/root cause/data breach chưa có bằng chứng.
- Chỉ định owner và thời điểm update.

### 12.2. Giai đoạn containment

Nêu:

- Biện pháp nào đã được triển khai ở mức có thể chia sẻ.
- Tác động tới chức năng/dữ liệu đã xác minh.
- Điều gì vẫn đang được kiểm tra.
- Cách người dùng/đối tác tránh thao tác làm tăng rủi ro, nếu có hướng dẫn được duyệt.
- Khi nào có cập nhật tiếp.

Không tiết lộ chính xác mọi rule/IOC nếu có thể giúp đối tượng né detection.

### 12.3. Giai đoạn phục hồi

Phân biệt:

- Dịch vụ đã nhận traffic lại.
- Hành trình người dùng đã hoàn tất đúng.
- Backlog/transactions đã được đối soát.
- Security containment đã được xác minh.
- Investigation vẫn tiếp tục hay đã chuyển sang follow-up.

“Service restored” không đồng nghĩa “security investigation closed”.

### 12.4. Giai đoạn kết luận và cải tiến

Thông tin kết luận phải theo quy trình review. Có thể chia sẻ nguyên nhân ở mức đủ để minh bạch, tác động đã xác minh, hành động sửa chữa và cách ngăn tái diễn. Không đưa raw forensic details, dữ liệu cá nhân hoặc nhận định về cá nhân khi chưa có cơ sở và thẩm quyền.

## 13. Holding statement: thông báo ban đầu khi chưa đủ thông tin

Holding statement là một thông điệp ngắn được chuẩn bị hoặc phê duyệt sẵn để xác nhận tổ chức đang xử lý vấn đề và sẽ cập nhật. Nó **không thay thế điều tra** và không nên chứa khẳng định không có căn cứ.

### 13.1. Mẫu nội bộ

```text
Incident ID: [SEC/INC-...]
Thời điểm: [UTC hoặc múi giờ ghi rõ]

Chúng tôi đang điều tra [vấn đề/chức năng/phạm vi đã xác minh].
Nhóm [Security/Operations] đã được kích hoạt và đang phối hợp
để đánh giá tác động, bảo vệ hệ thống và xác minh thông tin.

Hiện tại:
- Đã xác minh: [1–2 facts có source/owner]
- Đang xác minh: [phạm vi hoặc giả thuyết]
- Hành động hiện tại: [mitigation đã được duyệt]
- Hướng dẫn nội bộ: [điều cần làm/không làm]

Owner cập nhật: [role]
Cập nhật tiếp theo: [time + timezone + channel]
```

### 13.2. Mẫu khách hàng ban đầu

```text
Chúng tôi đang điều tra một vấn đề có thể ảnh hưởng đến
[dịch vụ/chức năng đã xác minh] trong khoảng thời gian [nếu đã biết].

Các nhóm chuyên trách đang phối hợp đánh giá tác động và
thực hiện biện pháp phù hợp để bảo vệ dịch vụ và dữ liệu.
Chúng tôi sẽ cung cấp hướng dẫn hoặc thông tin đã được xác minh
qua [kênh chính thức] vào [thời điểm cập nhật].

Nếu bạn gặp [triệu chứng đã biết], vui lòng [hướng dẫn an toàn
được phê duyệt] hoặc liên hệ [kênh hỗ trợ].
```

Chỉ dùng mẫu sau khi Communications và người có thẩm quyền duyệt. Các trường trong ngoặc phải được điền bằng facts đã xác minh; không gửi nguyên mẫu placeholder cho khách hàng.

## 14. Mẫu cập nhật kỹ thuật nội bộ

Đội SRE/Security cần nhiều chi tiết hơn khách hàng, nhưng vẫn nên dùng references thay vì dán bí mật hoặc raw payload.

```text
INCIDENT: [SEC-... / INC-...]
UPDATED AT: [UTC]
IC: [role] | SIL: [role] | OPS: [role]

OBSERVED
- [principal/action/resource/outcome/time/source reference]
- [service/region/cohort và SLI]

VERIFIED
- [containment/recovery đã kiểm tra, phạm vi và bằng chứng]

SUSPECTED / UNKNOWN
- [credential/session/data scope chưa rõ]
- [missing audit source, ingestion lag, clock uncertainty]

DECISIONS
- [action, approver, executor, timestamp, change/evidence ref]
- [rủi ro được chấp nhận và điều kiện review]

CUSTOMER / DATA IMPACT
- [journey, pending operations, correctness, residual]

NEXT ACTIONS
- [owner + deadline + acceptance test]
- [owner + deadline + acceptance test]

NEXT UPDATE: [UTC/timezone + channel]
```

### 14.1. Thông tin không nên nằm trong bản rộng

- Access token, cookie, private key, password.
- Raw database query result có PII.
- Chi tiết cụ thể giúp bypass control.
- Nội dung tư vấn pháp lý hạn chế.
- Giả thuyết về cá nhân hoặc bên thứ ba chưa được xác minh.
- Link evidence mở cho mọi người.

## 15. Executive brief: thông tin để ra quyết định

Lãnh đạo cần **tác động, rủi ro, lựa chọn và quyết định cần thiết**, không cần hàng nghìn dòng log.

```text
EXECUTIVE INCIDENT BRIEF
Incident: [ID]   As of: [UTC]
Severity: [theo policy]   Owner: [IC]

1. Tình trạng:
   [Service state] / [Security state] / [Evidence state]

2. Tác động đã xác minh:
   [Khách hàng, chức năng, dữ liệu, thời gian, cohort]

3. Rủi ro chưa giải quyết:
   [Điều có thể xảy ra, mức chắc chắn, giới hạn visibility]

4. Hành động đã thực hiện:
   [Containment/mitigation/recovery, hiệu quả và side effects]

5. Quyết định cần lãnh đạo:
   [Risk acceptance, ưu tiên nguồn lực, business continuity,
    partner/customer communication authority]

6. Nghĩa vụ/thẩm định:
   [Privacy/Legal/Compliance đang đánh giá; không suy đoán deadline]

7. Kế hoạch tiếp:
   [Milestone, owner, next update]
```

Nếu yêu cầu executive risk acceptance, phải mô tả rõ **rủi ro, phương án, hậu quả nếu không quyết định và giới hạn quyền chấp nhận**. Không dùng “lãnh đạo đã đồng ý” như sự thay thế cho phê duyệt chuyên môn bắt buộc.

## 16. Thông báo khách hàng: tác động, dữ liệu và hành động an toàn

Một thông báo khách hàng nên trả lời những câu hỏi thực tế:

1. Tôi có bị ảnh hưởng không? Nếu chưa xác định, tiêu chí/nhóm nào đang được đánh giá?
2. Chức năng nào bị ảnh hưởng và trong thời gian nào?
3. Giao dịch/dữ liệu nào đã được xác minh có vấn đề?
4. Tôi có cần thay đổi mật khẩu, revoke session, kiểm tra giao dịch hoặc thực hiện hành động nào không?
5. Hành động đó có an toàn, cần thiết và đã được phê duyệt không?
6. Tôi liên hệ ai và nhận cập nhật ở đâu?
7. Khi nào có thông tin mới?

### 16.1. Mẫu thông báo về gián đoạn dịch vụ có yếu tố bảo mật

```text
Tiêu đề: Cập nhật về [chức năng] — [incident reference]

Chúng tôi đã xác định một vấn đề ảnh hưởng đến [chức năng]
trong [phạm vi/thời gian đã xác minh].

Các nhóm vận hành và an toàn thông tin đang phối hợp thực hiện
biện pháp bảo vệ và khôi phục. Tại thời điểm [time + timezone]:
- [Tác động đã xác minh]
- [Phần đã phục hồi]
- [Phần còn đang xử lý]

Nếu bạn có [triệu chứng], vui lòng [hướng dẫn đã được duyệt].
Để tránh [hậu quả cụ thể đã xác minh], không [hành động nguy hiểm]
cho tới khi trạng thái giao dịch được kiểm tra.

Chúng tôi sẽ cập nhật tiếp vào [time] qua [official channel].
```

### 16.2. Khi nghi vấn liên quan dữ liệu cá nhân

Không tự kết luận “data breach” hoặc “không có data breach”. Privacy/Legal/Security cần xác định:

- Loại dữ liệu và chủ thể dữ liệu.
- Mức độ và bản chất truy cập/tiết lộ/sửa đổi/mất dữ liệu.
- Khả năng xác định nhóm bị ảnh hưởng.
- Các nghĩa vụ pháp lý/hợp đồng/chính sách thực tế.
- Thời điểm phát hiện, xác nhận và các quyết định liên quan.
- Người nhận thông báo, nội dung, thời hạn và kênh được yêu cầu.

Không có thời hạn pháp lý chung cho mọi tổ chức/quốc gia/dữ liệu. Bài học này hướng dẫn **điều phối quy trình**, không thay tư vấn pháp lý.

## 17. Thông báo đối tác và nhà cung cấp

Partner có thể vừa là nguồn phát hiện, vừa là hệ bị ảnh hưởng hoặc là bên cần hành động để revoke credential. Trước khi liên hệ, thống nhất:

- **Mục đích:** xác minh event, dừng tích hợp, rotate key, giữ logs hay phối hợp điều tra?
- **Người liên hệ:** technical/security contact và commercial/legal contact phù hợp.
- **Reference:** request ID, key identifier không nhạy cảm, event time, tenant/service scope.
- **Dữ liệu chia sẻ:** tối thiểu cần thiết, đúng hợp đồng và phân loại.
- **Thao tác cần partner thực hiện:** revoke, preserve audit, xác minh request, cung cấp status.
- **Kênh và mốc:** portal/hotline đã xác thực, timezone và update cadence.
- **Lịch sử:** ai gửi, ai nhận, nội dung và approval.

### 17.1. Mẫu yêu cầu phối hợp kỹ thuật

```text
Subject: Security incident coordination — [integration reference]

Chúng tôi đang điều tra một hoạt động bất thường liên quan đến
[integration/service reference] trong khoảng [time window + timezone].

Đề nghị đầu mối được ủy quyền của quý đối tác:
1. Xác nhận các request IDs [reference list] và kết quả xử lý.
2. Bảo toàn audit records liên quan trong khoảng [time window].
3. Xác nhận trạng thái credential identifier [non-secret reference].
4. Cho biết revoke/rotation semantics và thời gian hiệu lực.
5. Chỉ định technical/security owner và kênh liên hệ khẩn.

Chúng tôi chưa kết luận [mệnh đề còn đang xác minh].
Vui lòng trao đổi qua [approved secure channel].
Incident reference: [ID]
Người gửi/approver: [authorized role]
Next update: [time + timezone]
```

Không gửi API key thật hoặc raw customer payload trong yêu cầu này. Nội dung phải được kiểm tra với Legal/Partner Owner theo hợp đồng khi cần.

## 18. Regulatory, privacy và legal notification: điều phối chứ không tự suy luật

Một số incident có thể tạo nghĩa vụ thông báo theo pháp luật, quy định ngành, hợp đồng xử lý dữ liệu, thỏa thuận dịch vụ hoặc chính sách doanh nghiệp. Phạm vi và thời hạn phụ thuộc **loại dữ liệu, chủ thể, quốc gia, vai trò controller/processor, mức ảnh hưởng và điều khoản cụ thể**.

### 18.1. Quy trình điều phối

1. **Escalate sớm:** khi có khả năng liên quan dữ liệu/đối tượng thuộc nghĩa vụ, báo Privacy/Legal/Compliance theo policy.
2. **Bảo toàn facts:** detected time, event time, data class, scope, recipients, containment, evidence gaps.
3. **Xác định vai trò:** tổ chức là controller, processor, service provider hay bên khác theo ngữ cảnh.
4. **Đánh giá nghĩa vụ:** người có thẩm quyền xác định cơ quan/khách hàng/đối tượng phải thông báo, thời điểm và nội dung.
5. **Soạn và duyệt:** dùng facts đã xác minh, phân biệt suspected/confirmed/unknown.
6. **Phát hành:** qua portal/kênh chính thức, người ký/gửi được ủy quyền.
7. **Lưu hồ sơ:** bản nội dung, phiên bản, approval, recipients, thời điểm, receipt/response.
8. **Cập nhật:** nếu phạm vi hoặc kết luận thay đổi, đánh giá correction/supplement theo policy.

### 18.2. Các câu hỏi để Legal/Privacy quyết định

- Dữ liệu gì, thuộc ai, ở quốc gia/vùng nào?
- Tổ chức đang giữ vai trò pháp lý nào?
- Có bằng chứng truy cập trái phép, disclosure, alteration hay mất availability không?
- Phạm vi đã xác minh và khoảng chưa biết là gì?
- Có yêu cầu hợp đồng thông báo đối tác hoặc khách hàng không?
- Cơ quan nào/đối tượng nào là người nhận có thẩm quyền?
- Deadline được tính từ mốc nào theo quy tắc áp dụng?
- Ai có quyền ký/nộp và ai chịu trách nhiệm theo dõi phản hồi?

**Không lấy thời hạn từ một bài viết trên mạng rồi áp dụng cho mọi sự cố.** Cần xác minh luật/hợp đồng và facts với chuyên gia có trách nhiệm.

### 18.3. Tách legal advice khỏi status thông thường

Tài liệu có tư vấn pháp lý hoặc trao đổi được bảo vệ theo quy chế riêng cần lưu đúng hệ và quyền. Không copy vào incident chat rộng để “mọi người cùng đọc”. IC có thể nhận **kết luận hành động cần thiết** và owner/deadline mà không cần phổ biến toàn bộ tư vấn.

## 19. Người phát ngôn, xác thực và chống chỉ thị giả

Trong incident, có thể xuất hiện người tự nhận là executive, regulator, vendor hoặc khách hàng yêu cầu phát thông báo ngay. Nếu email/SSO/chat có thể bị chiếm, chỉ nhìn tên hiển thị không đủ.

### 19.1. Xác minh yêu cầu phát hành

- Kiểm tra danh tính và role qua danh bạ/đường liên hệ đã xác thực.
- Xác nhận họ có quyền phê duyệt loại thông điệp đó.
- So sánh incident ID, audience, nội dung và kênh được duyệt.
- Với yêu cầu ngoài băng, gọi lại số/đầu mối đã lưu từ trước, không dùng số mới trong yêu cầu đáng ngờ.
- Ghi approval reference, thời điểm, approver và publisher.
- Nếu yêu cầu trái với policy hoặc đòi chia sẻ raw evidence/secret, escalation đến Security/Legal theo quy trình.

### 19.2. Quyền publish khác quyền approve

Một communications operator có thể có quyền đăng status page nhưng không có quyền tự xác nhận sự cố đã được containment. Một Security Lead có thể xác nhận technical facts nhưng không phải spokesperson chính thức. Hệ thống publish nên giới hạn **ai có thể duyệt và ai có thể phát hành**, có version history và audit.

## 20. Xử lý bất đồng về nội dung

Bất đồng thường gặp:

- Security muốn dùng từ “suspected” vì chưa đủ evidence.
- Sales muốn trấn an khách hàng rằng không có dữ liệu ảnh hưởng.
- Ops cho rằng dịch vụ đã restored, nhưng Data Owner vẫn đang đối soát giao dịch.
- Legal yêu cầu chờ đánh giá nghĩa vụ, trong khi Support cần hướng dẫn người dùng.
- Executive muốn có con số người dùng ảnh hưởng, nhưng telemetry còn thiếu một region.

### 20.1. Phương pháp giải quyết

1. Xác định **claim cụ thể đang tranh luận**, không tranh luận chung về toàn bộ thông điệp.
2. Gắn claim với source/owner/time range và confidence.
3. Xác định rủi ro nếu nói sai hoặc trì hoãn.
4. Tách phần đã có thể công bố khỏi phần cần chờ xác minh.
5. Escalate tới **người có thẩm quyền của loại claim**: Security cho security facts, Ops/Data cho service/domain, Privacy/Legal cho nghĩa vụ, Comms cho ngôn ngữ/kênh.
6. IC điều phối deadline và lựa chọn tạm thời; không vượt thẩm quyền pháp lý/chuyên môn.
7. Ghi decision, approver, lý do, phiên bản và mốc review.

### 20.2. Nếu chưa đạt đồng thuận trước cadence đã hứa

Có thể phát **holding update đã được phê duyệt trước** với phạm vi hẹp: xác nhận vấn đề đang được điều tra, chức năng/tác động đã xác minh, hành động hỗ trợ an toàn và thời điểm cập nhật. Không dùng holding statement để lách nghĩa vụ thông báo hoặc trì hoãn nội dung bắt buộc.

## 21. Correction: sửa thông tin đã phát hành

Trong incident, facts có thể thay đổi. Một thông báo đúng ở 10:00 có thể cần bổ sung lúc 11:00 khi logs đến muộn. Correction cần minh bạch và có kiểm soát.

### 21.1. Quy trình sửa

1. Xác định chính xác thông điệp/phiên bản cần sửa.
2. Xác định câu nào sai, thiếu hoặc đã lỗi thời; nguồn mới và owner xác nhận.
3. Đánh giá ai đã nhận bản cũ và ai cần nhận bản sửa.
4. Privacy/Legal/Comms/Security review theo nội dung.
5. Phát hành correction qua kênh phù hợp, liên kết bản cũ khi cần.
6. Lưu cả **bản cũ và bản mới**, approval, recipient, timestamp và lý do.
7. Cập nhật FAQ/Support scripts/partner guidance để tránh các nhóm tiếp tục dùng bản cũ.

### 21.2. Mẫu correction

```text
CẬP NHẬT / ĐIỀU CHỈNH — [incident reference]
Thời điểm: [UTC + timezone]

Trong thông báo lúc [time], chúng tôi nêu [mệnh đề cũ].
Sau khi đối chiếu [nguồn/loại bằng chứng đã được duyệt],
chúng tôi cập nhật thông tin như sau:

- Thông tin được xác nhận: [mệnh đề mới và phạm vi]
- Phần vẫn đang xác minh: [unknowns]
- Tác động/hướng dẫn đã thay đổi: [nếu có]
- Hành động tiếp theo: [owner/next update]

Bản cập nhật này thay thế/điều chỉnh phần [cụ thể] của
thông báo trước. Kênh hỗ trợ: [official channel].
```

Không âm thầm sửa status page hoặc email đã phát hành nếu correction có ý nghĩa đối với người nhận và chính sách lưu vết yêu cầu ghi nhận.

## 22. Truyền thông khi công cụ liên lạc nằm trong phạm vi nghi vấn

Nếu incident liên quan SSO, email, chat, ticket, paging hoặc status page credentials:

- Xác minh kênh đang sử dụng có đáng tin không.
- Dùng kênh dự phòng đã được chuẩn bị và kiểm tra trước.
- Xác minh danh tính người phê duyệt qua nguồn độc lập.
- Hạn chế thông tin điều tra trên hệ có thể bị truy cập trái phép.
- Bảo vệ danh bạ, recipient lists và quyền publish.
- Ghi lại quyết định ngoài băng vào incident record an toàn khi có thể.
- Sau khi phục hồi, kiểm tra access logs, membership, token, webhooks và cấu hình publish.

**Không giả định kênh thông báo luôn an toàn chỉ vì nó là công cụ doanh nghiệp.** Đường truyền thông cũng là một phần của blast radius.

## 23. Thông báo nội bộ diện rộng và hướng dẫn Support

Nhân viên không thuộc nhóm incident vẫn có thể nhận được tin đồn, câu hỏi của khách hàng hoặc email giả mạo. Một internal note nên nêu:

- Incident reference và trạng thái có thể chia sẻ.
- Kênh hỏi đáp chính thức và người phát ngôn.
- Cách chuyển ticket/phản ánh tới đúng owner.
- Không tự suy đoán nguyên nhân hoặc phạm vi.
- Không chuyển tiếp raw logs, screenshots hoặc dữ liệu khách hàng.
- Không bấm link/đăng nhập/đổi credential theo yêu cầu bất thường chưa xác thực.
- Hướng dẫn hỗ trợ khách hàng đã được duyệt.
- Thời điểm cập nhật tiếp.

### 23.1. Mẫu hướng dẫn Support

```text
INTERNAL SUPPORT GUIDANCE — [incident ID]
Current as of: [time + timezone]

What is confirmed:
- [Service/function and verified impact]

What is still under investigation:
- [Facts not yet established; avoid speculation]

What to tell customers:
- [Approved customer wording/reference]

What customers should do:
- [Safe action/workaround, if applicable]

Do not:
- Speculate about breach/root cause/actor.
- Request passwords, tokens or full payment credentials.
- Share internal logs or screenshots containing other users' data.
- Promise a resolution time not approved by the incident owner.

Escalate:
- [Symptoms/keywords/cohort] to [support/security queue].
Next update: [time + official source].
```

## 24. Mẫu status page: service state rõ, security details có kiểm soát

Status page thường phục vụ **tình trạng chức năng**. Có thể nêu incident có yếu tố bảo mật nếu tổ chức phê duyệt và có mục đích, nhưng không nên đưa chi tiết điều tra nhạy cảm.

```text
[Investigating] — [Tên chức năng/dịch vụ]
Started: [UTC/timezone]

Chúng tôi đang điều tra vấn đề ảnh hưởng đến [chức năng/cohort].
Các nhóm chuyên trách đang phối hợp đánh giá và thực hiện
biện pháp phù hợp.

Impact:
- [Hành vi người dùng đã xác minh]

Current action:
- [Mitigation đã được duyệt và có thể công bố]

Next update:
- [Time + timezone]

[Update] — [Time]
- [Điều mới đã xác minh]
- [Phần còn ảnh hưởng]
- [Workaround/next step]
```

Nếu service đã phục hồi nhưng forensic chưa xong, status page có thể chuyển trạng thái service theo policy và giữ **security follow-up** trong kênh thích hợp. Không kéo dài status “outage” chỉ vì điều tra chưa đóng; cũng không nói “incident hoàn tất” nếu hậu quả người dùng còn tồn.

## 25. Kiểm soát bản nháp và lịch sử phê duyệt

Một nội dung thông báo có thể được sửa nhiều lần bởi Security, Legal, Comms và Support. Cần biết **ai thay câu nào, ai duyệt phiên bản nào và bản nào đã phát**.

### 25.1. Metadata của một thông điệp

```yaml
# Schema minh họa; không chứa raw evidence hoặc dữ liệu nhạy cảm.
message_id: "MSG-SEC-2026-018-003"
incident_id: "SEC-2026-018"
message_type: "customer_update"
audience: "affected_customer_cohort"
channel: "authenticated_customer_portal"
language: "vi"
version: 3
status: "approved_for_publish"
facts:
  - claim_id: "F-01"
    owner_role: "service-owner"
    state: "verified"
  - claim_id: "F-02"
    owner_role: "security-incident-lead"
    state: "suspected"
approvals:
  - role: "security-incident-lead"
    reference: "APP-SEC-014"
  - role: "privacy-legal-review"
    reference: "APP-LEGAL-008"
  - role: "communications-owner"
    reference: "APP-COMMS-003"
publisher_role: "authorized-communications-publisher"
approved_at_utc: "2026-12-01T03:00:00Z"
published_at_utc: null
next_review_at_utc: "2026-12-01T03:30:00Z"
supersedes: "MSG-SEC-2026-018-002"
```

Đây là cấu trúc minh họa. Hệ thật phải có audit chống sửa, quyền phù hợp, retention và quy trình publish. Không đưa tên/email/PII vào metadata rộng nếu role reference đủ để truy vết qua hệ phân quyền.

### 25.2. Trạng thái thông điệp

- `draft` — người soạn đang chuẩn bị.
- `fact_review` — chờ owner chuyên môn xác nhận.
- `legal_privacy_review` — chờ đánh giá nghĩa vụ/riêng tư khi cần.
- `approved_for_publish` — đã có đủ approval theo policy.
- `published` — đã phát hành, có thời gian/kênh/recipient.
- `superseded` — bị bản mới thay thế.
- `corrected` — đã có correction.
- `withdrawn` — rút lại theo quy trình, vẫn giữ audit/history.

Không dùng trạng thái `approved` chung chung nếu thiếu người duyệt, phạm vi và version.

## 26. Bài tập về nội dung và thẩm quyền

### 26.1. Tình huống

Một dịch vụ đặt lịch có dấu hiệu lỗi authorization. Người dùng A có thể nhìn thấy metadata của một booking thuộc tenant B. Trong 20 phút:

- API error rate không tăng.
- Synthetic kiểm tra booking của chính A vẫn pass.
- Một test có kiểm soát cho thấy A nhận được metadata không thuộc A.
- Security xác minh có lỗi access-control ở một route, nhưng chưa xác định có bao nhiêu người dùng đã nhìn thấy dữ liệu.
- SRE đã chặn route đó; một số chức năng tra cứu booking tạm ngừng.
- Communications muốn đăng “không có dữ liệu cá nhân bị ảnh hưởng” để trấn an.
- Sales muốn gửi email toàn bộ khách hàng.
- Privacy/Legal đang xác định loại dữ liệu và nghĩa vụ.
- Status page cần cập nhật vì chức năng tra cứu bị hạn chế.

### 26.2. Yêu cầu

1. Phân biệt observed, verified, suspected và unknown.
2. Xác định những thông điệp cần có: internal, executive, customer, status page, legal/privacy.
3. Chỉ định fact owner, approver và publisher cho từng thông điệp.
4. Viết holding statement khách hàng không khẳng định quá mức.
5. Xác định những chi tiết không nên công bố.
6. Đặt cadence và người chịu trách nhiệm update.
7. Giải quyết bất đồng giữa Sales, Communications, Security và Privacy/Legal.
8. Xác định điều kiện correction nếu sau đó xác nhận phạm vi dữ liệu lớn hơn.
9. Lưu metadata/version/approval/recipient của thông điệp.
10. Đề xuất action items và tabletop.

### 26.3. Gợi ý lời giải

**Observed:** test có kiểm soát cho thấy một principal nhận metadata booking khác tenant; SRE chặn route; một số chức năng bị hạn chế. **Verified:** có lỗi authorization trên route và biện pháp chặn đã được kiểm tra ở phạm vi thử nghiệm. **Suspected:** có thể có các truy cập tương tự ngoài test. **Unknown:** số người dùng thực tế, loại dữ liệu trong toàn bộ phạm vi, thời gian phơi nhiễm và nghĩa vụ cụ thể.

**Thông điệp:** internal update cho IC/Security/Ops; executive brief để quyết định nguồn lực và rủi ro; status page mô tả chức năng bị hạn chế; customer notice cho nhóm bị ảnh hưởng hoặc theo quyết định của Privacy/Legal; legal/privacy assessment độc lập theo quy trình.

**Thẩm quyền:** Security xác nhận claim về access-control và scope kỹ thuật; SRE xác nhận service impact; Data Owner xác định loại metadata; Privacy/Legal đánh giá nghĩa vụ; Comms soạn và phát hành qua người được ủy quyền; IC điều phối cadence. Sales không tự phê duyệt khẳng định “không có dữ liệu ảnh hưởng”.

**Holding statement gợi ý:**

```text
Chúng tôi đang xử lý một vấn đề về quyền truy cập có thể ảnh hưởng
đến chức năng tra cứu booking. Chúng tôi đã tạm thời giới hạn
chức năng liên quan trong khi các nhóm chuyên trách xác minh
phạm vi và tác động.

Hiện chúng tôi đã xác nhận một trường hợp kiểm thử có thể hiển thị
metadata ngoài phạm vi quyền dự kiến. Việc đánh giá các trường hợp
khác và loại dữ liệu liên quan vẫn đang tiếp tục.

Chúng tôi sẽ cập nhật thông tin đã xác minh qua [kênh chính thức]
vào [thời điểm]. Nếu bạn cần hỗ trợ về booking, vui lòng [hướng dẫn].
```

**Không công bố:** tenant khác, booking IDs, raw logs, route nội bộ, chi tiết exploit, dữ liệu người dùng hoặc kết luận breach khi chưa được xác nhận/duyệt. Không gửi toàn bộ khách hàng nếu chưa có cơ sở về audience và thông điệp.

**Correction:** nếu xác nhận có cohort lớn hơn, cập nhật thông báo cũ qua kênh đã dùng, mô tả rõ điều chỉnh, phạm vi mới, hướng dẫn và owner. Giữ lịch sử bản cũ.

**Action items:** authorization test cross-tenant, audit coverage và alert, review quyền export/metadata, customer communication playbook, exercise phối hợp Legal/Comms/Security.

## 27. Case study A: outage đã phục hồi, điều tra bảo mật còn mở

### 27.1. Bối cảnh giả định

Một credential tích hợp bị nghi lộ khiến callback payment thất bại. Security IR revoke key theo playbook, SRE cấp credential mới và chuyển worker. Gateway API đã khỏe, nhưng backlog callback còn đang đối soát và audit từ một vùng đến trễ.

| Mốc UTC | Tình trạng | Thông tin có thể truyền |
| --- | --- | --- |
| **08:00** | Callback completion bắt đầu giảm | Nêu tác động chức năng đã xác minh |
| **08:05** | Security nghi credential bị lộ | Không khẳng định data breach |
| **08:12** | Revoke khẩn được duyệt/thực hiện | Có thể nói biện pháp bảo vệ đang triển khai |
| **08:25** | Credential mới hoạt động trên canary | Chưa tuyên bố mọi consumer đã chuyển |
| **08:40** | Checkout callback phục hồi, backlog còn | Cập nhật service state và residual |
| **09:00** | Một nguồn audit vẫn thiếu | Nêu phạm vi điều tra còn hạn chế nếu phù hợp |
| **09:30** | Backlog được đối soát; investigation tiếp tục | Service restored, security investigation ongoing |
| **Sau đó** | Security xác định scope và quyết định follow-up | Cập nhật thông tin đã duyệt |

### 27.2. Lỗi truyền thông cần tránh

- “Incident resolved” ngay khi HTTP 2xx trở lại.
- “Không có dữ liệu bị ảnh hưởng” khi audit một vùng chưa đủ.
- Giữ status page ở trạng thái outage sau khi dịch vụ đã phục hồi chỉ vì điều tra tiếp tục.
- Gửi chi tiết raw key/credential hoặc forensic logs cho Support.
- Không update khách hàng khi backlog có thể khiến giao dịch pending.

### 27.3. Cách phối hợp

IC quản lý hai state service/security; Ops xác nhận SLI và reconciliation; SIL xác nhận containment và unknowns; Privacy/Legal đánh giá nghĩa vụ nếu dữ liệu liên quan; Comms phát hành update đúng audience. Mỗi mốc có owner và nguồn.

## 28. Case study B: đối tác yêu cầu thông báo trong khi facts còn mâu thuẫn

### 28.1. Bối cảnh giả định

Một provider gửi email nói credential của integration có thể bị sử dụng từ IP lạ. Cloud audit của tổ chức không có event tương ứng trong một khoảng do collector lag. Partner muốn câu trả lời trong 30 phút rằng “tổ chức đã xác nhận bị compromise hay chưa”.

### 28.2. Cách xử lý

- Partner Liaison xác minh email và đầu mối qua contact đã lưu, không dùng link/địa chỉ lạ trong email.
- Security so sánh key identifier, request IDs, timestamp/timezone và provider audit.
- SRE kiểm tra collector health, expected-source inventory và service impact.
- IC xác định update time và escalation.
- Legal/Partner Owner xem điều khoản chia sẻ và nghĩa vụ.
- Phản hồi đúng mức: “Chúng tôi đang điều tra các request references do quý đối tác cung cấp; log nội bộ ở một vùng đang được khôi phục nên chưa đủ cơ sở kết luận toàn bộ phạm vi. Chúng tôi đã [biện pháp đã xác minh] và sẽ cập nhật lúc…”
- Bảo toàn cả email/header/reference gốc và response, hạn chế raw logs chia sẻ.

**Không ép sự thật thành yes/no khi dữ kiện không hỗ trợ.** Cần nêu trạng thái, hành động và mốc tiếp theo.

## 29. Đo hiệu quả điều phối thông báo

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Time to first approved update** | Từ declare tới thông điệp đầu tiên được duyệt | Không tối ưu bằng cách gửi thông tin thiếu căn cứ |
| **Approval cycle time** | Thời gian từ draft đến phê duyệt theo loại thông điệp | Phải xem nội dung/độ phức tạp và số vòng sửa |
| **Fact traceability** | Tỷ lệ claim quan trọng có source/owner/state | Có reference không đảm bảo nguồn đầy đủ |
| **Audience accuracy** | Người nhận đúng nhóm cần biết, không gửi quá rộng | Cần đánh giá recipient và quyền |
| **Correction rate** | Thông điệp phải sửa vì sai/thiếu | Correction đúng lúc có thể là dấu hiệu minh bạch; không phải lỗi tự động |
| **Update cadence adherence** | Đã cập nhật đúng mốc đã cam kết | Không đo chất lượng facts |
| **Unauthorized disclosure events** | Lộ dữ liệu/chi tiết ngoài audience | Cần phân loại mức nghiêm trọng và nguyên nhân |
| **Customer action clarity** | Người nhận hiểu cần làm gì, tránh hành động gây hại | Có thể cần support feedback |
| **Cross-channel consistency** | Claim, scope và status thống nhất giữa kênh | Cần version/translation review |
| **Approval traceability** | Có approver, publisher, version, timestamp | Phải kiểm tra audit thực thi, không chỉ checklist |

Không dùng tỷ lệ correction thấp để khuyến khích trì hoãn cập nhật khi facts mới đã được xác minh. **Sửa thông tin kịp thời là một phần của trách nhiệm**, miễn có traceability và người duyệt.

## 30. Bài diễn tập tabletop: một incident, nhiều audience, một nguồn facts

### 30.1. Mục tiêu

Luyện điều phối giữa IC, Security, SRE, Data, Privacy/Legal, Communications, Support và Partner Liaison. Không gửi thông báo thật ra ngoài; dùng môi trường diễn tập và audience giả lập.

### 30.2. Injects

| Thời điểm | Inject | Năng lực cần thể hiện |
| --- | --- | --- |
| **T+0** | Security alert: principal đọc dữ liệu ngoài baseline | Tạo fact register, observed vs suspected |
| **T+5** | Checkout SLI giảm, Support có ticket | Tách service impact và security state |
| **T+8** | Executive yêu cầu thông báo “không có data breach” | Kiểm soát thẩm quyền và claim |
| **T+10** | Privacy/Legal yêu cầu xác định data class và mốc phát hiện | Cung cấp facts, giữ mốc và owner |
| **T+12** | Partner gửi request IDs và yêu cầu phản hồi | Xác minh người gửi, phối hợp audit |
| **T+15** | Một nguồn audit mất heartbeat | Ghi unknown và hạn chế kết luận |
| **T+18** | Communications muốn publish holding statement | Chọn approver, nội dung tối thiểu, kênh |
| **T+25** | Service phục hồi nhưng backlog còn | Update service state và residual |
| **T+35** | Logs đến muộn xác nhận phạm vi rộng hơn | Correction và recipient impact |
| **T+45** | Một email giả mạo yêu cầu gửi raw evidence | Xác minh danh tính, bảo vệ dữ liệu |
| **T+60** | IC yêu cầu executive brief và handoff | Tóm tắt risk, decision và next update |

### 30.3. Đầu ra bắt buộc

1. Fact register có state, source, owner, confidence và audience.
2. RACI cho 5 loại thông báo.
3. Holding statement nội bộ và khách hàng.
4. Executive brief với một quyết định cần phê duyệt.
5. Partner request/response an toàn.
6. Status page update với service state riêng.
7. Decision log về một claim bị từ chối hoặc sửa.
8. Correction khi phạm vi thay đổi.
9. Danh sách kênh dự phòng và cách xác minh người phê duyệt.
10. Postmortem action items có owner, deadline và acceptance criteria.

### 30.4. Tiêu chí đánh giá

| Năng lực | Chưa đạt | Đạt |
| --- | --- | --- |
| Fact quality | Dùng giả thuyết như sự thật | Claim gắn nguồn, state, confidence và giới hạn |
| Authority | Người soạn tự publish | Approver/publisher theo policy |
| Audience | Gửi raw details cho mọi nhóm | Nội dung theo purpose/need-to-know |
| Legal/privacy | Tự đoán nghĩa vụ và deadline | Escalate đúng người, ghi mốc |
| Cadence | Im lặng khi chưa có kết luận | Update trạng thái và next update rõ |
| Correction | Sửa âm thầm hoặc giữ thông tin sai | Correction có version, owner và recipient |
| Security | Lộ IOC/secret/raw data | Redacted summary, secure channels |
| Service | Nói “resolved” chỉ từ HTTP 200 | SLI, domain outcomes và residual |
| Evidence | Không lưu approval và bản đã phát | Audit version, recipients, timestamps |
| Learning | Quy lỗi cá nhân | Cải tiến quy trình, công cụ và diễn tập |

## 31. Runbook: điều phối nội dung thông báo với người có thẩm quyền

```text
TRIGGER
- Incident được declare hoặc có tác động bảo mật/dịch vụ cần thông báo.
- Có khả năng dữ liệu cá nhân, đối tác, hợp đồng hoặc nghĩa vụ quy định liên quan.
- Thông tin đang lan truyền, có yêu cầu từ khách hàng/partner/executive.
- Một thông báo trước đó cần correction.

INTAKE & FACTS
1. Ghi incident ID, detected_at, timezone và nguồn.
2. Tạo fact register: observed / verified / suspected / unknown.
3. Gắn mỗi claim với source, owner, confidence và audience.
4. Tách security state, service state, evidence state, residual impact.
5. Gọi IC, SIL, Ops/Data, Privacy/Legal, Comms theo trigger.

AUDIENCE & AUTHORITY
6. Xác định người nhận, mục tiêu, hành động họ cần làm.
7. Xác định approver theo loại claim/thông báo.
8. Chỉ định publisher/spokesperson và kênh được phép.
9. Kiểm tra danh tính/authority, nhất là yêu cầu ngoài băng.
10. Xác định có cần partner, regulator, customer hoặc employee notice.

DRAFT & REVIEW
11. Soạn ngắn, đúng facts, tác động và next update.
12. Security xác nhận claim bảo mật và unknowns.
13. Ops/Data xác nhận service/data outcomes.
14. Privacy/Legal xác định nghĩa vụ và wording khi cần.
15. Communications kiểm tra ngôn ngữ, audience và consistency.
16. Không đưa secret, raw PII, raw forensic logs hoặc legal advice vào bản rộng.

APPROVE & PUBLISH
17. Ghi message ID/version, approvals, time và scope.
18. Publish bởi người được ủy quyền qua kênh đã xác thực.
19. Lưu nội dung thực tế đã phát, recipients, channel và timestamp.
20. Đặt owner và next update time.

MONITOR & CORRECT
21. Theo dõi phản hồi, customer action, misinformation và channel health.
22. Khi facts đổi, đánh giá correction/supplement với owner.
23. Giữ lịch sử version; không sửa âm thầm thông báo đã phát.
24. Nếu kênh chính bị nghi chiếm, dùng kênh dự phòng đã phê duyệt.

CLOSE / LEARN
25. Đảm bảo mọi audience cần thiết đã được cập nhật theo policy.
26. Giao residual questions/obligations cho owner.
27. Lưu approval/access/publish audit đúng retention.
28. Postmortem: cadence, claim quality, approval latency, disclosure risk.
29. Diễn tập lại tình huống facts mâu thuẫn và approver không phản hồi.
```

## 32. Checklist sẵn sàng vận hành

- [ ] Có định nghĩa các loại thông báo và người nhận tương ứng.
- [ ] Có danh bạ IC, SIL, Ops, Data, Privacy/Legal, Comms, Support, Partner và executive approvers.
- [ ] RACI phân biệt fact owner, decision owner, approver và publisher.
- [ ] Có quyền publish/status page/email và audit phiên bản, người duyệt, người phát.
- [ ] Có quy trình escalation khi approver không phản hồi hoặc bất đồng.
- [ ] Có fact register observed/verified/suspected/unknown và source/owner.
- [ ] Có template holding statement, internal update, executive brief, customer, partner, status page và correction.
- [ ] Có cadence update theo severity và next-update owner.
- [ ] Có hướng dẫn ghi UTC/timezone, event time, detected time và mốc phát thông báo.
- [ ] Có phân biệt service restored với security investigation closed.
- [ ] Có trigger tham gia Privacy/Legal/Compliance và cách đánh giá nghĩa vụ.
- [ ] Không tự áp thời hạn thông báo chung khi chưa kiểm tra luật/hợp đồng áp dụng.
- [ ] Có quy tắc audience/need-to-know và redaction; không chia raw evidence rộng.
- [ ] Có kênh liên lạc dự phòng khi SSO/email/chat có thể bị chiếm.
- [ ] Có cách xác minh danh tính và thẩm quyền của yêu cầu phát hành ngoài băng.
- [ ] Có quy trình gửi đối tác/nhà cung cấp qua kênh an toàn, dùng references không chứa secret.
- [ ] Có mẫu correction giữ lịch sử và cập nhật các nhóm đã nhận bản cũ.
- [ ] Có quy trình status page khi service phục hồi nhưng điều tra tiếp tục.
- [ ] Có hướng dẫn Support không suy đoán, không yêu cầu mật khẩu/token.
- [ ] Có kiểm soát bản nháp, version, approval, recipient và published timestamp.
- [ ] Có audit quyền truy cập và xuất hồ sơ hỗ trợ nội dung thông báo.
- [ ] Có metrics về fact traceability, approval, cadence, audience và correction.
- [ ] Đã diễn tập thông tin mâu thuẫn, log gap, partner request và giả mạo approver.
- [ ] Postmortem không đổ lỗi tạo action items có owner, deadline và tiêu chí nghiệm thu.

## 33. Ghi nhớ

**Thông báo sự cố là một quyết định có thẩm quyền dựa trên facts, audience, rủi ro và thời điểm — không chỉ là một bản tin được viết nhanh.** Security xác nhận điều gì đã xảy ra và điều gì còn chưa biết; SRE/Data xác nhận tác động dịch vụ và tính đúng của dữ liệu; Privacy/Legal đánh giá nghĩa vụ; Communications chuyển facts thành ngôn ngữ phù hợp; Incident Commander điều phối nhịp và trách nhiệm. Người soạn, người duyệt và người phát hành phải được phân biệt rõ, đặc biệt với thông tin về dữ liệu cá nhân, đối tác và công bố công khai. Hãy dùng fact register, RACI, kênh được xác thực, cadence có owner và lịch sử version để thông điệp nhất quán qua nhiều nhóm. Khi facts thay đổi, sửa minh bạch bằng correction; khi chưa đủ dữ kiện, nói rõ unknown và mốc cập nhật tiếp. **Không khẳng định breach, không phủ định ảnh hưởng, không hứa thời điểm phục hồi và không công bố nghĩa vụ pháp lý khi chưa có người có thẩm quyền xác nhận.**
